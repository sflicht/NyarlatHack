# Does a model write good acts for the Understudy?

Tier B pilot of [who writes the Understudy](../../proposals/the-understudy.md#who-decides-what),
22 December 2026. Issue #262.

[`pilot.py`](pilot.py) cuts scripted games at the moment an act would be
written and sends a model exactly what the game would send, through the same
code: Grok 4.7 over xAI OAuth, one request each, no retries. Sam, 2026-10-05:
"Yes, authorize live calls". Every attempt is here, with its prompt, answer,
receipt and ledger row.

| Run | Requests | Valid | Seconds, median (range) | Prompt |
| --- | ---: | ---: | ---: | --- |
| [`run-1`](run-1) | 9 | 9 | 197 (142 to 327) | [Moments](moments.json), with a curio's literary layer |
| [`run-2`](run-2) | 8 | 7 | 238 (173 to 357) | [Moments](moments-2.json), in its own voice |

An act is written hundreds of turns before it is played, so minutes are fine.
If an answer isn't back in 480 seconds, a hand-written act takes its place.

## Run 1

The choices fit the deeds. Both kills came with "when they kill", the grave and
the altar with "when they rest", and two of three lost pets with "when they
reach a floor". In all three games with a pet left behind, it chose the pet over
the kills. The best lines are better than the hand-written ones:

> I will feed the kitten. It has already forgotten your fingers.

> You only stood. I made a whole life of it.

> You are as quiet as that small body. I can go on.

Two things were wrong. Each prompt also carried one of the literary styles that
curios use, and the voice wandered off into it: "Yes. The flat of it matches."
"I had the near edge only." One gave the hero a bell they never had. And 17 of
18 lines for being right or wrong began with "Yes" or "No".

So the Understudy no longer gets a borrowed style, may not invent objects, and
is told to say what a person would say aloud.

## Run 2

No line began with "Yes" or "No" and nothing talked of edges. For a Wizard who
had left a kitten behind:

> You left the kitten. I sat with it a while.
> You never came back. It stopped listening for you.
> It was not afraid of me. Remember that.

A Samurai who had left a dog, meeting it on a new floor:

> You came down without it. I came after.

In the third act it does believe it is the real one. "The staff is mine. You
have had it long enough." "You can stop now. I will answer if they call."

The eighth request was cut off in flight by a time limit in the tool that ran
the pilot. It is counted as an attempt and was not sent again. For the same
reason this run has no ledger copy, but every receipt is there.

This prompt is the one that ships.

## What this does not show

- The moments come from scripted heroes, who mostly kill things and forget to
  eat. A person gives it more to work with.
- An act three here is an act two whose model-written script was marked as
  played and beaten. No scripted hero got that far.
- Good lines on a page are not proof that a scene is frightening.
