"""A file only its owner can read (orchestratorgb/link/private.py), on Linux and on Windows.

The same tests run on both. On Windows two more ask Windows itself, through its own
`icacls`, who is let into the file: a proof by another way than the one the file under
test uses.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from orchestratorgb.link import private

KEY = bytes(range(32))


def let_in(path):
    """Who Windows' own icacls lists for a file: one line a user."""
    said = subprocess.run(['icacls', str(path)], capture_output=True, text=True, check=True).stdout
    return [line.replace(str(path), '').strip() for line in said.splitlines() if ':(' in line]


class PrivateTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / 'beat.key'

    def test_what_is_written_is_read_back_and_is_private(self):
        private.write_private(self.path, KEY)
        self.assertEqual(self.path.read_bytes(), KEY)
        self.assertTrue(private.is_private(self.path))
        self.assertEqual([found.name for found in Path(self.folder.name).iterdir()], ['beat.key'])     # nothing left beside it

    def test_a_file_written_the_usual_way_in_an_open_folder_is_not_private(self):
        if private.WINDOWS:
            self.path.write_bytes(KEY)          # takes its folder's list: the system and the administrators are in it
        else:
            self.path.write_bytes(KEY)
            os.chmod(self.path, 0o644)
        self.assertFalse(private.is_private(self.path))

    def test_writing_over_a_file_that_was_not_private_makes_it_so(self):
        self.path.write_bytes(b'old')
        if not private.WINDOWS:
            os.chmod(self.path, 0o666)
        self.assertFalse(private.is_private(self.path))
        private.write_private(self.path, KEY)
        self.assertEqual(self.path.read_bytes(), KEY)
        self.assertTrue(private.is_private(self.path))

    def test_writing_again_replaces_and_stays_private(self):
        private.write_private(self.path, b'first')
        private.write_private(self.path, KEY)
        self.assertEqual(self.path.read_bytes(), KEY)
        self.assertTrue(private.is_private(self.path))

    def test_a_half_written_file_left_by_a_run_that_died_is_not_trusted(self):
        left = self.path.with_name('beat.key.new')
        left.write_bytes(b'left over, and with its folder\'s permissions')
        private.write_private(self.path, KEY)
        self.assertFalse(left.exists())
        self.assertEqual(self.path.read_bytes(), KEY)
        self.assertTrue(private.is_private(self.path))

    def test_it_takes_bytes_and_nothing_else(self):
        with self.assertRaises(TypeError):
            private.write_private(self.path, 'a key as text')
        self.assertFalse(self.path.exists())

    def test_a_file_that_is_not_there_is_an_error_not_a_no(self):
        with self.assertRaises(OSError):
            private.is_private(self.path)

    def test_a_folder_that_is_not_there_is_an_error_and_nothing_is_left(self):
        with self.assertRaises(OSError):
            private.write_private(Path(self.folder.name) / 'no such folder' / 'beat.key', KEY)

    @unittest.skipUnless(private.WINDOWS, 'asks Windows who may read the file')
    def test_windows_itself_lists_one_user_and_nothing_from_the_folder(self):
        private.write_private(self.path, KEY)
        listed = let_in(self.path)
        self.assertEqual(len(listed), 1, listed)
        self.assertTrue(listed[0].endswith(':(F)'), listed)                 # full access, and not marked (I): not from the folder
        me = subprocess.run(['whoami'], capture_output=True, text=True, check=True).stdout.strip().lower()
        self.assertEqual(listed[0].rsplit(':', 1)[0].lower(), me)
        usual = Path(self.folder.name) / 'usual.txt'
        usual.write_bytes(b'x')
        self.assertGreater(len(let_in(usual)), 1)                           # the folder's own list names more than one

    @unittest.skipUnless(private.WINDOWS, 'changes the list as Windows has it')
    def test_letting_one_more_user_in_is_seen(self):
        private.write_private(self.path, KEY)
        subprocess.run(['icacls', str(self.path), '/grant', '*S-1-5-32-545:(R)'], capture_output=True, check=True)     # the Users group
        self.assertFalse(private.is_private(self.path))

    @unittest.skipIf(private.WINDOWS, 'modes are Linux\'s way')
    def test_on_linux_it_is_mode_600_whatever_the_umask(self):
        before = os.umask(0)
        try:
            private.write_private(self.path, KEY)
        finally:
            os.umask(before)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        os.chmod(self.path, 0o640)
        self.assertFalse(private.is_private(self.path))


if __name__ == '__main__':
    unittest.main()
