"""The designer's canvas (tools/twin.py): a painting shown on the viewer with nothing behind it,
and its pictures taken. The canvas answers from the painting and reads nothing; nothing is
drawn but on the display card, and drawing stops when the screen saver comes. No browser,
app, hub or slave: the pictures' taker, and where it would find the programs it draws with,
are made up here (orchestratorgb/pc/pictures.py's folder for them)."""
import base64
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import twin      # noqa: E402

from orchestratorgb.link import beatlink, leading, pair
from orchestratorgb.pc import pictures      # noqa: E402
from orchestratorgb.engine.state import LIGHTS      # noqa: E402

# A slave's map as this PC keeps it (leading.keep_map), made up: three fans placed in the plain box, and a power
# supply, which has no place.
TOLD = {'case': 'plain', 'devices': [('AB12-3', 'qx', 34, 'top-2', 'out', 180, 'outer', 'exhaust'), ('AB12-2', 'lx', 18, 'front-4', 'in', 0, 'outer', 'intake'),
                                     ('34CD-13', 'qx', 34, 'rear-1', 'out', 270, 'outer', 'exhaust'), ('34CD-25', 'other', 0, None, None, None, None, None)]}
CARD = 'pci-0000_0a_00_0'       # a made-up display card, as DRI_PRIME names one (twin.display_card)


def programs(playwright='/made/up/node_modules/playwright-core', chromium='/made/up/chrome'):
    """What orchestratorgb/pc/pictures.py says of a made-up PC's folder for the two programs: each where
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
        self.enterContext(mock.patch('orchestratorgb.page.fan_map.STATE_DIR', Path(self.folder.name)))
        # the card the pictures are drawn on is found in this PC's /sys when the tool runs: here it is made up
        self.enterContext(mock.patch.object(twin, 'display_card', return_value=CARD))
        # and so are the programs they are drawn with (orchestratorgb/pc/pictures.py)
        self.enterContext(mock.patch.object(twin, 'programs', return_value=programs()))
        self.key_file = pair.player_key_file('127.0.0.1', self.folder.name)
        pair.keep(self.key_file, beatlink.new_key(), '127.0.0.1')
        leading.keep_map('127.0.0.1', TOLD, self.folder.name, wall=lambda: 1000.0)
        self.second = {name: lights for name, _, lights, *_ in TOLD['devices']}

    def test_the_canvas_answers_from_the_painting_and_reads_nothing(self):
        told = twin.slave_maps(self.folder.name)[0]['map']
        frames = twin.frames_of({'frames': [{'this': {'fan-1': [0, 255, 0]}, 'second': {'AB12-2': [0, 0, 255]}}, {'second': {'AB12-3': [255, 0, 0]}}]}, self.second)
        with mock.patch('orchestratorgb.page.fan_map.urlopen', side_effect=AssertionError('the canvas must not read')):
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
            self.assertEqual(base64.b64decode(got['rgb']), bytes(3 * 34) + bytes([0, 0, 255]) * 18 + bytes(3 * 34))
            canvas.at = 1
            self.assertEqual(base64.b64decode(canvas.machine_lighting()['machines'][0]['rgb']), bytes([255, 0, 0]) * 34 + bytes(3 * 52))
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


# A PC whose own iCUE LINK hub the app drives (the part `hubs`), with a keyboard: what the
# keeper found on its hub (found.json, in the keeper's own words) and where the mapper's page
# put each (devices.json). EF56-6 was found and has no place yet.
OWN_FOUND = [('EF56-1', 'qx', 34), ('EF56-2', 'qx', 34), ('EF56-5', 'lx', 18), ('EF56-13', 'titan', 20), ('EF56-6', 'qx', 34)]
OWN_PLACED = {'EF56-1': ('front-1', 'out', 0), 'EF56-2': ('front-2', 'out', 90), 'EF56-5': ('rear-1', 'out', 135), 'EF56-13': ('cpu', 'out', 0)}


if __name__ == '__main__':
    unittest.main()
