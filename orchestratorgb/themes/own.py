"""A PC's own themes: whole themes kept in the PC's own folder, never in the project.

The project's themes are folders here (themes/ember/ ...), named in the project's lists. A
theme a person had made for their own desk is theirs (AGENTS.md, "What goes in the
repository, and what stays on the PC"), so it is a folder of the PC's own:

    <the PC's state folder>/themes/<name>/
        theme.toml      what the app needs before a line of the theme is loaded
        look.py         its lights: `Scene` for a PC with the twelve fans and its desk
                        (docs/ENGINE.md says what a scene paints), and, where it has one,
                        `Look` for a mapped PC (themes/rig.py has that agreement)
        deck_key.py     its key's picture on the deck's theme page (key_icons has that one)
        screensaver/    its wallpaper on the monitor (docs/SCREENSAVER.md, "Writing a scene")
        deck_wallpaper.py   its picture on the deck's whole glass while that wallpaper shows
        backdrop.py     the deck's screen behind the gauges
        pad_keys.py     the number pad's keys, where it draws its own (devices/deck/pad_keys.py)
        screensaver_key.py  the screen saver's key, where it draws its own (devices/deck/key_icons)
        cooler_still.jpg, cooler_pictures/, cooler_screen.py   the round screen on a cooler: a still, a loop
                        and its own pick of the frame, as the project's themes have them
                        (devices/coolerscreen.py, theme_folder; themes/rig.py, screen_picker)
        monitor_copy.js the drawn monitor's copy of its wallpaper on the 3D page, of the kind the project's
                        themes have in page/ (page/case-screen.js; page/fan_map.py, own_copies)
    Only theme.toml must be there: each of the others is taken where it is, and what it
    would show is shown as for any theme without it (docs/ADDING.md, "A theme"). A theme
    may keep files of its own beside them (the starter's field.py: what the theme is, as
    one function of place and show time, which its other files load).

theme.toml:

    key = [237, 28, 36]     # its key's colour while it has no picture, and its plain picture's
    accent = [255, 150, 60] # its second colour (two()); without the line, a lighter tint of `key`
    place = 1               # where it stands among this PC's own themes on the deck: lowest first
    live = false            # true: the app takes the theme when it next starts
    instead_of = "firefly"  # only where it is wanted: one of the project's themes, whose place on the
                            # deck's theme page this theme takes while it is live (on_page)

`<name>` is the theme's name everywhere: two to twelve small letters (NAME), and not a
name the project has (a theme's, a scene's or a file's here: RESERVED and what stands in
this folder). A folder that is not such a theme is passed over, and one whose theme.toml
is wrong is said once and passed over: the folder also holds a PC's own pictures for the
project's themes (themes/<theme>/deck_wallpaper.py, devices/deck/wallpaper.py), which have
no theme.toml and are not themes.

What takes a live theme, each as it is loaded and none by a name from anywhere else:
- the deck's list (devices/deck/theme_menu.py, THEMES): the project's themes, then these
  in their places. The deck's theme page, the names a press on the drawn deck may use and
  the key pictures made ready all read that one list. A theme that names one of the
  project's (`instead_of`) stands on that list where the named one stood, and the named
  one is off it for as long as this one is live (on_page): the page then offers the one
  key. A theme in the folder that is not live yet keeps its place there, dark (on_page). Nothing else of the named theme is touched: its files, its scene and everything
  that shows it by its name stay, and with `live = false` or the line gone it is back on
  the page at the app's next start;
- the engine's scenes (anims.SCENES; own_scene.py, register): the theme's `Scene`, behind
  the engine's guard (engine.Guarded). The first time anything of it fails (its file does not load, it
  cannot be made, it raises, it draws what is not a light), a plain picture in its key's
  colour takes its place in that same frame and the reason is printed: a faulty theme of
  a PC's own never stops the app and never leaves a light dark;
- the theme's folder stands as a package of the themes' (package), so its files load by
  the names a project theme's have (orchestratorgb.themes.<name>.look) and reach the
  project's files by the same relative imports (`from ..looks import hashf`);
- each thing that shows a theme from a file of the theme's folder keeps a list of the
  themes it has one for, and adds to it the live themes of this PC's own that hold that
  file (having): the deck's screen (backdrops.NAMES), the deck's wallpaper page
  (wallpaper.THEMES), the monitor's wallpaper (screensaver NAMES), a mapped PC's look
  (rig.THEMES); and the drawn monitor on the 3D page (fan_map.own_copies), which the
  viewer reads again whenever the page asks: its file is not Python, and stands no package.

Everything else that shows a theme (docs/ADDING.md, "A theme", has the table) shows such a
theme by what it shows for any theme it has no file of, but for the keys of the deck that
wear a theme with no file of the theme's: those wear its two colours, `key` and `accent`
(two()), so that a theme of a PC's own never shows another theme's colours there. They are
the number pad's key and page (devices/deck/pad_keys.py; a theme may bring a family of its
own, pad_keys.py, as the project's themes do), the dictation's key and the bars of its
page (devices/deck/dictation.py), the screen saver's key (devices/deck/key_icons; a theme
may bring screensaver_key.py) and the Time Warp page's theme key, with the Time Warp key
of the main page while the fans hold the theme's picture (devices/deck/warp_keys.py).
Where a file a theme brings for one of them fails, the one made from the two colours shows.
Each takes the two colours once, as it is loaded: a theme.toml changed while the app runs
changes nothing until the app next starts.

A theme is drawn before it is live: a tool or a test that shows one off the hardware
(tools/theme.py) names a folder of themes in the environment (FOLDER) before the project is
loaded, and in that one process the themes are that folder's, every one found, live or
not. The app is never started so.

This file is plain Python, loads no other file of the project (not inside a function
either) and reads only theme.toml files: the viewer loads the deck's list too, and a key
picture's fingerprint follows every file this one names (deck_icons.fingerprint). What
makes a theme's scene, which needs the engine, is own_scene.py. Nothing of a theme's own
code is loaded before it is asked for."""
from collections import namedtuple
import importlib
import importlib.machinery
import os
from pathlib import Path
import re
import sys
import tomllib
import types

OWN = 'themes'                      # in a PC's state folder
FILE = 'theme.toml'
NAME = re.compile(r'[a-z]{2,12}')   # a theme's name (theme_menu.NAME is the same: it travels in a press from the drawn deck)
# the engine's scenes that are no folder here (anims.SCENES): a theme of a PC's own never takes one's name
RESERVED = ('theme', 'candydrip', 'syrup', 'lavalamp', 'cycle', 'droplets', 'vortex', 'fade', 'identify', 'timewarp')
LAST = 1000                         # the place of a theme that names none
TINT = 0.32                         # a theme that names no `accent`: its key's colour this far toward white
FOLDER = 'ORCHESTRATORGB_OWN_THEMES'    # in the environment: a folder of themes a tool's process takes whole, live or not

# One theme of a PC's own: its name, its key's colour, its place, whether the app takes it, its folder,
# its second colour, and the theme of the project's whose place on the deck's page it takes (None: none).
Theme = namedtuple('Theme', 'name key place live folder accent instead_of', defaults=(None,))


def two(theme):
    """A theme's two colours: (its key's, its second). What wears a theme of a PC's own
    with no file of the theme's is drawn in these: the key's colour the body, the second
    where the picture goes lighter or higher."""
    return theme.key, theme.accent


class Wrong(ValueError):
    """A folder that is not a theme the app can take, with why in words."""


def state_dir():
    """This PC's state folder, as engine/state.py has it."""
    if os.name == 'nt':
        return Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'rgb-hardware'
    return Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local' / 'state') / 'rgb'


def root(folder=None):
    """Where a PC's own themes are: `folder`; or the folder a tool's process was told
    (FOLDER); or themes/ in this PC's state folder."""
    if folder is not None:
        return Path(folder)
    told = os.environ.get(FOLDER)
    return Path(told) if told else state_dir() / OWN


def taken(name):
    """True for a name the project has: a file or folder here, or one of the engine's scenes."""
    here = Path(__file__).resolve().parent
    return name in RESERVED or (here / name).exists() or (here / f'{name}.py').exists()


def read(folder):
    """The theme `folder` holds (its theme.toml read and checked), or Wrong with why not."""
    folder = Path(folder)
    name = folder.name
    if not NAME.fullmatch(name):
        raise Wrong(f'{name!r} is no name for a theme: two to twelve small letters and nothing else')
    if taken(name):
        raise Wrong(f'{name!r} is a name the project has')
    try:
        with open(folder / FILE, 'rb') as file:
            told = tomllib.load(file)
    except OSError as error:
        raise Wrong(f'{name}: its {FILE} cannot be read ({error})') from None
    except ValueError as error:         # not TOML, or not the text TOML is written in
        raise Wrong(f'{name}: its {FILE} is not TOML ({error})') from None
    key = told.get('key')
    if (type(key) is not list or len(key) != 3
            or not all(type(n) is int and 0 <= n <= 255 for n in key)):
        raise Wrong(f'{name}: `key` in its {FILE} must be three whole numbers from 0 to 255, like key = [237, 28, 36]')
    if max(key) < 60:
        raise Wrong(f'{name}: `key` in its {FILE} is too dark to be a key\'s light (its brightest number is under 60)')
    accent = told.get('accent', [round(n + (255 - n) * TINT) for n in key])
    if (type(accent) is not list or len(accent) != 3
            or not all(type(n) is int and 0 <= n <= 255 for n in accent)):
        raise Wrong(f'{name}: `accent` in its {FILE} must be three whole numbers from 0 to 255, like accent = [255, 150, 60]')
    if max(accent) < 60:
        raise Wrong(f'{name}: `accent` in its {FILE} is too dark to be a light (its brightest number is under 60)')
    place = told.get('place', LAST)
    if type(place) is not int or not 0 <= place <= LAST:
        raise Wrong(f'{name}: `place` in its {FILE} must be a whole number from 0 to {LAST}')
    live = told.get('live', False)
    if type(live) is not bool:
        raise Wrong(f'{name}: `live` in its {FILE} must be true or false')
    instead_of = told.get('instead_of')
    if instead_of is not None and (type(instead_of) is not str or not NAME.fullmatch(instead_of)):
        raise Wrong(f'{name}: `instead_of` in its {FILE} must be the name of the theme whose place on the deck\'s '
                    f'theme page it takes, like instead_of = "firefly"')
    return Theme(name, tuple(key), place, live, folder, tuple(accent), instead_of)


_SAID = set()


def _say_once(words):
    if words not in _SAID:
        _SAID.add(words)
        print(f'own themes: {words}', flush=True)


def found(folder=None, say=_say_once):
    """Every theme of this PC's own, live or not, in the deck's order: by place, then by name.
    A folder with no theme.toml is not a theme and is passed over without a word; one whose
    theme.toml is wrong is said and passed over."""
    try:
        entries = sorted(path for path in root(folder).iterdir() if (path / FILE).is_file())
    except OSError:
        return ()
    themes = []
    for path in entries:
        try:
            themes.append(read(path))
        except Wrong as wrong:
            say(str(wrong))
    return tuple(sorted(themes, key=lambda theme: (theme.place, theme.name)))


def live(folder=None, say=_say_once):
    """The themes of this PC's own the app takes: those whose theme.toml says live = true
    (every one found, in a tool's process that was told a folder: FOLDER)."""
    every = folder is None and bool(os.environ.get(FOLDER))
    return tuple(theme for theme in found(folder, say) if theme.live or every)


def on_page(ours, folder=None, say=_say_once):
    """The deck's theme page with this PC's own themes on it: ((name, key colour) or None, ...).
    `ours` is the project's themes in that form (theme_menu.OURS), and they come first, in
    their order; then this PC's own, each in its place among the themes in its folder. A
    theme there that is not live yet keeps its place as None, a dark key that does nothing,
    so the rows of the page stand where the places put them while a theme is still being
    made; none is kept after the last live one. One that names a theme of `ours`
    (`instead_of`) stands where that one stood and that one is left out: the first to name
    it, where two do; such a theme keeps no place of its own, live or not. One that names
    what `ours` has not, or what another has taken, is said and stands in its own place."""
    every = found(folder, say)
    told = folder is None and bool(os.environ.get(FOLDER))     # a tool's process takes every theme (live)
    mine = tuple(theme for theme in every if theme.live or told)
    names, took = [name for name, _ in ours], {}
    for theme in mine:
        if theme.instead_of is None:
            continue
        if theme.instead_of not in names:
            say(f'{theme.name}: `instead_of` in its {FILE} names {theme.instead_of!r}, which is no theme of the '
                f'project\'s on the deck\'s theme page: it stands in its own place')
        elif theme.instead_of in took:
            say(f'{theme.name}: {took[theme.instead_of].name} already stands in the place of {theme.instead_of} '
                f'on the deck\'s theme page: it stands in its own place')
        else:
            took[theme.instead_of] = theme
    moved = {theme.name for theme in took.values()}
    placed = [(theme.name, theme.key) if theme in mine else None for theme in every
              if theme.name not in moved and not (theme.instead_of in names and theme not in mine)]
    while placed and placed[-1] is None:
        placed.pop()
    return (tuple((took[name].name, took[name].key) if name in took else (name, colour) for name, colour in ours)
            + tuple(placed))


def having(file, folder=None):
    """The names of the live themes whose folder holds `file` (a file or a folder of that
    name), each stood as a package so that the file loads by the name a project theme's has."""
    names = []
    for theme in live(folder):
        if (theme.folder / file).exists():
            try:
                package(theme)
            except Wrong as wrong:
                _say_once(str(wrong))
                continue
            names.append(theme.name)
    return tuple(names)


def named(name, folder=None):
    """The live theme of that name, or None."""
    for theme in live(folder):
        if theme.name == name:
            return theme
    return None


def package(theme):
    """Stand the theme's folder as a package of the themes' and give its name
    (orchestratorgb.themes.<name>), so that its files load as a project theme's do."""
    name = f'{__package__}.{theme.name}'
    where = [str(theme.folder)]
    have = sys.modules.get(name)
    if have is None:
        if taken(theme.name):
            raise Wrong(f'{theme.name!r} is a name the project has')
        spec = importlib.machinery.ModuleSpec(name, None, is_package=True)
        spec.submodule_search_locations = where
        pkg = types.ModuleType(name)
        pkg.__spec__, pkg.__path__, pkg.__package__ = spec, where, name
        sys.modules[name] = pkg
        setattr(sys.modules[__package__], theme.name, pkg)
    elif list(getattr(have, '__path__', ())) != where:
        raise Wrong(f'{theme.name}: another folder already stands under that name ({list(getattr(have, "__path__", ()))})')
    return name


def packages(folder=None):
    """package() for every live theme; one that cannot stand is said and left out. The names that stand."""
    stood = []
    for theme in live(folder):
        try:
            package(theme)
            stood.append(theme.name)
        except Wrong as wrong:
            _say_once(str(wrong))
    return tuple(stood)


def load(theme, file):
    """The module `file` (look, deck_key) of the theme, loaded as orchestratorgb.themes.<name>.<file>."""
    return importlib.import_module(f'{package(theme)}.{file}')
