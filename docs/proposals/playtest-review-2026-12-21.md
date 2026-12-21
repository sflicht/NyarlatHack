# Playing it before Sam does

Status: a design review for Sam. Docs only. The orchestrating agent played the
native browser build of `caa5b7112` on 2026-12-21, choosing each move from the
rendered page or its text. It is not a human playtest and doesn't answer #44.
It had reviewed the code before, so it wasn't a blind player either.

## What was played

| Game | Screen | Length | Chaos moments |
| --- | --- | --- | --- |
| Samurai | phone | 1,184 turns, died on depth 10 | omen, hound, tailor, cobbler, doors, tailor |
| Quick start Troubadour | phone | 253 turns, saved | omen, hound, free pact |
| Valkyrie | desktop | about 100 turns, saved | omen, hound, paid pact |

The Samurai's [events and journal](../measurements/playtests/samurai/) are
committed. A resting script walked it downstairs with low health, so the death
says nothing about difficulty. The surgeon, locksmith, bird seller, lamplighter
and child never appeared, and nothing below depth 10 was seen.

## What is good

- **The browser.** Clear on a phone, fast, and better than the terminal for
  skills and inventory. This is the reason to believe people will play it.
- **The hound pact.** The best minute in the game. Pacing brings the hound, it is
  outlined in pink, a **Bargain** button shows "2 of 100 Sanity", and stepping out
  and back turns that to "Free pact". You see what it noticed, and you can answer.
- **"A cobbler is selling the steps you took twice."** The one market line that
  says what the player did. It earned a purchase on its own.

## What isn't

1. **The market arrives at the wrong moment.** Offers come on arrival at a level
   and the boon starts at once. The tailor sold 50 turns of displacement in an
   empty room at full health. The cobbler's 40 turns of speed went on empty
   corridors. At 21 of 52 health, fleeing bees, the tailor came again when the
   surgeon was wanted.
2. **Urgent offers can be stale.** That last one has a cause. The engine takes the
   offer posted before the level change. Climbing the stairs was the event that
   told the director about the low health, and its choice did change to the
   surgeon, one step too late.
3. **The market never says why.** "A tailor takes your measure" doesn't say "you
   have killed three things". The question also hides how much Sanity you have
   until you pay. The hound's banner does both.
4. **The Chaos isn't a threat.** In 1,184 turns nothing it did hurt or delayed the
   Samurai. Bees did. The hound becomes a pet in about three turns, and the free
   pact makes the paid one pointless once known. As a pet it is a jackal. The
   kitten did the fighting.
5. **"The doors of this place seem to lean against you"** opened a cavern with no
   door in sight.
6. **The ending buries the payoff.** "Do you want to know what watched you?" is the
   fifth question after death, defaults to no, and was skipped by a player tapping
   No. The browser's last screen offers only a download link. The chronicle says
   *that* a tailor came, not *why*.
7. **Smaller things.** Every browser player is named "ChaosReview", a test name,
   with no way to change it. Quick start is a 13 HP Troubadour with no weapon.
   Active rules get a banner but bought boons don't. A monster in plain sight but
   off the phone's screen gets no marker.

Fixed with this review: travel ran on past the hound's warning, so in the first
game it came and went unseen while the reveal claimed otherwise. See
[the evidence](../evidence/hound-stops-travel/README.md).

## Where this differs from Astra

| Question | Astra | This review |
| --- | --- | --- |
| What decides whether the market works? | *Which* stall is chosen. Most of its measurement went there. | *When* it comes and whether you can tell why. The stall mattered less than either. |
| Is an offer that appears and applies a success? | Mechanically, yes. The bot took every offer by design, and its report says that can't show whether players want one. | No. Two of three were worth refusing, and the one bought did nothing. |
| What is the Chaos? | A trader whose deals help you. | It should want something. Now it is a shopkeeper with good lines. |
| Strongest idea? | The market, by effort spent. | The hound pact, and its banner. Build the market in its image. |

The December review of this branch missed most of this too. It argued about the
price. In play the price hardly registered.

## Recommended order

1. **Say why, and show the price in context.** Give the market the hound's banner:
   the habit it answers and "4 of 96 Sanity". Put the same reason in the
   chronicle. Presentation only.
2. **Show the reveal on the browser's last screen,** without a question.
3. **Let a bought boon wait.** Start it when the player next loses health or calls
   for it, so the purchase is a plan. Engine change, needs Sam's decision.
4. **Give the Chaos a stake.** For example, a hound you refuse or fail to bind
   comes back deeper and worse. Needs Sam's decision.
5. **Small fixes:** no door rule without doors, a player name, a sturdier Quick
   start.

Model-written scenes would make 1 better, but they won't fix 3 or 4. Settle those
first, or the model will be writing good lines for deals nobody needs.
