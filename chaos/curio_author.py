"""Curio authoring from public game history (NGPL).

Build the backend before creating game state. Hermes may restart Python.
The native checks cover admission and a grid of possible later uses. Curios
also check the displayed text. Only a verified ready source may be installed.
The recorded install index describes publication. The engine decides when
to admit it.
"""

from pathlib import Path
import time

from . import curio, curio_store as store, curio_truth, lane
from .history import public_context, snapshot_history
from .lane import DEADLINE_S, encode_evidence as _encode

_sha = store._digest

SURFACE = "curio"
OUTCOMES = (
    "transport_failed",
    "deadline",
    "envelope_rejected",
    "native_rejected",
    "truth_rejected",
    "ready",
)


def build_backend(config, *, ledger, run_id, client_factory=None, fresh_ledger=False):
    """The configured authoring backend, or None when nothing is configured.

    ledger is a chaos.xai.XaiLedger for xai/xai-oauth, or the openai-codex
    ledger path. Raises chaos.xai.NoModelReachable when an xAI provider is
    configured but unusable (no Hermes login, key variable unset).
    """
    if config is None:
        return None
    if config.provider in ("xai", "xai-oauth"):
        from . import xai

        return xai.build(
            config,
            ledger,
            run_id=run_id,
            surface=SURFACE,
            timeout=DEADLINE_S,
            client_factory=client_factory,
        )
    if config.provider == "openai-codex":
        from .oauth import CURIO_PURPOSE, OAuthBackend

        return OAuthBackend(
            ledger,
            model=config.model,
            purpose=CURIO_PURPOSE,
            client_factory=client_factory,
            fresh_ledger=fresh_ledger,
        )
    raise ValueError("unknown authoring provider")


def compose(events_dir, *, game_seed, role=None):
    """The exact prompt for a game, from checked native history only (rule 6)."""
    state, proof = snapshot_history(events_dir)
    history = public_context(state)
    public = {"sanity": state.latest["sanity"], "insight": state.latest["insight"]}
    if role is not None:
        public["role"] = role
    layer = curio.seeded_layer(game_seed)
    prompt = curio.compose_prompt(public, literary_layer=layer, history=history)
    record = lane.prompt_record(
        history, game_seed, proof["event"], layer, prompt.instructions, prompt.prompt
    )
    return dict(record, public=public)


def _source(raw: str) -> bytes:
    return curio.parse_envelope(raw).lua_source


def _check_text(native: dict) -> list:
    return curio_truth.check(curio_truth.curio_texts(native))


def author_curio(
    backend,
    *,
    events_dir,
    evidence_dir,
    game_seed,
    validator,
    role=None,
    deadline_s=DEADLINE_S,
    gate=None,
):
    """Publish the evidence for one curio after both native and prose checks."""
    started = lane.start_request(deadline_s, time.monotonic)
    prepared = compose(events_dir, game_seed=game_seed, role=role)
    config = getattr(backend, "config", None)
    provider = getattr(config, "provider", None)
    if provider is None:
        provider = "openai-codex"
    model = getattr(config, "model", None) or backend.model

    def validate(source: bytes) -> dict:
        public = prepared["public"]
        native = validator.validate(source, public["sanity"], public["insight"])
        native["library_sha256"] = validator.library_sha256
        return native

    return lane.author(
        backend,
        evidence_dir,
        prepared,
        started=started,
        deadline_s=deadline_s,
        clock=time.monotonic,
        gate=gate,
        identity=dict(provider=provider, model=model, game_seed=game_seed),
        parse_source=_source,
        validate=validate,
        check_text=_check_text,
    )


def read_evidence(evidence_dir):
    return lane.read_evidence(evidence_dir, SURFACE, _source)


def install(run_directory, evidence_dir, *, safe):
    """Publish a ready curio into a run directory and record the safe point.

    safe is the run's latest safe-point index when the source is published;
    the engine reads it at the next safe point. Standalone, like
    curio_store.install_saved_source: a running director instead installs
    under its own held lock (slice 3).
    """
    if type(safe) is not int or safe < 0:
        raise ValueError("safe point index must be a nonnegative integer")
    receipt = read_evidence(evidence_dir)
    with store._directory(evidence_dir) as d:
        if store._exists(d, "install.json"):
            raise ValueError("curio evidence already installed")
    result = store.install_saved_source(
        run_directory, source_file=Path(evidence_dir) / "source.lua"
    )
    if result["source_sha256"] != receipt["lua_source_sha256"]:
        raise ValueError("installed source differs from the evidence")
    record = dict(v=1, safe=safe, source_sha256=result["source_sha256"])
    with store._directory(evidence_dir) as d:
        store._publish(d, "install.json", _encode(record))
    return record


def read_install(evidence_dir):
    with store._directory(evidence_dir) as d:
        record = lane.read_json(d, "install.json")
    if set(record) != {"v", "safe", "source_sha256"} or record["v"] != 1:
        raise ValueError("invalid install record")
    if type(record["safe"]) is not int or record["safe"] < 0:
        raise ValueError("invalid install safe point")
    return record
