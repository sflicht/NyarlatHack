"""Seed + keys + whispers.jsonl must give the same Understudy game again.

A scripted player plays with the live director. Then the same keys go to the
same build with no director at all, only the recorded whisper log, each entry
published ahead for its own safe point. Every event the engine wrote must
match. Two things that only reflect the live director's mailbox are left out:
refused requests, which are not in the whisper log and change nothing, and
the request counter they advance.

    python3 -B docs/evidence/understudy/replay.py WORK SEED...
"""

import json
import os
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "tests/chaos"), str(ROOT / "scripts")]
os.environ["NYARLATHACK_UNDERSTUDY"] = "1"

import seed_sweep  # noqa: E402
import sweep_player as player  # noqa: E402
from gameplay_support import Game  # noqa: E402

ROLES = ("Valkyrie", "Samurai", "Priest", "Barbarian")
POLICY = dict(player.POLICIES["baseline-v2"], max_turns=1000, save_restore_turn=10**9)


def told(run):
    rows = []
    for line in (run / "events.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row["event"] == "ack" and row["status"] == "rejected":
            continue
        del row["seq"], row["last_id"]
        row.pop("id", None)
        rows.append(row)
    return rows


def replay(live, clock, root, options):
    wanted = [json.loads(x) for x in (live / "run/whispers.jsonl").open()]
    keys = [bytes.fromhex(k) for k in json.loads((live / "inputs.json").read_text())]
    game = Game(ROOT / "dnethackdir", clock, ordinary=True, root=root)
    shutil.copy(ROOT / "chaos/packs/footsteps.lua", game.run / "haunting.lua")
    (game.run / "haunting.lua").chmod(0o600)
    for script in (live / "run").glob("understudy-?.txt"):
        shutil.copy(script, game.run / script.name)  # keeps its private mode

    def publish():
        rows = game.events()
        last, safe = (rows[-1]["last_id"], rows[-1]["safe"]) if rows else (0, 0)
        for row in wanted:
            if row["id"] > last and row["at"] > safe:
                fields = "v id mutation value duration telegraph at".split()
                path = game.run / "whisper.tmp"
                path.write_text(json.dumps({k: row[k] for k in fields}))
                path.chmod(0o600)
                path.replace(game.run / "whisper.json")
                return

    module, options = player._with_options(options, "v")
    module.OPTIONS, saved = options, module.OPTIONS
    try:
        publish()
        game.start()
        for key in keys[len(game.inputs) :]:
            publish()
            game.send(key.decode())
    except OSError:
        pass  # the game has ended; the rest of the keys only closed windows
    finally:
        module.OPTIONS = saved
        game.close()
    return told(game.run)


def main(work, seeds):
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    clock = seed_sweep.build_clock(work)
    player.POLICIES["v"] = POLICY
    same = True
    for seed in seeds:
        role = ROLES[seed % len(ROLES)]
        player.START_LAUNCHER["v"] = (
            "--ordinary --no-next-use --max-runtime 86400".split()
        )
        player.START_OPTIONS["v"] = options = (
            f"name:Runa,role:{role},race:human,gender:female,pettype:none,"
            "windowtype:tty,!news,!legacy,time,!splash_screen,!perm_invent,!autopickup"
        )
        live = work / f"live-{seed}"
        player.play(ROOT / "dnethackdir", clock, live, seed, "v", "v", work / "pool")
        first = told(live / "run")
        second = replay(live, clock, work / f"replay-{seed}", options)
        n = min(len(first), len(second))
        at = next((i for i in range(n) if first[i] != second[i]), n)
        ok = at == len(first) == len(second)
        same &= ok
        asked = [r for r in first if r["event"] == "ack" and r["status"] == "accepted"]
        said = [r["detail"] for r in first if r["event"] == "expectation"]
        came = [r["detail"] for r in first if r["event"] == "understudy"]
        print(
            f"seed {seed} {role}: {'same' if ok else f'DIFFERS at {at}'},"
            f" {len(first)} events, turn {first[-1]['turn']}, {len(asked)} whispers,"
            f" {len(said)} expectation and {len(came)} understudy events",
            flush=True,
        )
        if not ok:
            print("  live  ", first[at : at + 1], "\n  replay", second[at : at + 1])
    return not same


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], [int(s) for s in sys.argv[2:]]))
