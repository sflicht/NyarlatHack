"""Read the real tile art with a small, deliberately non-consecutive TTY map."""

import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

from chaos import tiles


class AtlasTests(unittest.TestCase):
    def setUp(self) -> None:
        # The fast suite runs in a fresh checkout, before make generates files.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "win").symlink_to(tiles.ROOT / "win")
            (root / "include").mkdir()
            (root / "include/rm.h").symlink_to(tiles.ROOT / "include/rm.h")
            (root / "include/pm.h").write_text(
                "#define PM_LITTLE_DOG 0\n#define PM_BARD 1\n#define PM_JACKAL 2\n"
            )
            (root / "src").mkdir()
            (root / "src/tile.c").write_text(
                "short glyph2tile[] = { 0, 2, 3, 294, 295, 296, 297, 298, 299, };\n"
                "#define MAXMONTILE 4\n#define MAXOBJTILE 99\n"
                "400, /* appearance 4 ruby */\n401, /* appearance 8 ruby */\n"
                "402, /* appearance 6 bag */\n402, /* appearance 6 bag */\n"
                "404, /* appearance 6 whistle */\n405, /* appearance 6 flute */\n"
                "406, /* appearance 7 apple */\n407, /* appearance 7 corpse */\n"
                "408, /* appearance 14 statue */\n409, /* appearance 14 boulder */\n"
                "410, /* appearance 8 dark */\n411, /* appearance 8 black */\n"
                + "".join(
                    f"glyph2tile[i] = {n} + i - 1;\n" for n in range(300, 344, 11)
                )
            )
            with patch.object(tiles, "ROOT", root):
                self.png, self.ids = tiles.build_atlas()

    def test_visible_glyphs(self) -> None:
        t = self.ids
        self.assertEqual([t["t0"], t["t2"], t["t3"]], [t["pet"], t["hero"], t["hound"]])
        self.assertNotIn("t1", t)  # gap for a compiled-out monster
        self.assertFalse(any(f"t{i}" in t for i in range(5, 100)))  # object identities
        self.assertNotEqual(t["+"], t["t116"])  # book and closed door share '+'
        self.assertNotEqual(t["0"], t["t294"])  # iron ball vs warning
        self.assertNotEqual(t["t138"], t["t139"])  # fountain vs forge
        self.assertNotEqual(t["t140"], t["t157"])  # pool vs shallow water
        self.assertEqual(t["t121"], t["floor"])
        self.assertEqual(t["t125"], t["t129"])  # staircase and branch staircase
        self.assertNotEqual(t["t125"], t["down"])
        self.assertEqual(len({t[f"t{n}"] for n in range(300, 344)}), 44)
        self.assertEqual(len({t[f"t{n}"] for n in range(101, 112)}), 11)

    def test_object_appearances(self) -> None:
        t = self.ids
        self.assertEqual(t["t401"], t["!"])
        self.assertEqual(t["t402"], t["("])
        self.assertNotIn("t403", t)  # two kinds of bag share a public ID
        self.assertEqual(len({t[f"t{i}"] for i in range(400, 412) if i != 403}), 11)
        self.assertEqual(t["t409"], t["`"])

    def test_sprite_sheet(self) -> None:
        self.assertEqual(self.png[:8], b"\x89PNG\r\n\x1a\n")
        width, height = struct.unpack_from(">II", self.png, 16)
        self.assertEqual(width, 32 * 16)
        self.assertEqual(height % 16, 0)
        self.assertTrue(all(0 <= i < width * height // 256 for i in self.ids.values()))
        pixels = zlib.decompress(self.png.split(b"IDAT", 1)[1])
        self.assertEqual(len(pixels), (width + 1) * height)
        self.assertLess(max(pixels), 16)
        self.assertIn(b"tRNS" + b"\xff" * 12 + b"\x00", self.png)
