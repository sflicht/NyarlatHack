"""The hero's earlier lives, for the Understudy to remember (NGPL). Issue #170.

When a hero dies, the launcher keeps a few lines about them beside the saves:
what they were, how they died and the deeds that said most. The next game is
told the last life once, in a file of its own that a restore reads again.

They are the player's own games, and everything kept is something the game
told them. No name is kept. --no-memory neither reads nor writes any of it.
"""

import json
import os
from pathlib import Path
import tempfile

from . import witness

FILE = "earlier-lives.jsonl"  # in the game directory
TOLD = "earlier-life.json"  # in the run directory
KEEP = 20
DEEDS = 5
MAX_BYTES = 65536
_FIELDS = ("turn", "last", "times", "did", "it", "how", "text")


def life(events):
    """One finished life from its own event rows, or None if it isn't one."""
    seen, turn, died = witness.Witness(), 0, False
    for row in events:
        seen.note(row)
        turn = row.get("turn", turn)
        died = died or (row.get("event") == "death" and row.get("detail") == "died")
    if not died or not seen.hero:
        return None
    told = [n for n in seen.notes if witness.WEIGHT[n["did"]]]
    told.sort(key=lambda n: (witness.WEIGHT[n["did"]], n["last"]), reverse=True)
    return dict(v=1, hero=seen.hero, turns=turn, deeds=told[:DEEDS])


def _check(value):
    def require(ok):
        if not ok:
            raise ValueError("not an earlier life")

    require(type(value) is dict and value.keys() == {"v", "hero", "turns", "deeds"})
    require(value["v"] == 1 and type(value["turns"]) is int)
    require(type(value["deeds"]) is list and 0 < len(value["deeds"]) <= DEEDS)
    words = [value["hero"]]
    for deed in value["deeds"]:
        require(type(deed) is dict and deed.keys() == set(_FIELDS))
        require(all(type(deed[k]) is int for k in ("turn", "last", "times")))
        require(deed["did"] in witness.WEIGHT)
        words += [deed[k] for k in ("it", "how", "text")]
    require(all(type(w) is str and len(w) <= 120 and w.isascii() for w in words))
    require(all(w.isprintable() for w in words))
    return value


def _read(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        raw = f.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("earlier lives file is too large")
    return raw


def _write(path, raw):
    fd, name = tempfile.mkstemp(dir=path.parent, prefix="." + path.name + ".")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
        os.replace(name, path)
    except BaseException:
        os.unlink(name)
        raise


def _all(root):
    lives = []
    try:
        lines = _read(Path(root) / FILE).splitlines()
    except FileNotFoundError:
        return lives
    for line in lines:
        try:
            lives.append(_check(json.loads(line)))
        except ValueError:
            continue  # one bad line is one forgotten life
    return lives


def remember(root, run):
    """After a game: keep this life if it has ended."""
    rows = [
        json.loads(x) for x in (Path(run) / "events.jsonl").read_bytes().splitlines()
    ]
    ended = life(rows)
    if ended is None or not ended["deeds"]:
        return
    kept = (_all(root) + [_check(ended)])[-KEEP:]
    raw = "".join(json.dumps(x, sort_keys=True) + "\n" for x in kept)
    _write(Path(root) / FILE, raw.encode("ascii"))


def tell(root, run):
    """Before a new game: tell it the last life, if there was one."""
    lives = _all(root)
    if lives:
        _write(Path(run) / TOLD, json.dumps(lives[-1], sort_keys=True).encode("ascii"))


def told(run):
    try:
        return _check(json.loads(_read(Path(run) / TOLD)))
    except FileNotFoundError:
        return None
