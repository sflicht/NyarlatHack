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
with the Understudy: 48 games, 37 died before turn 2500, 14 killed by it, 0 harness errors, median last turn 1256

              total  games   first turn (median)
expects         216     48                    37
right           146     47                   117
wrong            45     29                   351
glimpsed        143     46                   139
called           60     41                   500
entered          68     41                   512
escaped           0      0                     -
beaten           42     33                   530
unmasked          0      0                     -
replaced         17     17                  1291
unforeseen       21     18                  1516
market           28     24                   667

habit        expected  right  wrong
hand               45     19     18
stride             58     45      4
blow               40     20     14
breath             70     62      8
voice               3      0      1
retreat             0      0      0
```

**Danger.** It came for the first time in 41 of 48 games. It lost that fight 33
times, won 7, and one was still going at the end. The second visit was close to
even: 9 to 10. No scripted hero reached the third act in 2,500 turns.

**Survival.** Of 48 heroes in each arm, those still alive at each turn:

| | 500 | 1,000 | 1,500 | 2,000 | 2,500 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Without | 46 | 40 | 25 | 21 | 15 |
| With | 47 | 35 | 22 | 15 | 11 |

These heroes die a lot anyway, mostly of hunger.

## What changed because of earlier sweeps

| Rules | Act one, median turn | It won act one | Lesson |
| --- | ---: | ---: | --- |
| First version: it comes as soon as it knows two habits | 296 | 15 of 50 | Too early. Many heroes were level 1 |
| Only at level 3, 5 and 8 | 1,097 | 9 of 20 | Too rare, and still too strong |
| Level or patience, softer first visit | 500 | 7 of 41 | Kept |

The first two sweeps are not committed. The second was stopped after 91 games,
and both counted a win only when it stood beside the hero at the end.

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
