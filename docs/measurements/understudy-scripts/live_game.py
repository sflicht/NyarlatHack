"""One whole game with a live model writing the Understudy's acts (NGPL).

A scripted hero plays the shipped launcher under Hermes, as in
docs/playtest-kit.md. It is far quicker than a person, so it stands still
while an act is being written. Everything else is the ordinary game: the
hound and curios may ask the same model, within the ledger's limits.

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
import tempfile
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "tests/chaos"), str(ROOT / "scripts")]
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


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out")
    p.add_argument("role")
    p.add_argument("seed", type=int)
    p.add_argument("--model", required=True)
    p.add_argument("--turns", type=int, default=2500)
    p.add_argument("--offline", action="store_true")
    args = p.parse_args(argv)
    import gameplay_support
    import seed_sweep
    import sweep_player as player

    scratch = Path(tempfile.mkdtemp(prefix="live-game-"))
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
    out = Path(args.out).absolute()
    result = player.play(
        ROOT / "dnethackdir",
        seed_sweep.build_clock(scratch),
        scratch / "game",
        args.seed,
        "live",
        "live",
        scratch / "pool",
    )
    run = scratch / "game/run"
    out.mkdir(parents=True, mode=0o700)
    for name in ("events.jsonl", "whispers.jsonl", "reveal.json", "director.log"):
        if (run / name).exists():
            shutil.copy(run / name, out / name)
    # The acts, and what the hound and the curios asked for beside them.
    for pattern in ("understudy-*.*", "*-lane.json", "*evidence*"):
        for path in run.glob(pattern):
            if not (out / path.name).exists():
                copy = shutil.copytree if path.is_dir() else shutil.copy
                copy(path, out / path.name)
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


if __name__ == "__main__":
    main()
