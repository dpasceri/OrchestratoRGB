"""Tornado Mode (orchestratorgb/devices/deck/tornado.py), the deck's one easter egg: that only the real deck's
own knobs and keys begin it, enter the code or end it, through a real Controls, that
nothing that is kept changes and every fan is where it stood once it ends, the stages, and
the show's keys paced so that the deck never hangs. No deck, no hub, no network, no
graphics card: the slave is a made-up yes or no, and the clock is the test's own."""
import random
import time
import unittest
from unittest import mock
import zlib

from PIL import Image

from orchestratorgb.devices.deck import controls, deck_view, key_icons, tornado
from orchestratorgb.engine import engine
from orchestratorgb.devices.deck.deck import KEYS
from orchestratorgb.devices.deck.deck_icons import HZ, IconBank
from orchestratorgb.engine.state import State
from orchestratorgb.engine.telemetry import Telemetry
from tests.sample import LAUNCHERS

LEFT, RIGHT = 0, 1


class StormTests(unittest.TestCase):
    """The stages by themselves (tornado.Storm)."""

    def armed(self):
        """Armed at 2.0 on the test's clock, however long the hold is: the code's times below count from there."""
        return tornado.OFF.both(2.0 - tornado.ARM_S).tick(2.0, random.Random(7))

    def test_the_ten_keys_in_order_launch_it_and_the_fans_go_after_the_countdown(self):
        storm = self.armed()
        for count, key in enumerate(storm.code):
            self.assertEqual((storm.stage, storm.target, storm.done, storm.blowing), ('code', key, count, False))
            storm = storm.key(key, 3.0)
        self.assertEqual((storm.stage, storm.target, storm.count(3.0)), ('countdown', None, tornado.COUNT_S))
        self.assertFalse(storm.tick(3.0 + tornado.COUNT_S - 0.01).blowing)
        storm = storm.tick(3.0 + tornado.COUNT_S)
        self.assertEqual((storm.stage, storm.blowing), ('on', True))


class Deck(unittest.TestCase):
    """A real Controls with the clock in the test's hands and the storm's dice loaded."""

    def setUp(self):
        self.state = State(None)
        self.there, self.now = True, 100.0
        self.ctl = controls.Controls(self.state, Telemetry(), second=lambda: self.there, launchers=LAUNCHERS)
        self.ctl.clock = lambda: self.now
        for patcher in (mock.patch('builtins.print'), mock.patch.object(time, 'monotonic', lambda: self.now),
                        mock.patch.object(self.ctl.shortcuts, 'press'), mock.patch.object(self.ctl.monitor, 'press'),
                        mock.patch.object(self.ctl.screensaver, 'press')):
            self.pressed = patcher.start()
            self.addCleanup(patcher.stop)

    def after(self, seconds):
        self.now += seconds + 1e-6          # a hair more: the sums of these times are not exact
        self.ctl.tick()

    def knob(self, enc, down=True, real=True):
        self.ctl.on_event(('enc', enc, down), real)

    def hold(self, first=LEFT, apart=0.05):
        self.knob(first)
        self.now += apart
        self.knob(1 - first)

    def key(self, key, real=True):
        self.ctl.on_event(('key', key, True), real)
        self.ctl.on_event(('key', key, False), real)

    def arm(self):
        self.hold()
        self.after(tornado.ARM_S)
        self.knob(LEFT, False)
        self.knob(RIGHT, False)

    def launch(self):
        self.arm()
        for _ in range(tornado.CODE):
            self.key(self.ctl.storm.target)
            self.now += 0.3
        self.after(tornado.COUNT_S)

    def stage(self):
        return self.ctl.storm.stage


class HoldTests(Deck):
    def test_both_knobs_held_arm_it_and_one_knob_alone_never_does(self):
        self.knob(LEFT)
        self.after(10.0)
        self.assertEqual(self.stage(), 'off')
        self.knob(LEFT, False)
        self.knob(RIGHT)
        self.after(10.0)
        self.assertEqual(self.stage(), 'off')
        self.knob(LEFT)
        self.assertEqual(self.stage(), 'arming')
        self.after(tornado.ARM_S - 0.1)
        self.assertEqual(self.stage(), 'arming')
        self.after(0.1)
        self.assertEqual(self.stage(), 'code')

    def test_presses_from_the_drawn_deck_never_arm_it(self):
        self.knob(LEFT, real=False)
        self.knob(RIGHT, real=False)
        self.after(tornado.ARM_S + 1.0)
        self.assertEqual(self.stage(), 'off')
        self.knob(LEFT)                     # nor does one of them count beside a real one
        self.ctl.remote({'dial': 'right', 'press': True})
        self.assertEqual(self.stage(), 'off')


class LaunchTests(Deck):
    def test_a_press_from_the_drawn_deck_is_no_key_of_the_code_and_does_nothing_else_either(self):
        self.arm()
        target, scene = self.ctl.storm.target, self.state.data['scene']
        self.key(target, real=False)
        self.assertEqual(self.ctl.storm.done, 0)
        other = next(name for key, (name, _) in controls.THEME_KEYS.items() if name != scene)
        self.ctl.remote({'key': f'theme:{other}'})
        self.ctl.remote({'dial': 'left', 'turn': -5})
        self.assertEqual((self.state.data['scene'], self.state.data['brightness_percent']), (scene, 100))


class BlowingTests(Deck):
    def test_the_fans_knob_does_nothing_while_it_blows_and_the_rest_of_the_deck_is_its_own(self):
        self.state.dial(number=30)
        self.launch()
        self.ctl.on_event(('rotate', RIGHT, 10))
        self.knob(RIGHT)
        self.knob(RIGHT, False)
        self.after(1.0)
        self.assertEqual(self.state.data['fan_dial'], {'way': 'pc1', 'pc1': 30, 'pc2': 50, 'sync': 50})
        self.assertEqual(self.ctl.fan_level(), 1.0)
        self.ctl.on_event(('rotate', LEFT, -10))
        self.assertEqual(self.state.data['brightness_percent'], 80)

    def test_holding_both_knobs_again_ends_it_and_every_fan_is_where_it_stood(self):
        self.state.dial(number=30)
        self.state.dial(number=44, of='pc2')
        kept = self.state.snapshot()
        self.launch()
        self.after(60.0)
        self.assertTrue(self.state.blast)
        self.hold()
        self.after(tornado.STOP_S - 0.1)
        self.assertTrue(self.state.blast)
        self.after(0.1)
        self.assertEqual((self.stage(), self.state.blast), ('calm', False))
        wanted = self.state.fans_wanted()
        self.assertEqual((wanted['fan_percent'], self.state.second_percent(), self.state.snapshot()), (30, 44, kept))
        self.after(tornado.CALM_S)
        self.assertEqual(self.stage(), 'off')
        self.after(5.0)                     # the knobs are still down: that is not the next one's hold
        self.assertEqual(self.stage(), 'off')

    def test_letting_go_before_the_hold_is_through_leaves_it_on(self):
        self.launch()
        self.hold()
        self.after(tornado.STOP_S - 0.2)
        self.knob(RIGHT, False)
        self.after(5.0)
        self.assertEqual((self.stage(), self.state.blast), ('on', True))

    def test_the_hold_that_ends_it_changes_no_setting_and_works_from_any_page(self):
        self.state.controls({'brightness_percent': 40})
        self.launch()
        self.after(tornado.SHOW_S)
        self.after(5.0)
        self.key(controls.PAD_KEY)
        self.assertTrue(self.ctl.pad.page)
        self.hold(LEFT)
        self.after(tornado.STOP_S)
        self.assertEqual((self.stage(), self.state.blast, self.state.data['brightness_percent']), ('calm', False, 40))

    def test_presses_from_the_drawn_deck_never_end_it(self):
        self.launch()
        self.after(tornado.SHOW_S)
        self.ctl.remote({'dial': 'left', 'press': True})
        self.ctl.remote({'dial': 'right', 'press': True})
        self.after(tornado.STOP_S + 1.0)
        self.assertTrue(self.state.blast)

    def test_it_is_off_after_the_app_starts_anew(self):
        self.launch()
        self.assertFalse(State(None).blast)
        self.assertEqual(controls.Controls(State(None), Telemetry()).storm, tornado.OFF)


class FakeDeck:
    """deck.Deck as engine.Deck uses it (tests/test_numpad.py has the same one)."""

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

    def __getattr__(self, name):                # ping, brightness, firmware, close, ...
        return mock.Mock()


class DeckKeysTests(Deck):
    """What the deck itself is sent while the show has the keys (engine.Deck.send)."""

    def setUp(self):
        super().setUp()
        self.state.controls({'scene': 'ember'})
        bank = IconBank(start=False)
        names = key_icons.THEMES + key_icons.NAMES + key_icons.SCREENS + (key_icons.MONITOR,)
        bank.frames = {name: [zlib.compress(Image.new('RGB', (160, 160), (9, 9, 9)).tobytes())] * 40 for name in names}
        bank.ready.set()
        self.fake = FakeDeck()
        self.view = deck_view.DeckView()
        with mock.patch.object(engine.deckmod, 'Deck', return_value=self.fake):
            self.deck = engine.Deck(self.ctl, bank, None, self.view)
        self.addCleanup(self.deck.close, restore=False)
        for _ in range(8):
            self.send([(40, 80, 120)] * KEYS)

    def send(self, keys):
        self.now += 0.05
        self.fake.calls.clear()
        view = self.state.view()
        self.deck.send((keys, 1.0, view, view['scene'], 0.5 / HZ))
        return [call for call in self.fake.calls if call[0] != 'heal']

    def gaps(self):
        """Stands in for time.sleep while a test sends: the gaps after a key's colour
        are kept in the list this returns and not waited; any other sleep (the fake
        deck's reader's) is slept as ever."""
        kept, real = [], time.sleep

        def sleep(seconds):
            if seconds == engine.deckmod.RING_GAP_S:
                kept.append(seconds)
            else:
                real(seconds)
        patcher = mock.patch.object(engine.time, 'sleep', sleep)
        patcher.start()
        self.addCleanup(patcher.stop)
        return kept

    def test_the_shows_keys_are_repainted_at_a_pace_the_deck_can_take(self):
        """Twelve keys repainted 95 times a second hang the deck for five seconds (seen at
        touchdown). A key's colour is a feature write, and the deck drops those sent back
        to back."""
        self.hold()
        slept, sends = self.gaps(), []
        for step in range(95):                          # one second of frames, every key another colour each frame
            self.fake.calls.clear()
            view = self.state.view()
            self.now += 1 / 95
            self.deck.send(([(4 * (step % 60), 8, 4 * key) for key in range(KEYS)], 1.0, view, view['scene'], 0.5 / HZ))
            sends.append(len(self.fake.calls))
        passes = [count for count in sends if count]
        self.assertLessEqual(len(passes), engine.STORM_KEYS_HZ + 1)        # 15 passes of the 95, not all of them
        self.assertGreaterEqual(len(passes), engine.STORM_KEYS_HZ - 2)
        self.assertTrue(all(count <= KEYS for count in passes))
        self.assertEqual(len(slept), sum(passes))                           # every write has its gap after it
        self.assertLessEqual(engine.STORM_KEYS_HZ * KEYS * engine.deckmod.RING_GAP_S, 0.6)     # and the gaps fit in the second


if __name__ == '__main__':
    unittest.main()
