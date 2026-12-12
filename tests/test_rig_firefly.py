"""Firefly's look for a mapped machine (orchestratorgb/themes/firefly/look.py): it keeps rig.py's contract
on any machine, here one of made-up parts, its cooler the grove's moon. The other names here are
helpers a PC's own tests import."""
import cmath
import math
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from orchestratorgb.themes import rig
from orchestratorgb.themes.firefly import look as R
from orchestratorgb.engine import state
from orchestratorgb.devices.deck.controls import Dials
from orchestratorgb.engine.engine import Frame, pack_colors

ROOT = Path(__file__).resolve().parents[1]
FPS = 95.0


def setUpModule():
    # The scene stands this PC's fans where the page's saved layout stands them (saved_layout:
    # fan-layout.json in the state folder), and that file is the owner's own. Here the state
    # folder is the tests' own and holds none, so the fans stand as the copies say whatever
    # the owner has moved on the page; the tests of a saved layout hand theirs in.
    folder = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(folder.cleanup)
    patcher = mock.patch.object(state, 'STATE_DIR', Path(folder.name))
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)

SHOW = 27_600_000.0         # a show time of mid-November 2026 (beat.EPOCH counts from 2026-01-01)


def when(u, after=SHOW):
    """The first show time after `after` at which the gathering is u of the way through."""
    t = after + ((u - R.story(after)[1]) % 1.0) * R.CYCLE
    for _ in range(80):
        d = (u - R.story(t)[1] + 0.5) % 1.0 - 0.5
        if abs(d) < 1e-7:
            break
        t += 0.9 * d * R.CYCLE
    return t


def sent(colours):
    """What the lights are sent at full brightness: the engine's limit, in bytes."""
    b = pack_colors(colours, 1.0)
    return [b[i:i + 3] for i in range(0, len(b), 3)]


def order(phases):
    """How in step a set of clocks is: 1 all at once, near 0 scattered."""
    return abs(sum(cmath.exp(2j * math.pi * p) for p in phases)) / len(phases)


def run(scene, start, seconds, presses=(), hooks=True):
    """(show time, frame) each engine frame of a Scene, as engine.run() calls it."""
    frame, dials, dt = Frame(), Dials(), 1.0 / FPS
    due = sorted(presses)
    for k in range(int(seconds * FPS)):
        t, show = k * dt, start + k * dt
        while due and due[0][0] <= show:
            dials.press(due.pop(0)[1])
        frame.clear()
        knobs = frame.dials = dials.step(dt, (1.0, 0.5))
        frame.show = show
        scene.render(frame, t, dt)
        if hooks:
            scene.render_kb(frame, t, dt)
            scene.render_mouse(frame, t, dt)
            scene.render_stand(frame, t, dt)
            scene.render_pad(frame, t, dt)
            scene.render_rings(frame, t, dt, knobs)
            scene.render_deck(frame, t, dt)
        yield show, frame


# A PC of made-up parts in the plain case (kinds.py), arranged like no PC's: a stack of three
# fans at the front, a fan alone at the rear, a cooler on the processor with the cap round its
# screen, and a card whose place is not known.
MADE_UP = {'case': 'plain', 'devices': [
    {'name': 'B400-1', 'kind': 'lx', 'lights': 18, 'place': 'front-1', 'facing': 'out', 'turn': 0, 'layer': 'outer'},
    {'name': 'B400-2', 'kind': 'lx', 'lights': 18, 'place': 'front-2', 'facing': 'out', 'turn': 0, 'layer': 'outer'},
    {'name': 'B400-3', 'kind': 'lx', 'lights': 18, 'place': 'front-3', 'facing': 'out', 'turn': 0, 'layer': 'outer'},
    {'name': 'B400-4', 'kind': 'qx', 'lights': 34, 'place': 'rear-1', 'facing': 'in', 'turn': 0, 'layer': 'outer'},
    {'name': 'B400-13', 'kind': 'titan', 'lights': 20, 'place': 'cpu', 'facing': 'out', 'turn': 0, 'layer': 'outer'},
    {'name': 'B400-14', 'kind': 'cap', 'lights': 24, 'place': 'cpu-cap', 'facing': 'out', 'turn': 0, 'layer': 'outer'},
    {'name': 'B400-30', 'kind': 'aorus', 'lights': 5, 'place': None, 'facing': None, 'turn': None, 'layer': None}]}


class LookContractTests(unittest.TestCase):
    """rig.py's contract, on a machine of made-up parts: a colour for each light asked for, in
    their order, from the show time and the lights' places alone; and the cooler is the grove's
    moon."""

    def test_a_colour_for_each_light_and_only_what_is_asked(self):
        lights = rig.told_lights(MADE_UP)
        one = R.Look(lights)
        self.assertEqual(set(one.moon), {'B400-13', 'B400-14'})
        for t in (SHOW, when(0.4), when(0.66), when(0.9)):
            row = one.frame(t)
            self.assertEqual(len(row), len(lights))
            for c in row:
                self.assertEqual(len(c), 3)
                self.assertTrue(all(math.isfinite(v) and 0.0 <= v <= 255.0 for v in c), c)
            at = 0
            for name in one.order:
                n = one.size[name]
                self.assertEqual(one.frame(t, {name}), row[at:at + n], name)
                at += n
            self.assertEqual(at, len(lights))
            self.assertEqual(R.Look(lights).frame(t), row)          # a look made afresh says the same
        self.assertEqual(one.frame(SHOW, set()), [])


class MeadowTests(unittest.TestCase):
    def test_the_posts_wash_the_wall_slowly_and_the_feet_answer(self):
        scene, frame = R.Scene(), Frame()
        difference, washes = [], set()
        at = when(.39)
        last = None
        for tick in range(30 * 8):
            frame.show = at + tick / 30
            scene.render_towers(frame, 0., 0.)
            row = sent(frame.towers)
            self.assertEqual(len(row), 54)
            self.assertGreaterEqual(min(map(max, row)), 27)
            if last:
                step = max(abs(a - b) for c, d in zip(row, last) for a, b in zip(c, d))
                self.assertLess(step, 12)
            difference.append(row[0][0] - row[27][0])
            washes.add(tuple(row[1:27]))
            for first in (0, 27):
                self.assertGreater(row[first + 1][1], row[first + 1][2])
                self.assertGreater(row[first + 26][2], row[first + 26][1])
            last = row
        self.assertGreater(max(difference), 45)
        self.assertLess(min(difference), -45)
        self.assertGreater(len(washes), 20)
        frame.show = when(.66)
        scene.render_towers(frame, 0., 0.)
        self.assertEqual(frame.towers[0], frame.towers[27])

    def test_case_light_uses_show_time_and_leaves_the_hardware_fades_alone(self):
        scene = R.Scene()
        strip, sticks, board = scene.render_case(SHOW)
        self.assertEqual((len(strip), *map(len, sticks), len(board)), (64, 5, 5, 3))
        self.assertNotEqual(sticks[0], sticks[1])
        later, bars, colours = scene.render_case(SHOW + 1.3)
        self.assertEqual(board, colours)
        self.assertNotEqual(sticks, bars)
        self.assertNotEqual(strip[:15], later[:15])
        self.assertEqual(strip[15:], later[15:])
        self.assertEqual((strip, sticks, board), scene.render_case(SHOW))


if __name__ == '__main__':
    unittest.main()
