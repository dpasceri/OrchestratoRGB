"""Property checks for the fans' dial with its three ways (PC 1, PC 2, SYNC): the
numbers it keeps (ledlab/state.py), the knob (ledlab/controls.py) and the speed
shown for the slave's fans (ledlab/fan_speeds.py). The rules are AGENTS.md's,
"The fans' dial", the two files' own words and commit 5386af2 ("into SYNC both
PCs go to 50, and out of it both keep what it stood at"): any sequence of turns,
presses, double taps, waits, the slave coming and going and writes from the
API keeps every number in its range, steps the ways in their order, touches no
fan while the knob only steps past a way, and shows on the gauge the number the
way will have. No deck, no hub, no network: the slave is a made-up yes or
no and the clock is the test's own, in steps of 1/64 s so that no press falls
exactly on the 0.4 s of a double tap or the 0.6 s of settling."""
from contextlib import redirect_stdout
from copy import deepcopy
from functools import partial
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ledlab import controls, fan_speeds, gauges
from ledlab.state import FAN_WAYS, SYNC_STARTS, State, own_way
from ledlab.telemetry import Telemetry

from tests.props import Gen, forall, ints, lists, one_of, sampled
from tests.test_prop_state import _dial_value, json_values, whole

KNOB = 1
TICK = 1 / 64                       # the test's clock moves in these: exact in binary


def clamp(value, low, high):
    return max(low, min(high, value))


class Plain:
    """The fans' dial as AGENTS.md ("The fans' dial") and the top of controls.py say
    it, written plainly, for the knob's code to be held to. `way` and `n` are what
    the fans go by; `shown` the way the knob was stepped to and they do not go by
    yet; `press_at` a press that may yet be the first of a double tap."""

    def __init__(self, percent=50):
        self.way, self.n, self.fan_percent = 'pc1', {'pc1': percent, 'pc2': 50, 'sync': percent}, percent
        self.shown = self.stepped_at = self.press_at = None

    def own(self):
        return 'sync' if self.way == 'sync' else 'pc1'          # this PC's fans: SYNC's number in SYNC, else PC 1's

    def go(self, way):
        """The fans go by `way`: coming into SYNC both PCs go to 50, every time;
        leaving it both keep what it stood at; from one solo way to the other
        nothing moves."""
        if way == 'sync' and self.way != 'sync':
            self.n['sync'] = SYNC_STARTS
        elif way != 'sync' and self.way == 'sync':
            self.n['pc1'] = self.n['pc2'] = self.n['sync']
        self.way = way
        self.fan_percent = self.n[self.own()]

    def settle(self):
        way, self.shown = self.shown, None
        if way is not None and way != self.way:
            self.go(way)

    def number(self, value):
        self.n[self.way] = value
        self.fan_percent = self.n[self.own()]

    def own_fans(self, percent):
        """This PC's fans at `percent` (the API, or the knob while the slave is
        not on it): the number of the way that stands for them."""
        self.fan_percent = self.n[self.own()] = percent

    def turn(self, units, there):
        """A turn moves the number of the way that shows, 2 % a click, and takes that
        way at once; the knob stops at 10 for this PC and at 20 where the slave
        is on it. Without the slave, the plain knob."""
        if not there:
            self.own_fans(clamp(self.fan_percent + 2 * units, 10, 100))
            return
        self.settle()
        self.number(clamp(self.n[self.way] + 2 * units, 10 if self.way == 'pc1' else 20, 100))

    def press(self, now, there):
        """Without the slave a press sets 50 at once. With it, two presses within
        0.4 s are a double tap, which steps to the next way and changes nothing yet;
        a press alone waits for that time to pass."""
        if not there:
            self.press_at = None
            self.own_fans(50)
        elif self.press_at is not None and now - self.press_at <= controls.DOUBLE_TAP_S:
            self.press_at = None
            self.shown = FAN_WAYS[(FAN_WAYS.index(self.shown or self.way) + 1) % 3]
            self.stepped_at = now
        else:
            self.press_at = now

    def tick(self, now, there):
        """A single press sets 50 once it cannot be a double tap any more; the fans go
        by a new way 0.6 s after the last double tap; a step that was waiting when
        the slave went is dropped."""
        if self.press_at is not None and now - self.press_at > controls.DOUBLE_TAP_S:
            self.press_at = None
            if there:
                self.settle()
                self.number(50)
            else:
                self.own_fans(50)
        if self.shown is not None:
            if not there:
                self.shown = None
            elif now - self.stepped_at >= controls.SETTLE_S:
                self.settle()

    def face(self, there):
        """What the gauge shows: FANS and this PC's number without the slave;
        else the way that shows and the number it will have once the fans go by it."""
        if not there:
            return 'fans', self.fan_percent
        future = deepcopy(self)
        future.settle()
        way = self.shown or self.way
        return way, future.n[way]

    def second(self):
        return max(20, self.n['sync' if self.way == 'sync' else 'pc2'])     # never told under 20


def _event(rnd):
    roll = rnd.random()
    if roll < 0.25:
        return ('turn', rnd.choice((1, -1, 2, -2, 3, -3, 5, -5, 10, -10, 60, -60)))
    if roll < 0.38:
        return ('press',)
    if roll < 0.55:
        return ('double', rnd.choice((0, 6, 16, 24, 25)))       # the second press this many ticks after the first
    if roll < 0.85:
        return ('wait', rnd.choice((1, 4, 8, 16, 25, 26, 32, 38, 39, 48, 64, 128)))
    if roll < 0.93:
        return ('there', rnd.random() < 0.7)
    return ('api', rnd.choice((10, 11, 19, 20, 50, 99, 100, rnd.randint(10, 100))))


events = lists(Gen(_event), min_size=1, max_size=40)


class Knob:
    """The real knob: Controls on a State of its own, with the test's clock and slave.
    Its gauges are made without their warm-up thread (gauges.Dashboard, warm=False):
    the knob never draws, and a thread for each of hundreds of tries would eat the
    CPU of every test after them."""

    def __init__(self, there):
        self.state, self.now, self.there = State(None), 100.0, there
        with patch.object(controls, 'Dashboard', partial(gauges.Dashboard, warm=False)):
            self.ctl = controls.Controls(self.state, Telemetry(), second=lambda: self.there)
        self.ctl.clock = lambda: self.now
        self.commits = 0
        commit = self.state.commit

        def counted(new):
            self.commits += 1
            return commit(new)
        self.state.commit = counted

    def do(self, event, plain):
        kind = event[0]
        if kind == 'turn':
            self.ctl.on_event(('rotate', KNOB, event[1]))
            plain.turn(event[1], self.there)
        elif kind == 'press':
            self.ctl.on_event(('enc', KNOB, True))
            plain.press(self.now, self.there)
        elif kind == 'double':
            self.ctl.on_event(('enc', KNOB, True))
            plain.press(self.now, self.there)
            self.now += event[1] * TICK
            self.ctl.on_event(('enc', KNOB, True))
            plain.press(self.now, self.there)
        elif kind == 'wait':
            self.now += event[1] * TICK
            self.ctl.tick()
            plain.tick(self.now, self.there)
        elif kind == 'there':
            self.there = event[1]
        else:
            self.state.controls({'fan_percent': event[1]})
            plain.own_fans(event[1])


class KnobTests(unittest.TestCase):
    @forall(events, sampled((True, False)), runs=300)
    def test_any_sequence_on_the_knob_does_what_the_dial_is_said_to_do(self, asked, there):
        knob, plain = Knob(there), Plain()
        with redirect_stdout(io.StringIO()):
            for step, event in enumerate(asked):
                commits, face = knob.commits, knob.ctl.fans_face()[0]
                knob.do(event, plain)
                data = knob.state.data
                where = (step, event)
                self.assertEqual(data['fan_dial'], {'way': plain.way, **plain.n}, where)
                self.assertEqual(data['fan_percent'], plain.fan_percent, where)
                self.assertEqual(knob.ctl.fans_face()[:2], plain.face(knob.there), where)
                self.assertEqual(knob.state.second_percent(), plain.second(), where)
                # what holds whatever the plain reading says
                self.assertEqual(data['fan_percent'], data['fan_dial'][own_way(data['fan_dial'])], where)
                self.assertTrue(all(10 <= data['fan_dial'][way] <= 100 for way in FAN_WAYS), where)
                self.assertIn(data['fan_dial']['way'], FAN_WAYS)
                self.assertTrue(20 <= knob.state.second_percent() <= 100)
                if event[0] == 'double' and knob.there:     # one double tap: the next way, and no fan touched
                    self.assertEqual(knob.ctl.fans_face()[0], FAN_WAYS[(FAN_WAYS.index(face) + 1) % 3], where)
                    self.assertEqual(knob.commits, commits, f'{where}: stepping past a way never touches a fan')

    @forall(lists(Gen(lambda rnd: rnd.choice((1, 6, 16, 24))), min_size=3, max_size=3), events, runs=200)
    def test_round_the_whole_ring_quickly_comes_to_rest_where_it_began(self, gaps, before):
        """"Stepping past a way must never touch a fan": three double taps, each
        within 0.6 s of the last, and nothing is ever sent on, not even SYNC's 50."""
        knob, plain = Knob(True), Plain()
        with redirect_stdout(io.StringIO()):
            for event in before:
                knob.do(event, plain)
            knob.there = True
            knob.do(('wait', 128), plain)
            dial, commits = deepcopy(knob.state.data['fan_dial']), knob.commits
            for gap in gaps:
                knob.do(('double', gap), plain)
                knob.do(('wait', 8), plain)
            knob.do(('wait', 128), plain)
        self.assertEqual(knob.commits, commits)
        self.assertEqual(knob.state.data['fan_dial'], dial)


def _dial(rnd):
    return {'way': rnd.choice(FAN_WAYS), **{way: rnd.choice((10, 20, 50, 100, rnd.randint(10, 100))) for way in FAN_WAYS}}


def stood(dial):
    """A State standing on this dial, as if it had been kept so."""
    state = State(None)
    state.data['fan_dial'] = dict(dial)
    state.data['fan_percent'] = dial[own_way(dial)]
    return state


class DialNumbersTests(unittest.TestCase):
    @forall(Gen(_dial), sampled(FAN_WAYS), runs=400)
    def test_into_sync_fifty_out_of_it_what_it_stood_at_and_solo_to_solo_nothing(self, dial, way):
        """state.py, State.dial: "Coming into the way sync, both PCs go to SYNC_STARTS;
        leaving it, both keep what it stood at as their own"; commit 5386af2: "From PC
        1 to PC 2 nothing moves", and saying the way it is in already is no change."""
        state = stood(dial)
        writes = []
        state.commit = lambda new, commit=state.commit: (writes.append(new), commit(new))[1]
        state.dial(way=way)
        now = state.data['fan_dial']
        if way == dial['way']:
            self.assertEqual(now, dial)
            self.assertEqual(writes, [])
        elif way == 'sync':
            self.assertEqual(now, {**dial, 'way': 'sync', 'sync': 50})
        elif dial['way'] == 'sync':
            self.assertEqual(now, {'way': way, 'pc1': dial['sync'], 'pc2': dial['sync'], 'sync': dial['sync']})
        else:
            self.assertEqual(now, {**dial, 'way': way})
        self.assertEqual(state.data['fan_percent'], now[own_way(now)])
        self.assertEqual(state.second_percent(), max(20, now['sync' if way == 'sync' else 'pc2']))

    @forall(Gen(_dial), sampled((None,) + FAN_WAYS), sampled((9, 10, 11, 49, 50, 100, 101, 0, -5, 44.0, True, '50', None)), runs=400)
    def test_a_number_moves_only_its_own_way_and_this_pcs_fans_only_when_theirs(self, dial, of, number):
        """A number from 10 to 100 for the way `of` (the way that stands when not
        said): only that number moves, and this PC's fans with it when it is theirs.
        Anything else is a ValueError and nothing moves."""
        state = stood(dial)
        before = deepcopy(state.data)
        if number is None:
            return
        if type(number) is not int or not 10 <= number <= 100:
            with self.assertRaises(ValueError):
                state.dial(number=number, of=of)
            self.assertEqual(state.data, before)
            return
        state.dial(number=number, of=of)
        which = of or dial['way']
        self.assertEqual(state.data['fan_dial'], {**dial, which: number})
        self.assertEqual(state.data['fan_percent'], number if which == own_way(dial) else before['fan_percent'])

    @forall(one_of(json_values(), Gen(_dial_value)), runs=300)
    def test_whatever_the_dials_file_says_this_pcs_fans_go_on_at_the_settings_number(self, written):
        """state.py, State.__init__: "Whatever the file says, this PC's fans go on at
        the settings' fan_percent"; a dial file that is not one starts the dial anew."""
        with tempfile.TemporaryDirectory(prefix='prop-dial-') as folder:
            path = Path(folder) / 'settings.json'
            State(path).controls({'fan_percent': 38})
            (Path(folder) / 'fan-dial.json').write_text(json.dumps(written))
            dial = State(path).data['fan_dial']
        self.assertEqual(dial[own_way(dial)], 38)
        self.assertTrue(all(10 <= dial[way] <= 100 for way in FAN_WAYS))
        if (isinstance(written, dict) and set(written) == {'way', *FAN_WAYS} and isinstance(written['way'], str)
                and written['way'] in FAN_WAYS and all(whole(written[way], 10, 100) for way in FAN_WAYS)):
            self.assertEqual(dial, {**written, own_way(written): 38})
        else:
            self.assertEqual(dial, {'way': 'pc1', 'pc1': 38, 'pc2': 50, 'sync': 38})


MEASURED = tuple(fan_speeds.MEASURED)


class SpeedTests(unittest.TestCase):
    @forall(sampled(MEASURED), ints(1, 100), ints(1, 100), runs=500)
    def test_a_fan_turns_no_slower_at_a_higher_percent(self, fan, a, b):
        """fan_speeds.py: between two measured percents the speed is on the line
        between them, outside them scaled from the nearest: so it never falls as the
        percent rises, and it is what was measured at a measured percent."""
        low, high = sorted((a, b))
        slow, fast = fan_speeds.rpm_of(*fan, low), fan_speeds.rpm_of(*fan, high)
        self.assertGreater(slow, 0)
        self.assertLessEqual(slow, fast)
        measured = dict(fan_speeds.MEASURED[fan])
        if low in measured:
            self.assertEqual(slow, measured[low])

    @forall(sampled(MEASURED), ints(1, 99), runs=300)
    def test_the_speed_has_no_jumps(self, fan, percent):
        """One percent more never adds more than the steepest measured step allows."""
        points = fan_speeds.MEASURED[fan]
        steepest = max([points[0][1] / points[0][0], points[-1][1] / points[-1][0]]
                       + [(b - a) / (q - p) for (p, a), (q, b) in zip(points, points[1:])])
        step = fan_speeds.rpm_of(*fan, percent + 1) - fan_speeds.rpm_of(*fan, percent)
        self.assertLessEqual(step, steepest + 1e-9)

    @forall(lists(Gen(lambda rnd: (rnd.choice(('qx', 'lx', 'rx', 'titan', 'cap', 'aorus')), rnd.choice((120, 140, 92, 120.0)))), max_size=16),
            ints(-5, 100), runs=400)
    def test_the_mean_is_a_round_ten_near_the_measured_fans_and_none_without_any(self, fans, percent):
        """mean_rpm: the mean over the fans that have a measured speed, to the nearest
        ten; None when none of them has. "A kind and size nobody measured has no speed
        here: it is left out, never guessed.\""""
        speeds = [fan_speeds.rpm_of(kind, size, percent) for kind, size in fans]
        known = [speed for speed in speeds if speed is not None]
        mean = fan_speeds.mean_rpm(fans, percent)
        if not known:
            self.assertIsNone(mean)
            return
        self.assertEqual(mean % 10, 0)
        self.assertLessEqual(abs(mean - sum(known) / len(known)), 5 + 1e-9)

    @forall(json_values(), runs=300)
    def test_the_sizes_file_gives_sizes_or_nothing_whatever_it_holds(self, written):
        """fan_speeds.sizes: "Read only; {} when there is no such file or it is not one":
        for any JSON in the file, a dict of names to 120 or 140 and no fault."""
        with tempfile.TemporaryDirectory(prefix='prop-sizes-') as folder:
            path = Path(folder) / 'fan-sizes.json'
            path.write_text(json.dumps({'sizes': written} if isinstance(written, dict) else written))
            said = fan_speeds.sizes(path)
        self.assertIsInstance(said, dict)
        self.assertTrue(all(isinstance(name, str) and size in (120, 140) for name, size in said.items()))

    def test_a_sizes_file_nested_too_deep_to_read_is_none_either(self):
        """fan_speeds.sizes: "{} when ... it is not one": a file nested deeper than JSON
        can be read (RecursionError) is not one either."""
        with tempfile.TemporaryDirectory(prefix='prop-sizes-') as folder:
            path = Path(folder) / 'fan-sizes.json'
            path.write_text('[' * 10**6 + ']' * 10**6)
            self.assertEqual(fan_speeds.sizes(path), {})


if __name__ == '__main__':
    unittest.main()
