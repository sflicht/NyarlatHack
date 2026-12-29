#!/usr/bin/env python3
"""Official local/Actions native suite entry point, after trusted preparation.

No build, provider, inferred revision, log-status parser or retries. The unittest
process exit status is the result. Descriptors and diagnostics are never reused.

--jobs N deals the test modules out to N processes at once, each with a
descriptor and a log of its own. Every module runs exactly once either way.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

if not __debug__ or sys.flags.optimize or os.environ.get("PYTHONOPTIMIZE"):
    raise RuntimeError("optimized Python is not supported")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests/chaos"))
import native_fixture_config as config  # noqa: E402
from native_fixture_selection import prepare  # noqa: E402
from artifact_hygiene import KEEP_ENV, keep_requested, remove_tree  # noqa: E402


def suite_environment(path, data):
    out = Path(data["build_output"])
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(out / "home"),
        "LANG": "C.UTF-8",
        "TZ": "America/New_York",
        "PKG_CONFIG_LIBDIR": "/usr/lib/x86_64-linux-gnu/pkgconfig:/usr/share/pkgconfig",
        "MAIL": str(out / "MAIL"),
        "TMPDIR": str(out / "fixtures"),
        "PYTHONDONTWRITEBYTECODE": "1",
        config.KEY: str(path),
        # Compatibility bridge for frozen gameplay_support and legacy players.
        "NYARLATHACK_GAME_TESTS": "1",
        "NYARLATHACK_STOCK_DIR": str(out / "stock"),
        "NYARLATHACK_PRECURIO_DIR": str(out / "precurio"),
        "NYARLATHACK_NATIVE_FIXTURE_MODE": "source-build",
        "NYARLATHACK_NATIVE_BUILD_RECEIPT": data["receipt"],
        config.REVISION_KEY: data["revision"],
    }
    if keep_requested():
        env[KEEP_ENV] = "1"  # tests then retain their own dirs too
    if data["profile"] == "selected-turnloop":
        env["NYARLATHACK_TURNLOOP_EVIDENCE"] = str(
            Path(data["artifact_parent"]) / "turnloop"
        )
        for key, value in data["historical_stock"].items():
            env["NYARLATHACK_TURNLOOP_STOCK_" + key.upper()] = value
    return env


NAMED = """import sys, unittest
sys.path.insert(0, sys.argv.pop(1))
unittest.main(module=None)
"""


def deal(root, jobs, *, start="tests/chaos", pattern="test_*.py"):
    """The modules discovery would find, in N hands. None twice, none left out."""
    names = sorted(path.stem for path in (Path(root) / start).glob(pattern))
    config.require(jobs >= 1 and len(names) >= jobs, "more jobs than test modules")
    return [names[i::jobs] for i in range(jobs)]


def run_unittest(
    root, env, log, *, start="tests/chaos", pattern="test_*.py", modules=None
):
    """Run unittest exactly once; output is opaque diagnostic bytes."""
    if modules is None:
        what = ["-m", "unittest", "discover", "-s", start, "-p", pattern]
    else:  # found where discovery finds them, without a word in the environment
        what = ["-c", NAMED, str(Path(root) / start), *modules]
    with os.fdopen(
        os.open(log, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb"
    ) as stream:
        process = subprocess.run(
            [
                "/usr/bin/python3",
                "-B",
                *what,
                "-v",
            ],
            cwd=root,
            env=env,
            stdout=stream,
            stderr=subprocess.STDOUT,
            umask=0o022,
        )
    # Do not parse, decode or rewrite unittest's output. The retained file is the
    # authoritative diagnostic even if the console cannot display arbitrary bytes.
    print(f"unittest exit={process.returncode}; log={log}", flush=True)
    return process.returncode if process.returncode >= 0 else 128 - process.returncode


def create_descriptor(
    root, expected_revision, build_output, *, profile="core", historical_stock=None
):
    config.revision(expected_revision)
    config.require(
        config.canonical(str(root)) == ROOT, "runner must come from selected checkout"
    )
    out = config.private_directory(build_output)
    config.require(
        not out.is_relative_to(ROOT) and not ROOT.is_relative_to(out),
        "build output and checkout must be disjoint",
    )
    for name in ("fixtures", "home", "system-gcc13"):
        config.private_directory(out / name)
    env = {
        "NYARLATHACK_NATIVE_FIXTURE_MODE": "source-build",
        "NYARLATHACK_NATIVE_BUILD_RECEIPT": str(out / "system-gcc13"),
        config.REVISION_KEY: expected_revision,
    }
    # Existing verification binds actual checkout HEAD, source bytes, tuple,
    # headers/objects and reviewed driver. Drivers retain their own calibration.
    prepare(ROOT, env)
    if profile == "selected-turnloop":
        config.require(
            type(historical_stock) is dict
            and set(historical_stock) == {"tuple", "receipt", "revision"},
            "complete independently selected historical stock required",
        )
        from turnloop_header_bindings import historical_binding

        historical_binding(
            Path(historical_stock["receipt"]),
            Path(historical_stock["tuple"]),
            historical_stock["revision"],
        )
    parent = Path(tempfile.mkdtemp(prefix="full-suite.", dir=out / "fixtures"))
    data = dict(
        schema=1,
        root=str(ROOT),
        revision=expected_revision,
        receipt=str(out / "system-gcc13"),
        build_output=str(out),
        artifact_parent=str(parent),
        profile=profile,
        historical_stock=historical_stock,
    )
    path = parent / "descriptor.json"
    with os.fdopen(
        os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
    ) as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")
    config.load(path, ROOT, expected_revision)
    env = suite_environment(path, data)
    for name in config.FAMILIES:
        config.family(name, ROOT, env)
    return path, data, env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--expected-revision", required=True)
    parser.add_argument("--build-output", required=True)
    parser.add_argument(
        "--profile", choices=("core", "selected-turnloop"), default="core"
    )
    parser.add_argument("--jobs", type=int, default=1)
    for key in ("tuple", "receipt", "revision"):
        parser.add_argument("--historical-stock-" + key)
    args = parser.parse_args()
    stock = {
        k: getattr(args, "historical_stock_" + k)
        for k in ("tuple", "receipt", "revision")
    }
    if not any(v is not None for v in stock.values()):
        stock = None
    config.require(
        (args.profile == "core" and stock is None)
        or (
            args.profile == "selected-turnloop"
            and stock is not None
            and all(stock.values())
        ),
        "profile and historical-stock selection must be complete",
    )
    fixtures = Path(args.build_output) / "fixtures"
    before = set(fixtures.iterdir()) if fixtures.is_dir() else set()
    hands = [None] if args.jobs == 1 else deal(ROOT, args.jobs)
    runs = [
        create_descriptor(
            args.root,
            args.expected_revision,
            args.build_output,
            profile=args.profile,
            historical_stock=stock,
        )
        for _ in hands
    ]

    def run(job):
        (path, _, env), modules = job
        return run_unittest(ROOT, env, path.parent / "full-suite.log", modules=modules)

    with ThreadPoolExecutor(len(hands)) as pool:
        code = max(pool.map(run, zip(runs, hands)))
    tidy_fixtures(fixtures, before, {path.parent for path, _, _ in runs}, code)
    return code


def tidy_fixtures(fixtures, before, invocations, code, environ=None):
    """After a passing suite, remove fixture dirs this invocation created.

    An invocation's directory (descriptor and full-suite.log) is kept: the log
    is the authoritative record, including skip counts. Everything is kept on
    failure or with NYARLATHACK_KEEP_ARTIFACTS=1. Preparation outputs and
    entries that existed before the run are never touched.
    """
    if code != 0 or keep_requested(environ):
        print(f"fixtures retained: {fixtures}", flush=True)
        return []
    removed = []
    for entry in sorted(set(fixtures.iterdir()) - before):
        if entry in invocations:
            continue
        if remove_tree(entry):
            removed.append(entry)
    print(f"fixtures removed after success: {len(removed)}", flush=True)
    return removed


if __name__ == "__main__":
    sys.exit(main())
