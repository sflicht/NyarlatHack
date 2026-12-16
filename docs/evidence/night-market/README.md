# Night Market and browser recovery

12 December 2026 · Tier A · [Selection measurements](../../measurements/night-market/README.md)

Later change: on 15 December 2026 the child's refund was cut from 8 to 4
Sanity, offered at 96 Sanity or less (Sam: "Cut the refund to 4"). The
figures below describe the 12 December build.

The standalone browser edition (dreams, the Echoes panel, browser recovery)
is not part of this repository's main line yet: its build lives outside
the repository. Its checks below are kept as a record.

## What happens to a character

The director spends two points to offer a trade. The player pays only
after accepting. C uses ordinary dNetHack properties for the benefits.
The market uses no saved timer slot. First reaching depths 10, 14 and
then every four through 46 earns three more points each. The lifetime
ceiling rises from 12 to 42. The per-depth limit stays at three.

A dwarf Valkyrie declined offers on turns 231 and 1,133, bought automatic
searching on turn 3,244 and displacement on 5,141. On the way back from
depth 18, while hallucinating on depth 17, she accepted the child's
offer. The transcript at turn 5,875 reads

> The stalls are shuttered. A child holds out your voice.
> Regain 8 Sanity and alert the monsters on this floor? [yn] (n)
> You hear your own voice calling out where you stand.

Sanity went from 89 to 97. The host stopped this process after the
trade. In the continuation from a turn 5,787 save the same offer came
during a prayer on turn 6,227. These are two continuations of one run.

A separate half-dragon Barbarian bargained for the hound, found Hound's
Heel, played all three notes (−1, +2, −1), bought searching at turn 3,528
and died changing armour on turn 3,761. Neither trace proves ascension.

## Checks and limits

- The C harness exercises prices, timers, unavailable trades, healing,
  collection and refusals. The protocol tests cover depth credit, saved
  pacing and upper bounds. The engine and a separately built stock game
  matched in the inactive and empty-mailbox controls. All 15 gameplay
  and state comparisons passed, including deterministic hunger replay.
  That comparison preceded the inventory text spacing fix.
- With a test host replacing the opening omen, each of seven stalls received
  both answers on each engine. Inspecting the journal after save and
  restore showed one admission and one result per game. Changes were −4
  for purchases, +8 for the child and zero for all refusals. This forces
  the opportunity. It does not measure encounter frequency.
- The standalone worker reproduced the turn 831 cobbler offer after a
  manual save and an interruption. The dream accepted a different choice.
  Death, waking, saving and the 64-turn limit left the original data alone.
  The worker tests used a simulated browser store. Real Chrome also
  recovered after reload. An older browser Archeologist save restored
  and saved again. No physical phone or cross-device recovery was tested.
- Both browser engines started and reopened a saved game for each of the
  22 roles as human, plus Quick Start and Random Character. A save also
  crossed from the fast engine to the compatibility engine and back.
  Closing the high boots description restored the original tile array on
  both. Before the fix, encyclopedia text remained over the map.
- A broader native run encountered storage limits and mismatched historical
  fixtures. The targeted reruns do not certify the entire pinned Linux
  suite, bones compatibility or an unassisted win.

From a built checkout, run the following focused checks. For the separate
stock and historic binaries see [quality control](../../quality-control.md).

```sh
PYTHONPATH=.:tests/chaos NYARLATHACK_GAME_TESTS=1 python3 -m unittest test_engine test_protocol test_adaptive test_reveal
node --test tests/chaos/browser_*.mjs
```

## The final altar

The ordinary Valkyrie continued past the child, reached depth 25 and
removed her blindfold on turn 8,144. Both browser engines loaded the
same playtest save with 107/132 HP, experience level 14, 96 Sanity and
18 points spent. Both saved it separately from an unrelated character.
A copy continued to depth 26. A minotaur killed her on turn 8,736 for
183,676 points. Her final 12 admissions included seven offers, one omen
and four timed rules. The eight confirmed deliveries exclude the four
rules because there is no record of how often a door resisted.

For the ending only, a scratch host enabled wizard mode. Level teleport
and a wished-for altar let the test reach the real offering code. The
browser worker reproduced the same 50 inputs in each engine. It saved on
the Astral Plane, resumed, quit, then reopened the recorded ending. From
the identical restored Astral screen, offering the real Amulet at an
aligned altar earned Counterfeit ascension. Offering at the wrong altar,
quitting and trying to save did not. Dream workers made zero writes to
the simulated browser store. This tests the ending in isolation. It
does not establish a normal victory, a 64-turn completion rate or
physical phone compatibility. The deployed player has no wizard shortcut.

## A dream during play

The worker records the spent dream at the last verified prompt before
it accepts a dream input. It reuses the running engine. On waking it
discards that engine and reopens the original prompt. A list of at most
64 positions, a market answer and an ascension turn can cross back.
No dream input, loot, change in Sanity or score crosses back.

Both WebAssembly builds ran 33 worker checks each in Node with a simulated
browser store. The checks included manual saves, reloading mid-dream,
death, expiry, an interrupted clock, a previous build's save and replay
after death. The restored engine screens matched their originals.

1. On turn 831 Rook accepted 40 turns of speed. Sanity fell from 98 to
   94. Waking restored the unanswered offer at 98. Rook declined and
   still had 98 on turn 832.
2. Hilda stepped east on turn 8,144. After waking she searched instead.
   On turn 8,145 her cursor was at (39, 12). The display projected her
   discarded step at (40, 12). The engine frame was unchanged.
3. In the controlled Astral fixture, the engine recorded waking and
   dream ascensions on turns 1 and 2, 1 and 1, then 2 and 1. A wrong
   altar gave no dream win. An ordinary continuation of Hilda's save
   ended on depth 27 on turn 8,703, killed by a mirkwood spider.

Two controlled Madman runs at 9 Sanity produced 16 display effects in
210 command screens. Only one changed a line of text. Two Troubadour
controls at 50 Sanity produced none in 210. These are observations on
short walks with different characters, not estimates for a campaign.
The tests cover rendering decisions and input routing. The preview
browser crashed before visual inspection. No physical phone was tested.
