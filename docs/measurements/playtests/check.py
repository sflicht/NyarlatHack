"""Check the three public histories. Emit Hilda's recorded and projected decisions."""

import csv
import gzip
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from chaos.director import AdaptiveBackend, State, ingest_live
from chaos.episodes import parse_episode_event
from chaos.history_director import load_history_replay

HERE = Path(__file__).resolve().parent


def check(run):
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

    js = subprocess.run(
        ["node", HERE / "choices.cjs"], input=raw, stdout=subprocess.PIPE, check=True
    )
    state, backend = State(), AdaptiveBackend()
    before, outcomes = {}, {}
    proposal = first = None
    for line, choice in zip(raw.splitlines(), js.stdout.splitlines(), strict=True):
        e = parse_episode_event(line)
        if e["event"] == "safe_point":
            before[e["safe"]] = (e["seq"] - 1, first, proposal)
            first = None
        if e["event"] == "apply" and e["detail"].startswith("market:"):
            outcomes[e["last_id"]] = (e["detail"].split(":")[1], e["sanity"])
        ingest_live(state, backend, e)
        proposed = backend.choose(state, state.last_id + 1, state.safe + 1)
        proposal = None
        if proposed:
            fields = ("mutation", "value", "duration", "telegraph")
            proposal = {k: proposed[k] for k in fields}
            if first is None:
                first = proposal
        if json.loads(choice) != proposal:
            raise ValueError(f"{run} at {e['seq']}: Python {proposal} vs browser {choice}")
    if requests != list(state.accepted.values()):
        raise ValueError(f"{run}: incomplete journal")
    print(f"{run}: {e['seq']} prefixes, admissions={len(requests)}", file=sys.stderr)
    return state.accepted_receipts, before, outcomes


def main():
    check("paid")
    check("trail")
    receipts, before, outcomes = check("hilda")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        ("turn", "prefix", "recorded", "sanity", "result", "after", "first", "pre_safe")
    )
    for ident, ack in receipts.items():
        if ack["mutation"] == "ambient":
            continue  # The opening omen is installed separately.
        seq, first, proposal = before[ack["safe"]]
        result, after = outcomes.get(ident, ("", ""))
        writer.writerow(
            (ack["turn"], seq, label(ack), ack["sanity"], result, after,
             label(first), label(proposal))
        )


def label(request):
    if request is None:
        return "quiet"
    return f"{request['mutation']}:{request['value']}"


if __name__ == "__main__":
    main()
