"""Tornado Mode (ledlab/tornado.py), the deck's one easter egg: what each stage takes to
begin and to end, what the two knobs and the keys do meanwhile through a real Controls,
that only the real deck's own presses count, what the fans are sent while it blows, and
that nothing that is kept changes. No deck, no hub, no network, no graphics card: the
slave is a made-up yes or no, and the clock is the test's own."""
import random
import time
import unittest
from unittest import mock
import zlib

from PIL import Image

from ledlab import controls, deck_view, engine, fan_speeds, key_icons, numpad, tornado, tornado_show
from ledlab.deck import KEYS, LCD_H, LCD_W
from ledlab.deck_icons import HZ, IconBank
from ledlab.state import State
from ledlab.telemetry import Telemetry
from tests.sample import LAUNCHERS

LEFT, RIGHT = 0, 1


class StormTests(unittest.TestCase):
    """The stages by themselves (tornado.Storm)."""

    def armed(self):
        """Armed at 2.0 on the test's clock, however long the hold is: the code's times below count from there."""
        return tornado.OFF.both(2.0 - tornado.ARM_S).tick(2.0, random.Random(7))

    def test_the_hold_that_arms_it_is_four_seconds(self):
        """The hold that arms it lasts four seconds."""
        self.assertEqual(tornado.ARM_S, 4.0)

    def launched(self):
        storm = self.armed()
        for key in storm.code:
            storm = storm.key(key, 3.0)
        return storm.tick(3.0 + tornado.COUNT_S)

    def test_a_code_is_ten_keys_of_the_deck_and_never_the_same_twice_running(self):
        for seed in range(200):
            code = tornado.code(random.Random(seed))
            self.assertEqual(len(code), tornado.CODE)
            self.assertTrue(all(0 <= key < KEYS for key in code))
            self.assertTrue(all(a != b for a, b in zip(code, code[1:])))
        self.assertEqual(tornado.CODE, 10)

    def test_both_knobs_held_long_enough_arm_it_and_letting_go_sooner_does_not(self):
        storm = tornado.OFF.both(10.0)
        self.assertEqual((storm.stage, storm.armed(10.0), storm.armed(10.0 + tornado.ARM_S / 2)), ('arming', 0.0, 0.5))
        self.assertEqual(storm.tick(10.0 + tornado.ARM_S - 0.01).stage, 'arming')
        self.assertEqual(storm.let_go(10.0 + tornado.ARM_S - 0.01).stage, 'off')
        armed = storm.tick(10.0 + tornado.ARM_S, random.Random(1))
        self.assertEqual((armed.stage, armed.done, len(armed.code)), ('code', 0, 10))
        self.assertEqual(armed.let_go(10.0 + tornado.ARM_S + 1.0), armed)     # the knobs coming up after that change nothing

    def test_the_ten_keys_in_order_launch_it_and_the_fans_go_after_the_countdown(self):
        storm = self.armed()
        for count, key in enumerate(storm.code):
            self.assertEqual((storm.stage, storm.target, storm.done, storm.blowing), ('code', key, count, False))
            storm = storm.key(key, 3.0)
        self.assertEqual((storm.stage, storm.target, storm.count(3.0)), ('countdown', None, tornado.COUNT_S))
        self.assertFalse(storm.tick(3.0 + tornado.COUNT_S - 0.01).blowing)
        storm = storm.tick(3.0 + tornado.COUNT_S)
        self.assertEqual((storm.stage, storm.blowing), ('on', True))

    def test_a_wrong_key_calls_the_launch_off(self):
        storm = self.armed()
        wrong = (storm.target + 1) % KEYS
        storm = storm.key(storm.target, 2.5).key(wrong, 2.6) if storm.code[1] != wrong else storm.key(wrong, 2.6)
        self.assertEqual((storm.stage, storm.why, storm.blowing), ('aborted', 'a wrong key', False))
        self.assertEqual(storm.tick(2.6 + tornado.ABORT_S).stage, 'off')

    def test_a_key_not_pressed_in_time_calls_the_launch_off(self):
        storm = self.armed()
        self.assertEqual(storm.tick(2.0 + tornado.KEY_S - 0.01).stage, 'code')
        late = storm.tick(2.0 + tornado.KEY_S)
        self.assertEqual((late.stage, late.why), ('aborted', 'too slow'))
        # each key has its own time: a press begins the next one's
        storm = storm.key(storm.target, 2.0 + tornado.KEY_S - 0.01)
        self.assertEqual(storm.tick(2.0 + tornado.KEY_S + 1.0).stage, 'code')

    def test_nothing_calls_the_countdown_off(self):
        storm = self.armed()
        for key in storm.code:
            storm = storm.key(key, 3.0)
        self.assertEqual(storm.key(0, 3.5).both(3.6).let_go(3.7).tick(3.8).stage, 'countdown')

    def test_it_blows_until_both_knobs_are_held_long_enough(self):
        storm = self.launched()
        self.assertTrue(storm.tick(1e6).blowing)                # for as long as nobody ends it
        self.assertIsNone(storm.stopping(100.0))
        held = storm.both(100.0)
        self.assertEqual(held.stopping(100.0 + tornado.STOP_S / 2), 0.5)
        self.assertTrue(held.tick(100.0 + tornado.STOP_S - 0.01).blowing)
        self.assertTrue(held.let_go(100.5).tick(200.0).blowing)     # let go sooner: it stays on
        ended = held.tick(100.0 + tornado.STOP_S)
        self.assertEqual((ended.stage, ended.blowing, ended.why), ('calm', False, 'ended at the deck'))
        self.assertEqual(ended.both(102.0).stage, 'calm')       # the same hold does not arm the next one
        self.assertEqual(ended.tick(100.0 + tornado.STOP_S + tornado.CALM_S).stage, 'off')

    def test_the_show_has_the_keys_from_the_hold_until_a_while_after_the_fans_went(self):
        storm = tornado.OFF
        self.assertFalse(storm.has_keys(0.0) or storm.has_knobs or storm.showing)
        storm = storm.both(0.0)
        self.assertTrue(storm.has_keys(0.1) and storm.has_knobs and storm.showing)
        storm = self.launched()
        self.assertTrue(storm.has_keys(storm.since + tornado.SHOW_S - 0.01))
        self.assertFalse(storm.has_keys(storm.since + tornado.SHOW_S))
        self.assertFalse(storm.has_knobs)                       # the brightness knob is its own again as the fans go
        self.assertTrue(storm.showing)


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

    def test_letting_either_knob_go_before_it_is_armed_ends_it(self):
        for knob in (LEFT, RIGHT):
            self.hold()
            self.after(tornado.ARM_S - 0.2)
            self.knob(knob, False)
            self.assertEqual(self.stage(), 'off')
            self.after(5.0)
            self.assertEqual(self.stage(), 'off')
            self.knob(1 - knob, False)

    def test_the_two_presses_of_a_hold_are_no_presses_of_their_own(self):
        self.state.controls({'brightness_percent': 40})
        self.state.dial(number=72)
        self.hold(LEFT)                     # the left's press put the lights to 100 %: taken back
        self.assertEqual(self.state.data['brightness_percent'], 40)
        self.knob(LEFT, False)
        self.after(1.0)                     # and the right's is not a single press that sets 50 %
        self.assertEqual((self.state.data['fan_percent'], self.state.data['brightness_percent']), (72, 40))

    def test_a_press_that_had_done_its_work_before_the_other_knob_came_down_is_taken_back_too(self):
        self.state.dial(number=72)
        self.knob(RIGHT)
        self.after(controls.DOUBLE_TAP_S + 0.1)     # a single press by now: the fans went to 50 %
        self.assertEqual(self.state.data['fan_percent'], 50)
        self.knob(LEFT)
        self.assertEqual((self.stage(), self.state.data['fan_percent']), ('arming', 72))
        self.assertEqual(self.state.data['brightness_percent'], 100)

    def test_with_the_slave_away_the_fans_press_of_a_hold_is_taken_back_as_well(self):
        self.there = False
        self.state.controls({'fan_percent': 64})
        self.hold(RIGHT)                    # there the knob's press sets 50 % at once
        self.assertEqual((self.stage(), self.state.data['fan_percent']), ('arming', 64))

    def test_a_turn_made_while_one_knob_is_down_stays(self):
        self.state.controls({'brightness_percent': 40})
        self.knob(LEFT)                     # 100 %
        self.ctl.on_event(('rotate', LEFT, -5))     # then turned down to 90 % with the knob held
        self.knob(RIGHT)
        self.assertEqual(self.state.data['brightness_percent'], 90)

    def test_a_hold_that_steps_the_dials_way_is_taken_back(self):
        self.knob(RIGHT)
        self.knob(RIGHT, False)
        self.now += 0.1
        self.knob(RIGHT)                    # the second of a double tap: the dial shows PC 2
        self.assertEqual(self.ctl.fans_face()[0], 'pc2')
        self.now += 0.03
        self.knob(LEFT)                     # but it was the hold
        self.assertEqual((self.stage(), self.ctl.fans_face()[0]), ('arming', 'pc1'))
        self.after(5.0)
        self.assertEqual(self.state.data['fan_dial']['way'], 'pc1')

    def test_presses_from_the_drawn_deck_never_arm_it(self):
        self.knob(LEFT, real=False)
        self.knob(RIGHT, real=False)
        self.after(tornado.ARM_S + 1.0)
        self.assertEqual(self.stage(), 'off')
        self.knob(LEFT)                     # nor does one of them count beside a real one
        self.ctl.remote({'dial': 'right', 'press': True})
        self.assertEqual(self.stage(), 'off')

    def test_it_is_not_armed_from_another_page(self):
        self.key(controls.PAD_KEY)
        self.assertTrue(self.ctl.pad.page)
        self.hold()
        self.assertEqual(self.stage(), 'off')

    def test_a_deck_that_was_opened_anew_holds_no_knob(self):
        self.hold()
        self.ctl.knobs_up()                 # it dropped with both knobs down and never said they came up
        self.assertEqual((self.stage(), self.ctl.down), ('off', [None, None]))
        self.knob(LEFT)
        self.assertEqual(self.stage(), 'off')


class LaunchTests(Deck):
    def test_the_code_in_order_launches_it_and_every_fan_is_sent_its_most(self):
        self.state.dial(number=30)
        self.state.dial(number=44, of='pc2')
        self.state.fan('fan-1', {'percent': 20})
        kept = self.state.snapshot()
        self.arm()
        self.assertFalse(self.state.blast)
        for count in range(tornado.CODE):
            self.assertEqual((self.stage(), self.ctl.storm.done), ('code', count))
            self.key(self.ctl.storm.target)
        self.assertEqual((self.stage(), self.state.blast), ('countdown', False))
        self.after(tornado.COUNT_S)
        self.assertEqual((self.stage(), self.state.blast), ('on', True))
        wanted = self.state.fans_wanted()
        self.assertEqual((wanted['fan_percent'], wanted['fans'], self.state.second_percent()), (100, {}, 100))
        self.assertEqual(self.state.snapshot(), kept)       # and nothing that is kept has changed

    def test_a_wrong_key_calls_it_off_and_no_fan_moves(self):
        self.arm()
        self.key((self.ctl.storm.target + 1) % KEYS)
        self.assertEqual((self.stage(), self.ctl.storm.why, self.state.blast), ('aborted', 'a wrong key', False))
        self.after(tornado.ABORT_S)
        self.assertEqual(self.stage(), 'off')

    def test_waiting_too_long_calls_it_off(self):
        self.arm()
        self.key(self.ctl.storm.target)
        self.after(tornado.KEY_S)
        self.assertEqual((self.stage(), self.ctl.storm.why), ('aborted', 'too slow'))

    def test_while_the_show_has_the_keys_none_does_its_own_job(self):
        self.arm()
        target = self.ctl.storm.target
        for key in range(KEYS):
            if key != target:
                self.arm() if self.stage() == 'off' else None
                scene = self.state.data['scene']
                self.key(key)
                self.assertEqual(self.state.data['scene'], scene)
                self.assertFalse(self.ctl.pad.page or self.ctl.warp.page)
                self.after(tornado.ABORT_S)
        self.pressed.assert_not_called()

    def test_a_press_from_the_drawn_deck_is_no_key_of_the_code_and_does_nothing_else_either(self):
        self.arm()
        target, scene = self.ctl.storm.target, self.state.data['scene']
        self.key(target, real=False)
        self.assertEqual(self.ctl.storm.done, 0)
        other = next(name for key, (name, _) in controls.THEME_KEYS.items() if name != scene)
        self.ctl.remote({'key': f'theme:{other}'})
        self.ctl.remote({'dial': 'left', 'turn': -5})
        self.assertEqual((self.state.data['scene'], self.state.data['brightness_percent']), (scene, 100))

    def test_no_knob_does_its_own_job_from_the_hold_until_the_fans_go(self):
        self.state.controls({'brightness_percent': 60})
        self.state.dial(number=30)
        self.arm()
        for _ in range(2):
            self.ctl.on_event(('rotate', LEFT, 5))
            self.ctl.on_event(('rotate', RIGHT, 5))
            self.knob(LEFT)
            self.knob(LEFT, False)
            self.knob(RIGHT)
            self.knob(RIGHT, False)
            self.assertEqual((self.state.data['brightness_percent'], self.state.data['fan_percent']), (60, 30))
            for _ in range(tornado.CODE):       # and through the countdown
                self.key(self.ctl.storm.target)
        self.after(1.0)
        self.assertEqual((self.state.data['brightness_percent'], self.state.data['fan_percent']), (60, 30))

    def test_the_main_pages_keys_wait_for_a_quiet_deck_when_the_show_gives_them_back(self):
        self.launch()
        self.after(tornado.SHOW_S)                  # the keys are the deck's own again
        self.assertFalse(self.ctl.storm.has_keys(self.now))
        scene = self.state.data['scene']
        other = next(key for key, (name, _) in controls.THEME_KEYS.items() if name != scene)
        self.now += 0.5
        self.key(other)                             # a finger still drumming: not the theme key's press
        self.assertEqual(self.state.data['scene'], scene)
        self.now += 2.0
        self.key(other)
        self.assertNotEqual(self.state.data['scene'], scene)


    def test_a_key_pressed_as_the_show_lets_the_keys_go_before_the_next_look_waits_too(self):
        """The show's hold on the keys ends by the clock; were the quiet second to begin only at the next
        look (tick, ten times a second), a key pressed in between would do its own job (a launcher key
        10 ms after the show's five seconds would launch)."""
        self.launch()
        self.now = self.ctl.storm.since + tornado.SHOW_S + 0.01        # the hold is over; no look since
        launcher = sorted(self.ctl.launchers)[0]
        self.key(launcher)
        self.assertEqual(self.ctl.shortcuts.press.call_count, 0)
        self.now += numpad.QUIET_S + 0.01
        self.key(launcher)
        self.assertEqual(self.ctl.shortcuts.press.call_count, 1)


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


class ScreenTests(Deck):
    def screen(self):
        return self.ctl.draw_overlay(Image.new('RGB', (LCD_W, LCD_H), (9, 9, 9)), 'beads')

    def test_every_stage_draws_a_whole_screen_keys_and_rings(self):
        seen = set()
        self.hold()
        moments = [0.5, tornado.ARM_S, 0.5] + [0.2] * 3
        for wait in moments:
            self.after(wait)
            seen.add(self.stage())
            self.assertEqual(self.screen().size, (LCD_W, LCD_H))
            self.assertEqual(len(tornado_show.keys(self.ctl.storm, self.now)), KEYS)
            rings = [(1.0, 2.0, 3.0)] * 8
            tornado_show.rings(rings, self.ctl.storm, self.now)
            self.assertEqual(len(rings), 8)
        for _ in range(tornado.CODE):
            self.key(self.ctl.storm.target)
        for wait in (0.5, tornado.COUNT_S, 1.0, tornado.SHOW_S):
            self.after(wait)
            seen.add(self.stage())
            self.assertEqual(self.screen().size, (LCD_W, LCD_H))
            self.assertEqual(len(tornado_show.keys(self.ctl.storm, self.now)), KEYS)
        self.hold()
        for wait in (0.5, tornado.STOP_S, 0.5):
            self.after(wait)
            seen.add(self.stage())
            self.assertEqual(self.screen().size, (LCD_W, LCD_H))
            tornado_show.rings([(0.0, 0.0, 0.0)] * 8, self.ctl.storm, self.now)
        self.assertEqual(seen, {'arming', 'code', 'countdown', 'on', 'calm'})

    def test_the_codes_lit_key_is_the_only_key_that_is_not_dark(self):
        self.arm()
        self.now += 1.0
        keys = tornado_show.keys(self.ctl.storm, self.now)
        lit = [key for key, colour in enumerate(keys) if max(colour) > 0]
        self.assertEqual(lit, [self.ctl.storm.target])
        self.assertGreater(keys[lit[0]][1], max(keys[lit[0]][0], keys[lit[0]][2]))     # and it is green

    def test_the_gauges_and_the_show_give_way_to_each_other_and_neither_pops(self):
        """Also when the hold is let go, which ends the show from one frame to the next."""
        red, blue = Image.new('RGB', (LCD_W, LCD_H), (200, 0, 0)), Image.new('RGB', (LCD_W, LCD_H), (0, 0, 200))
        fade = controls.SHOW_FADE_S

        def at(wait):
            self.now += wait
            return self.screen().getpixel((300, 200))
        with mock.patch.object(tornado_show, 'lcd', return_value=red), mock.patch.object(self.ctl, '_gauges', return_value=blue):
            self.assertEqual(at(0.0), (0, 0, 200))                  # the gauges, as ever
            self.hold()
            self.assertEqual(at(0.0), (0, 0, 200))                  # the show's first frame is still the gauges ...
            self.assertEqual(at(fade / 2), (100, 0, 100))           # ... half way they are half each ...
            self.assertEqual(at(fade / 2 + 0.01), (200, 0, 0))      # ... and then the show has the screen
            self.assertEqual(at(0.5), (200, 0, 0))
            self.knob(LEFT, False)                                  # let go: the mode is off at once
            self.assertEqual(self.stage(), 'off')
            self.assertEqual(at(0.0), (200, 0, 0))                  # its last picture stands ...
            self.assertEqual(at(fade / 2), (100, 0, 100))           # ... while the gauges come back through it
            self.assertEqual(at(fade / 2 + 0.01), (0, 0, 200))
            self.assertIsNone(self.ctl.show_last)                   # and nothing of the show is kept
            self.assertEqual(at(5.0), (0, 0, 200))
            self.hold()                                             # the next one fades in the same way
            self.assertEqual(at(0.0), (0, 0, 200))
            self.assertEqual(at(fade + 0.01), (200, 0, 0))
        self.assertEqual(fade, 0.3)

    def test_with_no_tornado_mode_the_screen_is_the_gauges_alone(self):
        with mock.patch.object(tornado_show, 'lcd') as show, mock.patch.object(controls.Image, 'blend') as blend:
            for _ in range(3):
                self.now += 0.1
                self.assertEqual(self.screen().size, (LCD_W, LCD_H))
        show.assert_not_called()
        blend.assert_not_called()

    def test_a_show_that_fails_gives_the_gauges_back_and_takes_nothing_down(self):
        self.hold()
        with mock.patch.object(tornado_show, 'lcd', side_effect=ZeroDivisionError), mock.patch('traceback.print_exc') as said:
            for _ in range(3):
                self.assertEqual(self.screen().size, (LCD_W, LCD_H))
        said.assert_called_once()
        lights = [(1.0, 2.0, 3.0)] * KEYS
        with mock.patch.object(tornado_show, 'keys', side_effect=ZeroDivisionError), mock.patch('traceback.print_exc'), \
                mock.patch.object(engine, '_storm_said', set()):
            self.assertEqual(engine.storm_lights(tornado_show.keys, lights, self.ctl.storm, self.now), lights)
        with mock.patch.object(tornado_show, 'keys', return_value=[(0, 0, 0)] * 5), mock.patch('traceback.print_exc'), \
                mock.patch.object(engine, '_storm_said', set()):
            self.assertEqual(engine.storm_lights(tornado_show.keys, lights, self.ctl.storm, self.now), lights)

    def test_the_screen_is_told_the_fans_driven_and_their_speeds_added_up(self):
        telemetry = self.ctl.telemetry
        telemetry.put('link_sensors', {'updated_unix': time.time(), 'channels': {
            **{str(ch): {'rpm': {'status': 'ok', 'value': 1000}} for ch in (1, 2, 3)},
            '25': {'rpm': {'status': 'ok', 'value': 450}}}})      # the power supply's own fan is nobody's to drive
        telemetry.put('sensors', [{'chip': 'amdgpu', 'unit': 'rpm', 'value': 3000.0},
                                  {'chip': 'amdgpu', 'unit': '°C', 'value': 60.0},
                                  {'chip': 'nct6687', 'unit': 'rpm', 'value': 800.0}])
        self.there = False
        self.assertEqual(self.ctl.wind(), tornado.Wind(3, 3000, False, False))
        self.ctl.cards_ready = lambda: True
        self.assertEqual(self.ctl.wind(), tornado.Wind(4, 6000.0, True, False))
        self.there = True
        self.ctl.second_rpm = mock.Mock(total=mock.Mock(return_value=(11, 22000.0)))
        self.assertEqual(self.ctl.wind(), tornado.Wind(15, 28000.0, True, True))
        self.ctl.second_rpm.total.assert_called_with(100)

    def test_a_slaves_graphics_card_is_counted_while_that_pc_is_told_of_tornado_mode(self):
        """Its three fans at their most, as read on a real card (docs/windows/keeper.md).
        Nothing comes back to say they turn: they are counted as told, like that PC's other fans."""
        slaves = mock.Mock()
        slaves.report.return_value = [{'map': {'devices': [{'name': 'AB12-1', 'kind': 'qx'}, {'name': '7550-1', 'kind': 'aorus'}]}}]
        second = fan_speeds.Second(slaves, '/nonexistent/fan-sizes.json', clock=lambda: 0.0)
        own = fan_speeds.rpm_of('qx', 120, 100)
        slaves.storm.return_value = True
        self.assertEqual(second.total(100), (4, own + 3 * 3525))
        slaves.storm.return_value = False                           # it does not know the message, or its line is down
        self.assertEqual(second.total(100), (1, own))
        slaves.storm.side_effect = AttributeError                   # slaves that have no such word
        self.assertEqual(second.total(100), (1, own))
        self.assertEqual(fan_speeds.CARD_MOST, {'aorus': (3, 3525)})
        self.assertIsNone(fan_speeds.rpm_of('aorus', 120, 100))     # and it is in no speed the dial's gauge shows
        self.assertEqual(second(100), round(own / 10) * 10)

    def test_a_slaves_fans_are_counted_by_their_measured_speeds(self):
        slaves = mock.Mock()
        slaves.report.return_value = [{'map': {'devices': [{'name': 'AB12-1', 'kind': 'qx'}, {'name': '34CD-2', 'kind': 'lx'},
                                                           {'name': '34CD-13', 'kind': 'titan'}]}}]
        slaves.storm.return_value = False
        second = fan_speeds.Second(slaves, '/nonexistent/fan-sizes.json', clock=lambda: 0.0)
        count, total = second.total(100)
        self.assertEqual(count, 2)                              # a kind nobody measured is left out, never guessed
        self.assertAlmostEqual(total, fan_speeds.rpm_of('qx', 120, 100) + fan_speeds.rpm_of('lx', 120, 100))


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

    def test_while_the_show_has_the_keys_all_twelve_are_colours_and_no_picture_goes(self):
        self.assertEqual(self.deck.on_page, 'main')
        self.hold()
        painted = [(0, 0, 0)] * KEYS
        painted[7] = (20, 252, 68)
        sent = self.send(painted)
        self.assertEqual(self.deck.on_page, 'tornado')
        self.assertFalse([call for call in sent if call[0] == 'picture'])
        self.assertEqual(self.fake.colours, {key: (painted[key][0] & ~3, painted[key][1] & ~3, painted[key][2] & ~3) for key in range(KEYS)})
        for _ in range(6):
            self.send(painted)
        self.now += deck_view.STAND_S
        for _ in range(6):
            self.send(painted)
        answer = self.view.answer()
        self.assertEqual((answer['page'], answer['keys'], answer['names']), ('tornado', [None] * KEYS, [None] * KEYS))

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

    def test_the_decks_own_pages_are_sent_as_ever_with_no_gap(self):
        slept = self.gaps()
        for step in range(20):
            self.send([(4 * step, 8, 4 * key) for key in range(KEYS)])
        self.assertEqual(slept, [])

    def test_the_main_pages_pictures_come_back_when_the_hold_is_let_go(self):
        self.hold()
        self.send([(0, 0, 0)] * KEYS)
        self.knob(LEFT, False)
        pictures = set()
        for _ in range(20):
            pictures |= {key for kind, key, _ in self.send([(40, 80, 120)] * KEYS) if kind == 'picture'}
        self.assertEqual(self.deck.on_page, 'main')
        self.assertGreaterEqual(len(pictures), 9)                   # every key that has a picture has it again

    def test_a_deck_opened_anew_holds_no_knob(self):
        self.hold()
        with mock.patch.object(engine.deckmod, 'Deck', return_value=FakeDeck()):
            again = engine.Deck(self.ctl, self.deck.icons.bank if hasattr(self.deck.icons, 'bank') else IconBank(start=False), None, None)
        self.addCleanup(again.close, restore=False)
        self.assertEqual((self.stage(), self.ctl.down), ('off', [None, None]))

    def test_the_shows_keys_are_never_too_dim_to_find(self):
        self.assertEqual(engine.STORM_KEYS_LEAST, 0.4)
        self.assertEqual(engine.clamp_colors([(20.0, 255.0, 70.0)], max(0.05, engine.STORM_KEYS_LEAST)), [(8, 102, 28)])


if __name__ == '__main__':
    unittest.main()
