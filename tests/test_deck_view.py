"""The deck's stills for the case viewer (orchestratorgb/devices/deck/deck_view.py): what engine.Deck
hands the view, against a deck that remembers its keys as deck.Deck does, a
bank whose every frame is a plain colour of its own (so a still can be traced
to its icon, frame and look) and warp_keys stood in for the same way. A key's
still is known by what it shows standing, never per frame and never by a press.
Keys go through a real Controls with its shortcuts, monitor and screen saver
mocked (docs/DECK.md)."""
import base64
import functools
import io
import json
import time
import types
import unittest
import zlib
from unittest.mock import Mock, patch

from PIL import Image

from orchestratorgb.devices.deck import controls as controlsmod, deck_icons, deck_view, gauges, key_icons, warp_page
from orchestratorgb.engine import engine
from orchestratorgb.devices.deck.controls import Controls
from orchestratorgb.devices.deck.deck_icons import HZ, IconBank
from orchestratorgb.engine.state import State
from orchestratorgb.engine.telemetry import Telemetry
from tests.sample import LAUNCHERS

POSTERS = {'ember': 4.0, 'beads': 2.5, 'firefly': 0.0, 'monitor': 1.0,
           'screen_ember': 1.5, 'screen_beads': 1.5, 'screen_firefly': 1.5}
FRAMES = 40
ANSWER = {'revision', 'present', 'page', 'level', 'keys', 'names', 'dials'}


def setUpModule():
    # Every Controls starts the gauges' warm-up (gauges.Dashboard: a thread that draws the
    # screen's still layers ahead of the first frame), which these tests never look at; it
    # only loaded the cores they run on (here 15 Controls drew it 15 times over at once:
    # 4 s of processor time beside the file's own 5 s).
    patcher = patch.object(controlsmod, 'Dashboard', functools.partial(gauges.Dashboard, warm=False))
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


def controls(state):
    ctl = Controls(state, Telemetry(), launchers=LAUNCHERS)      # the gauges on the screen read it
    ctl.shortcuts = Mock()                  # key 3, 4 or 5 would open a real app,
    ctl.monitor = Mock(on=True)             # key 6 would black out the monitor,
    ctl.screensaver = Mock(on=False)        # key 7 would start the screen saver
    return ctl


def icon(name, i):
    """The fake bank's frame i of an icon: a colour naming both."""
    base = {'ember': (220, 60), 'beads': (60, 220), 'firefly': (120, 160), 'claude': (200, 200), 'chatgpt': (40, 90),
            'terminal': (90, 40), 'monitor': (170, 110), 'screen_ember': (240, 140), 'screen_beads': (140, 240),
            'screen_firefly': (100, 100)}[name]
    return base[0], base[1], 3 * i


def bank():
    icons = IconBank(start=False)
    names = key_icons.THEMES + key_icons.NAMES + key_icons.SCREENS + (key_icons.MONITOR,)
    icons.frames = {name: [zlib.compress(Image.new('RGB', (160, 160), icon(name, i)).tobytes()) for i in range(FRAMES)]
                    for name in names}
    icons.ready.set()
    return icons


def expected(name, asleep=False):
    """The colour a key's still must have: its poster frame, asleep as the deck shows it."""
    img = Image.new('RGB', (160, 160), icon(name, round(POSTERS.get(name, 0.0) * HZ) % FRAMES))
    return (deck_icons._asleep(img) if asleep else img).getpixel((80, 80))


def colour(still):
    img = Image.open(io.BytesIO(base64.b64decode(still)))
    return img.size, img.getpixel((40, 40))


class FakeKeys:
    """warp_keys stood in for: each call a picture in a colour of its own."""
    FROZEN_STEPS = 8

    def __init__(self):
        self.by_call = {}

    def _picture(self, *call):
        n = self.by_call.setdefault(call, len(self.by_call))
        return Image.new('RGB', (160, 160), ((40 + 37 * n) % 256, (90 + 71 * n) % 256, (150 + 113 * n) % 256))

    def call(self, still):
        """The call whose picture a still is (the nearest colour)."""
        got = colour(still)[1]
        return min(self.by_call, key=lambda call: sum(abs(a - b) for a, b in zip(got, self._picture(*call).getpixel((0, 0)))))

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


class FakeDeck:
    """deck.Deck as engine.Deck uses it."""

    def __init__(self):
        self.colours, self.pictures, self.screens = {}, [], 0

    def events(self, timeout):
        time.sleep(timeout)
        return ()

    def key_color(self, k, r, g, b, force=False):
        if not force and self.colours.get(k) == (r, g, b):
            return False
        self.colours[k] = (r, g, b)
        return True

    def key_jpeg(self, k, jpeg):
        self.pictures.append(k)
        self.colours.pop(k, None)

    def lcd_image(self, img):
        self.screens += 1

    def __getattr__(self, name):                # ping, brightness, firmware, close, ...
        return Mock()


class DeckViewTests(unittest.TestCase):
    KEYS = [(40, 80, 120)] * 12

    def setUp(self):
        self.now = [5000.0]
        self.keys = FakeKeys()
        for patcher in (patch.object(time, 'monotonic', lambda: self.now[0]),
                        patch.object(warp_page, 'warp_keys', self.keys),
                        patch.dict(key_icons.POSTER_S, POSTERS, clear=True),
                        patch('builtins.print')):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.state = State(None)
        self.state.controls({'scene': 'ember'})
        self.ctl = controls(self.state)
        self.fake = FakeDeck()
        self.view = deck_view.DeckView()
        self.made = []
        real = self.view._make
        self.view._make = lambda owner, identity: self.made.append(identity) or real(owner, identity)
        with patch.object(engine.deckmod, 'Deck', return_value=self.fake):
            self.deck = engine.Deck(self.ctl, bank(), None, self.view)
        self.addCleanup(self.deck.close, restore=False)

    def send(self, t=0.5 / HZ, k=1.0, wait=0.0, keys=None):
        self.now[0] += wait
        view = self.state.view()
        self.deck.send((keys or self.KEYS, k, view, view['scene'], t))

    def stand(self, **kw):
        """Passes until the look has stood, then the answer: a few with the clock
        standing (a page flip rolls in over four), then STAND_S later a few more
        (new stills are made a few a pass)."""
        for _ in range(6):
            self.send(**kw)
        self.now[0] += deck_view.STAND_S
        for _ in range(6):
            self.send(**kw)
        return self.view.answer()

    def press(self, *keys):
        for key in keys:
            self.ctl.on_event(('key', key, True))
            self.ctl.on_event(('key', key, False))

    def test_the_main_page_shows_its_nine_pictures_once_they_have_stood_half_a_second(self):
        self.assertFalse(self.view.answer()['present'])                 # open, nothing stood yet
        self.send()
        self.send(wait=deck_view.STAND_S - 0.01)
        self.assertEqual(self.view.answer(), deck_view.ABSENT)
        answer = self.stand()
        self.assertEqual((answer['present'], answer['page'], answer['level']), (True, 'main', 1.0))
        self.assertEqual([k for k, still in enumerate(answer['keys']) if still], [0, 3, 4, 5, 6, 7, 8, 9, 10, 11])
        for key, (name, asleep) in {9: ('ember', False), 10: ('beads', True), 11: ('firefly', True),
                                    3: ('claude', False), 4: ('terminal', False), 5: ('chatgpt', False),
                                    6: ('monitor', False), 7: ('screen_ember', True)}.items():
            size, got = colour(answer['keys'][key])
            self.assertEqual(size, (deck_view.STILL_PX, deck_view.STILL_PX))
            self.assertLessEqual(max(abs(a - b) for a, b in zip(got, expected(name, asleep))), 3, (key, name, got))
        self.assertEqual(self.keys.call(answer['keys'][8]), ('door', None, 0.0))      # asleep, its blades a blur
        self.assertEqual(self.view.summary(), {'revision': answer['revision'], 'page': 'main'})

    def test_no_still_per_animation_frame_brightness_or_press(self):
        first = self.stand()
        made = len(self.made)
        for i in range(2 * FRAMES):                                     # every loop frame goes by
            self.send(t=i / HZ, wait=0.02)
        self.assertEqual(self.view.answer(), first)
        for i in (1, 7, 23, 39, 55):                                    # and frames held long enough to count
            self.assertEqual(self.stand(t=i / HZ), first)
        self.press(9, 3, 4, 5, 6, 7)                                    # squeezes and flashes on the deck
        for i in range(30):
            self.send(t=i / HZ, wait=0.02)
        self.ctl.shortcuts.press.assert_called()
        self.assertEqual(self.view.answer(), first)
        dimmer = self.stand(k=0.4)                                      # the brightness knob
        self.assertEqual(dimmer['keys'], first['keys'])                 # the same stills, byte for byte
        self.assertEqual(dimmer['level'], 0.4)
        self.assertNotEqual(dimmer['revision'], first['revision'])
        self.state.lighting({'deck-keys': {'mode': 'scene', 'brightness_percent': 50}})
        self.assertEqual(self.stand(k=0.4)['level'], 0.2)               # the keys' own brightness too
        self.assertEqual(len(self.made), made)                          # not one new still

    def test_nothing_about_presses_is_exposed(self):
        self.stand()
        self.press(9, 10, 3, 6, 7)
        self.stand()
        self.deck.send_lcd((1.0, lambda p: (90, 30, 200), 1.0, self.state.view(), 'beads'))
        answer, summary, screen = self.view.answer(), self.view.summary(), self.view.screen()
        self.assertEqual(set(answer), ANSWER)
        self.assertEqual(set(summary), {'revision', 'page'})
        self.assertEqual(set(screen), {'revision', 'jpeg', 'width', 'height'})
        for value in (answer, summary, screen):
            self.assertNotIn('press', json.dumps(value).lower())
        # a press alone changes nothing at all: the same answer, byte for byte
        before = json.dumps(self.view.answer())
        self.press(4, 10, 6)                                            # 10 is the chosen theme already
        for i in range(40):
            self.send(t=i / HZ, wait=0.02)
        self.assertEqual(json.dumps(self.view.answer()), before)


if __name__ == '__main__':
    unittest.main()
