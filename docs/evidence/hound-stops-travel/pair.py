"""One seeded opening, one build: walk forward, then travel back over the prints.

room  travel to the far side of the start room and back until a hunt starts
door  walk into the next larger room, then travel back to the start square

Prints one JSON line. See README.md for the command.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "tests/chaos")]
from gameplay_support import Game  # noqa: E402
from haunt_explorer import Player  # noqa: E402


def travel(game, player, to):
    x, y = player.me()
    game.send("_")
    for key in ("l" if to[0] > x else "h") * abs(to[0] - x):
        game.send(key)
    for key in ("j" if to[1] > y else "k") * abs(to[1] - y):
        game.send(key)
    game.more(game.send("."))
    player.sync()


def reach(player, distance):
    """The room square nearest to the given number of steps away."""
    x, y = player.me()

    def steps(q):
        return max(abs(q[0] - x), abs(q[1] - y))

    room = player.room((x, y)) | {(x, y)}
    return min(room, key=lambda q: (abs(steps(q) - distance), q))


def main():
    route, seed, build, source, clock = sys.argv[1:]
    os.environ["NYARLATHACK_SWEEP_SEED"] = seed
    work = Path(tempfile.mkdtemp(prefix=f"hound-{route}-{seed}-{build}-"))
    options = ["--ordinary", "--no-next-use", "--max-runtime", "60"]
    game = Game(
        source,
        clock,
        root=work,
        ordinary=True,
        launcher_fresh=True,
        launcher_options=options,
    )
    out = dict(route=route, seed=int(seed), build=build)

    def hunts():
        return [e for e in game.events() if e["detail"] == "accepted"]

    try:
        game.start()
        player = Player(game)
        home = player.me()
        if route == "door":
            player.leave(limit=120)
            travel(game, player, reach(player, 4))
        for _ in range(8):
            if hunts() or (route == "door" and player.me() == home):
                break
            travel(game, player, home if route == "door" else reach(player, 99))
        hunt = hunts()
        events = (game.run / "events.jsonl").read_bytes()
        out["events"] = hashlib.sha256(events).hexdigest()[:16]
        out["hound"] = bool(hunt)
        if hunt:
            turn = int(re.search(r"T:(\d+)", player.screen.text())[1])
            out["ran_on"] = turn - hunt[0]["turn"]
            names = [player.farlook(d) for d in player.find("d")]
            out["in_view"] = any("echo hound" in n for n in names)
    except AssertionError as error:
        # The walker found no way out of the start room without doubling back.
        out["skipped"] = str(error).split("\n")[0][:60]
    finally:
        game.close()
        shutil.rmtree(work, ignore_errors=True)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
