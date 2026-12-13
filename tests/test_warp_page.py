"""The deck's Time Warp page (orchestratorgb/devices/deck/warp_page.py, warp_menu.py): each key chooses what
the layout says and only Back closes, and through a real Controls (its shortcuts,
monitor and screen saver mocked, as docs/DECK.md asks) key 8 opens it, no key on it does
its own job (none reaches the launchers, the monitor or the screen saver), the dials
work on it and nothing of it is kept but in memory. FakeKeys and FakeDeck stand in for
the page's pictures (warp_keys.py) and for deck.Deck, for the tests that send the page
to a deck."""
from collections import Counter
import functools
import time
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from orchestratorgb.devices.deck import controls as controlsmod, gauges
from orchestratorgb.devices.deck import warp_menu
from orchestratorgb.devices.deck.controls import Controls
from orchestratorgb.engine.state import State
from orchestratorgb.devices.deck.warp_page import Warp
from tests.sample import LAUNCHERS

COLORS = {key: rgb for key, (_, rgb) in warp_menu.COLORS.items()}


def setUpModule():
    # Every Controls starts the gauges' warm-up (gauges.Dashboard: a thread that draws the
    # screen's still layers ahead of the first frame), which these tests never look at; it
    # only loaded the cores they run on (here 31 Controls drew it 31 times over at once:
    # 18 s of processor time beside the file's own 3.5 s).
    patcher = patch.object(controlsmod, 'Dashboard', functools.partial(gauges.Dashboard, warm=False))
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


def controls(state=None):
    ctl = Controls(state or State(None), Mock(), launchers=LAUNCHERS)
    ctl.shortcuts = Mock()                  # key 3, 4 or 5 would open a real app,
    ctl.monitor = Mock(on=True)             # key 6 would black out the monitor,
    ctl.screensaver = Mock(on=False)        # key 7 would start the screen saver
    return ctl


class WarpTests(unittest.TestCase):

    def test_each_key_chooses_what_the_layout_says_and_only_back_closes(self):
        warp = Warp().opened()
        self.assertEqual((warp.page, warp.choice), (True, None))
        for key, rgb in COLORS.items():
            warp = warp.press(key, 1.0)
            self.assertEqual((warp.page, warp.choice), (True, ('color', rgb)))
        warp = warp.press(warp_menu.THEME, 2.0)
        self.assertEqual(warp.choice, ('theme', 1))
        again = warp.press(warp_menu.THEME, 3.0)
        self.assertEqual(again.choice, ('theme', 2))         # a new choice: a new picture
        self.assertNotEqual(again.choice, warp.choice)
        warp = again.press(warp_menu.OFF, 4.0)
        self.assertEqual((warp.page, warp.choice), (True, None))
        closed = warp.press(warp_menu.BACK, 5.0)
        self.assertEqual((closed.page, closed.choice), (False, None))
        self.assertEqual(warp.page, True)                    # a value is never changed, only replaced
        self.assertEqual(dict(closed.pressed)[warp_menu.BACK], 5.0)


class ControlsTests(unittest.TestCase):
    def setUp(self):
        self.state = State(None)
        self.ctl = controls(self.state)

    def key(self, k, down=True):
        self.ctl.on_event(('key', k, down))

    def test_key_8_opens_the_page_and_back_closes_it(self):
        self.assertEqual((self.ctl.warp.page, self.ctl.warp.choice), (False, None))     # off after a start
        with patch('builtins.print'):
            self.key(8)
            self.assertTrue(self.ctl.warp.page)
            self.assertIn(8, self.ctl.pressed)               # the door's own squeeze
            self.key(0)
            self.key(8)                                      # purple, not the door again
            self.assertTrue(self.ctl.warp.page)              # choosing never closes it
            self.assertEqual(self.ctl.warp.choice, ('color', COLORS[8]))
            self.key(1)
        self.assertFalse(self.ctl.warp.page)
        self.assertEqual(self.ctl.warp.choice, ('color', COLORS[8]))     # Back changes nothing else

    def test_on_the_page_no_key_does_its_own_job(self):
        self.state.controls({'scene': 'beads'})
        with patch('builtins.print'):
            self.key(8)
            for k in (3, 4, 5, 6, 7, 9, 10, 11, 0, 2):
                self.key(k)
                self.key(k, False)
        self.ctl.shortcuts.press.assert_not_called()
        self.ctl.monitor.press.assert_not_called()
        self.ctl.screensaver.press.assert_not_called()
        self.assertEqual(self.state.snapshot()['scene'], 'beads')        # 10 chose a colour, and opened no page
        self.assertTrue(self.ctl.warp.page)
        for k in (3, 4, 5, 6, 7, 9, 10, 11):
            self.assertNotIn(k, self.ctl.pressed)            # their squeeze belongs to the page
        self.assertEqual(set(self.ctl.warp.pressed), {3, 4, 5, 6, 7, 9, 10, 11, 0, 2})
        self.key(1)
        with patch('builtins.print'):
            self.key(4)                                      # the main page again: the terminal key
            self.key(controlsmod.THEMES_KEY)                 # and the theme key, which opens its page
        self.ctl.shortcuts.press.assert_called_once_with(4)
        self.assertTrue(self.ctl.picker.page)
        self.assertEqual(self.state.snapshot()['scene'], 'beads')

    def test_the_choices_follow_the_layout(self):
        said = []
        with patch('builtins.print', side_effect=lambda *a, **k: said.append(a[0])):
            self.key(8)
            for k, want in ((0, ('color', (255, 0, 0))), (3, ('color', COLORS[3])), (4, None),
                            (7, ('theme', 1)), (7, ('theme', 2)), (10, ('color', COLORS[10])), (4, None)):
                self.key(k)
                self.assertEqual(self.ctl.warp.choice, want, k)
            self.key(4)                                      # off again: nothing new, nothing said
        self.assertEqual(said, ['deck: time warp -> red', 'deck: time warp -> orange', 'deck: time warp -> off',
                                "deck: time warp -> the theme's picture", "deck: time warp -> the theme's picture",
                                'deck: time warp -> cyan', 'deck: time warp -> off'])

    def test_the_dials_work_on_the_page(self):
        """The page open, Time Warp off: both dials do what they always did."""
        self.state.controls({'brightness_percent': 60})
        self.key(8)
        self.ctl.on_event(('rotate', 0, 5))
        self.assertEqual(self.state.snapshot()['brightness_percent'], 70)
        self.ctl.on_event(('rotate', 1, -5))
        self.assertEqual(self.state.snapshot()['fan_percent'], 40)
        self.ctl.on_event(('enc', 0, True))
        self.assertEqual(self.state.snapshot()['brightness_percent'], 100)
        self.ctl.on_event(('enc', 1, True))
        self.assertEqual(self.state.snapshot()['fan_percent'], 50)
        self.assertTrue(self.ctl.warp.page)

    def test_nothing_is_kept_anywhere_but_in_memory(self):
        with patch('builtins.print'):
            self.key(8)
            self.key(0)
        self.assertNotIn('warp', str(self.state.snapshot()))
        fresh = controls(self.state)                         # the app restarted
        self.assertEqual((fresh.warp.page, fresh.warp.choice), (False, None))


class FakeKeys:
    """warp_keys stood in for: each call gives a key-sized picture in a colour of
    its own (kept per call), so a picture can be traced back to its call."""
    FROZEN_STEPS = 8
    SIZE = 160

    def __init__(self):
        self.by_call, self.by_colour, self.calls = {}, {}, Counter()

    def _picture(self, *call):
        self.calls[call] += 1
        colour = self.by_call.get(call)
        if colour is None:
            n = len(self.by_call)
            colour = self.by_call[call] = (40 + n % 200, 40 + n // 200 % 200, 77)
            self.by_colour[colour] = call
        return Image.new('RGB', (160, 160), colour)

    def door(self, light=None, frozen=0.0):
        return self._picture('door', light, frozen)

    def back(self):
        return self._picture('back')

    def off(self, chosen):
        return self._picture('off', chosen)

    def swatch(self, rgb, chosen):
        return self._picture('swatch', tuple(rgb), chosen)

    def theme(self, scene, chosen):
        return self._picture('theme', scene, chosen)

    def warm(self):
        pass

    def tag(self, img):
        """What _jpeg makes of a picture here: (its call, squeezed?)."""
        return self.by_colour.get(img.getpixel((80, 80))), img.getpixel((0, 0)) == (0, 0, 0)


def icon(scene, i):
    """The fake bank's frame i of a scene's key picture: its centre pixel names both."""
    return {'ember': (200, i, 0), 'beads': (i, 200, 0), 'firefly': (0, i, 200)}.get(scene, (i, i, i))


class FakeDeck:
    """deck.Deck as engine.Deck uses it: a key's colour goes only when it changed
    (or is forced), and a picture makes the next fill go (key_jpeg)."""

    def __init__(self):
        self.colours, self.calls = {}, []

    def events(self, timeout):
        time.sleep(timeout)
        return ()

    def key_color(self, k, r, g, b, force=False):
        if not force and self.colours.get(k) == (r, g, b):
            return False
        self.colours[k] = (r, g, b)
        self.calls.append(('heal' if force else 'color', k, (r, g, b)))     # heal: engine.KEY_HEAL_S
        return True

    def key_jpeg(self, k, jpeg):
        self.calls.append(('picture', k, jpeg))
        self.colours.pop(k, None)

    def __getattr__(self, name):                # ping, brightness, firmware, close, ...
        return Mock()


if __name__ == '__main__':
    unittest.main()
