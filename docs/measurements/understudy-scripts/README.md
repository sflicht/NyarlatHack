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

## Two whole games

[`live_game.py`](live_game.py) plays the shipped launcher with the model asked
during the game, as a player's would be. One Samurai and one Wizard, seed 21,
once each. Both died, so there are four acts, all valid. Everything they sent,
got and did is in [`live`](live).

| | About | It calls | If it wins |
| --- | --- | --- | --- |
| Samurai 1 | killed a sewer rat with a naginata | I sat with the rat. Nobody else was going to. | I set you down beside it and I did not walk away. |
| Samurai 2 | left a little dog behind | You left the little dog. I heard it after you were gone. | I will go up to it and answer when it looks for you. |
| Wizard 1 | killed a newt with a quarterstaff | You left the newt. I waited for it to move. | I will put the staff down beside it. |
| Wizard 2 | left a kitten behind | I heard the kitten after you were gone. | I have time for it now. |

- **They hang together.** Each act stays with one thing from first line to last,
  and that thing happened. The second act took the pet both times. The Samurai
  had also let it take two kills, and the model passed them over for the dog.
- **They were played as written.** The Samurai's first act was to come when
  they killed something, and it called on the turn they killed a newt. The
  Wizard gave neither act its cue, so each came after 120 turns of waiting. It
  went after the habits the act named.
- **The Wizard lost to the second.** At turn 1,756, fainting from hunger: "I
  have time for it now."
- **The weak lines are the ones for being wrong.** "I was off by a little." "I
  had the little one wrong." They have to fit any habit, so they say little.
- **The model is slow.** An act took 162 to 211 seconds. These heroes stood
  still for it. That was us: we never asked for less thinking. At low effort the
  same four take [39 to 73 seconds](../watching/README.md).

Nine requests went out: four for acts, three for the hound and two for curios.
Three of those last five were still open when a game ended. They are in the
ledgers as reserved. Their texts are lost, because the script kept only the
Understudy's. It keeps them all now.

## What this does not show

- The moments come from scripted heroes, who mostly kill things and forget to
  eat. A person gives it more to work with.
- An act three here is an act two whose model-written script was marked as
  played and beaten. No scripted hero got that far, the two live games included.
- Good lines on a page are not proof that a scene is frightening.
