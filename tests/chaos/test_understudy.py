"""The Understudy: its rules in C, what the director asks for and real games."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from artifact_hygiene import RetainOnFailure
from chaos import director, ordinary_start
from chaos.launcher import _ordinary_name
from chaos.screen import Screen
from gameplay_support import Game, ROOT
import test_adaptive

GAMES = os.environ.get("NYARLATHACK_GAME_TESTS") == "1"
HABITS = "hand=%d stride=%d blow=%d breath=%d voice=%d retreat=%d known=%d"


class Rules(unittest.TestCase):
    @unittest.skipUnless(GAMES, "needs game headers")
    def test_linked_rules(self):
        for name in ("understudy", "witness"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                exe = Path(tmp) / name
                subprocess.run(
                    "cc -std=gnu17 -DCHAOS -DDLB -Iinclude -w -o".split()
                    + [str(exe), f"tests/chaos/{name}.c"],
                    cwd=ROOT,
                    check=True,
                )
                subprocess.run([str(exe)], check=True, timeout=10, capture_output=True)


class Director(unittest.TestCase):
    """Drive the adaptive director with validated event rows."""

    ingest = test_adaptive.AdaptiveTests.ingest
    emit = test_adaptive.AdaptiveTests.emit
    safe = test_adaptive.AdaptiveTests.safe

    def setUp(self):
        test_adaptive.AdaptiveTests.setUp(self)

    def habits(self, *counts, known=0):
        self.emit("habits", HABITS % (*counts, known))

    def asks(self):
        request = self.backend.choose(self.state, 2, self.state.safe + 1)
        return request and (request["mutation"], request["value"])

    def test_names_the_strongest_habit_it_has_not_learned(self):
        self.assertIsNone(self.asks())  # a game without it reports no habits
        self.habits(0, 0, 0, 0, 0, 0)
        self.assertIsNone(self.asks())
        # Eight waits are unremarkable. Six kills are three times a habit.
        self.habits(1, 0, 6, 8, 0, 0)
        self.assertEqual(self.asks(), ("expectation", 3))
        self.habits(1, 0, 6, 9, 0, 0, known=1 << 2)
        self.assertEqual(self.asks(), ("expectation", 4))
        self.habits(1, 1, 1, 1, 1, 1, known=63)
        self.assertIsNone(self.asks())

    def test_says_one_thing_at_a_time_and_varies_it(self):
        self.habits(1, 0, 6, 0, 0, 0)
        self.emit("expectation", "blow:expects:4")
        self.assertIsNone(self.asks())
        for scene in (
            "glimpsed:1",
            "heard:1",
            "poaching:2",
            "poached:2",
        ):  # settles nothing
            self.emit("understudy", scene)
            self.assertIsNone(self.asks())
        self.emit("expectation", "blow:wrong:1")
        self.assertIsNone(self.asks())  # the engine rests before it listens
        self.habits(1, 0, 6, 0, 0, 0)
        self.assertEqual(self.asks(), ("expectation", 1))
        for scene in ("called:2", "entered:2", "lost:2", "followed:2", "beaten:1"):
            self.emit("understudy", scene)
            self.assertIsNone(self.asks())
        self.habits(1, 0, 6, 0, 0, 0)
        self.assertEqual(self.asks(), ("expectation", 1))
        # Refused on a floor without doors, it thinks of something else.
        refused = dict(
            id=2, status="rejected", mutation="expectation", value=1, duration=0
        )
        refused.update(telegraph=13, at=1, cost=0, cosmetic_cost=0, expires=0)
        for _ in range(3):
            self.assertEqual(self.asks(), ("expectation", 1))
            self.snapshot["last_id"] = 2
            self.emit("ack", "ineligible", **refused)
        self.habits(1, 1, 6, 0, 0, 0)
        self.assertEqual(self.asks(), ("expectation", 2))

    def test_the_script_comes_first_and_names_what_to_seek(self):
        self.habits(9, 9, 9, 9, 9, 0)
        self.backend.scripts[1] = ["voice", "retreat", "hand"]
        self.assertEqual(self.asks(), ("script", 1))
        self.emit("understudy", "script:1:2:1:0badcafe")
        self.assertEqual(self.asks(), ("expectation", 5))
        self.emit("expectation", "voice:expects:1")
        self.emit("expectation", "voice:wrong:1")
        self.habits(9, 9, 9, 9, 9, 0)
        self.assertEqual(self.asks(), ("expectation", 1))  # nobody has gone back up
        self.emit("expectation", "hand:expects:1")
        self.emit("expectation", "hand:right:1")
        self.habits(9, 9, 9, 9, 9, 0, known=1)
        self.assertEqual(self.asks(), ("expectation", 3))  # then its own judgement
        self.emit("understudy", "beaten:0")
        self.habits(9, 9, 9, 9, 9, 0)
        self.assertEqual(self.asks(), ("expectation", 5))  # act two, no script yet
        # One that is ready while it still expects something need not wait.
        self.emit("expectation", "voice:expects:1")
        self.assertIsNone(self.asks())
        self.backend.scripts[2] = ["breath", "hand"]
        self.assertEqual(self.asks(), ("script", 2))
        self.emit("understudy", "called:3")
        self.assertIsNone(self.asks())  # too late for this visit
        self.emit("understudy", "escaped:3")
        self.assertEqual(self.asks(), ("script", 2))
        del self.backend.scripts[2]
        self.emit("expectation", "voice:wrong:1")
        self.habits(9, 9, 9, 9, 9, 0)
        self.backend.scripts[2] = ["breath", "hand"]
        self.assertEqual(self.asks(), ("script", 2))
        refused = dict(id=2, status="rejected", mutation="script", value=2, duration=0)
        refused.update(telegraph=14, at=1, cost=0, cosmetic_cost=0, expires=0)
        self.snapshot["last_id"] = 2
        self.emit("ack", "ineligible", **refused)
        self.assertEqual(self.asks(), ("expectation", 4))  # it goes on without
        self.habits(9, 9, 9, 9, 9, 0)
        refused.update(at=1)
        self.emit("ack", "duplicate", **refused)  # the engine rereads the mailbox
        self.assertEqual(self.asks(), ("script", 2))
        # With as many as this act needs, it is coming and expects no more.
        self.emit("understudy", "script:2:0:0:0badcafe")
        self.habits(9, 9, 9, 9, 9, 0, known=7)
        self.assertIsNone(self.asks())

    def test_restored_director_agrees(self):
        self.habits(1, 0, 6, 0, 0, 0)
        self.emit("expectation", "blow:expects:4")
        self.emit("expectation", "blow:wrong:1")
        self.habits(1, 0, 7, 0, 0, 0)
        fresh, state = director.AdaptiveBackend(), director.State()
        for row in self.rows:
            director.ingest_live(state, fresh, row)
        self.assertEqual(
            fresh.choose(state, 2, 2), self.backend.choose(self.state, 2, 2)
        )

    def test_the_market_comes_first_and_deals_in_habits(self):
        self.safe()
        self.habits(0, 0, 0, 0, 3, 0)
        self.emit("read", phase="attempt")
        self.assertEqual(self.asks(), ("night_market", 4))
        # It pays in habits, so an empty purse does not close the stalls.
        self.emit("sanity", sanity=20)
        self.assertEqual(self.asks(), ("night_market", 4))
        # Two points buy a market. No rule may spend them first.
        self.emit("sanity", budget=1)
        self.assertEqual(self.asks(), ("expectation", 5))


class Names(unittest.TestCase):
    def test_hero_name(self):
        name = ordinary_start.hero_name
        self.assertEqual(name("Runa", {}), "Runa")
        self.assertEqual(name(None, dict(USER="sam")), "Sam")
        for login in ({}, dict(USER="root"), dict(USER="x"), dict(USER="a-b")):
            self.assertEqual(name(None, login), "Stranger")
        for bad in ("", "R", "../x", "a,b", "x" * 25, "Runa1", "Ru\nna", " Runa"):
            with self.assertRaises(ValueError):
                name(bad, {})
        with tempfile.TemporaryDirectory() as tmp:
            # Games from before --name were all called this.
            self.assertEqual(name(None, dict(USER="sam"), tmp), "ChaosReview")
            ordinary_start.keep_name(tmp, "Runa Vey")
            self.assertEqual(name(None, dict(USER="sam"), tmp), "Runa Vey")
            self.assertEqual(name("Runa Vey", {}, tmp), "Runa Vey")
            with self.assertRaises(ValueError):
                name("Hilda", {}, tmp)
        options = dict(NETHACKOPTIONS=ordinary_start.browser_options("Runa Vey"))
        self.assertEqual(_ordinary_name(options, []), "Runa_Vey")


class View(unittest.TestCase):
    def test_strip_is_read_with_the_next_prompt(self):
        s = Screen()
        s.feed(b"\x1b[7;3;1;2;97;3;4;1;0;0;0;5z")
        self.assertIsNone(s.double)
        s.feed(b"\x1b[4;1;0z\x1b[3z")
        self.assertEqual(s.double, [3, 1, 2, 97, 3, 4, 1, 0, 0, 0, 5])
        s.feed(b"\x1b[7;3;1z\x1b[3z")  # malformed, and gone at the next prompt
        self.assertIsNone(s.double)


@unittest.skipUnless(GAMES, "opt-in actual game tests: NYARLATHACK_GAME_TESTS=1")
class Games(RetainOnFailure):
    # Wizard mode only to start at level 5: it wants a hero worth being.
    OPTIONS = "OPTIONS=pettype:none,!splash_screen,!autopickup,!mail,vt_tiledata\n"

    @classmethod
    def setUpClass(cls):
        cls.root = Path(
            cls.track_class_artifacts(tempfile.mkdtemp(prefix="understudy-"))
        )
        cls.clock = cls.root / "clock.so"
        subprocess.run(
            ["cc", "-shared", "-fPIC", "tests/chaos/replay_clock.c", "-ldl", "-o"]
            + [str(cls.clock)],
            cwd=ROOT,
            check=True,
        )

    def game(self, name, enabled="1"):
        g = Game(ROOT / "dnethackdir", self.clock, wizard=True, root=self.root / name)
        (g.root / ".dnethackrc").write_text(self.OPTIONS)
        self.addCleanup(g.close)
        patcher = patch.dict(os.environ, NYARLATHACK_UNDERSTUDY=enabled)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.screen = Screen()
        self.fed = 0
        self.see(g, g.start())
        self.keys(g, ["#levelchange\n", "5\n"])
        return g

    def see(self, g, text):
        while b"--More--" in text:
            text = g.send(" ")
        self.screen.feed(bytes(g.raw[self.fed :]))
        self.fed = len(g.raw)
        return text

    def keys(self, g, keys):
        for key in keys:
            self.see(g, g.send(key))

    def expect(self, g, part):
        """Publish one request for the next safe point, as the director would."""
        last = g.events()[-1]
        row = dict(
            v=1,
            id=last["last_id"] + 1,
            mutation="expectation",
            value=part,
            duration=0,
            telegraph=13,
            at=last["safe"] + 1,
        )
        path = g.run / "whisper.tmp"
        path.write_text(json.dumps(row))
        path.chmod(0o600)
        path.replace(g.run / "whisper.json")

    def told(self, g, event):
        return [(e["turn"], e["detail"]) for e in g.events() if e["event"] == event]

    def until(self, g, word, keys):
        """Fixed keys, over and over, until the engine has logged this."""
        for _ in range(40):
            if any(word in e["detail"] for e in g.events()):
                return
            self.keys(g, keys)
        self.fail(word)

    def play(self, g, save=False):
        """Teach it two habits, meet it and fight it, with fixed keys."""
        self.keys(g, "s" * 26)
        self.expect(g, 4)
        self.until(g, "breath:right", "ssss")
        self.keys(g, "hl" * 3 + "ssssss" + "hl" * 3 + "s" * 24)
        self.expect(g, 2)
        self.until(g, "stride:right", "hlssssss")
        self.until(g, "called", "s")
        if save:
            before = self.screen.double
            self.assertEqual(before[7], 2)  # on its way
            self.assertEqual(g.save(), 0)
            self.fed = len(g.raw)
            self.see(g, g.start())
            self.assertEqual(self.screen.double, before)
        self.until(g, "entered", "s")
        self.assertEqual(self.screen.double[7], 3)
        self.keys(g, "s" * 3)

    def test_learns_calls_and_comes_the_same_way_twice(self):
        g = self.game("first")
        self.play(g)
        said = self.told(g, "expectation")
        self.assertEqual(
            [d.rsplit(":", 1)[0] for _, d in said][:4],
            ["breath:expects", "breath:right", "stride:expects", "stride:right"],
        )
        came = [d for _, d in self.told(g, "understudy")]
        self.assertEqual(
            came[:4], ["glimpsed:1", "glimpsed:2", "called:2", "entered:2"]
        )
        self.assertIn(b"steps into view, wearing your face", bytes(g.raw))
        rows = (g.run / "events.jsonl").read_bytes()
        again = self.game("second")
        self.play(again)
        self.assertEqual((again.run / "events.jsonl").read_bytes(), rows)

    def test_survives_a_save_on_its_way(self):
        g = self.game("saved")
        self.play(g, save=True)
        x, y = self.screen.double[8:10]
        self.assertEqual(self.screen.rows[y][x], "@")
        self.assertNotEqual((x, y), (self.screen.x, self.screen.y))

    def test_unasked_it_changes_nothing(self):
        """No request: the same keys give the same game with it on or off."""
        keys = "s" * 20 + "hjkl" * 6 + "yubn" * 6 + "s" * 60 + "hl" * 12 + "s" * 60
        ended = []
        for enabled in "01":
            g = self.game("unasked" + enabled, enabled)
            self.keys(g, keys)
            kept = [
                {k: v for k, v in e.items() if k not in ("seq", "safe")}
                for e in g.events()
                if e["event"] not in ("habits", "witnessed") and e["detail"] != "lull"
            ]
            self.assertEqual(self.screen.double is None, enabled == "0")
            ended.append((kept, self.screen.text(), g.inputs))
        self.assertGreater(len(ended[0][0]), 8)
        self.assertEqual(ended[0], ended[1])


if __name__ == "__main__":
    unittest.main()
