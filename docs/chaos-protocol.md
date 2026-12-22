# Crawling Chaos protocol: current policy 2 and historical readers

Status: implemented Tier 2 contract and bounded observation foundation;
[local native acceptance under the approved dump contract](haunting-observations-evidence.md)
is distinct from publication; literal strict cross-build comparison remains failed.
This mailbox does not accept executable code; the separate First Haunting
Lua admission path is documented in `milestone2.md`.
All new engine code is under the NetHack General Public License (`dat/license`).

## Cosmetic pacing prototype and migration

Current native state/save version is **5** (#164 added pacing at 3, #1 added
the `door_reluctance` effect slot at 4, and M2 adds saved opportunity fields
at 5; prices are unchanged), ordinary events **3**, opt-in
observation events **4**, request grammar **1**, and admission-journal policy
**2** (journal `v` remains request version 1). These are separate version axes.
Historical ordinary v1/observation v2 readers retain their old prices and
validation semantics; historical readability does **not** authorize current
publication or replay. Never mix old and current policy within one run.

Ambient has mechanical `cost:0` and `cosmetic_cost:1`. There are exactly **three
lifetime cosmetic deliveries**, each existing value 1/2/3 at most once, with
**50 native moves** between successful deliveries. The first is eligible even
at turn zero. Repeated safe points are not elapsed turns. The saved engine-owned
`cosmetic_seen` mask and `cosmetic_last_turn` timestamp cannot be reset by a
backend switch, sidecar restart, cleared client history, expiry or waiting.
Every current event carries exact `cosmetic:{"seen":MASK,"last_turn":TURN}`.
Only a real new game in a separate run directory starts with fresh allowance.
Three/50/once is a conservative prototype, **not tuned balance or a claim of
ongoing full-run presence**. It uses the three existing messages, not new prose.

Mechanical spending is capped at **12** through DL9. With pacing enabled,
deep milestones can raise that ceiling to **42** over a game: +3 on first
reaching depth 10, 14 and every four levels to 46. The per-level cap of 3 is
unchanged. A saved game from before pacing v2 switches to it at its next new
deepest level that earns a milestone, so older replays past depth 10 diverge.
Sam accepted this budget change on 2026-12-15 (pacing v2, ceiling 42). Curio costs 1,
haunt 2, hunger 3 and ward 3 (4 in v1). Cosmetics use their own allowance.
Earlier mechanical spending can still prevent later admissions.

Random and generic model selection prefer the eligible ward/hunger subset;
only when that subset is empty may they choose an unused, currently eligible
ambient **value**. The model's menu and returned-value validation enforce the
same subset. Hand packs/replay need not obey preference, but native bounds apply.

Both `load_replay` and `load_history_replay` preflight current-policy evidence,
including empty/all-mechanical schedules. Each policy-2 admitted journal row
must match an accepted current ACK's canonical request, turn, safe/at, mechanical
and cosmetic tariffs, expiry and roles. Registered prices are authoritative.
A journal or telegraph alone is not a delivery receipt; missing final ACKs need
manual reconciliation. Restore may reconcile a monotonic committed snapshot
after a lost receipt, but cannot reconstruct acceptance. With observations,
the enabled marker and following restore session must agree before publication.

**Old saves are incompatible; there is no automatic migration.** CHAOS builds
refuse incompatible native headers without offering deletion. Retain the old save with its matching old binary and
`nhdat`; finish that game there. Start a separate new game/run on the new build.
The new CHAOS structural and restored-clock rejection paths preserve the save;
this is not blanket corruption protection: stock short-read corruption handling
can still delete a damaged save. Keep independent backups.

Current-policy full native save/replay acceptance is pending the reviewed fresh
build. The bounded synthetic comparison used seeds 0/7/19, turns
0/1/25/50/75/100/125/150 and Sanity 100/100/90/80/60/60/0/0, ordinary food.
Across 24 opportunities it selected/admitted 9 ambient, 3 ward and 6 hunger,
with 6 empty menus; the frozen old-policy result was 22 ambient, 2 ward, 0 hunger.
Independent native-core gate probes found ward eligible 3/24 and hunger 9/24;
budget denied 10 ward and 5 hunger probes (not submitted director requests).
Both isolated mechanical controls admitted with/without ambient; the sequential
hunger-then-ward control still denied ward for mechanical budget. Mixed Sanity-0
signature-first/incidental-first fixtures, each with/without ambient, made 16/16
mechanical admissions with identical decisions/spent/reserved per matched pair;
each finished spent10/reserved7, then spent10/reserved0 after expiry. These are
synthetic state/core-helper results, **not ordinary journeys, spawn/curio-apply
witnesses, UI effects or frequency estimates**. Historical records remain frozen.

## Contract ownership and regeneration

`chaos/protocol_contract.json` is the reviewed source for the v1 mutation rows,
versions, integer/cap limits, budget constants, request roles/bounds, event and
ACK vocabulary, numeric bounds, telegraphs, ambient messages and wire order.
Each mutation records its stable C symbol/id, wire name, cost, inclusive value
and duration ranges, telegraph, separate engine/director sanity caps, ordinary
food requirement, persistence and supported rule tag (`none`, `halve`, `double`).
The reader-policy section records compatibility constraints, not selectable modes.

```sh
python3 scripts/generate_protocol_contract.py
python3 scripts/generate_protocol_contract.py --check
```

The standard-library generator owns only the marked block in the existing
`include/chaos_protocol.h` and the complete `chaos/_protocol_contract.py` module.
Both outputs are checked in; game builds need neither Python nor runtime JSON.
Do not edit generated output. `--check` is read-only, reports missing/stale
outputs and rejects malformed sources or header markers. `--root` selects an
isolated repository-shaped fixture. Header bytes outside the block are preserved;
they are **not** certified by this check. Fixed serializer roles/order cannot be
rearranged without reviewing the corresponding handwritten C argument lists.

Before adding a mutation, review its stable enum identity and save layout, native
handler and call site, telegraph, bounds/cost/eligibility, director behavior,
prompts/packs, replay bytes and RNG draw order. Regenerate, run the contract and
native tests, and obtain independent review. The disposable fourth-row test
proves unchanged core C/Python consumers can use another existing-rule row; it
does not authorize a production fourth mutation or synthesize new game physics.

The frozen production oracle and pre-refactor seeded random bytes are independent
of the source. Do not regenerate them to bless a maintenance behavior change.
Consumer-bypass tests deliberately leave generated outputs fresh: generation
agreement alone cannot establish correct parser, admission, UI or IO behavior.
Existing native physics, restore, CHAOS-off and replay acceptance remain required.

Intentional legacy differences remain: internal C `future` is not a wire ACK
reason; future requests consume no ID and emit no ACK. Ambient has no C sanity
cap, while the director uses 100. V1 events preserve unknown top-level fields;
requests and present vitals are closed. ACK id-zero rows retain their permissive
legacy cross-field semantics. Event string caps count Python characters when
passed a string, bytes when passed bytes; requests first encode to bytes. The C
writer is not an event vocabulary validator. V2 observations remain separately
handwritten historically. That extraction's byte freeze is historical; the
explicit policy-2 changes above intentionally version accounting and layout.

## Transport and activation

Build with `make -j4 install CHAOS=1` (default); `CHAOS=0` compiles no-op
hooks. Switching the flag rebuilds objects. I/O is **opt-in**:
`NYARLATHACK_RUN_DIR=/absolute/private/existing/directory`. Use a fresh,
owner-only directory for each new game; reuse it when restoring that game.
Never share it between games. Without this variable there is no director I/O.
The engine never creates the directory. Files are regular, non-symlink files;
create the directory yourself with mode 0700. No network calls.

* `events.jsonl`: append-only engine observations and acknowledgements.
* `whisper.json`: one request. Writer writes a temporary file in the same
  directory, flushes it, then atomically renames it. Never overwrite an
  unacknowledged request. The engine does **not** remove the mailbox.
* `whispers.jsonl`: engine admission journal, written and flushed before
  telegraph/effect. Contains the complete accepted request and application
  turn/safe index. Not a model input.

A missing mailbox means unchanged play. At most one request is handled at a
safe point, without waiting. A request is considered only at its exact
assigned safe index (#5): earlier polls leave it pending and later ones reject
it as missed; the engine never retimes it. For next-use envelopes the origin
binding is engine-owned: if the named origin was replaced by a newer
same-family, delivered, same-run origin (on any level, #200 C) within the origin
lifetime, the engine binds to that origin at the same safe index and records
both the published and the bound origin in the receipt (#177 option 1; see
[next-use ordinary path](next-use-ordinary.md#origin-binding-rebind-to-the-newest-origin-177-option-1)).
The origin's level is not compared with the safe point's: the program is
installed on the level where it is admitted and ends when the player leaves it
(#200 A; see [where the effect lands](next-use-ordinary.md#where-the-effect-lands-200-option-a)). Failed transport/journal writes fail closed for
new admissions. Previously admitted effects continue until expiry. There is no
crash-transaction guarantee across the OS filesystem and a game save: restore
is rollback to the save, not recovery of an unsaved process. Journals may
contain a preflight admission whose process terminated before application.

## Request schema (all and only these fields)

```json
{"v":1,"id":1,"mutation":"ambient","value":1,"duration":0,"telegraph":1,"at":1}
```

The entire file is at most 512 bytes, optionally surrounded by JSON whitespace.
Exactly one flat JSON object is allowed, with each key exactly once, in any
order. `v`, `id`, `value`, `duration`, `telegraph`, `at` are canonical nonnegative
JSON **integers**, maximum 2147483647; no signs, leading zeroes, decimals,
exponents, booleans or numeric strings. `v` must be 1. Keys and mutation are
literal ASCII strings: escapes/Unicode are intentionally not part of this
bounded protocol. Embedded NUL, raw control characters inside strings,
unknown/missing/duplicate keys, nested values, trailing JSON and oversized
files are rejected. External `cost` or `cruelty` fields are rejected.

`id` is 1..2147483647 and strictly greater than the persistent `last_id`.
Every statically valid request processed at its target (even a dynamic
rejection) consumes its ID. Duplicate/stale requests never apply again.
Malformed requests have acknowledgement ID 0 and consume no ID.

`at` is the **exact persistent safe-point index**, 1..2147483647. Future requests
remain pending without acknowledgement; missed indices reject `schedule`.
Publish ahead of time: a sidecar observing safe point N should target a later
index, not race the current poll. The game never pauses awaiting a director.
There is no `at: 0` sentinel or late-request repair. The launcher may publish
a fixed pack before game startup, but it does not change an assigned index.

## Registry (engine-owned prices and messages)

| mutation | value | duration (game turns) | telegraph | cost | dynamic eligibility |
|---|---|---|---|---|---|
| `ambient` | 1, 2, or 3 | 0 | 1 | 0 mechanical / 1 cosmetic | conscious/living; unused value; 50-move spacing; lifetime cap 3 |
| `ward_efficacy` | 50 | 1..50 | 2 | 3 | Sanity <=80; no active ward effect |
| `hunger_rate` | 2 | 1..50 | 3 | 3 | Sanity <=90; ordinary food metabolism; no active hunger effect |
| `door_reluctance` | 50 | 1..300 | 4 | 1 | no active door effect |
| `night_market` | 1..7 | 0 | 12 | 2 | immediate invitation, no saved rule slot |
| `expectation` | 1..6 | 0 | 13 | 0 | the Understudy is playing, nothing is expected yet, and the hero has that habit |
| `script` | 1..3 | 0 | 14 | 0 | that is the act to come, it has no script yet, and a valid one is waiting |

`expectation` only names a habit: 1 hand, 2 stride, 3 blow, 4 patience, 5 voice,
6 way out. The engine counts habits from the start of the game, turns the
hero's own rate into a number, judges it over the next 120 steps and owns all
that follows (`src/chaos_understudy.c`). It refuses, as `ineligible`, a habit
the hero has not shown, one already learned, doors on a floor without any, and
anything while an expectation, a rest of 25 turns or an entrance is under way.
It is free, because saying it changes nothing. The launcher enables the
Understudy for new adaptive games with `NYARLATHACK_UNDERSTUDY=1`; the save
keeps the choice. Set it to `0` to start a game without it.

While it plays, the engine also polls the mailbox every 12 turns, as the safe
point `lull`. When it is open to a new expectation it first writes a `habits`
event: public tallies of each habit and a bit mask of those it has learned.
`expectation` events record `habit:expects|right|wrong|lapsed|taught|untaught:n` and
`understudy` events its glimpses, calls, entrances and endings. `poaching` and
`poached` are a kill it stepped in for, and got, between the acts. `heard` is a
glimpse in the dark.

`script` takes up one act for the Understudy from `understudy-<act>.txt` in the
run directory. The engine reads and checks the file before it accepts, keeps
exactly those bytes in the save, and never opens it again. The file is private
(mode 0600, one link) and at most 720 bytes:

```text
act 1 cue 4 manner 1
<call>
<enter>
<right>
<wrong>
<beaten>
<wins>
<about>
```

Each line is 1..90 printable ASCII characters without quotation marks,
backslashes, brackets, `<>|%` or `--`, so no line can pass for the game's own
voice or a prompt. All seven are only ever printed inside quotation marks.
`about` is what the hero did to earn the act, or `-`. They find it on a page in
their own hand when they beat it.

| Number | `cue`: it calls when the hero | `manner`: how it plays the scene |
|---|---|---|
| 0 | is ready for it | `duel`: straight at them |
| 1 | reaches a floor | `stalk`: copies their steps from 3 to 6 squares away for up to 20 turns |
| 2 | kills something up close | `ambush`: starts beside them with three quarters of its health |
| 3 | waits or searches | `chorus`: two of it, and one is empty |
| 4 | opens a door | |
| 5 | reads, prays or zaps | |

A cue that never comes is no way out: after 120 turns it comes anyway. The
event `understudy script:<act>:<cue>:<manner>:<hash>:<about>` records what was
taken up. To replay a game, put its `understudy-?.txt` files next to the whisper
log.

`witnessed` events are what the Chaos saw the hero do (`src/chaos_witness.c`):
`killed:jackal:spear`, `robbed:jackal`, `bled:jackal`, `left:kitten`,
`stood:altar`. They hold only what the player was shown, under the name the
hero knows it by. An
unidentified thing keeps its label. A name the player typed, something unseen
and anything met while hallucinating are left out. They change nothing in the
game. The last one, `died:jackal`, `died:double`, `starved` or plain `died`, is
for the next game.

`earlier-lives.jsonl` in the game directory keeps up to 20 finished lives: role
and race, turns, and the five deeds that say most. A new adaptive game copies
the last one to `earlier-life.json` in its run directory, and a restore reads
that copy. Only the script writer reads it, so a replay needs just the script
files. Neither file holds the hero's name.

The Night Market costs the director two points even on refusal. A player
who declines pays nothing. While the Understudy is learning, each of the first
six stalls gives a larger boon for one habit it does not have yet, and stall 7
returns the last one it learned in exchange for alerting the floor. Otherwise,
with at least 54 Sanity, the first six stalls
offer searching, monster detection, healing, energy regeneration,
displacement or speed for 4 Sanity. At most 96 Sanity, stall 7 offers 4
back in exchange for alerting the floor, so two purchases cost 4 net
before the game's own Sanity recovery. Two prior purchases are the
offline director’s condition for proposing that exchange. C checks Sanity,
timer bounds and metabolism, asks the player with a default of no, then
records the outcome. Existing game timers own the benefits.

`ward_efficacy` halves (rounding down) completed ward counts **only in the
monster fear checks in `onscary`**. It does not erase engravings, affect
Elbereth/Lolth, modify immunity checks elsewhere, or draw random numbers.
`hunger_rate` multiplies ordinary food consumption by two in `gethungry`,
not ring hunger or energy consumption. Inediate, clockwork and Incantifier
forms are excluded; subsequent polymorph suppresses the effect while ineligible.
These are actual engine rule changes, not message-only handlers. Spawn weighting
is deliberately deferred to avoid the complex cached generation tables.

Telegraph 1: “A distant whisper brushes against your thoughts.”
Telegraph 2: “The lines of your wards seem thin and uncertain.”
Telegraph 3: “An unnatural hunger coils in your stomach.”

Ambient messages 1..3 respectively: “The shadows lean closer.”,
“Something beyond the walls listens.”, “For a moment, silence has teeth.”
All strings are engine constants. A telegraph is journaled and delivered through
`pline` before installing an effect (or displaying ambient text). No model text
is passed to the terminal. The synchronous UI API has no error return; a process
termination during display installs no subsequent effect in that process.

## Budget, expiry and persistence

Base capacity = `2 + floor((100-clamp(Sanity,0,100))/10)` (2..12).
Available budget = max(0, capacity - **lifetime spent**). No periodic refill;
Sanity healing/loss cycles do not refund spending. `reserved` is the sum of
unexpired active costs, informational and always <= spent. Expiry releases
reserved cost, **not spent**. Ambient uses only the separate cosmetic allowance.
Whispers at registry prices, curio admission (1), a successfully spawned
haunt (2) and next-use programs (1 per operation) share that allowance. Curio
placement and its three uses do not charge again; failed later placement does
not refund admission. Failed curio validation/evidence or failed haunt spawning
spends nothing. Final receipt failure does not refund an already committed
admission. Existing `pre_admitted` and `admitted`/`accepted` events show the
pre- and post-charge budget; no extra spend rows or whisper IDs are introduced.
Expiry refunds none of these spenders.

### Pacing (#164; on by default)

New games start with `pacing = 1`. Set `NYARLATHACK_PACING=0` when
starting a game to use the base formula for its entire run. The choice is
saved and survives changes to the environment.

**Early progress** keeps the values Sam chose on 2026-09-29 after the
[#164 measurement](evidence/budget-v2-164/). Add the following credits
to base capacity and cap the sum at 12.

- Add 1 per new deepest level beyond DL2 through DL6, up to 4 points.
  The engine uses the depth the player sees (`deepest_lev_reached`).
- Add 1 for each source that delivered at least once, up to 2 points.
  A visible hound step, a curio use and a witnessed or applied next-use
  effect each count once. A warning alone earns nothing.

**Deep milestones** add 3 points of lifetime capacity every four levels
beyond DL6. The first is DL10, followed by DL14, DL18 and so on through
DL46. Ten milestones add at most 30 points. A jump across several
milestones earns all of them, subject to the same spending limit.

**Spending per level** is capped at 3 points between one new deepest level
and the next. Returning to a known depth, waiting and letting an effect
expire leave both spending counters unchanged. For example, at Sanity 80
with two witnessed credits and 10 points spent at DL9, reaching DL10
allows 3 more. Spending them all leaves zero at DL11 through DL13 if
Sanity stays the same. DL14 unlocks another 3.

The engine computes `capacity = min(base + descent + witnessed, 12) + milestones * 3`
and `budget = max(0, min(capacity - spent, 3 - level_spent))`. The constants
come from the `pacing` section of `chaos/protocol_contract.json`.

**Save compatibility** uses the existing version 5 state layout.
The saved `pacing` value advances from 1 to 2 only on reaching a new
deepest level of DL10 or deeper. An older version 5 save already at DL13
keeps its old allowance on restore and earns both milestones upon first
reaching DL14. A save with `pacing = 2` retains its deepest level and both
spending counters. Use the matching build to replay older runs. Earlier
builds cannot read saves with `pacing = 2` or events with `spent` above 12.

At most two active effects, at most one of each rule type; no stacking or refresh.
An effect installed on turn T lasts for `[T, T+duration)`; rule queries check
expiry even between safe points. No mutation deals immediate damage or changes
raw player stats. No effect is admitted during death or negative-multi sleep.

Save/restore includes spent/reserved, last ID, sequence and safe counters, active
values and absolute expiry turns, cosmetic mask and last delivery turn, and the
pacing fields (#164). No state goes into bones. CHAOS-on and -off
save layouts have distinct version checks and are rejected across that boundary.
The mailbox is external; replaying an already-consumed ID after restore cannot
apply twice. A future request at the time of save remains pending until its
saved target index. Old saves made before this extension are incompatible with
CHAOS-on builds (use CHAOS=0 to load stock saves).

## Next-use program policy v3 (M2 contract; single-journal gate)

Status: **engine sequential admission, per-program journals and resume implemented.**
Sam chose these cap-three rules in
[`proposals/multi-whisper-arc.md`](proposals/multi-whisper-arc.md), decisions
1–3 and 7. `next_use_programs` generates `CHAOS_NEXT_USE_PROGRAM_CAP` and
`NEXT_USE_PROGRAM_CAP`. Native state v5 saves the count, last ordinal/id and
terminal event boundary. The temporary single-journal gate is removed together
with ordinal journal paths and saved closed-journal validation.

`chaos_next_use_safe_opportunity` checks terminal state, a COMPLETE writer
acknowledgement (or a rejected attempt without a runtime), a completed origin
strictly after the terminal event, and count below three. The single runtime
is reset only after durable terminal closure, when a due envelope is consumed.
The director still publishes only ordinal 1 until PR 4. Real-game multi-program
tests use fixtures or hand-placed later envelopes, not a multi-program director.
See the [Tier A evidence](evidence/next-use-program-journals/README.md).

Policy v3 lets a game run up to **3** next-use programs, **strictly one after
another**:

- **Opening rule.** A next-use admission opportunity opens at a safe point only
  when all of these hold:
  - no program is installed, or the installed one is terminal (completed,
    level departure, origin evicted or expired, program expired, invalid
    callback, identity unsafe) and its journal is closed;
  - fewer than 3 programs have been *settled* in this game;
  - the envelope binds a **fresh origin** (below).
- **Settled counts attempts, not successes.** As in policy v2, a program is
  settled once its envelope is due and evaluated at its safe index, whether it
  is admitted or rejected (budget, origin, companion, telegraph, schema). A
  rejected program uses one of the 3. This keeps "no retry" from policy v2: a
  refused program is never retried or retimed.
- **Fresh-origin rule.** Program *k* > 1 may bind only an origin whose
  completed observation has a sequence number greater than the event that
  terminated program *k* − 1. One whistle or fountain use can never fund two
  programs. The #177 rebind to a newer same-family origin still applies, under
  the same rule.
- **Identity.** The engine identifies programs by **ordinal** *k* = 1, 2, 3,
  which it saves. The envelope's `id` (the host's publication id, `last_id + 1`
  of the completed origin's event) is *not* unique across programs: no
  mailbox request need be consumed between two programs, so two programs can
  carry the same `id`. The engine therefore never uses `id` to order programs;
  it keeps it only to bind each program's journal and receipts. Envelope files
  are named by ordinal: `next_use-envelope.json` stays program 1, so policy-v2
  run directories read unchanged, and later programs use
  `next_use-envelope.<k>.json` for *k* = 2, 3. The engine reads only the
  ordinal it expects next, so a stale or early envelope cannot be applied to a
  later program.
- **Unchanged.** Cost 1 per operation, engine-owned telegraph, origin lifetime
  300 moves, program lifetime 100 moves, pacing and the per-level cap (K = 3),
  first-come with M1 mutations at the same safe point (decision 4), no
  witnessed credit for M1 mutations (decision 5), and witnessed credit once per
  source, so a second program earns no new capacity.

**Save impact (decision 7).** Native state moves from **4 to 5**; next-use
snapshot stays **v6**. A rejection consumes an attempt even when no runtime
snapshot exists, so the count belongs in `u.chaos`. Its fields are
`next_use_count` (0..3), `next_use_ordinal`, `next_use_id`, `next_use_terminal`
and `next_use_terminal_seq`. The old attempted byte remains a consistency
check, not admission authority. Restore rejects ledger/runtime mismatches,
including an active ledger without its runtime. Old saves are refused and
preserved, never migrated; incompatible native headers do not offer deletion.
No state goes into bones.

**Per-program journals.** Program 1 keeps `next_use-journal.jsonl`; later
programs use `next_use-journal.<k>.jsonl`. Each is an independent chain with
unchanged 8 MiB / 4096-transition bounds. The hashed header `program_ordinal`
and shared receipt file's `program_ordinal`/`program_id` distinguish repeated
IDs. Rejections consume ordinals without creating runtime journals.

The outer next-use save carrier is **NUS2**: current presence/snapshot,
settled ordinal, then at most two earlier optional COMPLETE value snapshots
indexed by ordinal. They are closed evidence, never executable runtime slots.
State stays v5 and each value snapshot stays v6. The ordinal must match the
native attempt ledger; old NUS1 saves are refused and kept, never migrated.
Restore validates earlier chains against their saved identity/bytes/cursor/hash,
then the current exact prefix before attaching a writer. Missing, truncated,
replaced or invalid earlier/current journals fail capture closed and prohibit
later admissions; paid gameplay is not rolled back.

`chaos.next_use_journal.read_journals(paths)` checks an explicit ordered list.
Historical single-journal headers remain readable. Only an explicit
`allow_open_last=True` accepts an open final prefix. Supply the expected files,
not a glob that could hide a missing journal. Structural validation does not
claim durable acknowledgement or native semantic replay.

**Schedule file.** `next_use-schedule.jsonl` keeps its bounds (32 rows, 256
bytes per row, 16 KiB) and keeps its first 32 rows. Measured against the #1
paired sweep
([`measurements/next-use-schedule-bound-m2/`](measurements/next-use-schedule-bound-m2/README.md)):
11–12 of 100 Bard games already fill the file with one program, at turn 1,123
or later. In the 44 kept games with an admitted first program (the sweep kept
logs only for games that published a door whisper), the bound never changes
whether program 2 has a fresh origin: it trims fresh rows in 7 games but
leaves at least 8 in each. Once the file is full, new rows fail closed as today.
Raising the bound is a separate decision.

### Recurrence repair (B)

Sam chose option B of the [unfelt diagnosis](measurements/arc-unfelt-diagnosis/)
on 2026-10-02. It changes only programs 2 and 3; program 1 is unchanged.

- **Effect authored.** The director never authors quiet for a later
  program. Its menu for program 2 or 3 drops the `quiet` row, so the seeded
  choice picks among effect rows only. Program 1 keeps its seeded choice. The
  engine still validates and admits the envelope exactly as before: budget,
  fresh origin, telegraph, terminal before next, cap 3.
- **Companion at the whistle only.** Admission no longer rejects a later W
  program for having no qualifying companion on screen (`no_companion_in_view`,
  #196 C3). The whistle-time check stays: when the player whistles with no
  qualifying companion, the capture is suppressed and the program completes,
  as for program 1.
- **Lifetime 300.** A later program lives 300 native moves instead of 100.
  The origin lifetime (300) is unchanged.

**Carrier.** The envelope's existing `ttl` field carries the rule. Program 1
must declare 100. A program 2 or 3 may declare 100 (the pre-repair rules:
admission companion check, 100 moves) or 300 (repaired). The engine validates
the value against the ordinal and saves the resulting `program_expiry`, so a
restored program keeps the rules it was admitted under. No new saved field is
needed: native state stays **5** and the next-use snapshot stays **v6**.

**Old saves.** A state-5 save from before the repair restores and continues
under the pre-repair rules. Every program it already admitted was admitted
with a 100-move lifetime, which the engine still accepts. The director that
continues it publishes its later envelopes from the run's recorded choice:

- an `ordinary-choice.json` **v3** record (written before the repair) keeps
  the pre-repair director: seeded quiet-or-effect choice and `ttl` 100, so the
  engine keeps the admission companion check;
- a fresh ordinary run writes **v4**, whose `m2` object adds `repair`
  (equal to `enabled`); restore follows it;
- a run directory with no record (before #198) keeps explicit flags only and
  has no later programs.

This is not refuse-and-keep: nothing in the saved layout changed, so there is
nothing to refuse. The rule that applies to an old save is "continue under the
rules it was recorded with".

### Public program receipts (M2 PR 4)

`next_use-lifecycle.jsonl` is a diagnostic-only public terminal boundary. Each row
has `next_use_lifecycle_v: 1`, `program_ordinal` (1–3), `program_id`, `terminal_seq`
(the exact public event boundary), `reason`, and `journal_closed`. Reasons are
`completed`, `level_departure`, `origin_evicted`, `origin_expired`,
`program_expired`, `invalid_callback`, `identity_unsafe`, or `rejected`. Admitted
programs emit only after the terminal chain is durably closed and acknowledged.
A settled refusal emits `rejected` with `journal_closed: false` (no journal).
At most three rows. Missing, partial or invalid receipts cannot grant permission
to advance. These files are not save authority; diagnostic failure cannot change
engine state, RNG, capture status, or admission.

`next_use-felt.jsonl` projects only witnessed W and remapped F deliveries:
`next_use_felt_v: 1`, `program_ordinal`, `program_id`, `family` (1=W, 2=F), and
`root_seq` (public action root). At most two rows per program, after journal
acknowledgement. No monster identities, private clocks or runtime snapshots.
Post-run metrics join that root to an actual public notice for its turn and
level. A receipt without a visible notice is not a felt event.

M2 ordinary records use `ordinary-choice.json` v3: v2 fields plus
`m2: {"enabled": true, "cap": 3}`; enabled follows the recorded next-use choice.
Restore follows that record, including opt-out. V1/v2/no-record restores retain
one-program scheduling; a fresh nonordinary run remains opt-in/single-program.
Program 1 keeps its original envelope filename; later programs use `.2.json` and
`.3.json`. The next origin's completed `end_seq` must exceed the previous
`terminal_seq`. There is one seeded decision per program: the original seed for
program 1, seed + ordinal − 1 thereafter. Existing publications are never
rewritten, even after refusal or expiry. Missing receipts wait rather than
retiming. Abstention/malformed input stops the director, without fabricating an
engine attempt. The engine's existing cap/fresh-origin guard stays authoritative.

## Events and acknowledgements

By default, each event is one v3 JSON object plus newline. Envelope fields are:
`v` (3), mandatory `cosmetic`, `seq` (persistent increasing integer), `turn` (engine moves), `safe`
(persistent safe counter, initially 0), `event`, `phase`, `detail` (escaped
strings), `sanity`, `insight`, `budget`, `spent`, `reserved`, `last_id` (integers).
No inventory IDs, hidden dungeon state, RNG seed or draws are present.

New writers also include `vitals`, a bounded object containing exactly `hp`,
`hp_max`, `power`, and `power_max`: player-known hit points and energy, using
the same values shown by the status line. Health selects the current polymorph
form when applicable and clamps negative current health to zero, exactly as
`bot2str` does. Power may be negative, as in the status display. Python validates
32-bit integer bounds (no booleans); only power may be negative. No naming,
identification, hallucination rendering or random draws are needed. Readers
accept older events without this optional object. This transient observation
extension does not change the player save layout or request schema.

Action `event`s: `eat`, `read`, `zap`, `apply`, `pray`, `kill`, `level_enter`,
`level_leave`, `sanity`, `insight`, `death`, `sleep`; `phase` is `attempt` or
`result`. An attempt is not a success (cancellation, lifesaving and failed
commands exist). Generic action details intentionally omit item/monster
identities instead of risking identification/hallucination RNG side effects.
`death` reports final termination, including quit/escape as indicated by detail.
`session`/`result` begins a process; it is not a new-game reset on restore.
An explicit negative response to the prayer confirmation prompt emits
`pray`/`result` with detail `cancelled`, without a new safe point or turn.
The existing eligible prayer emits `pray`/`attempt` with detail `confirmed`;
it does not claim that the god granted a benefit. The director exposes only
these exact phase/detail combinations as a `prayer` enum. It still drops all
other detail strings, acknowledgement extras and arbitrary keys from model
context; validated vitals are retained in the bounded recent history.

Safe points: `safe_point`/`result`, detail `level_enter`, `pray`, `sleep`,
`sanity_threshold` or, while the Understudy plays, `lull`. Initial level entry
counts. Prayer polling occurs only after
confirmation and prayer eligibility; sleep polling occurs immediately before
sleep. Sanity thresholds are 20-point buckets observed at a turn boundary;
changes inside callbacks are deferred to that boundary (no reentrant admission).
Crossings coalesce: at most one threshold safe point per observation window,
in either direction, even across multiple buckets. A second observation with
unchanged Sanity creates none. This deliberately avoids a burst of admissions.
All safe points expire effects before admission. `safe` increases even with no
mailbox; the snapshot is emitted immediately before polling.

`ack`/`result` uses `detail` = reason and adds `id`, `status` (`accepted` or
`rejected`), `mutation`, `value`, `duration`, `telegraph`, `at`, `cost`, `cosmetic_cost`, `expires`.
Malformed acknowledgements use empty mutation and zero request fields.
Reasons: `ok`, `schema`, `oversize`, `duplicate`, `schedule`, `budget`, `active`,
`ineligible`, `log_failure`, `cosmetic_budget`, `cosmetic_cooldown`,
`cosmetic_repeat`. Valid rejected requests quote both registered tariffs without
debit; malformed id-zero/unknown-mutation sentinels quote zero for both.
The admission journal uses the same request fields
plus `v:1`, `policy:2`, both tariffs, expiry, `turn`, `safe`; it records status `admitted`. `telegraph`/`result`
precedes `ack` accepted; `expiry`/`result` records effect name.

## Opt-in selected-action observations (current v4, historical v2)

Set `NYARLATHACK_OBSERVATIONS=1` **on the game process**, together with the
normal private `NYARLATHACK_RUN_DIR`, in a `CHAOS=1` build. The flag is read once
at `chaos_start`; absent or any other value means off. Healthy event transport
is required. Off emits ordinary v3. On adds
v4 records to the same `events.jsonl` and authoritative sequence, not a second
stream: an `enabled` marker immediately precedes each process's v3 `session`.
Ordinary `parse_event`, `State`, `EventReader`, replay and authoring readers reject
observation rows (v2 or v4); do not feed opt-in logs to them. The separately approved, explicit
`chaos history` pilot consumes mixed history; it is not the default director and
registration does not extend its hunger policy or model choices.

Historical v2 has exactly these envelope keys:
`v,seq,turn,safe,event,phase,detail,sanity,insight,budget,spent,reserved,last_id,vitals,observation`.
`v` is 2, `event` is `observation`, and `detail` is empty. `vitals` is mandatory,
with the four status fields defined above. Numeric fields retain the 32-bit
integer bounds (no booleans); `seq` is positive, Sanity is at most 100,
`budget/spent/reserved` at most 12, and reserved cannot exceed spent.
`observation` has exactly `operation,stage,root_seq,fact`. Duplicate/extra keys,
nonfinite numbers and illegal enum combinations reject. Requests remain v1.
Current v4 has the same exact observation fields plus mandatory `cosmetic`,
with `v:4`. Both v4 and its ordinary partner v3 allow lifetime `spent` up
to 42. The upper bounds on `budget` and `reserved` remain 12.

| stage | operation | root_seq | fact | phase |
|---|---|---|---|---|
| `enabled` | `none` | 0 | `none` | `result` |
| `started` | `whistling` or `fountain_drink` | 0 | `none` | `attempt` |
| `notice` | same as root | earlier root's sequence | allowed fact below | `result` |
| `completed` | same as root | earlier root's sequence | `none` | `result` |
| `blocked` | `fountain_drink` | earlier root's sequence | `none` | `result` |

A root is the `started` record itself: zero is not a guessed future sequence.
It is established only after successful append and filesystem synchronization.
Its envelope captures public context **before** the selected native call;
a notice captures context at delivery; a terminal captures context **after**
return. These are snapshots, not automatic causal deltas or effect attribution.
One transient root permits at most one notice and one terminal, in that order,
linked within the same operation, turn and session. A replacement root, session,
level boundary or death ends attribution. No terminal is appended after final
death. Failed observation transport suppresses records, never cancels the native
action; a physically written line whose synchronization failed is not proof of
commitment. A parser cannot reconstruct that transport failure from bytes alone.

`completed` means the selected routine returned, not success, survival,
identification or pet obedience. `blocked` means the native fountain reach guard
ran, not player cancellation. Missing terminal means **incomplete**, even with a
notice; completed without notice means unknown selected-notice coverage, not
“nothing happened.” Selection cancel, unsupported apply, fountain decline,
no-mouth and Levitation bypass create no selected root. Decline can continue to
actual inventory-potion consumption in the same native call; that remains outside
this observation slice. A low-level reach-guard fixture is not a normal confirmed
drink through the prompt.

| operation | allowed notice facts | what is witnessed |
|---|---|---|
| `whistling` | `sound_high`, `sound_shrill`, `sound_normal`, `sound_strange`, `sound_humming` | selected native message wording |
| `fountain_drink` | `water_refreshed`, `water_foul`, `cannot_reach` | selected native message wording |
| `fountain_drink` | `detection_presented` | native blocking map presentation |

Message evidence requires rendering through the native terminal (TTY) callback,
not merely calling `pline`. NOSHOW/NOREP, pre-window fallback and WIN_STOP before
rendering can suppress a notice. A stop after rendering does not undo delivery.
Unsupported or wrapped callbacks retain normal output but produce no certified
notice. Map evidence requires the native display, glyph, clear, cursor and text
callbacks and actual map presentation; an empty detection branch is not enough.
Action-bound tokens prevent nested/replacement actions from stealing a notice.
No claim is made about every window port or whether a human perceived the output.

Whistle tones do not reveal ordinary/magic identity, curse status, hearing or
companion response. Fountain notices omit fate, magical flags, entity locations
and hidden eligibility. No names, targets, coordinates, arbitrary text or model
handles are exported. Other fountain outcomes may complete without a notice.
The hooks add no random-number-generator (RNG) draws, naming, identification,
rendering calls or safe-point polling. Native actions may themselves draw RNG;
purity compares equal draws and aftermath, not zero draws. Shadow observations
are suppressed. Scope is transient, not saved; no new gameplay effect, budget,
Lua, Luna, recurrence or save-layout mechanism is introduced.

Implementation anchors: [scope and snapshots](../src/chaos_engine.c),
[bounded writer](../src/chaos_io.c), [message delivery](../src/pline.c),
[map delivery](../src/detect.c), and [offline validation](../chaos/episodes.py).

## Offline episode projection and limits

The separate `chaos.episodes` API accepts historical v1/v2 or current v3/v4 histories:

- `parse_episode_event(raw) -> dict` validates one row, not chronology, native
  delivery or authenticity. V2 has a 4096-byte row cap; v1 retains its existing
  parser semantics, optional vitals and unknown top-level keys. A parsed legacy
  row is **not** redacted public context.
- `project_episodes(raw: bytes) -> dict` requires complete nonempty,
  newline-terminated history from `session/result/new`, optionally preceded by
  the enabled marker. Sequences start at 1 and are contiguous; turn, safe,
  spent and last_id cannot roll back. Restore sessions and enabled markers must
  form a valid chain; action records require that session's marker. References
  cannot cross attribution boundaries; records after final death reject.
- `snapshot_episodes(path, *, checkpoint=None) -> (public, proof)` reads the run
  directory's `events.jsonl` without writing or repairing it. The directory must
  be owned mode 0700, the file owned mode 0600, regular and single-link; symlink
  traversal rejects. It reopens/rechecks the supplied target. Host-only proof is
  `{directory,event:{identity,length,sha256}}`, with device/inode pairs as
  identities. A checkpoint verifies the same resource and exact consumed prefix;
  append is allowed, replacement/rewrite/truncation is not. Only the checked
  prefix is projected; even with a checkpoint the whole file must fit the byte
  cap. Proof is local integrity evidence, not a signature, hostile same-user
  authentication or future immutability. Keep it separate from public output.

Full validated history is capped at **16 MiB and 50,000 events**; do not truncate
it to make it fit. The public window keeps the **newest 32 selected roots in the
latest session**, resetting on restore. This is summary reduction, not partial
log validation. Output has exactly `episode_context_v:1`,
`scope:"selected_whistle_fountain"`, `lookback_roots:32`, `episodes`, `coverage`.
There are at most two groups, sorted by operation. Each is
`{operation,count,saturated,evidence}`; only completed roots with a notice qualify.
Each evidence entry is `{root_seq,notice_seq,end_seq,fact}`; retain at most three:
the first two and latest qualifying roots, ordered by root sequence.

Coverage has exactly `incomplete`, `blocked`, `completed_without_notice`,
`omitted_roots`, each `{count,saturated}`. All counts cap at three; saturation
means **strictly more than three**. Coverage concerns retained roots except
omitted_roots, which counts evictions since the latest session. Counts describe
actions, not distinct targets or future eligibility. Incomplete notices remain
in the raw history but are not positive episodes. Canonical ASCII JSON output
is at most **4096 bytes**, failing rather than clipping if exceeded. No hidden
facts, host identities, reward scores or editorial narrative enter this summary.
See [usage](../chaos/README.md#offline-selected-action-observations) and the
[bounded acceptance ledger](haunting-observations-evidence.md).

## Live acknowledgement boundary

An already-running director retains a copy of its exact outstanding request.
The engine consumes its identifier and emits a telegraph before presentation
finishes and the acknowledgement is written. During that narrow live interval,
the director waits only while the mailbox is unchanged and the observed
telegraph, mutation, safe index and last identifier match the known request.
This is **not acceptance**: the mailbox cannot be overwritten and no retry or
retiming is permitted. A matching acknowledgement is still required to proceed;
the existing runtime cap bounds a missing acknowledgement. Changed/deleted mail,
mismatched acknowledgements and incompatible progress fail closed. Startup has
no trusted live-request copy and retains strict reconciliation checks.

## Replay boundary

A reproducible run requires engine binary/data version, both RNG seeds and
controlled wall clock/timezone, initial options/role/race/gender/alignment,
player inputs and their order, terminal dimensions, starting save/bones/data,
and exact accepted request turn/**safe index**. Raw seed + whisper text alone
is insufficient. Stock `setrandom` seeds `random` from clock plus `/dev/urandom`
and `rand` from clock; `check_reseed` later reads fresh entropy for both seeds
and reseeding intervals. All these entropy reads must also be controlled or
recorded. Time affects moon/night rules. The test harness uses
an explicitly test-only preload interposer for stock and instrumented builds.
Private diagnostics and manifests are never director events. Full gameplay
replay/regression evidence is separate from protocol unit tests.

## Shared observation registration

The `observations` section of `chaos/protocol_contract.json` describes operation,
fact and stage identities, native message/map witnesses, family `allow_blocked`,
fact `implies_blocked`, public grouping and reviewed file/symbol/role hook
provenance. Hook references are **review-only**: the generator checks lexical
syntax and duplicates, not file existence, symbol existence, call placement or
native execution. References generate no hooks. The independent #33 upstream
lexical inventory and human source review remain required; neither proves native
delivery. Channels select the two fixed supported witnesses, not arbitrary
pluggable witness implementations. The existing generator emits header row macros
and Python metadata;
`chaos_protocol.c` owns constant tables and row-local validation. Engine root
lifetime, native delivery and projector chronology remain separate trust layers.

Build-time caps are 16 families, 64 facts and 31-byte ASCII names. Production is
still exactly two families/nine facts, scope `selected_whistle_fountain`, 32 roots,
count cap three, first-two plus latest evidence and 4096 public bytes. Family
permission for explicit blocked terminals is distinct from a blocking notice;
only cannot-reach implies blocked. No runtime JSON, saved fields or Lua API.

For an isolated extension, append reviewed rows to a temporary contract, use a
fixture-specific scope and honest test-harness provenance, regenerate/check both
outputs, and exercise unchanged C scope/IO and isolated Python projection. A
real action needs separate approval, upstream seams and native/privacy proof;
registration does not authorize new model choices or presentation channels.
