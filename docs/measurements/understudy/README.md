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
with the Understudy: 48 games, 34 died before turn 2500, 14 killed by it, 0 harness errors, median last turn 1272

              total  games   first turn (median)
expects         214     48                    37
right           131     46                   119
wrong            57     26                   294
glimpsed        129     45                   140
called           56     41                   620
entered          69     41                   632
escaped           1      1                   637
beaten           38     31                   639
unmasked          0      0                     -
replaced         14     14                   810
unforeseen       26     19                  1058
market           28     24                   637

habit        expected  right  wrong
hand               39     15     20
stride             52     44      3
blow               41     20     16
breath             62     48     11
voice              20      4      7
retreat             0      0      0
```

**Danger.** It came for the first time in 41 of 48 games. Counted by call, it
lost the first act 31 times, won 9 and was escaped once. The second act was
close to even: 7 to 5. No scripted hero reached the third in 2,500 turns.

**Scripts.** Every one of the 56 calls had its script in time. Half the acts were
about a kill, because that is mostly what these heroes do. The rest were about a
prayer, a pet left behind or lost, a place, hunger or a near death.

**Survival.** Of 48 heroes in each arm, those still alive at each turn:

| | 500 | 1,000 | 1,500 | 2,000 | 2,500 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Without | 46 | 40 | 25 | 21 | 15 |
| With | 47 | 35 | 23 | 15 | 14 |

These heroes die a lot anyway, mostly of hunger.

## What changed because of earlier sweeps

| Rules | Act one, median turn | It won act one | Lesson |
| --- | ---: | ---: | --- |
| First version: it comes as soon as it knows two habits | 296 | 15 of 50 | Too early. Many heroes were level 1 |
| Only at level 3, 5 and 8 | 1,097 | 9 of 20 | Too rare, and still too strong |
| Level or patience, softer first visit | 500 | 7 of 41 | Its first visit was often over in two turns |
| Ten more points in a hundred of health for the first two visits, and a script for each act | 620 | 9 of 41 | Kept |

The first two sweeps are not committed. The second was stopped after 91 games,
and both counted a win only when it stood beside the hero at the end. The third
is in this folder's Git history.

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
