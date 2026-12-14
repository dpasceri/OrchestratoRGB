"""Firefly's wallpaper for the deck's glass (orchestratorgb/themes/firefly/deck_wallpaper.py), held
to what that file's top says: tests/wallpaper_art.py has the checks, and this file names
the theme. Whoever redraws that wallpaper changes that one file and runs this test."""
import unittest

from tests import wallpaper_art


class FireflyWallpaperTests(wallpaper_art.Held, unittest.TestCase):
    THEME = 'firefly'
    ROOM = True         # written on the room: it reads the room's table and its theme's field.py


if __name__ == '__main__':
    unittest.main()
