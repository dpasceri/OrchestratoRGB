"""A theme's look for a mapped machine: where it plugs in.

docs/MULTI_MACHINE.md, "Where a look plugs in": until a look is written for it, a machine that follows the
beat shows follow.py's plain picture, each hub a row of lights from first to last. A look
knows more: where every light of that machine sits (its owner's map, machine.py). This
file is the one place such a look plugs in, on both sides at once: the machine itself
lights its devices through it (keeper.py), and the master draws that machine on the 3D
page through the same code (fan_map.py), so with the same code and the same map on both
PCs the page shows what the real lights show at the same show time. No colour crosses
the line for it.

What a theme gives for a mapped machine is a class, `Look`, in `orchestratorgb/themes/<theme>/look.py`:

    class Look:
        def __init__(self, lights):
            # `lights`: every light of the machine, a tuple of Light, in the order it lights
            # them (its hubs', the fans' on a plug of its board's light chip, the graphics
            # card's). Work out here whatever does not change with the time.

        def frame(self, t, devices=None):
            # The colours at show time `t` (seconds on the clock every machine shares,
            # beat.EPOCH) for the lights of the devices named in `devices` (a set of
            # names; None for every device), in the order of `lights`: a list of
            # (r, g, b), numbers from 0 to 255, at full brightness.

    A frame() that has a third parameter named `chosen` (`frame(self, t, devices=None,
    chosen=None)`) is handed the show time the theme was chosen at, as the beat carries
    it (`theme_at`), or None when nobody knows: a look may begin with it, so every
    machine catches the theme at the same moment.

- **The timetable rule binds it** (docs/MULTI_MACHINE.md): a colour comes only from `t`
  and from where the light is. No dice rolled while it runs, no memory from one frame to
  the next, no clock of its own. The look of chance comes from looks.hashf.
- frame() is asked by several threads at once (one for each hub, one for the fans on a plug
  of the board's light chip and one for the graphics card), each for its own devices, so it
  keeps nothing on itself between calls and works out no more than it is asked for.
- The brightness, the fade from one theme to the next and Time Warp's held colour are not
  a look's: follow.py does them, for every theme alike.
- A light whose place is not known has `at` None (a device not yet placed, or one that
  has no place in a map: the graphics card's five lit parts, cardlights.PARTS). A look
  lights it sensibly all the same.

A theme that has no Look, and a Look that fails, are shown as the plain picture, so a new
theme or a faulty look never leaves a machine dark (Machine.row, Machine.faults). Every
row a look gives is checked whole, every colour, every time, and one that follow.py could
not show is the plain picture for that row alone. Which it is comes from that one asking
(the theme, the show time, the devices, when the theme was chosen) and the lights, never
from what was asked before: the machine and the master's page each ask their own copy at
moments of their own, and with the same code and the same map the two fall alike.

Which themes may have one is the table THEMES below, with the themes of this PC's own
that bring one (OWN: found in the PC's own folder as this file is loaded, own.py), and
nothing else: a theme's name arrives over the line, and no file is ever loaded by a name
from there.

This PC's own lights
--------------------
The same file of a theme holds `Scene`, the theme thought again for this PC's own lights
(the engine's): an engine scene like those of anims.py, which takes whatever must fall
with the other machines from the show time of its frame (engine.Frame.show). It is ON
TRIAL beside the kept theme: the engine shows it only for the themes this machine's trial
file names (looks.json in the state folder), and goes back to the kept one for good if it
ever fails (engine.Guarded): it raises, draws what is not a light, or its file does not
load or the look cannot be made, while it plays or as it fades out. The failure is written
down in that file, so that a restart does not try it again.

    python3 -m orchestratorgb.themes.rig                   which themes show their new look here
    python3 -m orchestratorgb.themes.rig new               all three in their new look (or: new ember)
    python3 -m orchestratorgb.themes.rig kept              all three in their kept look (or: kept ember)

The running app sees the change within a second and fades as it does between themes;
nothing is restarted. A look that failed and was mended is tried again by `new`: when the
trial turns a theme new, the app reads that theme's file again if it has changed
(Trial.shows, scene_class). Nothing else loads a changed file into the running app (a
theme key does not), and the theme's Look and its screen's picker wait for a restart. A
slave is not asked: it shows a theme's Look whenever it has one.
"""
from collections import namedtuple
import importlib
import importlib.machinery
import importlib.util
import inspect
import json
import math
import os
from pathlib import Path
import sys

from . import own
from ..link import follow
from ..map import kinds, machine

# One light: its device's name in the map (AB12-3), its device's kind (kinds.py: qx, lx, rx,
# titan, cap; fan120, fan140 or fan200 for a plain fan, kinds.PLAIN, such as one on a plug of
# the board's light chip; aorus for the graphics card), which of the device's rings it is in and its
# number in that ring, where it is in its case's millimetres (+X front, +Y up, +Z the glass
# side; None when not known), and which face of the device its ring is on (1 the lit face,
# -1 the other: a QX's two back rings).
Light = namedtuple('Light', 'device kind ring index at face')

THEMES = ('ember', 'beads', 'firefly')      # the themes that may have a look: orchestratorgb/themes/<theme>/look.py
# ... and this PC's own themes that have one (own.py): found in its own folder as this file is loaded, never by a name
# from the line. They have a Look for a mapped machine and nothing of the trial below, which is the project's themes'.
OWN = own.having('look.py')
OWN_SCREENS = own.having('cooler_screen.py')   # ... and those that pick their own cooler screen's picture (screen_picker)


def lights_of(found, held):
    """Every light of a machine, for a Look. `found`: its devices as (name, kind, how
    many lights), in the order the machine lights them; `held`: its map (machine.read)."""
    shapes = {name: kinds.rings(kind, count) for name, kind, count in found}
    kind_of = {name: kind for name, kind, _ in found}
    return tuple(Light(name, kind_of[name], ring, index, at, shapes[name][ring].face)
                 for name, ring, index, at in machine.lights(found, held))


def told_lights(told):
    """The same, from a machine's map as a master keeps its copy of it (leading.Copy:
    {'case', 'devices': [{'name', 'kind', 'lights', 'place', 'facing', 'turn', 'layer'}]}).
    An entry this project cannot place (a case or a place it does not know) leaves its
    device's lights without a place, as on the machine itself."""
    found, held = [], {'case': told['case'], 'devices': {}}
    for device in told['devices']:
        found.append((device['name'], device['kind'], device['lights']))
        if told['case'] in kinds.CASES and device['place'] is not None and device['kind'] in kinds.KINDS:
            try:
                held['devices'][device['name']] = machine._entry(told['case'], device['name'], {
                    field: device[field] for field in ('place', 'facing', 'turn', 'layer')})
            except machine.Wrong:
                pass
    return lights_of(found, held)


def _class(theme):
    """A theme's Look, or None when it has none. Only a name in THEMES or OWN is ever loaded."""
    if theme not in THEMES and theme not in OWN:
        return None
    try:
        return importlib.import_module(f'{__package__}.{theme}.look').Look
    except (ImportError, AttributeError):
        return None


# {a theme: [its file's (mtime, size) when it was read, the Scene in it or None, whether to
# look at the file again before it is next handed out (read_again)]}
_SCENE_FILES = {}


def scene_class(theme):
    """A theme's Scene for this PC's own lights, or None when it has none (no file,
    or no Scene in it). Only a name in THEMES is ever loaded. A file that does not load
    raises what it raised: the engine puts that down as the look's failure
    (engine.trial_scene).

    The file is read the first time it is asked for, into a module of its own, and again
    only after read_again() and if it has changed since. The trial calls read_again()
    whenever its file turns the theme new (Trial.shows), so `new`, said after a look was
    mended, tries the mended file without a restart; nothing else loads code into the
    running app. The copy in sys.modules, the one the theme's Look and its screen's picker
    were imported from (`_class`, `screen_picker`), is left as it is until a restart."""
    if theme not in THEMES:
        return None
    held = _SCENE_FILES.get(theme)
    if held is not None and not held[2]:
        return held[1]
    spec = importlib.machinery.PathFinder.find_spec(f'{__package__}.{theme}.look',
                                                    [os.path.join(p, theme) for p in sys.modules[__package__].__path__])
    if spec is None:
        _SCENE_FILES.pop(theme, None)
        return None
    seen = os.stat(spec.origin)
    stamp = (seen.st_mtime_ns, seen.st_size)
    if held is None or held[0] != stamp:
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        held = _SCENE_FILES[theme] = [stamp, getattr(module, 'Scene', None), False]
    held[2] = False
    return held[1]


def read_again(theme):
    """Have scene_class() look at the theme's file again the next time it is asked for it,
    and read it if it has changed since it was read."""
    held = _SCENE_FILES.get(theme)
    if held is not None:
        held[2] = True


_SCREENS = {}                   # {a theme: its screen_frame, or None when it has none}: each looked for once


def screen_picker(theme):
    """A theme's own word on which picture a cooler's screen shows: the function
    `screen_frame` of orchestratorgb/themes/<theme>/cooler_screen.py, or None when the theme has none (or
    its file cannot be loaded). Only a name in THEMES or OWN_SCREENS is ever loaded, and once."""
    if theme not in THEMES and theme not in OWN_SCREENS:
        return None
    if theme not in _SCREENS:
        try:
            pick = importlib.import_module(f'{__package__}.{theme}.cooler_screen').screen_frame
        except Exception:               # no such file, no such function, a file that does not load: the plain loop
            pick = None
        _SCREENS[theme] = pick if callable(pick) else None
    return _SCREENS[theme]


def screen_frame(theme, t, chosen, count, rate):
    """Which of a theme's `count` pictures a cooler's screen shows at show time `t`: a
    number from 0 to count - 1 (the pictures are orchestratorgb/themes/<theme>/cooler_pictures/, played
    `rate` to the second: coolerscreen.theme_loop). `chosen` is the show time the theme
    was chosen at, or None when nobody knows.

    The one place the picture is picked, on every machine: the machine that has the
    screen shows it by this (keeper.py), and the master draws that screen on the 3D page
    by this (fan_map.py), so the page shows the frame the real screen shows. Nothing
    crosses the line for it.

    A theme may pick for itself, with `screen_frame(t, chosen, count, rate)` in
    orchestratorgb/themes/<theme>/cooler_screen.py: a breath, a roar or a landing drop can then fall on the
    screen at the moment it falls in the lights. The timetable rule binds it as it binds
    a Look: the answer comes from its arguments alone. A theme without one, and one
    whose answer is no whole number in range or that fails, plays its pictures as a
    plain loop, `int(t * rate) % count`, so a faulty picker never stops a screen."""
    plain = int(t * rate) % count
    pick = screen_picker(theme)
    if pick is None:
        return plain
    try:
        frame = pick(t, chosen, count, rate)
    except Exception:
        return plain
    return frame if type(frame) is int and 0 <= frame < count else plain


TRIAL_FILE = 'looks.json'       # in the state folder: {"new": [themes shown in their new look], "failed": {theme: why}}


def read_trial(path):
    """The trial's file as {'new': [themes], 'failed': {theme: why}}; nothing new when
    there is no file or it is not one of ours."""
    try:
        held = json.loads(Path(path).read_text(encoding='utf-8'))
        new, failed = held['new'], held.get('failed', {})
        if type(new) is not list or type(failed) is not dict:
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError):
        return {'new': [], 'failed': {}}
    return {'new': [theme for theme in THEMES if theme in new],
            'failed': {theme: str(why)[:300] for theme, why in failed.items() if theme in THEMES}}


def write_trial(path, new, failed=None):
    from ..engine.state import atomic_json
    atomic_json(path, {'new': [theme for theme in THEMES if theme in new], 'failed': dict(failed or {})})


class Trial:
    """Which themes this PC shows in their new look: the trial's file, looked at
    once a second by the engine (shows). Without a path nothing is new. A theme the file
    turns new (`new` said for one put away or kept) has its file read again, if it has
    changed, before its look is next made (read_again)."""

    def __init__(self, path, every=1.0):
        self.path, self.every = (None if path is None else Path(path)), every
        self._at = self._stamp = None
        self._new = frozenset()

    def shows(self, theme, now):
        if self.path is not None and (self._at is None or now - self._at >= self.every):
            self._at = now
            try:
                stamp = self.path.stat().st_mtime_ns
            except OSError:
                stamp = None
            if stamp != self._stamp:
                new = frozenset(read_trial(self.path)['new'])
                for turned in new - self._new:
                    read_again(turned)
                self._stamp, self._new = stamp, new
        return theme in self._new

    def fail(self, theme, why):
        """A new look that failed is not shown again: written down with why, so that a
        restart does not try it anew. Whoever mends it says `new` again, and the running
        app tries the mended file (shows, read_again)."""
        self._new -= {theme}
        if self.path is not None:
            try:
                held = read_trial(self.path)
                write_trial(self.path, [one for one in held['new'] if one != theme], {**held['failed'], theme: str(why)[:300]})
                self._stamp = self.path.stat().st_mtime_ns
            except OSError:
                pass


def main(argv=None, say=print, path=None):
    """python3 -m orchestratorgb.themes.rig [new|kept [theme ...]]: see the top of this file."""
    argv = sys.argv[1:] if argv is None else argv
    if path is None:
        from ..engine.state import STATE_DIR
        path = STATE_DIR / TRIAL_FILE
    if argv and (argv[0] not in ('new', 'kept') or any(theme not in THEMES for theme in argv[1:])):
        say('python3 -m orchestratorgb.themes.rig [new|kept [' + '|'.join(THEMES) + ' ...]]')
        return 2
    held = read_trial(path)
    if argv:
        named = argv[1:] or THEMES
        new = [theme for theme in THEMES if (theme in named and argv[0] == 'new') or (theme not in named and theme in held['new'])]
        write_trial(path, new, {theme: why for theme, why in held['failed'].items() if theme not in named})
        held = read_trial(path)
    for theme in THEMES:
        try:
            has, more = scene_class(theme) is not None, ''
        except Exception as error:          # its file does not load: the app shows the kept one and puts it down
            has, more = False, f' (its new look does not load: {repr(error)[:300]})'
        how = 'its new look' if theme in held['new'] and has else 'as the owner had it'
        if not has and not more:
            more = ' (it has no new look)'
        if theme in held['failed']:
            more += f' (its new look failed and was put away: {held["failed"][theme]})'
        say(f'{theme}: {how}{more}')
    return 0


def _shown(row, count):
    """`row` itself when follow.py can show it for `count` lights: a list (or a tuple) of
    `count` colours, each a tuple (or a list) of three real numbers, none of them infinite
    or not a number. Anything else raises: a NaN, a complex number, None, a string, a
    colour of four parts or of two, a row too long or too short. Asked of every row, every
    time (Machine.row), so a fault a look shows only now and then is met when it shows."""
    if row.__class__ is not list and not isinstance(row, (list, tuple)):
        raise TypeError(f'a row that is not a list of colours: {row!r}'[:200])
    if len(row) != count:
        raise ValueError(f'{len(row)} colours for {count} lights')
    total = 0.0
    for colour in row:
        if colour.__class__ is not tuple and not isinstance(colour, (tuple, list)):
            raise TypeError(f'a colour that is not three numbers: {colour!r}'[:200])
        r, g, b = colour
        total += r + g + b          # a part that is no real number raises here or below; a NaN or an infinity stays in it
    if not math.isfinite(total):
        bad = next((colour for colour in row if not math.isfinite(sum(colour, 0.0))), None)
        raise ValueError(f'a colour that is not three finite numbers: {bad!r}' if bad is not None else
                         'colours too large to add up')
    return row


def row_of(looks, devices):
    """What follow.picture takes as `row_of` for some of a machine's devices (one hub's
    row, the graphics card): the look's colours for them. A row that is not as long as
    those devices' lights (a hub that counts a device otherwise than its kind says) is
    the plain picture."""
    devices = frozenset(devices)
    fits = looks.count(devices)

    def row(theme, show, count, chosen=None):
        return looks.row(theme, show, devices, chosen) if count == fits else follow.plain(theme, show, count)
    return row


class Machine:
    """A mapped machine's lights and its looks, one for each theme, made when first
    asked for. `classes` is for tests: {theme: a Look class}.

    One machine has two of these: it lights itself through its own (keeper.py), and the
    master draws it on the 3D page through another (fan_map.py), each asked at moments
    of its own. So nothing a copy was asked before decides what it gives: the same
    lights and the same asking give the same row, the look's or the plain picture, in
    either copy and at any time (row). Were a look put away for good once it failed, the
    two copies would fall at different moments, and the page would show the look where
    the real lights show the plain picture."""

    def __init__(self, lights, classes=None):
        self.lights = tuple(lights)
        # {theme: why its look could not be made, or what was wrong with the first row it
        # could not give}: said once by whoever lights the machine. Nothing reads it to
        # decide what shows.
        self.faults = {}
        self._classes, self._made, self._counts = classes, {}, {}
        self._asks = set()          # the themes whose look's frame() takes `chosen`
        for light in self.lights:
            self._counts[light.device] = self._counts.get(light.device, 0) + 1

    def count(self, devices=None):
        return len(self.lights) if devices is None else sum(self._counts.get(name, 0) for name in devices)

    def look(self, theme):
        """The theme's look for this machine, or None: it has none, or it could not be
        made on these lights (faults says why). Made once, from the lights alone."""
        if theme not in self._made:
            made = None
            try:
                found = self._classes.get(theme) if self._classes is not None else _class(theme)
                if found is not None:
                    made = found(self.lights)
                    if 'chosen' in inspect.signature(made.frame).parameters:
                        self._asks.add(theme)
            except Exception as error:
                made = None
                self.faults.setdefault(theme, repr(error))
            self._made[theme] = made
        return self._made[theme]

    def row(self, theme, t, devices=None, chosen=None):
        """The colours of `devices` (None: every device) at show time `t`, at full
        brightness: the theme's look, or the plain picture along those lights. `chosen`:
        the show time the theme was chosen at, for a look that asks for it.

        Every row the look gives is checked whole (_shown). A look that raises, or gives a
        row follow.py could not show, is the plain picture for that row alone: at that show
        time, for those devices. The next asking is the look's again if it can give it.
        The first fault of each theme is kept in `faults`."""
        look, count = self.look(theme), self.count(devices)
        if look is not None:
            try:
                return _shown(look.frame(t, devices, chosen=chosen) if theme in self._asks else look.frame(t, devices), count)
            except Exception as error:
                self.faults.setdefault(theme, repr(error))
        return follow.plain(theme, t, count)


if __name__ == '__main__':
    sys.exit(main())
