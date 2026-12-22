"""One whole game with a live model writing the Understudy's acts (NGPL).

A scripted hero plays the shipped launcher under Hermes, as in
docs/playtest-kit.md. It goes on in the background (scripts/live_batch.py). It
is far quicker than a person, so it stands still while an act is being written.
Everything else is the ordinary game: the hound and curios may ask the same
model, within the ledger's limits.

    python3 live_game.py OUT_DIR ROLE SEED --model ID [--turns N] [--offline]

--offline puts a stand-in for Hermes and its model in a temporary directory,
to check the plumbing without a request.
"""

import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "tests/chaos"), str(ROOT / "scripts")]
import live_batch  # noqa: E402

from chaos.xai import XaiLedger  # noqa: E402

OPTIONS = (
    "name:Runa,role:%s,race:human,gender:female,windowtype:tty,!news,!legacy,time,"
    "!splash_screen,!perm_invent,!autopickup"
)
STAND_IN = """
import json, sys, types
SCRIPT = dict(about=1, seek=["breath", "stride"], comes="at_once", manner="stalk", says=dict(
    call="This was written by a stand-in.", enter="So was this.", right="It fits.",
    wrong="It does not.", beaten="It was only a test.", wins="It was only a test, still."))
def build(model):
    ns = types.SimpleNamespace
    def create(messages, **_):
        if "Understudy" not in messages[0]["content"]:
            raise RuntimeError("only the Understudy is under test")
        reply = ns(message=ns(content=json.dumps(SCRIPT), tool_calls=None))
        return ns(model=model, choices=[reply], usage=None)
    return ns(base_url="https://api.x.ai/v1", chat=ns(completions=ns(create=create)),
              close=lambda: None), model
module = types.ModuleType("agent.auxiliary_client")
module._build_xai_oauth_aux_client = build
sys.modules["agent"] = types.ModuleType("agent")
sys.modules["agent.auxiliary_client"] = module
"""


def keep(run, out, ledger):
    """All the game wrote, and its ledger rows. Never a list of what matters:
    the hound's and the curios' requests were lost because one left them out."""
    games = set()
    for path in sorted(run.glob("*")):
        if path.name.endswith(".lock") or (out / path.name).exists():
            continue
        (shutil.copytree if path.is_dir() else shutil.copy)(path, out / path.name)
        if path.name.endswith("-lane.json"):
            games.add(json.loads(path.read_text()).get("game"))
    if ledger is not None:
        rows = [r for r in ledger.rows() if r["run_id"] in games]
        text = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)
        (out / "ledger.jsonl").write_text(text)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out")
    p.add_argument("role")
    p.add_argument("seed", type=int)
    p.add_argument("--model", required=True)
    p.add_argument("--turns", type=int, default=2500)
    p.add_argument("--offline", action="store_true")
    args = p.parse_args(argv)
    out = Path(args.out).absolute()
    if (out / "events.jsonl").exists() or (out / "work").exists():
        raise SystemExit(f"a game was played in {out}, and it isn't played twice")
    held = live_batch.start(out, background=not args.offline)
    import gameplay_support
    import seed_sweep
    import sweep_player as player

    # In OUT, so that a game that is cut off leaves what it had there.
    scratch = out / "work"
    scratch.mkdir(mode=0o700)
    home = os.environ["HOME"]
    hermes = os.environ.get("HERMES_AGENT_DIR") or home + "/.hermes/hermes-agent"
    if args.offline:
        home, hermes = str(scratch / "home"), str(scratch / "hermes")
        Path(home).mkdir(mode=0o700)
        Path(hermes).mkdir()
        (Path(hermes) / "hermes_bootstrap.py").write_text(STAND_IN)
    execve = os.execve

    def under_hermes(path, command, env):
        # No fixed clock: a real connection needs the real time.
        env = dict(env, HOME=home, HERMES_AGENT_DIR=hermes, NYARLATHACK_UNDERSTUDY="1")
        del env["LD_PRELOAD"]
        execve(path, [path, str(ROOT / "scripts/hermes_play.py"), *command[3:]], env)

    class Patient(gameplay_support.Game):
        def read(self, initial=3.0):
            started = time.monotonic()
            lanes = "understudy-%d-lane.json"
            while self.run.exists() and time.monotonic() < started + 500:
                records = [self.run / (lanes % act) for act in (1, 2, 3)]
                texts = [r.read_text() for r in records if r.exists()]
                if not any('"requested"' in t for t in texts):
                    break
                time.sleep(1)
            return super().read(initial if self.inputs else 90.0)

    os.execve = under_hermes
    player.Game = Patient
    player.START_LAUNCHER["live"] = [
        *"--ordinary --max-runtime 86400 --author-provider xai-oauth".split(),
        *("--author-model", args.model),
        *("--curio-validator", str(ROOT / "dnethackdir/curio-validator.so")),
    ]
    player.START_OPTIONS["live"] = OPTIONS % args.role
    player.POLICIES["live"] = dict(
        player.POLICIES["baseline-v2"], max_turns=args.turns, save_restore_turn=10**9
    )
    try:
        result = player.play(
            ROOT / "dnethackdir",
            seed_sweep.build_clock(scratch),
            scratch / "game",
            args.seed,
            "live",
            "live",
            scratch / "pool",
        )
    finally:
        keep(scratch / "game/run", out, None if args.offline else XaiLedger())
    print(result["outcome"], result["error"] or "", result["final_status"])
    for line in (out / "events.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row["event"] in ("understudy", "expectation"):
            health = "{hp}/{hp_max}".format(**row["vitals"])
            print(f"  {row['turn']:5} {health:>7} {row['detail']}")
    for act in (1, 2, 3):
        lane = out / f"understudy-{act}-lane.json"
        if lane.exists():
            record = json.loads(lane.read_text())
            print(f"act {act}: {record['step']}, {record['outcome']}")
    shutil.rmtree(scratch)
    held.close()


if __name__ == "__main__":
    main()
