#!/usr/bin/env python3
"""A PC's own theme: make its folder, check it, see it, all off the hardware.

    python3 tools/theme.py new NAME --key R,G,B [--place N]
    python3 tools/theme.py check NAME [PART ...]
    python3 tools/theme.py view NAME PART --out DIR [--at 0,2,4] [--views pc,desk,second]
    python3 tools/theme.py map --out DIR
    python3 tools/theme.py room [--out DIR]
    python3 tools/theme.py list

A theme of a PC's own is a folder in the PC's own folder (orchestratorgb/themes/own.py says
what it is and what takes it): <state folder>/themes/NAME/. This tool works on that folder
and on nothing else: it opens no device, asks the running app nothing, and changes no file
but the ones `new` makes and the PC's room table (`room`). A theme need not be live to be
checked or seen.

`new` makes the folder from the starter (tools/theme_starter/): a plain theme that keeps
every rule, to be drawn over. NAME is two to twelve small letters; --key is the colour of
its key on the deck; --place is where it stands among this PC's own themes on the deck's
theme page, lowest first. It is made with live = false.

The parts of a theme, each a file of its folder, each checked and seen by itself:

    lights      look.py         the lights: Scene (the twelve fans and the desk) and Look (a mapped PC)
    key         deck_key.py     its key's picture on the deck
    wallpaper   screensaver/    its wallpaper on the monitor
    glass       deck_wallpaper.py   its picture on the deck's whole glass
    screen      backdrop.py     the deck's screen behind the gauges
    pad         pad_keys.py     the number pad's keys, where the theme draws its own
    monitor     monitor_copy.js its wallpaper's copy on the drawn monitor of the 3D page

Four keys of the deck wear a theme with no file of the theme's, in its two colours (`key`
and `accent` in its theme.toml): the number pad's key and page, the dictation's key and
the bars of its page, the screen saver's key and the Time Warp page's theme key (with the
Time Warp key of the main page while the fans hold the theme's picture). `pad` is those: it
is checked and seen whether the theme brings pad_keys.py or not.

`check` holds each part that is there to what its starter file's top says, and the theme's
theme.toml; with no PART, every part. It says what is wrong in words and ends with one
line a part: PASS, FAIL, or "not there". Exit 0 when nothing failed.

`view` gives pictures of one part in DIR, which must be outside the project:
    lights      the theme on the room's bare points: every light a dot where it is, each screen
                the line round its picture with what the theme shows on it then stood there as
                smaller dots (its wallpaper on the monitor's glass, its picture on the deck's),
                and nothing else drawn (dots-000.png ... at each moment of --at, and dots.webp,
                six seconds from the first; tools/dots.py; needs the PC's room table, `room`);
                the theme painted on the 3D copy of the room at each moment of --at (show
                seconds), from the page's own views (tools/twin.py look; f000-pc.png ...),
                and strips: every light of a device as a row, time running to the right
                (strip-*.png), with the largest step any light takes from one frame to the next
    key         every frame of the loop on one sheet (key-sheet.png), its sleeping picture, the seam
    wallpaper   stills of the scene off-screen (python3 -m orchestratorgb.screensaver shots)
    glass       the deck's whole glass at twelve moments, as seen on a deck (tools/wallview.py)
    screen      the deck's screen at twelve moments, with the gauges over it (screen-sheet.png)
    pad         the number pad's page as the deck shows it (pad-page.png), the four keys of the
                main page and the Time Warp page that wear the theme (keys.png: the number
                pad's, the dictation's, the screen saver's awake and asleep, Time Warp's theme
                key, and Time Warp's key of the main page as it is while the fans hold the
                theme's picture), and the dictation page at three loudnesses (voice-page.png)
    monitor     the copy at each moment of --at (seconds from when it began to show), as the glass
                holds it (monitor-<t>.png, 384 x 162) and as it is seen there, four times larger
                through a soft filter (monitor-<t>-x4.png), and all of them on one sheet
                (monitor-sheet.png): to be laid beside the wallpaper's own stills

`map` writes DIR/map.json: every light of this PC and of the other PC as the code holds it
right now, with where each is (tools/twin.py map, whose top says what is in it).

`room` makes the PC's room table of that map and keeps it as the PC's own (room.json in its
folder of themes; orchestratorgb/themes/room.py says what is in it): one list of every
light of both PCs and the desk, each with its place in one frame, and every screen a
picture is drawn on (the monitor's, the deck's glass, the other PC's cooler's) as a surface
in the same frame, which a theme reads to paint by place. Run it again whenever something
on the desk has moved. With --out it also draws the table as bare points, DIR/room-points.png
(tools/dots.py).

The drawn monitor's copy is drawn in software, through the 3D page's own code, by headless
Chromium (tools/monitor_shot.mjs, with the picture tools' two programs: orchestratorgb/pc/pictures.py):
it asks no graphics card, so it is drawn and measured whenever it is asked, the screen saver
running or not, and what a picture costs there follows the work each pixel does, as on a
phone. Its check holds it to its fence (one module that exports SCENE, nothing of the page, the
network, a clock or dice), then to what the glass does with it: the page takes it (its GLSL
compiles), the same moment is the same picture, it is not all but black, and a picture costs at
most MONITOR_TIMES times the costliest of the project's three copies, drawn beside it.

The heavy pictures (the 3D copy, the wallpaper, the map) are drawn one to a graphics card,
whoever asks: on a spare card that holds nothing (under SPARE_MB of its memory in use, so a
card with other work on it, an AI model say, is never taken), else on the monitor's card,
and where every such card is drawing, the asking waits its turn. So as many are drawn at
once as the PC has free cards, with nothing to set. The wallpaper's timing (bench) is
always taken on the monitor's card, where the wallpaper runs. Each is run under a memory cap where the PC has one
to give (systemd-run)."""
import argparse
import ast
import contextlib
import fcntl
import importlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
STARTER = Path(__file__).resolve().parent / 'theme_starter'
PARTS = {'lights': 'look.py', 'key': 'deck_key.py', 'wallpaper': 'screensaver', 'glass': 'deck_wallpaper.py',
         'screen': 'backdrop.py', 'pad': 'pad_keys.py', 'monitor': 'monitor_copy.js'}
MADE = ('pad',)             # the parts the app makes from the theme's two colours where the theme brings no file
LOCK = Path(tempfile.gettempdir()) / 'orchestratorgb-theme-heavy.lock'
SPARE_MB = 1024             # a spare card is drawn on only while it holds less than this of its memory
CAP = ('systemd-run', '--user', '--scope', '-q', '-p', 'MemoryMax=6G', '-p', 'MemorySwapMax=0', '--')

HZ = 95.0                   # the engine's frames a second on a PC with the twelve fans
DT = 1.0 / HZ
# show seconds a theme is asked at: its first seconds, minutes in, hours in, and where the show's clock stands
# after most of a year (the clock every PC shares counts from the first day of the year: link/beat.py)
MOMENTS = (0.0, 1.3, 7.7, 61.9, 600.4, 3601.7, 86400.3, 30000000.6)
RUN = 48                    # consecutive frames looked at from each moment (half a second)
FLOOR = 10.0                # no light's brightest colour falls under this (of 255): dim, never out
STEP = 40.0                 # the largest step a light may take from one frame to the next (of 255, at 95 a second)
LOGOS = 4.0                 # how far the four logos may stand apart (of 255)
MOST_MS = 1.5               # a frame's painting, the mean, on this PC ...
MOST_TIMES = 2.2            # ... or this many times the costliest of the project's themes measured beside it
LOOK_MS = 4.0               # a mapped PC's whole frame
# what a theme's file never loads: the app's own doing, another clock, dice, the net, another process
NEVER = ('os', 'sys', 'subprocess', 'socket', 'shutil', 'threading', 'multiprocessing', 'ctypes', 'time', 'datetime',
         'random', 'secrets', 'urllib', 'http', 'requests', 'importlib', 'signal', 'asyncio', 'pickle', 'tempfile',
         'glob', 'builtins', 'gc', 'inspect')
NEVER_CALLED = ('exec', 'eval', 'compile', '__import__', 'input', 'breakpoint', 'exit', 'quit', 'print')
SCENE_MAY = ('ctypes', 'os', 'random', 'time')      # a wallpaper scene's module works a graphics card: the kit's own tools
# The drawn monitor's copy (monitor_copy.js: tools/theme_starter/monitor_copy.js's top is its agreement)
SHOOTER = Path(__file__).resolve().parent / 'monitor_shot.mjs'
MONITOR_KB = 64             # its text, at most (the project's three are 15 to 25 kB)
MONITOR_TIMES = 2.0         # a picture of it costs at most this many times the costliest of the project's three, drawn beside it
MONITOR_LIGHT = 32          # its brightest pixel, at one moment at least, of 255: a copy that is all but black shows nothing
MONITOR_AT = '0,2,5,10,20,40'   # the show seconds `view` draws where --at is not given
# what the copy's JavaScript never names: another file, the page, the network, storage, timers, a clock, dice, or a way round
# them (and Math.random: random after Math)
NEVER_JS = ('import', 'require', 'process', 'Buffer', 'globalThis', 'window', 'self', 'document', 'fetch', 'XMLHttpRequest',
            'WebSocket', 'EventSource', 'navigator', 'localStorage', 'sessionStorage', 'indexedDB', 'caches', 'eval', 'Function',
            'constructor', '__proto__', 'setTimeout', 'setInterval', 'setImmediate', 'queueMicrotask', 'requestAnimationFrame',
            'Worker', 'postMessage', 'Date', 'performance', 'crypto', 'WebAssembly', 'Atomics', 'location', 'opener')


class Fault(Exception):
    """One thing wrong with a part, in words."""


def project():
    """Load the project with this PC's own themes folder named, every theme in it taken (own.FOLDER)."""
    sys.path.insert(0, str(ROOT))
    from orchestratorgb.themes import own
    folder = own.state_dir() / own.OWN
    os.environ.setdefault(own.FOLDER, str(folder.resolve() if folder.exists() else folder))
    return own, Path(os.environ[own.FOLDER])


def theme_of(own, folder, name):
    try:
        return own.read(folder / name)
    except own.Wrong as wrong:
        raise SystemExit(f'{wrong}\n(themes are in {folder})') from None


# -- new -----------------------------------------------------------------------------------------

def new(args):
    own, folder = project()
    name = args.name
    if not own.NAME.fullmatch(name) or own.taken(name):
        raise SystemExit(f'{name!r}: a theme\'s name is two to twelve small letters and nothing else, and not a name the project has')
    try:
        key = [int(n) for n in args.key.split(',')]
        assert len(key) == 3 and all(0 <= n <= 255 for n in key) and max(key) >= 60
    except (ValueError, AssertionError):
        raise SystemExit('--key is three numbers from 0 to 255, like 237,28,36, the brightest 60 or more') from None
    home = folder / name
    if home.exists():
        raise SystemExit(f'{home} is there already')
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copytree(STARTER, home, ignore=shutil.ignore_patterns('__pycache__'))
    colour = f'({key[0]}, {key[1]}, {key[2]})'
    for path in sorted(home.rglob('*')):
        if path.suffix not in ('.py', '.toml', '.js'):
            continue
        text = path.read_text(encoding='utf-8')
        text = text.replace('THEME', name).replace('MAIN = (0.0, 200.0, 255.0)', f'MAIN = ({key[0]:.1f}, {key[1]:.1f}, {key[2]:.1f})')
        text = text.replace('MAIN = (0, 200, 255)', f'MAIN = {colour}').replace('key = [0, 200, 255]', f'key = [{key[0]}, {key[1]}, {key[2]}]')
        text = text.replace('place = 1000 ', f'place = {args.place}'.ljust(13))
        tint = [round(n + (255 - n) * own.TINT) for n in key]       # what the second colour is without the line
        text = text.replace('# accent = [120, 230, 255]', f'# accent = [{tint[0]}, {tint[1]}, {tint[2]}]')
        path.write_text(text, encoding='utf-8')
    print(f'{home}: made from the starter, key {colour}, place {args.place}, not live')
    return 0


def listing(args):
    own, folder = project()
    themes = own.found(folder, say=lambda words: print(f'  not a theme: {words}'))
    print(f'this PC\'s own themes, in {folder}, in the deck\'s order:')
    for theme in themes:
        has = [part for part, file in PARTS.items() if (theme.folder / file).exists()]
        where = f', in the place of {theme.instead_of}' if theme.instead_of else ''
        print(f'  {theme.place:>4}  {theme.name:<12}  key {theme.key}  {"live" if theme.live else "not live"}{where}  has: {", ".join(has) or "nothing"}')
    if not themes:
        print('  none')
    return 0


# -- the fence: what a theme's files may load ---------------------------------------------------

def fence(path, may=()):
    """What `path` loads or calls that a theme's file never does, as words."""
    try:
        tree = ast.parse(path.read_text(encoding='utf-8'), str(path))
    except SyntaxError as error:
        return [f'{path.name}: it is not Python ({error.msg}, line {error.lineno})']
    wrong = []
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]      # (a relative import is the theme's own folder or the project)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            names = [node.module or '']
        for name in names:
            top = name.split('.')[0]
            if top in NEVER and top not in may:
                wrong.append(f'{path.name} line {node.lineno}: it loads `{name}`, which a theme\'s file never does '
                             f'(no clock but the one it is handed, no dice, nothing of the PC)')
            elif top not in sys.stdlib_module_names and top not in ('PIL', 'orchestratorgb'):
                wrong.append(f'{path.name} line {node.lineno}: it loads `{name}`, which the app does not come with: a theme\'s '
                             f'file loads Python\'s own library, Pillow (PIL), the project\'s modules and its own folder\'s')
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in NEVER_CALLED:
                wrong.append(f'{path.name} line {node.lineno}: it calls {node.func.id}()')
            if node.func.id == 'open':
                mode = node.args[1] if len(node.args) > 1 else next((k.value for k in node.keywords if k.arg == 'mode'), None)
                if not (mode is None or (isinstance(mode, ast.Constant) and mode.value in ('r', 'rb'))):
                    wrong.append(f'{path.name} line {node.lineno}: it opens a file to write')
    return wrong


def fenced(theme, files, may=()):
    wrong = []
    for path in files:
        wrong += fence(path, may)
    if wrong:
        raise Fault('\n'.join(wrong))


# -- lights --------------------------------------------------------------------------------------

def sound(lights, count, what):
    """Fault unless `lights` is `count` colours of three finite numbers from 0 to 255."""
    from orchestratorgb.engine import engine
    if not engine.lights_sound(lights, count):
        raise Fault(f'{what}: it drew what is not a light: {engine._unsound(lights, count)}')
    for i, colour in enumerate(lights):
        if min(colour) < -0.5 or max(colour) > 255.5:
            raise Fault(f'{what}: light {i} is {tuple(round(c, 1) for c in colour)}: a colour is three numbers from 0 to 255')


class Player:
    """One Scene, asked as the engine asks it."""
    SLOTS = ('buf', 'kb', 'mouse', 'stand', 'pad', 'towers', 'rings', 'deck_keys')

    def __init__(self, cls):
        from orchestratorgb.engine import engine
        self.engine = engine
        self.scene = cls()
        self.hooks = engine.desk_hooks(self.scene)
        self.frame = engine.Frame()
        self.case = getattr(self.scene, 'render_case', None)
        self.towers = callable(getattr(self.scene, 'render_towers', None))     # else they show the wash in its palette

    def at(self, s):
        """Every light at show time s: {slot: [colours]}, and the case's picture where the scene has one."""
        engine, frame = self.engine, self.frame
        frame.clear()
        frame.show, frame.dials = s, ()
        self.scene.render(frame, s, DT)
        for light, slot, _ in engine.DESK_LIGHTS:
            if light == 'rings':
                self.hooks[light](frame, s, DT, ())
            else:
                self.hooks[light](frame, s, DT)
        out = {slot: list(getattr(frame, slot)) for slot in self.SLOTS}
        if self.case is not None:
            picture = engine.CaseLights.picture(self.case(s))
            out['strip'], out['ram-0'], out['ram-1'], out['board'] = (
                list(picture.strip), list(picture.ram[0]), list(picture.ram[1]), list(picture.board))
        return out


def apart(a, b):
    return max((abs(x - y) for p, q in zip(a, b) for x, y in zip(p, q)), default=0.0)


def check_lights(theme, own):
    from orchestratorgb.devices import lt100, mm700, nightsword, st100
    from orchestratorgb.engine import engine
    from orchestratorgb.themes import anims, kb_looks, rig
    fenced(theme, sorted(theme.folder.glob('*.py')))
    look = own.load(theme, 'look')
    if not isinstance(getattr(look, 'Scene', None), type):
        raise Fault('look.py has no class Scene')
    said = []
    player = Player(look.Scene)
    wash = getattr(player.scene, 'palette', None)
    if not callable(wash):
        raise Fault('Scene has no palette: `palette = staticmethod(palette)`, a function from 0..1 to a colour')
    sound([tuple(wash(k / 20.0)) for k in range(21)], 21, 'Scene.palette')
    if player.case is None:
        said.append('Scene has no render_case: the strip, the memory sticks and the board will show their usual colours, not the theme\'s')
    if not player.towers:
        said.append('Scene has no render_towers: the two light towers will show a plain wash in the theme\'s palette, not the theme')
    counts = {'buf': engine.STRAND_LEN, **{slot: engine._DESK_COUNT[light] for light, slot, _ in engine.DESK_LIGHTS}}
    shown = {'buf': range(engine.STRAND_LEN), 'kb': [slot for slot, _, _ in kb_looks.KEYS] + [slot for slot, _ in kb_looks.BAR],
             'mouse': range(4), 'stand': range(9), 'pad': range(3), 'rings': range(8), 'deck_keys': anims.DECK_KEYS,
             # the towers are held to the rules where the theme paints them; the wash they show otherwise is the engine's
             'towers': range(lt100.LED_COUNT) if player.towers else (),
             'strip': range(15), 'ram-0': range(5), 'ram-1': range(5), 'board': range(3)}
    names = {'buf': 'the fans', 'kb': 'the keyboard', 'mouse': 'the mouse', 'stand': 'the headset stand', 'pad': 'the mousepad',
             'rings': 'the dial rings', 'deck_keys': 'the deck\'s keys', 'towers': 'the light towers', 'strip': 'the case\'s strip', 'ram-0': 'a memory stick',
             'ram-1': 'a memory stick', 'board': 'the board'}
    darkest, steepest = (255.0, ''), (0.0, '')
    for moment in MOMENTS:
        before = None
        for n in range(RUN):
            s = moment + n * DT
            try:
                now = player.at(s)
            except Fault:
                raise
            except Exception as error:
                raise Fault(f'at show second {s:.3f} it raised {error!r}') from error
            for slot, lights in now.items():
                if slot in counts:
                    sound(lights, counts[slot], f'{names[slot]} at show second {s:.3f}')
                for i in shown[slot]:
                    top = max(lights[i])
                    if top < darkest[0]:
                        darkest = (top, f'{names[slot]}, light {i}, at show second {s:.3f}')
                if before is not None and slot != 'board':
                    for i in shown[slot]:
                        step = max(abs(x - y) for x, y in zip(lights[i], before[slot][i]))
                        if step > steepest[0]:
                            steepest = (step, f'{names[slot]}, light {i}, at show second {s:.3f}')
            logos = (now['kb'][kb_looks.LOGO], now['mouse'][nightsword.LOGO], now['pad'][mm700.LOGO], now['stand'][st100.LOGO])
            if apart(logos[:1] * 3, logos[1:]) > LOGOS:
                raise Fault(f'the four Corsair logos are not one voice at show second {s:.3f}: the keyboard\'s, the mouse\'s, the pad\'s and '
                            f'the stand\'s show {[tuple(round(c) for c in logo) for logo in logos]}; they show the same colour at the same moment')
            before = now
        # the show time is the only clock: a Scene made new and asked for this moment gives what this one gives
        fresh = Player(look.Scene).at(s)
        for slot in now:
            if apart(now[slot], fresh[slot]) > 0.51:
                worst = max(range(len(now[slot])), key=lambda i: max(abs(x - y) for x, y in zip(now[slot][i], fresh[slot][i])))
                raise Fault(f'{names[slot]}: a Scene that ran up to show second {s:.3f} and one made new and asked for that second differ '
                            f'(light {worst}: {tuple(round(c) for c in now[slot][worst])} and {tuple(round(c) for c in fresh[slot][worst])}). '
                            'The show time is the only clock: nothing is remembered from frame to frame and no dice are rolled (hashf gives chance)')
    said.append(f'the darkest any light goes: {darkest[0]:.0f} of 255 ({darkest[1]})')
    said.append(f'the largest step from one frame to the next: {steepest[0]:.0f} of 255 ({steepest[1]})')
    if darkest[0] < FLOOR:
        raise Fault(f'a light is put out: {darkest[1]} shows {darkest[0]:.1f} of 255 at its brightest colour. Dim, never black: {FLOOR:.0f} at least')
    if steepest[0] > STEP:
        raise Fault(f'a light jumps: {steepest[1]} steps {steepest[0]:.0f} of 255 in one frame ({HZ:.0f} a second). Nothing appears, goes or '
                    f'moves on in one frame: ramp it over a fifth of a second; {STEP:.0f} a frame at most')
    # what a frame costs, beside the costliest of the project's themes measured the same way, now
    def cost(make, frames=300):
        one = Player(make)
        one.case = None
        one.at(100.0)
        began = time.perf_counter()
        for k in range(frames):
            one.at(100.0 + k * DT)
        return (time.perf_counter() - began) / frames * 1000.0
    mine = min(cost(look.Scene) for _ in range(3))
    theirs = max(min(cost(make) for _ in range(2)) for make in (rig.scene_class(name) for name in rig.THEMES) if make is not None)
    said.append(f'a frame\'s painting takes {mine:.2f} ms (the costliest of the project\'s themes: {theirs:.2f} ms)')
    if mine > max(MOST_MS, MOST_TIMES * theirs):
        raise Fault(f'it is too slow: a frame\'s painting takes {mine:.2f} ms, and it is asked {HZ:.0f} times a second beside everything else. '
                    f'{max(MOST_MS, MOST_TIMES * theirs):.2f} ms at most: work out in __init__ whatever does not change with the time')
    # the other half
    if not isinstance(getattr(look, 'Look', None), type):
        said.append('look.py has no class Look: a mapped PC (the other PC) will show a plain picture, not the theme')
        return said
    lights = other_lights(rig)
    one, two = look.Look(lights), look.Look(lights)
    devices = sorted({light.device for light in lights})
    darkest, steepest = (255.0, ''), (0.0, '')
    for moment in MOMENTS:
        before = None
        for n in range(12):
            s = moment + n * DT
            try:
                row = one.frame(s)
            except Exception as error:
                raise Fault(f'Look.frame raised {error!r} at show second {s:.3f}') from error
            sound(row, len(lights), f'Look at show second {s:.3f}')
            if apart(row, two.frame(s)) > 0.51:
                raise Fault('Look: two made from the same lights differ at the same show second. A colour comes only from the time and the place')
            for i, colour in enumerate(row):
                if max(colour) < darkest[0]:
                    darkest = (max(colour), f'{lights[i].device} ({lights[i].kind}), at show second {s:.3f}')
                if before is not None:
                    step = max(abs(x - y) for x, y in zip(colour, before[i]))
                    if step > steepest[0]:
                        steepest = (step, f'{lights[i].device} ({lights[i].kind}), at show second {s:.3f}')
            before = row
        for device in devices[::3]:
            part = one.frame(s, {device})
            want = [colour for light, colour in zip(lights, row) if light.device == device]
            if not isinstance(part, list) or len(part) != len(want) or apart(part, want) > 0.51:
                raise Fault(f'Look.frame(t, {{{device!r}}}) does not give that device\'s lights as frame(t) gives them, in the order of `lights`')
    said.append(f'Look, on the other PC\'s {len(lights)} lights: the darkest {darkest[0]:.0f} of 255 ({darkest[1]}), '
                f'the largest step {steepest[0]:.0f} ({steepest[1]})')
    if darkest[0] < FLOOR:
        raise Fault(f'Look puts a light out: {darkest[1]} shows {darkest[0]:.1f} of 255. Dim, never black: {FLOOR:.0f} at least')
    if steepest[0] > STEP:
        raise Fault(f'Look: a light jumps: {steepest[1]} steps {steepest[0]:.0f} of 255 in one frame; {STEP:.0f} at most')
    began = time.perf_counter()
    for k in range(100):
        one.frame(100.0 + k * DT)
    took = (time.perf_counter() - began) * 10.0
    said.append(f'Look: a whole frame takes {took:.2f} ms')
    if took > LOOK_MS:
        raise Fault(f'Look is too slow: a whole frame takes {took:.2f} ms; {LOOK_MS:.0f} ms at most')
    return said


def other_lights(rig):
    """The other PC's lights as this PC holds its map; a small made-up PC where there is none."""
    sys.path.insert(0, str(ROOT / 'tools'))
    import twin
    maps = twin.slave_maps()
    if maps:
        return rig.told_lights(maps[0]['map'])
    made = []
    for d, (kind, at) in enumerate((('qx', (200.0, 300.0, 0.0)), ('lx', (0.0, 450.0, 0.0)), ('titan', (0.0, 250.0, 50.0)))):
        for ring, count, radius in ((0, 12, 60.0), (1, 6, 22.0)):
            for index in range(count):
                a = 2.0 * math.pi * index / count
                made.append(rig.Light(f'MADE-{d + 1}', kind, ring, index, (at[0], at[1] + radius * math.cos(a), at[2] + radius * math.sin(a)), 1))
    made.append(rig.Light('MADE-9', 'aorus', 0, 0, None, 1))
    return tuple(made)


# -- key -----------------------------------------------------------------------------------------

def key_frames(theme, own):
    icon = own.load(theme, 'deck_key')
    loop = float(icon.LOOP_S)
    count = loop * 18.0
    if loop <= 0 or abs(count - round(count)) > 1e-6:
        raise Fault(f'deck_key.LOOP_S is {icon.LOOP_S!r}: a whole number of 1/18 s frames')
    return icon, loop, [icon.render(k / 18.0) for k in range(round(count))]


def check_key(theme, own):
    from PIL import ImageChops, ImageStat
    fenced(theme, [theme.folder / 'deck_key.py'])
    began = time.perf_counter()
    icon, loop, frames = key_frames(theme, own)
    took = time.perf_counter() - began
    for k, img in enumerate(frames):
        if getattr(img, 'size', None) != (160, 160) or img.mode != 'RGB':
            raise Fault(f'deck_key.render({k / 18.0:.3f}) gave {getattr(img, "mode", type(img).__name__)} {getattr(img, "size", "")}: a 160 x 160 RGB picture')
    poster = float(getattr(icon, 'POSTER_S', 0.0))
    if not 0.0 <= poster < loop:
        raise Fault(f'deck_key.POSTER_S is {poster}: a moment of the loop, from 0 to under {loop}')
    for k in (0, len(frames) // 3, len(frames) - 1):
        if icon.render(k / 18.0).tobytes() != frames[k].tobytes():
            raise Fault(f'deck_key.render({k / 18.0:.3f}) gives another picture the second time: the same t is the same picture')
    if max(ImageStat.Stat(icon.render(poster)).mean) < 12:
        raise Fault('the sleeping picture (POSTER_S) is all but black')

    def far(a, b):
        return ImageStat.Stat(ImageChops.difference(a, b)).mean
    steps = [max(far(a, b)) for a, b in zip(frames, frames[1:])]
    seam = max(far(frames[-1], frames[0]))
    said = [f'{len(frames)} frames, drawn in {took:.1f} s; a frame changes by {max(steps, default=0):.1f} of 255 at most, the seam by {seam:.1f}']
    if seam > 2.0 * max(steps, default=0.0) + 4.0:
        raise Fault(f'the loop has a seam: from its last frame to its first the picture changes by {seam:.1f} of 255, and by '
                    f'{max(steps, default=0):.1f} at most between any two frames inside it')
    if took > 60.0:
        raise Fault(f'the loop takes {took:.0f} s to draw: under a minute (it is drawn once as the app starts)')
    return said


# -- glass, screen, wallpaper --------------------------------------------------------------------

def check_glass(theme, own):
    import unittest
    from tests import wallpaper_art

    class Own(wallpaper_art.Held, unittest.TestCase):
        THEME, OWN = theme.name, theme.folder.parent

        def test_the_file_only_draws(self):
            wrong = fence(theme.folder / 'deck_wallpaper.py')
            self.assertEqual(wrong, [], '\n'.join(wrong))

    result = unittest.TextTestRunner(stream=open(os.devnull, 'w'), verbosity=0).run(unittest.defaultTestLoader.loadTestsFromTestCase(Own))
    if not result.wasSuccessful():
        raise Fault('\n\n'.join(f'{test.id().rsplit(".", 1)[-1]}:\n{trace}' for test, trace in result.failures + result.errors))
    return [f'{result.testsRun} checks of the deck\'s glass passed (tests/wallpaper_art.py)']


def screens(theme, own, moments):
    made = time.perf_counter()
    backdrop = own.load(theme, 'backdrop').Backdrop()
    made = time.perf_counter() - made
    return backdrop, made, [backdrop.render(t) for t in moments]


def check_screen(theme, own):
    from PIL import ImageStat
    fenced(theme, [theme.folder / 'backdrop.py'])
    moments = (0.0, 0.5, 3.3, 61.7, 4000.2, 0.5)
    backdrop, made, frames = screens(theme, own, moments)
    for t, img in zip(moments, frames):
        if getattr(img, 'size', None) != (720, 384) or img.mode != 'RGB':
            raise Fault(f'Backdrop.render({t}) gave {getattr(img, "mode", type(img).__name__)} {getattr(img, "size", "")}: a 720 x 384 RGB picture')
    if frames[1] is frames[5] or frames[1].tobytes() != frames[5].tobytes():
        raise Fault('Backdrop.render(0.5) gave another picture the second time, or the very same one twice: the same t is the same '
                    'picture, and each call makes its own (the deck draws the gauges on it)')
    if max(ImageStat.Stat(frames[2]).mean) < 4:
        raise Fault('the screen is all but black')
    began = time.perf_counter()
    for k in range(60):
        backdrop.render(10.0 + k / 18.0)
    took = (time.perf_counter() - began) / 60.0 * 1000.0
    said = [f'made in {made:.2f} s, a frame in {took:.1f} ms']
    if made > 5.0:
        raise Fault(f'Backdrop() takes {made:.1f} s to make: 5 s at most')
    if took > 14.0:
        raise Fault(f'a frame takes {took:.1f} ms: it is drawn 18 times a second on the deck\'s own thread, 14 ms at most')
    return said


def free_cards():
    """The cards a heavy picture may be drawn on now: [(PCI address, drives a screen)], spare
    cards that hold nothing first, then the monitor's. A spare card that holds SPARE_MB or
    more of its memory, or does not say, has other work on it and is left out."""
    try:
        from orchestratorgb.screensaver import gl
        found = gl.cards()
    except Exception:
        return []
    spare, screen = [], []
    for _, pci, drives in found:
        if drives:
            screen.append((pci, True))
            continue
        try:
            used = int(Path(f'/sys/bus/pci/devices/{pci}/mem_info_vram_used').read_text()) // (1024 * 1024)
        except (OSError, ValueError):
            continue
        if used < SPARE_MB:
            spare.append((pci, False))
    return spare + screen[:1]


def heavy(command, kind=None, wait='a graphics card'):
    """Run one heavy command on a card that is free, one to a card (a lock a card), under a
    memory cap where there is one to give. `kind`: 'saver' for a tool of the screen saver's
    (told the card with --card), 'twin' for the 3D copy (told it in the environment),
    'bench' for the wallpaper's timing, which is the monitor's card's alone."""
    capped = list(CAP) if shutil.which('systemd-run') and subprocess.run(
        [*CAP, 'true'], capture_output=True).returncode == 0 else []
    told = False
    while True:
        cards = free_cards()
        if kind == 'bench':
            cards = [card for card in cards if card[1]]
        for pci, drives in cards or [(None, True)]:         # no card could be listed: one at a time on this PC
            lock = open(LOCK.with_name(f'{LOCK.stem}-{pci or "pc"}.lock'), 'w')
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                lock.close()
                continue
            with lock:
                env, extra = dict(os.environ), []
                if not drives and kind == 'saver':
                    extra = ['--card', pci]
                if not drives and kind == 'twin':
                    env['TWIN_CARD'] = 'pci-' + pci.replace(':', '_').replace('.', '_')
                return subprocess.run([*capped, *command, *extra], cwd=ROOT, capture_output=True, text=True, env=env)
        if not told:
            print(f'(waiting for {wait}: every free one is drawing another picture)', flush=True)
            told = True
        time.sleep(0.5)


def check_wallpaper(theme, own):
    scene = theme.folder / 'screensaver'
    if not (scene / '__init__.py').is_file():
        raise Fault('screensaver/ has no __init__.py that names its class SCENE')
    fenced(theme, sorted(scene.glob('*.py')), may=SCENE_MAY)
    said = []
    with tempfile.TemporaryDirectory() as out:
        shots = heavy([sys.executable, '-m', 'orchestratorgb.screensaver', 'shots', theme.name, '--at', '2,30', '--out', out], 'saver')
        if shots.returncode != 0:
            raise Fault(f'the scene does not draw:\n{(shots.stdout + shots.stderr)[-3000:]}')
        said += [line for line in shots.stdout.splitlines() if 'mean' in line or 'bright' in line][:4]
    bench = heavy([sys.executable, '-m', 'orchestratorgb.screensaver', 'bench', theme.name], 'bench', wait="the monitor's card")
    said += bench.stdout.strip().splitlines()[-3:]
    if bench.returncode != 0 or 'TOO SLOW' in bench.stdout or ' OK' not in bench.stdout + ' ':
        raise Fault(f'the scene does not hold the monitor\'s rate at 5120 x 2160 (python3 -m orchestratorgb.screensaver bench {theme.name}):\n'
                    f'{(bench.stdout + bench.stderr)[-2000:]}')
    return said


def check_pad(theme, own):
    """The keys of the deck that wear the theme with no file of its own, as the deck's own code
    draws them; and its own number pad family, where it brings one, held to what a project theme's is."""
    from orchestratorgb.devices.deck import dictation, key_icons, pad_keys, warp_keys
    name, said = theme.name, []
    if (theme.folder / PARTS['pad']).is_file():
        fenced(theme, [theme.folder / PARTS['pad']])
        family = own.load(theme, 'pad_keys')

        def box(label):
            return family.sign(label).point(lambda v: 255 if v > 127 else 0).getbbox()
        began = time.perf_counter()
        for label in pad_keys.LABELS:
            img = family.picture(label)
            if getattr(img, 'size', None) != (pad_keys.SIZE, pad_keys.SIZE) or img.mode != 'RGB':
                raise Fault(f'pad_keys.picture({label!r}) gave {getattr(img, "mode", type(img).__name__)} {getattr(img, "size", "")}: '
                            'a 160 x 160 RGB picture')
            if family.picture(label).tobytes() != img.tobytes():
                raise Fault(f'pad_keys.picture({label!r}) gives another picture the second time: a sign stands still')
        took = time.perf_counter() - began
        for label in '147':         # the sizes every family's digits have (devices/deck/pad_keys.py), measured on its sign()
            _, top, _, bottom = box(label)
            if abs(bottom - top - pad_keys.DIGIT_H) > 2.5:
                raise Fault(f'pad_keys.sign({label!r}) is {bottom - top} px tall: every family\'s flat digits are {pad_keys.DIGIT_H} (DIGIT_H)')
        left, top, right, bottom = box('door')
        if not (pad_keys.DOOR_H <= bottom - top <= pad_keys.DOOR_H * 1.06 and pad_keys.DOOR_W[0] <= right - left <= pad_keys.DOOR_W[1]
                and abs((top + bottom) / 2 - pad_keys.DOOR_Y) <= 1.5 and abs((left + right) / 2 - pad_keys.SIZE / 2) <= 1.5):
            raise Fault(f'pad_keys.sign(\'door\') stands at {(left, top, right, bottom)}: its 123 is {pad_keys.DOOR_H} px tall, '
                        f'{pad_keys.DOOR_W[0]} to {pad_keys.DOOR_W[1]} wide, its middle {pad_keys.DOOR_Y} px from the key\'s top and midway across')
        if took > 60.0:
            raise Fault(f'the family takes {took:.0f} s to draw: under a minute (it is drawn once as the app starts)')
        said.append(f'its own number pad family: {len(pad_keys.LABELS)} signs, drawn twice in {took:.1f} s, to the sizes every family has')
    else:
        said.append(f'no {PARTS["pad"]}: the number pad\'s keys are made from the theme\'s two colours')
    # what the deck shows, by the deck's own code
    if pad_keys.style(name) != name or dictation.theme_of(name) != name or name not in warp_keys.OWN:
        raise Fault('the deck does not take the theme for its number pad, its dictation page or its Time Warp page')
    for label in pad_keys.LABELS:
        pad_keys.picture(name, label)
    if name in pad_keys._failed:
        raise Fault('the deck could not draw the theme\'s number pad (the failure is printed above)')
    art = dictation.Art()
    art.door(name), art.panel(name, dictation.SILENT, 'listening', 0.0, 0.0)
    if art.failed:
        raise Fault(f'the deck could not draw the dictation page in the theme\'s two colours: its {" and ".join(sorted(art.failed))}')
    if key_icons.load(f'screen_{name}') is None:
        raise Fault('screensaver_key.py does not load (the failure is printed above): the deck would show the screen saver\'s key '
                    'made from the theme\'s two colours in its place')
    said.append(f'the number pad\'s key and page, the dictation\'s key and bars, the screen saver\'s key and the Time Warp page\'s '
                f'theme key wear key {theme.key} and accent {theme.accent} (theme.toml)')
    return said


def js_names(text):
    """The names a piece of JavaScript uses as code, each with its line: [(name, line)]. Comments,
    plain strings and the text of template strings (a copy's GLSL) are passed over, and what a
    template string puts in (${...}) is read as code."""
    names, k, line, end = [], 0, 1, len(text)
    depth = []                  # for each ${ we are inside: how many { deep its code is
    in_template = False
    while k < end:
        c = text[k]
        if in_template:
            if c == '\\':
                k += 2
                continue
            if c == '`':
                in_template = False
            elif text.startswith('${', k):
                depth.append(0)
                in_template = False
                k += 2
                continue
            line += c == '\n'
            k += 1
            continue
        if c == '\n':
            line += 1
        if text.startswith('//', k):
            k = text.find('\n', k)
            k = end if k < 0 else k
            continue
        if text.startswith('/*', k):
            close = text.find('*/', k + 2)
            close = end if close < 0 else close + 2
            line += text.count('\n', k, close)
            k = close
            continue
        if c in '\'"':
            k += 1
            while k < end and text[k] != c and text[k] != '\n':
                k += 2 if text[k] == '\\' else 1
            k += 1
            continue
        if c == '`':
            in_template = True
            k += 1
            continue
        if c == '{' and depth:
            depth[-1] += 1
        elif c == '}' and depth:
            if depth[-1] == 0:
                depth.pop()
                in_template = True
                k += 1
                continue
            depth[-1] -= 1
        if c.isalpha() or c in '_$':
            start = k
            while k < end and (text[k].isalnum() or text[k] in '_$'):
                k += 1
            names.append((text[start:k], line))
            continue
        k += 1
    return names


# A copy's SCENE as node sees it, run in a context of its own with plain JavaScript and nothing else (no
# file, no network, no code made from text), for two seconds at most: what it is, or why it is not.
SHAPE = r"""
const vm = require('node:vm'), fs = require('node:fs');
const code = fs.readFileSync(process.argv[1], 'utf8').replace(/\bexport\s+const\s+SCENE\b/, 'const SCENE');
let said;
try {
  const context = vm.createContext({}, {codeGeneration: {strings: false, wasm: false}});
  const scene = vm.runInContext(code + '\n;SCENE;', context, {timeout: 2000});
  const whole = typeof scene === 'object' && scene !== null;
  said = {ok: true, object: whole, keys: whole ? Object.keys(scene) : [], glsl: whole ? typeof scene.glsl : 'undefined',
          uniforms: whole ? typeof scene.uniforms : 'undefined',
          defines: whole && typeof scene.glsl === 'string' && /\bvec3\s+scene\s*\(\s*vec2\s+\w+\s*\)/.test(scene.glsl)};
} catch (error) {
  said = {ok: false, why: String(error).slice(0, 600)};
}
console.log(JSON.stringify(said));
"""


def monitor_fence(path):
    """What a copy for the drawn monitor does that one never does, as words; [] when it keeps to its
    agreement as far as can be told without drawing it (tools/theme_starter/monitor_copy.js's top)."""
    import re
    raw = path.read_bytes()
    if len(raw) > MONITOR_KB * 1024:
        return [f'{path.name} is {len(raw) // 1024} kB: a copy is at most {MONITOR_KB} kB (the project\'s three are 15 to 25)']
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError:
        return [f'{path.name} is not text (UTF-8)']
    wrong, exported = [], []
    names = js_names(text)
    for k, (name, line) in enumerate(names):
        if name == 'export':
            exported.append((line, names[k + 1][0] if k + 1 < len(names) else '', names[k + 2][0] if k + 2 < len(names) else ''))
        elif name in NEVER_JS or (name == 'random' and k and names[k - 1][0] == 'Math'):
            wrong.append(f'{path.name} line {line}: it names `{name}`, which a copy never does: it is one module that exports '
                         'SCENE, and touches no other file, the page, the network, storage, timers, a clock or dice')
    if [(what, name) for _, what, name in exported] != [('const', 'SCENE')]:
        said = ', '.join(f'line {line}: export {what} {name}'.rstrip() for line, what, name in exported) or 'none'
        wrong.append(f'{path.name}: its one export is `export const SCENE = {{...}}` ({said})')
    if wrong:
        return wrong
    node = shutil.which('node')
    if node is None:
        return ['node is not on this PC, and a copy is read with it: python3 -m orchestratorgb.pc.pictures says more']
    done = subprocess.run([node, '-e', SHAPE, str(path)], capture_output=True, text=True, timeout=30)
    try:
        shape = json.loads(done.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return [f'{path.name} could not be read by node:\n{(done.stdout + done.stderr)[-1500:]}']
    if not shape['ok']:
        return [f'{path.name} does not run as plain JavaScript by itself: {shape["why"]}']
    if not shape['object']:
        wrong.append('SCENE is not an object: SCENE = {glsl: `...`}, and uniforms(T) where it needs one')
    elif shape['glsl'] != 'string':
        wrong.append(f'SCENE.glsl is {shape["glsl"]}, not text: the GLSL ES 3.00 that defines vec3 scene(vec2 uv)')
    elif not shape['defines']:
        wrong.append('SCENE.glsl does not define vec3 scene(vec2 uv), which the glass draws')
    if shape['object'] and shape['uniforms'] not in ('undefined', 'function'):
        wrong.append(f'SCENE.uniforms is {shape["uniforms"]}: a function of three.js that gives {{uName: {{value}}}}, or nothing')
    other = [key for key in shape['keys'] if key not in ('name', 'glsl', 'uniforms')]
    if shape['object'] and other:
        wrong.append(f'SCENE has {", ".join(other)}: it holds name, glsl and uniforms, and nothing else is read')
    return wrong


def capped():
    """The memory cap a heavy run is put under, where this PC has one to give (systemd-run)."""
    return list(CAP) if shutil.which('systemd-run') and subprocess.run([*CAP, 'true'], capture_output=True).returncode == 0 else []


def shoot_monitor(theme, out, moments):
    """The copy drawn through the page's own code, in software (tools/monitor_shot.mjs): its result,
    or Fault with why it could not be drawn."""
    from orchestratorgb.pc import pictures
    spot = pictures.look()
    if not spot.whole:
        raise Fault('the copy cannot be drawn here, so it is not checked: its pictures are drawn with the picture tools\' '
                    f'two programs.\n{spot.words()}')
    env = dict(os.environ, TWIN_PLAYWRIGHT=spot.playwright, TWIN_CHROMIUM=spot.chromium)
    done = subprocess.run([*capped(), spot.node, str(SHOOTER), str(theme.folder / PARTS['monitor']), str(out), moments],
                          cwd=ROOT, capture_output=True, text=True, env=env, timeout=600)
    last = (done.stdout.strip().splitlines() or [''])[-1]
    word, _, rest = last.partition(' ')
    if word != 'result':
        raise Fault(f'the copy could not be drawn ({SHOOTER.name} said {word or "nothing"}):\n{(rest or done.stdout + done.stderr)[-2000:]}')
    return json.loads(rest)


def check_monitor(theme, own):
    wrong = monitor_fence(theme.folder / PARTS['monitor'])
    if wrong:
        raise Fault('\n'.join(wrong))
    said = [f'it keeps to its fence: one module that exports SCENE, plain JavaScript and GLSL']
    with tempfile.TemporaryDirectory() as out:
        shot = shoot_monitor(theme, out, '0,2,5,10,20,40')
    if not shot.get('taken'):
        raise Fault('the glass does not take it (orchestratorgb/page/case-screen.js, add): '
                    + (shot.get('why') or '') + ('\n' + '\n'.join(shot.get('said') or []) if shot.get('said') else ''))
    said.append(f'the glass takes it: its GLSL compiles, as the 3D page compiles it ({shot.get("renderer", "")[:60]})')
    if not shot['stateless']:
        raise Fault('the same moment drawn twice, with others between, gave two pictures: a copy is one stateless '
                    'function of the point and the time')
    brightest = max(picture['brightest'] for picture in shot['pictures'])
    if brightest < MONITOR_LIGHT:
        raise Fault(f'it is all but black: its brightest pixel at seconds 0 to 40 is {brightest} of 255 (at least {MONITOR_LIGHT})')
    means = ', '.join(f'{picture["mean"]:.0f}' for picture in shot['pictures'])
    theirs = ', '.join(f'{name} {sum(p["mean"] for p in light) / len(light):.0f}' for name, light in shot['light'].items())
    said.append(f'the same moment is the same picture; its mean light at seconds 0 to 40 is {means} of 255, its brightest {brightest} '
                f'(the project\'s, on average: {theirs})')
    ms = shot['ms']
    most = max(ms[name] for name in shot['light'])
    said.append(f'a picture costs {ms["copy"]:.1f} ms drawn in software; the project\'s: ' + ', '.join(f'{name} {ms[name]:.1f}' for name in shot['light'])
                + f'; the plain glow {ms["glow"]:.1f}')
    if ms['copy'] > MONITOR_TIMES * most:
        raise Fault('\n'.join(said) + f'\nit costs more than {MONITOR_TIMES:g} times the costliest of the project\'s three ({MONITOR_TIMES * most:.1f} ms): '
                    'it is drawn on phones and iPads, and must never load one. Draw fewer things, or each more cheaply')
    if shot.get('said'):
        said.append('the console said: ' + ' | '.join(shot['said'])[:600])
    return said


CHECKS = {'lights': check_lights, 'key': check_key, 'wallpaper': check_wallpaper, 'glass': check_glass, 'screen': check_screen,
          'pad': check_pad, 'monitor': check_monitor}


def check(args):
    own, folder = project()
    theme = theme_of(own, folder, args.name)
    parts = args.parts or list(PARTS)
    for part in parts:
        if part not in PARTS:
            raise SystemExit(f'{part!r} is no part of a theme: {", ".join(PARTS)}')
    lines, failed = [], False
    for part in parts:
        if not (theme.folder / PARTS[part]).exists() and part not in MADE:
            lines.append(f'{part:<10} not there ({PARTS[part]})')
            continue
        print(f'-- {part} ({PARTS[part]})', flush=True)
        try:
            for word in CHECKS[part](theme, own):
                print(f'   {word}')
            lines.append(f'{part:<10} PASS')
        except Fault as fault:
            failed = True
            print('   ' + str(fault).replace('\n', '\n   '))
            lines.append(f'{part:<10} FAIL')
        except Exception as error:
            failed = True
            import traceback
            print('   it could not be loaded or run:\n   ' + traceback.format_exc().replace('\n', '\n   '))
            lines.append(f'{part:<10} FAIL ({type(error).__name__})')
    print(f'\n{theme.name} (place {theme.place}, {"live" if theme.live else "not live"}, key {theme.key}):')
    print('\n'.join(lines))
    return 1 if failed else 0


# -- view ----------------------------------------------------------------------------------------

def out_folder(path):
    out = Path(path).resolve()
    if out == ROOT or ROOT in out.parents:
        raise SystemExit(f'--out must be outside the project ({ROOT}): /tmp/theme-NAME, say')
    out.mkdir(parents=True, exist_ok=True)
    return out


def whole(colours):
    return [[max(0, min(255, round(c))) for c in colour] for colour in colours]


def view_lights(theme, own, args, out):
    from PIL import Image
    from orchestratorgb.engine.stretch import nearest
    from orchestratorgb.map import linkmap
    from orchestratorgb.themes import rig
    look = own.load(theme, 'look')
    player = Player(look.Scene)
    lights = other_lights(rig) if isinstance(getattr(look, 'Look', None), type) else ()
    other = look.Look(lights) if lights else None
    real = bool(lights) and not lights[0].device.startswith('MADE-')
    moments = [float(word) for word in args.at.split(',')]
    frames = []
    for s in moments:
        now = player.at(s)
        this = {f'fan-{ch}': whole(now['buf'][leds[0].i:leds[0].i + len(leds)]) for ch, leds in linkmap.FAN_LEDS.items()}
        this.update({'keyboard': whole(now['kb']), 'deck-keys': whole(now['deck_keys']), 'deck-rings': whole(now['rings']),
                     'mouse': whole(now['mouse']), 'headset-stand': whole(now['stand']), 'mousepad': whole(now['pad']),
                     'light-towers': whole(now['towers'])})
        if 'strip' in now:
            this.update({'case-strip': whole(now['strip']), 'ram-0': whole(now['ram-0']), 'ram-1': whole(now['ram-1']),
                         'board': whole(now['board'])})
        frame = {'this': this}
        if other is not None and real:
            row, second = other.frame(s), {}
            for light, colour in zip(lights, row):
                second.setdefault(light.device, []).append(colour)
            frame['second'] = {device: whole(colours) for device, colours in second.items()}
        frames.append(frame)
    paint = out / 'paint.json'
    paint.write_text(json.dumps({'frames': frames}))
    dots_of(theme, own, player, lights if real else (), other, moments, out)
    # strips: a device's lights as rows, three seconds from the first moment, time running to the right
    span, first = 3.0, moments[0]
    rows = {}
    steepest = (0.0, '')
    before = None
    for k in range(int(span * HZ)):
        now = player.at(first + k * DT)
        for slot, colours in now.items():
            rows.setdefault(slot, []).append(colours)
            if before is not None and slot != 'board':
                step = apart(colours, before[slot])
                if step > steepest[0]:
                    steepest = (step, f'{slot} at show second {first + k * DT:.3f}')
        before = now
    for slot, columns in rows.items():
        img = Image.new('RGB', (len(columns), len(columns[0])))
        img.putdata([tuple(whole([columns[x][y]])[0]) for y in range(len(columns[0])) for x in range(len(columns))])
        tall = max(2, 240 // len(columns[0]))
        nearest(img, (img.width * 3, img.height * tall)).save(out / f'strip-{slot}.png')
    print(f'strips of {span:.0f} s from show second {first}: {out}/strip-*.png (a row a light, time to the right); '
          f'the largest step a light takes in one frame: {steepest[0]:.0f} of 255 ({steepest[1]})')
    views = args.views or ('pc,desk,second' if 'second' in frames[0] else 'pc,desk')
    done = heavy([sys.executable, str(ROOT / 'tools' / 'twin.py'), 'look', str(paint), '--out', str(out), '--views', views], 'twin')
    print((done.stdout + done.stderr).strip()[-2500:])
    if done.returncode == 0:
        print(f'the 3D copy at show seconds {args.at}: {out}/f000-*.png ... (views: {views}). On the 3D copy nine of the twelve fans '
              'are drawn with their rings turned (only fans 2, 15 and 18 are set by eye): judge which fan lights and where in the '
              'room there, and a pattern round one ring on fans 2, 15 and 18')
    return done.returncode


def dots_of(theme, own, player, lights, other, moments, out):
    """The theme on the room's bare points (tools/dots.py): a still at each moment and six
    seconds of film from the first, with what its screens show stood on them as dots
    (screens_of). Said, and passed over, where the PC has no room table."""
    sys.path.insert(0, str(ROOT / 'tools'))
    import dots
    from orchestratorgb.themes import room
    table = room.read()
    if table is None:
        print(f'no pictures of the bare points: this PC has no room table yet ({room.path()}); python3 tools/theme.py room makes it')
        return
    moved = room_moved(table)
    if moved:
        print(moved)

    def colours_at(s):
        second = {}
        if other is not None and lights:
            second = {(light.device, light.ring, light.index): colour for light, colour in zip(lights, other.frame(s))}
        return dots.colours(table, player.at(s), second)
    first = moments[0]
    film = [round(first + k / 12.0, 4) for k in range(72)]
    glass, shown = screens_of(theme, own, table, sorted(set(moments) | set(film)))
    looking = dots.views(dots.points_of(table))
    for n, s in enumerate(moments):
        dots.picture(table, colours_at(s), f'show second {s:g}: every light a dot where it is', looking,
                     glass=glass.get(s, ())).save(out / f'dots-{n:03d}.png')
    dots.moving(table, film, out / 'dots.webp', colours_at, f'six seconds from show second {first:g}', ms=83,
                glass_at=lambda s: glass.get(s, ()))
    print(f'the bare points: {out}/dots-000.png ... at show seconds {",".join(f"{s:g}" for s in moments)} and {out}/dots.webp '
          f'(six seconds from {first:g}): every light a dot where it is in the room and each screen the line round its picture'
          + (f', with what the theme shows on {" and ".join(shown)} then as smaller dots' if shown else '')
          + ', nothing else drawn. Look here first: what reads as one thing across these points is one thing in the room')


def screens_of(theme, own, table, moments):
    """What the theme's screens show at each of `moments` (show seconds, rising), as dots on
    the room table's screens: ({moment: [(place, colour)]}, the names of what was drawn).
    The monitor's glass from the theme's wallpaper scene, drawn off-screen and cut down
    to dots (tools/dots.py samples); the deck's glass from its picture, window by window.
    Each only where the theme has the part and the table the screen; a part that fails is
    said and left out, and the lights' dots stand without it."""
    import dots
    from orchestratorgb.themes import room
    screens, glass, shown = room.screens(table), {s: [] for s in moments}, []
    monitor = screens.get('monitor')
    if monitor is not None and (theme.folder / 'screensaver' / '__init__.py').is_file():
        cols, rows = dots.grid_of(monitor)
        with tempfile.TemporaryDirectory() as scratch:
            file = Path(scratch) / 'dots.rgb'
            done = heavy([sys.executable, str(ROOT / 'tools' / 'dots.py'), 'samples', theme.name, '--at', ','.join(f'{s!r}' for s in moments),
                          '--dots', f'{cols}x{rows}', '--out', str(file)], 'saver')
            raw = file.read_bytes() if done.returncode == 0 and file.is_file() else b''
        one = cols * rows * 3
        if len(raw) == one * len(moments):
            from PIL import Image
            for n, s in enumerate(moments):
                glass[s] += dots.sampled(monitor, Image.frombytes('RGB', (cols, rows), raw[n * one:(n + 1) * one]), cols, rows)
            shown.append("the monitor's glass")
        else:
            print(f'the wallpaper is not on the bare points: it could not be drawn ({(done.stdout + done.stderr).strip()[-300:]})')
    deck = screens.get('deck')
    if deck is not None and deck.windows and (theme.folder / PARTS['glass']).is_file():
        try:
            from orchestratorgb.devices.deck import wallpaper
            art = own.load(theme, 'deck_wallpaper')
            for s in moments:
                img = wallpaper.drawn(art, s, s)        # (the page's own time is taken as the show's: a page opened at 0)
                for window in deck.windows.values():
                    cols, rows = (12, 6) if window.name == 'screen' else (3, 3)
                    glass[s] += dots.sampled(window, img.crop(window.box), cols, rows)
            shown.append("the deck's glass")
        except Exception as error:
            print(f"the deck's glass is not on the bare points: its picture failed ({error!r})")
    return glass, shown


def view_key(theme, own, args, out):
    from PIL import Image
    icon, loop, frames = key_frames(theme, own)
    across = 9
    sheet = Image.new('RGB', (across * 164, -(-len(frames) // across) * 164), (24, 24, 24))
    for k, img in enumerate(frames):
        sheet.paste(img, (164 * (k % across) + 2, 164 * (k // across) + 2))
    sheet.save(out / 'key-sheet.png')
    icon.render(float(getattr(icon, 'POSTER_S', 0.0))).save(out / 'key-poster.png')
    seam = Image.new('RGB', (4 * 164, 164), (24, 24, 24))
    for n, img in enumerate((frames[-2], frames[-1], frames[0], frames[1])):
        seam.paste(img, (164 * n + 2, 2))
    seam.save(out / 'key-seam.png')
    frames[0].save(out / 'key-film.png', save_all=True, append_images=frames[1:], duration=round(1000 / 18), loop=0)
    print(f'{out}/key-sheet.png (all {len(frames)} frames), key-poster.png (the sleeping picture), key-seam.png (the last two frames '
          'and the first two), key-film.png (the loop, a moving picture)')
    return 0


def view_screen(theme, own, args, out):
    from PIL import Image
    moments = [float(word) for word in args.at.split(',')] if args.at != '0,2,4' else [0.0, 0.7, 1.9, 3.3, 5.1, 8.4, 13.0, 21.7, 34.2, 61.9, 127.3, 3601.5]
    backdrop, made, frames = screens(theme, own, moments)
    sheet = Image.new('RGB', (2 * 724, -(-len(frames) // 2) * 388), (24, 24, 24))
    for k, img in enumerate(frames):
        img.save(out / f'screen-{k:02d}.png')
        sheet.paste(img, (724 * (k % 2) + 2, 388 * (k // 2) + 2))
    sheet.save(out / 'screen-sheet.png')
    print(f'{out}/screen-sheet.png and screen-NN.png: the bare picture at seconds {moments}')
    done = subprocess.run([sys.executable, str(ROOT / 'tools' / 'gaugeview.py'), str(out), '--themes', theme.name, '--start', 'pc1'],
                          cwd=ROOT, capture_output=True, text=True)
    print((done.stdout + done.stderr).strip()[-1500:])
    print(f'{out}/still-{theme.name}-*.png: the screen with the two gauges over it, as on the deck')
    return done.returncode


def view_glass(theme, own, args, out):
    done = subprocess.run([sys.executable, str(ROOT / 'tools' / 'wallview.py'), str(out), '--themes', theme.name, '--film',
                           '--own', str(theme.folder.parent)], cwd=ROOT, capture_output=True, text=True)
    print((done.stdout + done.stderr).strip()[-3000:])
    return done.returncode


def view_wallpaper(theme, own, args, out):
    at = '2,10,30' if args.at == '0,2,4' else args.at
    code = 0
    for extra in (['shots', theme.name, '--at', at, '--view', 'sdr,zones'],
                  ['shots', theme.name, '--at', at.split(',')[-1], '--size', 'full', '--crop', '1920,720,1280,720'],
                  ['strip', theme.name, '--at', at.split(',')[-1]]):
        done = heavy([sys.executable, '-m', 'orchestratorgb.screensaver', *extra, '--out', str(out)], 'saver')
        print((done.stdout + done.stderr).strip()[-2500:])
        code = code or done.returncode
    print(f'{out}: stills at seconds {at} (as an SDR screen shows them, and the brightness zones), a piece of the picture at its real '
          'pixels, and a strip of consecutive frames. python3 -m orchestratorgb.screensaver --help has every switch (docs/SCREENSAVER.md, '
          '"Looking and measuring")')
    return code


def view_pad(theme, own, args, out):
    from PIL import Image
    from orchestratorgb.devices.deck import deck_icons, dictation, key_icons, numpad, pad_keys, warp_keys
    name, gap = theme.name, 168
    page = Image.new('RGB', (3 * gap + 8, 4 * gap + 8), (24, 24, 24))
    for key in range(12):
        page.paste(pad_keys.picture(name, 'back' if key == numpad.BACK else numpad.CHARS[key]), (8 + gap * (key % 3), 8 + gap * (key // 3)))
    page.save(out / 'pad-page.png')
    art, bank = dictation.Art(), deck_icons.IconBank(start=False)
    bank._add(f'screen_{name}')             # as the deck's bank draws it: the theme's own, or the one made from its two colours
    keys = [pad_keys.picture(name, 'door'), art.door(name)]
    if bank.has(f'screen_{name}'):
        keys += [deck_icons.poster(bank, f'screen_{name}', asleep) for asleep in (False, True)]
    keys += [warp_keys.theme(name, False), warp_keys.door(name, 1.0)]
    row = Image.new('RGB', (len(keys) * gap + 8, gap + 8), (24, 24, 24))
    for n, img in enumerate(keys):
        row.paste(img, (8 + gap * n, 8))
    row.save(out / 'keys.png')
    voice = Image.new('RGB', (3 * 368 + 8, 656), (24, 24, 24))
    for n, loud in enumerate((0.15, 0.5, 1.0)):
        levels = tuple(loud * (0.35 + 0.65 * abs(math.sin(0.9 * band + n))) for band in range(dictation.BANDS))
        glass = art.panel(name, dictation.Levels(levels, tuple(min(1.0, level + 0.12) for level in levels), loud), 'listening', 2.0, 2.0)
        voice.paste(glass.resize((360, 640), Image.LANCZOS), (8 + 368 * n, 8))
    voice.save(out / 'voice-page.png')
    print(f'{out}/pad-page.png (the number pad\'s page), keys.png (the number pad\'s key, the dictation\'s key, the screen saver\'s '
          f'key awake and asleep, the Time Warp page\'s theme key, the Time Warp key while the fans hold the theme\'s picture) and '
          f'voice-page.png (the dictation page, quiet to loud): key {theme.key}, accent {theme.accent}')
    return 0


def view_monitor(theme, own, args, out):
    from PIL import Image, ImageDraw
    at = MONITOR_AT if args.at == '0,2,4' else args.at
    wrong = monitor_fence(theme.folder / PARTS['monitor'])
    if wrong:
        print('\n'.join(wrong))
        return 1
    try:
        shot = shoot_monitor(theme, out, at)
    except Fault as fault:
        print(fault)
        return 1
    if not shot.get('taken'):
        print('the glass does not take it: ' + (shot.get('why') or '') + '\n' + '\n'.join(shot.get('said') or []))
        return 1
    pictures = shot['pictures']
    sheet = Image.new('RGB', (2 * 768 + 24, -(-len(pictures) // 2) * (324 + 30) + 8), (24, 24, 24))
    pen = ImageDraw.Draw(sheet)
    for k, picture in enumerate(pictures):
        x, y = 8 + (768 + 8) * (k % 2), 8 + (324 + 30) * (k // 2)
        with Image.open(picture['big']) as big:
            sheet.paste(big.resize((768, 324), Image.LANCZOS), (x, y))
        pen.text((x, y + 328), f'{picture["t"]:g} s', fill=(200, 200, 200))
    sheet.save(out / 'monitor-sheet.png')
    print(f'{out}/monitor-sheet.png: the copy at seconds {at}, each as the glass is seen; monitor-<t>.png at its own 384 x 162, and '
          f'monitor-<t>-x4.png four times larger through a soft filter, as the glass shows it. Compare with the wallpaper\'s own '
          f'stills: python3 tools/theme.py view {theme.name} wallpaper --out DIR --at {at}')
    if shot.get('said'):
        print('the console said: ' + ' | '.join(shot['said'])[:1000])
    return 0


VIEWS = {'lights': view_lights, 'key': view_key, 'wallpaper': view_wallpaper, 'glass': view_glass, 'screen': view_screen,
         'pad': view_pad, 'monitor': view_monitor}


def view(args):
    own, folder = project()
    theme = theme_of(own, folder, args.name)
    if not (theme.folder / PARTS[args.part]).exists() and args.part not in MADE:
        raise SystemExit(f'{theme.name} has no {PARTS[args.part]}')
    return VIEWS[args.part](theme, own, args, out_folder(args.out))


def room(args):
    out = out_folder(args.out)
    done = heavy([sys.executable, str(ROOT / 'tools' / 'twin.py'), 'map'], 'twin')
    if done.returncode != 0:
        print((done.stdout + done.stderr).strip()[-2000:])
        return done.returncode
    (out / 'map.json').write_text(done.stdout)
    print(f'{out}/map.json: every light of this PC and of the other PC, with where each is ({len(done.stdout) // 1024} KB; '
          'the top of tools/twin.py says what is in it)')
    return 0


def room_print():
    """What a room table is made from, as one short number: everything the map says without
    the page (this PC's lights, where its fans stand, each mapped PC's map), this PC's build
    and the 3D page's own drawing code. A table whose number differs was made before one of
    them changed. When a map was told, and how old it is, are left out: they change and
    nothing moves."""
    import hashlib
    sys.path.insert(0, str(ROOT / 'tools'))
    import twin
    from orchestratorgb.pc import build

    def still(value):
        if isinstance(value, dict):
            return {key: still(inner) for key, inner in value.items() if key not in ('told at', 'saved', 'age', 'found at')}
        return [still(inner) for inner in value] if isinstance(value, (list, tuple)) else value
    told = hashlib.sha256()
    told.update(json.dumps(still(twin.whole_map()), sort_keys=True, default=str).encode())
    told.update(json.dumps(build.read().build, sort_keys=True, default=str).encode())
    for path in sorted((ROOT / 'orchestratorgb' / 'page').glob('*.js')):
        told.update(path.read_bytes())
    return told.hexdigest()[:16]


def room_moved(table):
    """A line of words where `table` was made before something it is made from changed, else None."""
    try:
        now = room_print()
    except Exception as error:      # what it is made from cannot be read: said, and the table stands
        return f'whether the room table is still true could not be told ({error!r})'
    if table.get('made', {}).get('from') != now:
        return ('the room table was made before something on the desk, a map or the 3D page\'s drawing changed: '
                'python3 tools/theme.py room makes it again')
    return None


def room_table(args):
    """Make the PC's room table of the map as it stands now, and keep it as the PC's own."""
    project()
    from orchestratorgb.themes import room, stage
    done = heavy([sys.executable, str(ROOT / 'tools' / 'twin.py'), 'map'], 'twin')
    if done.returncode != 0:
        print((done.stdout + done.stderr).strip()[-2000:])
        return done.returncode
    page = json.loads(done.stdout).get(room.PAGE)
    if not isinstance(page, dict) or not isinstance(page.get('this'), dict):
        print(f'the map has no "{room.PAGE}" to make the table of: {str(page)[:300]}')
        return 1
    try:
        fans = stage.fan_lights()
    except Exception:           # a PC without the twelve fans' stage
        fans = ()
    table = room.make(page, fans)
    table['made'] = {'from': room_print()}
    where = room.write(table)
    placed = sum(1 for light in table['lights'] if light['at'] is not None)
    by = {}
    for light in table['lights']:
        by[light['pc']] = by.get(light['pc'], 0) + 1
    glass = [screen['name'] if screen['pc'] == 'this' else f"{screen['pc']}'s {screen['name']}" for screen in table['screens']]
    print(f'{where}: the room, {len(table["lights"])} lights ({", ".join(f"{count} of {pc}" for pc, count in by.items())}), '
          f'{placed} with a place, and {len(glass)} screen{"" if len(glass) == 1 else "s"}{": " if glass else ""}{", ".join(glass)}; {room.FRAME}')
    if args.out:
        sys.path.insert(0, str(ROOT / 'tools'))
        import dots
        return dots.main(['--out', str(out_folder(args.out))])
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    commands = parser.add_subparsers(dest='command', required=True)
    make = commands.add_parser('new', help='make a theme\'s folder from the starter')
    make.add_argument('name')
    make.add_argument('--key', required=True, help='its key\'s colour: R,G,B')
    make.add_argument('--place', type=int, default=1000, help='its place among this PC\'s own themes on the deck: lowest first')
    held = commands.add_parser('check', help='hold a theme\'s parts to their rules')
    held.add_argument('name')
    held.add_argument('parts', nargs='*', help=f'of: {", ".join(PARTS)} (all, without one)')
    seen = commands.add_parser('view', help='pictures of one part of a theme')
    seen.add_argument('name')
    seen.add_argument('part', choices=list(PARTS))
    seen.add_argument('--out', required=True, help='a folder outside the project')
    seen.add_argument('--at', default='0,2,4', help='seconds, comma separated')
    seen.add_argument('--views', help='lights: the 3D page\'s views (pc, front, back, desk, keyboard, mouse, second, second-front)')
    where = commands.add_parser('map', help='every light of both PCs with where it is, as the code holds it now')
    where.add_argument('--out', required=True, help='a folder outside the project')
    table = commands.add_parser('room', help='make the PC\'s room table: every light of both PCs and the desk as one list of places')
    table.add_argument('--out', help='a folder outside the project, for a picture of the table as bare points')
    commands.add_parser('list', help='this PC\'s own themes')
    args = parser.parse_args(argv)
    with contextlib.suppress(BrokenPipeError):
        return {'new': new, 'check': check, 'view': view, 'list': listing, 'map': room, 'room': room_table}[args.command](args)


if __name__ == '__main__':
    sys.exit(main())
