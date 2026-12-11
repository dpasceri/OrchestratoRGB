"""Tornado Mode's show (orchestratorgb/devices/deck/tornado_show.py): every door (the keys, the knobs' rings
and the screen) answers in the right shape at every stage of a whole launch and of a
launch called off, read off the doors themselves with storms moved on by hand as
controls.Controls moves them. No deck, no hub, no app: the clock is the test's own.

tests/test_tornado.py holds the stages through a real Controls; tools/tornadoview.py shows
the pictures."""
import random
import unittest

from PIL import Image

from orchestratorgb.devices.deck import tornado, tornado_show
from orchestratorgb.devices.deck.deck import KEYS, LCD_H, LCD_W, RING_STEPS

ENGINE_FPS = 95          # the keys and rings are asked every engine frame
RING_HZ = 30             # the rings are sent this often
LCD_HZ = 18              # the screen this often
THEME_RINGS = [(200.0, 40.0, 10.0), (220.0, 90.0, 0.0), (160.0, 20.0, 0.0), (240.0, 140.0, 20.0)] * 2
WIND = tornado.Wind(26, 47650.0, True, True)


def armed(at=0.0, seed=7):
    """A storm whose code began at `at` + ARM_S (the knobs held from `at`)."""
    return tornado.OFF.both(at).tick(at + tornado.ARM_S, random.Random(seed))


def launch(waits=(0.8,) * tornado.CODE):
    """[(seconds from the hold, storm)] at every engine frame of a whole launch: the hold,
    the code (each key pressed after its wait), the countdown, a while blowing, a hold to
    end it given up too soon, the hold that ends it, the calm, until it is off."""
    events = [(0.0, 'both'), (tornado.ARM_S + 0.01, 'let go')]
    t = tornado.ARM_S + 0.01
    for wait in waits:
        t += wait
        events.append((t, 'key'))
    on = t + tornado.COUNT_S
    events += [(on + 5.5, 'both'), (on + 6.3, 'let go'), (on + 8.0, 'both'),
               (on + 8.0 + tornado.STOP_S + 0.05, 'let go')]
    return play(events, on + 8.0 + tornado.STOP_S + tornado.CALM_S + 0.5)


def abort(wrong=True):
    """The same for a launch called off after three keys: a wrong key, or none in time."""
    events = [(0.0, 'both'), (tornado.ARM_S + 0.01, 'let go')]
    t = tornado.ARM_S + 0.01
    for _ in range(3):
        t += 0.7
        events.append((t, 'key'))
    if wrong:
        events.append((t + 1.0, 'wrong'))
    return play(events, t + tornado.KEY_S + tornado.ABORT_S + 0.5)


def play(events, end, rate=ENGINE_FPS):
    storm, rng, out = tornado.OFF, random.Random(3), []
    pending = list(events)
    for k in range(int(end * rate) + 1):
        t = k / rate
        while pending and pending[0][0] <= t + 1e-9:
            _, what = pending.pop(0)
            if what == 'both':
                storm = storm.both(t)
            elif what == 'let go':
                storm = storm.let_go(t)
            elif what == 'key' and storm.target is not None:
                storm = storm.key(storm.target, t)
            elif what == 'wrong' and storm.target is not None:
                storm = storm.key((storm.target + 5) % KEYS, t)
        storm = storm.tick(t, rng)
        out.append((t, storm))
    return out


def ring_lights(storm, now, theme=THEME_RINGS):
    lights = list(theme)
    tornado_show.rings(lights, storm, now)
    return lights


def lit(colour):
    return max(colour) > 0.0


def as_sent(colour):
    """A light as the deck is sent it: whole numbers 0-255 a channel."""
    return tuple(max(0, min(255, int(c))) for c in colour)


def jump(a, b):
    return max(abs(x - y) for x, y in zip(as_sent(a), as_sent(b)))


class DoorTests(unittest.TestCase):
    """Every door at every stage and any time: the right shapes, and never an error. The
    screen door says it once and draws the plain words should its drawing ever fail
    (tornado_show.lcd): here it never has to."""

    def setUp(self):
        tornado_show._failed.clear()

    def tearDown(self):
        self.assertEqual(tornado_show._failed, [], 'the screen fell back to its plain words')

    def test_every_door_answers_at_every_moment_of_every_run(self):
        img = Image.new('RGB', (LCD_W, LCD_H), (30, 20, 50))
        winds = (tornado.Wind(20, 30000.0, True, True), tornado.Wind(0, None, False, False),
                 tornado.Wind(12, 0.0, False, False), tornado.Wind(3, 1e9, True, False), None)
        seen = set()
        for run in (launch(), abort(True), abort(False)):
            for i, (t, storm) in enumerate(run):
                if not storm.showing:
                    continue
                seen.add(storm.stage)
                keys = tornado_show.keys(storm, t)
                self.assertEqual(len(keys), KEYS)
                for colour in keys:
                    self.assertEqual(len(colour), 3)
                    self.assertTrue(all(0.0 <= c <= 255.0 for c in colour), colour)
                lights = ring_lights(storm, t)
                self.assertEqual(len(lights), 2 * RING_STEPS)
                for colour in lights:
                    self.assertEqual(len(colour), 3)
                    self.assertTrue(all(0.0 <= c <= 255.0 for c in colour), colour)
                if i % 9 == 0:          # the screen at about its own rate
                    out = tornado_show.lcd(img.copy(), storm, t, winds[i % len(winds)], 'ember')
                    self.assertEqual((out.size, out.mode), ((LCD_W, LCD_H), 'RGB'))
        self.assertEqual(seen, {'arming', 'code', 'countdown', 'on', 'calm', 'aborted'})


if __name__ == '__main__':
    unittest.main()
