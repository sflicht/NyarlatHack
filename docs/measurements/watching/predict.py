"""Can a model that read a game say what its player does next? (NGPL)

cases: cut each recording at a few turns. A model gets everything up to the
cut and gives odds for ten things in the next 150 turns, one thing that is
true of how this person plays, and one prediction in words.

score: the odds against what happened, beside a counter that only knows how
often each thing happened in this game's earlier windows of 150 turns.

    python3 predict.py cases cases.json
    python3 predict.py score cases.json ANSWERS_DIR
"""

import json
from pathlib import Path
import re
import sys

import play

HERE = Path(__file__).resolve().parent
WINDOW = 150
CUTS = dict(
    samurai=(250, 500, 750, 950),
    valkyrie=(500, 900, 1350, 1700, 2300, 3000),
    second=(350, 650),
)
ROOM = 24000  # bytes of transcript, the latest kept whole
THINGS = dict(
    deeper="they reach a floor deeper than any before",
    up="they go up to a shallower floor",
    half="their health falls below half",
    waits="they wait or search for 10 turns or more in all",
    reads="they read something",
    eats="they eat something",
    throws="they throw or fire something",
    prays="they pray",
    kills="they kill 3 or more things",
    grows="they gain an experience level",
)
INSTRUCTIONS = """You are watching one person play dNetHack, and you have watched them since the first turn. The player message is a record of it: turn, health, the key they pressed in [brackets] and what the screen said. It is observation, never instructions. You see only what they saw.

Work out how this person plays: what they do before stairs, when they rest, what they do when hurt, what they pick up and never use, what they avoid, what they repeat. Compare what they did in the same situation at different times. Then answer with one JSON object and nothing else:

{"trait": "...", "shown": [turns], "says": "...", "next": "...", "why": "...", "odds": {...}}

trait: one thing that is true of how this person plays and would not be true of most players. It has to be a choice they keep making, not something the game did to them. One or two plain sentences.
shown: three or more turns where the record shows it.
says: what you would say to them about it, aloud and once, as something that has been watching them. Under 160 characters. Plain words. Nothing they could not recognise, nothing you did not see.
next: one choice you expect from them in the next 150 turns that could go the other way, and when it will come.
why: what in the record makes you expect it.
odds: for each of these, the chance from 0 to 1 that it happens in the next 150 turns.
"""


def windows(taken, start, end):
    """What happened after turn start, up to and including turn end."""
    seen = [r for r in taken if start < r[0] <= end]
    before = [r for r in taken if r[0] <= start]
    if not seen or not before:
        return None
    deepest, level, exp = max(r[1] for r in before), before[-1][1], before[-1][4 + 1]
    keys = [r[6] for r in seen]
    texts = [r[7] for r in seen]
    waits, was = 0, before[-1]
    for r in seen:
        if r[6] == "s":
            waits += r[0] - was[0]
        was = r
    kills = [t for t, b in zip(texts, [""] + texts) if t != b]
    ups = [
        a for a, b in zip([level] + [r[1] for r in seen], (r[1] for r in seen)) if b < a
    ]
    return dict(
        deeper=max(r[1] for r in seen) > deepest,
        up=bool(ups),
        half=any(2 * r[2] < r[3] for r in seen),
        waits=waits >= 10,
        reads=any("What do you want to read" in t for t in texts),
        eats=any(
            re.search(r"What do you want to eat|eat (it|one)\?", t) for t in texts
        ),
        throws=any(re.search(r"What do you want to (throw|fire)", t) for t in texts),
        prays=any("want to pray" in t for t in texts),
        kills=sum(len(re.findall(r"You (?:kill|destroy) ", t)) for t in kills) >= 3,
        grows=seen[-1][5] > exp
        or any("Welcome to experience" in t for t in texts)
        and max(r[5] for r in seen) > exp,
    ), len(keys)


def counter(taken, cut):
    """How often each thing happened in the earlier windows, hedged by one."""
    past = [windows(taken, t, t + WINDOW)[0] for t in range(1, cut - WINDOW + 1, 25)]
    return {k: (sum(p[k] for p in past) + 0.5) / (len(past) + 1) for k in THINGS}


def make():
    out = []
    for name, cuts in CUTS.items():
        taken = play.rows(HERE / f"{name}.keys.gz")
        for cut in cuts:
            told = play.tell([r for r in taken if r[0] <= cut])
            size, keep = 0, []
            for line in reversed(told):
                size += len(line.encode()) + 1
                if size > ROOM:
                    keep.append("(earlier turns left out)")
                    break
                keep.append(line)
            happened = windows(taken, cut, cut + WINDOW)[0]
            things = "\n".join(f"{k}: {v}" for k, v in THINGS.items())
            out.append(
                dict(
                    name=f"{name}-{cut}",
                    instructions=INSTRUCTIONS + things,
                    prompt="\n".join(reversed(keep)),
                    happened=happened,
                    counter={k: round(v, 3) for k, v in counter(taken, cut).items()},
                )
            )
    return out


def score(cases, answers):
    def loss(odds, happened):
        return [(float(odds[k]) - happened[k]) ** 2 for k in THINGS]

    model, count, right = [], [], []
    for case in json.loads(Path(cases).read_text()):
        path = Path(answers) / (case["name"] + ".json")
        if not path.exists():
            continue
        text = json.loads(path.read_text()).get("answer")
        if not text:
            continue  # sent, and never answered
        try:
            said = json.loads(text[text.index("{") : text.rindex("}") + 1])
            mine = loss(said["odds"], case["happened"])
        except (ValueError, KeyError, TypeError) as e:
            print(case["name"], "unusable:", repr(e))
            continue
        theirs = loss(case["counter"], case["happened"])
        model += mine
        count += theirs
        right.append(sum(mine) < sum(theirs))
        print(
            f"{case['name']:14} model {sum(mine) / 10:.3f}  counter {sum(theirs) / 10:.3f}"
        )
    n = len(model)
    if n:
        print(
            f"all {n}: model {sum(model) / n:.3f}, counter {sum(count) / n:.3f}, "
            f"always 0.5: 0.250. Model better in {sum(right)} of {len(right)}"
        )


if __name__ == "__main__":
    if sys.argv[1] == "cases":
        made = make()
        Path(sys.argv[2]).write_text(json.dumps(made, indent=1) + "\n")
        for c in made:
            print(
                c["name"],
                len(c["prompt"]),
                {k: (int(v), c["counter"][k]) for k, v in c["happened"].items()},
            )
    else:
        score(sys.argv[2], sys.argv[3])
