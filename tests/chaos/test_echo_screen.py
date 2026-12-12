"""The hunt cue is scoped to one input request, even across PTY splits."""

import unittest

from chaos.screen import Screen


class TestEcho(unittest.TestCase):
    def test_cue_lives_for_exactly_one_prompt(self):
        data = b"\x1b[5;25;3;2;95;1z\x1b[4;1;0z\x1b[3z"
        for cut in range(len(data) + 1):
            screen = Screen()
            screen.feed(data[:cut])
            screen.feed(data[cut:])
            self.assertEqual(screen.echo, [25, 3, 2, 95, 1])
            screen.feed(b"\x1b[4;6;110z\x1b[3z")
            self.assertEqual(screen.input, 6)
            self.assertIsNone(screen.echo)
