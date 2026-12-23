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

## Result

| | Low effort | High effort |
| --- | --- | --- |
| Odds against the counter | 0.151 to 0.149: **no better** | 0.141 to 0.159 on ten cases, too few to say |
| Traits that are true | 11 of 12 | 9 of 10 |
| Predictions in words that came true | 6 of 8 that can be judged | 7 of 8 |
| Median time | 22 seconds | 229 seconds |

**It can't forecast better than counting. It can say who it has been watching.**
The first test failed, the second and third passed.

At turn 950 it told the Samurai:

> You pocketed the banana, both molds, the egg, and the lizard, then prayed when
> you went weak instead of eating any of it.

All of that happened, over 860 turns. At 750 it had said they would go on not
eating, and at 788 they prayed. To the Valkyrie, who was putting off the next
floor:

> You have stood on those downstairs stairs three times and walked off every time.

It said they would do so again the next time they reached them. They did.

No counter could have said either. But they are not predictions with a number.
They are something it noticed, said once.

Checked by the agent that played the games, against the recordings:

- **The false one**, at low effort, says two scrolls were read the turn they were
  picked up. One was carried for 80 turns. At high effort one trait reads bad
  aim as not caring about being hit.
- **It repeats itself.** Twelve answers hold about six different ideas. Asked
  often, it would say the same thing often.
- **Some of it is a quirk of this player.** Four of the Valkyrie's answers are
  about swinging at empty air for hundreds of turns. That happened. The agent
  passed time that way so as not to teach the double patience. A person wouldn't.
- **Many of the predictions were safe.** "They will take the next stairs" is
  right most of the time.

## Does the route take an effort setting?

Yes. xAI answered HTTP 200 and every final event named the effort that was asked
for. The game sends no setting, so it gets xAI's documented default, `high`.

Hermes does not drop the setting on this path. `_build_xai_oauth_aux_client`
returns a `CodexAuxiliaryClient`, which speaks the Responses API and turns
`extra_body={"reasoning": {"effort": "low"}}` into
`"reasoning": {"effort": "low", "summary": "auto"}`. The check that lists
`grok-4.7` as unable (`grok_supports_reasoning_effort`) is used by the main agent
transport, not here, so nothing had to be overridden. A top-level
`reasoning_effort` (`--via top`) is dropped without a word; `ask.py` now refuses
to send when the setting is missing from the outgoing request.

Hermes also drops the reasoning token count. `ask.py` keeps it, with the model
and effort xAI reports, under `reported`. The ledger rows do not have it.

The four act prompts, the same bytes as in the live games (equal prompt hashes):

| act | no setting: s | tokens | low: s | tokens | of them reasoning |
|---|---:|---:|---:|---:|---:|
| samurai-21 act 1 | 162.2 | 11776 | 39.1 | 2177 | 2063 |
| samurai-21 act 2 | 183.4 | 11157 | 72.6 | 4034 | 3924 |
| wizard-21 act 1 | 211.5 | 14313 | 38.6 | 2504 | 2401 |
| wizard-21 act 2 | 167.0 | 12584 | 42.6 | 2836 | 2734 |
| mean | 181.0 | 12458 | 48.2 | 2888 | 2781 |

Low took about a quarter of the time and of the tokens. This is one request per
prompt and setting, sent up to four at a time.

The acts it wrote are in [`acts-low`](acts-low). All four are valid. Two of them,
beside what the same prompts gave in the live games:

| | High | Low |
| --- | --- | --- |
| The dog, calling | You left the little dog. I heard it after you were gone. | The little dog is still sitting where you left it. |
| The dog, entering | I called from your side. It would not come to me. | I scratched its ear, then I came to find you. |
| The kitten, beaten | It is still where you left it. | You can leave me too. I already stayed. |
| The kitten, winning | I have time for it now. | The kitten will think you came back. |

They are no worse, so the game asks for low effort when it writes an act. The
hound's and the curios' requests are programs, which this didn't test. They still
send no setting.

## The odds in full

Mean squared error of ten odds a case. Lower is better.

| case | low | high | counter | low: s | tokens | high: s | tokens |
|---|---:|---:|---:|---:|---:|---:|---:|
| samurai-250 | 0.131 | 0.127 | 0.194 | 15.8 | 1021 | 223.6 | 16550 |
| samurai-500 | 0.147 | 0.127 | 0.045 | 33.5 | 1741 | 435.8 | 20882 |
| samurai-750 | 0.266 | 0.254 | 0.188 | 21.3 | 1260 | 320.0 | 19792 |
| samurai-950 | 0.205 | 0.192 | 0.434 | 35.7 | 2288 | 233.6 | 15985 |
| valkyrie-500 | 0.054 | 0.044 | 0.004 | 22.7 | 1337 | 117.6 | 7558 |
| valkyrie-900 | 0.252 | 0.255 | 0.379 | 14.2 | 960 | 251.0 | 15744 |
| valkyrie-1350 | 0.046 | 0.064 | 0.071 | 9.3 | 591 | 131.8 | 9999 |
| valkyrie-1700 | 0.058 | 0.044 | 0.081 | 29.2 | 1755 | 247.5 | 14969 |
| valkyrie-2300 | 0.226 | 0.246 | 0.114 | 15.9 | 927 | 164.2 | 8655 |
| valkyrie-3000 | 0.140 | no answer | 0.062 | 24.2 | 1530 | | |
| second-350 | 0.150 | no answer | 0.131 | 20.8 | 1480 | | |
| second-650 | 0.138 | 0.061 | 0.084 | 22.1 | 1362 | 56.8 | 3625 |
| all 12 | 0.151 | | 0.149 | 22.1 | 1354 | | |
| the 10 with both | 0.152 | 0.141 | 0.159 | 22.0 | 1324 | 218.2 | 13376 |

Low is level with the counter: 0.151 against 0.149, better in 5 of 12. High is
0.141 against 0.159 on its ten, better in 6 of 10. The two missing cases are ones
where the counter beat low, so `predict.py`'s "all 100" line for high must not be
set beside the "all 120" line for low; use the last row. The cases are three
games cut at several turns, some with overlapping windows, so they are not 12
independent trials. These differences are too small to show that the model
predicts better than counting, or that high predicts better than low.

## What went wrong

The high run was started under a 600 second command limit, which killed it with
seven answers in and four requests open: samurai-500, valkyrie-2300,
valkyrie-3000 and second-350. They stay `reserved` in the ledger and count.
second-650 had not been sent. Three requests were left under the cap of 30. They
went to second-650, then to the killed prompts in file order: samurai-500 and
valkyrie-2300. No prompt that had an answer was sent again at the same effort.
valkyrie-3000 and second-350 have no answer at high effort.

This was the second batch lost to a command's time limit. Live scripts now go
through `scripts/live_batch.py`, which leaves the command behind, writes each
request down as it goes and lets a stopped batch go on.
