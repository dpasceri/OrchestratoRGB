import cmath
import math
import random
import time
import unittest
from unittest.mock import Mock, patch

from ledlab import anims, case_strip, ram
from ledlab.controls import Controls, THEME_KEYS, THEME_KEY_IDLE, paint_theme_keys
from ledlab.engine import Frame
from ledlab.linkmap import STRAND_LEN, palette
from ledlab.state import State
from tests.sample import LAUNCHERS

DT = 1 / 36
TWO_PI = 2 * math.pi


class ThemeKeyTests(unittest.TestCase):
    def setUp(self):
        self.state = State(None)
        self.controls = Controls(self.state, Mock(), launchers=LAUNCHERS)
        self.controls.shortcuts = Mock()        # key 4 would open a real terminal

    def test_bottom_row_selects_the_three_themes(self):
        for key, name in ((9, 'ember'), (11, 'firefly'), (10, 'beads')):
            self.controls.on_event(('key', key, True))
            self.assertEqual(self.state.snapshot()['scene'], name)

    def test_releases_and_other_keys_change_nothing(self):
        self.controls.on_event(('key', 9, False))
        self.controls.on_event(('key', 4, True))
        self.assertEqual(self.state.snapshot()['scene'], 'beads')

    def test_selected_key_is_brighter_than_the_others(self):
        keys = [(0.0, 0.0, 0.0)] * 12
        paint_theme_keys(keys, 'firefly', 0.0)
        self.assertEqual(keys[11], THEME_KEYS[11][1])      # cos(0): the top of its breath
        self.assertEqual(keys[9], tuple(c * THEME_KEY_IDLE for c in THEME_KEYS[9][1]))
        self.assertEqual(keys[:9], [(0.0, 0.0, 0.0)] * 9)


class NewThemeTests(unittest.TestCase):
    def render(self, name, seconds):
        random.seed(1)
        scene, frame = anims.SCENES[name](), Frame()
        for k in range(int(seconds / DT)):
            frame.clear()
            scene.render(frame, k * DT, DT)
            yield scene, frame

    def test_every_led_is_painted_with_a_sane_color(self):
        for name in ('ember', 'firefly'):
            for _, frame in self.render(name, 20):
                self.assertEqual(len(frame.buf), STRAND_LEN)
                for color in frame.buf:
                    self.assertTrue(all(0.0 <= c < 1000.0 and math.isfinite(c) for c in color))
                self.assertTrue(all(max(c) > 0.0 for c in frame.buf), name)

    def test_fireflies_scatter_then_flash_together_then_scatter(self):
        order = {}
        for k, (scene, _) in enumerate(self.render('firefly', 80)):
            z = sum(cmath.exp(2j * math.pi * f['phase']) for f in scene.flies) / len(scene.flies)
            order.setdefault(int(k * DT // 10), []).append(abs(z))
        mean = {b: sum(v) / len(v) for b, v in order.items()}
        # coupling is off for the first 12 s after selection, full 24-48 s, off again from 54 s
        self.assertLess(mean[0], 0.6)
        self.assertGreater(mean[3], 0.85)
        self.assertLess(mean[7], 0.6)

    def test_new_themes_carry_their_own_palette_and_ram_colors(self):
        self.assertIs(anims.scene_palette('beads'), palette)
        self.assertIs(anims.scene_palette('ember'), anims.EMBER_PALETTE)
        self.assertEqual(ram.standing_pair('beads'), ram.standing_pair())
        self.assertIn(ram.standing_pair('firefly'), anims.Firefly.RAM)

    def test_firefly_lays_its_colours_the_other_way_along_the_strip_so_the_button_is_green(self):
        # The power button shows strip LEDs 0-2. With every bit on and settled, firefly's
        # first LEDs are its green end and its last LED its blue end; ember and beads keep theirs.
        self.assertEqual(case_strip.FLIPPED, {'firefly'})
        def lit(scene):
            reg = case_strip.Register(); reg.state = 0x1FFF; reg.level = [1.0] * case_strip.STRIP_LEN
            return reg.frame(1.0, anims.scene_palette(scene), scene in case_strip.FLIPPED)
        firefly = lit('firefly')
        for r, g, b in firefly[:3]:
            self.assertGreater(g, r, (r, g, b)); self.assertGreater(g, 4 * b, (r, g, b))
        self.assertGreater(firefly[-1][2], firefly[-1][1], firefly[-1])
        reg = case_strip.Register(); reg.state = 0x1FFF; reg.level = [1.0] * case_strip.STRIP_LEN
        self.assertEqual(firefly, reg.frame(1.0, anims.scene_palette('firefly'))[::-1])
        beads = lit('beads')
        self.assertGreater(beads[0][2], beads[0][0]); self.assertGreater(beads[-1][0], beads[-1][1])


class MouseTests(unittest.TestCase):
    THEMES = ('ember', 'beads', 'firefly')

    def render(self, name, seconds, mouse=True):
        random.seed(1)
        seeds = iter(range(100))        # every private stream the same on both runs
        with patch.object(anims.random, 'Random', lambda: RANDOM(next(seeds))):
            scene, frame = anims.SCENES[name](), Frame()
        for k in range(int(seconds / DT)):
            frame.clear()
            scene.render(frame, k * DT, DT)
            if mouse:
                scene.render_mouse(frame, k * DT, DT)
            yield scene, frame

    def test_each_theme_paints_all_four_mouse_lights(self):
        for name in self.THEMES:
            for _, frame in self.render(name, 20):
                self.assertEqual(len(frame.mouse), 4)
                for color in frame.mouse:
                    self.assertTrue(all(0.0 <= c <= 255.0 and math.isfinite(c) for c in color), name)
                    self.assertGreater(max(color), 0.0, name)

    def test_the_mouse_never_changes_the_fans(self):
        for name in self.THEMES:
            with_mouse = [frame.buf[:] for _, frame in self.render(name, 15)]
            without = [frame.buf[:] for _, frame in self.render(name, 15, mouse=False)]
            self.assertEqual(with_mouse, without, name)

    def test_mouse_firefly_joins_the_waves(self):
        for start in (0.0, 0.5):
            lag = {}
            for k, (scene, _) in enumerate(self.render('firefly', 80)):
                if k == 0:
                    scene.mouse_fly['phase'] = start
                z = sum(cmath.exp(2j * math.pi * f['phase']) for f in scene.flies)
                m = cmath.exp(2j * math.pi * scene.mouse_fly['phase'])
                lag.setdefault(int(k * DT // 10), []).append(abs(cmath.phase(m * abs(z) / z)) / TWO_PI)
            mean = {b: sum(v) / len(v) for b, v in lag.items()}
            # full coupling 24-48 s: within a tenth of a cycle of the swarm
            self.assertLess(max(mean[3], mean[4]), 0.1, start)

    def test_other_scenes_get_the_palette_wash(self):
        from ledlab.engine import default_mouse
        frame = Frame()
        default_mouse(frame, 0.0, DT)
        self.assertEqual(frame.mouse[0], palette(0.1))
        self.assertNotIn('render_mouse', vars(anims.LavaLamp))


class StandTests(unittest.TestCase):
    THEMES = ('ember', 'beads', 'firefly')

    def render(self, name, seconds, stand=True):
        random.seed(1)
        seeds = iter(range(100))        # every private stream the same on both runs
        with patch.object(anims.random, 'Random', lambda: RANDOM(next(seeds))):
            scene, frame = anims.SCENES[name](), Frame()
        if hasattr(scene, 'mouse_rng'):         # the mouse's own random draws, the same both runs
            scene.mouse_rng = random.Random(2)
        if hasattr(scene, 'mouse_fly'):
            scene.mouse_fly['phase'] = 0.3
        for k in range(int(seconds / DT)):
            frame.clear()
            scene.render(frame, k * DT, DT)
            scene.render_mouse(frame, k * DT, DT)
            if stand:
                scene.render_stand(frame, k * DT, DT)
            yield scene, frame

    def test_each_theme_paints_all_nine_stand_lights(self):
        for name in self.THEMES:
            lit = [0.0] * 9
            for _, frame in self.render(name, 20):
                self.assertEqual(len(frame.stand), 9)
                for i, color in enumerate(frame.stand):
                    self.assertTrue(all(0.0 <= c <= 255.0 and math.isfinite(c) for c in color), name)
                    lit[i] += max(color)
            self.assertTrue(all(lit), name)

    def test_the_stand_never_changes_the_fans_or_the_mouse(self):
        for name in self.THEMES:
            with_stand = [(frame.buf[:], frame.mouse[:]) for _, frame in self.render(name, 15)]
            without = [(frame.buf[:], frame.mouse[:]) for _, frame in self.render(name, 15, stand=False)]
            self.assertEqual(with_stand, without, name)

    def test_other_scenes_get_the_palette_round_the_band(self):
        from ledlab import st100
        from ledlab.engine import default_stand
        frame = Frame()
        default_stand(frame, 0.0, DT)
        self.assertEqual(frame.stand[st100.BACK], palette(0.9))
        self.assertEqual(frame.stand[st100.FRONT], palette(0.1))
        self.assertEqual(frame.stand[st100.LOGO], palette(0.9))
        self.assertNotIn('render_stand', vars(anims.LavaLamp))


RANDOM = random.Random


class PadTests(unittest.TestCase):
    THEMES = ('ember', 'beads', 'firefly')

    def render(self, name, seconds, pad=True):
        random.seed(1)
        seeds = iter(range(100))        # every private stream the same on both runs
        with patch.object(anims.random, 'Random', lambda: RANDOM(next(seeds))):
            scene = anims.SCENES[name]()
        frame = Frame()
        for k in range(int(seconds / DT)):
            frame.clear()
            scene.render(frame, k * DT, DT)
            scene.render_mouse(frame, k * DT, DT)
            scene.render_stand(frame, k * DT, DT)
            if pad:
                scene.render_pad(frame, k * DT, DT)
            yield frame

    def test_each_theme_paints_all_three_pad_lights(self):
        for name in self.THEMES:
            lit = [0.0] * 3
            for frame in self.render(name, 20):
                self.assertEqual(len(frame.pad), 3)
                for i, color in enumerate(frame.pad):
                    self.assertTrue(all(0.0 <= c <= 255.0 and math.isfinite(c) for c in color), name)
                    lit[i] += max(color)
            self.assertTrue(all(lit), name)

    def test_the_pad_never_changes_the_fans_mouse_or_stand(self):
        for name in self.THEMES:
            with_pad = [(f.buf[:], f.mouse[:], f.stand[:]) for f in self.render(name, 15)]
            without = [(f.buf[:], f.mouse[:], f.stand[:]) for f in self.render(name, 15, pad=False)]
            self.assertEqual(with_pad, without, name)

    def test_other_scenes_get_the_palette_from_edge_to_logo(self):
        from ledlab import mm700
        from ledlab.engine import default_pad
        frame = Frame()
        default_pad(frame, 0.0, DT)
        self.assertEqual(frame.pad[mm700.EDGE], palette(0.15 + 0.08 * math.sin(0.45)))
        self.assertNotIn('render_pad', vars(anims.LavaLamp))


class RingTests(unittest.TestCase):
    THEMES = ('ember', 'beads', 'firefly')

    @staticmethod
    def knobs(dials, k):
        """A slow clockwise turn of the left knob at 2-3 s, a quick anticlockwise
        one of the right at 5-5.5 s, then a press of each."""
        t = k * DT
        if 2.0 <= t < 3.0 and k % 3 == 0:
            dials.turn(0, 1)
        if 5.0 <= t < 5.5:
            dials.turn(1, -2)
        if k == int(8.0 / DT):
            dials.press(0)
        if k == int(9.0 / DT):
            dials.press(1)

    def render(self, name, seconds, rings=True):
        from ledlab.controls import Dials
        random.seed(1)
        seeds = iter(range(100))        # every private stream the same on both runs
        with patch.object(anims.random, 'Random', lambda: RANDOM(next(seeds))):
            scene = anims.SCENES[name]()
        frame, dials = Frame(), Dials()
        for k in range(int(seconds / DT)):
            self.knobs(dials, k)
            frame.clear()
            scene.render(frame, k * DT, DT)
            scene.render_mouse(frame, k * DT, DT)
            scene.render_stand(frame, k * DT, DT)
            scene.render_pad(frame, k * DT, DT)
            knobs = dials.step(DT, (1.0, 0.5))
            if rings:
                scene.render_rings(frame, k * DT, DT, knobs)
            yield scene, frame

    def test_each_theme_paints_all_eight_ring_lights(self):
        for name in self.THEMES:
            lit = [0.0] * 8
            for _, frame in self.render(name, 12):
                self.assertEqual(len(frame.rings), 8)
                for i, color in enumerate(frame.rings):
                    self.assertTrue(all(0.0 <= c <= 255.0 and math.isfinite(c) for c in color), name)
                    lit[i] += max(color)
            self.assertTrue(all(lit), name)

    def test_the_rings_never_change_the_fans_mouse_stand_or_pad(self):
        for name in self.THEMES:
            def lights(rings):
                return [(f.buf[:], f.mouse[:], f.stand[:], f.pad[:]) for _, f in self.render(name, 10, rings)]
            self.assertEqual(lights(True), lights(False), name)

    def test_a_turn_stirs_the_ring_and_it_settles(self):
        for name in self.THEMES:
            rest = turned = 0.0
            for k, (_, frame) in enumerate(self.render(name, 4)):
                level = sum(map(sum, frame.rings[:4]))
                if 1.0 <= k * DT < 2.0:
                    rest += level
                elif 2.0 <= k * DT < 3.0:
                    turned += level
            self.assertGreater(turned, 1.1 * rest, name)        # brighter while it turns

    def test_the_light_rides_under_the_finger(self):
        from ledlab.controls import Dials
        from ledlab.deck import RING_ANGLE
        dials = Dials()
        dials.turn(0, 10)                                       # a quarter turn clockwise
        for _ in range(30):
            left, right = dials.step(DT, (1.0, 0.5))
        self.assertAlmostEqual(left.angle, 0.25, places=3)
        heads = [left.ride(a)[0] for a in RING_ANGLE]
        self.assertEqual(RING_ANGLE[heads.index(max(heads))], 0.25)   # the right-hand LED
        self.assertEqual(right.ride(0.0), (0.0, 0.0))           # an untouched knob shows nothing
        dials.turn(0, -40)                                      # a whole turn back: it spins
        knob = dials.step(DT, (1.0, 0.5))[0]                    # anticlockwise and trails
        self.assertLess(knob.spin, 0.0)
        ahead, behind = knob.ride(knob.angle - 0.1)[1], knob.ride(knob.angle + 0.1)[1]
        self.assertEqual(ahead, 0.0)
        self.assertGreater(behind, 0.0)

    def test_a_long_frame_never_overshoots(self):
        from ledlab.controls import Dials
        dials = Dials()
        dials.turn(1, 4)
        for dt in (0.5, 0.01, 0.3, 0.2):
            knob = dials.step(dt, (1.0, 0.5))[1]
            self.assertLessEqual(knob.angle, 0.1 + 1e-9)
        self.assertEqual(knob.pressed, None)
        dials.press(1)
        self.assertEqual(dials.step(DT, (1.0, 0.5))[1].pressed, 0.0)
        self.assertAlmostEqual(dials.step(DT, (1.0, 0.5))[1].pressed, DT)

    def test_ring_fireflies_join_the_waves(self):
        lag = {}
        for k, (scene, _) in enumerate(self.render('firefly', 80)):
            if k == 0:
                scene.ring_flies[0]['phase'] = scene.ring_flies[1]['phase'] = 0.5
            z = sum(cmath.exp(2j * math.pi * f['phase']) for f in scene.flies)
            for fly in scene.ring_flies:
                m = cmath.exp(2j * math.pi * fly['phase'])
                lag.setdefault(int(k * DT // 10), []).append(abs(cmath.phase(m * abs(z) / z)) / TWO_PI)
        mean = {b: sum(v) / len(v) for b, v in lag.items()}
        self.assertLess(max(mean[3], mean[4]), 0.1)            # full coupling 24-48 s

    def test_turning_the_dials_feeds_the_rings(self):
        state = State(None)
        state.controls({'brightness_percent': 100})
        controls = Controls(state, Mock())
        controls.on_event(('rotate', 0, 3))                     # already at the top: still moves
        controls.on_event(('enc', 1, True))
        controls.on_event(('enc', 1, False))
        left, right = controls.dials.step(DT, (1.0, 0.5))
        self.assertGreater(left.target, 0.0)
        self.assertGreater(left.stir, 0.0)
        self.assertEqual(right.pressed, 0.0)
        self.assertEqual(state.view()['brightness_percent'], 100)

    def test_other_scenes_get_the_palette_round_each_ring(self):
        from ledlab.controls import Dials
        from ledlab.engine import default_rings
        frame = Frame()
        default_rings(frame, 0.0, DT, Dials().step(0.0, (1.0, 0.5)))
        self.assertEqual(frame.rings[0], palette(0.9))          # the top LED, at the fade's far end
        self.assertEqual(frame.rings[2], palette(0.1))
        self.assertNotIn('render_rings', vars(anims.LavaLamp))

    def test_scenes_colour_the_deck_keys_that_show_no_picture(self):
        from ledlab.controls import THEME_KEYS
        from ledlab.engine import default_deck
        from ledlab.shortcuts import KEYS as LAUNCHER_KEYS
        self.assertEqual(set(anims.DECK_KEYS), set(range(12)) - set(THEME_KEYS) - set(LAUNCHER_KEYS))
        frame = Frame()
        default_deck(frame, 0.0, DT)
        self.assertEqual(frame.deck_keys[0], palette(0.35))
        self.assertNotIn('render_deck', vars(anims.LavaLamp))


class KeyboardTests(unittest.TestCase):
    """The keyboard is a desk light like the mouse (engine.DESK_LIGHTS): a scene
    with a look of its own paints it (render_kb), any other gets the palette
    wash (default_kb), in the scene's own palette when it has one."""

    def test_a_scene_with_its_own_keyboard_look_paints_it(self):
        from ledlab import galleon
        from ledlab.engine import desk_hooks
        scene, frame = Flat((10.0, 20.0, 30.0)), Frame()
        hook = desk_hooks(scene)['kb']
        self.assertEqual(hook, scene.render_kb)
        hook(frame, 0.0, DT)
        self.assertEqual(frame.kb, [(10.0, 20.0, 30.0)] * galleon.LED_COUNT)

    def test_other_scenes_get_the_palette_wash_from_the_bar_down(self):
        from ledlab import galleon
        from ledlab.engine import default_kb, desk_hooks

        class Tinted:                       # a palette of its own and no keyboard look
            palette = staticmethod(anims.EMBER_PALETTE)

            def render(self, frame, t, dt):
                pass
        frame = Frame()
        default_kb(frame, 0.0, DT)
        x, y = galleon.KEY_POS['Esc']
        self.assertEqual(frame.kb[galleon.KEY_INDEX['Esc']],
                         palette(y / galleon.KB_HEIGHT + 0.08 * math.sin(0.45 * x)))
        x = galleon.KB_WIDTH / 2 / len(galleon.BAR_SLOTS)      # the bar's left block, above the F row
        self.assertEqual(frame.kb[galleon.BAR_SLOTS[0]],
                         palette(-0.5 / galleon.KB_HEIGHT + 0.08 * math.sin(0.45 * x)))
        for scene, pal in ((anims.LavaLamp(), palette), (Tinted(), anims.EMBER_PALETTE)):
            hook = desk_hooks(scene)['kb']
            for t in (0.0, 1.3, 47.9):
                mine, wash = Frame(), Frame()
                hook(mine, t, DT)
                default_kb(wash, t, DT, pal)
                self.assertEqual(mine.kb, wash.kb, (type(scene).__name__, t))
        self.assertNotIn('render_kb', vars(anims.LavaLamp))


class LavaLampTests(unittest.TestCase):
    def test_a_returning_blob_retires_even_after_a_slow_frame(self):
        random.seed(1)
        scene, frame, t = anims.SCENES['lavalamp'](), Frame(), 0.0
        blob = scene._spawn()
        blob['stall'] = True                          # it turns back halfway and heads home
        scene.blobs = [blob]
        while not (blob['reversed'] and abs(blob['y'] - blob['home']) < 0.015):
            frame.clear()
            scene.render(frame, t, DT)
            t += DT
        frame.clear()
        scene.render(frame, t, 0.5)                   # a hitch carries it past home
        self.assertFalse(any(b is blob for b in scene.blobs), 'it would sink forever and hold a slot')


class Flat:
    """A scene that paints every light one colour, for watching a switch arrive."""

    def __init__(self, color):
        self.color = color

    def render(self, frame, t, dt):
        frame.buf[:] = [self.color] * STRAND_LEN

    def render_kb(self, frame, t, dt):
        frame.kb[:] = [self.color] * len(frame.kb)

    def render_mouse(self, frame, t, dt):
        frame.mouse[:] = [self.color] * len(frame.mouse)

    def render_stand(self, frame, t, dt):
        frame.stand[:] = [self.color] * len(frame.stand)

    def render_pad(self, frame, t, dt):
        frame.pad[:] = [self.color] * len(frame.pad)

    def render_rings(self, frame, t, dt, dials):
        frame.rings[:] = [self.color] * len(frame.rings)

    def render_deck(self, frame, t, dt):
        for k in anims.DECK_KEYS:
            frame.deck_keys[k] = self.color


class Noted:
    """A scene that notes what it drew alone each frame, wherever the engine had
    it draw (its own lights or a switch's frame): drawn[n, light], 'fans' for
    render() and the free keys for 'deck'."""

    def __init__(self, scene, drawn, n):
        from ledlab.engine import desk_hooks
        self.scene, self.drawn, self.n, self.hooks = scene, drawn, n, desk_hooks(scene)

    def render(self, frame, t, dt):
        self.scene.render(frame, t, dt)
        self.drawn[self.n, 'fans'] = frame.buf[:]

    def _note(self, name, frame, t, dt, *args):
        self.hooks[name](frame, t, dt, *args)
        if name == 'deck':
            self.drawn[self.n, name] = [frame.deck_keys[k] for k in anims.DECK_KEYS]
        else:
            self.drawn[self.n, name] = getattr(frame, name)[:]

    def render_kb(self, frame, t, dt):
        self._note('kb', frame, t, dt)

    def render_mouse(self, frame, t, dt):
        self._note('mouse', frame, t, dt)

    def render_stand(self, frame, t, dt):
        self._note('stand', frame, t, dt)

    def render_pad(self, frame, t, dt):
        self._note('pad', frame, t, dt)

    def render_rings(self, frame, t, dt, dials):
        self._note('rings', frame, t, dt, dials)

    def render_deck(self, frame, t, dt):
        self._note('deck', frame, t, dt)


class SwitchTests(unittest.TestCase):
    """A theme switch rolls out from the deck key that was pressed (engine.Switch),
    every hook called as run() calls it (RunTests watches run() itself), at the
    fans' paced 95 fps."""
    FPS = 95
    DECK_STEP = 40
    THEMES = ('ember', 'beads', 'firefly')
    LIGHTS = ('fans', 'kb', 'mouse', 'stand', 'pad', 'rings', 'deck')

    def frames(self, scenes, presses=(0.0,), before=0.5, after=0.3):
        """(s since the first press, frame, drawn) for each frame of a run
        through `scenes`: the first from the start, each next one pressed at
        the next of `presses` s; drawn[n, light] is what scenes[n] drew alone
        this frame (Noted)."""
        from ledlab.controls import Dials
        from ledlab.engine import DESK_LIGHTS, SWITCH_S, Switch, desk_hooks
        dt = 1 / self.FPS
        frame, dials, drawn = Frame(), Dials(), {}
        noted = [Noted(s, drawn, n) for n, s in enumerate(scenes)]
        start = int(before * self.FPS)
        at = [start + round(p * self.FPS) for p in presses]
        scene, hooks, switch = noted[0], desk_hooks(noted[0]), None
        for k in range(at[-1] + int((SWITCH_S + after) * self.FPS)):
            t = now = 5.0 + k * dt
            if k in at:
                switch = Switch(scene, hooks, now, switch)
                scene = noted[at.index(k) + 1]
                hooks = desk_hooks(scene)
            drawn.clear()
            knobs = frame.dials = dials.step(dt, (1.0, 0.5))
            frame.clear()
            scene.render(frame, t, dt)
            if switch is not None and switch.over(now):
                switch = None
            if switch is not None:
                switch.fans(frame, t, dt, now)
            for name, _, _ in DESK_LIGHTS:
                args = (knobs,) if name == 'rings' else ()
                hooks[name](frame, t, dt, *args)
                if switch is not None:
                    switch.light(frame, name, t, dt, now, *args)
            yield (k - start) * dt, frame, drawn

    def themes(self, *names):
        random.seed(1)
        seeds = iter(range(100))        # every private stream the same each run
        with patch.object(anims.random, 'Random', lambda: RANDOM(next(seeds))):
            return [anims.SCENES[name]() for name in names]

    def steps(self, scenes, presses=(0.0,)):
        """Each light's largest step in one frame (of 255) beyond what any of the
        scenes moved it on its own; the most free deck keys changed in one frame
        and how many changed in all, from the first press on."""
        from ledlab.engine import pack_colors

        def step(a, b):
            return max(abs(x - y) for x, y in zip(a, b))
        worst, most, writes, prev = dict.fromkeys(self.LIGHTS, 0), 0, 0, None
        for age, frame, drawn in self.frames(scenes, presses):
            shown = {n: pack_colors(frame.buf if n == 'fans' else
                                    [frame.deck_keys[k] for k in anims.DECK_KEYS] if n == 'deck' else
                                    getattr(frame, n), 1.0) for n in self.LIGHTS}
            own = {key: pack_colors(colors, 1.0) for key, colors in drawn.items()}
            keys = [anims.deck_rgb(frame.deck_keys[k]) for k in anims.DECK_KEYS]
            if prev is not None:
                for n in self.LIGHTS:
                    alone = max((step(prev[1][key], own[key]) for key in own
                                 if key[1] == n and key in prev[1]), default=0)
                    worst[n] = max(worst[n], step(prev[0][n], shown[n]) - alone)
                if age >= 0:
                    changed = sum(a != b for a, b in zip(keys, prev[2]))
                    most, writes = max(most, changed), writes + changed
            prev = shown, own, keys
        return worst, most, writes

    def assert_smooth(self, worst, most, msg):
        for n, x in worst.items():
            self.assertLessEqual(x, self.DECK_STEP if n == 'deck' else 40, (msg, n))
        self.assertLessEqual(most, 2, msg)

    def test_it_reaches_the_deck_first_and_the_stand_last(self):
        from ledlab.engine import DESK_LIGHTS, FAN_DELAY, SWITCH_DELAYS
        from ledlab.linkmap import FAN_LEDS
        old, new = (200.0, 0.0, 0.0), (0.0, 0.0, 200.0)
        came = {}
        for age, frame, _ in self.frames((Flat(old), Flat(new))):
            for name, slot, _ in DESK_LIGHTS:
                lights = getattr(frame, slot)
                if name == 'deck':
                    lights = [lights[k] for k in anims.DECK_KEYS]
                if name not in came and any(c != old for c in lights):
                    came[name] = age
            for ch, leds in FAN_LEDS.items():
                if ch not in came and any(frame.buf[l.i] != old for l in leds):
                    came[ch] = age
        # the keyboard, which the deck is built into, right after the deck's own rings
        self.assertEqual(sorted(SWITCH_DELAYS, key=came.get), ['deck', 'rings', 'kb', 'mouse', 'pad', 'stand'])
        for name, delay in SWITCH_DELAYS.items():
            self.assertAlmostEqual(came[name], delay, delta=2.5 / self.FPS, msg=name)
        fans = {ch: came[ch] for ch in FAN_LEDS}
        for ch, delay in FAN_DELAY.items():
            self.assertAlmostEqual(fans[ch], delay, delta=1.5 / self.FPS, msg=ch)
        self.assertLess(came['pad'], min(fans.values()))             # the deck's side of the case first,
        self.assertLess(max(fans.values()), came['stand'])           # the stand out in front last
        self.assertLess(max(fans[1], fans[6]), min(fans[14], fans[16], fans[17]))   # rear to front
        self.assertEqual(max(fans, key=fans.get), 14)
        self.assertLess(max(fans.values()), 0.7 + 1 / self.FPS)       # a frame late at most
        # and at the end every light is the new scene's
        self.assertEqual(set(frame.buf), {new})
        for name, slot, _ in DESK_LIGHTS:
            lights = getattr(frame, slot)
            self.assertEqual({lights[k] for k in anims.DECK_KEYS} if name == 'deck' else set(lights), {new}, name)

    def test_each_light_eases_over_by_smoothstep(self):
        from ledlab.engine import DESK_FADE_S, DESK_LIGHTS, FADE_S, FAN_DELAY, SWITCH_DELAYS
        from ledlab.linkmap import FAN_LEDS
        old, new = (200.0, 0.0, 0.0), (0.0, 0.0, 200.0)

        def mixed(p):
            p = min(1.0, max(0.0, p))
            x = p * p * (3 - 2 * p)
            return (200.0 * (1 - x), 0.0, 200.0 * x)
        halfway = set()
        for age, frame, _ in self.frames((Flat(old), Flat(new))):
            if age < 0:
                continue
            got = {name: (getattr(frame, slot), SWITCH_DELAYS[name], DESK_FADE_S)
                   for name, slot, _ in DESK_LIGHTS if name != 'deck'}   # deck: through a KeyPainter
            got.update({ch: ([frame.buf[l.i] for l in leds], FAN_DELAY[ch], FADE_S)
                        for ch, leds in FAN_LEDS.items()})
            for name, (lights, delay, length) in got.items():
                want = mixed((age - delay) / length)
                for c in lights:
                    for a, b in zip(c, want):
                        self.assertAlmostEqual(a, b, places=6, msg=(name, age))
                if 0.2 < (age - delay) / length < 0.3:
                    halfway.add(name)
        self.assertEqual(len(halfway), len(DESK_LIGHTS) - 1 + len(FAN_LEDS))   # each seen mid-fade

    def test_the_old_scenes_hooks_still_find_its_own_fans(self):
        from ledlab.engine import DESK_FADE_S, SWITCH_DELAYS
        rear = anims.FAN_LEDS[1][0].i

        class Mirror(Flat):                 # a keyboard and a mouse that take the rear fan's colour
            def render_kb(self, frame, t, dt):
                frame.kb[:] = [frame.buf[rear]] * len(frame.kb)

            def render_mouse(self, frame, t, dt):
                frame.mouse[:] = [frame.buf[rear]] * len(frame.mouse)
        old, new = (200.0, 0.0, 0.0), (0.0, 0.0, 200.0)
        mixed = 0
        for age, frame, drawn in self.frames((Mirror(old), Flat(new))):
            if 0.0 <= age < SWITCH_DELAYS['kb'] + DESK_FADE_S:  # while the keyboard fades, the old one
                self.assertEqual(drawn[0, 'kb'], [old] * len(frame.kb))  # sees its own fans,
                mixed += frame.buf[rear] != old                 # not the mix the fans show
            if 0.0 <= age < SWITCH_DELAYS['kb']:    # before its turn the keyboard is all the old scene's
                self.assertEqual(frame.kb, [old] * len(frame.kb))
            if 0.0 <= age < 0.15:           # before the mouse's turn: all the old scene's
                self.assertEqual(drawn[0, 'mouse'], [old] * 4)
                self.assertEqual(frame.mouse, [old] * 4)
        self.assertGreater(mixed, 10)               # the rear fan was fading for part of it

    def test_no_light_jumps_through_a_switch(self):
        """Between any two of the three themes: in no frame does a light step
        more than 40/255 beyond what the two scenes' own looks moved it; the deck
        keys change at most two a frame (the deck drops feature writes sent
        back-to-back)."""
        from ledlab.engine import SWITCH_KEYS_PER_S, SWITCH_S
        for a in self.THEMES:
            for b in self.THEMES:
                if a != b:
                    worst, most, writes = self.steps(self.themes(a, b))
                    self.assert_smooth(worst, most, (a, b))
                    self.assertLessEqual(writes, SWITCH_KEYS_PER_S * (SWITCH_S + 0.3) + 6, (a, b))

    def test_a_second_press_mid_switch_goes_on_from_what_each_light_shows(self):
        """Ember, then beads, then firefly while beads still fades in (0.2 s on,
        or 1 s, when the stand has not yet left ember), and a third press: the
        switch still fading goes on under the next one, so nothing jumps.
        Dropping it stepped the fans and the stand up to 237/255 in a frame."""
        for presses in ((0.0, 0.2), (0.0, 1.0), (0.0, 0.2, 0.45)):
            names = ('ember', 'beads', 'firefly', 'ember')[:len(presses) + 1]
            worst, most, _ = self.steps(self.themes(*names), presses)
            self.assert_smooth(worst, most, presses)


class SwitchTests36(SwitchTests):
    """The same at an unpaced hub service's 36 fps. The free deck keys catch up in
    bigger steps there: with two keys a frame and all six moving about 13/255 a
    frame, each key gets a turn every third frame (up to 48/255 a step)."""
    FPS = 36
    DECK_STEP = 50


class RunTests(unittest.TestCase):
    """engine.run() itself, on a virtual clock with every device faked: the
    wiring SwitchTests copies. A Flat red theme from the start, Flat blue
    pressed PRESS s in."""
    PRESS = 0.3
    RED, BLUE = (200, 0, 0), (0, 0, 200)

    def run_engine(self, present=True, lighting=None):
        """Returns (sent, notes, steps, t0): sent[device] = [(s, its lights)],
        notes[frame] = [(scene, hook, the knobs it saw)] and (None, 'report',
        None) on a frame that reported to telemetry, steps[frame] = the knobs
        each step of ctl.dials returned, t0 = s the blue scene began. lighting:
        the devices' own settings (State.lighting) from the start."""
        import contextlib
        import io
        import types
        from ledlab import controls, engine
        clock, frame_no, began = [1000.0], [0], []
        sent, notes, steps = {}, {}, {}
        end = self.PRESS + engine.SWITCH_S + 0.25
        heads = {'fans': (b'', 3), 'mouse': (b'', 3),
                 'mousepad': (b'', 3), 'headset-stand': (b'', 3), 'keyboard': (b'', 3)}

        def lights(device, payload):
            if device == 'deck':
                return [payload[0][k] for k in anims.DECK_KEYS]
            if device == 'deck-rings':
                return list(payload)
            head, stride = heads[device]
            body = payload[len(head):]
            return [tuple(body[i:i + 3]) for i in range(0, len(body), stride)]

        class Device:
            def __init__(self, name, opener=None):
                self.name, self.opening, self.reason = name, None, None
                self.client, self.connections = object(), 1

            def poll(self, now, wanted=True):
                return present

            def submit(self, payload):
                if self.name in heads or self.name == 'deck':
                    sent.setdefault(self.name, []).append((clock[0] - 1000.0, lights(self.name, payload)))
            send = submit

            def submit_lcd(self, payload):
                pass

            def submit_rings(self, payload):
                sent.setdefault('deck-rings', []).append((clock[0] - 1000.0, lights('deck-rings', payload)))

            def healthy(self):
                return present

            def close(self, restore):
                pass

        class Stop:
            def is_set(self):
                return clock[0] - 1000.0 >= end

            def wait(self, delay):
                clock[0] += delay
                return False

        def watched(color):
            class Watched(Flat):
                def __init__(self):
                    super().__init__(color)
                    if color == self_.BLUE:
                        began.append(clock[0] - 1000.0)

                def note(self, hook, dials):
                    notes.setdefault(frame_no[0], []).append((self.color, hook, dials))

                def render(self, frame, t, dt):
                    super().render(frame, t, dt)
                    self.note('render', frame.dials)

                def render_rings(self, frame, t, dt, dials):
                    super().render_rings(frame, t, dt, dials)
                    self.note('rings', dials)
            for hook in ('kb', 'mouse', 'stand', 'pad', 'deck'):
                def draw(self, frame, t, dt, hook=hook):
                    getattr(Flat, 'render_' + hook)(self, frame, t, dt)
                    self.note(hook, None)
                setattr(Watched, 'render_' + hook, draw)
            return Watched
        self_ = self
        real_step = controls.Dials.step

        def step(dials, dt, levels):
            knobs = real_step(dials, dt, levels)
            steps.setdefault(frame_no[0], []).append(knobs)
            return knobs

        def published(n, now, payloads):
            frame_no[0] += 1
            if now - 1000.0 >= self.PRESS and not began:
                state.controls({'scene': 'test-blue'})
        state = State(None)
        if lighting:
            state.lighting(lighting)
        telemetry = Mock()
        telemetry.publish_frame.side_effect = published
        # the report comes after the frame is published: it belongs to the frame before
        telemetry.engine.side_effect = lambda *_: notes.setdefault(frame_no[0] - 1, []).append((None, 'report', None))
        fake_time = types.SimpleNamespace(monotonic=lambda: clock[0], perf_counter=lambda: clock[0],
                                          time=lambda: clock[0], sleep=lambda s: None)
        scenes = {'test-red': watched(self.RED), 'test-blue': watched(self.BLUE)}
        # timewarp.Link faked: with a hub there, a real one posts to the live
        # hub service's Time Warp door and takes every fan out of Time Warp
        with patch.dict(anims.SCENES, scenes), patch.object(engine, 'time', fake_time), \
                patch.object(engine, 'Peripheral', Device), \
                patch.object(engine, 'Hub', lambda: Device('fans')), \
                patch.object(engine.deck_icons, 'IconBank', lambda: None), \
                patch.object(engine.timewarp, 'Link'), \
                patch.object(controls.Dials, 'step', step), \
                contextlib.redirect_stdout(io.StringIO()):
            state.controls({'scene': 'test-red'})
            engine.run(state, telemetry, Stop(), fps=95)
        return sent, notes, steps, began[0]

    def test_the_knobs_are_stepped_once_a_frame_for_every_hook(self):
        _, notes, steps, _ = self.run_engine()
        self.assertGreater(len(notes), 200)
        for f, seen in notes.items():
            self.assertEqual(len(steps[f]), 1, f)
            knobs = steps[f][0]
            self.assertTrue(knobs)
            for _, hook, dials in seen:
                if dials is not None:           # render (frame.dials) and render_rings
                    self.assertIs(dials, knobs, (f, hook))

    def test_the_switch_reaches_each_light_in_its_turn(self):
        from ledlab.engine import DESK_FADE_S, FADE_S, FAN_DELAY, SWITCH_DELAYS
        sent, _, _, t0 = self.run_engine()
        delays = dict(SWITCH_DELAYS, fans=min(FAN_DELAY.values()))
        lengths = dict.fromkeys(SWITCH_DELAYS, DESK_FADE_S)
        lengths['fans'] = max(FAN_DELAY.values()) - min(FAN_DELAY.values()) + FADE_S
        names = {'fans': 'fans', 'keyboard': 'kb', 'mouse': 'mouse', 'headset-stand': 'stand',
                 'mousepad': 'pad', 'deck-rings': 'rings', 'deck': 'deck'}
        self.assertEqual(set(sent), set(names))
        for device, name in names.items():
            rows = sent[device]
            self.assertEqual(set(rows[0][1]), {self.RED}, device)      # from the first frame: no fade in
            for (_, a), (_, b) in zip(rows, rows[1:]):
                self.assertLessEqual(max(abs(x - y) for p, q in zip(a, b) for x, y in zip(p, q)), 40, device)
            for s, colors in rows:
                age = s - t0
                if age < delays[name]:
                    self.assertEqual(set(colors), {self.RED}, (device, age))
                elif age > delays[name] + lengths[name] + 0.1:
                    self.assertEqual(set(colors), {self.BLUE}, (device, age))
            first = min(s for s, colors in rows if set(colors) != {self.RED}) - t0
            self.assertLess(first, delays[name] + 0.12, device)

    def test_with_every_device_away_every_hook_still_runs(self):
        sent, notes, _, t0 = self.run_engine(present=False)
        self.assertEqual(sent, {})
        hooks = {'render', 'mouse', 'stand', 'pad', 'rings', 'deck'}
        for f, seen in notes.items():
            self.assertTrue(hooks <= {hook for _, hook, _ in seen}, f)
        # all but the keyboard's: nothing reads it but the report every 0.25 s,
        # so it is drawn for that alone, and so is the old scene's under a switch
        reports = {f for f, seen in notes.items() if (None, 'report', None) in seen}
        drawn = {f for f, seen in notes.items() if any(hook == 'kb' for _, hook, _ in seen)}
        self.assertEqual(drawn, reports)
        self.assertLess(len(reports), len(notes) / 10)  # 4 a second of 95
        both = [f for f in reports if {c for c, hook, _ in notes[f] if hook == 'kb'} == {self.RED, self.BLUE}]
        self.assertTrue(both)                       # a report fell inside the keyboard's fade

    def test_the_keyboard_is_drawn_and_sent_every_frame_it_is_driven(self):
        sent, notes, _, _ = self.run_engine()
        self.assertEqual(len(sent['keyboard']), len(notes))
        for f, seen in notes.items():
            self.assertIn('kb', {hook for _, hook, _ in seen}, f)

    def test_the_keyboards_own_setting_comes_after_the_switch(self):
        """A frame goes: the scene paints, the switch mixes, the keyboard's own
        setting, the packing. So a keyboard set to a colour of its own shows
        only that, before, through and after a switch; and a dimmed one is the
        switch dimmed, the old scene's keyboard as much as the new one's."""
        from ledlab.engine import DESK_FADE_S, SWITCH_DELAYS
        green = {'keyboard': {'mode': 'solid', 'color': [0, 200, 0]}}
        sent, _, _, t0 = self.run_engine(lighting=green)
        self.assertGreater(sent['keyboard'][-1][0] - t0, SWITCH_DELAYS['kb'] + DESK_FADE_S)
        for s, colors in sent['keyboard']:
            self.assertEqual(set(colors), {(0, 200, 0)}, s - t0)
        self.assertTrue(any(set(c) - {self.RED, self.BLUE} for _, c in sent['mouse']))   # it fades
        half = {'keyboard': {'mode': 'scene', 'brightness_percent': 50}}
        sent, _, _, t0 = self.run_engine(lighting=half)
        rows = sent['keyboard']
        for (_, a), (_, b) in zip(rows, rows[1:]):
            self.assertLessEqual(max(abs(x - y) for p, q in zip(a, b) for x, y in zip(p, q)), 20)
        for s, colors in rows:
            age = s - t0
            if age < SWITCH_DELAYS['kb']:
                self.assertEqual(set(colors), {(100, 0, 0)}, age)
            elif age > SWITCH_DELAYS['kb'] + DESK_FADE_S + 0.1:
                self.assertEqual(set(colors), {(0, 0, 100)}, age)
            else:
                (r, g, b), = set(colors)
                self.assertLessEqual(r + b, 100, age)       # never brighter than half


class DeckIconTests(unittest.TestCase):
    PAGE = 1016                 # picture bytes in one USB page (deck.py)

    def loops(self):
        """(name, loop s, render) of each theme key's picture (key_icons.THEMES)."""
        from ledlab import key_icons
        for name in key_icons.THEMES:
            with self.subTest(name=name):
                source = key_icons.load(name)
                self.assertIsNotNone(source, f'key_icons/{name}.py is missing or broken')
                yield name, source[0], source[1]

    def test_every_theme_key_has_a_picture(self):
        from ledlab import key_icons
        self.assertEqual(set(key_icons.THEMES), {name for name, _ in THEME_KEYS.values()})

    def test_every_loop_joins_up_seamlessly(self):
        from PIL import ImageChops
        from ledlab import deck_icons, key_icons
        for name, loop, render in self.loops():
            self.assertTrue(2.0 <= loop <= 8.0, loop)
            self.assertAlmostEqual(loop * deck_icons.HZ, round(loop * deck_icons.HZ), 6)    # whole frames
            self.assertTrue(0.0 <= key_icons.POSTER_S[name] < loop)
            diff = ImageChops.difference(render(0.0), render(loop))
            self.assertLessEqual(max(hi for _, hi in diff.getextrema()), 4, name)

    def test_a_frame_is_a_key_sized_rgb_picture_and_the_same_every_time(self):
        for name, loop, render in self.loops():
            for t in (0.0, loop / 3):
                a, b = render(t), render(t)
                self.assertEqual((a.size, a.mode), ((160, 160), 'RGB'))
                self.assertEqual(a.tobytes(), b.tobytes())

    def test_every_frame_fits_five_usb_pages_as_the_deck_packs_it(self):
        """Each 1016-byte page is one more USB write a frame while the key plays,
        at the deck's JPEG quality (never lowered): five at most."""
        from ledlab import deck_icons
        from ledlab.deck import Deck
        for name, loop, render in self.loops():
            sizes = [len(Deck.jpeg(render(i / deck_icons.HZ))) for i in range(round(loop * deck_icons.HZ))]
            self.assertLessEqual(max(sizes), 5 * self.PAGE)

    def test_the_sleeping_still_is_not_black(self):
        """Two of the three theme keys sleep at any time: the poster frame, dimmed
        and desaturated as ThemeKeys shows it, must still read."""
        from PIL import ImageEnhance, ImageStat
        from ledlab import deck_icons, key_icons
        for name, loop, render in self.loops():
            still = ImageEnhance.Color(render(key_icons.POSTER_S[name])).enhance(deck_icons.IDLE_SATURATION)
            still = still.point(lambda v: int(v * deck_icons.IDLE_LEVEL))
            self.assertGreater(max(hi for _, hi in still.getextrema()), 60)
            self.assertGreater(sum(ImageStat.Stat(still).mean) / 3, 4)

    def bank(self, extra=()):
        import zlib
        from PIL import Image
        from ledlab import deck_icons, key_icons
        bank = deck_icons.IconBank(start=False)
        bank.frames = {name: [zlib.compress(Image.new('RGB', (160, 160), (200, i, 0)).tobytes())
                              for i in range(40)] for name in key_icons.THEMES + tuple(extra)}
        bank.ready.set()
        return bank

    def test_a_theme_key_without_a_picture_keeps_its_colour(self):
        """A picture that is missing or failed to draw is left out of the bank
        (IconBank._add): its key shows the theme's colour, the others their
        pictures."""
        from ledlab import deck_icons
        bank = self.bank()
        del bank.frames['ember']
        keys = deck_icons.ThemeKeys(bank, {9: 'ember', 10: 'beads', 11: 'firefly'})
        self.assertEqual(keys.ready_keys(), {10, 11})
        self.assertEqual(set(keys.pictures('ember', 0.0, 1.0, 100.0, {})), {10, 11})

    def test_only_changed_pictures_are_sent(self):
        from ledlab import deck_icons
        keys = deck_icons.ThemeKeys(self.bank(), {9: 'ember', 10: 'beads', 11: 'firefly'})
        self.assertEqual(set(keys.pictures('beads', 0.0, 1.0, 100.0, {})), {9, 10, 11})
        self.assertEqual(set(keys.pictures('beads', 0.0, 1.0, 101.0, {})), {10})   # awake now
        self.assertEqual(keys.pictures('beads', 0.0, 1.0, 101.05, {}), {})        # nothing new
        self.assertEqual(set(keys.pictures('beads', 0.2, 1.0, 101.1, {})), {10})  # only it plays
        self.assertEqual(set(keys.pictures('beads', 0.2, 1.0, 101.2, {9: 101.15})), {9})  # squeeze

    def test_deck_sends_pictures_on_the_bottom_row_and_colors_elsewhere(self):
        from unittest.mock import patch
        from ledlab import engine
        calls = []
        fake = Mock()
        fake.events.side_effect = lambda timeout: time.sleep(timeout) or ()   # no dial input
        fake.key_color.side_effect = lambda k, *rgb, force=False: calls.append(('heal' if force else 'color', k))
        fake.key_jpeg.side_effect = lambda k, jpeg: calls.append(('picture', k))
        state = State(None)
        controls = Controls(state, Mock())
        with patch.object(engine.deckmod, 'Deck', return_value=fake):
            deck = engine.Deck(controls, self.bank())
        try:
            keys = [(10, 20, 30)] * 12
            deck.send((keys, 1.0, state.view(), 'ember', 0.0))
            fake.ring_colors.assert_not_called()                # the rings have their own worker
            # and the number pad key (0) and the Time Warp key (8), whose pictures are drawn when first needed
            self.assertEqual(sorted(k for kind, k in calls if kind == 'picture'), [0, 8, 9, 10, 11])
            self.assertEqual(sorted(k for kind, k in calls if kind == 'color'), list(range(1, 8)))
            calls.clear()
            state.lighting({'deck-keys': {'mode': 'solid', 'color': [0, 0, 255]}})
            deck.send((keys, 1.0, state.view(), 'ember', 0.1))
            self.assertEqual(sorted(k for kind, k in calls if kind == 'color'), list(range(12)))
            self.assertNotIn('picture', [kind for kind, _ in calls])
        finally:
            deck.close(restore=False)

    def test_one_key_colour_goes_again_in_turn_in_case_the_deck_dropped_it(self):
        from unittest.mock import patch
        from ledlab import engine
        calls, shown = [], {}
        fake = Mock()
        fake.events.side_effect = lambda timeout: time.sleep(timeout) or ()

        def key_color(k, *rgb, force=False):           # as deck.Deck: only changes go, unless forced
            if not force and shown.get(k) == rgb:
                return False
            shown[k] = rgb
            calls.append((k, rgb, force))
            return True
        fake.key_color.side_effect = key_color
        state = State(None)
        controls = Controls(state, Mock())
        with patch.object(engine.deckmod, 'Deck', return_value=fake):
            deck = engine.Deck(controls, self.bank())
        try:
            keys = [(10 + 7 * i, 21, 30) for i in range(12)]
            deck.key_heal_due = 0.0                             # due, but every key just went
            deck.send((keys, 1.0, state.view(), 'ember', 0.0))
            self.assertEqual([c for c in calls if c[2]], [])
            healed = []
            for n in range(11):
                calls.clear()
                deck.key_heal_due = 0.0                         # due now
                deck.send((keys, 1.0, state.view(), 'ember', 0.1 * n))
                self.assertEqual(len(calls), 1)                 # nothing changed: only the heal
                k, rgb, force = calls[0]
                self.assertTrue(force)
                self.assertEqual(rgb, (keys[k][0] & ~3, 20, 28))  # as the deck is sent it
                healed.append(k)
            self.assertEqual(healed, [1, 2, 3, 4, 5, 6, 7, 1, 2, 3, 4])   # not the pictures' keys (0: the number pad's, 8: Time Warp's)
            calls.clear()
            deck.send((keys, 1.0, state.view(), 'ember', 1.2))  # the next one is KEY_HEAL_S away
            self.assertEqual(calls, [])
            self.assertGreater(deck.key_heal_due, time.monotonic() + engine.KEY_HEAL_S / 2)
            keys[2] = (200, 100, 0)                             # key 2, next in turn, changes:
            calls.clear()
            deck.key_heal_due = 0.0
            deck.send((keys, 1.0, state.view(), 'ember', 1.3))
            self.assertEqual(calls, [(2, (200, 100, 0), False), (5, (keys[5][0] & ~3, 20, 28), True)])
        finally:
            deck.close(restore=False)

    def test_key_picture_packets(self):
        from unittest.mock import patch
        from ledlab import deck as deckmod
        dev = deckmod.Deck.__new__(deckmod.Deck)
        dev.fd, dev._sent = 99, {('k', 9): (1, 2, 3)}
        dev._locks()
        written = []
        with patch.object(deckmod.os, 'write', side_effect=lambda fd, b: written.append(b)):
            dev.key_jpeg(9, bytes(range(256)) * 5)              # 1280 B -> 2 packets
        self.assertEqual([len(p) for p in written], [1024, 1024])
        self.assertEqual(written[0][:8], bytes([2, 7, 9, 0, 0xF8, 0x03, 0, 0]))   # 1016 B, part 0
        self.assertEqual(written[1][:8], bytes([2, 7, 9, 1, 0x08, 0x01, 1, 0]))   # 264 B, last
        self.assertNotIn(('k', 9), dev._sent)


if __name__ == '__main__':
    unittest.main()
