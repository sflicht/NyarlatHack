"""The game's 80×24 TTY as seen by the browser and scripted players.

A vt_tiledata start marker with no ID means an unmapped tile (-1).
Unmarked characters are text, even when a menu covers part of the map.
"""

import codecs
import re

Color = int | tuple[int, ...] | None
ROWS, COLS = 24, 80
_CSI = re.compile(r"\x1b\[([0-9;?]*)([ -/]*)([@-~])")
_OTHER_ESC = re.compile(r"\x1b[()][0-9A-Za-z]|\x1b[=>78DEHMc]")


class Screen:
    def __init__(self) -> None:
        self.rows = [[" "] * COLS for _ in range(ROWS)]
        self.backgrounds: list[list[Color]] = [[None] * COLS for _ in range(ROWS)]
        self.tiles: list[list[int | None]] = [[None] * COLS for _ in range(ROWS)]
        self.colors: list[list[int | None]] = [[None] * COLS for _ in range(ROWS)]
        self._color: int | None = None
        self._tile: int | None = None
        self._item: int | None = None
        self.items: dict[tuple[int, int], int] = {}
        self.ready = False
        self.input = self.arg = 0
        self.echo: list[int] | None = None
        self._echo: list[int] | None = None
        self.double: list[int] | None = None  # the Understudy, src/chaos_understudy.c
        self._double: list[int] | None = None
        self._request = (0, 0)
        self._background: Color = None
        self.y = self.x = 0
        self._pending = ""
        self._utf8 = codecs.getincrementaldecoder("utf-8")(errors="replace")

    def feed(self, data: bytes) -> None:
        if data:
            self.ready = False
        # Incremental decode: a character split across PTY reads stays whole.
        text = self._pending + self._utf8.decode(data)
        self._pending = ""
        i = 0
        while i < len(text):
            ch = text[i]
            if ch == "\x1b":
                m = _CSI.match(text, i)
                if m:
                    self._csi(m.group(1), m.group(3))
                    i = m.end()
                    continue
                m = _OTHER_ESC.match(text, i)
                if m:
                    i = m.end()
                    continue
                if len(text) - i < 16:  # split sequence: keep for next feed
                    self._pending = text[i:]
                    return
                i += 1
                continue
            if ch == "\r":
                self.x = 0
            elif ch == "\n":
                self.y = min(ROWS - 1, self.y + 1)
            elif ch == "\b":
                self.x = max(0, self.x - 1)
            elif ch >= " ":
                if self.x >= COLS:
                    self.x = 0
                    self.y = min(ROWS - 1, self.y + 1)
                if self._item is None:
                    self.items.pop((self.x, self.y), None)
                else:
                    self.items[self.x, self.y] = self._item
                    self._item = None
                self.rows[self.y][self.x] = ch
                self.tiles[self.y][self.x] = self._tile
                self.colors[self.y][self.x] = self._color
                self.backgrounds[self.y][self.x] = self._background
                self.x += 1
            i += 1

    def _csi(self, params: str, final: str) -> None:
        private = params.startswith("?")
        nums = (
            [int(p) if p else 0 for p in params.lstrip("?").split(";")]
            if params
            else []
        )
        n = nums[0] if nums and nums[0] else 1
        if private:
            return
        if final == "z" and nums:  # win/tty/wintty.c, print_vt_code
            if nums[0] == 0:
                self._tile = nums[1] if len(nums) > 1 else -1
            elif nums[0] == 1:
                self._tile = None
            elif nums[0] == 6 and len(nums) == 2:
                self._item = nums[1]
            elif nums[0] == 3:
                self.echo, self._echo = self._echo, None
                self.double, self._double = self._double, None
                self.input, self.arg = self._request
                self._request = (0, 0)
                self.ready = True
            elif nums[0] == 5 and len(nums) == 6:
                self._echo = nums[1:]
            elif nums[0] == 7 and len(nums) == 12:
                self._double = nums[1:]
            elif nums[0] == 4 and len(nums) == 3:
                # The request and its inline sync can arrive in separate reads.
                self._request = (nums[1], nums[2])
        elif final == "m":
            self._sgr(nums or [0])
        elif final == "H" or final == "f":
            row = nums[0] if nums and nums[0] else 1
            col = nums[1] if len(nums) > 1 and nums[1] else 1
            self.y, self.x = min(ROWS, row) - 1, min(COLS, col) - 1
        elif final == "A":
            self.y = max(0, self.y - n)
        elif final == "B":
            self.y = min(ROWS - 1, self.y + n)
        elif final == "C":
            self.x = min(COLS - 1, self.x + n)
        elif final == "D":
            self.x = max(0, self.x - n)
        elif final in ("J", "K"):
            mode = nums[0] if nums else 0
            start, end = (0, ROWS) if final == "J" else (self.y, self.y + 1)
            for y in range(start, end):
                if (mode == 0 and y < self.y) or (mode == 1 and y > self.y):
                    continue
                left = self.x if mode == 0 and y == self.y else 0
                right = min(COLS, self.x + 1) if mode == 1 and y == self.y else COLS
                for x, row in list(self.items):
                    if row == y and left <= x < right:
                        del self.items[x, row]
                self.rows[y][left:right] = [" "] * (right - left)
                self.backgrounds[y][left:right] = [None] * (right - left)
                self.tiles[y][left:right] = [None] * (right - left)
                self.colors[y][left:right] = [None] * (right - left)

    def _sgr(self, values: list[int]) -> None:
        i = 0
        while i < len(values):
            value = values[i]
            if value in (0, 39):
                self._color = None
            elif 30 <= value <= 37:
                self._color = value - 30
            elif 90 <= value <= 97:
                self._color = value - 90 + 8
            if value in (0, 49):
                self._background = None
            elif 40 <= value <= 47:
                self._background = value - 40
            elif 100 <= value <= 107:
                self._background = value - 100 + 8
            elif value in (38, 48):
                # Skip extended foreground channels too: a channel value 44
                # is not a blue background escape.
                tail = values[i + 1 :]
                if len(tail) >= 2 and tail[0] == 5:
                    if value == 48:
                        self._background = tail[1]
                    i += 2
                elif len(tail) >= 4 and tail[0] == 2:
                    if value == 48:
                        self._background = tuple(tail[1:4])
                    i += 4
                else:
                    if value == 48:
                        self._background = None
                    break
            i += 1

    def line(self, y: int) -> str:
        return "".join(self.rows[y])

    def text(self) -> str:
        return "\n".join(self.line(y) for y in range(ROWS))


_STATUS = re.compile(
    r"Dlvl:(?P<dlvl>\d+).*?HP:(?P<hp>-?\d+)\((?P<hpmax>\d+)\).*?T:(?P<turn>\d+)"
)


def status(screen: Screen) -> dict[str, int | str | None] | None:
    """Public bottom-line status, or None while it is not drawn."""
    bottom = screen.line(ROWS - 1)
    m = _STATUS.search(bottom)
    if not m:
        return None
    hunger = next(
        (h for h in ("Fainting", "Fainted", "Weak", "Hungry") if h in bottom), None
    )
    return {
        "dlvl": int(m["dlvl"]),
        "hp": int(m["hp"]),
        "hp_max": int(m["hpmax"]),
        "turn": int(m["turn"]),
        "hunger": hunger,
    }
