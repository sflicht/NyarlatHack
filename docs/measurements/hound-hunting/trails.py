"""Does changing only the route change the hound's next intended step?

Run after make install with python3 docs/measurements/hound-hunting/trails.py.
Compare both offline pursuits and every originally ready v2 pilot script. Each pair keeps
the same final two squares, hound position and internal state. Test both a
mirrored detour and 2,048 random pairs. Repeat the first input as a control.

The native function returns a proposed move. Walls, legal moves, whether
the player notices and whether the hunt is fun are outside this test.
"""

import json
import random
import sys
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

from chaos.haunt import DEFAULT_PACK  # noqa: E402
from chaos.hound_author import HoundValidator  # noqa: E402


def positions():
    for x in range(30, 41):
        for y in range(5, 16):
            if max(abs(x - 35), abs(y - 10)) >= 2:
                yield x, y


def detours():
    path = [(0, 3), (1, 3), (2, 3), (2, 2), (2, 1), (1, 1), (0, 1), (0, 0)]
    left = [(35 - x, 10 + y) for x, y in path]
    right = [(35 + x, 10 + y) for x, y in path]
    for _ in range(4):
        for point in positions():
            if point not in left and point not in right:
                for state in range(4):
                    yield point, state, left, right
        left, right = [[(45 - y, x - 25) for x, y in trail] for trail in (left, right)]


def walks():
    rng = random.Random(20261212)
    steps = [(x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y]

    def previous(point):
        x, y = point
        dx, dy = rng.choice(steps)
        return x + dx, y + dy

    def trail(end):
        path = list(end)
        while len(path) < 8:
            path.append(previous(path[-1]))
        return path[::-1]

    allowed = set(positions())
    for _ in range(2048):
        end = [(35, 10), previous((35, 10))]
        a, b = trail(end), trail(end)
        while True:
            point = rng.randint(30, 40), rng.randint(5, 15)
            if point in allowed and point not in a and point not in b:
                break
        yield point, rng.randrange(64), a, b


def measure(validator, source, cases):
    changed = 0
    for point, state, a, b in cases:
        assert a[-2:] == b[-2:]
        first, other, repeat = (
            validator._intent(source, *point, state, trail) for trail in (a, b, a)
        )
        if first is None or other is None or first != repeat:
            raise ValueError("invalid decision or failed identical-input control")
        changed += first[:2] != other[:2]
    return changed


if __name__ == "__main__":
    validator = HoundValidator(ROOT / "dnethackdir/curio-validator.so")
    jobs = HERE / "pilot/v2/jobs"
    pilots = [
        path.with_name("source.lua")
        for path in sorted(jobs.glob("*/*/receipt.json"))
        if json.loads(path.read_bytes())["outcome"] == "ready"
    ]
    cases = list(detours()), list(walks())
    print("Pairs per script", *map(len, cases))
    results = []
    for path in [DEFAULT_PACK, DEFAULT_PACK.with_name("retrace.lua"), *pilots]:
        source = path.read_bytes()
        failure = validator.validate(source)["failure"]
        if failure and (path not in pilots or failure != "lost_trail"):
            raise ValueError(f"{failure}: {path}")
        counts = [measure(validator, source, group) for group in cases]
        print(*counts, failure or "ready", path.relative_to(ROOT))
        if path in pilots:
            results.append(counts)
    print("Pilot medians", *map(median, zip(*results, strict=True)))
