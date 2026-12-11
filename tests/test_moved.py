"""tools/moved.py: a PC's own tests and notes brought along after the app's code was given
folders and its package the project's name, by the same table the repository moved by."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location('moved', ROOT / 'tools' / 'moved.py')
moved = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(moved)


def along(text, python=True):
    return moved.brought_along(text, python)


class Imports(unittest.TestCase):
    def test_a_module_that_moved_is_imported_from_where_it_is(self):
        self.assertEqual(along('from ledlab import keeper\n'), 'from orchestratorgb.engine import keeper\n')
        self.assertEqual(along('import ledlab.machine as machine\n'), 'import orchestratorgb.map.machine as machine\n')

    def test_a_module_renamed_by_its_folder_keeps_its_name_where_it_is_used(self):
        self.assertEqual(along('from ledlab import rig_beads\n'),
                         'from orchestratorgb.themes.beads import look as rig_beads\n')
        self.assertEqual(along('from ledlab import rig_beads as rb\n'), 'from orchestratorgb.themes.beads import look as rb\n')

    def test_a_statement_whose_modules_went_apart_is_parted(self):
        self.assertEqual(along('from ledlab import anims, modules\n'),
                         'from orchestratorgb.themes import anims\nfrom orchestratorgb import modules\n')

    def test_an_import_written_in_a_string_is_brought_along_on_its_line(self):
        self.assertEqual(along("CODE = 'from ledlab import build, looks\\n'\n"),
                         "CODE = 'from orchestratorgb.pc import build; from orchestratorgb.themes import looks\\n'\n")


class Words(unittest.TestCase):
    def test_paths_dotted_names_and_commands(self):
        self.assertEqual(along("patch('ledlab.keeper.Keeper')"), "patch('orchestratorgb.engine.keeper.Keeper')")
        self.assertEqual(along("'ledlab/rig_ember.py'"), "'orchestratorgb/themes/ember/look.py'")
        self.assertEqual(along("new URL('../ledlab/case-fans.js', import.meta.url)", False),
                         "new URL('../orchestratorgb/page/case-fans.js', import.meta.url)")
        self.assertEqual(along('python3 -m ledlab.fan_map', False), 'python3 -m orchestratorgb.page.fan_map')
        self.assertEqual(along('python3 -m ledlab', False), 'python3 -m orchestratorgb')
        self.assertEqual(along('one file a theme, `ledlab/rig_<theme>.py`', False), 'one file a theme, `orchestratorgb/themes/<theme>/look.py`')

    def test_the_rest_of_an_import_line_is_brought_along_too(self):
        self.assertEqual(along('from ledlab import keeper  # see ledlab/keeper.py\n'),
                         'from orchestratorgb.engine import keeper  # see orchestratorgb/engine/keeper.py\n')
        self.assertEqual(along("from ledlab import keeper; P = 'ledlab.keeper.Keeper'\n"),
                         "from orchestratorgb.engine import keeper; P = 'orchestratorgb.engine.keeper.Keeper'\n")

    def test_what_only_contains_the_word_is_left_alone(self):
        for text in ("IDENTITY = 'ledlab-beat-1'", "b'ledlab-pair-1'", '(103b1eb:ledlab/ram.py)', 'LEDLAB = 1'):
            self.assertEqual(along(text), text)

    def test_what_was_brought_along_once_is_not_changed_again(self):
        text = 'from ledlab import keeper, rig_beads\nX = "ledlab/rig_ember.py"\n'
        once = along(text)
        self.assertEqual(along(once), once)


class Folders(unittest.TestCase):
    def test_a_folder_of_tests_is_rewritten_and_what_wants_a_hand_is_named(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'test_x_here.py').write_text("from ledlab import keeper\nP = Path(keeper.__file__).parent\n"
                                                          "M = sys.modules[f'ledlab.rig_{theme}']\nC = b'python3\\0-m\\0ledlab\\0'\n")
            (Path(folder) / 'notes.bin').write_bytes(b'\x00ledlab')
            said = []
            changed = moved.tests(folder, say=said.append)
            self.assertEqual([p.name for p in changed], ['test_x_here.py'])
            self.assertTrue((Path(folder) / 'test_x_here.py').read_text().startswith('from orchestratorgb.engine import keeper\n'))
            for n in (2, 3, 4):
                self.assertTrue(any(f'look at it by hand, line {n}' in line for line in said), (n, said))
            self.assertEqual((Path(folder) / 'notes.bin').read_bytes(), b'\x00ledlab')
            self.assertEqual(moved.tests(folder, say=said.append), [])
            (Path(folder) / 'test_y_here.py').write_text('from ledlab import keeper\n')
            dry = []
            moved.tests(folder, dry=True, say=dry.append)
            self.assertEqual((Path(folder) / 'test_y_here.py').read_text(), 'from ledlab import keeper\n')
            self.assertTrue(any('would rewrite' in line and 'test_y_here.py' in line for line in dry), dry)

    def test_a_note_follows_its_page_and_a_clash_is_left_for_a_hand(self):
        with tempfile.TemporaryDirectory() as folder:
            notes = Path(folder)
            (notes / 'ledlab').mkdir()
            (notes / 'ledlab' / 'README.md').write_text("# Notes for ledlab/README.md: this PC's own\n\nkept as written\n")
            (notes / 'docs').mkdir()
            (notes / 'REVIEW.md').write_text("# Notes for REVIEW.md: this PC's own\n")
            (notes / 'docs' / 'REVIEW.md').write_text('another page of that name, once\n')
            said = []
            moved.notes(notes, say=said.append)
            self.assertEqual((notes / 'docs' / 'ENGINE.md').read_text(),
                             "# Notes for docs/ENGINE.md (ledlab/README.md until 2026-12-11): this PC's own\n\nkept as written\n")
            self.assertFalse((notes / 'ledlab').exists())
            self.assertTrue((notes / 'REVIEW.md').exists())
            self.assertTrue(any('put them together by hand' in line for line in said), said)


if __name__ == '__main__':
    unittest.main()
