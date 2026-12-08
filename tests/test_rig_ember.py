"""Ember on every machine (ledlab/rig_ember.py): the contract of a look for a mapped machine
(rig.py), each light's part of the fire from where it is, the same picture for the same
show time on any thread, no step between two frames larger than meant, this PC's scene and
a slave's look on one clock (the breath, the roar), the knobs, the desk, and the cooler
screen's loop."""
import inspect
import io
import json
import math
from pathlib import Path
import tempfile
import threading
import unittest
import unittest.mock

from PIL import Image

from ledlab import anims, coolerscreen, controls, engine, kb_looks, mm700, nightsword, rig, st100
from ledlab import rig_ember as ember
from ledlab.linkmap import FAN_LEDS, LEDS
from ledlab.looks import FAN_MM

# A slave's map as made on the mapper, as the line tells it:
# (name, kind, lights, place, facing, turn, layer). Written here so that no state folder is read.
ROWS = (
    ('34CD-1', 'qx', 34, 'tray-1', 'out', 135, 'outer'),
    ('34CD-2', 'qx', 34, 'tray-2', 'out', 135, 'outer'),
    ('34CD-3', 'qx', 34, 'tray-3', 'out', 135, 'outer'),
    ('34CD-4', 'qx', 34, 'tray-4', 'out', 135, 'outer'),
    ('34CD-13', 'titan', 20, 'cpu', 'out', 342, 'outer'),
    ('34CD-14', 'cap', 24, 'cpu-cap', 'out', 15, 'outer'),
    ('34CD-25', 'other', 0, None, None, None, None),
    ('AB12-1', 'qx', 34, 'rear-1', 'in', 165, 'outer'),
    ('AB12-2', 'rx', 8, 'top-3', 'in', 45, 'outer'),
    ('AB12-3', 'lx', 18, 'top-3', 'out', 240, 'inner'),
    ('AB12-4', 'rx', 8, 'top-1', 'in', 45, 'outer'),
    ('AB12-5', 'lx', 18, 'top-2', 'in', 240, 'inner'),
    ('AB12-6', 'lx', 18, 'top-1', 'out', 240, 'inner'),
    ('AB12-7', 'rx', 8, 'top-2', 'in', 45, 'outer'),
    ('AB12-13', 'lx', 18, 'front-1', 'out', 60, 'outer'),
    ('AB12-14', 'lx', 18, 'front-2', 'out', 60, 'outer'),
    ('AB12-15', 'lx', 18, 'front-3', 'out', 60, 'outer'),
    ('AB12-16', 'lx', 18, 'front-4', 'out', 60, 'outer'),
    ('7550-1', 'aorus', 5, None, None, None, None),
)
FIELDS = ('name', 'kind', 'lights', 'place', 'facing', 'turn', 'layer')
TOLD = {'case': '7000d', 'devices': [dict(zip(FIELDS, row)) for row in ROWS]}
HUB_A = {row[0] for row in ROWS if row[0].startswith('34CD')}
HUB_B = {row[0] for row in ROWS if row[0].startswith('AB12')}
SHOW = 27_600_090.0             # a show time on 2026-11-15 (seconds since 2026-01-01)
LOOP = Path(ember.__file__).with_name('cooler_screens') / 'ember'
NO_LAYOUT = Path(__file__).with_name('no-such-fan-layout.json')     # no saved layout: the scene stands POSES


def ember_scene():
    """This PC's scene with its fans where POSES stands them, whatever the state folder holds."""
    return ember.Scene(layout=NO_LAYOUT)


def told(**moved):
    """The map with some devices put elsewhere: {name: place} (None: no place)."""
    devices = []
    for device in TOLD['devices']:
        device = dict(device)
        if device['name'] in moved:
            device['place'] = moved[device['name']]
            if device['place'] is None:
                device.update(facing=None, turn=None, layer=None)
        devices.append(device)
    return {'case': TOLD['case'], 'devices': devices}


def sent(row):
    """A row as its lights are sent: whole numbers 0 to 255."""
    return [tuple(0 if v <= 0.0 else 255 if v >= 255.0 else int(v) for v in colour) for colour in row]


def worst_step(rows):
    """The largest change of one part of one light between two rows next to each other."""
    worst = 0
    for before, now in zip(rows, rows[1:]):
        for a, b in zip(before, now):
            worst = max(worst, abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2]))
    return worst


def warm(colour):
    r, g, b = colour
    return r + 1e-6 >= g and g + 1e-6 >= b


def run_scene(scene, start, seconds, fps=95.0, dials=None, levels=(1.0, 0.5), each=None):
    """Draw a scene as engine.run asks it: render(), then every desk light. Returns the frame."""
    frame = engine.Frame()
    hooks = engine.desk_hooks(scene)
    dials = dials or controls.Dials()
    dt = 1.0 / fps
    for n in range(int(seconds * fps)):
        t = n * dt
        frame.dials = dials.step(dt, levels)
        frame.clear()
        frame.show = start + t
        scene.render(frame, t, dt)
        for name in ('kb', 'mouse', 'stand', 'pad'):
            hooks[name](frame, t, dt)
        hooks['rings'](frame, t, dt, frame.dials)
        hooks['deck'](frame, t, dt)
        if each is not None:
            each(n, frame)
    return frame


class SlaveTests(unittest.TestCase):
    """The look on a mapped machine: the slave whose map is above."""

    @classmethod
    def setUpClass(cls):
        cls.lights = rig.told_lights(TOLD)
        cls.look = ember.Look(cls.lights)

    def test_rig_takes_it_and_every_light_gets_one_warm_colour(self):
        machine = rig.Machine(self.lights, {'ember': ember.Look})
        for t in (SHOW, SHOW + 31.6, SHOW + 70.25):
            row = machine.row('ember', t)
            self.assertEqual(len(row), 369)
            for colour in row:
                self.assertEqual(len(colour), 3)
                self.assertTrue(all(math.isfinite(v) and 0.0 <= v <= 255.0 for v in colour), colour)
                self.assertTrue(warm(colour), colour)         # ember is warm only: never a blue or a green over the red
        self.assertEqual(machine.faults, {})
        self.assertIs(rig._class('ember'), ember.Look)

    def test_each_light_has_its_part_of_the_fire_from_where_it_is(self):
        role = {d.name: d.role for d in self.look.devices}
        self.assertEqual({role[n] for n in ('34CD-1', '34CD-2', '34CD-3', '34CD-4')}, {'column'})     # stacked: flames
        self.assertEqual({role[n] for n in ('AB12-13', 'AB12-14', 'AB12-15', 'AB12-16')}, {'column'})
        self.assertEqual({role[n] for n in ('AB12-2', 'AB12-3', 'AB12-4', 'AB12-5', 'AB12-6', 'AB12-7')}, {'chimney'})
        self.assertEqual((role['AB12-1'], role['34CD-13'], role['34CD-14'], role['7550-1']), ('flue', 'heart', 'rim', 'card'))
        self.assertEqual(len(self.look.columns), 2)
        # re-mapped, a fan takes the part of where it now is: a front fan put on the floor is a coal
        # of the bed, one put flat at the top is chimney, one not placed is still lit
        moved = ember.Look(rig.told_lights(told(**{'AB12-16': 'tray-4', 'AB12-13': None})))
        roles = {d.name: d.role for d in moved.devices}
        self.assertEqual(roles['AB12-13'], 'loose')
        self.assertIn('AB12-16', {d.name for stack in moved.columns for d in stack})
        row = moved.frame(SHOW)
        self.assertTrue(all(any(v > 10 for v in c) for c in row))
        # a case or places this project does not know: every light still lit, warm
        lost = ember.Look(rig.told_lights({**TOLD, 'case': 'a-case-of-tomorrow'}))
        self.assertTrue(all(warm(c) and max(c) > 10 for c in lost.frame(SHOW)))

    def test_the_same_picture_for_the_same_show_time(self):
        again = ember.Look(rig.told_lights(TOLD))
        for t in (SHOW + 1.0, SHOW + 33.0, SHOW + 12.345):
            self.assertEqual(self.look.frame(t), again.frame(t))
        # nothing is kept between frames: asked out of order, a time gives what it gives fresh
        later = self.look.frame(SHOW + 50.0)
        self.look.frame(SHOW + 2.0)
        self.assertEqual(self.look.frame(SHOW + 50.0), later)
        # a hub's devices alone are the same as their part of the whole
        whole = self.look.frame(SHOW + 7.5)
        a = self.look.frame(SHOW + 7.5, HUB_A)
        b = self.look.frame(SHOW + 7.5, HUB_B)
        names = [light.device for light in self.lights]
        self.assertEqual(a, [c for c, n in zip(whole, names) if n in HUB_A])
        self.assertEqual(b, [c for c, n in zip(whole, names) if n in HUB_B])
        self.assertEqual(len(self.look.frame(SHOW, {'7550-1'})), 5)

    def test_asked_from_several_threads_at_once(self):
        times = [SHOW + 0.37 * k for k in range(60)]
        want = {devices: [self.look.frame(t, devices) for t in times] for devices in (frozenset(HUB_A), frozenset(HUB_B))}
        got, errors = {}, []

        def ask(devices):
            try:
                got[devices] = [self.look.frame(t, devices) for t in times]
            except Exception as error:      # pragma: no cover - would fail the test below
                errors.append(error)
        threads = [threading.Thread(target=ask, args=(devices,)) for devices in want]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(got, want)

    def test_no_step_between_two_frames_larger_than_meant(self):
        # 20 s at the hubs' 120 frames a second, a roar among them (SHOW + 30.85)
        rows = [sent(self.look.frame(SHOW + 18.0 + n / 120.0)) for n in range(20 * 120)]
        self.assertLessEqual(worst_step(rows), 70)

    def test_the_cooler_and_the_card_have_parts_of_their_own(self):
        names = [light.device for light in self.lights]
        calm, roaring = self.look.frame(SHOW + 14.0), self.look.frame(SHOW + 31.6)
        heart = [c for c, n in zip(calm, names) if n == '34CD-13']
        self.assertGreater(sum(c[1] for c in heart) / len(heart), 90)       # the heart: orange to gold at rest
        rim = [(light.at[1], c) for light, c in zip(self.lights, calm) if light.device == '34CD-14']
        foot = [c for y, c in rim if y < 385.0]
        top = [c for y, c in rim if y > 396.0]
        self.assertGreater(sum(c[1] for c in foot) / len(foot), sum(c[1] for c in top) / len(top))     # lit from the coals below
        card = [c for c, n in zip(roaring, names) if n == '7550-1']
        self.assertEqual(len(card), 5)
        chimney = lambda row: sum(c[0] + c[1] for c, n in zip(row, names) if n in ('AB12-2', 'AB12-4', 'AB12-7'))   # noqa: E731
        self.assertGreater(chimney(roaring), chimney(calm))                   # a roar fills the chimney

    def test_the_heart_is_gold_at_its_hottest_and_past_it_only_where_a_spark_goes_by(self):
        """The cooler's ring is the fire's heart: hotter with each breath and in a roar, gold
        at its hottest. Past gold is a spark's white-hot, and only a spark the card throws up
        takes it there (the glint)."""
        gold = ember.colour(1.0)
        calm, roaring = self.look.frame(SHOW + 14.0, {'34CD-13'}), self.look.frame(SHOW + 31.6, {'34CD-13'})
        self.assertGreater(sum(c[1] for c in roaring), 1.2 * sum(c[1] for c in calm))     # a roar lifts it toward gold
        with unittest.mock.patch.object(ember, '_card_pops', lambda salt, t, back: []):    # no spark goes by
            for n in range(200 * 8):            # 200 s, eight times a second: every breath, a roar (SHOW + 30.85), a catch
                for colour in self.look.frame(SHOW + n / 8.0, {'34CD-13'}, SHOW + 100.0):
                    self.assertLessEqual(colour[1], gold[1] + 1e-9)
                    self.assertLessEqual(colour[2], gold[2] + 1e-9)
        glints = [max(c[1] for c in self.look.frame(SHOW + n / 20.0, {'34CD-13'})) for n in range(200 * 20)]
        self.assertGreater(max(glints), gold[1] + 5.0)                      # a spark from the card still glints past it

    def test_the_time_the_theme_was_chosen_makes_it_catch_and_not_knowing_it_changes_nothing(self):
        """rig.py hands a frame() that names `chosen` the show time the theme was chosen at
        (the beat's theme_at), None when it is not known: the fire catches CATCH_S after it,
        as the master's does at the same moment; before and after that, and with None,
        it burns as it would."""
        self.assertIn('chosen', inspect.signature(self.look.frame).parameters)
        front = {'AB12-13', 'AB12-14', 'AB12-15', 'AB12-16'}
        chosen = SHOW + 3.0                                                 # no roar falls in the next 12 s
        heat = lambda row: sum(c[0] + c[1] for c in row)                    # noqa: E731
        for after in (0.5, 9.0):
            self.assertEqual(self.look.frame(chosen + after, front, chosen), self.look.frame(chosen + after, front))
            self.assertEqual(self.look.frame(chosen + after, None, chosen), self.look.frame(chosen + after))
        self.assertGreater(heat(self.look.frame(chosen + 2.3, front, chosen)), 1.15 * heat(self.look.frame(chosen + 2.3, front)))
        self.assertEqual(self.look.frame(chosen + 2.3, front, chosen - 3600.0), self.look.frame(chosen + 2.3, front))
        # this PC's scene, chosen at that moment, catches at the same instant: its fans are the look's
        scene = ember_scene()
        scene.chosen = chosen
        frame = engine.Frame()
        frame.show = chosen + 2.3
        scene.render(frame, 0.0, 0.0105)
        self.assertEqual(frame.buf, scene.look.paint(ember.Moment(chosen + 2.3, chosen)))
        if 'chosen' in inspect.signature(rig.Machine.row).parameters:      # and through the rig, as the keeper asks it
            machine = rig.Machine(self.lights, {'ember': ember.Look})
            self.assertEqual(machine.row('ember', chosen + 2.3, front, chosen), self.look.frame(chosen + 2.3, front, chosen))
            self.assertEqual(machine.row('ember', chosen + 2.3, front), self.look.frame(chosen + 2.3, front))
            self.assertEqual(machine.faults, {})


class ClockTests(unittest.TestCase):
    """The moments every machine shares come from the show time alone."""

    def test_roars_come_as_often_as_before_and_grow_out_of_a_breath(self):
        starts = [ember.roar_start(n) for n in range(262_000, 263_000)]
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        self.assertTrue(all(g > 40.0 for g in gaps))
        self.assertTrue(all(g < 172.0 for g in gaps))
        self.assertAlmostEqual(sum(gaps) / len(gaps), 105.0, delta=4.0)    # as the dice had it: 70 to 140 s, then a breath
        for start in starts[:50]:
            self.assertAlmostEqual(ember.bellows(start), ember.ROAR_ON, delta=0.02)
            self.assertGreater(ember.bellows(start + 0.05), ember.bellows(start - 0.05))
        # the same answer however it is asked, and a roar is whole in its own slot
        start = ember.roar_start(262_857)
        ember.roar_start.cache_clear()
        self.assertEqual(ember.roar_start(262_857), start)
        self.assertEqual(ember.roar_at(start + 1.0), 1.0)
        self.assertEqual(ember.roar_at(start - 0.01), 0.0)
        self.assertEqual(ember.roar_at(start + ember.ROAR_LONG + 0.01), 0.0)

    def test_the_licks_race_in_a_roar_without_a_jump(self):
        start = ember.roar_start(262_858)
        before = None
        for k in range(-200, 800):
            t = start + k * 0.01
            area = ember.roar_area(t)
            if before is not None:
                self.assertGreaterEqual(area, before)
                self.assertLess(area - before, 0.0101)                  # never more than the time itself
            before = area
        slot = ember.ROAR_SLOT * 262_859                               # whole across a slot's edge
        self.assertAlmostEqual(ember.roar_area(slot - 1e-6), ember.roar_area(slot), places=4)

    def test_drive_follows_the_bellows(self):
        whole, t, dt = 0.0, 1000.0, 0.01
        start = ember.drive(t)
        for _ in range(60000):
            whole += ember.bellows(t) * dt
            t += dt
        self.assertAlmostEqual(ember.drive(t) - start, whole, delta=1.5)


class ThisPcTests(unittest.TestCase):
    """The scene on this PC: the same fire over its own fans, its knobs and its desk."""

    def test_its_lights_are_the_strand_in_order_and_each_fan_has_its_part(self):
        self.assertEqual(len(ember.THIS_PC), len(LEDS))
        for led, light in zip(LEDS, ember.THIS_PC):
            self.assertEqual(light.device, f'fan-{led.ch}')
        look = ember.Look(ember.THIS_PC)
        role = {d.name: d.role for d in look.devices}
        self.assertEqual({role[f'fan-{ch}'] for ch in (2, 3, 4, 5, 6)}, {'bed'})
        self.assertEqual({role[f'fan-{ch}'] for ch in (13, 14, 15, 16, 17, 18)}, {'column'})
        self.assertEqual(role['fan-1'], 'flue')
        self.assertEqual({len(stack) for stack in look.columns}, {3})

    def test_its_fans_stand_as_the_3d_page_stands_them(self):
        """Each light where the page draws it (case-fans.js, fan-layout.js): in a fan's own
        frame the first light of a ring at the engine's datum (4 o'clock and half a step), the
        next ones clockwise seen from its lit face, the fan turned as the page's layout turns
        it. Fans 2, 15 and 18 face the glass and are the ones lined up on the page
        against real fans (fan-layout.js, LED_FACE_DATUM): there the first light is low and
        toward the case's front, as the page has it, not toward the back."""
        lights = {}
        for light in ember.THIS_PC:
            lights.setdefault(light.device, []).append(light)
        r = 54.0 * 7.0 / 6.0
        for ch in (2, 15, 18):
            x0, y0, z0 = FAN_MM[ch]
            for k in range(12):
                a = math.radians(135.0 + 30.0 * k)
                self.assertLess(math.dist(lights[f'fan-{ch}'][k].at, (x0 + r * math.sin(a), y0 + r * math.cos(a), z0)), 0.01, (ch, k))
        # the front column faces the front: seen from there (its right is away from the glass) clockwise from 4:30
        x0, y0, z0 = FAN_MM[14]
        for k, (dz, dy) in ((0, (-1, -1)), (3, (1, -1)), (6, (1, 1)), (9, (-1, 1))):
            at = lights['fan-14'][k].at
            self.assertEqual((math.copysign(1, at[2] - z0), math.copysign(1, at[1] - y0)), (dz, dy), k)
        # the floor fans face up: their first light toward the front and the glass, as the page lays them
        for ch in (3, 5):
            at, (x0, y0, z0) = lights[f'fan-{ch}'][0].at, FAN_MM[ch]
            self.assertTrue(at[0] > x0 + 20.0 and at[2] > z0 + 20.0 and abs(at[1] - y0) < 0.01, (ch, at))

    def test_its_fans_stand_where_the_pages_saved_layout_stands_them(self):
        """The scene reads the page's saved layout (fan-layout.json in the state folder), so the
        fire and the page cannot disagree on where a fan is or how it is turned; with none, one
        that is not whole, or one the knobs' columns cannot stand on, POSES (the scene's own copy
        of that layout)."""
        def layout(**changes):
            fans = {f'fan-{ch}': {'position': [(v - o) / ember.LAYOUT_MM for v, o in zip(mm, ember.LAYOUT_ORIGIN)],
                                  'rotation': list(turn), 'airflow': 0} for ch, (mm, turn) in ember.POSES.items()}
            for fan, change in changes.items():
                fans[fan].update(change)
            return {'version': 2, 'fans': fans}

        def by_fan(lights):
            out = {}
            for light in lights:
                out.setdefault(light.device, []).append(light)
            return out
        built = by_fan(ember.THIS_PC)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / ember.LAYOUT_FILE
            self.assertEqual(ember.Scene(layout=path).look.lights, ember.THIS_PC)          # none saved
            path.write_text(json.dumps(layout()))
            same = ember.Scene(layout=path).look.lights
            self.assertTrue(all(a.device == b.device and math.dist(a.at, b.at) < 0.01 for a, b in zip(same, ember.THIS_PC)))
            lower = layout()['fans']['fan-17']['position']
            lower[1] -= 0.5
            path.write_text(json.dumps(layout(**{'fan-17': {'position': lower}, 'fan-2': {'rotation': [0, 0, 90]}})))
            moved = by_fan(ember.Scene(layout=path).look.lights)
            self.assertTrue(all(abs(a.at[1] - (b.at[1] - 0.5 * ember.LAYOUT_MM)) < 0.01 for a, b in zip(moved['fan-17'], built['fan-17'])))
            self.assertGreater(math.dist(moved['fan-2'][0].at, built['fan-2'][0].at), 30.0)     # turned a quarter on the page
            for broken in ({'version': 2, 'fans': {}}, layout(**{'fan-15': {'position': [239.5 / 65.0, 322.0 / 65.0, 0.0],
                                                                            'rotation': [0, 90, 0]}})):
                path.write_text(json.dumps(broken))                 # not whole; the side column stacked onto the front one
                self.assertEqual(ember.Scene(layout=path).look.lights, ember.THIS_PC)

    def test_a_spark_leaves_the_stands_hottest_coal(self):
        """As on a real stand: a spark flashes out of the hottest coal of the band,
        not out of a dark one (Scene._hottest_coal and render_stand agree on the heats)."""
        scene = ember_scene()
        frame = engine.Frame()
        band = list(st100.BAND)
        with unittest.mock.patch.object(ember, '_recent', lambda *args: []):              # no pops or sparks drawn
            for k in range(60):
                frame.show = SHOW + 0.53 * k
                scene.render_stand(frame, 0.0, 0.0105)
                greens = [frame.stand[led][1] for led in band]
                self.assertEqual(greens[scene._hottest_coal(frame.show)], max(greens), k)

    @staticmethod
    def logos(frame):
        """The four Corsair logos of a frame: the keyboard's, the mouse's, the pad's, the stand's."""
        return (frame.kb[kb_looks.LOGO], frame.mouse[nightsword.LOGO], frame.pad[mm700.LOGO], frame.stand[st100.LOGO])

    def test_the_four_logos_are_one_voice(self):
        """The same colour on all four at every moment, over breaths and a roar, as if on one
        string; a logo evened by brightness
        (LOGO_LEVEL) is that colour dimmed, never another one or another moment."""
        scene, seen = ember_scene(), []

        def same(n, frame):
            kb, mouse, pad, stand = self.logos(frame)
            shared = ember.colour(ember.logo_heat(frame.show, scene.chosen))
            for name, logo in (('kb', kb), ('mouse', mouse), ('pad', pad), ('stand', stand)):
                level = ember.LOGO_LEVEL[name]
                self.assertEqual(logo, tuple(v * level for v in shared), (n, name))
            seen.append(shared)
        run_scene(scene, SHOW + 10.0, 30.0, fps=30.0, each=same)          # a roar falls in it (SHOW + 30.85)
        self.assertGreater(len(set(seen)), 100)                                  # and it is a voice, not one still colour
        for level in ember.LOGO_LEVEL.values():
            self.assertTrue(0.5 <= level <= 1.0, level)

    def test_each_logo_is_the_same_whenever_its_light_is_asked(self):
        """The engine asks each desk light at a rate of its own (the mouse every other frame,
        the pad on its own clock, the keyboard when something reads it), so the four agree
        only because each is the show time's and nothing else's: one hook asked alone on a
        fresh frame gives what all four give together, whatever was asked before."""
        scene = ember_scene()
        whole = run_scene(scene, SHOW, 0.5)
        together = self.logos(whole)
        for other in (SHOW + 77.0, SHOW + 31.0):                    # asked elsewhere first: nothing is carried over
            for hook, light, logo in (('render_kb', 'kb', kb_looks.LOGO), ('render_mouse', 'mouse', nightsword.LOGO),
                                      ('render_pad', 'pad', mm700.LOGO), ('render_stand', 'stand', st100.LOGO)):
                alone = ember_scene()
                alone.chosen = scene.chosen
                frame = engine.Frame()
                frame.show = other
                getattr(alone, hook)(frame, 9.0, 0.3)
                frame = engine.Frame()
                frame.show = whole.show
                getattr(alone, hook)(frame, 123.0, 0.025)
                self.assertEqual(getattr(frame, light)[logo], together[('kb', 'mouse', 'pad', 'stand').index(light)], hook)

    def test_the_logos_go_before_the_fire(self):
        """Their moments are the fire's own, read ahead on its clock: white-hot as a roar
        begins, before a fan has moved; held until the roar has left the desk's last light;
        ahead of each breath; and one orange coal between breaths."""
        n = math.floor(SHOW / ember.ROAR_SLOT)
        start = ember.roar_start(n)
        self.assertEqual(ember.roar_at(start - 0.01), 0.0)                       # the fire has not roared yet,
        self.assertGreater(ember.logo_heat(start - 0.01), 1.29)                  # and the logos are there
        self.assertLess(ember.logo_heat(start - ember.LOGO_CALL - 0.7), 0.62)    # from rest: the roar grows out of a quiet fire
        last = max(ember.DESK_ROAR.values())                                     # the pad's edge
        over = start + ember.ROAR_SHAPE[0] + ember.ROAR_SHAPE[1]
        self.assertGreater(ember.logo_heat(over + last - 0.05), 1.29)            # the roar is still on the desk
        self.assertLess(ember.logo_heat(start + ember.LOGO_HOLD + ember.ROAR_SHAPE[2] + 2.0), 1.1)
        for k in range(n, n + 4):                                                # every roar is called, none twice
            at = ember.roar_start(k)
            self.assertGreater(ember.logo_heat(at), 1.29, k)
            self.assertLess(ember.logo_heat(at - 12.0), 1.1, k)
        # a breath: the logos swell with the fire's own bellows, LOGO_LEAD s before it
        t = SHOW + 14.3                                                          # a breath rising, far from a roar
        self.assertGreater(ember.bellows(t + ember.LOGO_LEAD), ember.bellows(t) + 0.2)
        self.assertAlmostEqual(ember.logo_heat(t), ember.LOGO_REST + ember.LOGO_AIR * ember.bellows(t + ember.LOGO_LEAD))
        self.assertAlmostEqual(ember.logo_heat(SHOW + 12.5), ember.LOGO_REST)    # between breaths
        # and they catch with the fire when ember is chosen, as a roar
        self.assertGreater(ember.logo_heat(SHOW + 12.5 + ember.CATCH_S, SHOW + 12.5), 1.29)
        self.assertEqual(ember.logo_heat(SHOW + 12.5, None), ember.logo_heat(SHOW + 12.5, SHOW - 500.0))

    def test_no_logo_jumps_at_the_rate_its_device_takes_frames(self):
        """No pops: on what is sent, at the slowest any of the four is sent (the pad's 40 a
        second, and 30 for good measure), across breaths, a roar and its call."""
        for fps, most in ((95.0, 5), (40.0, 10), (30.0, 13)):     # as measured: 3, 7 and 9
            rows = []
            run_scene(ember_scene(), SHOW + 20.0, 20.0, fps=fps,
                      each=lambda n, frame: rows.append(sent(engine.clamp_colors(list(self.logos(frame)), 1.0))))
            self.assertLessEqual(worst_step(rows), most, fps)
            self.assertTrue(all(warm(c) and min(c[0], c[1]) > 0 for row in rows for c in row), fps)   # dimmed at most, never out

    def test_it_stands_beside_todays_lights_that_are_not_its_own(self):
        self.assertIs(ember.Scene.palette, anims.EMBER_PALETTE)           # the strip, the board and the deck's wash
        self.assertEqual(ember.Scene.RAM, anims.SCENES['ember'].RAM)       # the memory shows what it shows today
        self.assertIsNot(anims.SCENES['ember'], ember.Scene)              # registered by the lead, not here

    def test_its_fans_and_desk_go_by_the_show_time(self):
        one, two = ember_scene(), ember_scene()
        a = run_scene(one, SHOW, 2.0)
        b = run_scene(two, SHOW, 2.0)
        self.assertEqual(a.buf, b.buf)
        self.assertEqual(a.kb, b.kb)
        # the engine's own clock is not what it goes by: another t, the same show time, the same fans
        three = ember_scene()
        three.chosen = one.chosen
        frame = engine.Frame()
        frame.show = SHOW + 1.5
        three.render(frame, 5000.0, 0.0105)
        four = ember_scene()
        four.chosen = one.chosen
        other = engine.Frame()
        other.show = SHOW + 1.5
        four.render(other, 3.25, 0.0105)
        self.assertEqual(frame.buf, other.buf)
        # and its fans are a slave's look over this PC's lights at that show time (no knobs turned)
        look = ember.Look(ember.THIS_PC)
        self.assertEqual(frame.buf, look.paint(ember.Moment(SHOW + 1.5, one.chosen)))

    def test_every_desk_light_is_lit_warm_and_steps_gently(self):
        rows = {name: [] for name in ('fans', 'kb', 'mouse', 'stand', 'pad', 'rings', 'keys')}

        def keep(n, frame):
            for name, lights in (('fans', frame.buf), ('kb', frame.kb), ('mouse', frame.mouse), ('stand', frame.stand),
                                 ('pad', frame.pad), ('rings', frame.rings)):
                rows[name].append(sent(engine.clamp_colors(lights, 1.0)))
            rows['keys'].append(sent([frame.deck_keys[k] for k in anims.DECK_KEYS]))
        run_scene(ember_scene(), SHOW + 25.0, 12.0, each=keep)          # a roar falls in it (SHOW + 30.85)
        painted = {slot for slot, _, _ in kb_looks.KEYS} | {slot for slot, _ in kb_looks.BAR}     # the keyboard's lit slots
        for name, frames in rows.items():
            for colour in frames[-1]:
                self.assertTrue(warm(colour), (name, colour))
            lit = [c for k, c in enumerate(frames[-1]) if name != 'kb' or k in painted]
            self.assertTrue(all(max(c) > 0 for c in lit), name)
        self.assertLessEqual(worst_step(rows['fans']), 125)      # as measured: 118 (a coal's crackle glints by design)
        for name in ('kb', 'mouse', 'stand', 'pad', 'rings'):
            self.assertLessEqual(worst_step(rows[name]), 60, name)

    def test_the_knobs_work_the_fire(self):
        dials = controls.Dials()
        scene = ember_scene()
        front = scene.look.by_name['fan-14']                     # the front column's top fan: banked until it leaps
        heats = []

        def top(n, frame):
            if n == 95:
                dials.press(0)                                    # the left knob, pressed: its column leaps
            heats.append(sum(c[0] + c[1] for c in frame.buf[front.first:front.first + front.count]))
        run_scene(scene, SHOW + 8.0, 2.0, dials=dials, each=top)
        self.assertGreater(max(heats[100:190]), max(heats[:95]) * 1.05)
        # the right knob's draft turns the flue: the same moment at another fan speed is another flue
        flue = scene.look.by_name['fan-1']
        slow = run_scene(ember_scene(), SHOW, 1.0, levels=(1.0, 0.2))
        fast = run_scene(ember_scene(), SHOW, 1.0, levels=(1.0, 1.0))
        self.assertNotEqual(slow.buf[flue.first:flue.first + flue.count], fast.buf[flue.first:flue.first + flue.count])
        self.assertEqual(slow.buf[front.first:front.first + front.count], fast.buf[front.first:front.first + front.count])


class CoolerScreenTests(unittest.TestCase):
    """The cooler's screen: a seamless loop of the flock and the roar's clip after it, 480 by
    480, played by ledlab/rig_ember_screen.py (tests/test_cooler_screen_ember.py holds the
    rest: the budgets, which picture shows when, every join)."""

    @classmethod
    def setUpClass(cls):
        from ledlab import rig_ember_screen
        cls.table = rig_ember_screen
        cls.files = sorted(LOOP.glob('*.jpg'))

    def test_every_frame_is_a_picture_the_screen_takes(self):
        self.assertGreaterEqual(len(self.files), 60)
        self.assertEqual([f.name for f in self.files], [f'{n:03d}.jpg' for n in range(len(self.files))])
        self.assertEqual(len(self.files), self.table.COUNT)
        self.assertLessEqual(sum(f.stat().st_size for f in self.files), 8_000_000)
        for f in self.files[::7]:
            jpeg = f.read_bytes()
            coolerscreen.packets(jpeg)                            # refused if it is not whole or too large
            with Image.open(io.BytesIO(jpeg)) as picture:
                self.assertEqual((picture.format, picture.size), ('JPEG', (480, 480)))

    def test_the_loop_has_no_seam(self):
        """The flock's loop (the first LOOP frames): its last frame runs into its first as
        any frame into the next."""
        def small(f):
            with Image.open(f) as picture:
                return list(picture.convert('L').resize((96, 96)).tobytes())

        def step(a, b):
            return sum(abs(x - y) for x, y in zip(a, b)) / len(a)
        frames = [small(f) for f in self.files[:self.table.LOOP]]
        steps = [step(a, b) for a, b in zip(frames, frames[1:])]
        seam = step(frames[-1], frames[0])
        self.assertLessEqual(seam, 1.6 * sorted(steps)[len(steps) // 2] + 0.5)

    def test_it_says_its_pace_so_the_screen_plays_it(self):
        """loop.json: the table's rate (rig_ember_screen.RATE), so every screen and the 3D page
        play the folder through coolerscreen.theme_loop and rig.screen_frame alike; a folder
        without it is no moving picture to the player, and the screen would show the still."""
        self.assertEqual(json.loads((LOOP / 'loop.json').read_text()), {'frames_a_second': self.table.RATE})
        got = coolerscreen.theme_loop('ember')
        self.assertIsNotNone(got)
        self.assertEqual((got[0], len(got[1])), (self.table.RATE, self.table.COUNT))


if __name__ == '__main__':
    unittest.main()
