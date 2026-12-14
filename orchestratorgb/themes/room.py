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
     "cases":  {"second": {"at": [x, y, z], "turned": degrees}}}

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

The table is a PC's own and is kept on it, never in the project: `room.json` in the PC's
folder of themes (own.root()), made by `python3 tools/theme.py room` and made again
whenever something on the desk has moved. A theme reads it here, in __init__, never while it
paints: slots() gives this PC's lights by where a Scene paints them, place() moves a light
of the other PC's map into the room, lights() is the whole list. Where there is no table
yet, slots() still has the twelve fans (stage.py needs no page), and every other light's
place is None: a theme then falls back to what it would do without places.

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
    return {'version': VERSION, 'frame': FRAME, 'lights': lights, 'cases': cases}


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
    def point(p):
        return type(p) is list and len(p) == 3 and all(type(v) in (int, float) and math.isfinite(v) for v in p)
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
