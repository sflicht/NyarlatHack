"""Generate one candidate with the authorized subscription model; never execute here."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import os

    from chaos.author_config import add_arguments, require_provider, resolve
    from chaos.oauth import OAuthBackend, PROVIDER
    from chaos.director import EventReader, State
    from chaos.hound_author import parse_envelope, pursuit_prompt

    parser = argparse.ArgumentParser()
    parser.add_argument("--events", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--execute-live", action="store_true", required=True)
    add_arguments(parser)
    args = parser.parse_args()
    config = require_provider(
        resolve(args.author_provider, args.author_model, args.api_key_env, os.environ),
        PROVIDER,
    )
    state = State()
    reader = EventReader(args.events)
    events = reader.read()
    if reader.tail or not any(e["event"] == "backtrack" for e in events):
        raise ValueError("actual backtracking evidence required")
    for event in events:
        state.ingest(event)
    prompt = pursuit_prompt()
    evidence = Path.home() / ".local/share/nyarlathack/milestone2"
    args.output.mkdir(parents=True, mode=0o700, exist_ok=False)
    response = OAuthBackend(
        evidence / "model-ledger.json", model=config.model
    ).generate(prompt, json.dumps({"public_history": json.loads(state.summary())}))
    source = parse_envelope(response)
    path = args.output / "haunting.lua"
    path.write_bytes(source)
    path.chmod(0o600)
    receipt = {
        "requested_model": config.model,
        "provider": PROVIDER,
        "live_model": True,
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "events_sha256": hashlib.sha256(args.events.read_bytes()).hexdigest(),
        "source_file": str(path),
        "validation": "candidate only; engine shadow validation still required",
    }
    (args.output / "generation.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(
            "Generation stopped: "
            + type(exc).__name__
            + "; no fallback or automatic retry",
            file=sys.stderr,
        )
        raise SystemExit(2)
