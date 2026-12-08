"""Where a theme's look for a mapped machine plugs in (ledlab/rig.py): the lights it is
handed, the same from the machine's own map and from the map as told over the line; a
look's colours in place of the plain row, with the fade and the brightness unchanged; and
a theme without a look, or a faulty one, shown plain. And the trial on this PC's own lights: a
theme's new look beside the kept one, and every way a new look can fail."""
import contextlib
from decimal import Decimal
import io
import math
import os
from pathlib import Path
import sys
import types
import unittest
import unittest.mock

from ledlab import follow, kinds, machine, rig

FOUND = [('AB12-3', 'lx', 18), ('AB12-2', 'rx', 8), ('AB12-7', 'qx', 34), ('34CD-13', 'titan', 20), ('34CD-25', 'other', 0),
         ('7550-1', 'aorus', 5)]
HELD = {'case': '7000d', 'devices': {
    'AB12-3': {'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer'},
    'AB12-7': {'place': 'top-1', 'facing': 'in', 'turn': 0, 'layer': 'inner'},
    '34CD-13': {'place': 'cpu', 'facing': 'out', 'turn': 342, 'layer': 'outer'}}}
TOLD = {'case': '7000d', 'devices': [
    {'name': name, 'kind': kind, 'lights': count, **(HELD['devices'].get(name) or dict.fromkeys(('place', 'facing', 'turn', 'layer')))}
    for name, kind, count in FOUND]}
SETTINGS = {'theme': 'ember', 'theme_at': 100.0, 'brightness': 0.5, 'warp': False, 'warp_colour': [0, 0, 0], 'warp_turn': 0, 'version': 1}


class ByHeight:
    """A look: red by how high a light is, blue where its place is not known."""

    def __init__(self, lights):
        self.lights = lights

    def frame(self, t, devices=None):
        return [(0.0, 0.0, 255.0) if light.at is None else (min(255.0, light.at[1] / 3), t % 7, 0.0)
                for light in self.lights if devices is None or light.device in devices]


class Short(ByHeight):
    def frame(self, t, devices=None):
        return super().frame(t, devices)[1:]


class Later(ByHeight):
    def frame(self, t, devices=None):
        if t > 500:
            raise ZeroDivisionError('later')
        return super().frame(t, devices)


class Gap(ByHeight):
    """A look with a gap in it: for one second of show time it cannot draw."""

    def frame(self, t, devices=None):
        if 600.0 <= t < 601.0:
            raise ZeroDivisionError('a gap')
        return super().frame(t, devices)


def spoiled(bad):
    """A look that gives `bad` for its last light from show time 500 on: well after it was
    first asked for in these tests."""
    class Spoiled(ByHeight):
        def frame(self, t, devices=None):
            row = super().frame(t, devices)
            if t >= 500.0:
                row[-1] = bad
            return row
    return Spoiled


class RigTests(unittest.TestCase):
    def test_the_lights_are_the_maps_and_the_same_from_what_is_told(self):
        lights = rig.lights_of(FOUND, HELD)
        self.assertEqual(len(lights), 18 + 8 + 34 + 20 + 5)
        self.assertEqual([light.device for light in lights[:18]], ['AB12-3'] * 18)
        self.assertEqual([(light.kind, light.ring, light.index) for light in lights[11:14]], [('lx', 0, 11), ('lx', 1, 0), ('lx', 1, 1)])
        self.assertEqual([(l.device, l.ring, l.index, l.at) for l in lights], machine.lights(FOUND, HELD))
        self.assertEqual({light.face for light in lights if light.device == 'AB12-7' and light.ring in (1, 3)}, {-1})
        self.assertTrue(all(light.at is None for light in lights if light.device in ('AB12-2', '7550-1')))
        self.assertEqual((lights[-1].kind, lights[-1].ring, lights[-1].index, lights[-1].face), ('aorus', 0, 4, 1))
        self.assertEqual(rig.told_lights(TOLD), lights)
        # A case or a place this project does not know leaves the lights in the row, without a place.
        self.assertTrue(all(light.at is None for light in rig.told_lights({**TOLD, 'case': 'a-case-of-tomorrow'})))
        odd = {'case': '7000d', 'devices': [{**TOLD['devices'][0], 'place': 'no-such-place'}]}
        self.assertEqual([light.at for light in rig.told_lights(odd)], [None] * 18)

    def test_a_pc_in_the_plain_case_gives_a_look_places_to_draw_from(self):
        # A PC whose case nobody has drawn says `plain` (kinds.py): its fans' lights then have places,
        # on the right side and in the right order, which is what a look is drawn from. A look by
        # height lights the front's four from the top one down; every theme's own look draws on it.
        fans = [('front-1', 'B400-1'), ('front-2', 'B400-2'), ('front-3', 'B400-3'), ('front-4', 'B400-4'), ('bottom-1', 'B400-5'),
                ('glass-1', 'B400-6'), ('tray-1', 'B400-7'), ('top-1', 'B400-8'), ('rear-2', 'B400-9')]
        told = {'case': 'plain', 'devices': [{'name': name, 'kind': 'lx', 'lights': 18, 'place': place, 'facing': 'out', 'turn': 0, 'layer': 'outer'}
                                              for place, name in fans] + [{'name': 'B400-10', 'kind': 'lx', 'lights': 18, **dict.fromkeys(('place', 'facing', 'turn', 'layer'))}]}
        lights = rig.told_lights(told)
        self.assertEqual(len(lights), 180)
        self.assertEqual({light.device for light in lights if light.at is None}, {'B400-10'})        # the one nobody placed
        one = rig.Machine(lights, {'ember': ByHeight})
        row = one.row('ember', 3.0)
        red = {name: sum(colour[0] for colour in row[18 * n:18 * n + 18]) / 18 for n, (_, name) in enumerate(fans)}
        self.assertGreater(red['B400-1'], red['B400-2'])
        self.assertGreater(red['B400-2'], red['B400-3'])
        self.assertGreater(red['B400-3'], red['B400-4'])
        self.assertGreater(red['B400-8'], red['B400-1'])            # the top's above the front's top one
        self.assertGreater(red['B400-4'], red['B400-5'])            # the floor's under the front's lowest
        # The themes' own looks, made on these lights: a colour for every light, and none of them at fault.
        own = rig.Machine(lights)
        for theme in rig.THEMES:
            if own.look(theme) is not None:
                self.assertEqual(len(own.row(theme, 12.5)), 180, theme)
        self.assertEqual(own.faults, {})
        # The same PC said to be in a case nothing knows: its lights are in the row, with no place.
        self.assertTrue(all(light.at is None for light in rig.told_lights({**told, 'case': 'a-case-of-tomorrow'})))

    def test_a_look_gives_the_row_and_only_what_is_asked(self):
        one = rig.Machine(rig.lights_of(FOUND, HELD), {'ember': ByHeight})
        row = one.row('ember', 3.0)
        self.assertEqual((len(row), one.count(), one.count({'AB12-2', '7550-1'})), (85, 85, 13))
        self.assertEqual(one.row('ember', 3.0, {'7550-1'}), [(0.0, 0.0, 255.0)] * 5)
        self.assertEqual(one.row('ember', 3.0, {'AB12-3'}), row[:18])
        self.assertEqual(one.faults, {})
        # A theme with no look is the plain picture along the lights asked for.
        self.assertEqual(one.row('beads', 3.0, {'AB12-3', 'AB12-2'}), follow.plain('beads', 3.0, 26))
        self.assertIsNone(one.look('a-theme-of-tomorrow'))
        self.assertEqual(rig.Machine(()).row('ember', 3.0), [])

    def test_a_faulty_look_is_shown_plain_and_says_why(self):
        lights = rig.lights_of(FOUND, HELD)
        for faulty in (Short, object, lambda lights: 1 / 0):
            one = rig.Machine(lights, {'ember': faulty})
            self.assertEqual(one.row('ember', 3.0, {'AB12-2'}), follow.plain('ember', 3.0, 8))
            self.assertIn('ember', one.faults)
        one = rig.Machine(lights, {'ember': Later})         # one that fails after it was taken
        self.assertEqual(len(one.row('ember', 3.0)), 85)
        self.assertEqual(one.row('ember', 600.0), follow.plain('ember', 600.0, 85))
        self.assertIn('later', one.faults['ember'])
        self.assertEqual(one.row('ember', 3.0), ByHeight(lights).frame(3.0))      # and the look again where it can draw

    def test_every_colour_of_every_row_is_checked_and_one_that_cannot_be_shown_is_the_plain_picture(self):
        """Not only at the first asking: a colour follow.py cannot show, given at any show
        time, makes that row the plain picture, and follow.py never meets it. Were a row
        checked whole only when its look was first asked for, and later only for its length,
        a NaN, a complex number, None or a colour of four parts would reach follow.py, which
        raises: a slave's hubs would give way to the still colour (keeper.py) while the page's
        drawing of that PC stood still (fan_map.py)."""
        lights = rig.lights_of(FOUND, HELD)
        names = {'AB12-3', 'AB12-2'}
        for bad in ((math.nan, 0.0, 0.0), (0.0, math.inf, 0.0), (0.0, 0.0, -math.inf), (0.0, 1 + 2j, 0.0), (0.0, None, 0.0),
                    None, (1.0, 2.0, 3.0, 4.0), (1.0, 2.0), 'red', ('1', '2', '3'), (Decimal(1), 0.0, 0.0),
                    (part for part in (1.0, 2.0, 3.0))):
            one = rig.Machine(lights, {'ember': spoiled(bad)})
            self.assertEqual(one.row('ember', 3.0, names), ByHeight(lights).frame(3.0, names), bad)    # the look, while it is sound
            self.assertEqual(one.faults, {}, bad)
            self.assertEqual(one.row('ember', 600.0, names), follow.plain('ember', 600.0, 26), bad)
            self.assertIn('ember', one.faults, bad)
            said = dict(one.faults)
            self.assertEqual(one.row('ember', 700.0, names), follow.plain('ember', 700.0, 26), bad)
            self.assertEqual(one.faults, said, bad)                    # its first fault is what it says, once
            # follow.py turns it into bytes as it does the plain picture: alone, and in a fade
            # from beads (before it begins, half way, once it is over)
            row_of, chosen = rig.row_of(one, names), {**SETTINGS, 'theme_at': 600.0}
            for show, before in ((600.2, None), (600.2, SETTINGS), (601.2, SETTINGS), (603.0, SETTINGS)):
                before = before and {**before, 'theme': 'beads'}
                self.assertEqual(follow.picture(chosen, before, show, 26, 0.5, row_of), follow.picture(chosen, before, show, 26, 0.5),
                                 (bad, show, before))
        # A colour of whole numbers, or of lists, is a colour all the same.
        one = rig.Machine(lights, {'ember': spoiled([1, 2, 3])})
        self.assertEqual(one.row('ember', 600.0, names)[-1], [1, 2, 3])
        self.assertEqual(one.faults, {})

    def test_what_a_row_shows_comes_from_its_own_asking_alone(self):
        """The machine lights itself through one copy of its looks (keeper.py) and the master
        draws it on the page through another (fan_map.py), each asked at moments of its own.
        So a row is what that one asking gives, the look's or the plain picture: with the
        same lights and the same asking every copy shows the same, at every show time,
        whatever each drew before: a copy that has drawn one frame in the gap does not show
        the plain picture for good, and one first asked 61.3 s before the gap shows the look."""
        lights = rig.lights_of(FOUND, HELD)
        slave, page, again = (rig.Machine(lights, {'ember': Gap}) for _ in range(3))
        for t in (300.0, 600.5, 640.0):         # the slave drew a frame in the gap
            slave.row('ember', t)
        for t in (100.0, 700.0):                # the page did not
            page.row('ember', t)
        again.row('ember', 539.0)               # a copy made later (a restart, a map made again), first asked a minute before the gap
        for t in (100.0, 300.0, 539.0, 600.0, 600.5, 640.0, 700.0, 1000.0):
            want = follow.plain('ember', t, 85) if 600.0 <= t < 601.0 else Gap(lights).frame(t)
            self.assertEqual(rig.Machine(lights, {'ember': Gap}).row('ember', t), want, t)     # a copy never asked before
            for one in (slave, page, again):
                self.assertEqual(one.row('ember', t), want, t)
            for name in ('AB12-7', '7550-1'):   # and so for each device asked alone
                self.assertEqual(slave.row('ember', t, {name}), page.row('ember', t, {name}), (t, name))

    def test_a_look_that_asks_is_told_when_its_theme_was_chosen(self):
        class Since(ByHeight):
            """A look that begins with the theme: red by the seconds since it was chosen."""

            def frame(self, t, devices=None, chosen=None):
                return [(-1.0 if chosen is None else t - chosen, 0.0, 0.0) for light in self.lights if devices is None or light.device in devices]

        one = rig.Machine(rig.lights_of(FOUND, HELD), {'ember': Since, 'beads': ByHeight})
        self.assertEqual(one.row('ember', 130.0, {'7550-1'}, 100.0), [(30.0, 0.0, 0.0)] * 5)
        self.assertEqual(one.row('ember', 130.0, {'7550-1'}), [(-1.0, 0.0, 0.0)] * 5)       # nobody knows: None
        self.assertEqual(one.row('beads', 130.0, {'7550-1'}, 100.0), [(0.0, 0.0, 255.0)] * 5)    # a look that does not ask is not handed it
        self.assertEqual(one.faults, {})
        following = follow.Following()                                                  # and the beat's own `theme_at` is what it is told
        following.take(SETTINGS, 100.0)
        self.assertEqual(following.frame(130.0, 5, rig.row_of(one, {'7550-1'})), bytes((15, 0, 0)) * 5)
        following.take({**SETTINGS, 'theme': 'beads', 'theme_at': 140.0}, 140.0)        # in the fade the old theme is told its own
        before = follow.picture({**SETTINGS, 'theme': 'beads', 'theme_at': 140.0}, SETTINGS, 140.0, 5, 1.0, rig.row_of(one, {'7550-1'}))
        self.assertEqual(before, bytes((40, 0, 0)) * 5)

    def test_only_a_theme_of_the_table_is_ever_loaded(self):
        self.assertIsNone(rig._class('os'))
        self.assertIsNone(rig._class('../ember'))
        self.assertEqual(rig.THEMES, ('ember', 'beads', 'firefly'))

    def test_the_fade_the_brightness_and_time_warp_stay_follows(self):
        one = rig.Machine(rig.lights_of(FOUND, HELD), {'ember': ByHeight})
        names = {'AB12-3'}
        row_of = rig.row_of(one, names)
        following = follow.Following()
        following.take(SETTINGS, 100.0)
        got = following.frame(200.0, 18, row_of)
        want = b''.join(bytes(follow._byte(part * 0.5) for part in colour) for colour in one.row('ember', 200.0, names))
        self.assertEqual(got, want)
        self.assertEqual(following.frame(200.0, 18), follow.picture(SETTINGS, None, 200.0, 18, 0.5))       # no look handed in: plain
        following.take({**SETTINGS, 'theme': 'beads', 'theme_at': 300.0}, 300.0)
        half = following.frame(300.0 + follow.ROLL + follow.FADE / 2, 18, row_of)
        self.assertNotIn(half, (following.frame(300.0, 18, row_of), following.frame(300.0 + follow.ROLL + follow.FADE, 18, row_of)))
        self.assertEqual(following.frame(300.0, 18, row_of), follow.picture(SETTINGS, None, 300.0, 18, 0.5, row_of))
        following.take({**SETTINGS, 'warp': True, 'warp_colour': [9, 8, 7]}, 400.0)
        self.assertEqual(following.frame(401.0, 18, row_of), bytes([9, 8, 7]) * 18)


class OneRoomTests(unittest.TestCase):
    """The three themes each work out where the twelve fans' lights are (those fans have
    no map of the mapped kind: AGENTS.md, "The lights and the engine"). They must hold one
    answer, and it is the engine's: a fan's middle and turn from the layout, a light's
    angle round its ring from linkmap, on all twelve fans, and not the page's drawing,
    which is off on the fans whose drawing has not been set by eye (fan-layout.js,
    LED_FACE_DATUM)."""

    def test_the_three_themes_agree_where_every_light_of_this_pcs_fans_is(self):
        import math
        from ledlab import linkmap, rig_beads, rig_ember, rig_firefly
        ember = [light.at for light in rig_ember._this_pc()]
        beads = list(rig_beads.MM)
        with unittest.mock.patch.object(rig_firefly, 'saved_layout', lambda path=None: None):      # no saved layout: the copies all three fall back to
            firefly = [light.at for light in rig_firefly.this_lights()]
        self.assertEqual((len(ember), len(beads), len(firefly)), (linkmap.STRAND_LEN,) * 3)
        for channel, leds in linkmap.FAN_LEDS.items():
            places = [[got[led.i] for led in leds] for got in (ember, beads, firefly)]
            middles = [tuple(sum(at[k] for at in one) / len(one) for k in range(3)) for one in places]
            for other in (1, 2):
                self.assertLess(math.dist(middles[0], middles[other]), 0.5, channel)                   # the fan stands in one place
                for mine, theirs in zip(places[0], places[other]):
                    a = [mine[k] - middles[0][k] for k in range(3)]
                    b = [theirs[k] - middles[other][k] for k in range(3)]
                    turn = math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b)) / (math.hypot(*a) * math.hypot(*b))))))
                    self.assertLess(turn, 0.5, channel)                                                 # and each light is at one angle round it
                    self.assertLess(math.dist(mine, theirs), 6.0, channel)                              # (their rings' sizes differ by a few mm)


class NoStageTests(unittest.TestCase):
    """A machine lit by its own map (a slave, a PC whose hubs the app lights by their map) loads a
    theme's file for its Look alone. The twelve fans' stage (linkmap.py, and what each theme makes
    of it for its Scene) is another PC's kind of stage: loading the file and making the Look loads
    nothing of it and builds nothing of it. Asked of a Python of its own, on a PC whose own folder
    is empty, so that nothing another test loaded is there."""

    ASKS = ('import json, sys\n'
            'from ledlab import rig\n'
            'looks = rig.Machine(rig.told_lights(json.loads(sys.argv[1])))\n'
            'said = {}\n'
            'for theme in rig.THEMES:\n'
            '    made = looks.look(theme)\n'
            '    said[theme] = [type(made).__module__, type(made).__name__, len(looks.row(theme, 12.5)), len(looks.row(theme, 912.5, chosen=900.0))]\n'
            "ember, beads, firefly = (sys.modules[f'ledlab.rig_{theme}'] for theme in rig.THEMES)\n"
            "said['faults'] = looks.faults\n"
            "said['loaded'] = sorted(name for name in sys.modules if name in ('ledlab.linkmap', 'ledlab.state', 'ledlab.anims', 'ledlab.engine'))\n"
            "said['built'] = [ember.this_pc.cache_info().currsize, ember.desk_roar.cache_info().currsize,\n"
            "                 beads.sketch.cache_info().currsize, beads.copy_places.cache_info().currsize, len(firefly._THIS)]\n"
            "said['names'] = [sorted(set(vars(ember)) & {'THIS_PC', 'DESK_ROAR'}), sorted(set(vars(beads)) & {'SKETCH', 'MM'})]\n"
            "said['asked'] = [len(ember.THIS_PC), sorted(ember.DESK_ROAR) == sorted(ember.PLACES), len(beads.SKETCH), len(beads.MM),\n"
            "                 'ledlab.linkmap' in sys.modules]\n"
            'print(json.dumps(said))\n')

    def test_a_look_is_loaded_and_made_without_the_twelve_fans_stage(self):
        import json
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as empty:
            env = {**os.environ, 'PYTHONPATH': str(Path(__file__).resolve().parents[1]), 'XDG_STATE_HOME': empty, 'LOCALAPPDATA': empty}
            done = subprocess.run([sys.executable, '-c', self.ASKS, json.dumps(TOLD)], env=env, capture_output=True, text=True, timeout=180)
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        said = json.loads(done.stdout.strip().splitlines()[-1])
        count = sum(lights for _, _, lights in FOUND)
        for theme in rig.THEMES:
            self.assertEqual(said[theme], [f'ledlab.rig_{theme}', 'Look', count, count], theme)
        self.assertEqual(said['faults'], {}, 'each row was the look itself, not the plain picture in its place')
        self.assertEqual(said['loaded'], [], 'neither the stage nor what a Scene needs')
        self.assertEqual(said['built'], [0, 0, 0, 0, 0], 'nothing of the stage was made')
        self.assertEqual(said['names'], [[], []], 'the names a Scene is made from are made when they are asked for')
        # ... and whoever does ask for them gets them, as from every file before: only then is the stage loaded
        self.assertEqual(said['asked'], [linkmap_lights(), True, linkmap_lights(), linkmap_lights(), True])


def linkmap_lights():
    from ledlab import linkmap
    return linkmap.STRAND_LEN



class Old:
    """A kept theme: red fans, and a keyboard of its own."""
    palette = staticmethod(lambda at: (9.0, 0.0, 0.0))

    def render(self, frame, t, dt):
        frame.buf[0] = (255.0, 0.0, 0.0)

    def render_kb(self, frame, t, dt):
        frame.kb[0] = (1.0, 0.0, 0.0)

    def render_rings(self, frame, t, dt, dials):
        frame.rings[0] = (4.0, 0.0, 0.0)


class New:
    """A new look: green fans by the show time, a mouse of its own; it fails when told to."""
    palette = staticmethod(lambda at: (0.0, 9.0, 0.0))
    fail_in = None

    def render(self, frame, t, dt):
        if self.fail_in == 'fans':
            raise RuntimeError('the fans of the new look')
        frame.buf[0] = (0.0, 255.0, frame.show % 2)

    def render_mouse(self, frame, t, dt):
        if self.fail_in == 'mouse':
            raise RuntimeError('the mouse of the new look')
        frame.mouse[0] = (0.0, 2.0, 0.0)

    def render_rings(self, frame, t, dt, dials):
        frame.rings[0] = (0.0, 3.0, float(len(dials)))


class TrialTests(unittest.TestCase):
    """This PC's own lights: a theme's new look on trial beside the kept one."""

    def setUp(self):
        import tempfile
        from pathlib import Path
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.folder / rig.TRIAL_FILE

    def test_the_file_says_which_themes_show_their_new_look_and_is_looked_at_once_a_second(self):
        trial = rig.Trial(self.path)
        self.assertFalse(trial.shows('ember', 0.0))                     # no file: every theme as kept
        rig.write_trial(self.path, ['ember', 'no-such-theme'])
        self.assertEqual(rig.read_trial(self.path), {'new': ['ember'], 'failed': {}})
        self.assertFalse(trial.shows('ember', 0.5))                     # not looked at again yet
        self.assertEqual((trial.shows('ember', 1.0), trial.shows('beads', 1.0)), (True, False))
        self.path.write_text('{"new": "ember"}')                        # not one of ours: nothing is new
        self.assertFalse(trial.shows('ember', 2.5))
        self.assertFalse(rig.Trial(None).shows('ember', 0.0))
        self.assertEqual(rig.read_trial(self.folder / 'none.json'), {'new': [], 'failed': {}})

    def test_a_look_that_failed_is_written_down_and_not_shown_again(self):
        rig.write_trial(self.path, ['ember', 'beads'])
        trial = rig.Trial(self.path)
        self.assertTrue(trial.shows('ember', 0.0))
        trial.fail('ember', 'RuntimeError("it broke")')
        self.assertEqual((trial.shows('ember', 0.1), trial.shows('ember', 5.0), trial.shows('beads', 5.0)), (False, False, True))
        self.assertEqual(rig.read_trial(self.path), {'new': ['beads'], 'failed': {'ember': 'RuntimeError("it broke")'}})
        self.assertFalse(rig.Trial(self.path).shows('ember', 0.0))      # nor after a restart

    def test_the_command_turns_themes_to_new_and_back_and_says_how_each_stands(self):
        said = []
        with unittest.mock.patch.object(rig, 'scene_class', lambda theme: New if theme != 'firefly' else None):
            self.assertEqual(rig.main([], said.append, self.path), 0)
            self.assertEqual(said, ['ember: as the owner had it', 'beads: as the owner had it', 'firefly: as the owner had it (it has no new look)'])
            rig.main(['new'], said.append, self.path)
            self.assertEqual(rig.read_trial(self.path)['new'], ['ember', 'beads', 'firefly'])
            self.assertEqual(said[-3:], ['ember: its new look', 'beads: its new look', 'firefly: as the owner had it (it has no new look)'])
            rig.main(['kept', 'beads'], said.append, self.path)
            self.assertEqual(rig.read_trial(self.path)['new'], ['ember', 'firefly'])
            rig.Trial(self.path).fail('ember', 'why')
            rig.main([], said.append, self.path)
            self.assertIn('its new look failed and was put away: why', said[-3])
            rig.main(['new', 'ember'], said.append, self.path)          # mended: said new again, and the fault is forgotten
            self.assertEqual(rig.read_trial(self.path), {'new': ['ember', 'firefly'], 'failed': {}})
            rig.main(['kept'], said.append, self.path)
            self.assertEqual(rig.read_trial(self.path)['new'], [])
            self.assertEqual(rig.main(['new', 'os'], said.append, self.path), 2)
            self.assertEqual(rig.main(['sideways'], said.append, self.path), 2)

    def test_a_new_look_that_fails_gives_way_to_the_kept_theme_in_the_same_frame(self):
        from ledlab import engine
        for where in (None, 'fans', 'mouse'):
            new = New()
            new.fail_in = where
            frame = engine.Frame()
            frame.show = 27_000_001.5
            with unittest.mock.patch('builtins.print') as printed:
                scene = engine.Guarded(new, Old, 'ember')
                hooks = engine.desk_hooks(scene)
                scene.render(frame, 1.0, 0.01)
                for name in ('kb', 'mouse', 'stand', 'pad', 'deck'):
                    hooks[name](frame, 1.0, 0.01)
                hooks['rings'](frame, 1.0, 0.01, (1, 2))
            if where is None:
                self.assertEqual((frame.buf[0], frame.mouse[0], frame.rings[0], scene.failed, scene.palette(0.5)),
                                 ((0.0, 255.0, 1.5), (0.0, 2.0, 0.0), (0.0, 3.0, 2.0), None, New.palette(0.5)))
                printed.assert_not_called()
            else:
                self.assertIn(f'the {where} of the new look', scene.failed)
                self.assertEqual(scene.palette(0.5), Old.palette(0.5))  # the deck's wash too
                printed.assert_called_once()
                scene.render(frame, 1.1, 0.01)                          # and it stays the kept one,
                hooks['kb'](frame, 1.1, 0.01)                           # the hooks the engine already holds too
                self.assertEqual(frame.kb[0], (1.0, 0.0, 0.0))
                self.assertEqual(frame.buf[0], (255.0, 0.0, 0.0))
        self.assertEqual(frame.buf[0], (255.0, 0.0, 0.0))

    def test_the_running_engine_shows_a_theme_on_trial_by_the_show_clock_and_puts_a_failed_one_away(self):
        """engine.run() on a virtual clock with only the fans present (timewarp.Link
        faked: AGENTS.md): the theme that plays is on trial, its new look fails a second
        and a half in."""
        import contextlib
        import io
        import types
        from ledlab import engine
        from ledlab.state import State
        clock, sent, shows = [1000.0], [], []

        class Green:
            def render(self, frame, t, dt):
                shows.append(frame.show)
                if frame.show >= 6001.5:
                    raise RuntimeError('half way')
                frame.buf[:] = [(0.0, 255.0, 0.0)] * len(frame.buf)

        class Device:
            def __init__(self, name, opener=None):
                self.name, self.opening, self.reason = name, None, None
                self.client, self.connections = object(), 1

            def poll(self, now, wanted=True):
                return self.name == 'fans'

            def send(self, payload):
                sent.append((clock[0] - 1000.0, bytes(payload[:3])))

            def healthy(self):
                return False

            def close(self, restore):
                pass

        class Stop:
            def is_set(self):
                return clock[0] - 1000.0 >= 3.0

            def wait(self, delay):
                clock[0] += delay
                return False

        state = State(self.folder / 'settings.json')
        playing = state.view()['scene']
        rig.write_trial(self.path, [playing])
        telemetry = unittest.mock.Mock()
        telemetry.hub_frames.side_effect = lambda: 90
        fake_time = types.SimpleNamespace(monotonic=lambda: clock[0], perf_counter=lambda: clock[0], time=lambda: clock[0], sleep=lambda s: None)
        show = types.SimpleNamespace(now=lambda at=None: 5000.0 + (clock[0] if at is None else at))
        with unittest.mock.patch.object(engine, 'time', fake_time), unittest.mock.patch.object(engine, 'Peripheral', Device), \
                unittest.mock.patch.object(engine, 'Hub', lambda: Device('fans')), \
                unittest.mock.patch.object(engine.deck_icons, 'IconBank', lambda: None), \
                unittest.mock.patch.object(engine.timewarp, 'Link'), \
                unittest.mock.patch.object(rig, 'scene_class', lambda theme: Green if theme == playing else None), \
                contextlib.redirect_stdout(io.StringIO()) as said:
            engine.run(state, telemetry, Stop(), show=show)
        early = [first for at, first in sent if at < 1.4]
        late = [first for at, first in sent if at > 1.6]
        self.assertGreater(len(early), 50)
        self.assertEqual(set(early), {bytes((0, 255, 0))})                  # the new look, from the first frame on
        self.assertGreater(len(late), 50)
        self.assertNotIn(bytes((0, 255, 0)), late)                          # the kept theme, from the frame it failed in
        self.assertAlmostEqual(shows[0], 6000.0, delta=0.05)                # it was handed the show's time, not the engine's own
        self.assertEqual(len([at for at in shows if at >= 6001.5]), 1)      # and was not asked again once it had failed
        self.assertEqual(said.getvalue().count('its new look failed'), 1)
        self.assertEqual(rig.read_trial(self.path)['new'], [])
        self.assertIn('half way', rig.read_trial(self.path)['failed'][playing])

    def test_a_theme_with_no_new_look_is_the_kept_one_and_one_that_cannot_be_made_has_failed(self):
        from ledlab import engine
        told = []
        with unittest.mock.patch.object(rig, 'scene_class', lambda theme: None):
            self.assertIsInstance(engine.trial_scene('ember', Old, told.append), Old)
        with unittest.mock.patch.object(rig, 'scene_class', lambda theme: lambda: 1 / 0), unittest.mock.patch('builtins.print'):
            made = engine.trial_scene('ember', Old, lambda theme, why: told.append((theme, why)))
        self.assertIsInstance(made.scene, Old)                          # the kept one shows,
        self.assertIn('ZeroDivisionError', made.failed)
        self.assertEqual(told, [('ember', made.failed)])                # and the trial is told at once
        with unittest.mock.patch.object(rig, 'scene_class', lambda theme: New):
            self.assertIsInstance(engine.trial_scene('ember', Old), engine.Guarded)
        self.assertIsNone(rig.scene_class('os'))


# -- every way a new look can fail (engine.Guarded, engine.trial_scene, rig.scene_class) --------

LIT = (1.0, 2.0, 3.0)           # what the made-up new looks paint, on every light: no kept theme does
SLOTS = ('buf', 'kb', 'deck_keys', 'mouse', 'stand', 'pad', 'rings')


class Lit:
    """A made-up new look: every light LIT, and a palette of its own."""
    palette = staticmethod(lambda at: (0.0, 9.0, 0.0))

    def render(self, frame, t, dt):
        frame.buf[:] = [LIT] * len(frame.buf)

    def _paint(self, slot, frame):
        lights = getattr(frame, slot)
        lights[:] = [LIT] * len(lights)

    def render_kb(self, frame, t, dt):
        self._paint('kb', frame)

    def render_mouse(self, frame, t, dt):
        self._paint('mouse', frame)

    def render_stand(self, frame, t, dt):
        self._paint('stand', frame)

    def render_pad(self, frame, t, dt):
        self._paint('pad', frame)

    def render_rings(self, frame, t, dt, dials):
        self._paint('rings', frame)

    def render_deck(self, frame, t, dt):
        self._paint('deck_keys', frame)


def _put(slot, i, colour):
    def draw(frame):
        getattr(frame, slot)[i] = colour
    return draw


# what a new look can draw that is not a light, for any of its lists: (its name, how it draws it)
UNSOUND = {
    'None for a colour': lambda slot: _put(slot, 0, None),
    'None for a number': lambda slot: _put(slot, 0, (None, 0.0, 0.0)),
    'a complex number': lambda slot: _put(slot, -1, (0.0, 1j, 0.0)),
    'four numbers': lambda slot: _put(slot, 0, (1.0, 2.0, 3.0, 4.0)),
    'two numbers': lambda slot: _put(slot, 0, (1.0, 2.0)),
    'NaN': lambda slot: _put(slot, 1, (math.nan, 0.0, 0.0)),
    'an infinity': lambda slot: _put(slot, 1, (0.0, 0.0, math.inf)),
    'text': lambda slot: _put(slot, 0, ('1', '2', '3')),
    'a number no float holds': lambda slot: _put(slot, 0, (10 ** 400, 0, 0)),
    'the list cut short': lambda slot: lambda frame: getattr(frame, slot).pop(),
    'the list too long': lambda slot: lambda frame: getattr(frame, slot).append(LIT),
    'no list': lambda slot: lambda frame: setattr(frame, slot, tuple(getattr(frame, slot))),
}


def _warp(how):
    from ledlab import timewarp
    from ledlab.linkmap import FAN_LEDS
    fan = min(FAN_LEDS)

    def draw(frame):
        if how == 'a fan the hub has not':
            frame.warp[max(FAN_LEDS) + 1] = timewarp.frozen()
        elif how == 'no setting':
            frame.warp[fan] = (timewarp.FROZEN, 'fast', False)
        else:
            frame.warp = None
    return draw


WARPS = ('a fan the hub has not', 'no setting', 'no table of fans')


def failing(where, how):
    """A Lit that fails where it draws `where` ('fans' or a desk light): 'raises', a way of
    UNSOUND, or for the fans a way of WARPS."""
    slot = {'fans': 'buf', 'deck': 'deck_keys'}.get(where, where)
    hook = 'render' if where == 'fans' else 'render_' + where
    drawn = getattr(Lit, hook)
    if how == 'raises':
        def broken(self, frame, t, dt, *args):
            raise RuntimeError(f'the {where} broke')
    else:
        spoil = _warp(how) if how in WARPS else UNSOUND[how](slot)

        def broken(self, frame, t, dt, *args):
            drawn(self, frame, t, dt, *args)
            spoil(frame)
    return type('Fails', (Lit,), {hook: broken})


def draw(scene, frames=2, t=100.0, dt=1 / 95):
    """The frames of `scene` as engine.run draws them: the knobs stepped, the frame cleared
    and given its show time, the fans, then each desk light in its order (the keyboard on
    every frame here). Yields copies of the lights after each frame."""
    from ledlab import engine
    from ledlab.controls import Dials
    hooks, frame, dials = engine.desk_hooks(scene), engine.Frame(), Dials()
    for _ in range(frames):
        t += dt
        knobs = frame.dials = dials.step(dt, (1.0, 0.5))
        frame.clear()
        frame.show = 27_000_000.0 + t
        scene.render(frame, t, dt)
        for name, _, _ in engine.DESK_LIGHTS:
            hooks[name](frame, t, dt, *((knobs,) if name == 'rings' else ()))
        yield {slot: getattr(frame, slot) if type(getattr(frame, slot)) is not list else list(getattr(frame, slot))
               for slot in SLOTS}


def not_sent(lights):
    """The first of a frame's lists the engine could not send, as (list, light), or None:
    each must be a list as long as a fresh Frame's, every colour three finite numbers. The
    test's own reading, not the engine's."""
    from ledlab import engine
    sizes = {slot: len(getattr(engine.Frame(), slot)) for slot in SLOTS}
    for slot in SLOTS:
        if type(lights[slot]) is not list or len(lights[slot]) != sizes[slot]:
            return slot, 'its length'
        for i, colour in enumerate(lights[slot]):
            try:
                good = len(colour) == 3 and all(type(v) in (int, float) and math.isfinite(v) for v in colour)
            except TypeError:
                good = False
            if not good:
                return slot, i
    return None


@contextlib.contextmanager
def rig_files_in(folder):
    """ledlab's rig_ember.py looked for in `folder` first, where a test makes one up; the copy
    already imported, and the Scenes already read (rig._SCENE_FILES), set aside meanwhile;
    sys.modules and the package as they were after."""
    import ledlab
    name = 'ledlab.rig_ember'
    module, attribute = sys.modules.pop(name, None), ledlab.__dict__.pop('rig_ember', None)
    try:
        with unittest.mock.patch.object(ledlab, '__path__', [str(folder)] + list(ledlab.__path__)), \
                unittest.mock.patch.dict(getattr(rig, '_SCENE_FILES', {}), clear=True):
            yield
    finally:
        sys.modules.pop(name, None)
        ledlab.__dict__.pop('rig_ember', None)
        if module is not None:
            sys.modules[name] = module
        if attribute is not None:
            ledlab.rig_ember = attribute


def write(path, text, later=0):
    """A made-up file, its time put `later` seconds on, so that it is seen to have changed
    whatever the clock's grain."""
    path.write_text(text)
    if later:
        held = os.stat(path)
        os.utime(path, ns=(held.st_atime_ns, held.st_mtime_ns + int(later * 1e9)))


def run_on_trial(folder, theme, made, seconds=2.0, then=(), screen=None):
    """engine.run() on a made-up clock with only the fans present (and the deck, when `screen`
    is given: each frame of its screen is handed to it, as the deck's own thread takes them),
    the state and the trial's file in `folder`, and `theme` chosen and on trial. Its new look
    is `made` (rig.scene_class patched to it), or the real one when `made` is None. `then`:
    (s, call(state)) done as the clock passes s. timewarp.Link and the screen rest are faked
    (AGENTS.md), no device is opened. Returns what the fans were sent ((s, every light's
    bytes)), what the engine said, and the trial's file afterwards."""
    from ledlab import engine
    from ledlab.state import State
    clock, fans = [1000.0], []

    class Device:
        def __init__(self, name, opener=None):
            self.name, self.opening, self.reason = name, None, None
            self.client, self.connections = object(), 1

        def poll(self, now, wanted=True):
            return self.name == 'fans' or (self.name == 'deck' and screen is not None)

        def send(self, payload):
            fans.append((clock[0] - 1000.0, bytes(payload)))

        def submit(self, payload):
            pass

        def submit_lcd(self, payload):
            screen(payload)

        def submit_rings(self, payload):
            pass

        def healthy(self):
            return False

        def close(self, restore):
            pass

    state = State(folder / 'settings.json')
    state.controls({'scene': theme})
    rig.write_trial(folder / rig.TRIAL_FILE, [theme])
    later = sorted(then, key=lambda event: event[0])

    class Stop:
        def is_set(self):
            return clock[0] - 1000.0 >= seconds

        def wait(self, delay):
            clock[0] += delay
            while later and clock[0] - 1000.0 >= later[0][0]:
                later.pop(0)[1](state)
            return False

    telemetry = unittest.mock.Mock()
    telemetry.hub_frames.side_effect = lambda: 90
    fake_time = types.SimpleNamespace(monotonic=lambda: clock[0], perf_counter=lambda: clock[0], time=lambda: clock[0],
                                      sleep=lambda s: None)
    show = types.SimpleNamespace(now=lambda at=None: 5000.0 + (clock[0] if at is None else at))
    with contextlib.ExitStack() as faked:
        for patch in (unittest.mock.patch.object(engine, 'time', fake_time),
                      unittest.mock.patch.object(engine, 'Peripheral', Device),
                      unittest.mock.patch.object(engine, 'Hub', lambda: Device('fans')),
                      unittest.mock.patch.object(engine.deck_icons, 'IconBank', lambda: None),
                      unittest.mock.patch.object(engine.monitormod, 'ScreenRest'),
                      unittest.mock.patch.object(engine.timewarp, 'Link')):
            faked.enter_context(patch)
        if made is not None:
            faked.enter_context(unittest.mock.patch.object(rig, 'scene_class', lambda name: made if name == theme else None))
        said = faked.enter_context(contextlib.redirect_stdout(io.StringIO()))
        engine.run(state, telemetry, Stop(), fps=36, show=show)
    return types.SimpleNamespace(fans=fans, said=said.getvalue(), trial=rig.read_trial(folder / rig.TRIAL_FILE))


class GuardTests(unittest.TestCase):
    """engine.Guarded on its own, frame by frame as engine.run draws them."""

    def test_the_kept_theme_draws_once_before_it_takes_the_desk_light_its_new_look_failed_on(self):
        """A fresh firefly's keyboard needs the clock its render sets (kb_looks.firefly: t - t0).
        Whichever desk light fails, under each of the three themes, the kept theme
        takes it in that same frame without failing itself, and every light is one."""
        from ledlab import anims, engine
        for theme in rig.THEMES:
            for where in [name for name, _, _ in engine.DESK_LIGHTS]:
                with self.subTest(theme=theme, where=where), unittest.mock.patch('builtins.print'):
                    guarded = engine.Guarded(failing(where, 'raises')(), anims.SCENES[theme], theme)
                    for lights in draw(guarded, 3):
                        self.assertIsNone(not_sent(lights))
                    self.assertIn(f'the {where} broke', guarded.failed)
                    self.assertIsInstance(guarded.scene, anims.SCENES[theme])

    def test_a_new_look_that_draws_what_is_not_a_light_gives_way_in_that_frame(self):
        """Anything a light cannot show, in any of its lists, or a Time Warp no fan can be sent,
        and the kept theme takes that light and every light after it in the same frame, as if
        the new look had raised there."""
        from ledlab import engine
        order = ['fans'] + [name for name, _, _ in engine.DESK_LIGHTS]
        slot_of = dict(zip(order, ('buf',) + tuple(slot for _, slot, _ in engine.DESK_LIGHTS)))
        lit, = draw(Lit(), 1)
        old, = draw(Old(), 1)
        for where in order:
            for how in tuple(UNSOUND) + (WARPS if where == 'fans' else ()):
                with self.subTest(where=where, how=how), unittest.mock.patch('builtins.print') as printed:
                    guarded = engine.Guarded(failing(where, how)(), Old, 'ember')
                    first, second = draw(guarded, 2)
                    self.assertIsNotNone(guarded.failed)
                    self.assertIn(f'its {where} ', guarded.failed)
                    printed.assert_called_once()
                    for light in order:
                        whose = old if order.index(light) >= order.index(where) else lit
                        self.assertEqual(first[slot_of[light]], whose[slot_of[light]], light)
                    self.assertEqual(second, old)                       # and nothing of the new look after it

    def test_the_decks_wash_never_runs_a_failed_look_and_its_own_failure_is_put_down(self):
        """The wash the deck's own thread draws the screen with (Guarded.palette): the new look's
        while it stands; a new look's palette that raises there shows the kept theme's colour
        and is the look's failure, put down at the next frame; once the look has failed, for
        whatever reason, its palette is never asked again."""
        from ledlab import engine

        class Palette(Lit):
            asked = 0

            def palette(self, at):
                Palette.asked += 1
                return (0.0, 9.0, 0.0) if Palette.asked < 3 else 1 / 0
        with unittest.mock.patch('builtins.print'):
            guarded = engine.Guarded(Palette(), Old, 'ember')
            self.assertEqual([guarded.palette(0.3), guarded.palette(0.3)], [(0.0, 9.0, 0.0)] * 2)
            self.assertEqual(guarded.palette(0.3), Old.palette(0.3))    # it raised: the kept colour, nothing raised here
            self.assertIsNone(guarded.failed)                           # the deck's thread does not swap the scene itself
            lights, = draw(guarded, 1)
            self.assertIn('ZeroDivisionError', guarded.failed)
            self.assertEqual(lights['buf'][0], (255.0, 0.0, 0.0))       # the kept theme's fans in that frame
            self.assertEqual(guarded.palette(0.3), Old.palette(0.3))
            self.assertEqual(Palette.asked, 3)


class TrialRunTests(unittest.TestCase):
    """engine.run() with a theme's new look on trial that fails in each way it can: the app
    keeps running, on the kept theme, and the failure is written down (rig.Trial.fail), so
    a restart does not try it again; what the trial's command says agrees."""

    def setUp(self):
        import tempfile
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.folder / rig.TRIAL_FILE

    def assertPutAway(self, run, theme, why, fell_by):
        """The app ran on, the kept theme on the fans from `fell_by` s, and the trial's file has
        the look put away with `why` in its words."""
        from ledlab.linkmap import STRAND_LEN
        lit = bytes((1, 2, 3)) * STRAND_LEN
        after = [sent for at, sent in run.fans if at > fell_by]
        self.assertGreater(len(after), 30)
        self.assertNotIn(lit, after)
        self.assertEqual(run.trial['new'], [])
        self.assertIn(why, run.trial['failed'].get(theme, ''))
        self.assertEqual(run.said.count('its new look failed'), 1)
        said = []
        rig.main([], said.append, self.path)
        line = next(one for one in said if one.startswith(theme + ':'))
        self.assertIn(f'{theme}: as the owner had it', line)
        self.assertIn('its new look failed and was put away', line)

    def test_a_desk_light_that_fails_under_firefly_leaves_the_app_running(self):
        run = run_on_trial(self.folder, 'firefly', failing('kb', 'raises'))
        self.assertPutAway(run, 'firefly', 'the kb broke', 0.1)

    def test_a_look_that_draws_what_is_not_a_light_leaves_the_app_running(self):
        from ledlab.linkmap import STRAND_LEN
        for where, how, why in (('fans', 'a complex number', 'its fans drew'), ('mouse', 'four numbers', 'its mouse drew'),
                                ('fans', 'the list cut short', f'{STRAND_LEN - 1} lights for {STRAND_LEN}')):
            with self.subTest(where=where, how=how):
                run = run_on_trial(self.folder, 'beads', failing(where, how))
                self.assertPutAway(run, 'beads', why, 0.1)

    def test_a_desk_light_that_spoils_another_lights_list_leaves_the_app_running(self):
        """Were each list checked only as its own hook returned, a hook that wrote into another light's
        list after that one was checked (the pad's hook a None into the fans') would pass the guard, and
        the report then stop the app into the same look. The frame's last hook checks them all."""
        class Spoils(Lit):
            def render_pad(self, frame, t, dt):
                super().render_pad(frame, t, dt)
                frame.buf[0] = None
        run = run_on_trial(self.folder, 'beads', Spoils)
        self.assertPutAway(run, 'beads', 'its buf held', 0.1)

    def test_a_look_that_cannot_be_made_is_written_down(self):
        class CannotBeMade(Lit):
            def __init__(self):
                raise RuntimeError('cannot be made')
        run = run_on_trial(self.folder, 'ember', CannotBeMade)
        self.assertPutAway(run, 'ember', 'cannot be made', 0.0)

    def test_a_look_that_fails_as_a_switch_fades_it_out_is_written_down(self):
        class Late(Lit):
            def render(self, frame, t, dt):
                if t > 1.3:
                    raise RuntimeError('broke while fading out')
                super().render(frame, t, dt)
        run = run_on_trial(self.folder, 'beads', Late, seconds=3.0,
                           then=[(1.0, lambda state: state.controls({'scene': 'ember'}))])
        self.assertEqual(run.trial['new'], [])
        self.assertIn('broke while fading out', run.trial['failed'].get('beads', ''))
        self.assertEqual(run.said.count('its new look failed'), 1)

    def test_a_look_whose_file_does_not_load_is_written_down_and_the_command_says_so(self):
        code = self.folder / 'code'
        code.mkdir()
        write(code / 'rig_ember.py', 'class Scene:\n    def render(self, frame, t, dt):\n        frame.buf[:] = (\n')
        with rig_files_in(code):
            said = []
            self.assertEqual(rig.main([], said.append, self.path), 0)
            self.assertIn('ember: as the owner had it (its new look does not load: SyntaxError', said[0])
            run = run_on_trial(self.folder, 'ember', None)
        self.assertPutAway(run, 'ember', 'SyntaxError', 0.0)

    def test_a_mended_look_is_tried_when_it_is_said_new_again_without_a_restart(self):
        """The look fails at once and is put away; its file is mended while the app runs, and
        `python3 -m ledlab.rig new ember` is said: the app shows the mended look, which stays."""
        from ledlab.linkmap import STRAND_LEN
        code = self.folder / 'code'
        code.mkdir()
        write(code / 'rig_ember.py', 'class Scene:\n    def render(self, frame, t, dt):\n        raise RuntimeError("not mended yet")\n')

        def mend(state):
            write(code / 'rig_ember.py', 'class Scene:\n    """Mended."""\n\n    def render(self, frame, t, dt):\n'
                                         '        frame.buf[:] = [(1.0, 2.0, 3.0)] * len(frame.buf)\n', later=10)
            rig.main(['new', 'ember'], [].append, self.path)
            held = os.stat(self.path)
            os.utime(self.path, ns=(held.st_atime_ns, held.st_mtime_ns + 10 ** 9))
        with rig_files_in(code):
            run = run_on_trial(self.folder, 'ember', None, seconds=5.0, then=[(1.0, mend)])
        self.assertIn('not mended yet', run.said)
        late = [sent for at, sent in run.fans if at > 4.2]
        self.assertGreater(len(late), 20)
        self.assertEqual(set(late), {bytes((1, 2, 3)) * STRAND_LEN})    # the mended look, on every light
        self.assertEqual(run.trial, {'new': ['ember'], 'failed': {}})
        self.assertEqual(run.said.count('its new look failed'), 1)

    def test_a_file_is_read_again_when_the_trial_turns_its_theme_new_and_only_then(self):
        """A changed file reaches the running app when `new` is said for its theme (the trial's
        file turning it new), not at a theme key or any other ask; an unchanged one is not read
        twice; a file with no Scene in it is no new look; sys.modules is not touched."""
        code = self.folder / 'code'
        code.mkdir()
        write(code / 'rig_ember.py', 'class Scene:\n    seen = 1\n')
        with rig_files_in(code):
            first = rig.scene_class('ember')
            self.assertEqual(first.seen, 1)
            write(code / 'rig_ember.py', 'class Scene:\n    seen = 22\n', later=10)
            self.assertIs(rig.scene_class('ember'), first)              # changed, but nobody said new
            trial = rig.Trial(self.path)
            rig.write_trial(self.path, ['beads'])
            trial.shows('ember', 0.0)
            self.assertIs(rig.scene_class('ember'), first)              # the trial turned another theme new
            rig.write_trial(self.path, ['beads', 'ember'])
            write(self.path, self.path.read_text(), later=1)
            self.assertTrue(trial.shows('ember', 1.0))
            mended = rig.scene_class('ember')
            self.assertEqual(mended.seen, 22)                           # `new ember`: the file as it is now
            self.assertIs(rig.scene_class('ember'), mended)
            rig.read_again('ember')
            self.assertIs(rig.scene_class('ember'), mended)             # looked at again, unchanged: not read twice
            write(code / 'rig_ember.py', 'Scene = None\n', later=20)
            rig.read_again('ember')
            self.assertIsNone(rig.scene_class('ember'))                 # a file with no Scene in it: no new look
            self.assertNotIn('ledlab.rig_ember', sys.modules)           # what the Looks use is left as it was

    def test_the_decks_wash_after_a_fall_is_the_kept_themes_and_a_failing_palette_never_drops_the_deck(self):
        from ledlab import anims, engine
        for how in ('fans', 'palette'):
            with self.subTest(how=how):
                screens = []

                def screen(payload):            # the deck's own thread: the screen drawn with the wash
                    t, wash, k, settings, scene = payload
                    try:
                        engine.default_lcd(t + engine.LCD_LEAD_S, k, wash)
                        screens.append((t, wash(0.2)))
                    except Exception as error:  # here the deck would drop, and again each time it opens
                        screens.append((t, error))

                class Look(Lit):
                    def palette(self, at):
                        if how == 'palette':
                            return 1 / 0
                        return (0.0, 9.0, 0.0)

                    def render(self, frame, t, dt):
                        if how == 'fans' and t > 0.5:
                            raise RuntimeError('its fans broke')
                        super().render(frame, t, dt)
                run = run_on_trial(self.folder, 'ember', Look, screen=screen)
                fell = 0.5 if how == 'fans' else 0.0
                after = [wash for t, wash in screens if t > fell + 0.1]
                self.assertGreater(len(after), 20)
                self.assertEqual(after, [anims.SCENES['ember'].palette(0.2)] * len(after))   # the kept theme's wash
                self.assertFalse([wash for t, wash in screens if isinstance(wash, Exception)])
                self.assertIn('its fans broke' if how == 'fans' else 'ZeroDivisionError', run.trial['failed'].get('ember', ''))


if __name__ == '__main__':
    unittest.main()
