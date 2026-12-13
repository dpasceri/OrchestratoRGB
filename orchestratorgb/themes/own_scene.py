"""A PC's own theme on the engine: its scene behind the engine's guard, and the plain
picture it falls to (own.py says what such a theme is, and finds them).

anims.py calls register() as it is loaded: each live theme's name goes into SCENES with a
class that, called, loads the theme's look.py, makes its `Scene` and hands it back inside
engine.Guarded with Plain behind it. So the first time anything of the theme fails (its
file does not load, it has no Scene, it cannot be made, it raises as it plays, it draws
what is not a light), a plain picture in its key's colour takes its place in that same
frame and the reason is printed: the app never stops for it and no light is left dark.
The file is loaded when the theme is first chosen, not before."""
import math

from . import own
from .own import _say_once


def wash_of(key):
    """A palette from a key's colour: its deep shade, the colour, a lighter tint. What shows a
    theme by a wash takes this for a theme of a PC's own that gives no palette."""
    from .looks import make_palette, toward     # looks.py reads the PC's build: not before a wash is asked for
    return make_palette([(0.0, tuple(0.16 * c for c in key)), (0.62, tuple(float(c) for c in key)),
                         (1.0, toward(key, (255.0, 255.0, 255.0), 0.32))])


class Plain:
    """The plain picture of a theme of a PC's own: its key's colour, breathing slowly round
    every fan, and the engine's wash on everything else. What shows when the theme's own
    look fails, so a light is never left dark."""

    def __init__(self, wash):
        self.palette = wash
        self._shades = tuple(wash(k / 63.0) for k in range(64))

    def render(self, frame, t, dt):
        buf, shades = frame.buf, self._shades
        for i in range(len(buf)):
            buf[i] = shades[int(31.5 + 18.0 * math.sin(0.5 * t + 0.045 * i)) & 63]


def scene(theme):
    """What the engine's SCENES holds for the theme: called, it gives the theme's own Scene
    behind the engine's guard, with the plain picture to fall to. The file is loaded and the
    look made when the theme is first chosen, not before."""
    wash = wash_of(theme.key)

    class Own:
        palette = staticmethod(wash)        # anims.scene_palette asks the class
        own = theme

        def __new__(cls):
            from ..engine import engine     # loaded long before a scene is first made (engine loads anims, anims this)
            try:
                made = own.load(theme, 'look').Scene()
                if not callable(getattr(made, 'palette', None)):
                    made.palette = wash
            except Exception as error:
                return engine.Guarded(None, lambda: Plain(wash), theme.name, None, error)
            return engine.Guarded(made, lambda: Plain(wash), theme.name)

    Own.__name__ = Own.__qualname__ = f'Own_{theme.name}'
    Own.__doc__ = f"The theme {theme.name} of this PC's own ({theme.folder}): its Scene, behind the engine's guard."
    return Own


def register(scenes, folder=None, say=_say_once):
    """Put each live theme's scene into `scenes` (anims.SCENES) under its name. A name that is
    there already is the project's: said, and left as it is. The names put in."""
    put = []
    for theme in own.live(folder, say):
        if theme.name in scenes:
            say(f'{theme.name}: the engine has a scene of that name already, so this PC\'s own is left out')
            continue
        scenes[theme.name] = scene(theme)
        put.append(theme.name)
    return tuple(put)
