"""The firefly theme on everything that is lit (ledlab/rig_firefly.py): its Look on a mapped
machine keeps rig.py's contract and the timetable rule, and its Scene on this PC keeps the
engine's; the swarm falls into step along the show time's curves, on both PCs together and
the desk with them; the two halves agree on every shared moment; nothing pops; a press of a
knob is answered here and nowhere else; and the cooler's screen is a seamless loop the
screen takes."""
import cmath
import concurrent.futures
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from ledlab import rig, rig_firefly as R, state
from ledlab.controls import Dials
from ledlab.engine import Frame, pack_colors
from ledlab.looks import FAN_MM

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

# A slave's map as it told it, and its graphics card's row.
TOLD = {'case': '7000d', 'devices': [
    {'name': '34CD-1', 'kind': 'qx', 'lights': 34, 'place': 'tray-1', 'facing': 'out', 'turn': 135, 'layer': 'outer'},
    {'name': '34CD-2', 'kind': 'qx', 'lights': 34, 'place': 'tray-2', 'facing': 'out', 'turn': 135, 'layer': 'outer'},
    {'name': '34CD-3', 'kind': 'qx', 'lights': 34, 'place': 'tray-3', 'facing': 'out', 'turn': 135, 'layer': 'outer'},
    {'name': '34CD-4', 'kind': 'qx', 'lights': 34, 'place': 'tray-4', 'facing': 'out', 'turn': 135, 'layer': 'outer'},
    {'name': '34CD-13', 'kind': 'titan', 'lights': 20, 'place': 'cpu', 'facing': 'out', 'turn': 342, 'layer': 'outer'},
    {'name': '34CD-14', 'kind': 'cap', 'lights': 24, 'place': 'cpu-cap', 'facing': 'out', 'turn': 15, 'layer': 'outer'},
    {'name': '34CD-25', 'kind': 'other', 'lights': 0, 'place': None, 'facing': None, 'turn': None, 'layer': None},
    {'name': 'AB12-1', 'kind': 'qx', 'lights': 34, 'place': 'rear-1', 'facing': 'in', 'turn': 165, 'layer': 'outer'},
    {'name': 'AB12-2', 'kind': 'rx', 'lights': 8, 'place': 'top-3', 'facing': 'in', 'turn': 45, 'layer': 'outer'},
    {'name': 'AB12-3', 'kind': 'lx', 'lights': 18, 'place': 'top-3', 'facing': 'out', 'turn': 240, 'layer': 'inner'},
    {'name': 'AB12-4', 'kind': 'rx', 'lights': 8, 'place': 'top-1', 'facing': 'in', 'turn': 45, 'layer': 'outer'},
    {'name': 'AB12-5', 'kind': 'lx', 'lights': 18, 'place': 'top-2', 'facing': 'in', 'turn': 240, 'layer': 'inner'},
    {'name': 'AB12-6', 'kind': 'lx', 'lights': 18, 'place': 'top-1', 'facing': 'out', 'turn': 240, 'layer': 'inner'},
    {'name': 'AB12-7', 'kind': 'rx', 'lights': 8, 'place': 'top-2', 'facing': 'in', 'turn': 45, 'layer': 'outer'},
    {'name': 'AB12-13', 'kind': 'lx', 'lights': 18, 'place': 'front-1', 'facing': 'out', 'turn': 60, 'layer': 'outer'},
    {'name': 'AB12-14', 'kind': 'lx', 'lights': 18, 'place': 'front-2', 'facing': 'out', 'turn': 60, 'layer': 'outer'},
    {'name': 'AB12-15', 'kind': 'lx', 'lights': 18, 'place': 'front-3', 'facing': 'out', 'turn': 60, 'layer': 'outer'},
    {'name': 'AB12-16', 'kind': 'lx', 'lights': 18, 'place': 'front-4', 'facing': 'out', 'turn': 60, 'layer': 'outer'},
    {'name': '7550-1', 'kind': 'aorus', 'lights': 5, 'place': None, 'facing': None, 'turn': None, 'layer': None}]}
LIGHTS = rig.told_lights(TOLD)
HUB_A = {d['name'] for d in TOLD['devices'] if d['name'].startswith('34CD')}
HUB_B = {d['name'] for d in TOLD['devices'] if d['name'].startswith('AB12')}
_LOOKS = {}


def look(leader=False):
    """The Look on the slave (leader False) or on this PC's fans (True), made once."""
    if leader not in _LOOKS:
        _LOOKS[leader] = R.Look(R.this_lights() if leader else LIGHTS, leader=leader)
    return _LOOKS[leader]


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


class LookContractTests(unittest.TestCase):
    """rig.py's contract: a colour for each light asked for, in their order, from the show
    time and the lights' places alone."""

    def test_a_colour_for_each_light_and_only_what_is_asked(self):
        one = look()
        for t in (SHOW, when(0.4), when(0.66), when(0.9)):
            row = one.frame(t)
            self.assertEqual(len(row), len(LIGHTS))
            for c in row:
                self.assertEqual(len(c), 3)
                self.assertTrue(all(math.isfinite(v) and 0.0 <= v <= 255.0 for v in c), c)
            at = 0
            for name in one.order:
                n = one.size[name]
                self.assertEqual(one.frame(t, {name}), row[at:at + n], name)
                at += n
            self.assertEqual(one.frame(t, HUB_A) + one.frame(t, HUB_B) + one.frame(t, {'7550-1'}), row)
        self.assertEqual(one.frame(SHOW, set()), [])

    def test_the_same_picture_for_the_same_time_whoever_asks_and_in_any_order(self):
        """The timetable rule: no dice, no memory, no clock of its own. A Look made
        afresh, asked at other times first, or from several threads at once (one for
        each hub and one for the card, as the keeper asks), gives the same colours."""
        times = [when(u) + d for u in (0.1, 0.41, 0.5, 0.66) for d in (0.0, 0.37, 1.9)]
        first = [look().frame(t) for t in times]
        again = R.Look(LIGHTS)
        self.assertEqual([again.frame(t) for t in reversed(times)][::-1], first)
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            got = list(pool.map(lambda t: (look().frame(t, HUB_A), look().frame(t, HUB_B), look().frame(t, {'7550-1'})), times))
        self.assertEqual([a + b + c for a, b, c in got], first)
        source = (ROOT / 'ledlab' / 'rig_firefly.py').read_text()
        look_part = source[:source.index('# -- this PC')]
        self.assertNotIn('random', look_part)
        self.assertNotIn('time.', look_part)

    def test_the_machine_takes_it_and_never_falls_back_to_plain(self):
        machine = rig.Machine(LIGHTS)
        for t in (SHOW, when(0.66)):
            self.assertEqual(machine.row('firefly', t), look().frame(t))
        self.assertEqual(machine.faults, {})
        self.assertIs(rig._class('firefly'), R.Look)

    def test_lights_with_no_place_are_lit_all_the_same(self):
        """A device not yet placed, or a case this project does not know: every light
        sensibly lit (night green, not dark), with a firefly now and then."""
        odd = rig.told_lights({**TOLD, 'case': 'a-case-of-tomorrow'})
        self.assertTrue(all(light.at is None for light in odd))
        one = R.Look(odd)
        flashed = set()
        for k in range(0, 400):
            row = one.frame(SHOW + k * 0.05)
            self.assertEqual(len(row), len(odd))
            self.assertTrue(all(c[1] > 20.0 for c in row))
            flashed.update(i for i, c in enumerate(row) if c[0] > 100.0)
        self.assertGreater(len(flashed), 20)
        self.assertEqual(R.Look(()).frame(SHOW), [])

    def test_the_cooler_is_the_moon_and_the_card_its_own(self):
        """The cooler is the slave's moon: its side the bright limb (as bright as a
        light goes, periwinkle), its ring the halo in the halo's blue; a cloud dims both.
        The card's three fans are fireflies, its logos glow-worms."""
        one = look()
        self.assertEqual(set(one.moon), {'34CD-13', '34CD-14'})
        clear = next(t for t in (SHOW + k for k in range(200)) if R.cloud(t) is None)
        row = dict(zip(one.order, [None] * len(one.order)))
        at = 0
        got = one.frame(clear)
        for name in one.order:
            row[name] = got[at:at + one.size[name]]
            at += one.size[name]
        limb, ring = row['34CD-13'], row['34CD-14']
        self.assertTrue(all(b > 200.0 and b > g > r for r, g, b in limb), limb)
        self.assertTrue(all(b > 150.0 and b > 2.0 * g for r, g, b in ring), ring)
        dense = next(t for t in (SHOW + k * 0.05 for k in range(20000))
                     if R.cloud(t) is not None and R.cloud(t)[1] > 0.5 and abs(R.cloud(t)[0] - 0.5) < 0.02)
        self.assertLess(R.moonlight(dense), 0.7)                # the night loses the moon's light
        # and the limb dims as the cloud's body passes over it, on the right, where it shows
        over = next(t for t in (dense + k * 0.02 for k in range(-400, 400))
                    if R.cloud(t) is not None and abs(-1.4 + 2.8 * (R.cloud(t)[0] if R.cloud(t)[3] > 0 else 1.0 - R.cloud(t)[0]) - 0.9) < 0.03)
        dimmed = one.frame(over, {'34CD-13'})
        self.assertLess(sum(c[2] for c in dimmed), 0.85 * sum(c[2] for c in limb))
        lanterns = [f for f in one.flies if f.kind == 'lantern']
        self.assertEqual(len(lanterns), 3)
        card = [one.frame(SHOW + k * 0.05, {'7550-1'}) for k in range(300)]
        self.assertTrue(any(c[0][0] > 120.0 for c in card) and any(c[2][0] > 120.0 for c in card))
        self.assertTrue(all(c[3][2] < 20.0 and c[3][1] > c[3][0] for c in card))    # a glow-worm: dim warm green

    def test_this_pcs_moon_is_its_rear_fan_and_its_lights_are_its_strand(self):
        one = look(True)
        self.assertEqual(one.moon, ('fan-1',))
        self.assertEqual(len(one.lights), 328)
        from ledlab.linkmap import LEDS
        self.assertEqual([(light.device, light.index) for light in one.lights[:3]], [('fan-1', 0), ('fan-1', 1), ('fan-1', 2)])
        self.assertEqual([light.device for light in one.lights], [f'fan-{led.ch}' for led in LEDS])


class ThisPcPlacesTests(unittest.TestCase):
    """This PC's fans stand where the 3D page stands them (its saved layout), and each
    light sits round its ring at the engine's angle (linkmap.py's ring datum, measured on
    real fans and the one every theme is painted on), the same
    on all twelve fans; the page draws its lights there on the fans it has calibrated."""
    FAN_MM = FAN_MM
    LAYOUT = {f'fan-{ch}': (FAN_MM[ch], R.PAGE_TURN[ch]) for ch in FAN_MM}      # a saved layout: the page's own turns (PAGE_TURN)

    def places(self, layout=None):
        return {(light.device, light.ring, light.index): light.at for light in R.this_lights(layout or self.LAYOUT)}

    def way(self, at, name, ring, index, middle=None):
        """Which way a light is from its fan's middle: 'up', 'down', 'front', 'rear',
        'glass', 'back', or two of them joined for one between."""
        c = middle or self.FAN_MM[int(name[4:])]
        d = [a - b for a, b in zip(at[(name, ring, index)], c)]
        size = max(abs(v) for v in d)
        words = (('front', 'rear'), ('up', 'down'), ('glass', 'back'))
        return '-'.join(sorted(words[k][0 if d[k] > 0 else 1] for k in range(3) if abs(d[k]) > 0.4 * size))

    def test_the_copies_are_the_pages(self):
        """The layout's units and the fans' middles and sizes are the page's (case-fans.js),
        and every fan the page has calibrated has the engine's ring datum (fan-layout.js
        LED_FACE_DATUM: "The engine's ring datum is 120 clockwise from up, plus half a
        segment"), so there the page and the theme agree."""
        import re
        from ledlab.linkmap import DATUM
        js = (ROOT / 'ledlab' / 'fan-layout.js').read_text()
        body = re.search(r'LED_FACE_DATUM\s*=\s*Object\.freeze\(\{([^}]*)\}\)', js).group(1)
        calibrated = {name: float(deg) for name, deg in re.findall(r"'(fan-\d+)'\s*:\s*(\d+)", body)}
        self.assertTrue({'fan-2', 'fan-15', 'fan-18'} <= set(calibrated), calibrated)
        self.assertEqual(set(calibrated.values()), {DATUM})
        mounts = (ROOT / 'ledlab' / 'case-fans.js').read_text()
        unit = re.search(r'MM_PER_LAYOUT_UNIT = (\d+);\s*export const CASE_LAYOUT_ORIGIN = \[([^\]]*)\]', mounts)
        self.assertEqual((float(unit.group(1)), tuple(float(v) for v in unit.group(2).split(','))), (R.LAYOUT_MM, R.LAYOUT_ORIGIN))
        for ch, at in self.FAN_MM.items():
            mount = re.search(rf"'fan-{ch}': \{{position: \[([^\]]*)\], size: (\d+)", mounts)
            self.assertEqual(tuple(float(v) for v in mount.group(1).split(',')), at, ch)
            self.assertEqual(int(mount.group(2)), 120 if ch in (3, 5) else 140, ch)

    def test_every_light_is_at_the_engines_angle_round_its_fan(self):
        """On all twelve fans each light's angle in its fan's own plane (clockwise from the
        fan's up, seen from its lit face, as the layout turns the fan) is linkmap's; a QX's
        back rings sit behind its front rings (linkmap's order). Seen from where you sit:
        the glass row and the side column start at half past four and run clockwise, the
        front column and the rear fan at the back and below, the floor pair toward the front
        and the glass."""
        from ledlab.linkmap import FAN_LEDS
        lights = {(l.device, l.ring, l.index): (l, l.at) for l in R.this_lights(self.LAYOUT)}
        at = {key: place for key, (_, place) in lights.items()}
        for ch, leds in FAN_LEDS.items():
            name, c = f'fan-{ch}', self.FAN_MM[ch]
            right, up = R._turned(R.PAGE_TURN[ch])
            mine = [light for key, (light, _) in lights.items() if key[0] == name]
            self.assertEqual(len(mine), len(leds))
            for light, led in zip(sorted(mine, key=lambda l: (l.ring, l.index)), sorted(leds, key=lambda l: l.idx)):
                d = [a - b for a, b in zip(light.at, c)]
                angle = math.atan2(sum(x * y for x, y in zip(d, right)), sum(x * y for x, y in zip(d, up)))
                self.assertAlmostEqual((angle - led.angle + math.pi) % (2 * math.pi) - math.pi, 0.0, places=3, msg=(name, led.idx))
        want = {**dict.fromkeys(('fan-2', 'fan-4', 'fan-6', 'fan-13', 'fan-15', 'fan-18'), ('down-front', 'down-rear')),
                **dict.fromkeys(('fan-1', 'fan-14', 'fan-16', 'fan-17'), ('back-down', 'down-glass')),
                **dict.fromkeys(('fan-3', 'fan-5'), ('front-glass', 'glass-rear'))}
        for name, (first, fourth) in want.items():
            self.assertEqual((self.way(at, name, 0, 0), self.way(at, name, 0, 3)), (first, fourth), name)
        for name in ('fan-1', 'fan-2', 'fan-4', 'fan-13', 'fan-15'):
            for i in range(12):
                self.assertEqual(at[(name, 1, i)], at[(name, 0, i)])

    def test_on_the_fans_the_page_has_calibrated_the_page_draws_them_there(self):
        """fan-2, fan-15 and fan-18: where the page draws each light (fan-layout.js
        ledAngle with its LED_FACE_DATUM, the fan stood by the layout, case-fans.js), worked
        out here the page's way, is where the theme takes it to be. The other nine the page
        draws turned until it is calibrated on the real fans: the page's to mend."""
        for name in ('fan-2', 'fan-15', 'fan-18'):
            c, turn = self.LAYOUT[name]
            right, up = R._turned(turn)
            size = 140.0 / 120.0
            for light in R.this_lights(self.LAYOUT):
                if light.device != name:
                    continue
                count = (12, 12, 6, 4)[light.ring]
                step = 2 * math.pi / count
                a = light.index * step + math.radians(120.0) + step / 2          # ledAngle, datum 120
                r = (54.0 if light.ring < 2 else 18.3) * size
                page = tuple(c[k] + r * (math.sin(a) * right[k] + math.cos(a) * up[k]) for k in range(3))
                self.assertLess(math.dist(page, light.at), 0.01, (name, light.ring, light.index))

    def test_a_fan_moved_on_the_page_takes_its_lights_with_it(self):
        """The theme reads the page's saved layout, so a fan moved or turned on the
        mapper is where the theme takes it to be, at the next theme switch."""
        import json
        import tempfile
        moved = dict(self.LAYOUT)
        middle = (self.FAN_MM[4][0] + 100.0, self.FAN_MM[4][1], self.FAN_MM[4][2])
        moved['fan-4'] = (middle, (0.0, 0.0, 90.0))             # 100 mm to the front, a quarter turn about its own axis
        at = self.places(moved)
        self.assertEqual((self.way(at, 'fan-4', 0, 0, middle), self.way(at, 'fan-4', 0, 3, middle)), ('front-up', 'down-front'))
        self.assertEqual(at[('fan-6', 0, 0)], self.places()[('fan-6', 0, 0)])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'fan-layout.json'
            fans = {name: {'position': [(v - o) / R.LAYOUT_MM for v, o in zip(c, R.LAYOUT_ORIGIN)], 'rotation': list(r), 'airflow': 0}
                    for name, (c, r) in moved.items()}
            path.write_text(json.dumps({'version': 2, 'fans': fans}))
            held = R.saved_layout(path)
            self.assertEqual(R.this_lights(held), R.this_lights(moved))
            del fans['fan-3']
            path.write_text(json.dumps({'version': 2, 'fans': fans}))
            self.assertIsNone(R.saved_layout(path))             # not whole: the theme stands the fans as the copies say
            self.assertIsNone(R.saved_layout(Path(folder) / 'none.json'))


class StoryTests(unittest.TestCase):
    """The curves the theme falls into step along, worked out from the show time alone."""

    def test_the_curves_in_order_and_never_the_same_twice(self):
        seen = set()
        for k in range(0, 20000):
            t = SHOW + k * 0.13
            s_in, s_all, peak = R.coupling(t)
            for v in (s_in, s_all, peak):
                self.assertTrue(0.0 <= v <= 1.0)
            self.assertLessEqual(s_all, s_in + 1e-9)            # the groves answer each other once each is in step
            self.assertLessEqual(peak, s_all + 1e-9)            # trains only when the whole room is
            seen.add(R.story(t)[0])
        lengths = []
        for k0 in range(R.story(SHOW)[0] + 1, R.story(SHOW)[0] + 9):
            starts = [t for t in (SHOW + j * 0.05 for j in range(40000)) if R.story(t)[0] == k0]
            lengths.append(round(starts[-1] - starts[0]))
        self.assertGreater(len(set(lengths)), 3)                # each gathering its own length
        self.assertTrue(all(80 < n < 125 for n in lengths), lengths)

    def test_no_firefly_ever_runs_backwards(self):
        """A firefly's clock only goes forward, never faster than twice its beat nor
        slower than a third of it: no flash is ever drawn twice or skipped back."""
        for one in (look(), look(True)):
            flies = [f for f in one.flies if f.kind != 'lantern'][:24]
            lo, hi = 9.0, 0.0
            for k in range(0, 7000):
                t = SHOW + k * 0.03
                a, b = one.shared(t), one.shared(t + 0.01)
                for fly in flies:
                    v = (one.phase(fly, b) - one.phase(fly, a)) / 0.01 * R.P0
                    lo, hi = min(lo, v), max(hi, v)
            self.assertGreater(lo, 0.33)
            self.assertLess(hi, 2.0)

    def test_scattered_then_each_grove_then_the_whole_room_in_step(self):
        """Scattered, each firefly on its own clock; then each grove in step with
        itself, the two groves half a beat apart, answering each other; then every
        firefly of both PCs and of the desk at one moment."""
        scene = R.Scene()
        lead, other = look(True), look()

        def phases(t):
            sh_lead, sh_other = lead.shared(t), other.shared(t)
            mine = [lead.phase(f, sh_lead) for f in lead.flies if f.kind == 'swarm']
            theirs = [other.phase(f, sh_other) for f in other.flies if f.kind == 'swarm']
            desk = [scene.desk_flash(f, scene.shared(t))[3] + 0.0 for flies in scene.desk.values() for f in flies]
            return mine, theirs, desk

        mine, theirs, _ = phases(when(0.12))
        self.assertLess(order(mine), 0.6)
        self.assertLess(order(theirs), 0.6)
        mine, theirs, _ = phases(when(0.40))
        self.assertGreater(order(mine), 0.85)
        self.assertGreater(order(theirs), 0.85)
        gap = cmath.phase(sum(cmath.exp(2j * math.pi * p) for p in mine) / sum(cmath.exp(2j * math.pi * p) for p in theirs))
        self.assertAlmostEqual(abs(gap) / (2 * math.pi), 2 * R.APART, delta=0.12)         # half a beat apart
        t = when(0.66)
        mine, theirs, _ = phases(t)
        self.assertGreater(order(mine + theirs), 0.98)
        sh = scene.shared(t)
        desk = [scene.desk_flash(f, sh) for flies in scene.desk.values() for f in flies]
        beat = t / R.P0
        for env, kept, before, k, p, a, n in desk:
            self.assertAlmostEqual(((beat - k - a / R.P0) + 0.5) % 1.0 - 0.5, 0.0, delta=0.02)

    def test_the_peak_bursts_in_trains_with_the_dark_between(self):
        """At the peak every firefly of both PCs flashes in the same train of pulses,
        and between the bursts the meadow holds its light back."""
        t0 = when(0.665)
        other, lead = look(), look(True)
        pulses = {R.pulses(k) for k in range(int(t0 / R.P0) - 2, int(t0 / R.P0) + 3)}
        self.assertTrue(pulses & {2, 3}, pulses)
        lit_other, lit_lead = [], []
        for k in range(int(3.4 * FPS)):
            t = t0 + k / FPS
            lit_other.append(sum(c[1] for c in other.frame(t, HUB_B)))
            lit_lead.append(sum(c[1] for c in lead.frame(t)))
        for lit in (lit_other, lit_lead):
            top, bottom = max(lit), min(lit)
            self.assertGreater(top, 1.6 * bottom)
            bright = [k for k, v in enumerate(lit) if v > bottom + 0.6 * (top - bottom)]
            runs = sum(1 for a, b in zip(bright, bright[1:]) if b - a > 4) + 1
            self.assertGreaterEqual(runs, 2)                    # a train: pulses with the dark between
        def onset(lit):
            top, bottom = max(lit), min(lit)
            return next(k for k, v in enumerate(lit) if v > bottom + 0.5 * (top - bottom))
        self.assertLess(abs(onset(lit_other) - onset(lit_lead)), 0.12 * FPS)      # both PCs burst at the same moment


class SharedMomentTests(unittest.TestCase):
    """The two halves agree: what is meant to fall at the same moment on both PCs comes
    from the same functions of the show time."""

    def test_the_weather_is_one_night(self):
        lead, other = look(True), look()
        for k in range(0, 3000):
            t = SHOW + k * 0.4
            a, b = lead.shared(t), other.shared(t)
            for key in ('s_in', 's_all', 'peak', 'moon', 'cloud', 'gust', 'star'):
                self.assertEqual(a[key], b[key], key)

    def test_a_shooting_star_falls_on_one_tower_at_a_time(self):
        stars, prev = [], None
        for k in range(0, 60000):
            t = SHOW + k * 0.02
            s = R.shooting_star(t)
            if s is not None and prev is None:
                stars.append((t, s[1]))
                self.assertLess(R.coupling(t)[2], 0.05)
            prev = s
        self.assertGreater(len(stars), 25)                      # about one every half minute
        here = sum(1 for _, h in stars if h)
        self.assertTrue(0.25 * len(stars) < here < 0.75 * len(stars))
        t, here = stars[0]
        lead, other = look(True), look()
        lit_lead = max(max(c[2] for c in lead.frame(t + d)) for d in (0.15, 0.3, 0.45, 0.55))
        quiet = max(max(c[2] for c in lead.frame(t - 1.0 + d)) for d in (0.15, 0.3, 0.45, 0.55))
        self.assertEqual(lit_lead > quiet + 2.0, here)

    def test_the_scene_paints_this_pcs_grove_from_the_show_time(self):
        """The Scene's fans are the leader's Look at frame.show, whatever the engine's
        own clock says."""
        scene = R.Scene()
        frame = Frame()
        for t_engine, show in ((0.0, when(0.3)), (5000.0, when(0.66)), (12.5, when(0.9))):
            frame.clear()
            frame.show = show
            scene.render(frame, t_engine, 1.0 / FPS)
            self.assertEqual(sent(frame.buf), sent(look(True).frame(show)))      # the engine limits it as the Look does


class SmoothTests(unittest.TestCase):
    """No pops: the largest one-frame change of any light, on what is sent at 95 frames a
    second, over a whole gathering with two presses of the knobs; for the mouse, the pad
    and the rings also between two of the frames they are really sent (engine.run)."""
    # measured over a whole gathering in one harness (the old firefly: fans 94,
    # keyboard 54, mouse 47, stand 52, rings 35, pad 16, deck keys 60; at their own rates mouse 89,
    # pad 40, rings 121); this theme: fans 93 and the slave 91, a train's pulse rising in
    # 0.09 s as the old one's do; deck keys 73, the painter catching up while a press's answer runs
    # over the peak's blinks; rings 142 at 30 a second, a pulse in three frames, as the old one's.
    # The four Corsair logos are one voice (Scene.logo, LogoTests): the pad's logo flashes with
    # the other three, and over two gatherings a logo's largest step is 32 at 95
    # a second (all four), 61 at the mouse's own rate and 80 at the pad's, each in a train's pulse.
    # So the pad's logo has bounds of its own ('pad-logo') and its rim keeps the old one's ('pad')
    MOST = {'fans': 100, 'second': 100, 'kb': 55, 'mouse': 55, 'stand': 65, 'rings': 55, 'pad': 20,
            'pad-logo': 40, 'deck': 85}
    OWN = {'mouse': (47.5, 95), 'pad': (40.0, 45), 'pad-logo': (40.0, 90), 'rings': (30.0, 150)}      # (sent a second, most)

    def test_no_light_jumps(self):
        from ledlab import mm700
        scene, other = R.Scene(), look()
        start = when(0.0)
        prev, worst = None, dict.fromkeys(self.MOST, 0)
        own = {name: [] for name in self.OWN}
        for k, (show, frame) in enumerate(run(scene, start, 105.0, presses=((start + 20.0, 0), (start + 61.0, 1)))):
            now = {'fans': sent(frame.buf), 'kb': sent(frame.kb), 'mouse': sent(frame.mouse), 'stand': sent(frame.stand),
                   'pad': sent([c for i, c in enumerate(frame.pad) if i != mm700.LOGO]), 'pad-logo': sent([frame.pad[mm700.LOGO]]),
                   'rings': sent(frame.rings),
                   'deck': sent([frame.deck_keys[k] for k in scene.deck_keys]), 'second': sent(other.frame(show))}
            if prev is not None:
                for name, row in now.items():
                    for a, b in zip(row, prev[name]):
                        worst[name] = max(worst[name], max(abs(x - y) for x, y in zip(a, b)))
            for name, (hz, _) in self.OWN.items():
                if int(k * hz / FPS) != int((k - 1) * hz / FPS) or k == 0:
                    own[name].append(now[name])
            prev = now
        for name, most in self.MOST.items():
            self.assertLessEqual(worst[name], most, (name, worst))
        for name, (_, most) in self.OWN.items():
            rows = own[name]
            jump = max(max(abs(x - y) for a, b in zip(r1, r0) for x, y in zip(a, b)) for r0, r1 in zip(rows, rows[1:]))
            self.assertLessEqual(jump, most, name)

    def test_what_a_firefly_leaves_never_steps_as_its_light_goes_out(self):
        """Each firefly alone, over two beats scattered and two at the peak, on both PCs:
        while its flash goes out, its light and what it leaves change only a little from
        one frame to the next (a far one leaves nothing, lit or not). A far firefly's
        afterglow drawn only while it was lit would drop in one frame as it went dark
        (98 of 255 on this PC's fans, 100 on the other's, every flash)."""
        for one in (look(), look(True)):
            for t0 in (when(0.1), when(0.66)):
                for f, fly in enumerate(one.flies):
                    name, prev = fly.device, None
                    for k in range(int(2 * R.P0 * FPS)):
                        sh = one.shared(t0 + k / FPS)
                        sh['star'] = None                       # a shooting star crosses fast: not this test's
                        state = {g: (0.0, 0.0, 0.0, 0, 0, 1.0) for g in one.need[name]}
                        state[f] = one.flash_of(fly, sh)
                        row = sent(one.device(name, sh, state))
                        env = state[f][0]
                        if prev is not None and prev[1] <= 0.05 and env <= prev[1] + 1e-3:      # going out, not rising
                            # its own light falls by at most 1.3 * 1.6 * 255 for each 1 of `env` (_flash):
                            # more than that, and a few for the night, is what it left stepping
                            jump = max(max(abs(a - b) for a, b in zip(x, y)) for x, y in zip(row, prev[0]))
                            self.assertLess(jump, 6 + 530 * (prev[1] - env), (fly.kind, name, round(k / FPS, 3)))
                        prev = (row, env)


class LogoTests(unittest.TestCase):
    """The four Corsair logos (the keyboard's bar, the mouse's palm, the stand's post, the
    pad's hub) are one voice of the night (Scene.logo: as if on one string, baked into the
    theme's own music with no clock of their own): the same colour at the same moment on all four, from the show time alone."""

    @staticmethod
    def four(frame):
        from ledlab import kb_looks, mm700, nightsword, st100
        return (frame.kb[kb_looks.LOGO], frame.mouse[nightsword.LOGO], frame.stand[st100.LOGO], frame.pad[mm700.LOGO])

    @staticmethod
    def tops(scene, start, seconds):
        """The show times at which the logos' flash comes up through most of its height."""
        out, was = [], 0.0
        for k in range(int(seconds * FPS)):
            green = scene.logo(scene.shared(start + k / FPS))[1]
            if was <= 215.0 < green:
                out.append(start + k / FPS)
            was = green
        return out

    def test_the_four_are_one_colour_at_every_moment_and_never_out(self):
        start = when(0.0)
        for show, frame in run(R.Scene(), start, 105.0, presses=((start + 20.0, 0), (start + 61.0, 1))):
            a, b, c, d = self.four(frame)
            self.assertTrue(a == b == c == d, show - start)
            self.assertGreater(a[1], 40.0, show - start)        # dimmed between a train's pulses, never out

    def test_each_is_right_however_often_it_is_drawn(self):
        """The engine draws the mouse every second frame, the pad on a clock of its own and
        the keyboard only when something reads it: each logo is then what it is in a scene
        whose hooks are all called every frame."""
        every, seldom, whole, part, dt = R.Scene(), R.Scene(), Frame(), Frame(), 1.0 / FPS
        start = when(0.56)
        for k in range(int(9.0 * FPS)):
            for scene, frame in ((every, whole), (seldom, part)):
                frame.clear()
                frame.show = start + k * dt
                scene.render(frame, k * dt, dt)
            every.render_kb(whole, k * dt, dt)
            every.render_mouse(whole, k * dt, dt)
            every.render_stand(whole, k * dt, dt)
            every.render_pad(whole, k * dt, dt)
            want = self.four(whole)
            if k % 24 == 0:
                seldom.render_kb(part, k * dt, dt)
                self.assertEqual(self.four(part)[0], want[0])
            if k % 2 == 0:
                seldom.render_mouse(part, k * dt, dt)
                self.assertEqual(self.four(part)[1], want[1])
            if k % 5 == 0:
                seldom.render_stand(part, k * dt, dt)
                self.assertEqual(self.four(part)[2], want[2])
            if int(k * 40.0 / FPS) != int((k - 1) * 40.0 / FPS):
                seldom.render_pad(part, k * dt, dt)
                self.assertEqual(self.four(part)[3], want[3])

    def test_they_flash_with_this_grove_and_with_the_other_while_the_two_answer(self):
        """Scattered, one flash a beat, on this grove's beat; while the groves answer each
        other half a beat apart, one with each grove, as each Look has its beat; one again
        when the room is whole; and at the peak the pulses of the trains."""
        scene, beats = R.Scene(), 6
        rise = R.Scene.LOGO_FLASH[0]

        def late(t, leader):
            """s since the grove's beat last came round, at show time t."""
            return (look(leader).shared(t)['beat'] % 1.0) * R.P0
        scattered = self.tops(scene, when(0.08), beats * R.P0)
        self.assertIn(len(scattered), (beats - 1, beats, beats + 1))
        self.assertTrue(all(late(t, True) < rise for t in scattered))
        start = when(0.39)
        self.assertEqual(R.coupling(start)[:2], (1.0, 0.0))
        answering = self.tops(scene, start, 4 * R.P0)
        self.assertIn(len(answering), (7, 8, 9))
        ours = [t for t in answering if late(t, True) < rise]
        theirs = [t for t in answering if late(t, False) < rise]
        self.assertEqual(sorted(ours + theirs), answering)             # every flash is one grove's
        self.assertGreaterEqual(min(len(ours), len(theirs)), 3)
        whole = self.tops(scene, when(0.545), 3 * R.P0)
        self.assertIn(len(whole), (2, 3, 4))
        start = when(0.66)
        beat = math.floor(start / R.P0) + 1
        self.assertGreater(R.pulses(beat), 1)
        train = self.tops(scene, beat * R.P0 - 0.05, R.P0)
        self.assertEqual(len(train), R.pulses(beat))                   # a pulse for each of the case's
        for t, j in zip(train, range(R.pulses(beat))):
            self.assertLess(abs(t - beat * R.P0 - j * R.TRAIN_GAP), R.Scene.LOGO_BLINK[0])

    def test_this_towers_shooting_star_glints_on_them(self):
        t = SHOW
        while True:
            star = R.shooting_star(t)
            if star is not None and star[1] and 0.55 < star[0] < 0.6:
                break
            t += 0.02
        scene = R.Scene()
        r, g, b = scene.logo(scene.shared(t))
        self.assertGreater(b, 150.0)
        self.assertGreater(b, r)


class KnobTests(unittest.TestCase):
    """The knobs are this PC's own: a press is a penlight the meadow answers, the desk
    first and the case after; it never moves a firefly's clock, so this grove stays in
    step with the other PC."""

    def test_a_press_is_answered_near_first_and_leaves_the_clocks_alone(self):
        start = when(0.12)
        quiet = {show: list(frame.buf) for show, frame in run(R.Scene(), start, 8.0, hooks=False)}
        pressed = R.Scene()
        first = {}
        for show, frame in run(pressed, start, 8.0, presses=((start + 1.0, 0),), hooks=False):
            for f, fly in enumerate(pressed.look.flies):
                if fly.kind == 'swarm' and f not in first:
                    a, b = pressed.spans[fly.device]
                    if any(abs(x[1] - y[1]) > 30.0 for x, y in zip(frame.buf[a:b], quiet[show][a:b])):
                        first[f] = show - start - 1.0
            if show > start + 6.0:
                self.assertEqual(frame.buf, quiet[show])        # the answers over, the same picture again
        self.assertGreater(len(first), 8)
        near = min(first, key=first.get)
        far = max(first, key=first.get)
        from ledlab.looks import travel
        self.assertLess(travel('rings', pressed.look.flies[near].home), travel('rings', pressed.look.flies[far].home))
        self.assertGreater(min(first.values()), 0.3)
        self.assertLess(max(first.values()), 2.5)

    def test_a_press_soon_after_another_wipes_nothing(self):
        """The knob pressed again before the first press's answers have faded: every
        answer is drawn until its light is gone, so nothing steps (a wiped answer would drop
        the mouse's wheel 98 of 255 in one frame as a second press's answer came)."""
        start = when(0.0)
        prev, worst = None, {}
        for show, frame in run(R.Scene(), start, 16.0, presses=((start + 10.0, 0), (start + 11.2, 0), (start + 12.0, 1))):
            now = {'fans': sent(frame.buf), 'mouse': sent(frame.mouse), 'stand': sent(frame.stand), 'rings': sent(frame.rings),
                   'kb': sent(frame.kb)}
            if prev is not None:
                for name, row in now.items():
                    jump = max(max(abs(x - y) for x, y in zip(a, b)) for a, b in zip(row, prev[name]))
                    worst[name] = max(worst.get(name, 0), jump)
            prev = now
        for name, most in (('mouse', 55), ('stand', 65), ('rings', 55), ('kb', 55), ('fans', 100)):
            self.assertLessEqual(worst[name], most, (name, worst))

    def test_a_press_flashes_the_ring_and_a_turn_rides_the_finger(self):
        scene, frame, dials, dt = R.Scene(), Frame(), Dials(), 1.0 / FPS
        show = when(0.12)
        quiet = None
        for k in range(40):
            if k == 10:
                dials.press(0)
            if 20 <= k < 30:
                dials.turn(1, 1)
            frame.clear()
            knobs = frame.dials = dials.step(dt, (1.0, 0.5))
            frame.show = show + k * dt
            scene.render(frame, k * dt, dt)
            scene.render_rings(frame, k * dt, dt, knobs)
            if k == 9:
                quiet = list(frame.rings)
            if k == 18:
                self.assertTrue(all(c[1] > q[1] + 60.0 for c, q in zip(frame.rings[:4], quiet[:4])))     # all of the left flash
            if k == 29:
                self.assertGreater(max(c[1] for c in frame.rings[4:]), 150.0)          # one rides under the finger


class LoadTests(unittest.TestCase):
    def test_the_look_loads_with_nothing_but_looks(self):
        """On the other PC the keeper loads this file for the Look: it needs looks.py and
        nothing of this PC's (no anims, no engine, no device), until a Scene is made."""
        code = ('import sys; import ledlab.rig_firefly as r; '
                'bad = [m for m in ("ledlab.anims", "ledlab.engine", "ledlab.kb_looks", "ledlab.linkmap", "ledlab.st100") if m in sys.modules]; '
                'print(bad)')
        out = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        self.assertEqual(out.strip(), '[]')


if __name__ == '__main__':
    unittest.main()
