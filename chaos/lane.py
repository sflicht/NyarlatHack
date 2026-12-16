"""Shared curio and hound authoring, evidence and publication (NGPL).

Write the lane record before any send. On restore, keep a verified answer
or abandon the request without asking again. The lane's clock covers both
transport and validation, including at most one regeneration. A late result
can finish its ledger entry but never become ready. Store transport receipts
only, never credentials or request headers.

Each director supplies the trigger, the author and the publication rule.
"""

from collections.abc import Callable
import json
import os
import threading
import time
from pathlib import Path

from . import curio, curio_store as store

DEADLINE_S = 480  # one clock, including prompt composition and regeneration

LANE_DEADLINE = "LaneDeadline"
ERROR_TYPES = (LANE_DEADLINE,)  # optional key: only the lane-clock failure
# Steps that may carry it: the failure, and the hound's fallback after it.
ERROR_STEPS = ("failed", "fallback")
REGENERATE = ("envelope_rejected",)  # proposal 3.8: not JSON, or over size
KEYS = {"v", "game", "seed", "step", "safe", "outcome", "evidence"}


class SendFailed(Exception):
    """send() gave up: outcome "deadline" or "transport_failed", with the
    receipt fields to record."""

    def __init__(self, outcome, fields):
        super().__init__(outcome)
        self.outcome = outcome
        self.fields = fields


def send(backend, instructions, prompt, *, started, deadline_s):
    """Up to three ledgered sends within one deadline; returns (raw,
    transport, attempts). Backends without an explicit retry hint are never
    retried; all known send receipts are kept in attempts."""
    backend.deadline = started + deadline_s
    attempts = []
    for attempt in range(3):
        # A backend must opt in after a known-durable transport failure;
        # never retry arbitrary validation, credential or ledger errors.
        backend.retry_delay = None
        try:
            raw, transport = backend.generate(instructions, prompt, return_receipt=True)
            attempts.append(transport)
            return raw, transport, attempts
        except Exception as exc:
            transport = getattr(backend, "last_receipt", None)
            attempts.append(transport)
            delay = getattr(backend, "retry_delay", None)
            remaining = backend.deadline - time.monotonic()
            timed_out = isinstance(exc, TimeoutError) or remaining <= 0
            if (
                not timed_out
                and attempt < 2
                and delay is not None
                and delay >= 0
                and delay < remaining
            ):
                time.sleep(delay)
                continue
            raise SendFailed(
                "deadline" if timed_out else "transport_failed",
                dict(
                    error_type=type(exc).__name__[:80],
                    latency_s=round(time.monotonic() - started, 3),
                    transport=transport,
                    transport_attempts=attempts,
                ),
            ) from None
    raise AssertionError("unreachable: the last attempt returns or raises")


def encode(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


# Evidence files end with a newline. The original lane records do not.
def encode_evidence(value: dict) -> bytes:
    return encode(value) + b"\n"


def read_json(directory: int, name: str) -> dict:
    raw = store._read(directory, name, 262144)
    value = json.loads(raw)
    if raw != encode_evidence(value):
        raise ValueError(f"noncanonical {name}")
    return value


def prompt_record(
    history: dict,
    game_seed: int,
    event: dict,
    layer: str,
    instructions: str,
    prompt: str,
) -> dict:
    return dict(
        v=1,
        game_seed=game_seed,
        layer=layer,
        history_event=event,
        public_context_sha256=store._digest(encode(history)),
        prompt_sha256=store._digest((instructions + "\0" + prompt).encode()),
        instructions=instructions,
        prompt=prompt,
    )


def start_request(deadline_s: float, clock: Callable[[], float]) -> float:
    if type(deadline_s) not in (int, float) or not 0 < deadline_s <= DEADLINE_S:
        raise ValueError(f"authoring deadline outside 0..{DEADLINE_S} seconds")
    return clock()


def _new_directory(path: Path) -> Path:
    path = Path(path).absolute()
    with store._directory(path.parent) as parent:
        os.mkdir(path.name, 0o700, dir_fd=parent)
        os.fsync(parent)
    return path


def author(
    backend,
    evidence_dir: Path,
    prepared: dict,
    *,
    started: float,
    deadline_s: float,
    clock: Callable[[], float],
    gate: Callable | None,
    identity: dict,
    parse_source: Callable[[str], bytes],
    validate: Callable[[bytes], dict],
    check_text: Callable[[dict], list] | None = None,
) -> dict:
    """Persist one request, including failures. The gate settles a live result.

    Curios and hounds have different envelopes, native checks and v1 identity
    fields. The order of writes, clock checks and hashes must match for both.
    """
    evidence = _new_directory(evidence_dir)
    receipt = dict(
        identity,
        v=1,
        layer=prepared["layer"],
        prompt_sha256=prepared["prompt_sha256"],
        public_context_sha256=prepared["public_context_sha256"],
        history_event=prepared["history_event"],
        deadline_s=deadline_s,
        outcome=None,
        error_type=None,
        latency_s=None,
        transport=None,
        raw_response_sha256=None,
        lua_source_sha256=None,
        native=None,
    )
    if check_text is not None:
        receipt["truth_hits"] = None
    with store._directory(evidence) as d:
        store._publish(d, "prompt.json", encode_evidence(prepared))

        def write(outcome, fields):
            receipt.update(fields, outcome=outcome)
            store._publish(d, "receipt.json", encode_evidence(receipt))
            return dict(receipt)

        def finish(outcome, **fields):
            if gate is None:
                return write(outcome, fields)
            return gate(outcome, fields, write)

        try:
            raw, transport, attempts = send(
                backend,
                prepared["instructions"],
                prepared["prompt"],
                started=started,
                deadline_s=deadline_s,
            )
        except SendFailed as failed:
            return finish(failed.outcome, **failed.fields)
        receipt["transport_attempts"] = attempts
        arrived = clock()
        raw_bytes = raw.encode("utf-8")
        store._publish(d, "raw-response.txt", raw_bytes)
        receipt.update(
            latency_s=round(arrived - started, 3),
            transport=transport,
            raw_response_sha256=store._digest(raw_bytes),
        )
        # The transport's timeout bounds each socket wait, not the whole
        # response, so a slow stream can finish late. Late is never installed.
        if arrived > started + deadline_s:
            return finish("deadline", error_type="LateResponse")
        try:
            source = parse_source(raw)
        except ValueError:
            return finish("envelope_rejected", error_type="ValueError")
        store._publish(d, "source.lua", source)
        receipt["lua_source_sha256"] = store._digest(source)
        native = validate(source)
        receipt["native"] = native
        if not native["admitted"]:
            return finish("native_rejected")
        checks = {"truth_hits": check_text(native)} if check_text is not None else {}
        if clock() > started + deadline_s:
            return finish("deadline", error_type="LateValidation", **checks)
        return finish(
            "truth_rejected" if checks.get("truth_hits") else "ready", **checks
        )


def read_evidence(
    evidence_dir: Path, label: str, parse_source: Callable[[str], bytes]
) -> dict:
    """Re-parse the recorded envelope and verify the exact bytes before use."""
    with store._directory(evidence_dir) as d:
        prepared = read_json(d, "prompt.json")
        receipt = read_json(d, "receipt.json")
        if receipt["outcome"] != "ready":
            action = "installed" if label == "curio" else "published"
            raise ValueError(f"only a ready {label} can be {action} or replayed")
        raw = store._read(d, "raw-response.txt", curio.MAX_RESPONSE_BYTES)
        source = store._read(d, "source.lua", curio.MAX_SOURCE_BYTES)
    joined = (prepared["instructions"] + "\0" + prepared["prompt"]).encode()
    history = json.loads(prepared["prompt"]).get("public_history")
    if (
        store._digest(joined) != prepared["prompt_sha256"]
        or prepared["prompt_sha256"] != receipt["prompt_sha256"]
        or prepared["layer"] != curio.seeded_layer(prepared["game_seed"])
        or prepared["layer"] != receipt["layer"]
        or history is None
        or store._digest(encode(history)) != receipt["public_context_sha256"]
        or store._digest(raw) != receipt["raw_response_sha256"]
        or parse_source(raw.decode("utf-8")) != source
        or store._digest(source) != receipt["lua_source_sha256"]
    ):
        raise ValueError(f"{label} evidence hash chain does not verify")
    return receipt


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read_path(path, cap=store.MAX_SOURCE_BYTES):
    path = Path(path)
    with store._directory(path.parent) as d:
        return store._read(d, path.name, cap)


def rename_publish(directory, name, raw, *, replace):
    """Write a private temporary, fsync, rename(2). The final name never has a
    second link and never holds a partial file."""
    path = Path(directory)
    temporary = path / (".publish-" + os.urandom(8).hex())
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            view = view[os.write(fd, view) :]
        os.fsync(fd)
    finally:
        os.close(fd)
    try:
        if not replace:
            with store._directory(path) as d:
                if store._exists(d, name):
                    raise FileExistsError(name + " already published")
        # The director is the run directory's single writer (it shares the
        # supervisor's .director.lock), so check-then-rename cannot race.
        os.rename(temporary, path / name)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    sync_directory(path)


def publish_source(directory, raw, *, name):
    """Publish once; an identical existing file is an earlier completed
    publish (crash before the lane record), anything else is a conflict."""
    try:
        rename_publish(directory, name, raw, replace=False)
    except FileExistsError:
        if read_path(Path(directory) / name) != raw:
            raise ValueError(name + " conflicts with the evidence") from None


def read_record(directory, name, *, steps, evidence, label):
    """The last durable lane record, or None when this game never asked."""
    with store._directory(directory) as d:
        if not store._exists(d, name):
            return None
        raw = store._read(d, name, 4096)
    record = json.loads(raw)
    if (
        type(record) is not dict
        or set(record) - {"error_type"} != KEYS
        or record.get("error_type", ERROR_TYPES[0]) not in ERROR_TYPES
        or ("error_type" in record and record["step"] not in ERROR_STEPS)
        or record["v"] != 1
        or record["step"] not in steps
        or record["evidence"] not in (None, *evidence)
        or type(record["game"]) is not str
        or not 1 <= len(record["game"]) <= 64
        or not set(record["game"]) <= set("0123456789abcdef")
        or type(record["seed"]) is not int
        or not 0 <= record["seed"] < 2**63
    ):
        raise ValueError("invalid " + label + " lane record")
    return record


def write_record(
    directory, name, record, step, safe, outcome=None, evidence=None, error_type=None
):
    record = dict(record, step=step, safe=safe, outcome=outcome, evidence=evidence)
    record.pop("error_type", None)
    if error_type is not None:
        record["error_type"] = error_type
    rename_publish(directory, name, encode(record), replace=True)
    return record


def new_record(directory, name, *, game=None, seed=None):
    """Fresh game with authoring configured: the per-game identity (ledger
    run id) and seed, durable before anything else."""
    record = dict(
        v=1,
        game=game or os.urandom(16).hex(),
        seed=int.from_bytes(os.urandom(8), "big") >> 1 if seed is None else seed,
        step="idle",
        safe=None,
        outcome=None,
        evidence=None,
    )
    rename_publish(directory, name, encode(record), replace=False)
    return record


class AuthoringLane:
    """One background authoring request per game; poll() never blocks."""

    LANE = None
    EVIDENCE = ()
    STEPS = ()
    LABEL = None
    # Outcomes that earn the one regeneration (inside the same lane-clock
    # deadline). A surface may widen it; see HoundLane.
    REGENERATE = REGENERATE

    def __init__(self, directory, backend, *, validator, deadline_s, clock):
        """Follows the run's lane record. No record: authoring was never
        configured for this surface, the lane is off. clock is the lane's
        monotonic clock; the deadline is measured on it."""
        self.directory = Path(directory)
        self.backend = backend
        self.validator = validator
        self.deadline_s = deadline_s
        self.clock = clock
        # Shared with the authoring thread: _started, _expired, _settled.
        self._lock = threading.Lock()
        self._started = None
        self._expired = False  # the lane's clock gave up; results are void
        self._settled = False  # a ready receipt was written in time
        self.thread = None
        self.receipts = []
        self.record = read_record(
            self.directory,
            self.LANE,
            steps=self.STEPS,
            evidence=self.EVIDENCE,
            label=self.LABEL,
        )
        self.state = self.record["step"] if self.record else "off"
        if self.record is not None:
            self.game_seed = self.record["seed"]
            if backend is not None and hasattr(backend, "run_id"):
                backend.run_id = self.record["game"]  # the ledger's game
        if self.state == "requested":
            self._restore_in_flight()
        if self.state == "idle" and (backend is None or validator is None):
            self.mark_no_model("no_backend" if backend is None else "no_validator")

    def _author_once(self, evidence_dir, remaining):
        """One authoring request into a fresh evidence directory; returns its
        final receipt, written through self._gate."""
        raise NotImplementedError

    def _read_evidence(self, evidence_dir):
        """Verify a ready evidence directory read-only; return its receipt."""
        raise NotImplementedError

    def _write(self, step, safe, outcome=None, evidence=None, error_type=None):
        self.record = write_record(
            self.directory,
            self.LANE,
            self.record,
            step,
            safe,
            outcome,
            evidence,
            error_type,
        )
        self.state = step

    def _restore_in_flight(self):
        """Never ask again. Keep a completed ready answer; abandon the rest."""
        for name in reversed(self.EVIDENCE):
            try:
                receipt = self._read_evidence(self.directory / name)
            except (OSError, ValueError):
                continue
            self._write("ready", self.record["safe"], "ready", name)
            self.receipts.append(receipt)
            return
        self._write("failed", self.record["safe"], "abandoned_on_restore")

    def mark_no_model(self, reason):
        """A configured provider proved unusable: no model content this game."""
        if self.state == "idle":
            self._write("no_model", None, reason)

    def _start(self, safe):
        # Durable BEFORE any send: a restore after this never asks again.
        self._write("requested", safe)
        self._started = self.clock()  # the deadline runs from the request
        self.thread = threading.Thread(target=self._author, daemon=True)
        self.thread.start()

    def _advance(self, safe):
        """The requested step: settle a finished thread, or expire it."""
        if not self.thread.is_alive():
            self._finished(safe)
        else:
            self._check_deadline(safe)

    def _remaining(self):
        return self.deadline_s - (self.clock() - self._started)

    def _author(self):
        for name in self.EVIDENCE:
            # One total deadline: a regeneration gets only what is left.
            remaining = self._remaining()
            if remaining <= 0 or self._expired:
                break
            try:
                receipt = self._author_once(self.directory / name, remaining)
            except Exception as exc:  # recorded, never raised into the loop
                receipt = dict(outcome="lane_error", error_type=type(exc).__name__)
            receipt["evidence"] = name
            self.receipts.append(receipt)
            if receipt["outcome"] not in self.REGENERATE:
                break  # at most one regeneration, only for this lane's rows

    def _gate(self, outcome, fields, write):
        """Called by the surface's author function for its final receipt, on
        the authoring thread. Past the lane's deadline the receipt is written
        as the lane's deadline failure, never as ready; in time, a ready
        receipt settles the request so poll() no longer expires it."""
        with self._lock:
            if self._expired or self._remaining() <= 0:
                self._expired = True
                # What the late thread would have reported, kept for the
                # record only; the outcome is the lane's deadline.
                late = dict(fields, error_type=LANE_DEADLINE, late_outcome=outcome)
                return write("deadline", late)
            if outcome == "ready":
                self._settled = True
            return write(outcome, fields)

    def _check_deadline(self, safe):
        """The thread is still running: fail durably once the lane's own
        clock passes the deadline, whatever the transport is doing."""
        with self._lock:
            if self._settled or self._remaining() > 0:
                return
            self._expired = True
        self._write("failed", safe, "deadline", error_type=LANE_DEADLINE)
        # The daemon thread is left to finish its own ledger row; its result
        # is void (see _gate) and nothing reads self.receipts any more.

    def _finished(self, safe):
        last = self.receipts[-1] if self.receipts else dict(outcome="lane_error")
        ready = last["outcome"] == "ready"
        self._write(
            "ready" if ready else "failed",
            safe,
            last["outcome"],
            last.get("evidence") if ready else None,
            error_type=(
                LANE_DEADLINE if last.get("error_type") == LANE_DEADLINE else None
            ),
        )
        self.thread = None

    def wait(self, timeout=None):
        if self.thread is not None:
            self.thread.join(timeout)
