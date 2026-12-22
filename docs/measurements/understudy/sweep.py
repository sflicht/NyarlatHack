"""How often does the Understudy speak, learn, come and win?

Scripted heroes play whole games through the ordinary launcher with the live
offline director, once with the Understudy and once without. They know nothing
about it: they never dodge an expectation, prepare or run. So these are rates
for a hero who ignores the Chaos, not for a player. The director runs on the
wall clock, so a repeat of the sweep gives similar numbers, not equal ones.

    python3 -B docs/measurements/understudy/sweep.py run WORK FIRST LAST > games.jsonl
    python3 docs/measurements/understudy/sweep.py report games.jsonl
"""

from collections import Counter
import json
import multiprocessing
import os
from pathlib import Path
import re
import shutil
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[3]
TURNS = 2500
ROLES = dict(
    val="Valkyrie,align:neutral", sam="Samurai,align:lawful",
    wiz="Wizard,align:neutral", pri="Priest,align:neutral",
)  # fmt: skip
OPTIONS = (
    "name:Runa,role:%s,race:human,gender:female,windowtype:tty,!news,!legacy,time,"
    "!splash_screen,!perm_invent,!autopickup"
)


def one(job):
    import sweep_player as player
    from gameplay_support import Game

    start, seed, arm, work, clock = job
    os.environ["NYARLATHACK_UNDERSTUDY"] = arm
    quit_game = Game.quit
    if not getattr(Game, "settles", False):

        def settled(game):  # a message or a stall can be waiting when it gives up
            for _ in range(3):
                if b"[yn]" not in game.more(game.send("\x1b")):
                    break
            game.more(game.send("\x1b"))
            return quit_game(game)

        Game.quit, Game.settles = settled, True
    player.START_LAUNCHER[start] = ["--ordinary", "--max-runtime", "86400"]
    player.START_OPTIONS[start] = OPTIONS % ROLES[start]
    policy = dict(player.POLICIES["baseline-v2"], save_restore_turn=10**9)
    player.POLICIES["sweep"] = dict(policy, max_turns=TURNS, max_dlvl=9)
    root = Path(work) / f"{start}-{seed}-{arm}"
    pool = Path(work) / f".pool-{os.getpid()}"
    result = player.play(ROOT / "dnethackdir", clock, root, seed, start, "sweep", pool)
    rows = [json.loads(x) for x in (root / "run/events.jsonl").open()]
    death = ""
    if result["outcome"].startswith("died"):
        ended = (root / "game/xlogfile").read_text().splitlines()[-1]
        death = re.search(r"death=([^:\t]*)", ended)[1]
    story = [
        (r["turn"], r["event"], r["detail"])
        for r in rows
        if r["event"] in ("expectation", "understudy")
        or r["detail"].startswith("market:")
    ]
    shutil.rmtree(root)
    return dict(
        start=start, seed=seed, understudy=arm == "1", outcome=result["outcome"],
        error=result["error"], turn=rows[-1]["turn"], death=death, story=story,
    )  # fmt: skip


def run(work, first, last):
    sys.path[:0] = [str(ROOT), str(ROOT / "tests/chaos"), str(ROOT / "scripts")]
    import seed_sweep

    Path(work).mkdir(parents=True, exist_ok=True)
    clock = seed_sweep.build_clock(work)
    seeds = range(int(first), int(last) + 1)
    jobs = [(s, n, arm, work, clock) for n in seeds for s in ROLES for arm in "10"]
    with multiprocessing.get_context("fork").Pool(3 * os.cpu_count()) as pool:
        for row in pool.imap(one, jobs):
            print(json.dumps(row), flush=True)


def report(path):
    games = [json.loads(x) for x in open(path)]
    for arm in (False, True):
        mine = [g for g in games if g["understudy"] == arm]
        dead = [g for g in mine if g["outcome"] == "died"]
        print(
            f"{'with' if arm else 'without'} the Understudy: {len(mine)} games,"
            f" {len(dead)} died before turn {TURNS},"
            f" {sum('called Runa' in g['death'] for g in dead)} killed by it,"
            f" {sum(bool(g['error']) for g in mine)} harness errors,"
            f" median last turn {median(g['turn'] for g in mine):.0f}"
        )
    mine = [g for g in games if g["understudy"]]
    said = Counter()
    first = {}
    for g in mine:
        seen = set()
        for turn, event, detail in g["story"]:
            word = detail.split(":")[1] if event == "expectation" else detail
            said[event, detail.split(":")[0], word] += 1
            if event == "expectation":
                said[word] += 1
            elif event == "understudy":
                word = detail.split(":")[0]
                said[word] += 1
            else:
                word = "market"
                said[word] += 1
            if word not in seen:
                seen.add(word)
                first.setdefault(word, []).append(turn)
    print(f"\n{'':12}{'total':>7}{'games':>7}{'first turn (median)':>22}")
    for word in (
        "expects right wrong glimpsed called entered escaped beaten unmasked replaced"
        " unforeseen heard poaching poached lapsed market"
    ).split():
        turns = first.get(word, [])
        when = f"{median(turns):.0f}" if turns else "-"
        print(f"{word:12}{said[word]:7}{len(turns):7}{when:>22}")
    gaps = []
    for g in mine:
        turns = [1] + [t for t, _, d in g["story"] if not d.startswith("script")]
        gaps += [b - a for a, b in zip(turns, turns[1:] + [g["turn"]])]
    for least in (150, 300):
        share = sum(x for x in gaps if x > least) / sum(gaps)
        print(f"\nin silences of over {least} turns: {share:.0%}", end="")
    print(f", the longest {max(gaps)}")
    print(f"\n{'habit':12}{'expected':>9}{'right':>7}{'wrong':>7}")
    for habit in "hand stride blow breath voice retreat".split():
        row = [said["expectation", habit, w] for w in ("expects", "right", "wrong")]
        print(f"{habit:12}{row[0]:9}{row[1]:7}{row[2]:7}")


if __name__ == "__main__":
    dict(run=run, report=report)[sys.argv[1]](*sys.argv[2:])
