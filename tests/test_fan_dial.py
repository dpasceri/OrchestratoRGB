"""The fans' dial with its three ways (PC 1, PC 2, SYNC): the numbers it keeps
(ledlab/state.py), the knob (ledlab/controls.py), the speed shown for the slave's
fans (ledlab/fan_speeds.py) and what the gauge is handed (ledlab/gauges.py). No deck, no
hub, no network: the slave is a made-up yes or no."""
import json
import os
import tempfile
import time
import unittest
from unittest import mock

from ledlab import controls, fan_speeds, state as statemod
from ledlab.state import State
from ledlab.telemetry import Telemetry

KNOB, PRESS = 1, ('enc', 1, True)


def turn(clicks):
    return ('rotate', KNOB, clicks)


class DialNumbersTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = os.path.join(self.folder.name, 'settings.json')

    def test_a_settings_file_of_before_loads_and_every_number_starts_where_the_fans_stand(self):
        with open(self.path, 'w') as file:
            json.dump({'scene': 'beads', 'brightness_percent': 100, 'fan_percent': 44, 'fans': {}, 'lighting': {}}, file)
        state = State(self.path)
        self.assertEqual(state.data['fan_dial'], {'way': 'pc1', 'pc1': 44, 'pc2': 50, 'sync': 44})
        self.assertEqual(state.data['fan_percent'], 44)

    def test_the_settings_file_keeps_its_shape_and_the_dial_has_a_file_of_its_own(self):
        state = State(self.path)
        state.dial(way='pc2', number=36)
        with open(self.path) as file:
            self.assertEqual(sorted(json.load(file)), ['brightness_percent', 'fan_percent', 'fans', 'lighting', 'scene'])
        with open(os.path.join(self.folder.name, 'fan-dial.json')) as file:
            self.assertEqual(json.load(file), {'way': 'pc2', 'pc1': 50, 'pc2': 36, 'sync': 50})
        # a program on older code still reads the settings file
        with open(self.path) as file:
            statemod.fields(json.load(file), ('scene', 'brightness_percent', 'fan_percent', 'fans', 'lighting'),
                            ('scene', 'brightness_percent', 'fan_percent', 'fans', 'lighting'))

    def test_into_sync_both_go_to_fifty_and_out_of_it_both_keep_what_it_stood_at(self):
        """Into SYNC both go back to 50, every time; out of it, each solo way keeps whatever
        SYNC stood at."""
        state = State(self.path)
        state.dial(number=14)                               # PC 1
        state.dial(number=100, of='pc2')
        self.assertEqual((state.data['fan_percent'], state.second_percent()), (14, 100))   # solo: each on its own
        state.dial(way='pc2')                               # from one solo way to the other nothing moves
        self.assertEqual((state.data['fan_percent'], state.second_percent()), (14, 100))
        state.dial(way='sync')
        self.assertEqual((state.data['fan_percent'], state.second_percent()), (50, 50))    # into sync: both at 50
        state.dial(number=44)
        self.assertEqual((state.data['fan_percent'], state.second_percent()), (44, 44))    # one number for both
        state.dial(way='pc1')
        self.assertEqual(state.data['fan_dial'], {'way': 'pc1', 'pc1': 44, 'pc2': 44, 'sync': 44})     # out of it: each keeps it
        state.dial(number=30)
        self.assertEqual((state.data['fan_percent'], state.second_percent()), (30, 44))    # and is its own again
        state.dial(way='sync')
        self.assertEqual((state.data['fan_percent'], state.second_percent()), (50, 50))    # into sync again: 50 again, every time
        state.dial(way='pc2')
        self.assertEqual((state.data['fan_percent'], state.second_percent()), (50, 50))    # left at 50: both keep 50

    def test_a_restart_in_sync_is_not_coming_into_it(self):
        state = State(self.path)
        state.dial(way='sync')
        state.dial(number=28)
        again = State(self.path)
        self.assertEqual((again.data['fan_dial']['sync'], again.data['fan_percent'], again.second_percent()), (28, 28, 28))
        again.dial(way='sync')                              # nor is saying the way it is already in
        self.assertEqual(again.data['fan_dial']['sync'], 28)

    def test_it_all_stands_after_a_restart(self):
        state = State(self.path)
        state.dial(way='sync', number=28)
        state.dial(number=40, of='pc2')
        again = State(self.path)
        self.assertEqual(again.data['fan_dial'], {'way': 'sync', 'pc1': 50, 'pc2': 40, 'sync': 28})
        self.assertEqual(again.data['fan_percent'], 28)

    def test_whoever_sets_fan_percent_sets_the_number_this_pcs_fans_go_by(self):
        state = State(self.path)
        state.controls({'fan_percent': 60})                 # the API, Home Assistant's slider: in PC 1 it is PC 1's
        self.assertEqual(state.data['fan_dial']['pc1'], 60)
        state.dial(way='sync')
        state.fan(None, {'percent': 24})                    # ... and in SYNC it is the one number
        self.assertEqual((state.data['fan_dial']['sync'], state.data['fan_percent'], state.data['fan_dial']['pc1']), (24, 24, 60))
        state.dial(way='pc2')                               # out of sync both keep 24; in PC 2 this PC's fans are on PC 1's number
        state.controls({'fan_percent': 70})
        self.assertEqual((state.data['fan_dial']['pc1'], state.data['fan_dial']['pc2']), (70, 24))

    def test_a_number_of_this_pcs_fans_is_one_command_for_all_of_them(self):
        state = State(self.path)
        state.fan('fan-1', {'percent': 80})
        state.dial(number=40, of='pc2')                     # the slave's number is none of this PC's fans' business
        self.assertEqual(state.data['fans'], {'fan-1': {'percent': 80}})
        state.dial(number=44)                               # this PC's is: no fan keeps a setting of its own
        self.assertEqual(state.data['fans'], {})

    def test_a_slave_is_never_told_under_twenty(self):
        state = State(self.path)
        state.dial(way='sync', number=12)
        self.assertEqual((state.data['fan_percent'], state.second_percent()), (12, 20))

    def test_what_is_not_a_way_or_a_number_changes_nothing(self):
        state = State(self.path)
        before = dict(state.data['fan_dial'])
        for bad in (dict(way='both'), dict(number=9), dict(number=101), dict(number=44.0), dict(number=True), dict(number=40, of='pc3')):
            with self.subTest(bad), self.assertRaises(ValueError):
                state.dial(**bad)
        self.assertEqual(state.data['fan_dial'], before)

    def test_a_dial_file_that_is_not_one_starts_the_dial_anew(self):
        State(self.path).controls({'fan_percent': 38})
        for text in ('', 'nope', '[]', '{"way":"pc1"}', '{"way":"up","pc1":50,"pc2":50,"sync":50}', '{"way":"pc1","pc1":5,"pc2":50,"sync":50}',
                     '{"way":"pc1","pc1":50,"pc2":50,"sync":50,"more":1}'):
            with open(os.path.join(self.folder.name, 'fan-dial.json'), 'w') as file:
                file.write(text)
            self.assertEqual(State(self.path).data['fan_dial'], {'way': 'pc1', 'pc1': 38, 'pc2': 50, 'sync': 38}, text)

    def test_the_settings_fan_percent_is_what_this_pcs_fans_go_on_at_whatever_the_dial_file_says(self):
        State(self.path).dial(way='sync', number=30)
        with open(self.path) as file:
            saved = json.load(file)
        with open(self.path, 'w') as file:
            json.dump(dict(saved, fan_percent=66), file)    # set by hand, or by a program on older code
        self.assertEqual(State(self.path).data['fan_dial']['sync'], 66)

    def test_a_way_that_could_not_be_saved_is_not_there_after_a_restart(self):
        """From PC 1 at 30 into SYNC: the dial's file is written, then the settings' cannot
        be, and the change is refused. After a restart the dial stands where it stood, not
        in SYNC at 30: a way never accepted, and a SYNC that did not start at 50."""
        real = statemod.atomic_json

        def settings_fail(target, value, *more):
            if os.path.basename(target) == 'settings.json':
                raise OSError('disk full')
            return real(target, value, *more)
        for way in ('pc1', 'pc2'):                          # from PC 1, and from PC 2 with PC 1 at 30
            with self.subTest(way):
                path = os.path.join(self.folder.name, way, 'settings.json')
                state = State(path)
                state.dial(way=way)
                state.dial(number=30, of='pc1')
                before = state.snapshot()
                with mock.patch('ledlab.state.atomic_json', side_effect=settings_fail), self.assertRaises(OSError):
                    state.dial(way='sync')
                self.assertEqual(state.snapshot(), before)          # refused, as a failed save must be
                self.assertEqual(State(path).snapshot(), before)    # and not there after a restart either


class KnobTests(unittest.TestCase):
    """The right knob. `there` is whether the slave's fans are on the dial; the clock
    is the test's own."""

    def setUp(self):
        self.state = State(None)
        self.there, self.now = True, 100.0
        self.ctl = controls.Controls(self.state, Telemetry(), second=lambda: self.there)
        self.ctl.clock = lambda: self.now

    def after(self, seconds):
        self.now += seconds
        self.ctl.tick()

    def double_tap(self, apart=0.15):
        self.ctl.on_event(PRESS)
        self.now += apart
        self.ctl.on_event(PRESS)

    def face(self):
        return self.ctl.fans_face()[:2]

    def test_a_double_tap_steps_pc1_pc2_sync_and_round_again(self):
        self.assertEqual(self.face(), ('pc1', 50))
        seen = []
        for _ in range(4):
            self.double_tap()
            seen.append(self.face()[0])
            self.after(1.0)
        self.assertEqual(seen, ['pc2', 'sync', 'pc1', 'pc2'])
        self.assertEqual(self.state.data['fan_dial']['way'], 'pc2')

    def test_two_presses_are_a_double_tap_up_to_four_tenths_of_a_second_apart(self):
        self.assertEqual(controls.DOUBLE_TAP_S, 0.4)        # this desktop's own double-click time
        self.double_tap(apart=0.39)
        self.assertEqual(self.face()[0], 'pc2')
        self.after(1.0)
        self.state.dial(number=30)
        self.double_tap(apart=0.41)                         # too far apart: two single presses
        self.assertEqual(self.face()[0], 'pc2')
        self.after(0.5)
        self.assertEqual(self.face(), ('pc2', 50))          # and each of them a press: 50

    def test_a_single_press_sets_fifty_once_it_cannot_be_a_double_tap_any_more(self):
        self.state.dial(number=30)
        self.ctl.on_event(PRESS)
        self.after(0.39)
        self.assertEqual(self.face(), ('pc1', 30))          # not yet: a second press may still come
        self.after(0.02)
        self.assertEqual(self.face(), ('pc1', 50))
        self.assertEqual(self.state.data['fan_percent'], 50)

    def test_the_fans_follow_a_new_way_six_tenths_of_a_second_after_the_last_double_tap(self):
        self.state.dial(number=44)
        self.state.dial(number=30, of='sync')
        self.double_tap()                                   # PC 2
        self.after(0.2)
        self.double_tap()                                   # SYNC, on the way past PC 2
        self.assertEqual(self.face(), ('sync', 50))         # the gauge shows it at once, with the 50 it will begin at
        self.after(0.55)
        self.assertEqual((self.state.data['fan_dial']['way'], self.state.data['fan_percent']), ('pc1', 44))   # the fans not yet
        self.after(0.1)
        self.assertEqual((self.state.data['fan_dial']['way'], self.state.data['fan_percent']), ('sync', 50))
        self.assertEqual(self.state.second_percent(), 50)   # both PCs

    def test_stepping_past_a_way_never_touches_a_fan(self):
        self.state.dial(number=44)
        self.state.dial(number=30, of='sync')
        changes = []
        commit = self.state.commit
        self.state.commit = lambda new: (changes.append((new['fan_percent'], new['fan_dial']['way'])), commit(new))[1]
        for _ in range(3):                                  # PC 2, SYNC, PC 1: round the whole ring, quickly
            self.double_tap(apart=0.1)
            self.after(0.1)
        self.after(2.0)
        self.assertEqual(changes, [])                       # it came to rest where it began: nothing was ever sent on
        self.assertEqual(self.state.data['fan_dial'], {'way': 'pc1', 'pc1': 44, 'pc2': 50, 'sync': 30})   # not even SYNC's 50: it never stood there

    def test_the_gauge_shows_the_number_a_way_will_have_before_the_fans_go_by_it(self):
        self.state.dial(number=14)
        self.state.dial(number=100, of='pc2')
        self.double_tap()
        self.assertEqual(self.face(), ('pc2', 100))         # solo to solo: its own number
        self.after(1.0)
        self.double_tap()
        self.assertEqual(self.face(), ('sync', 50))         # into SYNC: 50, though the fans have not followed
        self.assertEqual((self.state.data['fan_percent'], self.state.second_percent()), (14, 100))
        self.after(1.0)
        self.ctl.on_event(turn(-3))                         # SYNC at 44
        self.double_tap()
        self.assertEqual(self.face(), ('pc1', 44))          # out of SYNC: what SYNC stood at, which PC 1 keeps
        self.assertEqual(self.state.data['fan_dial']['pc1'], 14)                # ... once the fans go by it
        self.after(1.0)
        self.assertEqual(self.state.data['fan_dial'], {'way': 'pc1', 'pc1': 44, 'pc2': 44, 'sync': 44})

    def test_a_turn_right_after_stepping_into_sync_starts_from_fifty(self):
        self.state.dial(number=14)
        self.double_tap()
        self.after(1.0)
        self.double_tap()                                   # SYNC shows; the fans have not followed
        self.ctl.on_event(turn(2))
        self.assertEqual((self.face(), self.state.data['fan_percent'], self.state.second_percent()), (('sync', 54), 54, 54))

    def test_a_turn_moves_the_number_of_the_way_that_shows_and_takes_that_way_at_once(self):
        self.double_tap()                                   # PC 2 shows; the fans have not followed
        self.ctl.on_event(turn(-7))
        self.assertEqual(self.state.data['fan_dial'], {'way': 'pc2', 'pc1': 50, 'pc2': 36, 'sync': 50})
        self.assertEqual((self.state.data['fan_percent'], self.state.second_percent()), (50, 36))
        self.ctl.on_event(turn(3))
        self.assertEqual(self.face(), ('pc2', 42))

    def test_the_knob_stops_at_ten_for_this_pc_and_at_twenty_where_a_slave_is_on_it(self):
        self.ctl.on_event(turn(-60))
        self.assertEqual(self.face(), ('pc1', 10))
        for way in ('pc2', 'sync'):
            self.double_tap()
            self.after(1.0)
            self.ctl.on_event(turn(-60))
            self.assertEqual(self.face(), (way, 20))
            self.ctl.on_event(turn(60))
            self.assertEqual(self.face(), (way, 100))

    def test_while_no_slave_is_on_the_dial_the_knob_is_the_one_it_always_was(self):
        self.there = False
        self.assertEqual(self.ctl.fans_face(), ('fans', 50, None))
        self.ctl.on_event(turn(3))
        self.assertEqual(self.state.data['fan_percent'], 56)
        self.ctl.on_event(PRESS)
        self.assertEqual(self.state.data['fan_percent'], 50)        # at once, as ever: no waiting for a second press
        self.ctl.on_event(turn(-2))
        self.double_tap()                                           # two presses, and nothing steps
        self.after(2.0)
        self.assertEqual((self.ctl.fans_face(), self.state.data['fan_dial']['way']), (('fans', 50, None), 'pc1'))

    def test_the_way_it_stood_in_is_there_again_when_the_slave_is(self):
        self.double_tap()
        self.after(1.0)
        self.double_tap()
        self.after(1.0)
        self.ctl.on_event(turn(-10))                        # SYNC at 30: both PCs
        self.there = False                                  # the slave is switched off
        self.assertEqual(self.ctl.fans_face(), ('fans', 30, None))  # this PC's fans stay where they are
        self.ctl.on_event(turn(5))
        self.assertEqual(self.state.data['fan_percent'], 40)
        self.there = True                                   # and back on
        self.assertEqual(self.face(), ('sync', 40))
        self.assertEqual(self.state.second_percent(), 40)

    def test_a_step_that_was_waiting_when_the_slave_went_is_dropped(self):
        self.double_tap()
        self.there = False
        self.after(1.0)
        self.there = True
        self.assertEqual((self.face()[0], self.state.data['fan_dial']['way']), ('pc1', 'pc1'))

    def test_the_gauge_is_told_how_long_ago_the_knob_was_stepped(self):
        self.assertIsNone(self.ctl.fans_face()[2])
        self.double_tap()
        self.now += 0.5
        self.assertAlmostEqual(self.ctl.fans_face()[2], 0.5)

    def test_the_left_knob_is_as_it_was(self):
        self.ctl.on_event(('rotate', 0, -5))
        self.assertEqual(self.state.data['brightness_percent'], 90)
        self.ctl.on_event(('enc', 0, True))
        self.assertEqual(self.state.data['brightness_percent'], 100)    # at once: it has no double tap

    def test_a_press_from_the_drawn_deck_goes_the_same_way(self):
        self.ctl.remote({'dial': 'right', 'press': True})
        self.now += 0.2
        self.ctl.remote({'dial': 'right', 'press': True})
        self.assertEqual(self.face()[0], 'pc2')
        self.ctl.remote({'dial': 'right', 'turn': -4})
        self.assertEqual(self.face(), ('pc2', 42))

    def test_a_slave_that_cannot_be_asked_about_is_not_there(self):
        def broken():
            raise RuntimeError('the beat has a fault')
        self.ctl.second = broken
        self.assertEqual(self.ctl.fans_face(), ('fans', 50, None))
        self.assertEqual(controls.Controls(self.state, Telemetry()).fans_face(), ('fans', 50, None))    # nor one nobody handed in


class SpeedTests(unittest.TestCase):
    FIFTEEN = [('qx', 120)] * 4 + [('qx', 140)] + [('rx', 120)] * 3 + [('lx', 120)] * 7      # a slave's fifteen fans

    def test_a_measured_percent_gives_the_speed_that_was_measured(self):
        self.assertEqual(fan_speeds.rpm_of('qx', 140, 50), 1009)        # as measured on real ones (docs/windows/keeper.md, "A slave's fans on the master's dial")
        self.assertEqual(fan_speeds.rpm_of('lx', 120, 70), 1658)
        self.assertEqual(fan_speeds.rpm_of('qx', 120, 20), 482)
        self.assertEqual(fan_speeds.rpm_of('rx', 120, 100), 2110)

    def test_between_two_measured_percents_it_is_on_the_line_between_them(self):
        self.assertAlmostEqual(fan_speeds.rpm_of('rx', 120, 55), (983 + 1209) / 2)
        self.assertAlmostEqual(fan_speeds.rpm_of('lx', 120, 22), 403 + (658 - 403) * 2 / 10)

    def test_outside_them_it_is_scaled_from_the_nearest(self):
        few = {('qx', 120): ((20, 482),), ('qx', 140): ((55, 1115), (67, 1358))}       # a table of few rows
        self.assertAlmostEqual(fan_speeds.rpm_of('qx', 120, 40, few), 964)
        self.assertAlmostEqual(fan_speeds.rpm_of('qx', 140, 100, few), 1358 * 100 / 67)
        self.assertAlmostEqual(fan_speeds.rpm_of('qx', 140, 30, few), 1115 * 30 / 55)
        self.assertAlmostEqual(fan_speeds.rpm_of('rx', 120, 10), 303 * 10 / 20)         # under the table's first row: no fan there is told so little
        self.assertLess(fan_speeds.rpm_of('qx', 140, 100), 2100)        # the top is measured: near the maker's top speed, not past it

    def test_a_140_and_a_120_of_one_kind_are_not_the_same_fan(self):
        self.assertNotEqual(fan_speeds.rpm_of('qx', 140, 55), fan_speeds.rpm_of('qx', 120, 55))

    def test_a_fan_nobody_measured_has_no_speed_and_is_left_out(self):
        self.assertIsNone(fan_speeds.rpm_of('lx', 140, 50))
        self.assertIsNone(fan_speeds.rpm_of('titan', 120, 50))
        self.assertIsNone(fan_speeds.mean_rpm([('titan', 120), ('other', 120)], 50))
        self.assertEqual(fan_speeds.mean_rpm([('qx', 140), ('titan', 120)], 50), 1010)     # the cooler does not pull the mean

    def test_the_speed_shown_is_the_mean_of_that_pcs_fans_to_the_nearest_ten(self):
        shown = fan_speeds.mean_rpm(self.FIFTEEN, 55)
        exact = (4 * (1210 + 1456) / 2 + (1009 + 1214) / 2 + 3 * (983 + 1209) / 2 + 7 * (1154 + 1406) / 2) / 15
        self.assertEqual(shown, round(exact / 10) * 10)
        self.assertEqual(shown % 10, 0)
        self.assertLess(fan_speeds.mean_rpm(self.FIFTEEN, 30), fan_speeds.mean_rpm(self.FIFTEEN, 60))

    def test_the_fans_sizes_are_read_from_the_viewers_file_and_a_fan_not_named_is_a_120(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'fan-sizes.json')
            self.assertEqual(fan_speeds.sizes(path), {})
            for text in ('nope', '[]', '{"sizes": 7}'):
                with open(path, 'w') as file:
                    file.write(text)
                self.assertEqual(fan_speeds.sizes(path), {})
            with open(path, 'w') as file:
                json.dump({'version': 1, 'sizes': {'AB12-1': 140, 'AB12-3': 120, 'AB12-9': 999}}, file)
            self.assertEqual(fan_speeds.sizes(path), {'AB12-1': 140, 'AB12-3': 120})

            class Slaves:
                def report(self):
                    return [{'machine': '1', 'live': True, 'map': {'devices': [
                        {'name': 'AB12-1', 'kind': 'qx'}, {'name': '34CD-1', 'kind': 'qx'}, {'name': '34CD-13', 'kind': 'titan'}]}}]
            now = [0.0]
            second = fan_speeds.Second(Slaves(), path, clock=lambda: now[0])
            self.assertEqual(second.fans, [])
            self.assertEqual(second(55), round((1115 + 482 * 55 / 20) / 2 / 10) * 10)       # the 140 by its own figures
            self.assertEqual(second.fans, [('qx', 140), ('qx', 120), ('titan', 120)])
            os.remove(path)
            self.assertEqual(second.fans[0], ('qx', 140))           # looked at again only every two seconds
            now[0] += 2.5
            second(55)
            self.assertEqual(second.fans[0], ('qx', 120))

    def test_a_master_that_knows_of_no_fans_there_shows_no_speed(self):
        class Nobody:
            def report(self):
                return []
        self.assertIsNone(fan_speeds.Second(Nobody(), '/nonexistent/fan-sizes.json')(50))


class GaugeTests(unittest.TestCase):
    """What the screen's fan gauge is handed, and that with no slave on the dial it is drawn as without the dial."""

    def setUp(self):
        try:
            from PIL import Image
            from ledlab import gauges
        except ModuleNotFoundError as missing:      # Pillow alone: a fault of the gauges' own fails
            if (missing.name or '').split('.')[0] != 'PIL':
                raise
            self.skipTest(f'the gauges need Pillow: {missing}')
        self.Image, self.gauges = Image, gauges

    def drawn(self, fans=None, fan=50, give=False):
        """One screen with the gauges on it, at a fixed moment."""
        dash = self.gauges.Dashboard(Telemetry(), warm=False)
        with mock.patch.object(self.gauges.time, 'monotonic', return_value=1000.0), \
                mock.patch.object(self.gauges.random, 'random', return_value=0.5):
            img = self.Image.new('RGB', (720, 384), (12, 10, 30))
            if give:
                dash.draw(img, 'beads', 80, fan, '', None, fans)
            else:
                dash.draw(img, 'beads', 80, fan)
        return img.tobytes()

    def test_with_no_slave_on_the_dial_the_screen_is_byte_for_byte_the_one_of_before(self):
        self.assertEqual(self.drawn(), self.drawn(give=True))

    def test_each_way_is_named_and_looks_its_own(self):
        before = self.drawn()
        seen = {way: self.drawn((way, None, 860), give=True) for way in ('pc1', 'pc2', 'sync')}
        self.assertEqual(len({before, *seen.values()}), 4)
        self.assertEqual(self.gauges.WAYS, {'pc1': 'PC 1', 'pc2': 'PC 2', 'sync': 'SYNC'})
        self.assertNotEqual(self.drawn(('pc2', None, 860), give=True), self.drawn(('pc2', None, 1240), give=True))     # the speed is on it
        self.drawn(('pc2', None, None), give=True)          # and with no speed to show it still draws

    def test_only_the_right_gauge_changes(self):
        before = self.Image.frombytes('RGB', (720, 384), self.drawn())
        named = self.Image.frombytes('RGB', (720, 384), self.drawn(('sync', 0.3, None), give=True))
        self.assertEqual(before.crop((0, 0, 360, 384)).tobytes(), named.crop((0, 0, 360, 384)).tobytes())

    # -- the picture of a step: the three ways in a row for a moment (gauges.WayRow) --
    WORDS = (540 - 130, 196 + 86, 540 + 130, 196 + 156)     # the words under the fans' number
    LINE = (540 - 130, 196 + 123, 540 + 130, 196 + 132)     # the line under the chosen name
    SQUARE = (540 - 170, 196 - 170, 540 + 170, 196 + 170)   # the fans' gauge's own square

    def knob(self, taps, until, start='pc1', rpm=None):
        """The screen a frame each (the LCD's 1/18 s) from 0 to `until` seconds: the knob at
        rest on `start` and stepped to the next way at each of `taps`. The fans' number is
        held, and the light running in the tube is left out (it runs past the tube's end,
        beside the words): what changes is the words. [(t, stepped, way, screen)]"""
        ways = ('pc1', 'pc2', 'sync')
        dash = self.gauges.Dashboard(Telemetry(), warm=False)
        clock = [1000.0]
        frames = []
        with mock.patch.object(self.gauges.time, 'monotonic', lambda: clock[0]), \
                mock.patch.object(self.gauges.random, 'random', return_value=0.5), \
                mock.patch.object(self.gauges.Gauge, '_flow', lambda *a: None):
            for i in range(round(until * 18) + 1):
                t = i / 18
                done = [tap for tap in taps if tap <= t + 1e-9]
                way = ways[(ways.index(start) + len(done)) % 3]
                stepped = t - done[-1] if done else None
                img = self.Image.new('RGB', (720, 384), (12, 10, 30))
                dash.draw(img, 'beads', 80, 50, '', None, (way, stepped, rpm))
                frames.append((t, stepped, way, img))
                clock[0] += 1 / 18
        return frames

    def words(self, frame):
        return frame[3].crop(self.WORDS).tobytes()

    @staticmethod
    def ink(img, y0=196 + 105, y1=196 + 125):
        """Where the white of the words lies across, in the band the word stands in (the
        dim names too, not the line in the accent nor the ticks out by the glass's edge)."""
        xs = [x for x in range(440, 641) for y in range(y0, y1) if min(img.getpixel((x, y))) > 60]
        return (min(xs), max(xs)) if xs else None

    def test_the_word_at_rest_is_the_way_centred_where_fans_stood(self):
        for way in ('pc1', 'pc2', 'sync'):
            img = self.Image.frombytes('RGB', (720, 384), self.drawn((way, None, None), give=True))
            left, right = self.ink(img)
            self.assertLessEqual(abs((left + right + 1) / 2 - 540), 1, way)
            self.assertLess(right - left, 70, way)                  # one word, not the row
        fans = self.Image.frombytes('RGB', (720, 384), self.drawn())
        self.assertLessEqual(abs(sum(self.ink(fans)) / 2 + 0.5 - 540), 1)

    def test_long_after_a_step_the_screen_is_the_one_at_rest(self):
        for way in ('pc1', 'pc2', 'sync'):
            self.assertEqual(self.drawn((way, 5.0, 860), give=True), self.drawn((way, None, 860), give=True), way)

    def test_a_double_tap_shows_the_three_ways_for_a_moment_and_by_two_seconds_the_way_alone(self):
        frames = self.knob([0.5], 2.8)
        rest = self.words(frames[0])
        tap = next(f for f in frames if f[1] is not None)
        self.assertEqual(self.words(tap), rest)                     # the instant of the tap: nothing has moved yet
        row = [f for f in frames if f[1] is not None and 0.4 <= f[1] <= 1.55]
        self.assertEqual(len({self.words(f) for f in row}), 1)      # the row stands still
        left, right = self.ink(row[0][3])
        self.assertGreater(right - left, 140)                       # three names across, not one word
        self.assertLess(max(540 - left, right - 540), 90)           # and clear of the tube's ends
        gone = [f for f in frames if f[1] is not None and f[1] >= 2.0]
        alone = self.knob([], 0.0, start='pc2')[0]
        self.assertTrue(gone)
        for f in gone:
            self.assertEqual(self.words(f), self.words(alone))     # the new way's word, at rest

    def test_the_row_comes_and_goes_and_the_line_slides_over_several_frames(self):
        frames = self.knob([0.5, 1.5], 3.6)
        rest, opened = self.words(frames[0]), self.words(next(f for f in frames if f[1] and f[1] > 0.45))
        moving = [f for f in frames if f[1] is not None and f[1] < 0.45 and f[0] < 1.5
                  and self.words(f) not in (rest, opened)]
        self.assertGreaterEqual(len(moving), 4)                     # opening
        band = lambda f: f[3].crop(self.LINE).tobytes()             # the line alone, between the names and the line under them
        stood = band(next(f for f in frames if f[0] > 1.45 and f[1] > 0.9))
        moved = band(next(f for f in frames if f[0] > 1.5 and f[1] > 0.45))
        sliding = [f for f in frames if f[0] >= 1.5 and f[1] < 0.45 and band(f) not in (stood, moved)]
        self.assertGreaterEqual(len(sliding), 3)                    # the line to the next name
        moved = self.words(next(f for f in frames if f[0] > 1.5 and f[1] > 0.45))
        after = self.words(frames[-1])
        closing = [f for f in frames if f[0] > 1.5 and 1.6 < f[1] < 2.0 and self.words(f) not in (moved, after)]
        self.assertGreaterEqual(len(closing), 4)                    # closing

    def test_a_step_while_the_row_closes_opens_it_again_from_where_it_stood(self):
        second = 41 / 18                                            # on a frame, halfway through the closing
        frames = self.knob([0.5, second], 3.2)
        before = next(f for f in frames if abs(f[0] - (second - 1 / 18)) < 1e-6)
        at = next(f for f in frames if abs(f[0] - second) < 1e-6)
        self.assertTrue(1.6 < before[1] < 1.9)
        self.assertAlmostEqual(at[1], 0.0)
        left, right = self.ink(before[3])
        again = self.ink(at[3])
        self.assertLessEqual(abs(again[0] - left) + abs(again[1] - right), 4)   # it carries on, it does not jump
        reopened = next(f for f in frames if f[1] is not None and f[0] > 2.25 and f[1] >= 0.4)
        left, right = self.ink(reopened[3])
        self.assertGreater(right - left, 140)

    def test_while_the_row_shows_only_the_fans_gauge_changes(self):
        before = self.Image.frombytes('RGB', (720, 384), self.drawn())
        for stepped in (0.0, 0.1, 0.25, 0.5, 1.7, 1.85):
            for way in ('pc1', 'pc2', 'sync'):
                after = self.Image.frombytes('RGB', (720, 384), self.drawn((way, stepped, 860), give=True))
                outside = before.copy()
                outside.paste(after.crop(self.SQUARE), self.SQUARE[:2])
                self.assertEqual(outside.tobytes(), after.tobytes(), (way, stepped))

    def test_the_rows_still_parts_are_made_before_the_first_double_tap(self):
        gauges = self.gauges
        for cache in (gauges.text_mask, gauges._row_layout, gauges._line):
            cache.cache_clear()                         # as the app starts: nothing made yet
        gauges.Dashboard.warm()
        self.drawn(('pc1', None, None), give=True)      # the number and the rest, as any screen draws them
        made = gauges.text_mask.cache_info().misses, gauges._line.cache_info().misses
        for way in ('pc1', 'pc2', 'sync'):              # the row standing, on each way
            self.drawn((way, 1.0, None), give=True)
        self.assertEqual((gauges.text_mask.cache_info().misses, gauges._line.cache_info().misses), made)

    def test_the_controls_hand_the_gauge_the_way_and_the_speed_only_while_a_slave_is_on_the_dial(self):
        there = [False]
        ctl = controls.Controls(State(None), Telemetry(), second=lambda: there[0], second_rpm=lambda percent: percent * 20)
        handed = []
        ctl.dashboard.draw = lambda *given: handed.append(given[5:]) or given[0]
        ctl.draw_overlay('screen', 'beads')
        there[0] = True
        ctl.draw_overlay('screen', 'beads')
        ctl.state.dial(way='pc2', number=36)
        ctl.draw_overlay('screen', 'beads')
        ctl.second_rpm = lambda percent: 1 / 0              # a speed that cannot be worked out is no speed, and the screen goes on
        ctl.draw_overlay('screen', 'beads')
        self.assertEqual(handed, [(None, None), (None, ('pc1', None, None)), (None, ('pc2', None, 720)), (None, ('pc2', None, None))])


if __name__ == '__main__':
    unittest.main()
