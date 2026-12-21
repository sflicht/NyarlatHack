"""Public event histories for the ordinary offline director. No engine build."""

import json
from pathlib import Path
import tempfile
import unittest

from chaos import director, launcher
from chaos.episodes import parse_episode_event
from chaos.protocol import REGISTRY, encode_request
from test_director import append, current_event
from test_ordinary_m1 import dl1_opening


class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        self.state = director.State()
        self.backend = director.AdaptiveBackend()
        self.rows = []
        self.snapshot = dict(
            turn=1,
            safe=0,
            budget=3,
            last_id=0,
            spent=0,
            vitals=dict(hp=12, hp_max=12, power=6, power_max=6),
        )
        self.emit(
            "observation",
            v=4,
            observation=dict(
                operation="none", stage="enabled", fact="none", root_seq=0
            ),
        )
        for row in dl1_opening():
            self.ingest(dict(row, seq=row["seq"] + 1))
        self.snapshot.update(
            turn=40, safe=1, last_id=1, cosmetic=dict(seen=1, last_turn=1)
        )

    def ingest(self, row):
        self.rows.append(row)
        director.ingest_live(
            self.state, self.backend, parse_episode_event(json.dumps(row))
        )

    def emit(self, event, detail="", phase="result", **extra):
        row = current_event(len(self.rows) + 1, **self.snapshot)
        self.ingest(dict(row, event=event, phase=phase, detail=detail, **extra))

    def safe(self, reason="level_enter", turns=0):
        self.snapshot["turn"] += turns
        self.snapshot["safe"] += 1
        self.emit("safe_point", reason)

    def action(self, op, fact=None, complete=True):
        root = len(self.rows) + 1
        stages = ["started"]
        if fact:
            stages.append("notice")
        if complete:
            stages.append("completed")
        for stage in stages:
            start = stage == "started"
            self.emit(
                "observation",
                phase="attempt" if start else "result",
                v=4,
                observation=dict(
                    operation=op,
                    stage=stage,
                    root_seq=0 if start else root,
                    fact=fact if stage == "notice" else "none",
                ),
            )

    def choice(self):
        r, _ = director.choose_live(self.state, self.backend, None)
        if r:
            encode_request(r)
        return r

    def admit(self, request, result=None):
        self.safe("sleep")
        cost = REGISTRY[request["mutation"]][0]
        self.snapshot["last_id"] = request["id"]
        self.emit("telegraph", request["mutation"])
        self.snapshot["spent"] += cost
        self.emit(
            "ack",
            "ok",
            status="accepted",
            cost=cost,
            cosmetic_cost=0,
            expires=(
                self.snapshot["turn"] + request["duration"]
                if request["duration"]
                else 0
            ),
            **{k: v for k, v in request.items() if k != "v"},
        )
        if result:
            self.emit("apply", "market:" + result)

    def test_opening_and_quiet_slot_can_later_qualify(self):
        self.assertEqual(self.backend.next(director.State()), director.OMEN)
        self.emit("pray", "cancelled")
        self.emit("kill", phase="attempt")
        self.emit("kill", phase="attempt")
        self.assertIsNone(self.choice())
        self.safe()
        self.assertEqual(
            director.choose_live(self.state, self.backend, None), (None, None)
        )
        self.emit("kill", phase="attempt")
        self.assertEqual(
            self.choice(),
            dict(
                v=1,
                id=2,
                at=3,
                mutation="night_market",
                value=5,
                duration=0,
                telegraph=12,
            ),
        )
        self.emit("backtrack")
        self.assertEqual(self.choice()["value"], 6)
        self.emit("pray", "confirmed", "attempt")
        self.assertEqual(self.choice()["value"], 3)
        self.assertNotIn("night_market", director.preferred_menu(self.state, True))
        self.assertEqual(
            director.OrdinaryBackend().choose(self.state, 2, 3)["mutation"],
            "door_reluctance",
        )

    def test_hunt_outcomes_and_vitals(self):
        self.emit("backtrack")
        self.assertIsNone(self.choice())
        self.safe()
        self.emit("haunting", "befriended")
        self.assertEqual(self.choice()["value"], 6)
        self.emit("haunting", "accepted")
        self.emit("haunting", "bound_trail")
        self.assertEqual(self.choice()["value"], 2)
        # Start another interval so only the expired hunt can supply a cue.
        self.admit(self.choice(), "declined")
        self.safe(turns=150)
        self.safe()
        self.assertIsNone(self.choice())
        self.emit("haunting", "accepted")
        self.emit("haunting", "expired")
        self.assertEqual(self.choice()["value"], 6)
        for hp, power, sanity, expected in [
            (6, 2, 54, 3),
            (7, 2, 54, 4),
            (7, 3, 54, 6),
            (6, 2, 53, None),
        ]:
            with self.subTest(hp=hp, power=power, sanity=sanity):
                self.emit(
                    "sanity",
                    sanity=sanity,
                    vitals=dict(hp=hp, hp_max=12, power=power, power_max=6),
                )
                self.assertEqual((self.choice() or {}).get("value"), expected)

    def test_notices_need_completion_and_distinct_door_turns(self):
        self.safe()
        self.action("door_open", "opened")
        self.action("door_open", "resisted")
        self.snapshot["turn"] += 1
        self.action("door_open")
        self.action("door_open", "opened", complete=False)
        self.action("whistling", "sound_high", complete=False)
        self.assertIsNone(self.choice())
        self.action("door_open", "resisted")
        self.assertEqual(self.choice()["value"], 1)
        self.action("whistling", "sound_normal")
        self.assertEqual(self.choice()["value"], 2)
        self.emit("sanity", budget=1)
        self.assertEqual(
            self.choice(),
            dict(
                v=1,
                id=2,
                at=3,
                mutation="door_reluctance",
                value=50,
                duration=150,
                telegraph=4,
            ),
        )
        self.emit("sanity", budget=0)
        self.assertIsNone(self.choice())

    def test_timed_effects_need_recent_matching_actions(self):
        self.safe()
        self.emit("eat", phase="attempt", sanity=91)
        self.assertIsNone(self.choice())
        self.emit("sanity", sanity=90, turn=190)
        self.assertEqual(self.choice()["duration"], 35)
        self.emit("sanity", sanity=90, turn=191)
        self.assertIsNone(self.choice())
        self.snapshot.update(turn=191, sanity=53)
        self.emit("pray", "confirmed", "attempt")
        self.assertIsNone(self.choice())
        self.emit("pray", "confirmed", "attempt")
        self.assertEqual(self.choice()["duration"], 45)
        self.admit(self.choice())
        self.snapshot.update(sanity=90)
        self.emit("backtrack")
        self.safe(turns=150)
        self.assertIsNone(self.choice())
        self.safe()
        self.assertEqual(self.choice()["value"], 6)

    def test_distinct_actions_survive_more_steps_and_fights(self):
        self.safe()
        self.action("door_open", "opened")
        self.snapshot["turn"] += 1
        self.action("door_open", "opened")
        self.emit("backtrack")
        for _ in range(3):
            self.emit("kill", phase="attempt")
        self.emit("read", phase="attempt")
        self.emit("backtrack")
        self.emit("kill", phase="attempt")
        self.assertEqual(self.choice()["value"], 4)
        self.emit("pray", "confirmed", "attempt")
        self.emit("backtrack")
        self.assertEqual(self.choice()["value"], 3)
        self.action("whistling", "sound_normal")
        self.emit("backtrack")
        self.assertEqual(self.choice()["value"], 2)
        self.emit("sanity", vitals=dict(hp=3, hp_max=12, power=6, power_max=6))
        self.assertEqual(self.choice()["value"], 3)

    def test_cooldown_and_sales_survive_restore_and_replay(self):
        self.safe()
        self.emit("apply", "market:accepted")  # orphan
        self.emit("backtrack")
        self.admit(self.choice(), "accepted")
        self.emit("apply", "market:accepted")  # duplicate
        self.emit("backtrack")
        self.safe(turns=149)
        self.safe()
        self.assertIsNone(self.choice())
        self.snapshot.update(sanity=92)
        self.safe(turns=1)
        self.assertIsNone(self.choice())  # no consecutive repeats
        self.action("whistling", "sound_normal")
        self.admit(self.choice(), "declined")
        self.safe(turns=150)
        self.safe()
        self.assertIsNone(self.choice())
        self.emit("pray", "confirmed", "attempt")
        self.admit(self.choice(), "accepted")
        self.safe(turns=150)
        self.safe()
        self.emit("sanity", sanity=97)
        self.assertIsNone(self.choice())
        self.emit("session", "restore")
        self.assertEqual(self.choice()["value"], 7)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            events, journal = path / "events.jsonl", path / "whispers.jsonl"
            append(events, *self.rows)
            for r in self.state.accepted.values():
                ack = self.state.accepted_receipts[r["id"]]
                append(
                    journal,
                    dict(
                        r,
                        status="admitted",
                        policy=2,
                        **{
                            k: ack[k]
                            for k in (
                                "turn",
                                "safe",
                                "cost",
                                "cosmetic_cost",
                                "expires",
                            )
                        },
                    ),
                )
            self.assertEqual(
                director.load_replay(journal, events),
                list(self.state.accepted.values()),
            )
            restored = director.AdaptiveBackend()
            state = director.State()
            with director.Mailbox(path) as box:
                launcher._observe(
                    director.EventReader(events), state, box, restored, next_use=True
                )
            self.assertEqual(
                director.choose_live(state, restored, None)[0], self.choice()
            )
        self.admit(self.choice(), "collected")
        self.safe(turns=150)
        self.safe()
        self.assertIsNone(self.choice())
        self.assertEqual(self.backend.trades, 0)
