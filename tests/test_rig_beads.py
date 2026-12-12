"""Beads' look for a mapped machine (orchestratorgb/themes/beads/look.py): it keeps rig.py's contract and
lights any machine, here one of made-up parts. The other names here are helpers a PC's own tests
import."""
import math
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from orchestratorgb.engine import engine, state
from orchestratorgb.themes import rig
from orchestratorgb.themes.beads import look as rb
from orchestratorgb.devices.deck.controls import Dials

# A slave's map as it told it: its devices, in its hubs' order, with
# their places. The card is the map's one more row of five lights, with no place.
_D = ('name', 'kind', 'lights', 'place', 'facing', 'turn', 'layer')
HEAVY_K = rb.heavy_slot(178)                # a heavy drop, and when it lands
HEAVY_AT = HEAVY_K * rb.SLOT + rb.LAND_MAIN
POP = 80                    # the most a light may step in one frame, on what is sent (the old beads: 82 on the fans)
DESK_POP = {'kb': 70, 'mouse': 70, 'stand': 70, 'pad': 70, 'rings': 70, 'deck_keys': 70}
DESK_HZ = {'kb': 95.0, 'stand': 95.0, 'mouse': 47.5, 'pad': 40.0, 'rings': 30.0, 'deck_keys': 95.0}


def setUpModule():
    # This PC's scene stands its fans where the page's saved layout stands them (stood_fans:
    # fan-layout.json in the state folder), and that file is the owner's own. Here the state
    # folder is the tests' own and holds none, so the fans stand as COPY has them whatever the
    # owner has moved on the page; the tests of a saved layout hand theirs in.
    folder = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(folder.cleanup)
    patcher = mock.patch.object(state, 'STATE_DIR', Path(folder.name))
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


def whole(row):
    return [tuple(int(v) for v in c) for c in row]


def step(a, b):
    return max(max(abs(x - y) for x, y in zip(p, q)) for p, q in zip(a, b))


class Desk:
    """This PC's scene drawn the way engine.run draws it, frame by frame, at 95 a second."""

    def __init__(self, scene=None):
        self.scene = scene or rb.Scene()
        self.hooks = engine.desk_hooks(self.scene)
        self.frame, self.knobs = engine.Frame(), Dials()

    def draw(self, s, turns=0, press=None):
        f = self.frame
        if turns:
            self.knobs.turn(0, turns)
        if press is not None:
            self.knobs.press(press)
        f.clear()
        f.dials = self.knobs.step(1 / 95.0, (1.0, 0.5))
        f.show = s
        self.scene.render(f, s, 1 / 95.0)
        for name in ('kb', 'mouse', 'stand', 'pad', 'deck'):
            self.hooks[name](f, s, 1 / 95.0)
        self.hooks['rings'](f, s, 1 / 95.0, f.dials)
        return f


def sent(colours):
    return whole(engine.clamp_colors(colours, 1.0))


# A PC of made-up parts in the plain case (kinds.py), arranged like no PC's: a stack of three
# fans at the front, a fan alone at the rear, one lying on the floor, and a card whose place is
# not known.
MADE_UP = {'case': 'plain', 'devices': [dict(zip(_D, d)) for d in (
    ('B400-1', 'lx', 18, 'front-1', 'out', 0, 'outer'), ('B400-2', 'lx', 18, 'front-2', 'out', 0, 'outer'),
    ('B400-3', 'lx', 18, 'front-3', 'out', 0, 'outer'), ('B400-4', 'qx', 34, 'rear-1', 'in', 0, 'outer'),
    ('B400-5', 'lx', 18, 'bottom-1', 'out', 0, 'outer'), ('B400-6', 'aorus', 5, None, None, None, None))]}


class LookTests(unittest.TestCase):
    def test_any_machine_is_lit(self):
        """One rain on everything, on a machine of made-up parts: every light gets a colour
        from 0 to 255 at any moment, a heavy drop's among them; a device asked alone is its part
        of the whole picture; and with no cooler the drops gather at the top of the tallest
        stack and fall down it, the fan standing alone the whirl."""
        lights = rig.told_lights(MADE_UP)
        look = rb.Look(lights)
        self.assertEqual([b.name for b in look.main.stops], ['B400-1', 'B400-2', 'B400-3'])
        self.assertEqual([b.name for b in look.whirls], ['B400-4'])
        for t in (0.0, 61.3, HEAVY_AT - 2.0, HEAVY_AT + 0.3):
            row = look.frame(t)
            self.assertEqual(len(row), len(lights))
            for colour in row:
                self.assertEqual(len(colour), 3)
                self.assertTrue(all(math.isfinite(v) and 0.0 <= v <= 255.0 for v in colour), (t, colour))
            for name in look.slots:
                self.assertEqual(look.frame(t, {name}), [c for c, light in zip(row, lights) if light.device == name],
                                 (t, name))
        machine = rig.Machine(lights, {'beads': rb.Look})
        self.assertEqual(len(machine.row('beads', 61.3)), len(lights))
        self.assertEqual(machine.faults, {})



class RainTests(unittest.TestCase):
    def test_towers_show_the_fall_and_the_echo_at_their_own_rate(self):
        scene, frame = rb.Scene(), engine.Frame()
        rows = []
        for i in range(-180, 100):
            frame.show = HEAVY_AT + i / 30
            scene.render_towers(frame, 0., 0.)
            row = sent(frame.towers)
            self.assertEqual(len(row), 54)
            self.assertGreaterEqual(min(map(max, row)), 27)
            if rows:
                self.assertLessEqual(step(row, rows[-1]), 20)
            rows.append(row)
        for base in (0, 27):
            # The heavy drop visits the top first and ends in both feet.
            times = [max(range(180), key=lambda i: sum(rows[i][base + j])) for j in (23, 13, 3)]
            self.assertLess(times[0], times[1])
            self.assertLess(times[1], times[2])
            self.assertGreater(sum(rows[190][base]), sum(rows[140][base]))
        self.assertNotEqual(rows[-1][:27], rows[-1][27:])

    def test_case_picture_survives_a_swap_and_honours_overrides(self):
        from orchestratorgb.devices import case_strip, ram
        from orchestratorgb.engine.telemetry import Telemetry
        tele, settings = Telemetry(), state.State(None)
        output = ram.RamOutput(None, settings, tele)
        base = [[(10, 20, 30)] * 5, [(40, 50, 60)] * 5]
        first = engine.CaseLights.picture(rb.Scene.render_case(HEAVY_AT - 1.))
        last = engine.CaseLights.picture(rb.Scene.render_case(HEAVY_AT + .32))
        self.assertNotEqual(first.strip[:15], last.strip[:15])
        self.assertNotEqual(first.ram, last.ram)
        self.assertEqual(first.board, last.board)
        tele.case_lights = first
        self.assertEqual(output.tinted(base), [list(row) for row in first.ram])
        self.assertTrue(output.due())
        tele.case_lights = last._replace(weight=.5)
        self.assertEqual(output.tinted(base)[0][0], ram.lerp(base[0][0], last.ram[0][0], .5))
        tele.case_lights = None
        self.assertTrue(output.due())
        self.assertEqual(output.tinted(base), base)
        self.assertFalse(output.due())
        cfg = {'scene': 'beads', 'lighting': {'board': {'mode': 'scene', 'brightness_percent': 50}}}
        fades, delays = case_strip.board_wanted(settings, cfg, 0., rb.palette, picture=last)
        self.assertEqual(fades[0][1], tuple(int(c / 2) for c in rb.BLUE))
        self.assertAlmostEqual(sum(fades[0][2:5]) / 1000., rb.SLOT)
        self.assertEqual(delays, (0., 1.2, 2.4))
        held, _ = case_strip.board_wanted(settings, cfg, 0., rb.palette, (20, 40, 60), last)
        self.assertEqual(held, [('steady', (10, 20, 30))] * 3)
        cfg['lighting']['board'] = {'mode': 'off'}
        off, _ = case_strip.board_wanted(settings, cfg, 0., rb.palette, picture=last)
        self.assertEqual(off, [('steady', (0, 0, 0))] * 3)

    def test_board_does_not_queue_a_second_drop_or_keep_a_cancelled_one(self):
        from orchestratorgb.devices import board, case_strip
        sections = board.Board(mock.Mock())
        sections.ours = True
        cfg = {'scene': 'beads', 'lighting': {}}
        pic = engine.CaseLights.picture(rb.Scene.render_case(0.))._replace(weight=.02)
        sections.show(0., *case_strip.board_wanted(None, cfg, 0., rb.palette))
        self.assertTrue(sections.step(0.))
        new = case_strip.board_wanted(None, cfg, .1, rb.palette, picture=pic)
        sections.trial(.1, *new)
        self.assertTrue(sections.step(.1))
        self.assertEqual(sections.sent[0][2:5], (1600, 1600, 400))
        sections.trial(.3, *new)
        self.assertFalse(sections.step(.3))
        held = case_strip.board_wanted(None, cfg, .4, rb.palette, (20, 40, 60), pic)
        sections.trial(.4, *held)
        for now in (.4, .45, .50):
            self.assertTrue(sections.step(now))
        self.assertEqual(sections.picture(.6), [(20, 40, 60)] * 3)
        self.assertFalse(sections.step(2.6))

    def test_bad_case_picture_puts_the_trial_away(self):
        from orchestratorgb.themes import anims
        scene = rb.Scene()
        guarded = engine.Guarded(scene, anims.SCENES['beads'], 'beads')
        frame = engine.Frame()
        guarded.render(frame, 0., .01)
        self.assertIsNotNone(guarded.case_lights)
        with mock.patch.object(rb, 'sticks', return_value=[[], []]):
            guarded.render(frame, .01, .01)
        self.assertIsNotNone(guarded.failed)
        self.assertIsNone(guarded.case_lights)
        self.assertIsInstance(guarded.scene, anims.SCENES['beads'])


if __name__ == '__main__':
    unittest.main()
