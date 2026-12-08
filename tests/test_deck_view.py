"""The deck's stills for the case viewer (ledlab/deck_view.py): what engine.Deck
hands the view, against a deck that remembers its keys as deck.Deck does, a
bank whose every frame is a plain colour of its own (so a still can be traced
to its icon, frame and look) and warp_keys stood in for the same way. Keys go
through a real Controls with its shortcuts, monitor and screen saver mocked
(AGENTS.md); engine.run() runs with timewarp.Link faked."""
import base64
import contextlib
import functools
import io
import json
import time
import types
import unittest
import zlib
from unittest.mock import Mock, patch

from PIL import Image

from ledlab import controls as controlsmod, deck_icons, deck_view, engine, gauges, key_icons, warp_menu, warp_page
from ledlab.controls import Controls
from ledlab.deck_icons import HZ, IconBank
from ledlab.state import State
from ledlab.telemetry import Telemetry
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
    # The warm-up itself is tested in test_fan_dial.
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

    def test_a_theme_change_waits_and_then_changes_its_keys_alone(self):
        before = self.stand()
        self.press(10)
        self.send(wait=0.1)
        self.send(wait=deck_view.STAND_S - 0.2)
        self.assertEqual(self.view.answer(), before)                    # still igniting
        after = self.stand()
        self.assertEqual([k for k in range(12) if after['keys'][k] != before['keys'][k]], [0, 7, 9, 10])   # 0: the number pad key, in the theme's family
        self.assertLessEqual(max(abs(a - b) for a, b in zip(colour(after['keys'][10])[1], expected('beads'))), 3)
        self.assertLessEqual(max(abs(a - b) for a, b in zip(colour(after['keys'][9])[1], expected('ember', True))), 3)
        self.assertLessEqual(max(abs(a - b) for a, b in zip(colour(after['keys'][7])[1], expected('screen_beads', True))), 3)

    def test_quick_changes_make_one_change(self):
        before = self.stand()
        published = []
        real = self.view._publish
        self.view._publish = lambda: published.append(1) or real()
        self.press(10)
        self.send(wait=0.2)
        self.press(11)
        self.send(wait=0.2)
        self.press(9)                                                   # back where it was
        self.send(wait=0.2)
        self.assertEqual(published, [])
        self.assertEqual(self.stand(), before)
        for passing in (('icon', 'beads', False), ('icon', 'firefly', False), ('icon', 'screen_firefly', True)):
            self.assertNotIn(passing, self.made)                        # never stood: never made

    def test_the_toggles_and_the_door_follow_what_they_show(self):
        before = self.stand()
        self.ctl.screensaver.on, self.ctl.monitor.on = True, False
        after = self.stand()
        self.assertEqual([k for k in range(12) if after['keys'][k] != before['keys'][k]], [6, 7])
        self.assertLessEqual(max(abs(a - b) for a, b in zip(colour(after['keys'][7])[1], expected('screen_ember'))), 3)
        self.assertLessEqual(max(abs(a - b) for a, b in zip(colour(after['keys'][6])[1], expected('monitor', True))), 3)
        self.press(8, 0, 1)                                             # red, back to the main page
        door = self.stand()['keys'][8]
        self.assertEqual(self.keys.call(door), ('door', (255, 0, 0), 1.0))   # lit, its blades standing

    def test_the_time_warp_page_gives_all_twelve(self):
        self.stand()
        self.press(8)
        answer = self.stand()
        self.assertEqual(answer['page'], 'time-warp')
        calls = {k: self.keys.call(still) for k, still in enumerate(answer['keys'])}
        want = {warp_menu.BACK: ('back',), warp_menu.OFF: ('off', True), warp_menu.THEME: ('theme', 'ember', False)}
        want.update({key: ('swatch', rgb, False) for key, (_, rgb) in warp_menu.COLORS.items()})
        self.assertEqual(calls, want)
        self.press(0)                                                   # red: its key and Off change
        chosen = self.stand()
        self.assertEqual([k for k in range(12) if chosen['keys'][k] != answer['keys'][k]], [0, 4])
        self.press(1)
        self.assertEqual(self.stand()['page'], 'main')

    def test_an_override_drops_the_main_pages_pictures_and_not_the_time_warp_pages(self):
        self.stand()
        self.state.lighting({'deck-keys': {'mode': 'solid', 'color': [0, 0, 255]}})
        blue = [(0, 0, 255)] * 12
        answer = self.stand(keys=blue)
        self.assertEqual((answer['present'], answer['keys']), (True, [None] * 12))
        self.press(8)
        self.assertEqual(sum(1 for still in self.stand(keys=blue)['keys'] if still), 12)

    def test_new_stills_come_a_few_a_pass_and_go_out_together(self):
        self.stand()
        self.press(8)
        for _ in range(6):                                              # the page rolls in
            self.send()
        self.now[0] += deck_view.STAND_S
        counts, answers = [], []
        for _ in range(6):
            before = len(self.made)
            self.send()
            counts.append(len(self.made) - before)
            answers.append(self.view.answer()['page'])
        self.assertEqual(counts, [3, 3, 3, 3, 0, 0])
        self.assertEqual(answers, ['main', 'main', 'main', 'time-warp', 'time-warp', 'time-warp'])
        self.press(1, 8)                                                # the same page again: from the cache
        made = len(self.made)
        self.stand()
        self.press(1)
        self.stand()
        self.assertEqual(len(self.made), made)

    def test_a_broken_picture_leaves_its_key_to_its_colour(self):
        with patch.object(self.deck.shortcut_icons, 'still', side_effect=RuntimeError('boom')), \
                patch('traceback.print_exc'):
            answer = self.stand()
        self.assertEqual([k for k, still in enumerate(answer['keys']) if not still], [1, 2, 3, 4, 5])
        self.assertTrue(answer['present'])

    def test_a_failing_view_never_takes_the_deck_down(self):
        calls = []
        with patch.object(self.view, '_publish', side_effect=lambda: calls.append(1) or 1 / 0), \
                patch('traceback.print_exc'):
            self.stand()                                                # Deck.send raised nothing
            self.stand(k=0.5)
        self.assertEqual(len(calls), 2, 'Told once per look, not every pass')
        self.assertEqual(self.view.answer(), deck_view.ABSENT)
        self.assertTrue(self.stand()['present'])                        # and it goes on once it works

    def test_no_deck_is_present_false_and_nothing_is_made(self):
        fresh = deck_view.DeckView()
        self.assertEqual(fresh.answer(), deck_view.ABSENT)
        self.assertEqual(fresh.answer()['keys'], [None] * 12)
        self.assertEqual(fresh.summary(), {'revision': deck_view.ABSENT['revision'], 'page': None})
        self.assertEqual(fresh.screen(), deck_view.NO_SCREEN)
        self.stand()
        self.deck.send_lcd((1.0, lambda p: (90, 30, 200), 1.0, self.state.view(), 'ember'))
        self.assertIsNotNone(self.view.screen()['jpeg'])
        self.deck.close(restore=False)                                  # dropped, unplugged or stopping
        self.assertEqual(self.view.answer(), deck_view.ABSENT)
        self.assertEqual(self.view.screen(), deck_view.NO_SCREEN)
        self.assertIsNone(self.view.lcd)

    def test_the_screen_still_is_made_only_when_asked_and_at_most_once_a_second(self):
        encoded = []
        real = deck_view._jpeg
        with patch.object(deck_view, '_jpeg', lambda img, q: encoded.append(img.size) or real(img, q)):
            for i in range(20):                                         # a second of the screen
                self.deck.send_lcd((i / 18, lambda p: (90, 30, 200), 1.0, self.state.view(), 'ember'))
            self.assertEqual(encoded, [])                               # nobody asked
            first = self.view.screen()
            self.assertEqual(encoded, [(deck_view.SCREEN_W, deck_view.SCREEN_H)])
            self.now[0] += 0.9
            self.deck.send_lcd((2.0, lambda p: (10, 200, 30), 1.0, self.state.view(), 'ember'))
            self.assertIs(self.view.screen(), first)                    # within the second: the same one
            self.now[0] += 0.1
            second = self.view.screen()
        self.assertEqual(len(encoded), 2)
        self.assertNotEqual(second['revision'], first['revision'])
        img = Image.open(io.BytesIO(base64.b64decode(second['jpeg'])))
        self.assertEqual((img.size, second['width'], second['height']), ((240, 128), 240, 128))

    def test_the_names_and_the_knobs_go_with_the_pictures(self):
        from ledlab.controls import remote_names
        answer = self.stand()
        self.assertEqual(answer['names'], list(remote_names('main')))
        self.assertEqual(answer['dials'], {'left': {'sets': 'brightness', 'value': '100 %'}, 'right': {'sets': 'fans', 'value': '50 %'}})
        self.state.controls({'brightness_percent': 40, 'fan_percent': 70})
        self.assertEqual(self.stand(k=0.4)['dials'], {'left': {'sets': 'brightness', 'value': '40 %'}, 'right': {'sets': 'fans', 'value': '70 %'}})
        self.press(8, 0)                                                # the page, red: Time Warp on
        answer = self.stand(k=0.4)
        self.assertEqual(answer['names'], list(remote_names('time-warp')))
        self.assertEqual(answer['dials']['left'], {'sets': 'blades', 'value': 'standing still'})
        self.assertEqual(answer['dials']['right'], {'sets': 'fans', 'value': '70 %'})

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


class StateTests(unittest.TestCase):
    def test_state_names_the_stills_revision_and_page(self):
        telemetry = Telemetry()
        self.assertEqual(telemetry.snapshot()['deck'], {'revision': deck_view.ABSENT['revision'], 'page': None})


class RunTests(unittest.TestCase):
    def test_run_hands_the_deck_the_telemetrys_view(self):
        """engine.run() with every device faked, timewarp.Link too, and Controls mocked as
        AGENTS.md asks."""
        openers, made = {}, []

        class Device:
            def __init__(self, name, opener=None):
                self.name, self.opening, self.reason = name, None, None
                self.client, self.connections = None, 0
                openers[name] = opener

            def poll(self, now, wanted=True):
                return False

            def healthy(self):
                return False

            def close(self, restore):
                pass

        class Stop:
            def is_set(self):
                return True

            def wait(self, delay):
                return True

        real = engine.controlsmod.Controls

        def mocked(state, telemetry):
            ctl = real(state, telemetry)
            ctl.shortcuts, ctl.monitor, ctl.screensaver = Mock(), Mock(on=False), Mock(on=False)
            made.append(ctl)
            return ctl
        telemetry = Telemetry()
        with patch.object(engine, 'Peripheral', Device), patch.object(engine, 'Hub', lambda: Device('fans')), \
                patch.object(engine.deck_icons, 'IconBank', lambda: 'bank'), patch.object(engine.timewarp, 'Link'), \
                patch.object(engine.controlsmod, 'Controls', mocked), contextlib.redirect_stdout(io.StringIO()):
            engine.run(State(None), telemetry, Stop())
            with patch.object(engine, 'Deck', lambda *args: args):
                ctl, icons, screens, view, presses = openers['deck']()
        self.assertIs(view, telemetry.deck)
        self.assertIsNone(presses)                                      # run() was handed none
        self.assertEqual((ctl, icons), (made[0], 'bank'))


if __name__ == '__main__':
    unittest.main()
