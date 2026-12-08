"""python3 -m ledlab.modules: every module the project comes with, read from the code's own shelves.

What is held here: the list is one group for each shelf, in docs/PARTS.md's order, and every
name on a shelf is printed under its group's heading, once; what a line says of a module is
its shelf's; no line is printed twice; the command ends 0, and --help says what it is; and run
as a command, in a Python of its own whose PC has a build of its own, it opens nothing in that
PC's folder, no device, no socket and no program, and prints what it prints anywhere.

Every file written here is in a folder made for the test."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from ledlab import anims, build, drawings, kinds, modules, parts, rig

ROOT = Path(__file__).resolve().parents[1]

# `python3 -m ledlab.modules` as it runs, with what the Python does heard as it happens: every file it
# opens, and every socket it makes and program it starts. Then what was heard, as JSON, on the last line.
HEARD = ('import json, os, runpy, sys\n'
         'opened, other = [], []\n'
         'def heard(event, args):\n'
         "    if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):\n"
         '        opened.append(os.path.abspath(os.fsdecode(args[0])))\n'
         "    elif event.startswith(('socket.', 'subprocess.')) or event in ('os.system', 'os.exec', 'os.posix_spawn'):\n"
         '        other.append(event)\n'
         'sys.addaudithook(heard)\n'
         "sys.argv = ['ledlab.modules']\n"
         'code = 0\n'
         'try:\n'
         "    runpy.run_module('ledlab.modules', run_name='__main__', alter_sys=True)\n"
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

    def test_it_ends_well_with_a_line_before_the_groups_and_one_after(self):
        self.assertEqual(self.code, 0)
        self.assertEqual(len(self.first), 1)
        self.assertIn('docs/PARTS.md', self.first[0])
        self.assertEqual(self.last, ['A device the project knows by name and has not added yet is listed by python3 -m ledlab.known, '
                                     'and docs/ADDING.md says how one is added.'])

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

    def test_no_line_is_printed_twice(self):
        said = [line for line in self.lines if line]
        self.assertEqual(len(said), len(set(said)))

    def test_what_a_line_says_of_a_module_is_its_shelfs(self):
        for name, line in self.rows(0).items():
            part = parts.SHELF[name]
            self.assertIn(part.says, line)
            if not part.lights:
                self.assertTrue(line.endswith('Lights: none'), line)
            elif len(part.lights) > 3:              # many: each by its name, and how many they have in all
                self.assertTrue(line.endswith(f'{", ".join(part.lights)}, {sum(part.lights.values())} in all'), line)
            else:
                self.assertTrue(line.endswith(', '.join(f'{light} {count}' for light, count in part.lights.items())), line)
        for name, line in self.rows(1).items():
            self.assertIn(f'{kinds.KINDS[name].name}: {sum(ring.count for ring in kinds.KINDS[name].rings)} lights', line)
        for name, line in self.rows(2).items():
            self.assertTrue(line.endswith(kinds.ABOUT[name]), line)
        for name, line in self.rows(3).items():
            if name in drawings.CARD_SLOTS:         # which card a slot's drawing is, is a build's: the line says the slot
                self.assertIn(f'slot ({drawings.CARD_SLOTS[name][1]})', line)
            elif name in drawings.BROUGHT:
                self.assertIn(drawings.BROUGHT[name].says, line)
                for part in drawings.BROUGHT[name].parts:
                    self.assertIn(f'"{part}"', line)
            elif name in drawings.SHELF:
                self.assertIn(drawings.SHELF[name].says, line)
            for need in drawings.SHELF[name].needs if name in drawings.SHELF else ():
                self.assertIn(drawings.how(need), line)
        for name, line in self.rows(4).items():
            self.assertTrue(line.endswith(drawings.CARDS[name].says), line)
        for place, line in self.rows(5).items():
            self.assertTrue(line.endswith(' or '.join(build.SECOND_PC[place])), line)
        for theme, line in self.rows(6).items():
            self.assertTrue(line.endswith(f'ledlab/rig_{theme}.py'), line)
            self.assertTrue((ROOT / 'ledlab' / f'rig_{theme}.py').is_file(), theme)
        for name, line in self.rows(7).items():
            scene = anims.SCENES[name]
            where = scene.__module__.replace('.', '/') + '.py'
            self.assertTrue(line.endswith(f'{scene.__name__}, in {where}'), line)
            self.assertTrue((ROOT / where).is_file(), where)

    def test_help_says_what_it_is_and_any_other_word_is_refused(self):
        code, said = run('--help')
        self.assertEqual((code, said), (0, [modules.__doc__.strip()]))
        self.assertIn('python3 -m ledlab.modules', said[0])
        for words in (('all',), ('--help', 'all'), ('check',)):
            with self.subTest(words=words):
                self.assertEqual(run(*words), (2, [modules.__doc__.strip()]))

    def test_run_as_a_command_it_reads_nothing_of_the_pcs_own_folder(self):
        top = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in ('rgb', 'rgb-hardware'):    # the PC's own folder, by the name each system gives it, with a build of its own
            (top / name).mkdir()
            (top / name / 'build.json').write_text(json.dumps({'cards': {'card-top': 'powercolor'}}), encoding='utf-8')
        done = subprocess.run([sys.executable, '-c', HEARD], capture_output=True, text=True, timeout=180,
                              env={**os.environ, 'PYTHONPATH': str(ROOT), 'XDG_STATE_HOME': str(top), 'LOCALAPPDATA': str(top)})
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        *printed, blank, last = done.stdout.splitlines()
        code, opened, other = json.loads(last)
        self.assertEqual((code, blank), (0, ''))
        folder = os.path.normcase(str(top)) + os.sep
        self.assertEqual([path for path in opened if os.path.normcase(path).startswith(folder)], [],
                         "a file in the PC's own folder was opened")
        self.assertEqual([path for path in opened if path.startswith(('/dev/', '/sys/', '/proc/'))], [], 'a device or the kernel was asked')
        self.assertEqual(other, [], 'a socket was made or a program started')
        self.assertEqual(printed, self.lines, 'what it prints depends on the PC')


if __name__ == '__main__':
    unittest.main()
