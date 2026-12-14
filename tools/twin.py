#!/usr/bin/env python3
"""The 3D copy as a canvas: light what you like on the drawn machines, and get pictures back.

    python3 tools/twin.py map [--every-part]
    python3 tools/twin.py look PAINT.json --out DIR [--views desk,second,pc] [--every-part]

For whoever designs a theme (docs/THEMES.md, its first rule: the
designer is handed the map itself and the 3D copy to paint on, never a description).

Both describe this PC as its own config and its own build have it, whatever it has and
however its devices are plugged in (pc_of): the lights of the parts its config names, on a
page that draws what those parts bring and what its build names, placed where its build
puts them. With --every-part they describe the PC that has every part and every drawing
instead: every light the project knows, with the twelve fans, on a page with every drawing
and the other PC, and no map of its own. That PC is nobody's; it is there for work on the
project's own themes, and only when it is asked for by name.

`map` prints, as JSON, what the code holds right now: this PC's lights (`this`: each
light's name and count; where it has the part `twelve-fans`, its twelve fans as the themes
paint on them, linkmap.py, and as the 3D view stands them, the saved layout); what of this
PC is mapped (`own`; own_map is the one place that says what is): on a PC whose config names
a part that brings devices onto its own map (parts.MAPPED: its own iCUE LINK hubs, fans on a
plug of its board's light chip), the map of those devices, however each is plugged in, as
the app makes it from what it last found plugged in (found.json) and where the mapper's page
put each (devices.json), and where nothing of it is mapped yet, no map and a line of words
that says so and why;
for every slave this PC is paired with, the map that slave last told (written down by
leading.py); each map drawn by the code the 3D view draws it with (fan_map.drawn_map):
every place of its case, every device, and where each of its lights is in the case's
millimetres; and the fans' sizes the owner said on the mapper (beside the layout).
Nothing is asked of the app, a hub or a slave for it.

Beside that, `map` gives where each light the 3D page draws shows, as numbers read off the
page as it runs (`lights as the 3D page draws them`, PAGE): it stands the page up as `look`
does, with nothing lit, and asks the page itself (case-view.js, window.__case) once the
page has the lights' layout. All of it is in one frame, the page's own: millimetres, from
the middle of the floor under the case in the page's main place (this PC's), +x toward that
case's front, +y up, +z toward its glass side, the floor and the desk at y = 0; this PC's
build gives its places and poses in the same (orchestratorgb/pc/build.py). In it: for each
light of this PC the page draws (the keyboard's keys by the layout's names and its bar's
blocks, the deck's keys and dial rings, the mouse, the mouse pad, the headset stand, the
strip on the case's front and the power button's ring, the lit sticks' bars), each of its
single lights in its own order as the spots of the drawing where it shows; this PC's lights
the page does not draw, and why; where the page stands the twelve fans, the middle of each;
and each mapped PC the page stands (this PC's own map's in the main place, the first
slave's on the desk), where its case stands and its map's lights (`drawn`) moved into the
same frame; and each screen the page shows a picture on (the monitor's, the deck's screen
and its twelve keys, the round screen on the first slave's cooler), where its picture
stands, corner by corner. Where the twelve fans' lights sit round each fan for a theme is linkmap.py's,
the engine's answer, not the page's drawing (docs/THEMES.md), so
none of those is given there. Standing the page takes some seconds and a browser on the
display card, as `look` does (run it under a memory cap, AGENTS.md, "Checking"); where the
page cannot be read (the picture tools are not there, no display card, the screen saver
shows or starts, the page does not stand or does not say), the rest is printed as ever and
that part is one line saying why.

`look` shows a painting on the real 3D page and takes pictures of it. It stands up the
viewer by itself on a spare port, with nothing behind it but what was painted: no app,
no hub, no slave is asked or told anything, and the live page is not touched. PAINT.json:

    {"frames": [{"this":   {"fan-1": [[255, 0, 0], ...], "keyboard": [0, 40, 255]},
                 "second": {"AB12-3": [[0, 255, 0], ...], "34CD-13": [255, 255, 255]},
                 "own":    {"EF56-1": [[255, 90, 0], ...], "EF56-13": [255, 255, 255]}}]}

`this` names this PC's lights (the names `map` prints), `second` the first slave's
devices (by the names of its map), `own` the devices of this PC's own map (by its names:
on its hubs, on a plug of its board's light chip), painted as a slave's are; where nothing
of this PC is mapped yet, `own` is refused with the words `map` prints. A light's colours are one [r, g, b] for each of
its lights in its own order, or one [r, g, b] for all of them. Whatever is not named is
dark, and a name the map does not have is refused. One file may hold many frames (a theme
at second 0, 0.5, 1, ...); each gets its pictures, named f000-<view>.png, f001-<view>.png,
... in DIR. A file without "frames" is one frame.

Views are the page's own tabs: pc, front and back (this PC in the page's main place: the
FRAME 5000D with its twelve fans, or, where this PC has devices on its own map, the case its
own map names, with those devices where the map puts each), second and second-front
(the slave: through its glass as seen from the chair, and its front and board side), desk,
screen, keyboard and mouse. The page has the tabs of what it draws: a view it has no tab
for is refused. Without --views: pc, desk and second, each where the page has that tab
(views_of). A page that draws nothing has no tab, and `look` says so and draws nothing.

The pictures are drawn by headless Chromium, driven by playwright-core under node, both
taken from the project's own folder for them (orchestratorgb/pc/pictures.py: `python3 -m
orchestratorgb.pc.pictures` says whether they are there, and `python3 -m orchestratorgb.pc.pictures install` puts
them there); the tool hands their two paths to tools/twin_shot.mjs in TWIN_PLAYWRIGHT and
TWIN_CHROMIUM. Where one is missing, it says what that command says and draws nothing. They
are drawn on the display card (.claude/skills/verify/SKILL.md), the card a monitor is plugged into,
found when the tool runs (display_card); where no card is one, the tool says so and draws
nothing. Another card is drawn on only when the environment names it (NAMED_CARD, as DRI_PRIME
names a card): tools/theme.py does, for a spare card that holds nothing, so that several
pictures can be drawn at once; this file never chooses one. While the screen saver shows, the tool waits for it to end rather than draw beside
it, and while it draws it looks again about once a second (here and in
tools/twin_shot.mjs): if the screen saver starts, it stops, says so, and keeps the
pictures of the frames done.
"""
import argparse
import base64
import glob
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))        # the repository
from orchestratorgb.link import beat, leading, pair
from orchestratorgb.pc import build, config, pictures
from orchestratorgb.page import drawings, fan_map
from orchestratorgb.map import linkmap, machine      # noqa: E402
from orchestratorgb.devices import parts as shelf      # noqa: E402
from orchestratorgb.pc.found import record_file      # noqa: E402
from orchestratorgb.engine.state import LIGHTS, STATE_DIR      # noqa: E402

LOOP = '127.0.0.1'
VIEWS = ('pc', 'front', 'back', 'second', 'second-front', 'desk', 'screen', 'keyboard', 'mouse')
SHOOTER = Path(__file__).with_name('twin_shot.mjs')
DRM = '/sys/class/drm'      # where the kernel lists the graphics cards
SETTLE = 2.5            # seconds a new frame stands before its pictures: the sampler, the stream, and the page's own easing of a light
LOOK = 1.0              # seconds between two looks at the screen saver while the page is drawn
FIELDS = ('name', 'kind', 'lights', 'place', 'facing', 'turn', 'layer', 'air')      # a device of a map (beat.device)
PAGE = 'lights as the 3D page draws them'       # what `map` reads off the page itself (on_page)
READ_FOR = 150          # seconds the page has, from the shooter's start, to stand and say where its lights are
# `look`'s views where none are asked, each where the page has that tab (views_of), and what stands in the page's
# main place, where its pc tab looks: the FRAME 5000D, or this PC as its own map has it (case-desk.js, deskPlan).
DEFAULT_VIEWS = ('pc', 'desk', 'second')
MAIN_PLACE = ('frame-5000d', 'own-pc')
EVERY_PART = ('the PC that has every part and every drawing, in place of this PC as its config and its build have it: '
              "it is nobody's, and is for work on the project's own themes")       # --every-part, in --help
NO_OWN_EVERY = 'the PC that has every part and every drawing is nobody\'s, and has no map of its own'
NOTHING_DRAWN = ("this PC's page draws nothing (no part its config names brings a drawing, and its build's `drawn` names none that "
                 'stands), so it has no tab to take a picture from: nothing was drawn. `map` names its lights')


class Unpainted(ValueError):
    """A painting that cannot be shown; str() says why, in plain words."""


NAMED_CARD = 'TWIN_CARD'    # in the environment: a card to draw on in place of the display card, as DRI_PRIME names one
PCI = re.compile(r'[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-9a-f]')      # a card's address on the PCI bus


def drawing_card():
    """The card the page is drawn on: the display card, or the one the environment names
    (NAMED_CARD), by a tool that has seen that card is free."""
    named = os.environ.get(NAMED_CARD, '')
    return named if re.fullmatch(r'pci-[0-9a-f]{4}_[0-9a-f]{2}_[0-9a-f]{2}_[0-9a-f]', named) else display_card()


def display_card(drm=DRM):
    """The display card, as DRI_PRIME names a card ('pci-' and its PCI address with _ for
    : and .): the card a monitor is plugged into (of several, the one the PC booted its
    picture on), else the one the PC booted its picture on (a sleeping monitor drops off
    its socket, and the desktop still draws on that card), as orchestratorgb/screensaver/gl.py
    reads them from /sys. A card that is not on the PCI bus is not taken. None when no
    card is either, and when several have a monitor and none of them showed that picture,
    so that which is the display card cannot be told: off-screen drawing goes on the
    display card only (.claude/skills/verify/SKILL.md), so then nothing is drawn."""
    connected, booted = [], []
    try:
        nodes = sorted(name for name in os.listdir(drm) if name.startswith('renderD'))
    except OSError:
        return None
    for node in nodes:
        device = os.path.realpath(os.path.join(drm, node, 'device'))
        address = os.path.basename(device)
        if not PCI.fullmatch(address):
            continue
        try:
            with open(os.path.join(device, 'boot_vga')) as text:
                if text.read().strip() == '1':
                    booted.append(address)
        except OSError:
            pass
        for status in sorted(glob.glob(os.path.join(device, 'drm', 'card*', 'card*-*', 'status'))):
            try:
                with open(status) as text:
                    if text.read().strip() == 'connected':
                        connected.append(address)
                        break
            except OSError:
                pass
    found = [address for address in connected if address in booted] or connected or booted
    return 'pci-' + re.sub(r'[:.]', '_', found[0]) if len(found) == 1 else None


def programs():
    """The two programs the pictures are drawn with, in the project's own folder for them
    (orchestratorgb/pc/pictures.py): a pictures.Spot."""
    return pictures.look()


def saver_shows():
    """Whether the screen saver shows: it has the monitor's card, and nothing is drawn beside it."""
    return subprocess.run(['systemctl', '--user', 'is-active', '--quiet', 'rgb-screensaver']).returncode == 0


# The map -----------------------------------------------------------------------------------

def slave_maps(folder=None):
    """This PC's own copy of each paired slave's map, as leading.py keeps it: [{'machine':
    its number, 'saved': the wall clock then, 'map': {'case', 'test', 'test_device',
    'age', 'devices': [{...}]}}], in the order the app numbers them. A slave whose map
    is not written down yet is left out. Only the key file's time stamp is looked at."""
    out = []
    addresses = sorted(pair.players(folder), key=lambda a: (leading._in_order(a), a))
    for number, address in zip(('1', '2', '3', '4'), addresses):
        held = leading.kept_map(address, folder)
        if held is not None:
            out.append({'machine': number, 'saved': held['saved'], 'map': {
                'case': held['case'], 'test': '', 'test_device': '', 'age': 0.0, 'devices': [
                    dict(zip(FIELDS, device)) for device in held['devices']]}})
    return out


def pc_of(folder=None, maps=None, every=False):
    """This PC as its config and its build have it, whatever it has and however its devices
    are plugged in: {'parts': the config's, 'drawn': the build's, 'second': whether it leads
    a slave whose map it holds}, as the viewer is told of a PC (fan_map.has_now), so that the
    page draws that PC: what its parts bring and its build names, where its build puts
    them, and in the main place the FRAME 5000D where it has the twelve fans, or the case
    its own map names where it has devices on a map of its own. `maps` is slave_maps(folder),
    where already read. None only where `every` asks for the PC that has every part and
    every drawing, which the canvas then stands (fan_map.desk_of): never in place of a PC."""
    if every:
        return None
    held, _ = config.read(folder)
    return {'parts': list(held['parts']), 'drawn': list(build.read(folder).build['drawn']),
            'second': bool(slave_maps(folder) if maps is None else maps)}


def lights_of(pc):
    """This PC's lights, {name: count} in the shelf's order: those of the parts its config
    names (pc_of); for the PC that has every part (None), every light the project knows."""
    return dict(LIGHTS if pc is None else shelf.lights(pc['parts']))


# What `map` and `look` say where nothing of this PC is mapped yet: own_map, the one place that says what is
# mapped, then gives None. Where the PC has the twelve fans, they are placed all the same, by their own layout.
UNMAPPED = ('nothing of this PC is on a map of its own: its config names no part that brings devices onto one ('
            + ', '.join(f'`{name}`' for name in shelf.MAPPED) + ')')
TWELVE_PLACED = '; its twelve fans are placed by their own layout, listed under `this`'


def own_map(folder=None):
    """What of this PC is mapped: its devices on a map of its own and where each sits,
    however each is plugged in (on its hubs, on a plug of its board's light chip), where its
    config names a part that brings them (parts.mapped), as the app tells it (GET /v1/own,
    ownshow.Own.report): the devices the keeper last found plugged in (found.json, in the
    order it lights them) with the place the map gives each (devices.json, as the mapper's
    page left it), read from this PC's own folder by the app's own code (machine.Mapper).
    {'found at': the keeper's time, 'map': {'case', 'test', 'test_device', 'age',
    'devices': [{...}]}}; the map is None, and `why` says why, while the keeper has not
    written down what is plugged in. No test picture stands on it ('test' is ''), as on a
    slave's. None where nothing of this PC can be mapped: where the config names no such
    part (what_is_mapped() then says so, in UNMAPPED's words). This is the one place in
    this file that says what is mapped. Nothing is asked of the app or of a hub, and
    nothing is written."""
    if not shelf.mapped(config.read(folder)[0]['parts']):
        return None
    text, why = build._text(record_file(folder))
    if text is None:
        return {'found at': None, 'map': None, 'why': why or 'the app has not written down what is plugged in yet (found.json): '
                                                             'it does each time its keeper starts'}
    try:
        said = json.loads(text)
        rows = [(device['name'], device['kind'], device['lights']) for hub in said['hubs'] for device in hub['devices']]
    except (ValueError, KeyError, TypeError, RecursionError) as error:
        return {'found at': None, 'map': None, 'why': f"the app's record of what is plugged in cannot be read ({type(error).__name__})"}
    mapper = machine.Mapper(folder)
    mapper.found(rows)
    told = mapper.report()
    devices = []
    for row in told['devices']:
        try:
            devices.append(dict(zip(FIELDS, beat.device(row))))
        except beat.Refused:
            continue
    when = said.get('found at') if type(said) is dict else None
    return {'found at': when if type(when) is str else None,
            'map': {'case': told['case'], 'test': '', 'test_device': '', 'age': 0.0, 'devices': devices}}


def what_is_mapped(folder=None):
    """What of this PC is mapped, as `map` prints it and `look` paints on it: own_map's word,
    and where that is None, no map and UNMAPPED for why (with TWELVE_PLACED on a PC whose
    twelve fans are placed by their own layout). {'found at', 'map', and 'why' where the
    map is None}."""
    mine = own_map(folder)
    if mine is not None:
        return mine
    twelve = 'twelve-fans' in config.read(folder)[0]['parts']
    return {'found at': None, 'map': None, 'why': UNMAPPED + (TWELVE_PLACED if twelve else '')}


def views_of(draws):
    """`look`'s views where none are asked, for a page that stands `draws` (fan_map.desk_of):
    of DEFAULT_VIEWS, each where the page has that tab (case-views.js, VIEWS; case-desk.js,
    deskPlan): pc where a PC stands in its main place (MAIN_PLACE), desk where anything
    stands, second where the other PC does; none for a page that stands nothing, which has
    no tab."""
    stands = {'pc': any(name in draws for name in MAIN_PLACE), 'desk': bool(draws), 'second': drawings.SECOND_PC in draws}
    return tuple(view for view in DEFAULT_VIEWS if stands[view])


def counts(told):
    """A map's devices as {name: count of lights}, or None for no map."""
    return None if told is None else {device['name']: device['lights'] for device in told['devices']}


def whole_map(folder=None, layout=None, page=False, port=0, run=subprocess.Popen, every=False):
    """What `map` prints, of this PC as its config and its build have it (pc_of), or with
    `every` of the PC that has every part and every drawing, whose `own` is None. Without
    `page`, what the code holds, read with no browser; with it, as `map` asks, also PAGE
    beside the rest: where the 3D page draws each light (on_page), read off the page stood
    up from the very maps printed beside it. `port` and `run` are the page's (on_page)."""
    layout = STATE_DIR / 'fan-layout.json' if layout is None else Path(layout)
    maps = slave_maps(folder)
    pc = pc_of(folder, maps, every)
    this = {'lights': lights_of(pc)}
    if 'twelve-fans' in (shelf.NAMES if pc is None else pc['parts']):
        try:
            stood = json.loads(layout.read_text())
        except (OSError, ValueError):
            stood = None
        fans = [{'light': f'fan-{ch}', 'label': label, 'kind': kind, 'x': x, 'y': y,
                 'lights': [{'n': led.idx, 'x': round(led.x, 4), 'y': round(led.y, 4), 'outer': led.outer} for led in linkmap.FAN_LEDS[ch]]}
                for ch, (label, kind, x, y) in linkmap.FANS.items()]
        this['fans as the themes paint on them (linkmap.py: x from the front 0 to the rear 1, y from the top 0 to the bottom 1)'] = fans
        this['fans as the 3D view stands them (the saved layout)'] = stood
    mine = None if pc is None else what_is_mapped(folder)
    own = None if mine is None else {'machine': fan_map.OWN_MACHINE, 'found at': mine['found at'], 'map': mine['map'],
                                     'drawn': None if mine['map'] is None else fan_map.drawn_map(mine['map']),
                                     **({'why': mine['why']} if 'why' in mine else {})}
    whole = {
        'this': this,
        'own': own,
        'slaves': [{'machine': one['machine'], 'told at': one['saved'], 'map': one['map'], 'drawn': fan_map.drawn_map(one['map'])}
                   for one in maps],
        'fan sizes in mm, as the owner said them on the mapper (a fan not named is a 120)': fan_map.Sizes(layout.with_name(fan_map.SIZES_FILE)).read(),
    }
    if page:
        whole[PAGE] = on_page(whole, maps, pc, mine, layout, port=port, run=run)
    return whole


# The 3D page's own word --------------------------------------------------------------------

FRAME = ("millimetres, in the 3D page's own frame (case-model.js): from the middle of the floor under the case in the page's "
         "main place (this PC's), +x toward that case's front, +y up, +z toward its glass side; the floor and the desk are at "
         "y = 0. This PC's build gives its places and poses in the same (orchestratorgb/pc/build.py)")
SPOTS = ("this: each light of this PC the page draws, by its name, and for each of its single lights, in its own order (as a "
         "painting names them), the spots of the drawing where it shows, each [x, y, z]: one for most; one for each place a light "
         "is seen in (the strip's first three LEDs on its line and on the power button's ring; each window, wall or print of the "
         "mouse a light lights); one every 100 mm along a stretch a light lights (the mouse pad's rim, where it is the brighter of "
         "the two); none for a single light the page does not draw (a slot of the keyboard with no key, the strip past what the "
         "case shows)")
CASES = ("own, slaves: each mapped PC the page stands, where it stands that PC's case (a point [x, y, z] of the case's own "
         "millimetres, as its map and its `drawn` above have them, is here at `at` + [x cos t + z sin t, y, -x sin t + z cos t], "
         "t its `turned` in degrees) and the lights of each placed device of `drawn`, ring by ring, moved so")
NOT_DRAWN = 'the page lists it with its colours and draws none of its lights'
SCREENS = ("each screen the page shows a picture on, where the picture stands: `grid`, rows of points [x, y, z] from the picture's "
           "top row to its bottom row, each from the left to the right of the picture as it shows upright (two rows of two, its "
           "corners, for a flat one; a point at each step of its curve for the monitor's); `round`, whether only the disc inside "
           "that square is seen; `pixels`, the real screen's [across, down] where the drawing knows them, else null. this: the "
           "monitor's picture (monitor), the deck's screen (deck-screen) and its twelve keys' pictures (deck-key-0 to deck-key-11, "
           "row by row from the back left; a key's is the square its picture is spread over, at the top of its cushion). second: "
           "the round screen on the first slave's cooler (cooler)")
SCREEN_NAMES = ('monitor', 'deck-screen', *(f'deck-key-{k}' for k in range(12)), 'second-cooler')        # what the page may name
FANS = ("the twelve fans' middles, where the page stands them (the saved layout); where each one's lights sit round it for a theme "
        "is linkmap.py's (this, fans as the themes paint on them), the engine's answer, not the page's drawing (docs/THEMES.md)")


def on_page(whole, maps, pc, mine, layout, port=0, run=subprocess.Popen, limit=READ_FOR):
    """`map`'s PAGE: where each light the 3D page draws shows, read off the page as it runs, in
    the page's own frame (the top of this file), or one line saying why it could not be read.
    The page stands on a canvas as `look` stands it, of what `whole` holds (whole_map:
    `maps`, the slaves'; `pc`, this PC as pc_of has it; `mine`, what of it is mapped, as
    what_is_mapped() has it; both None for the PC that has every part), with nothing lit,
    and tools/twin_shot.mjs asks it (case-view.js, window.__case) once its lights' layout
    has come and its answer holds still. It is drawn on the display card and never beside
    the screen saver; `limit` is how many seconds the page has before it is let go."""
    drawn_with = programs()
    if not drawn_with.whole:
        return ('not read: the programs the 3D page is drawn with are not all there: python3 -m orchestratorgb.pc.pictures '
                'says which, and python3 -m orchestratorgb.pc.pictures install puts them there')
    card = drawing_card()
    if card is None:
        return ("not read: no display card was found (no graphics card has a monitor plugged in or showed the PC's first "
                'picture, or which one it is cannot be told), and the page is drawn on the display card only')
    if saver_shows():
        return 'not read: the screen saver shows, and nothing is drawn beside it: run this again when it ends'
    with tempfile.TemporaryDirectory() as scratch:
        stood = Path(scratch) / 'layout.json'
        if layout.exists():
            shutil.copyfile(layout, stood)             # a copy: the page's own layout is never written from here
        try:
            # (the monitor's last socket is kept in the scratch folder: reading the map writes nothing in the PC's own)
            canvas = Canvas((LOOP, port), [{'this': {}, 'second': {}, 'own': {}}], maps[0]['map'] if maps else None, stood,
                            own=None if mine is None else mine['map'], pc=pc, lights=whole['this']['lights'],
                            display_path=Path(scratch) / 'displays.json')
        except OSError as error:
            return f'not read: the canvas the page stands on could not be stood up on port {port} ({error.strerror or error})'
        threading.Thread(target=canvas.serve_forever, args=(0.05,), daemon=True).start()
        try:
            answer = asked(run, canvas, scratch, card, drawn_with, limit)
        except OSError as error:
            return f"not read: the page's browser could not be started or asked ({error.strerror or error})"
        finally:
            canvas.shutdown()
            canvas.server_close()
    word, _, text = answer.partition(' ')
    if word == 'saver':
        return 'not read: the screen saver started, so the page was let go (nothing is drawn beside it): run this again when it ends'
    if word != 'places':
        return (f'not read: the page could not be stood up and asked (Chromium did not start, its graphics were lost five times, '
                f'or it did not answer within {limit} s)')
    if text == 'none':
        return "not read: the page did not say where its lights are (it had no lights' layout, or its answer did not hold still)"
    try:
        said = page_word(text)
    except (ValueError, TypeError, RecursionError):
        return "not read: the page's answer is not one this tool reads"
    return placed(whole, said)


def asked(run, canvas, scratch, card, drawn_with, limit):
    """The page on `canvas` asked where its lights are, by tools/twin_shot.mjs (started by `run`
    on the display card `card`, with the programs `drawn_with`, taking no picture): its last
    line, `places` and the page's word, or what it said instead ('saver', 'failed', or ''
    when it ended without a word or was let go after `limit` seconds)."""
    shooter = run(['node', str(SHOOTER), f'http://{LOOP}:{canvas.server_port}', scratch, ''],
                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                  env=dict(os.environ, DRI_PRIME=card, TWIN_PLAYWRIGHT=drawn_with.playwright, TWIN_CHROMIUM=drawn_with.chromium))
    guard = threading.Timer(limit, shooter.kill)            # a page that never answers is let go
    guard.daemon = True
    guard.start()
    try:
        answer = shooter.stdout.readline().strip()
        if answer.partition(' ')[0] == 'ready':
            shooter.stdin.write('places\n')
            shooter.stdin.flush()
            answer = shooter.stdout.readline().strip()
        return answer
    finally:
        guard.cancel()
        if shooter.stdin is not None:
            shooter.stdin.close()
        try:
            shooter.wait(30)
        except subprocess.TimeoutExpired:
            shooter.kill()
            shooter.wait()


def page_word(text):
    """The page's word as tools/twin_shot.mjs says it (case-view.js, window.__case), checked:
    {'layout': True, 'lights': {id: [[[x, y, z], ...], ...]}, 'fans': {id: [x, y, z]},
    'cases': {'own' or 'second': its matrix, 16 numbers column by column}, 'screens': {a
    name of SCREEN_NAMES: {'grid': rows of points, 'round': bool, 'pixels': [across, down]
    or None}}}. ValueError for anything else."""
    said = json.loads(text)

    def number(n):
        return type(n) in (int, float) and math.isfinite(n)

    def point(p):
        return type(p) is list and len(p) == 3 and all(number(n) for n in p)
    def screen(one):
        if type(one) is not dict or set(one) != {'grid', 'round', 'pixels'} or type(one['round']) is not bool:
            return False
        grid, pixels = one['grid'], one['pixels']
        if not (pixels is None or (type(pixels) is list and len(pixels) == 2 and all(type(n) is int and n > 0 for n in pixels))):
            return False
        return (type(grid) is list and len(grid) >= 2 and all(type(row) is list and len(row) >= 2 and all(point(p) for p in row) for row in grid)
                and len({len(row) for row in grid}) == 1)
    if type(said) is not dict or said.get('layout') is not True or not all(type(said.get(part)) is dict for part in ('lights', 'fans', 'cases', 'screens')):
        raise ValueError("it is not the page's word")
    if not all(type(lights) is list and all(type(spots) is list and all(point(p) for p in spots) for spots in lights)
               for lights in said['lights'].values()):
        raise ValueError('a light is not a list of spots for each of its single lights')
    if not all(point(p) for p in said['fans'].values()):
        raise ValueError("a fan's middle is no point")
    if not all(name in ('own', 'second') and type(m) is list and len(m) == 16 and all(number(n) for n in m) for name, m in said['cases'].items()):
        raise ValueError("a case's matrix is not one")
    if not all(name in SCREEN_NAMES and screen(one) for name, one in said['screens'].items()):
        raise ValueError('a screen is not one: a name the page may say, with its grid of points')
    return said


def tenth(value):
    """A millimetre to a tenth, never -0.0."""
    return round(value, 1) + 0.0


def mapped(drawn, matrix):
    """A mapped PC as the page stands it: where its case stands (`matrix`, from the case's own
    millimetres to the page's) and the lights of each placed device of its `drawn`
    (fan_map.drawn_map, None for none), ring by ring, moved into the page's frame."""
    def moved(point):
        return [tenth(matrix[k] * point[0] + matrix[4 + k] * point[1] + matrix[8 + k] * point[2] + matrix[12 + k]) for k in range(3)]
    return {'case': {'at': [tenth(n) for n in matrix[12:15]], 'turned': round(math.degrees(math.atan2(matrix[8], matrix[0])), 2) + 0.0},
            'devices': {} if drawn is None else {name: {'rings': [[moved(point) for point in ring] for ring in device['rings']]}
                                                 for name, device in drawn['devices'].items()}}


def placed(whole, said):
    """PAGE, from the page's word (page_word) and the rest of the map (whole_map)."""
    lights, places, fans, cases = whole['this']['lights'], said['lights'], said['fans'], said['cases']
    part = {'frame': FRAME, 'spots': SPOTS,
            'this': {name: places[name] for name in lights if name in places},
            "this PC's lights it does not draw": {name: NOT_DRAWN for name in lights if name not in places and name not in fans}}
    if fans:
        part[FANS] = fans
    part['cases'] = CASES
    own = whole['own']
    part['own'] = None if own is None or 'own' not in cases else {'machine': own['machine'], **mapped(own['drawn'], cases['own'])}
    part['slaves'] = [{'machine': one['machine'], **(mapped(one['drawn'], cases['second']) if at == 0 and 'second' in cases
                                                     else {'why': 'the page stands the first slave alone'})}
                      for at, one in enumerate(whole['slaves'])]
    screens = said['screens']
    part['screens'] = {'what': SCREENS, 'this': {name: one for name, one in screens.items() if not name.startswith('second-')},
                       'second': {name[len('second-'):]: one for name, one in screens.items() if name.startswith('second-')}}
    return part


# A painting --------------------------------------------------------------------------------

def colours(painted, count, what):
    """One light's colours as [[r, g, b], ...] for `count` lights: `painted` is that, or
    one [r, g, b] for all of them."""
    def colour(value):
        return type(value) is list and len(value) == 3 and all(type(part) is int and 0 <= part <= 255 for part in value)
    if colour(painted):
        return [list(painted)] * count
    if type(painted) is list and len(painted) == count and all(colour(one) for one in painted):
        return [list(one) for one in painted]
    raise Unpainted(f'{what}: its colours are one [r, g, b], or {count} of them, each part a whole number from 0 to 255')


def frames_of(painting, second, own=None, lights=None, no_own=UNMAPPED):
    """A painting (see the top of this file) as frames ready to show: [{'this': {light:
    colours}, 'second': {device: colours}, 'own': {device: colours}}], every colour list
    whole. `second` is the slave's map and `own` this PC's own map ({name: count of
    lights}), each None when there is none, and `no_own` says why there is none; `lights`
    this PC's lights ({name: count}, lights_of's; every light the project knows, LIGHTS,
    when not given)."""
    lights = LIGHTS if lights is None else lights
    if type(painting) is not dict:
        raise Unpainted('a painting is {"frames": [...]}, or one frame')
    frames = painting['frames'] if 'frames' in painting else [painting]
    if type(frames) is not list or not frames or len(frames) > 600:
        raise Unpainted('"frames" is a list of 1 to 600 frames')
    out = []
    for number, frame in enumerate(frames):
        if type(frame) is not dict or set(frame) - {'this', 'second', 'own'}:
            raise Unpainted(f'frame {number}: a frame has "this", "second" and "own", and nothing else')
        this, other, mine = frame.get('this', {}), frame.get('second', {}), frame.get('own', {})
        if type(this) is not dict or type(other) is not dict or type(mine) is not dict:
            raise Unpainted(f'frame {number}: "this", "second" and "own" name lights, each with its colours')
        for name in this:
            if name not in lights:
                raise Unpainted(f'frame {number}: this PC has no light called {name!r} (it has: {", ".join(lights) or "none"})')
        if other and second is None:
            raise Unpainted(f'frame {number}: there is no other PC with a map to paint on')
        for name in other:
            if name not in second:
                raise Unpainted(f'frame {number}: the other PC has no device called {name!r} (it has: {", ".join(second)})')
        if mine and own is None:
            raise Unpainted(f'frame {number}: this PC has no map of its own to paint on: {no_own}')
        for name in mine:
            if name not in own:
                raise Unpainted(f"frame {number}: this PC's own map has no device called {name!r} (it has: {', '.join(own)})")
        out.append({'this': {name: colours(painted, lights[name], f'frame {number}, {name}') for name, painted in this.items()},
                    'second': {name: colours(painted, second[name], f'frame {number}, {name}') for name, painted in other.items()},
                    'own': {name: colours(painted, own[name], f'frame {number}, {name}') for name, painted in mine.items()}})
    return out


class Canvas(fan_map.Server):
    """The viewer with nothing behind it but a painting: what the app would answer is
    made up here from the frame that stands (`at`), and nothing is read from anywhere.
    `told` is the slave's map and `own` this PC's own map (each None for none); `pc`
    is this PC as its config and its build have it (pc_of), with its `lights` (lights_of),
    so that the page draws that PC and lists its lights, and None for the PC that has
    every part and every drawing, with every light, where that is asked for by name.
    `display_path` is where the viewer keeps the monitor's last socket (None: the PC's own
    folder, as the live viewer keeps it)."""

    def __init__(self, address, frames, told, layout_path, own=None, pc=None, lights=None, display_path=None):
        self.frames, self.told, self.own, self.at = frames, told, own, 0
        self.lit = dict(LIGHTS if lights is None else lights)
        super().__init__(address, f'http://{LOOP}:9', layout_path=layout_path, lights=tuple(self.lit.items()), has=pc,
                         display_path=display_path)

    def read_engine(self, path):
        frame = self.frames[self.at]
        if path == '/v1/lighting':
            return {name: {'led_count': count, 'desired': {'mode': 'scene'},
                           'observed': {'status': 'ok', 'rendered_colors': frame['this'].get(name) or [[0, 0, 0]] * count}}
                    for name, count in self.lit.items()}
        if path == '/v1/machines':
            return {'machines': [] if self.told is None else [{'machine': '1', 'live': True, 'behind': False, 'map': self.told}]}
        if path == '/v1/own':          # asked only where the PC's config names a part of parts.MAPPED (Server.owns): lit by its own settings
            return {'own': None if self.own is None else {'live': True, 'follows': 'own', 'map': self.own, 'standing': None, 'fans': None}}
        raise OSError('the canvas has no app behind it')

    def push_frames(self, publish):
        raise OSError('the canvas has no frames but the painted one')

    def machine_lighting(self, engine_ms=0.0):
        """The painted colours of the slave's devices and of those of this PC's own map, as
        the event carries them."""
        frame = self.frames[self.at]

        def lit(number, plan, painted):
            rgb = b''.join(bytes(part for colour in painted.get(name) or [[0, 0, 0]] * lights for part in colour)
                           for name, (_, _, lights) in zip(plan['names'], plan['devices']))
            return {'machine': number, 'key': plan['key'], 'rgb': base64.b64encode(rgb).decode('ascii')}
        machines = [lit(number, plan, frame['second']) for number, plan in self.machine_plans]
        if self.own_plan is not None:
            machines.append(lit(fan_map.OWN_MACHINE, self.own_plan, frame['own']))
        return {'machines': machines}

    def paint(self, stop):
        """Until `stop`: the painted colours of the slave and of this PC's own map go to
        whoever looks, ten times a second."""
        while not stop.wait(0.1):
            self.feed.publish_now('machine-lighting', self.machine_lighting())


def look(painting, out, views=None, folder=None, layout=None, port=0, say=print, wait=time.sleep, run=subprocess.Popen,
         every=False):
    """Show a painting and take its pictures into `out`. Returns the pictures' paths. The
    page is this PC as its config and its build have it (pc_of), or with `every` the PC
    that has every part and every drawing. `views` None: pc, desk and second, each where
    the page has that tab (views_of)."""
    for view in views or ():
        if view not in VIEWS:
            raise Unpainted(f'no view called {view!r} (there are: {", ".join(VIEWS)})')
    maps = slave_maps(folder)
    told = maps[0]['map'] if maps else None
    pc = pc_of(folder, maps, every)
    mine = None if pc is None else what_is_mapped(folder)
    own = None if mine is None else mine['map']
    lights = lights_of(pc)
    frames = frames_of(painting, counts(told), counts(own), lights, NO_OWN_EVERY if mine is None else mine.get('why'))
    draws = fan_map.desk_of(pc)['draws']           # what the canvas tells the page to stand
    if not draws:
        raise Unpainted(NOTHING_DRAWN)
    views = views_of(draws) if views is None else views
    drawn_with = programs()
    if not drawn_with.whole:
        raise Unpainted('the programs the pictures are drawn with are not all there, so nothing was drawn:\n' + drawn_with.words())
    card = drawing_card()
    if card is None:
        raise Unpainted('no display card was found (no graphics card has a monitor plugged in or showed the PC\'s '
                        'first picture, or several have a monitor and which is the display card cannot be told), '
                        'and off-screen drawing goes on the display card only: nothing was drawn')
    while saver_shows():
        say('the screen saver shows: waiting for it to end before drawing')
        wait(20)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch:
        stood = Path(scratch) / 'layout.json'
        layout = STATE_DIR / 'fan-layout.json' if layout is None else Path(layout)
        if layout.exists():
            shutil.copyfile(layout, stood)             # a copy: the page's own layout is never written from here
        shown = Path(scratch) / 'displays.json'      # a copy: the PC's own record of the monitor's socket is never written from here
        kept = (STATE_DIR if folder is None else Path(folder)) / 'displays.json'
        if kept.exists():
            shutil.copyfile(kept, shown)
        canvas = Canvas((LOOP, port), frames, told, stood, own=own, pc=pc, lights=lights, display_path=shown)
        stop = threading.Event()
        threads = [threading.Thread(target=canvas.serve_forever, args=(0.05,), daemon=True),
                   threading.Thread(target=canvas.paint, args=(stop,), daemon=True)]
        for thread in threads:
            thread.start()
        shooter = run(['node', str(SHOOTER), f'http://{LOOP}:{canvas.server_port}', str(out), ','.join(views)],
                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                      env=dict(os.environ, DRI_PRIME=card, TWIN_PLAYWRIGHT=drawn_with.playwright, TWIN_CHROMIUM=drawn_with.chromium))
        made = []

        def stopped(number):
            return Unpainted(f'the screen saver started, so drawing stopped with {number} of {len(frames)} frames done '
                             f'(their pictures are in {out}): nothing is drawn beside it; run this again when it ends')
        try:
            answer = shooter.stdout.readline().strip()
            if answer == 'saver':                       # the shooter looks too, about once a second (twin_shot.mjs)
                raise stopped(0)
            word, _, tabs = answer.partition(' ')       # ready, and the page's own tabs
            if word != 'ready':
                raise Unpainted('the page could not be drawn (the graphics were lost five times, or Chromium is not there)')
            lacking = [view for view in views if tabs and view not in tabs.split(',')]
            if lacking:
                raise Unpainted(f'the page has no tab for {", ".join(lacking)} on this PC (its tabs: {tabs.replace(",", ", ")})')
            for number in range(len(frames)):
                canvas.at = number
                left = SETTLE
                while left > 0:                         # the page stands, and the screen saver is looked at each second
                    if saver_shows():
                        raise stopped(number)
                    wait(min(LOOK, left))
                    left -= LOOK
                shooter.stdin.write(f'f{number:03d}\n')
                shooter.stdin.flush()
                answer = shooter.stdout.readline().strip()
                if answer == 'saver':
                    raise stopped(number)
                if answer != 'done':
                    raise Unpainted(f'frame {number} could not be drawn')
                made += [out / f'f{number:03d}-{view}.png' for view in views]
        finally:
            with_stdin = shooter.stdin
            if with_stdin is not None:
                with_stdin.close()
            shooter.wait(30)
            stop.set()
            canvas.shutdown()
            canvas.server_close()
    return made


def main(argv=None, say=print):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0], epilog='The top of tools/twin.py says what a painting is.')
    commands = parser.add_subparsers(dest='command', required=True)
    mapping = commands.add_parser('map', help='every light and where it is, as the code holds it now, and where the 3D page draws each (JSON)')
    mapping.add_argument('--port', type=int, default=0, help="the port of the canvas the page is read from (one is picked when not given)")
    mapping.add_argument('--every-part', action='store_true', help=EVERY_PART)
    looking = commands.add_parser('look', help='show a painting on the 3D page and take pictures of it')
    looking.add_argument('painting', help='PAINT.json')
    looking.add_argument('--out', required=True, help='the folder the pictures go into')
    looking.add_argument('--views', help='which views, with commas between them: ' + ', '.join(VIEWS) + ' (when not given: '
                         + ', '.join(DEFAULT_VIEWS) + ', each where the page has that tab)')
    looking.add_argument('--port', type=int, default=0, help="the canvas's port (one is picked when not given)")
    looking.add_argument('--every-part', action='store_true', help=EVERY_PART)
    args = parser.parse_args(argv)
    if args.command == 'map':
        say(json.dumps(whole_map(page=True, port=args.port, every=args.every_part), indent=1))
        return 0
    try:
        views = None if args.views is None else tuple(view for view in args.views.split(',') if view)
        made = look(json.loads(Path(args.painting).read_text()), args.out, views, port=args.port, say=say, every=args.every_part)
    except (Unpainted, OSError, ValueError) as error:
        say(f'not painted: {error}')
        return 1
    for path in made:
        say(str(path))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
