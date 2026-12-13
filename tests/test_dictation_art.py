"""The dictation page's pictures (orchestratorgb/devices/deck/dictation_art.py) held to what
that file's top says: it only draws. It imports math, Pillow and the glass's boxes and
nothing else, opens nothing and starts nothing; each picture is the size asked; the same
numbers give the same pixels; Back is plain to see whatever the bars do behind it; and a
picture is drawn in time for 30 a second. And the tool that shows the page off the
hardware (tools/talkview.py) does its one job.

Whoever redraws the page changes that one file, and this test is what says the rest of
the app can go on trusting it.
"""
import ast
import contextlib
import io
import itertools
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from PIL import Image, ImageChops, ImageStat

from orchestratorgb.devices.deck import dictation, dictation_art, panel

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(dictation_art.__file__).read_text()
FLAT = lambda level: (level,) * dictation.BANDS
RISING = tuple(band / (dictation.BANDS - 1) for band in range(dictation.BANDS))
CASES = [(FLAT(0.0), FLAT(0.0), 0.0), (FLAT(0.25), FLAT(0.4), 0.3), (FLAT(0.5), FLAT(0.5), 0.5),
         (FLAT(0.75), FLAT(1.0), 0.8), (FLAT(1.0), FLAT(1.0), 1.0), (RISING, RISING[::-1], 0.6),
         (RISING[::-1], FLAT(1.0), 0.6)]
STATES = (('starting', 0.3, 0.3), ('listening', 0.0, 0.4), ('listening', 7.3, 7.7))   # state, age, t


# -- the fence: what a file that only draws may be made of -------------------------------
# What may be taken from each module the file imports, by the name it is imported under.
# None: anything (math has numbers and functions of numbers, and nothing else). A module of
# Pillow's carries more than what draws (Image has os, sys and io in it; every one of them has
# the others), so each is held to the names that draw, and a module is only ever used as
# `module.name`: never handed on, kept under another name or looked into.
MAY = {
    'math': None,
    'glass': {'W', 'H', 'SCREEN', 'CELL', 'KEY_X0', 'KEY_Y0', 'key_box'},
    'Image': {'new', 'composite', 'blend', 'merge', 'alpha_composite', 'linear_gradient', 'radial_gradient',
              'Resampling', 'Transpose', 'Transform', 'BICUBIC', 'BILINEAR', 'LANCZOS', 'BOX', 'HAMMING',
              'FLIP_LEFT_RIGHT', 'FLIP_TOP_BOTTOM', 'ROTATE_90', 'ROTATE_180', 'ROTATE_270', 'AFFINE'},
    'ImageDraw': {'Draw'},
    'ImageFilter': {'GaussianBlur', 'BoxBlur', 'UnsharpMask', 'Kernel', 'RankFilter', 'MedianFilter', 'MinFilter',
                    'MaxFilter', 'ModeFilter', 'BLUR', 'CONTOUR', 'DETAIL', 'EDGE_ENHANCE', 'EDGE_ENHANCE_MORE',
                    'EMBOSS', 'FIND_EDGES', 'SHARPEN', 'SMOOTH', 'SMOOTH_MORE'},
    'ImageChops': {'add', 'subtract', 'multiply', 'screen', 'lighter', 'darker', 'difference', 'invert', 'offset',
                   'overlay', 'soft_light', 'hard_light', 'add_modulo', 'subtract_modulo', 'blend', 'composite',
                   'constant', 'duplicate', 'logical_and', 'logical_or', 'logical_xor'},
    'ImageOps': {'autocontrast', 'colorize', 'scale', 'expand', 'fit', 'flip', 'mirror', 'grayscale', 'invert',
                 'posterize', 'solarize', 'equalize', 'crop', 'pad', 'contain', 'cover'},
    'ImageEnhance': {'Color', 'Contrast', 'Brightness', 'Sharpness'},
    'ImageColor': {'getrgb', 'getcolor'},
    'ImageStat': {'Stat'},
}
PILLOW = set(MAY) - {'math', 'glass'}
# never a name of these, on anything: files, the desktop, fonts read from disk, text evaluated, and a
# stretch the project does not use (tests/test_stretch.py)
# Nor words on the page, a font, the picture's own inner object, a frame of the running program, or a way to
# end a worker from inside a picture. And no attribute at all that begins with an underscore.
NO_ATTRIBUTE = {'open', 'save', 'show', 'truetype', 'load_default', 'load_path', 'eval', 'fromfile', 'tofile',
                'fp', 'filename', 'NEAREST', 'text', 'multiline_text', 'getfont', 'font', 'font_variant', 'im',
                'getim', 'gi_frame', 'gi_code', 'cr_frame', 'ag_frame', 'f_builtins', 'f_globals', 'f_locals',
                'f_back', 'f_code', 'tb_frame', 'throw', 'send'}
NO_NAME = {'open', 'exec', 'eval', 'compile', 'input', 'print', 'globals', 'locals', 'vars', 'getattr', 'setattr',
           'delattr', 'breakpoint', 'exit', 'quit', 'help', 'memoryview', 'type', 'object', 'super', 'dir',
           'hasattr', 'id', 'classmethod', 'staticmethod', 'property', 'callable', 'license', 'credits', 'copyright'}
NO_NODE = tuple(getattr(ast, name) for name in
                ('Global', 'Nonlocal', 'With', 'AsyncWith', 'Try', 'TryStar', 'Raise', 'ClassDef', 'Await', 'Yield',
                 'YieldFrom', 'While', 'AsyncFunctionDef', 'AsyncFor', 'Delete') if hasattr(ast, name))


def faults(source):
    """What in `source` is more than drawing, in words: [] for a file that only draws."""
    tree = ast.parse(source)
    found, modules = [], set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        said = f'line {node.lineno}: '
        if node not in tree.body:
            found.append(said + 'an import inside a function')
        names = [(name.name, name.asname) for name in node.names]
        if isinstance(node, ast.Import):
            if names != [('math', None)]:
                found.append(said + f'import of {names}: only `import math`')
            modules.add('math')
        elif node.level:
            if (node.level, node.module, names) != (1, None, [('panel', 'glass')]):
                found.append(said + 'from this project: only `from . import panel as glass`')
            modules.add('glass')
        elif node.module != 'PIL' or any(asname or name not in PILLOW for name, asname in names):
            found.append(said + f'from {node.module} import {names}: only Pillow\'s {sorted(PILLOW)}, under their own names')
        else:
            modules.update(name for name, _ in names)
    as_module = set()                           # the uses of a module's name that are `module.name`
    for node in ast.walk(tree):
        said = f"line {getattr(node, 'lineno', '?')}: "
        if isinstance(node, NO_NODE):
            found.append(said + f'{type(node).__name__.lower()}: a drawing has no need of it')
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith('_') or node.attr in NO_ATTRIBUTE:
                found.append(said + f'.{node.attr}')
            if isinstance(node.value, ast.Name) and node.value.id in modules and isinstance(node.value.ctx, ast.Load):
                as_module.add(id(node.value))
                may = MAY[node.value.id]
                if may is not None and node.attr not in may:
                    found.append(said + f'{node.value.id}.{node.attr}: of {node.value.id} only {sorted(may)}')
                if not isinstance(node.ctx, ast.Load):
                    found.append(said + f'{node.value.id}.{node.attr} set or deleted: a module is the whole app\'s')
        elif isinstance(node, (ast.FunctionDef, ast.arg)):
            if (node.name if isinstance(node, ast.FunctionDef) else node.arg) in modules:
                found.append(said + 'a name of its own that is a module\'s')
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            if node.id in NO_NAME or node.id.startswith('__'):
                found.append(f'line {node.lineno}: {node.id}')
            elif node.id in modules and id(node) not in as_module:
                found.append(f'line {node.lineno}: {node.id} used as more than `{node.id}.name`')
    return found


class OnlyPicturesTests(unittest.TestCase):
    def test_the_file_only_draws(self):
        self.assertEqual(faults(SOURCE), [])

    def test_the_fence_refuses_what_is_more_than_drawing(self):
        head = 'import math\nfrom PIL import Image, ImageDraw\nfrom . import panel as glass\n'
        more = {
            'writes to the journal': 'def panel(levels):\n    Image.sys.stderr.write(str(levels))\n',
            'runs a program': 'def door(theme):\n    Image.os.system("true")\n',
            'reads a clock': 'def door(theme):\n    return Image.os.times()\n',
            'opens the deck': 'def door(theme):\n    return glass.Deck()\n',
            'reaches another module through one': 'def door(theme):\n    return ImageDraw.Image.io\n',
            'keeps a module under another name': 'pictures = Image\n',
            'hands a module on': 'def door(theme):\n    return str(Image)\n',
            'shadows a module': 'def door(Image):\n    return Image.sys\n',
            'looks into an object': 'def door(theme):\n    return ().__class__\n',
            'looks a name up': 'def door(theme):\n    return getattr(math, "sin")\n',
            'reads a file': 'def door(theme):\n    return Image.open("/etc/hostname")\n',
            'writes a file': 'def door(theme):\n    Image.new("L", (1, 1)).save("/tmp/x.png")\n',
            'loops for ever': 'def door(theme):\n    while True:\n        pass\n',
            'hides a failure': 'def door(theme):\n    try:\n        pass\n    except Exception:\n        pass\n',
            'sets a name of the file\'s from inside a call': 'def panel(levels):\n    global KEPT\n    KEPT = levels\n',
            'bends a module for the whole app': 'def door(theme):\n    glass.W = 100\n',
            'bends math': 'math.pi = 3\n',
            'draws words': 'def door(theme):\n    ImageDraw.Draw(Image.new("L", (9, 9))).text((0, 0), "ON")\n',
            'looks into a picture\'s inside': 'def door(theme):\n    return Image.new("L", (1, 1)).im\n',
            'looks into the running program': 'def door(theme):\n    return (0 for _ in ()).gi_frame\n',
            'reaches for what is private': 'def door(theme):\n    return Image.new("L", (1, 1))._dump()\n',
            'ends the worker': 'def door(theme):\n    (0 for _ in ()).throw(SystemExit)\n',
            'prints the licence': 'def door(theme):\n    license()\n',
            'imports inside a function': 'def door(theme):\n    import math\n',
            'stretches by nearest': 'def door(theme):\n    return Image.new("L", (1, 1)).resize((2, 2), Image.Resampling.NEAREST)\n',
        }
        for what, source in more.items():
            with self.subTest(what=what):
                self.assertTrue(faults(head + source), source)
        for what, source in {'the clock': 'import time\n', 'dice': 'import random\n', 'the system': 'import os\n',
                             'fonts from disk': 'from PIL import ImageFont\n', 'text evaluated': 'from PIL import ImageMath\n',
                             'all of Pillow': 'import PIL\n', 'a module renamed': 'from PIL import Image as pictures\n',
                             'the page\'s logic': 'from . import dictation\n', 'the deck': 'from .deck import Deck\n',
                             'the glass by another name': 'from . import panel\n'}.items():
            with self.subTest(what=what):
                self.assertTrue(faults(source), source)
        self.assertEqual(faults(head + 'def door(theme):\n    return Image.new("RGB", (glass.W, round(math.pi)))\n'), [])

    def test_it_has_the_three_functions_the_page_calls(self):
        for name, args in (('panel', ['theme', 'levels', 'peaks', 'loud', 'state', 't', 'age']), ('door', ['theme']),
                           ('back_sign', [])):
            function = next(node for node in ast.parse(SOURCE).body if isinstance(node, ast.FunctionDef) and node.name == name)
            self.assertEqual([arg.arg for arg in function.args.args], args)
        self.assertEqual(dictation_art.BACK, dictation.BACK)


class PictureTests(unittest.TestCase):
    def panel(self, theme, case, state=STATES[1]):
        name, age, t = state
        return dictation_art.panel(theme, *case[:2], case[2], name, t, age)

    def test_every_picture_is_the_size_asked(self):
        for theme in dictation.THEMES:
            for case, state in itertools.product(CASES, STATES):
                img = self.panel(theme, case, state)
                self.assertEqual((img.size, img.mode), ((panel.W, panel.H), 'RGB'))
            door = dictation_art.door(theme)
            self.assertEqual((door.size, door.mode), ((160, 160), 'RGB'))
            self.assertGreater(ImageStat.Stat(door.convert('L')).extrema[0][1], 120)    # and is no dark key
        sign = dictation_art.back_sign()
        self.assertEqual((sign.size, sign.mode), ((160, 160), 'L'))
        lit = ImageStat.Stat(sign.point(lambda v: 255 if v > 127 else 0)).mean[0] / 255
        self.assertTrue(0.04 < lit < 0.5, lit)                  # a sign: neither a speck nor the whole key

    def test_the_same_numbers_give_the_same_pixels_whatever_was_drawn_between(self):
        for theme in dictation.THEMES:
            first = self.panel(theme, CASES[5]).tobytes()
            self.panel(theme, CASES[4], STATES[0])
            self.panel('ember' if theme != 'ember' else 'beads', CASES[1])
            self.assertEqual(self.panel(theme, CASES[5]).tobytes(), first)
            self.assertEqual(dictation_art.door(theme).tobytes(), dictation_art.door(theme).tobytes())

    def test_a_picture_handed_over_is_never_drawn_on_again(self):
        for theme in dictation.THEMES:
            mine = self.panel(theme, CASES[2])
            kept = mine.tobytes()
            mine.paste((1, 2, 3), (0, 0, panel.W, panel.H))             # the caller draws on its own
            again = self.panel(theme, CASES[2])
            self.assertEqual(again.tobytes(), kept)
            self.panel(theme, CASES[4])
            self.assertEqual(again.tobytes(), kept)                     # and a later call leaves this one alone
            door = dictation_art.door(theme)
            kept = door.tobytes()
            door.paste((1, 2, 3), (0, 0, 160, 160))
            self.assertEqual(dictation_art.door(theme).tobytes(), kept)

    def test_the_bars_follow_the_numbers(self):
        for theme in dictation.THEMES:
            quiet, loud = self.panel(theme, CASES[0]), self.panel(theme, CASES[4])
            changed = ImageChops.difference(quiet, loud).convert('L').point(lambda v: 255 if v > 24 else 0)
            self.assertGreater(ImageStat.Stat(changed).mean[0] / 255, 0.05)     # a good part of the glass
            low, high = self.panel(theme, (RISING, RISING, 0.5)), self.panel(theme, (RISING[::-1], RISING[::-1], 0.5))
            self.assertIsNotNone(ImageChops.difference(low, high).getbbox())    # and which band is loud shows

    def test_back_is_plain_to_see_whatever_the_bars_do_behind_it(self):
        sign = dictation_art.back_sign()
        on = sign.point(lambda v: 255 if v > 200 else 0)
        off = sign.point(lambda v: 255 if v < 30 else 0)
        box = panel.key_box(dictation.BACK)
        for theme in dictation.THEMES:
            for case, state in itertools.product(CASES, STATES):
                key = self.panel(theme, case, state).crop(box).convert('L')
                sign_light = ImageStat.Stat(key, on).mean[0]
                round_light = ImageStat.Stat(key, off).mean[0]
                self.assertGreater(abs(sign_light - round_light), 70,
                                   f'{theme} {state[0]}: the sign at {sign_light:.0f}, round it {round_light:.0f}')

    def test_a_picture_is_drawn_in_time_for_thirty_a_second(self):
        """By this thread's own processor time, the least of twelve: what else the machine does does not
        count. As a dictation begins, and five minutes into one: a picture is no slower for the time."""
        for theme in dictation.THEMES:
            self.panel(theme, CASES[2])                         # what is made once is made
            for start in (0.0, 300.0):
                took = []
                for n in range(12):
                    case = (tuple((band * 7 + n * 13) % 100 / 100 for band in range(dictation.BANDS)), FLAT(0.9), 0.5)
                    began = time.thread_time()
                    self.panel(theme, case, ('listening', start + n / 30, start + 1 + n / 30))
                    took.append(time.thread_time() - began)
                self.assertLess(min(took), 0.020, f'{theme} at {start:.0f} s: {min(took) * 1000:.1f} ms of work at best')

    def test_nothing_is_kept_of_the_frames_drawn(self):
        """A file that kept what it was handed, or a picture a frame, would hold the voice, and grow for
        as long as the app runs. Three hundred frames of a voice that moves, and what the file holds
        is counted: its lists, dicts and sets, and those inside them."""
        def held():
            count = 0
            for value in vars(dictation_art).values():
                if isinstance(value, (list, dict, set)):
                    count += len(value)
                    for inner in (value.values() if isinstance(value, dict) else value):
                        if isinstance(inner, (list, dict, set, tuple)):
                            count += len(inner)
            return count

        for theme in dictation.THEMES:                          # what is made once is made
            for case, state in itertools.product(CASES, STATES):
                self.panel(theme, case, state)
            dictation_art.door(theme)
        dictation_art.back_sign()
        before = held()
        for n in range(300):
            levels = tuple((band * 37 + n * 11) % 101 / 100 for band in range(dictation.BANDS))
            peaks = tuple(min(1.0, level + 0.1) for level in levels)
            self.panel(dictation.THEMES[n % 3], (levels, peaks, (n % 50) / 50), ('listening', n / 30, 2 + n / 30))
        self.assertEqual(held(), before)


class GuardTests(unittest.TestCase):
    def test_the_page_stands_behind_a_picture_of_the_wrong_size_or_one_that_fails(self):
        class Wrong:
            @staticmethod
            def panel(*args):
                return Image.new('RGB', (720, 384))

            @staticmethod
            def door(theme):
                raise ZeroDivisionError('a broken drawing at 0.8314')

        art = dictation.Art(Wrong)
        with contextlib.redirect_stdout(io.StringIO()) as said, contextlib.redirect_stderr(io.StringIO()) as erred:
            img = art.panel('beads', dictation.SILENT, 'listening', 0.0, 0.0)
            door = art.door('beads')
            art.panel('beads', dictation.SILENT, 'listening', 0.1, 0.1)
        self.assertEqual((img.size, img.mode, door.size, door.mode), ((panel.W, panel.H), 'RGB', (160, 160), 'RGB'))
        self.assertEqual(said.getvalue().count('picture failed'), 2)    # each said once,
        self.assertIn('picture failed (ZeroDivisionError at line', said.getvalue())     # by its kind and its line,
        for words in ('a broken drawing', '0.8314', '720', '384'):      # and never in the failure's own words: a
            self.assertNotIn(words, said.getvalue() + erred.getvalue())  # drawing is handed the loudness
        back = img.crop(panel.key_box(dictation.BACK)).convert('L')
        self.assertGreater(ImageStat.Stat(back).extrema[0][1], 200)     # the plain page has its Back

    def test_the_real_pictures_pass_the_guard(self):
        art = dictation.Art()
        with contextlib.redirect_stdout(io.StringIO()) as said:
            art.panel('ember', dictation.SILENT, 'starting', 0.0, 0.0)
            art.door('firefly')
        self.assertEqual((said.getvalue(), art.failed), ('', set()))


class ViewerTests(unittest.TestCase):
    def test_the_viewer_draws_the_page_and_says_what_it_costs(self):
        with tempfile.TemporaryDirectory() as out:
            done = subprocess.run([sys.executable, str(ROOT / 'tools/talkview.py'), out, '--themes', 'beads', '--seconds', '1.5'],
                                  capture_output=True, text=True, timeout=120)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn('beads: a picture takes', done.stdout)
            self.assertIn('pictures a second', done.stdout)
            self.assertNotIn('FAILED', done.stdout)
            names = sorted(path.name for path in Path(out).iterdir())
            self.assertEqual(len([name for name in names if name.startswith('page-beads-')]), 12)
            self.assertEqual(len([name for name in names if name.startswith('keys-beads-')]), 12)
            self.assertTrue({'sheet-beads.png', 'door-beads.png'} <= set(names))
            self.assertEqual(Image.open(Path(out, 'page-beads-05.png')).size, (panel.W, panel.H))


if __name__ == '__main__':
    unittest.main()
