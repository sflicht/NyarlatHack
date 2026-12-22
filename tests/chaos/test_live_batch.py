"""A live batch outlives its command, loses no record and sends nothing twice."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import live_batch  # noqa: E402

# Sends a, b and c one after another. Each waits for a file named after it.
BATCH = """
import os, sys, time
from pathlib import Path
sys.path[:0] = [{root!r}, {root!r} + "/scripts"]
import live_batch
from chaos import xai
from chaos.author_config import resolve

out = Path(sys.argv[1])
held = live_batch.start(out)
(out / "pid").write_text(str(os.getpid()))
ledger = xai.XaiLedger(out / ".ledger")
records = live_batch.Records(out, ["a", "b", "c"], ledger)
config = resolve("xai-oauth", "test-model")
for name in records.todo(again=sys.argv[2:]):
    run = f"{{name}}-{{os.getpid()}}"
    records.sent(name, run, name)
    row = ledger.reserve(config, run, "test", "0" * 64)
    with open(out / "asked", "a") as f:
        f.write(name)
    while not (out / ("answer-" + name)).exists():
        time.sleep(0.01)
    ledger.finish(row, "completed", http_status=200, latency_s=0.1, usage=None,
                  response_sha256="0" * 64)
    records.heard(name, answer="yes")
"""

# Notes how it was called and starts the command, told only what it was told.
UNIT = """#!{python}
import json, os, subprocess, sys
args = sys.argv[1:]
at = next(i for i, a in enumerate(args) if not a.startswith("--"))
names = [a.split("=", 1)[1] for a in args[:at] if a.startswith("--setenv=")]
log = next(a for a in args if "StandardOutput=append:" in a).split("append:")[1]
with open({calls!r}, "w") as f:
    json.dump(args, f)
subprocess.Popen(args[at:], env={{n: os.environ[n] for n in names}}, stdin=-3,
                 stdout=open(log, "ab"), stderr=-2, start_new_session=True)
"""


class LiveBatch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.bin = Path(tmp.name) / "bin"
        self.bin.mkdir()
        self.systemd("#!/bin/sh\nexit 1\n")  # none here, unless a test has one
        self.script = Path(tmp.name) / "batch.py"
        self.script.write_text(BATCH.format(root=str(ROOT)))
        self.out = Path(tmp.name) / "out"
        self.addCleanup(self.end)

    def end(self):
        try:
            os.kill(int((self.out / "pid").read_text()), signal.SIGKILL)
        except (OSError, ValueError):
            pass

    def systemd(self, text):
        path = self.bin / "systemd-run"
        path.write_text(text)
        path.chmod(0o755)

    def command(self, *again):
        env = {k: v for k, v in os.environ.items() if k != live_batch.MARK}
        env.update(PATH=f"{self.bin}:{env['PATH']}", HERMES_HOME="a value", OTHER="b")
        return subprocess.run(
            [sys.executable, str(self.script), str(self.out), *again],
            env=env, capture_output=True, text=True, timeout=10,
        )  # fmt: skip

    def until(self, ready, what):
        end = time.monotonic() + 15
        while not ready():
            if time.monotonic() > end:
                log = self.out / "log.txt"
                self.fail(f"never {what}: {log.read_text() if log.exists() else ''}")
            time.sleep(0.02)

    def asked(self):
        path = self.out / "asked"
        return path.read_text() if path.exists() else ""

    def answer(self, *names):
        for name in names:
            (self.out / ("answer-" + name)).touch()

    def ledger(self):
        rows = (self.out / "ledger.jsonl").read_text().splitlines()
        return [(r["run_id"][0], r["status"]) for r in map(json.loads, rows)]

    def test_the_command_returns_and_the_batch_goes_on(self):
        done = self.command()  # it would never end if it waited for an answer
        self.assertEqual(done.returncode, 0, done.stderr)
        self.until(lambda: self.asked() == "a", "asked")
        self.assertNotEqual(
            os.getsid(int((self.out / "pid").read_text())), os.getsid(0)
        )
        line, code = live_batch.progress(self.out)
        self.assertEqual((line[:15], code), ("0 of 3 answered", 3))
        self.assertIn("1 open (a), 2 to go (b, c); at work", line)
        self.answer("a", "b", "c")
        self.until(lambda: live_batch.progress(self.out)[1] == 0, "finished")
        self.assertEqual(self.asked(), "abc")

    def test_where_there_is_systemd_it_is_a_unit_of_its_own(self):
        calls = self.bin / "calls.json"
        self.systemd(UNIT.format(python=sys.executable, calls=str(calls)))
        self.assertIn("as a unit of its own", self.command().stdout)
        self.until(lambda: self.asked() == "a", "asked")
        args = json.loads(calls.read_text())
        self.assertIn("--setenv=HERMES_HOME", args)
        self.assertNotIn("a value", " ".join(args))
        self.assertNotIn("--setenv=OTHER", args)
        self.answer("a", "b", "c")
        self.until(lambda: live_batch.progress(self.out)[1] == 0, "finished")

    def test_a_killed_batch_keeps_its_records_and_goes_on(self):
        self.command()
        self.until(lambda: self.asked() == "a", "asked")
        self.answer("a")
        self.until(lambda: self.asked() == "ab", "asked again")
        self.end()
        self.until(lambda: live_batch.progress(self.out)[1] == 1, "stopped")
        line, _ = live_batch.progress(self.out)
        self.assertIn("1 sent and never heard (b), 1 to go (c); not running", line)
        self.answer("c")
        self.command()
        self.until(lambda: self.ledger()[-1:] == [("c", "completed")], "went on")
        self.assertEqual(self.asked(), "abc")  # b went out, and isn't sent again
        # The ledger's copy tells of the one that was cut off as well.
        self.assertIn(("b", "reserved"), self.ledger())
        self.until(lambda: live_batch.progress(self.out)[1] == 1, "ended")
        self.answer("b")
        self.command("a", "b")  # by name, but never what was answered
        self.until(lambda: live_batch.progress(self.out)[1] == 0, "finished")
        self.assertEqual(self.asked(), "abcb")
        earlier = json.loads((self.out / "b.json").read_text())["earlier"]
        self.assertEqual(earlier["state"], "sent")
        self.assertEqual(self.ledger().count(("b", "reserved")), 2)

    def test_only_one_at_a_time(self):
        self.command()
        self.until(lambda: self.asked() == "a", "asked")
        self.command()
        log = self.out / "log.txt"
        self.until(lambda: "another batch is at work" in log.read_text(), "refused")
        self.assertEqual(self.asked(), "a")

    def test_nothing_goes_without_the_effort_asked_for(self):
        went = []
        real = SimpleNamespace(
            responses=SimpleNamespace(create=lambda **k: went.append(k))
        )
        notes = SimpleNamespace()
        client = SimpleNamespace(_real_client=real)
        create = live_batch.checked(client, "low", notes)._real_client.responses.create
        with self.assertRaisesRegex(RuntimeError, "effort is None, wanted low"):
            create(model="m")
        self.assertEqual(went, [])
        create(model="m", reasoning={"effort": "low"})
        self.assertEqual((len(went), notes.sent), (1, "low"))

    def test_a_live_game_keeps_all_the_game_wrote(self):
        sys.path.insert(0, str(ROOT / "docs/measurements/understudy-scripts"))
        import live_game

        run = self.out / "work/run"
        for name in ("haunt-evidence", "something-new"):
            (run / name).mkdir(parents=True)
            (run / name / "prompt.json").write_text("{}")
        (run / "curio-lane.json").write_text('{"game": "ab"}')
        (run / ".director.lock").touch()
        rows = [dict(run_id="ab"), dict(run_id="another game")]
        live_game.keep(run, self.out, SimpleNamespace(rows=lambda: rows))
        self.assertTrue((self.out / "haunt-evidence/prompt.json").exists())
        self.assertTrue((self.out / "something-new/prompt.json").exists())
        self.assertFalse((self.out / ".director.lock").exists())
        self.assertEqual((self.out / "ledger.jsonl").read_text(), '{"run_id": "ab"}\n')

    def test_every_live_script_goes_through_it(self):
        """Older ones are records of what was run. A new one has no excuse."""
        older = {
            "docs/measurements/curio-grounding-rerun/rerun.py",
            "docs/measurements/hound-free-pilot/pilot.py",
            "docs/measurements/hound-hunting/hunt_pilot.py",
            "scripts/author_smoke.py",  # one request, by hand
            "scripts/hermes_play.py",  # the game itself, for a player
        }
        live = ("hermes_bootstrap", "XaiLedger()", "_hermes_xai_builder")
        for folder in ("scripts", "docs"):
            for path in sorted((ROOT / folder).rglob("*.py")):
                name, text = str(path.relative_to(ROOT)), path.read_text()
                if name in older or not any(word in text for word in live):
                    continue
                with self.subTest(script=name):
                    self.assertIn("live_batch.start(", text)


if __name__ == "__main__":
    unittest.main()
