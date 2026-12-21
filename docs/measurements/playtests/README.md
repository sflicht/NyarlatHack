# Browser playtests

Start with [Hilda's market visits](hilda/market.csv) for the Night Market,
[Pip's opening](common.jsonl) for the echo hound or [Tess's menu](tess.jsonl)
for skill advancement. All were played by software.
These captures can test mechanics. They tell us little about human preferences.

[samurai/](samurai/) is a later agent game on the native build, reviewed in
[Playing it before Sam does](../../proposals/playtest-review-2026-12-21.md).

The rest was recovered on `browser-tiles` in `05a72f6bb`. That branch also has the
standalone edition's selector check, the exact-input replay of Pip's two
branches and its input log. They need files `main` doesn't carry, so they stay
there.

## Check the director

Run from the repository root with Python 3.11+. No game build, account or
network needed.

```sh
p=docs/measurements/playtests
(cd "$p" && sha256sum -c SHA256SUMS)
PYTHONPATH=. python3 -B "$p/check.py" | diff -u "$p/hilda/decisions.csv" -
PYTHONPATH=. python3 -B "$p/check.py" market | diff -u "$p/hilda/market.csv" -
```

Each of `hilda/`, `paid/` and `trail/` has the exact public engine streams.
Use `gzip -dc "$p/hilda/events.jsonl.gz"` for one JSON object per line.
Join `whispers.jsonl` to accepted acknowledgments by `id`. Duplicate
acknowledgments and attack attempts are common. Count each admission once.

The checker validates the histories with `load_history_replay`, then asks the
director for a proposal after each event. If you try another director, never
feed a later answer into an earlier choice. If the director changes on
purpose, these tables change with it: regenerate them and say why.

[Decisions](hilda/decisions.csv) covers every timed rule and skips the opening
omen. `recorded` is what the engine admitted. `sanity` is the value at
admission. `result` and `after` come from the matching market response.
`first` is the first nonempty proposal since the previous decision point.
`pre_safe` is the proposal immediately before the next decision point,
after consuming `prefix` events. Both keep the actual player answers and
costs fixed. We cannot recover the exact time a proposal was posted.

[Market](hilda/market.csv) has one row per visit:
- `revised` is the first stall proposed when the projection remembers its own
  previous stall instead of the recorded one. It reproduces the first seven
  Hilda entries in [Which stall gets
  heard?](../night-market/README.md#which-stall-gets-heard).
- `proposed` is the turn the director first wanted a market visit.
- `settled` is the turn it last changed its mind, and `final` is that stall.
- `regained` is the turn Sanity was back at its level before a purchase.

## Hilda, dwarf Valkyrie

The standalone playtest checkpoint at depth 25, turn 8,144 contains
1,082 events through turn 8,140, including nine restores. It preserves
seven market visits, four door rules and the opening omen. On turn 6,227
the child took Sanity from 89 to 97 under the old +8 rule. The newer +4
rule cannot be evaluated by treating later turns as if the price had changed.

**The price often came back by itself.** She bought four times. The first
purchase took her from 100 to 96, and she never saw 100 again. The other three
took her from 96 to 92, and she was back at 96 after 359, 395 and 355 turns.

This is stock dNetHack, not the market. `you_regen_san()` in `src/allmain.c`
restores 1 Sanity every 100 turns up to a limit, three times the sum of Wisdom,
a role and race adjustment and 10 while the veil holds. Once it lifts, Insight
lowers the limit. Equipment, effects and a few places change it too. Hilda's
recovery stopped at 96, which fits a Valkyrie's +9, the veil and 13 Wisdom.

A human Troubadour has no adjustment. At the race's maximum of 18 Wisdom the
limit is 84, and a typical starting Wisdom of 9 to 15 (from the `init_attr`
rules, not from games) puts it between 57 and 75. Purchases from 100 stay paid
until Sanity falls that far.

**Scenes had little warning.** The final stall settled 34 to 398 turns before
the offer, and under 100 turns before it in three of seven visits. In two
visits the director changed its mind after its first proposal.

Level entries include revisits. The event stream alone cannot establish
depth by turn. This sample is separate from the 138 histories in the
[night market report](../night-market/README.md). Its eighth offer, full action
inputs and earlier comparison corpus are unavailable here.

The bundled `hilda.bin` fixture first appeared
in Site commit `df5e1eafb3241ab5f04501be97584c6b068ab377`, SHA-256
`8285661e34abb350678d1a221679741d31d506adb2dfc4d7faaa223b8c3faa6a`.
To reproduce the streams, decompress the JSON with gzip and base64-decode
`/run/events.jsonl` and `/run/whispers.jsonl`. No character save is needed here.

## Pip, human Troubadour: the same bargain twice

On 2026-12-21 the harness chose Quick start, no pet or inheritance, and walked
north and south twice. It used Bargain when the hound appeared. Both branches
share the first 22 prompts through "Tame it for 2 Sanity?" and the first nine
events. Count this as one opening.

| Branch | Response | Last visible turn | HP | Sanity |
| --- | --- | ---: | ---: | ---: |
| [paid](paid/prompts.jsonl) | Accepted immediately. The hound died in the fight. | 6 | 13/13 | 98 |
| [trail](trail/prompts.jsonl) | Declined, stepped north and back, then accepted for free. A jackal bit Pip. | 8 | 11/13 | 100 |

Concatenate `common.jsonl` and either branch's `prompts.jsonl` to get the
preceding key, input mode and trimmed top and bottom screen lines per prompt.
The paid branch illustrates why both views matter. The engine recorded
`bound_cost`. The terminal then reported "Echo hound is killed!" after the
hunt had already ended. These short clips end at the next command prompt.

## Tess, Incantifier Madman

Four trimmed excerpts transcribed from the 2026-12-13 v12 test output.
Pass `line` and `input` to `skillRow` in `chaos/web/controls.js` for each
menu. Only the 20/20 row offers key a. The save restored at Basic with
20/80 practice. These are UI examples only. The original run was cleaned up.
