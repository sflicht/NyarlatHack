# Browser playtests

Start with [Hilda’s decisions](hilda/decisions.csv) for the Night Market,
[Pip’s opening](common.jsonl) for the echo hound or [Tess’s menu](tess.jsonl)
for skill advancement. All three characters were played by software.
These captures can test mechanics. They tell us little about human preferences.

## Check an alternative director

Run from the repository root with Python 3.11+ and Node 22+. No game build,
account or network needed.

```sh
p=docs/measurements/playtests
(cd "$p" && sha256sum -c SHA256SUMS)
PYTHONPATH=. python3 -B "$p/check.py" | diff -u "$p/hilda/decisions.csv" -
```

Each of `hilda/`, `paid/` and `trail/` has the exact public engine streams.
Use `gzip -dc "$p/hilda/events.jsonl.gz"` for one JSON object per line.
Join `whispers.jsonl` to accepted acknowledgments by `id`. Duplicate
acknowledgments and attack attempts are common. Count each admission once.

The checker validates the histories with `load_history_replay`, then compares
the Python and browser selectors after each event. To try another browser
selector, pipe the decompressed history to `node "$p/choices.cjs"` and compare
one proposal or null per line. Never feed a later answer into an earlier choice.

[The baseline](hilda/decisions.csv) uses repository revision
`6ee3f8350c20463e07030b0ff47a5bd0eb4f5bf0`. It skips the opening omen.
`recorded` is what the engine admitted. `sanity` is the value at admission.
`result` and `after` come from the matching market response.
`first` is the first nonempty proposal since the previous decision point.
`pre_safe` is the proposal immediately before the next decision point,
after consuming `prefix` events. Both keep the actual player answers and
costs fixed. We cannot recover the exact time a proposal was posted.

### Hilda · dwarf Valkyrie

The standalone playtest checkpoint at depth 25, turn 8,144 contains
1,082 events through turn 8,140, including nine restores. It preserves
seven market visits, four door rules and the opening omen. On turn 6,227
the child took Sanity from 89 to 97 under the old +8 rule. The newer +4
rule cannot be evaluated by treating later turns as if the price had changed.

This checkpoint covers the first seven stall IDs in the [eight-offer
report](../night-market/README.md#which-stall-gets-heard). Its eighth offer,
full action inputs and earlier comparison corpus are unavailable here.
Level entries include revisits. The event stream alone cannot establish
depth by turn. This sample is separate from the 138 histories in that report.

The bundled `hilda.bin` fixture first appeared
in Site commit `df5e1eafb3241ab5f04501be97584c6b068ab377`, SHA-256
`8285661e34abb350678d1a221679741d31d506adb2dfc4d7faaa223b8c3faa6a`.
To reproduce the streams, decompress the JSON with gzip and base64-decode
`/run/events.jsonl` and `/run/whispers.jsonl`. No character save is needed here.

## Replay the same bargain twice

Pip is a human Troubadour. On 2026-12-21 the harness chose Quick start,
no pet or inheritance, and walked north and south twice. It used Bargain
when the hound appeared. Both branches share the first 22 prompts through
“Tame it for 2 Sanity?” and the first nine events. Count this as one opening.

| Branch | Response | Last visible turn | HP | Sanity |
| --- | --- | ---: | ---: | ---: |
| [paid](paid/prompts.jsonl) | Accepted immediately. The hound died in the fight. | 6 | 13/13 | 98 |
| [trail](trail/prompts.jsonl) | Declined, stepped north and back, then accepted for free. A jackal bit Pip. | 8 | 11/13 | 100 |

Concatenate `common.jsonl` and either branch’s `prompts.jsonl` to get the
preceding key, input mode and trimmed top and bottom screen lines per prompt.
The paid branch illustrates why both views matter. The engine recorded
`bound_cost`. The terminal then reported “Echo hound is killed!” after the
hunt had already ended. These short clips end at the next command prompt.

For exact replay, point `WEB` at a trusted standalone **v12** web directory
(Site source `5d5b3bf20d90a8854210a181e3ed055797058dc8`, game revision
`18342438d8ec6574def18983fc11306209010c26`). The runner executes that
directory’s JS and WebAssembly. Tested with Node 24.24.0 on Linux.

```sh
TZ=UTC node "$p/replay.cjs" "$WEB" paid fast
TZ=UTC node "$p/replay.cjs" "$WEB" trail engine
```

Either branch works with either engine. `pip.json.gz` holds the name, pet
setting and worker InputLog rows. Append the chosen suffix to `common` and
decode each random block from base64. The runner checks the original prompt
checksums, readable lines and both raw streams. Clock and game randomness
belong to this recorded session. Treat build mismatches as failures.

## Tess · Incantifier Madman

Four trimmed excerpts transcribed from the 2026-12-13 v12 test output.
Pass `line` and `input` to `skillRow` in `chaos/web/controls.js` for each
menu. Only the 20/20 row offers key a. The save restored at Basic with
20/80 practice. These are UI examples only. The original run was cleaned up.
