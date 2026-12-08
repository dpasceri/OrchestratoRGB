"""tools/verify/regress.py, the differential test, on streams made up here: what counts as
the same, how it says where and by how much two outputs differ, a channel or a surface only
one side has, a side that fails, the changes a commit may make (--expect), when a run passes
and when it stamps, what a side may touch, and tools/regress.py, which draws through it. A
few small runs go through real Pythons: three cheap surfaces of this checkout against
themselves, this PC's fans and sensors against copies with a halved speed or a slower poll
planted, made-up trees of a few lights (a side that reaches for what it may not, a scene
that crashes), a run stopped by a signal, and the command in a repository made here, its
surfaces cut to one, for its verdict, exit code and stamp. The whole run is a command,
never a test."""
from array import array
import ast
import importlib.util
import io
import math
import os
from pathlib import Path
import pickle
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / 'tools' / 'verify' / 'regress.py'
_spec = importlib.util.spec_from_file_location('verify_regress', TOOL)
regress = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(regress)

DONE = ('done', {'seconds': 0.1, 'refused': []})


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


class SameTests(unittest.TestCase):
    def test_the_same_numbers_are_the_same_whatever_the_bytes(self):
        a = lights('x', [(0.0, math.nan, 1.0)])
        b = lights('x', [(-0.0, math.nan, 1.0)])          # a zero's sign, and a NaN against a NaN
        self.assertTrue(regress.same(a, b))
        self.assertFalse(regress.same(a, lights('x', [(0.0, math.nan, 1.0000001)])))
        self.assertFalse(regress.same(a, lights('x', [(0.0, 1.0, 1.0)])))
        self.assertFalse(regress.same(a, lights('x', [(0.0, math.nan, 1.0)], (('fan-1', 1),))))   # other parts

    def test_values_are_written_the_same_whatever_their_order(self):
        canon = regress.canon
        self.assertEqual(canon({'b': 1, 'a': {2, 1}}), canon({'a': {1, 2}, 'b': 1}))
        self.assertEqual(canon(-0.0), canon(0.0))
        self.assertEqual(canon(b'\x01\xff'), 'b01ff')
        self.assertEqual(canon(object()), '<object>')                 # never an address
        self.assertNotEqual(canon((1, 2)), canon([1, 2]))
        self.assertEqual(canon(regress.Unit('a', 'b', 1.0)), "Unit(surface='a', shard='b', weight=1.0)")


class CompareTests(unittest.TestCase):
    def test_two_streams_alike_are_identical(self):
        old = stream(('beads', frames(5)), ('ember', frames(5)))
        result = regress.compare(old, list(old))
        self.assertEqual((result['old']['state'], result['new']['state']), ('ran', 'ran'))
        self.assertEqual([(c['name'], c['items'], c['differ']) for c in result['channels']],
                         [('beads', 5, 0), ('ember', 5, 0)])
        self.assertEqual(regress.verdict('scenes', [result], [])[0], 'same')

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

    def test_plain_numbers_say_how_many_differ_and_the_first(self):
        def numbers(values):
            return ('item', 'chosen none, show 0.00 s on', 'numbers', len(values), array('d', values).tobytes())
        words, pictures = regress.item_said(numbers([3, 4, 5, 6]), numbers([3, 4, 7, 9]))
        self.assertEqual(words, '2 of 4 numbers, by up to 3 (first number 2: 5 -> 7)')
        self.assertIsNone(pictures)
        self.assertEqual(regress.item_said(numbers([1, 2]), numbers([1, 2, 3]))[0], 'its parts were 2, now 3')

    def test_a_channel_only_one_side_has_is_said_and_the_rest_still_compared(self):
        old = stream(('a', frames(2)), ('c', frames(2)))
        new = stream(('a', frames(2)), ('b', frames(3)), ('c', frames(2, lambda k, rows: rows.__setitem__(0, (0, 0, 0)))))
        result = regress.compare(old, new)
        self.assertEqual([(c['name'], c['only'], c['differ']) for c in result['channels']],
                         [('a', None, 0), ('b', 'new', 0), ('c', None, 2)])
        kind, lines = regress.verdict('desk', [result], [])
        self.assertEqual(kind, 'differs')
        self.assertTrue(any('b: only the new side has it (3 items)' in line for line in lines))

    def test_a_side_that_draws_more_frames_differs(self):
        result = regress.compare(stream(('a', frames(4))), stream(('a', frames(6))))
        self.assertEqual(result['channels'][0]['longer'], ('new', 2))
        self.assertTrue(regress.channel_differs(result['channels'][0]))

    def test_a_side_that_fails_stops_the_comparing_and_says_where(self):
        failed = ('failed', ('a', 2), 'Traceback ...\nValueError: no such light', [])
        result = regress.compare(stream(('a', frames(5))), stream(('a', frames(2)), end=failed))
        self.assertEqual(result['new']['state'], 'failed')
        self.assertEqual(result['new']['where'], ('a', 2))
        kind, lines = regress.verdict('scenes', [result], ['scenes'])
        self.assertEqual(kind, 'failed')                # expected or not: a new side that cannot draw fails
        self.assertIn('ValueError: no such light', lines[0])

    def test_an_old_side_that_cannot_draw_fails_even_where_a_difference_is_expected(self):
        failed = ('failed', ('a', 0), 'Traceback ...\nTypeError: draw() takes 5 arguments but 8 were given', [])
        result = regress.compare(stream(('a', []), end=failed), stream(('a', frames(3))))
        for expected in ([], ['gauges']):
            kind, lines = regress.verdict('gauges', [result], expected)
            self.assertEqual(kind, 'failed')            # nothing was compared: never "differs (expected)"
            self.assertIn('the old side could not draw it', lines[0])
        self.assertFalse(regress.passed({'gauges': 'failed', 'scenes': 'same'}, ['gauges']))

    def test_a_side_that_stops_without_a_word_or_breaks_off(self):
        result = regress.compare(stream(('a', frames(2))), [('begin', {}), ('channel', 'a')] + frames(1))
        self.assertEqual(result['new']['state'], 'died')
        self.assertEqual(regress.verdict('scenes', [result], [])[0], 'failed')
        whole = pickle.dumps(('item', 'x', 'value', None, b'1' * 100))
        broken = list(regress.records(io.BytesIO(pickle.dumps(('begin', {})) + whole[:-10])))
        self.assertEqual(broken[0], ('begin', {}))
        self.assertEqual(broken[-1][0], 'broken')

    def test_a_side_that_reached_for_what_it_may_not_fails(self):
        refused = ('done', {'seconds': 0.1, 'refused': ['opening /dev/hidraw3']})
        result = regress.compare(stream(('a', frames(2))), stream(('a', frames(2)), end=refused))
        kind, lines = regress.verdict('desk', [result], ['desk'])
        self.assertEqual(kind, 'failed')
        self.assertIn('/dev/hidraw3', lines[0])

    def test_a_new_surface_is_said_and_a_gone_one_fails_unless_expected(self):
        absent = [('begin', {}), ('absent', 'has no ledlab/rig_aurora')]
        new_only = regress.compare(absent, stream(('a', frames(2))))
        self.assertEqual((new_only['old']['state'], new_only['new']['state']), ('absent', 'ran'))
        self.assertEqual(regress.verdict('rig-looks', [new_only], []), ('only-new', ['new: the old side has no ledlab/rig_aurora']))
        self.assertTrue(regress.passed({'rig-looks': 'only-new', 'scenes': 'same'}, []))
        gone = regress.compare(stream(('a', frames(2))), absent)
        self.assertEqual(regress.verdict('rig-looks', [gone], [])[0], 'only-old')
        self.assertFalse(regress.passed({'rig-looks': 'only-old', 'scenes': 'same'}, []))      # a rename is not a pass
        self.assertTrue(regress.passed({'rig-looks': 'only-old', 'scenes': 'same'}, ['rig-looks']))

    def test_a_thing_neither_tree_has_yet_is_said_and_a_module_neither_has_is_a_fault(self):
        # a surface's `there`: both trees have its modules and neither has the thing it draws (the
        # mousepad's own driver, in the commits before it). A module neither has is a surface that
        # can never be drawn, and stays a failure
        lacks = [('begin', {}), ('absent', 'has no way of its own to the mousepad', 'lacks')]
        neither = regress.compare(lacks, lacks)
        self.assertEqual(regress.verdict('pad-bytes', [neither], []),
                         ('neither', ['on neither side: each has no way of its own to the mousepad']))
        self.assertTrue(regress.passed({'pad-bytes': 'neither', 'scenes': 'same'}, []))
        self.assertFalse(regress.passed({'pad-bytes': 'neither'}, []))                 # nothing was compared
        self.assertIn('1 on neither side (pad-bytes)', regress.summary({'pad-bytes': 'neither', 'scenes': 'same'},
                                                                         ['pad-bytes', 'scenes'], regress.FRAMES, [], 'HEAD'))
        missing = [('begin', {}), ('absent', 'has no ledlab/rig_aurora')]
        self.assertEqual(regress.verdict('rig-looks', [regress.compare(missing, missing)], []), ('failed', ['neither side has it']))
        self.assertEqual(regress.verdict('pad-bytes', [regress.compare(lacks, missing)], [])[0], 'failed')
        # one side has it: new, or gone, as with a module
        self.assertEqual(regress.verdict('pad-bytes', [regress.compare(lacks, stream(('pad', frames(2))))], [])[0], 'only-new')
        self.assertEqual(regress.verdict('pad-bytes', [regress.compare(stream(('pad', frames(2))), lacks)], [])[0], 'only-old')

    def test_a_tree_that_hands_the_fans_the_pad_or_the_mouse_to_another_program_has_no_such_surface_and_is_told_from_which_commit(self):
        """This file stands no second program up for an older tree any more: a side whose mm700.py
        or nightsword.py still carries the header of another program's frames, or that has no
        stage for the fans' hub, says what it lacks and from which commit on a tree can be
        compared; and --list says that commit of every surface that holds one of the three."""
        from types import SimpleNamespace
        from unittest.mock import patch
        other, own = SimpleNamespace(HEADER=bytes((18, 0, 0, 0, 3, 0)), LED_COUNT=3), SimpleNamespace(LED_COUNT=3)
        self.assertEqual((regress.own_pad(other), regress.own_pad(own)), (False, True))
        self.assertEqual((regress.own_mouse(other), regress.own_mouse(own)), (False, True))
        with patch.object(regress, 'app', lambda *names: [own]):
            self.assertIsNone(regress.own_pad_there())
            self.assertIsNone(regress.own_mouse_there())
        with patch.object(regress, 'app', lambda *names: [other]):
            self.assertIn(f'a tree can be compared here from {regress.OWN_PAD} on', regress.own_pad_there())
            self.assertIn(f'a tree can be compared here from {regress.OWN_MOUSE} on', regress.own_mouse_there())
            with patch.object(regress.importlib.util, 'find_spec', lambda name: object()):      # a tree with the stage
                self.assertIsNone(regress.own_hub_there())
                # a surface that holds all three says what the side lacks first, and the commit from which on a tree has all three
                self.assertTrue(regress.all_own_there().startswith('has no way of its own to the mousepad'))
                self.assertTrue(regress.all_own_there().endswith(f'a tree can be compared here from {regress.OWN_MOUSE} on'))
        with patch.object(regress.importlib.util, 'find_spec', lambda name: None):              # a tree without it
            self.assertIn(f'a tree can be compared here from {regress.OWN_HUB} on', regress.own_hub_there())
            self.assertTrue(regress.all_own_there().startswith("has no way of its own to the fans' hub"))
            self.assertTrue(regress.all_own_there().endswith(f'a tree can be compared here from {regress.OWN_MOUSE} on'))
        with patch.object(regress, 'app', lambda *names: [own]), patch.object(regress.importlib.util, 'find_spec', lambda name: object()):
            self.assertIsNone(regress.all_own_there())
        self.assertEqual((regress.OWN_HUB, regress.OWN_PAD, regress.OWN_MOUSE), ('b0ee5fc', '2a0eaf5', 'e21b7ea'))
        # and the surface that asks the app and the viewer of a made-up PC: a viewer that is not told what its PC has
        with patch.object(regress, 'app', lambda *names: [SimpleNamespace(has_now=lambda: None)]):
            self.assertIsNone(regress.has_now_there())
        with patch.object(regress, 'app', lambda *names: [SimpleNamespace()]):
            self.assertTrue(regress.has_now_there().startswith('has no viewer that is told what its PC has'))
            self.assertTrue(regress.has_now_there().endswith(f'a tree can be compared here from {regress.HAS_NOW} on'))
        said = []
        self.assertEqual(regress.main(['--list'], say=said.append), 0)
        since = {'stream': regress.OWN_MOUSE, 'engine': regress.OWN_MOUSE, 'mouse-bytes': regress.OWN_MOUSE,
                 'pad-bytes': regress.OWN_PAD, 'fans-and-sensors': regress.OWN_HUB, 'fans-hub': regress.OWN_HUB,
                 'answers': regress.HAS_NOW}        # not one of the three: from the commit whose viewer is told what its PC has
        for line in said:
            name = line.split()[0]
            self.assertEqual(line.endswith(f'A tree can be compared here from {since[name]} on') if name in since
                             else 'can be compared here from' not in line, True, line)
        self.assertEqual(sorted(since), sorted(name for name, made in regress.SURFACES.items() if made.since))
        for name in since:              # each of them asks its side, but for the keeper's own surface, which a tree
            self.assertTrue(regress.SURFACES[name].there is not None or 'stage' in regress.SURFACES[name].needs, name)   # without the stage cannot load
        for name in ('stream', 'desk-bytes', 'engine', 'fans-and-sensors'):     # and none names a file of that program's way
            self.assertFalse({'lightsocket', 'hub', 'target'} & set(regress.SURFACES[name].needs + regress.SURFACES[name].optional), name)


    def test_a_run_with_nothing_drawn_on_both_sides_fails(self):
        self.assertFalse(regress.passed({'scenes': 'only-new', 'desk': 'only-new'}, []))
        self.assertFalse(regress.passed({'scenes': 'only-new'}, ['scenes']))
        line = regress.summary({'scenes': 'only-new', 'desk': 'only-old'}, ['scenes', 'desk'], regress.FRAMES, [], 'a folder')
        self.assertIn('nothing compared on both sides', line)

    def test_the_tool_announces_its_plan_first_when_asked(self):
        plans = []
        regress.compare([('begin', {}), ('plan', ('a', 'b'))] + stream()[1:], [('begin', {}), ('plan', ('a',))] + stream()[1:],
                        on_plan=lambda old, new: plans.append((old, new)))
        self.assertEqual(plans, [(('a', 'b'), ('a',))])


class ExpectTests(unittest.TestCase):
    def results(self, differs):
        new = stream(('a', frames(3, (lambda k, rows: rows.__setitem__(1, (9, 9, 9))) if differs else None)))
        return [regress.compare(stream(('a', frames(3))), new)]

    def test_an_expected_difference_passes_and_an_unexpected_one_fails(self):
        self.assertEqual(regress.verdict('desk', self.results(True), ['desk'])[0], 'expected')
        self.assertEqual(regress.verdict('desk', self.results(True), ['kb-looks'])[0], 'differs')

    def test_an_expected_surface_that_came_out_the_same_is_said(self):
        kind, lines = regress.verdict('desk', self.results(False), ['desk'])
        self.assertEqual(kind, 'expected-same')
        self.assertIn('the change did nothing here', lines[0])

    def test_the_line_for_the_stamp_says_what_the_old_side_was(self):
        kinds = {'scenes': 'same', 'desk': 'expected', 'kb-looks': 'differs', 'gauges': 'expected-same', 'switch': 'only-new'}
        line = regress.summary(kinds, list(kinds), regress.FRAMES, [], 'HEAD (4f55cf8)')
        self.assertEqual(line, 'against HEAD (4f55cf8): 2 surfaces identical, 1 differs as expected (desk), '
                               '1 differs unexpectedly (kb-looks), 1 new in the working tree (switch), '
                               'expected but identical: gauges')
        self.assertEqual(regress.summary({'scenes': 'same'}, ['scenes'], 500, ['scenes'], 'a folder'),
                         'against a folder: 1 surface identical, 500 frames, only scenes')

    def test_only_a_whole_run_against_the_trees_own_head_is_stamped(self):
        class Args:
            no_stamp = False
        args, stamp, head = Args(), object(), 'f' * 40
        said = lambda old_sha, only=(), working=True, have=stamp, args=args: regress.no_stamp(
            args, only, working, have, old_sha, head, 'it', Path('/t'))
        self.assertIsNone(said(head))
        self.assertIn('not HEAD', said('e' * 40) or '')     # another revision
        self.assertIn('a folder', said(None) or '')         # a folder
        self.assertIn('only some', said(head, only=['scenes']))
        self.assertIn('not a git working tree', said(head, working=False))
        self.assertIn('stamp.py is not there', said(head, have=None))
        args.no_stamp = True
        self.assertEqual(said(head), '--no-stamp')

    def test_an_old_folder_without_ledlab_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            said = []
            self.assertEqual(regress.main(['--old', folder, '--new', str(ROOT), '--no-stamp'], say=said.append), 2)
            self.assertIn('holds no ledlab folder', said[-1])

    def test_the_command_refuses_names_it_does_not_know_and_lists_the_ones_it_does(self):
        said = []
        self.assertEqual(regress.main(['--expect', 'kb-look'], say=said.append), 2)
        self.assertIn('kb-look', said[-1])
        said.clear()
        self.assertEqual(regress.main(['--list'], say=said.append), 0)
        self.assertEqual([line.split()[0] for line in said], list(regress.SURFACES))
        for name in ('scenes', 'kb-looks', 'desk', 'rig-scenes', 'rig-looks', 'cooler-screens', 'follow', 'key-icons',
                     'deck-icons', 'pad-keys', 'warp-keys', 'warp-lights', 'backdrops', 'gauges', 'stream',
                     'second-pc-bytes', 'case-lights', 'switch', 'follow-looks', 'desk-bytes', 'pad-bytes', 'mouse-bytes', 'engine',
                     'fans-and-sensors', 'fans-hub', 'answers', 'rig-scenes-no-layout'):
            self.assertIn(name, regress.SURFACES)

    def test_every_surface_names_exactly_the_modules_it_asks_for(self):
        """A side that lacks one of a surface's needs says the surface is not there; one that is
        named but never asked for would make a rename read as a surface gone. Read from the
        source: app('...') in each draw and the helpers it uses."""
        tree = ast.parse(TOOL.read_text())
        defs = {node.name: node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))}

        def asked(name, seen):
            if name in seen:
                return set()
            seen.add(name)
            found = set()
            for node in ast.walk(defs[name]):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'app':
                    found |= {arg.value for arg in node.args if isinstance(arg, ast.Constant)}
                elif isinstance(node, ast.Name) and node.id in defs:
                    found |= asked(node.id, seen)
            return found
        for name, made in regress.SURFACES.items():
            with self.subTest(surface=name):
                used = asked(made.draw.__name__, set())
                self.assertEqual(used - set(made.optional), set(made.needs))


class PictureTests(unittest.TestCase):
    def test_two_pictures_say_how_many_pixels_by_how_much_and_where(self):
        old = Image.new('RGB', (160, 160), (10, 20, 30))
        new = old.copy()
        new.paste((10, 20, 37), (40, 50, 60, 70))
        words, pictures = regress.item_said(image('frame 3', old), image('frame 3', new))
        self.assertEqual(words, '400 of 25,600 pixels, by up to 7 of 255, within 40,50 to 59,69')
        self.assertEqual([p.size for p in pictures], [(160, 160), (160, 160)])
        with tempfile.TemporaryDirectory() as folder:
            path = regress.side_by_side(*pictures, Path(folder) / 'a.png')
            with Image.open(path) as sheet:
                self.assertEqual(sheet.width, 3 * 320 + 2 * 12)        # old, new, where: each twice as large

    def test_a_jpeg_among_parts_is_looked_at_as_a_picture(self):
        def jpeg(colour):
            out = io.BytesIO()
            Image.new('RGB', (64, 64), colour).save(out, 'JPEG', quality=90)
            return out.getvalue()
        old = ('item', 'pass 3', 'parts', (('key 9', len(jpeg((200, 0, 0))), True),), jpeg((200, 0, 0)))
        new = ('item', 'pass 3', 'parts', (('key 9', len(jpeg((200, 40, 0))), True),), jpeg((200, 40, 0)))
        words, pictures = regress.item_said(old, new)
        self.assertTrue(words.startswith('key 9: 4,096 of 4,096 pixels'), words)
        self.assertIn('JPEG', words)
        self.assertIsNotNone(pictures)

    def test_a_value_shows_both_sides_where_they_part(self):
        words, _ = regress.item_said(value('x', {'mode': 'scene', 'k': 1}), value('x', {'mode': 'solid', 'k': 1}))
        self.assertIn("'scene'", words)
        self.assertIn("'solid'", words)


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
        self.assertIsNotNone(self.refused('open', '/home/owner/RGB/ledlab/x.py', 'w', 0))    # a tree is read only

    def test_its_own_folder_the_trees_and_the_system_libraries_are_fine(self):
        for path, mode in (('/dev/null', 'wb'), ('/tmp/regress-x/state/rgb/looks.json', 'w'),
                           ('/home/owner/RGB/ledlab/anims.py', 'rb'), ('/usr/share/fonts/a.ttf', 'rb'),
                           ('/proc/self/maps', 'r')):
            self.assertIsNone(self.refused('open', path, mode, 0), path)
        self.assertIsNone(self.refused('open', 3, 'rb', 0))

    def test_a_tree_is_read_wherever_it_is_kept_and_nothing_else_there(self):
        roots = ('/dev/shm/rgb-x/copy', '/dev/shm/rgb-x/tools/verify')
        self.assertIsNone(regress.refusal('open', ('/dev/shm/rgb-x/copy/ledlab/__init__.py', 'rb', 0), self.OWN, roots, self.HOME))
        self.assertIsNone(regress.refusal('open', ('/dev/shm/rgb-x/tools/verify/regress.py', 'rb', 0), self.OWN, roots, self.HOME))
        self.assertIsNotNone(regress.refusal('open', ('/dev/shm/someone-else/x', 'rb', 0), self.OWN, roots, self.HOME))
        self.assertIsNotNone(regress.refusal('open', ('/dev/shm/rgb-x/copy/ledlab/x.py', 'w', 0), self.OWN, roots, self.HOME))

    def test_no_network_no_program_no_device_call_no_change_outside(self):
        self.assertIsNotNone(self.refused('_posixsubprocess.fork_exec', ['python3'], None, None))     # multiprocessing's spawn
        self.assertIsNotNone(self.refused('_winapi.CreateProcess', 'python.exe', None))
        self.assertIsNotNone(self.refused('socket.connect', None, ('127.0.0.1', 27600)))
        self.assertIsNotNone(self.refused('subprocess.Popen', 'ptyxis', ['ptyxis', '--new-window'], None, None))
        self.assertIsNotNone(self.refused('os.system', b'gtk-launch chatgpt'))
        self.assertIsNotNone(self.refused('fcntl.ioctl', 5, 0xC0284806, b''))
        self.assertIsNotNone(self.refused('os.remove', '/home/owner/RGB/ledlab/anims.py', -1))
        self.assertIsNone(self.refused('os.remove', '/tmp/regress-x/state/a.tmp', -1))


class SideTests(unittest.TestCase):
    def test_an_unseeded_random_is_seeded_by_the_order_it_is_made_in(self):
        seeded = regress._seeded_class()
        seeded.n = 0
        first, second = seeded(), seeded()
        self.assertEqual(first.random(), __import__('random').Random(7919).random())
        self.assertEqual(second.random(), __import__('random').Random(2 * 7919).random())
        self.assertEqual(seeded(5).random(), __import__('random').Random(5).random())

    def test_a_channel_lands_in_the_same_part_by_its_name_alone(self):
        letters = regress.LETTERS
        self.assertTrue(regress.in_shard('ember new look', 'a-e', letters))
        self.assertTrue(regress.in_shard('firefly', 'f-z', letters))
        self.assertTrue(regress.in_shard('9lives', 'f-z', letters))         # no range takes it: the last
        parts = ('a-d', 'e-e', 'f-z')
        self.assertEqual([regress.in_shard('ember card', part, parts) for part in parts], [False, True, False])

    def test_the_knobs_turn_both_ways_and_are_pressed(self):
        events = [regress.knob_events(k) for k in range(2000)]
        self.assertTrue(any(e[0] > 0 for e in events) and any(e[0] < 0 for e in events))
        self.assertTrue(any(e[1] > 0 for e in events) and any(e[1] < 0 for e in events))
        self.assertTrue(any(e[2] for e in events) and any(e[3] for e in events))


class RunTests(unittest.TestCase):
    """Real Pythons, a few of them, briefly."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix='regress-test-'))

    def tearDown(self):
        shutil.rmtree(self.folder, ignore_errors=True)

    def test_one_surface_of_this_checkout_against_itself(self):
        # a copy taken once, so that a file another session saves meanwhile cannot reach one side only
        snapshot = self.folder / 'tree'
        shutil.copytree(ROOT / 'ledlab', snapshot / 'ledlab',
                        ignore=shutil.ignore_patterns('__pycache__', 'cooler_screens', 'vendor', '*.js', '*.html'))
        tree = regress.Tree(snapshot, 'here', 0)
        result = regress.run_unit(TOOL, regress.Unit('case-lights', '', 1), tree, tree, 40, self.folder)
        self.assertEqual((result['old']['state'], result['new']['state']), ('ran', 'ran'), result['new'].get('why'))
        self.assertGreater(len(result['channels']), 3)
        self.assertEqual(regress.verdict('case-lights', [result], [])[0], 'same')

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

    def front(self, old, new):
        return subprocess.run([sys.executable, str(ROOT / 'tools' / 'regress.py'), str(old), str(new), '20'],
                              capture_output=True, text=True, timeout=120, cwd=self.folder)

    def test_this_pcs_drivers_are_drawn_over_recording_files(self):
        snapshot = self.folder / 'tree'
        shutil.copytree(ROOT / 'ledlab', snapshot / 'ledlab',
                        ignore=shutil.ignore_patterns('__pycache__', 'cooler_screens', 'vendor', '*.js', '*.html'))
        tree = regress.Tree(snapshot, 'here', 0)
        result = regress.run_unit(TOOL, regress.Unit('desk-bytes', '', 1), tree, tree, 40, self.folder)
        self.assertEqual((result['old']['state'], result['new']['state']), ('ran', 'ran'), result['new'].get('why'))
        self.assertEqual([c['name'] for c in result['channels']], ['deck', 'keyboard', 'stand'])
        self.assertEqual(regress.verdict('desk-bytes', [result], [])[0], 'same')

    def snapshot(self):
        """This checkout's ledlab, copied once: a file another session saves meanwhile cannot reach one side only."""
        snapshot = self.folder / 'tree'
        shutil.copytree(ROOT / 'ledlab', snapshot / 'ledlab',
                        ignore=shutil.ignore_patterns('__pycache__', 'cooler_screens', 'vendor', '*.js', '*.html'))
        return snapshot

    def test_the_mousepads_own_reports_are_drawn_on_a_tree_that_writes_them_and_said_of_one_that_does_not(self):
        """The surface over this checkout's own ledlab, both sides alike: where its mm700.py
        writes the pad's own node, every report it writes to the made-up one is drawn and the
        two sides agree; where it still hands the frames to another program, neither side has the
        thing, and that is said without failing."""
        from ledlab import mm700
        tree = regress.Tree(self.snapshot(), 'here', 0)
        result = regress.run_unit(TOOL, regress.Unit('pad-bytes', '', 1), tree, tree, 40, self.folder)
        kind, lines = regress.verdict('pad-bytes', [result], [])
        if regress.own_pad(mm700):
            self.assertEqual((result['old']['state'], result['new']['state']), ('ran', 'ran'), result['new'].get('why'))
            self.assertEqual([(c['name'], c['items'] >= 20) for c in result['channels']], [('pad', True)])
            self.assertEqual(kind, 'same', lines)
        else:
            self.assertEqual((kind, result['channels']), ('neither', []), lines)

    def test_the_mouses_own_reports_are_drawn_on_a_tree_that_writes_them_and_said_of_one_that_does_not(self):
        """The surface over this checkout's own ledlab, both sides alike: where its nightsword.py
        writes the mouse's own node, every report it writes to the made-up one is drawn and the
        two sides agree; where it still hands the frames to another program, neither side has the
        thing, and that is said without failing."""
        from ledlab import nightsword
        tree = regress.Tree(self.snapshot(), 'here', 0)
        result = regress.run_unit(TOOL, regress.Unit('mouse-bytes', '', 1), tree, tree, 40, self.folder)
        kind, lines = regress.verdict('mouse-bytes', [result], [])
        if regress.own_mouse(nightsword):
            self.assertEqual((result['old']['state'], result['new']['state']), ('ran', 'ran'), result['new'].get('why'))
            self.assertEqual([(c['name'], c['items'] >= 20) for c in result['channels']], [('mouse', True)])
            self.assertEqual(kind, 'same', lines)
        else:
            self.assertEqual((kind, result['channels']), ('neither', []), lines)

    @unittest.skipUnless(sys.platform.startswith('linux'), 'the made-up mouse is a pipe with a name')
    def test_the_made_up_mouse_gives_what_its_lighting_node_was_written_and_fails_a_side_that_wrote_its_first_interface(self):
        """regress.made_up_mouse alone, with stand-ins where a tree's mouse file and hub file
        would be pointed at it: a report written to the second node comes back whole, and one
        written to the first, where the mouse's movement and buttons come from, fails the side."""
        from types import SimpleNamespace
        mouse = SimpleNamespace(VID=0x1B1C, PID=0x1B5C, REPORT=65, Nightsword=SimpleNamespace(SYS=None, DEV=None))
        hub = SimpleNamespace(LinuxDoor=SimpleNamespace(SYS=None, PROC=None, UNITS=None))
        pc = Path(self.folder) / 'made-up-mouse'
        written = regress.made_up_mouse(mouse, hub, pc)
        self.assertEqual((mouse.Nightsword.SYS, mouse.Nightsword.DEV, hub.LinuxDoor.PROC, hub.LinuxDoor.UNITS),
                         (str(pc / 'sys'), str(pc / 'dev'), str(pc / 'proc'), (str(pc / 'units'),)))
        usb = pc / 'sys' / 'devices' / 'usb1' / regress.MOUSE_AT
        self.assertEqual(((usb / 'idVendor').read_text(), (usb / 'idProduct').read_text()), ('1b1c\n', '1b5c\n'))
        self.assertEqual(sorted(os.listdir(pc / 'dev')), ['hidraw4', 'hidraw5'])
        self.assertEqual(written(), [])
        report = bytes((0, 7, 4, 2)).ljust(65, b'\0')
        for node in ('hidraw5', 'hidraw5'):
            fd = os.open(pc / 'dev' / node, os.O_WRONLY)
            os.write(fd, report)
            os.close(fd)
        self.assertEqual(written(), [('write', report), ('write', report)])
        self.assertEqual(written(), [])
        fd = os.open(pc / 'dev' / 'hidraw4', os.O_WRONLY)
        os.write(fd, report)
        os.close(fd)
        with self.assertRaisesRegex(regress.HarnessError, "the mouse's first interface.*65 bytes: 00 07 04 02"):
            written()

    def test_this_pcs_fans_and_sensors_run_on_made_up_time_alike(self):
        tree = regress.Tree(self.snapshot(), 'here', 0)
        result = regress.run_unit(TOOL, regress.Unit('fans-and-sensors', '', 1), tree, tree, 40, self.folder)
        self.assertEqual((result['old']['state'], result['new']['state']), ('ran', 'ran'), result['new'].get('why'))
        self.assertEqual([c['name'] for c in result['channels']], ['card fans', 'fan speeds', 'hwmon reads'])
        self.assertTrue(all(c['items'] >= 10 for c in result['channels']), result['channels'])
        self.assertEqual(regress.verdict('fans-and-sensors', [result], [])[0], 'same')

    # Halved fans and slowed sensor polls must not come out identical on every surface. Each
    # such break, planted in a copy of this checkout: (the
    # file, the text as it is, the text planted, the channel that must differ, and it alone).
    # What the fans are set to is looked at before each next change of the settings, whichever
    # way a tree's fans are set: by the app's own keeper on a made-up hub here.
    BREAKS = (
        ('ledlab/state.py', 'return dict.fromkeys(FANS, 100)', 'return dict.fromkeys(FANS, 80)', 'fan speeds'),
        ('ledlab/keeper.py', 'plan = {**dict.fromkeys(kept.fans, wanted), **(each or {})}', 'plan = dict.fromkeys(kept.fans, wanted)',
         'fan speeds'),
        ('ledlab/linkhub.py', 'FAN_FLOOR = 20 ', 'FAN_FLOOR = 30 ', 'fan speeds'),
        ('ledlab/telemetry.py', 'stop.wait(1)', 'stop.wait(5)', 'hwmon reads'),
        ('ledlab/cardfans.py', 'EVERY_S = 1.0 ', 'EVERY_S = 5.0 ', 'card fans'),
    )

    def test_a_halved_fan_speed_and_slower_polls_differ(self):
        base = self.snapshot()
        old = regress.Tree(base, 'here', 0)
        for n, (path, before, after, channel) in enumerate(self.BREAKS):
            with self.subTest(path=path, planted=after):
                planted = self.folder / f'planted-{n}'
                shutil.copytree(base, planted)
                text = (planted / path).read_text()
                self.assertEqual(text.count(before), 1, f'{path} no longer has the line this break was planted on: '
                                                        'plant it where that is done now')
                (planted / path).write_text(text.replace(before, after))
                result = regress.run_unit(TOOL, regress.Unit('fans-and-sensors', '', 1), old,
                                          regress.Tree(planted, 'planted', 0), 40, self.folder / f'run-{n}')
                kind, lines = regress.verdict('fans-and-sensors', [result], [])
                self.assertEqual(kind, 'differs', lines)
                self.assertEqual([c['name'] for c in result['channels'] if regress.channel_differs(c)], [channel], lines)

    def test_the_keeper_on_a_made_up_hub_runs_on_made_up_time_alike(self):
        tree = regress.Tree(self.snapshot(), 'here', 0)
        result = regress.run_unit(TOOL, regress.Unit('fans-hub', '', 1), tree, tree, 40, self.folder)
        self.assertEqual((result['old']['state'], result['new']['state']), ('ran', 'ran'), result['new'].get('why'))
        self.assertEqual([c['name'] for c in result['channels']], ['asked of the hub', 'told of the fans', 'told of the readings'])
        self.assertTrue(all(c['items'] >= 100 for c in result['channels']), result['channels'])
        self.assertEqual(regress.verdict('fans-hub', [result], [])[0], 'same')

    # What the keeper asks the fans' hub, and when, is nowhere else: a pace that slipped, a speed held
    # back, a power supply no longer asked or asked of the hub, a reading told late. Each planted in
    # a copy of this checkout: (the file, the text as it is, the text planted, the channels that must
    # differ, and no other). What the readings are told from is what the keeper read, so a break of
    # the keeper's asking shows there too.
    HUB_BREAKS = (
        ('ledlab/keeper.py', 'next_read = now + 1.0\n                    places = (linkhub.SPEEDS, linkhub.TEMPERATURES) + (',
         'next_read = now + 5.0\n                    places = (linkhub.SPEEDS, linkhub.TEMPERATURES) + (',
         ('asked of the hub', 'told of the readings')),
        ('ledlab/keeper.py', 'BURST = 0.15 ', 'BURST = 1.5 ', ('asked of the hub', 'told of the readings')),
        ('ledlab/keeper.py', 'SUPPLY_AGAIN = 30.0 ', 'SUPPLY_AGAIN = 3.0 ', ('asked of the hub', 'told of the readings')),
        ('ledlab/linkhub.py', 'reply = self.hub.command(question, bytes((place,)), SUPPLY, self.hub.SUPPLY_ANSWER)', 'reply = self.hub.command(question, bytes((place,)))',
         ('asked of the hub', 'told of the readings')),
        ('ledlab/keeper.py', 'plan = {channel: max(LOUD, (kept.plan or {}).get(channel, 0)) for channel in kept.fans}',
         'plan = {channel: (kept.plan or {}).get(channel, 0) for channel in kept.fans}', ('asked of the hub', 'told of the readings')),
        ('ledlab/timewarp.py', 'return [(ch, wanted.get(ch)) for ch in self.fans if wanted.get(ch) != self.sent.get(ch)]',
         'return [(ch, wanted.get(ch)) for ch in self.fans]', ('asked of the hub', 'told of the readings')),
        ('ledlab/psu.py', '        stop.wait(1)\n', '        stop.wait(5)\n', ('told of the readings',)),
        ('ledlab/telemetry.py', 'state.changed.wait(1 if acknowledged == command or name is None else 0.1)', 'state.changed.wait(5)',
         ('told of the fans',)),
        ('ledlab/telemetry.py', 'if sent == numbers:', 'if sent:', ('told of the fans',)),
    )

    def test_a_slower_pace_a_speed_held_back_and_a_supply_not_asked_differ(self):
        base = self.snapshot()
        old = regress.Tree(base, 'here', 0)
        for n, (path, before, after, channels) in enumerate(self.HUB_BREAKS):
            with self.subTest(path=path, planted=after):
                planted = self.folder / f'hub-planted-{n}'
                shutil.copytree(base, planted)
                text = (planted / path).read_text()
                self.assertEqual(text.count(before), 1, f'{path} no longer has the line this break was planted on: '
                                                        'plant it where that is done now')
                (planted / path).write_text(text.replace(before, after))
                result = regress.run_unit(TOOL, regress.Unit('fans-hub', '', 1), old,
                                          regress.Tree(planted, 'planted', 0), 40, self.folder / f'hub-run-{n}')
                kind, lines = regress.verdict('fans-hub', [result], [])
                self.assertEqual(kind, 'differs', lines)
                self.assertEqual(tuple(c['name'] for c in result['channels'] if regress.channel_differs(c)), channels, lines)

    def test_what_the_app_and_the_viewer_answer_of_a_made_up_pc_is_drawn_alike(self):
        tree = regress.Tree(self.snapshot(), 'here', 0)
        result = regress.run_unit(TOOL, regress.Unit('answers', '', 1), tree, tree, 40, self.folder)
        self.assertEqual((result['old']['state'], result['new']['state']), ('ran', 'ran'), result['new'].get('why'))
        asked = len(regress.APP_ASKED), len(regress.VIEWER_ASKED) + 7       # and the seven events a stream is sent first
        self.assertEqual([(c['name'], c['items']) for c in result['channels']],
                         [('a keyboard alone: the app', asked[0]), ('a keyboard alone: the viewer', asked[1]),
                          ('every part: the app', asked[0]), ('every part: the viewer', asked[1])])
        self.assertEqual(regress.verdict('answers', [result], [])[0], 'same')

    # What a PC is put together of, as the app and the viewer say it: a fan's name, the order the
    # lights are listed in, the power supply's name and the channel it is read from, the strip's name
    # and its length. One of each changed, planted in a copy of this checkout: (the file, the text as
    # it is, the text planted, the channels that must differ, and no other). The viewer of a PC with
    # a keyboard alone names the twelve fans too, and says nothing else of them. The two names are a
    # PC's own, and where its folder says nothing they are the sample build's (ledlab/build.py): that
    # file is where they are kept, so that is where they are changed.
    EVERY_PART, KEYBOARD_ALONE = ('every part: the app', 'every part: the viewer'), 'a keyboard alone: the viewer'
    ANSWER_BREAKS = (
        ('ledlab/linkmap.py', '1:  ("Rear Exhaust",        "qx", 0.93, 0.20),', '1:  ("Rear Exhaust Fan",    "qx", 0.93, 0.20),',
         (KEYBOARD_ALONE,) + EVERY_PART),
        ('ledlab/linkmap.py', '    15: ("Side Top Intake",     "qx", 0.55, 0.18),\n    18: ("Side Middle Intake",  "qx", 0.55, 0.50),\n',
         '    18: ("Side Middle Intake",  "qx", 0.55, 0.50),\n    15: ("Side Top Intake",     "qx", 0.55, 0.18),\n', EVERY_PART),
        ('ledlab/sample-build.json', '"power-supply": "HX1500i SHIFT"', '"power-supply": "HX1200i SHIFT"', EVERY_PART[:1]),
        ('ledlab/telemetry.py', "'rpm': sensors.get('25', {})", "'rpm': sensors.get('24', {})", EVERY_PART[:1]),
        ('ledlab/fan_map.py', 'for channel in (*STRAND_ORDER, 25)', 'for channel in (*STRAND_ORDER, 24)', EVERY_PART[1:]),
        ('ledlab/sample-build.json', '"case-strip": "FRAME 5000D front ARGB strip"', '"case-strip": "a front ARGB strip"', EVERY_PART[1:]),
        ('ledlab/lighting_layout.py', "[('strip', 13), ('downstream', led_count - 13,", "[('strip', 12), ('downstream', led_count - 12,",
         EVERY_PART[1:]),
    )

    def planted(self, base, n, path, before, after):
        """A copy of the tree `base` with `after` in place of `before` in the file `path`."""
        tree = self.folder / f'planted-{n}'
        shutil.copytree(base, tree)
        text = (tree / path).read_text()
        self.assertEqual(text.count(before), 1, f'{path} no longer has the line this break was planted on: '
                                                'plant it where that is kept now')
        (tree / path).write_text(text.replace(before, after))
        return regress.Tree(tree, 'planted', 0)

    def shown(self, surface, old, new, n):
        """One surface of `old` against `new`: (its verdict, the channels that differ, the verdict's lines)."""
        result = regress.run_unit(TOOL, regress.Unit(surface, '', 1), old, new, 40, self.folder / f'{surface}-run-{n}')
        kind, lines = regress.verdict(surface, [result], [])
        return kind, tuple(c['name'] for c in result['channels'] if regress.channel_differs(c)), lines

    def test_a_name_a_number_or_the_order_of_what_a_pc_has_changed_shows_in_the_answers(self):
        base = self.snapshot()
        old = regress.Tree(base, 'here', 0)
        for n, (path, before, after, channels) in enumerate(self.ANSWER_BREAKS):
            with self.subTest(path=path, planted=after):
                kind, differ, lines = self.shown('answers', old, self.planted(base, n, path, before, after), n)
                self.assertEqual((kind, differ), ('differs', channels), lines)

    # Where the twelve fans stand while the 3D page has saved no layout is each look's own copy, and
    # no surface that stands them by a saved layout draws it. A fan turned in each copy, planted in a
    # copy of this checkout: (the file, the text as it is, the text planted, the look that must differ,
    # and no other).
    NO_LAYOUT_BREAKS = (
        ('ledlab/rig_ember.py', '(13, (0.0, 0.0, 0.0)), (15, (0.0, 0.0, 0.0)), (18, (0.0, 0.0, 0.0)),',
         '(13, (0.0, 0.0, 5.0)), (15, (0.0, 0.0, 0.0)), (18, (0.0, 0.0, 0.0)),', 'ember'),
        ('ledlab/rig_beads.py', 'COPY = {ch: (FAN_MM[ch], _turn(TURN[FACING[ch]])) for ch in FACING}',
         "COPY = {ch: (FAN_MM[ch], _turn(TURN['y' if ch == 13 else FACING[ch]])) for ch in FACING}", 'beads'),
        ('ledlab/rig_firefly.py', '13: (0, 0, 0), 15: (0, 0, 0), 18: (0, 0, 0), 3: (-90, 0, 0), 5: (-90, 0, 0)}',
         '13: (0, 0, 5), 15: (0, 0, 0), 18: (0, 0, 0), 3: (-90, 0, 0), 5: (-90, 0, 0)}', 'firefly'),
    )

    def test_a_looks_own_copy_of_where_the_fans_stand_shows_only_where_no_layout_is_saved(self):
        base = self.snapshot()
        old = regress.Tree(base, 'here', 0)
        kind, differ, lines = self.shown('rig-scenes-no-layout', old, old, 'alike')
        self.assertEqual((kind, differ), ('same', ()), lines)
        for n, (path, before, after, look) in enumerate(self.NO_LAYOUT_BREAKS):
            with self.subTest(path=path, planted=after):
                new = self.planted(base, f'no-layout-{n}', path, before, after)
                kind, differ, lines = self.shown('rig-scenes-no-layout', old, new, n)
                self.assertEqual((kind, differ), ('differs', (look, f'{look} over minutes')), lines)
                self.assertEqual(self.shown('rig-scenes', old, new, n)[:2], ('same', ()))     # stood by the saved layout: not drawn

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

    def test_tools_regress_says_why_a_side_failed_and_calls_nothing_cut_short_identical(self):
        crash = ' if t < 0.2 else 1 / 0'               # the wave scene fails at its 8th frame
        done = self.front(self.flat('old'), self.flat('crashing', crash))
        self.assertEqual(done.returncode, 1)
        self.assertEqual(done.stdout, 'still      identical over 20 frames\n')       # never "wave ... identical"
        self.assertIn('ZeroDivisionError', done.stderr)
        self.assertEqual(done.stderr.strip().splitlines()[-1], 'AssertionError: worker failed')

    def stuck(self):
        """A tree whose surface `follow` never ends: its sides wait forever as they load it."""
        tree = self.folder / 'stuck'
        if not tree.exists():
            (tree / 'ledlab').mkdir(parents=True)
            (tree / 'ledlab' / '__init__.py').write_text('')
            (tree / 'ledlab' / 'follow.py').write_text('import threading\nthreading.Event().wait()\n')
        return tree

    def test_a_stop_kills_the_running_sides(self):
        side = regress.Tree(self.stuck(), 'stuck', 0)
        regress.Live.begin()
        outcome, running = {}, []
        worker = threading.Thread(target=lambda: outcome.update(result=regress.run_unit(
            TOOL, regress.Unit('follow', '', 1), side, side, 5, self.folder / 'run')), daemon=True)
        worker.start()
        try:
            with regress.Live.changed:          # both sides started: no sleeping, a wait on the start itself
                self.assertTrue(regress.Live.changed.wait_for(lambda: len(regress.Live.processes) == 2, timeout=60))
                running = list(regress.Live.processes)
            regress.Live.stop(143)
            worker.join(timeout=60)
            self.assertFalse(worker.is_alive())
            self.assertEqual({outcome['result'][s]['state'] for s in ('old', 'new')}, {'died'})
            self.assertEqual(regress.Live.processes, set())
            with self.assertRaises(regress.Stopped):            # and nothing starts after a stop
                regress.spawn(TOOL, side, regress.Unit('follow', '', 1), 5, self.folder / 'run', 'old', False)
        finally:
            for process in running:
                if process.poll() is None:
                    process.kill()
            regress.Live.begin()

    def test_a_stopped_run_ends_its_sides_and_leaves_no_folder(self):
        """SIGTERM and Ctrl-C (SIGINT) in the middle of a surface whose sides never finish:
        the run ends at once, says so by its exit code, and its temporary folder is gone."""
        tree = self.stuck()
        for sent, code in ((signal.SIGTERM, 143), (signal.SIGINT, 130)):
            temporary = self.folder / f'tmp-{sent}'
            temporary.mkdir()
            run = subprocess.Popen([sys.executable, '-u', str(TOOL), '--old', str(tree), '--new', str(tree), '--only',
                                    'follow', '--no-stamp', '--jobs', '2'], stdout=subprocess.PIPE, text=True,
                                   env={**os.environ, 'TMPDIR': str(temporary)}, cwd=self.folder,
                                   start_new_session=True)
            try:
                first = run.stdout.readline()           # the run has begun
                self.assertTrue(first.startswith('regress: '), first)
                run.send_signal(sent)                   # to the run alone: ending its sides is its own job
                self.assertEqual(run.wait(timeout=60), code)
            finally:
                try:
                    os.killpg(run.pid, signal.SIGKILL)  # whatever a broken run left, its sides too
                except (ProcessLookupError, PermissionError):
                    pass
                run.wait()
                run.stdout.close()
            self.assertEqual(list(temporary.iterdir()), [])

    def test_tools_regress_says_what_it_always_said(self):
        same = self.front(self.flat('old'), self.flat('new'))
        self.assertEqual(same.returncode, 0, same.stderr)
        self.assertEqual(same.stdout, 'still      identical over 20 frames\nwave       identical over 20 frames\nALL IDENTICAL\n')
        changed = self.front(self.folder / 'old', self.flat('later', ' if t < 0.25 else (i, 0.0, 0.0)'))
        self.assertEqual(changed.returncode, 1)
        self.assertEqual(changed.stdout, 'still      identical over 20 frames\n')
        self.assertEqual(changed.stderr.strip().splitlines()[-1], 'AssertionError: wave: float buffer differs at frame 9')


# A follow.py of a few lines: what the surface `follow` asks of ledlab/follow.py, with BLUE in each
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


class CommandTests(unittest.TestCase):
    """The command end to end, in a git repository made here: HEAD against its working tree, and
    the verdict, the exit code and the stamp that come of it. A whole run draws every surface and
    takes minutes, so the surfaces are cut to `follow` for these runs, drawn from FOLLOW, and the
    stamp is kept here instead of written (what regress.py hands stamp.record is what is looked at)."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix='regress-command-'))
        self.repo = self.folder / 'repo'
        (self.repo / 'ledlab').mkdir(parents=True)
        (self.repo / 'ledlab' / '__init__.py').write_text('')
        self.follow(3.0)
        env = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't',
               'GIT_COMMITTER_EMAIL': 't@t', 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}
        for args in (('init', '-q', '-b', 'main'), ('add', '-A'), ('commit', '-qm', 'base')):
            subprocess.run(['git', '-C', str(self.repo), *args], env=env, check=True, capture_output=True)
        self.head = subprocess.run(['git', '-C', str(self.repo), 'rev-parse', '--short', 'HEAD'], capture_output=True,
                                   text=True, check=True).stdout.strip()

    def tearDown(self):
        shutil.rmtree(self.folder, ignore_errors=True)

    def follow(self, blue):
        (self.repo / 'ledlab' / 'follow.py').write_text(FOLLOW.format(blue=blue))

    def command(self, *args):
        """(exit code, what it said, what it stamped) of a run with only the surface `follow`."""
        stamped = []

        class Stamp:
            @staticmethod
            def begin(root):
                return {'base': subprocess.run(['git', '-C', str(root), 'rev-parse', 'HEAD'], capture_output=True,
                                               text=True, check=True).stdout.strip()}

            @staticmethod
            def record(root, stage, ok, line, view=None, judge=None):
                stamped.append((stage, ok, line))
                return 'the stamp'
        said = []
        with mock.patch.dict(regress.SURFACES, {'follow': regress.SURFACES['follow']}, clear=True), \
                mock.patch.object(regress, '_stamp_module', lambda root: Stamp):
            code = regress.main(['--new', str(self.repo), '--jobs', '1', '--frames', '20', *args], say=said.append)
        return code, said, stamped

    def verdict(self, said):
        return next(line for line in said if line.startswith(('regress: passed', 'regress: FAILED'))).rsplit(';', 1)[0]

    def test_a_tree_the_same_as_head_passes_and_is_stamped_so(self):
        code, said, stamped = self.command()
        line = f'against HEAD ({self.head}): 1 surface identical, 20 frames'
        self.assertEqual((code, self.verdict(said)), (0, f'regress: passed: {line}'), said)
        self.assertEqual(stamped, [('regress', True, line)])

    def test_a_difference_fails_the_run_and_its_stamp(self):
        self.follow(4.0)
        code, said, stamped = self.command()
        line = f'against HEAD ({self.head}): 0 surfaces identical, 1 differs unexpectedly (follow), 20 frames'
        self.assertEqual((code, self.verdict(said)), (1, f'regress: FAILED: {line}'), said)
        self.assertEqual(stamped, [('regress', False, line)])

    def test_a_difference_it_was_told_to_expect_passes(self):
        self.follow(4.0)
        code, said, stamped = self.command('--expect', 'follow')
        line = f'against HEAD ({self.head}): 0 surfaces identical, 1 differs as expected (follow), 20 frames'
        self.assertEqual((code, self.verdict(said)), (0, f'regress: passed: {line}'), said)
        self.assertEqual(stamped, [('regress', True, line)])

    def test_a_part_of_the_run_says_its_verdict_and_stamps_nothing(self):
        self.follow(4.0)
        code, said, stamped = self.command('--only', 'follow')
        self.assertEqual((code, stamped), (1, []), said)
        self.assertTrue(self.verdict(said).startswith('regress: FAILED: '), said)
        self.assertIn('regress: no stamp written (only some surfaces were compared)', said)


if __name__ == '__main__':
    unittest.main()
