"""tools/verify/regress.py, the differential test: two outputs that differ, on streams made
up here, are never called the same, and what a side may touch, by its guard's rules and by
the guard armed in a real side (a Python run on a made-up tree of a few lights). The whole
run is a command, never a test."""
from array import array
import importlib.util
import os
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / 'tools' / 'verify' / 'regress.py'
_spec = importlib.util.spec_from_file_location('verify_regress', TOOL)
regress = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(regress)

DONE = ('done', {'seconds': 0.1, 'refused': []})


class SampleTests(unittest.TestCase):
    def test_a_tree_is_only_given_drawings_it_knows(self):
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / 'orchestratorgb' / 'pc'
            page.mkdir(parents=True)
            (page.parent / '__init__.py').touch()
            (page / 'build.py').write_text("PARTS = ('drawn',)\nDRAWINGS = ('board', 'monitor')\n")
            self.assertEqual(regress.made_up(folder)[1], {'drawn': ['board', 'monitor']})


def lights(label, rows, segments=None):
    data = array('d', [v for colour in rows for v in colour]).tobytes()
    return ('item', label, 'lights', tuple(segments or (('', len(rows)),)), data)


def image(label, img):
    return ('item', label, 'image', (img.mode, img.width, img.height), img.tobytes())


def value(label, thing):
    return ('item', label, 'value', None, regress.canon(thing).encode())


def stream(*channels, end=DONE):
    """A side's records: begin, each (channel, items), and its last record."""
    out = [('begin', {})]
    for name, items in channels:
        out.append(('channel', name))
        out += items
    out.append(end)
    return out


def frames(count, change=None):
    """`count` frames of four lights; change(k, rows) may alter one."""
    out = []
    for k in range(count):
        rows = [(10.0 * k + i, 2.5 * i, 255.0 - k) for i in range(4)]
        if change is not None:
            change(k, rows)
        out.append(lights(f'frame {k}', rows, (('fan-1', 2), ('fan-2', 2))))
    return out


class CompareTests(unittest.TestCase):
    def test_a_difference_says_its_first_frame_and_by_how_much(self):
        def warmer(k, rows):
            if k >= 3:
                rows[2] = (rows[2][0], rows[2][1] + 1.5, rows[2][2])
        result = regress.compare(stream(('ember', frames(6))), stream(('ember', frames(6, warmer))))
        channel = result['channels'][0]
        self.assertEqual((channel['differ'], channel['first']['index'], channel['first']['label']), (3, 3, 'frame 3'))
        said = channel['first']['said']
        for words in ('1 of 4 lights', 'by up to 1.5', 'fan-2 light 0', 'green 5 -> 6.5'):
            self.assertIn(words, said)
        kind, lines = regress.verdict('scenes', [result], [])
        self.assertEqual(kind, 'differs')
        self.assertIn('ember: frame 3:', lines[0])
        self.assertIn('3 of 6 differ', lines[0])

    def test_a_side_that_draws_more_frames_differs(self):
        result = regress.compare(stream(('a', frames(4))), stream(('a', frames(6))))
        self.assertEqual(result['channels'][0]['longer'], ('new', 2))
        self.assertTrue(regress.channel_differs(result['channels'][0]))


class GuardTests(unittest.TestCase):
    OWN, ROOT, HOME = '/tmp/regress-x', '/home/owner/RGB', '/home/owner'

    def refused(self, event, *args):
        return regress.refusal(event, args, self.OWN, (self.ROOT,), self.HOME)

    def test_no_device_no_system_folder_and_none_of_the_owners_files(self):
        self.assertIn('/dev/hidraw3', self.refused('open', '/dev/hidraw3', 'rb', 0))
        self.assertIn('/dev/i2c-21', self.refused('open', '/dev/i2c-21', None, os.O_RDWR))
        self.assertIsNotNone(self.refused('open', '/sys/class/hwmon/hwmon3/temp1_input', 'r', 0))
        self.assertIsNotNone(self.refused('open', '/run/udev/data/+dmi:id', 'r', 0))
        self.assertIsNotNone(self.refused('open', '/home/owner/.local/state/rgb/fan-layout.json', 'r', 0))
        self.assertIsNotNone(self.refused('open', '/home/owner/RGB/orchestratorgb/x.py', 'w', 0))    # a tree is read only

    def test_its_own_folder_the_trees_and_the_system_libraries_are_fine(self):
        for path, mode in (('/dev/null', 'wb'), ('/tmp/regress-x/state/rgb/looks.json', 'w'),
                           ('/home/owner/RGB/orchestratorgb/themes/anims.py', 'rb'), ('/usr/share/fonts/a.ttf', 'rb'),
                           ('/proc/self/maps', 'r')):
            self.assertIsNone(self.refused('open', path, mode, 0), path)
        self.assertIsNone(self.refused('open', 3, 'rb', 0))

    def test_a_tree_is_read_wherever_it_is_kept_and_nothing_else_there(self):
        roots = ('/dev/shm/rgb-x/copy', '/dev/shm/rgb-x/tools/verify')
        self.assertIsNone(regress.refusal('open', ('/dev/shm/rgb-x/copy/orchestratorgb/__init__.py', 'rb', 0), self.OWN, roots, self.HOME))
        self.assertIsNone(regress.refusal('open', ('/dev/shm/rgb-x/tools/verify/regress.py', 'rb', 0), self.OWN, roots, self.HOME))
        self.assertIsNotNone(regress.refusal('open', ('/dev/shm/someone-else/x', 'rb', 0), self.OWN, roots, self.HOME))
        self.assertIsNotNone(regress.refusal('open', ('/dev/shm/rgb-x/copy/orchestratorgb/x.py', 'w', 0), self.OWN, roots, self.HOME))

    def test_no_network_no_program_no_device_call_no_change_outside(self):
        self.assertIsNotNone(self.refused('_posixsubprocess.fork_exec', ['python3'], None, None))     # multiprocessing's spawn
        self.assertIsNotNone(self.refused('_winapi.CreateProcess', 'python.exe', None))
        self.assertIsNotNone(self.refused('socket.connect', None, ('127.0.0.1', 27600)))
        self.assertIsNotNone(self.refused('subprocess.Popen', 'made-up-launcher',
                                          ['made-up-launcher', 'second', '--new-window'], None, None))
        self.assertIsNotNone(self.refused('os.system', b'made-up-launcher third'))
        self.assertIsNotNone(self.refused('fcntl.ioctl', 5, 0xC0284806, b''))
        self.assertIsNotNone(self.refused('os.remove', '/home/owner/RGB/orchestratorgb/themes/anims.py', -1))
        self.assertIsNone(self.refused('os.remove', '/tmp/regress-x/state/a.tmp', -1))


class RunTests(unittest.TestCase):
    """A real Python, briefly."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix='regress-test-'))

    def tearDown(self):
        shutil.rmtree(self.folder, ignore_errors=True)

    def flat(self, name, extra=''):
        """A tree of plain modules, as tools/regress.py takes them: two scenes of four lights,
        one of them on a random.Random() made without a seed."""
        tree = self.folder / name
        tree.mkdir()
        (tree / 'engine.py').write_text(
            'class Frame:\n'
            '    def __init__(self):\n        self.buf = [(0.0, 0.0, 0.0)] * 4\n'
            '    def clear(self):\n        self.buf[:] = [(0.0, 0.0, 0.0)] * 4\n')
        (tree / 'anims.py').write_text(
            'import random\n\n\n'
            'class Wave:\n'
            '    def __init__(self):\n        self.rng = random.Random()\n'
            '    def render(self, frame, t, dt):\n'
            '        for i in range(4):\n'
            f'            frame.buf[i] = (i + t, self.rng.random(), 0.0){extra}\n\n\n'
            'class Still:\n'
            '    def render(self, frame, t, dt):\n        frame.buf[0] = (1.0, 2.0, 3.0)\n\n\n'
            "SCENES = {'wave': Wave, 'still': Still}\n")
        return tree

    def test_a_side_that_reaches_for_what_it_may_not_is_stopped_and_fails(self):
        """The guard armed in a real side: a scene that, inside a try, reads a system file, dials
        the network, starts a program, starts a Python by multiprocessing and writes outside
        its folder. Each is refused (and nothing of them happens) and the run fails, naming them.
        The paths are made up, so that a guard lost would still read nothing real."""
        tree = self.flat('reaching')
        outside = self.folder / 'outside.txt'
        with open(tree / 'anims.py', 'a') as source:
            source.write(
                '\n\nclass Reach:\n'
                '    def render(self, frame, t, dt):\n'
                '        import multiprocessing, socket, subprocess\n'
                '        for attempt in (lambda: open("/run/udev/data/+regress-missing").close(),\n'
                '                        lambda: socket.create_connection(("127.0.0.1", 1), timeout=0.1),\n'
                '                        lambda: subprocess.run(["true"]),\n'
                '                        lambda: multiprocessing.get_context("spawn").Process(target=print).start(),\n'
                f'                        lambda: open({str(outside)!r}, "w").close()):\n'
                '            try:\n'
                '                attempt()\n'
                '            except BaseException:\n'
                '                pass\n'
                '        frame.buf[0] = (4.0, 5.0, 6.0)\n\n\n'
                "SCENES['reach'] = Reach\n")
        side = regress.Tree(tree, 'reaching', 0)
        result = regress.run_unit(TOOL, regress.Unit('scenes', '', 1), side, side, 2, self.folder / 'run', legacy=True)
        kind, lines = regress.verdict('scenes', [result], ['scenes'])
        self.assertEqual(kind, 'failed', lines)
        refused = ' '.join(result['new'].get('refused', []))
        for words in ('/run/udev/data/+regress-missing', 'the network', "starting a program (subprocess.Popen",
                      '_posixsubprocess.fork_exec', f'writing {outside}'):
            self.assertIn(words, refused)
        self.assertFalse(outside.exists())


# A follow.py of a few lines: what the surface `follow` asks of orchestratorgb/link/follow.py, with BLUE in each
# light of its plain rows.
FOLLOW = '''BLUE = {blue}


class Following:
    def __init__(self):
        self.theme = None

    def take(self, settings, show):
        self.theme = settings['theme']

    def frame(self, show, count, held=(), made_up=False):
        return bytes((int(show * 10) + n) % 256 for n in range(3 * count))

    def shown(self, show):
        return self.theme


def plain(theme, show, count):
    return [(1.0, 2.0, BLUE)] * count


def still(settings, count, held=(), made_up=False):
    return [settings['theme'], count, made_up]
'''


if __name__ == '__main__':
    unittest.main()
