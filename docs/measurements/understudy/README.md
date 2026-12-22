# How often the Understudy speaks, comes and wins

Tier B measurement of [the Understudy](../../proposals/the-understudy.md),
22 December 2026. Issue #262.

[`sweep.py`](sweep.py) plays whole games with scripted heroes: Valkyrie, Samurai,
Wizard and Priest, seeds 1 to 12, up to 2,500 turns, once with the Understudy
and once without. The heroes ignore the Chaos completely. They never dodge an
expectation, prepare, run, or accept a market. So this shows the pace and the
danger for someone who doesn't play along. It says nothing about fun.

```text
without the Understudy: 48 games, 33 died before turn 2500, 0 killed by it, 0 harness errors, median last turn 1694
with the Understudy: 48 games, 34 died before turn 2500, 14 killed by it, 0 harness errors, median last turn 1208

              total  games   first turn (median)
expects         217     48                    37
right           122     47                   118
wrong            46     28                   308
glimpsed        134     45                   147
called           55     41                   620
entered          62     41                   632
escaped           4      4                   629
beaten           35     30                   648
unmasked          0      0                     -
replaced         14     14                   790
unforeseen       25     20                   912
heard            38     22                   382
poaching         77     38                   459
poached          48     30                   471
lapsed           34     18                  1069
market           25     22                   661

in silences of over 150 turns: 48%
in silences of over 300 turns: 8%, the longest 405

habit        expected  right  wrong
hand               33     11     12
stride             62     49      5
blow               42     16     14
breath             59     46     10
voice              21      0      5
retreat             0      0      0
```

**Danger.** It came for the first time in 41 of 48 games. It lost the first act
30 times, won 10 and was escaped 4 times. The second act went 5 to 4. No
scripted hero reached the third in 2,500 turns, so the fights
[below](#can-each-act-be-won) are staged.

**Presence.** Silence is a stretch in which it says and does nothing at all.

| | Before | Now |
| --- | ---: | ---: |
| Turns spent in silences of more than 150 | 64% | 48% |
| Turns spent in silences of more than 300 | 39% | 8% |
| Longest silence | 2,152 turns | 405 turns |

Three things changed. Between the acts it steps in and takes a kill: 77 times in
48 games, and it got 48 of them. It drops an expectation after 300 turns, 34
times here. And in the dark it is heard. Before, it had to be seen in a lit room
first, so a hero in a cave could wait for ever for an act that was due.

**Scripts.** All 55 calls had their script in time. Half the 80 acts were about
a kill, because that is mostly what these heroes do. Seven were about a kill it
had taken from them, and seven about nothing in particular.

**Survival.** Of 48 heroes in each arm, those still alive at each turn:

| | 500 | 1,000 | 1,500 | 2,000 | 2,500 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Without | 46 | 40 | 25 | 21 | 15 |
| With | 47 | 32 | 23 | 16 | 14 |

These heroes die a lot anyway, mostly of hunger.

## One game by hand

An agent played a Valkyrie in the browser, with a script doing the walking and
the agent making every choice. The words are the hand-written acts, no model.
[The events](by-hand.jsonl).

- **Turn 931.** Killing a newt brought the call: "The jackal never knew what you
  were. I told it, afterwards." The first act was over in four turns, with the
  dog's help. The page read "I killed a jackal with a spear on the first floor."
- **Turn 1,375.** The second act was about a grave the hero had stood on. When a
  prediction came true: "You learned that at the grave. So did I."
- **Turn 1,601.** It called when they rested, inside a shop. For twenty turns it
  copied them from across the room. Then it stopped, and threw a spear for
  13 of their 31 health.
- **Turn 1,639.** At 5 health they were unforeseen, and killed it while the
  world stood still. "I stood on a grave on the first floor."
- **Turns 1,979 to 3,201.** Nothing. It had learned its fourth habit and was
  waiting for a level 8 hero. A market came once.
- **Turn 3,213.** The hero sat down to rest, and two of them stepped into view.
  One was empty. The third act took nine turns and cost about 8 of 46
  health. "You take back everything. There is only one of you now."

The second fight is the best minute the agent has had in this game. The first
act was forgettable, and with the dog there it was never a danger. Since then
pets stay out of it. The silence before the third is why it now practises on
your enemies.

## Can each act be won?

[`fights.py`](fights.py) stages one act at a time in a patched copy of the game,
because few scripted heroes live to see the second and none the third. Heroes
are at the level it waits for and trade blows until someone dies. They never
drink, pray or run, so a player should do better. 48 fights a row, 12 for each
role, decided ones only:

| Act | Starting gear | With some armour | Median turns |
| --- | ---: | ---: | ---: |
| 1, level 3 | won 40 of 47 | 47 of 47 | 13 |
| 2, level 5 | won 32 of 47 | 42 of 47 | 14 |
| 3, level 8 | won 16 of 47 | 26 of 47 | 9 |

A Wizard with a quarterstaff wins the last act once in 23. That is a hero who
never casts.

These fights found what the sweeps had hidden:

- **A Priest couldn't win.** The double wears your role's monster body, and
  upstream's priests answer every blow with 4d4 magic missiles. It lost none of
  12 third acts to a Priest. Now it has only what it learned from you.
- **It cast spells it had never learned.** The same body did that. Now it needs
  your voice first.
- **The first act was no danger.** Most of its early wins came from those two
  faults. Without them it won none of 47. In its first visit it now does 3 less
  damage a blow than its weapon would, not 8, until it learns your blow.

## What changed because of earlier sweeps

| Rules | Act one, median turn | It won act one | Lesson |
| --- | ---: | ---: | --- |
| First version: it comes as soon as it knows two habits | 296 | 15 of 50 | Too early. Many heroes were level 1 |
| Only at level 3, 5 and 8 | 1,097 | 9 of 20 | Too rare, and still too strong |
| Level or patience, softer first visit | 500 | 7 of 41 | Its first visit was often over in two turns |
| Ten more points in a hundred of health for the first two visits, and a script for each act | 620 | 9 of 41 | With a dog beside you, still no danger |
| Pets stay out of it | 620 | 14 of 43 | Too much for the first visit |
| One point less damage in the first visit | 620 | 9 of 40 | One call in 56 came before its script |
| The same, and a finished script no longer waits for a prediction to end | 620 | 9 of 42 | Half its wins came from a Priest's or Wizard's body, not from the hero |
| Only what it learned, and more damage in return | 620 | 10 of 44 | Kept, with everything under Presence |

The committed games are the last row's. "Before" is the row above it, in this
file's history. The first two sweeps counted a win only when it stood beside the
hero at the end, and the second was stopped after 91 games.

In the first version, turning back was proved right 55 times and wrong never, so
that habit and waiting now ask for more. Doors were expected on floors without
any, and a new expectation was requested before the engine was ready for one.
Both are refused or avoided now.

## Reproduce

Build, then from the root:

```sh
python3 -B docs/measurements/understudy/sweep.py run WORK 1 12 > games.jsonl
python3 docs/measurements/understudy/sweep.py report games.jsonl
python3 -B docs/measurements/understudy/fights.py WORK 1 >> fights.jsonl
python3 -B docs/measurements/understudy/fights.py WORK 1 armour >> fights.jsonl
```

The director runs on the wall clock, so a repeat gives similar numbers, not the
same ones. [`games.jsonl`](games.jsonl) and [`fights.jsonl`](fights.jsonl) hold
every game and fight shown here.
