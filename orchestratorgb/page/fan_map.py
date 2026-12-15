"""Local fan layout editor and the case viewer. Hardware access is read-only but
for two routes, each checked here and forwarded to the lighting app as a request
built here: a press on the drawn Stream Deck (POST /api/press, deck_press.py),
and an order from the mapper to one of this master's slaves or to this PC's own
map (POST /api/map, map_order.py), which only a page this viewer itself served to a
browser on this machine may send. One order of the mapper's is kept here and goes nowhere: a
fan's size, for drawing (Sizes). On a PC with devices on its own map (a part of
parts.MAPPED: its own iCUE LINK hubs, fans on a plug of its board's light chip) it also tells
the page where those stand and what they show, as it does of a slave (Server.read_own). Run
with python3 -m orchestratorgb.page.fan_map."""
import argparse
import base64
from functools import partial
import gzip
import hashlib
import hmac
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import math
from pathlib import Path
import threading
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from ..link import beat, follow, leading, map_order, pair
from ..pc import build, config
from ..devices.deck import deck_press
from . import drawings, screen_sheet
from ..themes import own, rig
from ..map import kinds, machine
from ..devices import parts as shelf
from ..map.linkmap import FANS, LED_COUNT, STRAND_ORDER
from ..map.lighting_layout import FORMAT as LIGHTING_FORMAT, layout as lighting_layout, memory_snapshot
from ..engine.state import LIGHTS, STATE_DIR, atomic_json
from ..pc.cpu_sensor import read_cpu
from ..pc.display_link import Displays, read_screen, saver_scene
from ..pc.pci_cards import read_gpus
from ..pc.usb_ports import read_usb
from .viewer_stream import (LiveFeed, NO_DECK, NO_DECK_SCREEN, compact_colors, deck_event, deck_screen_event, event_bytes,
                            light_fields, lighting_frame, lighting_state, valid_pixels)


def build_module(built=None):
    """The page's copy of this PC's build, as the text of a JavaScript module: one `export const
    BUILD` of plain data, {part: {name: value}} for each of build.PARTS, a place as [x, y, z]
    and a pose as [x, z, turn], and `drawn` a list of names. The page's files import it as
    ./case-build.js and take from it how this PC is put together: where the things on its desk
    stand, which card is in which slot, what stands in the other PC, and the words that are
    this PC's own. Which drawings stand comes to the page apart, as the viewer's `desk`
    (desk_of), worked out from `drawn` with the config's parts.

    It is written here from the checked build and from nothing else. `built` is a build as
    build.read() gives one; None is this program's own (build.get(): read when the viewer was
    started, and the sample where the PC's file is missing or wrong). No text is copied out of
    the PC's file, no path is in it and nothing else of the PC's folder. json.dumps writes
    plain ASCII, every other character as an escape, so a label is one string of the module
    whatever it holds, and ends nothing in it.

    The file case-build.js in this folder is this function's text for the sample build
    (tests/test_fan_map.py holds the two alike, byte for byte). It is there for the tests that
    load the page's files from the folder and for whoever reads the code; the viewer answers
    the address with what it writes, never with that file."""
    built = build.get() if built is None else built
    said = json.dumps({part: built[part] for part in build.PARTS}, allow_nan=False, separators=(',', ':'))
    return ("// A PC's build (orchestratorgb/pc/build.py) as the 3D page reads it. The viewer writes this from the checked data of the PC it "
            'runs on; the file of this name in the repository is the sample build, written the same way, and is never served.\n'
            f'export const BUILD = {said};\n')


# A theme of this PC's own may bring a copy of its wallpaper for the drawn monitor's glass, as the
# project's three themes have theirs in this folder (case-screen-ember.js ...): the file MONITOR_COPY
# in its folder, a module of the same kind (case-screen.js says what one is). The viewer answers it
# at /assets/case-screen-<name>.js (own_assets), and the names of those it answers in the module
# /assets/case-screens.js (screens_module), from which the page loads each by itself.
MONITOR_COPY = 'monitor_copy.js'


def own_copies(folder=None):
    """{name: the file} of the live themes of this PC's own whose folder brings a copy for the
    drawn monitor (MONITOR_COPY), in the deck's order (themes/own.py). Read whenever the page
    asks (a few small files), so a copy that is written while the viewer runs shows from the
    page's next load. A name is only ever one of the themes found on this PC, checked there,
    and never a path of its own."""
    return {theme.name: theme.folder / MONITOR_COPY for theme in own.live(folder) if (theme.folder / MONITOR_COPY).is_file()}


def own_assets():
    """{the address: the file} of the copies of this PC's own themes the viewer answers now."""
    return {f'/assets/case-screen-{name}.js': file for name, file in own_copies().items()}


def screens_module(copies=None):
    """The names of the copies this viewer answers for themes of this PC's own (own_copies;
    None: those it answers now), as the text of a JavaScript module: one `export const
    OWN_SCREENS` of them. The page loads each from ./case-screen-<name>.js. The file
    case-screens.js in this folder is this function's text for none, there for the tests that
    load the page's files from the folder and for whoever reads the code; the viewer answers the
    address with what it writes, never with that file."""
    names = [name for name in (own_copies() if copies is None else copies) if own.NAME.fullmatch(name)]
    return ("// The names of this PC's own themes whose copy the drawn monitor shows (orchestratorgb/page/fan_map.py, screens_module). "
            'The viewer writes this; the file of this name in the repository is the list for none, and is never served.\n'
            f'export const OWN_SCREENS = {json.dumps(names, separators=(",", ":"))};\n')


# What the viewer serves as a page's modules, and nothing else: {the address: the file's name in this
# folder, or for a module the viewer writes itself the function that gives its text}. Beside them, the
# copies of this PC's own themes (own_assets), each from its theme's folder.
ASSETS = {
    '/assets/fan-map.js': 'fan-map.js',
    '/assets/fan-layout.js': 'fan-layout.js',
    '/assets/case-view.js': 'case-view.js',
    '/assets/case-desk.js': 'case-desk.js',
    '/assets/case-model.js': 'case-model.js',
    '/assets/case-fans.js': 'case-fans.js',
    '/assets/case-mouse.js': 'case-mouse.js',
    '/assets/case-antenna.js': 'case-antenna.js',
    '/assets/case-stand.js': 'case-stand.js',
    '/assets/case-towers.js': 'case-towers.js',
    '/assets/case-mousepad.js': 'case-mousepad.js',
    '/assets/case-monitor.js': 'case-monitor.js',
    '/assets/case-keyboard.js': 'case-keyboard.js',
    '/assets/case-palm-rest.js': 'case-palm-rest.js',
    '/assets/case-screen.js': 'case-screen.js',
    '/assets/case-screen-ember.js': 'case-screen-ember.js',
    '/assets/case-screen-beads.js': 'case-screen-beads.js',
    '/assets/case-screen-firefly.js': 'case-screen-firefly.js',
    '/assets/case-ram.js': 'case-ram.js',
    '/assets/case-gpus.js': 'case-gpus.js',
    '/assets/case-gpu-turbo.js': 'case-gpu-turbo.js',
    '/assets/case-gpu-powercolor.js': 'case-gpu-powercolor.js',
    '/assets/case-cpu.js': 'case-cpu.js',
    '/assets/case-second-pc.js': 'case-second-pc.js',
    '/assets/case-7000d.js': 'case-7000d.js',
    '/assets/case-plain.js': 'case-plain.js',
    '/assets/case-psu-hx1200i.js': 'case-psu-hx1200i.js',
    '/assets/case-board-b550tomahawk.js': 'case-board-b550tomahawk.js',
    '/assets/case-second-ram.js': 'case-second-ram.js',
    '/assets/case-second-cooler.js': 'case-second-cooler.js',
    '/assets/case-titan.js': 'case-titan.js',
    '/assets/case-second-card.js': 'case-second-card.js',
    '/assets/case-gpu-aorus9070xt.js': 'case-gpu-aorus9070xt.js',
    '/assets/case-board.js': 'case-board.js',
    '/assets/case-lights.js': 'case-lights.js',
    '/assets/case-motion.js': 'case-motion.js',
    '/assets/case-look.js': 'case-look.js',
    '/assets/case-live.js': 'case-live.js',
    '/assets/case-views.js': 'case-views.js',
    '/assets/case-parent.js': 'case-parent.js',
    '/assets/machine-map.js': 'machine-map.js',
    '/assets/case-second-fans.js': 'case-second-fans.js',
    '/assets/case-second-lights.js': 'case-second-lights.js',
    '/assets/case-second-screen.js': 'case-second-screen.js',
    **{f'/assets/three/{name}': f'vendor/three/{name}' for name in (
        'three.module.min.js', 'three.core.min.js', 'OrbitControls.js', 'TransformControls.js')},
    # This PC's build, which the page's files import as ./case-build.js. The viewer writes it when it
    # is asked for, so in place of a file's name it has the function that gives its text. The file
    # of that name in this folder is the sample build and is not what is answered (build_module).
    '/assets/case-build.js': build_module,
    # The names of the monitor's copies of this PC's own themes, written the same way (screens_module).
    '/assets/case-screens.js': screens_module,
}


def drawn_map(told):
    """A slave's map as the mapper's page draws it, from what the slave told (already
    rebuilt field by field): None for a kind of case this project does not know, else
    {'places': {name: {'at', 'out', 'up', 'side', 'clockwise'}} (kinds.CASES, the case's
    own millimeters; machine.frame: a turn is counted from `up`, and the "split"
    picture's lit half is on `side`; `clockwise` is the facing, out or in, with which a
    device's `way` there is 1, as a device that has no place yet is lit), 'stack' (how
    much further in an inner device sits),
    'devices': {name: {'rings': [[[x, y, z], ...], ...], 'faces': [1 or -1 for each ring:
    on the lit face or the other], 'pose': {'at', 'up', 'lit', 'out', 'rings': [[first
    light in degrees clockwise from up seen from the lit face, 1 or -1 the way round],
    ...]} (where the 3D view stands the drawn device and how it turns it), 'lit': [true
    for each ring the "split" picture
    lights: kinds.lit_rings], 'colours': [[[r, g, b], ...], ...] (the "split" picture's
    colour for each light, as the slave sends it for this entry), 'way' (1 or -1:
    machine.runs), and for a plain fan (kinds.PLAIN), whose lights are as many as it has,
    'step' (the degrees that move its picture by one light: its kind's is not)}} for every
    device whose place this project knows, 'kinds': {kind:
    {'turn' (the turn of one screwed on upright: kinds.first_turn; a device that has no
    place is lit so, and a turn is stepped from here), 'step' (the degrees that move the
    picture by one light), 'mark' and 'meet' (where the picture is read, degrees
    clockwise from the place's up toward its side, and whether the white light and
    its tail meet there or the white light itself is there: kinds.mark)}} for every
    kind of device known here whose lights are as many as its kind says (a plain fan,
    kinds.PLAIN, is turned and read as one with no entry here is: its first light at
    0, the white light at the bottom, and its step its own)}.
    Where a light is comes from machine.lights and its colour from machine.split_colour,
    and from nowhere else: the page draws what a look will be drawn from and what the
    slave shows. An entry the slave tells that is not one here (a place this project's
    case does not have) is left out, and its device shows as not placed."""
    places = kinds.CASES.get(told['case'])
    if places is None:
        return None
    found, held = [], {'case': told['case'], 'devices': {}}
    for device in told['devices']:
        if device['place'] is None or device['kind'] not in kinds.KINDS or not kinds.rings(device['kind'], device['lights']):
            continue
        try:
            held['devices'][device['name']] = machine._entry(told['case'], device['name'], {
                field: device[field] for field in ('place', 'facing', 'turn', 'layer')})
        except machine.Wrong:
            continue
        found.append((device['name'], device['kind'], device['lights']))
    devices = {}
    for name, kind, count in found:
        entry, shape = held['devices'][name], kinds.rings(kind, count)
        way = machine.runs(places[entry['place']].out, entry['facing'])
        spot = places[entry['place']]
        middle = [spot.at[k] - (kinds.STACK * spot.out[k] if entry['layer'] == 'inner' else 0.0) for k in range(3)]
        looks = [float(n) if entry['facing'] == 'out' else -float(n) for n in spot.out]
        devices[name] = {'rings': [], 'faces': [ring.face for ring in shape], 'way': way,
                         # For the 3D view, which stands a drawn device there: its middle, the place's up, the way
                         # its lit face looks, the way out of the case, and each ring's first light and way round
                         # seen from the lit face (kinds.ring_turns).
                         'pose': {'at': middle, 'up': list(machine.frame(spot.out)[0]), 'lit': looks, 'out': [float(n) for n in spot.out],
                                  'rings': [list(turn) for turn in kinds.ring_turns(kind, count, entry['turn'])]},
                         'lit': kinds.lit_rings(kind, count),
                         'colours': [[list(colour) for colour in ring] for ring in machine.split_rings(kind, count, entry['turn'], way)],
                         **({'step': machine.step(kind, count)} if kind in kinds.PLAIN else {})}
    for name, ring, _, where in machine.lights(found, held):
        rings = devices[name]['rings']
        while len(rings) <= ring:
            rings.append([])
        rings[ring].append(list(where))

    def place(spot):
        up, side = machine.frame(spot.out)
        return {'at': list(spot.at), 'out': list(spot.out), 'up': list(up), 'side': list(side),
                'clockwise': 'out' if machine.runs(spot.out, 'out') == 1 else 'in'}
    sorts = {key: {'turn': kinds.first_turn(key), 'step': machine.step(key, sum(ring.count for ring in kind.rings)), 'mark': kind.mark, 'meet': kind.meet}
             for key, kind in kinds.KINDS.items() if key not in kinds.PLAIN}
    return {'places': {name: place(spot) for name, spot in places.items()}, 'stack': kinds.STACK, 'devices': devices, 'kinds': sorts}


def told_of(told, said):
    """A machine's map as the app tells it (a slave's in GET /v1/machines, this PC's own in
    GET /v1/own), rebuilt here field by field; None for none. Each device also says `size`,
    which is not the machine's: kept here (Sizes; `said` is what it holds), a fan's size in
    millimetres, 120 unless said, None for one that is no fan."""
    if told is None:
        return None
    return {'case': str(told['case']), 'test': str(told['test']), 'test_device': str(told['test_device']),
            'age': float(told['age']),
            'devices': [{'name': str(device['name']), 'kind': str(device['kind']), 'lights': int(device['lights']),
                         'place': device['place'] and str(device['place']), 'facing': device['facing'] and str(device['facing']),
                         'turn': None if device['turn'] is None else int(device['turn']),
                         'layer': device['layer'] and str(device['layer']),
                         'air': device.get('air') and str(device['air']),
                         'size': fan_size(str(device['name']), str(device['kind']), said)} for device in told['devices'][:64]]}


def shown_devices(told, drawn, every=False):
    """A machine's devices as the `machines` event lists them, from its map as told
    (told_of) and as drawn (drawn_map): each device that has a place this project knows,
    with its pose and, while a "split" test picture shows on it, that picture's colours;
    and without a pose a device the 3D view stands by its own drawing (STOOD_BY_THE_PAGE).
    `every`: every other device that has lights as well, without a pose, lit all the same
    and with nowhere to be drawn: one nobody has placed yet (`place` None), and one that
    has a place in the map and no drawing here (a kind the map does not know, a case
    with no places here), which keeps the map's own `place` and `layer`, so that nobody
    is told to place what is placed."""
    devices = []
    for device in (told['devices'] if told and (drawn or every) else ()):
        found = drawn['devices'].get(device['name']) if drawn else None
        if found is None:
            if (every or device['kind'] in STOOD_BY_THE_PAGE) and device['lights'] > 0:
                devices.append({'name': device['name'], 'kind': device['kind'], 'lights': device['lights'],
                                'place': device['place'] if every else None, 'layer': device['layer'] if every else None,
                                'air': None, 'size': None, 'at': None, 'up': None, 'lit': None, 'out': None, 'rings': None, 'colours': None})
            continue
        shown = told['test'] == 'split' and told['test_device'] in ('', device['name'])
        devices.append({'name': device['name'], 'kind': device['kind'], 'lights': device['lights'], 'place': device['place'],
                        'layer': device['layer'], 'air': device['air'], 'size': device['size'], **found['pose'],
                        'colours': [colour for ring in found['colours'] for colour in ring] if shown else None})
    return devices


def leads_a_mapped_pc(folder=None):
    """Whether this PC is a master that holds a copy of a slave's map (leading.kept_map:
    written down when a slave last told its map): the page then draws the other PC beside
    this one. Read from this PC's own folder, so it holds while the app is down or that PC
    is off; nothing is asked of the app or of a slave, and no key is read."""
    try:
        return any(leading.kept_map(address, folder) is not None for address in pair.players(folder))
    except OSError:
        return False


def has_now(built=None):
    """What of the project's shelves this PC has: {'parts': its config's `parts` as the file
    says them now (the file is read at every asking), 'drawn': its build's `drawn` (build.py),
    'second': leads_a_mapped_pc()}. `built` is a build as build.read() gives one; None is this
    program's own (build.get(): read when the viewer was started, so a change to the build
    shows when the viewer is next started). main() hands it to the Server, which makes the
    page's `desk` of it. Raises OSError for a config that is there and cannot be read at all
    (cut short while it is saved, not JSON): that is no PC with nothing, the viewer cannot
    say, and a page asks again. A config that reads and has a wrong part has that part's
    usual value, as everywhere."""
    held, faults = config.read()
    whole = [fault for fault in faults if fault.startswith(('the file could not be read', 'the file is not JSON', 'the file holds one object'))]
    if whole:
        raise OSError(whole[0])
    built = build.get() if built is None else built
    return {'parts': list(held['parts']), 'drawn': list(built['drawn']), 'second': leads_a_mapped_pc()}


def desk_of(has):
    """The `desk` of GET /api/topology, what the 3D page builds: {'parts': the names of the
    PC's parts (parts.py), in the shelf's order, 'draws': the names of the drawings that
    stand on its page (drawings.stands: those its parts bring, those of its build's `drawn`
    whose needs stand with those parts, and 'second-pc' where it leads one whose map it
    holds)}. `has` is {'parts', 'drawn', 'second'} (has_now); None, for a viewer told of no
    PC (a test's, a tool's), is the whole of both shelves, which is no PC's."""
    if has is None:
        return {'parts': list(shelf.NAMES), 'draws': list(drawings.stands())}
    parts = shelf.named(has['parts'])
    return {'parts': list(parts), 'draws': list(drawings.stands(parts, has['drawn'], bool(has['second'])))}


REPORT_PERIOD = .2526   # the engine's fan colour record (engine.py next_report), measured
REPORT_LEAD = .004      # sample this long after it: its GET takes about 2 ms
LIGHTING_HZ = 30        # pushed lighting frames a second (whole engine frames: 95 / 3)
PRESS_WAIT_S = 3        # a press waits this long for the lighting app: the contract's waits nest
                        # (the page 10 s, Home Assistant's card 8, its integration 5, here 3)


def validate_layout(value):
    if not isinstance(value, dict) or set(value) != {'version', 'fans'} or value['version'] != 2:
        raise ValueError('Expected a version 2 fan layout')
    if not isinstance(value['fans'], dict) or set(value['fans']) != {f'fan-{ch}' for ch in STRAND_ORDER}:
        raise ValueError('Layout must contain exactly the twelve RGB fans')
    for pose in value['fans'].values():
        if not isinstance(pose, dict) or set(pose) != {'position', 'rotation', 'airflow'}:
            raise ValueError('Each fan needs position, rotation and airflow')
        for field in ('position', 'rotation'):
            vector = pose[field]
            if (not isinstance(vector, list) or len(vector) != 3
                    or any(type(n) not in (int, float) or not math.isfinite(n) or abs(n) > 10000 for n in vector)):
                raise ValueError('Positions and rotations must be finite three-number vectors')
        if type(pose['airflow']) is not int or pose['airflow'] not in (-1, 0, 1):
            raise ValueError('Airflow must be -1, 0 (unconfirmed), or 1')
    return value


def fan_snapshot(lighting):
    """Project engine observations onto fan groups; never create a hardware owner."""
    fans = []
    for channel in STRAND_ORDER:
        label, model, *_ = FANS[channel]
        count = LED_COUNT[model]
        observed = lighting.get(f'fan-{channel}', {}).get('observed', {})
        colors = observed.get('rendered_colors')
        available = observed.get('status') == 'ok' and isinstance(colors, list) and len(colors) == count
        fans.append({'id': f'fan-{channel}', 'channel': channel, 'name': label,
                     'model': model.upper(), 'led_count': count,
                     'status': 'ok' if available else 'unavailable',
                     'colors': colors if available else None})
    return {'fans': fans, 'case_strip': case_strip_snapshot(lighting)}


def case_strip_snapshot(lighting):
    """13 physical strip pixels; the remaining clocked positions are a tail.

    The button/FPIO tail's individual LED mapping is unprobed. Its uniform
    readout color is known, so expose that only when the whole tail agrees.
    Reading this observation never opens the IT8297 transport.
    """
    observed = lighting.get('case-strip', {}).get('observed', {})
    colors = observed.get('rendered_colors')

    def rgb(value):
        return (isinstance(value, list) and len(value) == 3
                and all(type(c) is int and 0 <= c <= 255 for c in value))

    available = (observed.get('status') == 'ok' and isinstance(colors, list)
                 and len(colors) >= 13 and all(rgb(c) for c in colors[:13]))
    tail = colors[13:] if available else []
    uniform = bool(tail) and all(rgb(c) and c == tail[0] for c in tail)
    return {'id': 'case-strip', 'led_count': 13,
            'status': 'ok' if available else 'unavailable',
            'colors': colors[:13] if available else None,
            'tail_status': 'ok' if uniform else ('unmapped' if available else 'unavailable'),
            'tail_color': tail[0] if uniform else None}


def engine_lights(lighting):
    """(id, led_count) for every light the engine drives, in its order; None if malformed."""
    if not isinstance(lighting, dict) or not lighting:
        return None
    lights = tuple((device_id, entry.get('led_count')) for device_id, entry in lighting.items() if isinstance(entry, dict))
    valid = len(lights) == len(lighting) and all(
        isinstance(device_id, str) and type(count) is int and 0 <= count <= 4096 for device_id, count in lights)
    return lights if valid else None


def deck_revision(state):
    """The revision of the deck's stills that /v1/state names (observed.deck), or
    None: the engine cannot be read, or it has no stills of its deck."""
    try:
        revision = state['observed']['deck']['revision']
    except (TypeError, KeyError):
        return None
    return revision if isinstance(revision, str) else None


def motion_snapshot(state):
    """Project measured RPM and QX temperatures with independent freshness. Of the parts
    the engine says this PC has (`parts` in GET /v1/state): the fans only with
    twelve-fans, the power supply only with icue-link-psu. An engine that says none of
    this, or cannot be read, is taken to have both."""
    sensors = state.get('observed', {}).get('link_sensors', {})
    channels = sensors.get('channels', {}) if sensors.get('status') != 'unavailable' else {}
    said = state.get('parts')
    here = [channel for channel in (*STRAND_ORDER, 25)
            if not isinstance(said, list) or ('icue-link-psu' if channel == 25 else 'twelve-fans') in said]

    def reading(sample, low, high):
        value, age = sample.get('value'), sample.get('sample_age_seconds')
        valid = (sample.get('status') == 'ok'
                 and type(value) in (int, float) and math.isfinite(value) and low <= value <= high
                 and type(age) in (int, float) and math.isfinite(age) and 0 <= age < 5)
        return {'value': value if valid else None, 'status': 'ok' if valid else 'unavailable',
                'valid_for_ms': max(0, int((5-age)*1000)) if valid else 0}

    fans = []
    for channel in here:
        samples = channels.get(str(channel), {})
        rpm = reading(samples.get('rpm', {}), 0, 20000)
        fan = {'id': 'psu' if channel == 25 else f'fan-{channel}',
               'rpm': rpm['value'], 'status': rpm['status'], 'valid_for_ms': rpm['valid_for_ms']}
        if channel in FANS and FANS[channel][1] == 'qx':
            fan['temperature_c'] = reading(samples.get('temperature_c', {}), -40, 150)
        fans.append(fan)
    return {'fans': fans}


def standing_of(value):
    """The app's word on what a slave makes of the beat (leading.Slaves.standing, the
    frame stream's `beat` event), rebuilt field by field: {'ahead': the show time less
    this machine's stopwatch, 'held': what follow.Following takes}; None when it is not
    one, the app's `null` (this PC leads no slave) among them."""
    def number(told):
        told = float(told)
        if not math.isfinite(told):
            raise ValueError
        return told

    def settings(told):
        colour = told['warp_colour']
        if type(colour) is not list or len(colour) != 3:
            raise ValueError
        picture = told.get('warp_picture')         # the show time of the theme's picture Time Warp holds, or nothing
        return {'theme': str(told['theme']), 'theme_at': number(told['theme_at']), 'brightness': min(1.0, max(0.0, number(told['brightness']))),
                'warp': told['warp'] is True, 'warp_colour': tuple(int(part) & 255 for part in colour), 'warp_turn': int(told['warp_turn']),
                'warp_picture': None if picture is None else number(picture)}

    def before(told):                               # with the ones they still faded in from, as their own 'before' (follow.Following.take)
        if told is None:
            return None
        rebuilt, under = settings(told), before(told.get('before'))
        return rebuilt if under is None else dict(rebuilt, before=under)
    try:
        return {'ahead': number(value['ahead']),
                'held': (settings(value['settings']), before(value['before']),
                         number(value['came_from']), number(value['since']))}
    except (TypeError, KeyError, ValueError):
        return None


def lights_plan(devices, drawn):
    """Where the lights of a mapped machine's drawn devices are in its rows. A machine
    lights each hub as one row, its devices' lights one after another in the hub's order
    (keeper.py), and the fans chained on a plug of its board's light chip as one row too,
    in the chain's order (plug_fans.py); a device's name begins with the four letters of
    its row (its hub's, its plug's); `devices` is the map as told, in that order, `drawn`
    the names the `machines` event carries.
    {'key': eight letters that name those devices and their counts (a frame of colours
    carries it, so a page never paints one map's colours on another's fans), 'hubs':
    {a hub's letters: its row's count}, 'devices': [(its hub, its first light in the
    row, its lights) for each drawn device, in the event's order], 'names': those
    devices' names, in the same order, 'held': {a hub's letters: where its fans that
    Time Warp takes are in its row, ((first light, how many), ...)}: follow.picture's
    `held`, as the slave's keeper has it (keeper.held_runs), by the map's kinds}."""
    hubs, places, named, held = {}, [], [], {}
    for device in devices:
        hub = device['name'].split('-')[0]
        first = hubs.get(hub, 0)
        hubs[hub] = first + device['lights']
        if device.get('kind') in kinds.WARPS and device['lights']:
            held[hub] = held.get(hub, ()) + ((first, device['lights']),)
        if device['name'] in drawn:
            places.append((hub, first, device['lights']))
            named.append([device['name'], device['lights']])
    return {'key': hashlib.sha256(json.dumps(named, separators=(',', ':')).encode()).hexdigest()[:8], 'hubs': hubs, 'devices': places,
            'names': [name for name, _ in named], 'held': held}


# How big a fan is, a slave's or one on this PC's own hubs: the owner's word on the mapper's page (map_order's `size`), a fact
# for drawing and for the deck's fans gauge (the app reads the file: fan_speeds.Second), as
# which way it blows is a fact. The fan hub says no size (a QX120 and a QX140 are
# one kind with the same 34 lights), and nothing here works one out: a fan is a 120 until its
# owner says otherwise. A plain fan (kinds.PLAIN) is said with its size where it is said at all
# (the config's `chain` for fans on a plug of the board's light chip): its size is its kind's.
MAP_FANS = ('qx', 'lx', 'rx')       # the map's kinds of fan whose size is said on the mapper's page (kinds.py)
# The map's kinds the 3D view stands by its own drawing, not by a place of the map: a graphics card's lights
# (cardlights.MAP_ROW) are on the card wherever the page has drawn it. Such a device is in the `machines`
# event without a pose, so that its lights travel in `machine-lighting` like any other's.
STOOD_BY_THE_PAGE = ('aorus',)
SCREEN_CAP = 'cap'                  # the map's kind for a cooler's screen cap (kinds.py): a machine that has one has the round screen
# This PC itself among the machines the page is told of, where the app lights devices of its own map: what its entry and
# its frames of colours go by. No slave's number is this (map_order.MACHINES).
OWN_MACHINE = map_order.THIS_PC
OWNS_EVERY = 5.0                    # seconds between two looks at whether this PC's config names a part of parts.MAPPED (Server.owns)
FAN_SIZE = 120                      # millimetres, until the owner says another (map_order.SIZES)
SIZES_FILE = 'fan-sizes.json'       # in the state folder, beside fan-layout.json
SIZES_MOST = len(map_order.MACHINES) * beat.DEVICES_MOST      # every device of every slave a master can have


def fan_size(name, kind, said):
    """How big a device is drawn, in millimetres: a fan's size as its owner said it (`said`,
    Sizes.read), 120 unless said; a plain fan's, its kind's (kinds.PLAIN); None for a device
    that is not a fan."""
    return said.get(name, FAN_SIZE) if kind in MAP_FANS else kinds.PLAIN.get(kind)


def _no_twice(pairs):
    if len({name for name, _ in pairs}) != len(pairs):
        raise ValueError('A name appears twice')
    return dict(pairs)


class Sizes:
    """The fans' sizes, kept by this viewer in a small file of its own (`path`, written by
    atomic_json, its owner's alone): {"version": 1, "sizes": {a device's name: 140, ...}}.
    A fan the file does not name is a 120, so saying 120 takes its name out. By the
    device's name only: no address and no machine's number. Nothing of it goes to the
    app, to the line or to a slave."""

    def __init__(self, path):
        self.path, self.lock = Path(path), threading.Lock()

    def read(self):
        """{a device's name: its size}, read back strictly: a file that is not exactly the
        shape above (each name of the map's form, each size one map_order.SIZES has, at most
        SIZES_MOST of them, no name twice) is as if nothing was said, {}."""
        try:
            value = json.loads(self.path.read_text(encoding='utf-8'), object_pairs_hook=_no_twice)
        except (OSError, ValueError, RecursionError):
            return {}
        if type(value) is not dict or set(value) != {'version', 'sizes'} or type(value['version']) is not int or value['version'] != 1:
            return {}
        sizes = value['sizes']
        if type(sizes) is not dict or len(sizes) > SIZES_MOST or not all(
                machine.NAME.fullmatch(name) and type(size) is int and size in map_order.SIZES for name, size in sizes.items()):
            return {}
        return dict(sizes)

    def say(self, name, size):
        """Keep `size` for the device `name`, both already checked (map_order.check). False,
        and nothing written, when the file would name more than SIZES_MOST; OSError when it
        cannot be written."""
        with self.lock:
            sizes = self.read()
            sizes.pop(name, None)
            if size != FAN_SIZE:
                if len(sizes) >= SIZES_MOST:
                    return False
                sizes[name] = size
            atomic_json(self.path, {'version': 1, 'sizes': dict(sorted(sizes.items()))})
            return True


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, api_url, token=None, layout_path=None, access_token=None, frame_origins=(), lighting_hz=0,
                 display_path=None, sizes_path=None, lights=None, has=None):
        if not ipaddress.ip_address(address[0]).is_loopback and not access_token:
            raise ValueError('A viewer access token is required beyond loopback')
        if access_token and len(access_token) < 32:
            raise ValueError('Viewer access token must be at least 32 characters')
        for origin in frame_origins:
            parsed = urlsplit(origin)
            if (parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password
                    or parsed.path or parsed.query or parsed.fragment or any(c.isspace() or c in "'\"<>;" for c in origin)):
                raise ValueError('Frame origins must be exact HTTP(S) origins without paths')
        self.api_url = api_url.rstrip('/')
        self.token = token
        self.access_token, self.frame_origins = access_token, tuple(frame_origins)
        self.layout_path = Path(layout_path) if layout_path is not None else STATE_DIR / 'fan-layout.json'
        self.layout_lock = threading.Lock()
        self.asset_lock, self.asset_cache = threading.Lock(), {}
        # The lights the engine last reported. Until it has reported any: those handed in
        # (main: the lights of the parts this PC's config names), or the registry. An engine
        # on a PC with no lit part reports none ({}, which reads as no report), so there the
        # lights handed in stand.
        self.lights = tuple(LIGHTS.items()) if lights is None else tuple(lights)
        # What of the shelves this PC has, for the page's `desk` (desk_of): {'parts', 'drawn',
        # 'second'}, or something to call that gives it at every asking (main: has_now, this
        # PC's config as it is then, with its build's `drawn`). None: told of no PC, the whole
        # of both shelves.
        self.has = has
        # The engine records fan colours about four times a second (`report`, wall
        # clock, and its measured period); colour samples are timed just after it.
        self.report, self.report_period = None, REPORT_PERIOD
        self.lighting_hz, self.layouts = lighting_hz, {}
        # The monitor's card socket, remembered while it sleeps off the socket.
        self.displays = Displays(Path(display_path) if display_path is not None else STATE_DIR / 'displays.json')
        # The fans' sizes (the slaves', and those of this PC's own map), the owner's word from the mapper, kept here (Sizes), at the mapper's rate.
        self.sizes = Sizes(Path(sizes_path) if sizes_path is not None else STATE_DIR / SIZES_FILE)
        self.own_rate = map_order.Rate()
        # The screen saver's scene for the lights' scene, from the motion sampler's /v1/state read.
        self.scene = None
        # The deck's stills: the revision that read last named, the `deck` event fetched
        # for it and the last `deck-screen` (stream_deck, stream_deck_screen).
        self.deck_named, self.deck, self.deck_screen = None, NO_DECK, NO_DECK_SCREEN
        # The slaves' lights, drawn here with the code a slave runs: what a slave makes of the beat
        # (the frame stream's `beat`), and where each slave's drawn devices are in its hubs' rows.
        self.standing, self.machine_plans = None, ()
        self.machine_looks = {}             # {a slave's number: (its map as told, its looks: rig.Machine)}
        self.machine_stills = {}            # the pictures Time Warp holds a slave's fans on, as made (follow.picture's `kept`)
        # This PC's own mapped devices, where the app lights them (a part of parts.MAPPED), drawn as a slave's are: what
        # their lights stand on (the frame stream's `own`), where its drawn devices are in its rows (None while they show
        # no theme), the pictures Time Warp holds its fans on, and whether its config names a part of parts.MAPPED, as last
        # looked at.
        self.own_standing, self.own_plan, self.own_stills = None, None, {}
        self.owned = (None, False)
        # The slaves that have a cooler with a screen and follow the beat (stream_machines), and the
        # pictures such a screen shows, small, for the page (screen_sheet.py): made when first asked for.
        self.machine_screens = ()
        # Only the sheets of the themes in play go to the page (stream_screen_pictures), sent again as that changes (screen_pictures_at).
        self.screen_play = frozenset()
        self.sheets = screen_sheet.Sheets(made=lambda value: self.machine_screens and self.feed.publish_now('machine-screen-pictures', self.stream_screen_pictures()))
        # The engine's frame stream names a new revision the moment the stills change:
        # they are then fetched and sent at once, on a thread of their own so the
        # frames' relay never waits for it (push_frames, _deck_now).
        self.deck_lock, self.deck_news = threading.Lock(), threading.Event()
        self.feed = LiveFeed(self.stream_colors, self.stream_motion, self.stream_layout, lambda: read_usb(), lambda: memory_snapshot(), read_gpus=lambda: read_gpus(), read_cpu=lambda: read_cpu(),
                             push_frames=self.push_frames if lighting_hz else None, color_delay=self.color_delay,
                             read_screen=lambda: read_screen(self.scene), read_display=lambda: self.displays.read(),
                             read_deck=self.stream_deck, read_deck_screen=self.stream_deck_screen,
                             read_machines=self.stream_machines, read_screen_pictures=self.stream_screen_pictures)
        super().__init__(address, Handler)

    def desk(self):
        """desk_of what this PC has now; None when that cannot be said (a fault while it is
        read), and the topology then has no `desk`: the page builds nothing and asks again."""
        try:
            return desk_of(self.has() if callable(self.has) else self.has)
        except Exception:
            return None

    def layout_for(self, lights):
        if lights not in self.layouts:
            self.layouts = {lights: lighting_layout(lights)}
        return self.layouts[lights]

    def push_frames(self, publish):
        """Relay the engine's frames as it makes them (GET /v1/lighting/frames),
        about `lighting_hz` a second, each as `lighting-clock` + `lighting`.
        Returns when the last viewer leaves; raises when the engine has no push stream."""
        connection = http.client.HTTPConnection(urlsplit(self.api_url).netloc, timeout=3)
        relayed, between = threading.Event(), None
        try:
            fps, known = 95, False
            try:
                fps = self.read_engine('/v1/state')['observed']['engine'].get('target_fps') or fps
                known = True
            except (OSError, ValueError, TypeError, KeyError, AttributeError):
                pass
            every = max(1, round(fps / self.lighting_hz))
            headers = {'Authorization': 'Bearer ' + self.token} if self.token else {}
            connection.request('GET', f'/v1/lighting/frames?every={every}', headers=headers)
            response = connection.getresponse()
            if response.status != 200:
                raise OSError(f'Engine has no frame stream ({response.status})')
            lights = layout = event = None
            self.standing = self.own_standing = None    # this stream says them anew
            # The mapped machines' lights are worked out for the moment of each frame relayed. On a PC with none of
            # the engine's own lights its frames come four a second (engine.IDLE_FPS), and that PC's own mapped devices are lit
            # far oftener: there, and only on a PC with such devices, they are worked out between the frames instead
            # (light_between), from this stream's own word and never an earlier one's. A pace the engine did not say
            # is taken for a slow one there.
            if self.owns() and (not known or fps / every < self.lighting_hz / 2):
                between = threading.Thread(target=self.light_between, args=(relayed, 1 / self.lighting_hz), daemon=True, name='viewer-own')
                between.start()
            while True:
                line = response.readline()
                if not line:
                    raise OSError('Engine frame stream ended')
                line = line.rstrip(b'\n')
                if line.startswith(b'event: '):
                    event = line[7:]
                elif line.startswith(b'data: ') and event == b'lights':
                    lights = tuple((device, count) for device, count in json.loads(line[6:]))
                    layout = self.layout_for(lights)
                elif line.startswith(b'data: ') and event == b'deck':
                    self.deck_pushed(line[6:].decode('ascii', 'replace'))
                elif line.startswith(b'data: ') and event == b'beat':
                    try:
                        self.standing = standing_of(json.loads(line[6:]))
                    except ValueError:
                        self.standing = None
                elif line.startswith(b'data: ') and event == b'own':
                    try:                        # what this PC's own mapped devices' lights stand on, in the `beat` event's shape
                        self.own_standing = standing_of(json.loads(line[6:]))
                    except ValueError:
                        self.own_standing = None
                elif line.startswith(b'data: ') and event == b'frame' and layout is not None:
                    number, engine_ms, encoded = line[6:].split(b' ', 2)
                    raw = base64.b64decode(encoded)
                    if len(raw) != (len(lights) + 7) // 8 + 3 * layout['led_total']:
                        continue
                    frame = base64.b64encode(bytes([1]) + bytes.fromhex(layout['revision']) + raw).decode('ascii')
                    clock = {'revision': layout['revision'], 'frame': int(number), 'engine_ms': float(engine_ms)}
                    if not publish(layout, clock, frame):
                        return
                    if between is None:         # the mapped machines' lights at this frame's moment
                        self.light_machines(float(engine_ms))
        finally:
            relayed.set()
            if between is not None:
                between.join(2)
            connection.close()

    def light_machines(self, engine_ms):
        """Send on what the mapped machines show at the moment `engine_ms` (this
        machine's stopwatch in milliseconds): the slaves' lights and this PC's own
        hubs' (`machine-lighting`), and what the slaves' coolers' screens show
        (`machine-screen`). A fault here never costs this PC's own lights."""
        try:
            self.feed.publish_now('machine-lighting', self.machine_lighting(engine_ms))
        except Exception:
            pass
        try:
            self.screen_pictures_at(engine_ms)
            self.feed.publish_now('machine-screen', self.machine_screen(engine_ms))
        except Exception:
            pass

    def light_between(self, stop, period):
        """Until `stop`: light_machines every `period` seconds, for the moment this
        machine's stopwatch shows then (time.monotonic, the clock an engine frame's
        moment is read from). It runs only while the engine's frames come slower than
        the page is lit (push_frames), which then leaves the mapped machines to it."""
        while not stop.wait(period):
            self.light_machines(time.monotonic() * 1000)

    def machine_lighting(self, engine_ms):
        """The `machine-lighting` event for the moment of an engine frame (`engine_ms`,
        this machine's stopwatch in milliseconds): what every slave that follows the
        beat shows then, worked out here by the code the slave runs (follow.py) from
        what the app says a slave makes of the beat. {'machines': [{'machine', 'key',
        'rgb'}]}: `rgb` is base64 of three bytes a light, the lights of that machine's
        devices in the `machines` event, in its order, each device's as its hub has
        them; `key` is that event's `key` for the machine. A slave that is not on the
        line, or shows a test picture, is not in it; neither is any while this PC leads
        nobody. After the slaves, where the app lights this PC's own mapped devices and they
        show a theme: this PC itself, as the machine OWN_MACHINE, worked out the same way
        from what the app says those devices' lights stand on (the keeper's own memory: the
        frame stream's `own`), with the `key` of the `machines` event's `own`. Sent on
        only when it changed (LiveFeed.publish_now)."""
        def lit(number, plan, standing, stills):
            show = engine_ms / 1000 + standing['ahead']
            following = follow.Following(standing['held'])
            looks = plan.get('row_of', {})                      # the machine's own look for each hub's row (stream_machines)
            # a fan Time Warp holds on the theme's picture is drawn on it as it is lit before the
            # make-up, which is what the eye makes of a fan in Time Warp
            rows = {hub: following.frame(show, count, looks.get(hub, follow.plain), plan['held'].get(hub, ()), False, stills)
                    for hub, count in plan['hubs'].items()}
            rgb = b''.join(rows[hub][3 * first:3 * (first + lights)] for hub, first, lights in plan['devices'])
            return {'machine': number, 'key': plan['key'], 'rgb': base64.b64encode(rgb).decode('ascii')}
        standing, machines = self.standing, []
        if standing is not None:
            machines = [lit(number, plan, standing, self.machine_stills) for number, plan in self.machine_plans]
        own, plan = self.own_standing, self.own_plan
        if own is not None and plan is not None:
            machines.append(lit(OWN_MACHINE, plan, own, self.own_stills))
        return {'machines': machines}

    def machine_screen(self, engine_ms):
        """The `machine-screen` event for the moment of an engine frame: which picture
        the screen on a slave's cooler shows then, worked out here as that slave works
        it out (keeper.py, screen_feed): the theme that shows once a change is half
        turned (follow.Following.shown), and of its pictures the frame
        rig.screen_frame names for the show time. {'machines': [{'machine', 'theme',
        'key', 'frame', 'level'}]}: `key` is the `key` of that theme's sheet in
        `machine-screen-pictures`, `frame` a number of the real loop (the page shows
        cell frame // the sheet's `every`), `level` the master's brightness, 0 to 1,
        which that screen is set to. A slave is in it only while it follows the beat
        and its map has a screen cap (kinds.py, `cap`); none is while the theme has no
        picture for the screen, which then shows its own. Nothing of it comes from
        the slave. Sent on only when it changed."""
        standing, machines = self.standing, []
        if standing is not None and self.machine_screens:
            show = engine_ms / 1000 + standing['ahead']
            theme, chosen = follow.Following(standing['held']).shown(show)
            facts = self.sheets.facts(theme)
            if facts is not None:
                key, rate, count = facts
                frame = rig.screen_frame(theme, show, chosen, count, rate) if count > 1 else 0
                level = round(100 * standing['held'][0]['brightness']) / 100     # the whole percent that screen is told
                machines = [{'machine': number, 'theme': theme, 'key': key, 'frame': frame, 'level': level} for number in self.machine_screens]
        return {'machines': machines}

    def screen_pictures_at(self, engine_ms):
        """At the moment of an engine frame: the themes in play for the slaves' cooler
        screens (screen_sheet.in_play, by the show time as machine_screen works it out),
        and when they are others than before, `machine-screen-pictures` sent at once with
        theirs, so a new theme's sheet is there with its beat, ahead of the half turn
        that cuts the screen to it, and an old one is let go once its fade is over."""
        standing = self.standing
        playing = (screen_sheet.in_play(standing['held'], engine_ms / 1000 + standing['ahead'])
                   if standing is not None and self.machine_screens else frozenset())
        if playing != self.screen_play:
            self.screen_play = playing
            if self.machine_screens:
                self.feed.publish_now('machine-screen-pictures', self.stream_screen_pictures())

    def stream_screen_pictures(self):
        """The `machine-screen-pictures` event: {'themes': [a sheet a theme]}
        (screen_sheet.sheet), the pictures a slave's cooler screen shows, shrunk, for
        the page to show the frame `machine-screen` names: of the themes in play only
        (screen_play, screen_pictures_at: the one that stands and those it still fades
        from), so a page never loads every theme's. They are this checkout's own files. Empty
        while no slave with such a screen follows the beat, and until the sheets are
        made (a few seconds, once, on a thread of their own)."""
        if not self.machine_screens:
            return screen_sheet.NO_PICTURES
        return self.sheets.read(self.screen_play)      # read() starts the making all the same, so the sheets are ready early

    def color_delay(self, interval):
        """Seconds until the next colour sample: half-periods of the engine's
        fan report, just after each, so fans are seen fresh at the same rate."""
        if self.report is None:
            return interval
        half, now = self.report_period / 2, time.time()
        if not 0 <= now - self.report < 2:
            return interval
        target = self.report + REPORT_LEAD
        while target <= now + .002:
            target += half
        return min(interval + .02, target - now)

    def read_engine(self, path):
        headers = {'Authorization': 'Bearer ' + self.token} if self.token else {}
        try:
            with urlopen(Request(self.api_url + path, headers=headers), timeout=2) as response:
                return json.load(response)
        except http.client.HTTPException as error:   # a reply cut short (rgb-app restarting)
            raise OSError(f'Engine reply failed: {error!r}') from error

    def press(self, press):
        """A press on the drawn deck, already checked (deck_press.parse's own
        dict), to the lighting app's POST /v1/deck/press in a request built
        here: never a caller's bytes, sent once, waited for PRESS_WAIT_S at
        most. (status, answer) as the contract has it: the app's own 200
        {ok: true}, 422 refused, 429 busy or 503 unavailable; anything else,
        or no answer in time, is 503 unavailable. Never sent again."""
        headers = {'Content-Type': 'application/json'}
        if self.token:
            headers['Authorization'] = 'Bearer ' + self.token
        request = Request(self.api_url + '/v1/deck/press', data=json.dumps(press, separators=(',', ':')).encode(),
                          headers=headers, method='POST')
        try:
            with urlopen(request, timeout=PRESS_WAIT_S) as response:
                accepted = response.status == 200 and json.loads(response.read(1024)) == {'ok': True}
            return (200, {'ok': True}) if accepted else (503, deck_press.answer('unavailable'))
        except HTTPError as error:
            error.close()
            code = {422: 'refused', 429: 'busy'}.get(error.code, 'unavailable')
            return deck_press.CODES[code], deck_press.answer(code)
        except (OSError, ValueError, http.client.HTTPException):
            return 503, deck_press.answer('unavailable')

    def order(self, order):
        """An order from the mapper, already checked (map_order.parse's own dict), to
        the lighting app's POST /v1/machines/order in a request built here: never a
        caller's bytes, sent once. An order for this PC itself goes the same way and
        no other: the app does it on this PC's own map. (status, answer) as the contract has it: the
        app's own 200 {ok: true}, 422 refused, 429 busy or 503 unavailable; anything
        else, or no answer in time, is 503 unavailable. Never sent again. The
        viewer's own orders (map_order.OWN) are kept here and never sent (say_size).
        On a PC whose config names no part of parts.MAPPED, an order for this PC itself is
        no order, as it was before there was one: 422 refused, and nothing is sent."""
        if order['machine'] == OWN_MACHINE and not self.owns():
            return 422, map_order.answer('refused')
        if order['order'] in map_order.OWN:
            return self.say_size(order)
        headers = {'Content-Type': 'application/json'}
        if self.token:
            headers['Authorization'] = 'Bearer ' + self.token
        request = Request(self.api_url + '/v1/machines/order', data=json.dumps(order, separators=(',', ':')).encode(),
                          headers=headers, method='POST')
        try:
            with urlopen(request, timeout=PRESS_WAIT_S) as response:
                accepted = response.status == 200 and json.loads(response.read(1024)) == {'ok': True}
            return (200, {'ok': True}) if accepted else (503, map_order.answer('unavailable'))
        except HTTPError as error:
            error.close()
            code = {422: 'refused', 429: 'busy'}.get(error.code, 'unavailable')
            return map_order.CODES[code], map_order.answer(code)
        except (OSError, ValueError, http.client.HTTPException):
            return 503, map_order.answer('unavailable')

    def say_size(self, order):
        """map_order's `size`: how big one fan is, the owner's word, kept here for drawing
        and for the deck's fans gauge, which the app reads from the same file (Sizes,
        fan_speeds.Second), and sent to no one. Checked again here as a slave checks what it is told:
        it is kept only for a fan (MAP_FANS) that the slave named told this master it has,
        or, for this PC itself, that the app says is on its own map;
        anything else is refused and keeps nothing. (status, answer) as for any order:
        busy past the mapper's rate, unavailable while the app cannot say what that
        slave, or this PC, has or the file cannot be written."""
        if not self.own_rate.take():
            return map_order.CODES['busy'], map_order.answer('busy')
        if order['machine'] == OWN_MACHINE:          # a fan of this PC's own map, as the app tells it
            own = self.read_own()
            told = None if own is None else own['map']
        else:
            told = next((one['map'] for one in self.read_machines()['machines'] if one['machine'] == order['machine']), None)
        if told is None:
            return 503, map_order.answer('unavailable')
        if not any(device['name'] == order['device'] and device['kind'] in MAP_FANS for device in told['devices']):
            return 422, map_order.answer('refused')
        try:
            kept = self.sizes.say(order['device'], order['size'])
        except OSError:
            return 503, map_order.answer('unavailable')
        return (200, {'ok': True}) if kept else (422, map_order.answer('refused'))

    def read_machines(self):
        """This master's slaves as the mapper sees them (the app's GET /v1/machines),
        rebuilt here field by field; {'machines': []} while the app is unreachable.
        For the mapper's page each slave's map also comes drawn (`drawn`, see
        drawn_map): the places its kind of case has and where every light of its
        placed devices is, worked out here by the same code its looks will use.
        Each device also says `size`, which is not the slave's: kept here (Sizes),
        a fan's size in millimetres, 120 unless said, None for one that is no fan."""
        try:
            listed = self.read_engine('/v1/machines')['machines']
            machines, said = [], self.sizes.read()
            for one in listed[:len(map_order.MACHINES)]:
                told = told_of(one['map'], said)
                machines.append({'machine': str(one['machine']), 'live': bool(one['live']),
                                 'map': told, 'drawn': None if told is None else drawn_map(told)})
        except (OSError, ValueError, KeyError, TypeError):
            machines = []
        # On a PC whose config names a part of parts.MAPPED, and on no other, the answer also has `own`: this PC's own
        # mapped devices in the same shape (read_own), for the mapper's page to map them as it maps a slave's; None while
        # the app does not say.
        return {'machines': machines, 'own': self.read_own()} if self.owns() else {'machines': machines}

    def owns(self):
        """Whether this PC's config names a part that brings devices onto its own map
        (parts.mapped) as it stands: the app then lights them, and the page draws them.
        Looked at again every OWNS_EVERY seconds. False for a viewer told of no PC, and
        while what the PC has cannot be said."""
        at, owned = self.owned
        if at is None or not 0 <= time.monotonic() - at < OWNS_EVERY:
            try:
                has = self.has() if callable(self.has) else self.has
                owned = has is not None and shelf.mapped(has['parts'])
            except Exception:
                owned = False
            self.owned = (time.monotonic(), owned)
        return owned

    def read_own(self):
        """This PC's own mapped devices as the app tells of them (its GET /v1/own), rebuilt
        here field by field as a slave is in read_machines: {'machine': OWN_MACHINE, 'live':
        the app lights them now, 'follows': whose settings light them ('own', 'master', or
        None for the still colour or nothing), 'map': None until the app has looked at what
        is plugged in, else this PC's own map as a slave's is told, each device with its
        `size`, 'drawn': drawn_map of it}. None on a PC whose config names no part of
        parts.MAPPED (the app is then not asked), and while the app cannot be read or says
        it lights none."""
        if not self.owns():
            return None
        try:
            own = self.read_engine('/v1/own')['own']
            if own is None:
                return None
            told = told_of(own['map'], self.sizes.read())
            return {'machine': OWN_MACHINE, 'live': bool(own['live']), 'follows': own['follows'] if own['follows'] in ('own', 'master') else None,
                    'map': told, 'drawn': None if told is None else drawn_map(told)}
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def read_lighting(self):
        """The engine's lighting and the layout that describes it; {} while unreachable."""
        try:
            lighting = self.read_engine('/v1/lighting')
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            lighting = {}
        lights = engine_lights(lighting)
        if lights is None:
            lighting = {}
        else:
            self.lights = lights
            reported = lighting.get('fan-1', {}).get('observed', {}).get('updated_unix') if isinstance(lighting.get('fan-1'), dict) else None
            if type(reported) is float and math.isfinite(reported):
                if self.report is not None and .15 < reported - self.report < .5:
                    self.report_period += (reported - self.report - self.report_period) * .2
                self.report = reported
        return lighting, self.layout_for(self.lights)

    def stream_colors(self):
        lighting, layout = self.read_lighting()
        try:
            legacy = compact_colors(fan_snapshot(lighting))
        except (ValueError, TypeError, AttributeError, KeyError):
            legacy = compact_colors(fan_snapshot({}))
        # The layout goes first so a reader always holds it before a frame packed with it.
        # The sampled frame is made only if the feed sends it (LiveFeed._run): never while
        # the engine's frames are pushed, which is nearly always.
        return {'colors': legacy, 'lighting-layout': layout,
                'lighting': partial(lighting_frame, layout, lighting), 'lighting-state': lighting_state(layout, lighting)}

    def stream_motion(self):
        """The `motion` event. Its /v1/state read also keeps the lights' scene for the
        `screen` event (None while the engine cannot be read), so that needs no read of its own,
        and the revision of the deck's stills, so `deck` reads the engine only when they change."""
        try:
            state = self.read_engine('/v1/state')
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            state = None
        self.scene = saver_scene(state)
        self.deck_named = deck_revision(state)
        try:
            return motion_snapshot(state if state is not None else {})
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            return motion_snapshot({})

    def stream_deck(self):
        """The `deck` event: the engine's stills of the deck's key pictures, fetched
        (GET /v1/deck) only when a revision not fetched yet is named: by /v1/state,
        looked at every second, or sooner by the engine's frame stream (deck_pushed).
        Not present while the engine cannot be read or has no stills of its deck."""
        with self.deck_lock:
            if self.deck_named is None:
                self.deck = NO_DECK
            elif self.deck_named != self.deck['revision']:
                try:
                    self.deck = deck_event(self.read_engine('/v1/deck'))
                except (OSError, ValueError, TypeError, AttributeError, KeyError):
                    pass                    # asked again next second
            return self.deck

    def deck_pushed(self, revision):
        """The engine's frame stream named the revision of its deck stills (at its
        start and the moment they change): when it is not the one sent last, the
        same `deck` event the next one-second look would send goes now. The fetch
        happens on a thread of its own (_deck_now), never on the frames' relay."""
        if revision and revision != self.deck['revision']:
            self.deck_named = revision
            if not self.deck_news.is_set():
                self.deck_news.set()
                threading.Thread(target=self._deck_now, daemon=True, name='viewer-deck').start()

    def _deck_now(self):
        self.deck_news.clear()
        self.feed.publish_now('deck', self.stream_deck())

    def stream_deck_screen(self):
        """The `deck-screen` event, read once a second while a page watches and only
        while the deck is there: its screen as the engine last drew it, as one small
        still (GET /v1/deck/screen); sent on only when it changed."""
        if not self.deck['present']:
            self.deck_screen = NO_DECK_SCREEN
        else:
            try:
                self.deck_screen = deck_screen_event(self.read_engine('/v1/deck/screen'))
            except (OSError, ValueError, TypeError, AttributeError, KeyError):
                pass                    # the last one stays until the next read
        return self.deck_screen

    def stream_machines(self):
        """The `machines` event: every paired slave's placed devices as the 3D view draws
        them in that slave's case, from the map the slave last told (leading.py asks for
        it once a minute). {'machines': [{'machine', 'live', 'case', 'devices': [{'name',
        'kind', 'lights', 'place', 'layer', 'air', 'size', 'at', 'up', 'lit', 'out',
        'rings', 'colours'}], 'key'}]}: `size` is read_machines' (a fan's, kept here);
        `at` to `rings` are drawn_map's pose; `colours` is the
        device's lights one by one while a "split" test shows it there, else None; `key`
        names these devices and their counts (lights_plan), and a `machine-lighting`
        frame for them carries the same. What a slave shows of a theme is in that other
        event, frame by frame. Nothing that changes by itself is in this one, so it is
        sent again only when a map or a size does. Empty while the app cannot be read.

        On a PC whose config names a part of parts.MAPPED the event also has `own`: this PC's
        own mapped devices, drawn in the main place of the page as a slave is beside it
        (own_entry), or None while the app does not say. Any other PC's event has no such name."""
        try:
            said = self.read_machines()
            listed = said['machines']
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            self.machine_plans = self.machine_screens = ()
            self.own_plan = None
            return {'machines': []}
        machines, plans, screens = [], [], []
        for one in listed:
            told, drawn = one['map'], one['drawn']
            devices = shown_devices(told, drawn)
            plan = lights_plan(told['devices'] if told else (), {device['name'] for device in devices})
            machines.append({'machine': one['machine'], 'live': one['live'], 'case': told['case'] if told else '', 'devices': devices,
                             'key': plan['key']})
            # Its lights are drawn from the beat only while it follows it: on the line, with no test picture standing.
            if one['live'] and told and told['test'] == '' and devices:
                plan['row_of'] = self.rows_of(one['machine'], told)
                plans.append((one['machine'], plan))
            # Its cooler's screen shows the theme's picture for as long as it follows the beat, test picture or not.
            if one['live'] and told and any(device['kind'] == SCREEN_CAP for device in told['devices']):
                screens.append(one['machine'])
        self.machine_plans, self.machine_screens = tuple(plans), tuple(screens)
        if 'own' not in said:
            self.own_plan = None
            return {'machines': machines}
        own, self.own_plan = self.own_entry(said['own'])
        return {'machines': machines, 'own': own}

    def own_entry(self, one):
        """(`own` of the `machines` event, where its devices are in its rows): this PC's
        own mapped devices as the 3D view draws them, in a slave's shape: {'machine':
        OWN_MACHINE, 'live', 'follows' (read_own), 'mapped': the app has looked at what is
        plugged in and tells a map, 'case', 'test': the test picture that stands on them, or '',
        'devices': shown_devices of every device that has lights (one nobody has placed
        yet without a pose: it is lit and listed, and drawn nowhere), 'key'}. Its
        cooler's screen is not in `machine-screen`: the app shows no picture on it, so
        the real one shows its own and the drawn one stays dark. (None, None) while the
        app does not say. The second is None while they show no theme (not lit, the
        still colour, a test picture): no frame of colours is then made for them.
        `one` is read_own's word."""
        if one is None:
            return None, None
        told = one['map']
        devices = shown_devices(told, one['drawn'], every=True)
        plan = lights_plan(told['devices'] if told else (), {device['name'] for device in devices})
        entry = {'machine': OWN_MACHINE, 'live': one['live'], 'follows': one['follows'], 'mapped': told is not None,
                 'case': told['case'] if told else '', 'test': told['test'] if told else '', 'devices': devices, 'key': plan['key']}
        if not (one['live'] and one['follows'] and told and told['test'] == '' and devices):
            return entry, None
        plan['row_of'] = self.rows_of(OWN_MACHINE, told)
        return entry, plan

    def rows_of(self, number, told):
        """A slave's look for each of its hubs' rows, {a hub's letters: follow.picture's
        `row_of`}: the code that slave lights itself by (rig.py), on the map it told, so
        the page shows what its real lights show. Made again only when its map changed.
        Empty when it cannot be made: the page then shows the plain picture. This copy is
        asked at the moments of this PC's frames and the slave's own at those of its
        hubs: a frame the look cannot give is the plain picture at that show time in
        both, whatever either was asked before (rig.Machine.row)."""
        try:
            said = json.dumps([told['case'], told['devices']], sort_keys=True, default=str)
            kept = self.machine_looks.get(number)
            if kept is None or kept[0] != said:
                kept = self.machine_looks[number] = (said, rig.Machine(rig.told_lights(told)))
            hubs = {}
            for device in told['devices']:
                hubs.setdefault(device['name'].split('-')[0], []).append(device['name'])
            return {hub: rig.row_of(kept[1], names) for hub, names in hubs.items()}
        except Exception:
            return {}

    def stream_layout(self):
        try:
            with self.layout_lock:
                return validate_layout(json.loads(self.layout_path.read_text()))
        except (OSError, ValueError, TypeError):
            return {'error': 'Saved layout unavailable'}

    def server_close(self):
        self.feed.close()
        super().server_close()


def _length(text):
    """A Content-Length as HTTP writes it: plain digits, at most 12, the spaces and tabs
    round them the header's own; None for anything else. int() would also take '+26',
    '2_6', other white space round it or another script's digits. It is the app's rule
    (api._length), written again here because the app's module would bring the scenes
    into the viewer; tests/test_fan_map.py holds the two alike."""
    text = text.strip(' \t')
    return int(text) if text.isascii() and text.isdigit() and len(text) <= 12 else None


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(3)

    def log_message(self, *_):
        pass

    def security_headers(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        frames = "'self'" + ''.join(' ' + origin for origin in self.server.frame_origins)
        self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors " + frames + "; base-uri 'none'")

    def reply(self, status, body, content_type='application/json'):
        if not isinstance(body, bytes):
            body = json.dumps(body, allow_nan=False, separators=(',', ':')).encode()
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.security_headers()
        self.end_headers()
        self.wfile.write(body)

    def local_request(self):
        if self.server.access_token:
            expected = 'Bearer ' + self.server.access_token
            if not hmac.compare_digest(self.headers.get('Authorization', '').encode(), expected.encode()):
                self.reply(401, {'error': 'Viewer Bearer token required'})
                return False
            return True
        host = urlsplit('//' + self.headers.get('Host', '')).hostname
        origin = self.headers.get('Origin')
        if host not in ('127.0.0.1', 'localhost', '::1') or (origin and origin != 'http://' + self.headers.get('Host')):
            self.reply(403, {'error': 'Local access only'})
            return False
        return True

    def mapper_request(self):
        """The mapper's own door: only a page this viewer itself served, in a browser
        on this machine. So the caller is on this machine (a loopback address), the
        request names this viewer by a local name, and it carries this viewer's own
        origin: a browser sends that with every POST, another site's page would
        carry its own, and Home Assistant's server, which may press the drawn deck,
        sends none and is refused here."""
        try:
            local = ipaddress.ip_address(self.client_address[0]).is_loopback
        except ValueError:
            local = False
        host = urlsplit('//' + self.headers.get('Host', '')).hostname
        if not local or host not in ('127.0.0.1', 'localhost', '::1') or self.headers.get('Origin') != 'http://' + self.headers.get('Host', ''):
            self.reply(403, {'error': "The mapper works only in a browser on this machine, on this viewer's own page"})
            return False
        return True

    def static_reply(self, filename, content_type):
        """A file of this folder (`filename`), or a whole path (a theme's copy, own_assets), read
        again when it changes."""
        path = Path(__file__).parent / filename
        try:
            stamp = path.stat()
        except OSError:                         # a theme's copy taken away since the viewer started
            self.reply(404, {'error': 'Not found'})
            return
        with self.server.asset_lock:
            cached = self.server.asset_cache.get(filename)
            version = (stamp.st_mtime_ns, stamp.st_size)
            if cached is None or cached[0] != version:
                raw = path.read_bytes()
                cached = (version, raw, gzip.compress(raw, mtime=0))
                self.server.asset_cache[filename] = cached
        self.kept_reply(cached, content_type)

    def written_reply(self, text, content_type):
        """A module the viewer writes itself (ASSETS), answered as a file of the page's is, with the
        same headers: a browser, and a parent that passes the page through, keep it and ask about
        it again as they do the files."""
        raw = text.encode('ascii')
        self.kept_reply((None, raw, gzip.compress(raw, mtime=0)), content_type)

    def kept_reply(self, cached, content_type):
        """Answer with what a browser may keep and must ask about again. `cached`: (its version,
        its bytes, the same packed by gzip)."""
        encodings = [item.strip().lower() for item in self.headers.get('Accept-Encoding', '').split(',')]
        def accepts_gzip(item):
            parts = [part.strip() for part in item.split(';')]
            if parts[0] != 'gzip':
                return False
            try:
                return all(float(part[2:]) > 0 for part in parts[1:] if part.startswith('q='))
            except ValueError:
                return False
        compress = any(accepts_gzip(item) for item in encodings)
        body = cached[2 if compress else 1]
        etag = '"' + hashlib.sha256(body).hexdigest() + '"'
        unchanged = etag in [value.strip() for value in self.headers.get('If-None-Match', '').split(',')]
        self.send_response(304 if unchanged else 200)
        self.send_header('ETag', etag)
        self.send_header('Cache-Control', 'private, no-cache')
        self.send_header('Vary', 'Accept-Encoding')
        self.security_headers()
        if not unchanged:
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(body)))
            if compress:
                self.send_header('Content-Encoding', 'gzip')
        self.end_headers()
        if not unchanged:
            self.wfile.write(body)

    def stream_reply(self):
        self.server.feed.subscribe()
        try:
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.send_header('Cache-Control', 'no-store, no-transform')
            self.send_header('X-Accel-Buffering', 'no')
            self.security_headers()
            self.end_headers()
            self.wfile.write(b'retry: 1500\n\n')
            self.wfile.flush()
            cursor, heartbeat = 0, 0
            while True:
                updates, color_age, closed = self.server.feed.wait(cursor)
                if closed:
                    return
                for revision, name, value in updates:
                    self.wfile.write(event_bytes(name, value))
                    cursor = max(cursor, revision)
                if time.monotonic() - heartbeat >= 1:
                    self.wfile.write(event_bytes('heartbeat', {'colors_age_ms': color_age}))
                    heartbeat = time.monotonic()
                self.wfile.flush()
        except (OSError, ConnectionError):
            pass
        finally:
            self.server.feed.unsubscribe()

    def do_GET(self):
        if not self.local_request():
            return
        path = urlsplit(self.path).path
        if path in ('/', '/index.html'):
            self.static_reply('fan-map.html', 'text/html; charset=utf-8')
        elif path == '/case/':
            self.send_response(302)
            query = urlsplit(self.path).query
            self.send_header('Location', '../case' + ('?' + query if query else ''))
            self.send_header('Content-Length', '0')
            self.end_headers()
        elif path == '/case':
            self.static_reply('case-view.html', 'text/html; charset=utf-8')
        elif path == '/map':
            self.static_reply('machine-map.html', 'text/html; charset=utf-8')
        elif path == '/api/machines':
            self.reply(200, self.server.read_machines())
        elif path in ASSETS:
            if callable(ASSETS[path]):          # written here, from checked data: no file is read for it
                self.written_reply(ASSETS[path](), 'text/javascript; charset=utf-8')
            else:
                self.static_reply(ASSETS[path], 'text/javascript; charset=utf-8')
        elif path.startswith('/assets/case-screen-') and path in (copies := own_assets()):
            self.static_reply(copies[path], 'text/javascript; charset=utf-8')     # a theme of this PC's own's copy, from its folder
        elif path == '/health':
            self.reply(200, {'status': 'ok', 'service': 'rgb-viewer', 'api_version': 1})
        elif path == '/api/viewer':
            self.reply(200, {'api_version': 1, 'hardware_access': 'read-only-and-deck-presses', 'viewer': '/case',
                            'press': {'url': '/api/press', 'method': 'POST', 'access': 'local-only'},
                            'mapper': {'page': '/map', 'machines': '/api/machines',
                                       'order': {'url': '/api/map', 'method': 'POST', 'access': 'this-machine-own-page-only'}},
                            'embed': '/case?embed=1', 'health': '/health', 'topology': '/api/topology',
                            'layout': '/api/layout', 'lighting': '/api/fans', 'telemetry': '/api/motion',
                            'stream': {'url': '/api/stream', 'transport': 'server-sent-events',
                                       'color_encoding': 'rgb8-base64-v1', 'color_hz_max': 8, 'lighting_hz_max': self.server.lighting_hz or 8, 'telemetry_hz': 1,
                                       'lighting': {'layout_event': 'lighting-layout', 'frame_event': 'lighting',
                                                    'state_event': 'lighting-state', 'clock_event': 'lighting-clock', 'encoding': LIGHTING_FORMAT,
                                                    'snapshot': '/api/lighting'},
                                       'usb_event': 'usb', 'memory_event': 'memory', 'gpus_event': 'gpus', 'cpu_event': 'cpu',
                                       'screen_event': 'screen', 'display_event': 'display',
                                       'deck_event': 'deck', 'deck_screen_event': 'deck-screen', 'machines_event': 'machines', 'machine_lighting_event': 'machine-lighting',
                                       'machine_screen_event': 'machine-screen', 'machine_screen_pictures_event': 'machine-screen-pictures',
                                       'legacy_events': ['colors']},
                            'authentication': 'bearer' if self.server.access_token else 'loopback-only'})
        elif path == '/api/topology':
            # `fans` is the twelve-fan layout's own, the same on every PC (the layout editor reads
            # it). `desk` is what the 3D page builds on this PC.
            topology = {'fans': [{key: value for key, value in fan.items() if key not in ('status', 'colors')}
                                 for fan in fan_snapshot({})['fans']]}
            desk = self.server.desk()
            if desk is not None:
                topology['desk'] = desk
            self.reply(200, topology)
        elif path == '/api/stream':
            self.stream_reply()
        elif path == '/api/layout':
            try:
                with self.server.layout_lock:
                    layout = json.loads(self.server.layout_path.read_text()) if self.server.layout_path.exists() else None
                if layout is not None:
                    validate_layout(layout)
                self.reply(200, layout)
            except (OSError, ValueError) as error:
                self.reply(503, {'error': 'Saved layout cannot be read: ' + str(error)})
        elif path == '/api/fans':
            try:
                self.reply(200, fan_snapshot(self.server.read_engine('/v1/lighting')))
            except (OSError, ValueError, TypeError, AttributeError):
                self.reply(503, {**fan_snapshot({}), 'error': 'Engine unavailable'})
        elif path == '/api/lighting':
            lighting, layout = self.server.read_lighting()
            state = lighting_state(layout, lighting)['devices']
            devices = {}
            for device in layout['devices']:
                observed, _ = light_fields(lighting, device['id'])
                colors = observed.get('rendered_colors')
                live = observed.get('status') == 'ok' and valid_pixels(colors, device['led_count'])
                devices[device['id']] = {**state[device['id']], 'colors': colors if live else None}
            self.reply(200 if lighting else 503, {'layout': layout, 'devices': devices})
        elif path == '/api/motion':
            try:
                self.reply(200, motion_snapshot(self.server.read_engine('/v1/state')))
            except (OSError, ValueError, TypeError, AttributeError):
                self.reply(503, {**motion_snapshot({}), 'error': 'Fan telemetry unavailable'})
        else:
            self.reply(404, {'error': 'Not found'})

    def do_PUT(self):
        if not self.local_request():
            return
        if urlsplit(self.path).path != '/api/layout':
            self.reply(404, {'error': 'Not found'})
            return
        try:
            lengths = self.headers.get_all('Content-Length', [])
            if len(lengths) != 1 or self.headers.get('Transfer-Encoding'):
                raise ValueError('Supply one Content-Length')
            length = _length(lengths[0])
            if length is None:
                raise ValueError('Supply the Content-Length in plain digits')
            if not 0 < length <= 16384 or self.headers.get_content_type() != 'application/json':
                raise ValueError('Supply a JSON layout of at most 16 KiB')
            value = validate_layout(json.loads(self.rfile.read(length)))
            with self.server.layout_lock:
                atomic_json(self.server.layout_path, value)
            self.reply(200, {'status': 'saved'})
        except (ValueError, TypeError) as error:
            self.reply(422, {'error': str(error)})
        except OSError:
            self.reply(503, {'error': 'Layout could not be saved'})

    def do_POST(self):
        """A press on the drawn Stream Deck: from this viewer's own page (same
        origin), or from Home Assistant's server, which sends no Origin (a local
        request either way, local_request; with a viewer token, its bearer).
        Checked again here by the contract's body rules (deck_press.parse: 422
        refused otherwise; a request without one Content-Length in plain digits
        (_length), or over 256 bytes, unread; never one for its content type
        alone) and forwarded as a request built here."""
        if not self.local_request():
            return
        path = urlsplit(self.path).path
        if path not in ('/api/press', '/api/map'):
            self.reply(404, {'error': 'Not found'})
            return
        # An order from the mapper (map_order.py) has a narrower door than a press, and
        # the same body rules; it is forwarded the same way, but for the viewer's own
        # (map_order.OWN: a fan's size), which only this door takes and order() keeps here.
        if path == '/api/map' and not self.mapper_request():
            return
        contract, forward = (deck_press, self.server.press) if path == '/api/press' else (map_order, self.server.order)
        read = partial(map_order.parse, own=True) if contract is map_order else contract.parse
        asked = None
        try:
            lengths = self.headers.get_all('Content-Length', [])
            length = (_length(lengths[0]) or 0) if len(lengths) == 1 and not self.headers.get('Transfer-Encoding') else 0
            if 0 < length <= contract.MAX_BODY:
                raw = self.rfile.read(length)
                asked = read(raw) if len(raw) == length else None
        except (ValueError, RecursionError):
            asked = None
        self.reply(*(forward(asked) if asked is not None else (422, contract.answer('refused'))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=27602)
    parser.add_argument('--api-url', default='http://127.0.0.1:27600')
    parser.add_argument('--token-file', type=Path)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--access-token-file', type=Path, help='Viewer token for an authenticated HA-side proxy')
    parser.add_argument('--frame-origin', action='append', default=[], help='Exact additional origin allowed to embed the viewer')
    parser.add_argument('--lighting-hz', type=float, default=LIGHTING_HZ,
                        help='Pushed lighting frames a second; 0 samples the engine instead')
    args = parser.parse_args()
    source = urlsplit(args.api_url)
    if source.scheme != 'http' or source.hostname not in ('127.0.0.1', 'localhost', '::1'):
        parser.error('--api-url must be a local HTTP address')
    token = args.token_file.read_text().strip() if args.token_file else None
    access_token = args.access_token_file.read_text().strip() if args.access_token_file else None
    # until the engine has said its own lights: those of the parts this PC's config names (parts.py)
    lights = tuple(shelf.lights(config.get()['parts']).items())
    with Server((args.host, args.port), args.api_url, token, access_token=access_token, frame_origins=args.frame_origin,
                lighting_hz=args.lighting_hz, lights=lights, has=has_now) as server:
        print(f'Fan LED map: http://{args.host}:{server.server_port}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
