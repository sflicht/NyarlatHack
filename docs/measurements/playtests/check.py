"""Check the three public histories and print one of Hilda's two tables.

decisions  what the engine admitted beside what today's director proposes
market     per visit: when the proposal appeared and settled, and what became
           of the Sanity spent
"""

import csv
import gzip
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from chaos.director import AdaptiveBackend, State, ingest_live
from chaos.episodes import parse_episode_event
from chaos.history_director import load_history_replay

HERE = Path(__file__).resolve().parent


def propose(backend, state):
    return backend.choose(state, state.last_id + 1, state.safe + 1)


def check(run):
    """Validate one history, then record the proposal after every event."""
    folder = HERE / run
    raw = gzip.decompress((folder / "events.jsonl.gz").read_bytes())
    # The checked replay loader requires private, single-link files.
    with TemporaryDirectory() as work:
        root = Path(work).resolve()
        events, journal = root / "events.jsonl", root / "whispers.jsonl"
        events.write_bytes(raw)
        journal.write_bytes((folder / journal.name).read_bytes())
        for path in (events, journal):
            path.chmod(0o600)
        requests = load_history_replay(journal, events)

    state, backend = State(), AdaptiveBackend()
    rows = []
    for line in raw.splitlines():
        e = parse_episode_event(line)
        ingest_live(state, backend, e)
        rows.append((e, propose(backend, state)))
    if requests != list(state.accepted.values()):
        raise ValueError(f"{run}: incomplete journal")
    print(f"{run}: {e['seq']} prefixes, admissions={len(requests)}", file=sys.stderr)
    return state.accepted_receipts, rows


def label(request):
    if request is None:
        return "quiet"
    return f"{request['mutation']}:{request['value']}"


def decisions(receipts, rows):
    yield (
        "turn",
        "prefix",
        "recorded",
        "sanity",
        "result",
        "after",
        "first",
        "pre_safe",
    )
    before, outcomes = {}, {}
    proposal = first = None
    for e, proposed in rows:
        if e["event"] == "safe_point":
            before[e["safe"]] = (e["seq"] - 1, first, proposal)
            first = None
        if e["event"] == "apply" and e["detail"].startswith("market:"):
            outcomes[e["last_id"]] = (e["detail"].split(":")[1], e["sanity"])
        proposal = proposed
        first = first or proposed
    for ident, ack in receipts.items():
        if ack["mutation"] == "ambient":
            continue  # The opening omen is installed separately.
        seq, first, proposal = before[ack["safe"]]
        yield (
            ack["turn"],
            seq,
            label(ack),
            ack["sanity"],
            *outcomes.get(ident, ("", "")),
            label(first),
            label(proposal),
        )


def carried(rows):
    """First stall proposed per visit when the projection remembers its own
    previous stall instead of the recorded one. Player answers stay fixed."""
    state, backend, first = State(), AdaptiveBackend(), None
    for e, _ in rows:
        ingest_live(state, backend, e)
        if e["event"] == "ack" and e["status"] == "accepted":
            if e["mutation"] == "night_market":
                yield first
                backend.last_offer = first
            first = None
        proposed = propose(backend, state)
        if first is None and proposed and proposed["mutation"] == "night_market":
            first = proposed["value"]


def market(rows):
    yield (
        "turn",
        "recorded",
        "revised",
        "proposed",
        "settled",
        "final",
        "result",
        "sanity",
        "after",
        "regained",
    )
    revised = carried(rows)
    pending = []
    for i, (e, proposed) in enumerate(rows):
        if e["event"] == "ack" and e["status"] == "accepted":
            if e["mutation"] == "night_market":
                offers = [(t, p["value"]) for t, p in pending if p]
                final = settled = None
                for turn, value in reversed(offers):
                    if final not in (None, value):
                        break
                    final, settled = value, turn
                done = next(
                    j
                    for j in range(i, len(rows))
                    if rows[j][0]["event"] == "apply"
                    and rows[j][0]["detail"].startswith("market:")
                )
                result = rows[done][0]["detail"].split(":")[1]
                after = rows[done][0]["sanity"]
                regained = ""
                if result == "accepted":
                    later = (r for r, _ in rows[done:] if r["sanity"] >= e["sanity"])
                    regained = next((r["turn"] for r in later), "never")
                yield (
                    e["turn"],
                    e["value"],
                    next(revised),
                    offers[0][0],
                    settled,
                    final,
                    result,
                    e["sanity"],
                    after,
                    regained,
                )
            pending = []
        if proposed is None or proposed["mutation"] == "night_market":
            pending.append((e["turn"], proposed))


def main():
    table = sys.argv[1] if len(sys.argv) > 1 else "decisions"
    if table not in ("decisions", "market"):
        sys.exit("Usage: check.py [decisions|market]")
    check("paid")
    check("trail")
    receipts, rows = check("hilda")
    out = decisions(receipts, rows) if table == "decisions" else market(rows)
    csv.writer(sys.stdout, lineterminator="\n").writerows(out)


if __name__ == "__main__":
    main()
