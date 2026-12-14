"""Animated pictures for the deck's picture keys, one module each: the themes'
keys, on the theme page and on the main page's theme key (deck_key.py in each
theme's folder, themes/<theme>/: THEMES), the app shortcut keys on the second row (claude.py, chatgpt.py,
terminal.py: NAMES), the screen saver key (screensaver_key.py
in each theme's folder, all drawn by _screen.py: SCREENS; a theme of a PC's own
that brings none, or whose own fails, has the one _screen.py makes from its two
colours: made) and the monitor key (monitor.py: MONITOR).
Each module defines LOOP_S (seconds, a whole number of 1/18 s frames) and
render(t) -> a 160x160 RGB image for loop time t in [0, LOOP_S): a pure
function of t that runs seamlessly from its end back into its start. A theme
key sleeps while another theme is chosen: it shows the frame at the module's
POSTER_S (loop seconds, 0 without one), dimmed and desaturated.
deck_icons.IconBank pre-renders every frame once, at 18 Hz, off the deck
thread; the deck scales the pictures by the brightness dial and squeezes a
key when it is pressed."""
from functools import partial
import importlib
import traceback

from . import _screen
from .. import theme_menu
from ....themes import own

THEMES = theme_menu.NAMES                   # the themes the deck's theme page offers
own.packages()                              # a PC's own theme's folder stands as themes/<theme>/ (own.py), so module_of finds its files
NAMES = ('claude', 'chatgpt', 'terminal')
SCREENS = tuple(f'screen_{theme}' for theme in THEMES)
MONITOR = 'monitor'
POSTER_S = {}              # icon -> the loop time of its sleeping still, once loaded
# The screen saver keys of this PC's own themes, each with the theme's two colours (own.two), taken once as this is
# loaded; and those of them whose theme brings no screensaver_key.py, which are made here from the two colours.
_MINE = {f'screen_{theme.name}': theme for theme in own.live() if f'screen_{theme.name}' in SCREENS}
OWN = {name: own.two(theme) for name, theme in _MINE.items()}
MADE = frozenset(name for name, theme in _MINE.items() if not (theme.folder / 'screensaver_key.py').exists())


def two_of(name):
    """The two colours the key `name` is drawn in here, or None: the screen saver key of a theme
    of this PC's own whose folder brings no screensaver_key.py."""
    return OWN[name] if name in MADE else None


def made(name):
    """(loop seconds, render) of the screen saver key made here from a theme's two colours
    (_screen.plain), for a theme of this PC's own: what it has where it brings no
    screensaver_key.py, and what stands in for one of its own that fails, so that its key
    never wears another theme's colours. None for any other key."""
    two = OWN.get(name)
    if two is None:
        return None
    POSTER_S[name] = _screen.POSTER_S
    return _screen.LOOP_S, partial(_screen.plain, *two)


def module_of(name):
    """The module that draws the key `name`: a theme's key and its screen saver key are in the
    theme's own folder (themes/<theme>/deck_key.py, screensaver_key.py); every other is here,
    and so is the screen saver key made from a theme's two colours (two_of)."""
    themes = __name__.split('.')[0] + '.themes'
    if name in THEMES:
        return f'{themes}.{name}.deck_key'
    if name in SCREENS:
        return _screen.__name__ if name in MADE else f'{themes}.{name[len("screen_"):]}.screensaver_key'
    return f'{__name__}.{name}'


def load(name):
    """(loop seconds, render) for that icon, or None if it is missing or broken."""
    if name in MADE:
        return made(name)
    module = module_of(name)
    try:
        icon = importlib.import_module(module)
        POSTER_S[name] = float(getattr(icon, 'POSTER_S', 0.0))
        return float(icon.LOOP_S), icon.render
    except ModuleNotFoundError as error:
        if error.name != module:             # a real import error inside it
            traceback.print_exc()
    except Exception:
        traceback.print_exc()
    return None
