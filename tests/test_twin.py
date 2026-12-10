"""The designer's canvas (tools/twin.py): the map as the code holds it (a slave's, and that of a
PC's own hubs), and a painting shown on the viewer with nothing behind it. No browser, app, hub
or slave: the pictures' taker, and where it would find the programs it draws with, are made up
here (ledlab/pictures.py's folder for them)."""
import base64
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import twin      # noqa: E402

from ledlab import beatlink, kinds, leading, machine, pair, pictures      # noqa: E402
from ledlab.state import LIGHTS      # noqa: E402

TOLD = {'case': '7000d', 'devices': [('AB12-3', 'lx', 18, 'front-2', 'out', 90, 'outer', 'intake'), ('AB12-2', 'rx', 8, 'top-1', 'in', 45, 'outer', 'exhaust'),
                                     ('34CD-13', 'titan', 20, 'cpu', 'out', 342, 'outer', None), ('34CD-25', 'other', 0, None, None, None, None, None)]}
CARD = 'pci-0000_0a_00_0'       # a made-up display card, as DRI_PRIME names one (twin.display_card)


def programs(playwright='/made/up/node_modules/playwright-core', chromium='/made/up/chrome'):
    """What ledlab/pictures.py says of a made-up PC's folder for the two programs: each where
    it is given, missing where None."""
    return pictures.Spot(Path('/made/up/rgb/pictures'), '/made/up/node', playwright, chromium)


class Shooter:
    """What tools/twin_shot.mjs is to look(): it says ready, then done for every name."""

    def __init__(self, command, stdin=None, stdout=None, text=None, env=None, ready='ready'):
        self.command, self.env, self.asked = command, env, []
        self.stdin = self
        self.stdout = self
        self._lines = [ready]

    def write(self, line):
        self.asked.append(line.strip())
        self._lines.append('done')

    def flush(self):
        pass

    def close(self):
        pass

    def readline(self):
        return self._lines.pop(0) + '\n' if self._lines else ''

    def wait(self, timeout=None):
        return 0


class TwinTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        # the canvas is the viewer's server, which keeps the fans' sizes in the state folder
        # (fan-sizes.json, the owner's word): here that folder is the test's own
        self.enterContext(mock.patch('ledlab.fan_map.STATE_DIR', Path(self.folder.name)))
        # the card the pictures are drawn on is found in this PC's /sys when the tool runs: here it is made up
        self.enterContext(mock.patch.object(twin, 'display_card', return_value=CARD))
        # and so are the programs they are drawn with (ledlab/pictures.py)
        self.enterContext(mock.patch.object(twin, 'programs', return_value=programs()))
        self.key_file = pair.player_key_file('127.0.0.1', self.folder.name)
        pair.keep(self.key_file, beatlink.new_key(), '127.0.0.1')
        leading.keep_map('127.0.0.1', TOLD, self.folder.name, wall=lambda: 1000.0)
        self.second = {name: lights for name, _, lights, *_ in TOLD['devices']}

    def test_the_map_is_what_the_code_holds_and_names_no_address(self):
        (one,) = twin.slave_maps(self.folder.name)
        self.assertEqual((one['machine'], one['saved'], one['map']['case'], one['map']['test']), ('1', 1000.0, '7000d', ''))
        self.assertEqual(one['map']['devices'][0], {'name': 'AB12-3', 'kind': 'lx', 'lights': 18, 'place': 'front-2', 'facing': 'out', 'turn': 90,
                                                    'layer': 'outer', 'air': 'intake'})
        whole = twin.whole_map(self.folder.name, Path(self.folder.name) / 'no-layout.json')
        text = json.dumps(whole)                                    # it is plain JSON
        self.assertNotIn('127.0.0.1', text)
        self.assertEqual(whole['this']['lights'], dict(LIGHTS))
        drawn = whole['slaves'][0]['drawn']
        self.assertEqual(sorted(drawn['devices']), ['34CD-13', 'AB12-2', 'AB12-3'])     # the placed ones, each light with its place
        self.assertEqual(len(drawn['devices']['AB12-3']['rings'][0]), 12)
        self.assertEqual(len(drawn['devices']['AB12-3']['rings'][0][0]), 3)
        # The fans' sizes the owner said on the mapper, as the viewer keeps them beside the layout.
        sizes = 'fan sizes in mm, as the owner said them on the mapper (a fan not named is a 120)'
        self.assertEqual(whole[sizes], {})
        (Path(self.folder.name) / 'fan-sizes.json').write_text(json.dumps({'version': 1, 'sizes': {'AB12-3': 140}}))
        self.assertEqual(twin.whole_map(self.folder.name, Path(self.folder.name) / 'no-layout.json')[sizes], {'AB12-3': 140})
        # The copy is this PC's only one (a slave tells nothing): it stands through a new pairing,
        # and a slave of which this PC holds no map is left out.
        pair.keep(self.key_file, beatlink.new_key(), '127.0.0.1')
        os.utime(self.key_file, ns=(1, 1))
        self.assertEqual(len(twin.slave_maps(self.folder.name)), 1)
        leading.map_file('127.0.0.1', self.folder.name).unlink()
        self.assertEqual(twin.slave_maps(self.folder.name), [])

    def test_a_painting_is_checked_and_made_whole(self):
        frames = twin.frames_of({'frames': [{'this': {'fan-1': [0, 255, 0]}, 'second': {'AB12-2': [[1, 2, 3]] * 8}}, {}]}, self.second)
        self.assertEqual(frames[0]['this']['fan-1'], [[0, 255, 0]] * LIGHTS['fan-1'])
        self.assertEqual((frames[0]['second'], frames[1]), ({'AB12-2': [[1, 2, 3]] * 8}, {'this': {}, 'second': {}, 'own': {}}))
        self.assertEqual(twin.frames_of({'second': {'AB12-3': [9, 9, 9]}}, self.second),
                         [{'this': {}, 'second': {'AB12-3': [[9, 9, 9]] * 18}, 'own': {}}])
        for bad, why in (([], 'a painting is'), ({'frames': []}, '1 to 600'), ({'frames': [{}] * 601}, '1 to 600'), ({'frames': [{'more': 1}]}, 'nothing else'),
                         ({'this': {'fan-99': [0, 0, 0]}}, 'no light called'), ({'second': {'AB12-9': [0, 0, 0]}}, 'no device called'),
                         ({'this': {'fan-1': [0, 0, 256]}}, 'whole number'), ({'this': {'fan-1': [[0, 0, 0]] * 3}}, 'of them'),
                         ({'this': {'fan-1': [0, 0, True]}}, 'whole number'), ({'this': ['fan-1']}, 'name lights')):
            with self.assertRaises(twin.Unpainted) as refused:
                twin.frames_of(bad, self.second)
            self.assertIn(why, str(refused.exception), bad)
        with self.assertRaises(twin.Unpainted) as refused:           # nothing to paint the slave on
            twin.frames_of({'second': {'AB12-3': [0, 0, 0]}}, None)
        self.assertIn('with a map to paint on', str(refused.exception))
        with self.assertRaises(twin.Unpainted) as refused:           # nor this PC's own hubs, where it has none
            twin.frames_of({'own': {'EF56-1': [0, 0, 0]}}, self.second)
        self.assertEqual(str(refused.exception), 'frame 0: this PC has no map of its own hubs to paint on: its config names no part `hubs`')

    def test_the_canvas_answers_from_the_painting_and_reads_nothing(self):
        told = twin.slave_maps(self.folder.name)[0]['map']
        frames = twin.frames_of({'frames': [{'this': {'fan-1': [0, 255, 0]}, 'second': {'AB12-2': [0, 0, 255]}}, {'second': {'AB12-3': [255, 0, 0]}}]}, self.second)
        with mock.patch('ledlab.fan_map.urlopen', side_effect=AssertionError('the canvas must not read')):
            canvas = twin.Canvas(('127.0.0.1', 0), frames, told, Path(self.folder.name) / 'layout.json')
            self.addCleanup(canvas.server_close)
            lighting = canvas.read_engine('/v1/lighting')
            self.assertEqual(list(lighting), list(LIGHTS))
            self.assertEqual(lighting['fan-1']['observed'], {'status': 'ok', 'rendered_colors': [[0, 255, 0]] * LIGHTS['fan-1']})
            self.assertEqual(lighting['keyboard']['observed']['rendered_colors'], [[0, 0, 0]] * LIGHTS['keyboard'])
            with self.assertRaises(OSError):
                canvas.read_engine('/v1/state')
            with self.assertRaises(OSError):
                canvas.push_frames(lambda *frame: True)
            event = canvas.stream_machines()['machines'][0]          # the slave as the page stands it, from its written map
            self.assertEqual(([device['name'] for device in event['devices']], event['live']), (['AB12-3', 'AB12-2', '34CD-13'], True))
            got = canvas.machine_lighting()['machines'][0]
            self.assertEqual((got['machine'], got['key']), ('1', event['key']))
            self.assertEqual(base64.b64decode(got['rgb']), bytes(3 * 18) + bytes([0, 0, 255]) * 8 + bytes(3 * 20))
            canvas.at = 1
            self.assertEqual(base64.b64decode(canvas.machine_lighting()['machines'][0]['rgb']), bytes([255, 0, 0]) * 18 + bytes(3 * 28))
            self.assertEqual(canvas.read_engine('/v1/lighting')['fan-1']['observed']['rendered_colors'], [[0, 0, 0]] * LIGHTS['fan-1'])

    def test_look_shows_each_frame_and_names_its_pictures(self):
        made, waits = [], []

        def run(command, **more):
            made.append(Shooter(command, **more))
            return made[-1]
        out = Path(self.folder.name) / 'pictures'
        with mock.patch('subprocess.run', return_value=mock.Mock(returncode=3)):         # the screen saver is not showing
            got = twin.look({'frames': [{'second': {'AB12-3': [255, 0, 0]}}, {}]}, out, ('desk', 'second'), folder=self.folder.name,
                            layout=Path(self.folder.name) / 'no-layout.json', wait=waits.append, run=run)
        (shooter,) = made
        self.assertEqual(shooter.asked, ['f000', 'f001'])
        self.assertEqual(got, [out / 'f000-desk.png', out / 'f000-second.png', out / 'f001-desk.png', out / 'f001-second.png'])
        self.assertEqual((shooter.command[0], Path(shooter.command[1]).name, shooter.command[3:], shooter.env['DRI_PRIME']),
                         ('node', 'twin_shot.mjs', [str(out), 'desk,second'], CARD))
        self.assertEqual((shooter.env['TWIN_PLAYWRIGHT'], shooter.env['TWIN_CHROMIUM']), ('/made/up/node_modules/playwright-core', '/made/up/chrome'))
        self.assertRegex(shooter.command[2], r'^http://127\.0\.0\.1:\d+$')
        self.assertAlmostEqual(sum(waits), 2 * twin.SETTLE)                # each frame stands SETTLE ...
        self.assertLessEqual(max(waits), 1.0)                              # ... the screen saver looked at each second
        with mock.patch('subprocess.run', return_value=mock.Mock(returncode=3)):
            with self.assertRaises(twin.Unpainted):
                twin.look({}, out, ('nowhere',), folder=self.folder.name)
            with self.assertRaises(twin.Unpainted) as lost:
                twin.look({}, out, folder=self.folder.name, layout=Path(self.folder.name) / 'no-layout.json', wait=waits.append,
                          run=lambda command, **more: Shooter(command, ready='failed', **more))
        self.assertIn('could not be drawn', str(lost.exception))

    def test_look_draws_nothing_where_no_display_card_is_found(self):
        out = Path(self.folder.name) / 'pictures'
        with mock.patch.object(twin, 'display_card', return_value=None), \
                mock.patch('subprocess.run', return_value=mock.Mock(returncode=3)):
            with self.assertRaises(twin.Unpainted) as refused:
                twin.look({}, out, folder=self.folder.name, layout=Path(self.folder.name) / 'no-layout.json',
                          wait=lambda seconds: None, run=lambda command, **more: self.fail('a shooter was started'))
        self.assertIn('no display card', str(refused.exception))
        self.assertFalse(out.exists())

    def test_look_draws_nothing_where_a_program_is_missing_and_says_the_command_that_puts_it_there(self):
        out = Path(self.folder.name) / 'pictures'
        for found in (programs(chromium=None), programs(playwright=None)):
            with mock.patch.object(twin, 'programs', return_value=found), mock.patch('subprocess.run', return_value=mock.Mock(returncode=3)):
                with self.assertRaises(twin.Unpainted) as refused:
                    twin.look({}, out, folder=self.folder.name, layout=Path(self.folder.name) / 'no-layout.json',
                              wait=lambda seconds: self.fail('nothing waits'), run=lambda command, **more: self.fail('a shooter was started'))
            self.assertEqual(str(refused.exception), 'the programs the pictures are drawn with are not all there, so nothing was drawn:\n'
                             + found.words())
            self.assertIn('python3 -m ledlab.pictures install', str(refused.exception))
        self.assertFalse(out.exists())

    def test_look_stops_when_the_screen_saver_comes_and_says_how_far_it_got(self):
        """While the page is drawn the screen saver is looked at about once a second, here as each
        frame stands and in the shooter (twin_shot.mjs) as it takes its pictures: when it shows, look()
        stops and says so, and nothing more is asked of the card."""
        out = Path(self.folder.name) / 'pictures'
        painting = {'frames': [{}, {}, {}]}
        layout = Path(self.folder.name) / 'no-layout.json'
        made, looks = [], []

        def run(command, **more):
            made.append(Shooter(command, **more))
            return made[-1]

        def systemctl(command, **more):                                    # it shows from the fifth look on
            looks.append(command)
            return mock.Mock(returncode=0 if len(looks) >= 5 else 3)
        with mock.patch('subprocess.run', side_effect=systemctl):          # the start's look, the first frame's three
            with self.assertRaises(twin.Unpainted) as stopped:
                twin.look(painting, out, ('desk',), folder=self.folder.name, layout=layout, wait=lambda seconds: None, run=run)
        self.assertEqual(made[0].asked, ['f000'])                          # the second frame was never asked for
        self.assertIn('the screen saver started, so drawing stopped with 1 of 3 frames done', str(stopped.exception))
        self.assertTrue(all(command[:4] == ['systemctl', '--user', 'is-active', '--quiet'] for command in looks))

        class LooksToo(Shooter):                                           # the shooter's own look finds it
            def write(self, line):
                self.asked.append(line.strip())
                self._lines.append('saver' if len(self.asked) == 2 else 'done')
        for shooter, done in ((LooksToo, 1), (lambda command, **more: Shooter(command, ready='saver', **more), 0)):
            made.clear()
            with mock.patch('subprocess.run', return_value=mock.Mock(returncode=3)):
                with self.assertRaises(twin.Unpainted) as stopped:
                    twin.look(painting, out, ('desk',), folder=self.folder.name, layout=layout, wait=lambda seconds: None,
                              run=lambda command, shooter=shooter, **more: made.append(shooter(command, **more)) or made[-1])
            self.assertIn(f'stopped with {done} of 3 frames done', str(stopped.exception))
            self.assertEqual(len(made[0].asked), done + 1 if done else 0)

    def test_the_command_says_why_a_painting_cannot_be_shown(self):
        said = []
        painting = Path(self.folder.name) / 'paint.json'
        painting.write_text('{"this": {"fan-99": [0, 0, 0]}}')
        with mock.patch.object(twin, 'slave_maps', return_value=[]), mock.patch('subprocess.run', return_value=mock.Mock(returncode=3)):
            self.assertEqual(twin.main(['look', str(painting), '--out', self.folder.name], say=said.append), 1)
        self.assertIn('no light called', said[0])
        self.assertEqual(twin.main(['look', str(Path(self.folder.name) / 'none.json'), '--out', self.folder.name], say=said.append), 1)
        out = io.StringIO()
        with mock.patch.object(twin, 'whole_map', return_value={'this': {}, 'slaves': []}):
            self.assertEqual(twin.main(['map'], say=out.write), 0)
        self.assertEqual(json.loads(out.getvalue()), {'this': {}, 'slaves': []})


# A PC whose own iCUE LINK hub the app drives (the part `hubs`), with a keyboard: what the
# keeper found on its hub (found.json, in the keeper's own words) and where the mapper's page
# put each (devices.json). EF56-6 was found and has no place yet.
OWN_FOUND = [('EF56-1', 'qx', 34), ('EF56-2', 'qx', 34), ('EF56-5', 'lx', 18), ('EF56-13', 'titan', 20), ('EF56-6', 'qx', 34)]
OWN_PLACED = {'EF56-1': ('front-1', 'out', 0), 'EF56-2': ('front-2', 'out', 90), 'EF56-5': ('rear-1', 'out', 135), 'EF56-13': ('cpu', 'out', 0)}


class OwnHubsTests(unittest.TestCase):
    """A PC whose own hubs the app drives: their map is read from the PC's own folder as the app
    makes it, printed as a slave's is, painted as `own`, and shown on that PC's own page."""

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = Path(scratch.name)
        self.enterContext(mock.patch('ledlab.fan_map.STATE_DIR', self.folder))
        self.enterContext(mock.patch.object(twin, 'display_card', return_value=CARD))
        self.enterContext(mock.patch.object(twin, 'programs', return_value=programs()))
        (self.folder / 'config.json').write_text(json.dumps({'parts': ['hubs', 'keyboard']}))
        machine.set_case('7000d', self.folder)
        for name, (place, facing, turn) in OWN_PLACED.items():
            machine.put(name, place, facing, turn, folder=self.folder)
        machine.say_air('EF56-1', 'intake', self.folder)
        devices = [{'name': name, 'channel': int(name[5:]), 'the hub says': 'made up', "the hub's number for it": 1, 'model': 0, 'kind': kind,
                    'lights': lights} for name, kind, lights in OWN_FOUND]
        (self.folder / 'found.json').write_text(json.dumps({'found at': '2026-01-02 03:04:05', 'hubs': [{'hub': 'EF56', 'devices': devices}]}))
        self.own = {name: lights for name, _, lights in OWN_FOUND}

    def test_the_map_is_the_one_the_app_makes_from_the_pc_s_own_folder(self):
        mine = twin.own_map(self.folder)
        self.assertEqual(mine['found at'], '2026-01-02 03:04:05')
        self.assertEqual(mine['map']['case'], '7000d')
        self.assertEqual((mine['map']['test'], mine['map']['test_device'], mine['map']['age']), ('', '', 0.0))
        self.assertEqual(mine['map']['devices'], [
            {'name': 'EF56-1', 'kind': 'qx', 'lights': 34, 'place': 'front-1', 'facing': 'out', 'turn': 0, 'layer': 'outer', 'air': 'intake'},
            {'name': 'EF56-2', 'kind': 'qx', 'lights': 34, 'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer', 'air': None},
            {'name': 'EF56-5', 'kind': 'lx', 'lights': 18, 'place': 'rear-1', 'facing': 'out', 'turn': 135, 'layer': 'outer', 'air': None},
            {'name': 'EF56-13', 'kind': 'titan', 'lights': 20, 'place': 'cpu', 'facing': 'out', 'turn': 0, 'layer': 'outer', 'air': None},
            {'name': 'EF56-6', 'kind': 'qx', 'lights': 34, 'place': None, 'facing': None, 'turn': None, 'layer': None, 'air': None}])
        whole = twin.whole_map(self.folder)
        self.assertEqual(whole['this'], {'lights': {'keyboard': LIGHTS['keyboard']}})     # this PC's own lights: no twelve fans
        own = whole['own']
        self.assertEqual((own['machine'], own['map'], own['found at']), ('own', mine['map'], '2026-01-02 03:04:05'))
        drawn = own['drawn']
        self.assertEqual(sorted(drawn['places']), sorted(kinds.CASES['7000d']))           # every place of its case
        self.assertEqual(sorted(drawn['devices']), ['EF56-1', 'EF56-13', 'EF56-2', 'EF56-5'])  # each placed device, every light with its place
        self.assertEqual(sum(len(ring) for ring in drawn['devices']['EF56-1']['rings']), 34)
        self.assertEqual(len(drawn['devices']['EF56-1']['rings'][0][0]), 3)
        self.assertEqual(whole['slaves'], [])

    def test_a_pc_without_hubs_or_whose_app_has_not_looked_has_no_map_and_says_why(self):
        (self.folder / 'found.json').write_text('{"hubs": 7}')
        self.assertEqual(twin.own_map(self.folder), {'found at': None, 'map': None,
                                                     'why': "the app's record of what is on its hubs cannot be read (TypeError)"})
        (self.folder / 'found.json').unlink()
        mine = twin.own_map(self.folder)
        self.assertIsNone(mine['map'])
        self.assertTrue(mine['why'].startswith('the app has not written down what is on its hubs yet (found.json)'), mine['why'])
        self.assertEqual(twin.whole_map(self.folder)['own']['why'], mine['why'])
        with self.assertRaises(twin.Unpainted) as refused:
            twin.look({'own': {'EF56-1': [1, 2, 3]}}, self.folder / 'pictures', folder=self.folder, run=lambda *a, **k: self.fail('drawn'))
        self.assertEqual(str(refused.exception), 'frame 0: this PC has no map of its own hubs to paint on: ' + mine['why'])
        (self.folder / 'config.json').write_text(json.dumps({'parts': ['keyboard']}))
        self.assertIsNone(twin.own_map(self.folder))
        self.assertIsNone(twin.whole_map(self.folder)['own'])

    def test_a_painting_names_the_own_hubs_devices_and_this_pc_s_own_lights(self):
        frames = twin.frames_of({'this': {'keyboard': [0, 0, 9]}, 'own': {'EF56-13': [255, 255, 255], 'EF56-6': [[1, 2, 3]] * 34}}, None, self.own,
                                {'keyboard': LIGHTS['keyboard']})
        self.assertEqual(frames, [{'this': {'keyboard': [[0, 0, 9]] * LIGHTS['keyboard']}, 'second': {},
                                   'own': {'EF56-13': [[255, 255, 255]] * 20, 'EF56-6': [[1, 2, 3]] * 34}}])
        for bad, why in (({'own': {'EF56-9': [0, 0, 0]}}, "this PC's own hubs have no device called 'EF56-9' (they have: EF56-1, EF56-2, EF56-5"),
                         ({'own': {'EF56-5': [[0, 0, 0]] * 34}}, 'or 18 of them'),
                         ({'own': ['EF56-5']}, '"own" name lights'),
                         ({'this': {'fan-1': [0, 0, 0]}}, "this PC has no light called 'fan-1' (it has: keyboard)")):
            with self.subTest(bad=bad), self.assertRaises(twin.Unpainted) as refused:
                twin.frames_of(bad, None, self.own, {'keyboard': LIGHTS['keyboard']})
            self.assertIn(why, str(refused.exception))

    def test_the_canvas_stands_this_pc_and_lights_its_own_hubs_as_painted(self):
        mine = twin.own_map(self.folder)['map']
        pc = twin.pc_of(self.folder)
        self.assertEqual(pc, {'parts': ['keyboard', 'hubs'], 'drawn': [], 'second': False})
        frames = twin.frames_of({'own': {'EF56-2': [0, 255, 0], 'EF56-6': [9, 9, 9]}}, None, self.own, {'keyboard': LIGHTS['keyboard']})
        with mock.patch('ledlab.fan_map.urlopen', side_effect=AssertionError('the canvas must not read')):
            canvas = twin.Canvas(('127.0.0.1', 0), frames, None, self.folder / 'layout.json', own=mine, pc=pc, lights={'keyboard': LIGHTS['keyboard']})
            self.addCleanup(canvas.server_close)
            self.assertEqual(canvas.desk(), {'parts': ['keyboard', 'hubs'], 'draws': ['own-pc', 'keyboard']})     # the page draws this PC
            self.assertEqual(list(canvas.read_engine('/v1/lighting')), ['keyboard'])
            self.assertEqual(canvas.read_engine('/v1/own')['own']['follows'], 'own')
            event = canvas.stream_machines()
            self.assertEqual(event['machines'], [])
            own = event['own']
            self.assertEqual(([device['name'] for device in own['devices']], own['case'], own['mapped']),
                             (['EF56-1', 'EF56-2', 'EF56-5', 'EF56-13', 'EF56-6'], '7000d', True))
            self.assertIsNone(own['devices'][-1]['at'])                  # found and lit, drawn nowhere: no place yet
            (lit,) = canvas.machine_lighting()['machines']
            self.assertEqual((lit['machine'], lit['key']), ('own', own['key']))
            self.assertEqual(base64.b64decode(lit['rgb']), bytes(3 * 34) + bytes([0, 255, 0]) * 34 + bytes(3 * 38) + bytes([9, 9, 9]) * 34)

    def test_look_shows_this_pc_s_own_tabs_and_refuses_one_it_has_not(self):
        made, out = [], self.folder / 'pictures'

        def run(command, **more):
            made.append(Shooter(command, ready='ready pc,front,back,desk,keyboard', **more))
            return made[-1]
        with mock.patch('subprocess.run', return_value=mock.Mock(returncode=3)):
            got = twin.look({'own': {'EF56-1': [255, 0, 0]}}, out, folder=self.folder, wait=lambda seconds: None, run=run)
            self.assertEqual(got, [out / 'f000-pc.png', out / 'f000-desk.png'])          # this PC's own case and the desk
            self.assertEqual(made[0].command[4], 'pc,desk')
            with self.assertRaises(twin.Unpainted) as refused:
                twin.look({}, out, ('desk', 'second'), folder=self.folder, wait=lambda seconds: None, run=run)
        self.assertEqual(str(refused.exception), 'the page has no tab for second on this PC (its tabs: pc, front, back, desk, keyboard)')
        self.assertEqual(made[1].asked, [])                                  # nothing was drawn


if __name__ == '__main__':
    unittest.main()
