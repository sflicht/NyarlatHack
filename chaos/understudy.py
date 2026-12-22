"""Who writes the Understudy: a model, or the hand-written pack (NGPL).

One script per act. It names the habits to go after, the moment that brings the
double out, how it plays the scene and six lines of speech. That is everything
a script can decide. src/chaos_script.c reads it again under the same rules,
and src/chaos_understudy.c owns numbers, fights and endings.

Each act has its own lane (chaos/lane.py), so a game asks a model at most three
times, once per act, and never again after a restore. Without a model, after a
failure or when time runs out, the act comes from chaos/packs/understudy.json.
A published act is two files: understudy-N.json, whole, for this director, and
understudy-N.txt, the part the engine takes up when it admits a `script`
whisper. Copying the .txt files next to a replayed whisper log replays them.

The hero's name never goes to the model: it may be the player's own.
"""

import json
from pathlib import Path
import random
import re
import time

from . import curio, curio_store as store, lane
from .history import public_context, snapshot_history

SURFACE = "understudy"
PROVIDERS = ("xai", "xai-oauth")
ACTS = (1, 2, 3)
HABITS = ("hand", "stride", "blow", "breath", "voice", "retreat")
# In the order of the enums in include/chaos_script.h.
COMES = ("at_once", "arrive", "kill", "rest", "door", "speak")
MANNERS = ("duel", "stalk", "ambush", "chorus")
SAYS = ("call", "enter", "right", "wrong", "beaten", "wins")
MAX_LINE = 90
MAX_RESPONSE = 4096
DEADLINE_S = lane.DEADLINE_S
PACK = Path(__file__).with_name("packs") / "understudy.json"
_PROMPTS = Path(__file__).with_name("prompts")
_SPEECH = re.compile(r"[ -~]+")
_FORBIDDEN = re.compile(r'["\\\[\]{}<>|%]|--|^ | $')
# Speech may lie about anything but the game itself.
_OUT_OF_PLAY = re.compile(
    r"\d|\b(sanity|insight|hit points?|hp|experience levels?|keyboard|escape key"
    r"|save file|dungeon master|language model|json)\b",
    re.IGNORECASE,
)


def check(script):
    """The one shape a script may have. Returns it, or raises ValueError."""
    if type(script) is not dict or set(script) != {"seek", "comes", "manner", "says"}:
        raise ValueError("a script has exactly seek, comes, manner and says")
    seek, says = script["seek"], script["says"]
    if (
        type(seek) is not list
        or not 2 <= len(seek) <= 4
        or any(type(h) is not str or h not in HABITS for h in seek)
        or len(set(seek)) != len(seek)
    ):
        raise ValueError("seek names two to four different habits")
    for key, allowed in (("comes", COMES), ("manner", MANNERS)):
        if type(script[key]) is not str or script[key] not in allowed:
            raise ValueError(key + " is not on the menu")
    if type(says) is not dict or set(says) != set(SAYS):
        raise ValueError("says has exactly " + ", ".join(SAYS))
    for line in says.values():
        if (
            type(line) is not str
            or not 1 <= len(line) <= MAX_LINE
            or not _SPEECH.fullmatch(line)
            or _FORBIDDEN.search(line)
            or _OUT_OF_PLAY.search(line)
        ):
            raise ValueError("a line the Understudy may not say")
    return script


def parse(raw):
    """A model's answer as canonical bytes. Fails closed on anything extra."""
    if len(raw.encode("utf-8")) > MAX_RESPONSE:
        raise ValueError("response byte cap exceeded")
    try:
        script = json.loads(
            raw,
            object_pairs_hook=curio._unique_object,
            parse_constant=curio._reject_constant,
        )
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("a script is one JSON object") from exc
    return lane.encode(check(script))


def engine_file(act, script):
    """understudy-N.txt: the grammar src/chaos_script.c reads."""
    check(script)
    head = "act %d cue %d manner %d\n" % (
        act,
        COMES.index(script["comes"]),
        MANNERS.index(script["manner"]),
    )
    return (head + "".join(script["says"][k] + "\n" for k in SAYS)).encode("ascii")


def pack():
    scripts = json.loads(PACK.read_text(encoding="utf-8"))
    return {act: [check(s) for s in scripts[str(act)]] for act in ACTS}


def build_backend(config, *, ledger, run_id, client_factory=None):
    """The ledgered model for this surface, or None when none is configured."""
    if config is None or config.provider not in PROVIDERS:
        return None
    from . import xai

    return xai.build(
        config,
        ledger,
        run_id=run_id,
        surface=SURFACE,
        timeout=DEADLINE_S,
        client_factory=client_factory,
    )


class Story:
    """What the Understudy has done so far, from the engine's own events."""

    def __init__(self):
        self.act = 1
        self.tallies = {}
        self.learned = []
        self.told = 0  # predictions settled
        self.turn = 0
        self.rows = []
        self.open = False  # the engine is at rest, so the act can be written

    def note(self, event):
        kind, detail = event.get("event"), event.get("detail", "")
        self.turn = event.get("turn", self.turn)
        if kind == "habits":
            counts = dict(re.findall(r"(\w+)=(\d+)", detail))
            known = int(counts.pop("known", 0))
            self.tallies = {k: int(v) for k, v in counts.items()}
            self.learned = [h for i, h in enumerate(HABITS) if known & (1 << i)]
            self.open = True
        elif kind == "expectation":
            habit, what = detail.split(":")[:2]
            if what in ("right", "wrong"):
                self.told += 1
            if what != "expects":
                self.rows.append(dict(act=self.act, habit=habit, was=what))
        elif kind == "understudy":
            what = detail.split(":")[0]
            if what in ("beaten", "escaped"):
                self.rows.append(dict(act=self.act, it=what))
            if what in ("beaten", "unmasked"):
                self.act += 1

    def ripe(self):
        """Enough has happened for this act to be about this player."""
        return self.open and self.act in ACTS and (self.told or self.turn >= 100)


def compose(events_dir, story, written, *, game_seed):
    state, proof = snapshot_history(events_dir)
    history = public_context(state)
    layer = curio.seeded_layer(game_seed)
    instructions = "\n".join(
        (_PROMPTS / name).read_text(encoding="utf-8")
        for name in ("understudy.txt", "curio/" + curio._LITERARY_FILES[layer])
    )
    prompt = json.dumps(
        dict(
            act=story.act,
            public_history=curio._history(history),
            tallies=story.tallies,
            learned=story.learned,
            so_far=story.rows[-40:],
            earlier_acts=[written[a] for a in sorted(written)],
        ),
        sort_keys=True,
        separators=(",", ":"),
    )
    if len((instructions + prompt).encode()) > curio.MAX_PROMPT_BYTES:
        raise ValueError("combined prompt byte cap exceeded")
    return lane.prompt_record(
        history, game_seed, proof["event"], layer, instructions, prompt
    )


class ActLane(lane.AuthoringLane):
    """One background request for one act. A refused answer is not retried:
    three acts use the whole per-game allowance."""

    LABEL = SURFACE
    STEPS = ("idle", "requested", "ready", "failed", "published", "no_model")
    REGENERATE = ()

    def __init__(self, directory, act, backend, *, writer, deadline_s, clock):
        self.act = act
        self.LANE = f"understudy-{act}-lane.json"
        self.EVIDENCE = (f"understudy-{act}-evidence",)
        self.writer = writer
        super().__init__(
            directory, backend, validator=check, deadline_s=deadline_s, clock=clock
        )

    def _read_evidence(self, evidence_dir):
        return lane.read_evidence(evidence_dir, SURFACE, parse)

    def _author_once(self, evidence_dir, remaining):
        started = lane.start_request(remaining, time.monotonic)
        config = self.backend.config
        return lane.author(
            self.backend,
            evidence_dir,
            self.prepared,
            started=started,
            deadline_s=remaining,
            clock=time.monotonic,
            gate=self._gate,
            identity=dict(
                surface=SURFACE,
                provider=config.provider,
                model=config.model,
                game_seed=self.game_seed,
                act=self.act,
            ),
            parse_source=parse,
            validate=lambda source: dict(admitted=bool(check(json.loads(source)))),
        )

    def ask(self, safe):
        # Composed here, on the director's thread, from one checked snapshot.
        self.prepared = self.writer.compose(self.game_seed)
        self._start(safe)

    def answer(self):
        evidence = self.directory / self.record["evidence"]
        self._read_evidence(evidence)
        return json.loads(lane.read_path(evidence / "source.lua"))


def new_lanes(directory, *, game=None):
    """Fresh game with a model: one durable record per act, before any send."""
    for act in ACTS:
        lane.new_record(directory, f"understudy-{act}-lane.json", game=game)


class Writer:
    """Publishes one script per act and tells the director what it seeks."""

    def __init__(
        self,
        directory,
        director,
        backend=None,
        *,
        deadline_s=DEADLINE_S,
        clock=time.monotonic,
        choose=None,
    ):
        self.directory = Path(directory)
        self.director = director
        self.story = Story()
        events = self.directory / "events.jsonl"
        if events.exists():  # a restored game: hear what it already told
            for line in events.read_bytes().splitlines(keepends=True):
                if line.endswith(b"\n"):
                    self.story.note(json.loads(line))
        self.choose = choose or random.SystemRandom().choice
        self.lanes = {
            act: ActLane(
                directory,
                act,
                backend,
                writer=self,
                deadline_s=deadline_s,
                clock=clock,
            )
            for act in ACTS
        }
        self.written = {}
        for act in ACTS:
            name = f"understudy-{act}.json"
            with store._directory(self.directory) as d:
                if not store._exists(d, name):
                    continue
            script = check(json.loads(lane.read_path(self.directory / name)))
            self._publish(act, script)

    def compose(self, game_seed):
        return compose(self.directory, self.story, self.written, game_seed=game_seed)

    def note(self, event):
        self.story.note(event)

    @property
    def active(self):
        return any(each.state in ("requested", "ready") for each in self.lanes.values())

    def poll(self, *, safe=None):
        """Called from the director's loop. Never blocks on a model."""
        act = self.story.act
        for each in self.lanes.values():
            if each.state == "requested":
                each._advance(safe)
            if each.state == "ready":
                self._publish(each.act, each.answer())
                each._write("published", safe, "ready", each.record["evidence"])
        if act in self.written or not self.story.ripe():
            return
        mine = self.lanes[act]
        if mine.state == "idle":
            try:
                mine.ask(safe)
            except (OSError, ValueError):
                mine._write("failed", safe, "compose_failed")
        if mine.state != "requested":
            self._publish(act, self.offline(act))

    def offline(self, act):
        """A hand-written act that goes after something this hero does."""
        used = [s["says"]["call"] for s in self.written.values()]
        scripts = [s for s in pack()[act] if s["says"]["call"] not in used]
        fits = [
            s
            for s in scripts
            if self.story.tallies.get(s["seek"][0])
            and s["seek"][0] not in self.story.learned
        ]
        return self.choose(fits or scripts)

    def _publish(self, act, script):
        """Whole for the director first: a crash between the two leaves an act
        the next start publishes again, never one the director cannot read."""
        lane.publish_source(
            self.directory, lane.encode(script), name=f"understudy-{act}.json"
        )
        lane.publish_source(
            self.directory, engine_file(act, script), name=f"understudy-{act}.txt"
        )
        self.written[act] = script
        self.director.scripts[act] = script["seek"]
