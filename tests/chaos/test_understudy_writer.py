"""Who writes the Understudy's acts. Fake transports and one real opening; no
provider, no Hermes, no game."""

import json
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest

from chaos import director, understudy, witness, xai
from chaos.author_config import resolve

from test_curio_director import FakeClock
from test_curio_grounding import MODEL, FakeClient

ROOT = Path(__file__).resolve().parents[2]
OPENING = (ROOT / "tests/chaos/funnel_fixtures/understudy-opening.jsonl").read_bytes()
SCRIPT = dict(
    about="",
    seek=["voice", "hand"],
    comes="door",
    manner="stalk",
    says=dict(
        call="You left the lamp burning.",
        enter="I came to put it out.",
        right="There you go.",
        wrong="Not like that.",
        beaten="I only wanted the light.",
        wins="Dark, now.",
    ),
)


# What the pack makes of this opening: its last kill was a fox.
FROM_THE_PACK = "I have been thinking about the fox. Have you?"


def seen(*rows):
    """A Witness that was told these details, one a turn."""
    w = witness.Witness()
    for turn, detail in enumerate(rows, 1):
        w.note(dict(event="witnessed", detail=detail, turn=turn))
    return w


# One deed of every kind the pack is written for.
ROWS = """left:little dog; lost:kitten; betrayed:kitten:dagger; bled:giant beetle;
ran:soldier ant; killed:gnome lord:long sword; murdered:watchman:two-handed sword;
went:hungry; stood:general store; read:scroll labeled ZELGO MER;
drank:swirly potion; ate:newt:corpse"""
ROWS = [row.strip() for row in ROWS.split(";")]
DEEDS = {n["did"]: n for n in seen("reached:2:The Dungeons of Doom", *ROWS).notes}
DEEDS["prayed"] = dict(did="prayed", it="", how="low", text="prayed, close to death")
KNOWN = {n["text"] for n in DEEDS.values()}


def changed(**changes):
    script = json.loads(json.dumps(SCRIPT))
    for key, value in changes.items():
        if key in understudy.SAYS:
            script["says"][key] = value
        else:
            script[key] = value
    return script


class Grammar(unittest.TestCase):
    def test_every_pack_script_is_read_by_the_engine(self):
        # The same bytes through the C reader the game uses.
        reader = r"""
#include "chaos_script.h"
#include <stdio.h>
int main(void) {
    char raw[4096]; struct chaos_script s; size_t n = fread(raw, 1, sizeof raw, stdin);
    if (!chaos_script_parse(raw, n, &s)) return 1;
    printf("%d %d %d\n%s\n%s\n%s\n", s.act, s.cue, s.manner, s.line[0],
           s.line[CHAOS_LINES - 1], s.about);
    return 0;
}"""
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "reader"
            subprocess.run(
                "cc -std=c99 -Wall -Wextra -Werror -Iinclude -x c - src/chaos_script.c".split()
                + ["-o", str(exe)],
                input=reader.encode(),
                cwd=ROOT,
                check=True,
            )
            scripts = [(1, SCRIPT), (3, changed(call="m" * understudy.MAX_LINE))]
            for act, pack in understudy.pack().items():
                for s in pack:
                    for did in s.get("about", [None]):
                        made = understudy.fill(s, DEEDS.get(did))
                        self.assertIsNotNone(made, (act, did, s["says"]["call"]))
                        scripts.append((act, made))
            self.assertEqual({s["about"] for _, s in scripts} - KNOWN, {""})
            for act, script in scripts:
                with self.subTest(act=act, call=script["says"]["call"]):
                    got = subprocess.run(
                        [str(exe)],
                        input=understudy.engine_file(act, script),
                        capture_output=True,
                        check=True,
                    ).stdout.decode()
                    cue = understudy.COMES.index(script["comes"])
                    manner = understudy.MANNERS.index(script["manner"])
                    says = script["says"]
                    self.assertEqual(
                        got,
                        f"{act} {cue} {manner}\n{says['call']}\n{says['wins']}\n"
                        f"{script['about']}\n",
                    )

    def test_no_line_has_a_hole_where_a_name_belongs(self):
        nobody = dict(did="bled", it="", how="", text="nearly died")
        unarmed = dict(did="killed", it="newt", how="bare hands", text="killed a newt")
        for scripts in understudy.pack().values():
            for s in scripts:
                if "bled" in s.get("about", ()):
                    self.assertIsNone(understudy.fill(s, nobody))
                if "{how}" in "".join(s["says"].values()):
                    self.assertIsNone(understudy.fill(s, unarmed))

    def test_linked_grammar(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "script"
            subprocess.run(
                "cc -std=c99 -Wall -Wextra -Werror -pedantic -Iinclude".split()
                + ["tests/chaos/script.c", "src/chaos_script.c", "-o", str(exe)],
                cwd=ROOT,
                check=True,
            )
            subprocess.run([str(exe)], check=True, timeout=10, capture_output=True)

    def test_a_model_may_decide_only_what_is_on_the_menu(self):
        answer = changed(about=0)
        self.assertEqual(json.loads(understudy.parse(json.dumps(answer))), answer)
        for bad in (
            SCRIPT,  # words, where a number belongs
            changed(about=-1),
            changed(about=True),
            changed(about=understudy.MAX_NOTES + 1),
            changed(seek=["hand"]),
            changed(seek=["hand", "hand"]),
            changed(seek=["hand", "luck"]),
            changed(seek=["hand", "blow", "voice", "breath", "stride"]),
            changed(comes="always"),
            changed(manner=2),
            changed(level=9),
            changed(says={k: v for k, v in SCRIPT["says"].items() if k != "wins"}),
            changed(call=""),
            changed(call="x" * 91),
            changed(call=" leading"),
            changed(call='She said "yes".'),
            changed(call="Really attack? [yn]"),
            changed(call="Wait --More--"),
            changed(call="Caf\u00e9"),
            changed(call="two\nlines"),
            changed(call="You lose 5 of something."),
            changed(call="Your Sanity is mine."),
        ):
            bad = (
                bad if "about" in bad and bad is SCRIPT else dict(dict(about=0), **bad)
            )
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                understudy.parse(json.dumps(bad))
        for raw in ("", "[]", "null", "Here you go: {}", json.dumps(SCRIPT) + "x"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                understudy.parse(raw)


class Seeing(unittest.TestCase):
    def test_deeds_become_plain_words(self):
        w = seen(
            "began:Valkyrie:human",
            "reached:1:The Dungeons of Doom",
            "killed:jackal:long sword",
            "killed:jackal:long sword",
            "killed:gnome lord:from a distance",
            "murdered:watchman:bare hands",
            "betrayed:little dog:orcish dagger",
            "bled",
            "bled:Medusa",
            "bled:double",
            "stood:altar",
            "stood:delicatessen",
            "went:weak with hunger",
            "caught:bear trap",
            "reached:12:The Gnomish Mines",
            "left:kitten",
            "ran:soldier ant",
            "sang:a song",
        )
        self.assertEqual(w.hero, "human Valkyrie")
        self.assertEqual(
            [n["text"] for n in w.notes],
            [
                "reached the first floor of the Dungeons of Doom",
                "killed a jackal with a long sword on the first floor",
                "killed a gnome lord from a distance on the first floor",
                "killed a peaceful watchman with bare hands on the first floor",
                "killed a tame little dog with an orcish dagger on the first floor",
                "nearly died on the first floor",
                "nearly died fighting Medusa on the first floor",
                "nearly died fighting the double on the first floor",
                "stood before an altar on the first floor",
                "went into a delicatessen on the first floor",
                "grew weak with hunger on the first floor",
                "got caught in a bear trap on the first floor",
                "went very deep of the Gnomish Mines",
                "left a kitten behind on the first floor",
                "fled from a soldier ant, badly hurt far below",
            ],
        )
        self.assertEqual([n["times"] for n in w.notes[:3]], [1, 2, 1])
        # Short of room, what says most stays, in the order it happened.
        self.assertEqual(
            [n["did"] for n in w.best(4)], ["betrayed", "bled", "bled", "left"]
        )

    def test_a_prayer_is_a_deed_and_a_refused_one_is_not(self):
        w = witness.Witness()
        low = dict(hp=2, hp_max=16)
        w.note(dict(event="pray", phase="result", detail="cancelled", vitals=low))
        w.note(dict(event="pray", phase="attempt", turn=9, vitals=low))
        self.assertEqual([n["text"] for n in w.notes], ["prayed, close to death"])
        self.assertEqual(w.now, dict(turn=9, health="2 of 16"))


class WriterTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "run"
        self.root.mkdir(mode=0o700)
        self.rows = OPENING.splitlines(keepends=True)
        self.ledger = xai.XaiLedger(Path(tmp.name) / "ledger" / "xai-ledger.jsonl")
        self.director = director.AdaptiveBackend()
        self.clock = FakeClock()

    def log(self, rows):
        path = self.root / "events.jsonl"
        path.write_bytes(b"".join(rows))
        path.chmod(0o600)

    def model(self, content=None, create=None):
        answer = json.dumps(changed(about=0))
        self.client = FakeClient(answer if content is None else content)
        if create is not None:
            self.client.chat.completions.create = create
        understudy.new_lanes(self.root, game="ab" * 16)
        return understudy.build_backend(
            resolve("xai-oauth", MODEL),
            ledger=self.ledger,
            run_id="placeholder",
            client_factory=lambda: (self.client, MODEL),
        )

    def writer(self, model=None):
        return understudy.Writer(
            self.root,
            self.director,
            model,
            clock=self.clock,
            choose=lambda scripts: scripts[0],
        )

    def published(self, act=1):
        path = self.root / f"understudy-{act}.txt"
        return path.read_bytes() if path.exists() else None

    def test_without_a_model_the_pack_answers_what_the_hero_does(self):
        self.log(self.rows)
        w = self.writer()
        self.assertGreater(w.story.tallies["stride"], 0)
        self.assertEqual(w.story.learned, ["stride"])
        habits = "hand=0 stride=4 blow=5 breath=0 voice=0 retreat=0 known=2"
        w.note(dict(event="habits", detail=habits, turn=260))
        w.story.witness = witness.Witness()
        w.poll(safe=1)
        # Nothing worth telling has happened. They kill, and have already
        # given their stride away.
        script = w.written[1]
        self.assertIn(script, map(understudy.fill, understudy.pack()[1]))
        self.assertEqual(script["about"], "")
        self.assertEqual(script["seek"][0], "blow")
        self.assertEqual(self.published(), understudy.engine_file(1, script))
        self.assertEqual(self.director.scripts, {1: script["seek"]})
        self.assertFalse(w.active)
        # A restored game reads the same act back and never writes another.
        self.director = director.AdaptiveBackend()
        again = self.writer()
        again.choose = None
        again.poll(safe=2)
        self.assertEqual(again.written, {1: script})
        self.assertEqual(self.director.scripts, {1: script["seek"]})

    def test_the_pack_is_about_what_this_hero_did(self):
        self.log(self.rows)
        w = self.writer()
        # Of all it has killed, the last.
        self.killed = [
            n["text"] for n in w.story.witness.notes if n["did"] == "killed"
        ][-1]
        offered = []
        w.choose = lambda scripts: (
            offered.append(scripts)
            or next(s for s in scripts if "jackal" in s["about"] or offered[1:])
        )
        for detail in (
            "bled:jackal",
            "reached:2:The Dungeons of Doom",
            "left:kitten",
        ):
            w.note(dict(event="witnessed", detail=detail, turn=260))
        w.poll(safe=1)
        self.assertEqual(
            {s["about"] for s in offered[0]},
            {
                "left a kitten behind on the first floor",
                "nearly died fighting a jackal on the first floor",
                self.killed,
            },
        )
        first = w.written[1]
        self.assertIn("jackal", first["says"]["call"])
        self.assertNotIn("{", "".join(first["says"].values()))
        self.assertTrue(self.published().endswith(first["about"].encode() + b"\n"))
        # The next act is about something else.
        w.note(dict(event="understudy", detail="beaten:1", turn=600))
        w.poll(safe=2)
        self.assertNotIn(first["about"], {s["about"] for s in offered[1]})

    def test_nothing_is_written_until_there_is_something_to_say(self):
        early = [r for r in self.rows if json.loads(r)["turn"] < 40]
        self.log(early)
        w = self.writer(self.model())
        w.poll(safe=1)
        self.assertIsNone(self.published())
        self.assertEqual(self.client.calls, [])
        for row in self.rows[len(early) :]:
            w.note(json.loads(row))
        self.assertTrue(w.story.ripe())

    def test_the_model_writes_the_act_from_public_history(self):
        self.log(self.rows)
        w = self.writer(self.model())
        w.poll(safe=1)
        self.assertTrue(w.active)
        self.assertIsNone(self.published())
        w.lanes[1].wait(5)
        w.poll(safe=2)
        self.assertEqual(self.published(), understudy.engine_file(1, SCRIPT))
        self.assertEqual(self.director.scripts, {1: ["voice", "hand"]})
        self.assertEqual(w.lanes[1].state, "published")
        self.assertEqual(w.lanes[2].state, "idle")
        w.poll(safe=3)
        self.assertEqual(len(self.client.calls), 1)
        prompt = json.loads(
            json.loads((self.root / "understudy-1-evidence/prompt.json").read_text())[
                "prompt"
            ]
        )
        history = prompt["public_history"]
        self.assertEqual(history["hero"], "human Priestess")
        self.assertEqual(history["now"], dict(turn=253, health="14 of 15"))
        self.assertEqual(
            history["seen"][1],
            dict(id=2, turn=119, did="killed a jackal with a mace on the first floor"),
        )
        self.assertEqual(prompt["act"], 1)
        self.assertEqual(prompt["learned"], ["stride"])
        self.assertEqual(prompt["so_far"], [dict(act=1, habit="stride", was="right")])
        self.assertEqual(prompt["earlier_acts"], [])
        self.assertNotIn("Runa", json.dumps(prompt))

    def test_the_model_picks_what_the_act_is_about_from_what_it_was_shown(self):
        self.log(self.rows)
        w = self.writer(self.model(json.dumps(changed(about=2))))
        w.poll(safe=1)
        w.lanes[1].wait(5)
        w.poll(safe=2)
        self.assertEqual(
            w.written[1]["about"], "killed a jackal with a mace on the first floor"
        )
        self.assertIn(b"\nkilled a jackal with a mace", self.published())
        # A number that stands for nothing is no answer.
        self.setUp()
        self.log(self.rows)
        w = self.writer(self.model(json.dumps(changed(about=understudy.MAX_NOTES))))
        w.poll(safe=1)
        w.lanes[1].wait(5)
        w.poll(safe=2)
        self.assertEqual(w.lanes[1].state, "failed")
        self.assertIsNotNone(self.published())

    def test_a_refused_or_failed_answer_falls_back_to_the_pack(self):
        def broken(**_):
            raise RuntimeError("down")

        for content, create, outcome in (
            ("I would rather not.", None, "envelope_rejected"),
            (
                json.dumps(changed(about=0, call="You have 3 lives.")),
                None,
                "envelope_rejected",
            ),
            (None, broken, "transport_failed"),
        ):
            with self.subTest(outcome=outcome, content=content):
                self.setUp()
                self.log(self.rows)
                w = self.writer(self.model(content, create))
                w.poll(safe=1)
                w.lanes[1].wait(5)
                w.poll(safe=2)
                self.assertEqual(w.lanes[1].state, "failed")
                self.assertEqual(w.lanes[1].record["outcome"], outcome)
                self.assertEqual(w.written[1]["says"]["call"], FROM_THE_PACK)
                self.assertIsNotNone(self.published())
                self.assertFalse(w.active)
                w.poll(safe=3)
                self.assertEqual(len(w.written), 1)

    def test_a_slow_answer_is_void_and_the_show_goes_on(self):
        release = threading.Event()
        self.addCleanup(release.set)

        def slow(**_):
            release.wait(10)
            raise RuntimeError("late")

        self.log(self.rows)
        w = self.writer(self.model(create=slow))
        w.poll(safe=1)
        self.clock.now += understudy.DEADLINE_S + 1
        w.poll(safe=2)
        self.assertEqual(w.lanes[1].record["outcome"], "deadline")
        self.assertEqual(w.written[1]["says"]["call"], FROM_THE_PACK)

    def test_a_restore_never_asks_twice(self):
        release = threading.Event()
        self.addCleanup(release.set)
        self.log(self.rows)
        model = self.model(create=lambda **_: release.wait(10))
        w = self.writer(model)
        w.poll(safe=1)
        self.assertEqual(w.lanes[1].state, "requested")
        self.client.chat.completions.create = lambda **_: self.fail("asked again")
        restored = self.writer(model)
        self.assertEqual(restored.lanes[1].record["outcome"], "abandoned_on_restore")
        restored.poll(safe=2)
        self.assertEqual(restored.written[1]["says"]["call"], FROM_THE_PACK)

    def test_each_act_is_asked_for_once_and_knows_the_last_one(self):
        self.log(self.rows)
        w = self.writer(self.model())
        for act in (1, 2, 3):
            w.poll(safe=act)
            w.lanes[act].wait(5)
            w.poll(safe=act)
            self.assertIn(act, w.written)
            ended = "beaten:1" if act < 3 else "unmasked:3"
            for detail in (f"script:{act}:4:1:00000000", f"entered:{act + 1}", ended):
                w.note(dict(event="understudy", detail=detail, turn=400 * act))
        w.poll(safe=9)
        self.assertEqual(len(self.client.calls), 3)
        self.assertEqual(self.director.scripts.keys(), {1, 2, 3})
        prompt = json.loads(
            json.loads((self.root / "understudy-3-evidence/prompt.json").read_text())[
                "prompt"
            ]
        )
        self.assertEqual(prompt["act"], 3)
        self.assertEqual(prompt["earlier_acts"], [SCRIPT, SCRIPT])
        self.assertEqual(
            [r for r in prompt["so_far"] if "it" in r],
            [dict(act=1, it="beaten"), dict(act=2, it="beaten")],
        )

    def test_a_changed_act_on_disk_is_refused(self):
        self.log(self.rows)
        w = self.writer()
        w.poll(safe=1)
        path = self.root / "understudy-1.txt"
        path.write_bytes(path.read_bytes().replace(b"act 1", b"act 2"))
        with self.assertRaises(ValueError):
            self.writer()


if __name__ == "__main__":
    unittest.main()
