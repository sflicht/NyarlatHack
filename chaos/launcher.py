"""One-game play supervisor (NGPL; see dat/license).

POSIX only. The supervisor and forked director share the *same* flock open
file description; neither probes/releases/reacquires it. The supervisor keeps
its copy until both children are reaped, even if the director stops early.
The game uses the caller's terminal or a private PTY for browser play.
"""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import select
import shlex
import signal
import stat
import subprocess
import sys
import tempfile
import time

from .director import (
    DEFAULT_BYTES,
    DEFAULT_EVENTS,
    AdaptiveBackend,
    EventReader,
    Mailbox,
    OrdinaryBackend,
    RandomBackend,
    ScheduleBackend,
    State,
    choose_live,
    default_submissions,
    ingest_live,
    secure_open,
)
from .haunt import DEFAULT_PACK as HAUNT_DEFAULT
from .protocol import REGISTRY, parse_request

SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
GRACE = 2.0
# A browser game has no terminal to answer "Really quit?". dNetHack saves on
# SIGHUP, so the launcher stops it with SIGHUP and waits for the save.
SAVE_GRACE = 10.0
RUN_PREFIX = "nyarlathack-"
_SCAN_CAP = 4096


def add_parser(sub):
    p = sub.add_parser("play", help="launch the game and an offline director together")
    p.add_argument(
        "--browser",
        action="store_true",
        help="play an ordinary game in a private tiled browser window on 127.0.0.1:8765",
    )
    p.add_argument(
        "--name",
        help="--browser: your hero's name (default: your login name). "
        "The Chaos will use it too",
    )
    p.add_argument(
        "--no-memory",
        action="store_true",
        help="keep nothing about this hero for the next game, and tell this "
        "game nothing about the last one",
    )
    p.add_argument(
        "--backend",
        choices=("pack", "random"),
        help="default pack, or an adaptive director for fresh ordinary play",
    )
    p.add_argument(
        "--pack",
        choices=("ambient", "silence", "ward", "hunger"),
        help="pack backend only; default ambient",
    )
    p.add_argument(
        "--at", type=int, help="pack safe index; default 1 (not retimed on restore)"
    )
    p.add_argument("--id", type=int, help="pack request ID; default 1")
    p.add_argument(
        "--seed", type=int, help="random director seed; default 0, not the game RNG"
    )
    p.add_argument(
        "--ordinary-food",
        action="store_true",
        help="random only: enable hunger proposals",
    )
    paths = p.add_mutually_exclusive_group()
    paths.add_argument(
        "--run-dir", type=Path, help="create a NEW private directory; default mkdtemp"
    )
    paths.add_argument(
        "--reuse-run-dir",
        type=Path,
        help="existing owned private directory for restore",
    )
    curio = p.add_mutually_exclusive_group()
    curio.add_argument(
        "--curio-source",
        type=Path,
        help="offline saved mode-0600 source in private 0700 parent; install before fresh play, "
        "VERIFY ONLY on restore (no repair); installation is not native admission",
    )
    curio.add_argument(
        "--curio-bundle-root",
        type=Path,
        help="existing private saved-bundle root; requires --curio-candidate-id; "
        "install before fresh play, VERIFY ONLY on restore (no repair)",
    )
    p.add_argument(
        "--curio-candidate-id",
        help="exact 64 lowercase hex source identity; requires --curio-bundle-root",
    )
    p.add_argument(
        "--curio-validator",
        type=Path,
        help="model authoring: absolute path of the native curio validator "
        "library (default $NYARLATHACK_CURIO_VALIDATOR, then "
        "<game-root>/curio-validator.so); without one there is no model curio",
    )
    p.add_argument(
        "--game-root",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "dnethackdir",
        help="game installation directory (binary and matching data)",
    )
    p.add_argument(
        "--game",
        type=Path,
        default=Path("dnethack"),
        help="executable inside game root",
    )
    p.add_argument(
        "--max-runtime",
        type=float,
        help="director seconds, default 86400 in browser or adaptive play, otherwise 300",
    )
    p.add_argument(
        "--poll", type=float, default=0.25, help="director poll seconds, default .25"
    )
    p.add_argument("--max-events", type=int, default=DEFAULT_EVENTS)
    p.add_argument("--max-bytes", type=int, default=DEFAULT_BYTES)
    p.add_argument(
        "--max-submissions",
        type=int,
        help="proposal cap, default 48 for adaptive play, otherwise 12",
    )
    p.add_argument(
        "--ordinary",
        action="store_true",
        help="start a human Bard with no wizard mode; sets NETHACKOPTIONS if unset",
    )
    next_use = p.add_mutually_exclusive_group()
    next_use.add_argument(
        "--next-use",
        action="store_true",
        help="host-built next-use selection from a ready origin schedule; "
        "RandomHistoryBackend seed 0; no model call (on by default with --ordinary)",
    )
    next_use.add_argument(
        "--no-next-use",
        action="store_true",
        help="--ordinary: turn off the default next-use program (#198)",
    )
    haunt = p.add_mutually_exclusive_group()
    haunt.add_argument(
        "--haunt",
        nargs="?",
        const=HAUNT_DEFAULT,
        type=Path,
        metavar="PACK",
        help="echo hound: install a Lua haunting candidate (default "
        "chaos/packs/footsteps.lua; on by default with --ordinary) before "
        "fresh play, VERIFY ONLY on restore; the game's shadow trial still "
        "decides admission",
    )
    haunt.add_argument(
        "--no-haunt",
        action="store_true",
        help="--ordinary: turn off the default echo hound (#198)",
    )
    from .author_config import add_arguments as add_author_arguments

    add_author_arguments(p)
    p.add_argument(
        "game_args",
        nargs=argparse.REMAINDER,
        help="put game arguments after --; forwarded literally",
    )


def _ordinary_whispers(args):
    """--ordinary with no explicit whisper option (--seed allowed)."""
    return (
        args.ordinary
        and args.backend is None
        and not args.ordinary_food
        and all(x is None for x in (args.pack, args.at, args.id))
    )


def _configuration(args):
    if (
        not 0 < args.max_runtime <= 86400
        or not 0.01 <= args.poll <= 60
        or min(args.max_events, args.max_bytes) < 1
        or (args.max_submissions is not None and args.max_submissions < 1)
    ):
        raise ValueError("invalid director limits")
    from .author_config import resolve as resolve_author

    # Model-authoring settings: flag, then environment, then none. Invalid
    # settings stop here, before any run directory exists. A fresh
    # ordinary run records the configuration so
    # restore follows it. The key itself is never read here.
    args.author = resolve_author(
        getattr(args, "author_provider", None),
        getattr(args, "author_model", None),
        getattr(args, "api_key_env", None),
        os.environ,
    )
    args.author_flags = any(
        getattr(args, name, None) is not None
        for name in ("author_provider", "author_model", "api_key_env")
    )
    if args.backend in ("pack", None):
        if (
            args.seed is not None and not _ordinary_whispers(args)
        ) or args.ordinary_food:
            raise ValueError("random options require random backend")
        if args.seed is not None and not 0 <= args.seed < 2**63:
            raise ValueError("ordinary seed must be an unsigned 63-bit integer")
        raw = (
            Path(__file__).parent / "packs" / ((args.pack or "ambient") + ".json")
        ).read_bytes()
        request = parse_request(raw)
        request.update(
            id=1 if args.id is None else args.id, at=1 if args.at is None else args.at
        )
        # play() replaces this fallback when the run records a director.
        backend = ScheduleBackend([request])
    else:
        if any(x is not None for x in (args.pack, args.at, args.id)):
            raise ValueError("pack options require pack backend")
        backend = RandomBackend(
            0 if args.seed is None else args.seed, args.ordinary_food
        )
    root = args.game_root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("game root must be a directory")
    game = (root / args.game).resolve(strict=True)
    if (
        not game.is_relative_to(root)
        or not game.is_file()
        or not os.access(game, os.X_OK)
    ):
        raise ValueError("game must be executable inside game root")
    if args.ordinary:
        from .ordinary_start import reject_wizard_args

        extra = args.game_args[1:] if args.game_args[:1] == ["--"] else args.game_args
        reject_wizard_args(extra)
    return backend, root, game


def _run_parent(args):
    # Keep the browser's run data with the saved game across host restarts.
    return (
        args.game_root
        if getattr(args, "browser", False)
        else Path(tempfile.gettempdir())
    )


def _directory(args):
    if args.reuse_run_dir is not None:
        path = args.reuse_run_dir.absolute()
        s = path.lstat()  # Do not resolve away a final symlink before validating.
        if (
            not stat.S_ISDIR(s.st_mode)
            or s.st_uid != os.getuid()
            or stat.S_IMODE(s.st_mode) != 0o700
        ):
            raise ValueError("restore directory must be owned and mode 0700")
    elif args.run_dir is not None:
        path = args.run_dir.absolute()
        path.mkdir(mode=0o700)  # Never adopt an existing directory implicitly.
        path.chmod(0o700)
    else:
        path = Path(tempfile.mkdtemp(prefix=RUN_PREFIX, dir=_run_parent(args)))
    return path.resolve(strict=True)


def _ordinary_name(env, game_args):
    """The player name the game will use: -u wins, then NETHACKOPTIONS, $USER."""
    name = None
    for index, arg in enumerate(game_args):
        if arg == "-u" and index + 1 < len(game_args):
            name = game_args[index + 1]
        elif arg.startswith("-u") and len(arg) > 2:
            name = arg[2:]
    if name is None:
        options = env.get("NETHACKOPTIONS", "")
        if options.startswith("@"):
            return None  # Options file: do not guess its contents.
        for option in options.split(","):
            key, _, value = option.strip().partition(":")
            if key.strip().lower() == "name" and value.strip():
                name = value.strip()
    if name is None:
        name = env.get("USER") or env.get("LOGNAME")
    if not name:
        return None
    # Mirror plnamesuffix() and set_savefile_name()/regularize() on Unix.
    name = name[:31].split("-", 1)[0].replace(",", " ")
    for ch in "./ ":
        name = name.replace(ch, "_")
    return name or None


def _save_path(root, env, name):
    playground = env.get("NETHACKDIR") or env.get("HACKDIR")
    base = root / playground if playground else root
    return base / "save" / (str(os.getuid()) + name)


def _owning_run(parent, save_mtime):
    """Best-effort, read-only search of the launcher's own mkdtemp directories.

    A candidate began with a new game, has not ended, passes the director's
    usual history checks and was last written no later than the save. Only a
    single most recent match is named; anything else is reported as unknown.
    """
    found = []
    try:
        entries = os.scandir(parent)
    except OSError:
        return None
    with entries:
        for index, entry in enumerate(entries):
            if index >= _SCAN_CAP:
                break
            if not entry.name.startswith(RUN_PREFIX):
                continue
            try:
                s = entry.stat(follow_symlinks=False)
                if (
                    not stat.S_ISDIR(s.st_mode)
                    or s.st_uid != os.getuid()
                    or stat.S_IMODE(s.st_mode) != 0o700
                ):
                    continue
                path = Path(entry.path)
                events = path / "events.jsonl"
                mtime = events.lstat().st_mtime
                if mtime > save_mtime:
                    continue
                reader = EventReader(events, DEFAULT_BYTES, DEFAULT_EVENTS)
                state = State()
                first = None
                for event in reader.read(allow_observations=True):
                    if event.get("v") in (2, 4) and event.get("event") == "observation":
                        continue
                    if first is None:
                        first = event
                    state.ingest(event)
            except (OSError, ValueError):
                continue
            if (
                first is None
                or first.get("event") != "session"
                or first.get("detail") != "new"
                or reader.tail
                or state.ended
            ):
                continue
            found.append((mtime, path))
    if not found:
        return None
    found.sort()
    if len(found) > 1 and found[-1][0] == found[-2][0]:
        return None
    return found[-1][1]


def _resume_command(args, root, owner):
    command = ["python3", "-m", "chaos", "play"]
    if getattr(args, "browser", False):
        if args.author and args.author.provider == "xai-oauth":
            command = ["python3", "scripts/hermes_play.py", "play"]
        command.append("--browser")
    else:
        command.append("--ordinary")
    default_root = (Path(__file__).resolve().parent.parent / "dnethackdir").resolve()
    if root != default_root:
        command += ["--game-root", str(root)]
    command += ["--reuse-run-dir", str(owner)]
    return shlex.join(command)


def _refuse_ordinary_over_save(args, root):
    """Fresh --ordinary over an existing save would restore into a new run (#175).

    Read-only: never creates, moves or deletes a save or run directory.
    Returns an exit status to stop with, or None to continue.
    """
    if not args.ordinary or args.reuse_run_dir is not None:
        return None
    from .ordinary_start import OPTIONS, browser_options

    env = dict(os.environ)
    if getattr(args, "browser", False):
        env["NETHACKOPTIONS"] = browser_options(args.name)
    else:
        env.setdefault("NETHACKOPTIONS", OPTIONS)
    game_args = args.game_args[1:] if args.game_args[:1] == ["--"] else args.game_args
    name = _ordinary_name(env, game_args)
    if name is None:
        return None
    save = _save_path(root, env, name)
    try:
        s = save.lstat()
    except FileNotFoundError:
        return None
    lines = [
        "chaos: refusing a fresh ordinary run: a saved game already exists at",
        "  " + json.dumps(str(save)),
        "chaos: a fresh run would restore it into a new run directory that never",
        "chaos: saw that game, and the director would stop.",
    ]
    owner = (
        _owning_run(_run_parent(args), s.st_mtime) if stat.S_ISREG(s.st_mode) else None
    )
    if owner is not None:
        lines += [
            "chaos: its run directory appears to be " + json.dumps(str(owner)),
            "chaos: resume it (add any other options you used) with:",
            "  " + _resume_command(args, root, owner),
        ]
    else:
        lines += [
            "chaos: no single run directory for this save was found.",
        ]
    lines += [
        "chaos: to start fresh instead, move or remove the save file yourself, e.g.",
        "  mv " + shlex.quote(str(save)) + " " + shlex.quote(str(save) + ".bak"),
        "chaos: nothing was launched and no file was changed.",
    ]
    print("\n".join(lines), file=sys.stderr, flush=True)
    return 2


CHOICE = "ordinary-choice.json"
# First version of each required field. Restores keep the rules they started
# with. Versions 4–6 each added one M2 flag, set iff M2 was enabled.
CHOICE_FIELDS = {
    "v": 1,
    "haunt": 1,
    "haunt_pack": 1,
    "haunt_sha256": 1,
    "next_use": 1,
    "whispers": 2,
    "m2": 3,
    "author": 7,
    "authoring": 8,
}
M2_FLAGS = ("repair", "broad", "ring")
AUTHORING_STATES = ("live", "no_model")


def _explicit(args):
    """Flags the player typed: True on, False off, None left to the default."""
    haunt = None
    if getattr(args, "haunt", None) is not None:
        haunt = True
    elif getattr(args, "no_haunt", False):
        haunt = False
    next_use = None
    if getattr(args, "next_use", False):
        next_use = True
    elif getattr(args, "no_next_use", False):
        next_use = False
    return haunt, next_use


def _read_choice(directory):
    """The fresh game's recorded choice, or None for a pre-#198 run directory."""
    try:
        fd = secure_open(Path(directory) / CHOICE)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, "rb") as f:
        raw = f.read(4097)
    if len(raw) > 4096:
        raise ValueError("ordinary choice record too large")
    record = json.loads(raw)
    version = record.get("v") if isinstance(record, dict) else None
    if (
        type(version) is not int
        or not 1 <= version <= 8
        or record.keys()
        != {k for k, first in CHOICE_FIELDS.items() if first <= version}
        or type(record["haunt"]) is not bool
        or type(record["next_use"]) is not bool
    ):
        raise ValueError("invalid ordinary choice record")
    if version >= 3:
        m2 = record["m2"]
        flags = M2_FLAGS[: version - 3]
        if (
            type(m2) is not dict
            or m2.keys() != {"enabled", "cap", *flags}
            or any(m2[k] is not m2["enabled"] for k in flags)
            or type(m2["enabled"]) is not bool
            or type(m2["cap"]) is not int
            or m2["cap"] != 3
            or (m2["enabled"] and not record["next_use"])
        ):
            raise ValueError("invalid ordinary M2 choice")
    whispers = record.get("whispers")
    if whispers is not None and (
        not isinstance(whispers, dict)
        or set(whispers) != {"backend", "seed"}
        or whispers["backend"] not in ("m1", "adaptive")
        or (whispers["backend"] == "adaptive" and version < 6)
        or type(whispers["seed"]) is not int
        or not 0 <= whispers["seed"] < 2**63
    ):
        raise ValueError("invalid ordinary choice record")
    if record["v"] >= 7:
        from .author_config import from_record

        if record["author"] is None:
            raise ValueError("invalid ordinary choice record")
        from_record(record["author"])
    if record["v"] == 8 and record["authoring"] not in AUTHORING_STATES:
        raise ValueError("invalid ordinary choice record")
    pack, digest = record["haunt_pack"], record["haunt_sha256"]
    if record["haunt"]:
        if not (isinstance(pack, str) and isinstance(digest, str)):
            raise ValueError("invalid ordinary choice record")
    elif pack is not None or digest is not None:
        raise ValueError("invalid ordinary choice record")
    return record


def _pack_digest(pack):
    from .haunt import read_source

    return hashlib.sha256(read_source(pack)).hexdigest()


def _resolve_choice(args, restore_dir):
    """#198: --ordinary turns the hound and next-use on by default.

    Sets args.haunt / args.next_use to the effective choice. A fresh ordinary
    run returns the record to write into its run directory; restore follows
    that record and never re-reads today's defaults. A run directory from
    before #198 has no record and keeps exactly its explicit flags.
    """
    haunt, next_use = _explicit(args)
    author = getattr(args, "author", None)
    author_flags = getattr(args, "author_flags", False)
    args.author = None
    args.whispers = None
    args.next_use_programs = 1
    args.next_use_repair = False
    args.next_use_broad = False
    args.next_use_ring = False
    if restore_dir is not None:
        record = _read_choice(restore_dir)
        # Restore follows the record; the environment is not re-read. Explicit
        # authoring flags must match what the run recorded.
        from .author_config import from_record

        recorded = None if record is None else from_record(record.get("author"))
        if author_flags and author != recorded:
            raise ValueError("restore options conflict with the run's recorded choice")
        args.author = recorded
        # v7 (before slice 3a) never had a curio lane; follow it as off.
        args.authoring = None if record is None else record.get("authoring")
        if record is None:
            args.next_use = next_use is True
            return None
        if (haunt is not None and haunt != record["haunt"]) or (
            next_use is not None and next_use != record["next_use"]
        ):
            raise ValueError("restore options conflict with the run's recorded choice")
        whispers = record.get("whispers")
        if whispers is not None and (
            not _ordinary_whispers(args)
            or (args.seed is not None and args.seed != whispers["seed"])
        ):
            raise ValueError("restore options conflict with the run's recorded choice")
        if whispers is None and args.seed is not None and args.backend is None:
            raise ValueError("restore options conflict with the run's recorded choice")
        args.whispers = whispers
        if record["haunt"]:
            pack = args.haunt if args.haunt is not None else record["haunt_pack"]
            if _pack_digest(pack) != record["haunt_sha256"]:
                raise ValueError("haunt pack differs from the run's recorded pack")
            args.haunt = Path(pack)
        args.next_use = record["next_use"]
        if record.get("m2", {}).get("enabled"):
            args.next_use_programs = record["m2"]["cap"]
            # A v3 record keeps its recorded rules: no recurrence repair.
            args.next_use_repair = record["m2"].get("repair", False)
            # A v4 record keeps B's rules: no broad next-use.
            args.next_use_broad = record["m2"].get("broad", False)
            # A v5 record keeps C's rules: no ring.
            args.next_use_ring = record["m2"].get("ring", False)
        return None
    args.authoring = None
    if not args.ordinary:
        # Model authoring is an --ordinary feature: plain play validates the
        # settings and runs without model content. Explicit flags fail closed.
        if author_flags:
            raise ValueError("model-authoring settings apply to --ordinary play")
        args.next_use = next_use is True
        return None
    args.author = author
    if haunt is None:
        args.haunt = HAUNT_DEFAULT
    args.next_use = next_use is not False
    if _ordinary_whispers(args):
        args.whispers = dict(
            backend="adaptive", seed=0 if args.seed is None else args.seed
        )
    args.next_use_programs = 3 if args.next_use else 1
    args.next_use_repair = args.next_use
    args.next_use_broad = args.next_use
    args.next_use_ring = args.next_use
    record = {"v": 6, "haunt": args.haunt is not None, "next_use": args.next_use}
    record["m2"] = {
        "enabled": args.next_use,
        "cap": 3,
        **dict.fromkeys(M2_FLAGS, args.next_use),
    }
    record["whispers"] = args.whispers
    if author is not None:
        record["v"] = 7
        record["author"] = author.record()
    record["haunt_pack"] = record["haunt_sha256"] = None
    if args.haunt is not None:
        pack = Path(args.haunt).resolve()
        record["haunt_pack"] = str(pack)
        record["haunt_sha256"] = _pack_digest(pack)
    return record


def _write_choice(directory, record):
    """Exclusive, private and durable; never replaces an existing record."""
    fd = os.open(
        Path(directory) / CHOICE,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
        0o600,
    )
    with os.fdopen(fd, "wb") as f:
        f.write(json.dumps(record, sort_keys=True).encode() + b"\n")
        f.flush()
        os.fsync(f.fileno())


def _validate_startup_pending(backend, state, pending):
    """An existing mailbox is evidence, not permission to skip configuration."""
    if pending is not None and pending["at"] <= state.safe:
        raise ValueError("pending request has missed its safe index")
    if isinstance(backend, ScheduleBackend):
        expected = backend.next(state)
        if pending is not None and pending != expected:
            raise ValueError("pending request conflicts with selected pack")
    if isinstance(backend, OrdinaryBackend) and pending is not None:
        expected = backend.next(state)
        if expected is not None and pending != expected:
            raise ValueError("pending request conflicts with the recorded menu")


def _observe(reader, state, box, backend, *, next_use=False):
    for event in reader.read(allow_observations=next_use):
        ingest_live(state, backend, event)
    if reader.tail:
        raise ValueError("incomplete existing event history; reconcile before restore")
    if state.ended:
        raise ValueError("run already ended; select a fresh run directory")
    pending = box.pending(state)
    _validate_startup_pending(backend, state, pending)
    return pending


def _offline_loop(box, backend, reader, state, args, ready):
    """Use existing admission primitives; this loop owns no game state.

    Separate from director.run because that entry point acquires its own flock;
    reopening here would contend with our inherited lock. Keep the same bounded
    scheduling rules (including one choice per fresh safe index).
    """
    deadline = time.monotonic() + args.max_runtime
    submitted, last_choice = 0, None
    known_pending = None
    first = True
    next_use = None
    next_use_status = None
    if getattr(args, "next_use", False):
        from .next_use_schedule import NextUseScheduler

        next_use = NextUseScheduler(
            box.path,
            seed=0 if args.seed is None else args.seed,
            programs=getattr(args, "next_use_programs", 1),
            repair=getattr(args, "next_use_repair", False),
            broad=getattr(args, "next_use_broad", False),
            ring=getattr(args, "next_use_ring", False),
        )
    lane = getattr(args, "curio_lane", None)
    hound = getattr(args, "hound_lane", None)
    writer = getattr(args, "writer", None)

    def lanes_active():
        return any(x is not None and x.active for x in (lane, hound, writer))

    while time.monotonic() < deadline or first or lanes_active():
        # Authoring tasks have their own deadlines after scheduling ends.
        whispers = time.monotonic() < deadline or first
        for event in reader.read(allow_observations=getattr(args, "next_use", False)):
            if not ingest_live(state, backend, event):
                continue
            if lane is not None:
                lane.note(event)
            if hound is not None:
                hound.note(event)
            if writer is not None:
                writer.note(event)
        if next_use is not None:
            result = next_use.poll(box)
            status = result["status"]
            key = (getattr(next_use, "ordinal", 1), status)
            if key != next_use_status:
                print("chaos: next-use: " + status, file=sys.stderr, flush=True)
                next_use_status = key
        if first and reader.tail:
            raise ValueError("incomplete event history before game startup")
        if state.ended:
            return
        pending = box.pending(state, known=known_pending)
        if first:
            _validate_startup_pending(backend, state, pending)
        known_pending = dict(pending) if pending is not None else None
        if lane is not None and state.latest is not None:
            # A planned (published, unacknowledged) whisper keeps its unit.
            planned = REGISTRY[pending["mutation"]][0] if pending else 0
            lane.poll(planned_cost=planned, safe=state.safe, latest=state.latest)
        if hound is not None and state.latest is not None:
            hound.poll(safe=state.safe)
        if writer is not None and state.latest is not None:
            writer.poll(safe=state.safe)
        done = False
        if whispers and not pending:
            if isinstance(backend, ScheduleBackend):
                request = backend.next(state)
                done = request is None and not getattr(args, "next_use", False)
            else:
                request, last_choice = choose_live(state, backend, last_choice)
            if request:
                if submitted >= args.max_submissions:
                    done = True
                else:
                    box.submit(request, state)
                    known_pending = dict(request)
                    submitted += 1
        if first:
            os.write(ready, b"R")  # Ready means valid state + initial pack publication.
            os.close(ready)
            first = False
        if done and not lanes_active():
            return
        time.sleep(
            args.poll
            if lanes_active()
            else min(args.poll, max(0, deadline - time.monotonic()))
        )


def _fork_director(box, backend, reader, state, args, log):
    read_fd, write_fd = os.pipe()
    try:
        pid = os.fork()
    except BaseException:
        os.close(read_fd)
        os.close(write_fd)
        raise
    if pid:
        os.close(write_fd)
        return pid, read_fd
    # No terminal reads, writes or foreground-group signals in the director.
    try:
        os.close(read_fd)
        os.setsid()
        for sig in SIGNALS:
            signal.signal(sig, signal.SIG_DFL)
        null = os.open(os.devnull, os.O_RDONLY)
        os.dup2(null, 0)
        os.close(null)
        os.dup2(log, 1)
        os.dup2(log, 2)
        os.close(log)
        _offline_loop(box, backend, reader, state, args, write_fd)
        os._exit(0)
    except BaseException as exc:
        # No raw event contents or paths reach the terminal or log.
        os.write(
            2,
            ("chaos: offline director stopped (" + type(exc).__name__ + ")\n").encode(),
        )
        os._exit(2)


def _stop_director(pid):
    """Always reap; tolerate a director that already died, then bound shutdown."""
    if os.waitpid(pid, os.WNOHANG)[0]:
        return
    os.kill(pid, signal.SIGTERM)
    deadline = time.monotonic() + GRACE
    while time.monotonic() < deadline:
        if os.waitpid(pid, os.WNOHANG)[0]:
            return
        time.sleep(0.02)
    os.kill(pid, signal.SIGKILL)
    os.waitpid(pid, 0)


def _curio_preflight(args):
    source = getattr(args, "curio_source", None)
    bundle_root = getattr(args, "curio_bundle_root", None)
    candidate_id = getattr(args, "curio_candidate_id", None)
    if source is None and bundle_root is None and candidate_id is None:
        return None
    from . import curio_store as store

    prepared = store._source(source, bundle_root, candidate_id)
    if args.reuse_run_dir is not None:
        # Mailbox normally creates a missing lock. Curio restore must not do so.
        # Validate the original path, before _directory resolves any symlinks.
        with store._directory(args.reuse_run_dir) as d:
            fd = store._open_file(d, ".director.lock")
            os.close(fd)
    return prepared


def _curio_install(directory, box, prepared, *, restore):
    from . import curio_store as store

    with store._directory(directory) as d:
        # Reassert the SAME open file description, never reopen/unlock/reacquire.
        # Anchored identity checks reject a replaced lock, not just a busy one.
        store._private(os.fstat(box.lock))
        store._same_entry(d, ".director.lock", os.fstat(box.lock))
        fcntl.flock(box.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        store._same_entry(d, ".director.lock", os.fstat(box.lock))
        store._install_locked(d, *prepared, "verify" if restore else "fresh")


def _haunt_preflight(args):
    """Read the pack before any directory exists; the game re-validates it."""
    source = getattr(args, "haunt", None)
    if source is None:
        return None
    from .haunt import read_source

    return read_source(source)


def _haunt_install(box, raw, *, restore):
    """The existing `chaos haunt` publication, under the supervisor's own lock.

    Fresh play publishes haunting.lua exactly once. Restore only verifies the
    installed bytes: no repair, and a run that never had a candidate fails
    closed before the game starts.
    """
    from . import haunt

    if restore:
        haunt.verify(box.path, raw)
    else:
        haunt.publish(box.path, raw)


def _curio_validator(args, root):
    """The native validator library, or None (then: no model curio)."""
    path = getattr(args, "curio_validator", None)
    if path is None and os.environ.get("NYARLATHACK_CURIO_VALIDATOR"):
        path = Path(os.environ["NYARLATHACK_CURIO_VALIDATOR"])
    if path is None:
        path = root / "curio-validator.so"
        if not path.is_file():
            return None
    from .curio_native import CurioValidator

    return CurioValidator(Path(path).absolute())


def _author_ledger(config):
    from . import xai

    if config.provider in ("xai", "xai-oauth"):
        return xai.XaiLedger(), False
    path = Path(xai.default_ledger()).with_name("oauth-curio-ledger.json")
    return path, not path.exists()


def _authoring_startup(args, choice, root, restore_dir):
    """Slice 3a: build the authoring backend BEFORE any run directory,
    mailbox, ledger row or fork exists (building may os.execv into Hermes).

    Returns None when this game has no curio lane, else a dict with the
    backend (None when the provider proved unusable), validator and game id.
    A fresh record gains "authoring": "live" or "no_model"; restore follows
    the record and never re-decides it.
    """
    if args.author is None:
        return None
    if restore_dir is not None and getattr(args, "authoring", None) != "live":
        return None
    from . import curio_author
    from .xai import NoModelReachable

    game = None
    if restore_dir is not None:
        from .curio_director import read_lane

        lane = read_lane(restore_dir)
        game = None if lane is None else lane["game"]
    game = game or os.urandom(16).hex()
    # Build first: this is where Hermes may re-exec the interpreter.
    ledger, fresh = _author_ledger(args.author)
    backend, reason = None, None
    try:
        backend = curio_author.build_backend(
            args.author, ledger=ledger, run_id=game, fresh_ledger=fresh
        )
    except NoModelReachable:
        reason = "no_model_reachable"
    validator = _curio_validator(args, root) if backend is not None else None
    if backend is not None and validator is None:
        backend, reason = None, "no_validator"
    if reason is not None:
        print(
            "chaos: model authoring unavailable (" + reason + "); "
            "this game runs without model content",
            file=sys.stderr,
            flush=True,
        )
    if choice is not None:
        choice["v"] = 8
        choice["authoring"] = "live" if backend is not None else "no_model"
        if backend is None:
            return None
    model_hound = _model_hound(args, restore_dir)
    hound = None
    if backend is not None and model_hound:
        # Slice 5a: the hound's own backend (ledger surface "haunt"), built
        # here too, before any run state.
        from . import hound_author

        try:
            hound = hound_author.build_backend(args.author, ledger=ledger, run_id=game)
        except NoModelReachable:
            hound = None
    if restore_dir is None and hound is None:
        model_hound = False  # footsteps.lua at start, exactly as without a model
    writer = None
    if backend is not None:
        from . import understudy

        try:
            writer = understudy.build_backend(args.author, ledger=ledger, run_id=game)
        except NoModelReachable:
            writer = None
    return dict(
        backend=backend,
        validator=validator,
        game=game,
        reason=reason,
        hound=hound,
        model_hound=model_hound,
        writer=writer,
    )


def _model_hound(args, restore_dir):
    """Slice 5a: whether this game's hound is model-designed.

    Fresh: an xAI provider is live and the hound is the default pack (the
    model replaces footsteps.lua, which stays the fallback); an explicit
    --haunt PACK keeps that pack. Restore follows the run: a hound lane record
    exists exactly when the fresh game chose a model hound."""
    if restore_dir is not None:
        from .hound_director import LANE

        return (Path(restore_dir) / LANE).exists()
    from .hound_author import PROVIDERS

    return (
        args.author is not None
        and args.author.provider in PROVIDERS
        and args.haunt is not None
        and Path(args.haunt).resolve() == HAUNT_DEFAULT
    )


def _curio_lane(directory, authoring, *, fresh):
    if authoring is None:
        return None
    from .curio_director import CurioLane, new_lane

    if fresh:
        new_lane(directory, game=authoring["game"])
    lane = CurioLane(directory, authoring["backend"], validator=authoring["validator"])
    if authoring["backend"] is None and authoring["reason"]:
        lane.mark_no_model(authoring["reason"])
    return lane


def _hound_lane(directory, authoring, *, fresh):
    """The run's hound lane, or None (then footsteps.lua was installed at
    start). A restored lane runs even when its backend cannot be rebuilt: it
    then falls back to footsteps.lua and never asks."""
    if authoring is None or not authoring["model_hound"]:
        return None
    from .hound_author import HoundValidator
    from .hound_director import HoundLane, new_lane

    if fresh:
        new_lane(directory, game=authoring["game"])
    validator = authoring["validator"]
    if validator is not None:
        validator = HoundValidator(Path(validator.library).absolute())
    return HoundLane(directory, authoring["hound"], validator=validator)


def _writer(directory, backend, authoring, *, fresh):
    """Who writes the Understudy's acts: the model, or the pack without one."""
    if not isinstance(backend, AdaptiveBackend):
        return None
    from .understudy import Writer, new_lanes

    model = None if authoring is None else authoring["writer"]
    if fresh and model is not None:
        new_lanes(directory, game=authoring["game"])
    return Writer(directory, backend, model)


def _with_earlier_lives(what, root, directory):
    """Never worth losing a game over."""
    from . import lives

    try:
        getattr(lives, what)(root, directory)
    except (OSError, ValueError):
        print("chaos: could not " + what + " an earlier life", file=sys.stderr)


def play(args):
    tiled = getattr(args, "browser", False)
    if tiled:
        args.ordinary = True
        if args.game_args or args.game != Path("dnethack"):
            raise ValueError("browser play uses the standard game")
        from .ordinary_start import hero_name

        args.name = hero_name(args.name, os.environ, args.reuse_run_dir)
    elif getattr(args, "name", None) is not None:
        raise ValueError("--name needs --browser; elsewhere use -- -u NAME")
    default_runtime = args.max_runtime is None
    if default_runtime:
        args.max_runtime = 86400 if tiled else 300
    backend, root, executable = _configuration(args)
    refused = _refuse_ordinary_over_save(args, root)
    if refused is not None:
        return refused
    curio = _curio_preflight(args)
    restore_dir = _directory(args) if args.reuse_run_dir is not None else None
    choice = _resolve_choice(args, restore_dir)
    if args.whispers is not None:
        if args.whispers["backend"] == "adaptive":
            args.seed = args.whispers["seed"]
            backend = AdaptiveBackend(args.seed)
            # Market offers and rules come from this director for the whole
            # game, with or without a model author; the lanes keep their clocks.
            if default_runtime:
                args.max_runtime = 86400
        else:
            backend = OrdinaryBackend(args.whispers["seed"])
    if args.max_submissions is None:
        args.max_submissions = default_submissions(backend)
    authoring = _authoring_startup(args, choice, root, restore_dir)
    haunt = _haunt_preflight(args)
    directory = restore_dir if restore_dir is not None else _directory(args)
    print(
        "chaos: run directory " + json.dumps(str(directory)) + " (preserved on exit)",
        file=sys.stderr,
        flush=True,
    )
    game = None
    browser = None
    director = None
    ready = None
    received = None
    interrupted_at = None

    def forward(sig, _frame):
        nonlocal received, interrupted_at
        if received is None:
            received, interrupted_at = sig, time.monotonic()
        if game is not None and game.poll() is None:
            game.send_signal(signal.SIGHUP if tiled else sig)

    old_handlers = {sig: signal.signal(sig, forward) for sig in SIGNALS}
    try:
        with Mailbox(directory) as box:
            # Supervisor holds this exact lock until game AND director are reaped.
            reader = EventReader(
                directory / "events.jsonl", args.max_bytes, args.max_events
            )
            state = State()
            _observe(reader, state, box, backend, next_use=args.next_use)
            try:
                journal = secure_open(directory / "whispers.jsonl")
            except FileNotFoundError:
                pass
            else:
                os.close(journal)
            if curio is not None:
                _curio_install(
                    args.reuse_run_dir or args.run_dir or directory,
                    box,
                    curio,
                    restore=args.reuse_run_dir is not None,
                )
            if choice is not None:
                _write_choice(directory, choice)
            if tiled and restore_dir is None:
                from .ordinary_start import keep_name

                keep_name(directory, args.name)
            model_hound = authoring is not None and authoring["model_hound"]
            if haunt is not None and not model_hound:
                _haunt_install(box, haunt, restore=args.reuse_run_dir is not None)
            args.curio_lane = _curio_lane(
                directory, authoring, fresh=args.reuse_run_dir is None
            )
            # A model hound: the lane publishes haunting.lua (model or
            # footsteps fallback) while the game runs; nothing at start.
            args.hound_lane = _hound_lane(
                directory, authoring, fresh=args.reuse_run_dir is None
            )
            remembers = isinstance(backend, AdaptiveBackend) and not args.no_memory
            if remembers and args.reuse_run_dir is None:
                _with_earlier_lives("tell", root, directory)
            args.writer = _writer(
                directory, backend, authoring, fresh=args.reuse_run_dir is None
            )
            log = secure_open(
                directory / "director.log", os.O_WRONLY | os.O_CREAT | os.O_APPEND
            )
            try:
                director, ready = _fork_director(box, backend, reader, state, args, log)
            finally:
                os.close(log)
            try:
                deadline = time.monotonic() + 5
                while not received and time.monotonic() < deadline:
                    if select.select([ready], [], [], 0.05)[0]:
                        if os.read(ready, 1) != b"R":
                            raise ValueError("offline director startup failed")
                        break
                else:
                    if received:
                        return -received
                    raise ValueError("offline director startup timed out")
                os.close(ready)
                ready = None
                if received:
                    return -received
                game_args = args.game_args
                if game_args[:1] == ["--"]:
                    game_args = game_args[1:]
                env = dict(os.environ, NYARLATHACK_RUN_DIR=str(directory))
                if args.ordinary:
                    from .ordinary_start import OPTIONS, reject_wizard_args

                    reject_wizard_args(game_args)
                    env.setdefault("NETHACKOPTIONS", OPTIONS)
                if isinstance(backend, AdaptiveBackend):
                    # A new game saves this; a restored one ignores it. Set
                    # NYARLATHACK_UNDERSTUDY=0 to play without it.
                    env.setdefault("NYARLATHACK_UNDERSTUDY", "1")
                if args.next_use:
                    env["NYARLATHACK_OBSERVATIONS"] = "1"
                    env["NYARLATHACK_NEXT_USE_ADMIT"] = "1"
                command = [str(executable), *game_args]
                if tiled:
                    from .browser import Browser

                    browser = Browser()
                    game = browser.start(command, root, env, args.name)
                else:
                    game = subprocess.Popen(command, cwd=root, env=env)
                # A signal can arrive inside Popen before assignment to game.
                if received:
                    game.send_signal(signal.SIGHUP if tiled else received)
                grace = SAVE_GRACE if tiled else GRACE
                while game.poll() is None:
                    if (
                        interrupted_at is not None
                        and time.monotonic() - interrupted_at >= grace
                    ):
                        game.kill()
                    try:
                        game.wait(timeout=0.05)
                    except subprocess.TimeoutExpired:
                        pass
                return -received if received else game.returncode
            finally:
                if ready is not None:
                    os.close(ready)
                if game is not None and game.poll() is None:
                    if tiled:
                        game.send_signal(signal.SIGHUP)
                    else:
                        game.terminate()
                    try:
                        game.wait(timeout=SAVE_GRACE if tiled else GRACE)
                    except subprocess.TimeoutExpired:
                        game.kill()
                        game.wait()
                if director is not None:
                    _stop_director(director)
                if remembers and game is not None:
                    _with_earlier_lives("remember", root, directory)
                if browser is not None:
                    browser.close()
                    name = _ordinary_name(env, [])
                    if name and _save_path(root, env, name).is_file():
                        print(
                            "Resume your game with\n  "
                            + _resume_command(args, root, directory),
                            file=sys.stderr,
                        )
                print(
                    "chaos: director stopped; run data retained",
                    file=sys.stderr,
                    flush=True,
                )
    finally:
        for sig, handler in old_handlers.items():
            signal.signal(sig, handler)
