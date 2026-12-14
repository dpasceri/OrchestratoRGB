"""The room: every light of one desk as a point, in one frame, in one table.

A theme painted by place asks one thing first: where is everything. The answers are the
project's own and are in several places, each right for what it is for: the twelve fans'
lights where the engine stands them (stage.py); every other light of this PC where the 3D
page draws it; the other PC's lights where its map has them, and where the page stands that
PC's case on the desk (tools/twin.py map reads the page for those). make() puts them in one
table, so that whoever designs a theme starts from one list of points and not from five
pieces and a formula:

    {"version": 1,
     "frame":  the frame in words,
     "lights": [{"pc": "this", "device": "fan-1", "index": 0, "slot": "buf", "i": 0, "at": [x, y, z]},
                {"pc": "this", "device": "mousepad", "index": 0, "slot": "pad", "i": 0, "at": [x, y, z],
                 "spots": [[x, y, z], ...]},
                {"pc": "second", "device": "72A1-1", "ring": 0, "index": 0, "at": [x, y, z]}, ...],
     "cases":  {"second": {"at": [x, y, z], "turned": degrees}},
     "screens": [{"pc": "this", "name": "monitor", "shape": "rect", "pixels": [5120, 2160], "grid": [[[x, y, z], ...], ...]},
                 {"pc": "this", "name": "deck", "shape": "rect", "pixels": [720, 1280], "grid": ..., "off": mm,
                  "windows": [{"part": "screen", "box": [0, 0, 720, 384], "grid": ...}, {"part": "key-0", ...}, ...]},
                 {"pc": "second", "name": "cooler", "shape": "round", "pixels": [480, 480], "grid": ...}]}

One frame for everything: millimetres, from the middle of the floor under this PC's case,
+x toward that case's front, +y up, +z toward its glass side, the floor and the desk at
y = 0. It is the 3D page's own frame and the one this PC's build gives its places in
(orchestratorgb/pc/build.py).

A light, as a theme paints it:

    pc      "this" (the PC the table was made on), "second" (the first PC it leads), "own"
            (this PC's own mapped devices, on a PC that has some)
    device  its name: "fan-<channel>", "keyboard", "deck-keys", "deck-rings", "mouse",
            "mousepad", "headset-stand", "light-towers", "case-strip", "ram-0", "ram-1";
            on a mapped PC the device's name on its map
    index   its number within the device (within its ring, on a mapped PC, with `ring`)
    slot,i  on this PC: where a Scene paints it, `frame.<slot>[i]` (engine.Frame; "strip",
            "ram-0" and "ram-1" are the three rows render_case gives)
    at      where it is, [x, y, z]; None for a light the page draws nowhere
    spots   only for a light seen in more than one place (the mouse pad's long edge, a light
            behind several windows of the mouse): every place, and `at` is their middle

A screen is a surface in the same frame, for a picture that is to be one thing with the
lights round it:

    pc      as a light's
    name    "monitor" (the wallpaper's picture), "deck" (the deck's whole glass, the one
            picture its screen and twelve keys are windows onto), "cooler" (the round screen
            on a cooler)
    grid    rows of points, from the picture's top row to its bottom row, each from the left
            to the right of the picture as it shows upright: its four corners for a flat
            one, a point at each step of its curve for a curved one
    shape   "rect", or "round" where only the disc inside the grid's square is seen
    pixels  the picture's own [across, down], or None where nothing says them
    windows only the deck's: each part of the glass that is seen (`part`: "screen", "key-0"
            to "key-11"), the box of the picture it shows ([left, top, right, bottom] in
            pixels) and its own grid where the page draws it. The deck's `grid` is the one
            flat sheet that fits them (the screen's corners and each key's middle: a key's
            picture is drawn up on its cushion and spread over it), and `off` how far, at
            most, one of those is from it, in millimetres

A theme asks screens() for them and each Screen where a point of its picture is: at(u, v)
for one, raster(w, h) for every pixel of a picture, and its middle, right, up, out, size
and radius for a shader that wants the surface as numbers.

The table is a PC's own and is kept on it, never in the project: `room.json` in the PC's
folder of themes (own.root()), made by `python3 tools/theme.py room` and made again
whenever something on the desk has moved. A theme reads it here, in __init__, never while it
paints: slots() gives this PC's lights by where a Scene paints them, place() moves a light
of the other PC's map into the room, lights() is the whole list, screens() the screens.
Where there is no table yet, slots() still has the twelve fans (stage.py needs no page),
every other light's place is None and there are no screens: a theme then falls back to
what it would do without places.

Plain Python. Nothing here opens a device or a page."""
from functools import lru_cache
import json
import math
from pathlib import Path

from . import own

FILE = 'room.json'
VERSION = 1
FRAME = ("millimetres, one frame for everything: from the middle of the floor under this PC's case, +x toward that "
         "case's front, +y up, +z toward its glass side; the floor and the desk are at y = 0")
PAGE = 'lights as the 3D page draws them'       # the part of the map (tools/twin.py map) the table is made of
# where a Scene paints each of this PC's lights the page draws (engine.Frame; the last three are render_case's rows)
SLOTS = {'keyboard': 'kb', 'deck-keys': 'deck_keys', 'deck-rings': 'rings', 'mouse': 'mouse', 'mousepad': 'pad',
         'headset-stand': 'stand', 'light-towers': 'towers', 'case-strip': 'strip', 'ram-0': 'ram-0', 'ram-1': 'ram-1'}


def _tenth(value):
    return round(float(value), 1) + 0.0


def middle(spots):
    """The middle of a light's spots, or None for a light with none."""
    if not spots:
        return None
    return [_tenth(sum(spot[k] for spot in spots) / len(spots)) for k in range(3)]


def _points(grid):
    return [[[_tenth(v) for v in point] for point in row] for row in grid]


def _solved(rows, right):
    """x of rows . x = right, three equations (Gauss, the largest pivot first); None where
    they do not say one answer."""
    m = [list(row) + [value] for row, value in zip(rows, right)]
    for k in range(3):
        best = max(range(k, 3), key=lambda r: abs(m[r][k]))
        if abs(m[best][k]) < 1e-9:
            return None
        m[k], m[best] = m[best], m[k]
        for r in range(3):
            if r != k:
                by = m[r][k] / m[k][k]
                m[r] = [a - by * b for a, b in zip(m[r], m[k])]
    return [m[k][3] / m[k][k] for k in range(3)]


def deck_glass(drawn, boxes, size):
    """The deck's whole glass as one screen, from its parts as the page draws them (`drawn`:
    {"deck-screen": {grid ...}, "deck-key-0": ..., ...}), the box each shows of the one
    picture (`boxes`: {"screen": (left, top, right, bottom), "key-0": ...}, in pixels) and
    that picture's `size` (across, down). The glass is one flat panel under its keys. The
    screen is drawn on it, so its four corners are the sheet's own. A key's picture is
    drawn up on its cushion and spread over it (the cap is a lens over a smaller window),
    so of a key only the middle says where its window is. The sheet is the flat one that
    fits those points best (least squares), with how far the worst of them is from it.
    None where the parts do not say a sheet."""
    w, h = size
    windows, px, mm = [], [], []
    for part, box in boxes.items():
        one = drawn.get(f'deck-{part}')
        if one is None:
            continue
        grid = _points(one['grid'])
        windows.append({'part': part, 'box': [int(v) for v in box], 'grid': grid})
        left, top, right, bottom = box
        corners = (grid[0][0], grid[0][-1], grid[-1][0], grid[-1][-1])
        if part == 'screen':
            fitted = zip(((left, top), (right, top), (left, bottom), (right, bottom)), corners)
        else:
            fitted = [(((left + right) / 2.0, (top + bottom) / 2.0), [sum(c[k] for c in corners) / 4.0 for k in range(3)])]
        for (x, y), point in fitted:
            px.append((x / w, y / h, 1.0))              # (as shares of the picture, so the sums stay near one)
            mm.append(point)
    # each of x, y, z as a + b u + c v over the points: the three sums' equations, solved for each
    sums = [[sum(p[i] * p[j] for p in px) for j in range(3)] for i in range(3)]
    sheet = [_solved(sums, [sum(p[i] * point[k] for p, point in zip(px, mm)) for i in range(3)]) for k in range(3)]
    if not windows or None in sheet:
        return None

    def at(u, v):
        return [sheet[k][0] * u + sheet[k][1] * v + sheet[k][2] for k in range(3)]
    off = max(math.dist(at(p[0], p[1]), point) for p, point in zip(px, mm))
    return {'pc': 'this', 'name': 'deck', 'shape': 'rect', 'pixels': [int(w), int(h)],
            'grid': _points([[at(0, 0), at(1, 0)], [at(0, 1), at(1, 1)]]), 'off': round(off, 1), 'windows': windows}


def _screens(drawn):
    """The table's screens, from the map's `screens` (tools/twin.py, SCREENS)."""
    def plain(pc, name, one):
        return {'pc': pc, 'name': name, 'shape': 'round' if one['round'] else 'rect', 'pixels': one['pixels'], 'grid': _points(one['grid'])}
    this = (drawn or {}).get('this') or {}
    out = [plain('this', name, one) for name, one in this.items() if not name.startswith('deck-')]      # (the monitor's; any the page says)
    if any(name.startswith('deck-') for name in this):
        from ..devices.deck import panel        # the deck's one picture: its size and each window's box of it
        boxes = {'screen': panel.SCREEN, **{f'key-{key}': panel.key_box(key) for key in range(12)}}
        deck = deck_glass(this, boxes, (panel.W, panel.H))
        if deck is not None:
            out.append(deck)
    out += [plain('second', name, one) for name, one in ((drawn or {}).get('second') or {}).items()]
    return out


def make(page, fans):
    """The table, from `page` (the map's part PAGE, as tools/twin.py map prints it) and
    `fans` (stage.fan_lights(): the twelve fans' lights, or () on a PC without them)."""
    lights = [{'pc': 'this', 'device': f'fan-{light.fan}', 'index': light.index, 'slot': 'buf', 'i': light.i,
               'at': [_tenth(v) for v in light.at]} for light in fans]
    for device, singles in page.get('this', {}).items():
        for index, spots in enumerate(singles):
            light = {'pc': 'this', 'device': device, 'index': index, 'slot': SLOTS.get(device), 'i': index, 'at': middle(spots)}
            if len(spots) > 1:
                light['spots'] = [[_tenth(v) for v in spot] for spot in spots]
            lights.append(light)
    cases = {}
    mapped = [('own', page.get('own'))] + [('second' if n == 0 else f'slave-{n + 1}', slave)
                                           for n, slave in enumerate(page.get('slaves') or ())]
    for pc, stood in mapped:
        if not stood:
            continue
        cases[pc] = {'at': [_tenth(v) for v in stood['case']['at']], 'turned': float(stood['case']['turned'])}
        for device, drawn in stood['devices'].items():
            for ring, points in enumerate(drawn['rings']):
                for index, point in enumerate(points):
                    lights.append({'pc': pc, 'device': device, 'ring': ring, 'index': index, 'at': [_tenth(v) for v in point]})
    return {'version': VERSION, 'frame': FRAME, 'lights': lights, 'cases': cases, 'screens': _screens(page.get('screens'))}


def path(folder=None):
    """Where a PC's table is kept: room.json in its folder of themes."""
    return Path(own.root(folder)) / FILE


def write(table, folder=None):
    """Keep `table` as this PC's own (path()). The file is written whole, then moved into place."""
    where = path(folder)
    where.parent.mkdir(parents=True, exist_ok=True)
    fresh = where.with_name(where.name + '.new')
    fresh.write_text(json.dumps(table, separators=(',', ':')) + '\n')
    fresh.replace(where)
    _read.cache_clear()
    return where


def sound(table):
    """What is wrong with `table` in a few words, or None: a table read from a file is held
    to its shape before anything paints by it."""
    def point(p):         # (a number within ten kilometres: never one a float cannot hold, a NaN or an endless one)
        return type(p) is list and len(p) == 3 and all(type(v) in (int, float) and -1e7 < v < 1e7 for v in p)
    if type(table) is not dict or table.get('version') != VERSION:
        return f'it is not a room table of version {VERSION}'
    if type(table.get('lights')) is not list or type(table.get('cases')) is not dict:
        return 'it has no list of lights or no cases'
    for light in table['lights']:
        if (type(light) is not dict or type(light.get('pc')) is not str or type(light.get('device')) is not str
                or type(light.get('index')) is not int or not (light.get('at') is None or point(light['at']))
                or not all(point(spot) for spot in light.get('spots', ()))):
            return f'a light is not one: {str(light)[:80]}'
    for pc, case in table['cases'].items():
        if type(case) is not dict or not point(case.get('at')) or type(case.get('turned')) not in (int, float):
            return f"the case of {pc} has no place"

    def grid(rows):
        return (type(rows) is list and len(rows) >= 2 and all(type(row) is list and len(row) >= 2 and all(point(p) for p in row) for row in rows)
                and len({len(row) for row in rows}) == 1)

    def size(pixels):
        return pixels is None or (type(pixels) is list and len(pixels) == 2 and all(type(n) is int and n > 0 for n in pixels))
    if type(table.get('screens', [])) is not list:              # (a table made before the screens were in it has none)
        return 'its screens are not a list'
    for screen in table.get('screens', ()):
        if (type(screen) is not dict or type(screen.get('pc')) is not str or type(screen.get('name')) is not str
                or screen.get('shape') not in ('rect', 'round') or not size(screen.get('pixels')) or not grid(screen.get('grid'))
                or type(screen.get('windows', [])) is not list):
            return f'a screen is not one: {str(screen)[:80]}'
        for window in screen.get('windows', ()):
            box = window.get('box') if type(window) is dict else None
            if (type(box) is not list or len(box) != 4 or not all(type(n) is int for n in box) or not (box[0] < box[2] and box[1] < box[3])
                    or type(window.get('part')) is not str or not grid(window.get('grid'))):
                return f"a window of the screen {screen['name']} is not one: {str(window)[:80]}"
    return None


@lru_cache(maxsize=4)
def _read(where, stamp):
    try:
        table = json.loads(Path(where).read_text())
    except (OSError, ValueError):
        return None
    return None if sound(table) else table


def read(folder=None):
    """This PC's table, or None where it has none (or the file is not a table). Read once for
    each time the file changes."""
    where = path(folder)
    try:
        seen = where.stat()
    except OSError:
        return None
    return _read(str(where), (seen.st_mtime_ns, seen.st_size))


def lights(table=None, pc=None):
    """Every light of the table (this PC's own table where none is given), or those of one
    PC, as the table has them; () where there is no table."""
    table = read() if table is None else table
    if table is None:
        return ()
    return tuple(light for light in table['lights'] if pc is None or light['pc'] == pc)


def _unit(vector):
    length = math.sqrt(sum(v * v for v in vector)) or 1.0
    return tuple(v / length for v in vector)


class Screen:
    """One screen of the table, for whoever draws its picture by where the picture is.

    name, pc, shape ("rect" or "round"), pixels ((across, down) or None) are the table's.
    grid is its points, rows of (x, y, z). A point of the picture is named by (u, v): u
    from 0 at its left edge to 1 at its right, v from 0 at its top to 1 at its bottom, as
    the picture shows upright. windows, for the deck's glass: {part: Screen} of each part
    that is seen, each with `box`, the pixels of the whole picture it shows ((left, top,
    right, bottom)); empty for any other screen, and `box` is then None."""

    def __init__(self, entry, box=None):
        self.name, self.pc, self.shape = entry.get('name', entry.get('part')), entry.get('pc'), entry.get('shape', 'rect')
        self.pixels = None if entry.get('pixels') is None else tuple(entry['pixels'])
        self.grid = tuple(tuple(tuple(float(v) for v in point) for point in row) for row in entry['grid'])
        self.box = None if box is None else tuple(box)
        # (a window is a part of a screen and has no parts of its own)
        self.windows = {} if box is not None else {window['part']: Screen({**window, 'pc': self.pc}, window['box'])
                                                   for window in entry.get('windows', ())}

    def at(self, u, v):
        """Where the picture's point (u, v) is in the room: (x, y, z). Between the grid's
        points the surface is taken straight; past an edge it goes on straight."""
        grid = self.grid
        x, y = u * (len(grid[0]) - 1), v * (len(grid) - 1)
        i, j = min(max(int(math.floor(x)), 0), len(grid[0]) - 2), min(max(int(math.floor(y)), 0), len(grid) - 2)
        fx, fy = x - i, y - j
        a, b, c, d = grid[j][i], grid[j][i + 1], grid[j + 1][i], grid[j + 1][i + 1]
        return tuple((a[k] * (1 - fx) + b[k] * fx) * (1 - fy) + (c[k] * (1 - fx) + d[k] * fx) * fy for k in range(3))

    def raster(self, w, h):
        """Where each pixel of a w x h picture of the whole screen is: h rows of w points, the
        middle of each pixel, row by row from the top. Made once, where a picture is set up:
        it is a point for every pixel."""
        return [[self.at((x + 0.5) / w, (y + 0.5) / h) for x in range(w)] for y in range(h)]

    @property
    def size(self):
        """(across, down) in millimetres, along the surface: the mean length of its rows and of
        its columns."""
        grid = self.grid
        across = sum(math.dist(row[i], row[i + 1]) for row in grid for i in range(len(row) - 1)) / len(grid)
        down = sum(math.dist(grid[j][i], grid[j + 1][i]) for j in range(len(grid) - 1) for i in range(len(grid[0]))) / len(grid[0])
        return across, down

    @property
    def middle(self):
        """The middle of the picture, in the room."""
        return self.at(0.5, 0.5)

    @property
    def right(self):
        """The way the picture's right is, at its middle: a vector of length one."""
        a, b = self.at(0.0, 0.5), self.at(1.0, 0.5)
        return _unit([q - p for p, q in zip(a, b)])

    @property
    def up(self):
        """The way the picture's top is, at its middle, square to `right`: length one."""
        right, a, b = self.right, self.at(0.5, 1.0), self.at(0.5, 0.0)
        up = [q - p for p, q in zip(a, b)]
        along = sum(p * q for p, q in zip(up, right))
        return _unit([p - along * q for p, q in zip(up, right)])

    @property
    def out(self):
        """The way the picture faces, toward whoever looks at it, at its middle: length one."""
        r, u = self.right, self.up
        return r[1] * u[2] - r[2] * u[1], r[2] * u[0] - r[0] * u[2], r[0] * u[1] - r[1] * u[0]

    @property
    def radius(self):
        """How it is curved from side to side: the radius, in millimetres, of the round through
        the two ends and a middle point of its top row (the monitor's bends toward whoever
        looks at it); 0.0 for a flat one, and for one whose bow is under a quarter of a
        millimetre, which the table's tenths cannot tell from flat."""
        row = self.grid[0]
        a, b, c = row[0], row[len(row) // 2], row[-1]
        ab, bc, ca = math.dist(a, b), math.dist(b, c), math.dist(c, a)
        if len(row) < 3 or ca == 0.0:
            return 0.0
        half = (ab + bc + ca) / 2.0
        area = math.sqrt(max(0.0, half * (half - ab) * (half - bc) * (half - ca)))        # of the three points' triangle
        bow = 2.0 * area / ca                                                             # the middle point's way off the ends' line
        return 0.0 if bow < 0.25 else ab * bc * ca / (4.0 * area)


def screens(table=None, pc='this'):
    """{name: Screen} of one PC's screens ("this" where none is named): empty where there is
    no table, or it was made before the screens were in it."""
    table = read() if table is None else table
    if table is None:
        return {}
    return {entry['name']: Screen(entry) for entry in table.get('screens', ()) if entry['pc'] == pc}


def slots(table=None, fans=None):
    """{slot: (a place or None for each light, in the order a Scene paints them)} for this
    PC's lights: `buf` the twelve fans' (always there on a PC that has them: stage.py), and
    each slot of SLOTS the table has. A place is (x, y, z) in the room's frame. `fans`:
    stage.fan_lights() where the caller has it already."""
    table = read() if table is None else table
    if fans is None:
        from . import stage
        try:
            fans = stage.fan_lights()
        except Exception:               # a PC without the twelve fans' stage
            fans = ()
    out = {'buf': tuple(tuple(light.at) for light in fans)} if fans else {}
    by = {}
    for light in lights(table, 'this') if table is not None else ():
        if light.get('slot') and light['slot'] != 'buf':
            by.setdefault(light['slot'], {})[light['i']] = None if light['at'] is None else tuple(light['at'])
    for slot, places in by.items():
        out[slot] = tuple(places.get(i) for i in range(max(places) + 1))
    return out


def place(at, pc='second', table=None):
    """A light of a mapped PC, `at` in that PC's own case's millimetres (rig.Light.at), in
    the room's frame: where the table stands that PC's case. None for a light with no
    place, and where the table does not have that PC."""
    table = read() if table is None else table
    if at is None or table is None or pc not in table['cases']:
        return None
    case = table['cases'][pc]
    turn = math.radians(case['turned'])
    c, s = math.cos(turn), math.sin(turn)
    x, y, z = at
    ox, oy, oz = case['at']
    return ox + x * c + z * s, oy + y, oz - x * s + z * c
