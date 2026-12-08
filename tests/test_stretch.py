"""ledlab.stretch.nearest, and that nothing goes back to Image.resize's nearest
path, which Ubuntu's python3-pil 12.1.1-2ubuntu1.5 broke (every call raised
SystemError, and the deck dropped every five seconds)."""
import ast
import random
import unittest
from pathlib import Path

from PIL import Image

from ledlab.stretch import nearest

REPO = Path(__file__).resolve().parents[1]
MODES = ('RGB', 'L', 'RGBA', 'P', '1', 'LA', 'I', 'F')


def _steps(n_in, n_out):
    """The source index of each output pixel, stepped the way Pillow's C code
    steps it (a running sum, so a tie such as 64 -> 160 lands where its float
    sum lands, not on the exact product). Checked against the
    12.1.1-2ubuntu1 build's resize: 1,500 random sizes, every mode, no miss."""
    a = n_in / n_out
    o, out = a * 0.5, []
    for _ in range(n_out):
        out.append(int(o))
        o += a
    return out


def reference(img, size):
    """Nearest neighbour by hand: each output pixel takes the source pixel its
    centre falls in."""
    xs, ys = _steps(img.width, size[0]), _steps(img.height, size[1])
    src = img.load()
    out = Image.new(img.mode, size)
    if img.mode == 'P':
        out.putpalette(img.getpalette())
    dst = out.load()
    for y, sy in enumerate(ys):
        for x, sx in enumerate(xs):
            dst[x, y] = src[sx, sy]
    return out


def noise(mode, size, seed):
    r = random.Random(seed)
    w, h = size
    img = Image.frombytes('RGB', size, bytes(r.randrange(256) for _ in range(w * h * 3)))
    return img.convert('P', palette=Image.ADAPTIVE) if mode == 'P' else img.convert(mode)


class NearestTests(unittest.TestCase):
    # the shapes the app stretches (a column across, a row down, a small
    # picture blown up a whole number of times), whole-number shrinks, and
    # 64 -> 160, where a running sum and the exact product disagree
    SHAPES = [((1, 384), (720, 384)), ((1, 64), (160, 160)), ((1, 14), (720, 14)),
              ((720, 1), (720, 14)), ((90, 1), (90, 48)), ((90, 24), (720, 384)),
              ((7, 5), (21, 35)), ((40, 40), (20, 10)), ((3, 9), (3, 9))]

    def test_matches_nearest_neighbour_in_every_mode(self):
        for i, (src, dst) in enumerate(self.SHAPES):
            for mode in MODES:
                with self.subTest(src=src, dst=dst, mode=mode):
                    img = noise(mode, src, i)
                    got, want = nearest(img, dst), reference(img, dst)
                    self.assertEqual((got.mode, got.size), (mode, dst))
                    self.assertEqual(got.tobytes(), want.tobytes())
                    if mode == 'P':
                        self.assertEqual(got.getpalette(), img.getpalette())

    def test_same_size_is_a_copy(self):
        img = noise('RGB', (5, 5), 1)
        out = nearest(img, img.size)
        self.assertIsNot(out, img)
        self.assertEqual(out.tobytes(), img.tobytes())


def _nearest_resizes(path):
    """Lines in path that call .resize(...) with NEAREST (or 0). A resize of a
    "P" or "1" picture goes nearest too, but its mode is not in the source;
    tests that draw the pictures catch those."""
    tree = ast.parse(path.read_text(encoding='utf-8'), str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'resize':
            for arg in list(node.args[1:2]) + [k.value for k in node.keywords if k.arg == 'resample']:
                if (isinstance(arg, ast.Attribute) and arg.attr == 'NEAREST') or \
                        (isinstance(arg, ast.Constant) and arg.value == 0):
                    yield node.lineno


class NoNearestResizeTests(unittest.TestCase):
    def test_no_code_calls_resize_nearest(self):
        found = []
        for folder in ('ledlab', 'tools'):
            for path in sorted((REPO / folder).rglob('*.py')):
                found += [f'{path.relative_to(REPO)}:{line}' for line in _nearest_resizes(path)]
        self.assertEqual(found, [], 'use ledlab.stretch.nearest instead of resize(..., Image.NEAREST)')


if __name__ == '__main__':
    unittest.main()
