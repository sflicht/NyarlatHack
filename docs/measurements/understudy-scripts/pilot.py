"""Does a model write good acts for the Understudy? (NGPL)

capture: cut real scripted games at the moment each act would be written and
keep exactly what a model would be shown.

generate: one live request for each kept moment through the shipped lane code
(same prompt files, same parser, same ledger surface "understudy"). Nothing is
retried. Run it in a clean checkout, under Hermes for xai-oauth.

third: make act-three moments out of answered act-two ones.

show: print the answers next to what they were about.

    python3 pilot.py capture OUT.json RUN_DIR...
    python3 pilot.py generate OUT_DIR --model ID [--moments FILE] [--fake] [--only N...]
    python3 pilot.py third OUT_DIR OUT.json
    python3 pilot.py show OUT_DIR
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))


def capture(out, runs):
    from chaos import understudy

    kept = []
    for run in map(Path, runs):
        story, rows, wanted = understudy.Story(), [], 1
        for line in (run / "events.jsonl").read_bytes().splitlines(keepends=True):
            rows.append(line)
            story.note(json.loads(line))
            if story.act < wanted or not story.ripe():
                continue
            act, wanted = story.act, story.act + 1
            written = {
                a: json.loads((run / f"understudy-{a}.json").read_text())
                for a in range(1, act)
            }
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "events.jsonl"
                path.write_bytes(b"".join(rows))
                path.chmod(0o600)
                made = understudy.compose(Path(tmp), story, written, game_seed=0)
            kept.append(dict(name=f"{run.parent.name}-act{act}", prompt=made["prompt"]))
    Path(out).write_text(json.dumps(kept, indent=1) + "\n")
    print(len(kept), "moments:", *(k["name"] for k in kept))


def third(answers, out):
    """Scripted heroes never beat the second act, so an act three here is an
    act two that is told its own script was played and beaten as well."""
    from chaos import understudy

    made = []
    for path in sorted(Path(answers).glob("*-act2/source.lua")):
        prompt = json.loads((path.parent / "prompt.json").read_text())["prompt"]
        told = json.loads(prompt)
        told["earlier_acts"].append(understudy.about(json.loads(path.read_text()), prompt))
        told["so_far"].append(dict(act=2, it="beaten"))
        told["act"] = 3
        prompt = json.dumps(told, sort_keys=True, separators=(",", ":"))
        made.append(dict(name=path.parent.name[:-1] + "3", prompt=prompt))
    Path(out).write_text(json.dumps(made, indent=1) + "\n")
    print(len(made), "moments:", *(k["name"] for k in made))


def generate(args):
    if not args.fake:
        hermes = Path(
            os.environ.get("HERMES_AGENT_DIR") or Path.home() / ".hermes/hermes-agent"
        )
        sys.path.insert(0, str(hermes))
        import hermes_bootstrap  # noqa: F401  (may re-exec into Hermes's environment)
    from chaos import curio, lane, understudy, xai
    from chaos.author_config import resolve

    config = resolve("xai-oauth", args.model)
    out = Path(args.out).absolute()
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    moments = json.loads(Path(args.moments).read_text())
    if args.only:
        moments = [m for m in moments if m["name"] in args.only]
    ledger = xai.XaiLedger(out / "fake-ledger.jsonl") if args.fake else xai.XaiLedger()
    run = "understudy-" + time.strftime("%Y%m%d%H%M", time.gmtime())
    client = None
    if args.fake:
        sys.path.insert(0, str(ROOT / "tests/chaos"))
        from test_curio_grounding import FakeClient
        from test_understudy_writer import changed

        client = lambda: (FakeClient(json.dumps(changed(about=1))), args.model)  # noqa: E731
    # Every backend first: importing Hermes may re-exec the interpreter.
    backends = [
        understudy.build_backend(
            config, ledger=ledger, run_id=f"{run}-{i}", client_factory=client
        )
        for i, _ in enumerate(moments)
    ]

    def one(job):
        i, moment = job
        layer = curio.seeded_layer(i)
        prepared = lane.prompt_record(
            json.loads(moment["prompt"])["public_history"],
            i,
            dict(moment=moment["name"]),
            layer,
            understudy.instructions_for(layer),
            moment["prompt"],
        )
        receipt = lane.author(
            backends[i],
            out / moment["name"],
            prepared,
            started=lane.start_request(understudy.DEADLINE_S, time.monotonic),
            deadline_s=understudy.DEADLINE_S,
            clock=time.monotonic,
            gate=None,
            identity=dict(
                surface=understudy.SURFACE,
                provider=config.provider,
                model=config.model,
                game_seed=i,
            ),
            parse_source=understudy.parse,
            validate=lambda raw: dict(
                admitted=bool(understudy.about(json.loads(raw), moment["prompt"]))
            ),
        )
        print(moment["name"], receipt["outcome"], receipt["latency_s"], flush=True)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, enumerate(moments)))
    if not args.fake:
        rows = [r for r in ledger.rows() if r["run_id"].startswith(run)]
        text = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)
        (out / "ledger.jsonl").write_text(text)


def show(out):
    from chaos import understudy

    for path in sorted(Path(out).glob("*/receipt.json")):
        receipt = json.loads(path.read_text())
        told = json.loads(json.loads((path.parent / "prompt.json").read_text())["prompt"])
        print(f"\n## {path.parent.name} ({receipt['layer']}, {receipt['outcome']},", end="")
        print(f" {receipt['latency_s']} s)")
        raw = path.parent / "raw-response.txt"
        if receipt["outcome"] != "ready":
            print(raw.read_text()[:1500] if raw.exists() else receipt["error_type"])
            continue
        script = json.loads((path.parent / "source.lua").read_text())
        seen = told["public_history"]["seen"]
        print("about:", seen[script["about"] - 1]["did"] if script["about"] else "nothing")
        print(f"seeks {', '.join(script['seek'])}; {script['comes']}, {script['manner']}")
        for key in understudy.SAYS:
            print(f"  {key:7} {script['says'][key]}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("capture")
    c.add_argument("out")
    c.add_argument("runs", nargs="+")
    g = sub.add_parser("generate")
    g.add_argument("out")
    g.add_argument("--model", required=True)
    g.add_argument("--moments", default=HERE / "moments.json")
    g.add_argument("--fake", action="store_true")
    g.add_argument("--only", nargs="*")
    t = sub.add_parser("third")
    t.add_argument("answers")
    t.add_argument("out")
    s = sub.add_parser("show")
    s.add_argument("out")
    args = parser.parse_args(argv)
    if args.command == "capture":
        capture(args.out, args.runs)
    elif args.command == "third":
        third(args.answers, args.out)
    elif args.command == "show":
        show(args.out)
    else:
        generate(args)


if __name__ == "__main__":
    main()
