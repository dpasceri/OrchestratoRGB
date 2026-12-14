"""tools/theme.py's `monitor` part: a theme's copy of its wallpaper for the drawn monitor of the 3D page
(monitor_copy.js; tools/theme_starter/monitor_copy.js's top is its agreement). The check holds a copy to its
fence before anything draws it (one module that exports SCENE, plain JavaScript and GLSL, nothing of the page,
the network, a clock or dice) and says in words what is wrong; where the picture tools are not there it says
so and fails, rather than pass a copy nobody drew. Drawing it (tools/monitor_shot.mjs) needs Chromium, which
no test here has: the drawing is checked by hand (`check NAME monitor` on the starter)."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from orchestratorgb.themes import own

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / 'tools' / 'theme.py'
STARTER = ROOT / 'tools' / 'theme_starter' / 'monitor_copy.js'
PAGE = ROOT / 'orchestratorgb' / 'page'
GOOD = "export const SCENE = {glsl: `vec3 scene(vec2 uv) { float random = 1.; vec2 top = uv; return vec3(top, random); }`};\n"


def load_tool():
    spec = importlib.util.spec_from_file_location('theme_tool', TOOL)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    return tool


class FenceTests(unittest.TestCase):
    def setUp(self):
        self.tool = load_tool()
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)

    def fence(self, text):
        path = self.folder / 'monitor_copy.js'
        path.write_text(text, encoding='utf-8')
        return self.tool.monitor_fence(path)

    def test_the_project_s_three_copies_and_the_starter_s_keep_to_it(self):
        for path in (PAGE / 'case-screen-ember.js', PAGE / 'case-screen-beads.js', PAGE / 'case-screen-firefly.js', STARTER):
            self.assertEqual(self.tool.monitor_fence(path), [], path.name)
        self.assertEqual(self.fence(GOOD), [], 'GLSL may name what JavaScript may not: it is only text there')
        self.assertEqual(self.fence('// fetch, window and import, in words\n/* document */\nconst word = "eval";\n' + GOOD), [])

    def test_what_a_copy_never_does_is_said_in_words(self):
        wrong = {
            "fetch('http://example.com');\n": '`fetch`',
            "import x from './y.js';\n": '`import`',
            "const m = import('./x.js');\n": '`import`',
            'const r = Math.random();\n': '`random`',
            'const F = [].constructor;\n': '`constructor`',
            'const t = Date.now();\n': '`Date`',
            'export const OTHER = 1;\n': 'its one export is `export const SCENE',
            'while (true) {}\n': 'does not run as plain JavaScript by itself',
            "throw new Error('no');\n": 'does not run as plain JavaScript by itself',
        }
        for extra, words in wrong.items():
            with self.subTest(extra=extra):
                said = '\n'.join(self.fence(extra + GOOD))
                self.assertIn(words, said)
        for text, words in {
            "const SCENE = {glsl: 'vec3 scene(vec2 uv) { return vec3(0.); }'};\n": 'its one export is `export const SCENE',
            'export const SCENE = {glsl: 5};\n': 'SCENE.glsl is number, not text',
            'export const SCENE = 5;\n': 'SCENE is not an object',
            'export const SCENE = {glsl: `vec3 other(vec2 uv) { return vec3(0.); }`};\n': 'does not define vec3 scene(vec2 uv)',
            'export const SCENE = {glsl: `vec3 scene(vec2 uv) { return vec3(0.); }`, uniforms: 3};\n': 'SCENE.uniforms is number',
            'export const SCENE = {glsl: `vec3 scene(vec2 uv) { return vec3(0.); }`, size: 9};\n': 'SCENE has size',
            'export const SCENE = {glsl: `vec3 scene(vec2 uv) { return vec3(${document.title.length}); }`};\n': '`document`',
        }.items():
            with self.subTest(text=text):
                self.assertIn(words, '\n'.join(self.fence(text)))
        self.assertIn('at most 64 kB', '\n'.join(self.fence(GOOD + '// ' + 'x' * 70_000 + '\n')))

    def test_the_names_read_are_the_code_s_and_what_a_template_puts_in(self):
        names = [name for name, _ in self.tool.js_names(
            "const a = 'fetch'; // window\nconst b = `document ${c + `x ${d}`} self`; /* top */ e\n")]
        self.assertEqual(names, ['const', 'a', 'const', 'b', 'c', 'd', 'e'])
        self.assertEqual(self.tool.js_names('a\nb\n\nc'), [('a', 1), ('b', 2), ('c', 4)])


class ToolTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        (self.folder / 'state').mkdir()

    def run_tool(self, *words, code=0):
        # a PC whose own folder holds no picture tools: nothing can be drawn
        done = subprocess.run([sys.executable, str(TOOL), *words], capture_output=True, text=True, cwd=ROOT,
                              env={**os.environ, own.FOLDER: str(self.folder / 'themes'), 'XDG_STATE_HOME': str(self.folder / 'state')})
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def test_a_new_theme_s_copy_is_the_starter_s_under_its_name(self):
        self.run_tool('new', 'amber', '--key', '255,140,0')
        copy = (self.folder / 'themes' / 'amber' / 'monitor_copy.js').read_text(encoding='utf-8')
        self.assertIn("export const SCENE = {name: 'amber', glsl: GLSL};", copy)
        self.assertNotIn('THEME', copy)
        self.assertEqual(copy, STARTER.read_text(encoding='utf-8').replace('THEME', 'amber'))
        self.assertIn('monitor', self.run_tool('list'))

    def test_a_copy_that_cannot_be_drawn_here_fails_in_words_and_a_wrong_one_says_why_first(self):
        self.run_tool('new', 'amber', '--key', '255,140,0')
        said = self.run_tool('check', 'amber', 'monitor', code=1)
        self.assertIn('the copy cannot be drawn here, so it is not checked', said)
        self.assertRegex(said, r'monitor\s+FAIL')
        self.assertNotIn('Traceback', said)
        said = self.run_tool('view', 'amber', 'monitor', '--out', str(self.folder / 'view'), code=1)
        self.assertIn('the copy cannot be drawn here', said)
        copy = self.folder / 'themes' / 'amber' / 'monitor_copy.js'
        copy.write_text(copy.read_text(encoding='utf-8') + "fetch('http://example.com');\n", encoding='utf-8')
        said = self.run_tool('check', 'amber', 'monitor', code=1)
        self.assertIn('it names `fetch`', said)
        self.assertNotIn('cannot be drawn here', said)


if __name__ == '__main__':
    unittest.main()
