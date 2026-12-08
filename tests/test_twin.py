"""The designer's canvas (tools/twin.py): the map as the code holds it, and a painting shown
on the viewer with nothing behind it. No browser, app, hub or slave: the pictures' taker is
a made-up one here."""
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

from ledlab import beatlink, leading, pair      # noqa: E402
from ledlab.state import LIGHTS      # noqa: E402

TOLD = {'case': '7000d', 'devices': [('AB12-3', 'lx', 18, 'front-2', 'out', 90, 'outer', 'intake'), ('AB12-2', 'rx', 8, 'top-1', 'in', 45, 'outer', 'exhaust'),
                                     ('34CD-13', 'titan', 20, 'cpu', 'out', 342, 'outer', None), ('34CD-25', 'other', 0, None, None, None, None, None)]}
CARD = 'pci-0000_0a_00_0'       # a made-up display card, as DRI_PRIME names one (twin.display_card)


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
        self.assertEqual((frames[0]['second'], frames[1]), ({'AB12-2': [[1, 2, 3]] * 8}, {'this': {}, 'second': {}}))
        self.assertEqual(twin.frames_of({'second': {'AB12-3': [9, 9, 9]}}, self.second), [{'this': {}, 'second': {'AB12-3': [[9, 9, 9]] * 18}}])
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


if __name__ == '__main__':
    unittest.main()
