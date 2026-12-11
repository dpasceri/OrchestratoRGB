"""This PC's own notes: where they are kept.

The repository holds what is true for everyone who has this project. What is true of one
PC (which parts it has and where they sit, what was tried on it and what was seen, what
its owner asked for, what is still to do there) is written down on that PC, in the folder
`notes` of the folder that already holds everything else that is the PC's own and never in
git (state.state_dir()). Notes on a page's subject are in a file of the page's own name
there: what belongs beside AGENTS.md is `AGENTS.md` in that folder, what belongs beside
docs/HARDWARE.md is `docs/HARDWARE.md`.

    python3 -m orchestratorgb.pc.notes        prints the folder, and makes it where it is not there yet
"""
import os
from pathlib import Path

from ..engine.state import state_dir


def notes_dir(state=None):
    """The folder this PC's own notes are kept in: `notes` in its state folder, or in the
    state folder that is named."""
    return (state_dir() if state is None else Path(state)) / 'notes'


def main():
    folder = notes_dir()
    folder.mkdir(parents=True, exist_ok=True)
    if os.name != 'nt':
        folder.chmod(0o700)             # a PC's notes hold its owner's words: theirs alone to read
    print(folder)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
