"""A private browser window on one normal game. Display terminal I/O and offer the finished chronicle."""

from __future__ import annotations

import errno
import fcntl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import select
import subprocess
import sys
import termios
from threading import Lock, Thread
import time
from typing import cast

from . import chronicle, reasons
from .ordinary_start import browser_options
from .screen import COLS, ROWS, Screen
from .tiles import build_atlas

WEB = Path(__file__).with_name("web")
QUESTION = 6  # controls.js uses the same request kinds


def _own_terminal() -> None:
    fcntl.ioctl(0, termios.TIOCSCTTY, 0)


class Terminal:
    """Serialize one key per frame, including across refreshes and stale tabs."""

    def __init__(self, fd: int, root: Path, run: str | None):
        self.root = root
        self.run = run
        self.fd = fd
        self.screen = Screen()
        self.lock = Lock()
        self.serial = 0
        self.ended = False

    def _market(self) -> dict | None:
        """Why this stall came and what the player has, while they choose."""
        s = self.screen
        if self.run is None or not s.ready or s.input != QUESTION:
            return None
        asks = s.line(0)
        if not any(w in asks for w in (" Sanity", "Teach it", "Take back your")):
            return None
        try:
            with open(Path(self.run) / "events.jsonl", encoding="utf-8") as rows:
                offer = reasons.open_offer(rows)
            if offer is not None:
                offer["habit"] = " Sanity" not in asks
            return offer
        except (OSError, UnicodeDecodeError, KeyError, IndexError, TypeError):
            return None  # The question on screen is enough to play by.

    def _chronicle(self) -> dict | None:
        # A save isn't an ending. Only offer the engine's finished reveal.
        if not self.ended or self.run is None:
            return None
        try:
            report = chronicle.load(Path(self.run))
            chronicle.attach_character(report, self.root / "xlogfile")
            return dict(
                page=chronicle.render_html(report),
                entries=[[e.heading, e.details] for e in report.entries],
            )
        except chronicle.ChronicleError:
            return None

    def frame(self, serial: str | None, key: bytes) -> bytes:
        with self.lock:
            s = self.screen
            stale = bool(key) and serial != str(self.serial)
            if key and not self.ended and not stale:
                os.write(self.fd, key)
                self.serial += 1
                s.ready = False
            # The tty emits an inline sync before reading each key. Return a
            # partial frame for long turns or legacy prompts without that mark.
            limit = time.monotonic() + 0.35
            while not self.ended:
                delay = 0.0 if s.ready else max(0.0, limit - time.monotonic())
                if not select.select([self.fd], [], [], delay)[0]:
                    break
                try:
                    data = os.read(self.fd, 65536)
                except OSError as exc:
                    if exc.errno != errno.EIO:  # Linux PTY hangup
                        raise
                    data = b""
                if not data:
                    self.ended = True
                    break
                s.feed(data)
                if time.monotonic() >= limit:
                    break
            tiles = []
            lines = []
            for y, row in enumerate(s.tiles):
                line = list(s.rows[y])
                for x, tile in enumerate(row):
                    if tile is not None:
                        tiles.append(
                            (x, y, tile, line[x], s.backgrounds[y][x], s.colors[y][x])
                        )
                        line[x] = " "
                lines.append("".join(line).rstrip())
            waiting = s.ready and not self.ended
            return json.dumps(
                dict(
                    serial=self.serial,
                    stale=stale,
                    cursor=[s.x, s.y],
                    tiles=tiles,
                    items={s.rows[y][x]: tile for (x, y), tile in s.items.items()},
                    lines=lines,
                    ended=self.ended,
                    ready=s.ready,
                    echo=s.echo if waiting else None,
                    market=self._market() if waiting else None,
                    double=s.double if waiting else None,
                    input=s.input if waiting else 0,
                    arg=s.arg if waiting else 0,
                    chronicle=self._chronicle(),
                )
            ).encode()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass

    def _send(self, mime: str, body: bytes) -> None:
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        server = cast(Browser, self.server)
        asset = server.assets.get(self.path)
        if self.headers.get("Host") != server.host or asset is None:
            self.send_error(404)
            return
        self._send(*asset)

    def do_POST(self) -> None:
        server = cast(Browser, self.server)
        if (
            self.path != "/frame"
            or self.headers.get("Host") != server.host
            or self.headers.get("Origin") != "http://" + server.host
            or self.headers.get("X-Game") != server.token
        ):
            self.send_error(403)
            return
        size = self.headers.get("Content-Length")
        if size not in ("0", "1") or "Transfer-Encoding" in self.headers:
            self.send_error(400)
            return
        key = self.rfile.read(int(size))
        if (
            len(key) != int(size)
            or key in (b"\x00", b"\x03", b"\x1a")
            or key >= b"\x80"
        ):
            self.send_error(400)
            return
        self._send(
            "application/json", server.terminal.frame(self.headers.get("X-Frame"), key)
        )


class Browser(ThreadingHTTPServer):
    """Serve fixed assets and the current screen. Never serve the run directory."""

    def __init__(self, port: int = 8765):
        image, index = build_atlas()
        self.assets = {
            "/": ("text/html; charset=utf-8", (WEB / "index.html").read_bytes()),
            "/map.js": ("text/javascript", (WEB / "map.js").read_bytes()),
            "/game.js": ("text/javascript", (WEB / "game.js").read_bytes()),
            "/controls.js": ("text/javascript", (WEB / "controls.js").read_bytes()),
            "/transport.js": ("text/javascript", (WEB / "transport.js").read_bytes()),
            "/commands.json": (
                "application/json",
                (WEB / "commands.json").read_bytes(),
            ),
            "/game.css": ("text/css", (WEB / "game.css").read_bytes()),
            "/atlas.png": ("image/png", image),
            "/tiles.json": ("application/json", json.dumps(index).encode()),
        }
        self.token = secrets.token_urlsafe(24)
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.terminal: Terminal
        self.thread: Thread | None = None

    def start(
        self, argv: list[str], root: Path, env: dict[str, str], name: str
    ) -> subprocess.Popen[bytes]:
        env.update(TERM="xterm", NETHACKOPTIONS=browser_options(name))
        master, slave = os.openpty()
        self.terminal = Terminal(master, root, env.get("NYARLATHACK_RUN_DIR"))
        try:
            termios.tcsetwinsize(slave, (ROWS, COLS))
            # Every browser key is a byte for the game. With flow control on,
            # ^S would stop the game's output until a ^Q the page cannot send;
            # with signals on, ^\ would kill it. The game keeps these settings.
            attrs = termios.tcgetattr(slave)
            attrs[0] &= ~(termios.IXON | termios.IXOFF | termios.IXANY)
            attrs[3] &= ~termios.ISIG
            termios.tcsetattr(slave, termios.TCSANOW, attrs)
            # Its own session: a Ctrl-C in the server's terminal reaches only
            # the launcher, which stops the game with SIGHUP so it saves.
            # The PTY is its controlling terminal, so if the launcher dies
            # the kernel hangs it up and dNetHack saves then too. No thread
            # runs yet, so the pre-exec hook is safe.
            game = subprocess.Popen(
                argv,
                cwd=root,
                env=env,
                stdin=slave,
                stdout=slave,
                start_new_session=True,
                preexec_fn=_own_terminal,
            )
        finally:
            os.close(slave)
        self.thread = Thread(target=self.serve_forever, args=(0.05,), daemon=True)
        self.thread.start()
        print(f"Open http://{self.host}/#{self.token}", file=sys.stderr, flush=True)
        return game

    def close(self) -> None:
        if self.thread is not None:
            self.shutdown()
            self.thread.join()
        self.server_close()
        if hasattr(self, "terminal"):
            with self.terminal.lock:
                self.terminal.ended = True
                os.close(self.terminal.fd)
