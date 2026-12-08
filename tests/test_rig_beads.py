"""Beads on the whole rig (ledlab/rig_beads.py): what must hold.

- The look for a mapped machine keeps rig.py's contract: a colour for each light, in range,
  only for the devices asked, the same picture for the same show time however it is asked
  (fresh or used, from the map or as told, from several threads at once), and it lights any
  machine, not only the slave whose map is below.
- It finds that slave's parts from where their lights are: the cooler and its cap as the
  heart, the radiator's fan over it as the eave, the two stacks of four as the columns, the
  rear fan as the whirl, the card as the pool.
- Nothing pops: on what is sent, no light steps further in one frame than the old beads
  already did, on either PC or the desk.
- This PC's scene keeps the engine's interface and costs no more a frame than the old
  beads; it leaves the strip, the board and the memory as they are (no palette, no RAM of
  its own).
- The two halves agree on what is shared: the main drops land in both pools on the same
  slots in the same colour, the heavy drop lands on both at once, the whirls' gusts come
  together; the desk drips on the off-beat.
- The heavy drop falls in every window, on both: a main path rests on no heavy slot, so the
  bead hangs and the pool answers every time the machine holds its breath.
- The cooler's screen: a whole loop that the screen takes, its strikes in step with the
  cooler's.
- The four Corsair logos on this PC's desk (the keyboard bar's middle block, the mouse's, the
  pad's, the stand's) are one bead: the same colour at the same show time on all four, every
  moment of it one of the main path's drops, brightest as a drop lands in the pool, never a
  pop and never dark.
"""
import json
import math
from pathlib import Path
import re
import statistics
import tempfile
import threading
import time
import unittest
from unittest import mock

from ledlab import anims, engine, kb_looks, linkmap, mm700, nightsword, rig, rig_beads as rb, st100, state
from ledlab.controls import Dials

# A slave's map as it told it: its devices, in its hubs' order, with
# their places. The card is the map's one more row of five lights, with no place.
_D = ('name', 'kind', 'lights', 'place', 'facing', 'turn', 'layer')
TOLD = {'case': '7000d', 'devices': [dict(zip(_D, d)) for d in (
    ('34CD-1', 'qx', 34, 'tray-1', 'out', 135, 'outer'), ('34CD-2', 'qx', 34, 'tray-2', 'out', 135, 'outer'),
    ('34CD-3', 'qx', 34, 'tray-3', 'out', 135, 'outer'), ('34CD-4', 'qx', 34, 'tray-4', 'out', 135, 'outer'),
    ('34CD-13', 'titan', 20, 'cpu', 'out', 342, 'outer'), ('34CD-14', 'cap', 24, 'cpu-cap', 'out', 15, 'outer'),
    ('34CD-25', 'other', 0, None, None, None, None),
    ('AB12-1', 'qx', 34, 'rear-1', 'in', 165, 'outer'), ('AB12-2', 'rx', 8, 'top-3', 'in', 45, 'outer'),
    ('AB12-3', 'lx', 18, 'top-3', 'out', 240, 'inner'), ('AB12-4', 'rx', 8, 'top-1', 'in', 45, 'outer'),
    ('AB12-5', 'lx', 18, 'top-2', 'in', 240, 'inner'), ('AB12-6', 'lx', 18, 'top-1', 'out', 240, 'inner'),
    ('AB12-7', 'rx', 8, 'top-2', 'in', 45, 'outer'), ('AB12-13', 'lx', 18, 'front-1', 'out', 60, 'outer'),
    ('AB12-14', 'lx', 18, 'front-2', 'out', 60, 'outer'), ('AB12-15', 'lx', 18, 'front-3', 'out', 60, 'outer'),
    ('AB12-16', 'lx', 18, 'front-4', 'out', 60, 'outer'), ('7550-1', 'aorus', 5, None, None, None, None))]}
LIGHTS = rig.told_lights(TOLD)
HUBS = {hub: frozenset(d['name'] for d in TOLD['devices'] if d['name'].startswith(hub) and d['lights'])
        for hub in ('34CD', 'AB12', '7550')}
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


class LookTests(unittest.TestCase):
    def setUp(self):
        self.look = rb.Look(LIGHTS)

    def test_it_finds_the_rig_from_where_the_lights_are(self):
        look = self.look
        self.assertEqual(look.cooler.names, {'34CD-13', '34CD-14'})
        self.assertEqual(look.eave.name, 'AB12-3')          # the radiator's inner fan over the cooler
        self.assertEqual([[b.name for b in c] for c in look.columns],
                         [['34CD-1', '34CD-2', '34CD-3', '34CD-4'], ['AB12-13', 'AB12-14', 'AB12-15', 'AB12-16']])
        self.assertEqual([b.name for b in look.whirls], ['AB12-1'])
        self.assertEqual(look.card, '7550-1')
        self.assertEqual([b.name for b in look.main.stops], ['AB12-3', '34CD-13'])
        self.assertTrue(look.main.pool)
        self.assertEqual({b.name for b in look.ceiling}, {'AB12-2', 'AB12-3', 'AB12-4', 'AB12-5', 'AB12-6', 'AB12-7'})

    def test_a_colour_for_each_light_in_range(self):
        for t in (0.0, 0.37, 61.3, HEAVY_AT - 3.0, HEAVY_AT + 0.2, 27_600_000.123):
            row = self.look.frame(t)
            self.assertEqual(len(row), len(LIGHTS))
            for colour in row:
                self.assertEqual(len(colour), 3)
                self.assertTrue(all(math.isfinite(v) and 0.0 <= v <= 255.0 for v in colour), (t, colour))
        machine = rig.Machine(LIGHTS, {'beads': rb.Look})
        self.assertIsNotNone(machine.look('beads'))
        self.assertEqual(machine.faults, {})
        self.assertEqual(len(machine.row('beads', 1000.5, HUBS['AB12'])), machine.count(HUBS['AB12']))

    def test_what_is_asked_is_that_part_of_the_whole_picture(self):
        for t in (12.5, HEAVY_AT - 1.0, HEAVY_AT + 0.4, 18010.85):
            full = self.look.frame(t)
            for names in list(HUBS.values()) + [{'34CD-14'}, {'AB12-3', '7550-1'}, set()]:
                want = [c for c, light in zip(full, LIGHTS) if light.device in names]
                self.assertEqual(self.look.frame(t, names), want, (t, names))

    def test_the_radiator_runs_to_the_eave_whatever_else_is_asked(self):
        """While a bead gathers under the eave, the rest of the radiator's light runs to it
        on each of its fans that is asked, with the eave and the cooler or without them. It
        ran only when one of those two was asked too, so on a map with them on another hub
        the radiator's other fans never showed it (the smallest map found: a QX at top-1, a
        cooler at cpu-cap, a QX at top-3; at show time 0.5 the top-1 fan was (2.9, 209.2,
        252.9) asked alone and (4.5, 191.1, 252.9) with the whole machine). On the second
        PC's map they share a hub; there too each device asked alone is its part of the
        whole picture."""
        smallest = rig.told_lights({'case': '7000d', 'devices': [dict(zip(_D, d)) for d in (
            ('AB12-1', 'qx', 34, 'top-1', 'out', 0, 'inner'), ('34CD-13', 'titan', 20, 'cpu-cap', 'out', 0, 'outer'),
            ('34CD-1', 'qx', 34, 'top-3', 'out', 0, 'inner'))]})
        look = rb.Look(smallest)
        self.assertEqual((look.eave.name, [b.name for b, _ in look.flat_away]), ('34CD-1', ['AB12-1']))     # top-3 the eave, top-1 the rest
        # the main path's drops really do light top-1 while they gather (without them, top-1
        # asked alone would equal its part of a whole picture that lacks them too, and pass)
        bare = rb.Look(smallest)
        bare.paths = [path for path in bare.paths if not path.main]
        self.assertTrue(any(look.frame(t, {'AB12-1'}) != bare.frame(t, {'AB12-1'}) for t in (0.5, 18010.85)),
                        'the radiator does not run to the eave on top-1')
        for look, lights in ((look, smallest), (self.look, LIGHTS)):
            for t in (0.5, 18010.85, HEAVY_AT - 7.6, HEAVY_AT + 0.4):      # a bead gathering under the eave (the third the heavy one)
                full = look.frame(t)
                for name in look.slots:
                    want = [c for c, light in zip(full, lights) if light.device == name]
                    self.assertEqual(look.frame(t, {name}), want, (t, name))

    def test_the_same_picture_for_the_same_show_time(self):
        times = [18000.0 + 0.173 * n for n in range(60)] + [HEAVY_AT - 0.5, HEAVY_AT + 0.1]
        fresh = {t: rb.Look(LIGHTS).frame(t) for t in times[::7]}
        used = rb.Look(LIGHTS)
        for t in reversed(times):
            used.frame(t)
        for t, row in fresh.items():
            self.assertEqual(used.frame(t), row, t)
        found = [(d['name'], d['kind'], d['lights']) for d in TOLD['devices']]
        held = {'case': '7000d', 'devices': {d['name']: {k: d[k] for k in ('place', 'facing', 'turn', 'layer')}
                                            for d in TOLD['devices'] if d['place']}}
        self.assertEqual(rb.Look(rig.lights_of(found, held)).frame(18012.3), self.look.frame(18012.3))

    def test_several_threads_at_once_see_the_same_pictures(self):
        times = [18000.0 + 0.0791 * n for n in range(120)]
        want = {t: {hub: self.look.frame(t, names) for hub, names in HUBS.items()} for t in times}
        got, failed = {}, []

        def work(hub, names):
            try:
                for t in times:
                    got[(t, hub)] = self.look.frame(t, names)
            except Exception as error:          # noqa: BLE001 - reported below
                failed.append(error)
        threads = [threading.Thread(target=work, args=item) for item in HUBS.items() for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(failed, [])
        for (t, hub), row in got.items():
            self.assertEqual(row, want[t][hub])

    def test_any_machine_is_lit(self):
        columns_only = {'case': '7000d', 'devices': [d for d in TOLD['devices'] if d['name'] in ('AB12-13', 'AB12-14', 'AB12-15', 'AB12-16', 'AB12-1')]}
        one_fan = {'case': '7000d', 'devices': [d for d in TOLD['devices'] if d['name'] == 'AB12-14']}
        unplaced = {'case': 'a-case-of-tomorrow', 'devices': TOLD['devices']}
        moved = {'case': '7000d', 'devices': [dict(d, place=None) if d['name'] == 'AB12-15' else d for d in TOLD['devices']]}
        for told in (columns_only, one_fan, unplaced, moved, {'case': '7000d', 'devices': []}):
            lights = rig.told_lights(told)
            look = rb.Look(lights)
            for t in (0.0, 61.3, HEAVY_AT - 2.0, HEAVY_AT + 0.3):
                row = look.frame(t)
                self.assertEqual(len(row), len(lights))
                self.assertTrue(all(0.0 <= v <= 255.0 for c in row for v in c))
        look = rb.Look(rig.told_lights(columns_only))
        self.assertEqual([b.name for b in look.main.stops], ['AB12-13', 'AB12-14', 'AB12-15', 'AB12-16'])    # no cooler: the tallest column
        look = rb.Look(rig.told_lights(moved))          # a fan taken out of the front stack: the drop falls past the gap
        self.assertIn(['AB12-13', 'AB12-14', 'AB12-16'], [[b.name for b in c] for c in look.columns])

    def test_nothing_pops(self):
        """At the keeper's rate, through a heavy drop and ordinary ones: no light steps more
        than POP in a frame on what is sent."""
        last, worst = None, (0, 0.0)
        for n in range(int(24 * 127)):
            t = HEAVY_AT - 12.0 + n / 127.0
            now = whole(self.look.frame(t))
            if last is not None:
                worst = max(worst, (step(now, last), round(t, 3)))
            last = now
        self.assertLessEqual(worst[0], POP, worst)

    def test_the_pool_answers_every_landing(self):
        """The card's middle fan takes the colour of the drop that lands in it."""
        card = [j for j, light in enumerate(LIGHTS) if light.device == '7550-1']
        landed = 0
        for k in range(5003, 5013):
            at = k * rb.SLOT + rb.LAND_MAIN
            if rb.rests(k, self.look.main.salt) or rb.makes_way(at, True):
                continue
            before = self.look.frame(at - 0.05)[card[1]]
            after = self.look.frame(at + 0.35)[card[1]]
            bead = rb.bead_colour(k)
            far = lambda c: sum(abs(a - b) for a, b in zip(c, bead))        # noqa: E731
            self.assertLess(far(after), far(before), k)
            landed += 1
        self.assertGreater(landed, 5)

    def test_a_falling_drop_hands_its_glow_to_its_splash_whole(self):
        """The frame a drop stops falling and splashes: the fan it left keeps the light the
        fall left on it (it lost the fall's trailing colour glow once, a step of 66), and the
        fan it lands on takes no more than its crown."""
        def phases(s):
            out = {}
            for n, path in enumerate(self.look.paths):
                for k, journey, age in path.drops(s):
                    now = journey.at(age)
                    if now:
                        out[(n, k)] = (now[0], now[1], path)
            return out
        slots = {name: [j for j, light in enumerate(LIGHTS) if light.device == name] for name in {l.device for l in LIGHTS}}
        last = seen = None
        worst, handed = {'left': 0, 'landed on': 0}, 0
        for n in range(int(60 * 127)):
            t = 17990.0 + n / 127.0
            now, ph = whole(self.look.frame(t)), phases(t)
            if last is not None:
                for key, (name, stop, path) in ph.items():
                    if seen.get(key, (None,))[0] == 'fall' and name == 'splash':
                        handed += 1
                        for which, body in (('left', path.stops[stop - 1]), ('landed on', path.stops[stop])):
                            js = [j for name in body.names for j in slots[name]]
                            worst[which] = max(worst[which], step([now[j] for j in js], [last[j] for j in js]))
            last, seen = now, ph
        self.assertGreater(handed, 20)
        self.assertLessEqual(worst['left'], 20, worst)
        self.assertLessEqual(worst['landed on'], 40, worst)

    def test_the_heavy_drop_hushes_the_machine_and_rings_the_pool(self):
        def light(t):
            return sum(max(c) for c in self.look.frame(t)) / len(LIGHTS)
        self.assertLess(light(HEAVY_AT - 0.7), 0.85 * light(HEAVY_AT - 20.0))
        card = [j for j, l in enumerate(LIGHTS) if l.device == '7550-1'][:3]
        row = self.look.frame(HEAVY_AT + 0.2)
        pink = rb.bead_colour(HEAVY_K)
        for j in card:                          # all three at once
            self.assertLess(sum(abs(a - b) for a, b in zip(row[j], rb.toward(pink, rb.WHITE, 0.3))), 160, row[j])


class SceneTests(unittest.TestCase):
    def test_it_answers_every_hook_and_leaves_the_rest_alone(self):
        scene = rb.Scene()
        hooks = engine.desk_hooks(scene)
        for name in ('kb', 'mouse', 'stand', 'pad', 'rings', 'deck'):
            self.assertEqual(getattr(hooks[name], '__func__', None), getattr(rb.Scene, 'render_' + name), name)
        # the case strip, the board and the memory read these off a scene: beads has none of its own
        self.assertFalse(hasattr(scene, 'palette'))
        self.assertFalse(hasattr(scene, 'RAM'))

    def test_its_lights_stand_where_the_page_draws_them(self):
        """This PC's lights in mm, as the 3D page stands its fans: on every fan whose first
        light the page has set (fan-layout.js LED_FACE_DATUM), each light where the page
        draws it (case-fans.js: clockwise from the top as the lit face is seen, the fan turned
        as its layout says), within the page's loop lying a little wider than RING_MM and on
        the fan's face. On a fan facing the glass they once stood the mirror way round, up to
        122 mm out."""
        page = Path(rb.__file__).with_name('fan-layout.js').read_text(encoding='utf-8')
        held = re.search(r"LED_FACE_DATUM\s*=\s*Object\.freeze\(\{([^}]*)\}\)", page).group(1)
        datum = {int(ch): float(d) for ch, d in re.findall(r"'fan-(\d+)'\s*:\s*(-?[\d.]+)", held)}
        self.assertTrue(datum)
        mm = rb.fan_places(rb.COPY)
        rings = {'qx': ((0, 12, 1, 0.47), (12, 12, -1, 0.47), (24, 6, 1, 0.165), (30, 4, -1, 0.165)),
                 'lx': ((0, 12, 1, 0.47), (12, 6, 1, 0.158))}
        for ch, first in datum.items():
            (cx, cy, cz), m = rb.COPY[ch]
            size = 120 if ch in rb.FLOOR else 140
            for start, count, face, share in rings[linkmap.FANS[ch][1]]:
                for k in range(count):
                    a = k * math.tau / count + math.radians(first) + math.pi / count     # fan-layout.js ledAngle
                    x, y, z = size * share * math.sin(a), size * share * math.cos(a), face * 12.5
                    drawn = (cx + m[0][0] * x + m[0][1] * y + m[0][2] * z, cy + m[1][0] * x + m[1][1] * y + m[1][2] * z,
                             cz + m[2][0] * x + m[2][1] * y + m[2][2] * z)
                    self.assertLess(math.dist(drawn, mm[linkmap.FAN_LEDS[ch][start + k].i]), 20.0, (ch, start + k))

    def test_it_follows_the_page_when_a_fan_is_moved_there(self):
        """A fan moved or turned in the page's own layout file stands there for the theme
        too; a file the page would not take, or none, leaves the copy (looks.FAN_MM)."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'fan-layout.json'
            fans = {f'fan-{ch}': {'position': [(v - o) / rb.LAYOUT_MM for v, o in zip(rb.FAN_MM[ch], rb.LAYOUT_AT)],
                                  'rotation': list(rb.TURN[rb.FACING[ch]]), 'airflow': 1} for ch in linkmap.FANS}
            path.write_text(json.dumps({'version': 2, 'fans': fans}))
            for p, q in zip(rb.fan_places(rb.stood_fans(path)), rb.MM):
                self.assertLess(math.dist(p, q), 1e-6)
            fans['fan-13']['position'][0] += 1.0            # 65 mm toward the front, and turned to face it
            fans['fan-13']['rotation'] = [0, 90, 0]
            path.write_text(json.dumps({'version': 2, 'fans': fans}))
            moved = rb.fan_places(rb.stood_fans(path))
            for led in linkmap.FAN_LEDS[13]:
                was, now = rb.MM[led.i], moved[led.i]
                self.assertAlmostEqual(now[0], rb.FAN_MM[13][0] + 65.0, places=6)      # flat on its new face
                self.assertAlmostEqual(now[1], was[1], places=6)
                self.assertAlmostEqual(now[2] - rb.FAN_MM[13][2], rb.FAN_MM[13][0] - was[0], places=6)
            for led in linkmap.FAN_LEDS[14]:
                self.assertEqual(moved[led.i], rb.MM[led.i])
            for bad in ('', '{}', '[]', '{"version": 2, "fans": {}}', json.dumps({'version': 1, 'fans': fans}),
                        json.dumps({'version': 2, 'fans': dict(fans, **{'fan-2': {'position': [0, 0], 'rotation': [0, 0, 0]}})})):
                path.write_text(bad)
                self.assertEqual(rb.stood_fans(path), rb.COPY, bad[:40])
            self.assertEqual(rb.stood_fans(Path(folder) / 'none.json'), rb.COPY)

    def test_the_same_show_time_is_the_same_picture(self):
        """The fans and the desk lights but the rings and the deck's keys (which answer the
        knobs, and are rate-limited) are worked out from the show time alone."""
        a, b = Desk(), Desk()
        for n in range(300):
            b.draw(17000.0 + n / 95.0)
        for s in (18010.85, HEAVY_AT - 1.0, HEAVY_AT + 0.25):
            fa, fb = a.draw(s), b.draw(s)
            for name in ('buf', 'kb', 'mouse', 'stand', 'pad'):
                self.assertEqual(getattr(fa, name), getattr(fb, name), (s, name))

    def test_nothing_pops(self):
        desk, last, shown, worst = Desk(), {}, {}, {}
        for n in range(int(22 * 95)):
            s = HEAVY_AT - 10.0 + n / 95.0
            f = desk.draw(s)
            for name, hz in (('buf', 95.0),) + tuple(DESK_HZ.items()):
                if s - shown.get(name, -1e9) < 1.0 / hz - 1e-9:
                    continue
                shown[name] = s
                now = sent(getattr(f, name))
                if name in last:
                    worst[name] = max(worst.get(name, (0, 0.0)), (step(now, last[name]), round(s, 3)))
                last[name] = now
        self.assertLessEqual(worst['buf'][0], POP, worst['buf'])
        for name, most in DESK_POP.items():
            self.assertLessEqual(worst[name][0], most, (name, worst[name]))

    def test_it_costs_no_more_a_frame_than_todays_beads(self):
        """Fans and every desk light, frame by frame as the engine draws one scene, the old
        and the new taking turns in stretches of 500 frames so the machine's load falls on
        both alike: the new one's median at or under the old one's (with 5 % for the
        clock's own noise)."""
        old, new = Desk(anims.SCENES['beads']()), Desk()
        times = {'old': [], 'new': []}
        for stretch in range(6):
            for name, desk in (('old', old), ('new', new)) if stretch % 2 else (('new', new), ('old', old)):
                for n in range(500):
                    s = 18000.0 + 400.0 * stretch + n / 95.0
                    a = time.perf_counter()
                    desk.draw(s)
                    if n >= 50:
                        times[name].append(time.perf_counter() - a)
        old_us, new_us = (1e6 * statistics.median(times[k]) for k in ('old', 'new'))
        self.assertLessEqual(new_us, 1.05 * old_us, f'new {new_us:.0f} us, old {old_us:.0f} us')

    def test_the_knobs_still_do_something(self):
        quiet, turned, pressed = Desk(), Desk(), Desk()
        for n in range(40):
            s = 18000.0 + n / 95.0
            q = quiet.draw(s)
            t = turned.draw(s, turns=2 if n < 10 else 0)
            p = pressed.draw(s, press=1 if n == 0 else None)
        self.assertNotEqual(sent(t.rings[:4]), sent(q.rings[:4]))         # a turn: a glossy bead under the finger
        self.assertNotEqual(sent(p.rings[4:]), sent(q.rings[4:]))         # a press: a splash round the ring
        self.assertNotEqual(sent(p.pad), sent(q.pad))                     # ... and a bead dropped into the pad


class LogoTests(unittest.TestCase):
    """The four Corsair logos on the desk: one bead of the side column's, on all four at once,
    as if on one string, baked into the theme's music."""

    @staticmethod
    def four(f):
        return {'kb': f.kb[kb_looks.LOGO], 'mouse': f.mouse[nightsword.LOGO], 'stand': f.stand[st100.LOGO], 'pad': f.pad[mm700.LOGO]}

    def test_the_four_show_one_colour_at_one_moment(self):
        """Whatever was drawn before, with a knob pressed, all together or each hook alone
        at its own rate: at one show time the four show logo_bead's one colour."""
        used, fresh = Desk(), engine.desk_hooks(rb.Scene())
        for n in range(200):
            used.draw(17000.0 + n / 95.0, press=1 if n == 150 else None)
        salt = used.scene.main.salt
        moments = [HEAVY_AT + d for d in (-20.0, -5.0, -2.0, -0.2, 0.0, 0.3, 2.0)] + [18000.0 + 0.37 * n for n in range(60)]
        for s in moments:
            want = rb.logo_bead(s, salt)
            together = self.four(used.draw(s))
            for name, colour in together.items():
                self.assertEqual(colour, tuple(v * rb.LOGO_TRIM[name] for v in want), (s, name))
                f = engine.Frame()
                f.show = s
                fresh[name](f, s, 1 / DESK_HZ[name])
                self.assertEqual(self.four(f)[name], colour, (s, name))
        if set(rb.LOGO_TRIM.values()) == {1.0}:     # nothing evened out: the very same bytes on all four
            self.assertEqual(len({tuple(sent([c])[0]) for c in together.values()}), 1)

    def test_every_moment_of_theirs_is_one_of_the_main_paths_drops(self):
        scene = rb.Scene()
        salt, landed, passed = scene.main.salt, 0, 0
        for k in range(HEAVY_K - 40, HEAVY_K + 12):
            at = k * rb.SLOT + rb.LAND_MAIN
            heavy = rb.is_heavy(k)              # a drop of theirs is a drop in this PC's pool, the heavy one too
            self.assertEqual(rb.logo_lands(k, salt), bool(scene.main.landings(at + 0.05, 0.2)), k)
            now = rb.logo_bead(at, salt)
            if not rb.logo_lands(k, salt):      # a slot the path lets go by: they go on as they were
                passed += 1
                self.assertLess(step([now], [rb.logo_bead(at - 0.05, salt)]), 3.0, k)
                continue
            landed += 1
            bead = rb.bead_colour(k)            # brightest as it lands, in its colour, glossed
            for a, b in zip(now, rb.toward(bead, rb.WHITE, rb.LOGO_GLINT[heavy])):
                self.assertAlmostEqual(a, b, places=6, msg=k)
            for d in (-1.0, -0.3, 0.3, 1.0):
                self.assertGreater(sum(now), sum(rb.logo_bead(at + d, salt)), (k, d))
            kept = rb.logo_bead(at + 2.0, salt)     # and they keep its colour, settling, until the next gathers
            self.assertAlmostEqual(rb._hsv(*kept)[0], rb._hsv(*bead)[0], places=6, msg=k)
            self.assertTrue(rb.LOGO_HELD <= max(kept) / max(bead) < 1.0, k)
        self.assertGreater(landed, 30)
        self.assertGreater(passed, 5)
        self.assertTrue(rb.logo_lands(HEAVY_K, salt))

    def test_they_fill_while_the_rest_holds_its_breath(self):
        salt = rb.Scene().main.salt
        self.assertLess(rb.hush(HEAVY_AT - 0.7), 0.8)
        early, late = rb.logo_bead(HEAVY_AT - 8.0, salt), rb.logo_bead(HEAVY_AT - 0.7, salt)
        self.assertGreater(max(late), 1.4 * max(early))
        for d in (4.0, 2.0, 0.7):               # in the heavy drop's colour all the while it hangs
            self.assertAlmostEqual(rb._hsv(*rb.logo_bead(HEAVY_AT - d, salt))[0], rb._hsv(*rb.bead_colour(HEAVY_K))[0], places=6, msg=d)

    def test_they_never_pop_and_never_go_dark(self):
        salt = rb.Scene().main.salt
        for name in ('kb', 'stand', 'mouse', 'pad'):
            hz, trim = DESK_HZ[name], rb.LOGO_TRIM[name]
            last, worst, dimmest = None, 0, 255
            for n in range(int(40 * hz)):       # ordinary drops, a heavy one, and after
                now = sent([tuple(v * trim for v in rb.logo_bead(HEAVY_AT - 25.0 + n / hz, salt))])
                if last is not None:
                    worst = max(worst, step(now, last))
                dimmest = min(dimmest, max(now[0]))
                last = now
            self.assertLessEqual(worst, 30, name)
            self.assertGreaterEqual(dimmest, 120 * trim, name)


class EveryHeavyDropTests(unittest.TestCase):
    """The heavy drop falls in every window, on both PCs: a main path rests on no heavy slot.
    (A main path that rested on one would take about one in six of them, 320 of the first 2,000,
    the first in windows 1, 9, 15 and 37: the machine would hush, the shock run and the desk's
    drop fall, with no bead on this PC's side column or on the slave's cooler, and no pool answering.)"""

    def test_no_window_goes_without_it_on_either_pc(self):
        look, scene = rb.Look(LIGHTS), rb.Scene()
        would_rest = 0
        for window in range(2000):
            k = rb.heavy_slot(window)
            at = k * rb.SLOT + rb.LAND_MAIN
            would_rest += rb.rests(k, scene.main.salt)
            for main in (look.main, scene.main):        # it hangs two seconds before, and it lands
                self.assertIn((k, main.heavy), [(n, journey) for n, journey, _ in main.drops(at - 2.0)], window)
                lands = [(n, round(a, 6), heavy) for n, a, heavy in main.landings(at + 0.05, 0.2)]
                self.assertEqual(lands, [(k, 0.05, True)], window)
        self.assertGreater(would_rest, 200)             # the slots the rests would have taken are among them

    def test_its_bead_hangs_and_its_pool_answers_in_every_window(self):
        """On the lights themselves, each picture against the same moment drawn with the heavy
        drop alone taken away: a second before it lands the bead is on the fan it hangs from
        (this PC's side column, its middle fan) and on the slave's cooler; as it lands the
        wave runs along this PC's cold row, its floor rings, and the slave's card rings."""
        look, scene = rb.Look(LIGHTS), rb.Scene()
        frame = engine.Frame()

        def fans(s):
            frame.clear()
            frame.show = s
            scene.render(frame, s, 1 / 95.0)
            return list(frame.buf)

        def without(main, draw, s):
            drops, landings = main.drops, main.landings
            with mock.patch.object(main, 'drops', lambda s: [d for d in drops(s) if d[1] is not main.heavy]), \
                    mock.patch.object(main, 'landings', lambda s, within: [d for d in landings(s, within) if not d[2]]):
                return draw(s)

        def apart(now, bare, lights):
            return step([now[j] for j in lights], [bare[j] for j in lights])
        hangs = [led.i for led in linkmap.FAN_LEDS[rb.SIDE[1]]]
        cold = [led.i for ch in rb.COLD for led in linkmap.FAN_LEDS[ch]]
        floor = [led.i for ch in rb.FLOOR for led in linkmap.FAN_LEDS[ch]]
        cooler = [j for j, light in enumerate(LIGHTS) if light.device in ('34CD-13', '34CD-14')]
        card = [j for j, light in enumerate(LIGHTS) if light.device == '7550-1'][:3]
        would_rest = 0
        for window in range(40):
            k = rb.heavy_slot(window)
            at = k * rb.SLOT + rb.LAND_MAIN
            would_rest += rb.rests(k, scene.main.salt)
            self.assertGreater(apart(fans(at - 1.0), without(scene.main, fans, at - 1.0), hangs), 100, window)
            landed, bare = fans(at + 0.4), without(scene.main, fans, at + 0.4)
            self.assertGreater(apart(landed, bare, cold), 100, window)
            self.assertGreater(apart(landed, bare, floor), 40, window)
            self.assertGreater(apart(look.frame(at - 1.0), without(look.main, look.frame, at - 1.0), cooler), 100, window)
            self.assertGreater(apart(look.frame(at + 0.2), without(look.main, look.frame, at + 0.2), card), 60, window)
        self.assertGreaterEqual(would_rest, 4)          # windows 1, 9, 15 and 37


class TogetherTests(unittest.TestCase):
    """What falls at the same moment on both PCs."""

    def test_the_main_drops_land_on_both_on_the_same_slots_in_the_same_colour(self):
        look, scene = rb.Look(LIGHTS), rb.Scene()
        for n in range(400):
            s = HEAVY_AT - 60.0 + 0.3 * n
            self.assertEqual(look.main.landings(s, 1.0), scene.main.landings(s, 1.0), s)
        landed = set()
        for n in range(200):
            s = 18000.0 + 0.5 * n
            landed |= {s - age for _, age, _ in scene.main.landings(s, 0.6)}
        self.assertGreater(len({round(t, 3) for t in landed}), 20)
        for t in landed:                        # on the beat
            self.assertAlmostEqual((t - rb.LAND_MAIN) / rb.SLOT, round((t - rb.LAND_MAIN) / rb.SLOT), places=6)

    def test_the_heavy_drop_lands_on_both_at_once(self):
        look, scene = rb.Look(LIGHTS), rb.Scene()
        for main in (look.main, scene.main):
            lands = [(k, round(a, 6), heavy) for k, a, heavy in main.landings(HEAVY_AT + 0.05, 0.2)]
            self.assertEqual(lands, [(HEAVY_K, 0.05, True)])
            self.assertTrue(main.heavy.heavy)
        # this PC's floor and the slave's card both answer at that moment
        desk = Desk(scene)
        floor = [led.i for led in linkmap.FAN_INNER[5]]
        card = [j for j, l in enumerate(LIGHTS) if l.device == '7550-1'][:3]
        before, after = desk.draw(HEAVY_AT - 0.02).buf[floor[0]], desk.draw(HEAVY_AT + 0.25).buf[floor[0]]
        self.assertGreater(step([after], [before]), 30)
        c0, c1 = look.frame(HEAVY_AT - 0.02), look.frame(HEAVY_AT + 0.25)
        self.assertGreater(step([c1[card[1]]], [c0[card[1]]]), 30)

    def test_the_whirls_gusts_come_together(self):
        look, desk = rb.Look(LIGHTS), Desk()
        rear = [j for j, l in enumerate(LIGHTS) if l.device == 'AB12-1']
        fan1 = [led.i for led in linkmap.FAN_OUTER[1]]
        gusts = 0
        for n in range(240):
            s = 18000.0 + 0.25 * n
            q = rb.gust_at(s)
            pinkest_second = min(sum(abs(a - b) for a, b in zip(look.frame(s, {'AB12-1'})[rear.index(j)], rb.GUST_BEAD)) for j in rear)
            buf = desk.draw(s).buf
            pinkest_first = min(sum(abs(a - b) for a, b in zip(buf[i], rb.GUST_BEAD)) for i in fan1)
            if q is not None and 0.35 < q < 0.65:
                gusts += 1
                self.assertLess(pinkest_second, 150, s)
                self.assertLess(pinkest_first, 150, s)
        self.assertGreater(gusts, 5)

    def test_the_desk_drips_on_the_off_beat(self):
        for n in range(300):
            s = 18000.0 + 0.4 * n
            for k, age, heavy in rb.desk_landings(s, 0.4):
                beat = ((s - age) - (rb.LAND_MAIN if heavy else rb.LAND_DESK)) / rb.SLOT
                self.assertAlmostEqual(beat, round(beat), places=6)


if __name__ == '__main__':
    unittest.main()
