#!/usr/bin/env python3
"""The 3D copy as a canvas: light what you like on the drawn machines, and get pictures back.

    python3 tools/twin.py map
    python3 tools/twin.py look PAINT.json --out DIR [--views desk,second,pc]

For whoever designs a theme (AGENTS.md, "The lights and the engine", its first rule: the
designer is handed the map itself and the 3D copy to paint on, never a description).

`map` prints, as JSON, what the code holds right now: this PC's lights (each light's name
and count; its fans as the themes paint on them, linkmap.py, and as the 3D view stands
them, the saved layout), and for every slave this PC is paired with the map that slave
last told (written down by leading.py), drawn by the code the 3D view draws it with
(fan_map.drawn_map): every place of its case, every device, and where each of its lights
is in the case's millimetres; and the fans' sizes the owner said on the mapper (beside the
layout). Nothing is asked of the app or of a slave for it.

`look` shows a painting on the real 3D page and takes pictures of it. It stands up the
viewer by itself on a spare port, with nothing behind it but what was painted: no app,
no hub, no slave is asked or told anything, and the live page is not touched. PAINT.json:

    {"frames": [{"this":   {"fan-1": [[255, 0, 0], ...], "keyboard": [0, 40, 255]},
                 "second": {"AB12-3": [[0, 255, 0], ...], "34CD-13": [255, 255, 255]}}]}

`this` names this PC's lights (the names `map` prints), `second` the first slave's
devices (by the names of its map). A light's colours are one [r, g, b] for each of its
lights in its own order, or one [r, g, b] for all of them. Whatever is not named is dark.
One file may hold many frames (a theme at second 0, 0.5, 1, ...); each gets its pictures,
named f000-<view>.png, f001-<view>.png, ... in DIR. A file without "frames" is one frame.

Views are the page's own tabs: pc, front and back (this PC), second and second-front (the
slave: through its glass as seen from the chair, and its front and board side), desk,
screen, keyboard and mouse.

The pictures are drawn by headless Chromium on the display card (AGENTS.md, "Checking"),
the card a monitor is plugged into, found when the tool runs (display_card); where no card
is one, the tool says so and draws nothing. While the screen saver shows, the tool waits
for it to end rather than draw beside it, and while it draws it looks again about once a
second (here and in tools/twin_shot.mjs): if the screen saver starts, it stops, says so,
and keeps the pictures of the frames done.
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
from ledlab import fan_map, leading, linkmap, pair      # noqa: E402
from ledlab.state import LIGHTS, STATE_DIR      # noqa: E402

LOOP = '127.0.0.1'
VIEWS = ('pc', 'front', 'back', 'second', 'second-front', 'desk', 'screen', 'keyboard', 'mouse')
SHOOTER = Path(__file__).with_name('twin_shot.mjs')
DRM = '/sys/class/drm'      # where the kernel lists the graphics cards
SETTLE = 2.5            # seconds a new frame stands before its pictures: the sampler, the stream, and the page's own easing of a light
LOOK = 1.0              # seconds between two looks at the screen saver while the page is drawn


class Unpainted(ValueError):
    """A painting that cannot be shown; str() says why, in plain words."""


PCI = re.compile(r'[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-9a-f]')      # a card's address on the PCI bus


def display_card(drm=DRM):
    """The display card, as DRI_PRIME names a card ('pci-' and its PCI address with _ for
    : and .): the card a monitor is plugged into (of several, the one the PC booted its
    picture on), else the one the PC booted its picture on (a sleeping monitor drops off
    its socket, and the desktop still draws on that card), as ledlab/screensaver/gl.py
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
                    dict(zip(('name', 'kind', 'lights', 'place', 'facing', 'turn', 'layer', 'air'), device)) for device in held['devices']]}})
    return out


def whole_map(folder=None, layout=None):
    """What `map` prints."""
    layout = STATE_DIR / 'fan-layout.json' if layout is None else Path(layout)
    try:
        stood = json.loads(layout.read_text())
    except (OSError, ValueError):
        stood = None
    fans = [{'light': f'fan-{ch}', 'label': label, 'kind': kind, 'x': x, 'y': y,
             'lights': [{'n': led.idx, 'x': round(led.x, 4), 'y': round(led.y, 4), 'outer': led.outer} for led in linkmap.FAN_LEDS[ch]]}
            for ch, (label, kind, x, y) in linkmap.FANS.items()]
    return {
        'this': {'lights': dict(LIGHTS),
                 'fans as the themes paint on them (linkmap.py: x from the front 0 to the rear 1, y from the top 0 to the bottom 1)': fans,
                 'fans as the 3D view stands them (the saved layout)': stood},
        'slaves': [{'machine': one['machine'], 'told at': one['saved'], 'map': one['map'], 'drawn': fan_map.drawn_map(one['map'])}
                   for one in slave_maps(folder)],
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


def frames_of(painting, second):
    """A painting (see the top of this file) as frames ready to show: [{'this': {light:
    colours}, 'second': {device: colours}}], every colour list whole. `second` is the
    slave's map ({name: count of lights}), or None when there is none."""
    if type(painting) is not dict:
        raise Unpainted('a painting is {"frames": [...]}, or one frame')
    frames = painting['frames'] if 'frames' in painting else [painting]
    if type(frames) is not list or not frames or len(frames) > 600:
        raise Unpainted('"frames" is a list of 1 to 600 frames')
    out = []
    for number, frame in enumerate(frames):
        if type(frame) is not dict or set(frame) - {'this', 'second'}:
            raise Unpainted(f'frame {number}: a frame has "this" and "second", and nothing else')
        this, other = frame.get('this', {}), frame.get('second', {})
        if type(this) is not dict or type(other) is not dict:
            raise Unpainted(f'frame {number}: "this" and "second" name lights, each with its colours')
        for name in this:
            if name not in LIGHTS:
                raise Unpainted(f'frame {number}: this PC has no light called {name!r} (it has: {", ".join(LIGHTS)})')
        if other and second is None:
            raise Unpainted(f'frame {number}: there is no other PC with a map to paint on')
        for name in other:
            if name not in second:
                raise Unpainted(f'frame {number}: the other PC has no device called {name!r} (it has: {", ".join(second)})')
        out.append({'this': {name: colours(painted, LIGHTS[name], f'frame {number}, {name}') for name, painted in this.items()},
                    'second': {name: colours(painted, second[name], f'frame {number}, {name}') for name, painted in other.items()}})
    return out


class Canvas(fan_map.Server):
    """The viewer with nothing behind it but a painting: what the app would answer is
    made up here from the frame that stands (`at`), and nothing is read from anywhere."""

    def __init__(self, address, frames, told, layout_path):
        self.frames, self.told, self.at = frames, told, 0
        super().__init__(address, f'http://{LOOP}:9', layout_path=layout_path)

    def read_engine(self, path):
        frame = self.frames[self.at]
        if path == '/v1/lighting':
            return {name: {'led_count': count, 'desired': {'mode': 'scene'},
                           'observed': {'status': 'ok', 'rendered_colors': frame['this'].get(name) or [[0, 0, 0]] * count}}
                    for name, count in LIGHTS.items()}
        if path == '/v1/machines':
            return {'machines': [] if self.told is None else [{'machine': '1', 'live': True, 'behind': False, 'map': self.told}]}
        raise OSError('the canvas has no app behind it')

    def push_frames(self, publish):
        raise OSError('the canvas has no frames but the painted one')

    def machine_lighting(self, engine_ms=0.0):
        """The painted colours of the slave's devices, as the event carries them."""
        painted, machines = self.frames[self.at]['second'], []
        for number, plan in self.machine_plans:
            rgb = b''.join(bytes(part for colour in painted.get(name) or [[0, 0, 0]] * lights for part in colour)
                           for name, (_, _, lights) in zip(plan['names'], plan['devices']))
            machines.append({'machine': number, 'key': plan['key'], 'rgb': base64.b64encode(rgb).decode('ascii')})
        return {'machines': machines}

    def paint(self, stop):
        """Until `stop`: the slave's painted colours go to whoever looks, ten times a second."""
        while not stop.wait(0.1):
            self.feed.publish_now('machine-lighting', self.machine_lighting())


def look(painting, out, views=('desk', 'second'), folder=None, layout=None, port=0, say=print, wait=time.sleep, run=subprocess.Popen):
    """Show a painting and take its pictures into `out`. Returns the pictures' paths."""
    for view in views:
        if view not in VIEWS:
            raise Unpainted(f'no view called {view!r} (there are: {", ".join(VIEWS)})')
    maps = slave_maps(folder)
    told = maps[0]['map'] if maps else None
    frames = frames_of(painting, None if told is None else {device['name']: device['lights'] for device in told['devices']})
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
        canvas = Canvas((LOOP, port), frames, told, stood)
        stop = threading.Event()
        threads = [threading.Thread(target=canvas.serve_forever, args=(0.05,), daemon=True),
                   threading.Thread(target=canvas.paint, args=(stop,), daemon=True)]
        for thread in threads:
            thread.start()
        shooter = run(['node', str(SHOOTER), f'http://{LOOP}:{canvas.server_port}', str(out), ','.join(views)],
                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=dict(os.environ, DRI_PRIME=card))
        made = []

        def stopped(number):
            return Unpainted(f'the screen saver started, so drawing stopped with {number} of {len(frames)} frames done '
                             f'(their pictures are in {out}): nothing is drawn beside it; run this again when it ends')
        try:
            answer = shooter.stdout.readline().strip()
            if answer == 'saver':                       # the shooter looks too, about once a second (twin_shot.mjs)
                raise stopped(0)
            if answer != 'ready':
                raise Unpainted('the page could not be drawn (the graphics were lost five times, or Chromium is not there)')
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
    looking.add_argument('--views', default='desk,second', help='which views, with commas between them: ' + ', '.join(VIEWS))
    looking.add_argument('--port', type=int, default=0, help="the canvas's port (one is picked when not given)")
    args = parser.parse_args(argv)
    if args.command == 'map':
        say(json.dumps(whole_map(), indent=1))
        return 0
    try:
        made = look(json.loads(Path(args.painting).read_text()), args.out, tuple(view for view in args.views.split(',') if view), port=args.port, say=say)
    except (Unpainted, OSError, ValueError) as error:
        say(f'not painted: {error}')
        return 1
    for path in made:
        say(str(path))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
