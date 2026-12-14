"""The deck's theme page: which key does what, and the themes on it.

The left key of the main page's third row (KEY) shows the theme the lights
are on, and opens the page. It then covers all twelve keys until Back:

      the nine before | back  | the next nine
      theme           | theme | theme
      theme           | theme | theme
      theme           | theme | theme

Nine themes show at a time, a sheet of them, in the order of THEMES, left to
right and top to bottom. With more than nine, the arrow on the right turns to
the next sheet and the one on the left to the one before. An arrow that leads
nowhere is a dark key that does nothing, and so is a place no theme stands in:
with nine themes or fewer the page has no arrow at all. The page opens on the
sheet the lights' theme is on.

A theme's key chooses it at once, and the page stays: Back alone leaves it.

THEMES is the one list of what the page offers, and so of what the deck can
choose. A theme is on the page when its name is here; where it stands follows
from its place in the list alone, so a theme added at the end moves no other.
What a name here needs, and what else a theme may bring: docs/ADDING.md, "A
theme". Standard library only: deck_press.py reads the names, and the viewer
imports that without the engine.

A PC's own themes are on the page too, after the project's (OURS), each in the
place its own folder gives it: themes/own.py finds them in the PC's own folder
as this file is loaded, and says what such a theme is. One of them may stand in
the place of one of the project's, which is then off the page (own.on_page). A
place in THEMES may be None: kept for a theme of this PC's own that is not live
yet, a dark key that does nothing, so the rows stand where the places put them.
"""
import re

from ...themes import own

KEY = 6                         # on the main page: shows the lights' theme, opens this page
PREV, BACK, NEXT = 0, 1, 2      # the page's top row
SLOTS = (3, 4, 5, 6, 7, 8, 9, 10, 11)       # where a sheet's themes stand, in order
GUARD_S = 0.35                  # one key pressed twice is one press: for this long after the page opens, the
                                # theme standing where the theme key is (KEY) is not chosen, and for this long
                                # after Back, the main page's key where Back was does nothing. Each press held
                                # back starts the wait again. No other key waits: the page is a quick tap

# The themes on the page, in the order it shows them: (the scene's name, its key's colour).
# The name is the scene the engine shows (anims.SCENES) and the theme's folder
# (orchestratorgb/themes/<name>/, whose deck_key.py is the key's picture). The colour is what
# the key shows until that picture is drawn, and for good where the theme brings none.
OURS = (('ember', (255, 64, 0)),
        ('beads', (138, 34, 224)),
        ('firefly', (150, 255, 10)))
THEMES = own.on_page(OURS)      # ... and this PC's own, each in its place (None: kept for one not live yet), or in that of the one of OURS it names
NAMES = tuple(entry[0] for entry in THEMES if entry is not None)
# What a theme's name may be: a press on the case viewer's drawn deck names a theme's key
# `theme:<name>`, and every hop of that takes two to twelve small letters and nothing else.
NAME = re.compile(r'[a-z]{2,12}')


def sheets(themes=THEMES):
    """How many sheets the themes fill: one at least, so that an empty list is an empty page."""
    return max(1, -(-len(themes) // len(SLOTS)))


def sheet_of(scene, themes=THEMES):
    """The sheet a scene's key is on; the first for a scene that is not on the page."""
    for index, entry in enumerate(themes):
        if entry is not None and entry[0] == scene:
            return index // len(SLOTS)
    return 0


def on(sheet, themes=THEMES):
    """{key: (the theme's name, its colour)} of a sheet's themes."""
    first = sheet * len(SLOTS)
    return ({slot: entry for slot, entry in zip(SLOTS, themes[first:first + len(SLOTS)]) if entry is not None}
            if sheet >= 0 else {})


def arrows(sheet, themes=THEMES):
    """(there is a sheet before this one, there is one after it)."""
    return sheet > 0, sheet < sheets(themes) - 1


def color(scene, themes=THEMES):
    """A theme's key colour, or None for a scene that is not on the page."""
    return dict(entry for entry in themes if entry is not None).get(scene)
