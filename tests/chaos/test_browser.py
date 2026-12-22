"""Public TTY data only. No replay, run directory or live model needed."""

from contextlib import closing, redirect_stderr
import gzip
from http.client import HTTPConnection
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from chaos.browser import WEB, Browser
from chaos.screen import Screen

ROOT = Path(__file__).resolve().parents[2]


class TileScreenTests(unittest.TestCase):
    def test_request_belongs_to_one_input_boundary(self):
        data = b"\x1b[4;10;113z\x1b[3z"
        for i in range(len(data) + 1):
            s = Screen()
            s.feed(data[:i])
            self.assertEqual(s.ready, i == len(data))
            s.feed(data[i:])
            self.assertTrue(s.ready)
            self.assertEqual((s.input, s.arg), (10, 113))
            self.assertEqual(s.line(0).strip(), "")
            s.feed(b"\x1b[4;1;0z\x1b[3z")
            self.assertEqual((s.input, s.arg), (1, 0))
            s.feed(b"\x1b[3z")  # Legacy tty without request metadata.
            self.assertEqual((s.input, s.arg), (0, 0))

    def test_real_door_and_book_use_same_symbol(self):
        # Ordinary Bard start. One book has no tile number. The other + is a door.
        data = (
            b"\x1b[4;4H\x1b[0z\x1b[1m+\x1b[1z\x1b[0;2050z+\x1b[1z"
            b"\x1b[0;29z\x1b[44md\x1b[1z\x1b[0m\x1b[0;2055z\xc2\xb7\x1b[1z\x1b[3z"
        )
        for i in range(len(data) + 1):
            s = Screen()
            s.feed(data[:i])
            s.feed(data[i:])
            self.assertEqual(s.line(3)[3:7], "++d·")
            self.assertEqual(s.tiles[3][3:7], [-1, 2050, 29, 2055])
            self.assertEqual(s.backgrounds[3][5], 4)
            self.assertTrue(s.ready)

    def test_item_marker_belongs_only_to_its_selector(self):
        s = Screen()
        s.feed(b"\x1b[6;745")
        s.feed(b"67za - a bag")
        self.assertEqual(s.items, {(0, 0): 74567})
        self.assertEqual(s.line(0).strip(), "a - a bag")
        s.feed(b"\r\x1b[K")
        self.assertFalse(s.items)

    def test_overlaid_menu_is_text_even_if_it_looks_like_a_map(self):
        s = Screen()
        s.feed(b"\x1b[2;1H\x1b[0;859z@\x1b[1z\x1b[0;29zd\x1b[1z\x1b[3z")
        s.feed(b"\x1b[2;1H@\x1b[K")
        self.assertEqual(s.tiles[1][:2], [None, None])
        self.assertFalse(s.ready)
        s.feed(b"\x1b[0;29z\x1b[44md\x1b[1z\x1b[2J")
        self.assertFalse(any(t is not None for row in s.tiles for t in row))
        self.assertFalse(any(t is not None for row in s.backgrounds for t in row))


class BrowserTests(unittest.TestCase):
    def test_control_keys_reach_the_game_without_freezing_it(self):
        # Like dNetHack's setftty, the peer leaves IXON and ISIG as it finds them.
        peer = r"""
import os, termios
a = termios.tcgetattr(0)
a[3] &= ~(termios.ICANON | termios.ECHO)
termios.tcsetattr(0, termios.TCSANOW, a)
os.write(1, b'\x1b[HKeys:\x1b[3z')
for _ in range(3):
    os.write(1, b'%02x' % os.read(0, 1)[0] + b'\x1b[3z')
"""
        with patch("chaos.browser.build_atlas", return_value=(b"art", {})):
            server = Browser(port=0)
        self.addCleanup(server.close)
        with redirect_stderr(io.StringIO()):
            child = server.start(
                [sys.executable, "-c", peer],
                Path.cwd(),
                os.environ.copy(),
                "Runa",
            )
        self.addCleanup(child.wait, timeout=3)
        self.addCleanup(child.kill)
        headers = {"Origin": "http://" + server.host, "X-Game": server.token}

        def frame(key=b"", serial=0):
            for _ in range(8):
                with closing(HTTPConnection(server.host, timeout=3)) as client:
                    h = headers | {"X-Frame": str(serial)}
                    client.request("POST", "/frame", key, h)
                    state = json.loads(client.getresponse().read())
                if state["ready"] or state["ended"]:
                    return state
                key = b""
            self.fail("a control key froze the game")

        state = frame()
        # ^S (flow control), ^\ (SIGQUIT) and ^Q each arrive as one byte.
        for key in (b"\x13", b"\x1c", b"\x11"):
            state = frame(key, state["serial"])
        self.assertEqual(child.wait(timeout=3), 0)
        self.assertEqual(frame()["lines"][0], "Keys:131c11")

    def test_game_saves_if_the_server_dies(self):
        # dNetHack saves on SIGHUP. Closing the PTY, as a crashed launcher's
        # exit does, must hang the game up rather than orphan it.
        peer = r"""
import os, signal, sys, time
def save(*_):
    open(sys.argv[1], 'w').close()
    os._exit(1)
signal.signal(signal.SIGHUP, save)
os.write(1, b'\x1b[HKeys:\x1b[3z')
while True: time.sleep(.02)
"""
        marker = Path(self.id()).name + ".saved"
        with patch("chaos.browser.build_atlas", return_value=(b"art", {})):
            server = Browser(port=0)
        self.addCleanup(lambda: Path(marker).unlink(missing_ok=True))
        with redirect_stderr(io.StringIO()):
            child = server.start(
                [sys.executable, "-c", peer, marker],
                Path.cwd(),
                os.environ.copy(),
                "Runa",
            )
        self.addCleanup(child.wait, timeout=3)
        self.addCleanup(lambda: child.poll() is None and child.kill())
        self.assertNotEqual(os.getsid(child.pid), os.getsid(0))
        time.sleep(0.3)
        server.close()  # closes the PTY master without signalling the game
        self.assertEqual(child.wait(timeout=3), 1)
        self.assertTrue(Path(marker).exists())

    def test_market_banner_and_ending_come_from_the_run(self):
        # A peer asks the market's question over a real game's records, then
        # exits. The page gets the reason and purse, then the whole story.
        saved = ROOT / "docs/measurements/playtests/samurai"
        rows = gzip.decompress((saved / "events.jsonl.gz").read_bytes())
        rows = rows.splitlines(keepends=True)
        asked = next(
            i for i, row in enumerate(rows, 1) if b'"mutation":"night_market"' in row
        )
        peer = r"""
import os, tty
tty.setraw(0)
ask = b'\x1b[H\x1b[KPay 4 of your 100 Sanity for 50 turns? [yn] (n) \x1b[4;%d;0z\x1b[3z'
os.write(1, ask % 6)
os.read(0, 1)
os.write(1, ask % 1)
os.read(0, 1)
os.write(1, ask.replace(b'Pay 4 of your 100 Sanity', b'Teach it your blow') % 6)
os.read(0, 1)
"""
        run = Path(self.enterContext(tempfile.TemporaryDirectory()))
        events = run / "events.jsonl"
        events.write_bytes(b"".join(rows[:asked]))
        with patch("chaos.browser.build_atlas", return_value=(b"art", {"t29": 1})):
            server = Browser(port=0)
        self.addCleanup(server.close)
        env = os.environ | {"NYARLATHACK_RUN_DIR": str(run)}
        with redirect_stderr(io.StringIO()):
            child = server.start([sys.executable, "-c", peer], Path.cwd(), env, "Runa")
        self.addCleanup(child.wait, timeout=3)
        self.addCleanup(child.kill)

        def frame(key=b""):
            serial = str(server.terminal.serial)
            for _ in range(20):
                state = json.loads(server.terminal.frame(serial, key))
                if state["ready"] or state["ended"]:
                    return state
                key = b""
            self.fail("PTY did not reach the next input boundary")

        offer = dict(name="tailor", sanity=100, collect=False, habit=False)
        offer["reason"] = "you killed 9 creatures"
        self.assertEqual(frame()["market"], offer)
        self.assertIsNone(frame(b"n")["market"])  # a command, not the question
        self.assertEqual(frame(b"n")["market"], offer | {"habit": True})
        events.write_bytes(b"".join(rows))
        record = (saved / "reveal.json").read_bytes()
        (run / "reveal.json").write_bytes(record)
        final = frame(b"q")
        self.assertTrue(final["ended"])
        story = final["chronicle"]["entries"]
        self.assertEqual(len(story), 6)
        self.assertIn("after you doubled back: a haunting", story[1][0])
        self.assertIn("Night Market: tailor.", story[2][1])
        self.assertIn("<html", final["chronicle"]["page"])

    def test_private_session_delivers_each_key_once(self):
        # A real PTY peer prints one tile, then echoes exactly two keystrokes.
        peer = r"""
import os, tty
tty.setraw(0)
assert os.get_terminal_size(1) == (80, 24)
assert 'vt_tiledata' in os.environ['NETHACKOPTIONS'].split(',')
os.write(1, b'\x1b[2;2H\x1b[0;29z\x1b[44md\x1b[1z\x1b[HKeys:\x1b[3z')
for _ in range(2):
    os.write(1, os.read(0, 1) + b'\x1b[4;2;70z\x1b[3z')
"""
        with patch("chaos.browser.build_atlas", return_value=(b"art", {"t29": 1})):
            server = Browser(port=0)
        self.addCleanup(server.close)
        with redirect_stderr(io.StringIO()):
            child = server.start(
                [sys.executable, "-c", peer],
                Path.cwd(),
                os.environ.copy(),
                "Runa",
            )
        self.addCleanup(child.wait, timeout=3)
        self.addCleanup(child.kill)

        def request(method, path, status, data=None, **headers):
            with closing(HTTPConnection(server.host, timeout=3)) as client:
                client.request(method, path, data, headers)
                response = client.getresponse()
                self.assertEqual(response.status, status, path)
                return response.read()

        headers = {
            "Origin": "http://" + server.host,
            "X-Game": server.token,
            "X-Frame": "0",
        }

        def frame(key=b"", serial=0):
            # As in the UI, poll slow frames without resubmitting the key.
            for _ in range(8):
                h = headers | {"X-Frame": str(serial)}
                state = json.loads(request("POST", "/frame", 200, key, **h))
                if state["ready"] or state["ended"]:
                    return state
                key = b""
            self.fail("PTY did not reach the next input boundary")

        self.assertEqual(request("GET", "/atlas.png", 200), b"art")
        for filename in ("commands.json", "controls.js", "map.js", "transport.js"):
            self.assertEqual(
                request("GET", "/" + filename, 200), (WEB / filename).read_bytes()
            )
        request("GET", "/atlas.png", 404, Host="invalid")
        for path in ("/events.jsonl", "/../launcher.py", "/frame"):
            request("GET", path, 404)
        for header in ("Origin", "Host", "X-Game"):
            request("POST", "/frame", 403, b"x", **(headers | {header: "invalid"}))
        for data in (b"xy", b"\x00", b"\x03", b"\x1a", b"\xff"):
            request("POST", "/frame", 400, data, **headers)

        initial = frame()
        self.assertEqual((initial["input"], initial["arg"]), (0, 0))
        self.assertEqual(initial["tiles"], [[1, 1, 29, "d", 4, None]])
        self.assertEqual(initial["lines"][0], "Keys:")
        self.assertEqual(initial["serial"], 0)
        first = frame(b"h")
        self.assertEqual((first["input"], first["arg"]), (2, 70))
        self.assertEqual(first["lines"][0], "Keys:h")
        # A stale tab can see its expected serial when a second tab advanced by
        # exactly one key. It must stop any remaining sequence in that case.
        self.assertFalse(first["stale"])
        self.assertEqual(frame(b"x"), first | {"stale": True})
        frame(b"k", first["serial"])
        self.assertEqual(child.wait(timeout=3), 0)
        final = frame()
        self.assertTrue(final["ended"])
        self.assertEqual((final["input"], final["arg"]), (0, 0))
        self.assertEqual(final["lines"][0], "Keys:hk")
        self.assertEqual(final["serial"], 2)
