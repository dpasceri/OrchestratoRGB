"""Animated deck-screen backgrounds, one per theme: backdrop.py in each theme's
folder (themes/<theme>/), each defining a Backdrop whose render(t) returns the 720x384 RGB
screen at full brightness for engine time t (seconds). The deck scales it by
the brightness dial and draws the gauges on top, so render() must hand back
an image the caller may draw on. It runs on the deck thread at the LCD rate
(~18 Hz), next to the JPEG encode and the USB writes."""
import importlib
import threading
import traceback

from ...themes import own

NAMES = ('ember', 'beads', 'firefly') + own.having('backdrop.py')     # ... and this PC's own themes that bring one


class Bank:
    """Every theme's Backdrop, built once on a helper thread when the first
    deck asks (some pre-render for a moment; until a theme's is ready its
    screen shows the wash) and kept for as long as the app runs. A deck that
    drops and comes back finds them ready (built by each deck, they would cost
    about a second of the wash after every drop). A Backdrop takes any jump in
    t (it is not drawn while another theme is up), so it can be kept."""

    def __init__(self):
        self.ready = {}             # theme -> its Backdrop, or None (it has none, or it failed)
        self._lock = threading.Lock()
        self._builder = None

    def start(self):
        """The dict the builder fills; the first call starts it."""
        with self._lock:
            if self._builder is None:
                self._builder = threading.Thread(target=self._build, name="deck-backdrops",
                                                 daemon=True)
                self._builder.start()
        return self.ready

    def _build(self):
        for name in NAMES:
            self.ready[name] = create(name)


def create(name):
    """The theme's Backdrop, or None if it has none or it failed to build."""
    if name not in NAMES:
        return None
    module = f"{__name__.split('.')[0]}.themes.{name}.backdrop"
    try:
        return importlib.import_module(module).Backdrop()
    except ModuleNotFoundError as error:
        if error.name != module:             # a real import error inside it
            traceback.print_exc()
    except Exception:
        traceback.print_exc()
    return None
