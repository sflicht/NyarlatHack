# When five steps mean different things

In dungeon 53 the scripted player sent the same first 19 inputs. The hound
appeared on turn 4 in both games. Each game recorded five visible moves.
With the original hound the player died on turn 18. With the variant the
player reached the turn 100 cutoff with 11 of 13 health.

The first split is visible on turn 9. After the player stepped back onto
a footprint, the original hound went northeast. The variant aimed east
and stayed put. The stairs were in its way. The scripts requested those
two directions when given the last eight visible positions. The engine
[only lets a hound step on plain floor or corridor](../../../src/chaos_haunt.c).

## 100 paired starts on 12 December 2026

| Ordinary Bard, same starting seed | Footsteps | Retrace |
| --- | ---: | ---: |
| Hound admitted | 84 | 82 |
| At least one visible step | 74 | 71 |
| Visible steps in total | 270 | 262 |
| Player deaths from any cause | 2 | 1 |

The inputs diverged in 28 pairs. The visible step count was identical
in 90 pairs, including 13 where final health differed. Dungeon 53 was
the only pair in which survival differed. I picked it to show why a
step count can miss a consequence. These runs give no human preference
data. Keep Footsteps as the default.

I repeated all 200 games with the order within each pair reversed. All
200 matched on inputs, events, score log, reveal and terminal bytes
after dropping the first line, which names the run directory. Both runs
had the same 190 trial reports and 10 games without a trial. No harness
errors or director sync timeouts. No live author.

## Reproduce

Build with `make install CHAOS=1`. Run from the repository root. This
version uses one worker. For a quick check change the range to `[53]`.

```python
import json
import tempfile
from pathlib import Path
from scripts import seed_sweep as sweep

player = sweep.sweep_player
player.POLICIES["baseline-v2"]["max_turns"] = 100
start = "bard-default-path"
with tempfile.TemporaryDirectory() as work:
    clock = sweep.build_clock(work)
    for seed in range(1, 101):
        packs = ["footsteps", "retrace"]
        if seed % 2 == 0:
            packs.reverse()
        for name in packs:
            pack = Path("chaos/packs", name + ".lua").resolve()
            player.START_LAUNCHER[start] = [
                "--ordinary", "--max-runtime", "86400", "--haunt", str(pack)
            ]
            folder = Path(work) / name
            folder.mkdir(exist_ok=True)
            game = sweep.one((start, seed, "baseline-v2", folder, clock,
                              Path("dnethackdir").resolve()))
            assert not game["error"] and not game["sync_timeouts"]
            root = folder / f"{start}-{seed:05d}"
            inputs = json.loads((root / "inputs.json").read_bytes())
            score = (root / "game/xlogfile").read_text().strip()
            print(seed, name, game["outcome"], game["funnel"]["haunt"],
                  game["funnel"]["haunt_steps"], score, inputs)
```
