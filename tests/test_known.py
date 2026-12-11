"""orchestratorgb/devices/known.py: the list of every device the project knows by name, added or not yet.

What is held here: a row that is added names parts the shelf has (parts.py), each once, and a
row that is not added yet names none and says the folder it can be read in. Nothing is read of
any PC: the list is a module."""
import re
import unittest

from orchestratorgb.devices import known, parts

USB = re.compile(r'[0-9a-f]{4}:[0-9a-f]{4}')
FOLDER = re.compile(r'[A-Za-z0-9]+')
# How many USB ids were read from OpenLinkHub 0.9.0: the 172 of its table of product ids (its entry
# 0 is the memory, which has none) and the four screens its lcd folder opens by ids of their own.
READ_USB_IDS = 176


class RowTests(unittest.TestCase):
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


if __name__ == '__main__':
    unittest.main()
