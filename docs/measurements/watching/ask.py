"""One live request for each prompt, at a chosen reasoning effort (NGPL).

Prompts come from predict.py's cases, or from the acts of the live games in
../understudy-scripts/live. Every request goes through the shipped xAI backend
and its ledger. Nothing is retried. Run it under Hermes, in a clean checkout.

    python3 ask.py OUT_DIR --model ID --prompts cases.json|acts [--effort low]
        [--only NAME...] [--via reasoning|top] [--fake]

--effort default sends no setting at all, as the game does today.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LIVE = HERE.parent / "understudy-scripts/live"
DEADLINE_S = 480


def acts():
    for path in sorted(LIVE.glob("*/understudy-*-evidence/prompt.json")):
        sent = json.loads(path.read_text())
        game, act = path.parts[-3], path.parts[-2].split("-")[1]
        yield dict(
            name=f"{game}-act{act}",
            instructions=sent["instructions"],
            prompt=sent["prompt"],
        )


def with_effort(client, effort, via):
    """The same client, with the one setting the game never sends."""
    extra = (
        dict(reasoning_effort=effort)
        if via == "top"
        else dict(extra_body={"reasoning": {"effort": effort}})
    )

    def create(**sent):
        return client.chat.completions.create(**sent, **extra)

    return SimpleNamespace(
        base_url=client.base_url,
        _real_client=getattr(client, "_real_client", None),
        chat=SimpleNamespace(completions=SimpleNamespace(create=create)),
        close=client.close,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out")
    p.add_argument("--model", required=True)
    p.add_argument("--prompts", required=True)
    p.add_argument("--effort", default="default")
    p.add_argument("--via", choices=("reasoning", "top"), default="reasoning")
    p.add_argument("--only", nargs="*")
    p.add_argument("--fake", action="store_true")
    args = p.parse_args(argv)
    sys.path.insert(0, str(ROOT))
    if not args.fake:
        hermes = (
            os.environ.get("HERMES_AGENT_DIR") or Path.home() / ".hermes/hermes-agent"
        )
        sys.path.insert(0, str(hermes))
        import hermes_bootstrap  # noqa: F401  (may re-exec into Hermes's environment)
    from chaos import xai
    from chaos.author_config import resolve

    config = resolve("xai-oauth", args.model)
    if args.fake:

        def build(model):
            reply = SimpleNamespace(content='{"odds": {}}', tool_calls=None)
            done = SimpleNamespace(
                model=model, choices=[SimpleNamespace(message=reply)], usage=None
            )
            made = SimpleNamespace(completions=SimpleNamespace(create=lambda **_: done))
            return SimpleNamespace(
                base_url=xai.XAI_BASE_URL, chat=made, close=lambda: None
            ), model
    else:
        build = xai._hermes_xai_builder()

    def factory():
        client, served = build(args.model)
        if client is not None and args.effort != "default":
            client = with_effort(client, args.effort, args.via)
        return client, served

    out = Path(args.out).absolute()
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    prompts = (
        list(acts())
        if args.prompts == "acts"
        else json.loads(Path(args.prompts).read_text())
    )
    if args.only:
        prompts = [c for c in prompts if c["name"] in args.only]
    prompts = [c for c in prompts if not (out / (c["name"] + ".json")).exists()]
    ledger = xai.XaiLedger(out / "fake-ledger.jsonl") if args.fake else xai.XaiLedger()
    run = "watching-" + time.strftime("%Y%m%d%H%M%S", time.gmtime())

    def one(job):
        i, case = job
        backend = xai.build(
            config, ledger, run_id=f"{run}-{i}", surface="watching",
            timeout=DEADLINE_S, client_factory=factory,
        )  # fmt: skip
        started, answer, error = time.monotonic(), None, None
        try:
            answer = backend.generate(case["instructions"], case["prompt"])
        except Exception as e:  # recorded, never sent again
            error = f"{type(e).__name__}: {e}"[:300]
        row = (backend.last_receipt or {}).get("record", {})
        kept = dict(
            name=case["name"], model=args.model, effort=args.effort, via=args.via,
            seconds=round(time.monotonic() - started, 1), usage=row.get("usage"),
            answer=answer, error=error,
        )  # fmt: skip
        (out / (case["name"] + ".json")).write_text(json.dumps(kept, indent=1) + "\n")
        print(case["name"], kept["seconds"], kept["usage"], error or "", flush=True)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, enumerate(prompts)))
    if not args.fake:
        mine = [r for r in ledger.rows() if r["run_id"].startswith(run)]
        text = "".join(json.dumps(r, sort_keys=True) + "\n" for r in mine)
        (out / f"ledger-{run}.jsonl").write_text(text)


if __name__ == "__main__":
    main()
