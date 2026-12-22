"""Legacy readers see exactly what they saw before door_reluctance.

New mutations use additive contract sections (telegraph_extensions,
mutation_limits). The frozen v1 view and the frozen shared block must be
unchanged, and every committed historical log must still validate.
"""

import json
from pathlib import Path
import subprocess
import unittest

from chaos import protocol
from chaos._protocol_contract import (
    DURATION_CAP,
    LEGACY,
    NEXT_USE_PROGRAM_CAP,
    TELEGRAPHS,
)
from chaos.episodes import parse_episode_event
from test_director import ack, event

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = "c00029de0ef54bf89dc0d283b8e4f0fc365beb11:chaos/protocol_contract.json"
DOOR = dict(
    v=1,
    id=1,
    mutation="door_reluctance",
    value=50,
    duration=300,
    telegraph=4,
    at=1,
)
MARKET = dict(
    v=1, id=1, mutation="night_market", value=1, duration=0, telegraph=12, at=1
)


def baseline():
    return json.loads(subprocess.check_output(["git", "show", ORIGINAL], cwd=ROOT))


class LegacyView(unittest.TestCase):
    def test_frozen_v1_view_is_unchanged(self):
        base = baseline()
        data = json.loads((ROOT / "chaos/protocol_contract.json").read_text())
        # The generated legacy view equals the original contract's subtree.
        self.assertEqual(LEGACY, {k: base[k] for k in LEGACY})
        self.assertEqual(
            protocol.LEGACY_REGISTRY,
            {
                "ambient": (1, 100, 1),
                "ward_efficacy": (4, 80, 2),
                "hunger_rate": (3, 90, 3),
            },
        )
        self.assertNotIn("door_reluctance", protocol.LEGACY_REGISTRY)
        self.assertNotIn("night_market", protocol.LEGACY_REGISTRY)
        # Shared telegraphs and the 50-turn headroom are byte-identical.
        self.assertEqual(data["telegraphs"], base["telegraphs"])
        self.assertEqual(data["limits"], base["limits"])
        self.assertEqual(data["limits"]["admission_turn_headroom"], 50)
        # The additions are visible only through the new sections.
        self.assertEqual(
            data["telegraph_extensions"],
            [
                dict(id=4, text="The doors of this place seem to lean against you."),
                # Arc 1 recurrence lines (next-use W and F), additive only.
                dict(id=5, text="Again, the whistle carries farther than it should."),
                dict(id=6, text="Again, the fountain's water may not run true."),
                # C (broad next-use) program lines, additive only.
                dict(
                    id=7,
                    text="For a while, your whistles may carry farther than they should.",
                ),
                dict(
                    id=8, text="For a while, fountain water you drink may not run true."
                ),
                # Ring W effect lines, additive only.
                dict(id=9, text="The next whistle may ring on after you stop."),
                dict(id=10, text="Again, a whistle may ring on after you stop."),
                dict(
                    id=11,
                    text="For a while, your whistles may ring on after you stop.",
                ),
                dict(id=12, text="You dream of a market under a black sun."),
                # The Understudy, additive only.
                dict(id=13, text="A voice like yours reads the next line aloud."),
                dict(id=14, text="Somewhere close, a page turns."),
            ],
        )
        self.assertEqual(
            data["event_extensions"],
            ["habits", "expectation", "understudy", "witnessed"],
        )
        self.assertNotIn("event_extensions", base)
        self.assertEqual(data["mutation_limits"], dict(duration_cap=300))
        self.assertEqual(DURATION_CAP, 300)
        # M2's program cap is additive too; legacy readers never see it.
        self.assertEqual(data["next_use_programs"], dict(per_game_cap=3))
        self.assertEqual(NEXT_USE_PROGRAM_CAP, 3)
        self.assertNotIn("next_use_programs", base)
        self.assertEqual(sorted(TELEGRAPHS), list(range(1, 15)))
        for row in base["telegraphs"] + data["telegraph_extensions"]:
            self.assertEqual(TELEGRAPHS[row["id"]], row["text"])

    def test_committed_historical_logs_still_validate(self):
        paths = sorted((ROOT / "docs/evidence").rglob("events.jsonl"))
        self.assertGreaterEqual(len(paths), 10)
        rows = observations = 0
        for path in paths:
            for line in path.read_bytes().splitlines():
                with self.subTest(path=str(path.relative_to(ROOT))):
                    # Each row through the reader the director uses for it:
                    # v1/v3 rows through the legacy event parser, observation
                    # rows (v2/v4) through the strict observation parser.
                    if json.loads(line)["v"] in (2, 4):
                        parse_episode_event(line)
                        observations += 1
                    else:
                        protocol.parse_event(line)
                rows += 1
        self.assertGreater(rows - observations, 100)
        for path in sorted((ROOT / "docs/evidence").rglob("whispers.jsonl")):
            for line in path.read_bytes().splitlines():
                row = json.loads(line)
                if row.get("id"):
                    protocol.parse_request(
                        protocol.encode_request(protocol.event_request(row))
                    )

    def test_frozen_random_choices_still_parse(self):
        expected = json.loads(
            (ROOT / "tests/chaos/protocol_legacy_baseline.json").read_text()
        )
        for encoded in expected["random"]:
            self.assertEqual(
                protocol.encode_request(protocol.parse_request(encoded)),
                encoded.encode(),
            )

    def test_legacy_rows_cannot_name_the_new_kind(self):
        # A v1 ack naming a v1 kind still validates as before ...
        self.assertEqual(protocol.parse_event(json.dumps(ack())), ack())
        # The v1 registry predates both of these mutations.
        for request, expires in ((DOOR, 301), (MARKET, 0)):
            row = ack(request=request, expires=expires)
            with self.subTest(request=request), self.assertRaises(ValueError):
                protocol.parse_event(json.dumps(row))
        # A v1 event envelope is otherwise unchanged.
        self.assertEqual(protocol.parse_event(json.dumps(event())), event())

    def test_current_reader_accepts_the_new_kind_within_its_own_bounds(self):
        self.assertEqual(protocol.parse_request(json.dumps(DOOR).encode()), DOOR)
        for value in (1, 7):
            market = dict(MARKET, value=value)
            self.assertEqual(protocol.parse_request(json.dumps(market)), market)
        for bad in (
            dict(DOOR, duration=301),
            dict(DOOR, duration=0),
            dict(DOOR, telegraph=1),
            dict(DOOR, value=49),
            dict(DOOR, mutation="hunger_rate", value=2, telegraph=3, duration=51),
            dict(DOOR, mutation="ward_efficacy", telegraph=2, duration=51),
            dict(MARKET, value=0),
            dict(MARKET, value=8),
            dict(MARKET, duration=1),
            dict(MARKET, telegraph=4),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                protocol.parse_request(json.dumps(bad).encode())


if __name__ == "__main__":
    unittest.main()
