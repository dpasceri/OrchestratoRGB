"""This machine's own devices and where each sits: its map.

docs/MULTI_MACHINE.md, "The map": one entry for each device, in the config file of the
machine that has it; the themes and the 3D view both read those entries; the file is
never in git, and a lost map can be made again in a sitting.

    python3 -m orchestratorgb.map.machine show                      this machine's case and its entries
    python3 -m orchestratorgb.map.machine places                    the places its kind of case has
    python3 -m orchestratorgb.map.machine cases                     the kinds of case known here, and what each is
    python3 -m orchestratorgb.map.machine case 7000d                say which kind of case it is
    python3 -m orchestratorgb.map.machine case plain                ... a case nobody has drawn: the plain one
    python3 -m orchestratorgb.map.machine set AB12-3 front-2 out 90 where one device sits
    python3 -m orchestratorgb.map.machine set AB12-7 top-1 in 0 inner   ... the inner of two in one place
    python3 -m orchestratorgb.map.machine forget AB12-3             take a device's entry away
    python3 -m orchestratorgb.map.machine air AB12-3 intake         which way a fan blows, as its owner says (or exhaust, or none)
    python3 -m orchestratorgb.map.machine test all                  tell them all apart (ten minutes)
    python3 -m orchestratorgb.map.machine test one AB12-3           light this one
    python3 -m orchestratorgb.map.machine test split                every device: one white light, a short tail
    python3 -m orchestratorgb.map.machine test split AB12-3         ... this one only, the rest dark
    python3 -m orchestratorgb.map.machine test off                  back to what it showed

A device's name is four letters for what it is plugged into, a dash, and its number there:
AB12-3. However it is plugged in, it is a device of the map like any other:

    on a hub        the first four letters of the hub's serial number and its channel on
                    that hub (name()). Four letters tell this machine's hubs apart and say
                    nothing of use to anyone else; a whole serial number is never written
                    here
    on a plug       a fan chained on a plug of the board's light chip: the plug's four
                    letters and its number along the chain, 1 the one nearest the plug
                    (8297-1; plug_fans.py)
    a card          a graphics card's lights, which are on no hub: the four letters of the
                    card's own device id and 1 (7550-1; cardlights.MAP_ROW)

An entry says where the device sits, and nothing about what kind it is (kinds.py):

    place    one of its case's places (kinds.CASES): front-2, top-1, cpu. In the plain
             case (for one nobody has drawn) a place is the right side and the right turn
             in its row, not the real millimetres: kinds.py says what that is good for.
    facing   out or in: whether its lit face looks out of the case or into it
    turn     where its first light is, in degrees clockwise from "up" seen from the lit
             face (0 to 359). Up is the case's up; for a fan that lies flat, the front.
             (Its first light: the first of its first ring. A ring on its other face
             runs the other way round from a place of its own: kinds.ring_turns.)
    layer    outer or inner. A place can hold two fans with a radiator between them: the
             outer one is against the case's panel, the inner one a fan and a radiator
             further in (kinds.STACK). A fan alone in its place is the outer.

    air      for a fan, when its owner has said it: intake (it blows into the case) or
             exhaust. Their word and nothing else: it is never worked out from the lights
             (a QX's two faces look alike, and a reverse-blade fan pushes the other
             way), and no light's place is worked out from it.

Nothing here is ever a guess that looks like a fact: an entry is written only by set, by
whoever saw the lights (AGENTS.md: where a light is, is known only when a person has
seen it). A device without an entry has no place, and lights() says so.

The test pictures are how a person sees which is which (picture): "one" lights one device
and leaves the rest dark; "all" gives every device a colour of its own, with its first
light white and its second dim white, so one photograph of a side says which device is
where and how each is turned. On many fans "all" is too confusing to read, so "split"
shows how a device is turned and nothing else: on its outer ring one white light at the
bottom and a short green tail beside it, and every other light dark (on the cooler the
white light and its tail meet half way up the side: kinds.mark). The picture is drawn
from where the map says each light is (split_colour): when a device's entry is right,
its white light is at the bottom and its tail on the side every device's is (frame), and
a person turns the entry, and so the real lights, until that is what they see. The tail
is what says which way round the device is: a single light looks the same in a mirror,
and with the entry's facing wrong the tail is on the other side of the white light. So
the facing's button leaves the white light where it is and moves the tail across.
A test is an order kept in a small file beside the map, which whatever lights the devices
looks at (order): it ends by itself when its time is up.

A master maps a slave over the beat's line (docs/MULTI_MACHINE.md, "The map over the
line"): Mapper is the slave's side of that, what the line's listener is handed
(beatlink.Listener). It takes the four things a master may say (ask, test, entry,
forget), each already checked as a line (beat.py) and checked again here for what it
means, and tells the slave's whole map back.

Pure but for the two files: no network, no device.
"""
import colorsys
import json
import math
import os
import re
import threading
import time
from pathlib import Path

from . import kinds
from ..link import pair

NAME = re.compile(r'[0-9A-F]{4}-[0-9]{1,2}', re.ASCII)
FACINGS = ('out', 'in')
LAYERS = ('outer', 'inner')
AIRS = ('intake', 'exhaust')
TEST_MINUTES = 10           # how long a test stands when nobody says
TEST_MOST = 60              # ... and the longest that can be asked for
PICTURES = ('all', 'one', 'split')
SPLIT_START = (255, 255, 255)               # "split": the one light at the bottom white, at full ...
SPLIT_TAIL = (0, 110, 0)                    # ... the few beside it on the place's side green: which way round it is
DARK = (0, 0, 0)                            # ... and every other light
DIM = 0.4                   # "all" shows its colours at two fifths: sixteen devices lit at once


class Wrong(ValueError):
    """A map or an order that cannot be used; str() says why."""


# On Windows a file cannot be replaced or taken away at the instant another program has it
# open, and whatever lights the devices reads the order once a second. So both are tried again
# for up to a second before the refusal is passed on. Elsewhere the first try is never
# refused.
BUSY_TRIES, BUSY_WAIT = 20, 0.05


def _when_free(act, sleep=time.sleep):
    for left in range(BUSY_TRIES, -1, -1):
        try:
            return act()
        except PermissionError:
            if not left:
                raise
            sleep(BUSY_WAIT)


def name(serial, channel):
    """The name here of a device on a hub: the first four letters of its hub's serial, and its
    channel (the top of this file has every source's)."""
    return f'{str(serial)[:4].upper()}-{int(channel)}'


def map_file(folder=None):
    return Path(folder or pair.state_dir()) / 'devices.json'


def order_file(folder=None):
    return Path(folder or pair.state_dir()) / 'devices-test.json'


def _entry(case, device, entry):
    if type(device) is not str or not NAME.fullmatch(device):
        raise Wrong(f'{device!r} is not a device (four letters for what it is plugged into, a dash, its number there: AB12-3)')
    if type(entry) is not dict or set(entry) - {'air'} != {'place', 'facing', 'turn', 'layer'}:
        raise Wrong(f'{device}: an entry is a place, a facing, a turn and a layer')
    if 'air' in entry and entry['air'] not in AIRS:
        raise Wrong(f'{device}: which way it blows is intake or exhaust')
    if case is None:
        raise Wrong('say which kind of case this machine has first: python3 -m orchestratorgb.map.machine case NAME')
    if entry['place'] not in kinds.CASES[case]:
        raise Wrong(f"{device}: {entry['place']!r} is not a place of the {case} (python3 -m orchestratorgb.map.machine places)")
    if entry['facing'] not in FACINGS:
        raise Wrong(f'{device}: facing is out or in')
    if type(entry['turn']) is not int or not 0 <= entry['turn'] <= 359:
        raise Wrong(f'{device}: turn is a whole number of degrees, 0 to 359')
    if entry['layer'] not in LAYERS:
        raise Wrong(f'{device}: layer is outer or inner')
    if entry['layer'] == 'inner' and entry['place'] in ('cpu', 'cpu-cap'):
        raise Wrong(f"{device}: the cooler's head has no inner place")
    # (which way it blows is in an entry only once someone has said it)
    return {'place': entry['place'], 'facing': entry['facing'], 'turn': entry['turn'], 'layer': entry['layer'],
            **({'air': entry['air']} if 'air' in entry else {})}


def read(folder=None):
    """This machine's map: {'case': a kind of case or None, 'devices': {name: entry}}.
    Empty when there is no file yet; Wrong for a file that is not a map."""
    try:
        held = json.loads(map_file(folder).read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {'case': None, 'devices': {}}
    except (OSError, ValueError):
        raise Wrong(f'{map_file(folder)} cannot be read as a map') from None
    if type(held) is not dict or set(held) != {'case', 'devices'} or type(held['devices']) is not dict:
        raise Wrong(f'{map_file(folder)} is not a map')
    case = held['case']
    if case is not None and case not in kinds.CASES:
        raise Wrong(f'{map_file(folder)}: {case!r} is not a kind of case known here')
    if len(held['devices']) > 64:
        raise Wrong(f'{map_file(folder)}: more than 64 devices')
    return {'case': case, 'devices': {device: _entry(case, device, entry) for device, entry in held['devices'].items()}}


def write(held, folder=None):
    path = map_file(folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_name(path.name + '.new')
    new.write_text(json.dumps(held, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    _when_free(lambda: os.replace(new, path))


def set_case(case, folder=None):
    """Say which kind of case this machine has. Entries for places it does not have go."""
    if case not in kinds.CASES:
        raise Wrong(f'{case!r} is not a kind of case known here: {", ".join(sorted(kinds.CASES))} '
                    '(plain is for a case nobody has drawn; python3 -m orchestratorgb.map.machine cases says what each is)')
    held = read(folder)
    kept = {device: entry for device, entry in held['devices'].items() if entry['place'] in kinds.CASES[case]}
    write({'case': case, 'devices': kept}, folder)
    return sorted(set(held['devices']) - set(kept))


def put(device, place, facing, turn, layer='outer', folder=None):
    """Write where one device sits, as someone saw it. A place holds one outer device and
    one inner one, and no more. What was said of which way it blows stays as it was."""
    held = read(folder)
    said = held['devices'].get(device, {}).get('air') if type(device) is str else None
    entry = _entry(held['case'], device, {'place': place, 'facing': facing, 'turn': turn, 'layer': layer, **({'air': said} if said else {})})
    for other, theirs in held['devices'].items():
        if other != device and theirs['place'] == place and theirs['layer'] == layer:
            raise Wrong(f'{other} is the {layer} one in {place} already: move or forget that one first')
    held['devices'][device] = entry
    write(held, folder)


def say_air(device, air, folder=None):
    """Write which way a device blows, as its owner says: 'intake' or 'exhaust', or ''
    to take the word back. For a device that has an entry."""
    if air not in ('', *AIRS):
        raise Wrong('which way it blows is intake or exhaust (or none, to take it back)')
    held = read(folder)
    if device not in held['devices']:
        raise Wrong(f'{device} has no entry: say where it sits first')
    held['devices'][device].pop('air', None)
    if air:
        held['devices'][device]['air'] = air
    write(held, folder)


def forget(device, folder=None):
    held = read(folder)
    if held['devices'].pop(device, None) is None:
        raise Wrong(f'{device} has no entry')
    write(held, folder)


# Where every light is --------------------------------------------------------------------

def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def frame(out):
    """A place's own up and side, from the way out of the case there: (up, side).
    Up is the case's up, and the front for a place that lies flat (the top's fans).
    Side is the glass side, and the front for a place that lies against the glass or
    the tray. A device's turn is counted from up, and the "split" picture lights the
    half of a ring that is on the side."""
    up = (0.0, 1.0, 0.0) if abs(out[1]) < 0.9 else (1.0, 0.0, 0.0)
    side = (0.0, 0.0, 1.0) if abs(out[2]) < 0.9 else (1.0, 0.0, 0.0)
    return up, side


def runs(out, facing):
    """1 when a device's lights run clockwise for someone who has the place's up above
    and its side on their right (frame), -1 when they run the other way for them: its
    lit face looks at them, or away."""
    up, side = frame(out)
    lit = out if facing == 'out' else tuple(-n for n in out)
    toward = _cross(side, up)               # from the place to that someone
    return 1 if sum(lit[k] * toward[k] for k in range(3)) > 0 else -1


def lights(found, held):
    """Where every light of a row of devices is, in the case's millimeters: for each light
    (device, ring, the light's number in its ring, (x, y, z) or None). `found`: the row,
    as (device, kind, how many lights) in the order they are lit in; `held`: this machine's map
    (read). A device with no entry, or of a kind whose rings are not known here, has its
    lights in the row and None for where they are."""
    row = []
    for device, kind, count in found:
        entry = held['devices'].get(device)
        shape = kinds.rings(kind, count)
        if entry is None or kind not in kinds.KINDS:
            row.extend((device, r, i, None) for r, ring in enumerate(shape) for i in range(ring.count))
            continue
        middle, out = kinds.CASES[held['case']][entry['place']]
        if entry['layer'] == 'inner':
            middle = tuple(middle[k] - kinds.STACK * out[k] for k in range(3))
        lit = out if entry['facing'] == 'out' else tuple(-n for n in out)       # the way the lit face looks
        up = frame(out)[0]                  # a fan that lies flat: the front is up
        right = _cross(up, lit)             # to the right of someone who looks at the lit face
        for r, (ring, (first, round_)) in enumerate(zip(shape, kinds.ring_turns(kind, count, entry['turn']))):
            for i in range(ring.count):
                angle = math.radians(first + round_ * 360.0 * i / ring.count)
                c, s = ring.radius * math.cos(angle), ring.radius * math.sin(angle)
                row.append((device, r, i, tuple(round(middle[k] + c * up[k] + s * right[k], 3) for k in range(3))))
    return row


# The test pictures -----------------------------------------------------------------------

def colour_of(device, everyone):
    """A device's own colour in the "all" picture: the colours go round once over every
    device of the machine, in the order of their names."""
    everyone = sorted(everyone, key=lambda other: (other[:4], int(other[5:])))
    hue = everyone.index(device) / len(everyone)
    return tuple(int(255 * part + 0.5) for part in colorsys.hsv_to_rgb(hue, 1.0, 1.0))


def tail(count):
    """How many lights of a ring of `count` the "split" picture's tail is: two, and more
    on a ring of many lights, so that it is about a sixth of the way round."""
    return max(2, count // 6)


def split_colour(i, count, turn=0, way=1, round_=1, mark=kinds.BOTTOM, meet=False):
    """The colour of light `i` of a lit ring of `count` in the "split" picture, as it is
    sent. `turn`: where the ring's own first light is, in degrees clockwise from up seen
    from the device's lit face, and `round_`: 1 when the ring runs clockwise from there
    seen from the lit face, -1 when the other way (both from kinds.ring_turns: a ring on
    a fan's other face mirrors the one on its lit face). `way`: which way the device's
    lit face looks for someone who has the place's side on their right (runs). For that
    someone the light is `way * (turn + round_ * 360 * i / count)` degrees clockwise
    from up, and the picture is: the light at the mark white (`mark` degrees clockwise
    from up: straight down for a fan, kinds.mark; or the first light from there back
    toward the top); the next tail(count) lights before it green; every other light
    dark. With `meet` (the cooler) the white light is the first one past the mark and
    the tail ends at the mark, so that the two meet there: green above, white below,
    half way up its side. So one light of a ring is white, wherever the turn puts it,
    and both faces' rings of a fan show the same.

    A device with no entry is drawn as if it were screwed on upright with its lit face
    seen (kinds.first_turn, way 1). Whole numbers only: a light that is exactly on the
    line must not fall to either side by a rounding."""
    at = (way * (turn * count + round_ * 360 * i)) % (360 * count)       # its angle, in 1/count degrees
    before = (mark * count + (360 if meet else 0) - at) % (360 * count)     # how far it is before the mark (or the light past it), going round from the top by the side
    if before < 360:
        return SPLIT_START
    return SPLIT_TAIL if before < 360 * (1 + tail(count)) else DARK


def split_rings(kind, count, turn, way):
    """A device's "split" picture, ring by ring: a list of its lights' colours for each
    of its rings (kinds.rings). Its outer rings are lit (kinds.lit_rings, each by
    split_colour from its own first light: kinds.ring_turns), its others dark. What is
    sent (picture) and what the mapper's page is told (fan_map.drawn_map) are both this."""
    shape = kinds.rings(kind, count)
    return [[split_colour(i, ring.count, first, way, round_, *kinds.mark(kind)) if lit else DARK for i in range(ring.count)]
            for ring, (first, round_), lit in zip(shape, kinds.ring_turns(kind, count, turn), kinds.lit_rings(kind, count))]


def step(kind, count):
    """How far a device is turned to move its "split" picture by one light: the degrees
    between two lights of its first ring, exactly. A whole number where its lights divide
    360 (every kind with rings of its own: 30, 45, 18, 15); not where they do not (a plain
    fan of sixteen lights: 22.5), and a turn is then rounded only as it is written
    (turned), so that a whole round comes back to where it began."""
    shape = kinds.rings(kind, count)
    if not shape:
        return 30
    exact = 360 / shape[0].count
    return int(exact) if exact.is_integer() else exact


def turned(turn, upright, step, grows, way=1):
    """The turn one light on from `turn` (`grows`: 1 or -1), counted in steps of `step`
    (step()) from the kind's upright turn `upright`, so that a whole round of presses
    comes back to where it began whatever the count of lights. A light's place is rounded
    to whole degrees only as the turn is written, and toward the side that keeps the
    "split" picture moving by one light a press: down where the lit face looks the
    place's way for someone with its side on their right (`way` 1, runs), up where it
    looks the other (-1). A turn off that row of lights (set by hand, or by an older
    page) comes onto it at the first press. The mapper's page turns a device by the same
    rule (machine-map.js, turned)."""
    lights = (turn - upright) / step
    near = round(lights)
    if abs(upright + near * step - turn) < 1:
        on = near + grows
    else:
        on = math.floor(lights) + 1 if grows > 0 else math.ceil(lights) - 1
    exact = upright + on * step
    return (math.floor(exact + 1e-9) if way >= 0 else math.ceil(exact - 1e-9)) % 360


def picture(order, row, everyone):
    """One row of lights for a test, as bytes, three a light: a hub's, the chain on a plug's,
    a card's. `order`: the test (see order()). `row`: that row's devices as (device, how many
    lights) or (device, how many lights, kind), in its order. `everyone`: the names of all
    the machine's lit devices, so "all" gives each a colour no other has.

    "split" lights a device's outer ring (split_rings), by where the order says the
    device sits (`sits`, from the map: its turn and which way its lit face looks); a
    device the order says nothing of is lit as one screwed on upright with its lit face
    seen (kinds.first_turn). The kind is the row's when it says it, else the one its
    count of lights tells (kinds.by_count). With a device named, only that one is lit."""
    told = {device: (turn, way) for device, turn, way in order.get('sits') or ()}
    out = bytearray()
    for device, count, *kind in row:
        if order['picture'] == 'one':
            out += bytes(order['colour'] if device == order['device'] else (0, 0, 0)) * count
            continue
        if order['picture'] == 'split':
            if order['device'] not in (None, device):
                out += bytes(3 * count)
                continue
            key = kind[0] if kind else kinds.by_count(count)
            if sum(ring.count for ring in kinds.rings(key, count)) != count:        # a kind that does not hold this many: one ring
                key = 'other'
            turn, way = told.get(device, (kinds.first_turn(key), 1))
            for ring in split_rings(key, count, turn, way):
                out += b''.join(bytes(colour) for colour in ring)
            continue
        r, g, b = colour_of(device, everyone)
        body = bytes((int(r * DIM), int(g * DIM), int(b * DIM)))
        for i in range(count):
            out += b'\xff\xff\xff' if i == 0 else b'\x60\x60\x60' if i == 1 else body
    return bytes(out)


def start_test(what, device=None, colour=(255, 255, 255), minutes=TEST_MINUTES, folder=None, wall=time.time):
    """Order a test picture, for `minutes`: 'all', 'one' with the device to light, or
    'split' with or without a device."""
    if what not in PICTURES:
        raise Wrong('a test is all, one, split or off')
    if what == 'all':
        device = None
    if (what == 'one' or device is not None) and (type(device) is not str or not NAME.fullmatch(device)):
        raise Wrong('light which one? (four letters for what it is plugged into, a dash, its number there: AB12-3)')
    if type(minutes) not in (int, float) or not 0 < minutes <= TEST_MOST:
        raise Wrong(f'a test stands for up to {TEST_MOST} minutes')
    colour = tuple(colour)
    if len(colour) != 3 or any(type(part) is not int or not 0 <= part <= 255 for part in colour):
        raise Wrong('a colour is three whole numbers from 0 to 255')
    path = order_file(folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_name(path.name + '.new')
    new.write_text(json.dumps({'picture': what, 'device': device, 'colour': list(colour),
                               'until': wall() + 60 * minutes}) + '\n', encoding='utf-8')
    _when_free(lambda: os.replace(new, path))


def end_test(folder=None):
    try:
        _when_free(order_file(folder).unlink)
    except FileNotFoundError:
        pass


def sits(device=None, folder=None, sleep=time.sleep):
    """What the "split" picture needs of the map: for each device that has an entry (or
    for `device` alone) its name, its turn and which way its lights run (runs), as a
    tuple in the order of the names; () when no device has one. A map that cannot be
    read at this instant (Windows, while it is being replaced) is read once more a
    moment later; one that cannot be read at all says nothing, and every device is then
    lit from its first light on."""
    for last in (False, True):
        try:
            held = read(folder)
            break
        except Wrong:
            if last:
                return ()
            sleep(BUSY_WAIT)
    if held['case'] is None:
        return ()
    places = kinds.CASES[held['case']]
    return tuple((name, entry['turn'], runs(places[entry['place']].out, entry['facing']))
                 for name, entry in sorted(held['devices'].items()) if device in (None, name))


def order(folder=None, wall=time.time):
    """The test that stands now: {'picture', 'device', 'colour', 'until', 'sits'}; None
    when there is none, when its time is up, or when its file is not an order (a test
    never stands on a file that cannot be read). `sits` is not in the file: it is what
    the map says, at this asking, of the devices a "split" shows (sits), so the picture
    follows an entry as it is turned; () for the other pictures. Whoever keeps a picture
    for as long as its order stands must keep it by `sits` too."""
    try:
        held = json.loads(order_file(folder).read_text(encoding='utf-8'))
        what, device, colour, until = held['picture'], held['device'], tuple(held['colour']), held['until']
        if (set(held) != {'picture', 'device', 'colour', 'until'} or what not in PICTURES
                or type(until) not in (int, float) or not wall() < until <= wall() + 60 * TEST_MOST
                or len(colour) != 3 or any(type(part) is not int or not 0 <= part <= 255 for part in colour)
                or (device is not None and (type(device) is not str or not NAME.fullmatch(device)))
                or (what == 'one' and device is None) or (what == 'all' and device is not None)):
            return None
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return {'picture': what, 'device': device, 'colour': colour, 'until': float(until),
            'sits': sits(device, folder) if what == 'split' else ()}


# The slave's side of mapping over the beat's line -----------------------------------------

class Mapper:
    """A slave's map, for the beat's line: take() does what a master's order says, and
    report() is the whole map as it then stands, in the map's rows (beat.device).
    Nothing of it is told to the master: a slave answers no message (beat.py). The
    master runs this same class on its own copy of the map (leading.Copy), so that
    what its page shows is what an order did here.

    What a master can do through it, and nothing else: order one of this file's test
    pictures for up to an hour, write one device's entry, take one away. Each is checked
    here as if it had been typed at this machine (start_test, put, forget): a place this
    machine's case does not have, or a device name that is not one, changes nothing. One
    thing differs from `set` by hand: a device put where another already sits takes its
    place, and the other then sits nowhere (the mapper on the master shows that at
    once; by hand it is refused so that nothing is lost unseen).

    found() is told by whatever lights the devices, each time it has looked: the devices
    that are plugged in. Until it has been told, a report has no devices. A device with
    an entry that is not plugged in keeps its entry and is not reported.

    take() never raises for what a message asks: what could not be done is counted
    (`refused`) and the report says how things are. Safe from any thread."""

    def __init__(self, folder=None, wall=time.time):
        self.folder, self.wall = folder, wall
        self.refused = 0                    # messages that changed nothing because they could not
        self._found = None
        self._lock = threading.Lock()

    def found(self, rows):
        """What is plugged in: (name, kind, how many lights) for each device, in the
        order they are lit in. Devices this file could not name or count are left out."""
        kept = []
        for name, kind, count in rows:
            if (type(name) is str and NAME.fullmatch(name) and type(kind) is str and re.fullmatch(r'[a-z][a-z0-9]{0,7}', kind, re.ASCII)
                    and type(count) is int and 0 <= count <= 512 and name not in [other for other, _, _ in kept]):
                kept.append((name, kind, count))
        with self._lock:
            self._found = kept[:64]

    def take(self, message):
        """Do what one of the master's map orders says ({'name': 'test' | 'entry' |
        'forget' | 'air', ...}, as beat.from_leader gives it)."""
        with self._lock:
            try:
                name = message['name']
                if name == 'test':
                    if message['picture'] == 'off':
                        end_test(self.folder)
                    else:
                        start_test(message['picture'], message['device'] or None, minutes=message['minutes'],
                                   folder=self.folder, wall=self.wall)
                elif name == 'entry':
                    held = read(self.folder)
                    wanted = _entry(held['case'], message['device'], {field: message[field] for field in ('place', 'facing', 'turn', 'layer')})
                    said = held['devices'].get(message['device'], {}).get('air')
                    if said:                                # which way it blows is another message's: it stays
                        wanted['air'] = said
                    for other, theirs in list(held['devices'].items()):
                        if other != message['device'] and theirs['place'] == wanted['place'] and theirs['layer'] == wanted['layer']:
                            del held['devices'][other]      # the one that sat there sits nowhere now
                    held['devices'][message['device']] = wanted
                    write(held, self.folder)                # one write: both changes or neither
                elif name == 'forget':
                    if message['device'] in read(self.folder)['devices']:
                        forget(message['device'], self.folder)
                elif name == 'air':
                    say_air(message['device'], message['air'], self.folder)
                else:
                    raise Wrong('not an order for the map')
            except (Wrong, OSError, KeyError, TypeError):
                self.refused += 1

    def report(self):
        """The map as it stands: {'case', 'test', 'test_device', 'devices'}, each device
        one string (beat.device). A map file that cannot be read is told as no case and
        no place, never guessed at."""
        with self._lock:
            found = list(self._found or ())
            try:
                held = read(self.folder)
            except (Wrong, OSError):
                held = {'case': None, 'devices': {}}
            standing = order(self.folder, self.wall)
        rows = []
        for name, kind, count in found:
            entry = held['devices'].get(name)
            rows.append(f'{name} {kind} {count}' + (
                '' if entry is None else f" {entry['place']} {entry['facing']} {entry['turn']} {entry['layer']}"
                                         + (f" {entry['air']}" if 'air' in entry else '')))
        return {'case': held['case'] or '', 'test': standing['picture'] if standing else '',
                'test_device': (standing['device'] or '') if standing else '', 'devices': rows}


# By hand ---------------------------------------------------------------------------------

def main(argv=None, say=print):
    import argparse

    parser = argparse.ArgumentParser(prog='python3 -m orchestratorgb.map.machine', description=__doc__.split('\n')[0])
    parser.add_argument('--folder', help="this machine's own folder, when it is not the usual one")
    kind = parser.add_subparsers(dest='what', required=True)
    kind.add_parser('show', help="this machine's case and its entries")
    kind.add_parser('places', help='the places its kind of case has')
    kind.add_parser('cases', help='the kinds of case known here, and what each is')
    kind.add_parser('case', help='say which kind of case it is (cases lists them)').add_argument('name')
    setting = kind.add_parser('set', help='where one device sits, as someone saw it')
    setting.add_argument('device')
    setting.add_argument('place')
    setting.add_argument('facing', choices=FACINGS)
    setting.add_argument('turn', type=int)
    setting.add_argument('layer', nargs='?', choices=LAYERS, default='outer')
    kind.add_parser('forget', help="take a device's entry away").add_argument('device')
    blowing = kind.add_parser('air', help='which way a fan blows, as its owner says')
    blowing.add_argument('device')
    blowing.add_argument('way', choices=(*AIRS, 'none'))
    test = kind.add_parser('test', help='a test picture: all, one DEVICE, split, split DEVICE, or off')
    test.add_argument('picture', choices=(*PICTURES, 'off'))
    test.add_argument('device', nargs='?')
    test.add_argument('--minutes', type=float, default=TEST_MINUTES)
    args = parser.parse_args(argv)
    try:
        if args.what == 'show':
            held = read(args.folder)
            say(f"case: {held['case'] or 'not said yet'}")
            for device, entry in sorted(held['devices'].items(), key=lambda item: (item[0][:4], int(item[0][5:]))):
                say(f"  {device}: {entry['place']}{' (inner)' if entry['layer'] == 'inner' else ''}, facing {entry['facing']}, "
                    f"first light at {entry['turn']} degrees" + (f", {entry['air']}" if 'air' in entry else ''))
            if not held['devices']:
                say('  no device has a place yet')
            standing = order(args.folder)
            if standing:
                say(f"a test stands: {standing['picture']}" + (f" {standing['device']}" if standing['device'] else ''))
        elif args.what == 'places':
            held = read(args.folder)
            if held['case'] is None:
                raise Wrong(f'say which kind of case this machine has first: one of {", ".join(sorted(kinds.CASES))} '
                            '(python3 -m orchestratorgb.map.machine cases says what each is)')
            taken = {}
            for device, entry in sorted(held['devices'].items(), key=lambda item: item[1]['layer'], reverse=True):
                taken.setdefault(entry['place'], []).append(device + (' (inner)' if entry['layer'] == 'inner' else ''))
            say(f"case: {held['case']}, {kinds.ABOUT[held['case']]}")
            side = None
            for place in kinds.CASES[held['case']]:
                if kinds.side_of(place) != side:                # over each row, what its names say
                    side = kinds.side_of(place)
                    say(f'{kinds.SIDES.get(side, side)}:')
                say(f'  {place}' + (f": {', '.join(taken[place])}" if place in taken else ''))
        elif args.what == 'cases':
            for case in sorted(kinds.CASES):
                say(f'  {case}: {kinds.ABOUT[case]}')
        elif args.what == 'case':
            gone = set_case(args.name, args.folder)
            say(f"this machine's case is {args.name}: {kinds.ABOUT[args.name]}" + (f'; entries taken away: {", ".join(gone)}' if gone else ''))
        elif args.what == 'set':
            put(args.device, args.place, args.facing, args.turn, args.layer, args.folder)
            say(f"{args.device}: {args.place}{' (inner)' if args.layer == 'inner' else ''}, facing {args.facing}, "
                f'first light at {args.turn} degrees')
        elif args.what == 'forget':
            forget(args.device, args.folder)
            say(f'{args.device} has no place any more')
        elif args.what == 'air':
            say_air(args.device, '' if args.way == 'none' else args.way, args.folder)
            say(f'{args.device}: ' + ('nothing is said of which way it blows' if args.way == 'none' else args.way))
        elif args.picture == 'off':
            end_test(args.folder)
            say('no test stands')
        else:
            if args.picture == 'all' and args.device:
                raise Wrong('"all" is every device: name none')
            start_test(args.picture, args.device, minutes=args.minutes, folder=args.folder)
            say(f'a test stands for {args.minutes:g} minutes: {args.picture}' + (f' {args.device}' if args.device else ''))
        return 0
    except (Wrong, OSError) as error:
        say(str(error))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
