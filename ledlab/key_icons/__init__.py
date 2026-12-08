"""Animated pictures for the deck's picture keys, one module each: the theme
keys on the bottom row (ember.py, beads.py, firefly.py: THEMES), the app
shortcut keys on the second row (claude.py, chatgpt.py, terminal.py: NAMES)
and, between them, the screen saver key (screen_<theme>.py, one per theme, all
drawn by _screen.py: SCREENS) and the monitor key (monitor.py: MONITOR).
Each module defines LOOP_S (seconds, a whole number of 1/18 s frames) and
render(t) -> a 160x160 RGB image for loop time t in [0, LOOP_S): a pure
function of t that runs seamlessly from its end back into its start. A theme
key sleeps while another theme is chosen: it shows the frame at the module's
POSTER_S (loop seconds, 0 without one), dimmed and desaturated.
deck_icons.IconBank pre-renders every frame once, at 18 Hz, off the deck
thread; the deck scales the pictures by the brightness dial and squeezes a
key when it is pressed."""
import importlib
import traceback

THEMES = ('ember', 'beads', 'firefly')      # the scenes on controls.THEME_KEYS
NAMES = ('claude', 'chatgpt', 'terminal')
SCREENS = tuple(f'screen_{theme}' for theme in THEMES)
MONITOR = 'monitor'
POSTER_S = {}              # icon -> the loop time of its sleeping still, once loaded


def load(name):
    """(loop seconds, render) for that icon, or None if it is missing or broken."""
    module = f'{__name__}.{name}'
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
