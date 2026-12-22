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
- **It has an end.** Two, three, then four habits, then it is over. A nemesis
  that never stops coming becomes weather.
- **The market sells to both sides.** Stalls want habits instead of Sanity while
  it is learning. A good boon now makes the later fight worse.

## Who decides what

The director picks which habit to name, from public tallies the engine sends.
The engine does the rest: it counts, sets the number, judges, spawns, fights
and forgets. The whisper log and the keys reproduce the game exactly
([evidence](../evidence/understudy/README.md)). Nothing here needs a model.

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
| When it dares | level 3, 5, 8, or turn 500, 1,600, 3,200 | A hero with a chance, without letting a slow one off |
| Health | 35%, 60%, 85% of yours, and 15% more with your patience | Lesson, danger, climax |
| Damage | −3, −1, 0, and −4 more without your blow | The same |

[A sweep of scripted heroes](../measurements/understudy/README.md) shows how
often each part happens.

## What could follow

1. **It remembers between games.** If it replaces you, the next hero could meet
   someone they used to be.
2. **A model gives it a voice.** Today it has one line per habit. A model could
   write what it says from what the player did, checked and with these lines as
   the fallback.
3. **It keeps other company.** It could turn up in a shop, by a pet or in the
   market queue before it ever fights.
