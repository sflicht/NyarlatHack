# The echo hound's warning stops travel

Tier A. The same keys can now play out differently, so this carries matched
controls and an exact repeat.

**Problem.** The hound is admitted when a player doubles back, which is mostly
what `_` travel (a tap-and-hold in the browser) does on the way out of a dead
end. Nothing stopped the journey, so it ran on past "Something has learned the
rhythm of your footsteps." and the hound could be out of sight before the next
look at the map. The reveal still said "you saw it follow your trail".

**Change.** `chaos_haunt_tick()` calls `nomul(0, NULL)`, the game's own way to
stop a multi-turn move, just before the warning. No RNG, saved field, event or
budget change.

## Paired openings

Baseline `caa5b7112` against this change, same seeds and keys. `room` travels
back and forth across the start room, 40 seeds. `door` walks into the next
larger room and travels back to the start square, 100 seeds. In 69 of those the
walker found no such room and they are skipped.

| Route | Build | Hounds | Ran on more than 1 turn | In view at the next look |
| --- | --- | ---: | ---: | ---: |
| room | baseline | 17 | 13 | 17 |
| room | changed | 17 | 0 | 17 |
| door | baseline | 14 | 12 | 9 |
| door | changed | 14 | 1 | 13 |

- **Exact repeat:** the changed build, run twice, wrote identical events in 71 of
  71 games.
- **No-hound control:** in all 40 games without a hound, both builds wrote
  identical events.
- **Linked engine:** `haunt_lifecycle.c` puts the player mid-travel in every
  admission case. It requires a stop when the warning shows and no change
  otherwise. It fails without the fix.
- **Save and restore:** covered by the existing mid-haunt restore test. There is
  no new state.

**The one that ran on** (door, seed 74): `_` queues the walk as a second internal
command. The warning fell between the two, before there was any movement to
stop. The queue is private to upstream's `cmd.c`, and this stays a known limit.

## Reproduce

Build each revision, keep both `dnethackdir` directories, then from the root:

```sh
e=docs/evidence/hound-stops-travel
cc -shared -fPIC tests/chaos/sweep_clock.c -ldl -o clock.so
python3 -B $e/pair.py door 74 new dnethackdir "$PWD/clock.so"
python3 $e/summary.py
```

`runs.jsonl` holds every game, with `repeat` for the second run of the changed
build. [Summary](summary.txt).
