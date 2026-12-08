"""The deck's Time Warp page (ledlab/warp_page.py, warp_menu.py): what each key
does through a real Controls (its shortcuts, monitor and screen saver mocked,
as AGENTS.md asks), the left dial's two jobs (the brightness, or the blades'
way while Time Warp is on) and the brightness that goes with them, and what
engine.Deck.send puts on the keys, against a deck that remembers its keys the
way deck.Deck does. The page's pictures
(warp_keys.py) are stood in for by plain ones each call colours its own way, so
a test can tell which call made a key's picture; the real ones are only held
to their size and mode."""
from collections import Counter
import functools
from pathlib import Path
import tempfile
import time
import unittest
import zlib
from unittest.mock import Mock, patch

from PIL import Image

from ledlab import controls as controlsmod, gauges
from ledlab import engine, fanhold, key_icons, timewarp, warp_keys, warp_menu, warp_page
from ledlab.controls import FAN_DEFAULT, Controls
from ledlab.deck_icons import HZ, PRESS_S, IconBank
from ledlab.state import State
from ledlab.warp_page import FLIP_KEYS, LET_GO_S, MOST, SETTLE_S, STEP_CLICKS, TURNS, Warp
from tests.sample import LAUNCHERS

COLORS = {key: rgb for key, (_, rgb) in warp_menu.COLORS.items()}


def setUpModule():
    # Every Controls starts the gauges' warm-up (gauges.Dashboard: a thread that draws the
    # screen's still layers ahead of the first frame), which these tests never look at; it
    # only loaded the cores they run on (here 31 Controls drew it 31 times over at once:
    # 18 s of processor time beside the file's own 3.5 s).
    # The warm-up itself is tested in test_fan_dial.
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
    def test_the_layout_has_its_three_keys_down_the_middle_and_the_colours_round_them(self):
        self.assertEqual(warp_menu.KEY, 8)
        self.assertEqual((warp_menu.BACK, warp_menu.OFF, warp_menu.THEME), (1, 4, 7))     # down the middle
        self.assertEqual(sorted(warp_menu.COLORS), [0, 2, 3, 5, 6, 8, 9, 10, 11])          # the U round them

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

    def test_the_doors_blades_settle_and_let_go_from_where_they_are(self):
        warp = Warp()
        self.assertEqual(warp.frozen(100.0), 0.0)
        on = warp.opened().press(0, 10.0)
        self.assertAlmostEqual(on.frozen(10.0 + SETTLE_S / 2), 0.5)
        self.assertAlmostEqual(on.frozen(10.0 + SETTLE_S), 1.0)
        self.assertEqual(on.frozen(11.0), 1.0)
        self.assertEqual(on.press(9, 10.2).since, 10.0)      # colour to colour: they stay as they are
        off = on.press(warp_menu.OFF, 20.0)
        self.assertAlmostEqual(off.frozen(20.0 + LET_GO_S / 2), 0.5)
        self.assertAlmostEqual(off.frozen(20.0 + LET_GO_S), 0.0)
        self.assertEqual(off.frozen(21.0), 0.0)
        back = off.press(3, 20.0 + LET_GO_S / 4)             # on again while letting go: from 0.75
        self.assertAlmostEqual(back.frozen(20.0 + LET_GO_S / 4), 0.75)
        self.assertAlmostEqual(back.frozen(20.0 + LET_GO_S / 4 + SETTLE_S / 4), 1.0)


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
        self.assertEqual(self.state.snapshot()['scene'], 'beads')        # 9 and 11 chose colours only
        self.assertTrue(self.ctl.warp.page)
        for k in (3, 4, 5, 6, 7, 9, 10, 11):
            self.assertNotIn(k, self.ctl.pressed)            # their squeeze belongs to the page
        self.assertEqual(set(self.ctl.warp.pressed), {3, 4, 5, 6, 7, 9, 10, 11, 0, 2})
        self.key(1)
        with patch('builtins.print'):
            self.key(4)                                      # the main page again: the terminal key
            self.key(11)
        self.ctl.shortcuts.press.assert_called_once_with(4)
        self.assertEqual(self.state.snapshot()['scene'], 'firefly')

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


class DialPlacesTests(unittest.TestCase):
    """The left dial's seven places as Warp keeps them (Warp.turned, stood,
    setting), and the brightness that goes with Time Warp (Warp.brightness)."""

    def on(self):
        return Warp().opened().press(0, 1.0)            # red: Time Warp on

    def test_seven_places_counterclockwise_fast_to_clockwise_fast(self):
        self.assertEqual((len(TURNS), MOST), (7, 3))
        self.assertEqual(TURNS, ((timewarp.COUNTER, timewarp.FAST, False), (timewarp.COUNTER, timewarp.MEDIUM, False),
                                 (timewarp.COUNTER, timewarp.SLOW, False), fanhold.FROZEN,
                                 (timewarp.CLOCKWISE, timewarp.SLOW, False), (timewarp.CLOCKWISE, timewarp.MEDIUM, False),
                                 (timewarp.CLOCKWISE, timewarp.FAST, False)))
        self.assertTrue(all(timewarp.valid(t) and not t[2] for t in TURNS))     # single blades only
        self.assertEqual(Warp().setting, fanhold.FROZEN)    # standing still

    def test_a_place_is_five_clicks_either_way(self):
        self.assertEqual(STEP_CLICKS, 5)
        warp = self.on()
        for n in range(1, 5):
            warp = warp.turned(1)
            self.assertEqual((warp.turn, warp.clicks), (0, n))      # not yet: four clicks are nothing
        warp = warp.turned(1)
        self.assertEqual((warp.turn, warp.clicks, warp.setting), (1, 0, TURNS[4]))   # clockwise slow
        warp = warp.turned(-4)
        self.assertEqual((warp.turn, warp.clicks), (1, -4))         # turning back: not yet either
        warp = warp.turned(-1)
        self.assertEqual(warp.turn, 0)
        warp = warp.turned(-5).turned(-5)
        self.assertEqual((warp.turn, warp.setting), (-2, TURNS[1]))     # counterclockwise medium

    def test_clicks_left_over_wait_for_the_next_place(self):
        warp = self.on().turned(7)                      # one event of several clicks: a quick turn
        self.assertEqual((warp.turn, warp.clicks), (1, 2))
        self.assertEqual(warp.turned(3).turn, 2)
        self.assertEqual(warp.turned(-2).turned(-5).turn, 0)    # back: the two first, then a place
        warp = self.on().turned(-13)
        self.assertEqual((warp.turn, warp.clicks), (-2, -3))

    def test_the_ends_stop_and_a_turn_past_them_is_lost(self):
        warp = self.on().turned(5 * 3 + 2)
        self.assertEqual((warp.turn, warp.clicks, warp.setting), (3, 0, TURNS[6]))      # clockwise fast
        warp = warp.turned(40)                          # a whole turn more: still there, nothing saved up
        self.assertEqual((warp.turn, warp.clicks), (3, 0))
        self.assertEqual(warp.turned(-4).turn, 3)
        self.assertEqual(warp.turned(-5).turn, 2)       # back from the end after five, as anywhere
        warp = self.on().turned(-100)
        self.assertEqual((warp.turn, warp.clicks, warp.setting), (-3, 0, TURNS[0]))     # counterclockwise fast
        self.assertEqual(warp.turned(5).turn, -2)

    def test_a_press_stands_the_blades_still(self):
        warp = self.on().turned(12)
        self.assertEqual(warp.stood()[-2:], (0, 0))
        self.assertEqual(warp.stood().setting, fanhold.FROZEN)
        self.assertEqual(warp.stood().choice, warp.choice)      # nothing else

    def test_time_warp_goes_on_standing_still_and_keeps_the_way_until_off(self):
        warp = self.on()
        self.assertEqual(warp.turn, 0)
        warp = warp.turned(10)
        for key in (5, warp_menu.THEME, warp_menu.THEME, 9, warp_menu.BACK):    # colour, picture, again, Back
            warp = warp.press(key, 2.0)
            self.assertEqual(warp.turn, 2, key)
        warp = warp.opened().press(warp_menu.OFF, 3.0)
        self.assertEqual((warp.turn, warp.clicks), (0, 0))
        warp = warp.turned(3).press(2, 4.0)             # on again: still, nothing carried over
        self.assertEqual((warp.turn, warp.clicks), (0, 0))

    def test_the_brightness_is_full_while_on_and_comes_back_with_the_fans(self):
        k = 0.4
        self.assertIs(Warp().brightness(k, 0.0), k)     # never on: exactly the dial's, at any time
        self.assertIs(Warp().brightness(k, 12345.0), k)
        warp = self.on()
        for now in (1.0, 5.0, 1e6):
            self.assertEqual(warp.brightness(k, now), 1.0)
        off = warp.press(warp_menu.OFF, 10.0)
        rest, fade = timewarp.RELEASE_S, fanhold.FADE_OUT_S
        self.assertEqual(off.brightness(k, 10.0), 1.0)
        self.assertEqual(off.brightness(k, 10.0 + rest), 1.0)           # while the fans rest
        seen = [off.brightness(k, 10.0 + rest + fade * i / 20) for i in range(21)]
        self.assertTrue(all(a > b for a, b in zip(seen, seen[1:])))    # then down with their fade,
        self.assertAlmostEqual(seen[10], 0.7)                           # smoothstep, halfway at half
        self.assertIs(off.brightness(k, 10.0 + rest + fade), k)         # and the dial's from then on
        self.assertIs(off.brightness(k, 99.0), k)
        again = off.press(3, 10.0 + rest + fade / 2)                    # on again in the middle
        self.assertEqual(again.brightness(k, 10.0 + rest + fade / 2), 1.0)
        self.assertEqual(Warp().opened().brightness(k, 5.0), k)         # the page open, nothing chosen


class DialControlsTests(unittest.TestCase):
    """The left dial through a real Controls: the brightness while Time Warp is
    off, the blades' way while it is on, the page open or not; the right dial
    the fans' speed throughout; and what the saved brightness does."""

    def setUp(self):
        self.state = State(None)
        self.ctl = controls(self.state)
        self.state.controls({'brightness_percent': 60, 'fan_percent': 70})
        self.said = []
        speak = patch('builtins.print', side_effect=lambda *a, **k: self.said.append(a[0]))
        speak.start()
        self.addCleanup(speak.stop)

    def event(self, *ev):
        self.ctl.on_event(ev)

    def saved(self):
        view = self.state.view()
        return view['brightness_percent'], view['fan_percent']

    def test_the_left_dial_hands_over_as_time_warp_goes_on_and_off(self):
        self.event('rotate', 0, 5)
        self.assertEqual((self.saved(), self.ctl.warp.turn), ((70, 70), 0))     # brightness
        self.event('key', 8, True)
        self.event('key', 3, True)                      # orange: Time Warp on
        self.event('rotate', 0, 5)
        self.assertEqual((self.saved(), self.ctl.warp.turn), ((70, 70), 1))     # the blades
        self.event('enc', 0, True)
        self.assertEqual((self.saved(), self.ctl.warp.turn), ((70, 70), 0))     # standing still, not 100 %
        self.event('rotate', 0, -10)
        self.assertEqual(self.ctl.warp.turn, -2)
        self.event('key', 4, True)                      # Off
        self.event('rotate', 0, -5)
        self.assertEqual((self.saved(), self.ctl.warp.turn), ((60, 70), 0))     # brightness again
        self.event('enc', 0, True)
        self.assertEqual(self.saved(), (100, 70))
        self.assertEqual(self.said, ['deck: time warp -> orange', 'deck: time warp blades -> clockwise, slow',
                                     'deck: time warp blades -> standing still',
                                     'deck: time warp blades -> counterclockwise, medium', 'deck: time warp -> off'])

    def test_the_blades_follow_the_dial_with_the_page_closed_too(self):
        self.event('key', 8, True)
        self.event('key', warp_menu.THEME, True)
        self.event('key', warp_menu.BACK, True)         # the main page, Time Warp still on
        self.assertFalse(self.ctl.warp.page)
        self.event('rotate', 0, 15)
        self.assertEqual((self.saved(), self.ctl.warp.setting), ((60, 70), TURNS[6]))
        self.event('key', 9, True)                      # the main page's own keys do their own jobs
        self.assertEqual(self.state.view()['scene'], 'ember')
        self.assertEqual(self.ctl.warp.turn, 3)         # and leave the blades alone
        self.event('rotate', 0, -20)                    # four places back: past standing still
        self.assertEqual(self.ctl.warp.setting, TURNS[2])

    def test_the_right_dial_is_the_fans_speed_throughout(self):
        for on in (False, True):
            if on:
                self.event('key', 8, True)
                self.event('key', 0, True)
            self.event('rotate', 1, -5)
            self.assertEqual(self.saved(), (60, 60), on)
            self.event('enc', 1, True)
            self.assertEqual(self.saved(), (60, FAN_DEFAULT), on)
            self.state.controls({'fan_percent': 70})
            self.assertEqual(self.ctl.warp.turn, 0)

    def test_no_dial_or_key_does_two_jobs_page_open_or_closed(self):
        """In each of the four states (Time Warp off or on, the page open or
        closed), each dial event does exactly one thing."""
        for on in (False, True):
            for page in (True, False):
                ctl = controls(State(None))
                ctl.state.controls({'brightness_percent': 50, 'fan_percent': 50})
                if on:
                    ctl.on_event(('key', 8, True))
                    ctl.on_event(('key', 10, True))
                if page and not ctl.warp.page:
                    ctl.on_event(('key', 8, True))
                if not page and ctl.warp.page:
                    ctl.on_event(('key', warp_menu.BACK, True))
                self.assertEqual((ctl.warp.choice is not None, ctl.warp.page), (on, page))
                before = (ctl.state.view()['brightness_percent'], ctl.state.view()['fan_percent'], ctl.warp)
                ctl.on_event(('rotate', 0, 5))
                bright, fan, warp = ctl.state.view()['brightness_percent'], ctl.state.view()['fan_percent'], ctl.warp
                self.assertEqual(fan, before[1], (on, page))
                if on:                                  # the blades moved, the brightness did not
                    self.assertEqual((bright, warp.turn), (before[0], 1), (on, page))
                else:                                   # the brightness moved, the page did not
                    self.assertEqual((bright, warp), (before[0] + 10, before[2]), (on, page))
                ctl.on_event(('enc', 0, True))
                bright = ctl.state.view()['brightness_percent']
                self.assertEqual((bright, ctl.warp.turn), (before[0], 0) if on else (100, 0), (on, page))
                ctl.on_event(('rotate', 1, 5))
                self.assertEqual(ctl.state.view()['fan_percent'], 60, (on, page))
                self.assertEqual(ctl.warp.turn, 0, (on, page))
                ctl.shortcuts.press.assert_not_called()
                ctl.monitor.press.assert_not_called()
                ctl.screensaver.press.assert_not_called()

    def test_with_brightness_back_time_warp_never_writes_the_saved_brightness(self):
        """BRIGHTNESS_BACK (as built): on, turned, pressed,
        off, the saved brightness stays what the dial set, and an app restart in
        the middle comes back to it, Time Warp off."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'settings.json'
            state = State(path)
            state.controls({'brightness_percent': 35})
            ctl = controls(state)
            with patch.object(controlsmod, 'BRIGHTNESS_BACK', True):
                for ev in (('key', 8, True), ('key', 11, True), ('rotate', 0, 9), ('enc', 0, True),
                           ('rotate', 0, -5)):
                    ctl.on_event(ev)
                    self.assertIn('"brightness_percent": 35', path.read_text(encoding='utf-8'))
                restarted = controls(State(path))       # the app restarted in the middle
                self.assertEqual((restarted.brightness, restarted.warp.choice, restarted.warp.turn), (35, None, 0))
                self.assertIs(restarted.warp.brightness(0.35, time.monotonic()), 0.35)
                ctl.on_event(('key', 4, True))          # or Off, without a restart
                self.assertEqual(State(path).view()['brightness_percent'], 35)
                self.assertEqual(ctl.warp.brightness(0.35, time.monotonic() + 5.0), 0.35)

    def test_without_brightness_back_time_warp_sets_100_and_it_stays(self):
        """The other way, a choice of one line: going on
        sets the saved brightness to 100, as a press of the dial does, so Off
        and a restart in the middle both come back at 100 %."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'settings.json'
            state = State(path)
            state.controls({'brightness_percent': 35})
            ctl = controls(state)
            with patch.object(controlsmod, 'BRIGHTNESS_BACK', False):
                ctl.on_event(('key', 8, True))
                self.assertEqual(State(path).view()['brightness_percent'], 35)     # the page alone: nothing
                ctl.on_event(('key', 6, True))
                self.assertEqual(State(path).view()['brightness_percent'], 100)
                ctl.on_event(('rotate', 0, 5))
                ctl.on_event(('key', 8, True))          # another colour: written once only
                state.controls({'brightness_percent': 80})      # the API meanwhile
                ctl.on_event(('key', 2, True))
                self.assertEqual(State(path).view()['brightness_percent'], 80)
                restarted = controls(State(path))
                self.assertEqual((restarted.brightness, restarted.warp.choice), (80, None))
                state.controls({'brightness_percent': 100})
                ctl.on_event(('key', 4, True))
                self.assertEqual(State(path).view()['brightness_percent'], 100)    # stays at 100 after Off

    def test_the_gauges_hear_the_blades_only_while_time_warp_is_on(self):
        self.ctl.dashboard = Mock()
        self.ctl.telemetry.fan_error.return_value = ''
        self.ctl.draw_overlay('img', 'beads')
        self.event('key', 8, True)
        self.ctl.draw_overlay('img', 'beads')           # the page open, nothing chosen: the brightness
        self.event('key', 0, True)
        self.ctl.draw_overlay('img', 'beads')
        self.event('rotate', 0, -5)
        self.ctl.draw_overlay('img', 'beads')
        self.event('key', 4, True)
        self.ctl.draw_overlay('img', 'beads')
        turns = [c.args[5] for c in self.ctl.dashboard.draw.call_args_list]
        self.assertEqual(turns, [None, None, 0, -1, None])
        self.assertTrue(all(c.args[2] == 60 for c in self.ctl.dashboard.draw.call_args_list))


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


class DeckPageTests(unittest.TestCase):
    KEYS = [(40, 80, 120)] * 12

    def setUp(self):
        self.now = [5000.0]
        self.keys = FakeKeys()
        for patcher in (patch.object(time, 'monotonic', lambda: self.now[0]),
                        patch.object(warp_page, 'warp_keys', self.keys),
                        patch.object(warp_page, '_jpeg', self.keys.tag),
                        patch('builtins.print')):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.state = State(None)
        self.state.controls({'scene': 'ember'})
        self.ctl = controls(self.state)
        bank = IconBank(start=False)
        names = key_icons.THEMES + key_icons.NAMES + key_icons.SCREENS + (key_icons.MONITOR,)
        bank.frames = {name: [zlib.compress(Image.new('RGB', (160, 160), icon(name, i)).tobytes())
                              for i in range(40)] for name in names}
        bank.ready.set()
        self.fake = FakeDeck()
        with patch.object(engine.deckmod, 'Deck', return_value=self.fake):
            self.deck = engine.Deck(self.ctl, bank)
        self.addCleanup(self.deck.close, restore=False)
        self.first = self.send()                            # the deck just opened
        self.now[0] += 1.0                                  # the theme key has woken: all steady
        self.send()

    def send(self, t=0.5 / HZ, k=1.0, wait=0.0, keys=None):
        """One pass of Deck.send, wait s after the last; returns its calls but
        the one key colour re-sent in turn (engine.KEY_HEAL_S)."""
        self.now[0] += wait
        self.fake.calls.clear()
        self.deck.send((keys or self.KEYS, k, self.state.view(), self.state.view()['scene'], t))
        return [call for call in self.fake.calls if call[0] != 'heal']

    def press(self, *keys):
        for key in keys:
            self.ctl.on_event(('key', key, True))
            self.ctl.on_event(('key', key, False))

    @staticmethod
    def pictures(calls):
        return {k: jpeg for kind, k, jpeg in calls if kind == 'picture'}

    def settle(self):
        """Passes with the clock standing until one sends no picture: [{key: picture}]."""
        passes = []
        for _ in range(20):
            sent = self.pictures(self.send())
            if not sent:
                return passes
            passes.append(sent)
        self.fail(f'still sending after 20 passes: {passes[-3:]}')

    def door(self):
        """The door's picture after the keys settle with the clock as it is (None: unchanged)."""
        shown = [sent[8][0] for sent in self.settle() if 8 in sent]
        return shown[-1] if shown else None

    def page(self, choice=None, scene='ember'):
        """The twelve calls the page's keys should show."""
        want = {warp_menu.BACK: ('back',), warp_menu.OFF: ('off', choice is None),
                warp_menu.THEME: ('theme', scene, choice is not None and choice[0] == 'theme')}
        want.update({key: ('swatch', rgb, choice == ('color', rgb)) for key, rgb in COLORS.items()})
        return want

    def test_the_main_page_shows_the_door_on_key_8(self):
        pictures = self.pictures(self.first)
        self.assertEqual(sorted(pictures), [0] + list(range(3, 12)))          # 0: the number pad key
        self.assertEqual(pictures[8], (('door', None, 0.0), False))           # asleep, its blades a blur
        self.assertEqual(sorted(k for kind, k, _ in self.first if kind == 'color'), [1, 2])

    def test_opening_rolls_the_page_in_three_a_pass_and_ends_with_the_right_twelve(self):
        self.press(8)
        passes = self.settle()
        self.assertEqual([sorted(sent) for sent in passes], [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11]])
        shown = {k: picture for sent in passes for k, picture in sent.items()}
        self.assertEqual({k: call for k, (call, _) in shown.items()}, self.page())
        self.assertFalse(any(squeezed for _, squeezed in shown.values()))     # not even the 8 under the finger,
        self.assertLess(self.now[0] - self.ctl.pressed[8], PRESS_S)            # pressed just now
        self.assertEqual(self.send(wait=1.0), [])           # no fills under the page, nothing unchanged

    def test_only_changed_pictures_go_and_a_choice_changes_two_keys(self):
        self.press(8)
        self.settle()
        self.assertEqual(self.send(wait=1.0), [])
        self.press(0)                                       # red: its key and Off change
        sent = self.pictures(self.send(wait=1.0))
        self.assertEqual({k: call for k, (call, _) in sent.items()},
                         {0: ('swatch', COLORS[0], True), 4: ('off', False)})
        self.press(10)
        sent = self.pictures(self.send(wait=1.0))
        self.assertEqual({k: call for k, (call, _) in sent.items()},
                         {0: ('swatch', COLORS[0], False), 10: ('swatch', COLORS[10], True)})
        self.assertEqual(self.send(wait=1.0), [])

    def test_a_press_squeezes_its_own_key_and_never_the_other_pages(self):
        self.press(8)
        self.settle()
        self.now[0] += 1.0
        self.press(5)                                       # pink, on the page
        squeezed = self.pictures(self.send(wait=PRESS_S / 2))
        self.assertEqual(squeezed[5], (('swatch', COLORS[5], True), True))
        self.assertEqual(squeezed[4], (('off', False), False))
        self.press(1)                                       # Back, within the squeeze
        self.assertNotIn(5, self.ctl.pressed)               # the main page's key 5 (ChatGPT) never saw it
        self.assertEqual(self.settle()[0].keys(), {0, 3, 4})

    def test_closing_rolls_the_main_page_back_and_its_keys_get_their_colours(self):
        self.press(8)
        self.settle()
        self.now[0] += 1.0
        self.press(1)
        first = self.send()
        self.assertEqual(sorted(k for kind, k, _ in first if kind == 'color'), [1, 2])      # really sent again
        passes = [self.pictures(first)] + self.settle()
        self.assertEqual([sorted(sent) for sent in passes], [[0, 3, 4], [5, 6, 7], [8, 9, 10], [11]])
        self.assertEqual(passes[2][8], (('door', None, 0.0), False))           # every picture key again
        self.assertEqual(self.send(wait=1.0), [])

    def test_the_door_follows_the_choice(self):
        self.press(8, 0, 1)                                 # red, and back to the main page
        chosen = self.now[0]
        self.now[0] = chosen + SETTLE_S / 2
        self.assertEqual(self.door(), ('door', COLORS[0], 0.5))       # settling: 4 of its 8 steps
        self.now[0] = chosen + SETTLE_S
        self.assertEqual(self.door(), ('door', COLORS[0], 1.0))       # standing
        self.now[0] += 1.0
        self.assertIsNone(self.door())
        self.press(8, 7, 1)                                 # the theme's picture: lit as the theme is
        self.now[0] += 1.0
        self.assertEqual(self.door(), ('door', 'ember', 1.0))
        self.press(8, 9, 1)                                 # green: no settling, it stays standing
        self.now[0] += 1.0
        self.assertEqual(self.door(), ('door', COLORS[9], 1.0))
        self.press(8, 7, 1)
        self.state.controls({'scene': 'lavalamp'})          # any scene: warp_keys decides how it looks
        shown = [sent[8][0] for sent in [self.pictures(self.send(wait=0.3))] if 8 in sent]
        self.now[0] += 1.0                                  # (the theme keys go to sleep meanwhile)
        self.settle()
        self.assertEqual(shown, [('door', 'lavalamp', 1.0)])
        self.press(8, 4, 1)                                 # off
        off = self.now[0]
        self.now[0] = off + LET_GO_S / 2
        self.assertEqual(self.door(), ('door', None, 0.5))
        self.now[0] = off + LET_GO_S
        self.assertEqual(self.door(), ('door', None, 0.0))

    def test_the_theme_key_follows_the_scene_and_the_choice(self):
        self.press(8)
        self.settle()

        def changed(t=0.5 / HZ):
            return {k: call for k, (call, _) in self.pictures(self.send(t, wait=1.0)).items()}
        self.assertEqual(changed(), {})
        self.assertEqual(changed(t=33 / HZ), {})            # steady: the engine's clock moves nothing
        self.press(0)
        self.assertNotIn(7, changed())                      # a colour: the theme key stays as it is
        self.press(7)
        self.assertEqual(changed(), {7: ('theme', 'ember', True), 0: ('swatch', COLORS[0], False)})
        self.press(7)                                       # a new picture for the fans; the key is the same
        self.assertEqual(changed(), {})
        self.state.controls({'scene': 'beads'})             # the lights' theme changed: redrawn, alone
        self.assertEqual(changed(), {7: ('theme', 'beads', True)})
        self.assertEqual(changed(), {})
        self.press(4)
        self.assertEqual(changed(), {7: ('theme', 'beads', False), 4: ('off', True)})
        self.state.controls({'scene': 'lavalamp'})          # any scene: its name, warp_keys decides the look
        self.assertEqual(changed(), {7: ('theme', 'lavalamp', False)})
        self.press(1)                                       # away to the main page and back:
        self.send()
        self.now[0] += 1.0
        self.settle()
        self.press(8)
        self.assertEqual({k: call for sent in self.settle() for k, (call, _) in sent.items()},
                         self.page(scene='lavalamp'))
        theme = {call: n for call, n in self.keys.calls.items() if call[0] == 'theme'}
        self.assertEqual(theme, dict.fromkeys(theme, 1))    # each picture made once
        self.assertEqual(set(theme), {('theme', 'ember', False), ('theme', 'ember', True),
                                      ('theme', 'beads', True), ('theme', 'beads', False),
                                      ('theme', 'lavalamp', False)})

    def test_the_page_shows_even_while_the_keys_are_overridden(self):
        self.state.lighting({'deck-keys': {'mode': 'solid', 'color': [0, 0, 255]}})
        blue = [(0, 0, 255)] * 12                           # what run() then hands the deck
        calls = self.send(keys=blue)
        self.assertEqual(self.pictures(calls), {})          # the door follows the override,
        self.assertEqual(sorted(k for kind, k, _ in calls if kind == 'color'), list(range(12)))   # 8 too
        self.press(8)
        shown = {}
        for _ in range(4):
            shown.update({k: call for k, (call, _) in self.pictures(self.send(keys=blue)).items()})
        self.assertEqual(shown, self.page())                # but the page shows: never a trap
        self.press(1)
        calls = self.send(keys=blue)
        self.assertEqual(self.pictures(calls), {})
        self.assertEqual(sorted(k for kind, k, _ in calls if kind == 'color'), list(range(12)))

    def test_the_page_follows_the_brightness(self):
        self.press(8)
        self.settle()
        made = sum(self.keys.calls.values())
        with patch.object(warp_page, '_jpeg', lambda img: img.getpixel((80, 80))):
            sent = self.pictures(self.send(k=0.5, wait=1.0))
        self.assertEqual(sorted(sent), list(range(12)))     # the knob turned: every key at its new level,
        self.assertEqual(sum(self.keys.calls.values()), made)       # from the pictures it had
        back = self.keys.by_call[('back',)]
        self.assertEqual(sent[1], tuple(int(c * 0.5) for c in back))


class RealPicturesTests(unittest.TestCase):
    def test_the_real_pictures_are_key_sized(self):
        for img in (warp_keys.door(None, 0.0), warp_keys.door((255, 0, 0), 0.5), warp_keys.door((0, 255, 0), 1.0),
                    warp_keys.door('ember', 1.0), warp_keys.door('lavalamp', 0.25),
                    warp_keys.back(), warp_keys.off(True), warp_keys.off(False),
                    warp_keys.theme('beads', True), warp_keys.theme('firefly', False),
                    warp_keys.theme('lavalamp', True), warp_keys.theme(None, False),
                    warp_keys.swatch(COLORS[9], True), warp_keys.swatch(COLORS[2], False)):
            self.assertEqual((img.size, img.mode), ((160, 160), 'RGB'))

    def test_a_real_page_goes_out_as_jpegs(self):
        """The real warp_keys through a real deck pass: twelve JPEGs, three a pass."""
        state = State(None)
        state.controls({'scene': 'ember'})
        ctl = controls(state)
        fake = FakeDeck()
        bank = IconBank(start=False)
        bank.frames = {name: [zlib.compress(Image.new('RGB', (160, 160), (200, i, 0)).tobytes()) for i in range(4)]
                       for name in key_icons.THEMES}
        bank.ready.set()
        with patch.object(engine.deckmod, 'Deck', return_value=fake), patch('builtins.print'):
            deck = engine.Deck(ctl, bank)
            try:
                ctl.on_event(('key', 8, True))
                sent = {}
                for n in range(5):
                    fake.calls.clear()
                    deck.send(([(1, 2, 3)] * 12, 1.0, state.view(), 'ember', 0.0))
                    pictures = {k: jpeg for kind, k, jpeg in fake.calls if kind == 'picture'}
                    self.assertLessEqual(len(pictures), FLIP_KEYS)
                    sent.update(pictures)
            finally:
                deck.close(restore=False)
        self.assertEqual(sorted(sent), list(range(12)))
        for jpeg in sent.values():
            self.assertEqual(jpeg[:2], b'\xff\xd8')


if __name__ == '__main__':
    unittest.main()
