"""The fans' dial with its three ways (PC 1, PC 2, SYNC): SYNC's own rule in the numbers
it keeps (orchestratorgb/engine/state.py) and a slave never told under the fans' floor, stepping the knob
(orchestratorgb/devices/deck/controls.py) past a way never touching a fan, and with no slave on the dial the knob
and the screen's gauge (orchestratorgb/devices/deck/gauges.py) as on a PC alone; and PC 2's fans as its gauge
counts them (orchestratorgb/map/fan_speeds.py), each at the size its owner said. No deck, no hub, no network: the
slave is a made-up yes or no, and its map a made-up one."""
import json
import os
import tempfile
import time
import unittest
from unittest import mock

from orchestratorgb.devices.deck import controls
from orchestratorgb.engine.state import State
from orchestratorgb.engine.telemetry import Telemetry
from orchestratorgb.map import fan_speeds

KNOB, PRESS = 1, ('enc', 1, True)


def turn(clicks):
    return ('rotate', KNOB, clicks)


class DialNumbersTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = os.path.join(self.folder.name, 'settings.json')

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

    def test_a_slave_is_never_told_under_twenty(self):
        state = State(self.path)
        state.dial(way='sync', number=12)
        self.assertEqual((state.data['fan_percent'], state.second_percent()), (12, 20))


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


class GaugeTests(unittest.TestCase):
    """What the screen's fan gauge is handed, and that with no slave on the dial it is drawn as without the dial."""

    def setUp(self):
        try:
            from PIL import Image
            from orchestratorgb.devices.deck import gauges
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


class SlaveSizesTests(unittest.TestCase):
    """PC 2's fans as its gauge counts them: the kinds from this master's copy of its map, the sizes
    from the viewer's file, and a size nobody measured left out of the speed, never taken for a 120."""

    class Slaves:
        """A master's slaves as fan_speeds.Second reads them: one, with three QX fans in its map."""

        def report(self):
            return [{'map': {'devices': [{'name': f'AB12-{n}', 'kind': 'qx'} for n in (1, 2, 3)]}}]

    def test_a_fan_said_to_be_a_200_is_a_200_and_has_no_speed_until_one_is_measured(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'fan-sizes.json')
            with open(path, 'w', encoding='utf-8') as file:
                json.dump({'version': 1, 'sizes': {'AB12-1': 200, 'AB12-2': 140, 'AB12-3': 130}}, file)
            self.assertEqual(fan_speeds.SIZES, (120, 140, 200))
            self.assertEqual(fan_speeds.sizes(path), {'AB12-1': 200, 'AB12-2': 140})       # a size that is none of them: not read
            self.assertEqual(fan_speeds.Second(self.Slaves(), path).known(), [('qx', 200), ('qx', 140), ('qx', 120)])
        table = {('qx', 120): ((20, 400), (100, 2000)), ('qx', 140): ((20, 350), (100, 1700))}
        self.assertIsNone(fan_speeds.rpm_of('qx', 200, 100, table))
        self.assertEqual(fan_speeds.mean_rpm([('qx', 200), ('qx', 140), ('qx', 120)], 100, table), 1850)    # the 200 left out
        self.assertIsNone(fan_speeds.mean_rpm([('qx', 200)], 100, table))


if __name__ == '__main__':
    unittest.main()
