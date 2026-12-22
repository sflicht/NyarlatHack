# The Understudy

Status: built. This records why it exists, how it is tuned and what could
follow. The rules a player needs are in the [README](../../README.md#the-understudy).

Sam, 2026-12-21: "please figure out how to make the chaos more interesting,
present, and threatening in actual play. I don't really consider the game ready
for human play testing yet. I'd like you to think bigger about how to realize
the potential of the new NyarlatHack mechanics and make it more fun. [...] nor
do I think we need to remain wedded to current design decisions. Be ambitious."

## The problem

In the [last playtest](playtest-review-2026-12-21.md) the Chaos watched
everything and did very little with it. In 1,184 turns it threatened nothing.
Its rules (wards, hunger, doors) worked out of sight, its market arrived a
floor late, and the one good minute, the hound, was over in three turns.

It already knew the player's habits. It never said so while that mattered.

## The idea

The Chaos says out loud what it thinks you will do next.

That turns a hidden record into a choice on almost every turn. Ordinary NetHack
decisions (rest here, open that door, finish it with the spear) now also say
something about you. Doing the obvious thing teaches it. Doing something else
costs you a little and keeps it blind.

What it learns, it becomes. The threat isn't a new monster to memorise. It has
your face, your weapon and the habits you gave it, so a player who taught it to
wait but never to strike meets a different fight from one who did the reverse.

## Choices worth keeping

- **It says so first.** Every expectation is a line, a count and a number of
  steps. It calls your name twelve turns before it comes.
- **Refusing has to be possible.** Only the hero's own steps use up the time, so
  standing still is no way out, and each habit has several ways round it. A bow,
  a swapped weapon or a pet all break "your blow".
- **Being wrong is a reward.** Without one, the best play would be to ignore it.
- **It wants you at your best.** It won't come while you have less than half
  your health. That is fair, and it makes resting a decision.
- **It outlives you.** Issue #170. When a hero dies, a few lines about them stay
  beside the saves. The next game is told the last life once, and one act of the
  three may be about it. If the double was the one who won, the first act always
  is: "I was a Priestess for a while, after you. Thank you."
- **It is between the two of you.** Your pet looks from one of you to the other
  and stays out of it, as it does with the hound. In the first game played by
  hand the dog had won the first act before it began.
- **It practises on your enemies.** Between the acts it steps in beside you,
  takes a kill and is gone: "Tell them it was you." You lose the experience. An
  act can be about it later. Before this it was silent for 1,200 turns of the
  first game played to the end.
- **What it hasn't learned, it can't do.** That includes the magic its body
  would have in upstream's hands. A Priest once lost to it every time, because
  upstream's priests answer each blow with magic missiles.
- **It has an end.** Two, three, then four habits, then it is over. A nemesis
  that never stops coming becomes weather.
- **The market sells to both sides.** Stalls want habits instead of Sanity while
  it is learning. A good boon now makes the later fight worse.
- **Every act is about something you did.** "The kitten is still waiting. I
  told it I was you." only works if you left a kitten behind. When you beat an
  act you find a page in your own hand that says what it was about.

## Who decides what

Sam, 2026-12-22: "Are you scripting things or letting the chaos decide". The
first version was mostly scripted. Now the Chaos decides what can be decided
in advance, and the engine decides everything that has to be fair.

| Decision | Made by |
| --- | --- |
| What the act is about, which habits to go after and in what order, what brings it out, how it plays the scene, what it says | the model, once per act, or a hand-written act without one |
| Which habit to name once those are used up | the offline director, from public tallies |
| How many times, whether you did it, when it is strong enough, health, damage, the fight, what it forgets | the engine |
| What each habit gives it | you, by having it |

The engine sends the model particulars you were shown yourself: what you killed
and with what, what nearly killed you, the pets you lost, where you stood, what
you read. It never sends your name or anything hidden. The whisper log, the
script files and the keys reproduce the game exactly
([evidence](../evidence/understudy/README.md)).

It costs the director no cruelty. The old budget still limits the hound, the
market, the rules and curios. While the Understudy plays, the director no
longer spends its last two points on a rule, so a market can come when a habit
calls for it.

## Tuning

| Number | Value | Why |
| --- | --- | --- |
| Steps to prove it | 120 | About a floor's worth of exploring |
| What it asks for | the hero's own rate × 110 turns | Going on as before proves it right more often than not |
| Rest between expectations | 25 turns | Long enough to forget it is there |
| Turns before it drops one | 300 | Proving it wrong takes 208 at the median, so only a hero who stands still loses the chance |
| Turns between the times it steps in | 100 | Often enough to expect, too rarely to live off |
| When it dares | level 3, 5, 8, or turn 500, 1,600, 3,200 | A hero with a chance, without letting a slow one off |
| Health | 45%, 65%, 85% of yours, and 15% more with your patience | Lesson, danger, climax |
| Damage | −1 in the first act, and −2 more without your blow | The same |

[A sweep of scripted heroes](../measurements/understudy/README.md) shows how
often each part happens.

## What could follow

1. **It predicts something particular.** In the
   [live games](../measurements/understudy-scripts/README.md#two-whole-games) the
   acts were about a kitten and a dog, and the predictions were still counters:
   "You will turn back on your own path 4 times." It could say "You will drink
   from that fountain", "You will go down before you have healed" or "You won't
   go back for the kitten". The model would pick from what is in front of the
   hero, and the engine would judge it from what it already watches. Being right
   or wrong would count as now.
2. **It keeps other company.** It takes kills. It could also turn up in a shop,
   by a pet or in the market queue. A model could write what it says there.
3. **The hound and the curios see as much as it does.** Their prompts still get
   only counts.
