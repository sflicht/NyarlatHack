"""Bounded observer, private mailbox and offline directors (NGPL)."""

from collections import Counter, deque
import fcntl
import hashlib
import json
import os
from pathlib import Path
import random
import re
import stat
import tempfile
import time

from .protocol import (
    FIELDS,
    REGISTRY,
    VITALS,
    encode_request,
    parse_event,
    parse_request,
    strict_json,
    LEGACY_REGISTRY,
    event_request,
    validate_transition,
)

from ._protocol_contract import (
    MUTATIONS,
    EVENT_CAP,
    REQUEST_CAP,
    REQUEST_VERSION,
    COSMETIC,
)

DEFAULT_BYTES = 16 * 1024 * 1024
# The arrival omen, byte-for-byte the ambient pack's request (chaos/packs).
OMEN = dict(v=1, id=1, mutation="ambient", value=1, duration=0, telegraph=1, at=1)
DEFAULT_EVENTS = 50000


def secure_open(path, flags=os.O_RDONLY, mode=0o600, *, dir_fd=None):
    fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, mode, dir_fd=dir_fd)
    s = os.fstat(fd)
    if (
        not stat.S_ISREG(s.st_mode)
        or s.st_uid != os.getuid()
        or s.st_mode & 0o077
        or s.st_nlink != 1
    ):
        os.close(fd)
        raise ValueError("file must be private, owned, regular and singly linked")
    return fd


class EventReader:
    """Keep partial bytes; verify consumed prefix to detect rewrite/rollback.

    Total read/hash work is bounded by max_bytes per poll. No silent dedup.
    """

    def __init__(
        self,
        path,
        max_bytes=DEFAULT_BYTES,
        max_events=DEFAULT_EVENTS,
        *,
        parser=None,
        max_line=EVENT_CAP,
    ):
        self.path = Path(path)
        self.max_bytes, self.max_events = max_bytes, max_events
        self.parser, self.max_line = parser, max_line
        self.offset = self.count = 0
        self.tail = b""
        self.identity = None
        self.digest = hashlib.sha256(b"").digest()

    def read(self, allow_observations=False, *, dir_fd=None):
        from .episodes import parse_episode_event

        try:
            fd = secure_open(self.path, dir_fd=dir_fd)
        except FileNotFoundError:
            if self.identity is not None:
                raise ValueError("event log disappeared")
            return []
        with os.fdopen(fd, "rb") as f:
            s = os.fstat(f.fileno())
            identity = (s.st_dev, s.st_ino)
            if self.identity is not None and self.identity != identity:
                raise ValueError("event log replaced")
            if s.st_size < self.offset or s.st_size > self.max_bytes:
                raise ValueError("event log truncated or byte cap exceeded")
            h = hashlib.sha256()
            remaining = self.offset
            while remaining:
                chunk = f.read(min(65536, remaining))
                if not chunk:
                    raise ValueError("event log changed while reading")
                remaining -= len(chunk)
                h.update(chunk)
            if h.digest() != self.digest:
                raise ValueError("event log prefix rewritten")
            # Only snapshot bytes; growth is read at the next poll.
            records = []
            remaining = s.st_size - self.offset
            tail = self.tail
            while remaining:
                chunk = f.read(min(65536, remaining))
                if not chunk:
                    raise ValueError("event log changed while reading")
                remaining -= len(chunk)
                h.update(chunk)
                parts = (tail + chunk).split(b"\n")
                tail = parts.pop()
                if len(tail) > self.max_line:
                    raise ValueError("event line exceeds byte cap")
                for line in parts:
                    if len(line) > self.max_line:
                        raise ValueError("event line exceeds byte cap")
                    if self.count + len(records) >= self.max_events:
                        raise ValueError("event count cap exceeded")
                    if self.parser is not None:
                        records.append(self.parser(line))
                    elif allow_observations:
                        records.append(parse_episode_event(line))
                    else:
                        records.append(parse_event(line))
            current = os.stat(self.path, dir_fd=dir_fd, follow_symlinks=False)
            if (current.st_dev, current.st_ino) != identity:
                raise ValueError("event log replaced while reading")
            if os.fstat(f.fileno()).st_size < s.st_size:
                raise ValueError("event log truncated while reading")
            self.tail, self.offset, self.digest, self.identity = (
                tail,
                s.st_size,
                h.digest(),
                identity,
            )
            self.count += len(records)
            return records


class State:
    def __init__(self):
        self.latest = None
        self.recent = deque(maxlen=12)
        self.acks = {}  # bounded by reader's event cap
        self.accepted = {}
        self.accepted_receipts = {}
        self.active = {}
        self.ended = False
        # #1 M1: level-entry safe points seen; the first is the DL1 arrival.
        self.level_entries = 0

    def ingest(self, event):
        e = parse_event(json.dumps(event).encode())
        p = self.latest
        if p and (
            e["seq"] <= p["seq"]
            or any(e[k] < p[k] for k in ("safe", "turn", "spent", "last_id"))
        ):
            raise ValueError(
                "sequence rollback/reset: use a separate reconciled run directory"
            )
        if self.ended:
            raise ValueError("events after final death")
        if (
            p
            and e["v"] == 3
            and e["event"] == "session"
            and (e["phase"] != "result" or e["detail"] != "restore")
        ):
            raise ValueError("new session/reset within existing run")
        validate_transition(
            p,
            e,
            restore=(
                e["event"] == "session"
                and e["phase"] == "result"
                and e["detail"] == "restore"
            ),
        )
        if e["event"] == "ack" and e["id"]:
            previous = self.acks.get(e["id"])
            if previous and previous["request"] != event_request(e):
                raise ValueError("conflicting acknowledgement ID")
            if e["v"] == 3 and e["status"] == "accepted" and e["id"] in self.accepted:
                raise ValueError("repeated accepted acknowledgement")
        self.latest = e
        recent = {k: e[k] for k in ("event", "phase", "turn", "safe")}
        if "vitals" in e:
            recent["vitals"] = {k: e["vitals"][k] for k in VITALS}
        if e["event"] == "pray" and (e["phase"], e["detail"]) in (
            ("attempt", "confirmed"),
            ("result", "cancelled"),
        ):
            recent["prayer"] = e["detail"]
        self.recent.append(recent)
        self.active = {k: v for k, v in self.active.items() if v > e["turn"]}
        if e["event"] == "ack" and e["id"]:
            # Repeated duplicate ACKs must not erase accepted evidence.
            r = event_request(e)
            previous = self.acks.get(e["id"])
            if previous and previous["request"] != r:
                raise ValueError("conflicting acknowledgement ID")
            if previous is None or e["detail"] != "duplicate":
                self.acks[e["id"]] = {
                    "request": r,
                    "status": e["status"],
                    "detail": e["detail"],
                }
            if e["status"] == "accepted":
                self.accepted[e["id"]] = r
                self.accepted_receipts[e["id"]] = e
                if MUTATIONS[r["mutation"]]["persistent"]:
                    self.active[r["mutation"]] = e["expires"]
        if e["event"] == "death" and e["phase"] == "result":
            self.ended = True
        if (e["event"], e["phase"], e["detail"]) == (
            "safe_point",
            "result",
            "level_enter",
        ):
            self.level_entries += 1

    @property
    def last_id(self):
        return self.latest["last_id"] if self.latest else 0

    @property
    def safe(self):
        return self.latest["safe"] if self.latest else 0

    def summary(self):
        # No arbitrary detail, ACK extras, journal, or source keys reach a model.
        # Only exact prayer disclosure enums and validated status vitals are added.
        observed = (
            {
                k: self.latest[k]
                for k in (
                    "turn",
                    "safe",
                    "sanity",
                    "insight",
                    "budget",
                    "spent",
                    "reserved",
                )
            }
            if self.latest
            else {}
        )
        if self.latest and "vitals" in self.latest:
            observed["vitals"] = {k: self.latest["vitals"][k] for k in VITALS}
        return json.dumps(
            {"observed": observed, "recent": list(self.recent)},
            separators=(",", ":"),
            ensure_ascii=True,
        )


class Mailbox:
    """Single cooperating writer, held for the whole director lifetime."""

    def __init__(self, directory):
        self.path = Path(directory).absolute()
        s = self.path.lstat()
        if not stat.S_ISDIR(s.st_mode) or s.st_uid != os.getuid() or s.st_mode & 0o077:
            raise ValueError("run directory must be owned, non-symlink and mode 0700")
        self.lock = secure_open(self.path / ".director.lock", os.O_RDWR | os.O_CREAT)
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.close()
            raise ValueError("another director holds the run directory") from None

    def close(self):
        if self.lock is not None:
            os.close(self.lock)
            self.lock = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def existing(self):
        try:
            fd = secure_open(self.path / "whisper.json")
        except FileNotFoundError:
            return None
        with os.fdopen(fd, "rb") as f:
            return parse_request(f.read(REQUEST_CAP + 1))

    def pending(self, state, *, known=None):
        """Resolve ACK evidence, with a narrow live-only pre-ACK wait.

        ``known`` is a copy of the exact request previously observed as future
        or published by this loop, never reconstructed from a consumed mailbox.
        The engine emits its telegraph after consuming last_id but before the
        warning UI returns and writes the ACK. That window is pending, NOT
        acceptance, and is bounded by the caller's existing runtime deadline.
        Startup callers omit ``known`` and retain strict reconciliation.
        """
        r = self.existing()
        if known is not None and r != known:
            raise ValueError("mailbox changed while awaiting exact ACK evidence")
        if r is None:
            return None
        a = state.acks.get(r["id"])
        if a and a["request"] == r:
            return None
        if r["id"] <= state.last_id:
            e = state.latest
            if (
                known is not None
                and a is None
                and state.last_id == r["id"]
                and state.safe == r["at"]
                and e["event"] == "telegraph"
                and e["phase"] == "result"
                and e["detail"] == r["mutation"]
            ):
                return r
            raise ValueError(
                "consumed mailbox lacks exact ACK evidence; manual reconciliation required"
            )
        if a:
            raise ValueError("mailbox lacks exact ACK evidence")
        if r["at"] < state.safe or (known is None and r["at"] == state.safe):
            raise ValueError("pending request has missed its safe index")
        return r

    def submit(self, request, state):
        raw = encode_request(request)
        if state.latest and state.latest["v"] not in (3, 4):
            raise ValueError(
                "historical evidence requires its matching old build; cannot publish"
            )
        if state.ended:
            raise ValueError("game has ended")
        if self.pending(state):
            raise ValueError("unacknowledged mailbox must not be overwritten")
        if request["id"] <= state.last_id or request["at"] <= state.safe:
            raise ValueError("request ID or safe index already consumed")
        fd, name = tempfile.mkstemp(prefix=".whisper-", dir=self.path)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            # Validate target again: never replace a symlink/device even if raced.
            self.existing()
            os.replace(name, self.path / "whisper.json")
            dfd = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
            if self.existing() != request:
                raise ValueError("mailbox verification failed")
        finally:
            if os.path.exists(name):
                os.unlink(name)


def eligible(state, ordinary_food=False, *, market=False):
    if state.ended or state.latest is None:
        return []
    e = state.latest
    registry = REGISTRY if e["v"] in (3, 4) else LEGACY_REGISTRY
    return [
        name
        for name, (cost, sanity, _) in registry.items()
        if cost <= e["budget"]
        and e["sanity"] <= sanity
        and name not in state.active
        and (name != "night_market" or market)
        and name not in ("expectation", "script")  # the adaptive director's own
        and (not MUTATIONS[name]["ordinary_food"] or ordinary_food)
        and (
            name != "ambient"
            or e["v"] not in (3, 4)
            or (
                e["cosmetic"]["seen"] != COSMETIC["mask"]
                and (
                    not e["cosmetic"]["seen"]
                    or e["turn"] - e["cosmetic"]["last_turn"] >= COSMETIC["spacing"]
                )
            )
        )
    ]


def preferred_menu(state, ordinary_food=False):
    """Backend preference, distinct from native/hand-pack eligibility."""
    options = eligible(state, ordinary_food)
    mechanics = [name for name in options if name != "ambient"]
    names = mechanics or options
    return {
        name: [
            value
            for value in range(
                MUTATIONS[name]["value"][0], MUTATIONS[name]["value"][1] + 1
            )
            if name != "ambient"
            or state.latest["v"] not in (3, 4)
            or not state.latest["cosmetic"]["seen"] & (1 << (value - 1))
        ]
        for name in names
    }


class RandomBackend:
    def __init__(self, seed=0, ordinary_food=False):
        self.rng = random.Random(seed)
        self.ordinary_food = ordinary_food

    def choose(self, state, ident, at):
        options = preferred_menu(state, self.ordinary_food)
        if not options:
            return None
        return self.pick(options, ident, at)

    def pick(self, options, ident, at):
        name = self.rng.choice(list(options))
        row = MUTATIONS[name]
        return dict(
            v=REQUEST_VERSION,
            id=ident,
            at=at,
            mutation=name,
            value=self.rng.choice(options[name])
            if len(options[name]) > 1
            else options[name][0],
            duration=self.rng.randint(*row["duration"])
            if row["duration"][0] != row["duration"][1]
            else row["duration"][0],
            telegraph=REGISTRY[name][2],
        )


class OrdinaryBackend:
    """#1 M1, retained for games that recorded this seeded menu.

    Sam 2026-09-30: the DL1 arrival safe point gets the arrival omen exactly as
    the ambient pack sends it (id 1, safe 1, cost 0) and nothing mechanical,
    so the hound keeps first claim on the opening budget. After the player
    first leaves DL1 (a second level-entry safe point), a seeded RandomBackend
    picks from the mechanical kinds only; each keeps its own eligibility,
    cost and bounds, and the omen is not on that menu. No model call.
    """

    MENU = ("ward_efficacy", "hunger_rate", "door_reluctance")

    def __init__(self, seed=0, ordinary_food=True):
        self.seed = seed
        # hunger_rate's metabolism gate stays engine-owned: admission refuses
        # it (ineligible) for any form without ordinary food metabolism.
        self.ordinary_food = ordinary_food
        self.omen = ScheduleBackend([OMEN])

    def next(self, state):
        """The pre-game omen publication, like the ambient pack's."""
        # Published once, before the game reaches safe 1; never retimed.
        if state.last_id >= OMEN["id"] or state.safe >= OMEN["at"]:
            return None
        return self.omen.next(state)

    def menu(self, state):
        # Requests are published ahead for the NEXT safe point, whose level the
        # director cannot know. Choosing only once a later level-entry safe
        # point has been seen keeps every mechanical whisper off DL1's opening.
        if state.level_entries < 2:
            return {}
        options = preferred_menu(state, self.ordinary_food)
        return {k: v for k, v in options.items() if k in self.MENU}

    def choose(self, state, ident, at):
        options = self.menu(state)
        if not options:
            return None
        # Stateless per slot: a restored run makes the same pick for the same
        # (seed, id, safe index) without saving any RNG state.
        rng = RandomBackend(0, self.ordinary_food)
        rng.rng = random.Random("m1:%d:%d:%d" % (self.seed, ident, at))
        return rng.pick(options, ident, at)


class AdaptiveBackend(OrdinaryBackend):
    """An offline offer from public actions since the last mechanical ACK.

    The director rebuilds all its evidence from the event log on restore.
    Neither the model summary nor the next-use episode projection changes.

    Between offers it says what it expects next. The engine counts the hero's
    habits, sets the number, judges the outcome and refuses a habit that is
    not ready. This only picks which habit to name: first those the act's
    script seeks (chaos/understudy.py), in its order, then the strongest left.
    """

    # Habit names in protocol order, and how often each is unremarkable.
    HABITS = ("hand", "stride", "blow", "breath", "voice", "retreat")
    ORDINARY = (1, 3, 2, 8, 1, 1)

    DURATIONS = {
        "night_market": 0,
        "ward_efficacy": 45,
        "hunger_rate": 35,
        "door_reluctance": 150,
    }

    def __init__(self, seed=0, ordinary_food=True):
        super().__init__(seed, ordinary_food)
        self.ready_entry = 2
        self.ready_turn = 0
        self.last_offer = self.trades = 0
        self.awaiting_trade = None
        self.hunting = False
        self.habits = {}
        self.named = Counter()  # how often each habit was already expected
        self.expected = None
        self.rested = False  # the engine is open to a new expectation
        self.act, self.played = 1, 0  # the act to come, the last script taken up
        self.listening = False  # the engine would take up a script now
        self.scripts = {}  # act: the habits its published script seeks
        self._clear_actions()

    def _clear_actions(self):
        self.cues = {}  # stalls in the order they first qualified this interval
        self.attacks = self.prayers = 0
        self.food_turn = self.door_turn = None
        self.root = None

    def _observe_action(self, e):
        # The episode parser has already checked each row's enums. Only link
        # a heard whistle or noticed door to its own completed action.
        o = e["observation"]
        op, stage = o["operation"], o["stage"]
        key = (op, e["turn"], e["safe"])
        if stage == "started":
            self.root = (key, e["seq"])
            self.noticed = False
            return
        if self.root != (key, o["root_seq"]):
            self.root = None
            return
        if stage == "notice" and not self.noticed:
            self.noticed = True
            return
        self.root = None
        if stage != "completed" or not self.noticed:
            return
        if op == "whistling":
            self.cues[2] = e["seq"]
        elif op == "door_open" and self.door_turn != e["turn"]:
            if self.door_turn is not None:
                self.cues[1] = e["seq"]
            self.door_turn = e["turn"]

    def observe(self, e, entries):
        if e["v"] == 4:
            self._observe_action(e)
            return
        if e["v"] != 3:
            return
        event, phase, detail = e["event"], e["phase"], e["detail"]
        if event in ("habits", "expectation", "understudy"):
            self._observe_habits(event, detail)
            return
        if event == "ack" and e["mutation"] == "expectation":
            if e["status"] != "accepted" and e["detail"] != "duplicate":
                # Not here, not now: a floor without doors, or none to climb.
                self.named[self.HABITS[e["value"] - 1]] += 1
            return
        if event == "ack" and e["mutation"] == "script":
            if e["detail"] != "duplicate":  # an old request, read once more
                self.listening = False  # until it has something new to say
            return
        if event in ("level_leave", "level_enter", "session", "death"):
            self.root = None
        if event == "ack" and e["status"] == "accepted" and e["mutation"] != "ambient":
            self._clear_actions()
            # With the Understudy a market is a bargain, not a visitor.
            self.ready_entry = entries + (1 if self.habits else 2)
            self.ready_turn = e["turn"] + 150
            self.awaiting_trade = None
            if e["mutation"] == "night_market":
                self.last_offer = e["value"]
                self.awaiting_trade = e["id"]
        elif (
            event == "apply"
            and phase == "result"
            and e["last_id"] == self.awaiting_trade
        ):
            # Admission spends cruelty even if the player later declines.
            # Only one actual trade per admitted offer earns a collection.
            if detail in ("market:accepted", "market:taught"):
                self.trades += 1
            elif detail in ("market:collected", "market:recalled"):
                self.trades = 0
            elif detail not in ("market:declined", "market:unavailable"):
                return
            self.awaiting_trade = None
        elif event == "pray" and phase == "attempt" and detail == "confirmed":
            self.prayers += 1
            self.cues[3] = e["seq"]
        elif event == "kill" and phase == "attempt":
            self.attacks += 1
            if self.attacks >= 3:
                self.cues[5] = e["seq"]
        elif event == "read" and phase == "attempt":
            self.cues[4] = e["seq"]
        elif event == "eat" and phase == "attempt":
            self.food_turn = e["turn"]
        elif event == "backtrack" and phase == "result":
            self.cues[6] = e["seq"]
        elif event == "haunting" and phase == "result":
            if detail == "accepted":
                self.hunting = True
                return
            if not self.hunting:
                return
            if detail == "expired":
                self.cues[6] = e["seq"]
            elif detail in ("bound_cost", "bound_ward", "bound_trail", "befriended"):
                self.cues[2] = e["seq"]
            elif detail != "killed":
                return
            self.hunting = False

    def _observe_habits(self, event, detail):
        if event == "habits":
            self.habits = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", detail)}
            self.rested = self.listening = True  # it reports them only when it is
        elif detail.startswith("script:"):  # an expectation may still be open
            self.played, self.listening = int(detail.split(":")[1]), False
        elif detail.split(":")[0] not in (
            "glimpsed",
            "heard",
            "unforeseen",
            "poaching",
            "poached",
        ):
            self.rested = False
            name, what = detail.split(":")[:2]
            self.listening = name not in ("called", "entered", "lost", "followed")
            if name in ("beaten", "unmasked"):
                self.act += 1
                self.named.clear()
            elif what == "expects":
                self.expected = name
                self.named[name] += 1

    def _expectation(self):
        """The habit it can be most sure of, that it has not worn out."""
        known = self.habits.get("known", 0)
        if not self.rested or known.bit_count() > self.act:
            return None  # with that many it is coming, and expects nothing new
        best = None
        seeks = self.scripts.get(self.act, [])
        for i, (name, usual) in enumerate(zip(self.HABITS, self.ORDINARY)):
            count = self.habits.get(name, 0)
            if not count or known & (1 << i):
                continue
            # A repeat of the last habit only when there is nothing else, and
            # one pass through what the script seeks before anything else.
            sought = name in seeks and not self.named[name]
            score = (
                name != self.expected,
                len(seeks) - seeks.index(name) if sought else 0,
                count / usual / (1 + self.named[name]),
            )
            if best is None or score > best[0]:
                best = score, i + 1
        return best and best[1]

    def _offers(self, sanity, vitals):
        # The child returns 4 Sanity (Sam, 2026-12-15), never above 100, or
        # the last habit the Understudy learned.
        if self.trades >= 2 and (sanity <= 96 or self.habits.get("known")):
            yield 7
        if sanity < 54 and not self.habits:
            return
        if vitals and 0 < 2 * vitals["hp"] <= vitals["hp_max"]:
            yield 3
        if (
            vitals
            and vitals["power_max"] >= 6
            and 3 * vitals["power"] <= vitals["power_max"]
        ):
            yield 4
        # Repeating a habit cannot bury something newly learned.
        yield from reversed(self.cues)

    def menu(self, state):
        offer = self._offer(state)
        if offer or state.ended or not state.latest or state.latest["v"] != 3:
            return offer
        if self.listening and self.act in self.scripts and self.played < self.act:
            return {"script": [self.act]}
        part = self._expectation()
        return {"expectation": [part]} if part else {}

    def _offer(self, state):
        e = state.latest
        if (
            not e
            or e["v"] != 3
            or state.ended
            or state.level_entries < self.ready_entry
            or e["turn"] < self.ready_turn
        ):
            return {}
        options = eligible(state, self.ordinary_food, market=True)
        vitals = e.get("vitals")
        if "night_market" in options:
            for offer in self._offers(e["sanity"], vitals):
                if offer != self.last_offer:
                    return {"night_market": [offer]}
        if self.habits and e["budget"] <= 2:
            return {}  # with the Understudy, keep enough for the next market
        if "ward_efficacy" in options and self.prayers >= 2:
            return {"ward_efficacy": [50]}
        if (
            "hunger_rate" in options
            and self.food_turn is not None
            and e["turn"] - self.food_turn <= 150
            and vitals
            and 2 * vitals["hp"] > vitals["hp_max"]
        ):
            return {"hunger_rate": [2]}
        if "door_reluctance" in options and 1 in self.cues:
            return {"door_reluctance": [50]}
        return {}

    def choose(self, state, ident, at):
        menu = self.menu(state)
        if not menu:
            return None
        name, values = next(iter(menu.items()))
        return dict(
            v=REQUEST_VERSION,
            id=ident,
            at=at,
            mutation=name,
            value=values[0],
            duration=self.DURATIONS.get(name, 0),
            telegraph=REGISTRY[name][2],
        )


def ingest_live(state, backend, event):
    """Consume an EventReader row. Observation rows never update ACK state."""
    observation = event["event"] == "observation"
    if not observation:
        state.ingest(event)
    if isinstance(backend, AdaptiveBackend):
        backend.observe(event, state.level_entries)
    return not observation


def choose_live(state, backend, last_choice):
    """One proposal per safe index. A quiet adaptive decision leaves it open."""
    if isinstance(backend, OrdinaryBackend):
        omen = backend.next(state)
        if omen:
            return omen, last_choice
    if not state.latest or last_choice == state.safe:
        return None, last_choice
    adaptive = isinstance(backend, AdaptiveBackend)
    if not adaptive and not eligible(state, getattr(backend, "ordinary_food", False)):
        return None, last_choice
    request = backend.choose(state, state.last_id + 1, state.safe + 1)
    return request, state.safe if request or not adaptive else last_choice


def default_submissions(backend):
    if isinstance(backend, ScheduleBackend):
        # A checked replay can contain more admissions than a live poller allows.
        return max(12, len(backend.requests))
    return 1024 if isinstance(backend, AdaptiveBackend) else 12


class ScheduleBackend:
    def __init__(self, requests):
        self.requests = requests
        previous = (0, 0)
        for r in requests:
            encode_request(r)
            if r["id"] <= previous[0] or r["at"] <= previous[1]:
                raise ValueError("schedule IDs and safe indices must strictly increase")
            previous = r["id"], r["at"]

    def next(self, state):
        for r in self.requests:
            if state.accepted.get(r["id"]) == r:
                continue
            if r["id"] <= state.last_id or r["at"] <= state.safe:
                raise ValueError(
                    "schedule missed or rejected; replay cannot be silently retimed"
                )
            return r
        return None


def require_current_replay(state):
    """A request v1 grammar is not accounting-policy evidence."""
    if not state.latest or state.latest["v"] not in (3, 4):
        raise ValueError(
            "current-policy evidence required; use the matching old build for historical playback"
        )


def replay_request(row, state):
    """Match the exact native journal roles to an actual final accepted ACK."""
    # CHAOS_JOURNAL_FORMAT prefix + CHAOS_ACK_FORMAT fields; no extras.
    keys = set(FIELDS) | {
        "policy",
        "turn",
        "safe",
        "status",
        "cost",
        "cosmetic_cost",
        "expires",
    }
    if set(row) != keys:
        raise ValueError("invalid admission record fields")
    from .protocol import integer

    for key in keys - {"mutation", "status"}:
        integer(row[key])
    if row["policy"] != COSMETIC["policy"] or row["status"] != "admitted":
        raise ValueError("current policy-2 admitted journal required")
    request = {k: row[k] for k in FIELDS}
    encode_request(request)
    tariff = MUTATIONS[request["mutation"]]
    expires = row["turn"] + request["duration"] if request["duration"] else 0
    if (
        row["safe"] != request["at"]
        or row["expires"] != expires
        or row["cost"] != tariff["cost"]
        or row["cosmetic_cost"] != tariff["cosmetic_cost"]
    ):
        raise ValueError("inconsistent admission accounting")
    receipt = state.accepted_receipts.get(request["id"])
    if (
        receipt is None
        or receipt["v"] != 3
        or receipt["event"] != "ack"
        or receipt["phase"] != "result"
        or receipt["status"] != "accepted"
        or receipt["detail"] != "ok"
        or event_request(receipt) != request
        or any(
            receipt[k] != row[k]
            for k in ("turn", "safe", "cost", "cosmetic_cost", "expires")
        )
    ):
        raise ValueError(
            "matching exact current accepted ACK required; journal is not proof of application"
        )
    return request


def load_replay(journal, evidence):
    from .history import HistoryState

    reader = EventReader(evidence)
    events = reader.read(allow_observations=True)
    if reader.tail:
        raise ValueError("incomplete ACK evidence")
    # Ordinary games mix observation and legacy ACK rows. Validate the whole
    # stream (including observation ordering), then use its checked ACK view.
    if any(e.get("v") in (2, 4) for e in events):
        state = HistoryState(b"".join(json.dumps(e).encode() + b"\n" for e in events))
    else:
        # Preserve legacy ACK-only evidence: it need not start a full session.
        state = State()
        for e in events:
            state.ingest(e)
    require_current_replay(state)
    requests = []
    fd = secure_open(journal)
    with os.fdopen(fd, "rb") as f:
        if os.fstat(f.fileno()).st_size > DEFAULT_BYTES:
            raise ValueError("journal byte cap exceeded")
        for line in f:
            if len(requests) >= DEFAULT_EVENTS:
                raise ValueError("journal count cap exceeded")
            if not line.endswith(b"\n"):
                raise ValueError("partial admission journal")
            row = strict_json(line, 4096)
            requests.append(replay_request(row, state))
    ScheduleBackend(requests)
    return requests


def run(
    directory,
    backend,
    max_runtime=300.0,
    poll=0.25,
    max_events=DEFAULT_EVENTS,
    max_bytes=DEFAULT_BYTES,
    max_submissions=None,
    install_only=False,
):
    if max_submissions is None:
        max_submissions = default_submissions(backend)
    if not 0 < max_runtime <= 86400 or not 0.01 <= poll <= 60 or max_submissions < 1:
        raise ValueError("invalid runtime, poll or submission cap")
    deadline = time.monotonic() + max_runtime
    if hasattr(backend, "deadline"):
        backend.deadline = deadline
    reader = EventReader(Path(directory) / "events.jsonl", max_bytes, max_events)
    state = State()
    submitted = 0
    last_choice = None
    known_pending = None
    reason = "runtime_cap"
    with Mailbox(directory) as box:
        while time.monotonic() < deadline:
            for e in reader.read(
                allow_observations=isinstance(
                    backend, (ScheduleBackend, AdaptiveBackend)
                )
            ):
                ingest_live(state, backend, e)
            if state.ended:
                reason = "death"
                break
            pending = box.pending(state, known=known_pending)
            known_pending = dict(pending) if pending is not None else None
            if not pending:
                if isinstance(backend, ScheduleBackend):
                    r = backend.next(state)
                    if r is None:
                        reason = "schedule_complete"
                        break
                else:
                    r, last_choice = choose_live(state, backend, last_choice)
                if r:
                    if submitted >= max_submissions:
                        reason = "submission_cap"
                        break
                    if time.monotonic() >= deadline:
                        break
                    box.submit(r, state)
                    known_pending = dict(r)
                    submitted += 1
                    if install_only:
                        reason = "installed_pending_ack"
                        break
            time.sleep(min(poll, max(0, deadline - time.monotonic())))
    return dict(
        reason=reason,
        submitted=submitted,
        events=reader.count,
        last_id=state.last_id,
        safe=state.safe,
    )
