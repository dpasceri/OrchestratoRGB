"""What a slave shows from the master's settings (orchestratorgb/link/follow.py): the same picture for
the same show time."""
import unittest

from orchestratorgb.link import follow


def settings(theme='ember', theme_at=100.0, brightness=1.0, warp=False, colour=(0, 0, 0)):
    return {'theme': theme, 'theme_at': theme_at, 'brightness': brightness, 'warp': warp, 'warp_colour': colour,
            'warp_turn': 0, 'version': '1.0.0'}


class PictureTests(unittest.TestCase):
    def test_the_same_show_time_gives_the_same_picture_and_time_moves_it(self):
        first = follow.picture(settings(), None, 5000.25, 180)
        self.assertEqual(first, follow.picture(settings(), None, 5000.25, 180))
        self.assertNotEqual(first, follow.picture(settings(), None, 5001.25, 180))
        self.assertNotEqual(first, follow.picture(settings('firefly'), None, 5000.25, 180))


if __name__ == '__main__':
    unittest.main()
