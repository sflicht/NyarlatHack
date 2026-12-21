# What would the Chaos do on the same turns?

The browser (JavaScript) selector compared below belongs to the standalone
edition, which is not in this branch. The Python selector is.

On 12 December 2026, 109 of 119 timed rules in earlier runs involved
reluctant doors. At those same opportunities, the new director proposed
15 door rules, 49 offers and 55 quiet intervals.

| Old rule | Doors | Offers | Quiet |
| --- | ---: | ---: | ---: |
| Doors | 15 | 42 | 52 |
| Hunger | 0 | 6 | 1 |
| Wards | 0 | 1 | 2 |

[Histories](histories.csv) identifies 138 distinct complete event streams
by SHA-256. All 257 journal admissions had matching engine acknowledgments.
Excluding 138 arrival omens leaves 119 timed rules in 63 games.
[Choices](choices.csv) compares the recorded rule with a new proposal
immediately before the engine's decision point (`pre_safe`). Both the Python
and browser selectors agreed on all 24,997 nonterminal event prefixes and
stopped at 138 endings. No mailboxes, simulated purchases or altered budgets
entered this comparison. Each next decision uses the original history.

The logs omit when a proposal was posted. At the chosen instant the old
selector reproduced 115 of 119 requests (`validated`). All 119 matched at
some point. Across the 1,985 matching instants, choosing one per row would
give 12 to 26 door proposals. The first available new proposal gives 25.
The last event from an earlier turn gives 17. Stall numbers follow
[src/chaos_market.c](../../../src/chaos_market.c).

In [16 new games](ordinary.csv), ten Troubadours and six Madmen played
25,179 turns with ordinary browser engine inputs. Nine offers appeared
(five tailors and four cobblers) and five door rules. The bot took every
offer by design. Trades are listed as turn/stall. None passed depth 7.
This sample cannot assess late balance or whether players want a trade.

The old branch tip was `3dbd74caffcf35ce2c220c7fa672c3c75872d4a0`.
The initial comparison used the selectors at `445978f45`. To check the counts from this
directory, run the following. The CSV files preserve counts and decisions.
Recomputing the proposals also requires the original event streams.

```sh
python3 - <<'PY'
from collections import Counter
from csv import DictReader
rows = list(DictReader(open("choices.csv")))
for field in ("old", "pre_safe", "pre_turn", "first_new"):
    print(field, Counter(r[field].split(":")[0] for r in rows))
print("turns", sum(int(r["turns"]) for r in DictReader(open("ordinary.csv"))))
PY
```


## Which stall gets heard?

[Recompute Hilda’s first seven visits](../playtests/README.md) from the
recovered checkpoint. The table below covers one additional visit. Its revised
column carries the projection's own previous stall forward.

Ines heard five offers from two sellers. Her log contains 220 backtracks,
164 kill events and just four attempts to read. The old rule favored the
most recent action. Repeating one step could bury a prayer. The revised
rule keeps emergency offers first, then looks for a newly learned habit
since the last intervention. Reading can attract the lamplighter.

The comparison below holds the action log, market visits and player
answers fixed. The old selector reproduced all 30 stall choices. The
revised column is a projection. A player offered a different trade might
play the rest of the game differently.

| Player | Original stall numbers | Revised |
| --- | --- | --- |
| Ines | 6 5 6 5 6 | 3 1 6 1 4 |
| Elin | 6 1 | 5 1 |
| Arzu | 6 | 5 |
| Hilda | 6 5 1 5 7 6 5 6 | 5 6 4 1 7 6 4 1 |
| Akio | 6 5 | 1 5 |
| Thorn | 6 5 6 | 5 1 5 |

In these six histories the cobbler and tailor went from 18 of 21 offers
to 9. In the 16 earlier games above, giving the bird seller first call
would have sent it to eight of nine visits. With the revised rule those
nine visits split between six tailors, two bird sellers and a locksmith.
Neither sample establishes long-run balance.

The browser and Python selectors agreed after all 35,304 events in 256
distinct logs, including 162 endings. Recovery keeps the previous order
for unversioned input logs until the next manual save. In the browser
chronicle, 24 completed games retained all 36 market entries and 14
entries reporting curio use. The full engine record remains downloadable.
