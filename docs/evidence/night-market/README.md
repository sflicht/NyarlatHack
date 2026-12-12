# Night Market and browser recovery

12 December 2026 · Tier A · [Selection measurements](../../measurements/night-market/README.md)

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
