# Watching: Grok 4.7 at low and high effort

Live run of 2026-12-22, `grok-4.7` over Hermes `xai-oauth`. 30 requests were
reserved in the xAI ledger: 26 answered, 4 killed by the operator (below).
Answers are in `acts-low/`, `games-low/` and `games-high/`, one file per prompt,
beside the ledger rows. `ask.py` sent them, `predict.py` made the cases and the
scores.

## Does the route take an effort setting?

Yes. xAI answered HTTP 200 and every final event named the effort that was asked
for. The game sends no setting, so it gets xAI's documented default, `high`.

Hermes does not drop the setting on this path. `_build_xai_oauth_aux_client`
returns a `CodexAuxiliaryClient`, which speaks the Responses API and turns
`extra_body={"reasoning": {"effort": "low"}}` into
`"reasoning": {"effort": "low", "summary": "auto"}`. The check that lists
`grok-4.7` as unable (`grok_supports_reasoning_effort`) is used by the main agent
transport, not here, so nothing had to be overridden. A top-level
`reasoning_effort` (`--via top`) is dropped without a word; `ask.py` now refuses
to send when the setting is missing from the outgoing request.

Hermes also drops the reasoning token count. `ask.py` keeps it, with the model
and effort xAI reports, under `reported`. The ledger rows do not have it.

The four act prompts, the same bytes as in the live games (equal prompt hashes):

| act | no setting: s | tokens | low: s | tokens | of them reasoning |
|---|---:|---:|---:|---:|---:|
| samurai-21 act 1 | 162.2 | 11776 | 39.1 | 2177 | 2063 |
| samurai-21 act 2 | 183.4 | 11157 | 72.6 | 4034 | 3924 |
| wizard-21 act 1 | 211.5 | 14313 | 38.6 | 2504 | 2401 |
| wizard-21 act 2 | 167.0 | 12584 | 42.6 | 2836 | 2734 |
| mean | 181.0 | 12458 | 48.2 | 2888 | 2781 |

Low took about a quarter of the time and of the tokens. This is one request per
prompt and setting, sent up to four at a time.

## Can it say what the player does next?

Mean squared error of ten odds per case; lower is better. "Counter" only knows
how often each thing happened earlier in the same game.

| case | low | high | counter | low: s | tokens | high: s | tokens |
|---|---:|---:|---:|---:|---:|---:|---:|
| samurai-250 | 0.131 | 0.127 | 0.194 | 15.8 | 1021 | 223.6 | 16550 |
| samurai-500 | 0.147 | 0.127 | 0.045 | 33.5 | 1741 | 435.8 | 20882 |
| samurai-750 | 0.266 | 0.254 | 0.188 | 21.3 | 1260 | 320.0 | 19792 |
| samurai-950 | 0.205 | 0.192 | 0.434 | 35.7 | 2288 | 233.6 | 15985 |
| valkyrie-500 | 0.054 | 0.044 | 0.004 | 22.7 | 1337 | 117.6 | 7558 |
| valkyrie-900 | 0.252 | 0.255 | 0.379 | 14.2 | 960 | 251.0 | 15744 |
| valkyrie-1350 | 0.046 | 0.064 | 0.071 | 9.3 | 591 | 131.8 | 9999 |
| valkyrie-1700 | 0.058 | 0.044 | 0.081 | 29.2 | 1755 | 247.5 | 14969 |
| valkyrie-2300 | 0.226 | 0.246 | 0.114 | 15.9 | 927 | 164.2 | 8655 |
| valkyrie-3000 | 0.140 | no answer | 0.062 | 24.2 | 1530 | | |
| second-350 | 0.150 | no answer | 0.131 | 20.8 | 1480 | | |
| second-650 | 0.138 | 0.061 | 0.084 | 22.1 | 1362 | 56.8 | 3625 |
| all 12 | 0.151 | | 0.149 | 22.1 | 1354 | | |
| the 10 with both | 0.152 | 0.141 | 0.159 | 22.0 | 1324 | 218.2 | 13376 |

Low is level with the counter: 0.151 against 0.149, better in 5 of 12. High is
0.141 against 0.159 on its ten, better in 6 of 10. The two missing cases are ones
where the counter beat low, so `predict.py`'s "all 100" line for high must not be
set beside the "all 120" line for low; use the last row. The cases are three
games cut at several turns, some with overlapping windows, so they are not 12
independent trials. These differences are too small to show that the model
predicts better than counting, or that high predicts better than low.

## What went wrong

The high run was started under a 600 second command limit, which killed it with
seven answers in and four requests open: samurai-500, valkyrie-2300,
valkyrie-3000 and second-350. They stay `reserved` in the ledger and count.
second-650 had not been sent. Three requests were left under the cap of 30. They
went to second-650, then to the killed prompts in file order: samurai-500 and
valkyrie-2300. No prompt that had an answer was sent again at the same effort.
valkyrie-3000 and second-350 have no answer at high effort.
