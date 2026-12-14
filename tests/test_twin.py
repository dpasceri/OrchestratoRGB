"""The designer's canvas (tools/twin.py): a painting shown on the viewer with nothing behind it,
and its pictures taken; and the map, with where the 3D page draws each light read off the page
itself. The canvas answers from the painting and reads nothing; nothing is drawn but on the
display card, and drawing stops when the screen saver comes. Any PC is described as itself, from
its own config and build, whatever it has; the PC that has every part and every drawing only when
it is asked for by name. No browser, app, hub or slave: the pictures' taker and the page it asks,
and where it would find the programs it draws with, are made up here
(orchestratorgb/pc/pictures.py's folder for them)."""
import base64
import http.client
import io
import json
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest import mock
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import twin      # noqa: E402

from orchestratorgb.link import beatlink, leading, pair
from orchestratorgb.page import drawings, fan_map      # noqa: E402
from orchestratorgb.pc import pictures      # noqa: E402
from orchestratorgb.devices import parts      # noqa: E402
from orchestratorgb.engine.state import LIGHTS      # noqa: E402

# A slave's map as this PC keeps it (leading.keep_map), made up: three fans placed in the plain box, and a power
# supply, which has no place.
TOLD = {'case': 'plain', 'devices': [('AB12-3', 'qx', 34, 'top-2', 'out', 180, 'outer', 'exhaust'), ('AB12-2', 'lx', 18, 'front-4', 'in', 0, 'outer', 'intake'),
                                     ('34CD-13', 'qx', 34, 'rear-1', 'out', 270, 'outer', 'exhaust'), ('34CD-25', 'other', 0, None, None, None, None, None)]}
CARD = 'pci-0000_0a_00_0'       # a made-up display card, as DRI_PRIME names one (twin.display_card)
FANS_LAID = 'fans as the themes paint on them (linkmap.py: x from the front 0 to the rear 1, y from the top 0 to the bottom 1)'


def told_the_page(origin):
    """What the canvas at `origin` tells a page, asked as the page asks it: (the `desk` of GET
    /api/topology, what the page builds; {light: its colours} of GET /api/lighting, the lights
    it lists, in their order)."""
    address = urlsplit(origin)
    connection = http.client.HTTPConnection(address.hostname, address.port, timeout=5)
    try:
        connection.request('GET', '/api/topology')
        desk = json.loads(connection.getresponse().read())['desk']
        connection.request('GET', '/api/lighting')
        lighting = json.loads(connection.getresponse().read())
    finally:
        connection.close()
    return desk, {device['id']: lighting['devices'][device['id']]['colors'] for device in lighting['layout']['devices']}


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


class Reads(Shooter):
    """A Shooter that, as it starts, also asks the canvas what the page would be told
    (told_the_page): `desk`, what the page builds, and `colours`, the lights it lists."""

    def __init__(self, command, **more):
        super().__init__(command, **more)
        self.desk, self.colours = told_the_page(command[2])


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
            # told of no PC: the canvas of the PC that has every part and every drawing, with every light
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


class Asked(Shooter):
    """What tools/twin_shot.mjs is to `map`: it says ready, then what the page said of its lights when
    asked for them ("places" and the page's word), or whatever a test hands it."""

    def __init__(self, command, said='', **more):
        super().__init__(command, **more)
        self.said, self.killed = said, False

    def write(self, line):
        self.asked.append(line.strip())
        self._lines.append(self.said)

    def kill(self):
        self.killed = True


class AskedToo(Asked):
    """An Asked that, as it starts, also asks the canvas what the page would be told (told_the_page)."""

    def __init__(self, command, **more):
        super().__init__(command, **more)
        self.desk, self.colours = told_the_page(command[2])


# The page's word, made up (case-view.js, window.__case): the mouse's four lights, the strip's first two (the first seen twice,
# the second nowhere), a fan of the twelve where the page stands it, and the slave's case turned a quarter round to the left
# and moved: a point [x, y, z] of the case's own is then at [100 + z, y, 200 - x]. And three screens: a monitor's picture
# as three points along its top and three along its bottom, one deck key's, and the round one on the slave's cooler.
QUARTER = [0, 0, -1, 0, 0, 1, 0, 0, 1, 0, 0, 0, 100, 0, 200, 1]
MONITOR = {'grid': [[[-900, 500, 1200], [-950, 500, 800], [-900, 500, 400]], [[-900, 200, 1200], [-950, 200, 800], [-900, 200, 400]]],
           'round': False, 'pixels': [5120, 2160]}
DECK_KEY = {'grid': [[[-690, 28, 664], [-690, 28, 647]], [[-673, 28, 664], [-673, 28, 647]]], 'round': False, 'pixels': None}
COOLER = {'grid': [[[-996, 417, 1776], [-1033, 417, 1737]], [[-996, 364, 1776], [-1033, 364, 1737]]], 'round': True, 'pixels': [480, 480]}
WORD = {'layout': True, 'lights': {'mouse': [[[1, 2, 3], [4, 5, 6]], [[7, 8, 9]], [[10, 11, 12]], [[13, 14, 15]]],
                                   'case-strip': [[[277.2, 63.6, -92.9], [278.8, 53.6, 67.6]], []]},
        'fans': {'fan-1': [-261, 392, 45]}, 'cases': {'second': QUARTER},
        'screens': {'monitor': MONITOR, 'deck-key-0': DECK_KEY, 'second-cooler': COOLER}}
# The made-up PC whose page that word is, by its config's parts: the twelve fans, the mouse and the strip, and the board's
# own three lights, which the page lists and does not draw.
WORD_PC = ['twelve-fans', 'nightsword-rgb', 'it8297-strip', 'x570-aorus-xtreme']


class MapPageTests(unittest.TestCase):
    """`map` with where the 3D page draws each light beside the rest: read off the page as it runs,
    the canvas stood up as `look` stands it with nothing lit, and the page asked once it holds
    still (made up here: tools/twin_shot.mjs and the page are `Asked`). Where it cannot be read,
    the rest stands and one line says why, and nothing is started that need not be. The PC is
    WORD_PC, as its config says it, and leads a slave."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.enterContext(mock.patch('orchestratorgb.page.fan_map.STATE_DIR', Path(self.folder.name)))
        self.enterContext(mock.patch.object(twin, 'display_card', return_value=CARD))
        self.enterContext(mock.patch.object(twin, 'programs', return_value=programs()))
        self.saver = self.enterContext(mock.patch('subprocess.run', return_value=mock.Mock(returncode=3)))    # the screen saver is not showing
        self.enterContext(mock.patch('orchestratorgb.page.fan_map.urlopen', side_effect=AssertionError('the canvas must not read')))
        (Path(self.folder.name) / 'config.json').write_text(json.dumps({'parts': WORD_PC}))
        pair.keep(pair.player_key_file('127.0.0.1', self.folder.name), beatlink.new_key(), '127.0.0.1')
        leading.keep_map('127.0.0.1', TOLD, self.folder.name, wall=lambda: 1000.0)
        self.layout = Path(self.folder.name) / 'no-layout.json'
        self.made = []

    def mapped(self, said=None, kind=Asked, **more):
        def run(command, **given):
            self.made.append(kind(command, said='places ' + json.dumps(WORD) if said is None else said, **more, **given))
            return self.made[-1]
        return twin.whole_map(self.folder.name, self.layout, page=True, run=run)

    def test_the_map_has_where_the_page_draws_each_light_in_the_page_s_own_frame(self):
        whole = self.mapped(kind=AskedToo)
        (shooter,) = self.made
        lights = parts.lights(WORD_PC)
        self.assertEqual(whole['this']['lights'], lights)                   # this PC's lights, as its config names its parts
        self.assertIn(FANS_LAID, whole['this'])                             # and, as it has them, the twelve fans as the themes paint on them
        # the page stood as this PC: what its parts bring (no build here: the sample's, which names nothing) and the other PC
        self.assertEqual(shooter.desk, {'parts': WORD_PC, 'draws': ['frame-5000d', 'mouse', 'second-pc']})
        self.assertEqual({name: len(colours) for name, colours in shooter.colours.items()}, lights)
        self.assertEqual(shooter.asked, ['places'])                         # asked once it stood, and for nothing else
        self.assertEqual((shooter.command[0], Path(shooter.command[1]).name, shooter.command[4], shooter.env['DRI_PRIME']),
                         ('node', 'twin_shot.mjs', '', CARD))               # no view: no picture is taken
        self.assertRegex(shooter.command[2], r'^http://127\.0\.0\.1:\d+$')
        self.assertEqual((shooter.env['TWIN_PLAYWRIGHT'], shooter.env['TWIN_CHROMIUM']), ('/made/up/node_modules/playwright-core', '/made/up/chrome'))
        self.assertFalse(shooter.killed)
        page = whole.pop(twin.PAGE)
        self.assertEqual(whole, twin.whole_map(self.folder.name, self.layout))      # the rest is what it was, with no page asked
        for words in ('millimetres', 'the middle of the floor under the case', '+x toward', '+y up', '+z toward its glass'):
            self.assertIn(words, page['frame'])
        self.assertEqual(page['this'], WORD['lights'])                      # this PC's lights the page draws, each as it said
        # every other light of this PC is listed with why, but a fan of the twelve: where the page stands its middle is
        # under FANS, and where its lights sit round it is the engine's answer, linkmap.py's (beside `this`)
        self.assertEqual(page["this PC's lights it does not draw"],
                         {name: twin.NOT_DRAWN for name in lights if name not in WORD['lights'] and name not in WORD['fans']})
        self.assertIn('board', page["this PC's lights it does not draw"])
        self.assertEqual(page[twin.FANS], {'fan-1': [-261, 392, 45]})
        self.assertIn('linkmap.py', twin.FANS)
        self.assertIsNone(page['own'])
        (slave,) = page['slaves']
        self.assertEqual((slave['machine'], slave['case']), ('1', {'at': [100.0, 0.0, 200.0], 'turned': 90.0}))
        drawn = whole['slaves'][0]['drawn']['devices']
        self.assertEqual(sorted(slave['devices']), sorted(drawn))           # each placed device of the slave's own map ...
        for name, device in drawn.items():                                  # ... every light of it moved into the page's frame
            for ring, moved in zip(device['rings'], slave['devices'][name]['rings'], strict=True):
                for (x, y, z), there in zip(ring, moved, strict=True):
                    self.assertEqual(there, [round(100 + z, 1), round(y, 1), round(200 - x, 1)])
        # each screen the page shows a picture on, as it said it: this PC's by their names, the slave's cooler's as its own
        self.assertEqual(page['screens'], {'what': twin.SCREENS, 'this': {'monitor': MONITOR, 'deck-key-0': DECK_KEY}, 'second': {'cooler': COOLER}})
        for words in ('top row', 'from the left to the right', 'upright', 'round', 'pixels', 'monitor', 'deck-screen', 'deck-key-11', 'cooler'):
            self.assertIn(words, twin.SCREENS)
        self.assertNotIn('\n', json.dumps(page))

    def test_where_the_page_cannot_be_read_the_rest_stands_and_one_line_says_why(self):
        rest = twin.whole_map(self.folder.name, self.layout)
        refusals = ((programs(chromium=None), CARD, 3, 'python3 -m orchestratorgb.pc.pictures install puts them there'),
                    (programs(), None, 3, 'no display card'), (programs(), CARD, 0, 'the screen saver shows'))
        for found, card, saver, why in refusals:
            with self.subTest(why=why), mock.patch.object(twin, 'programs', return_value=found), \
                    mock.patch.object(twin, 'display_card', return_value=card), mock.patch('subprocess.run', return_value=mock.Mock(returncode=saver)):
                whole = self.mapped()
                self.assertEqual(self.made, [])                             # nothing was started
                said = whole.pop(twin.PAGE)
                self.assertIn(why, said)
                self.assertTrue(said.startswith('not read: ') and '\n' not in said, said)
                self.assertEqual(whole, rest)
        answers = (('failed', None, 'could not be stood up'), ('ready desk', 'saver', 'the screen saver started'),
                   ('ready desk', 'places none', 'did not say where its lights are'), ('ready desk', 'places {"layout": true}', 'not one this tool reads'),
                   ('ready desk', 'places ' + json.dumps({**WORD, 'cases': {'second': [1, 2]}}), 'not one this tool reads'),
                   # a page that says nothing of its screens, a screen of one row, rows of two lengths, a point that is none,
                   # a name the page has no screen by, a size that is none
                   ('ready desk', 'places ' + json.dumps({k: v for k, v in WORD.items() if k != 'screens'}), 'not one this tool reads'),
                   *(('ready desk', 'places ' + json.dumps({**WORD, 'screens': screens}), 'not one this tool reads') for screens in (
                       {'monitor': {**MONITOR, 'grid': MONITOR['grid'][:1]}}, {'monitor': {**MONITOR, 'grid': [MONITOR['grid'][0], MONITOR['grid'][1][:2]]}},
                       {'monitor': {**MONITOR, 'grid': [[[1, 2], [3, 4, 5]], [[1, 2, 3], [4, 5, 6]]]}}, {'window': DECK_KEY},
                       {'second-cooler': {**COOLER, 'pixels': [480, 0]}}, {'second-cooler': {**COOLER, 'round': 1}},
                       # a screen that says more than a screen has, and a row of one point
                       {'monitor': {**MONITOR, 'name': 'monitor'}}, {'monitor': {**MONITOR, 'grid': [[[1, 2, 3]], [[4, 5, 6]]]}})))
        for ready, said, why in answers:
            with self.subTest(why=why):
                self.made.clear()
                whole = self.mapped(said=said, ready=ready)
                self.assertEqual(len(self.made), 1)
                self.assertEqual(self.made[0].asked, [] if said is None else ['places'])
                said = whole.pop(twin.PAGE)
                self.assertIn(why, said)
                self.assertTrue(said.startswith('not read: ') and '\n' not in said, said)
                self.assertEqual(whole, rest)
        # a browser that cannot be started, and a canvas whose port is taken
        def missing(command, **given):
            raise FileNotFoundError(2, 'No such file or directory')
        said = twin.whole_map(self.folder.name, self.layout, page=True, run=missing)[twin.PAGE]
        self.assertEqual(said, "not read: the page's browser could not be started or asked (No such file or directory)")
        with socket.socket() as taken:
            taken.bind(('127.0.0.1', 0))
            taken.listen()
            port = taken.getsockname()[1]
            said = twin.whole_map(self.folder.name, self.layout, page=True, port=port, run=lambda command, **given: self.fail('a browser was started'))[twin.PAGE]
        self.assertTrue(said.startswith(f'not read: the canvas the page stands on could not be stood up on port {port} ('), said)

    def test_the_map_command_asks_the_page(self):
        out = io.StringIO()
        with mock.patch.object(twin, 'whole_map', return_value={'this': {}, twin.PAGE: 'not read: made up'}) as asked:
            self.assertEqual(twin.main(['map', '--port', '27699'], say=out.write), 0)
            self.assertEqual(twin.main(['map', '--every-part'], say=io.StringIO().write), 0)
        self.assertEqual(asked.call_args_list, [mock.call(page=True, port=27699, every=False),         # this PC, as itself
                                                mock.call(page=True, port=0, every=True)])           # the other only by name
        self.assertEqual(json.loads(out.getvalue()), {'this': {}, twin.PAGE: 'not read: made up'})


# A PC on which nothing is mapped, by its config's parts: a light strip on the board's header and a keyboard, so that its
# page draws the keyboard and has no FRAME 5000D for the strip to show on; its build names the monitor.
ITSELF = ['it8297-strip', 'galleon-100-sd']
ITS_WORD = {'layout': True, 'lights': {'keyboard': [[[-400.0, 760.0, 300.0]], []]}, 'fans': {}, 'cases': {},
            'screens': {'deck-screen': DECK_KEY}}        # (the page draws the keyboard, and so the deck's glass on it)


class ItselfTests(unittest.TestCase):
    """Any PC is described as itself, from its own config and build, whatever it has and however
    its devices are plugged in: its own lights, a page that stands what its parts bring and its
    build names, the views that page has, and where nothing of it is mapped yet, words that say
    so. The PC that has every part and every drawing is there only when asked for by name."""

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = Path(scratch.name)
        self.enterContext(mock.patch('orchestratorgb.page.fan_map.STATE_DIR', self.folder))
        self.enterContext(mock.patch.object(twin, 'display_card', return_value=CARD))
        self.enterContext(mock.patch.object(twin, 'programs', return_value=programs()))
        self.enterContext(mock.patch('subprocess.run', return_value=mock.Mock(returncode=3)))       # the screen saver is not showing
        self.enterContext(mock.patch('orchestratorgb.page.fan_map.urlopen', side_effect=AssertionError('the canvas must not read')))
        (self.folder / 'config.json').write_text(json.dumps({'parts': ITSELF}))
        (self.folder / 'build.json').write_text(json.dumps({'drawn': ['monitor']}))
        self.layout, self.out, self.made = self.folder / 'no-layout.json', self.folder / 'pictures', []

    def run_shooter(self, kind=Reads, **more):
        def run(command, **given):
            self.made.append(kind(command, **more, **given))
            return self.made[-1]
        return run

    def look(self, painting, **more):
        return twin.look(painting, self.out, folder=self.folder, layout=self.layout, wait=lambda seconds: None, **more)

    def lead_a_slave(self):
        pair.keep(pair.player_key_file('127.0.0.1', self.folder), beatlink.new_key(), '127.0.0.1')
        leading.keep_map('127.0.0.1', TOLD, self.folder, wall=lambda: 1000.0)

    def test_the_towers_are_painted_where_the_config_names_their_part(self):
        from orchestratorgb.map.lighting_layout import describe
        self.assertNotIn('light-towers', twin.lights_of(twin.pc_of(self.folder)))      # a PC whose config does not name the kit
        (self.folder / 'config.json').write_text(json.dumps({'parts': [*ITSELF, 'lt100-starter-kit']}))
        self.assertEqual(twin.lights_of(twin.pc_of(self.folder))['light-towers'], 54)
        self.assertEqual([(z['start'], z['count']) for z in describe('light-towers', 54)['zones']],
                         [(0, 1), (1, 26), (27, 1), (28, 26)])
        self.look({'this': {'light-towers': [20, 30, 40]}}, run=self.run_shooter())
        self.assertEqual(self.made[0].colours['light-towers'], [[20, 30, 40]] * 54)

    def test_the_map_is_this_pc_s_own(self):
        own = {'machine': 'own', 'found at': None, 'map': None, 'drawn': None, 'why': twin.UNMAPPED}
        whole = twin.whole_map(self.folder, self.layout)
        self.assertEqual(whole['this'], {'lights': {'keyboard': LIGHTS['keyboard'], 'case-strip': LIGHTS['case-strip']}})   # no twelve fans
        self.assertEqual(whole['own'], own)                                 # nothing mapped yet, and it says so
        self.assertTrue(twin.UNMAPPED.startswith('nothing of this PC is on a map of its own'))
        for part in ('icue-link-hub', 'it8297-fans'):                      # whatever brings devices onto one, by name
            self.assertIn(f'`{part}`', twin.UNMAPPED)
        self.assertEqual(whole['slaves'], [])
        # where the page draws its lights, read off the page stood as this PC
        whole = twin.whole_map(self.folder, self.layout, page=True, run=self.run_shooter(AskedToo, said='places ' + json.dumps(ITS_WORD)))
        (shooter,) = self.made
        self.assertEqual(shooter.desk, {'parts': ['galleon-100-sd', 'it8297-strip'], 'draws': ['keyboard', 'monitor']})
        self.assertEqual(list(shooter.colours), ['keyboard', 'case-strip'])
        page = whole.pop(twin.PAGE)
        self.assertEqual(whole['own'], own)
        self.assertEqual(page['this'], ITS_WORD['lights'])
        self.assertEqual(page["this PC's lights it does not draw"], {'case-strip': twin.NOT_DRAWN})    # no FRAME 5000D to show it on
        self.assertNotIn(twin.FANS, page)
        self.assertIsNone(page['own'])
        self.assertEqual((page['screens']['this'], page['screens']['second']), ({'deck-screen': DECK_KEY}, {}))    # its own, and no other PC's

    def test_look_shows_this_pc_itself(self):
        run = self.run_shooter(ready='ready desk,screen,keyboard')
        got = self.look({'this': {'keyboard': [0, 0, 255], 'case-strip': [[255, 0, 0]] * LIGHTS['case-strip']}}, run=run)
        (shooter,) = self.made
        self.assertEqual(got, [self.out / 'f000-desk.png'])                 # of pc, desk and second, the one it has a tab for
        self.assertEqual(shooter.command[4], 'desk')
        self.assertEqual(shooter.desk, {'parts': ['galleon-100-sd', 'it8297-strip'], 'draws': ['keyboard', 'monitor']})
        self.assertEqual(shooter.colours, {'keyboard': [[0, 0, 255]] * LIGHTS['keyboard'], 'case-strip': [[255, 0, 0]] * LIGHTS['case-strip']})
        # what it has not is refused, in words: a light of a part its config does not name, and a map nothing is in yet
        for painting, why in (({'this': {'fan-1': [1, 2, 3]}}, "frame 0: this PC has no light called 'fan-1' (it has: keyboard, case-strip)"),
                              ({'own': {'EF56-1': [1, 2, 3]}}, 'frame 0: this PC has no map of its own to paint on: ' + twin.UNMAPPED)):
            with self.subTest(why=why), self.assertRaises(twin.Unpainted) as refused:
                self.look(painting, run=lambda command, **given: self.fail('a shooter was started'))
            self.assertEqual(str(refused.exception), why)
        self.lead_a_slave()                                                 # and where it leads a slave, its view too
        self.made.clear()
        self.look({'second': {'AB12-3': [0, 255, 0]}}, run=self.run_shooter())
        self.assertEqual(self.made[0].command[4], 'desk,second')
        self.assertEqual(self.made[0].desk['draws'], ['keyboard', 'monitor', 'second-pc'])

    def test_a_pc_whose_page_draws_nothing_says_so(self):
        (self.folder / 'config.json').write_text(json.dumps({'parts': ['it8297-strip']}))
        (self.folder / 'build.json').unlink()
        self.assertEqual(twin.whole_map(self.folder, self.layout)['this'], {'lights': {'case-strip': LIGHTS['case-strip']}})
        for views in (None, ('desk',)):
            with self.subTest(views=views), self.assertRaises(twin.Unpainted) as refused:
                self.look({'this': {'case-strip': [9, 9, 9]}}, views=views, run=lambda command, **given: self.fail('a shooter was started'))
            self.assertEqual(str(refused.exception), twin.NOTHING_DRAWN)
        self.assertFalse(self.out.exists())
        (self.folder / 'config.json').unlink()                              # no config at all: no light
        self.assertEqual(twin.whole_map(self.folder, self.layout)['this'], {'lights': {}})

    def test_the_pc_that_has_every_part_and_every_drawing_only_when_asked_for(self):
        whole = twin.whole_map(self.folder, self.layout, every=True)
        self.assertEqual(whole['this']['lights'], LIGHTS)                        # the towers' light among them, once
        self.assertIn(FANS_LAID, whole['this'])
        self.assertIsNone(whole['own'])                                     # nobody's: no map of its own
        got = self.look({'this': {'fan-1': [0, 255, 0]}}, every=True, run=self.run_shooter())
        self.assertEqual(got, [self.out / 'f000-pc.png', self.out / 'f000-desk.png', self.out / 'f000-second.png'])
        (shooter,) = self.made
        self.assertEqual(shooter.desk, {'parts': list(parts.NAMES), 'draws': list(drawings.PAGE)})
        self.assertEqual(list(shooter.colours), [*LIGHTS])
        self.assertEqual(fan_map.desk_of(None), shooter.desk)
        with self.assertRaises(twin.Unpainted) as refused:
            self.look({'own': {'EF56-1': [1, 2, 3]}}, every=True, run=lambda command, **given: self.fail('a shooter was started'))
        self.assertEqual(str(refused.exception), 'frame 0: this PC has no map of its own to paint on: ' + twin.NO_OWN_EVERY)
        painting = self.folder / 'paint.json'
        painting.write_text('{}')
        with mock.patch.object(twin, 'look', return_value=[]) as looked:
            for more, every in (((), False), (('--every-part',), True)):
                self.assertEqual(twin.main(['look', str(painting), '--out', str(self.out), *more], say=lambda line: None), 0)
                self.assertEqual(looked.call_args.kwargs['every'], every)


# A PC whose own iCUE LINK hub the app drives (the part `icue-link-hub`), with a keyboard: what the
# keeper found on its hub (found.json, in the keeper's own words) and where the mapper's page
# put each (devices.json). EF56-6 was found and has no place yet.
OWN_FOUND = [('EF56-1', 'qx', 34), ('EF56-2', 'qx', 34), ('EF56-5', 'lx', 18), ('EF56-13', 'titan', 20), ('EF56-6', 'qx', 34)]
OWN_PLACED = {'EF56-1': ('front-1', 'out', 0), 'EF56-2': ('front-2', 'out', 90), 'EF56-5': ('rear-1', 'out', 135), 'EF56-13': ('cpu', 'out', 0)}


if __name__ == '__main__':
    unittest.main()
