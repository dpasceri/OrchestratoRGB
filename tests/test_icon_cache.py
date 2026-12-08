"""The deck's key pictures kept between starts (deck_icons.IconBank's cache)."""
import io
import contextlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from ledlab import deck_icons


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

    def test_a_bank_built_by_hand_keeps_nothing(self):
        self.assertIsNone(deck_icons.IconBank(start=False).cache)
        self.bank(cache=False)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_a_change_draws_it_again_and_drops_the_old_one(self):
        self.bank()
        with patch.object(deck_icons, 'fingerprint', lambda name: 'f' * 32):
            again = self.bank()
        self.assertEqual(len(self.drawn), 4)
        self.assertEqual([p.name for p in self.folder.iterdir()], [f'probe-{"f" * 32}.frames'])
        self.assertEqual(len(again.frames['probe']), 2)

    def test_a_damaged_file_is_drawn_again(self):
        first = self.bank()
        kept = next(self.folder.iterdir())
        data = bytearray(kept.read_bytes())
        data[40] ^= 1
        kept.write_bytes(bytes(data))
        second = self.bank()
        self.assertEqual(len(self.drawn), 4)
        self.assertEqual(second.frames['probe'], first.frames['probe'])
        self.assertEqual(self.bank().frames['probe'], first.frames['probe'])
        self.assertEqual(len(self.drawn), 4)                    # the redrawn one was kept

    def test_a_folder_it_cannot_write_still_gives_the_pictures(self):
        self.folder.chmod(0o500)
        self.addCleanup(self.folder.chmod, 0o700)
        with contextlib.redirect_stdout(io.StringIO()) as said:
            bank = self.bank()
        self.assertEqual(len(bank.frames['probe']), 2)
        self.assertIn('could not keep', said.getvalue())

    def test_the_fingerprint_follows_the_icon_sources_and_fonts(self):
        self.assertEqual(deck_icons.fingerprint('terminal'), deck_icons.fingerprint('terminal'))
        files = deck_icons._sources('ledlab.key_icons.monitor')
        self.assertEqual({Path(f).name for f in files}, {'__init__.py', '_screen.py', 'monitor.py'})
        self.assertIn('linkmap.py', {Path(f).name for f in deck_icons._sources('ledlab.key_icons.beads')})
        for path in deck_icons._sources('ledlab.key_icons.terminal'):
            if path.endswith('terminal.py'):
                self.assertTrue(any(f.endswith('.ttf') for f in deck_icons._source(path)[1]))


if __name__ == '__main__':
    unittest.main()
