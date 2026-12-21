"""Summarise runs.jsonl: overruns, first look, exact repeat and the no-hound control."""

import json
from pathlib import Path

runs = {}
for line in (Path(__file__).parent / "runs.jsonl").read_text().splitlines():
    r = json.loads(line)
    runs[r["route"], r["seed"], r["build"]] = r
for route in ("room", "door"):
    seeds = sorted({s for (a, s, _) in runs if a == route})
    rows = [[runs[route, s, b] for b in ("old", "new", "repeat")] for s in seeds]
    skipped = [r for r in rows if any("skipped" in x for x in r)]
    rows = [r for r in rows if r not in skipped]
    hunted = [r for r in rows if r[0]["hound"] or r[1]["hound"]]
    quiet = [r for r in rows if r not in hunted]
    print(f"{route}: seeds {len(seeds)}, skipped {len(skipped)}")
    print(
        "  exact repeat",
        sum(n == {**p, "build": "new"} for _, n, p in rows),
        "of",
        len(rows),
    )
    print(
        "  no hound, same events old and new",
        sum(o["events"] == n["events"] for o, n, _ in quiet),
        "of",
        len(quiet),
    )
    for i, build in enumerate(("old", "new")):
        got = [r[i] for r in hunted if r[i]["hound"]]
        late = sorted(x["ran_on"] for x in got)
        print(
            f"  {build}: hounds {len(got)}, in view at the next look {sum(x['in_view'] for x in got)}, turns run on {late}"
        )
