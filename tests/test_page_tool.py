"""tools/verify/page.py's own logic on small made-up pictures and reports: the lit share,
the picture diff and its marks, a shoot's verdict, compare's verdict and where it may put
its pictures, the stamp's reach, which runs compare stamps and the old tree it names, the
painting and the canvas's made-up readings, and the wait for the screen saver; and the
shooter's own looks at it (page_shot.mjs, with a made-up playwright-core). No browser and
no app: nothing here draws or reads this PC, and the one viewer started is from a made-up
broken tree that never listens."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from unittest import mock

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools' / 'verify'))
import page  # noqa: E402

BACKDROP = (8, 9, 11)           # the page's own dark backdrop (case-view.js)
# The two warnings every load of the page gives in this headless Chromium (page.HARMLESS).
HARMLESS = ['warning: THREE.WebGLRenderer: KHR_parallel_shader_compile extension not supported. [http://127.0.0.1:9/assets/three/three.core.min.js]',
            'warning: [.WebGL-0x1f540017ee00]GL Driver Message (OpenGL, Performance, GL_CLOSE_PATH_NV, High): GPU stall due to ReadPixels [http://127.0.0.1:9/case]']
ENV = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't',
       'GIT_COMMITTER_EMAIL': 't@t', 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}


def picture(size=(8, 6), fill=BACKDROP, dots=()):
    """A small picture: `fill` everywhere but at `dots` ({(x, y): (r, g, b)})."""
    image = Image.new('RGB', size, fill)
    for spot, colour in dict(dots).items():
        image.putpixel(spot, colour)
    return image


class Folder:
    def __init__(self, case):
        self.scratch = tempfile.TemporaryDirectory()
        case.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name)

    def save(self, name, image):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path)
        return path


class LitShareTests(unittest.TestCase):
    def test_a_pixel_is_lit_above_the_backdrop_and_the_stage_behind_it(self):
        image = picture((10, 10), dots={(x, 0): (200, 40, 40) for x in range(10)} | {(x, 1): (0, 0, page.LIT_LEVEL + 1) for x in range(5)})
        self.assertAlmostEqual(page.lit_share(image), .15)
        # The stage's brightest corner (#0d1618) and the level itself are dark.
        self.assertEqual(page.lit_share(picture((4, 4), fill=(13, 22, page.LIT_LEVEL))), 0)
        self.assertEqual(page.lit_share(picture((4, 4), fill=(255, 255, 255))), 1)

    def test_it_reads_a_picture_from_its_path(self):
        folder = Folder(self)
        path = folder.save('pc.png', picture((4, 2), dots={(0, 0): (90, 90, 90), (3, 1): (0, 90, 0)}))
        self.assertAlmostEqual(page.lit_share(path), .25)


class DifferenceTests(unittest.TestCase):
    def test_the_same_picture_has_no_change(self):
        facts, mask = page.difference(picture(dots={(1, 1): (90, 0, 0)}), picture(dots={(1, 1): (90, 0, 0)}))
        self.assertEqual((facts['pixels'], facts['changed'], facts['largest'], facts['box']), (0, 0, 0, None))
        self.assertIsNone(mask.getbbox())

    def test_a_move_beyond_the_tolerance_is_a_change_and_one_within_it_is_not(self):
        old = picture(dots={(2, 3): (100, 100, 100), (5, 1): (100, 100, 100)})
        new = picture(dots={(2, 3): (100, 100 + page.TOLERANCE + 1, 100), (5, 1): (100 - page.TOLERANCE, 100, 100)})
        facts, mask = page.difference(old, new)
        self.assertEqual((facts['pixels'], facts['moved']), (1, 2))
        self.assertAlmostEqual(facts['changed'], 1 / 48)
        self.assertEqual(facts['largest'], page.TOLERANCE + 1)          # the largest move counts every pixel, changed or not
        self.assertEqual(facts['box'], [2, 3, 3, 4])
        self.assertEqual(mask.getpixel((2, 3)), 255)
        self.assertEqual(mask.getpixel((5, 1)), 0)
        # With no tolerance both are changes.
        self.assertEqual(page.difference(old, new, tolerance=0)[0]['pixels'], 2)

    def test_pictures_of_different_sizes_are_wholly_changed(self):
        facts, mask = page.difference(picture((8, 6)), picture((6, 8)))
        self.assertEqual((facts['changed'], facts['pixels'], facts['largest'], facts['old_size'], facts['size']), (1.0, 48, 255, [8, 6], [6, 8]))
        self.assertEqual(mask.size, (6, 8))

    def test_the_marked_picture_shows_the_changes_on_a_dimmed_copy(self):
        new = picture((20, 20), fill=(200, 200, 200))
        mask = Image.new('L', (20, 20), 0)
        mask.putpixel((10, 10), 255)
        out = page.marked(new, mask)
        self.assertEqual(out.size, (20, 20))
        self.assertEqual(out.getpixel((10, 10)), (255, 0, 200))
        self.assertEqual(out.getpixel((12, 12)), (255, 0, 200))           # grown, so one pixel can be seen
        self.assertEqual(out.getpixel((10, 1)), (80, 80, 80))             # dimmed, outside the frame
        self.assertEqual(out.getpixel((10, 4)), (255, 230, 0))            # the frame round the changes
        # Nothing changed: only the dimmed copy.
        self.assertEqual(page.marked(new, Image.new('L', (20, 20), 0)).getcolors(), [(400, (80, 80, 80))])


class DiffFolderTests(unittest.TestCase):
    def test_tabs_are_paired_by_name_and_reported_in_the_pages_order(self):
        old, new, out = Folder(self), Folder(self), Folder(self)
        for name in ('mouse', 'pc', 'desk', 'back'):
            old.save(f'{name}.png', picture(dots={(1, 1): (50, 50, 50)}))
        new.save('pc.png', picture(dots={(1, 1): (50, 50, 50)}))
        new.save('desk.png', picture(dots={(1, 1): (50, 50, 50), (4, 4): (255, 0, 0)}))
        new.save('mouse.png', picture(dots={(1, 1): (50, 50, 50 + page.TOLERANCE)}))     # within the tolerance
        new.save('extra.png', picture())
        report = page.diff_folders(old.root, new.root, out.root / 'marks')
        self.assertEqual([one['view'] for one in report['views']], ['pc', 'back', 'desk', 'mouse', 'extra'])
        self.assertEqual((report['changed'], report['same'], report['missing']), (['desk'], ['pc', 'mouse'], ['back', 'extra']))
        self.assertFalse(report['ok'])
        desk = next(one for one in report['views'] if one['view'] == 'desk')
        self.assertEqual((desk['pixels'], desk['largest'], desk['box']), (1, 255 - BACKDROP[0], [4, 4, 5, 5]))     # red where the backdrop was
        self.assertEqual(sorted(path.name for path in (out.root / 'marks').iterdir()), [page.MARK, 'desk.png'])      # marks only where something changed
        self.assertEqual(desk['marked'], str(out.root / 'marks' / 'desk.png'))
        self.assertEqual({one['view']: one['only_in'] for one in report['views'] if 'only_in' in one}, {'back': 'old', 'extra': 'new'})
        self.assertEqual(report['slight'], ['mouse'])
        self.assertEqual(report['summary'], f'1 of 3 tabs changed (desk); within the tolerance of {page.TOLERANCE}: mouse; 2 drawn on one side only (back, extra)')
        json.dumps(report)                                                # it is plain JSON

    def test_a_mark_left_from_an_earlier_diff_goes_and_the_pictures_are_never_written_over(self):
        old, new = Folder(self), Folder(self)
        old.save('pc.png', picture())
        new.save('pc.png', picture())
        marks = old.root / 'marks'
        page.diff_folders(old.root, new.root, marks)                      # the folder is the tool's from now on
        (marks / 'pc.png').write_bytes(b'from before')
        self.assertEqual(page.diff_folders(old.root, new.root, marks)['same'], ['pc'])
        self.assertFalse((marks / 'pc.png').exists())
        with self.assertRaises(page.Trouble):
            page.diff_folders(old.root, new.root, new.root)
        self.assertTrue((new.root / 'pc.png').exists())

    def test_a_folder_the_tool_did_not_make_is_never_emptied(self):
        # compare never deletes whatever stands at --out/old and --out/new.
        theirs = Folder(self)
        theirs.save('pc.png', picture())
        (theirs.root / 'notes.txt').write_text('mine')
        with self.assertRaises(page.Trouble):
            page.own_folder(theirs.root)
        self.assertEqual(sorted(path.name for path in theirs.root.iterdir()), ['notes.txt', 'pc.png'])
        ours = page.own_folder(theirs.root / 'pictures')                  # made here: marked
        (ours / 'pc.png').write_bytes(b'old picture')
        (ours / 'world.json').write_text('{}')
        page.own_folder(ours)
        self.assertEqual(sorted(path.name for path in ours.iterdir()), [page.MARK, 'world.json'])     # only its pictures go
        empty = theirs.root / 'empty'
        empty.mkdir()
        self.assertEqual(page.own_folder(empty), empty)                   # an empty folder is taken
        with self.assertRaises(page.Trouble):
            page.own_folder(theirs.root / 'notes.txt')

    def test_two_alike_folders_are_ok(self):
        old, new = Folder(self), Folder(self)
        for name in page.VIEWS:
            old.save(f'{name}.png', picture())
            new.save(f'{name}.png', picture())
        report = page.diff_folders(old.root, new.root, old.root / 'marks')
        self.assertTrue(report['ok'])
        self.assertEqual((report['changed'], report['same']), ([], list(page.VIEWS)))
        self.assertEqual(report['summary'], '0 of 9 tabs changed')


def shot(folder, views, **page_facts):
    """A page_shot.mjs report: every tab drawn well unless a tab's dict says otherwise."""
    report = {'url': 'http://127.0.0.1:9/case', 'size': [16, 9], 'scale': 1, 'phone': False, 'ready': True, 'ready_ms': 900, 'failed': False,
              'error': '', 'lost': 0, 'console': HARMLESS,
              'page_errors': [], 'bad_responses': [], 'blocked': [], 'events': {}, 'missing_events': [], 'views_on_page': [], 'views': [],
              'slow_peak': 0, 'timings': {}}
    report.update(page_facts)
    for view, facts in views.items():
        image = facts.pop('image', picture((16, 9), fill=(120, 120, 120)))
        drawn = folder.save(f'{view}.png', image) if image is not None else None
        report['views'].append({'view': view, 'pressed': True, 'reached': True, 'under': '', 'failed': False, 'error': '', 'lost': 0, 'console': [],
                                'page_errors': [], 'picture': str(drawn) if drawn else None, 'canvas': [16, 9], 'slow_peak': 0, 'missing': False, 'ms': 600, **facts})
    return report


class JudgeShotTests(unittest.TestCase):
    def test_a_page_that_drew_every_tab_is_ok_and_the_two_warnings_of_every_load_do_not_count(self):
        folder = Folder(self)
        report = page.judge_shot(shot(folder, {'pc': {'console': HARMLESS}, 'desk': {}}))
        self.assertTrue(report['ok'])
        self.assertEqual(report['summary'], '2 tab(s) looked at, none failed')
        self.assertEqual(report['shape'], 'desktop 16×9, still')
        self.assertEqual([(one['view'], one['ok'], one['lit']) for one in report['views']], [('pc', True, 1.0), ('desk', True, 1.0)])
        json.dumps(report)

    def test_each_trouble_of_a_tab_is_named_on_that_tab(self):
        folder = Folder(self)
        dark = picture((16, 9), dots={(x, 0): (200, 200, 200) for x in range(4)})       # 4 of 144 pixels lit: under the least
        report = page.judge_shot(shot(folder, {
            'pc': {'failed': True, 'error': 'The graphics were interrupted.'},
            'front': {'lost': 1},
            'back': {'console': ['error: Uncaught TypeError: x is undefined [http://127.0.0.1:9/assets/case-view.js]']},
            'second': {'page_errors': ['TypeError: x is undefined']},
            'desk': {'pressed': False},
            'second-front': {'reached': False, 'under': 'canvas', 'pressed': False, 'image': None},
            'screen': {'image': dark},
            'keyboard': {'canvas': [12, 7]},
            'mouse': {'slow_peak': .7},
        }))
        problems = {one['view']: one['problems'] for one in report['views']}
        self.assertEqual(problems['pc'], ['the page failed: The graphics were interrupted.'])
        self.assertEqual(problems['front'], ['the WebGL context was lost'])
        self.assertEqual(problems['back'], ['the console said something went wrong'])
        self.assertEqual(problems['second'], ['uncaught errors'])
        self.assertEqual(problems['desk'], ['its button did not stay pressed'])
        self.assertEqual(problems['second-front'], ['a tap on its button lands on canvas, not on the button'])
        self.assertEqual(problems['screen'], ['only 2.8% of the picture is lit: the 3D view drew nothing there'])
        self.assertEqual(problems['keyboard'], ['the 3D view drew at 12 × 7, not 16 × 9: it lowered its quality'])
        self.assertEqual(problems['mouse'], ['slow frames: the page may have lowered its quality'])
        self.assertFalse(report['ok'])
        self.assertEqual(report['summary'], '9 tab(s) looked at, 9 not right (pc, front, back, second, desk, second-front, screen, keyboard, mouse)')

    def test_a_block_of_pure_black_is_a_hole_in_the_drawing(self):
        # Seen once: a black rectangle over half a phone's Desk tab, nothing else wrong.
        folder = Folder(self)
        noisy = picture((64, 64), fill=(120, 120, 120))
        for x in range(16, 32):
            for y in range(16, 32):
                noisy.putpixel((x, y), (0, 0, 0))
        self.assertEqual(page.holes(noisy), 1)
        report = page.judge_shot(shot(folder, {'pc': {'image': noisy}}))
        self.assertEqual(report['views'][0]['problems'], ['1 block(s) of 16 × 16 pixels are pure black: a hole in the drawing'])
        self.assertEqual(report['views'][0]['holes'], 1)
        self.assertEqual(page.holes(picture((64, 64))), 0)                 # the page's backdrop is no hole
        self.assertEqual(page.holes(picture((8, 8), fill=(0, 0, 0))), 0)    # smaller than a block

    def test_a_tab_the_page_does_not_have_and_one_without_a_picture(self):
        folder = Folder(self)
        report = shot(folder, {'pc': {}})
        report['views'].append({'view': 'attic', 'missing': True, 'picture': None})
        report['views'].append({'view': 'desk', 'pressed': True, 'picture': str(folder.root / 'gone.png')})
        problems = {one['view']: one['problems'] for one in page.judge_shot(report)['views']}
        self.assertEqual(problems, {'pc': [], 'attic': ['the page has no such tab'], 'desk': ['no picture was taken']})

    def test_the_pages_own_troubles_fail_it_with_every_tab_right(self):
        folder = Folder(self)
        cases = {'ready': (False, 'the page never stood'), 'lost': (2, 'the page lost its WebGL context 2 time(s)'),
                 'console': (HARMLESS + ['error: GET /assets/x.js 404\n    at a stack line'], '1 message(s) in the console say something went wrong, the first: error: GET /assets/x.js 404'),
                 'crashed': (True, 'the page crashed its tab'),
                 'page_errors': (['boom'], '1 uncaught error(s)'),
                 'blocked': (['POST http://127.0.0.1:9/api/press'], 'the page tried to send 1 request(s) that are not reads (stopped)'),
                 'bad_responses': (['404 http://127.0.0.1:9/assets/x.js'], '1 request(s) failed'),
                 'missing_events': (['machines'], 'the stream never sent machines'),
                 'slow_peak': (.9, 'frames were slow enough for the page to lower its quality')}
        for key, (value, words) in cases.items():
            with self.subTest(key=key):
                report = page.judge_shot(shot(folder, {'pc': {}}, **{key: value}))
                self.assertFalse(report['ok'])
                self.assertEqual(report['problems'], [words])
                self.assertTrue(report['summary'].endswith('; the page: ' + words))
        failed = page.judge_shot(shot(folder, {'pc': {}}, failed=True, error='The fans could not be reached.'))
        self.assertEqual(failed['problems'], ['the page failed: The fans could not be reached.'])
        # No tab at all is no pass.
        empty = page.judge_shot(shot(folder, {}))
        self.assertEqual((empty['ok'], empty['summary']), (False, 'no tab drawn'))

    def test_a_page_with_no_tab_is_right_only_when_it_says_that_nothing_is_drawn(self):
        # A PC whose config names nothing the page draws: no tab to press, one picture of the
        # page as it stands, which need not be lit when the page says in words why.
        folder = Folder(self)
        dark = picture((16, 9))
        bare = {'page': {'tabless': True, 'image': dark}}
        said = page.judge_shot(shot(folder, bare, says_nothing="Nothing to draw: this PC's config names nothing."))
        self.assertTrue(said['ok'])
        self.assertEqual(said['summary'], 'no tab on the page, which was looked at as it stands: it says that nothing is drawn')
        self.assertEqual((said['views'][0]['view'], said['views'][0]['tabless'], said['views'][0]['problems']), ('page', True, []))
        self.assertEqual(said['page']['says_nothing'], "Nothing to draw: this PC's config names nothing.")
        silent = page.judge_shot(shot(folder, {'page': {'tabless': True, 'image': dark}}, says_nothing=''))
        self.assertFalse(silent['ok'])
        self.assertEqual(silent['views'][0]['problems'], ['the page has no tab and does not say that nothing is drawn'])
        self.assertEqual(silent['summary'], 'no tab on the page, which was looked at as it stands: not right')
        # What else can be wrong with a picture is wrong with this one too, and a page that failed has failed.
        failed = page.judge_shot(shot(folder, {'page': {'tabless': True, 'image': dark, 'failed': True, 'error': 'The graphics were interrupted.'}},
                                      says_nothing='Nothing to draw.'))
        self.assertEqual(failed['views'][0]['problems'], ['the page failed: The graphics were interrupted.'])
        # A dark tab of a page that has tabs is still a tab that drew nothing, whatever the page says.
        tabbed = page.judge_shot(shot(folder, {'desk': {'image': dark}}, says_nothing='Nothing to draw.'))
        self.assertEqual(tabbed['views'][0]['problems'], ['only 0.0% of the picture is lit: the 3D view drew nothing there'])
        self.assertFalse(tabbed['views'][0]['tabless'])

    def test_a_phone_picture_must_be_lit_more_than_a_desktop_one(self):
        # A phone's buttons and words fill more of its picture (3.3 % against 0.8 %).
        folder = Folder(self)
        half_dark = picture((16, 9), dots={(x, y): (200, 200, 200) for x in range(16) for y in range(9) if (x + 16 * y) % 25 == 0})     # 6 of 144 lit
        self.assertTrue(page.judge_shot(shot(folder, {'pc': {'image': half_dark.copy()}}))['ok'])
        report = page.judge_shot(shot(folder, {'pc': {'image': half_dark.copy()}}, phone=True))
        self.assertEqual(report['views'][0]['problems'], ['only 4.2% of the picture is lit: the 3D view drew nothing there'])

    def test_a_phone_page_draws_two_device_pixels_to_a_css_pixel_at_most(self):
        folder = Folder(self)
        fine = page.judge_shot(shot(folder, {'pc': {'canvas': [32, 18]}}, scale=3))
        self.assertTrue(fine['ok'])
        lowered = page.judge_shot(shot(folder, {'pc': {'canvas': [24, 13]}}, scale=2))
        self.assertEqual(lowered['views'][0]['problems'], ['the 3D view drew at 24 × 13, not 32 × 18: it lowered its quality'])


def side(ok_views, bad_views=(), shape='desktop 1600×900, moving'):
    views = [{'view': view, 'ok': True} for view in ok_views] + [{'view': view, 'ok': False} for view in bad_views]
    words = f'{len(views)} tab(s) looked at, ' + (f'{len(bad_views)} not right ({", ".join(bad_views)})' if bad_views else 'none failed')
    return {'ok': not bad_views, 'views': views, 'summary': words, 'shape': shape}


def drawn(changed=(), ok=True, missing=()):
    """A diff of nine tabs, `changed` of them changed."""
    same = [view for view in page.VIEWS if view not in changed]
    return {'ok': ok, 'changed': list(changed), 'same': same, 'missing': list(missing),
            'summary': page.diff_words(list(changed), same, list(missing))}


class VerdictTests(unittest.TestCase):
    PHONE = 'phone 390×680, still'

    def both(self, desktop=(), phone=()):
        shots = {'desktop': {'old': side(page.VIEWS), 'new': side(page.VIEWS)},
                 'phone': {'old': side(page.VIEWS, shape=self.PHONE), 'new': side(page.VIEWS, shape=self.PHONE)}}
        return shots, {'desktop': drawn(desktop), 'phone': drawn(phone)}

    def test_a_change_must_be_expected_and_says_its_shape(self):
        shots, diffs = self.both(desktop=['desk', 'keyboard'], phone=['desk'])
        ok, summary, unexpected, unchanged, allowed = page.verdict(shots, diffs)
        self.assertFalse(ok)
        self.assertEqual((unexpected, unchanged), (['desk', 'keyboard'], []))
        self.assertEqual(summary, 'desktop 1600×900, moving: 9 tabs drawn on both, none failed; 2 of 9 tabs changed (desk, keyboard) | '
                                  'phone 390×680, still: 9 tabs drawn on both, none failed; 1 of 9 tabs changed (desk); not expected: desk, keyboard')
        ok, summary, unexpected, unchanged, allowed = page.verdict(shots, diffs, ['desk', 'keyboard'])
        self.assertEqual((ok, unexpected, unchanged, allowed), (True, [], [], ['desk', 'keyboard']))
        self.assertTrue(summary.endswith('; as expected'))
        self.assertTrue(page.verdict(shots, diffs, ['all'])[0])
        self.assertEqual(page.verdict(shots, diffs, ['desk'])[2], ['keyboard'])

    def test_a_tab_named_that_changed_at_no_shape_fails(self):
        # A change never seen is not reported as expected.
        shots, diffs = self.both(desktop=['back'])
        ok, summary, unexpected, unchanged, _ = page.verdict(shots, diffs, ['back', 'screen'])
        self.assertEqual((ok, unexpected, unchanged), (False, [], ['screen']))
        self.assertTrue(summary.endswith('; expected but unchanged: screen'))
        # Seen at one shape is enough: a phone's own camera is the phone's.
        shots, diffs = self.both(desktop=['back'], phone=['back', 'screen'])
        self.assertTrue(page.verdict(shots, diffs, ['back', 'screen'])[0])
        # 'all' asks nothing of any tab, and with nothing changed it still passes.
        self.assertTrue(page.verdict(*self.both(), ['all'])[0])

    def test_nothing_changed_and_everything_drawn_is_ok(self):
        ok, summary, *_ = page.verdict(*self.both())
        self.assertTrue(ok)
        self.assertEqual(summary, 'desktop 1600×900, moving: 9 tabs drawn on both, none failed; 0 of 9 tabs changed | '
                                  'phone 390×680, still: 9 tabs drawn on both, none failed; 0 of 9 tabs changed')

    def test_a_tab_that_failed_on_either_side_at_any_shape_fails_the_compare(self):
        shots, diffs = self.both()
        shots['phone']['new'] = side(page.VIEWS[:7], ['mouse', 'keyboard'], shape=self.PHONE)
        ok, summary, *_ = page.verdict(shots, diffs)
        self.assertFalse(ok)
        self.assertIn('phone 390×680, still: new page: 9 tab(s) looked at, 2 not right (mouse, keyboard); 0 of 9 tabs changed', summary)
        shots, diffs = self.both()
        diffs['desktop'] = drawn(ok=False, missing=['attic'])
        self.assertFalse(page.verdict(shots, diffs, ['all'])[0])


class PaintingTests(unittest.TestCase):
    LIGHTS = {'fan-1': 34, 'fan-3': 18, 'keyboard': 146, 'mouse': 4, 'none-yet': 0}

    def test_the_painting_of_every_light_lights_each_led_in_its_lights_own_colours(self):
        frame = page.every_light(self.LIGHTS, {'AB12-3': 18})['frames'][0]
        self.assertEqual({name: len(colours) for name, colours in frame['this'].items()}, {'fan-1': 34, 'fan-3': 18, 'keyboard': 146, 'mouse': 4})
        self.assertEqual(len(frame['second']['AB12-3']), 18)
        for colours in [*frame['this'].values(), *frame['second'].values()]:
            for colour in colours:
                self.assertEqual(len(colour), 3)
                self.assertTrue(all(type(part) is int and 0 <= part <= 255 for part in colour))
                self.assertEqual(max(colour), 255)                        # full colours: every light is lit
            self.assertEqual(len({tuple(colour) for colour in colours}), len(colours))     # no two LEDs of a light alike
        starts = [tuple(colours[0]) for colours in frame['this'].values()]
        self.assertEqual(len(set(starts)), len(starts))                   # each light starts round the wheel elsewhere
        self.assertEqual(page.every_light(self.LIGHTS), page.every_light(self.LIGHTS))          # the same every time
        self.assertNotIn('second', page.every_light(self.LIGHTS)['frames'][0])

    def test_a_painting_is_fitted_to_the_lights_this_tree_has(self):
        painting = {'frames': [{'this': {'fan-1': [0, 0, 255], 'fan-3': [[255, 0, 0]] * 20, 'mouse': [[1, 2, 3]], 'gone': [9, 9, 9]},
                                'second': {'AB12-3': [[0, 255, 0]] * 18}},
                               {'this': {}}]}
        this, other, notes = page.frame_of(painting, self.LIGHTS, {'AB12-3': 18})
        self.assertEqual(this['fan-1'], [[0, 0, 255]] * 34)
        self.assertEqual(this['fan-3'], [[255, 0, 0]] * 18)
        self.assertEqual(this['mouse'], [[1, 2, 3], [0, 0, 0], [0, 0, 0], [0, 0, 0]])
        self.assertNotIn('gone', this)
        self.assertEqual(other, {'AB12-3': [[0, 255, 0]] * 18})
        self.assertEqual(notes, ['only the first of 2 frames is shown', 'this: fan-3 has 18 lights here, 20 were painted',
                                 'this: mouse has 4 lights here, 1 were painted', "this: no light called 'gone' here, left out"])
        # One frame without "frames", and no other PC.
        this, other, notes = page.frame_of({'this': {'mouse': [5, 5, 5]}}, self.LIGHTS, {})
        self.assertEqual((this, other, notes), ({'mouse': [[5, 5, 5]] * 4}, {}, []))

    def test_a_painting_that_is_not_colours_is_refused(self):
        for painting in ([], {'frames': []}, {'frames': [1]}, {'this': {'mouse': [256, 0, 0]}}, {'this': {'mouse': 'red'}},
                         {'this': {'mouse': [[0, 0]]}}):
            with self.subTest(painting=painting), self.assertRaises(page.Trouble):
                page.frame_of(painting, self.LIGHTS, {})


class MadeUpPcTests(unittest.TestCase):
    """A world may name a made-up PC (`desk`): the viewer is told it, and what the app
    would say holds only its lights."""

    def test_a_world_without_one_stands_the_pc_that_has_everything(self):
        self.assertIsNone(page.made_up({'lights': {}, 'second': None}))
        told = {'case': '7000d', 'devices': []}
        self.assertIs(page.second_of({'second': told}), told)

    def test_a_made_up_pc_is_read_back_whole_or_refused(self):
        desk = {'parts': ['keyboard', 'mouse'], 'drawn': ['monitor'], 'second': False}
        self.assertEqual(page.made_up({'desk': desk}), desk)
        self.assertIsNot(page.made_up({'desk': desk})['parts'], desk['parts'])
        self.assertEqual(page.made_up({'desk': {'parts': [], 'drawn': [], 'second': True}}), {'parts': [], 'drawn': [], 'second': True})
        for wrong in ([], 'keyboard', {'parts': ['keyboard']}, {'parts': 'keyboard', 'drawn': [], 'second': False},
                      {'parts': [1], 'drawn': [], 'second': False}, {'parts': [], 'drawn': [None], 'second': False},
                      {'parts': [], 'drawn': [], 'second': 1}, {'parts': [], 'drawn': [], 'second': False, 'more': 1}):
            with self.subTest(desk=wrong), self.assertRaises(page.Trouble) as raised:
                page.made_up({'desk': wrong})
            self.assertIn('"second": true or false', str(raised.exception))

    def test_a_slaves_map_goes_out_only_where_the_made_up_pc_leads_one(self):
        told = {'case': '7000d', 'devices': []}
        self.assertIsNone(page.second_of({'second': told, 'desk': {'parts': [], 'drawn': [], 'second': False}}))
        self.assertIs(page.second_of({'second': told, 'desk': {'parts': [], 'drawn': [], 'second': True}}), told)
        self.assertIsNone(page.second_of({'second': None, 'desk': {'parts': [], 'drawn': [], 'second': True}}))

    def test_a_painting_keeps_only_that_pcs_lights_without_a_note_for_each(self):
        painting = page.every_light({'fan-1': 34, 'keyboard': 146, 'mouse': 4}, {'AB12-3': 18})
        kept = page.for_lights(painting, {'keyboard': 146, 'mouse': 4})
        self.assertEqual(list(kept['frames'][0]['this']), ['keyboard', 'mouse'])
        self.assertEqual(kept['frames'][0]['second'], painting['frames'][0]['second'])
        self.assertIn('fan-1', painting['frames'][0]['this'])                 # the painting handed in is not changed
        this, _, notes = page.frame_of(kept, {'keyboard': 146, 'mouse': 4}, {'AB12-3': 18})
        self.assertEqual((sorted(this), notes), (['keyboard', 'mouse'], []))
        self.assertEqual(page.for_lights({'this': {'fan-1': [1, 2, 3], 'mouse': [4, 5, 6]}}, {'mouse': 4}), {'this': {'mouse': [4, 5, 6]}})
        for odd in ([], {'frames': []}, {'frames': [1]}, {'this': 'red'}):    # what frame_of refuses is left for it to refuse
            self.assertEqual(page.for_lights(odd, {'mouse': 4}), odd)

    def test_a_tree_whose_viewer_cannot_be_told_what_a_pc_has_is_refused_for_a_made_up_pc(self):
        work = Folder(self).root
        tree = work / 'tree'
        (tree / 'ledlab').mkdir(parents=True)
        (tree / 'ledlab' / '__init__.py').write_text('')
        (tree / 'ledlab' / 'state.py').write_text('LIGHTS = {}\n')
        (tree / 'ledlab' / 'fan_map.py').write_text(
            'STRAND_ORDER, FANS = (), {}\n'
            'class Server:\n'
            '    def __init__(self, address, api_url, layout_path=None):\n'
            "        raise OSError('this viewer was never to be stood up')\n")
        world, paint = work / 'world.json', work / 'paint.json'
        world.write_text(json.dumps({'lights': {}, 'second': None, 'desk': {'parts': ['keyboard'], 'drawn': [], 'second': False}}))
        paint.write_text(json.dumps({'this': {}}))
        with self.assertRaises(page.Trouble) as raised:
            page.Viewer(tree, page.PORTS, paint, world)
        self.assertNotIsInstance(raised.exception, page.Broken)               # no verdict on that tree's page
        self.assertIn('cannot be told what a PC has', str(raised.exception))

    def test_the_world_command_prints_a_made_up_pc_when_asked(self):
        printed = io.StringIO()
        with mock.patch.object(page, 'read_world', return_value={'lights': {}, 'second': None}), contextlib.redirect_stdout(printed):
            self.assertEqual(page.main(['world', '--parts', 'keyboard,mouse', '--drawn', '']), 0)
        self.assertEqual(json.loads(printed.getvalue())['desk'], {'parts': ['keyboard', 'mouse'], 'drawn': [], 'second': False})
        printed = io.StringIO()
        with mock.patch.object(page, 'read_world', return_value={'lights': {}, 'second': None}), contextlib.redirect_stdout(printed):
            self.assertEqual(page.main(['world', '--parts', '', '--second']), 0)
        self.assertEqual(json.loads(printed.getvalue())['desk'], {'parts': [], 'drawn': [], 'second': True})
        printed = io.StringIO()
        with mock.patch.object(page, 'read_world', return_value={'lights': {}, 'second': None}), contextlib.redirect_stdout(printed):
            self.assertEqual(page.main(['world']), 0)
        self.assertNotIn('desk', json.loads(printed.getvalue()))               # no desk said: the PC that has everything


class SaverTests(unittest.TestCase):
    def test_nothing_is_drawn_while_the_screen_saver_shows(self):
        looks, waits, said = iter([True, True, False]), [], []
        self.assertEqual(page.wait_for_saver(showing=lambda: next(looks), wait=waits.append, say=said.append), 2 * page.WAITED)
        self.assertEqual(waits, [page.WAITED, page.WAITED])
        self.assertEqual(len(said), 2)
        self.assertEqual(page.wait_for_saver(showing=lambda: False, wait=waits.append, say=said.append), 0)

    def test_it_gives_up_after_the_limit_and_says_why(self):
        waits = []
        with self.assertRaises(page.Trouble) as raised:
            page.wait_for_saver(limit=60, showing=lambda: True, wait=waits.append, say=lambda _: None)
        self.assertEqual(len(waits), 3)
        self.assertIn('screen saver', str(raised.exception))


# A made-up playwright-core for tools/verify/page_shot.mjs: no browser. Each call is written
# to FAKE_LOG; the screen saver starts (FAKE_FLAG is made) as the blank page waits its 1.2 s
# before the page; the page says it failed, so a shooter that goes on loads it and ends; and
# once the browser is closed every call fails, a wait under way too, as Playwright's do.
FAKE_PLAYWRIGHT = r"""
const fs = require('node:fs');
const say = what => fs.appendFileSync(process.env.FAKE_LOG, what + '\n');
let closed = false;
const waiting = new Set();
const gone = () => new Error('Target page, context or browser has been closed');
const call = (what, value) => {say(what); return closed ? Promise.reject(gone()) : Promise.resolve(value);};
const failed = {ready: false, failed: true, error: 'made up', lost: 0, peak: 0, highest: 0, slowFrames: 0, frames: 0, canvas: null, pressed: []};
const page = {
  on: () => {}, addInitScript: () => call('addInitScript'), screenshot: () => call('screenshot'),
  goto: url => call('goto ' + url), evaluate: () => call('evaluate', failed),
  waitForTimeout: ms => {
    say('waitForTimeout ' + ms);
    if (!fs.existsSync(process.env.FAKE_FLAG)) fs.writeFileSync(process.env.FAKE_FLAG, '');
    if (closed) return Promise.reject(gone());
    return new Promise((resolve, reject) => {
      const one = {reject, timer: setTimeout(() => {waiting.delete(one); resolve();}, ms)};
      waiting.add(one);
    });
  },
};
const context = {clock: {install: () => call('install'), pauseAt: () => call('pauseAt'), runFor: () => call('runFor'), fastForward: () => call('fastForward')},
  route: () => call('route'), newPage: () => call('newPage', page), newCDPSession: () => call('cdp', {send: () => call('send'), on: () => {}})};
const browser = {version: () => 'made up', newContext: () => call('newContext', context),
  close: () => {
    say('close'); closed = true;
    for (const one of waiting) {clearTimeout(one.timer); one.reject(gone());}
    waiting.clear();
    return Promise.resolve();
  }};
module.exports = {chromium: {launch: () => call('launch', browser)}};
"""


class ShooterTests(unittest.TestCase):
    """page_shot.mjs itself, run by node with a made-up playwright-core and a made-up look at
    the screen saver (PAGE_SAVER_CHECK): no browser."""

    def test_the_screen_saver_is_looked_at_while_chromium_is_up_and_stops_the_drawing(self):
        # Looked at only before each tab, 15 to 25 s would go by without a look around each
        # shoot's start-up. A look comes about once a second (LOOK_MS): before the 1.2 s the
        # blank page waits are over.
        work = Folder(self).root
        module = work / 'node_modules' / 'playwright-core' / 'index.js'
        module.parent.mkdir(parents=True)
        module.write_text(FAKE_PLAYWRIGHT)
        log, flag, looks = work / 'calls.txt', work / 'saver-shows', work / 'looks.txt'
        env = dict(os.environ, PAGE_PLAYWRIGHT=str(work / 'node_modules') + '/', PAGE_CHROMIUM=str(work / 'chrome'), FAKE_LOG=str(log),
                   FAKE_FLAG=str(flag), PAGE_SAVER_CHECK=f'echo look >> "{looks}"; test -e "{flag}"')
        asked = {'url': 'http://127.0.0.1:9/case', 'out': str(work / 'pictures')}
        done = subprocess.run(['node', str(page.SHOOTER), json.dumps(asked)], capture_output=True, text=True, env=env)
        report = json.loads(done.stdout.splitlines()[-1])
        calls = log.read_text().splitlines()
        self.assertEqual(report['could_not_run'], 'drawing on a blank page: the screen saver started', done.stderr)
        self.assertNotIn('goto http://127.0.0.1:9/case', calls)            # the page was never drawn
        self.assertEqual(calls[-1], 'close')
        self.assertEqual(len(looks.read_text().splitlines()), 2)            # before Chromium started, and once while it was up


class ProgramsTests(unittest.TestCase):
    """The shooter's two programs: asked of ledlab/pictures.py in a process of its own, here a
    made-up one, and handed to the shooter in its variables."""

    def answer(self, said, code=0):
        asked = []

        def run(command, **more):
            asked.append((command, more.get('cwd')))
            return subprocess.CompletedProcess(command, code, said, 'a note on stderr')
        return asked, run

    def test_the_answer_goes_into_the_shooter_s_environment(self):
        env = {'PAGE_PLAYWRIGHT': '/made/up/node_modules/playwright-core', 'PAGE_CHROMIUM': '/made/up/chrome'}
        asked, run = self.answer(json.dumps({'whole': True, 'playwright': env['PAGE_PLAYWRIGHT'], 'chromium': env['PAGE_CHROMIUM'],
                                             'words': 'both there'}) + '\n')
        said = []
        self.assertEqual(page.programs(run=run, say=said.append), env)
        self.assertEqual(asked, [([sys.executable, '-m', 'ledlab.pictures', '--json'], page.REPO)])
        self.assertEqual(said, [])
        with mock.patch.object(page, 'programs', return_value=env):
            made = page.drawing_env(False, find=lambda: 'pci-0000_0a_00_0')
        self.assertEqual({name: made[name] for name in (*env, 'DRI_PRIME')}, {**env, 'DRI_PRIME': 'pci-0000_0a_00_0'})

    def test_a_missing_program_is_no_verdict_and_is_said_in_that_module_s_words(self):
        _, run = self.answer(json.dumps({'whole': False, 'playwright': None, 'chromium': None,
                                         'words': 'Its Chromium is not there.\npython3 -m ledlab.pictures install puts them there.'}), code=1)
        said = []
        with self.assertRaises(page.CouldNotRun) as raised:
            page.programs(run=run, say=said.append)
        self.assertIn('nothing was drawn:\nIts Chromium is not there.\npython3 -m ledlab.pictures install puts them there.', str(raised.exception))
        self.assertEqual(said, [str(raised.exception)])                       # a person reads it in plain lines too
        for said in ('', 'not json', '{"whole": true}'):
            with self.subTest(said=said), self.assertRaises(page.CouldNotRun) as raised:
                page.programs(run=self.answer(said, code=1)[1], say=lambda _: None)
            self.assertIn('said nothing that reads', str(raised.exception))
        with mock.patch.object(page, 'programs', side_effect=page.CouldNotRun('missing')), self.assertRaises(page.CouldNotRun):
            page.drawing_env(True, find=lambda: self.fail('no card is looked for'))


class StampTests(unittest.TestCase):
    def repo(self, files):
        folder = Folder(self)
        git = lambda *args: subprocess.run(['git', '-C', str(folder.root), *args], capture_output=True, text=True, env=ENV, check=True)
        git('init', '-q', '-b', 'main')
        for name, text in files.items():
            (folder.root / name).parent.mkdir(parents=True, exist_ok=True)
            (folder.root / name).write_text(text)
        git('add', '-A')
        git('commit', '-qm', 'base')
        old = os.environ.copy()
        os.environ.update(ENV)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(old)))
        return folder.root

    def test_a_folder_that_is_not_a_working_trees_top_gets_no_stamp(self):
        folder = Folder(self)
        said = []
        stamp = page.Stamp(folder.root, say=said.append)
        self.assertIsNone(stamp.root)
        self.assertTrue(stamp.end(True, 'nothing', seen=[]).startswith('no stamp'))
        self.assertEqual(len(said), 1)

    def test_shoot_stamps_only_a_tree_it_is_told(self):
        # shoot never stamps this checkout whatever page it looked at.
        said = []
        stamp = page.Stamp(None, say=said.append)
        self.assertEqual(stamp.end(True, 'nine tabs', seen=[]), 'no stamp: shoot stamps only a tree named with --root')

    def test_a_stamp_vouches_for_the_page_files_the_page_loaded_and_no_others(self):
        root = self.repo({'ledlab/case-view.js': '// a page\n', 'ledlab/fan_map.py': 'A = 1\n', 'ledlab/case-unused.js': '// x\n'})
        for name, text in (('ledlab/case-view.js', '// a changed page\n'), ('ledlab/fan_map.py', 'A = 2\n'), ('ledlab/case-unused.js', '// y\n')):
            (root / name).write_text(text)
        stamp = page.Stamp(root, say=lambda _: None)
        seen = page.page_files(['/case', '/assets/case-view.js', '/assets/three/three.module.min.js', '/api/stream', '/api/layout'])
        self.assertEqual(seen, {'ledlab/case-view.html', 'ledlab/case-view.js', 'ledlab/vendor/three/three.module.min.js'})
        held = json.loads(Path(stamp.end(False, '1 of 9 tabs changed (pc), not expected: pc', seen=seen)).read_text())
        self.assertEqual((held['stage'], held['ok'], held['summary']), ('page', False, '1 of 9 tabs changed (pc), not expected: pc'))
        self.assertNotIn(held['changed']['ledlab/case-view.js'], ('unseen', None))
        self.assertEqual(held['changed']['ledlab/fan_map.py'], 'unseen')          # the viewer's Python: not this check's to vouch for
        self.assertEqual(held['changed']['ledlab/case-unused.js'], 'unseen')      # a module the page never loaded
        self.assertEqual(held['judge'], 'tree')       # these checks are not that folder's HEAD

    def test_the_page_files_are_those_the_viewer_serves_them_from(self):
        self.assertEqual(page.page_files(['/case/', '/assets/fan-layout.js', '/assets/three/OrbitControls.js', '/assets/x/y.js', '/assets/case.css',
                                          '/health', '/map']),
                         {'ledlab/case-view.html', 'ledlab/fan-layout.js', 'ledlab/vendor/three/OrbitControls.js'})


class CompareStampTests(unittest.TestCase):
    """Which runs of compare and shoot are stamped, the old tree compare names, and what a
    page stamp vouches for, with made-up viewers and a made-up shooter (no browser, no
    viewer, no screen saver looked at): a page of three tabs whose keyboard tab shows the
    keyboard in the colours its tree's ledlab/case-keyboard.js says when the painting
    lights it ('dark' draws nothing there), and the made-up tree's lights are a fan and
    the keyboard."""
    TABS = ('pc', 'desk', 'keyboard')
    LIGHTS = {'fan-1': 34, 'keyboard': 146}

    def setUp(self):
        self.work = Folder(self).root
        self.new = self.work / 'new'
        for name, text in (('ledlab/__init__.py', ''), ('ledlab/state.py', f'LIGHTS = {self.LIGHTS!r}\n'), ('ledlab/fan_map.py', ''),
                           ('ledlab/case-view.html', '<html></html>\n'), ('ledlab/case-keyboard.js', 'red\n')):
            (self.new / name).parent.mkdir(parents=True, exist_ok=True)
            (self.new / name).write_text(text)
        old = os.environ.copy()
        os.environ.update(ENV)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(old)))
        self.git('init', '-q', '-b', 'main')
        self.git('add', '-A')
        self.git('commit', '-qm', 'base')
        (self.new / 'ledlab/case-keyboard.js').write_text('blue\n')         # the change: the drawn keyboard's colours
        self.lit = set()
        self.read_now = {'lights': self.LIGHTS, 'second': None}         # the world as compare reads it from the PC
        for name, fake in (('Viewer', self.viewer), ('shoot', self.shoot), ('wait_for_saver', lambda **_: 0),
                           ('world_now', lambda tree, say=None: json.dumps(self.read_now)), ('programs', lambda: {})):
            patcher = mock.patch.object(page, name, fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    def git(self, *args, cwd=None):
        return subprocess.run(['git', '-C', str(cwd or self.new), *args], capture_output=True, text=True, check=True).stdout

    def world_of(self, lights, name='world.json', **more):
        path = self.work / name
        path.write_text(json.dumps({'lights': lights, 'second': None, **more}))
        return path

    def head(self):
        """A git archive of the new tree's HEAD, as an old tree."""
        old = self.work / 'old'
        if not old.exists():
            old.mkdir()
            archive = subprocess.run(['git', '-C', str(self.new), 'archive', 'HEAD'], capture_output=True, check=True).stdout
            subprocess.run(['tar', '-x', '-C', str(old)], input=archive, check=True)
        return old

    def viewer(self, tree, ports, paint, world, held=False):
        self.lit = set(json.loads(Path(paint).read_text())['frames'][0]['this'])     # what its painting lights
        return types.SimpleNamespace(url=str(Path(tree).resolve()), stop=lambda: None)

    def shoot(self, url, out, views=None, phone=False, motion=False, **_):
        keyboard = {'red\n': (200, 40, 40), 'blue\n': (40, 40, 200), 'dark\n': BACKDROP}[(Path(url) / 'ledlab/case-keyboard.js').read_text()]
        out = page.own_folder(out)
        shot = {'url': url, 'size': [16, 9], 'scale': 1, 'phone': phone, 'motion': motion, 'ready': True, 'console': HARMLESS,
                'views_on_page': [{'view': tab} for tab in self.TABS], 'loaded': ['/case', '/assets/case-keyboard.js'], 'views': []}
        for tab in views or self.TABS:
            path = out / f'{tab}.png'
            shown = tab == 'keyboard' and ('keyboard' in self.lit or keyboard == BACKDROP)
            picture((16, 9), fill=keyboard if shown else (120, 120, 120)).save(path)
            shot['views'].append({'view': tab, 'pressed': True, 'reached': True, 'picture': str(path), 'canvas': [16, 9]})
        return page.judge_shot(shot)

    def compare(self, old, **kwargs):
        return page.compare(old, self.new, self.work / 'pictures', software=True, say=lambda _: None, **kwargs)

    def shot(self, *argv):
        """`page.py shoot` of the new tree's page (the made-up shooter draws it), stamped on the new tree."""
        handler = signal.getsignal(signal.SIGTERM)
        self.addCleanup(signal.signal, signal.SIGTERM, handler)
        self.lit = set(self.LIGHTS)                                       # a live page: every light lit
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            code = page.main(['shoot', '--url', str(self.new), '--out', str(self.work / 'shot'), '--root', str(self.new), *argv])
        report = json.loads(out.getvalue().splitlines()[-1])
        self.assertEqual(code, 0 if report['ok'] else 1, report)
        return report

    def verified(self):
        """What a commit of the change would say now (tools/verify/stamp.py)."""
        self.git('add', '-A')
        try:
            return page.stamps().line(self.new)[0]
        finally:
            self.git('reset', '-q')

    def test_a_tree_held_against_itself_is_never_stamped(self):
        # `--old-tree . --new-tree . --views pc --shapes phone` is never stamped "page passed
        # (... 0 of 1 tabs changed)" for the commit to say so, while against HEAD the same
        # change shows.
        report = self.compare(self.new, views=['pc'], shapes=('phone',))
        self.assertTrue(report['ok'])
        self.assertEqual(self.verified(), 'none')
        self.assertEqual(report['stamp'], 'no stamp: the old tree is itself, not HEAD')
        self.assertTrue(report['summary'].startswith('against itself: phone 16×9, still: 1 tabs drawn on both'), report['summary'])
        report = self.compare(self.new)                                   # every tab at both shapes, still itself
        self.assertEqual((report['ok'], report['changed']), (True, {'desktop': [], 'phone': []}))
        self.assertEqual(self.verified(), 'none')
        self.assertEqual(report['stamp'], 'no stamp: the old tree is itself, not HEAD')

    def test_a_whole_run_against_head_is_stamped_and_names_it(self):
        old = self.head()
        head = self.git('rev-parse', '--short=7', 'HEAD').strip()
        self.assertFalse(self.compare(old)['ok'])                          # the keyboard changed, and nobody said it would
        report = self.compare(old, expect=['keyboard'])
        self.assertTrue(report['ok'], report['summary'])
        self.assertTrue(report['summary'].startswith(f'against HEAD ({head}): desktop 16×9, moving: 3 tabs drawn on both, none failed; '
                                                     '1 of 3 tabs changed (keyboard)'), report['summary'])
        self.assertEqual(report['old'], f'HEAD ({head})')
        self.assertTrue(Path(report['stamp']).is_file())
        line = self.verified()
        self.assertTrue(line.startswith('page passed '), line)
        self.assertIn(f"(the page's files: against HEAD ({head}): ", line)

    def test_a_page_stamp_is_matched_on_the_pages_files_and_names_them(self):
        # A check that sees part of the tree vouches for it, and a commit of its files with a
        # test beside them still gets its line.
        (self.new / 'tests').mkdir()
        (self.new / 'tests' / 'test_keyboard.py').write_text('K = 1\n')
        report = self.compare(self.head(), expect=['keyboard'])
        self.assertTrue(Path(report['stamp']).is_file(), report['stamp'])
        line = self.verified()                                            # the keyboard's file and the test
        self.assertRegex(line, r"^page passed \d\d:\d\d \(the page's files: against HEAD \(")
        held = json.loads(Path(report['stamp']).read_text())
        self.assertEqual(held['scope']['paths'], sorted({'ledlab/case-view.html', 'ledlab/case-keyboard.js', *page.JUDGE_FILES}))
        self.assertEqual(held['changed']['tests/test_keyboard.py'], 'unseen')

    def test_a_compare_of_part_of_the_page_is_stamped_only_when_it_fails(self):
        # A compare of the keyboard tab alone that fails leaves its line on the commit. A
        # failure in one tab is the page's.
        report = self.compare(self.head(), views=['keyboard'])
        self.assertFalse(report['ok'])                                    # changed, and nobody said it would
        self.assertTrue(Path(report['stamp']).is_file(), report['stamp'])
        line = self.verified()
        self.assertTrue(line.startswith('page FAILED '), line)
        self.assertIn('1 tabs drawn on both, none failed; 1 of 1 tabs changed (keyboard)', line)    # it says what was drawn
        for kwargs, why in ((dict(views=['keyboard'], expect=['keyboard']), 'only some tabs were drawn (--views)'),
                            (dict(views=['pc']), 'only some tabs were drawn (--views)'),
                            (dict(shapes=('phone',), expect=['keyboard']), 'only some page shapes were drawn (--shapes)'),
                            (dict(scale=1.0, expect=['keyboard']), 'the page was not drawn at its own pixels (--scale)')):
            with self.subTest(**kwargs):
                report = self.compare(self.head(), **kwargs)
                self.assertTrue(report['ok'], report['summary'])
                self.assertEqual(report['stamp'], f'no stamp: {why}, and it passed')
        self.assertTrue(self.verified().startswith('page FAILED '))       # the passes left no word over the failure
        report = self.compare(self.head(), shapes=('phone',))
        self.assertFalse(report['ok'])
        self.assertTrue(Path(report['stamp']).is_file(), report['stamp'])

    def test_a_world_given_is_never_stamped(self):
        # A world from before the keyboard was listed would leave it dark on both sides, its
        # changed colours would come out "0 of 9 tabs changed", and the run would be stamped as
        # passed; a world with the tree's own lights and no slave in it would do the same for
        # the slave's lights.
        no_stamp = f'no stamp: {page.GIVEN_WORLD}'
        for world in (self.world_of({'fan-1': 34}, 'stale.json'), self.world_of(self.LIGHTS, 'own-lights.json')):
            with self.subTest(world=world.name):
                report = self.compare(self.head(), world=world)
                self.assertEqual(report['stamp'], no_stamp)
                self.assertEqual(self.verified(), 'none')
                report = self.compare(self.head(), world=world, expect=['pc'])
                self.assertFalse(report['ok'])                            # nor a failure, which may come of the world
                self.assertEqual(report['stamp'], no_stamp)
                self.assertEqual(self.verified(), 'none')
        (self.new / 'ledlab/case-keyboard.js').write_text('dark\n')      # not even the new page failing to draw
        report = self.compare(self.head(), world=self.world_of(self.LIGHTS, 'own-lights.json'), expect=['keyboard'])
        self.assertFalse(report['ok'])
        self.assertEqual(report['stamp'], no_stamp)
        (self.new / 'ledlab/case-keyboard.js').write_text('blue\n')
        report = self.compare(self.head(), expect=['keyboard'])           # the world read from the PC now: stamped
        self.assertTrue(report['ok'], report['summary'])
        self.assertTrue(Path(report['stamp']).is_file(), report['stamp'])
        self.assertTrue(self.verified().startswith('page passed '))

    def test_a_new_page_that_does_not_draw_is_stamped_failed_whatever_it_was_held_to(self):
        # Held against itself, against another folder, with a painting of its own or a looser
        # tolerance, a new page that does not draw is still stamped "page FAILED". That failure
        # is the page's own.
        other = self.work / 'other'
        shutil.copytree(self.head(), other)
        (other / 'ledlab/case-view.html').write_text('<html> </html>\n')       # an old tree that is not HEAD
        paint = self.work / 'paint.json'
        paint.write_text(json.dumps(page.every_light(self.LIGHTS)))
        (self.new / 'ledlab/case-keyboard.js').write_text('dark\n')      # the keyboard tab draws nothing
        for old, kwargs in ((self.new, {}), (other, {}), (self.head(), {'paint': str(paint)}),
                            (self.head(), {'tolerance': page.TOLERANCE + 8})):
            with self.subTest(old=old.name, **{key: str(value) for key, value in kwargs.items()}):
                report = self.compare(old, expect=['keyboard'], **kwargs)
                self.assertFalse(report['ok'])
                self.assertTrue(Path(report['stamp']).is_file(), report['stamp'])
                line = self.verified()
                self.assertTrue(line.startswith('page FAILED '), line)
                self.assertIn('not right (keyboard)', line)
        (self.new / 'ledlab/case-keyboard.js').write_text('blue\n')      # it draws: what the comparison found is not stamped
        report = self.compare(other, expect=['keyboard'])
        self.assertTrue(report['stamp'].startswith('no stamp: the old tree is '), report['stamp'])
        fair = page.Viewer

        def viewer(tree, *args, **kwargs):
            if Path(tree).resolve() == self.new.resolve():
                raise page.Broken("made up: the new tree's viewer does not start")
            return fair(tree, *args, **kwargs)
        with mock.patch.object(page, 'Viewer', viewer), self.assertRaises(page.Broken):
            self.compare(other)
        line = self.verified()
        self.assertTrue(line.startswith('page FAILED '), line)
        self.assertIn("could not compare: made up: the new tree's viewer does not start", line)

    def test_a_shoot_of_part_of_the_page_is_stamped_only_when_it_fails(self):
        # `shoot --views pc --phone --root` is never stamped "page passed (phone 16x9, still: 1
        # tab(s) looked at, none failed)".
        report = self.shot('--views', 'pc', '--phone')
        self.assertTrue(report['ok'])
        self.assertEqual(report['stamp'], 'no stamp: only some tabs were drawn (--views), and it passed')
        self.assertEqual(self.verified(), 'none')
        self.assertEqual(self.shot('--scale', '1', '--phone')['stamp'], 'no stamp: the page was not drawn at its own pixels (--scale), and it passed')
        self.assertEqual(self.verified(), 'none')
        (self.new / 'ledlab/case-keyboard.js').write_text('dark\n')        # the keyboard's tab now draws nothing
        report = self.shot('--views', 'keyboard')
        self.assertFalse(report['ok'])
        self.assertTrue(Path(report['stamp']).is_file(), report['stamp'])
        line = self.verified()
        self.assertTrue(line.startswith('page FAILED '), line)
        self.assertIn("(the page's files: desktop 16×9, still: 1 tab(s) looked at, 1 not right (keyboard))", line)
        (self.new / 'ledlab/case-keyboard.js').write_text('blue\n')
        report = self.shot('--phone')                                     # every tab
        self.assertTrue(report['ok'])
        self.assertRegex(self.verified(), r"^page passed \d\d:\d\d \(the page's files: phone 16×9, still: 3 tab\(s\) looked at, none failed\)$")

    def test_which_runs_are_stamped(self):
        self.assertIsNone(page.partly([], tuple(page.SHAPES), None))
        self.assertIsNone(page.partly([], ('phone', 'desktop'), None))
        for kwargs, words in ((dict(views=['pc']), '(--views)'), (dict(shapes=('phone',)), '(--shapes)'), (dict(scale=1.0), '(--scale)')):
            with self.subTest(**kwargs):
                self.assertIn(words, page.partly(**kwargs))
        fair = {'paint': None, 'tolerance': page.TOLERANCE, 'old': 'HEAD (485efeb)', 'is_head': True}
        self.assertIsNone(page.unstamped(**fair))
        self.assertIsNone(page.unstamped(**{**fair, 'tolerance': 0}))
        for change, words in (({'paint': 'paint.json'}, '(--paint)'), ({'tolerance': 3}, 'a tolerance of 3'),
                              ({'old': '/dev/shm/x', 'is_head': False}, 'the old tree is /dev/shm/x, not HEAD')):
            with self.subTest(change=change):
                self.assertIn(words, page.unstamped(**{**fair, **change}))

    def test_an_old_tree_is_heads_only_file_for_file(self):
        old = self.head()
        head = self.git('rev-parse', 'HEAD').strip()
        (old / 'ledlab' / '__pycache__').mkdir()
        (old / 'ledlab' / '__pycache__' / 'fan_map.cpython-314.pyc').write_bytes(b'\0')      # its viewer's own start writes these
        self.assertEqual(page.old_side(old, self.new, head), (f'HEAD ({head[:7]})', True))
        self.assertEqual(page.old_side(self.new, self.new, head), ('itself', False))       # the change is in it
        (old / 'ledlab' / 'extra.js').write_text('')
        self.assertFalse(page.holds(old, self.new, head))
        (old / 'ledlab' / 'extra.js').unlink()
        (old / 'ledlab' / 'case-view.html').write_text('<html> </html>\n')
        self.assertEqual(page.old_side(old, self.new, head), (str(old.resolve()), False))
        self.assertEqual(page.old_side(old, self.new, None)[1], False)


class PlacesTests(unittest.TestCase):
    def tree(self, folder):
        (folder / 'ledlab').mkdir(parents=True)
        (folder / 'ledlab' / 'fan_map.py').write_text('')
        return folder

    def test_the_pictures_never_go_where_a_tree_is(self):
        # `compare --old-tree W/old --new-tree W/new --out W` must never delete both trees.
        work = Folder(self).root
        old, new = self.tree(work / 'old'), self.tree(work / 'new')
        for out in (work, old, new / 'pictures', old / 'ledlab'):
            with self.subTest(out=out), self.assertRaises(page.Trouble):
                page.check_places(old, new, out)
        page.check_places(old, new, work / 'pictures')                    # beside them is fine
        with self.assertRaises(page.Trouble):
            page.check_places(work / 'nothing', new, work / 'pictures')
        with contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(page.main(['compare', '--old-tree', str(old), '--new-tree', str(new), '--out', str(work)]), 2)
        self.assertEqual(json.loads(said.getvalue())['could_not_run'], True)
        self.assertTrue((old / 'ledlab' / 'fan_map.py').exists() and (new / 'ledlab' / 'fan_map.py').exists())


class CanvasTests(unittest.TestCase):
    def test_the_made_up_fans_turn_and_their_tags_read(self):
        from ledlab.fan_map import motion_snapshot
        from ledlab.linkmap import FANS, STRAND_ORDER
        state = page.fan_readings(STRAND_ORDER, {channel for channel, fan in FANS.items() if fan[1] == 'qx'})
        fans = motion_snapshot(state)['fans']
        self.assertEqual(len(fans), len(STRAND_ORDER) + 1)
        self.assertTrue(all(fan['status'] == 'ok' and fan['rpm'] > 0 and fan['valid_for_ms'] == 5000 for fan in fans))
        self.assertEqual(len({fan['rpm'] for fan in fans}), len(fans))                     # each at a speed of its own
        qx = [fan for fan in fans if 'temperature_c' in fan]
        self.assertTrue(qx and all(fan['temperature_c']['status'] == 'ok' for fan in qx))
        self.assertEqual(state['observed']['deck']['revision'], page.DECK_REVISION)

    def test_the_made_up_deck_pictures_pass_the_viewer_as_the_apps_do(self):
        from ledlab.viewer_stream import deck_event, deck_screen_event
        deck, screen = page.deck_answers()
        event = deck_event(deck)
        self.assertTrue(event['present'])
        self.assertEqual(len([key for key in event['keys'] if key]), 12)
        self.assertEqual(len(set(event['keys'])), 12)                                     # no two keys alike
        self.assertEqual(deck_screen_event(screen)['width'], 240)
        self.assertEqual(page.deck_answers(), (deck, screen))                             # the same bytes every time

    @staticmethod
    def held_canvas(said, made_on):
        """A canvas whose feed says, in order, what goes out; the screen's pictures are
        made on look `made_on` (None: never)."""

        class Feed:
            def subscribe(self):
                said.append('subscribe')

            def read_machines(self):
                said.append('machines')
                return {'machines': []}

            def publish_now(self, name, value):
                said.append(name)

        class Canvas:
            feed, machine_screens, looks = Feed(), ('1',), 0

            def stream_machines(self):
                said.append('plans')

            def stream_screen_pictures(self):
                said.append('pictures')

            def machine_lighting(self):
                return {'machines': [{'machine': '1', 'key': 'k', 'rgb': ''}]}

            def machine_screen_frame(self):
                self.looks += 1
                made = made_on is not None and self.looks >= made_on
                return {'machines': [{'machine': '1', 'theme': 'beads', 'key': 's', 'frame': 9, 'level': 1.0}]} if made else None
        return Canvas()

    @staticmethod
    def page_connects(canvas):
        reading = threading.Thread(target=canvas.feed.read_machines)
        reading.start()                                   # the viewer's own thread asks first, and waits
        canvas.feed.subscribe()
        reading.join(5)

    def test_held_colours_and_screen_go_out_once_ahead_of_the_map(self):
        said, waits = [], []
        canvas = self.held_canvas(said, made_on=3)        # the screen's pictures are made on the third look
        self.assertEqual(page.hold(canvas, wait=waits.append, clock=lambda: 0), [])
        self.assertEqual(waits, [.1, .1])                 # waited for the pictures before any page connects
        self.page_connects(canvas)
        self.assertEqual(said, ['plans', 'pictures', 'subscribe', 'machine-lighting', 'machine-screen', 'machines'])

    def test_held_screen_pictures_never_made_are_said(self):
        said, waits = [], []
        canvas = self.held_canvas(said, made_on=None)
        notes = page.hold(canvas, wait=waits.append, clock=lambda: len(waits))     # a second goes by at each look
        self.assertEqual(len(waits), 60)                  # a minute, and then the page is served all the same
        self.assertEqual(len(notes), 1)
        self.assertIn('not made in 60 s', notes[0])
        self.page_connects(canvas)
        self.assertEqual(said, ['plans', 'pictures', 'subscribe', 'machine-lighting', 'machines'])


class CommandTests(unittest.TestCase):
    def test_sigterm_ends_a_command_as_ctrl_c_does(self):
        # On SIGTERM page.py does not go at once and leave its shooter drawing on.
        with self.assertRaises(SystemExit) as raised:
            page.stopping(signal.SIGTERM, None)
        self.assertEqual(raised.exception.code, 143)
        self.assertEqual((page.ports_of('27660-27669'), page.ports_of('0')), (range(27660, 27670), range(0, 1)))

    def test_no_pictures_is_no_verdict(self):
        # A browser that does not start is not a failed page.
        folder = Folder(self)

        def run(command, **_):
            return subprocess.CompletedProcess(command, 0, json.dumps({'could_not_run': 'starting Chromium: no such file', 'size': [1600, 900]}) + '\n', '')
        self.enterContext(mock.patch.object(page, 'drawing_env', return_value={}))      # no card is looked for: nothing is drawn here
        with self.assertRaises(page.CouldNotRun) as raised:
            page.shoot('http://127.0.0.1:9/case', folder.root / 'pictures', run=run, say=lambda _: None)
        self.assertIn('starting Chromium: no such file', str(raised.exception))
        with self.assertRaises(page.CouldNotRun):
            page.shoot('http://127.0.0.1:9/case', folder.root / 'pictures', run=lambda command, **_: subprocess.CompletedProcess(command, 1, '', 'boom'),
                       say=lambda _: None)

    def test_a_viewer_whose_code_breaks_is_a_verdict_and_one_that_cannot_stand_is_not(self):
        # A broken old tree, or a port taken, never stamps the new tree failed.
        work = Folder(self).root
        broken = work / 'broken'
        (broken / 'ledlab').mkdir(parents=True)
        (broken / 'ledlab' / 'fan_map.py').write_text('def (\n')
        world, paint = work / 'world.json', work / 'paint.json'
        world.write_text(json.dumps({'lights': {}, 'second': None}))
        paint.write_text(json.dumps({'this': {}}))
        with self.assertRaises(page.Broken) as raised:
            page.Viewer(broken, page.PORTS, paint, world)
        self.assertIn('SyntaxError', str(raised.exception))
        with self.assertRaises(page.Trouble) as raised:
            page.Viewer(work / 'nothing', page.PORTS, paint, world)
        self.assertNotIsInstance(raised.exception, page.Broken)


if __name__ == '__main__':
    unittest.main()
