"""Time Warp's colour on the RAM and the board's sections (orchestratorgb/engine/warp_match.py).

Held here: the tint comes in over a light's own look as the fans do (fanhold.py's
times), and a light the owner set through the API is left alone."""
import time
import unittest
from unittest.mock import patch

from orchestratorgb.engine import fanhold, timewarp, warp_match
from orchestratorgb.devices import it8297, ram
from orchestratorgb.engine.state import State
from orchestratorgb.engine.telemetry import Telemetry

RED, GREEN, BLUE = (255.0, 0.0, 0.0), (0.0, 255.0, 0.0), (0.0, 60.0, 255.0)
IN, OUT, REST = fanhold.FADE_IN_S, fanhold.FADE_OUT_S, timewarp.RELEASE_S
wait = time.sleep                # the real one: a test below silences the code's own pacing


def playing(choice, scene='beads'):
    """What the engine says it plays (telemetry.playing) with this Time Warp choice."""
    return (scene, 0.0, 1.0, choice, 0)


def held(colour):
    """What the engine says it plays while the page holds the fans in `colour`."""
    return playing(('color', colour))


OFF, PICTURE = playing(None), playing(('theme', 1))


class TintInStep(unittest.TestCase):
    """The tint beside what fanhold.Hold does on the fans."""

    def test_a_colour_fades_in_as_the_fans_do(self):
        tint = warp_match.Tint()
        tint.see(held(RED), 10.0)
        self.assertEqual(tint.at(10.0), (RED, 0.0))
        shares = [tint.at(10.0 + IN * x)[1] for x in (0.25, 0.5, 0.75)]
        self.assertEqual(shares, sorted(shares))
        self.assertAlmostEqual(shares[1], 0.5)
        self.assertEqual(tint.at(10.0 + IN), (RED, 1.0))
        self.assertEqual(tint.over([(0, 100, 200)] * 2, 10.0 + IN), [RED] * 2)
        mixed = tint.over([(0, 100, 200)], 10.0 + IN / 2)[0]
        for got, want in zip(mixed, (127.5, 50.0, 100.0)):
            self.assertAlmostEqual(got, want)


class Sticks:
    """Stands in for ram.ENEDirect: what each stick was last sent, and every write."""

    def __init__(self):
        self.shown = {0: None, 1: None}
        self.writes = []

    def update_leds(self, dev, colors):
        colors = [tuple(int(part) for part in color) for color in colors]
        if colors != self.shown[dev]:
            self.writes.append((time.monotonic(), dev, colors))
        self.shown[dev] = colors

    def close(self):
        pass


GRID = [[(0, 168, 255)] * ram.RAM_LEDS_PER, [(38, 56, 255)] * ram.RAM_LEDS_PER]


class RamFollows(unittest.TestCase):
    def setUp(self):
        self.state, self.telemetry, self.sticks = State(None), Telemetry(), Sticks()
        self.out = ram.RamOutput(self.sticks, self.state, self.telemetry)
        self.clock = patch.object(ram.time, 'monotonic', return_value=100.0)
        self.now = self.clock.start()
        self.addCleanup(self.clock.stop)
        night = patch.object(ram, 'night_now', return_value=False)
        self.night = night.start()
        self.addCleanup(night.stop)

    def at(self, now):
        """Both sticks as painted for `now`: the worker paints the tint as it will stand ram.TINT_AHEAD later."""
        self.now.return_value = now - ram.TINT_AHEAD
        ram.paint(self.out, GRID)
        return [self.sticks.shown[0], self.sticks.shown[1]]

    def test_a_stick_set_through_the_api_is_left_alone(self):
        self.state.lighting({'ram-0': {'mode': 'solid', 'color': [1, 2, 3]},
                             'ram-1': {'mode': 'scene', 'brightness_percent': 50}})
        self.telemetry.playing = playing(('color', (255, 0, 130)))
        self.at(100.0)
        shown = self.at(101.0)
        self.assertEqual(shown[0], [(1, 2, 3)] * ram.RAM_LEDS_PER)
        self.assertEqual(shown[1], [(127, 0, 65)] * ram.RAM_LEDS_PER, 'its own brightness setting stays')


class Chip:
    """Records what the strip's worker sends, in order."""

    def __init__(self, *_, **__):
        self.calls = []

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.calls.append((name, args, kwargs))
        return call

    def clear_slots(self, slots, gap=0):
        self.calls.append(('clear_slots', (tuple(slots),), {}))

    def board_effects(self):
        return [(args, kwargs) for name, args, kwargs in self.calls if name == 'effect' and args[0] in it8297.BOARD_SLOTS]


if __name__ == '__main__':
    unittest.main()
