"""tools/verify/page.py, what keeps it safe: nothing is drawn while the screen saver shows,
waited for by page.py and looked at again by the shooter while Chromium is up (page_shot.mjs,
with a made-up playwright-core), its pictures never go where a tree is, and it never empties
a folder it did not make. No browser and no app: nothing here draws or reads this PC."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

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


class DiffFolderTests(unittest.TestCase):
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


def side(ok_views, bad_views=(), shape='desktop 1600×900, moving'):
    views = [{'view': view, 'ok': True} for view in ok_views] + [{'view': view, 'ok': False} for view in bad_views]
    words = f'{len(views)} tab(s) looked at, ' + (f'{len(bad_views)} not right ({", ".join(bad_views)})' if bad_views else 'none failed')
    return {'ok': not bad_views, 'views': views, 'summary': words, 'shape': shape}


def drawn(changed=(), ok=True, missing=()):
    """A diff of nine tabs, `changed` of them changed."""
    same = [view for view in page.VIEWS if view not in changed]
    return {'ok': ok, 'changed': list(changed), 'same': same, 'missing': list(missing),
            'summary': page.diff_words(list(changed), same, list(missing))}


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


class PlacesTests(unittest.TestCase):
    def tree(self, folder):
        (folder / 'orchestratorgb').mkdir(parents=True)
        (folder / 'orchestratorgb' / '__init__.py').write_text('')        # a checkout's app folder, known by it
        (folder / 'orchestratorgb' / 'fan_map.py').write_text('')
        return folder

    def test_the_pictures_never_go_where_a_tree_is(self):
        # `compare --old-tree W/old --new-tree W/new --out W` must never delete both trees.
        work = Folder(self).root
        old, new = self.tree(work / 'old'), self.tree(work / 'new')
        for out in (work, old, new / 'pictures', old / 'orchestratorgb'):
            with self.subTest(out=out), self.assertRaises(page.Trouble):
                page.check_places(old, new, out)
        page.check_places(old, new, work / 'pictures')                    # beside them is fine
        with self.assertRaises(page.Trouble):
            page.check_places(work / 'nothing', new, work / 'pictures')
        with contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(page.main(['compare', '--old-tree', str(old), '--new-tree', str(new), '--out', str(work)]), 2)
        self.assertEqual(json.loads(said.getvalue())['could_not_run'], True)
        self.assertTrue((old / 'orchestratorgb' / 'fan_map.py').exists() and (new / 'orchestratorgb' / 'fan_map.py').exists())


if __name__ == '__main__':
    unittest.main()
