# Upstream CHAOS integration inventory

The reviewed inventory contains stable IDs, enclosing symbols, exact token
signatures, guard context, purpose and per-seam off-mode behavior. Declaration
anchors stop before function bodies, so changing a first hook produces drift
rather than destroying its enclosing scope. File-scope conditionals are not
attributed to the preceding function.

`upstream-chaos-hooks.json` records upstream-facing seams. Run the read-only audit:

```sh
/usr/bin/python3 -B scripts/check_upstream_hooks.py --root .
/usr/bin/python3 -B -m unittest discover -s tests/chaos -p 'test_upstream_hooks.py' -v
```

Use a Git checkout with full history (Actions `fetch-depth: 0`). The checker needs
fork revision `a6f0a1c43e66f4fb1bcac34d7d9709706682ec19`; missing history is an
error, not an empty successful scan. It discovers all tracked upstream C/header
files independently of inventory rows. New unclassified native paths fail. Only
new `src/chaos_*.c`, `include/chaos*.h`, and `tests/chaos/*` native fixtures are
owned exclusions; none may hide an inherited upstream file. Untracked build
products are not scanned. Newly added native integration files must be tracked
for the Git-derived production check; tests use explicit path-list fixtures.

The lexer scans both preprocessor branches, strips comments, splices continued
lines, and retains string/character tokens in hook signatures. Signatures include
short local context, so nearby semantic edits can legitimately require review.
It is not a C compiler or general parser. Reviewed token windows label functions;
`pline`/`vpline` share a special window because their variadic macro branches do
not have a simple brace-balanced source representation. Counts are multisets;
repeating an existing hook is not accepted as existing coverage. Diagnostic lines
are logical (after line splicing), not stable matching keys.

## Semantics and off build

`CHAOS=0` in GNUmakefile means **CHAOS is undefined**, not `-DCHAOS=0`.
The actual contracts are in `include/chaos.h`, `include/chaos_curio.h`, and
`include/chaos_haunt.h`:

- Event/start/observe/safe/shadow-end and observation void macros are no-ops;
  erased arguments are not evaluated. Food and ward macros return their input.
- Observation begin returns `0L`; take-message/map return an empty token.
- Curio tagged/apply return zero; generation/safe hooks become no-ops.
- Haunt pick returns `-2`; commit is a no-op.
- `include/chaos_tty_input.h` makes `TTY_REQUEST` a no-op. The request variables
  and the extra terminal sequence are compiled out. The existing inline sync
  still marks an input boundary for tile clients.
- CHAOS-guarded persistent fields, restoration validation, bones demotion, save
  feature bits and echo insertion are omitted. Selected delivery adapters also
  depend on `TTY_GRAPHICS`.
- Shared TTY presentation/core wrappers and the financial helper remain compiled.
  Do not claim all supporting code disappears in the off build.

The inventory includes event/safe-point/rule seams, selected observations,
curio naming/identity/financial/lifecycle paths, haunt movement, persistent fields,
bones demotion, TTY delivery, header includes and save-layout bits. Build-toggle
blocks are checked separately from C tokens. Pre-existing `chaos_dnum`,
`chaos_dvariant`, `chaos_montype`, `CHAOS_S`, and `CHAOS_SKILL` have separate exact
per-file counts, not a blanket prefix exemption.

`src/save.c` has narrow next-use seams: preflight before opening an existing
save, copying the admission latch into player state, and writing a validated
value snapshot after the raw player structure. `src/restore.c` binds it against
the separately restored player game/level identity and restores the saved
attempt latch rather than consuming every empty save's opportunity. The
player-only token/latch are excluded from CHAOS-off structures and bones.
Internal initial-level safe points, Sanity thresholds and haunt ticks remain
in owned engine files. The reviewed `CHAOS=1` object block includes the owned
`chaos_next_use_journal.o` and its source/header dependencies; `CHAOS=0` omits it.
The current history driver receipt requires 165 production objects and 132
headers, including `src/chaos_next_use_journal.o`,
`include/chaos_next_use_journal.h` and `include/chaos_tty_input.h`. Every
recorded input remains hash-checked. These current-build counts do not revise
historical receipts or acceptance.
`test_history_build_inventory.py` independently evaluates the GNUmakefile object
assignments without compiling, and tests missing/extra receipt entries and
same-count journal and terminal header substitutions. These checks cover build
metadata. The native gameplay tests cover replay.

## TTY input requests

With `CHAOS=1` and `vt_tiledata`, `tty_nhgetch` writes `CSI 4;kind;arg z`
immediately before the inline sync. The numeric request kinds are defined in
`include/chaos_tty_input.h`. They tell clients whether a key will move the
player, move a cursor, enter text, answer a question or operate a menu. For
example, cancelling a direction request can leave the previous question on
screen after the game has returned to command input. An interrupting
`--More--` takes precedence until dismissed.

The audit covers each request and reset in the command reader, cursor,
line editor, question handler and menu routines. It also checks the two
request variables, the message override and the escape sequence format.

## Extending an authorized seam (#1 / #25)

1. Confirm the issue authorizes a new upstream seam rather than an owned-module
   extension. Keep the upstream diff minimal.
2. Add the linked behavioral/physics regression and the authorized seam. Inspect
   the independently discovered EXTRA diagnostic before editing inventory.
3. Add a narrow window/row with a stable unique ID, enclosing symbol, purpose,
   exact literal-preserving signature, guards, positive count and accurate
   CHAOS-off behavior. Review every equivalent repeated occurrence. Do not group
   different functions into one row or exempt a whole file.
4. Run missing/extra, argument/enum, include/guard/save-bit and non-prefix mutants.
   Keep whitespace/comment controls passing. Never remove a missing row merely
   to make the audit green. Explain inherited-count changes separately.
5. Run the existing [quality gates](quality-control.md), including the maintained
   prepared native suite when behavior changes. This lexical audit is not physics,
   replay evidence, or proof of stock equivalence. Do not replace frozen goldens,
   historical pins or native gates with token checks.

There is deliberately no automatic accept/update CLI and no CI rewrite mode.

## Issue #2 restore safety extension

The additional `src/restore.c` seams preserve a rejected CHAOS save rather than
using the stock `restgamestate` false-return deletion/new-game path. A private
helper closes the file, restores UNIX readability, clears level locks and exits
without traversing partially restored pointers. Structural chaos/haunt/curio
validation and a clock check **after reading moves** use that helper. There is
no sticky rejection flag; CHAOS-off behavior is unchanged. The clock check does
not impose the cosmetic counter maximum on mechanical turns.

`test_restore_safety.py` executes extracted production branches with the real
protocol validator and stubbed platform cleanup; it is not whole-restore proof.
The linked save-entry fault cases in `test_curio_state.py` require the reviewed
native build and preserve both original fixture bytes and an isolated rejection
copy. Arbitrary short-read corruption still follows stock `mread` behavior;
neither this inventory nor the branch probe claims otherwise.
