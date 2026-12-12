"""The checks' map of where each file of the app went (tools/verify/layout.py and moves.toml): a
file named as it was before the app's code had folders is found in a tree laid out either way,
under either name of the app's folder, and the rules that guard the door between PCs and the
checklist's items still fire for a file that moved."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
VERIFY = ROOT / 'tools' / 'verify'


def load(name):
    spec = importlib.util.spec_from_file_location(f'layout_test_{name}', VERIFY / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


layout = load('layout')


def tree(*files):
    """A made-up tree holding these files (empty), in a folder of its own."""
    folder = tempfile.TemporaryDirectory()
    for file in files:
        path = Path(folder.name) / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('')
    return folder


class Table(unittest.TestCase):
    def test_every_move_is_whole(self):
        moves = tomllib.loads((VERIFY / 'moves.toml').read_text(encoding='utf-8'))['moved']
        self.assertTrue(moves)
        for move in moves:
            self.assertEqual(set(move), {'step', 'from', 'to'}, move)
            self.assertIsInstance(move['step'], int, move)
            self.assertNotEqual(move['from'], move['to'], move)
            self.assertEqual(move['from'].endswith('/'), move['to'].endswith('/'), f'a folder moves as a folder: {move}')
        froms = [move['from'] for move in moves]
        self.assertEqual(len(froms), len(set(froms)), 'a name moves once')
        self.assertEqual(sorted(move['step'] for move in moves), [move['step'] for move in moves], 'in the order they were made')

    def test_no_two_files_land_on_one_place(self):
        moves = layout.moves()
        ends = {}
        for old, _ in moves:
            if layout.earlier(old):
                continue                    # a later step of a file that moved twice
            final = (layout.later(old) or [old])[-1]
            self.assertNotIn(final, ends, f'{old} and {ends.get(final)} both end at {final}')
            ends[final] = old

    def test_every_file_here_is_found_where_it_is(self):
        package = layout.package(ROOT)
        self.assertIn(package, layout.PACKAGES)
        for path in sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / package).rglob('*.py')
                           if '__pycache__' not in p.parts):
            self.assertEqual(layout.path(ROOT, path), path)


class Finding(unittest.TestCase):
    def test_a_tree_before_the_moves(self):
        with tree('ledlab/__init__.py', 'ledlab/engine.py', 'ledlab/pad_keys/__init__.py', 'ledlab/pad_keys/ember.py',
                  'ledlab/screensaver/scenes/firefly/__init__.py') as root:
            self.assertEqual(layout.package(root), 'ledlab')
            self.assertEqual(layout.module(root, 'engine'), 'ledlab.engine')
            self.assertEqual(layout.module(root, 'pad_keys'), 'ledlab.pad_keys')
            self.assertEqual(layout.module(root, 'pad_keys.ember'), 'ledlab.pad_keys.ember')
            self.assertEqual(layout.module(root, 'screensaver.scenes.firefly'), 'ledlab.screensaver.scenes.firefly')
            self.assertEqual(layout.path(root, 'ledlab/engine.py'), 'ledlab/engine.py')
            self.assertIsNone(layout.module(root, 'nothing_of_the_kind'))

    def test_a_tree_after_the_moves(self):
        with tree('ledlab/__init__.py', 'ledlab/engine/__init__.py', 'ledlab/engine/engine.py',
                  'ledlab/devices/__init__.py', 'ledlab/devices/deck/__init__.py', 'ledlab/devices/deck/pad_keys.py',
                  'ledlab/themes/__init__.py', 'ledlab/themes/ember/__init__.py', 'ledlab/themes/ember/pad_keys.py',
                  'ledlab/themes/firefly/__init__.py', 'ledlab/themes/firefly/screensaver/__init__.py') as root:
            self.assertEqual(layout.module(root, 'engine'), 'ledlab.engine.engine')     # never the folder of that name
            self.assertEqual(layout.module(root, 'pad_keys'), 'ledlab.devices.deck.pad_keys')
            self.assertEqual(layout.module(root, 'pad_keys.ember'), 'ledlab.themes.ember.pad_keys')
            self.assertEqual(layout.module(root, 'screensaver.scenes.firefly'), 'ledlab.themes.firefly.screensaver')
            self.assertEqual(layout.path(root, 'ledlab/engine.py'), 'ledlab/engine/engine.py')
            self.assertEqual(layout.path(root, 'ledlab/engine/engine.py'), 'ledlab/engine/engine.py')

    def test_the_app_folder_under_the_projects_name(self):
        with tree('orchestratorgb/__init__.py', 'orchestratorgb/engine/__init__.py', 'orchestratorgb/engine/engine.py') as root:
            self.assertEqual(layout.package(root), 'orchestratorgb')
            self.assertEqual(layout.module(root, 'engine'), 'orchestratorgb.engine.engine')
            self.assertEqual(layout.path(root, 'ledlab/engine.py'), 'orchestratorgb/engine/engine.py')

    def test_a_module_written_after_the_moves_is_the_one_file_of_its_name_in_a_folder(self):
        with tree('orchestratorgb/__init__.py', 'orchestratorgb/devices/__init__.py', 'orchestratorgb/devices/lt100.py',
                  'orchestratorgb/map/twice.py', 'orchestratorgb/pc/twice.py') as root:
            self.assertEqual(layout.module(root, 'lt100'), 'orchestratorgb.devices.lt100')
            self.assertIsNone(layout.module(root, 'twice'))                 # two files of that name: neither is taken
            self.assertIsNone(layout.module(root, 'nothing_of_the_kind'))
        with tree('ledlab/__init__.py', 'ledlab/engine.py') as root:        # a tree before the moves has none
            self.assertIsNone(layout.module(root, 'lt100'))

    def test_a_tree_of_plain_modules_has_no_app_folder(self):
        with tree('anims.py', 'engine.py') as root:
            self.assertIsNone(layout.package(root))

    def test_every_name_a_file_has_had(self):
        names = layout.names('ledlab/ram.py')
        self.assertEqual(names[0], 'ledlab/ram.py')
        self.assertIn('ledlab/devices/ram.py', names)
        self.assertIn('orchestratorgb/devices/ram.py', names)
        self.assertIn('ledlab/ram.py', layout.names('orchestratorgb/devices/ram.py'))
        self.assertIn('ledlab/devices/ram.py', layout.names('orchestratorgb/devices/ram.py'))   # its own first name
        self.assertIn('ledlab/vendor/three/three.core.min.js', layout.names('ledlab/page/vendor/three/three.core.min.js'))
        self.assertEqual(layout.names('tests/test_layout.py'), ['tests/test_layout.py'])

    def test_vendor(self):
        self.assertTrue(layout.vendor('ledlab/vendor/three/x.js'))
        self.assertTrue(layout.vendor('ledlab/page/vendor/three/x.js'))
        self.assertFalse(layout.vendor('ledlab/page/case-view.js'))


class RulesFollow(unittest.TestCase):
    def test_the_door_is_watched_under_every_name(self):
        sys.path.insert(0, str(VERIFY))
        try:
            rules = load('rules')
        finally:
            sys.path.remove(str(VERIFY))
        for name in ('ledlab/beat.py', 'ledlab/link/beat.py', 'orchestratorgb/link/beat.py', 'ledlab/keeper.py',
                     'ledlab/engine/keeper.py', 'ledlab/link/pair.py', 'ledlab/link/private.py'):
            self.assertTrue(rules.door(name), name)
        for name in ('ledlab/state.py', 'ledlab/engine/state.py', 'tests/test_beat.py'):
            self.assertFalse(rules.door(name), name)

    def test_an_item_fires_for_a_file_that_moved(self):
        checklist = load('checklist')
        change = {'ledlab/devices/ram.py': {'added': ['x = 1'], 'removed': [], 'at': [1]}}
        item = {'id': 'ram', 'paths': ['ledlab/ram.py'], 'added': [], 'removed': [], 'skip': []}
        self.assertEqual([i['id'] for i in checklist.fire([item], change)], ['ram'])
        old = {'ledlab/ram.py': {'added': ['x = 1'], 'removed': [], 'at': [1]}}
        item = {'id': 'ram', 'paths': ['ledlab/devices/ram.py'], 'added': [], 'removed': [], 'skip': []}
        self.assertEqual([i['id'] for i in checklist.fire([item], old)], ['ram'])

    def test_what_is_never_read_is_never_read_under_another_name(self):
        checklist = load('checklist')
        item = {'id': 'any', 'paths': [], 'added': [], 'removed': [], 'skip': []}
        for path in ('ledlab/vendor/three/x.js', 'ledlab/page/vendor/three/x.js'):
            self.assertEqual(checklist.fire([item], {path: {'added': ['x'], 'removed': [], 'at': [1]}}), [], path)
        for path in ('REVIEW.md', 'docs/REVIEW.md'):
            self.assertEqual([i['id'] for i in checklist.fire([item], {path: {'added': ['x'], 'removed': [], 'at': [1]}})],
                             ['any'], f"the rules for a reviewer still fire the doc's questions ({path})")

    def test_only_the_vendors_own_folder_is_passed_over(self):
        layout = load('layout')
        for path in ('ledlab/vendor/three/x.js', 'ledlab/page/vendor/three/x.js', 'orchestratorgb/page/vendor/three/x.js'):
            self.assertTrue(layout.vendor(path), path)
        for path in ('tools/vendor/beat.key', 'ledlab/x/vendor/beat.key', 'vendor/x.py', 'docs/vendor.md'):
            self.assertFalse(layout.vendor(path), path)

    def test_a_new_file_in_a_new_folder_asks_what_its_kind_asks(self):
        """An item's paths name the files where they are now, so a file added after the move asks
        the questions its kind asks; read from the checklist as the tree has it."""
        checklist = load('checklist')
        items = tomllib.loads((ROOT / 'tools/verify/checklist.toml').read_text())['item']
        for item in items:
            for key in ('paths', 'added', 'removed', 'skip', 'seen'):
                item.setdefault(key, [])
        wanted = {'ledlab/page/case-newpart.js': 'new-hardware-never-breaks-the-view',
                  'ledlab/devices/deck/key_icons/newkey.py': 'picture-must-not-raise',
                  'ledlab/devices/deck/warp_newpage.py': 'picture-must-not-raise',
                  'ledlab/themes/newtheme/look.py': 'same-lights-when-meant',
                  'ledlab/themes/newtheme/deck_key.py': 'looks-not-gimmicks',
                  'ledlab/themes/beads/screensaver_next/__init__.py': 'screen-saver-and-pixels',
                  'ledlab/link/beat.py': 'the-door-between-pcs',
                  'docs/REVIEW_EVAL.md': 'the-checks-themselves'}
        for path, name in wanted.items():
            fired = [i['id'] for i in checklist.fire(items, {path: {'added': ['x'], 'removed': [], 'at': [1]}})]
            self.assertIn(name, fired, path)
        warp = [i['id'] for i in checklist.fire(items, {'orchestratorgb/engine/warp_new.py': {'added': ['warp = 1'], 'removed': [], 'at': [1]}})]
        self.assertIn('time-warp-limits', warp, 'a new Time Warp file beside the engine')
        key = [i['id'] for i in checklist.fire(items, {'ledlab/themes/beads/screensaver_key.py': {'added': ['x'], 'removed': [], 'at': [1]}})]
        self.assertNotIn('screen-saver-and-pixels', key, "a deck key's picture is not the screen saver")



class DocsFollow(unittest.TestCase):
    def test_a_folder_of_modules_names_nothing(self):
        """A folder made a package by an empty __init__.py is not a module a page names: a
        page's `map.devices` is still a field of an answer, while a module's name in it is
        still checked."""
        docclaims = load('docclaims')
        with tree('ledlab/__init__.py', 'ledlab/map/__init__.py', 'docs/X.md') as root:
            (Path(root) / 'ledlab/__init__.py').write_text('"""The app."""\n')
            (Path(root) / 'ledlab/map/kinds.py').write_text('KINDS = {}\n')
            (Path(root) / 'docs/X.md').write_text('`map.devices` lists the devices; `kinds.KINDS` holds them; '
                                                   '`kinds.NOTHING` does not.\n')
            found = {f['claim'] for f in docclaims.check(root, ['docs/X.md'])}
        self.assertNotIn('map.devices', found)
        self.assertIn('kinds.NOTHING', found)
        self.assertNotIn('kinds.KINDS', found)


    def test_a_reworked_scene_beside_a_themes_own_rests_on_its_folder(self):
        """A theme's screen saver scene is reworked in a folder beside it that is there only while
        it is reworked: a page may name that folder by a placeholder for the theme."""
        docclaims = load('docclaims')
        with tree('ledlab/__init__.py', 'ledlab/themes/__init__.py', 'ledlab/themes/ember/__init__.py',
                  'ledlab/themes/ember/screensaver/__init__.py', 'docs/X.md') as root:
            (Path(root) / 'ledlab/__init__.py').write_text('"""The app."""\n')
            (Path(root) / 'docs/X.md').write_text('A scene is reworked in `themes/<name>/screensaver_next/`; '
                                                   'nothing is kept in `themes/<name>/nowhere/`.\n')
            found = {f['claim'] for f in docclaims.check(root, ['docs/X.md'])}
        self.assertNotIn('themes/<name>/screensaver_next/', found)
        self.assertIn('themes/<name>/nowhere/', found)


if __name__ == '__main__':
    unittest.main()
