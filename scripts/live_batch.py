"""What every script that sends live model requests goes through (NGPL).

A request that has gone out is spent, whether or not anyone hears the answer.
In December 2026 a time limit on a command twice killed a batch with requests
open, and twice the records of what was sent were lost. So:

- start(OUT) puts the batch in the background, where no time limit on the
  command reaches it, and lets one at a time work in OUT.
- Records(OUT, ...) notes each request before it goes and its answer the moment
  it comes. Run again, a batch goes on with what never went out. What went out
  and wasn't heard is sent again only when it is named.
- checked() sends nothing when the reasoning effort that was asked for is
  missing from the outgoing request, and notes the one xAI reports.

    python3 scripts/live_batch.py OUT [--wait SECONDS]

says how far a batch is. It exits with 0 when all is answered, 3 while it runs
and 1 when it stopped short.
"""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

MARK = "NYARLATHACK_LIVE_BATCH"
# What a unit of its own is told, by name: a value never goes on a command line.
TOLD = (
    "HOME LANG LC_ALL PATH PYTHONPATH PYTHONUNBUFFERED TZ VIRTUAL_ENV XDG_CONFIG_HOME"
    " XDG_DATA_HOME XDG_RUNTIME_DIR HERMES_AGENT_DIR HERMES_HOME"
).split() + [MARK]


def _write(path, text):
    """Whole or not at all, and on disk before anyone goes on."""
    draft = path.with_name(f".{path.name}.{threading.get_ident()}")
    with open(draft, "w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(draft, path)


def _json(value):
    return json.dumps(value, indent=1) + "\n"


def _hold(out):
    lock = open(out / ".lock", "a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        return None
    return lock


def _leave(log, env):
    """Run this script again where nothing the caller does can end it.

    Hermes ends what a turn started some 30 minutes later, a session of its own
    or not. A systemd unit is out of its reach. Where there is none, a session.
    """
    again = [sys.executable, *sys.argv]
    unit = [
        *("systemd-run", "--user", "--collect", "--quiet"),
        f"--unit=nyarlathack-live-{os.getpid()}",
        f"--working-directory={os.getcwd()}",
        f"--property=StandardOutput=append:{log}",
        f"--property=StandardError=append:{log}",
        *(f"--setenv={name}" for name in TOLD if name in env),
    ]
    try:
        done = subprocess.run(
            unit + again,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            env=env,
            timeout=20,
        )
        if done.returncode == 0:
            return "as a unit of its own"
    except (OSError, subprocess.TimeoutExpired):
        pass
    with open(log, "ab") as f:
        subprocess.Popen(
            again,
            stdin=subprocess.DEVNULL,
            stdout=f,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            env=env,
        )
    return "in a session of its own"


def start(out, *, background=True):
    """Go on in the background. Returns there, holding OUT, and never here."""
    out = Path(out).absolute()
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    # The mark stays in the environment: importing Hermes may run us again.
    if background and os.environ.get(MARK) != str(out):
        env = dict(os.environ, PYTHONUNBUFFERED="1", **{MARK: str(out)})
        how = _leave(out / "log.txt", env)
        print(f"Started {how}. How far it is: {Path(__file__).name} {out}")
        raise SystemExit(0)
    for _ in range(20):  # progress() holds it for a moment too
        lock = _hold(out)
        if lock is not None:
            return lock
        time.sleep(0.05)
    raise SystemExit(f"another batch is at work in {out}")


class Records:
    """One file for each request in OUT, and a copy of its ledger rows."""

    def __init__(self, out, names, ledger):
        self.out, self.names, self.ledger = Path(out), list(names), ledger
        if len(set(self.names)) != len(self.names):
            raise ValueError("two requests with one name")
        self._mutex = threading.Lock()
        _write(self.out / "batch.json", _json(dict(names=self.names)))
        self.copy_ledger()  # what an earlier run left open is in there too

    def read(self, name):
        path = self.out / (name + ".json")
        return json.loads(path.read_text()) if path.exists() else None

    def todo(self, again=()):
        """What never went out, and what is named and wasn't answered."""
        left = []
        for name in self.names:
            record = self.read(name)
            if record is None or name in again and record["state"] != "answered":
                left.append(name)
        return left

    def sent(self, name, run_id, prompt, **more):
        """Call this before the request goes."""
        earlier = self.read(name)
        record = dict(
            name=name,
            state="sent",
            at=round(time.time(), 3),
            run_id=run_id,
            prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
            **more,
        )
        if earlier:
            record["earlier"] = earlier
        _write(self.out / (name + ".json"), _json(record))

    def heard(self, name, *, error=None, **more):
        """And this as soon as there is an answer, or an error."""
        record = self.read(name)
        record.update(more, state="failed" if error else "answered", error=error)
        _write(self.out / (name + ".json"), _json(record))
        self.copy_ledger()

    def copy_ledger(self):
        with self._mutex:
            ids = set()
            for name in self.names:
                record = self.read(name)
                while record:
                    ids.add(record["run_id"])
                    record = record.get("earlier")
            rows = [r for r in self.ledger.rows() if r["run_id"] in ids]
            text = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)
            _write(self.out / "ledger.jsonl", text)


def progress(out):
    """(a line for people, an exit code)."""
    out = Path(out)
    if not (out / "batch.json").exists():
        return "nothing has been started here", 1
    names = json.loads((out / "batch.json").read_text())["names"]
    by = dict(answered=[], failed=[], sent=[], left=[])
    for name in names:
        path = out / (name + ".json")
        state = json.loads(path.read_text())["state"] if path.exists() else "left"
        by[state].append(name)
    lock = _hold(out)
    running = lock is None
    if lock:
        lock.close()
    line = f"{len(by['answered'])} of {len(names)} answered"
    for state, words in (
        ("failed", "failed"),
        ("sent", "open" if running else "sent and never heard"),
        ("left", "to go"),
    ):
        if by[state]:
            line += f", {len(by[state])} {words} ({', '.join(by[state][:6])})"
    line += "; at work" if running else "; not running"
    done = len(by["answered"]) == len(names)
    return line, 3 if running else 0 if done else 1


def observe():
    """Hermes keeps three token counts and drops the rest of the final event.

    In this process only: note the usage details, effort and model that xAI
    reports. Requests run one to a thread, so the notes are per thread.
    """
    from agent import codex_runtime

    consume, notes = codex_runtime._consume_codex_event_stream, threading.local()

    def get(thing, key):
        return thing.get(key) if isinstance(thing, dict) else getattr(thing, key, None)

    def consuming(events, *, on_event=None, **rest):
        def seen(event):
            if get(event, "type") == "response.completed":
                done = get(event, "response")
                usage = get(done, "usage")
                spent = get(usage, "output_tokens_details")
                notes.reported = dict(
                    model=get(done, "model"),
                    effort=get(get(done, "reasoning"), "effort"),
                    reasoning_tokens=get(spent, "reasoning_tokens"),
                )
            if on_event:
                on_event(event)

        return consume(events, on_event=seen, **rest)

    codex_runtime._consume_codex_event_stream = consuming
    return notes


def checked(client, effort, notes):
    """Send nothing if the request doesn't carry the effort asked for."""
    responses = client._real_client.responses

    def create(**sent):
        found = (sent.get("reasoning") or {}).get("effort")
        notes.sent = found
        if found != effort:
            raise RuntimeError(f"not sent: effort is {found}, wanted {effort}")
        return responses.create(**sent)

    client._real_client.responses = SimpleNamespace(create=create)
    return client


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("out")
    p.add_argument("--wait", type=float, default=0, help="at most this many seconds")
    args = p.parse_args(argv)
    end = time.monotonic() + args.wait
    while True:
        line, code = progress(args.out)
        if code != 3 or time.monotonic() >= end:
            print(line)
            return code
        time.sleep(min(1, max(0.05, end - time.monotonic())))


if __name__ == "__main__":
    raise SystemExit(main())
