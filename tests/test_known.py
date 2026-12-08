"""ledlab/known.py: the list of every device the project knows by name, added or not yet.

The rows are held to their shape, to the shelf of parts (parts.py) and to the ids the app's
own files find their devices by. Nothing is read of any PC: the list is a module."""
import re
import unittest

from ledlab import found, known, parts

USB = re.compile(r'[0-9a-f]{4}:[0-9a-f]{4}')
FOLDER = re.compile(r'[A-Za-z0-9]+')
# How many USB ids were read from OpenLinkHub 0.9.0: the 172 of its table of product ids (its entry
# 0 is the memory, which has none) and the four screens its lcd folder opens by ids of their own.
READ_USB_IDS = 176


class RowTests(unittest.TestCase):
    def test_every_row_is_well_formed(self):
        self.assertGreater(len(known.ROWS), 200)
        for row in known.ROWS:
            with self.subTest(row=row[:4]):
                self.assertIsInstance(row, known.Known)
                self.assertTrue(row.name and row.name == row.name.strip() and '\n' not in row.name)
                self.assertIn(row.kind, known.KINDS)
                self.assertIsInstance(row.parts, tuple)
                if row.usb is None:                 # no USB id finds it: how it is reached is said
                    self.assertTrue(row.where)
                    self.assertIsNone(row.ids)
                else:
                    self.assertTrue(USB.fullmatch(row.usb), row.usb)
                    self.assertIsNone(row.where)
                    self.assertEqual(row.ids, tuple(row.usb.split(':')))
                    self.assertEqual([len(part) for part in row.ids], [4, 4])
                if row.folder is not None:
                    self.assertTrue(FOLDER.fullmatch(row.folder), row.folder)
                if row.note is not None:            # a note is put into a sentence: one line, no full stop of its own
                    self.assertTrue(row.note and '\n' not in row.note and not row.note.endswith('.'), row.note)
                self.assertEqual(row.state, known.ADDED if row.added else known.NOT_YET)

    def test_no_usb_id_is_listed_twice_and_no_other_row_either(self):
        ids = [row.usb for row in known.ROWS if row.usb]
        self.assertEqual(sorted(set(ids)), sorted(ids))
        self.assertEqual(len(known.by_ids()), len(ids))
        others = [(row.name, row.folder, row.where) for row in known.ROWS if not row.usb]
        self.assertEqual(sorted(set(others), key=str), sorted(others, key=str))

    def test_every_added_row_names_real_parts_and_every_other_row_names_where_it_can_be_read(self):
        for row in known.ROWS:
            with self.subTest(row=row[:4]):
                if row.added:
                    self.assertEqual([part for part in row.parts if part not in parts.SHELF], [])
                    self.assertEqual(len(set(row.parts)), len(row.parts))
                else:
                    self.assertEqual(row.parts, ())
                    self.assertTrue(row.folder, 'a device that is not added yet has a folder to be read in')
        self.assertTrue(any(row.added for row in known.ROWS))
        self.assertTrue(any(not row.added for row in known.ROWS))

    def test_a_row_with_no_folder_is_this_projects_own_and_added(self):
        own = [row for row in known.ROWS if row.folder is None]
        self.assertTrue(own)
        for row in own:
            self.assertTrue(row.added, row.name)

    def test_it_says_which_version_it_was_read_from_and_how_many_ids_that_gave(self):
        self.assertEqual(known.READ_FROM, 'OpenLinkHub 0.9.0')
        self.assertTrue(known.REPOSITORY.startswith('https://'))
        self.assertIn(known.READ_FROM, known.__doc__)
        self.assertEqual(len([row for row in known.ROWS if row.usb and row.folder]), READ_USB_IDS)

    def test_a_device_behind_a_receiver_names_a_receiver_that_is_on_the_list(self):
        receivers = {row.folder for row in known.ROWS if row.kind == 'wireless receiver'}
        behind = [row for row in known.ROWS if row.where and row.where.startswith('through its wireless receiver')]
        self.assertGreater(len(behind), 30)
        for row in behind:
            self.assertIsNone(row.usb)
            self.assertIn(row.where[len('through its wireless receiver ('):-1], receivers, row.name)
        for row in known.ROWS:
            if row.kind == 'wireless receiver':
                self.assertTrue(row.usb, row.name)          # a receiver is what /sys shows


class ShelfTests(unittest.TestCase):
    """The list against what the app has: each part that is found by USB ids has its row."""

    def test_each_part_the_app_finds_by_usb_ids_has_its_row(self):
        rows = known.by_ids()
        for part, ids in found.USB.items():
            with self.subTest(part=part):
                row = rows[found._ids(*ids)]
                self.assertEqual(row.parts, (part,))
                if part == 'mouse':             # lit by the app, its DPI and sniper buttons resting: the row says so
                    self.assertIn('DPI and sniper buttons do nothing', row.note)

    def test_the_hub_and_the_boards_chip_are_added_by_the_parts_that_go_by_them(self):
        rows = known.by_ids()
        self.assertEqual(rows[found.LINK_HUB].parts, ('hubs', 'twelve-fans'))
        self.assertEqual(rows[found.LINK_HUB].folder, 'lsh')
        self.assertEqual(rows[found.CHIP].parts, ('case-strip', 'board'))
        ram, = [row for row in known.ROWS if row.parts == ('ram',)]
        self.assertEqual((ram.usb, ram.where), (None, known.MEMORY_BUS))

    def test_a_twin_of_an_added_device_with_other_ids_is_not_added(self):
        """The app matches by ids: the smaller MM700 is another row than the pad the app lights."""
        rows = known.by_ids()
        self.assertEqual(rows[('1b1c', '1bc9')].parts, ('mousepad',))
        self.assertFalse(rows[('1b1c', '1b9b')].added)
        self.assertEqual(rows[('1b1c', '1b9b')].folder, rows[('1b1c', '1bc9')].folder)

    def test_what_the_docstring_leaves_out_is_left_out(self):
        rows = known.by_ids()
        for ids in (('1b1c', '0a45'), ('1b1c', '0a6a'), ('1b1c', '1d0d')):
            self.assertNotIn(ids, rows)
            self.assertIn(':'.join(ids), known.__doc__)


class CommandTests(unittest.TestCase):
    def printed(self, argv=()):
        lines = []
        return known.main(list(argv), lines.append), lines

    def test_it_prints_every_row_once_kind_by_kind_with_the_added_first(self):
        code, lines = self.printed()
        self.assertEqual(code, 0)
        added = sum(row.added for row in known.ROWS)
        self.assertEqual(lines[0], f'{len(known.ROWS)} devices are known to this project by name: {added} added, which the app '
                                   f'drives, and {len(known.ROWS) - added} not yet.')
        self.assertIn(known.READ_FROM, lines[1])
        self.assertIn('docs/ADDING.md', lines[2])
        rows = [line for line in lines if line.startswith(('  added  ', '  not yet'))]
        self.assertEqual(len(rows), len(known.ROWS))
        heads = [at for at, line in enumerate(lines) if re.fullmatch(r'[a-z ]+: \d+, \d+ added', line)]
        self.assertEqual([lines[at].split(':')[0] for at in heads], [kind for kind in known.KINDS if any(row.kind == kind for row in known.ROWS)])
        for at, end in zip(heads, heads[1:] + [len(lines)]):
            kind, counts = lines[at].split(': ')
            of = [row for row in known.ROWS if row.kind == kind]
            self.assertEqual(counts, f'{len(of)}, {sum(row.added for row in of)} added')
            states = [line.split()[0] for line in lines[at + 1:end] if line.startswith(('  added  ', '  not yet'))]
            self.assertEqual(states, sorted(states))            # 'added' before 'not': the added first
            self.assertEqual(len(states), len(of))
        self.assertEqual(sum(int(lines[at].split(': ')[1].split(',')[0]) for at in heads), len(known.ROWS))

    def test_a_row_says_its_ids_or_how_it_is_reached_and_its_part_or_its_folder(self):
        _, lines = self.printed()
        hub, = [line for line in lines if 'USB 1b1c:0c3f' in line]
        self.assertTrue(hub.startswith('  added    iCUE LINK System Hub '), hub)
        self.assertTrue(hub.endswith("the app's part: hubs, twelve-fans"), hub)
        k55, = [line for line in lines if 'USB 1b1c:1b3d' in line]
        self.assertEqual(k55.split(), ['not', 'yet', 'K55', 'RGB', 'USB', '1b1c:1b3d', 'k55'])
        behind, = [line for line in lines if line.rstrip().endswith(' ironclawW')]
        self.assertIn('IRONCLAW RGB WIRELESS', behind)
        self.assertIn('through its wireless receiver (slipstream)', behind)
        at = next(at for at, line in enumerate(lines) if 'USB 1b1c:1b5c' in line)
        self.assertIn('DPI and sniper buttons', lines[at + 1])              # a row's note, on the line under it

    def test_a_word_after_the_command_gets_the_manual(self):
        code, lines = self.printed(['--all'])
        self.assertEqual(code, 2)
        self.assertIn('python3 -m ledlab.known', '\n'.join(lines))
        self.assertFalse(any(line.startswith('  not yet') for line in lines))


if __name__ == '__main__':
    unittest.main()
