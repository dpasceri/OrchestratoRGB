"""orchestratorgb/pc/notes.py: where a PC's own notes are kept.

They are kept with everything else that is the PC's own and never in git, so the folder is
one name inside the state folder on every system. The command is run here with the state
folder stood up in a temporary place: no test writes into a real one.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from orchestratorgb.pc import notes
from orchestratorgb.engine import state

ROOT = Path(__file__).resolve().parents[1]


class NotesTests(unittest.TestCase):
    def test_the_notes_are_one_folder_inside_the_pcs_own_state_folder(self):
        self.assertEqual(notes.notes_dir(), state.state_dir() / 'notes')
        self.assertEqual(notes.notes_dir('/somewhere/else'), Path('/somewhere/else') / 'notes')

    def test_the_command_prints_the_folder_and_makes_it(self):
        with tempfile.TemporaryDirectory() as top:
            env = dict(os.environ, XDG_STATE_HOME=top, LOCALAPPDATA=top)
            done = subprocess.run([sys.executable, '-m', 'orchestratorgb.pc.notes'], cwd=ROOT, env=env,
                                  capture_output=True, text=True, timeout=60)
            self.assertEqual((done.returncode, done.stderr), (0, ''))
            folder = Path(top) / ('rgb-hardware' if os.name == 'nt' else 'rgb') / 'notes'
            self.assertEqual(done.stdout.strip(), str(folder))
            self.assertTrue(folder.is_dir())
            if os.name != 'nt':
                self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
            # a second run finds it there and says the same
            again = subprocess.run([sys.executable, '-m', 'orchestratorgb.pc.notes'], cwd=ROOT, env=env,
                                   capture_output=True, text=True, timeout=60)
            self.assertEqual((again.returncode, again.stdout), (0, done.stdout))


if __name__ == '__main__':
    unittest.main()
