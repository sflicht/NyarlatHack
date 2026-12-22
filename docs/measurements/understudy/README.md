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
with the Understudy: 48 games, 38 died before turn 2500, 14 killed by it, 0 harness errors, median last turn 1436

              total  games   first turn (median)
expects         203     48                    37
right           132     47                   117
wrong            48     29                   336
glimpsed        130     46                   139
called           59     42                   620
entered          70     41                   632
escaped           2      2                  1191
beaten           39     32                   670
unmasked          0      0                     -
replaced         15     15                   715
unforeseen       30     22                  1410
market           27     22                   673

habit        expected  right  wrong
hand               44     20     17
stride             53     43      3
blow               33     20     10
breath             57     47      8
voice              16      2     10
retreat             0      0      0
```

**Danger.** It came for the first time in 42 of 48 games. It lost the first act
32 times, won 9 and was escaped once. The second act was close to even: 7 to 6,
with one escape and one unfinished. No scripted hero reached the third in 2,500
turns.

**Scripts.** All 59 calls had their script in time. Half the acts were about a
kill, because that is mostly what these heroes do. The rest were about a place,
a prayer, hunger, a pet left behind or a near death. Seven of 85 were about
nothing in particular.

**Survival.** Of 48 heroes in each arm, those still alive at each turn:

| | 500 | 1,000 | 1,500 | 2,000 | 2,500 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Without | 46 | 40 | 25 | 21 | 15 |
| With | 48 | 34 | 23 | 14 | 10 |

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

That fight is the best minute the agent has had in this game. The first act was
forgettable, and with the dog there it was never a danger. Since then pets stay
out of it.

## What changed because of earlier sweeps

| Rules | Act one, median turn | It won act one | Lesson |
| --- | ---: | ---: | --- |
| First version: it comes as soon as it knows two habits | 296 | 15 of 50 | Too early. Many heroes were level 1 |
| Only at level 3, 5 and 8 | 1,097 | 9 of 20 | Too rare, and still too strong |
| Level or patience, softer first visit | 500 | 7 of 41 | Its first visit was often over in two turns |
| Ten more points in a hundred of health for the first two visits, and a script for each act | 620 | 9 of 41 | With a dog beside you, still no danger |
| Pets stay out of it | 620 | 14 of 43 | Too much for the first visit |
| One point less damage in the first visit | 620 | 9 of 40 | One call in 56 came before its script |
| The same, and a finished script no longer waits for a prediction to end | 620 | 9 of 42 | Kept |

The committed games are the last row's. The first two sweeps counted a win only
when it stood beside the hero at the end, and the second was stopped after 91
games.

In the first version, turning back was proved right 55 times and wrong never, so
that habit and waiting now ask for more. Doors were expected on floors without
any, and a new expectation was requested before the engine was ready for one.
Both are refused or avoided now.

## Reproduce

Build, then from the root:

```sh
python3 -B docs/measurements/understudy/sweep.py run WORK 1 12 > games.jsonl
python3 docs/measurements/understudy/sweep.py report games.jsonl
```

The director runs on the wall clock, so a repeat gives similar numbers, not the
same ones. [`games.jsonl`](games.jsonl) holds every game shown here.
