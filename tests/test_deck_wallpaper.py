"""The deck's wallpaper page (orchestratorgb/devices/deck/wallpaper.py): while the screen
saver shows on the monitor the deck's whole glass is one picture of the theme too.

What is held here: the screen saver's key opens the page as it starts one; Back and the
place of that key end it, and no other key does anything; a press of the real deck's knob
steps the lights' theme along the theme page's list, round and round, and no knob sets a
fan there (KnobTests); the page goes with the screen
saver (it closes when that ends or never shows, and in the app itself it opens for one
that shows without it); the glass is the page's and the keys are sent nothing; the case
viewer's drawn deck is told the page under it; a picture that fails is the plain page
with its Back; and what the screen saver's switch learned for it (control.Switch: what a
press did, a stop outright, one call to the desktop at a time).

The pictures are the themes' own files, each held by its own test
(tests/test_deck_wallpaper_ember.py and the two beside it, by tests/wallpaper_art.py).
"""
import base64
import contextlib
import inspect
import io
import math
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
import zlib
from unittest.mock import Mock, patch

from PIL import Image, ImageStat

from orchestratorgb.devices.deck import controls as controlsmod
from orchestratorgb.devices.deck import deck_press, deck_view, key_icons, numpad, panel, wallpaper, warp_menu
from orchestratorgb.devices.deck.controls import Controls
from orchestratorgb.devices.deck.deck_icons import HZ, IconBank
from orchestratorgb.engine import engine
from orchestratorgb.engine.state import State
from orchestratorgb.engine.telemetry import Telemetry
from orchestratorgb.screensaver import control
from tests.art_fence import faults
from tests.sample import LAUNCHERS
from tests.wallpaper_art import GLASS

KEY, BACK = wallpaper.KEY, wallpaper.BACK
START = ['systemd-run', '--user', '--collect', '--quiet', '--unit=rgb-screensaver']
STOP = ['systemctl', '--user', 'stop', 'rgb-screensaver.service']


def press(ctl, *keys, real=True):
    for key in keys:
        ctl.on_event(('key', key, True), real=real)
        ctl.on_event(('key', key, False), real=real)


class FakeDeck:
    """deck.Deck as engine.Deck uses it, with the glass's writes kept too."""

    def __init__(self):
        self.colours, self.calls = {}, []

    def events(self, timeout):
        time.sleep(timeout)
        return ()

    def key_color(self, k, r, g, b, force=False):
        if not force and self.colours.get(k) == (r, g, b):
            return False
        self.colours[k] = (r, g, b)
        self.calls.append(('heal' if force else 'color', k, (r, g, b)))
        return True

    def key_jpeg(self, k, jpeg):
        self.calls.append(('picture', k, jpeg))
        self.colours.pop(k, None)

    def lcd_jpeg(self, jpeg, x=0, y=0, w=panel.W, h=384):
        self.calls.append(('glass', (x, y, x + w, y + h), jpeg))

    def lcd_image(self, img):
        self.calls.append(('screen', img.size, img))

    def clear_below_screen(self):
        self.calls.append(('cleared',))
        self.colours.clear()

    def __getattr__(self, name):                # ping, brightness, firmware, close, ...
        return Mock()


class Listening:
    """A line to a dictation service that listens and hears nothing, for a dictation page over the wallpaper."""
    wired, state = True, 'listening'

    def there(self, now=None):
        return True

    def take(self):
        return None

    def over(self):
        return None

    def end(self):
        pass


class Saver:
    """A screen saver of the tests' own in control.Switch's place: it shows at once when its
    key starts it (or only when a test says so: `slow`), and counts what it is asked."""

    def __init__(self, on=False, slow=False):
        self.showing, self.slow, self.held_back, self.stoppable = on, slow, False, True
        self.presses = self.ends = self.looks = 0

    @property
    def on(self):
        self.looks += 1
        return self.showing

    def press(self, now=None):
        self.presses += 1
        if self.held_back:
            return False
        if self.showing:
            self.showing = not self.stoppable
            return 'stop'
        self.showing = not self.slow
        return 'start'

    def end(self, now=None):
        self.ends += 1
        self.showing = self.showing and not self.stoppable
        return True


def controls(saver, state=None, follows=False):
    ctl = Controls(state or State(None), Mock(wraps=Telemetry()), launchers=LAUNCHERS)
    ctl.shortcuts = Mock()                  # key 3, 4 or 5 would open a real app,
    ctl.monitor = Mock(on=True)             # key 6 would black out the monitor,
    ctl.screensaver = saver                 # and key 7 would start the screen saver
    ctl.follows = follows
    return ctl


class Quiet(unittest.TestCase):
    """What the page prints is kept, and time is the test's own."""

    def setUp(self):
        self.now = [7000.0]
        self.said = io.StringIO()
        redirect = contextlib.redirect_stdout(self.said)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)
        patcher = patch.object(time, 'monotonic', lambda: self.now[0])
        patcher.start()
        self.addCleanup(patcher.stop)

    def tick(self, wait=0.0):
        self.now[0] += wait
        self.ctl.tick()


class SwitchTests(unittest.TestCase):
    def switch(self, running=False, run=None):
        calls, state = [], {'running': running}

        def ran(command, **_):
            calls.append(list(command)[:5 if command[0] == 'systemd-run' else 4])
            state['running'] = command[0] == 'systemd-run'
            return Mock(returncode=0)

        switch = control.Switch(run or ran, lambda: state['running'])
        return switch, calls, state

    def settle(self, switch):
        for thread in threading.enumerate():
            if thread.name == 'screensaver-key':
                thread.join(5)

    def test_a_press_says_what_it_set_going(self):
        switch, calls, _ = self.switch()
        self.assertEqual(switch.press(now=10.0), 'start')
        self.settle(switch)
        self.assertFalse(switch.press(now=11.5))                # still coming up: not a stop
        self.assertEqual(switch.press(now=13.5), 'stop')
        self.settle(switch)
        self.assertEqual(calls, [START, STOP])

    def test_end_stops_one_that_shows_and_one_still_on_its_way(self):
        switch, calls, state = self.switch()
        switch.press(now=10.0)
        self.settle(switch)
        self.assertTrue(switch.end(now=10.4))                   # not held back by the start just made
        self.settle(switch)
        self.assertEqual(calls, [START, STOP])
        self.assertFalse(switch.press(now=10.9))                # and a press right after is the same press
        state['running'] = False
        switch.started = 20.0                                   # a start asked, and nothing shows yet:
        self.assertTrue(switch.end(now=20.0 + wallpaper.START_S))   # for as long as the deck's page waits for one
        self.settle(switch)
        self.assertEqual(calls, [START, STOP, STOP])
        self.assertGreater(control.COMING_S, wallpaper.START_S)
        self.assertFalse(switch.end(now=21.0 + wallpaper.START_S))  # stopped: nothing is coming any more

    def test_end_stops_one_that_has_shown_for_minutes(self):
        switch, calls, state = self.switch(running=True)        # started long ago, by this switch or not
        self.assertTrue(switch.end(now=500.0))
        self.settle(switch)
        self.assertEqual((calls, state['running']), ([STOP], False))

    def test_end_asks_nothing_where_nothing_shows_and_nothing_is_coming(self):
        switch, calls, _ = self.switch()
        self.assertFalse(switch.end(now=50.0))
        self.settle(switch)
        self.assertEqual(calls, [])

    def test_a_stop_waits_for_a_start_still_on_its_way(self):
        calls, begun, go, stopped = [], threading.Event(), threading.Event(), threading.Event()

        def run(command, **_):
            calls.append((command[0], go.is_set()))
            if command[0] == 'systemd-run':
                begun.set()
                go.wait(5)
            else:
                stopped.set()
            return Mock(returncode=0)

        switch, _, _ = self.switch(run=run)
        switch.press(now=10.0)
        self.assertTrue(begun.wait(5))
        switch.end(now=10.2)
        self.assertFalse(stopped.wait(0.2))                     # the stop does not go ahead of the start,
        go.set()
        self.assertTrue(stopped.wait(5))                        # and goes once the start is through
        self.settle(switch)
        self.assertEqual(calls, [('systemd-run', False), ('systemctl', True)])


class ControlsTests(Quiet):
    def setUp(self):
        super().setUp()
        self.saver = Saver()
        self.state = State(None)
        self.state.controls({'scene': 'beads'})
        self.ctl = controls(self.saver, self.state)

    def open(self):
        press(self.ctl, KEY)
        self.assertTrue(self.ctl.wall.page)

    def test_the_key_starts_the_screen_saver_and_the_page_takes_the_deck(self):
        self.assertEqual((controlsmod.SCREEN_KEY, self.ctl.wall.page), (KEY, False))
        self.open()
        self.assertEqual((self.saver.presses, self.saver.showing), (1, True))
        self.assertIn('deck: wallpaper on\n', self.said.getvalue())

    def test_a_press_that_starts_nothing_opens_nothing(self):
        self.saver.held_back = True
        press(self.ctl, KEY)
        self.assertFalse(self.ctl.wall.page)
        self.saver.held_back, self.saver.showing = False, True  # one that shows already: the key stops it, as ever
        press(self.ctl, KEY)
        self.assertEqual((self.ctl.wall.page, self.saver.showing), (False, False))

    def test_back_stops_the_screen_saver_and_leaves(self):
        self.open()
        press(self.ctl, BACK)
        self.assertEqual((self.ctl.wall.page, self.saver.ends, self.saver.showing), (False, 1, False))
        self.assertEqual(self.state.data['scene'], 'beads')     # Back is where ember's key is: it was not that key
        self.assertIs(self.ctl.main_shown, False)               # and the main page's keys wait for the deck to draw it
        self.assertTrue(self.said.getvalue().endswith('deck: wallpaper off\n'))

    def test_the_place_of_the_screen_savers_key_ends_it_as_that_key_always_did(self):
        self.open()
        self.saver.held_back = True                             # a second press right after the start: nothing, as ever
        press(self.ctl, KEY)
        self.assertEqual((self.ctl.wall.page, self.saver.showing), (True, True))
        self.saver.held_back = False
        press(self.ctl, KEY)
        self.assertEqual((self.ctl.wall.page, self.saver.showing, self.saver.ends), (False, False, 0))
        self.assertIs(self.ctl.main_shown, False)               # the glass still shows the picture: the main page's keys
        self.ctl.main_shown = True                              # wait for the deck to draw it again (engine.Deck.send),
        press(self.ctl, controlsmod.THEMES_KEY)                 # and for no quiet second after that: it is the press it
        self.assertTrue(self.ctl.picker.page)                   # always was

    def test_a_key_under_the_picture_does_nothing_until_the_deck_has_drawn_the_main_page_again(self):
        for close in ('the key', 'by itself'):
            with self.subTest(close=close):
                self.now[0] += 10.0
                self.saver.showing = False
                self.ctl.main_shown = True
                self.open()
                self.tick(0.3)
                if close == 'the key':
                    press(self.ctl, KEY)
                else:
                    self.saver.showing = False
                    self.tick(0.3)
                self.assertFalse(self.ctl.wall.page)
                press(self.ctl, 3, 6)                           # a slow or hung deck still shows the wallpaper there
                self.assertEqual((self.ctl.shortcuts.press.call_count, self.ctl.monitor.press.call_count), (0, 0))

    def test_no_other_key_of_the_page_does_anything(self):
        self.open()
        before = (self.saver.presses, self.saver.ends)
        press(self.ctl, *[key for key in range(12) if key not in (KEY, BACK)])
        self.assertTrue(self.ctl.wall.page)
        self.assertEqual((self.saver.presses, self.saver.ends), before)
        self.assertEqual((self.state.data['scene'], self.ctl.warp.page, self.ctl.pad.page, self.ctl.talk.page),
                         ('beads', False, False, False))
        self.assertEqual((self.ctl.shortcuts.press.call_count, self.ctl.monitor.press.call_count), (0, 0))

    def test_a_press_that_is_not_the_real_decks_does_nothing_on_the_page(self):
        self.open()
        press(self.ctl, BACK, real=False)
        press(self.ctl, KEY, real=False)
        self.assertEqual((self.ctl.wall.page, self.saver.ends, self.saver.presses), (True, 0, 1))

    def test_no_name_stands_for_the_key_or_for_back_and_the_drawn_decks_presses_go_under_the_page(self):
        for name in ('wallpaper', 'wallpaper:back', 'wall:back', 'screen', 'screensaver', 'saver:on', 'saver:off', 'key:7'):
            self.assertNotIn(name, deck_press.KEYS)
            self.assertNotIn(name, controlsmod.REMOTE_KEYS)
        self.assertEqual([name for name, (page, key, _) in controlsmod.REMOTE_KEYS.items() if page == 'main' and key == KEY], [])
        self.open()
        self.ctl.remote({'key': 'theme:firefly'})               # what it would do without the page, on the page under it
        self.ctl.remote({'key': 'warp:open'})
        self.assertEqual((self.state.data['scene'], self.ctl.warp.page, self.ctl.wall.page), ('firefly', True, True))
        self.ctl.remote({'key': 'warp:back'})                   # the Time Warp page's Back is the same key as this page's
        self.assertEqual((self.ctl.warp.page, self.ctl.wall.page, self.saver.ends), (False, True, 0))

    def test_tornado_mode_is_not_armed_from_the_page(self):
        self.open()
        self.ctl.on_event(('enc', 0, True))
        self.ctl.on_event(('enc', 1, True))
        self.assertEqual(self.ctl.storm.stage, 'off')

    def test_after_back_the_main_pages_keys_wait_until_the_deck_has_been_quiet(self):
        self.open()
        press(self.ctl, BACK)
        self.now[0] += 0.3
        press(self.ctl, controlsmod.THEMES_KEY)                 # a key of the main page, at once: not yet
        self.assertFalse(self.ctl.picker.page)
        self.now[0] += numpad.QUIET_S - 0.1                     # and each press in the quiet second starts it again
        press(self.ctl, controlsmod.THEMES_KEY)
        self.assertFalse(self.ctl.picker.page)
        self.ctl.main_shown = True                              # the deck has drawn the main page again (engine.Deck.send),
        self.now[0] += numpad.QUIET_S + 0.1                     # and has been quiet
        press(self.ctl, BACK)                                   # Back's own place is an empty key there
        self.assertEqual((self.state.data['scene'], self.ctl.picker.page), ('beads', False))
        press(self.ctl, controlsmod.THEMES_KEY)
        self.assertTrue(self.ctl.picker.page)

    def test_after_back_a_second_press_there_is_no_key_of_the_time_warp_page_under_it(self):
        self.ctl.remote({'key': 'warp:open'})
        self.ctl.warp = self.ctl.warp._replace(page=False)
        self.open()
        self.ctl.remote({'key': 'warp:open'})                   # the drawn deck opened the Time Warp page under the wallpaper
        self.assertTrue(self.ctl.warp.page)
        press(self.ctl, BACK)
        self.now[0] += 0.3
        press(self.ctl, BACK)                                   # which has its own Back there: not pressed by the same finger
        self.assertTrue(self.ctl.warp.page)

    def test_the_page_goes_when_the_screen_saver_ends_by_itself(self):
        self.open()
        self.tick(0.3)
        self.assertEqual((self.ctl.wall.page, self.ctl.wall.seen), (True, True))
        self.saver.showing = False                              # stopped some other way, or it fell over
        self.tick(0.3)
        self.assertFalse(self.ctl.wall.page)
        self.assertTrue(self.said.getvalue().endswith('deck: wallpaper off (the screen saver ended)\n'))
        self.assertEqual(self.saver.ends, 0)
        self.ctl.main_shown = True                              # no key closed it: once the deck has drawn the main page
        press(self.ctl, controlsmod.THEMES_KEY)                 # its keys act, with no quiet second
        self.assertTrue(self.ctl.picker.page)

    def test_the_page_goes_when_no_screen_saver_shows_after_the_key(self):
        self.saver.slow = True                                  # the key asked for one, and none comes
        self.open()
        self.tick(wallpaper.START_S - 0.5)
        self.assertTrue(self.ctl.wall.page)                     # one that is slow to come is waited for,
        self.tick(0.6)
        self.assertFalse(self.ctl.wall.page)                    # and not for ever
        self.assertTrue(self.said.getvalue().endswith('deck: wallpaper off (the screen saver did not show)\n'))

    def test_one_that_comes_late_is_still_the_pages_and_takes_it_when_it_ends(self):
        self.saver.slow = True
        self.open()
        self.tick(2.0)
        self.saver.showing = True
        self.tick(0.3)
        self.tick(wallpaper.START_S)                            # long after the key: it shows, so the page stays
        self.assertTrue(self.ctl.wall.page)
        self.saver.showing = False
        self.tick(0.3)
        self.assertFalse(self.ctl.wall.page)

    def test_without_the_apps_word_the_page_never_opens_by_itself_and_the_lock_is_not_looked_at(self):
        self.saver.showing = True                               # the owner's own screen saver, while a test or a tool runs
        for _ in range(20):
            self.tick(0.5)
        self.assertEqual((self.ctl.wall.page, self.saver.looks), (False, 0))
        self.assertFalse(Controls(State(None), Mock(wraps=Telemetry()), launchers=LAUNCHERS).follows)


class KnobTests(Quiet):
    """On the page the real deck's knobs are its own: a press of either steps the lights'
    theme along the theme page's list, the right knob's to the next and the left's to the
    one before, after the last the first and before the first the last, by the list as it
    stands at the press (controls.Controls._step_theme). No fan is set from there: the
    fans' knob neither turns them nor sets them to 50, no double tap steps the fans' dial,
    and a hold of both neither arms nor ends Tornado Mode. The left knob turns as ever."""
    LEFT, RIGHT = 0, 1

    def setUp(self):
        super().setUp()
        self.saver = Saver()
        self.state = State(None)
        self.state.controls({'scene': 'beads', 'brightness_percent': 40, 'fan_percent': 30})
        self.ctl = controls(self.saver, self.state)
        self.offer('ember', 'beads', 'firefly')         # the project's three, whatever a PC's own add to the page
        press(self.ctl, KEY)
        self.assertTrue(self.ctl.wall.page)

    def offer(self, *names):
        """The theme page offers these, in this order (None: a place kept for a theme not live yet)."""
        self.ctl.themes = tuple(None if name is None else (name, (200, 200, 200)) for name in names)

    def knob(self, enc, real=True):
        self.ctl.on_event(('enc', enc, True), real=real)
        self.ctl.on_event(('enc', enc, False), real=real)

    def steps(self, enc, count):
        """The lights' theme after each of `count` presses of the knob."""
        scenes = []
        for _ in range(count):
            self.knob(enc)
            scenes.append(self.state.data['scene'])
        return scenes

    def fans(self):
        data = self.state.data
        return data['fan_percent'], dict(data['fan_dial']), self.ctl.way_shown, self.ctl.press_at

    def test_the_right_knob_is_the_next_theme_and_the_left_the_one_before_round_and_round(self):
        self.assertEqual(self.steps(self.RIGHT, 4), ['firefly', 'ember', 'beads', 'firefly'])
        self.assertEqual(self.steps(self.LEFT, 4), ['beads', 'ember', 'firefly', 'beads'])
        self.assertTrue(self.ctl.wall.page)
        self.assertIn('deck: theme -> firefly (a knob, on the wallpaper page)\n', self.said.getvalue())

    def test_every_theme_on_the_page_is_reached_and_the_list_is_read_at_each_press(self):
        self.offer('ember', None, 'beads', 'unwritten', 'firefly', None)    # a place kept for a theme not live yet,
        self.assertEqual(self.steps(self.RIGHT, 3), ['firefly', 'ember', 'beads'])     # and one with no scene: passed over
        self.assertIn('deck: theme unwritten is on the theme page and the engine has no scene of that name\n',
                      self.said.getvalue())
        self.offer('ember', 'beads', 'lavalamp', 'firefly')                 # one more on the page: the next press has it
        self.assertEqual(self.steps(self.RIGHT, 2), ['lavalamp', 'firefly'])
        self.assertEqual(self.steps(self.LEFT, 4), ['lavalamp', 'beads', 'ember', 'firefly'])

    def test_from_a_scene_the_page_does_not_offer_the_right_knob_goes_to_the_first_and_the_left_to_the_last(self):
        for enc, first in ((self.RIGHT, 'ember'), (self.LEFT, 'firefly')):
            self.state.controls({'scene': 'lavalamp'})
            self.knob(enc)
            self.assertEqual(self.state.data['scene'], first)

    def test_with_one_theme_or_none_on_the_page_a_press_changes_nothing(self):
        for offered in ((), (None,), ('beads',), ('beads', 'unwritten')):
            self.offer(*offered)
            self.knob(self.RIGHT)
            self.knob(self.LEFT)
            self.assertEqual(self.state.data['scene'], 'beads')

    def test_no_knob_sets_a_fan_and_each_press_is_one_step_at_once(self):
        for there in (False, True):                     # the plain fans' knob, and a slave's fans on the dial
            with self.subTest(there=there):
                self.state.controls({'scene': 'beads', 'brightness_percent': 40})
                self.ctl.second = lambda: there
                before = self.fans()
                self.ctl.on_event(('rotate', 1, 5))     # the fans' knob turned: nothing
                self.assertEqual(self.steps(self.LEFT, 1) + self.steps(self.RIGHT, 2), ['ember', 'beads', 'firefly'])
                self.tick(controlsmod.DOUBLE_TAP_S + controlsmod.SETTLE_S)      # a press, or two in a double tap's time:
                self.assertEqual(self.fans(), before)                           # no 50 and no way of the fans' dial
                self.ctl.on_event(('rotate', 0, -5))    # the left knob turns as ever
                self.assertEqual((self.state.data['scene'], self.state.data['brightness_percent']),
                                 ('firefly', 40 - 5 * controlsmod.STEP_BRIGHT))
        self.assertTrue(self.ctl.wall.page)

    def test_a_hold_of_both_neither_arms_nor_ends_tornado_mode_and_the_presses_still_step(self):
        self.ctl.on_event(('enc', self.LEFT, True))
        self.now[0] += 0.05
        self.ctl.on_event(('enc', self.RIGHT, True))
        self.tick(controlsmod.tornado.ARM_S + 0.1)
        self.assertEqual((self.ctl.storm.stage, self.state.data['scene']), ('off', 'beads'))   # back, then on again
        self.ctl.on_event(('enc', self.LEFT, False))
        self.ctl.on_event(('enc', self.RIGHT, False))
        self.ctl.storm = controlsmod.tornado.OFF._replace(stage='on', since=self.now[0] - 10.0)    # it blows
        self.assertEqual(self.steps(self.RIGHT, 1), ['firefly'])    # the fans' knob, though the fans blow: the next theme
        self.ctl.on_event(('enc', self.LEFT, True))
        self.now[0] += 0.05
        self.ctl.on_event(('enc', self.RIGHT, True))
        self.tick(controlsmod.tornado.STOP_S + 0.1)
        self.assertEqual((self.ctl.storm.stage, self.ctl.storm.held), ('on', None))     # not ended from the page,
        self.ctl.on_event(('enc', self.LEFT, False))
        self.ctl.on_event(('enc', self.RIGHT, False))
        press(self.ctl, BACK)                                       # but from the page under it, as ever
        self.ctl.on_event(('enc', self.LEFT, True))
        self.now[0] += 0.05
        self.ctl.on_event(('enc', self.RIGHT, True))
        self.tick(controlsmod.tornado.STOP_S + 0.1)
        self.assertEqual(self.ctl.storm.stage, 'calm')

    def test_a_press_of_the_drawn_decks_knob_goes_to_the_page_under_it(self):
        self.ctl.remote({'dial': 'left', 'press': True})
        self.ctl.remote({'dial': 'right', 'press': True})
        data = self.state.data
        self.assertEqual((data['scene'], data['brightness_percent'], data['fan_percent']), ('beads', 100, 50))
        self.assertTrue(self.ctl.wall.page)

    def test_with_a_dictation_page_over_it_the_knobs_do_what_they_always_do(self):
        self.ctl.talk = controlsmod.dictation.Talk(True, self.now[0])
        self.knob(self.LEFT)
        self.ctl.on_event(('rotate', 1, 5))
        data = self.state.data
        self.assertEqual((data['scene'], data['brightness_percent'], data['fan_percent']),
                         ('beads', 100, 30 + 5 * controlsmod.STEP_FAN))


class FollowTests(Quiet):
    """In the app itself (Controls.follows, engine.run) the page opens for a screen saver that shows without it."""

    def setUp(self):
        super().setUp()
        self.saver = Saver(on=True)                             # it shows as the app starts: restarted under it
        self.state = State(None)
        self.state.controls({'scene': 'beads'})
        self.ctl = controls(self.saver, self.state, follows=True)

    def test_the_deck_wears_its_wallpaper_under_a_screen_saver_that_shows_already(self):
        self.tick()
        self.assertEqual((self.ctl.wall.page, self.ctl.wall.seen), (True, True))
        press(self.ctl, BACK)
        self.assertEqual((self.ctl.wall.page, self.saver.ends, self.saver.showing), (False, 1, False))

    def test_after_a_key_closed_it_the_page_stays_closed_on_that_screen_saver(self):
        self.saver.stoppable = False                            # one started by hand: Back's stop does not reach it
        self.tick()
        press(self.ctl, BACK)
        for _ in range(40):
            self.tick(0.5)
        self.assertEqual((self.ctl.wall.page, self.saver.showing), (False, True))   # closed is closed, however long it shows
        self.saver.showing = False
        self.tick(0.5)
        self.saver.showing = True                               # the next one, a moment later, is a new one
        self.tick(0.5)
        self.assertTrue(self.ctl.wall.page)

    def test_back_while_one_is_still_coming_up_keeps_the_page_closed_as_it_shows_a_moment(self):
        self.saver.showing, self.saver.slow = False, True
        press(self.ctl, KEY)
        self.assertTrue(self.ctl.wall.page)
        press(self.ctl, BACK)                                   # before it showed: its stop is behind its start (control.Switch)
        self.tick(0.4)
        self.saver.showing = True                               # so it shows for a moment
        self.tick(0.4)
        self.assertFalse(self.ctl.wall.page)
        self.saver.showing = False
        self.tick(0.4)
        self.saver.showing = True                               # and one that shows within START_S of that key is still that one
        self.tick(wallpaper.START_S - 2.0)
        self.assertFalse(self.ctl.wall.page)

    def test_the_key_opens_it_again_at_once_whatever_was_closed_before(self):
        self.tick()
        press(self.ctl, BACK)
        self.assertFalse(self.saver.showing)
        self.tick(0.5)
        self.ctl.main_shown = True
        self.now[0] += numpad.QUIET_S + 0.1
        press(self.ctl, KEY)
        self.assertEqual((self.ctl.wall.page, self.saver.showing), (True, True))

    def test_a_number_pad_page_under_it_types_nothing_until_the_deck_has_drawn_it_again(self):
        self.saver.showing = False
        typer = self.ctl.typer = Mock()
        press(self.ctl, numpad.KEY)
        self.now[0] += 1.0
        self.ctl.pad_shown = self.ctl.pad.since                 # the deck has drawn the number pad page: its keys type
        press(self.ctl, 4)
        self.assertEqual(typer.tap.call_count, 1)
        for close in ('the key', 'by itself', 'back'):
            with self.subTest(close=close):
                self.saver.showing = False
                self.tick(wallpaper.START_S + 1.0)              # the screen saver before is long gone
                self.ctl.pad_shown = self.ctl.pad.since
                self.saver.showing = True                       # a screen saver started by hand: the wallpaper is over the pad
                self.tick(0.5)
                self.assertTrue(self.ctl.wall.page)
                self.assertIsNone(self.ctl.pad_shown)
                if close == 'by itself':
                    self.saver.showing = False
                    self.tick(0.3)
                else:
                    press(self.ctl, KEY if close == 'the key' else BACK)
                self.assertFalse(self.ctl.wall.page)
                self.now[0] += numpad.QUIET_S + 0.1
                press(self.ctl, 4, 5)                           # the glass still shows the wallpaper: nothing is typed
                self.assertEqual(typer.tap.call_count, 1)
                self.assertTrue(self.ctl.pad.page)
        self.ctl.pad_shown = self.ctl.pad.since                 # the deck has drawn the pad again (engine.Deck.send)
        self.now[0] += numpad.QUIET_S + 0.1
        press(self.ctl, 4)
        self.assertEqual(typer.tap.call_count, 2)


class Look:
    """A look of the tests' own in a theme's deck_wallpaper's place: what the deck does with a
    picture is judged here apart from how a theme's happens to look. One grey a theme, and a
    white square that moves a little each frame."""

    def __init__(self, grey):
        self.grey, self.asked = grey, []

    def panel(self, t):
        self.asked.append(t)
        img = Image.new('RGB', (panel.W, panel.H), (self.grey,) * 3)
        x = 100 + round(t * 60) % 400
        img.paste((255, 255, 255), (x, 500, x + 40, 540))
        return img


class DeckTests(Quiet):
    KEYS = [(40, 80, 120)] * 12

    def setUp(self):
        super().setUp()
        self.erred = io.StringIO()
        redirect = contextlib.redirect_stderr(self.erred)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)
        self.state = State(None)
        self.state.controls({'scene': 'ember'})
        self.saver = Saver()
        self.ctl = controls(self.saver, self.state)
        bank = IconBank(start=False)
        names = key_icons.THEMES + key_icons.NAMES + key_icons.SCREENS + (key_icons.MONITOR,)
        bank.frames = {name: [zlib.compress(Image.new('RGB', (160, 160), (9, 9, 9)).tobytes())] * 40 for name in names}
        bank.ready.set()
        self.fake = FakeDeck()
        self.view = deck_view.DeckView()
        self.looks = {'ember': Look(60), 'beads': Look(120), 'firefly': Look(180)}
        mine = wallpaper.Art(self.looks)                # the tests' own looks (each theme's own test judges the real one)
        with patch.object(engine.deckmod, 'Deck', return_value=self.fake), \
                patch.object(wallpaper, 'shared', Mock(return_value=mine)) as shared:
            self.deck = engine.Deck(self.ctl, bank, None, self.view)
        self.addCleanup(self.deck.close, restore=False)
        self.assertEqual((shared.call_count, self.deck.wall_art), (1, mine))    # a deck takes the app's one Art
        self.pass_()
        self.now[0] += 1.0
        self.pass_()

    def pass_(self, wait=0.0, k=1.0):
        """One pass of the keys' worker and one of the screen's, as the frame loop hands them over."""
        self.now[0] += wait
        self.fake.calls.clear()
        view = self.state.view()
        self.deck.send((self.KEYS, k, view, view['scene'], 0.5 / HZ))
        self.deck.send_lcd((0.5, engine.palette, k, view, view['scene']))
        return [call for call in self.fake.calls if call[0] != 'heal']

    def stand(self):
        """Passes until the look has stood, then the case viewer's answer."""
        for _ in range(8):
            self.pass_()
        self.now[0] += deck_view.STAND_S
        for _ in range(8):
            self.pass_()
        return self.view.answer()

    def open(self):
        press(self.ctl, KEY)
        self.assertTrue(self.ctl.wall.page)

    def shown(self, passes, **how):
        """The pictures the glass was handed over that many passes."""
        out = []
        with patch.object(self.deck.glass, 'send', lambda deck, img: out.append(img)):
            for _ in range(passes):
                self.pass_(1 / wallpaper.HZ, **how)
        return out

    def test_the_page_is_the_whole_glass_and_the_keys_are_sent_nothing(self):
        self.open()
        first = self.pass_()                                    # the keys' worker lets go; the screen's takes the glass
        self.assertEqual([call for call in first if call[0] in ('picture', 'color', 'screen')], [])
        boxes = [call[1] for call in first if call[0] == 'glass']
        self.assertEqual(boxes, [(0, 0, panel.W, 384), (0, 384, panel.W, panel.H)])     # whole, the screen and under it
        self.assertEqual(self.deck.on_page, 'wallpaper')
        for _ in range(6):
            later = self.pass_(1 / wallpaper.HZ)
            self.assertEqual({call[0] for call in later} - {'glass'}, set())
            boxes = [call[1] for call in later if call[0] == 'glass']
            self.assertTrue(boxes)                              # the square moved: a part of the glass goes,
            self.assertLess(sum((r - l) * (b - t) for l, t, r, b in boxes), panel.W * panel.H // 20)   # and a small one

    def test_the_glass_is_taken_only_once_the_keys_worker_has_let_go(self):
        self.open()
        self.fake.calls.clear()
        view = self.state.view()
        self.deck.send_lcd((0.5, engine.palette, 1.0, view, view['scene']))    # the screen's worker comes first:
        self.assertEqual([call[0] for call in self.fake.calls if call[0] != 'heal'], ['screen'])    # its usual screen,
        self.assertFalse(self.deck.glass_up)                    # and the glass is not the page's yet
        self.assertEqual({call[0] for call in self.pass_()} - {'glass'}, set())     # the keys' worker lets go, then the glass

    def test_the_picture_is_the_themes_own_for_the_time_the_page_has_been_open(self):
        self.open()
        self.pass_(0.25)
        self.pass_(0.5)
        look = self.looks['ember']
        self.assertEqual([round(t, 3) for t in look.asked], [0.25, 0.75])
        self.assertEqual((self.looks['beads'].asked, self.looks['firefly'].asked), ([], []))
        self.state.controls({'scene': 'vortex'})                # a scene that is no theme of the page's: beads' picture
        self.pass_(wallpaper.FADE_S + 0.1)
        self.pass_(0.1)
        self.assertEqual(len(self.looks['beads'].asked), 2)

    def test_a_file_that_draws_by_the_lights_clock_is_handed_the_show_time_and_no_other_is(self):
        class ByTheShow(Look):
            def panel(self, t, show):
                self.asked.append((round(t, 3), show))
                return Image.new('RGB', (panel.W, panel.H), (self.grey,) * 3)
        mine, plain = ByTheShow(90), self.looks['beads']
        self.assertTrue(wallpaper.takes_show(mine))
        self.assertFalse(wallpaper.takes_show(plain))
        self.assertFalse(wallpaper.takes_show(Mock()), 'What names no two things to be handed is handed the time alone')
        self.assertFalse(wallpaper.takes_show(object()))
        # off the deck: the show time where one is said, and the page's own time where none is
        wallpaper.drawn(mine, 2.0, 31_536_002.5)
        wallpaper.drawn(mine, 3.0)
        self.assertEqual(mine.asked, [(2.0, 31_536_002.5), (3.0, 3.0)])
        wallpaper.drawn(plain, 4.0, 31_536_004.5)
        self.assertEqual(plain.asked, [4.0])
        art = wallpaper.Art({'ember': mine, 'beads': plain})
        del mine.asked[:], plain.asked[:]
        art.panel('ember', 1.0, 500.25)
        art.panel('ember', 1.5)
        art.panel('beads', 1.0, 500.25)
        self.assertEqual((mine.asked, plain.asked), ([(1.0, 500.25), (1.5, 1.5)], [1.0]))
        self.assertEqual(art.failed, set())
        # on the deck: the lights' own clock, as each picture is made; with no such clock, the page's time
        self.deck.wall_art.arts['ember'] = mine
        self.deck.show = Mock(now=lambda at: 31_536_000.0 + at)
        self.open()
        del mine.asked[:]
        self.pass_(0.25)
        self.pass_(0.5)
        self.assertEqual(mine.asked, [(0.25, 31_536_000.0 + self.now[0] - 0.5), (0.75, 31_536_000.0 + self.now[0])])
        self.deck.show = None
        self.pass_(0.25)
        self.assertEqual(mine.asked[-1], (1.0, mine.asked[-1][1]))
        self.assertAlmostEqual(mine.asked[-1][1], 1.0, places=6)

    def test_it_is_as_bright_as_the_lights_are_set_and_back_is_never_dimmer_than_its_least(self):
        self.open()
        box = panel.key_box(BACK)
        full, half, low, off = (self.shown(1, k=k)[0] for k in (1.0, 0.5, 0.05, 0.0))
        self.assertEqual([img.convert('L').getextrema()[1] for img in (full, half)], [255, 127])
        self.assertEqual([img.crop(box).getpixel((5, 5))[0] for img in (full, half)], [60, 30])     # Back's key with the rest
        for img, least in ((low, 12), (off, 0)):
            self.assertEqual(img.crop(box).getpixel((5, 5))[0], int(60 * wallpaper.BACK_LEAST))     # and never under its least,
            img.paste((0, 0, 0), box)
            self.assertEqual(img.convert('L').getextrema()[1], least)                               # as the rest goes down
        self.assertLess(wallpaper.BACK_LEAST, 0.5)

    def test_a_change_of_theme_under_it_fades_from_the_one_picture_to_the_other(self):
        self.open()
        self.pass_(0.5)
        self.state.controls({'scene': 'firefly'})               # from the drawn deck, say: the real one's keys are the page's
        greys = [img.getpixel((10, 10))[0] for img in self.shown(round(wallpaper.FADE_S * wallpaper.HZ) + 3)]
        self.assertEqual((greys[0], greys[-1]), (60, 180))      # ember's grey, then firefly's,
        self.assertEqual(greys, sorted(greys))                  # never back,
        self.assertGreater(len(set(greys)), 12)                 # and through many steps: no pop
        self.assertLess(max(b - a for a, b in zip(greys, greys[1:])), 12)

    def test_a_second_change_in_the_middle_of_a_fade_goes_on_from_what_shows(self):
        self.open()
        self.pass_(0.5)
        self.state.controls({'scene': 'firefly'})               # ember's 60 on its way to firefly's 180,
        half = [img.getpixel((10, 10))[0] for img in self.shown(round(wallpaper.FADE_S * wallpaper.HZ / 2))]
        self.state.controls({'scene': 'beads'})                 # and half way there, beads' 120 is asked
        rest = [img.getpixel((10, 10))[0] for img in self.shown(round(wallpaper.FADE_S * wallpaper.HZ) + 3)]
        self.assertTrue(100 < half[-1] < 140, half[-1])
        self.assertLess(abs(rest[0] - half[-1]), 6)             # no jump to firefly's whole picture first,
        self.assertLess(max(abs(b - a) for a, b in zip(rest, rest[1:])), 6)
        self.assertEqual(rest[-1], 120)                         # and it ends on beads'

    def test_closing_gives_the_glass_back_black_before_a_key_is_sent(self):
        for close in (BACK, KEY):
            with self.subTest(key=close):
                self.saver.showing = False
                self.now[0] += numpad.QUIET_S + 0.5             # the deck has been quiet since the page before closed
                self.open()
                self.pass_()
                press(self.ctl, close)
                self.assertFalse(self.ctl.wall.page)
                kinds = [call[0] for call in self.pass_()]
                self.assertEqual(kinds[0], 'cleared')           # the screen's worker first: the keys' sent nothing this pass
                self.assertNotIn('picture', kinds[:kinds.index('cleared')])
                self.assertIn('screen', kinds)                  # and the screen is the gauges' again
                sent = set()
                for _ in range(12):
                    sent |= {call[1] for call in self.pass_() if call[0] == 'picture'}
                self.assertIn(KEY, sent)                        # the main page rolled back in, its keys' pictures again
                self.assertTrue(self.ctl.main_shown)
                self.assertEqual(self.deck.on_page, 'main')

    def seen(self):
        """Passes from the start of a second of the show until the drawn deck's look has stood
        (wallpaper.SEEN_EVERY_S names its stills anew each second), then the case viewer's answer."""
        self.now[0] = math.floor(self.now[0]) + 1.01
        for _ in range(4):
            self.pass_()
        self.now[0] += deck_view.STAND_S
        for _ in range(8):
            self.pass_()
        return self.view.answer()

    @staticmethod
    def grey_of(still):
        with Image.open(io.BytesIO(base64.b64decode(still))) as img:
            return img.convert('RGB').getpixel((img.width // 2, img.height // 2))

    @staticmethod
    def keyed(red):
        """A theme's picture in which each key's window and the screen have colours of their own."""
        def draw(t):
            img = Image.new('RGB', (panel.W, panel.H), (red, red, red))
            img.paste((red, 0, 0), panel.SCREEN)
            for key in range(12):
                img.paste((red, 10 + 15 * key, 200), panel.key_box(key))
            return img
        return draw

    def near(self, got, want):
        self.assertTrue(all(abs(a - b) <= 4 for a, b in zip(got, want)), (got, want))

    def test_the_drawn_deck_shows_the_wallpaper_over_the_main_page_and_a_press_goes_under_it(self):
        self.looks['ember'].panel, self.looks['beads'].panel = self.keyed(60), self.keyed(120)
        before = self.stand()
        self.assertEqual(before['page'], 'main')
        self.open()
        during = self.seen()
        self.assertEqual((during['page'], during['names']), ('main', before['names']))     # a press goes to the main page
        for key in range(12):                                   # every key its own window of the picture, the empty ones too
            self.near(self.grey_of(during['keys'][key]), (60, 10 + 15 * key, 200))
        self.assertEqual(self.view.lcd.size, (panel.W, 384))    # its screen is the picture's top
        self.assertEqual(self.view.lcd.getpixel((10, 10)), (60, 0, 0))
        self.state.controls({'scene': 'beads'})
        self.pass_()                                            # the glass begins to fade to beads,
        self.pass_(wallpaper.FADE_S + 0.1)                      # and is beads
        self.view.screen(now=self.now[0])                       # the drawn deck asks for its screen
        changed = self.seen()
        self.near(self.grey_of(changed['keys'][KEY]), (120, 10 + 15 * KEY, 200))   # the new theme's picture
        self.assertEqual(self.view.lcd.getpixel((10, 10)), (120, 0, 0))
        self.ctl.remote({'key': 'warp:open'})
        warp = self.stand()
        self.assertEqual(warp['page'], 'time-warp')            # another page under it: the drawn deck shows that page
        self.assertNotIn(changed['keys'][KEY], warp['keys'])
        self.assertEqual([call for call in self.pass_(1 / 30) if call[0] in ('picture', 'color')], [])
        self.ctl.remote({'key': 'warp:back'})
        self.near(self.grey_of(self.seen()['keys'][KEY]), (120, 10 + 15 * KEY, 200))   # the wallpaper again
        press(self.ctl, BACK)
        self.state.controls({'scene': 'ember'})
        self.assertEqual(self.stand(), before)
        self.assertFalse(self.deck.wall_seen.steady)            # closed: nothing of the picture is kept for the drawn deck
        self.assertIsNone(self.deck.wall_seen.held)
        self.assertEqual(self.deck.wall_seen.still(('wallpaper', 'ember', 0, KEY)).getpixel((5, 5)), (0, 0, 0))   # asked late: dark

    def test_the_screen_under_the_page_is_drawn_anew_each_time_the_drawn_deck_asked(self):
        self.open()
        self.pass_()
        opened = self.view.lcd
        for _ in range(5):
            self.pass_(1 / 30)
        self.assertIs(self.view.lcd, opened)                    # none while nobody reads: the page pays nothing,
        self.view.screen(now=self.now[0])
        self.pass_(1 / 30)
        self.assertIsNot(self.view.lcd, opened)                 # and for a reader a new one
        self.assertEqual(self.view.lcd.size, (panel.W, 384))

    def test_a_picture_that_fails_is_the_plain_page_with_its_back_and_the_page_goes_on(self):
        broken = Mock()
        broken.panel.side_effect = ZeroDivisionError('a broken drawing')
        self.deck.wall_art.arts['ember'] = broken
        self.open()
        img = self.shown(3)[0]
        self.assertEqual(self.said.getvalue().count("deck: the wallpaper page's ember picture failed (ZeroDivisionError"), 1)
        self.assertEqual(broken.panel.call_count, 1)            # not asked again
        self.assertEqual((img.size, img.mode), ((panel.W, panel.H), 'RGB'))
        back = img.crop(panel.key_box(BACK)).convert('L')
        self.assertGreater(ImageStat.Stat(back).extrema[0][1], 200)     # the plain page has its Back,
        self.assertGreater(ImageStat.Stat(self.shown(1, k=0.0)[0].crop(panel.key_box(BACK)).convert('L')).extrema[0][1], 80)
        self.state.controls({'scene': 'firefly'})
        self.assertEqual(self.shown(round(wallpaper.FADE_S * wallpaper.HZ) + 3)[-1].getpixel((10, 10)), (180,) * 3)  # and
        press(self.ctl, BACK)                                   # another theme's picture and the keys are as they were
        self.assertFalse(self.ctl.wall.page)

    def test_a_picture_of_the_wrong_size_and_a_file_that_does_not_load_are_the_plain_page_too(self):
        wrong = Mock()
        wrong.panel.return_value = Image.new('RGB', (panel.W, 384))
        art = wallpaper.Art({'ember': wrong})
        with patch.object(wallpaper.importlib, 'import_module', side_effect=SyntaxError('half a file')):
            pictures = [art.panel(theme, 1.0) for theme in ('ember', 'beads', 'ember', 'beads')]
        self.assertEqual({(img.size, img.mode) for img in pictures}, {((panel.W, panel.H), 'RGB')})
        self.assertEqual(self.said.getvalue().count('picture failed'), 2)       # each said once
        self.assertEqual(art.failed, {'ember', 'beads'})
        self.assertIsNot(pictures[0], pictures[2])              # and each plain page handed over is the caller's own

    def test_the_apps_one_art_makes_the_real_pictures_ready_once(self):
        with patch.object(wallpaper, '_SHARED', []), patch.object(wallpaper.Art, 'warm', autospec=True,
                                                                  side_effect=wallpaper.Art.warm) as warm:
            art = wallpaper.shared()
            self.assertIs(wallpaper.shared(), art)              # a deck that drops and is opened again is handed the same,
            self.assertEqual(warm.call_count, 1)                # and its pictures are made ready once
        for thread in threading.enumerate():
            if thread.name == 'deck-wallpaper':
                thread.join(30)
        self.assertEqual((sorted(art.arts), art.failed), (sorted(wallpaper.THEMES), set()))
        self.assertEqual(wallpaper.theme_of('vortex'), 'beads')

    OWN_FILE = ('from PIL import Image\n\nfrom ...devices.deck import panel as glass\n\n\n'
                'def panel(t):\n    return Image.new("RGB", (glass.W, glass.H), (1, 2, 3))\n\n\n'
                'def back_sign():\n    return Image.new("L", (160, 160), 255)\n')

    def own_folder(self, **files):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for theme, text in files.items():
            (folder / theme).mkdir()
            (folder / theme / 'deck_wallpaper.py').write_text(text)
        return folder

    def test_a_pcs_own_picture_of_a_theme_shows_in_place_of_the_projects(self):
        """A picture drawn for one desk is that PC's own: it is in the PC's folder, never in
        the repository, and the app shows it where it is there."""
        own = self.own_folder(ember=self.OWN_FILE)
        art = wallpaper.Art(own=own)
        self.assertEqual(art.panel('ember', 1.0).getpixel((300, 300)), (1, 2, 3))       # this PC's own,
        self.assertEqual(art.arts['beads' if art.panel('beads', 1.0) else ''].__name__,
                         'orchestratorgb.themes.beads.deck_wallpaper')                  # the project's where it has none,
        self.assertEqual((art.mine, art.failed, 'wallpaper' in self.said.getvalue()), ({'ember'}, set(), False))
        art._warm()                                                                     # and the app says so as it starts
        self.assertIn("deck: this PC's own wallpaper shows for ember\n", self.said.getvalue())
        mine = wallpaper.own_art(own, 'ember')
        self.assertEqual((mine.__package__, mine.glass), ('orchestratorgb.themes.ember', panel))     # a file of the theme,
        self.assertIsNot(mine, art.arts['ember'])                                       # loaded anew for whoever asks,
        self.assertNotIn(mine.__name__, sys.modules)                                    # and found by nobody by a name
        self.assertEqual(wallpaper.Art().panel('ember', 1.0).tobytes(),                 # with no folder named: the project's
                         wallpaper.drawn(__import__('orchestratorgb.themes.ember.deck_wallpaper', fromlist=['x']), 1.0).tobytes())

    def test_a_pcs_own_picture_that_does_not_load_is_said_once_and_the_projects_shows(self):
        own = self.own_folder(ember='def panel(t:\n', beads='import nothing_of_the_kind\n', vortex=self.OWN_FILE)
        art = wallpaper.Art(own=own)
        for theme in ('ember', 'beads', 'ember', 'firefly'):
            self.assertEqual(art.panel(theme, 1.0).size, (panel.W, panel.H))
            self.assertEqual(art.arts[theme].__name__, f'orchestratorgb.themes.{theme}.deck_wallpaper')
        said = self.said.getvalue()
        self.assertEqual((art.mine, art.failed, said.count('did not load')), (set(), set(), 2))
        self.assertIn("deck: this PC's own ember wallpaper did not load (SyntaxError at line 1); the project's shows", said)
        self.assertIn("this PC's own beads wallpaper did not load (ModuleNotFoundError at line 1)", said)
        self.assertIsNone(wallpaper.own_art(own, 'vortex'))         # only the themes that have a picture are looked for,
        self.assertIsNone(wallpaper.own_art(own / 'nowhere', 'ember'))                  # and a folder not there is none
        raising = self.own_folder(ember=self.OWN_FILE.replace('return Image.new("RGB"', 'return 1 / 0 or Image.new("RGB"'))
        art = wallpaper.Art(own=raising)
        self.assertEqual(art.panel('ember', 1.0).tobytes(), wallpaper.plain_panel().tobytes())     # one that fails as it
        self.assertEqual((art.mine, art.failed), ({'ember'}, {'ember'}))                # draws is the plain page, as any

    def test_the_app_looks_for_them_in_the_pcs_own_folder_beside_its_settings(self):
        with patch.object(engine.deckmod, 'Deck', return_value=FakeDeck()), \
                patch.object(wallpaper, 'shared', Mock(return_value=wallpaper.Art(self.looks))) as shared:
            deck = engine.Deck(self.ctl, self.deck.bank, None, None, None, Path('/a/pc/themes'))
        self.addCleanup(deck.close, restore=False)
        shared.assert_called_once_with(Path('/a/pc/themes'))
        self.assertIn("state.path.parent / wallpaper.OWN", inspect.getsource(engine.run))
        self.assertIn('presses, wall_own, show)', inspect.getsource(engine.run))
        with patch.object(wallpaper, '_SHARED', []), patch.object(wallpaper.Art, 'warm', autospec=True):
            self.assertEqual(wallpaper.shared(Path('/a/pc/themes')).own, Path('/a/pc/themes'))

    def test_while_the_pictures_are_made_the_interpreters_turns_are_short_and_then_as_they_were(self):
        """Making a theme's picture is seconds of Python: at the interpreter's usual turns the
        lights' loop beside it lost three frames in ten."""
        def turn():
            return round(sys.getswitchinterval() * 1e6)             # the interpreter keeps whole microseconds
        usual, short, seen = turn(), round(wallpaper.WARM_TURN_S * 1e6), []
        slow, broken = Mock(), Mock()
        slow.panel.side_effect = lambda t: seen.append(turn()) or Image.new('RGB', (panel.W, panel.H))
        broken.panel.side_effect = lambda t: seen.append(turn()) or 1 / 0
        self.addCleanup(sys.setswitchinterval, sys.getswitchinterval() + 5e-7)
        self.assertLess(short, usual / 10)
        for arts in ({theme: slow for theme in wallpaper.THEMES}, {theme: broken for theme in wallpaper.THEMES}):
            del seen[:]
            wallpaper.Art(arts)._warm()
            self.assertEqual(seen, [short] * len(wallpaper.THEMES))
            self.assertEqual(turn(), usual)                         # and back, whatever a picture did
        for mine in (short // 2, 7919):                             # turns already shorter are left alone, and an
            sys.setswitchinterval((mine + .5) / 1e6)                # odd number comes back as it was, to the microsecond
            wallpaper.Art({theme: slow for theme in wallpaper.THEMES})._warm()
            self.assertEqual((seen[-1], turn()), (min(mine, short), mine))

    def test_a_dictation_page_over_it_has_the_glass_first_and_gives_it_back_to_the_wallpaper(self):
        self.ctl.line = Listening()
        self.open()
        self.pass_()
        self.ctl.talk = engine.dictation.Talk(True, self.now[0])       # (no key of the real deck reaches it from this page)
        self.pass_(0.1)
        self.assertEqual((self.deck.on_page, self.deck.glass_page), ('dictation', 'dictation'))
        self.assertIsNotNone(self.deck.meter)
        self.ctl.talk = engine.dictation.Talk()
        later = self.pass_(0.1)
        self.assertEqual((self.deck.on_page, self.deck.glass_page), ('wallpaper', 'wallpaper'))
        self.assertIsNone(self.deck.meter)                      # and nothing of the voice is kept under the wallpaper
        self.assertEqual({call[0] for call in later} - {'glass'}, set())    # the glass was never the keys' in between


class Device:
    """engine.Peripheral stood in for: a device that is there or not, and counts what it is handed."""
    here, made = (), {}

    def __init__(self, name, opener=None):
        self.name, self.opening, self.reason, self.client, self.connections = name, None, None, None, 0
        self.screens = 0
        Device.made[name] = self

    def poll(self, now, wanted=True):
        return self.name in Device.here

    def submit(self, payload):
        pass

    def submit_rings(self, payload):
        pass

    def submit_lcd(self, payload):
        self.screens += 1

    def healthy(self):
        return True

    def close(self, restore):
        pass


class LoopTests(unittest.TestCase):
    """engine.run itself on a made-up PC with a deck, every device stood in for. The time is the
    loop's own waits added up, so nothing here goes by the clock."""

    def run_for(self, seconds, page, **how):
        clock = [3000.0]

        class Stop:
            def is_set(self):
                return clock[0] >= 3000.0 + seconds

            def wait(self, delay):
                clock[0] += max(delay, 0.001)       # the loop's own wait is the only thing that moves the time
                return self.is_set()

        made, real = [], engine.controlsmod.Controls

        def mocked(state, telemetry):
            ctl = real(state, telemetry, launchers={})
            ctl.shortcuts, ctl.monitor, ctl.screensaver = Mock(), Mock(on=False), Saver(on=page)
            if page:                                # the wallpaper page is open as the loop begins
                ctl.wall = wallpaper.Wall(True, clock[0], True)
            made.append(ctl)
            return ctl

        parts = ['galleon-100-sd-deck']
        Device.made, Device.here = {}, ('deck',)
        with patch.object(engine.timewarp, 'Link'), patch.object(engine.monitormod, 'ScreenRest'), \
                patch.object(engine, 'Peripheral', Device), patch.object(engine.deck_icons, 'IconBank', lambda: 'bank'), \
                patch.object(engine.controlsmod, 'Controls', mocked), patch.object(time, 'monotonic', lambda: clock[0]), \
                contextlib.redirect_stdout(io.StringIO()):
            engine.run(State(None, parts), Telemetry(parts), Stop(), None, None, None, **how)
        return made[0], Device.made['deck'].screens

    def test_the_glass_goes_at_the_pages_rate_and_the_screen_at_its_own(self):
        _, glass = self.run_for(4.0, page=True)
        _, screen = self.run_for(4.0, page=False)
        self.assertTrue(abs(glass - 4 * wallpaper.HZ) <= 2, glass)          # 30 a second while the page is open
        self.assertTrue(abs(screen - 4 * engine.LCD_HZ) <= 2, screen)       # and the screen's 18 without it
        self.assertEqual(wallpaper.FADE_S, engine.FADE_S)
        self.assertEqual(engine.GLASS_PAGES, ('dictation', 'wallpaper'))

    def test_the_page_follows_the_screen_saver_only_where_the_loop_is_told_to(self):
        self.assertIs(self.run_for(0.5, page=False)[0].follows, False)      # a tool's or a test's loop,
        self.assertIs(self.run_for(0.5, page=False, follows=True)[0].follows, True)     # and the app's own:
        self.assertIn('follows=True', inspect.getsource(__import__('orchestratorgb.engine.app', fromlist=['app'])))


class FenceTests(unittest.TestCase):
    def test_a_themes_file_reaches_the_glass_by_its_own_import_and_no_other(self):
        head = 'import math\nfrom PIL import Image\nfrom ...devices.deck import panel as glass\n'
        fine = head + 'def panel(t):\n    return Image.new("RGB", (glass.W, glass.H))\n'
        self.assertEqual(faults(fine, GLASS), [])
        self.assertTrue(faults(fine))                           # a file beside panel.py has another import, and this is not it
        for what, source in {
            'the page\'s logic': 'from ...devices.deck import wallpaper\n',
            'the deck': 'from ...devices.deck import deck\n',
            'the glass as a file beside it': 'from . import panel as glass\n',
            'the glass by another name': 'from ...devices.deck import panel\n',
            'another theme\'s pictures': 'from ..beads import backdrop\n',
            'the screen saver': 'from ...screensaver import control\n',
            'a clock': 'import time\n',
        }.items():
            with self.subTest(what=what):
                self.assertTrue(faults(source, GLASS), source)
        for what, source in {
            'starts a program': 'def panel(t):\n    Image.os.system("true")\n',
            'opens the deck': 'def panel(t):\n    return glass.Deck()\n',
            'keeps a frame from inside a call': 'def panel(t):\n    global KEPT\n    KEPT = t\n',
            'draws words': 'def panel(t):\n    ImageDraw.Draw(Image.new("L", (9, 9))).text((0, 0), "BACK")\n',
            'keeps a frame in a default': 'def panel(t, kept={}):\n    kept[t] = Image.new("L", (9, 9))\n',
            'keeps a frame in a default of a helper': 'def _made(t, *, kept=[]):\n    kept.append(t)\n',
        }.items():
            with self.subTest(what=what):
                self.assertTrue(faults(head + source, GLASS), source)


if __name__ == '__main__':
    unittest.main()
