"""Can each act be won?

Few scripted heroes live to meet the second act, and none the third. So this
patches a copy of the game. The act is due at turn 20, for heroes of the level
it waits for: 3, 5 or 8. It has learned the habits heroes teach it first. They
fight it with what they start with and never drink, pray or run. "armour" adds
the protection of six donations to a priest: 3 points of armour class and 3 of
damage reduction.

    python3 -B docs/measurements/understudy/fights.py WORK ACT [armour] >> fights.jsonl
"""

from collections import Counter
import json
import multiprocessing
from pathlib import Path
import subprocess
import sys

import sweep

ROOT = Path(__file__).resolve().parents[3]
SEEDS = range(1, 13)
sweep.ROLES = dict(
    val="Valkyrie,align:neutral", bar="Barbarian,align:chaotic",
    pri="Priest,align:neutral", wiz="Wizard,align:neutral",
)  # fmt: skip
sweep.TURNS = 260
LEVELS = (3, 5, 8)
ENDS = dict(beaten="won", unmasked="won", replaced="lost")
PATCHES = (
    ("src/u_init.c", "\tu.uhp = u.uhpmax;\n\tcalc_total_maxen();\n",
     "\twhile (u.ulevel < %(level)d) pluslvl(FALSE);\n"),
    ("src/chaos_understudy.c", "    S->quiet = QUIET;\n",
     "    S->act = S->unforeseen = %(act)d - 1; S->known = %(act)d + 1; S->next = 20;\n"
     "    S->order[0] = CHAOS_BREATH; S->order[1] = CHAOS_STRIDE;\n"
     "    S->order[2] = CHAOS_BLOW; S->order[3] = CHAOS_HAND;\n"),
    ("src/chaos_understudy.c", "    chaos_witness_tick();\n",
     "    if (%(armour)d && !u.ublessed) {\n"
     "        HProtection |= FROMOUTSIDE; u.ublessed = 6; find_ac();\n    }\n"),
)  # fmt: skip


def build(work, act, armour):
    game = work / "game"
    game.mkdir(parents=True)
    files = subprocess.run(["git", "archive", "HEAD"], cwd=ROOT, check=True, stdout=-1)
    subprocess.run(["tar", "-x"], cwd=game, input=files.stdout, check=True)
    for name, old, new in PATCHES:
        path = game / name
        text = path.read_text(encoding="latin-1")
        assert text.count(old) == 1, (name, old)
        new %= dict(act=act, level=LEVELS[act - 1], armour=armour)
        path.write_text(text.replace(old, new + old), encoding="latin-1")
    subprocess.run(["make", "-j8", "install"], cwd=game, check=True, stdout=2)
    return game


def main(work, act, armour=""):
    sys.path[:0] = [str(ROOT), str(ROOT / "tests/chaos"), str(ROOT / "scripts")]
    import seed_sweep

    work = Path(work)
    sweep.ROOT = build(work, int(act), bool(armour))
    clock = seed_sweep.build_clock(work)
    jobs = [(s, n, "1", str(work), clock) for n in SEEDS for s in sweep.ROLES]
    ends = Counter()
    with multiprocessing.get_context("fork").Pool(8) as pool:
        for row in pool.imap(sweep.one, jobs):
            first = {}
            for turn, event, detail in row["story"]:
                if event == "understudy":
                    first.setdefault(detail.split(":")[0], turn)
            last = next((x for x in first if x in ENDS), None)
            end = (
                ENDS[last] if last else "neither" if "entered" in first else "never met"
            )
            row = dict(
                act=int(act), armour=bool(armour), start=row["start"], seed=row["seed"],
                end=end, turns=first[last] - first["entered"] if last else None,
                then=row["outcome"], error=row["error"],
            )  # fmt: skip
            ends[row["start"], end] += 1
            print(json.dumps(row), flush=True)
    for (hero, end), count in sorted(ends.items()):
        print(hero, end, count, file=sys.stderr)


if __name__ == "__main__":
    main(*sys.argv[1:])
