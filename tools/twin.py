#!/usr/bin/env python3
"""The 3D copy as a canvas: light what you like on the drawn machines, and get pictures back.

    python3 tools/twin.py map
    python3 tools/twin.py look PAINT.json --out DIR [--views desk,second,pc]

For whoever designs a theme (AGENTS.md, "The lights and the engine", its first rule: the
designer is handed the map itself and the 3D copy to paint on, never a description).

`map` prints, as JSON, what the code holds right now: this PC's lights (each light's name
and count: on a PC whose config names the part `hubs`, the lights of the parts it names;
on any other, every light the project knows, with its twelve fans as the themes paint on
them, linkmap.py, and as the 3D view stands them, the saved layout); on a PC whose config
names `hubs`, the map of what is on its own hubs (`own`), as the app makes it from what it
last found plugged in (found.json) and where the mapper's page put each (devices.json);
for every slave this PC is paired with, the map that slave last told (written down by
leading.py); each map drawn by the code the 3D view draws it with (fan_map.drawn_map):
every place of its case, every device, and where each of its lights is in the case's
millimetres; and the fans' sizes the owner said on the mapper (beside the layout).
Nothing is asked of the app, a hub or a slave for it.

`look` shows a painting on the real 3D page and takes pictures of it. It stands up the
viewer by itself on a spare port, with nothing behind it but what was painted: no app,
no hub, no slave is asked or told anything, and the live page is not touched. PAINT.json:

    {"frames": [{"this":   {"fan-1": [[255, 0, 0], ...], "keyboard": [0, 40, 255]},
                 "second": {"AB12-3": [[0, 255, 0], ...], "34CD-13": [255, 255, 255]},
                 "own":    {"EF56-1": [[255, 90, 0], ...], "EF56-13": [255, 255, 255]}}]}

`this` names this PC's lights (the names `map` prints), `second` the first slave's
devices (by the names of its map), `own` the devices on this PC's own hubs (by the names
of its own map), painted as a slave's are. A light's colours are one [r, g, b] for each of
its lights in its own order, or one [r, g, b] for all of them. Whatever is not named is
dark, and a name the map does not have is refused. One file may hold many frames (a theme
at second 0, 0.5, 1, ...); each gets its pictures, named f000-<view>.png, f001-<view>.png,
... in DIR. A file without "frames" is one frame.

Views are the page's own tabs: pc, front and back (this PC; on a PC whose own hubs the
app drives, the case its own map names, with what is on those hubs where the map puts
it), second and second-front (the slave: through its glass as seen from the chair, and
its front and board side), desk, screen, keyboard and mouse. On a PC whose config names
`hubs`, the page is that PC as its config has it, and has the tabs of what that brings: a
view it has no tab for is refused. Without --views: desk and second; on such a PC, pc and
desk, and second where it leads a slave.

The pictures are drawn by headless Chromium, driven by playwright-core under node, both
taken from the project's own folder for them (orchestratorgb/pc/pictures.py: `python3 -m
orchestratorgb.pc.pictures` says whether they are there, and `python3 -m orchestratorgb.pc.pictures install` puts
them there); the tool hands their two paths to tools/twin_shot.mjs in TWIN_PLAYWRIGHT and
TWIN_CHROMIUM. Where one is missing, it says what that command says and draws nothing. They
are drawn on the display card (AGENTS.md, "Checking"), the card a monitor is plugged into,
found when the tool runs (display_card); where no card is one, the tool says so and draws
nothing. While the screen saver shows, the tool waits for it to end rather than draw beside
it, and while it draws it looks again about once a second (here and in
tools/twin_shot.mjs): if the screen saver starts, it stops, says so, and keeps the
pictures of the frames done.
"""
import argparse
import base64
import glob
import json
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
from orchestratorgb.page import fan_map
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


class Unpainted(ValueError):
    """A painting that cannot be shown; str() says why, in plain words."""


PCI = re.compile(r'[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-9a-f]')      # a card's address on the PCI bus


def display_card(drm=DRM):
    """The display card, as DRI_PRIME names a card ('pci-' and its PCI address with _ for
    : and .): the card a monitor is plugged into (of several, the one the PC booted its
    picture on), else the one the PC booted its picture on (a sleeping monitor drops off
    its socket, and the desktop still draws on that card), as orchestratorgb/screensaver/gl.py
    reads them from /sys. A card that is not on the PCI bus is not taken. None when no
    card is either, and when several have a monitor and none of them showed that picture,
    so that which is the display card cannot be told: off-screen drawing goes on the
    display card only (AGENTS.md), so then nothing is drawn."""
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


def pc_of(folder=None, maps=None):
    """This PC as its config has it, where the config names the part `hubs` (the app drives
    its own hubs): {'parts', 'drawn', 'second'}, as the viewer is told of a PC
    (fan_map.has_now), so that the page draws that PC, the case its own map names in the
    main place, with what is on its hubs. `maps` is slave_maps(folder), where already read.
    None for any other PC, which the canvas stands as the PC that has every part and every
    drawing."""
    held, _ = config.read(folder)
    if 'hubs' not in held['parts']:
        return None
    return {'parts': list(held['parts']), 'drawn': list(held['drawn']), 'second': bool(slave_maps(folder) if maps is None else maps)}


def own_map(folder=None):
    """What is on this PC's own hubs and where each sits, where its config names the part
    `hubs`, as the app tells it (GET /v1/own, ownshow.Own.report): the devices the keeper
    last found plugged in (found.json, in the hubs' order) with the place the map gives each
    (devices.json, as the mapper's page left it), read from this PC's own folder by the
    app's own code (machine.Mapper). {'found at': the keeper's time, 'map': {'case',
    'test', 'test_device', 'age', 'devices': [{...}]}}; the map is None, and `why` says why,
    while the keeper has not written down what is on the hubs. No test picture stands on it
    ('test' is ''), as on a slave's. None where the config names no `hubs`. Nothing is
    asked of the app or of a hub, and nothing is written."""
    if 'hubs' not in config.read(folder)[0]['parts']:
        return None
    text, why = build._text(record_file(folder))
    if text is None:
        return {'found at': None, 'map': None, 'why': why or 'the app has not written down what is on its hubs yet (found.json): '
                                                             'it does each time it takes them'}
    try:
        said = json.loads(text)
        rows = [(device['name'], device['kind'], device['lights']) for hub in said['hubs'] for device in hub['devices']]
    except (ValueError, KeyError, TypeError, RecursionError) as error:
        return {'found at': None, 'map': None, 'why': f"the app's record of what is on its hubs cannot be read ({type(error).__name__})"}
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


def counts(told):
    """A map's devices as {name: count of lights}, or None for no map."""
    return None if told is None else {device['name']: device['lights'] for device in told['devices']}


def whole_map(folder=None, layout=None):
    """What `map` prints."""
    layout = STATE_DIR / 'fan-layout.json' if layout is None else Path(layout)
    maps = slave_maps(folder)
    pc = pc_of(folder, maps)
    if pc is None:
        try:
            stood = json.loads(layout.read_text())
        except (OSError, ValueError):
            stood = None
        fans = [{'light': f'fan-{ch}', 'label': label, 'kind': kind, 'x': x, 'y': y,
                 'lights': [{'n': led.idx, 'x': round(led.x, 4), 'y': round(led.y, 4), 'outer': led.outer} for led in linkmap.FAN_LEDS[ch]]}
                for ch, (label, kind, x, y) in linkmap.FANS.items()]
        this = {'lights': dict(LIGHTS),
                'fans as the themes paint on them (linkmap.py: x from the front 0 to the rear 1, y from the top 0 to the bottom 1)': fans,
                'fans as the 3D view stands them (the saved layout)': stood}
    else:
        this = {'lights': dict(shelf.lights(pc['parts']))}
    mine = own_map(folder) if pc is not None else None
    own = None if mine is None else {'machine': fan_map.OWN_MACHINE, 'found at': mine['found at'], 'map': mine['map'],
                                     'drawn': None if mine['map'] is None else fan_map.drawn_map(mine['map']),
                                     **({'why': mine['why']} if 'why' in mine else {})}
    return {
        'this': this,
        'own': own,
        'slaves': [{'machine': one['machine'], 'told at': one['saved'], 'map': one['map'], 'drawn': fan_map.drawn_map(one['map'])}
                   for one in maps],
        'fan sizes in mm, as the owner said them on the mapper (a fan not named is a 120)': fan_map.Sizes(layout.with_name(fan_map.SIZES_FILE)).read(),
    }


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


def frames_of(painting, second, own=None, lights=None, no_own='its config names no part `hubs`'):
    """A painting (see the top of this file) as frames ready to show: [{'this': {light:
    colours}, 'second': {device: colours}, 'own': {device: colours}}], every colour list
    whole. `second` is the slave's map and `own` this PC's own hubs' map ({name: count of
    lights}), each None when there is none, and `no_own` says why there is none; `lights`
    this PC's lights ({name: count}, LIGHTS when not given)."""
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
            raise Unpainted(f'frame {number}: this PC has no map of its own hubs to paint on: {no_own}')
        for name in mine:
            if name not in own:
                raise Unpainted(f"frame {number}: this PC's own hubs have no device called {name!r} (they have: {', '.join(own)})")
        out.append({'this': {name: colours(painted, lights[name], f'frame {number}, {name}') for name, painted in this.items()},
                    'second': {name: colours(painted, second[name], f'frame {number}, {name}') for name, painted in other.items()},
                    'own': {name: colours(painted, own[name], f'frame {number}, {name}') for name, painted in mine.items()}})
    return out


class Canvas(fan_map.Server):
    """The viewer with nothing behind it but a painting: what the app would answer is
    made up here from the frame that stands (`at`), and nothing is read from anywhere.
    `told` is the slave's map and `own` this PC's own hubs' map (each None for none); `pc`
    is this PC as its config has it (pc_of) where its own hubs are the app's, with its
    `lights`, and None for the PC that has every part and every drawing."""

    def __init__(self, address, frames, told, layout_path, own=None, pc=None, lights=None):
        self.frames, self.told, self.own, self.at = frames, told, own, 0
        self.lit = dict(LIGHTS if lights is None else lights)
        super().__init__(address, f'http://{LOOP}:9', layout_path=layout_path, lights=None if pc is None else tuple(self.lit.items()), has=pc)

    def read_engine(self, path):
        frame = self.frames[self.at]
        if path == '/v1/lighting':
            return {name: {'led_count': count, 'desired': {'mode': 'scene'},
                           'observed': {'status': 'ok', 'rendered_colors': frame['this'].get(name) or [[0, 0, 0]] * count}}
                    for name, count in self.lit.items()}
        if path == '/v1/machines':
            return {'machines': [] if self.told is None else [{'machine': '1', 'live': True, 'behind': False, 'map': self.told}]}
        if path == '/v1/own':          # asked only where the PC's config names `hubs` (Server.owns): its hubs held and lit by its own settings
            return {'own': None if self.own is None else {'live': True, 'follows': 'own', 'map': self.own, 'standing': None, 'fans': None}}
        raise OSError('the canvas has no app behind it')

    def push_frames(self, publish):
        raise OSError('the canvas has no frames but the painted one')

    def machine_lighting(self, engine_ms=0.0):
        """The painted colours of the slave's devices and of those on this PC's own hubs, as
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
        """Until `stop`: the painted colours of the slave and of this PC's own hubs go to
        whoever looks, ten times a second."""
        while not stop.wait(0.1):
            self.feed.publish_now('machine-lighting', self.machine_lighting())


def look(painting, out, views=None, folder=None, layout=None, port=0, say=print, wait=time.sleep, run=subprocess.Popen):
    """Show a painting and take its pictures into `out`. Returns the pictures' paths.
    `views` None: desk and second; on a PC whose own hubs the app drives, pc and desk, and
    second where it leads a slave."""
    for view in views or ():
        if view not in VIEWS:
            raise Unpainted(f'no view called {view!r} (there are: {", ".join(VIEWS)})')
    maps = slave_maps(folder)
    told = maps[0]['map'] if maps else None
    pc = pc_of(folder, maps)
    mine = own_map(folder) if pc is not None else None
    own = None if mine is None else mine['map']
    lights = LIGHTS if pc is None else dict(shelf.lights(pc['parts']))
    if views is None:
        views = ('desk', 'second') if pc is None else ('pc', 'desk', *(('second',) if told else ()))
    no_own = ('its config names no part `hubs`, so no hubs of its own are the app\'s to drive' if pc is None
              else mine.get('why') or 'its map names no device')
    frames = frames_of(painting, counts(told), counts(own), lights, no_own)
    drawn_with = programs()
    if not drawn_with.whole:
        raise Unpainted('the programs the pictures are drawn with are not all there, so nothing was drawn:\n' + drawn_with.words())
    card = display_card()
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
        canvas = Canvas((LOOP, port), frames, told, stood, own=own, pc=pc, lights=None if pc is None else lights)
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
    commands.add_parser('map', help='every light and where it is, as the code holds it now (JSON)')
    looking = commands.add_parser('look', help='show a painting on the 3D page and take pictures of it')
    looking.add_argument('painting', help='PAINT.json')
    looking.add_argument('--out', required=True, help='the folder the pictures go into')
    looking.add_argument('--views', help='which views, with commas between them: ' + ', '.join(VIEWS) + ' (when not given: desk and '
                         'second; on a PC whose own hubs the app drives, pc and desk, and second where it leads a slave)')
    looking.add_argument('--port', type=int, default=0, help="the canvas's port (one is picked when not given)")
    args = parser.parse_args(argv)
    if args.command == 'map':
        say(json.dumps(whole_map(), indent=1))
        return 0
    try:
        views = None if args.views is None else tuple(view for view in args.views.split(',') if view)
        made = look(json.loads(Path(args.painting).read_text()), args.out, views, port=args.port, say=say)
    except (Unpainted, OSError, ValueError) as error:
        say(f'not painted: {error}')
        return 1
    for path in made:
        say(str(path))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
