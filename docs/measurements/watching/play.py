"""A key-by-key recording of a game, told as short lines (NGPL).

Each row of a recording is what an agent pressed, the top line of the screen
and the status line after it: nothing the player didn't see.
"""

import gzip
import json
from pathlib import Path
import re

STATUS = re.compile(r"Dlvl:(\d+).*?HP:(\d+)\((\d+)\).*?AC:(-?\d+).*?Exp:(\d+) T:(\d+)")
WALK = set("hjklyubnHJKLYUBN")
DULL = re.compile(
    r"Where do you want to travel|instructions type a|^You displaced|is in the way"
    r"|^\{|^There is nothing here|In what direction|^You see no objects|^#"
)


def rows(path):
    """(turn, level, hp, most, ac, exp, key, message) for each key with a status."""
    out = []
    with gzip.open(path, "rt") as f:
        for line in f:
            row = json.loads(line)
            found = STATUS.search(row.get("st") or "")
            if not found:
                continue
            level, hp, most, ac, exp, turn = map(int, found.groups())
            text = re.sub(r"--More--|\s+", " ", row.get("top") or "").strip()
            out.append((turn, level, hp, most, ac, exp, row.get("k", ""), text))
    return out


def tell(taken):
    """One line for each stretch of the same thing."""
    lines, stretch = [], None

    def close():
        nonlocal stretch
        if stretch:
            kind, first, last, hp, most, n = stretch
            span = f"T{first}" + (f"-{last}" if last != first else "")
            lines.append(f"{span} {kind} ({hp}/{most})")
            stretch = None

    was = None
    for turn, level, hp, most, ac, exp, key, text in taken:
        if was and level != was[1]:
            close()
            lines.append(
                f"T{turn} -- now on level {level}, {hp}/{most} health, AC {ac}, experience {exp}"
            )
        elif was and exp != was[5]:
            close()
            lines.append(f"T{turn} -- experience level {exp}")
        talk = text and not DULL.search(text)
        kind = (
            "walks"
            if key in WALK or key in "_.<>"
            else "waits or searches"
            if key == "s"
            else None
        )
        if kind and not talk and (not was or hp >= was[2]):
            if stretch and stretch[0] == kind:
                stretch[2:5] = [turn, hp, most]
            else:
                close()
                stretch = [kind, turn, turn, hp, most, 0]
        elif talk or (was and hp < was[2]):
            close()
            does = {"walks": "", "waits or searches": "waiting: "}.get(
                kind, f"[{key}] "
            )
            lines.append(f"T{turn} {hp}/{most} {does}{text or 'hurt'}")
        was = (turn, level, hp, most, ac, exp)
    close()
    # The same words twice in a row say nothing new, whatever key showed them.
    words = [re.sub(r"^T\S+ (\d+/\d+ )?(\[\S+\] )?", "", line) for line in lines]
    return [x for x, a, b in zip(lines, words, [None] + words) if a != b]


if __name__ == "__main__":
    import sys

    print("\n".join(tell(rows(Path(sys.argv[1])))))
