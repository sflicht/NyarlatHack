# Reassessment: the browser-tiles branch before a PR

Status: review for Sam. Docs only. Verification tier B. Player-visible delta:
none from this file.

The branch adds 28 commits from 12–13 December 2026, made with GPT 6.3 Astra,
plus three fix commits from this review. It is about 10,300 added lines over
140 files. This note says what the branch does, what holds up, what doesn't,
and which decisions are Sam's before it becomes a pull request.

## What the branch adds

| Area | Where it runs | What the player meets |
|---|---|---|
| Browser play | native (`chaos play --browser`) | Tiled map, touch travel, gestures, tappable commands, item art, `#improve` |
| Adaptive director | native and standalone | Replaces the fixed menu for fresh games. Offline. Picks a market stall or a timed rule from public events |
| Night Market | engine (`src/chaos_market.c`) | Seven stalls. Six sell a timed boon for 4 Sanity; the child returns 8 Sanity and aggravates the floor |
| Pacing v2 | engine (`src/chaos_protocol.c`) | Lifetime cruelty ceiling rises from 12 to 42 at depths 10, 14, … 46 |
| Hound pact | engine (`src/chaos_haunt.c`) | `#chat` (Bargain) tames the echo hound: free after stepping away and back or on an Elder Sign, otherwise 2 Sanity |
| `retrace.lua` | offline pack | A hound that follows the exact trail; not the default |
| Dreams, second voice, Echoes panel, hand-written curios | standalone only | 64-turn dream while alive or after death, Astral "Counterfeit ascension", pronoun distortions, curios that remember the hunt |

The standalone edition runs the engine as WebAssembly in the player's
browser with a JavaScript port of the director. Its build (engine patches,
Lua, data generator, both Emscripten builds) lives on a private Site, not in
this repository.

No new model surface. With an author configured, curios and the model hound
work as on `main`. No API keys or provider changes. The local browser server
binds to 127.0.0.1 and checks Host, Origin and a token.

## What holds up

- **Browser play removes the biggest obstacle to playtesting.** In two months
  no human playtest of the terminal build happened (#44). A tiled, touch
  version Sam can open on a phone is worth more than any single mechanic here.
- **The Chaos is now present for the whole game.** On `main` everything the
  Chaos does lands on DL1–3. The market and pacing v2 give it one bounded,
  telegraphed, decline-for-free choice every few new floors, down to depth 46.
  That answers the main gap found in October: nothing after DL3.
- **Stall choice is legible.** Each stall answers a visible habit: doors →
  locksmith, whistles → bird seller, prayer → surgeon, reading → lamplighter,
  three kills → tailor, backtracking → cobbler. Urgent health or power comes
  first. "Recognizable in hindsight" (#26) without hidden state.
- **Engine discipline mostly kept.** No new RNG or clock sources, no new saved
  fields, every rule change telegraphed or confirmed y/n, boons through
  ordinary timers. Object tiles show appearance only, closing a tile-identity
  leak. Astra reports that the Python and JavaScript selectors agree on
  35,304 events in 256 logs (not recomputable from the branch; see 6).

## What doesn't

### 1. The Chaos has become a shop, and the price refunds itself

Most new interactions are offers that help the player. The "cruelty" budget
now pays for boons. The child closes the loop: buy twice (−8 Sanity), the
child returns +8, repeat. Over a game the market is Sanity-neutral, and its
only standing cost is aggravation every third offer. Each offer costs the
Chaos 2 points, so with pacing v2 a deep game can see up to about twenty.

#26 asks to "keep anti-farming, stacking and beneficial-effect limits" and
calls the Chaos a malevolent observer. A refundable price is not a bargain.

Options, in order of preference:
1. Make the price stick: the child returns less than two purchases cost
   (say +4), or returns Sanity at a price other than aggravation.
2. Make boons double-edged in ways the engine already supports (a boon with a
   matching timed rule: speed with hunger, searching with thin wards).
3. Keep it as is, and accept the market as a helper, not a threat.

**Decided.** Sam, 2026-12-15, answered about 23:26Z: "Cut the refund to 4".
The child now returns 4 Sanity and is offered only at 96 Sanity or less, so
two purchases and a collection cost 4 Sanity net. Engine, both directors,
tests and protocol docs changed together; the C harness and the browser
selector test fail if the old refund or limit returns. Double-edged boons
remain a possible follow-up after Sam has played.

**Correction, 2026-12-21.** That net cost leaves out the game's own recovery,
which this review missed. Stock dNetHack restores 1 Sanity every 100 turns up
to a limit set mostly by Wisdom and role. In [Hilda's recovered
game](../measurements/playtests/README.md) the limit was 96: her first purchase
stuck, and the next three were repaid within 400 turns with no help from the
child. A human Troubadour's limit is usually 57 to 75 at the start and at most
84 without equipment or effects, so from full Sanity the price is real there.
The refund cut stands. Whether the price needs more is a question for after Sam
has played.

### 2. Host-prescribed content, against the October direction

Sam, 2026-10-04: host-prescribed effects are "yet another nethack variant";
the point is model-made changes that respond to the player. Everything new
here is fixed text and fixed mechanics: seven stall scripts, four
hand-written curios, a second voice built from a fixed noun and integers.

The market is nevertheless the best surface yet for the model. Its mechanics
are bounded and engine-checked, so the model could write each stall's scene
and question, or choose among approved boons, with the same truthfulness
checks curios have. That keeps the cheap, legible scaffold and puts the
voice back in the model.

**Decided.** Sam, 2026-12-16, answered about 12:27Z: "Sure". Model-written
market scenes are the next slice after this PR merges and Sam has played.
Scope as proposed: the engine keeps price, boon and timing; the model writes
each stall's scene line and question from the public history, ahead of the
offer because answers take minutes; truthfulness checks reject a wrong
price or effect; the fixed text is the fallback with no model or a failed
check.

Hilda's game adds a constraint. The final stall settled only 34 to 398 turns
before each of her seven offers, and under 100 turns before three of them. A
scene requested once the stall is certain may arrive too late, so the slice
should compare writing scenes for likely stalls earlier.

### 3. Two products in one branch

The native browser mode builds from this repository. The standalone edition
does not: its engine patches and builds are on a private Site
(`chaos/standalone/README.md`), and `worker.js` loads files not in git.
Dreams, the second voice, the Echoes panel and the hand-written curios exist
only there, with a second director, a second screen parser and its own
recovery code. For one maintainer this doubles the surface, and nobody can
reproduce its evidence from the repository.

Recommendation: ship the native mode first. Keep `chaos/standalone` out of
this PR, or behind a clear "unsupported" note, until its build is in the
repository.

**Decided.** Sam, 2026-12-16, answered about 00:32Z: "Sure". The PR branch
`feat/browser-play` removes `chaos/standalone/`, its three Node tests and the
second-voice report, and drops the standalone sections from the README.
`browser-tiles` keeps them, so the hosted Site can still refresh from it.
The shared `chaos/web` code keeps dormant hooks for dreams, the second voice
and the Echoes panel; the native server never sends their fields, so they
stay hidden. The `__EMSCRIPTEN__` blocks in C compile out natively and stay
registered for the follow-up.

### 4. A dream that shows the real future

"Spend my dream" replays from a snapshot with the recorded clock and random
reads, and waking resumes the same random stream (engine review; not run).
If so, the 64-turn dream is exact: test an unknown item, a prayer or a
fight, then wake knowing the outcome. A perfect once-per-game oracle.
Seeding the dream's discarded engine differently would make it a plausible
future instead of the true one, which also fits "a discarded future".

### 5. Contract changes without a decision on record

- **Budget.** Pacing v2 raises the lifetime ceiling from 12 to 42 and
  upgrades pacing-1 saves at their next qualifying new deepest level. Older
  replays deeper than depth 10 no longer match. AGENTS.md asks for an issue
  contract for budget changes; none is cited. **Decided:** Sam, 2026-12-15,
  answered about 23:37Z, accepted it ("Yes").
- **Exact Sanity.** "You wake with 97 Sanity", "Sanity: 93 to 91" and the
  browser stream show exact Sanity, which stock dNetHack reveals only in
  enlightenment. A price in Sanity arguably needs it; it is still a change
  to what the player knows. **Decided:** Sam, 2026-12-16, answered about
  01:49Z, keep it ("Yes"). In native play exact Sanity appears only when
  Sanity is spent: the market's result line and the hound pact. There is
  no permanent readout.
- **Skill practice counts** show in the standalone build without a whisper.
- **Cross-game memory.** The standalone keeps the last dream after the
  character dies. Cross-game notes were decided off at launch (proposal §8).
  This is browser-local, not model context, but it is always on.

### 6. Evidence from agent playtests is mechanical, not experiential

The evidence names agent players (Ines, Elin, Arzu, Hilda, Akio, Thorn,
Rook) and three agent "testers" for the second voice. Agents can show that
offers appear, saves recover and prices apply. They cannot show what #44
asks: whether a person notices, attributes and enjoys it. In the 16-game
sample the bot took every offer by design, so acceptance is unmeasured.

What is not committed:
- the event streams behind `choices.csv` (the proposals can't be recomputed);
- the per-run data for "Which stall gets heard", the 35,304-event agreement
  and the retrace comparison (84/82, 74/71, 270/262);
- transcripts and harness prompts for the agent players;
- the "blind playtests" cited in 1ece718be.

None of the measurements has a preregistration, and the batched commit
timestamps cannot establish order. The Tier A note itself says the full
native suite was not certified.

### 7. Smaller problems

- **Night Market eligibility after the charge.** Race (incantifier, android)
  and timer headroom are checked when the offer is shown, after admission.
  An offer the engine can never honour still spends 2 points and shows its
  telegraph, then "The stalls are closing." Rare; a proper fix moves the
  check into admission (protocol change).
- **Default hound differs by edition.** The standalone defaults to
  `retrace.lua`, though `retrace.md` concludes "Keep Footsteps as the
  default". The native launcher uses footsteps.
- **Browser lifecycle.** Fixed before the PR: stopping the launcher now
  sends the game SIGHUP, which saves, and waits up to 10 s; the game runs in
  its own session with the PTY as its controlling terminal, so a killed
  launcher also hangs it up and it saves. Still open: fixed port 8765, no
  `--port`, and the client polls a stalled game forever with no "not
  responding" state.
- **Upstream footprint.** Ten upstream files, about 140 lines, with
  multi-line logic in `wintty.c`, `weapon.c`, `tilemap.c` and `lock.c`.
  `visible_tile` and `write_appearances` could move into `chaos_*.c`.
- **README** drops the "Design rules" section (engine in charge, always a
  warning, replayable, no secrets, offline by default). Worth restoring.
- **Commit identity.** All 28 commits are authored as Sam; AGENTS.md asks for
  the Xiongmao identity on agent commits. Several commits declare no tier.

## Fixed on the branch in this review

| Commit | Fix |
|---|---|
| `aeae2c881` | Ctrl+S, Ctrl+Q and Ctrl+\ no longer freeze or kill a browser game (PTY flow control and signals off); regression test fails without the fix |
| `3fc4e6c5b` | `CHAOS=0` prints the stock encyclopedia lines again; new hooks registered (hook-0460..0465); next-use guide rebound. Restores the 45 offline failures from the last two commits |
| `c511b3ad0` | Authored terminal games keep the adaptive director all game (it stopped after 300 s) |

## Decisions for Sam

1. **Market price:** decided 2026-12-15, "Cut the refund to 4" (see 1 above).
2. **Budget:** accepted 2026-12-15 ("Yes"): ceiling 42, in-game upgrade of
   old saves. Recorded here and in `docs/chaos-protocol.md`.
3. **Standalone edition:** decided 2026-12-16, "Sure": out of this PR
   (`feat/browser-play`) until its build is in the repository.
4. **Dream oracle:** deferred with the standalone edition. Perturb the
   dream's randomness (recommended) before it returns.
5. **Exact Sanity display:** decided 2026-12-16, "Yes": keep it where
   Sanity is spent (market and pact), with no permanent readout.
6. **Direction:** decided 2026-12-16, "Sure": model-written market scenes
   are the next slice, after this PR and Sam's first games.

## What Astra's data would settle

Recovered so far, on 2026-12-21: [one long game and two short
clips](../measurements/playtests/README.md). They give the Sanity and offer
timeline of item 2 for Hilda's first seven offers, without depth. Ines's game
and items 1, 3 and 4 are still missing, so `choices.csv` still can't be
recomputed. The useful parts are:

1. **Event streams and run directories** behind `choices.csv`,
   `histories.csv` and the "Which stall" table, to recompute every proposal.
2. **Per-game Sanity and offer timelines** for the long runs (Hilda, the
   Valkyrie, Ines), to check offer frequency by depth and whether Sanity
   stays flat under the child loop.
3. **Transcripts and harness prompts** for the agent players and testers,
   to see what they were told and what they reported in their own words.
4. **The standalone port source**, if it can live in this repository.

With those, the market's frequency and price can be measured on real
histories before Sam's first human sessions, which remain the test that
matters.
