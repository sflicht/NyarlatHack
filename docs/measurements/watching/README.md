# Can the Chaos really watch someone play?

Tier B experiment, 22 December 2026.

Sam, 2026-12-22: "Are you sure these predictions will be fun rather than boring
and spammy? Is an actual LLM thinking about the players play or is this just a
slightly randomized script using an llm for non determinism".

For predictions it is mostly a script. The wording is fixed and the number comes
from a rate. In the two [live games](../understudy-scripts/README.md#two-whole-games)
the model had asked for the habit in 4 of 9. So before building more of them:
can a model that has watched a game say anything true about its player?

## What it is shown

The game's own event log is too thin to read. It has kills, doors and floors,
but not what was in view, what was fled from or what was picked up. So this uses
three recordings of what an agent pressed and what the screen said back:

| Recording | Turns | Who chose |
| --- | ---: | --- |
| `samurai` | 1,184 | an agent, every key |
| `valkyrie` | 3,222 | the same agent, with a script for most of the walking |
| `second` | 889 | the same, another game |

[`play.py`](play.py) tells a recording as short lines. [`predict.py`](predict.py)
cuts them at twelve turns. At each the model gives the odds of ten things in the
next 150 turns, one thing that is true of how this person plays, what it would
say to them, and one prediction in words.

## What would count

Written before any answer was seen.

1. **Odds.** Its mean squared error is at least a tenth lower than a counter's
   that only knows how often each thing happened earlier in the same game.
2. **Insight.** Of twelve traits, at least eight are true when checked against
   the recording, and at least six of those are a choice this player makes that
   neither a counter nor a guess about any player would have given.
3. **Predictions in words.** At least half of those that can be judged come true.

If it fails the first two, the predictions in the game should be cut back, not
dressed up.

One agent played all three, and its own notes on why are not in the recordings.
That is not a person.
