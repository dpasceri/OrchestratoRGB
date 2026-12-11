"""python3 -m orchestratorgb.modules: every module the project comes with, read from the code's own shelves.

What is held here: the list is one group for each shelf, in docs/PARTS.md's order, and every
name on a shelf is printed under its group's heading, once."""
from pathlib import Path
import unittest

from orchestratorgb.themes import anims, rig
from orchestratorgb import modules
from orchestratorgb.page import drawings
from orchestratorgb.devices import parts
from orchestratorgb.pc import build
from orchestratorgb.map import kinds

ROOT = Path(__file__).resolve().parents[1]

# `python3 -m orchestratorgb.modules` as it runs, with what the Python does heard as it happens: every file it
# opens, and every socket it makes and program it starts. Then what was heard, as JSON, on the last line.
HEARD = ('import json, os, runpy, sys\n'
         'opened, other = [], []\n'
         'def heard(event, args):\n'
         "    if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):\n"
         '        opened.append(os.path.abspath(os.fsdecode(args[0])))\n'
         "    elif event.startswith(('socket.', 'subprocess.')) or event in ('os.system', 'os.exec', 'os.posix_spawn'):\n"
         '        other.append(event)\n'
         'sys.addaudithook(heard)\n'
         "sys.argv = ['orchestratorgb.modules']\n"
         'code = 0\n'
         'try:\n'
         "    runpy.run_module('orchestratorgb.modules', run_name='__main__', alter_sys=True)\n"
         'except SystemExit as end:\n'
         '    code = end.code\n'
         "print('\\n' + json.dumps([code, opened, other]))\n")


def run(*words):
    """(what the command returned, the lines it printed), in this Python."""
    lines = []
    return modules.main(list(words), say=lines.append), lines


def cut(lines):
    """The printed list at its empty lines: [[a line, ...], ...]."""
    blocks = [[]]
    for line in lines:
        if line:
            blocks[-1].append(line)
        else:
            blocks.append([])
    return blocks


class ListTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(build.use, None)        # main() names the folder a build is read from; this program's own again after
        self.code, self.lines = run()
        first, *self.groups, last = cut(self.lines)
        self.first, self.last = first, last

    def rows(self, at):
        """{a module's name: its line} of the group at `at`, in the printed order."""
        return {line.split()[0]: line for line in self.groups[at][1:]}

    def test_every_name_on_each_shelf_is_printed_under_its_group_once(self):
        shelves = [parts.SHELF, kinds.KINDS, kinds.CASES, drawings.PAGE, build.CARD_MODELS, build.SECOND_PC, rig.THEMES,
                   anims.SCENES]
        self.assertEqual(len(self.groups), len(shelves))
        for at, (group, shelf) in enumerate(zip(self.groups, shelves)):
            with self.subTest(group=group[0]):
                heading, *lines = group
                self.assertFalse(heading.startswith(' '), heading)
                self.assertTrue(lines and all(line.startswith('  ') and not line.startswith('   ') for line in lines), group)
                self.assertEqual([line.split()[0] for line in lines], list(shelf))


if __name__ == '__main__':
    unittest.main()
