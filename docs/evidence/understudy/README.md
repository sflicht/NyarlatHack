# The Understudy

Tier A: it adds saved state, spawns a monster, spends time and draws from the
game's RNG. [What it is and why](../../proposals/the-understudy.md) ·
[How often it happens](../../measurements/understudy/README.md) · Issue #262.

| Claim | Check |
| --- | --- |
| The rules hold: numbers, refusals, three acts, forgetting, following, waiting, lapsing, saved bounds | `tests/chaos/understudy.c`, compiled with the real `src/chaos_understudy.c` and a stub world |
| Same keys and requests, same game | `test_understudy.py` plays to the first entrance twice on the shipped binary. The event files are identical byte for byte |
| Keys and `whispers.jsonl` alone reproduce a live game | [`replay.py`](replay.py), below |
| A script can only do what is on the menu, and no line can pass for the game's own voice | `script.c` against the real `src/chaos_script.c`: 28 refused files. `test_understudy_writer.py` sends every hand-written act through the same reader |
| The engine takes up the bytes it checked, once, and keeps them in the save | `understudy.c`, and the bounds checked on restore |
| It sees only what the player was shown | `witness.c`: the unseen, the hallucinated, unidentified things, typed names and the shadow trial |
| A model gets one request an act, and a bad, late or missing answer costs nothing | `test_understudy_writer.py`, with a fake transport |
| It remembers a finished life, forgets the rest, and never costs a game | `test_understudy_writer.py`: two games through the real launcher, a damaged file, a symlink and `--no-memory` |
| It survives a save | The same test saves after the call and restores. The strip reads the same and the double still comes |
| Unasked, it changes nothing | The same keys with it on and off, no request: same events (apart from its own `habits`, `witnessed` and `lull` rows), same screen |
| Off is stock | `CHAOS=0` builds without warnings and excludes the file. The [hook inventory](../../upstream-chaos-hooks.md) lists every upstream line |
| A damaged save is refused | `test_restore_safety.py` and the bounds in the C test |
| A pet never fights it, nor it a pet | `test_haunt_room.py`: 40 rounds of the game's own pet and monster turns, with none by either side. Same test as the hound's |
| It takes a kill by the game's own rules, and only what the hero could have had | `test_haunt_room.py`: dressed as a priestess it kills a jackal with the engine's own blows, the hero gets no experience, and 20 blows on it bring no magic missiles. An ordinary priestess answers them. The C test covers when it steps in, chases, gives up and is struck |
| It leaves no bones | The C test: the double is gone when the hero dies |

## Replay from the whisper log

A scripted hero plays with the live offline director. The same keys then go to
a fresh game with no director, only the script files and the recorded whispers,
each published ahead for its own safe point.

```text
seed 1 Samurai: same, 228 events, turn 891, 7 whispers, 6 expectation and 12 understudy events
seed 2 Priest: same, 237 events, turn 804, 7 whispers, 7 expectation and 9 understudy events
seed 3 Barbarian: same, 136 events, turn 632, 5 whispers, 5 expectation and 3 understudy events
seed 4 Valkyrie: same, 204 events, turn 1000, 6 whispers, 8 expectation and 5 understudy events
seed 5 Samurai: same, 152 events, turn 1008, 6 whispers, 7 expectation and 4 understudy events
seed 6 Priest: same, 143 events, turn 648, 4 whispers, 4 expectation and 3 understudy events
seed 7 Barbarian: same, 286 events, turn 1006, 8 whispers, 10 expectation and 11 understudy events
seed 8 Valkyrie: same, 226 events, turn 1010, 7 whispers, 8 expectation and 9 understudy events
```

Refused requests are left out of the comparison, with the request counter they
advance. They are not in the whisper log and change nothing in the game.

```sh
python3 -B docs/evidence/understudy/replay.py WORK 1 2 3 4 5 6 7 8
```

## Limits

- Saves from earlier builds are refused, as for every change to saved state.
- The live director runs on the wall clock, so two live games with one seed can
  differ. The whisper log is what makes a game repeatable.
- Scripted heroes and one agent's games are not evidence of what people feel.
