"""The deck's key pictures kept between starts (deck_icons.IconBank's cache)."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from orchestratorgb.devices.deck import deck_icons


def loop(drawn):
    """A two-frame loop that counts how often it is drawn."""
    def draw(t):
        drawn.append(t)
        return Image.new('RGB', (deck_icons.KEY, deck_icons.KEY), (int(200 * t) % 256, 30, 90))
    return 2 / deck_icons.HZ, draw


class IconCacheTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.drawn = []
        self.enterContext(patch.object(deck_icons.key_icons, 'load', lambda name: loop(self.drawn)))
        self.enterContext(patch.object(deck_icons.time, 'sleep', lambda s: None))

    def bank(self, cache=True):
        bank = deck_icons.IconBank(start=False, cache=self.folder if cache else None)
        bank._add('probe')
        return bank

    def test_a_loop_drawn_once_is_read_back_the_same(self):
        first = self.bank()
        self.assertEqual(len(self.drawn), 2)
        self.assertEqual([p.name for p in self.folder.iterdir()],
                         [f'probe-{deck_icons.fingerprint("probe")}.frames'])
        second = self.bank()
        self.assertEqual(len(self.drawn), 2)                    # not drawn again
        self.assertEqual(second.frames['probe'], first.frames['probe'])


if __name__ == '__main__':
    unittest.main()
