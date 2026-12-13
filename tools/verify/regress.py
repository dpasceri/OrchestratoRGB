#!/usr/bin/env python3
"""What HEAD makes against what the working tree makes, over every pure output surface.

    python3 tools/verify/regress.py                         HEAD against the checkout, every surface
    python3 tools/verify/regress.py --expect kb-looks,desk  ... and those two may differ
    python3 tools/verify/regress.py --list                  the surfaces, and what each one draws
    python3 tools/verify/regress.py --old HEAD~2 --new /some/tree --frames 500 --out /tmp/pictures

The differential test. A surface is something the app makes from its inputs alone: the
fans' colours of every scene, frame by frame; a slave's looks over its map; a key's
picture; the bytes every device of this PC and of a slave is sent, through the
drivers and through the engine's own frame loop (`engine`, which runs engine.run itself
over recording devices: the fans' hub among them, as the colour of each of its 328
lights); what this PC's fans are set to and the graphics cards' helper is told, and when
its sensors are read (`fans-and-sensors`, which runs those workers of the app themselves,
on made-up time: the fans through the app's own keeper on a made-up hub), and every
question that keeper asks the fans' hub, with when (`fans-hub`); and what the app's API and
the case viewer answer of a made-up PC, every name, number and order in it (`answers`).
A tree from before the
app took the fans' hub, the mousepad and the mouse itself reached them through
a second program, which this file does not stand up: such a tree has none of the
surfaces that hold them, said in words, and --list says from which commit on each of
those can be compared. Each one is drawn twice, by the old code
(--old: a revision, put in a temporary folder with `git archive`, or a folder holding
ledlab/) and by the new (--new: the checkout, or such a folder), with the same inputs and
the same seeds, and the two are compared byte for byte, or float for float. Each surface
runs in a pair of fresh Pythons, one a side, the pairs side by side (--jobs Pythons at
once), and each side sends what it makes down a pipe as it makes it, so a run holds one
frame at a time. --frames sets how long everything that moves runs: that many light frames
at 36 a second (2,000: 55.6 s, with a long frame now and then), and the looks again over
minutes (a frame every 0.173 s, half as many: 173 s), half as many deck passes and engine
frames at 95 a second, an eighth as many screen frames at 18 a second; a key's loop is
always drawn whole, and so is the minute the fans' and sensors' workers run.

Every difference is a bug or an intended change. --expect names the surfaces this change
is allowed to alter: a difference anywhere else fails the run, and an expected surface
that came out the same is said as well (the change did nothing there). A surface only the
working tree has is said, not failed; one it no longer has fails the run unless --expect
names it; one whose modules both trees have while neither has the thing it draws yet is
said as well ("on neither side"); a run in which no surface was drawn on both sides fails. A side that cannot
draw a surface, on either side, or that reaches for a device, the network, a program or a
file outside its own folder, fails the run: nothing was compared there.

The same inputs, every time: random is seeded at the start of every channel, and a
random.Random() made without a seed takes one from the order it is made in (the way
tools/regress.py has always drawn the scenes); the clock a surface reads, and its sleeps,
are one the surface moves itself (Clock), in one time zone (UTC), and so are a worker's
waits on its stop or on the settings' change (Timeline); the hash seed is fixed
(PYTHONHASHSEED); the home and state folders are a temporary folder holding fixed copies
of what the looks read there (the fans' layout, FAN_LAYOUT, which `rig-scenes-no-layout`
takes away first, for the looks' own copies of where the fans stand; the board's memory table,
DMI_TABLE), never the owner's; the slave's maps are SLAVE_MAP and HALF_MAP; the knobs
are turned and pressed by knob_events(). The temporary folder is under TMPDIR, else
/dev/shm where there is one, and it goes with the run, a stopped one too (Ctrl-C, SIGTERM).

The stamp of tools/verify/stamp.py (stage `regress`) is written when --new is a git
working tree and --old is its HEAD, unless --no-stamp or --only; its line says what the
old side was. Exit 0: nothing differs that was not expected; 1: something did, or a
surface could not be compared; 2: the command was wrong; 130 or 143: the run was stopped.
"""
from array import array
import ast
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib
import importlib.util
import io
from itertools import chain
import json
import math
import os
from pathlib import Path
import pickle
import re
import shutil
import signal
import struct
import subprocess
import sys
import tarfile
import tempfile
import threading            # before Clock takes the time module over in a side: its waits keep the real clock
import time
import traceback
import zlib

# Where a file of the app is in a tree laid out either way (layout.py beside this file), loaded
# by its path: a side's Python has the tree, not this folder, on its path.
_SPEC = importlib.util.spec_from_file_location('verify_layout', Path(__file__).resolve().with_name('layout.py'))
app_files = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(app_files)

FRAMES = 2000               # light frames a surface draws (--frames)
DT = 1 / 36                 # seconds from one light frame to the next, as tools/regress.py has always stepped
LOOK_STEP = 0.173           # seconds of show time between two frames of a look over minutes: 2,000 cover 346 s
LONG_FRAME = 0.4            # seconds a long frame takes (a stall): one in every LONG_EVERY of the knobs' frames
LONG_EVERY = 500
SHOW = 27_600_090.0         # a show time on 2026-11-15 (seconds on the clock every machine shares, beat.EPOCH)
CHOSEN = SHOW + 1.0         # the show time a theme was chosen at, a second into it
DECK_HZ = 95                # deck passes a second (the engine's frame rate)
LCD_HZ = 18                 # the deck's screen
SEED = 12345                # random.seed at the start of every channel (tools/regress.py's)
UNIT_TIMEOUT = 900          # seconds a surface's pair may take before it is stopped and failed
KEEP_LOG = 4000             # characters of a side's log kept for the report

# -- what both sides are given ---------------------------------------------------------------

# A slave's map as a person makes one on the mapper, as the line tells it: (name, kind, lights,
# place, facing, turn, layer).
SLAVE_MAP = (
    ('34CD-1', 'qx', 34, 'tray-1', 'out', 135, 'outer'),
    ('34CD-2', 'qx', 34, 'tray-2', 'out', 135, 'outer'),
    ('34CD-3', 'qx', 34, 'tray-3', 'out', 135, 'outer'),
    ('34CD-4', 'qx', 34, 'tray-4', 'out', 135, 'outer'),
    ('34CD-13', 'titan', 20, 'cpu', 'out', 342, 'outer'),
    ('34CD-14', 'cap', 24, 'cpu-cap', 'out', 15, 'outer'),
    ('34CD-25', 'other', 0, None, None, None, None),
    ('AB12-1', 'qx', 34, 'rear-1', 'in', 165, 'outer'),
    ('AB12-2', 'rx', 8, 'top-3', 'in', 45, 'outer'),
    ('AB12-3', 'lx', 18, 'top-3', 'out', 240, 'inner'),
    ('AB12-4', 'rx', 8, 'top-1', 'in', 45, 'outer'),
    ('AB12-5', 'lx', 18, 'top-2', 'in', 240, 'inner'),
    ('AB12-6', 'lx', 18, 'top-1', 'out', 240, 'inner'),
    ('AB12-7', 'rx', 8, 'top-2', 'in', 45, 'outer'),
    ('AB12-13', 'lx', 18, 'front-1', 'out', 60, 'outer'),
    ('AB12-14', 'lx', 18, 'front-2', 'out', 60, 'outer'),
    ('AB12-15', 'lx', 18, 'front-3', 'out', 60, 'outer'),
    ('AB12-16', 'lx', 18, 'front-4', 'out', 60, 'outer'),
    ('7550-1', 'aorus', 5, None, None, None, None),
)
SLAVE_FIELDS = ('name', 'kind', 'lights', 'place', 'facing', 'turn', 'layer')
SLAVE_PARTS = {'card': ('7550-1',),
               'hub 34CD': tuple(row[0] for row in SLAVE_MAP if row[0].startswith('34CD')),
               'hub AB12': tuple(row[0] for row in SLAVE_MAP if row[0].startswith('AB12'))}

# The made-up PC's fans as the 3D page's saved layout stands them (fan-layout.json in the state
# folder, version 2, in the page's units): the layout the looks' own copies hold, every fan moved a
# little and fan-13 turned 3 degrees, so that each look stands the fans by the file and not
# by its own copy of the layout. tools/verify/e2e.py stands its made-up PC's fans by
# this table too, and takes it from here.
FAN_LAYOUT = {'version': 2, 'fans': {f'fan-{ch}': {'position': list(at), 'rotation': list(turn), 'airflow': flow}
                                     for ch, at, turn, flow in (
    (1, (-3.9954, 2.0158, 0.7023), (0, 90, 0), -1),
    (2, (2.0354, -2.215, 1.5485), (0, 0, 0), 1),
    (3, (0.02, -3.1612, 0.01), (-90, 0, 0), 1),
    (4, (-0.1185, -2.215, 1.5485), (0, 0, 0), 1),
    (5, (1.8662, -3.1612, 0.01), (-90, 0, 0), 1),
    (6, (-2.2723, -2.215, 1.5485), (0, 0, 0), 1),
    (13, (2.42, -1.5227, -0.89), (0, 0, 3), 1),
    (14, (3.7046, 2.785, 0.01), (0, 90, 0), 1),
    (15, (2.42, 2.785, -0.89), (0, 0, 0), 1),
    (16, (3.7046, 0.6312, 0.01), (0, 90, 0), 1),
    (17, (3.7046, -1.5227, 0.01), (0, 90, 0), 1),
    (18, (2.42, 0.6312, -0.89), (0, 0, 0), 0))}}

# The same map with two devices nobody has placed: a QX that is not the flue, and a lit device
# of a kind no look knows. The looks' roles for those ('loose', 'glow', a firefly with no place).
HALF_MAP = tuple(row if row[0] != '34CD-4' else row[:3] + (None,) * 4 for row in SLAVE_MAP) + (
    ('AB12-8', 'other', 12, None, None, None, None),)

# The made-up PC's own config (config.json in its state folder, ledlab/config.py): the deck's
# three launcher keys. An older tree has them written
# into shortcuts.py (SHORTCUT_KEYS, the same three) and does not read the file's launchers.
# And every part the project knows, by name (each by its product: ledlab/parts.py): the made-up
# PC has them all, so that every surface is drawn. A tree that drives every part whatever a
# config says does not read the list (one whose config knows no `parts` says so in a line and
# goes on as it did). A tree from before the parts were named by their products is written the
# list in the names it has for them (NAMED_BEFORE, made_up).
# And the made-up PC's own build (build.json in its state folder, ledlab/build.py): every
# drawing of a thing the app lights nothing of, by name (`drawn`): the made-up PC's page draws
# them all. A tree whose build holds no `drawn` is written them in its config, where such a tree
# read them (made_up); a tree whose page draws the whole desk on any PC does not read the list
# (one whose config knows no `drawn` says so in a line and goes on).
# They are written out here and again in tools/verify/fakes.py, on purpose: tests/test_parts.py and
# tests/test_drawings.py read each from its file's text, without loading the file, and hold both
# and the tests' own made-up PC (tests/sample.py) to the two shelves. fakes.py's has a person's
# word for the memory sticks besides, for the stand-in it lights; nothing here writes to a stick.
SAMPLE_CONFIG = {'launchers': [{'picture': 'claude', 'run': ['gtk-launch', 'com.anthropic.Claude']},
                               {'picture': 'terminal', 'run': ['ptyxis', '--new-window']},
                               {'picture': 'chatgpt', 'run': ['gtk-launch', 'chatgpt']}],
                 'parts': ['twelve-fans', 'galleon-100-sd', 'galleon-100-sd-deck', 'nightsword-rgb', 'it8297-strip',
                           'trident-z-rgb-ddr4', 'st100-rgb', 'mm700-rgb', 'x570-aorus-xtreme', 'lt100-starter-kit',
                           'icue-link-psu', 'card-fans']}
SAMPLE_BUILD = {'drawn': ['board', 'memory', 'processor', 'card-top', 'card-middle', 'card-bottom', 'power-supply',
                          'monitor', 'palm-rest', 'antenna']}
# Each part's name in a tree from before the parts were named by their products, by its name now
# (the two that are no product, twelve-fans and card-fans, kept theirs).
NAMED_BEFORE = {'galleon-100-sd': 'keyboard', 'galleon-100-sd-deck': 'deck', 'nightsword-rgb': 'mouse',
                'it8297-strip': 'case-strip', 'trident-z-rgb-ddr4': 'ram', 'st100-rgb': 'headset-stand',
                'mm700-rgb': 'mousepad', 'x570-aorus-xtreme': 'board', 'icue-link-psu': 'power-supply',
                'icue-link-hub': 'hubs'}
LAUNCH_KEYS = {3 + n: (entry['picture'], entry['run']) for n, entry in enumerate(SAMPLE_CONFIG['launchers'])}


def _listed(root, old, name):
    """The names a file of the tree at `root` lists at its top as `name` (a dict's keys, or a
    tuple's or a list's items), read from its text and never loaded: () where the tree has no
    such file, or the file no such name. `old` names the file as it was before the moves."""
    found = app_files.path(root, old)
    if found is None:
        return ()
    try:
        body = ast.parse((Path(root) / found).read_text(encoding='utf-8')).body
    except (OSError, SyntaxError, ValueError):
        return ()
    for node in body:
        if isinstance(node, ast.Assign) and any(getattr(target, 'id', None) == name for target in node.targets):
            items = node.value.keys if isinstance(node.value, ast.Dict) else getattr(node.value, 'elts', ())
            return tuple(item.value for item in items if isinstance(item, ast.Constant))
    return ()


def build_for(root, sample):
    """Keep only drawings the target tree can name. One new name in an older
    tree makes it drop the entire build, even the drawings it knows."""
    names = _listed(root, 'ledlab/build.py', 'DRAWINGS') or _listed(root, 'ledlab/config.py', 'DRAWINGS')
    if not names:
        names = _listed(root, 'ledlab/drawings.py', 'SHELF')
    return {**sample, 'drawn': [name for name in sample['drawn'] if name in names]}


def made_up(root):
    """The made-up PC's config.json and build.json (None: it has none) as the tree at `root`
    reads them: SAMPLE_CONFIG and SAMPLE_BUILD, where its shelf names the parts by their
    products and its build holds `drawn`; for an older tree, the parts by the names its shelf
    has for them (NAMED_BEFORE) and the drawings in the config, where it read them then."""
    config = dict(SAMPLE_CONFIG)
    shelf = _listed(root, 'ledlab/parts.py', 'SHELF')
    if shelf and not set(config['parts']) <= set(shelf):
        config['parts'] = [NAMED_BEFORE.get(name, name) for name in config['parts']]
    built = build_for(root, SAMPLE_BUILD)
    if 'drawn' in _listed(root, 'ledlab/build.py', 'PARTS'):
        return config, built
    return {**config, **built}, None


def launch_keys(shortcuts):
    """{deck key: (picture, command)} of the launcher keys: the tree's own, or the made-up PC's."""
    return getattr(shortcuts, 'SHORTCUT_KEYS', LAUNCH_KEYS)


def paint_launchers(shortcuts):
    """The tree's painter of the launcher keys' plain colours, taking the keys' row alone."""
    if hasattr(shortcuts, 'SHORTCUT_KEYS'):
        return shortcuts.paint_shortcut_keys
    return lambda keys: shortcuts.paint_shortcut_keys(keys, LAUNCH_KEYS)


# The board's memory table as udev keeps it (lighting_layout.DMI_TABLE): two lit sticks and
# two unlit ones.
DMI_TABLE = ''.join(f'E:MEMORY_DEVICE_{n}_{field}={value}\n' for n, part, bank, slot in (
    (0, 'F4-3600C16-8GVKA', 'P0 CHANNEL A', 'DIMM 0'), (1, 'F4-3600C16-8GTZR', 'P0 CHANNEL A', 'DIMM 1'),
    (2, 'F4-3600C16-8GVKA', 'P0 CHANNEL B', 'DIMM 0'), (3, 'F4-3600C16-8GTZR', 'P0 CHANNEL B', 'DIMM 1'))
    for field, value in (('PART_NUMBER', part), ('BANK_LOCATOR', bank), ('LOCATOR', slot), ('SIZE', '8192')))


def knob_events(k):
    """The knobs at light frame k: (left clicks, right clicks, left pressed, right pressed).
    Slow turns both ways, a hard spin of the right one, single presses, and the right
    knob pressed twice close together."""
    left = 3 if 40 <= k % 173 < 46 else -2 if 100 <= k % 173 < 104 else 0
    right = -2 if 90 <= k % 211 < 94 else 5 if 150 <= k % 211 < 152 else 0
    return left, right, k % 457 == 300, k % 389 in (120, 131)


def knob_levels(k):
    """What the two knobs set at light frame k, 0 to 1: the brightness, the fans."""
    return 0.85 + 0.15 * math.sin(k / 300.0), 0.5 + 0.3 * math.sin(k / 470.0)


# -- a side: the same answers every time -------------------------------------------------------

class Clock:
    """The clock a surface's code reads. A side's time.monotonic(), time.time() and
    time.localtime() all read `now`, which the surface moves itself, and time.sleep()
    moves it on instead of waiting; while nothing moves it, every read gives the same
    moment. `unix` is 2026-11-15 19:00 in the sides' time zone (UTC, side_env)."""
    now = 1000.0
    unix = 1_794_769_200.0


def held_clock():
    """A with-block after which the clock reads what it read before it: a device's own worker
    takes its time beside the frame loop, never out of it."""
    import contextlib

    @contextlib.contextmanager
    def held():
        at = Clock.now
        try:
            yield
        finally:
            Clock.now = at
    return held()


def _take_the_clock():
    real_localtime, real_gmtime, real_sleep = time.localtime, time.gmtime, time.sleep

    def sleep(seconds):
        Clock.now += max(0.0, seconds)
        real_sleep(0)               # let another thread run, as a sleep would
    time.sleep = sleep
    time.monotonic = lambda: Clock.now
    time.monotonic_ns = lambda: int(Clock.now * 1e9)
    time.time = lambda: Clock.unix + Clock.now
    time.time_ns = lambda: int((Clock.unix + Clock.now) * 1e9)
    time.localtime = lambda secs=None: real_localtime(Clock.unix + Clock.now if secs is None else secs)
    time.gmtime = lambda secs=None: real_gmtime(Clock.unix + Clock.now if secs is None else secs)


def _seeded_class():
    import random

    class Seeded(random.Random):
        """A random.Random() made without a seed is seeded by the order it is made in,
        from 1 again in every channel (tools/regress.py's way)."""
        n = 0

        def __init__(self, x=None):
            if x is None:
                Seeded.n += 1
                x = 7919 * Seeded.n
            super().__init__(x)
    return Seeded


def reseed():
    """The start of a channel: random as it always starts."""
    import random
    random.seed(SEED)
    seeded = getattr(random.Random, 'n', None)
    if seeded is not None:
        random.Random.n = 0


ALLOWED_DEVICES = frozenset({'/dev/null', '/dev/zero', '/dev/urandom', '/dev/random', '/dev/full'})
SYSTEM_FOLDERS = ('/dev/', '/sys/', '/proc/', '/run/')
NETWORK = frozenset({'socket.connect', 'socket.bind', 'socket.sendto', 'socket.sendmsg', 'socket.getaddrinfo',
                     'socket.gethostbyname', 'socket.gethostbyaddr'})
PROGRAMS = frozenset({'subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn', 'os.spawn', 'os.fork',
                      'os.forkpty', 'os.startfile', 'pty.spawn', '_posixsubprocess.fork_exec',
                      '_winapi.CreateProcess'})
CHANGES = frozenset({'os.remove', 'os.rename', 'os.rmdir', 'os.mkdir', 'os.symlink', 'os.link', 'os.truncate',
                     'os.chmod', 'os.chown', 'os.utime', 'shutil.rmtree', 'shutil.move', 'shutil.copyfile'})
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND


def _inside(path, base):
    base = base.rstrip(os.sep)
    return path == base or path.startswith(base + os.sep)


def refusal(event, args, own, roots, home):
    """Why a side may not do what an audit event says, or None. `own`: the run's temporary
    folder, where a side may read and write; `roots`: the trees being compared and Python's
    own library folders, read only; `home`: the owner's home folder, of which only those may
    be read. Never a device
    (beyond the few that are no device at all), the system's folders, the network, a
    program, or a change to a file outside its own folder."""
    if event == 'open':
        path, mode, flags = (tuple(args) + (None, None, None))[:3]
        if path is None or isinstance(path, int):
            return None
        try:
            path = os.path.abspath(os.fsdecode(path))
        except (TypeError, ValueError):
            return None
        if path in ALLOWED_DEVICES or _inside(path, own):
            return None
        writing = (any(c in mode for c in 'wax+') if isinstance(mode, str)
                   else isinstance(flags, int) and bool(flags & _WRITE_FLAGS))
        if writing:
            return f'writing {path}'
        if any(_inside(path, root) for root in roots):
            return None             # the trees, wherever they are kept (/dev/shm too)
        if path.startswith(SYSTEM_FOLDERS) and not path.startswith('/proc/self/'):
            return f'opening {path}'
        if home and _inside(path, home):
            return f'reading {path} in the home folder'
        return None
    if event in NETWORK:
        return f'the network ({event})'
    if event in PROGRAMS:
        what = args[0] if args else ''
        return f'starting a program ({event} {what!r})'[:200]
    if event == 'fcntl.ioctl':
        return 'a device control call (fcntl.ioctl)'
    if event in CHANGES:
        paths = [a for a in args if isinstance(a, (str, bytes, os.PathLike))]
        for path in paths:
            path = os.path.abspath(os.fsdecode(path))
            if not _inside(path, own):
                return f'changing {path} ({event})'
    return None


class Guard:
    """The audit hook of a side: refusal() made an error, and each refusal kept, so that
    a refusal the app's own code catches still fails the run."""
    own = roots = home = None
    refused = []

    @classmethod
    def hook(cls, event, args):
        if cls.own is None:
            return
        why = refusal(event, args, cls.own, cls.roots, cls.home)
        if why is not None:
            if len(cls.refused) < 20:
                cls.refused.append(why)
            raise PermissionError(f'regress: a surface may not do this: {why}')


def canon(value):
    """A value as text that is the same for the same value on every run: mappings and sets
    in order, floats exact (with no sign on a zero), bytes in hex, and an object without a
    plain form by its type alone (never its address)."""
    if value is None or isinstance(value, (bool, int, str)):
        return repr(value)
    if isinstance(value, float):
        return repr(value + 0.0)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return 'b' + bytes(value).hex()
    if hasattr(value, 'items') and callable(value.items):
        return '{' + ', '.join(sorted(f'{canon(k)}: {canon(v)}' for k, v in value.items())) + '}'
    if isinstance(value, (set, frozenset)):
        return '{' + ', '.join(sorted(canon(v) for v in value)) + '}'
    if isinstance(value, tuple) and hasattr(value, '_fields'):
        return type(value).__name__ + '(' + ', '.join(f'{f}={canon(v)}' for f, v in zip(value._fields, value)) + ')'
    if isinstance(value, (list, tuple)):
        inner = ', '.join(canon(v) for v in value)
        return f'[{inner}]' if isinstance(value, list) else f'({inner})'
    return f'<{type(value).__name__}>'


class Out:
    """What a surface hands back, record by record down the pipe: its channels, in the order
    of their names, and in each its items. A channel starts random afresh."""

    def __init__(self, stream, legacy=False):
        self.stream, self.legacy = stream, legacy
        self.name, self.items = None, 0

    def send(self, record):
        pickle.dump(record, self.stream, protocol=pickle.HIGHEST_PROTOCOL)

    def channel(self, name):
        if self.name is not None and name <= self.name:
            raise ValueError(f'channel {name!r} after {self.name!r}: a surface names its channels in order')
        self.name, self.items = name, 0
        reseed()
        self.send(('channel', name))

    def plan(self, names):
        """The channels it is about to send, said first (tools/regress.py compares the lists before anything else)."""
        self.send(('plan', tuple(names)))

    def _item(self, label, kind, meta, data):
        self.items += 1
        self.send(('item', label, kind, meta, data))

    def lights(self, rows, label, segments=None):
        """(r, g, b) numbers, one for each light; segments: ((a part's name, its lights), ...)."""
        try:
            data = array('d', chain.from_iterable(rows))
            if len(data) != 3 * len(rows):
                raise ValueError
        except (TypeError, ValueError):
            return self.value(list(rows), label)
        self._item(label, 'lights', tuple(segments) if segments else (('', len(rows)),), data.tobytes())

    def numbers(self, values, label):
        try:
            data = array('d', values)
        except (TypeError, ValueError):
            return self.value(list(values), label)
        self._item(label, 'numbers', len(data), data.tobytes())

    def image(self, img, label):
        self._item(label, 'image', (img.mode, img.width, img.height), img.tobytes())

    def jpeg(self, data, label):
        self._item(label, 'jpeg', None, bytes(data))

    def parts(self, parts, label, jpegs=False):
        """Named pieces of bytes, ((name, bytes or None), ...), sent as one item."""
        meta = tuple((name, -1 if data is None else len(data), jpegs) for name, data in parts)
        self._item(label, 'parts', meta, b''.join(data for _, data in parts if data is not None))

    def value(self, value, label):
        self._item(label, 'value', None, canon(value).encode('utf-8'))


class HarnessError(RuntimeError):
    """A surface asked for what it did not name, or a stand-in has nothing to stand in for:
    this file is to be put right, not the app."""


def app(*names):
    """The side's own ledlab modules (their bare names on a tree laid out flat). Only those
    the surface being drawn names among its needs (or its optional ones), so that a side
    that lacks one says the surface is not there instead of failing halfway."""
    if Side.needs is not None:
        for name in names:
            if name not in Side.needs:
                raise HarnessError(f'the surface draws ledlab/{name} without naming it among its needs')
    flat = Side.flat
    return [importlib.import_module(name if flat else (app_files.module(Side.root, name) or f'{Side.package}.{name}'))
            for name in names]


def install(module, name, value):
    """Put a stand-in in place of a side's module's `name`, which must be there to stand in for."""
    if not hasattr(module, name):
        raise HarnessError(f'{module.__name__}.{name} is not there to stand in for')
    setattr(module, name, value)


class Side:
    flat = False                # the tree is a ledlab folder of plain modules (tools/regress.py takes those)
    needs = None                # the modules the surface being drawn may ask for
    root = None                 # the tree a side draws from
    package = 'ledlab'          # its app folder's name (app_files.PACKAGES)


def worker(argv):
    """One side of one surface: run by the parent in a Python of its own, never by hand.
    argv: the tree, the surface, its shard, frames, the side's folder, the run's folder,
    the owner's home folder, and words (legacy)."""
    root, name, shard, frames, folder, own, home, words = argv[:8]
    stream = os.fdopen(os.dup(1), 'wb', buffering=1 << 20)
    os.dup2(2, 1)               # whatever the app prints goes to the side's log, never into the pipe
    sys.stdout = sys.stderr
    out = Out(stream, legacy='legacy' in words.split(','))
    started = time.process_time()
    try:
        root = os.path.abspath(root)
        Side.root, Side.package = root, app_files.package(root) or 'ledlab'
        Side.flat = app_files.package(root) is None
        sys.path[:0] = [root]
        os.chdir(folder)
        _take_the_clock()
        import random
        random.Random = _seeded_class()
        libraries = tuple(os.path.abspath(path) for path in sys.path[1:] if path and os.path.isabs(path))
        here = os.path.dirname(os.path.abspath(globals().get('__file__') or '.'))     # this file, for its tracebacks
        Guard.own, Guard.roots = os.path.abspath(own), (root, here) + libraries
        Guard.home = os.path.abspath(home) if home else None
        sys.addaudithook(Guard.hook)
        surface = SURFACES[name]
        out.send(('begin', {'surface': name, 'shard': shard, 'root': root}))
        missing = []
        if Side.flat:               # a folder of plain modules has the scenes, drawn as tools/regress.py draws them
            needs = ('anims', 'engine') if name == 'scenes' and out.legacy else surface.needs
            missing = [m for m in needs if m not in ('anims', 'engine') or importlib.util.find_spec(m) is None]
        else:
            Side.needs = frozenset(surface.needs) | frozenset(surface.optional)
            missing = [m for m in surface.needs if app_files.module(root, m) is None]
        if missing:
            out.send(('absent', 'has no ' + ', '.join(f'ledlab/{m.replace(".", "/")}' for m in missing)))
            return 0
        lacks = surface.there() if surface.there is not None else None
        if lacks:
            out.send(('absent', lacks, 'lacks'))      # said apart: a thing both trees may lack, where a module both lack is a fault here
            return 0
        surface.draw(out, shard, int(frames))
        out.send(('done', {'seconds': time.process_time() - started, 'refused': list(Guard.refused)}))
    except BaseException:
        out.send(('failed', (out.name, out.items), traceback.format_exc()[-KEEP_LOG:], list(Guard.refused)))
    finally:
        stream.flush()
    return 0


BOOT = "import runpy, sys; sys.exit(runpy.run_path(sys.argv[1], run_name='regress_worker')['worker'](sys.argv[2:]))"

# -- the surfaces ---------------------------------------------------------------------------

Surface = namedtuple('Surface', 'name draw needs shards what weight optional there since')
SURFACES = {}


def surface(name, needs, what, shards=('',), weight=1.0, optional=(), there=None, since=None):
    """Register a surface: draw(out, shard, frames) names its channels in order and sends
    their items. needs: every ledlab module the draw asks for by name (app() hands out no
    other); a side without one of them cannot draw it at all. optional: modules it draws
    more with when they are there. weight: about how many seconds a side takes, for the
    order the pairs start in. there: for a thing a side may lack though it has every
    module: called on a side before it draws, it gives what the side lacks, in words
    ('has no ...'), and that side then has no such surface; or None, and it is drawn.
    since: the first commit whose tree has what `there` asks for, where it is known: --list
    says it, so that nobody names an older tree with --old and waits for a comparison."""
    def put(draw):
        SURFACES[name] = Surface(name, draw, tuple(needs), tuple(shards), what, weight, tuple(optional), there, since)
        return draw
    return put


class Knobs:
    """The two knobs, turned and pressed by knob_events(), stepped as the engine steps them."""

    def __init__(self):
        controls, = app('controls')
        self.dials = controls.Dials()

    def step(self, k, dt):
        left, right, left_pressed, right_pressed = knob_events(k)
        if left:
            self.dials.turn(0, left)
        if right:
            self.dials.turn(1, right)
        if left_pressed:
            self.dials.press(0)
        if right_pressed:
            self.dials.press(1)
        return self.dials.step(dt, knob_levels(k))


def fan_segments():
    linkmap, = app('linkmap')
    return tuple((f'fan-{ch}', len(linkmap.FAN_LEDS[ch])) for ch in linkmap.STRAND_ORDER)


# The fans' hub, the mousepad and the mouse are the app's own to drive: the
# hub through its keeper (ledlab/stage.py, from OWN_HUB on), the pad and the mouse through
# drivers of their own (from OWN_PAD and OWN_MOUSE on). An older tree hands all three
# to a second program on the PC, which this file does not stand up (old against new need
# not reach back past the app's own way): a side that still goes through that program has
# none of the surfaces below that hold
# one of the three, and says so in words (`there`), with the commit from which on a tree can
# be compared.
OWN_HUB, OWN_PAD, OWN_MOUSE = 'b0ee5fc', '2a0eaf5', 'e21b7ea'


def own_pad(mm700):
    """Whether this side's tree lights the mousepad itself: its mm700.py has no header of
    another program's frames."""
    return not hasattr(mm700, 'HEADER')


def own_mouse(nightsword):
    """Whether this side's tree lights the mouse itself."""
    return not hasattr(nightsword, 'HEADER')


def _no_hub():
    if (importlib.util.find_spec('stage') if Side.flat else app_files.module(Side.root, 'stage')) is not None:
        return None
    return "has no way of its own to the fans' hub (no ledlab/stage)"


def _no_pad():
    mm700, = app('mm700')
    return None if own_pad(mm700) else 'has no way of its own to the mousepad (its ledlab/mm700 hands the frames to another program)'


def _no_mouse():
    nightsword, = app('nightsword')
    return None if own_mouse(nightsword) else ('has no way of its own to the mouse (its ledlab/nightsword hands the frames to '
                                               'another program)')


def _since(lacks, commit):
    return lacks and f'{lacks}: a tree can be compared here from {commit} on'


def own_hub_there():
    """What a side lacks for a surface that holds the fans' hub: nothing where the app takes
    the hub itself (it has the stage the engine leaves its frames on)."""
    return _since(_no_hub(), OWN_HUB)


def own_pad_there():
    return _since(_no_pad(), OWN_PAD)


def own_mouse_there():
    return _since(_no_mouse(), OWN_MOUSE)


def all_own_there():
    """What a side lacks for a surface that holds the fans', the mousepad's and the mouse's
    frames together (it names mm700 and nightsword among its needs): the first of the three
    it does not drive itself, and the commit from which on a tree drives all three."""
    return _since(_no_hub() or _no_pad() or _no_mouse(), OWN_MOUSE)



class Steps:
    """When frames are drawn: every `step` seconds, and with `stalls` a long frame (LONG_FRAME)
    in every LONG_EVERY, as when the PC is busy. next(k) gives frame k's (t, dt); frame 0 is
    at t 0."""

    def __init__(self, step, stalls=False):
        self.step, self.stalls, self.t = step, stalls, -step

    def next(self, k):
        dt = LONG_FRAME if self.stalls and k % LONG_EVERY == LONG_EVERY - 1 else self.step
        self.t += dt
        return self.t, dt


class Drawn:
    """A scene drawn in the order engine.run draws one, frame by frame: the knobs stepped,
    the frame cleared and given its show time, render(), every desk light's hook in the
    engine's order, and the deck's theme and shortcut keys painted over its keys (the one
    theme key's colour on a tree with the theme page, the three theme keys' on one from
    before it; first, on a tree that has them, the empty keys' colours). (The `engine` surface runs engine.run itself.)"""

    def __init__(self, scene, name, steps):
        engine, controls, shortcuts = app('engine', 'controls', 'shortcuts')
        self.scene, self.name, self.steps = scene, name, steps
        self.frame = engine.Frame()
        self.hooks = engine.desk_hooks(scene)
        self.order = [(light, slot) for light, slot, _ in engine.DESK_LIGHTS]
        self.knobs = Knobs()
        self.paint = getattr(controls, 'paint_theme_key', None) or controls.paint_theme_keys, paint_launchers(shortcuts)
        self.empty = getattr(controls, 'paint_empty_keys', None)
        self.label = ''

    def step(self, k):
        t, dt = self.steps.next(k)
        frame = self.frame
        frame.dials = self.knobs.step(k, dt)
        frame.clear()
        frame.show = SHOW + t
        self.scene.render(frame, t, dt)
        for light, _ in self.order:
            if light == 'rings':
                self.hooks[light](frame, t, dt, frame.dials)
            else:
                self.hooks[light](frame, t, dt)
        theme_keys, shortcut_keys = self.paint
        if self.empty is not None:
            self.empty(frame.deck_keys)
        theme_keys(frame.deck_keys, self.name, t)
        shortcut_keys(frame.deck_keys)
        self.label = f'frame {k} (t {t:.3f} s)'
        return frame

    def desk(self, without=('kb',)):
        """((light's slot, its lights), ...) of the desk lights, as Frame names them."""
        return [(slot, getattr(self.frame, slot)) for _, slot in self.order if slot not in without]


def every_scene(shard=''):
    """[(channel, scene class, its name)]: every scene of anims.SCENES, and each theme's new
    look (rig_<theme>.Scene) as '<theme> new look' when the side has rig.py; only those of
    `shard` (LETTERS) if one is named."""
    anims, = app('anims')
    plan = [(name, anims.SCENES[name], name) for name in anims.SCENES]
    try:
        rig, = app('rig')
    except ImportError:
        rig = None
    for theme in rig.THEMES if rig is not None else ():
        made = rig.scene_class(theme)
        if made is not None:
            plan.append((f'{theme} new look', made, theme))
    return sorted((entry for entry in plan if not shard or in_shard(entry[2], shard, LETTERS)),
                  key=lambda entry: entry[0])


def twice(plan):
    """Each channel of a plan twice: dense (frames at 36 a second, a stall now and then) and
    over minutes (a frame every LOOK_STEP, for the looks' long cycles: firefly's 100 s
    gathering, beads' heavy drop, the cycle's later scenes)."""
    return sorted([(channel, made, name, False) for channel, made, name in plan]
                  + [(f'{channel} over minutes', made, name, True) for channel, made, name in plan],
                  key=lambda entry: entry[0])


def drawn_frames(made, name, minutes, frames):
    """The frames of one channel of twice(): (Drawn, how many)."""
    steps = Steps(LOOK_STEP) if minutes else Steps(DT, stalls=True)
    return Drawn(made(), name, steps), (max(1, frames // 2) if minutes else frames)


def in_shard(name, shard, shards):
    """Whether a channel named `name` is drawn in `shard`, a range of first letters ('a-e'):
    by the name alone, so a channel lands in the same part on both sides. A name that no
    range takes goes to the last."""
    first = name[:1].lower()
    for one in shards:
        low, _, high = one.partition('-')
        if low <= first <= (high or low):
            return one == shard
    return shard == shards[-1]


LETTERS = ('a-e', 'f-z')       # the parts of the surfaces that draw every scene: about even
THIRDS = ('a-d', 'e-e', 'f-z')  # beads, ember, firefly apart


def frame_label(k):
    return f'frame {k} (t {k * DT:.3f} s)'


SCENE_NEEDS = ('anims', 'engine', 'controls', 'shortcuts')        # every_scene and Drawn


@surface('scenes', ('anims', 'engine', 'controls', 'linkmap'),
         "every scene of anims.SCENES on the fans, frame by frame: drawn as tools/regress.py has "
         "always drawn them (no knobs), again with the knobs turned and pressed and a long frame now "
         "and then, and over minutes", shards=LETTERS, weight=12.0)
def draw_scenes(out, shard, frames):
    anims, engine = app('anims', 'engine')
    fans = None if out.legacy else fan_segments()
    names = sorted(name for name in anims.SCENES if not shard or in_shard(name, shard, LETTERS))
    plan = sorted([(name, name, 'plain') for name in names]
                  + ([] if out.legacy else [(f'{name} with knobs', name, 'knobs') for name in names]
                     + [(f'{name} over minutes', name, 'minutes') for name in names]))
    if out.legacy:
        out.plan([channel for channel, _, _ in plan])
    for channel, name, how in plan:
        out.channel(channel)
        scene, frame = anims.SCENES[name](), engine.Frame()
        if how == 'plain':
            for k in range(frames):
                t = k * DT
                frame.clear()
                scene.render(frame, t, DT)
                out.lights(frame.buf, frame_label(k), fans)
            continue
        knobs, steps = Knobs(), Steps(DT, stalls=True) if how == 'knobs' else Steps(LOOK_STEP)
        asked, warps = 0, hashlib.sha256()
        for k in range(frames if how == 'knobs' else max(1, frames // 2)):
            t, dt = steps.next(k)
            frame.dials = knobs.step(k, dt)
            frame.clear()
            frame.show = SHOW + t
            scene.render(frame, t, dt)
            out.lights(frame.buf, f'frame {k} (t {t:.3f} s)', fans)
            if frame.warp:
                asked += 1
                warps.update(f'{k} {canon(frame.warp)}\n'.encode())
        out.value({'frames asking for Time Warp': asked, 'what they asked': warps.hexdigest()[:16]}, 'Time Warp')


@surface('kb-looks', SCENE_NEEDS,
         "the keyboard's 146 lights in every scene and every theme's new look, frame by frame in "
         "engine.run's order and again over minutes (kb_looks.py, and the wash of a scene without a "
         "look of its own)", shards=LETTERS, weight=28.0, optional=('rig',))
def draw_kb_looks(out, shard, frames):
    for channel, made, name, minutes in twice(every_scene(shard)):
        out.channel(channel)
        drawn, count = drawn_frames(made, name, minutes, frames)
        for k in range(count):
            frame = drawn.step(k)
            out.lights(frame.kb, drawn.label, (('keyboard', len(frame.kb)),))


@surface('desk', SCENE_NEEDS,
         "the mouse, the headset stand, the mousepad, the dial rings and the deck's keys in every "
         "scene and every theme's new look (the theme and shortcut keys painted over), frame by frame "
         "and again over minutes", shards=LETTERS, weight=28.0, optional=('rig',))
def draw_desk(out, shard, frames):
    for channel, made, name, minutes in twice(every_scene(shard)):
        out.channel(channel)
        drawn, count = drawn_frames(made, name, minutes, frames)
        for k in range(count):
            drawn.step(k)
            parts = drawn.desk()
            out.lights([c for _, lights in parts for c in lights], drawn.label,
                       [(slot, len(lights)) for slot, lights in parts])


@surface('rig-scenes', ('rig', 'engine', 'controls', 'shortcuts', 'linkmap'),
         "each theme's new look on this PC's fans (rig_<theme>.Scene), on the shared show time, with the "
         "knobs, standing the fans by the fixed fan-layout.json, frame by frame and over minutes",
         weight=5.0)
def draw_rig_scenes(out, shard, frames):
    rig, = app('rig')
    fans = fan_segments()
    plan = [(theme, rig.scene_class(theme), theme) for theme in rig.THEMES if rig.scene_class(theme) is not None]
    for channel, made, name, minutes in twice(plan):
        out.channel(channel)
        drawn, count = drawn_frames(made, name, minutes, frames)
        for k in range(count):
            out.lights(drawn.step(k).buf, drawn.label, fans)


@surface('rig-scenes-no-layout', ('rig', 'engine', 'controls', 'shortcuts', 'linkmap'),
         "each theme's new look on this PC's fans once more, as rig-scenes draws it, on a PC whose 3D page "
         "has saved no fan-layout.json: every look then stands the fans by the copy the code keeps of "
         "where they are, which no surface that has the saved layout draws", weight=5.0)
def draw_rig_scenes_no_layout(out, shard, frames):
    (Path(os.environ['XDG_STATE_HOME']) / 'rgb' / 'fan-layout.json').unlink()       # the side's own, before a look is loaded
    draw_rig_scenes(out, shard, frames)


def slave_lights(rig, rows=SLAVE_MAP):
    told = {'case': '7000d', 'devices': [dict(zip(SLAVE_FIELDS, row)) for row in rows]}
    return rig.told_lights(told)


def runs_of(lights):
    """((device, its lights), ...) in order: the segments of a row of a machine's lights."""
    runs = []
    for light in lights:
        if runs and runs[-1][0] == light.device:
            runs[-1][1] += 1
        else:
            runs.append([light.device, 1])
    return tuple((name, count) for name, count in runs)


@surface('rig-looks', ('rig',),
         "the slave lit by each theme's look (rig_<theme>.Look through rig.Machine) over the fixed "
         "map: the whole machine, each hub and the graphics card, over 346 s of show time; the whole "
         "machine again with two devices nobody placed (HALF_MAP); and the maps' lights and places",
         shards=THIRDS, weight=14.0)
def draw_rig_looks(out, shard, frames):
    rig, = app('rig')
    maps = {'': slave_lights(rig), 'half mapped': slave_lights(rig, HALF_MAP)}
    machines = {name: rig.Machine(lights) for name, lights in maps.items()}
    plan = [('the map', None, None, ''), ('the map half mapped', None, None, 'half mapped')]
    for theme in rig.THEMES:
        plan.append((theme, theme, None, ''))
        plan.append((f'{theme} half mapped', theme, None, 'half mapped'))
        plan += [(f'{theme} {part}', theme, part, '') for part in SLAVE_PARTS]
    for channel, theme, part, which in sorted(plan):
        if shard and not in_shard(channel, shard, THIRDS):
            continue
        out.channel(channel)
        lights, machine = maps[which], machines[which]
        if theme is None:
            out.value([(light.device, light.kind, light.ring, light.index, light.face) for light in lights], 'lights')
            out.numbers([v for light in lights for v in (light.at if light.at is not None else (math.nan,) * 3)],
                        'places (mm)')
            continue
        devices = None if part is None else set(SLAVE_PARTS[part])
        segments = runs_of([light for light in lights if devices is None or light.device in devices])
        for k in range(frames):
            t = SHOW + k * LOOK_STEP
            out.lights(machine.row(theme, t, devices, chosen=CHOSEN), f'show {k * LOOK_STEP:.3f} s', segments)
        out.value(dict(machine.faults), 'faults')


@surface('cooler-screens', ('rig', 'coolerscreen', 'screen_sheet'),
         "the slave's cooler screen: which picture each theme's picker (rig_<theme>_screen.py, "
         "through rig.screen_frame) shows over 200 s, every picture of each loop and the reports that "
         "carry them, and the 3D page's sheet of them", weight=2.5)
def draw_cooler_screens(out, shard, frames):
    import base64
    rig, coolerscreen, screen_sheet = app('rig', 'coolerscreen', 'screen_sheet')
    themes = sorted(set(rig.THEMES) | {'cycle'})       # cycle: a theme with no picker and no pictures
    plan = sorted([(f'{theme} {what}', theme, what) for theme in themes for what in ('picks', 'pictures', 'sheet')])
    loops = {}
    for channel, theme, what in plan:
        out.channel(channel)
        if theme not in loops:
            loops[theme] = coolerscreen.theme_loop(theme)
        loop = loops[theme]
        if what == 'picks':
            rate, count = (loop[0], len(loop[1])) if loop is not None else (10, 100)
            for chosen in (None, CHOSEN, SHOW + 61.3):
                for block in range(0, 2 * frames, 250):
                    picks = [rig.screen_frame(theme, SHOW + n * 0.05, chosen, count, rate)
                             for n in range(block, min(2 * frames, block + 250))]
                    out.numbers(picks, f'chosen {"none" if chosen is None else round(chosen - SHOW, 1)}, '
                                       f'show {block * 0.05:.2f} s on')
        elif what == 'pictures':
            out.value(None if loop is None else {'rate': loop[0], 'count': len(loop[1])}, 'loop')
            if loop is not None:
                packets = hashlib.sha256()
                for n, jpeg in enumerate(loop[1]):
                    out.jpeg(jpeg, f'picture {n}')
                    for packet in coolerscreen.packets(jpeg):
                        packets.update(packet)
                out.value(packets.hexdigest(), 'every report of every picture')
            still = coolerscreen.theme_picture(theme)
            if still is not None:
                out.jpeg(still, 'the still')
        else:
            made = screen_sheet.sheet(theme)
            if made is None:
                out.value(None, 'no sheet')
            else:
                picture = made.get('picture', '')
                out.value({key: value for key, value in made.items() if key != 'picture'}, 'sheet')
                out.jpeg(base64.b64decode(picture.split(',', 1)[-1]), 'sheet picture')


def beat_settings(theme, at, brightness=1.0, warp=False, colour=(0, 0, 0), turn=0, picture=None):
    settings = {'theme': theme, 'theme_at': at, 'brightness': brightness, 'warp': warp, 'warp_colour': colour,
                'warp_turn': turn, 'version': '1.0.0'}
    if picture is not None:
        settings['warp_picture'] = picture
    return settings


# (seconds into the run it arrives, the master's settings): a change of theme heard late,
# one replaced before it showed, the brightness eased, Time Warp in a colour and off again,
# the fans held on the theme's picture, and a change out of it
BEATS = ((0.0, beat_settings('ember', SHOW - 30.0)),
         (4.0, beat_settings('ember', SHOW - 30.0, brightness=0.6)),
         (6.0, beat_settings('firefly', SHOW + 5.8, brightness=0.6)),
         (6.2, beat_settings('beads', SHOW + 6.1, brightness=0.6)),
         (10.0, beat_settings('beads', SHOW + 6.1, brightness=0.9, warp=True, colour=(255, 64, 0))),
         (12.0, beat_settings('beads', SHOW + 6.1, brightness=0.9)),
         (13.0, beat_settings('beads', SHOW + 6.1, brightness=0.9, picture=SHOW + 12.9)),
         (16.0, beat_settings('ember', SHOW + 15.9)))
HELD = ((0, 34), (68, 18), (200, 20))       # the runs of a row Time Warp holds: (first light, how many)


@surface('follow', ('follow',),
         "what a slave shows from the master's beat (follow.py): each theme's plain row, and a slave "
         "following a scripted run of beats (changes of theme, the brightness, Time Warp)", weight=1.0)
def draw_follow(out, shard, frames):
    follow, = app('follow')
    out.channel('following')
    following, beats = follow.Following(), list(BEATS)
    for k in range(max(1, frames // 2)):
        show = SHOW + k * 0.02
        while beats and SHOW + beats[0][0] <= show:
            following.take(beats.pop(0)[1], show)
        row = following.frame(show, 369, held=HELD, made_up=(k // 50) % 2 == 0)
        out.parts([('row', row), ('shown', canon(following.shown(show)).encode())], f'show {k * 0.02:.2f} s')
    out.channel('plain')
    for theme in ('a theme from next year', 'beads', 'ember', 'firefly'):
        for count in (0, 1, 7, 34, 369):
            for k in range(max(1, frames // 20)):
                out.lights(follow.plain(theme, SHOW + k * 1.37, count), f'{theme}, {count} lights, show {k * 1.37:.2f} s')
    out.channel('still')
    for theme in ('beads', 'ember', 'firefly'):
        for made_up in (False, True):
            settings = beat_settings(theme, SHOW - 4.0, picture=SHOW + 3.0)
            out.value(follow.still(settings, 369, held=HELD, made_up=made_up), f'{theme}, made up {made_up}')


class ShowAt:
    """The master's show clock (beat.ShowClock) as leading.settings_of reads it: a stopwatch
    reading `at` is show time SHOW + at."""

    @staticmethod
    def now(at=None):
        return SHOW + (0.0 if at is None else at)


# What the engine plays (telemetry.playing), as the beat to the slaves is made of it: (theme,
# the stopwatch time it was chosen at, brightness, Time Warp's choice, the blades' way, the
# stopwatch time of the picture the fans are held on)
PLAYING = (('ember', 12.5, 1.0, None, 0, None),
           ('beads', 3.0, 0.6, ('color', (255, 64, 0)), 2, None),
           ('firefly', 40.0, 1.0, ('theme', 1), -1, 41.5),
           ('firefly', 40.0, 1.0, ('theme', 2), 3, None),
           ('ember', 0.5, 1.7, None, 0, None),
           ('beads', -9.0, -0.2, ('color', (0, 255, 190)), -3, 2.0))
SLAVE_HELD = {'card': (), 'hub 34CD': ((0, 34), (68, 34)), 'hub AB12': ((0, 34),)}


@surface('follow-looks', ('follow', 'rig', 'leading', 'beat'),
         "a slave's hubs and card as keeper.py and the 3D page draw them: follow.Following over the "
         "scripted beats with each part's look (rig.row_of), fades and Time Warp included; and the "
         "settings and lines of the beat the master makes of what it plays (leading.settings_of, "
         "beat.beat, beat.hold)", weight=2.0)
def draw_follow_looks(out, shard, frames):
    follow, rig, leading, beat = app('follow', 'rig', 'leading', 'beat')
    machine = rig.Machine(slave_lights(rig))
    parts = sorted(SLAVE_PARTS)
    rows = {part: rig.row_of(machine, SLAVE_PARTS[part]) for part in parts}
    counts = {part: machine.count(set(SLAVE_PARTS[part])) for part in parts}
    out.channel('hub rows')
    following, beats = follow.Following(), list(BEATS)
    for k in range(max(1, frames // 2)):
        show = SHOW + k * 0.02
        while beats and SHOW + beats[0][0] <= show:
            following.take(beats.pop(0)[1], show)
        made_up = (k // 50) % 2 == 0
        out.parts([(part, following.frame(show, counts[part], rows[part], SLAVE_HELD[part], made_up)) for part in parts],
                  f'show {k * 0.02:.2f} s')
    out.value(dict(machine.faults), 'faults')
    out.channel('the beat')
    for n, playing in enumerate(PLAYING):
        settings = refused(leading.settings_of, playing, ShowAt())
        out.value(settings, f'what is played {n}: its settings')
        if isinstance(settings, dict):
            out.value(refused(beat.beat, 7 + n, SHOW + n, 0.004, settings['theme'], settings['theme_at'],
                              settings['brightness'], settings['warp'], settings['warp_colour'],
                              settings['warp_turn'], '1.0.0'), f'what is played {n}: its beat')
            out.value(refused(beat.hold, settings['warp_picture'] is not None, settings['warp_picture'] or 0.0),
                      f'what is played {n}: its hold')


@surface('key-icons', ('key_icons', 'deck_icons'),
         "every picture key's loop (key_icons/), frame by frame, as the deck's bank draws them",
         shards=('apps', 'screens', 'themes'), weight=17.0)
def draw_key_icons(out, shard, frames):
    key_icons, deck_icons = app('key_icons', 'deck_icons')
    names = {'themes': key_icons.THEMES, 'apps': key_icons.NAMES,
             'screens': tuple(key_icons.SCREENS) + (key_icons.MONITOR,)}[shard]
    hz = deck_icons.HZ
    for name in sorted(names):
        out.channel(name)
        source = key_icons.load(name)
        if source is None:
            out.value(None, 'it does not load')
            continue
        loop_s, render = source
        count = round(loop_s * hz)
        out.value({'loop_s': loop_s, 'poster_s': key_icons.POSTER_S.get(name), 'frames': count}, 'the loop')
        for i in range(count):
            out.image(render(i / hz), f'frame {i} (t {i / hz:.3f} s)')


def made_up_icon(name):
    """A loop made here, not by the app: a picture that moves, the same on both sides, so that
    what is compared is the deck's way of playing pictures and nothing of the pictures' own."""
    from PIL import Image, ImageDraw
    seed = zlib.crc32(name.encode())
    tone = ((seed >> 16) & 255, (seed >> 8) & 255, seed & 255)

    def render(t):
        img = Image.new('RGB', (160, 160), tuple(c // 4 for c in tone))
        draw = ImageDraw.Draw(img)
        for y in range(0, 160, 6):
            draw.line((0, y, 159, (y + int(40 * t)) % 160), fill=(y, 255 - y, (y * 3 + seed) % 256), width=2)
        x = int(160 * (t % 1.0))
        draw.rectangle((x - 18, 20, x + 18, 140), fill=tone)
        lift = int(28 * math.sin(2 * math.pi * t))
        draw.ellipse((50, 50 + lift, 110, 110 + lift), fill=(255 - tone[0], 210, tone[2]))
        return img
    return render


WARP_OPENS = (1.0, 3.5, 5.0, 6.3, 8.0)     # the Time Warp page opens (its key pressed) at these seconds
PAD_OPENS = (2.0, 4.0, 7.0)                 # and the number pad page, never while the other is open


def made_up_bank(deck_icons, key_icons):
    """deck_icons' own IconBank, every loop made up here (made_up_icon) and drawn through it
    at once, on this thread."""
    own_load = key_icons.load

    def load(name):
        key_icons.POSTER_S[name] = 0.5
        return 1.0, made_up_icon(name)
    key_icons.load = load
    try:
        bank = deck_icons.IconBank(start=False)
        bank._build()
    finally:
        key_icons.load = own_load
    return bank


def deck_moment(now):
    """The deck's main page at `now` seconds: (scene, the keys' brightness, presses so far
    {key: when, the last press of each}, the screen saver on, the monitor on)."""
    scene = ('ember' if now < 1.5 else 'beads' if now < 1.7 else 'firefly' if now < 4.0
             else 'ember' if now < 8.0 else 'cycle')
    level = 1.0 if now < 3.5 else 0.55 if now < 7.0 else 0.3 if now < 9.0 else 1.0
    presses = [(9, 2.5), (10, 2.62), (3, 3.0), (7, 5.0), (6, 6.0), (2, 6.1), (11, 9.4)]
    presses += [(8, at) for at in WARP_OPENS] + [(0, at) for at in PAD_OPENS]
    pressed = {key: at for key, at in sorted(presses, key=lambda press: press[1]) if at <= now}
    return scene, level, pressed, 5.0 <= now < 7.5, not 6.0 <= now < 8.0


def theme_page_script(menu):
    """The theme page's script: (seconds, a key of the page or 'open'). Opened, turned on two
    sheets and back one, a theme with no picture pressed, the theme key's own place pressed
    within the guard after an opening (it chooses nothing), Back."""
    return ((1.0, 'open'), (1.6, menu.NEXT), (2.2, menu.NEXT), (2.3, menu.NEXT), (2.9, menu.SLOTS[1]), (3.3, menu.PREV),
            (3.9, menu.BACK), (5.0, 'open'), (5.1, menu.KEY), (5.8, menu.SLOTS[0]), (6.4, menu.BACK))


@surface('deck-icons', ('deck_icons', 'deck_view', 'key_icons', 'controls', 'shortcuts'),
         "how the deck plays its picture keys (deck_icons.py): the theme keys waking, sleeping and "
         "squeezed, the shortcut keys, the screen saver and monitor keys, as the JPEGs the deck is "
         "sent; the stills and answers of the case viewer's drawn deck (deck_view.py). Over made-up "
         "loops, so that only the playing is compared (key-icons compares the loops). On a tree with "
         "the theme page (theme_page.py), the theme keys are its one key on the main page, and the "
         "page's plain pictures and the page played over 21 made-up themes are held too", weight=3.0)
def draw_deck_icons(out, shard, frames):
    from PIL import Image
    deck_icons, deck_view, key_icons, controls, shortcuts = app('deck_icons', 'deck_view', 'key_icons',
                                                                'controls', 'shortcuts')
    bank = made_up_bank(deck_icons, key_icons)
    # a tree with the theme page has one theme key, which shows the lights' theme (controls reads
    # theme_menu and theme_page, so they are asked of it); one from before it has three
    menu, page = getattr(controls, 'theme_menu', None), getattr(controls, 'theme_page', None)
    theme_keys = {menu.KEY: None} if menu is not None else {k: name for k, (name, _) in controls.THEME_KEYS.items()}
    shortcut_keys = {k: name for k, (name, _) in launch_keys(shortcuts).items()}

    def players():
        return {'theme keys': page.DoorKey(bank) if page is not None else deck_icons.ThemeKeys(bank, theme_keys),
                'shortcut keys': deck_icons.ShortcutKeys(bank, shortcut_keys),
                'screen key': deck_icons.ToggleKey(bank, controls.SCREEN_KEY),
                'monitor key': deck_icons.ToggleKey(bank, controls.MONITOR_KEY)}

    def play(name, player, now):
        scene, level, pressed, saver, monitor = deck_moment(now)
        if name == 'theme keys':
            return player.pictures(scene, now, level, now, pressed)
        if name == 'shortcut keys':
            return player.pictures(now, level, now, pressed)
        if name == 'screen key':
            return player.pictures(controls.screen_icon(scene), saver, now, level, now, pressed)
        return player.pictures(key_icons.MONITOR, monitor, now, level, now, pressed)

    def viewer_stills(out, passes):
        view, mine = deck_view.DeckView(), players()
        view.opened()
        owners = [None] * 12
        for key in theme_keys:
            owners[key] = mine['theme keys']
        for key in shortcut_keys:
            owners[key] = mine['shortcut keys']
        owners[controls.SCREEN_KEY], owners[controls.MONITOR_KEY] = mine['screen key'], mine['monitor key']
        names = controls.remote_names('main')
        for p in range(passes):
            now = p / DECK_HZ
            Clock.now = 1000.0 + now
            scene, level, _, _, _ = deck_moment(now)
            covered = set()
            if play('theme keys', mine['theme keys'], now) is not None:
                covered |= mine['theme keys'].ready_keys()
            play('shortcut keys', mine['shortcut keys'], now)
            covered |= mine['shortcut keys'].ready_keys()
            play('screen key', mine['screen key'], now)
            covered |= mine['screen key'].ready_keys(controls.screen_icon(scene))
            play('monitor key', mine['monitor key'], now)
            covered |= mine['monitor key'].ready_keys(key_icons.MONITOR)
            view.note(now, deck_view.shown(owners, covered), owners, level, 'main', names,
                      (('brightness', round(level * 100)), ('fans', 50)))
            answer = view.answer()
            out.value((answer['revision'], answer['page'], answer['level'], [key is not None for key in answer['keys']]),
                      f'pass {p} ({now:.3f} s)')
        out.value(view.answer(), 'the last answer')
        view.lcd = Image.linear_gradient('L').resize((720, 384)).convert('RGB')
        out.value(view.screen(now=50.0), 'the screen')

    def theme_page(out, passes):
        pictures = page.theme_keys
        for name, img in (('back', pictures.back()), ('earlier', pictures.earlier()), ('later', pictures.later()),
                          ('empty', pictures.empty()), ('plain', pictures.plain('ember', (255, 64, 0), False)),
                          ('plain, chosen', pictures.plain('ember', (255, 64, 0), True)),
                          ('plain, the longest name', pictures.plain('abcdefghijkl', (20, 200, 255), False))):
            out.image(img, name)
        out.value({'key': menu.KEY, 'prev': menu.PREV, 'back': menu.BACK, 'next': menu.NEXT, 'slots': menu.SLOTS,
                   'themes': menu.THEMES, 'guard_s': menu.GUARD_S}, 'the page')
        # the project's own themes, whose pictures the bank has, then eighteen nobody drew: three sheets
        themes = tuple(menu.THEMES) + tuple((f'{chr(97 + n // 26)}{chr(97 + n % 26)}', (10 + 9 * n, 200 - 7 * n, 40 + 11 * n))
                                             for n in range(18))
        events, keys, picker = list(theme_page_script(menu)), page.PageKeys(bank), page.Picker()
        for p in range(passes):
            now = p / DECK_HZ
            scene, level, _, _, _ = deck_moment(now)
            was = picker.page
            while events and events[0][0] <= now:
                _, what = events.pop(0)
                picker = picker.opened(scene, now, themes) if what == 'open' else picker.press(what, now, themes)[0]
            if picker.page != was:
                keys.forget()                           # a flip: what the keys showed is forgotten (engine.Deck.send)
            shown = keys.pictures(picker, scene, now, level, now, themes) if picker.page else {}
            out.parts([(f'key {key}', jpeg) for key, jpeg in sorted(shown.items())], f'pass {p} ({now:.3f} s)', jpegs=True)
            out.value((picker.page, picker.sheet, controls.remote_names('themes', picker.sheet, themes) if picker.page else None),
                      f'pass {p}: the page, its sheet and its names')
        out.value(keys.steady, 'what each key shows standing')

    passes = max(1, frames // 2)
    for channel in sorted(list(players()) + ['posters', 'viewer stills'] + (['theme page'] if page is not None else [])):
        out.channel(channel)
        if channel == 'theme page':
            theme_page(out, passes)
        elif channel == 'posters':
            for name in sorted(bank.frames):
                for asleep in (False, True):
                    out.image(deck_icons.poster(bank, name, asleep), f'{name}{" asleep" if asleep else ""}')
        elif channel == 'viewer stills':
            viewer_stills(out, passes)
        else:
            player = players()[channel]
            for p in range(passes):
                now = p / DECK_HZ
                Clock.now = 1000.0 + now
                shown = play(channel, player, now)
                parts = [('not ready', None)] if shown is None else [(f'key {key}', shown[key]) for key in sorted(shown)]
                out.parts(parts, f'pass {p} ({now:.3f} s)', jpegs=True)
            out.value(player.steady, 'what each key shows standing')


@surface('pad-keys', ('pad_keys', 'numpad'),
         "the number pad page's pictures in each family (pad_keys/), the stand-in for a family that "
         "fails, each family's signs, and the page and its key played as the deck is sent them", weight=3.0)
def draw_pad_keys(out, shard, frames):
    pad_keys, numpad = app('pad_keys', 'numpad')
    plan = sorted([(f'{style} pictures', style) for style in pad_keys.STYLES]
                  + [(f'{style} signs', style) for style in pad_keys.STYLES]
                  + [('plain', None), ('door key', None), ('page keys', None), ('a theme with no family', None)])
    passes = max(1, frames // 2)
    for channel, style in plan:
        out.channel(channel)
        if channel.endswith(' pictures'):
            for label in pad_keys.LABELS:
                out.image(pad_keys.picture(style, label), label)
        elif channel.endswith(' signs'):
            family = importlib.import_module(app_files.module(Side.root, f'pad_keys.{style}'))
            for label in pad_keys.LABELS:
                out.image(family.sign(label), label)
        elif channel == 'plain':
            for label in pad_keys.LABELS:
                out.image(pad_keys.plain(label), label)
        elif channel == 'a theme with no family':
            out.value(pad_keys.style('cycle'), 'its family')
            out.image(pad_keys.picture('cycle', '5'), '5')
        elif channel == 'door key':
            door = numpad.DoorKey()
            for p in range(passes):
                now = p / DECK_HZ
                scene, level, pressed, _, _ = deck_moment(now)
                open_now = pad_open(now)
                if open_now != pad_open(now - 1 / DECK_HZ):
                    door.forget()                       # the page opened or closed over it
                shown = {} if open_now else door.pictures(scene, level, now, pressed)
                out.parts([(f'key {key}', jpeg) for key, jpeg in sorted(shown.items())], f'pass {p} ({now:.3f} s)',
                          jpegs=True)
        else:
            page, pad, look, rolling = numpad.PageKeys(), numpad.Pad(), None, False
            # its keys: a digit twice quickly, another, the point, a key within the guard after
            # opening (it types nothing), a 0; Back closes it
            presses = {int(DECK_HZ * at): key for at, key in ((2.2, 4), (2.25, 4), (2.6, 8), (2.9, numpad.BACK),
                                                              (4.1, 11), (4.2, 0), (4.5, numpad.BACK), (7.5, 10),
                                                              (7.8, numpad.BACK))}
            for p in range(passes):
                now = p / DECK_HZ
                scene, level, _, _, _ = deck_moment(now)
                if p in {int(DECK_HZ * at) for at in PAD_OPENS}:
                    pad = pad.opened(now)
                if p in presses:
                    pad, _ = pad.press(presses[p], now)       # what it would type is not asked for
                ready = 2.0 <= now < 6.0
                if (pad.page, pad_keys.style(scene), ready) != look:
                    if look is None or pad.page != look[0]:
                        page.forget()                   # a flip (engine.Deck.send)
                    look, rolling = (pad.page, pad_keys.style(scene), ready), True
                if pad.page:
                    shown = page.pictures(pad, scene, ready, level, now, numpad.FLIP_KEYS if rolling else None)
                    rolling = rolling and page.behind
                else:
                    shown = {}
                out.parts([(f'key {key}', jpeg) for key, jpeg in sorted(shown.items())], f'pass {p} ({now:.3f} s)',
                          jpegs=True)
            out.value(page.steady, 'what each key shows standing')


def pad_open(now):
    """Whether the number pad page is open at `now` (PAD_OPENS, each left by Back 0.9, 0.5 and 0.8 s on)."""
    return any(at <= now < at + held for at, held in zip(PAD_OPENS, (0.9, 0.5, 0.8)))


def warp_events(warp_menu):
    """The Time Warp page's script: (seconds, what, argument). A colour chosen and the page left
    at once (the door's blades settle on the main page), the blades turned and stood, the
    theme's picture, another colour, Off and the page left as the door lets go, the theme
    pressed twice."""
    first, blue = min(warp_menu.COLORS), max(warp_menu.COLORS)
    opens = iter(WARP_OPENS)
    return ((next(opens), 'open', None), (1.5, 'press', first), (1.6, 'press', warp_menu.BACK),
            (2.4, 'turn', 7), (2.9, 'turn', 9), (3.2, 'turn', -4),
            (next(opens), 'open', None), (3.6, 'press', warp_menu.THEME), (3.7, 'press', warp_menu.BACK),
            (4.6, 'stood', None),
            (next(opens), 'open', None), (5.2, 'press', blue), (5.3, 'press', warp_menu.BACK), (5.6, 'turn', -12),
            (next(opens), 'open', None), (6.35, 'press', warp_menu.OFF), (6.4, 'press', warp_menu.BACK),
            (next(opens), 'open', None), (8.4, 'press', warp_menu.THEME), (8.9, 'press', warp_menu.THEME),
            (9.6, 'press', warp_menu.OFF), (9.8, 'press', warp_menu.BACK))


class WarpScript:
    """warp_page.Warp moved through warp_events(), pass by pass."""

    def __init__(self, warp_page, warp_menu):
        self.warp = warp_page.Warp()
        self.events = list(warp_events(warp_menu))

    def at(self, now):
        while self.events and self.events[0][0] <= now:
            _, what, arg = self.events.pop(0)
            if what == 'open':
                self.warp = self.warp.opened()
            elif what == 'press':
                self.warp = self.warp.press(arg, now)
            elif what == 'turn':
                self.warp = self.warp.turned(arg)
            else:
                self.warp = self.warp.stood()
        return self.warp


@surface('warp-keys', ('warp_keys', 'warp_page', 'warp_menu'),
         "the Time Warp page's pictures (warp_keys.py: the door at every step of its blades, Back, Off, "
         "the theme key and the nine colours) and the page and its door played as the deck is sent them "
         "(warp_page.py), and which key is which (warp_menu.py)", weight=2.5)
def draw_warp_keys(out, shard, frames):
    warp_keys, warp_page, warp_menu = app('warp_keys', 'warp_page', 'warp_menu')
    lit = (None, (255, 0, 0), (0, 60, 255), (255, 255, 255), 'beads', 'cycle', 'ember', 'firefly')
    steps = getattr(warp_keys, 'FROZEN_STEPS', 8)
    passes = max(1, frames // 2)
    for channel in ('door key', 'door pictures', 'menu', 'page keys', 'page pictures'):
        out.channel(channel)
        if channel == 'door pictures':
            for light in lit:
                for step in range(steps + 1):
                    out.image(warp_keys.door(light, step / steps), f'{light} at {step} of {steps}')
        elif channel == 'page pictures':
            out.image(warp_keys.back(), 'back')
            for chosen in (False, True):
                out.image(warp_keys.off(chosen), f'off, chosen {chosen}')
                for scene in ('beads', 'cycle', 'ember', 'firefly'):
                    out.image(warp_keys.theme(scene, chosen), f'theme {scene}, chosen {chosen}')
                for key in sorted(warp_menu.COLORS):
                    name, rgb = warp_menu.COLORS[key]
                    out.image(warp_keys.swatch(rgb, chosen), f'{name}, chosen {chosen}')
        elif channel == 'menu':
            out.value({'key': warp_menu.KEY, 'back': warp_menu.BACK, 'off': warp_menu.OFF,
                       'theme': warp_menu.THEME, 'colours': warp_menu.COLORS}, 'the page')
        else:
            script = WarpScript(warp_page, warp_menu)
            player = warp_page.DoorKey() if channel == 'door key' else warp_page.PageKeys()
            rolling, open_before = False, None
            for p in range(passes):
                now = p / DECK_HZ
                scene, level, pressed, _, _ = deck_moment(now)
                warp = script.at(now)
                if warp.page != open_before:            # a flip: what the keys showed is forgotten (engine.Deck.send)
                    open_before, rolling = warp.page, True
                    player.forget()
                if channel == 'door key':
                    shown = {} if warp.page else player.pictures(warp, scene, level, now, pressed)
                elif warp.page:
                    shown = player.pictures(warp, scene, level, now, warp_page.FLIP_KEYS if rolling else None)
                    rolling = rolling and player.behind
                else:
                    shown = {}
                out.parts([(f'key {key}', jpeg) for key, jpeg in sorted(shown.items())], f'pass {p} ({now:.3f} s)',
                          jpegs=True)
            out.value(player.steady, 'what each key shows standing')


def moving_strand(t, count):
    """A strand of colours made here, moving, standing for what a scene drew."""
    return [(128.0 + 120.0 * math.sin(0.9 * t + 0.05 * i), 128.0 + 120.0 * math.sin(1.3 * t + 0.07 * i + 1.0),
             128.0 + 120.0 * math.sin(0.7 * t + 0.11 * i + 2.0)) for i in range(count)]


@surface('warp-lights', ('warp_page', 'warp_menu', 'fanhold', 'warp_match', 'engine', 'linkmap'),
         "the Time Warp page on the lights: the page's value through a script of presses and turns "
         "(warp_page.Warp), the scene's fans held and let go (fanhold.Hold) and the RAM's and board's "
         "tint (warp_match.Tint), over a made-up moving strand", weight=1.5)
def draw_warp_lights(out, shard, frames):
    warp_page, warp_menu, fanhold, warp_match, engine, linkmap = app('warp_page', 'warp_menu', 'fanhold',
                                                                     'warp_match', 'engine', 'linkmap')
    passes = max(1, frames // 2)
    fans = fan_segments()
    every_fan = frozenset(linkmap.FAN_LEDS)
    for channel in ('fans held', 'page', 'tint'):
        out.channel(channel)
        script = WarpScript(warp_page, warp_menu)
        hold, tint, frame = fanhold.Hold(), warp_match.Tint(), engine.Frame()
        for p in range(passes):
            now = p / DECK_HZ
            warp = script.at(now)
            label = f'pass {p} ({now:.3f} s)'
            if channel == 'page':
                out.value((warp.page, warp.choice, warp.since, warp.start, warp.takes, warp.turn, warp.clicks,
                           warp.setting, warp.brightness(0.6, now), warp.frozen(now)), label)
            elif channel == 'fans held':
                frame.clear()
                frame.buf[:] = moving_strand(now, len(frame.buf))
                own = every_fan - {13} if now >= 5.0 else every_fan       # fan-13 taken over through the API
                switching = 6.0 <= now < 7.9                                # a theme switch fading
                asked = hold.apply(frame, warp.choice, now, own, switching, warp.setting)
                out.lights(frame.buf, label, fans)
                out.value((sorted(frame.warp.items()), sorted(asked), hold.picture), label)
            else:
                playing = ('ember', 0.0, 1.0, warp.choice, warp.turn, None)
                tint.see(playing, now)
                out.value((warp_match.chosen(playing), tint.at(now), tint.step(now)), label)
                out.lights(tint.over(moving_strand(now, 5), now), label)


@surface('backdrops', ('backdrops', 'engine', 'anims'),
         "each theme's animated deck screen behind the gauges (backdrops/), frame by frame at the "
         "screen's 18 a second and again over minutes (its 80 s cycles and its clouds), and the wash "
         "a scene without one gets (engine.default_lcd)", shards=THIRDS, weight=18.0)
def draw_backdrops(out, shard, frames):
    backdrops, engine, anims = app('backdrops', 'engine', 'anims')
    plan = [(name, name, False) for name in backdrops.NAMES] + [(f'{name} over minutes', name, True)
                                                                for name in backdrops.NAMES]
    for channel, name, minutes in sorted(plan):
        if shard and not in_shard(name, shard, THIRDS):
            continue
        out.channel(channel)
        made = backdrops.create(name)
        if made is None:
            out.value(None, 'it is not made')
            continue
        step, count = (LOOK_STEP, max(18, frames // 2)) if minutes else (1 / LCD_HZ, max(18, frames // 8))
        for k in range(count):
            out.image(made.render(3.0 + k * step), f'frame {k} (t {3.0 + k * step:.3f} s)')
    if shard and not in_shard('wash', shard, THIRDS):
        return
    out.channel('wash')
    for scene in ('beads', 'ember', 'firefly'):
        for t in (0.0, 1.7, 33.3):
            for k in (1.0, 0.5):
                out.image(engine.default_lcd(t, k, anims.scene_palette(scene)), f'{scene}, t {t}, brightness {k}')


class Sensors:
    """The two air temperatures under the fans' gauge, and no fan fault."""

    @staticmethod
    def link_mean(kind, channels):
        return round(24.0 + 0.7 * len(channels), 2) if kind == 'temperature_c' else None

    @staticmethod
    def fan_error():
        return ''


def gauge_moment(now):
    """What the deck's screen is asked to show at `now`: (scene, brightness, fans, status,
    the blades' way or None, the fans' dial's way or None)."""
    scene = 'ember' if now < 4.0 else 'beads' if now < 8.0 else 'firefly' if now < 12.0 else 'cycle'
    brightness = int(50 + 30 * math.sin(now / 1.3)) if now < 3.0 else 80 if now < 6.0 else 30
    fan = 50 if now < 2.0 else 70 if now < 7.0 else 40
    status = 'fan hub not answering' if 9.0 <= now < 10.0 else ''
    turn = None if not 5.0 <= now < 8.0 else max(-3, min(3, int((now - 5.0) * 2.4) - 3))
    fans = None
    if 10.0 <= now < 11.0:
        fans = ('pc1', None, None)
    elif 11.0 <= now < 12.5:
        fans = ('pc2', now - 11.0, 1234)
    elif now >= 12.5:
        fans = ('sync', now - 12.5, None)
    return scene, brightness, fan, status, turn, fans


@surface('gauges', ('gauges', 'deck'),
         "the deck screen's two gauges (gauges.py) over a fixed background through a script: the "
         "brightness and fans turned, every theme, a fault, Time Warp's blades, the fans' dial's "
         "three ways; the pictures and the JPEGs the deck is sent", weight=4.0)
def draw_gauges(out, shard, frames):
    from PIL import Image
    gauges, deck = app('gauges', 'deck')
    count = max(18, frames // 8)
    behind = Image.merge('RGB', [Image.linear_gradient('L').resize((720, 384)),
                                 Image.linear_gradient('L').rotate(90).resize((720, 384)),
                                 Image.new('L', (720, 384), 40)])
    out.channel('screen')
    dashboard = gauges.Dashboard(Sensors(), warm=False)
    for k in range(count):
        now = k / LCD_HZ + (1.3 if k >= count // 2 else 0.0)        # a frame that came 1.3 s late
        Clock.now = 1000.0 + now
        scene, brightness, fan, status, turn, fans = gauge_moment(now)
        img = dashboard.draw(behind.copy(), scene, brightness, fan, status, turn, fans)
        label = f'frame {k} ({now:.3f} s)'
        out.image(img, label)
        out.jpeg(deck.Deck.jpeg(img), label)


class Recorded:
    """What the engine's light_frame reads besides the fast lights' bytes: each light's last
    recorded colours and whether it is lit, made up here, frame by frame."""

    def __init__(self, k, counts):
        self.k, self.counts = k, counts

    def light_outputs(self, devices):
        out = []
        for n, device in enumerate(devices):
            count = self.counts.get(device, 0)
            colours = [((7 * i + self.k) % 256, (11 * i + 3 * n) % 256, (13 * i + 5 * self.k) % 256) for i in range(count)]
            ok = not ((device == 'deck-lcd') or (device == 'ram-1' and self.k % 7 == 3))
            out.append((ok, colours if (self.k + n) % 11 else colours[:-1] or None))
        return out


def made_up_frame(k, counts):
    """The colours of every light for one frame, made here: over 255 now and then, under 0
    now and then, so that the limits are crossed."""
    import random
    rng = random.Random(1000 + k)
    return {name: [(rng.uniform(-20, 300), rng.uniform(-20, 300), rng.uniform(-20, 300)) for _ in range(count)]
            for name, count in counts.items()}


@surface('stream', ('lighting_layout', 'viewer_stream', 'engine', 'state', 'linkmap', 'nightsword', 'mm700'),
         "the bytes every fast light is sent for a fixed set of frames (engine.pack_colors: three bytes "
         "a light, the fans', the mouse's and the mousepad's too), the "
         "viewer's push frames made of them (engine.light_frame), the lighting layout "
         "(lighting_layout.py) and the stream's encodings, every event framed as the page reads it "
         "(viewer_stream.py)", weight=1.5, there=all_own_there, since=OWN_MOUSE)
def draw_stream(out, shard, frames):
    engine, lighting_layout, viewer_stream, state, linkmap = app('engine', 'lighting_layout', 'viewer_stream', 'state', 'linkmap')
    table = Path(os.getcwd()) / 'dmi-table'
    if hasattr(lighting_layout, 'DMI_TABLE'):
        lighting_layout.DMI_TABLE = table
    lights = tuple(state.LIGHTS.items())
    counts = dict(lights)
    layout = lighting_layout.layout(lights)
    count = max(1, frames // 4)
    out.channel('device bytes')
    for k in range(count):
        made, level = made_up_frame(k, counts), (1.0, 0.6, 0.0, 1.0, 0.35)[k % 5]
        strand = [c for ch in linkmap.STRAND_ORDER for c in made[f'fan-{ch}']]
        out.parts([('fans', engine.pack_colors(strand, level)),         # the colour of each light, whichever way it goes
                   ('keyboard', engine.pack_colors(made['keyboard'], level)),
                   ('deck keys', bytes(chain.from_iterable(engine.clamp_colors(made['deck-keys'], level)))),
                   ('mouse', engine.pack_colors(made['mouse'], level)),
                   ('stand', engine.pack_colors(made['headset-stand'], level)),
                   ('pad', engine.pack_colors(made['mousepad'], level))],
                  f'frame {k}, brightness {level}')
    out.channel('layout')
    out.value(layout, 'lighting layout')
    for device, n in (('fan-1', 33), ('fan-2', 34), ('keyboard', 100), ('keyboard', 146), ('ram-0', 5), ('ram-1', 5),
                      ('ram-2', 5), ('case-strip', 64), ('deck-rings', 8), ('a light from next year', 7)):
        out.value(lighting_layout.describe(device, n), f'{device} with {n} lights')
    out.channel('push frames')
    for k in range(count):
        made, level = made_up_frame(k, counts), (1.0, 0.6, 0.0, 1.0, 0.35)[k % 5]
        strand = [c for ch in linkmap.STRAND_ORDER for c in made[f'fan-{ch}']]
        payloads = engine.FramePayloads(
            None if k % 9 == 4 else engine.pack_colors(strand, level),      # the fans' frame as engine.run leaves it for the keeper
            engine.pack_colors(made['keyboard'], level), engine.clamp_colors(made['deck-keys'], level),
            None if k % 13 == 6 else engine.pack_colors(made['mouse'], level),
            engine.pack_colors(made['headset-stand'], level), engine.pack_colors(made['mousepad'], level))
        mask, pixels = engine.light_frame(lights, payloads, Recorded(k, counts))
        out.parts([('mask', mask), ('pixels', pixels)], f'frame {k}')
    out.channel('viewer')
    for k in range(max(1, count // 4)):
        made = made_up_frame(k, counts)
        lighting = {}
        for n, (device, size) in enumerate(lights):
            colours = [[int(c) % 256 for c in rgb] for rgb in made[device]]
            status = 'unavailable' if (n + k) % 6 == 5 else 'ok'
            if (n + k) % 17 == 3:
                colours = colours[:-1]                                  # one light short
            lighting[device] = {'observed': {'status': status, 'rendered_colors': colours, 'reason': None},
                                'desired': {'mode': 'scene' if n % 4 else 'solid'}}
        frame_text = viewer_stream.lighting_frame(layout, lighting)
        state_value = viewer_stream.lighting_state(layout, lighting)
        out.value(frame_text, f'lighting frame {k}')
        out.value(state_value, f'lighting state {k}')
        snapshot = {'fans': [{'status': 'ok' if i % 5 else 'unavailable', 'led_count': size,
                              'colors': [[(i * 9 + j) % 256, j % 256, k % 256] for j in range(size)]}
                             for i, size in enumerate(len(linkmap.FAN_LEDS[ch]) for ch in linkmap.STRAND_ORDER)],
                    'case_strip': {'status': 'ok', 'colors': [[j * 19 % 256, 40, 200] for j in range(13)],
                                   'tail_status': 'ok' if k % 2 else 'unmapped', 'tail_color': [1, 2, 3]}}
        compact = viewer_stream.compact_colors(snapshot)
        out.value(compact, f'compact colours {k}')
        Clock.now = 1000.0 + k / 8          # an event's id is its time
        out.parts([(name, viewer_stream.event_bytes(name, value)) for name, value in
                   (('lighting-layout', layout), ('lighting', frame_text), ('lighting-state', state_value),
                    ('colors', compact), ('deck', viewer_stream.NO_DECK))], f'events {k}')
    out.channel('words')
    for colours, count_ in (([[1, 2, 3]], 1), ([[1, 2, 3], [4, 5, 6]], 2), ([(1, 2, 3)], 1), ([[1, 2, 256]], 1),
                            ([[True, 2, 3]], 1), ([[1.0, 2, 3]], 1), ([[1, 2]], 1), ([], 0), ([[1, 2, 3]], 2), ('abc', 1)):
        out.value(viewer_stream.pixel_bytes(colours, count_), f'pixel bytes of {colours!r}')
    for answer in (None, {}, {'present': True, 'page': 'main', 'level': 0.5, 'keys': [None] * 12, 'revision': 'abc',
                              'names': ['theme:ember'] + [None] * 11, 'dials': {'left': {'sets': 'brightness', 'value': '50 %'}}},
                   {'present': True, 'page': 'time-warp', 'level': 2.0, 'keys': ['QUJD'] + [None] * 11},
                   {'present': True, 'page': 'elsewhere', 'level': 0.5, 'keys': [None] * 12},
                   {'present': True, 'page': 'main', 'level': math.nan, 'keys': [None] * 12}):
        out.value(viewer_stream.deck_event(answer), f'deck event of {canon(answer)[:60]}')
    for answer in (None, {'jpeg': 'QUJD', 'width': 240, 'height': 128, 'revision': 'r'}, {'jpeg': 'QUJD', 'width': 721, 'height': 1}):
        out.value(viewer_stream.deck_screen_event(answer), f'deck screen event of {canon(answer)[:60]}')
    motion = {'fans': [{'rpm': 1200, 'status': 'ok', 'valid_for_ms': 900,
                        'temperature_c': {'value': 30.5, 'status': 'ok', 'valid_for_ms': 400}},
                       {'rpm': None, 'status': 'unavailable', 'valid_for_ms': 0, 'temperature_c': None}]}
    for elapsed in (0, 300, 500, 2000):
        out.value(viewer_stream.remaining_motion(motion, elapsed), f'motion {elapsed} ms on')


# -- what the app and the viewer answer of a made-up PC -----------------------------------------

class Asked:
    """The other end of one request, as a request handler of the app's or the viewer's meets a
    connection: the request is read from it, and what is answered is kept. Made here: no socket
    and no port."""

    def __init__(self, request):
        self.request, self.answered = request, bytearray()

    def settimeout(self, seconds):
        pass

    def makefile(self, mode, buffering=-1):
        if mode != 'rb':                # a handler writes through sendall: only the request is read as a file
            raise HarnessError(f'a request handler asked its connection for a file to {mode!r}')
        return io.BytesIO(self.request)

    def sendall(self, data):
        self.answered += data


def answer_to(handler, server, path):
    """What `server` answers a GET of `path` through its own request handler (`handler`), asked as
    a program on the same machine asks it: (the status, the body as text)."""
    line = Asked(f'GET {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n'.encode())
    handler(line, ('127.0.0.1', 0), server)
    head, _, body = bytes(line.answered).partition(b'\r\n\r\n')
    if not head.startswith(b'HTTP/'):
        raise HarnessError(f'GET {path} was answered nothing')
    return int(head.split()[1]), body.decode('utf-8')


def without_a_port(server):
    """`server`, a server class of the app's or the viewer's, made as the tree makes it but for
    its port: it takes none and listens nowhere, and is asked through answer_to alone."""
    class Unbound(server):
        def server_bind(self):
            pass

        def server_activate(self):
            pass
    return Unbound


SEEN_CHANNELS = range(1, 26)    # the channels of the made-up PC's hub: something on each, with readings of its own


def seen_whole(told, lights):
    """A PC whose every device answers, told to the app's telemetry (`told`) in the shapes the
    app's own workers tell it in: the fans' hub with something on each of its channels
    (telemetry.poll_hub), a speed and a temperature on each (psu.run), the power supply's watts,
    and what each of `lights` ({a light: how many}) shows, lit. Every reading is its channel's
    own, so that a device read from another channel answers another number."""
    now = time.time()
    told.put('hub', {'status': 'ok', 'updated_unix': now, 'device': {
        'serial': MADE_UP_HUB, 'firmware': '4.1.656',
        'devices': {str(ch): {'deviceId': f'0100...{ch:04d}', 'name': f'made up, on channel {ch}', 'profile': None}
                    for ch in SEEN_CHANNELS}}})
    told.put('link_sensors', {'updated_unix': now, 'channels': {
        str(ch): {'rpm': {'value': 600 + 37 * ch, 'sample_age_seconds': 0.25, 'status': 'ok'},
                  'temperature_c': {'value': 20.0 + 0.5 * ch, 'sample_age_seconds': 0.25, 'status': 'ok'}}
        for ch in SEEN_CHANNELS}})
    told.put('psu', {'status': 'ok', 'output_watts': 139.93, 'input_watts': None, 'oldest_sample_age_seconds': 0.25,
                     'updated_unix': now})
    for n, (light, count) in enumerate(lights.items()):
        told.output(light, True, [((7 * i + n) % 256, (11 * i + 3 * n) % 256, (13 * i + 5 * n) % 256) for i in range(count)])


# The viewer is told what the PC it runs on has (fan_map.has_now, of which its page's `desk` is
# made) from HAS_NOW on. An older tree's viewer cannot be stood on a made-up PC this way: it has
# no such surface, and says so in words.
HAS_NOW = 'ee4290c'


def has_now_there():
    """What a side lacks for the surface that asks the app and the viewer of a made-up PC:
    nothing where the viewer is told what its PC has."""
    fan_map, = app('fan_map')
    return _since(None if hasattr(fan_map, 'has_now') else 'has no viewer that is told what its PC has (no fan_map.has_now)',
                  HAS_NOW)


APP_ASKED = ('/v1/devices', '/v1/fans', '/v1/lighting', '/v1/state', '/openapi.json')
VIEWER_ASKED = ('/api/topology', '/api/layout', '/api/fans', '/api/lighting', '/api/motion')


@surface('answers', ('api', 'config', 'fan_map', 'lighting_layout', 'state', 'telemetry', 'viewer_stream'),
         "what the app and the case viewer answer of a made-up PC, each asked through its own request "
         "handler, with no port: the app's GET /v1/devices, /v1/fans, /v1/lighting, /v1/state and "
         "/openapi.json (api.py) and the viewer's GET /api/topology, /api/layout, /api/fans, /api/lighting "
         "and /api/motion (fan_map.py, reading that app), each answer whole; and the events a page's stream "
         "is sent first of the PC's lights and fans, each framed as the page reads it (colors, "
         "lighting-layout, lighting, lighting-state, motion, layout, memory). Of a PC with every part, "
         "whose every device answers with readings made here, each channel of its hub a reading of its own; "
         "and of a PC with a keyboard alone whose config names every drawing, of which nothing is seen yet. "
         "A side's clock stands still, so nothing in an answer changes from run to run: every name, number "
         "and order in them is compared",
         weight=1.0, there=has_now_there, since=HAS_NOW)
def draw_answers(out, shard, frames):
    api, config, fan_map, lighting_layout, state, telemetry, viewer_stream = app(
        'api', 'config', 'fan_map', 'lighting_layout', 'state', 'telemetry', 'viewer_stream')
    if hasattr(lighting_layout, 'DMI_TABLE'):
        lighting_layout.DMI_TABLE = Path(os.getcwd()) / 'dmi-table'
    Clock.now = 1000.0
    # (the PC, its parts, what its viewer is told it has, whether its devices are seen). One is the
    # made-up PC of the side's own config.json and build.json, read as the app and the viewer read them
    # when they start (app.py, fan_map.main). The other is the keyboard alone, by the side's own name for
    # its part, with every drawing named: of those, the ones that stand without the case, the board or the
    # fans. A tree whose config names the drawings checks them there; a later one's viewer works it out.
    every = config.get()
    keyboard = 'galleon-100-sd' if 'galleon-100-sd' in config.parts.NAMES else 'keyboard'
    if 'drawn' in every:
        alone, _ = config.check({'parts': [keyboard], 'drawn': list(every['drawn'])})
        drawn = alone['drawn']
    else:
        alone, _ = config.check({'parts': [keyboard]})
        drawn = fan_map.build.get()['drawn']
    pcs = (('a keyboard alone', alone['parts'], {'parts': list(alone['parts']), 'drawn': list(drawn), 'second': False}, False),
           ('every part', every['parts'], fan_map.has_now, True))
    for name, parts, has, seen in pcs:
        lights = state.State(Path(os.getcwd()) / 'answers' / name / 'settings.json', parts)
        told = telemetry.Telemetry(parts)
        if seen:
            seen_whole(told, lights.lights)
        engine = without_a_port(api.Server)(('127.0.0.1', 0), api.AppAPI(lights, told))

        class Viewer(without_a_port(fan_map.Server)):
            def read_engine(self, path):            # the app made above, asked as above: never over the network
                status, body = answer_to(api.Handler, engine, path)
                if status != 200:
                    raise OSError(f'the app answered {status} to GET {path}')
                return json.loads(body)
        viewer = Viewer(('127.0.0.1', 0), 'http://127.0.0.1:0', lights=tuple(lights.lights.items()), has=has)
        try:
            out.channel(f'{name}: the app')
            for path in APP_ASKED:
                out.value(answer_to(api.Handler, engine, path), f'GET {path}')
            out.channel(f'{name}: the viewer')
            for path in VIEWER_ASKED:
                out.value(answer_to(fan_map.Handler, viewer, path), f'GET {path}')
            feed = viewer.feed          # what the feed's samplers read for a page's first events, in their order
            first = [(event, value() if callable(value) else value) for event, value in feed.read_colors().items()]
            first += [('motion', feed.read_motion()), ('layout', feed.read_layout()), ('memory', feed.read_memory())]
            for event, value in first:
                out.value(viewer_stream.event_bytes(event, value).decode('utf-8'), f'the stream: {event}')
        finally:
            viewer.server_close()
            engine.server_close()


# The slave's two hubs as their lists tell what is plugged in, {channel: (kind, model,
# id)}: the devices of SLAVE_MAP (a TITAN 360 with its screen cap and the power supply on
# 34CD, the QX, RX RGB and LX fans on AB12)
SECOND_HUBS = {
    '34CD': {1: (1, 0, '0100136A1'), 2: (1, 0, '0100136A2'), 3: (1, 0, '0100136A3'), 4: (1, 0, '0100136A4'),
             13: (17, 2, '0118C3D1'), 14: (6, 0, '01BC9E44'), 25: (11, 1, '0B2F10A7')},
    'AB12': {1: (1, 0, '0100AB121'), 2: (15, 0, '0F00AB122'), 3: (2, 0, '0200AB123'), 4: (15, 0, '0F00AB124'),
             5: (2, 0, '0200AB125'), 6: (2, 0, '0200AB126'), 7: (15, 0, '0F00AB127'),
             13: (2, 0, '0200AB1213'), 14: (2, 0, '0200AB1214'), 15: (2, 0, '0200AB1215'), 16: (2, 0, '0200AB1216')},
}


def hub_list(channels):
    """A hub's list as it answers a read of it: its type, a count of channels, then for each
    eight bytes (the kind third, the model fourth, the id's length last) and the id."""
    out = bytearray((0x21, 0x00, max(channels)))
    for channel in range(1, max(channels) + 1):
        kind, model, ident = channels.get(channel, (0, 0, ''))
        out += bytes((0, 0, kind, model, 0, 0, 0, len(ident))) + ident.encode('ascii')
    return bytes(out)


def refused(call, *args):
    """What a call gives, or the words it refuses with (the same refusal is a part of the output)."""
    try:
        return call(*args)
    except (ValueError, KeyError, TypeError) as error:
        return f'refused ({type(error).__name__}): {error}'


@surface('second-pc-bytes', ('linkhub', 'keeper', 'cardlights', 'boardlight', 'coolerscreen'),
         "every byte the slave's devices are sent, from inputs made here: its hubs' lists read, "
         "colour frames, the power budget, packets, fan and pump speeds with their floors and Time Warp "
         "(linkhub.py); the graphics card's words (cardlights.py), the board's page (boardlight.py), "
         "the cooler screen's reports (coolerscreen.py); the keeper's fan curves and held runs (keeper.py)",
         weight=0.5)
def draw_second_pc_bytes(out, shard, frames):
    from PIL import Image
    linkhub, keeper, cardlights, boardlight, coolerscreen = app('linkhub', 'keeper', 'cardlights', 'boardlight',
                                                                'coolerscreen')
    found = {hub: linkhub.devices(hub_list(channels)) for hub, channels in SECOND_HUBS.items()}
    for channel in ('card', 'cooler', 'hub frames', 'hub lists', 'hub speeds', 'keeper', 'motherboard', 'replies'):
        out.channel(channel)
        if channel == 'hub lists':
            for hub in sorted(found):
                out.value(found[hub], f'hub {hub}')
                out.value((linkhub.lights(found[hub]), linkhub.layout(found[hub])), f'hub {hub}: its lights')
            out.value(linkhub.devices(hub_list({1: (99, 3, 'X1'), 2: (17, 9, 'T2'), 3: (1, 0, '')})), 'kinds not heard of')
        elif channel == 'hub frames':
            for hub in sorted(found):
                devices = found[hub]
                count = linkhub.lights(devices)
                lit = [d.channel for d in devices if d.lights]
                paints = [(255, 255, 255), (255, 64, 0), {lit[0]: (0, 255, 120)},
                          {lit[0]: bytes(range(3 * devices[0].lights)), lit[-1]: (9, 9, 9)}]
                for n, paint in enumerate(paints):
                    colours = refused(linkhub.frame, devices, paint)
                    out.value(colours, f'hub {hub}: paint {n}')
                    if isinstance(colours, bytes):
                        out.value(linkhub.budgeted(devices, colours), f'hub {hub}: paint {n} within the budget')
                        out.parts([(f'packet {k}', p) for k, p in enumerate(linkhub.colour_packets(colours))],
                                  f'hub {hub}: paint {n} as packets')
                out.value(refused(linkhub.frame, devices, {99: (1, 2, 3)}), f'hub {hub}: a channel it does not have')
                out.value(refused(linkhub.budgeted, devices, bytes(3 * count - 3)), f'hub {hub}: a frame one light short')
        elif channel == 'hub speeds':
            for hub in sorted(found):
                devices = found[hub]
                fans = [d.channel for d in devices if d.speed and not d.pump and not d.supply]
                wanted = {channel: percent for channel, percent in zip(fans, (10, 55.4, 100, 130, 35, 0, 64))}
                for pump in (None, 40, 85):
                    setting = refused(linkhub.speeds, devices, wanted, pump)
                    out.value(setting, f'hub {hub}: pump {pump}')
                    if isinstance(setting, dict):
                        out.parts([(f'packet {k}', p) for k, p in enumerate(linkhub.write_packets(
                            linkhub.WRITE, linkhub.WRITE, linkhub.SET_SPEEDS_TYPE, linkhub.speed_data(setting)))],
                            f'hub {hub}: pump {pump} as packets')
                warps = {d.channel: (n % 4, n % 3, bool(n % 2)) for n, d in enumerate(devices) if d.warps}
                out.value(refused(linkhub.warp_data, warps), f'hub {hub}: Time Warp')
            out.value(refused(linkhub.warp_data, {3: (7, 0, False)}), 'a Time Warp a fan does not have')
            out.value([linkhub.packet(command) for command in (linkhub.SOFTWARE, linkhub.HANDBACK, linkhub.FIRMWARE,
                                                               linkhub.APPLY)], 'the plain commands')
            out.value([linkhub.packet(linkhub.OPEN, bytes((place,))) for place in
                       (linkhub.LIST, linkhub.SPEEDS, linkhub.TEMPERATURES, linkhub.WARP)], 'opening each place')
            out.value(refused(linkhub.packet, linkhub.WRITE, bytes(600)), 'too much for one packet')
        elif channel == 'replies':
            # replies to a read (command 8), a packet long: speeds (one still fan, one at 300 rpm, one
            # that does not answer), temperatures (30.1 and -1.0 degrees), and Time Warp settings
            speeds = (bytes((0, 0, 0x08, 0)) + bytes((0x25, 0, 3)) + bytes((0, 0, 0, 0, 0x2C, 0x01, 1, 0, 0)))
            heat = bytes((0, 0, 0x08, 0)) + bytes((0x10, 0, 2)) + bytes((0, 0x2D, 0x01, 0, 0xF6, 0xFF))
            warp = bytes((0, 0, 0x08, 0)) + bytes((0x35, 0, 2)) + bytes((1, 1, 2, 0, 3, 2, 0, 1))
            for name, raw in (('speeds', speeds), ('temperatures', heat), ('Time Warp', warp)):
                raw = raw.ljust(512, b'\0')
                out.value((refused(linkhub.read_reply, raw), refused(linkhub.table, raw)), name)
                out.value(refused(linkhub.table, bytes((0,)) + raw), f'{name}, with the report number in front')
                out.value(refused(linkhub.table, raw[:2] + bytes((1,)) + raw[3:]), f'{name}, answered with an error')
            out.value(refused(linkhub.warps, warp), 'Time Warp as settings')
            out.value(refused(linkhub.table, bytes(3)), 'too short to be a reply')
        elif channel == 'card':
            for colours in ([(255, 0, 0), (0, 255, 0), (0, 0, 255)], [(1, 2, 3)] * 5, [(255, 64, 0)] * 8,
                            [(1, 2, 3)] * 2, [(256, 0, 0)] * 3):
                out.value((refused(cardlights.words, colours), refused(cardlights.colour_words, colours)), f'{colours}')
            for read in (b'\xab\x01\x02\x03', b'\xab\xab\xab\xab', b'\x00\x01\x02\x03', b'\xab\x01'):
                out.value(cardlights.answers(read), f'answers {read.hex()}')
        elif channel == 'motherboard':
            page = bytes([boardlight.PAGE]) + bytes((n * 7) % 256 for n in range(1, boardlight.LENGTH))
            for colour in ((255, 64, 0), (0, 0, 0), (300, 0, 0)):
                out.value(refused(boardlight.settings, page, colour), f'colour {colour}')
            out.value((refused(boardlight.handed_back, page), refused(boardlight.page, page[:-1])), 'handed back, and a short page')
        elif channel == 'cooler':
            picture = io.BytesIO()
            Image.linear_gradient('L').convert('RGB').save(picture, 'JPEG', quality=80)
            for jpeg in (picture.getvalue(), b'\xff\xd8' + bytes(1014) + b'\xff\xd9', b'not a picture'):
                packets = refused(coolerscreen.packets, jpeg)
                out.value(packets if isinstance(packets, str) else hashlib.sha256(b''.join(packets)).hexdigest(),
                          f'a picture of {len(jpeg)} bytes')
            out.value([refused(coolerscreen.brightness, percent) for percent in (-5, 0, 37, 100, 140)], 'brightness')
            out.value((coolerscreen.letting_go(), refused(coolerscreen.feature, 0x77, 1)), 'letting go, and a report it does not take')
        else:
            for curve in ('COOLER_CURVE', 'CASE_CURVE', 'NET'):
                out.numbers([keeper.at(getattr(keeper, curve), degrees / 4) for degrees in range(80, 200)], curve)
            row = [(f'34CD-{c}', n, k) for c, n, k in ((1, 34, 'qx'), (2, 34, 'qx'), (3, 34, 'qx'), (4, 34, 'qx'),
                                                       (13, 44, 'titan'))]
            for warps, total in (((1, 2, 3, 4), 180), ((1, 3), 180), ((1, 9), 180), ((1, 2), 170), ((), 180)):
                out.value(keeper.held_runs(row, warps, total), f'held runs of {warps} in {total} lights')
            out.value([(turn, keeper.turned(turn), keeper.way(turn)) for turn in range(-4, 5)], 'the blades\' ways')


class Sticks:
    """The RAM's client as ram.fade_to sees it, made here: what the two sticks are told to show."""

    def __init__(self):
        self.shown = []

    @staticmethod
    def tinted(grid):
        return grid

    def update_leds(self, dev, colors):
        self.shown += [tuple(colour) for colour in colors]


class Lit:
    """The state as case_strip.board_wanted asks it for colours set through the API: State.colors."""

    def __init__(self, state_class):
        self.state_class = state_class

    def colors(self, device, default, settings=None):
        return self.state_class.colors(self, device, default, settings)


# -- this PC's devices, over recording files -------------------------------------------------

class Wire:
    """A device's file, made here: everything it is sent kept in order, and each read answering
    what `answer` makes of the write before it, or a report put in `inbox`."""

    def __init__(self, answer=None):
        self.sent, self.inbox, self.answer = [], [], answer

    def take(self):
        sent, self.sent = self.sent, []
        return sent

    def packed(self):
        """What it was sent since the last time asked, as one run of bytes: each transfer's kind,
        its length and its bytes."""
        return b''.join(kind.encode() + struct.pack('<I', len(data)) + data for kind, data in self.take())


def wire_os(wire):
    """A driver module's os over `wire`: open, write, read and close go to it, urandom is fixed,
    everything else is the real os."""
    import types
    fake = types.SimpleNamespace(**{name: getattr(os, name) for name in dir(os) if not name.startswith('__')})

    def opened(path, flags, mode=0o777, **_):
        wire.sent.append(('open', os.fsencode(path)))
        return 3

    def write(fd, data):
        data = bytes(data)
        wire.sent.append(('write', data))
        reply = wire.answer(data) if wire.answer is not None else None
        if reply is not None:
            wire.inbox.append(reply)
        return len(data)

    fake.open, fake.write = opened, write
    fake.read = lambda fd, n: wire.inbox.pop(0)[:n] if wire.inbox else b''
    fake.close = lambda fd: wire.sent.append(('close', b''))
    fake.urandom = lambda n: bytes(range(n))
    return fake


def wire_select(wire):
    """A driver module's select over `wire`: ready while a reply or a report waits. With
    nothing waiting it waits as long as asked, for real (at most 0.1 s), so that a reader
    thread never spins."""
    import types
    idle = threading.Event()

    def select(read, write, errors, timeout=None):
        if wire.inbox:
            return list(read), [], []
        if timeout:
            idle.wait(min(timeout, 0.1))
        return [], [], []
    return types.SimpleNamespace(select=select)


def wire_fcntl(wire, fill=None):
    """A driver module's fcntl over `wire`: every control call kept; fill(request, buf) answers a read."""
    import types

    def ioctl(fd, request, buf=0, mutate=True):
        data = bytes(buf) if isinstance(buf, (bytes, bytearray)) else b''
        wire.sent.append(('ioctl', (request & 0xFFFFFFFF).to_bytes(4, 'little') + data))
        if fill is not None and isinstance(buf, bytearray):
            fill(request, buf)
        return 0
    return types.SimpleNamespace(ioctl=ioctl)


def keyboard_answer(galleon):
    """The keyboard's acknowledgement of a command (galleon.transfer): the command's first byte
    where a reply repeats it, and to the firmware question firmware 2.3.88."""
    at = 1 + len(galleon.HEADER)

    def answer(written):
        reply = bytearray(galleon.PKT)
        reply[5:9] = bytes((2, 3)) + (88).to_bytes(2, 'little')
        reply[galleon.REPLY_CMD] = written[at]
        return bytes(reply)
    return answer


def deck_firmware(deck):
    """The deck's answer to a feature read: its firmware, 1.0.20."""
    def fill(request, buf):
        if request == deck.HIDIOCGFEATURE(len(buf)):
            buf[1] = 10
            buf[6:12] = b'1.0.20'
    return fill


def made_up_colours(rng, count, low=-10.0, high=290.0):
    return [(rng.uniform(low, high), rng.uniform(low, high), rng.uniform(low, high)) for _ in range(count)]


def made_up_jpeg(size, seed):
    from PIL import Image, ImageDraw
    img = Image.new('RGB', size, (seed % 256, (7 * seed) % 256, (13 * seed) % 256))
    draw = ImageDraw.Draw(img)
    for x in range(0, size[0], 9):
        draw.line((x, 0, (x * 3 + seed) % size[0], size[1] - 1), fill=(x % 256, 255 - x % 256, seed % 256), width=3)
    out = io.BytesIO()
    img.save(out, 'JPEG', quality=85)
    return out.getvalue()


@surface('desk-bytes', ('deck', 'galleon', 'st100', 'engine'),
         "every byte this PC's own drivers send, over recording files and colours made here: the deck's "
         "(deck.py: key colours, the dial rings with their heal, key pictures and the screen in pages, "
         "brightness, the keep-alive, its input read back), the keyboard's (galleon.py: its start, whole "
         "frames, the keep-alive and software mode again) and the headset stand's (st100.py). The "
         "mousepad's and the mouse's are pad-bytes and mouse-bytes, the fans' hub's fans-hub", weight=1.5)
def draw_desk_bytes(out, shard, frames):
    import random
    from PIL import Image
    deck, galleon, st100, engine = app('deck', 'galleon', 'st100', 'engine')
    for channel in ('deck', 'keyboard', 'stand'):
        out.channel(channel)
        rng = random.Random(SEED)
        Clock.now = 1000.0
        if channel == 'deck':
            wire = Wire()
            install(deck, 'os', wire_os(wire))
            install(deck, 'select', wire_select(wire))
            install(deck, 'fcntl', wire_fcntl(wire, deck_firmware(deck)))
            d = deck.Deck('/dev/regress-deck')
            out.parts(wire.take(), 'opened')
            out.value(d.firmware(), 'its firmware')
            d.ping(force=True)
            for _ in range(6):
                Clock.now += 0.2
                d.ping()
            d.brightness(70)
            d.brightness(140)
            d.brightness(-3)
            out.parts(wire.take(), 'its firmware asked, the keep-alive, brightness')
            for step in range(8):
                for key in range(deck.KEYS):
                    r, g, b = ((rng.randrange(256), rng.randrange(256), rng.randrange(256)) if (key + step) % 3
                               else (10 * key, 20, 30))
                    d.key_color(key, r, g, b, force=step == 5 and key == 7)
                out.parts(wire.take(), f'key colours, pass {step}')
            for step, heal in enumerate((None, 0, 1, 2, 3, None)):
                for enc in (0, 1):
                    d.ring_colors(enc, [(rng.randrange(256), rng.randrange(256), rng.randrange(256))
                                        for _ in range(deck.RING_STEPS)] if step % 2 else [(9, 9, 9)] * deck.RING_STEPS,
                                  heal)
                out.parts(wire.take(), f'dial rings, pass {step}, heal {heal}')
            d.key_jpeg(4, made_up_jpeg((deck.KEY_PX, deck.KEY_PX), 4))
            d.key_color(4, 1, 2, 3)
            out.parts(wire.take(), 'a key picture, then its colour')
            d.lcd_jpeg(made_up_jpeg((deck.LCD_W, deck.LCD_H), 9))
            d.lcd_image(Image.linear_gradient('L').resize((deck.LCD_W, deck.LCD_H)).convert('RGB'))
            out.parts(wire.take(), 'the screen, twice')
            d.clear_below_screen()
            d.key_color(0, 5, 5, 5)
            out.parts(wire.take(), 'the panel under the screen cleared')
            reports = [bytes((1, 0, 0, 0) + tuple(1 if key in (2, 9) else 0 for key in range(deck.KEYS))),
                       bytes((1, 3, 0, 0, 0, 1, 0)), bytes((1, 3, 0, 0, 1, 3, 254)),
                       bytes((1, 2, 0, 0, 1, 0)) + struct.pack('<HH', 120, 60), bytes((1, 7, 9, 9)),
                       bytes((1, 0, 0, 0) + (0,) * deck.KEYS)]
            wire.inbox += [report.ljust(64, b'\0') for report in reports]
            out.value(list(d.events(0)), 'its input read')
            d.reset()
            d.close()
            out.parts(wire.take(), 'reset and closed')
        elif channel == 'keyboard':
            wire = Wire(keyboard_answer(galleon))
            install(galleon, 'os', wire_os(wire))
            install(galleon, 'select', wire_select(wire))
            kb = galleon.Galleon('/dev/regress-keyboard')
            kb.begin()
            out.value(kb.firmware, 'its firmware')
            out.parts(wire.take(), 'opened, and its start')
            for step in range(8):
                Clock.now += 6.5
                kb.write_raw(engine.pack_colors(made_up_colours(rng, galleon.LED_COUNT), (1.0, 0.6)[step % 2]))
                out.parts(wire.take(), f'a frame, {6.5 * (step + 1):.1f} s on')
            for size in (0, 1, galleon.MAX_DATA):
                kb.write_raw(bytes((7 * n) % 256 for n in range(size)))
                out.parts(wire.take(), f'a frame of {size} bytes')
            out.value(refused(kb.write_raw, bytes(galleon.MAX_DATA + 1)), 'a frame too long')
            kb.hardware_mode()
            kb.close(restore=True)
            out.parts(wire.take(), 'handed back and closed')
        else:
            wire = Wire()
            install(st100, 'os', wire_os(wire))
            stand = st100.Stand('/dev/regress-stand')
            out.parts(wire.take(), 'opened')
            for step in range(8):
                Clock.now += 1.7
                stand.send(engine.pack_colors(made_up_colours(rng, st100.LED_COUNT), 1.0))
                out.parts(wire.take(), f'a frame, {1.7 * (step + 1):.1f} s on')
            stand.close(restore=True)
            out.parts(wire.take(), 'handed back and closed')


# The mousepad's own node, made up in the side's folder: what a PC says of the pad in a /sys of
# plain folders (its two USB ids, its two interfaces and how each says what it is, its plug-in),
# a /proc with nothing of a hub service in it, and a pipe with a name where each interface's
# node would be, which keeps every report it is written, in order, across openings. A pipe is
# no device, so its device number is 0:0, and the made-up /sys says 0:0 of the node.
PAD_AT = '1-6.4.1'              # where the made-up pad hangs: port 1 of its own hub
TOWERS_AT = '1-6.4.3'           # where the made-up light towers' controller hangs: port 3 of the pad's hub


def made_up_pad(mm700, linkhub, folder):
    """Stand a made-up PC with a pad in `folder` and point the pad's file, and the hub file's
    account of what runs on a PC, at it. What comes back gives every report the lighting
    interface's node was written since it was last asked, each whole."""
    folder = Path(folder)
    sys_, proc, dev, units = (folder / name for name in ('sys', 'proc', 'dev', 'units'))
    for each in (sys_ / 'class' / 'hidraw', proc / 'net', proc / '1' / 'fd', dev, units):
        each.mkdir(parents=True)
    (proc / '1' / 'comm').write_text('systemd\n')
    (proc / '1' / 'cmdline').write_bytes(b'systemd\0')
    usb = sys_ / 'devices' / 'usb1' / PAD_AT
    usb.mkdir(parents=True)
    (usb / 'idVendor').write_text(f'{mm700.VID:04x}\n')
    (usb / 'idProduct').write_text(f'{mm700.PID:04x}\n')
    (usb / 'devnum').write_text('9\n')
    for interface, start in ((0, '05010906a101'), (1, '0642ff0901a101')):       # a keyboard's start; a maker's own page
        name = f'hidraw{7 + interface}'
        described = usb / f'{PAD_AT}:1.{interface}' / f'0003:1B1C:1BC9.{7 + interface:04X}'
        (described / 'hidraw' / name).mkdir(parents=True)
        (described.parent / 'bInterfaceNumber').write_text(f'{interface:02x}\n')
        (described / 'report_descriptor').write_bytes(bytes.fromhex(start))
        (described / 'hidraw' / name / 'dev').write_text('0:0\n')
        os.symlink(described, described / 'hidraw' / name / 'device')
        os.symlink(described / 'hidraw' / name, sys_ / 'class' / 'hidraw' / name)
        os.mkfifo(dev / name, 0o600)
    install(mm700.MM700, 'SYS', str(sys_))
    install(mm700.MM700, 'DEV', str(dev))
    for name, value in (('SYS', str(sys_)), ('PROC', str(proc)), ('UNITS', (str(units),))):
        install(linkhub.LinuxDoor, name, value)
    reader = os.open(dev / f'hidraw{7 + mm700.INTERFACE}', os.O_RDWR | os.O_NONBLOCK)

    def written():
        reports = []
        while True:
            try:
                reports.append(('write', os.read(reader, mm700.REPORT)))
            except BlockingIOError:
                return reports
    return written


@surface('pad-bytes', ('mm700', 'linkhub', 'engine'),
         "every byte the mousepad's own driver writes (mm700.py), to a made-up node on a made-up PC: taking "
         "the pad, frames a quarter of a second and seconds apart, the keep-alive, the hand-back; and what "
         "it writes when the pad was pulled, and where a hub service runs", weight=0.5, there=own_pad_there, since=OWN_PAD)
def draw_pad_bytes(out, shard, frames):
    import random
    mm700, linkhub, engine = app('mm700', 'linkhub', 'engine')
    pc = Path(os.getcwd()) / 'pad-pc'
    written = made_up_pad(mm700, linkhub, pc)

    def said(call, *args):
        """What a call says when it will not, or nothing when it does: a part of the output."""
        try:
            call(*args)
        except (OSError, ValueError) as error:
            return f'refused ({type(error).__name__}): {error}'

    out.channel('pad')
    rng = random.Random(SEED)
    Clock.now = 1000.0
    pad = mm700.MM700()
    out.parts(written(), 'taken')
    out.value(round(Clock.now - 1000.0, 9), 'seconds it took')
    for step in range(12):
        Clock.now += (0.25, 6.5)[step % 2]
        pad.send(engine.pack_colors(made_up_colours(rng, mm700.LED_COUNT), (1.0, 0.6)[step % 2]))
        out.parts(written(), f'a frame, {Clock.now - 1000.0:.2f} s on')
    out.value(said(pad.send, bytes(3 * mm700.LED_COUNT + 1)), 'a frame of another size')
    pad.close(restore=True)
    out.parts(written(), 'handed back and closed')
    pad = mm700.MM700()
    out.parts(written(), 'taken again')
    (pc / 'sys' / 'devices' / 'usb1' / PAD_AT / 'devnum').write_text('12\n')
    out.value(said(pad.send, bytes(3 * mm700.LED_COUNT)), 'a frame once the pad was plugged again')
    out.value(said(pad.close, True), 'and its hand-back')
    out.parts(written(), 'what the stale handle wrote')
    (pc / 'proc' / '4242').mkdir()
    (pc / 'proc' / '4242' / 'comm').write_text('OpenLinkHub\n')
    out.value(said(mm700.MM700), 'taking it where a hub service runs')
    out.parts(written(), 'what was written then')


def made_up_towers(lt100, linkhub, folder):
    """Stand a made-up PC with the light towers' controller in `folder`, as made_up_pad does
    for the pad: its two USB ids, its one interface (0, a maker's own page), its plug-in and a
    pipe for its node, and the towers' file and the hub file's account of what runs on a PC
    pointed at it. What comes back gives every report the node was written since it was last
    asked, each whole."""
    folder = Path(folder)
    sys_, proc, dev, units = (folder / name for name in ('sys', 'proc', 'dev', 'units'))
    for each in (sys_ / 'class' / 'hidraw', proc / 'net', proc / '1' / 'fd', dev, units):
        each.mkdir(parents=True)
    (proc / '1' / 'comm').write_text('systemd\n')
    (proc / '1' / 'cmdline').write_bytes(b'systemd\0')
    usb = sys_ / 'devices' / 'usb1' / TOWERS_AT
    usb.mkdir(parents=True)
    (usb / 'idVendor').write_text(f'{lt100.VID:04x}\n')
    (usb / 'idProduct').write_text(f'{lt100.PID:04x}\n')
    (usb / 'devnum').write_text('11\n')
    name = 'hidraw9'
    described = usb / f'{TOWERS_AT}:1.0' / '0003:1B1C:0C23.0009'
    (described / 'hidraw' / name).mkdir(parents=True)
    (described.parent / 'bInterfaceNumber').write_text('00\n')
    (described / 'report_descriptor').write_bytes(bytes.fromhex('06c0ff0901a101'))      # a maker's own page
    (described / 'hidraw' / name / 'dev').write_text('0:0\n')
    os.symlink(described, described / 'hidraw' / name / 'device')
    os.symlink(described / 'hidraw' / name, sys_ / 'class' / 'hidraw' / name)
    os.mkfifo(dev / name, 0o600)
    install(lt100.LT100, 'SYS', str(sys_))
    install(lt100.LT100, 'DEV', str(dev))
    for key, value in (('SYS', str(sys_)), ('PROC', str(proc)), ('UNITS', (str(units),))):
        install(linkhub.LinuxDoor, key, value)
    reader = os.open(dev / name, os.O_RDWR | os.O_NONBLOCK)

    def written():
        reports = []
        while True:
            try:
                reports.append(('write', os.read(reader, lt100.REPORT)))
            except BlockingIOError:
                return reports
    return written


@surface('towers-bytes', ('lt100', 'linkhub', 'engine'),
         "every byte the light towers' own driver writes (lt100.py), to a made-up node on a made-up PC: taking "
         "the towers, frames at full and at part brightness, a frame of another size, the hand-back; and what "
         "it writes when the controller was pulled, and where a hub service runs", weight=0.5)
def draw_towers_bytes(out, shard, frames):
    import random
    lt100, linkhub, engine = app('lt100', 'linkhub', 'engine')
    pc = Path(os.getcwd()) / 'towers-pc'
    written = made_up_towers(lt100, linkhub, pc)

    def said(call, *args):
        """What a call says when it will not, or nothing when it does: a part of the output."""
        try:
            call(*args)
        except (OSError, ValueError) as error:
            return f'refused ({type(error).__name__}): {error}'

    out.channel('towers')
    rng = random.Random(SEED)
    Clock.now = 1000.0
    towers = lt100.LT100()
    out.parts(written(), 'taken')
    out.value(round(Clock.now - 1000.0, 9), 'seconds it took')
    for step in range(6):
        Clock.now += (1 / 30, 2.0)[step % 2]
        towers.send(engine.pack_colors(made_up_colours(rng, lt100.LED_COUNT), (1.0, 0.6)[step % 2]))
        out.parts(written(), f'a frame, {Clock.now - 1000.0:.2f} s on')
    out.value(said(towers.send, bytes(3 * lt100.LED_COUNT + 1)), 'a frame of another size')
    towers.close(restore=True)
    out.parts(written(), 'handed back and closed')
    towers = lt100.LT100()
    out.parts(written(), 'taken again')
    (pc / 'sys' / 'devices' / 'usb1' / TOWERS_AT / 'devnum').write_text('12\n')
    out.value(said(towers.send, bytes(3 * lt100.LED_COUNT)), 'a frame once the controller was plugged again')
    out.value(said(towers.close, True), 'and its hand-back')
    out.parts(written(), 'what the stale handle wrote')
    (pc / 'proc' / '4242').mkdir()
    (pc / 'proc' / '4242' / 'comm').write_text('OpenLinkHub\n')
    out.value(said(lt100.LT100), 'taking them where a hub service runs')
    out.parts(written(), 'what was written then')


# The mouse's own node, made up the same way: its two USB ids, its two interfaces (the first
# describes a mouse, and is the one the PC takes its movement and buttons from; the second a
# maker's own page, which takes the commands), its plug-in, and a pipe with a name for each
# node. Both pipes are read: the first interface's must stay empty, and a side that wrote it fails.
MOUSE_AT = '1-6.4.2'            # where the made-up mouse hangs: port 2 of the pad's hub


def made_up_mouse(nightsword, linkhub, folder):
    """Stand a made-up PC with a mouse in `folder` and point the mouse's file, and the hub
    file's account of what runs on a PC, at it. What comes back gives every report the
    lighting interface's node was written since it was last asked, each whole; and it fails
    the side (HarnessError) the moment the first interface's node was written anything at
    all: a driver that keeps to the lights never opens it."""
    folder = Path(folder)
    sys_, proc, dev, units = (folder / name for name in ('sys', 'proc', 'dev', 'units'))
    for each in (sys_ / 'class' / 'hidraw', proc / 'net', proc / '1' / 'fd', dev, units):
        each.mkdir(parents=True)
    (proc / '1' / 'comm').write_text('systemd\n')
    (proc / '1' / 'cmdline').write_bytes(b'systemd\0')
    usb = sys_ / 'devices' / 'usb1' / MOUSE_AT
    usb.mkdir(parents=True)
    (usb / 'idVendor').write_text(f'{nightsword.VID:04x}\n')
    (usb / 'idProduct').write_text(f'{nightsword.PID:04x}\n')
    (usb / 'devnum').write_text('11\n')
    for interface, start in ((0, '05010902a101'), (1, '0642ff0901a101')):       # a mouse's start; a maker's own page
        name = f'hidraw{4 + interface}'
        described = usb / f'{MOUSE_AT}:1.{interface}' / f'0003:1B1C:1B5C.{4 + interface:04X}'
        (described / 'hidraw' / name).mkdir(parents=True)
        (described.parent / 'bInterfaceNumber').write_text(f'{interface:02x}\n')
        (described / 'report_descriptor').write_bytes(bytes.fromhex(start))
        (described / 'hidraw' / name / 'dev').write_text('0:0\n')
        os.symlink(described, described / 'hidraw' / name / 'device')
        os.symlink(described / 'hidraw' / name, sys_ / 'class' / 'hidraw' / name)
        os.mkfifo(dev / name, 0o600)
    install(nightsword.Nightsword, 'SYS', str(sys_))
    install(nightsword.Nightsword, 'DEV', str(dev))
    for name, value in (('SYS', str(sys_)), ('PROC', str(proc)), ('UNITS', (str(units),))):
        install(linkhub.LinuxDoor, name, value)
    lights, first = (os.open(dev / f'hidraw{4 + interface}', os.O_RDWR | os.O_NONBLOCK) for interface in (1, 0))

    def written():
        try:
            strange = os.read(first, nightsword.REPORT)
        except BlockingIOError:
            strange = b''
        if strange:
            raise HarnessError("the mouse's first interface, the one its movement and buttons come from, was written "
                               f'{len(strange)} bytes: {strange[:8].hex(" ")}')
        reports = []
        while True:
            try:
                reports.append(('write', os.read(lights, nightsword.REPORT)))
            except BlockingIOError:
                return reports
    return written


@surface('mouse-bytes', ('nightsword', 'linkhub', 'engine'),
         "every byte the mouse's own driver writes (nightsword.py), to a made-up node on a made-up PC: taking "
         "the mouse, frames, the hand-back; what it writes when the mouse was plugged again, and where a hub "
         "service runs; a side that writes the mouse's first interface, the one its movement and buttons "
         "come from, fails", weight=0.5, there=own_mouse_there, since=OWN_MOUSE)
def draw_mouse_bytes(out, shard, frames):
    import random
    nightsword, linkhub, engine = app('nightsword', 'linkhub', 'engine')
    pc = Path(os.getcwd()) / 'mouse-pc'
    written = made_up_mouse(nightsword, linkhub, pc)

    def said(call, *args):
        """What a call says when it will not, or nothing when it does: a part of the output."""
        try:
            call(*args)
        except (OSError, ValueError) as error:
            return f'refused ({type(error).__name__}): {error}'

    out.channel('mouse')
    rng = random.Random(SEED)
    Clock.now = 1000.0
    mouse = nightsword.Nightsword()
    out.parts(written(), 'taken')
    out.value(round(Clock.now - 1000.0, 9), 'seconds it took')
    for step in range(12):
        Clock.now += (0.021, 6.5)[step % 2]
        mouse.send(engine.pack_colors(made_up_colours(rng, nightsword.LED_COUNT), (1.0, 0.6)[step % 2]))
        out.parts(written(), f'a frame, {Clock.now - 1000.0:.3f} s on')
    out.value(said(mouse.send, bytes(3 * nightsword.LED_COUNT + 1)), 'a frame of another size')
    out.value(said(mouse.send, bytes(4 * nightsword.LED_COUNT + 6)), 'a frame of four bytes a light behind six more')
    mouse.close(restore=True)
    out.parts(written(), 'handed back and closed')
    mouse = nightsword.Nightsword()
    out.parts(written(), 'taken again')
    mouse.close(restore=False)
    out.parts(written(), 'closed with no hand-back')
    mouse = nightsword.Nightsword()
    out.parts(written(), 'taken a third time')
    (pc / 'sys' / 'devices' / 'usb1' / MOUSE_AT / 'devnum').write_text('14\n')
    out.value(said(mouse.send, bytes(3 * nightsword.LED_COUNT)), 'a frame once the mouse was plugged again')
    out.value(said(mouse.close, True), 'and its hand-back')
    out.parts(written(), 'what the stale handle wrote')
    (pc / 'proc' / '4242').mkdir()
    (pc / 'proc' / '4242' / 'comm').write_text('OpenLinkHub\n')
    out.value(said(nightsword.Nightsword), 'taking it where a hub service runs')
    out.parts(written(), 'what was written then')


# -- this PC's fans and sensors, on made-up time ------------------------------------------------

FAN_RUN_S = 60.0            # seconds of made-up time each worker of the fans and sensors runs, always whole
MOST_LOOKS = 1_000          # looks at its stop with no time gone, after which a worker that never waits is stopped


class Timeline:
    """Made-up time for one of the app's own workers, which wait on a stop or an event: a wait
    moves the clock on instead of waiting, doing on the way each change of the script that falls
    in it (add()), and the run is over `end` seconds after it began."""

    def __init__(self, end):
        self.start = Clock.now
        self.end = self.start + end
        self.script = []

    def add(self, at, call):
        """call() at `at` seconds into the run."""
        self.script.append((self.start + at, len(self.script), call))
        self.script.sort(key=lambda entry: entry[:2])

    def at(self):
        """Seconds since the start, as what a channel sends says them."""
        return round(Clock.now - self.start, 6)

    def move(self, seconds, woken=None):
        """The clock `seconds` on, or only as far as the change of the script after which
        woken() is true. Whether it was woken."""
        until = Clock.now + max(0.0, seconds)
        while self.script and self.script[0][0] <= until:
            when, _, call = self.script.pop(0)
            Clock.now = max(Clock.now, when)
            call()
            if woken is not None and woken():
                return True
        Clock.now = max(Clock.now, until)
        return False


class Over:
    """A worker's stop on a Timeline: set once the run's time is over, or once the worker has
    looked at it MOST_LOOKS times with no time gone (it never waits: said, and stopped), and a wait
    moves the clock on."""

    def __init__(self, line, said):
        self.line, self.said = line, said
        self.looks, self.when = 0, None

    def is_set(self):
        if Clock.now != self.when:
            self.looks, self.when = 0, Clock.now
        self.looks += 1
        if self.looks == MOST_LOOKS:
            self.said('it never waits', f'{MOST_LOOKS:,} looks at its stop with no time gone')
        return Clock.now >= self.line.end or self.looks >= MOST_LOOKS

    def wait(self, timeout=None):
        left = max(0.0, self.line.end - Clock.now)
        self.line.move(left if timeout is None else min(timeout, left))
        return self.is_set()

    def set(self):
        self.line.end = min(self.line.end, Clock.now)


class Changed:
    """state.changed on a Timeline: set by the state's own commit, as the real event is, and a
    wait moves the clock through the script, ending at the first change that sets it."""

    def __init__(self, line):
        self.line, self.flag = line, False

    def set(self):
        self.flag = True

    def clear(self):
        self.flag = False

    def is_set(self):
        return self.flag

    def wait(self, timeout=None):
        if not self.flag:
            self.line.move(self.line.end - Clock.now if timeout is None else timeout, lambda: self.flag)
        return self.flag


class Said:
    """What a channel of the fans' and sensors' surface sends: each thing a worker did, asked
    or was told, with the made-up time it happened, an item each."""

    def __init__(self, out, line):
        self.out, self.line = out, line

    def __call__(self, what, value):
        at = self.line.at()
        self.out.value((at, what, value), f'{at:.3f} s: {what}')


# The made-up hub's serial. No real hub's.
MADE_UP_HUB = '7A00MADEUPSERIALOFHUBA0000000041'



# What is asked of this PC's fans while they are kept: (seconds, the state's method, its arguments,
# its keywords), as the deck's knob, the API and Tornado Mode ask it. The knob turned in a burst
# (one speed is sent for it, once it has stood), a fan at its own speed and another, Tornado Mode on
# and off, every fan at once, the dial into sync and on to the slave, the least speed a fan
# is set to, every fan at once again, the slave's number (not this PC's).
FAN_SCRIPT = (
    (2.00, 'fan', (None, {'percent': 70}), {}),
    (2.05, 'dial', (), {'number': 72}),
    (2.12, 'dial', (), {'number': 75}),
    (5.00, 'fan', ('fan-13', {'percent': 85}), {}),
    (8.00, 'fan', ('fan-2', {'percent': 35}), {}),
    (13.5, 'fan', ('fan-4', {'percent': 60}), {}),
    (15.0, 'blow', (True,), {}),
    (18.0, 'blow', (False,), {}),
    (22.5, 'fan', (None, {'percent': 40}), {}),
    (25.0, 'dial', (), {'way': 'sync'}),
    (27.0, 'dial', (), {'way': 'pc2', 'number': 90}),
    (33.0, 'fan', (None, {'percent': 20}), {}),
    (39.0, 'fan', ('fan-18', {'percent': 100}), {}),
    (44.0, 'fan', (None, {'percent': 55}), {}),
    (52.0, 'dial', (), {'number': 100}),
)
FAN_LOOKS = tuple(at - 0.05 for at, *_ in FAN_SCRIPT[3:]) + (FAN_RUN_S - 0.05,)    # when what the fans are set to is looked at
CARD_SCRIPT = ((3.0, True), (9.5, False), (20.2, True), (21.0, False), (40.0, True))     # Tornado Mode, for the cards


def scripted(line, said, lights, script):
    """Each (seconds, method, arguments, keywords) of `script` put on `line`, done to the state
    `lights` and said, with the words a refusal gives."""
    def act(what, args, kwargs):
        try:
            getattr(lights, what)(*args, **kwargs)
            said('the fans set', {'call': what, 'args': args, 'kwargs': kwargs})
        except (ValueError, KeyError, TypeError, AttributeError) as error:     # a state of another time
            said('the fans set', {'call': what, 'args': args, 'kwargs': kwargs,
                                  'refused': f'{type(error).__name__}: {error}'})
    for at, what, args, kwargs in script:
        line.add(at, lambda what=what, args=args, kwargs=kwargs: act(what, args, kwargs))


def fresh_state(state, name, line):
    """A State of its own for a channel, in the side's folder, whose `changed` is on `line`."""
    lights = state.State(Path(os.getcwd()) / 'fans' / name / 'settings.json')
    if not hasattr(lights, 'changed'):
        raise HarnessError('state.State has no changed event to stand in for')
    lights.changed = Changed(line)
    return lights


def watched_telemetry(telemetry, said, tidy=lambda key, value: value):
    """A Telemetry whose every put() is said (what a worker tells the rest of the app)."""
    class Watched(telemetry.Telemetry):
        def put(self, key, value):
            super().put(key, value)
            said('told', {key: tidy(key, value)})
    return Watched()


def made_up_hwmon(base):
    """The kernel's sensor folders as /sys/class/hwmon has them, made in `base`: three chips (the
    processor's, a graphics card's, the board's), each a link to its device's own folder, with
    readings of every kind telemetry.hwmon_sensors reads, a label or none, a reading that is not
    a number and a speed under nought. (the class folder, {chip: the folder of its readings})"""
    chips = {'k10temp': ('pci0000:00/0000:00:18.3', {'name': 'k10temp', 'temp1_input': '45125', 'temp1_label': 'Tctl',
                                                      'temp3_input': '38000', 'temp3_label': 'Tccd1'}),
             'amdgpu': ('pci0000:00/0000:00:01.1/0000:03:00.0', {
                 'name': 'amdgpu', 'temp1_input': '52000', 'temp1_label': 'edge', 'temp2_input': '61000',
                 'temp2_label': 'junction', 'fan1_input': '1260', 'power1_average': '41000000',
                 'freq1_input': '2400000000', 'freq1_label': 'sclk', 'in0_input': '850', 'in0_label': 'vddgfx'}),
             'nct6798': ('platform/nct6775.656', {'name': 'nct6798', 'fan1_input': '0', 'fan2_input': 'x',
                                                  'fan3_input': '-5', 'temp7_input': '-12000', 'in1_input': '1016',
                                                  'pwm1': '128'})}
    classes = base / 'class'
    classes.mkdir(parents=True)
    folders = {}
    for n, (chip, (place, files)) in enumerate(chips.items()):
        folder = base / 'devices' / place / 'hwmon' / f'hwmon{n}'
        folder.mkdir(parents=True)
        for name, text in files.items():
            (folder / name).write_text(text + '\n')
        os.symlink(folder, classes / f'hwmon{n}')
        folders[chip] = folder
    (classes / 'power').mkdir()                         # not a hwmon: never read
    return classes, folders


# The readings changing while the sweeps go on: (seconds, chip, file, its new text or None for
# gone): the processor warming, the card's fan gone and back, the board's chip without its name.
HWMON_SCRIPT = ((7.5, 'k10temp', 'temp1_input', '61250'), (30.0, 'amdgpu', 'fan1_input', None),
                (34.0, 'amdgpu', 'fan1_input', '1830'), (45.0, 'nct6798', 'name', None),
                (50.0, 'nct6798', 'name', 'nct6798'))


def hwmon_tidy(base):
    """A sweep's readings with this side's own folder taken out, so that both sides read alike:
    their paths start at <hwmon>, and an id's hash of the device's place is the hash of that place
    from the folder on (hwmon_sensors' own rule, sha256's first 12)."""
    base = str(base)

    def tidy(key, value):
        if key != 'sensors' or not isinstance(value, list):
            return value
        out = []
        for reading in value:
            reading = dict(reading)
            place = reading.get('device_path')
            if isinstance(place, str) and place.startswith(base):
                here = '<hwmon>' + place[len(base):]
                theirs, ours = (hashlib.sha256(p.encode()).hexdigest()[:12] for p in (place, here))
                reading['id'] = str(reading.get('id', '')).replace(theirs, ours)
                reading['device_path'] = here
            if isinstance(reading.get('source'), str) and reading['source'].startswith(base):
                reading['source'] = '<hwmon>' + reading['source'][len(base):]
            out.append(reading)
        return out
    return tidy


# -- the hub of the part `twelve-fans`, made up: twelve fans and the power supply it is built into
# In a hub's own words, written out here and never taken from the hub file (ledlab/linkhub.py),
# whose numbers are what is compared; docs/windows/hub.md has what the real hubs were heard to
# say. A packet to a hub is 513 bytes: a zero, whom it is for (0 the hub, 25 the power supply
# behind it), a one, then the command. A reply is 512: who answers, an error, the command it
# answers, a status, then what was asked for.
HUB_PACKET, HUB_REPLY = 513, 512
COLOUR_S, QUESTION_S = 0.004, 0.002         # made-up seconds a hub takes over a colour packet, and over any other
FRAME_S = 1 / 95                            # ... and between two frames the engine leaves for it


class TwelveHub:
    """The door to a made-up hub of the part `twelve-fans`, as the hub file is handed one (send, receive,
    close): `lights` ({channel: how many}, a fan each: 34 a QX, 18 an LX) and the power supply on
    channel 25. Every packet takes made-up time on `line`. It keeps who drives it and what each fan
    was last set to, and says (`said`, when given) each thing it is asked that is no colour: with
    the made-up time it came, so that the pace of the questions is part of what is compared."""

    def __init__(self, line, lights, said=None):
        self.line, self.lights, self.said = line, dict(lights), said
        self.waiting, self.place, self.reads, self.frame = [], None, 0, None
        self.mode, self.speeds, self.warp, self.frames = 'its own', {}, {}, 0
        self.silent = lambda who, word: False       # whether nothing answers this packet (a fault of the script's)
        self.refused = lambda who, word: False      # ... or it is answered with the hubs' own status for no (3)
        self.supply = lambda place: None            # the power supply's answer to a read of its volts (0x28) or amps (0x29)

    def _list(self):
        data = bytes((0x21, 0, 25))
        for channel in range(1, 26):
            if channel in self.lights or channel == 25:
                kind, model, long = (11, 2, 34) if channel == 25 else (1 if self.lights[channel] == 34 else 2, 0, 26)
                ident = f'0100MADEUP{channel:02d}'.ljust(long, '0').encode()
                data += bytes((0, 0, kind, model, 0, 0, 5, len(ident))) + ident
            else:
                data += bytes(8)
        return data

    def _table(self, kind, count, value):
        data = bytes((kind, 0, count))
        for channel in range(count):
            read = value(channel)
            data += bytes((1, 0, 0)) if read is None else struct.pack('<Bh', 0, read)
        return data

    def _rpm(self, channel):
        return 0 if channel == 25 else 400 + 16 * self.speeds.get(channel, 0) if channel in self.lights else None

    def _tenths(self, channel):
        return 412 if channel == 25 else 300 + 2 * channel if self.lights.get(channel) == 34 else None

    def send(self, sent):
        if len(sent) != HUB_PACKET or sent[0] != 0 or sent[2] != 1:
            raise OSError('not a packet a hub takes')
        who, body = sent[1], bytes(sent[3:])
        word, status, data, colour = None, 0, b'', False
        if body[:4] == bytes((0x01, 0x03, 0x00, 0x02)):
            word, self.mode = 'taken over', 'the app'
        elif body[:4] == bytes((0x01, 0x03, 0x00, 0x01)):
            word, self.mode = 'handed back', 'its own'
        elif body[:2] == bytes((0x02, 0x13)):
            word, data = 'firmware', bytes((4, 1)) + (656).to_bytes(2, 'little')
        elif body[:2] == bytes((0x0d, 0x00)):
            word = 'colours opened'
        elif body[:2] == bytes((0x0d, 0x01)):
            word, self.place, self.reads = f'open {body[2]:02x}', body[2], 0
        elif body[:3] == bytes((0x05, 0x01, 0x01)):
            word, self.place = f'close {body[3]:02x}', None
        elif body[:2] == bytes((0x08, 0x01)):
            word, self.reads = f'read {body[2]:02x}', self.reads + 1
            if self.place != body[2]:
                status = 3
            elif who == 25:
                answer = self.supply(self.place)
                status, data = (3, b'') if answer is None else (answer[1], answer[2])
                if answer is not None and answer[0]:
                    who = (who, answer[0])              # with an error byte of the supply's own
            elif self.place == 0x36:
                listed = self._list()[(self.reads - 1) * 508:self.reads * 508] if self.mode == 'the app' else None
                status, data = (3, b'') if listed is None else (0, listed)
            elif self.place == 0x17:
                data = self._table(0x25, 26, self._rpm)
            elif self.place == 0x21:
                data = self._table(0x10, 52, self._tenths)
            else:
                status = 3
        elif body[:2] == bytes((0x06, 0x01)):
            written = body[8:8 + int.from_bytes(body[2:4], 'little') - 2]
            if self.place == 0x18 and body[6] == 0x07 and self.mode == 'the app':
                speeds = {written[1 + 4 * at]: written[3 + 4 * at] for at in range(written[0])}
                word = ('speeds', speeds)
            elif self.place == 0x37 and body[6] == 0x35 and self.mode == 'the app':
                self.written = {written[at]: (written[at + 1], written[at + 2], bool(written[at + 3]))
                                for at in range(1, 1 + 4 * written[0], 4)}
                word = ('time warp', self.written)
            else:
                word, status = 'a write it has no place for', 3
        elif body[:2] == bytes((0x15, 0x01)):
            word = 'time warp applied'
        elif body[:2] == bytes((0x06, 0x00)):
            colour, total = True, int.from_bytes(body[2:4], 'little') - 2
            self.frame = [total, len(body[8:8 + min(total, 502)])]
        elif body[:2] == bytes((0x07, 0x00)):
            colour = True
            if self.frame is not None:
                self.frame[1] += min(self.frame[0] - self.frame[1], 508)
        else:
            word, status = 'not understood', 1
        name = 'colours' if colour else word if isinstance(word, str) else word[0]
        if colour:
            if self.frame is not None and self.frame[1] >= self.frame[0]:
                self.frames, self.frame = self.frames + 1, None
        else:
            if self.refused(sent[1], name):
                status, data = 3, b''
            if not status and name == 'speeds':
                self.speeds.update(word[1])
            if not status and name == 'time warp applied':
                for channel, setting in getattr(self, 'written', {}).items():
                    self.warp.pop(channel, None) if setting[0] == 0 else self.warp.__setitem__(channel, setting)
            if self.said is not None:
                self.said('the hub is asked', {'whom': sent[1], 'what': word, 'status': status})
        self.line.move(COLOUR_S if colour else QUESTION_S)
        if self.silent(sent[1], name):
            return
        error, who = (who[1], who[0]) if isinstance(who, tuple) else (0, who)
        self.waiting.append((bytes((who, error, body[0], status)) + data).ljust(HUB_REPLY, b'\0'))

    def receive(self, seconds):
        if self.waiting:
            return self.waiting.pop(0)
        self.line.move(max(0.0, seconds))               # a quiet hub: the time goes, and nothing comes
        return None

    def close(self):
        if self.said is not None:
            self.said('the hub is closed', None)


def made_up_engine(stage, line, asks=lambda at: {}):
    """The app's own stage (stage.Stage) with a made-up engine behind it, on `line`: a frame left
    every FRAME_S, as engine.run leaves one, the Time Warp it asks shown to the link first
    (`asks(seconds into the run)`: {fan: setting}). A frame the hub's keeper did not come for in
    time is replaced by the next, as on the real stage. Its take() is what waits: for the next
    frame's time or for as long as the keeper would, whichever is sooner."""
    timewarp, = app('timewarp')

    class Painted(stage.Stage):
        def __init__(self):
            super().__init__(clock=lambda: Clock.now)
            self.warp = timewarp.Link()
            self.next_at, self.left = Clock.now, 0

        def take(self, seconds):
            if self.client is None:
                line.move(max(0.0, seconds))
                self.next_at = max(self.next_at, Clock.now)
                return None
            if self.next_at > Clock.now:
                line.move(min(max(0.0, seconds), self.next_at - Clock.now))
            while self.next_at <= Clock.now:
                self.warp.show(asks(round(self.next_at - line.start, 6)), self.connections)
                self.send(bytes((self.left * 7 + at) % 256 for at in range(3 * sum(count for _, count in self.lights))))
                self.next_at, self.left = self.next_at + FRAME_S, self.left + 1
            return super().take(0)
    return Painted()


def kept_fans(line, said, lights, door, asks=lambda at: {}, on_stage=lambda painted: None):
    """The twelve fans kept for FAN_RUN_S: the app's
    own keeper (keeper.Keeper, with the app's stage) on the made-up hub behind `door`, the state
    `lights` saying each fan's number as app.py hands it over. asks: the Time Warp the made-up
    engine's frames ask; on_stage: handed the stage before the keeper starts."""
    stage, keeper = app('stage', 'keeper')
    painted = made_up_engine(stage, line, asks)
    on_stage(painted)
    made = keeper.Keeper(find=lambda: {MADE_UP_HUB: 'a made-up hub'}, open_door=lambda serial, write=True: door,
                         where=Path(os.getcwd()) / 'fans' / 'keeper', clock=lambda: Clock.now, sleep=line.move, listen=0,
                         stage=painted, stop=Over(line, said),
                         own_fans=lights.fan_number, own_each=lights.fan_numbers)
    made.run()


class Datagrams:
    """The socket module as cardfans.Cards meets it, made here: a datagram socket whose every
    message is said, with the time it went and where to."""

    def __init__(self, said):
        self.said = said

    def stand_in(self):
        import socket
        import types
        said = self.said

        class Socket:
            def __init__(self, family=-1, kind=-1, *args):
                said('a socket', {'family': family, 'kind': kind})

            def sendto(self, data, address):
                said('sent', {'bytes': bytes(data), 'to': address})
                return len(data)

            def close(self):
                said('closed', None)
        return types.SimpleNamespace(socket=Socket, AF_UNIX=getattr(socket, 'AF_UNIX', 1), SOCK_DGRAM=socket.SOCK_DGRAM,
                                     SOCK_NONBLOCK=getattr(socket, 'SOCK_NONBLOCK', 0),
                                     SOCK_CLOEXEC=getattr(socket, 'SOCK_CLOEXEC', 0))


@surface('fans-and-sensors', ('telemetry', 'state', 'linkmap'),
         "this PC's fans and sensors, each worker of the app run whole over a minute of made-up time: "
         "what each of the twelve fans is set to as the settings change (the fans' dial, a fan's own "
         "number, Tornado Mode, every fan at once), looked at before each next change, by the app's own "
         "keeper on a made-up hub (keeper.Keeper with the engine's stage); every "
         "message to the graphics cards' helper (cardfans.run) and when; and each sweep of the kernel's "
         "sensors and when (telemetry.poll_hwmon)", weight=0.5,
         optional=('cardfans', 'stage', 'keeper', 'timewarp'), there=own_hub_there, since=OWN_HUB)
def draw_fans_and_sensors(out, shard, frames):
    telemetry, state, linkmap = app('telemetry', 'state', 'linkmap')
    try:
        cardfans, = app('cardfans')
    except ImportError:                         # a tree from before the cards' helper
        cardfans = None
    for channel in ('card fans', 'fan speeds', 'hwmon reads'):
        if channel == 'card fans' and cardfans is None:
            continue
        out.channel(channel)
        Clock.now = 1000.0
        line = Timeline(FAN_RUN_S)
        said = Said(out, line)
        if channel == 'card fans':
            lights = fresh_state(state, 'cards', line)
            for at, on in CARD_SCRIPT:
                line.add(at, lambda on=on: (lights.blow(on), said('Tornado Mode', on)))
            install(cardfans, 'socket', Datagrams(said).stand_in())
            install(cardfans, 'clock', lambda: int(round(Clock.now * 1e9)))
            cardfans.run(Over(line, said), lights, cardfans.Cards())
        elif channel == 'fan speeds':
            quiet = lambda what, value: None
            lights = fresh_state(state, 'hub', line)
            scripted(line, quiet, lights, FAN_SCRIPT)
            door = TwelveHub(line, {ch: len(linkmap.FAN_LEDS[ch]) for ch in linkmap.STRAND_ORDER})
            for at in FAN_LOOKS:
                line.add(at, lambda: said('the fans are set to', dict(door.speeds)))
            kept_fans(line, quiet, lights, door)
        elif channel == 'hwmon reads':
            base = Path(os.getcwd()) / 'hwmon'
            classes, folders = made_up_hwmon(base)
            for at, chip, name, text in HWMON_SCRIPT:
                line.add(at, lambda path=folders[chip] / name, text=text: (
                    path.unlink() if text is None else path.write_text(text + '\n')))
            reads = telemetry.hwmon_sensors
            install(telemetry, 'hwmon_sensors', lambda root=classes, reads=reads: reads(root))
            telemetry.poll_hwmon(watched_telemetry(telemetry, said, hwmon_tidy(base)), Over(line, said))


# -- the keeper on the hub of the part `twelve-fans`: every question, and when --------------------

# What is asked of this PC's fans there: FAN_SCRIPT, and two things more: a number under the
# least a fan is set to, and a fan that a settings file still has on a fan profile, which the
# app does not have (it turns at the PC's number).
FAN_HUB_SCRIPT = tuple(sorted(FAN_SCRIPT + ((9.0, 'fan', ('fan-6', {'profile': 'Quiet'}), {}),
                                            (34.5, 'fan', (None, {'percent': 10}), {})), key=lambda step: step[0]))
# What the made-up hub does wrong, by seconds of the run: its table of speeds refused for twelve
# seconds (every fan is made loud, and let down again), one write of speeds refused (it is sent
# again), nothing answering a colour packet once (the hub is handed back and taken again), an
# apply of Time Warp refused once (asked again later).
SPEEDS_REFUSED, WRITE_REFUSED, DEAF_AT, APPLY_REFUSED = (20.0, 32.5), (13.5, 13.7), (41.0, 41.01), (50.0, 50.4)
# ... and what the power supply behind it answers to a read: an error of its own, an empty table
# (its sensors gone silent), too few volts, a rail flagged, and nothing at all for a while (it
# is asked again half a minute on, which this run does not reach).
SUPPLY_ODD = ((6.0, 7.0, 'an error'), (16.0, 17.0, 'empty'), (27.0, 28.0, 'low'), (38.0, 39.5, 'flagged'), (54.0, 57.0, 'silent'))
# The Time Warp the made-up engine's frames ask, by seconds: two fans standing still, then one of
# them turning, then none; later every fan (while an apply is refused), and none again.
WARP_ASKS = ((9.0, 10.5, {13: (1, 1, False), 15: (1, 1, False)}), (10.5, 12.0, {13: (2, 0, False)}),
             (50.0, 53.0, {ch: (1, 1, False) for ch in (1, 2, 3, 4, 5, 6, 13, 14, 15, 16, 17, 18)}))


def odd_supply(line):
    """What the made-up power supply answers a read of its volts (0x28) or amps (0x29):
    (an error byte of its own, the status, the data), by SUPPLY_ODD; its usual answer moves a
    little from read to read."""
    reads = [0]

    def answer(place):
        at, n = line.at(), reads[0]
        reads[0] += 1
        odd = next((what for start, end, what in SUPPLY_ODD if start <= at < end), None)
        volts = [(0, 0, 12050 - n % 7 * 10), (1, 0, 5020 + n % 3 * 5), (2, 0, 3310)]
        amps = [(3, 0, 2150 + 37 * (n % 11)), (4, 0, 310 + n % 5), (5, 0, 120)]
        if odd == 'empty':
            volts = amps = []
        elif odd == 'low':
            volts = [(0, 0, 8000)] + volts[1:]
        elif odd == 'flagged':
            amps = [(3, 1, 0)] + amps[1:]
        rows = volts if place == 0x28 else amps
        data = struct.pack('<HH', 0x23 if place == 0x28 else 0x24, len(rows)) + b''.join(struct.pack('<BBH', *row) for row in rows)
        return (1 if odd == 'an error' else 0), 0, data
    return answer


@surface('fans-hub', ('stage', 'keeper', 'psu', 'state', 'telemetry', 'linkmap', 'timewarp'),
         "the app's own keeper on a made-up hub of this PC's kind (twelve fans and the power supply), run "
         "whole over a minute of made-up time with a made-up engine leaving it 95 frames a second "
         "(keeper.Keeper.play, stage.Stage): every question it asks the hub and the power supply, every "
         "speed and Time Warp it sets, each with when, and how many frames the hub took each second; while "
         "the settings change (a number under the floor, a fan on a fan curve that no longer is, Tornado "
         "Mode), the hub refuses its speeds for a while, stops answering once, and the power supply answers "
         "wrongly or not at all. Then what the app tells of it: the readings once a second (psu.run), "
         "and the fans' command and the hub to the API (telemetry.poll_hub)", weight=2.0, since=OWN_HUB)
def draw_fans_hub(out, shard, frames):
    stage, keeper, psu, state, telemetry, linkmap = app('stage', 'keeper', 'psu', 'state', 'telemetry', 'linkmap')
    within = lambda span, at: span[0] <= at < span[1]
    fed, counts = [], []

    out.channel('asked of the hub')
    Clock.now = 1000.0
    line = Timeline(FAN_RUN_S)
    said = Said(out, line)
    lights = fresh_state(state, 'kept', line)
    scripted(line, said, lights, FAN_HUB_SCRIPT)
    door = TwelveHub(line, {ch: len(linkmap.FAN_LEDS[ch]) for ch in linkmap.STRAND_ORDER}, said)
    door.supply = odd_supply(line)
    door.silent = lambda who, word: (who == 25 and any(what == 'silent' and start <= line.at() < end for start, end, what in SUPPLY_ODD)
                                     or word == 'colours' and within(DEAF_AT, line.at()))
    door.refused = lambda who, word: (word == 'read 17' and within(SPEEDS_REFUSED, line.at())
                                      or word == 'speeds' and within(WRITE_REFUSED, line.at())
                                      or word == 'time warp applied' and within(APPLY_REFUSED, line.at()))

    class Heard:
        """Where the keeper's readings go: kept here with when, for the next channel."""
        def taken(self, serial, found):
            fed.append((line.at(), 'taken', (serial, [types.SimpleNamespace(supply=device.supply) for device in found])))

        def lost(self, why):
            fed.append((line.at(), 'lost', (why,)))

        def read(self, tables, now):
            fed.append((line.at(), 'read', (dict(tables), now)))

    def on_stage(painted):
        painted.heard, painted.watts = Heard(), True
        taken, lost, fans = painted.taken, painted.lost, painted.fans
        painted.taken = lambda serial, found, *more, **named: (taken(serial, found, *more, **named), said(
            'the stage is told the hub is held', {'hub': painted.client, 'times': painted.connections, 'firmware': painted.firmware,
                                                  'lit': [(device.channel, device.lights) for device in found if device.lights]}))[0]
        painted.lost = lambda why: (lost(why), said('the stage is told the hub is not held', why))[0]
        painted.fans = lambda sent, loud=None: (fans(sent, loud), said('the stage is told the speeds', {'sent': sent, 'loud': loud}))[0]
        last = [0]

        def second():
            counts.append(door.frames - last[0])
            said('frames the hub took in a second', counts[-1])
            last[0] = door.frames
        for at in range(1, int(FAN_RUN_S)):
            line.add(float(at), second)
    import types
    asks = lambda at: next((dict(asked) for start, end, asked in WARP_ASKS if start <= at < end), {})
    with held_print():
        kept_fans(line, said, lights, door, asks, on_stage)
    said('the hub as left', {'mode': door.mode, 'speeds': door.speeds, 'time warp': door.warp})

    out.channel('told of the fans')
    Clock.now = 1000.0
    line = Timeline(FAN_RUN_S)
    said = Said(out, line)
    lights = fresh_state(state, 'told', line)
    scripted(line, said, lights, FAN_HUB_SCRIPT)
    floor = lambda: {ch: max(20, percent) for ch, percent in lights.fan_numbers().items()}
    hub = stage.Stage(clock=lambda: Clock.now)
    device = types.SimpleNamespace(channel=13, id='0100MADEUPSERIALOFAFAN00013', name='iCUE LINK QX RGB', lights=34, supply=False)
    # the hub as the keeper would tell the stage of it: taken a second in, each new command's speeds taken half a
    # second after it was given, held loud for a while, gone for a while and taken again
    line.add(1.0, lambda: hub.taken(MADE_UP_HUB, [device], '4.1.656'))
    for at, *_ in FAN_HUB_SCRIPT:
        line.add(at + 0.5, lambda: hub.client is not None and hub.fans(floor()))
    line.add(1.2, lambda: hub.fans(floor()))
    line.add(29.0, lambda: hub.fans(dict.fromkeys(linkmap.STRAND_ORDER, 70), 'a reading of the hub is missing'))
    line.add(31.0, lambda: hub.fans(floor()))
    line.add(41.0, lambda: hub.lost('no answer to command 0x06'))
    line.add(46.0, lambda: hub.taken(MADE_UP_HUB, [device], '4.1.656'))
    line.add(46.3, lambda: hub.fans(floor()))
    with held_print():
        telemetry.poll_hub(lights, watched_telemetry(telemetry, said), Over(line, said), hub)

    out.channel('told of the readings')
    Clock.now = 1000.0
    line = Timeline(FAN_RUN_S)
    said = Said(out, line)
    heard = psu.Heard(clock=lambda: Clock.now)
    for at, what, args in fed:
        line.add(at, lambda what=what, args=args: getattr(heard, what)(*args))
    left = list(counts)
    kept = Path(os.getcwd()) / 'psu' / 'telemetry.json'
    with held_print():
        psu.run(Over(line, said), heard, lambda value: said('psu', value), lambda channels: said('link sensors', channels),
                lambda per_s: said('frames a second', per_s), kept, lambda: left.pop(0) if left else 0)
    said('the file it keeps', json.loads(kept.read_text()) if kept.is_file() else None)


def held_print():
    """A with-block in which the app's logging of warnings stays out of the side's pipe (it goes to the side's log)."""
    import contextlib
    return contextlib.nullcontext()


# -- the engine's own frame loop --------------------------------------------------------------

class Synced:
    """engine.Peripheral as engine.run sees it, with no thread of its own: the device opens on
    the first poll that wants it, and every payload is sent at once on the frame's thread
    with the clock held (a device's own worker sends beside the frame loop, never in its time)."""

    def __init__(self, name, opener):
        self.name, self.opener = name, opener
        self.dev = self.opening = self.reason = None

    def poll(self, now, wanted=True):
        if not wanted:
            if self.dev is not None:
                self.close(restore=True)
            self.reason = 'onboard lighting selected; the app leaves it alone'
            return False
        if self.dev is None:
            with held_clock():
                self.dev = self.opener()
            self.reason = None
        return True

    def _send(self, how, payload):
        with held_clock():
            getattr(self.dev, how)(payload)

    def submit(self, payload):
        self._send('send', payload)

    def submit_lcd(self, payload):
        self._send('send_lcd', payload)

    def submit_rings(self, payload):
        self._send('send_rings', payload)

    def healthy(self):
        return self.dev is not None

    def close(self, restore):
        if self.dev is not None:
            with held_clock():
                self.dev.close(restore)
        self.dev = None


class Stop:
    """engine.run's stop: its waits move the clock on instead of waiting; set after the last frame."""

    def __init__(self):
        self.done = False

    def is_set(self):
        return self.done

    def wait(self, delay=None):
        Clock.now += delay or 0.0
        return self.done

    def set(self):
        self.done = True


class MadeUpScreen:
    """A theme's deck screen made here (a picture that moves), so that what is compared is the
    engine's way with it: dimmed, set under the gauges, sent."""

    def __init__(self, name):
        self.seed = zlib.crc32(name.encode())

    def render(self, t):
        from PIL import Image, ImageDraw
        img = Image.new('RGB', (720, 384), ((self.seed >> 16) & 255, (self.seed >> 8) & 127, self.seed & 63))
        x = int(60 * t) % 720
        ImageDraw.Draw(img).rectangle((x, 40, x + 80, 340), fill=(255, 200, 40))
        return img


# What happens while the engine runs, at these shares of its frames: the knobs turned and
# pressed, themes chosen on the deck (a theme's own key on a tree from before the theme page;
# on one with it the theme key, the theme's key on the page and, a twentieth of the run
# later, Back: draw_engine's act), the Time Warp page (red, the blades turned, the theme's picture, Back,
# Off), a theme in its new look on trial, the number pad (a digit, typed by nobody), lights
# set through the state (their own modes and brightness, one handed to onboard and back),
# the screen saver's and a shortcut's key (stand-ins), the fans' hub coming back.
ENGINE_SCRIPT = (
    (0.04, 'turn', (0, -5)),
    (0.08, 'lights', {'keyboard': {'mode': 'scene', 'brightness_percent': 60},
                      'fan-13': {'mode': 'solid', 'color': [0, 128, 255]},
                      'deck-lcd': {'mode': 'scene', 'brightness_percent': 50},
                      'deck-rings': {'mode': 'scene', 'brightness_percent': 40}}),
    (0.12, 'turn', (1, 3)),
    (0.16, 'theme', 'firefly'),
    (0.26, 'key', 8), (0.28, 'key', 0), (0.34, 'turn', (0, 6)), (0.38, 'key', 7), (0.42, 'key', 1),
    (0.46, 'key', 8), (0.48, 'key', 4), (0.50, 'key', 1),
    (0.52, 'trial', ('beads',)), (0.53, 'theme', 'beads'),
    (0.55, 'reconnect', None),
    (0.60, 'key', 0), (0.63, 'key', 4), (0.66, 'key', 9),
    (0.70, 'lights', {'mouse': {'mode': 'off'}, 'mousepad': {'mode': 'onboard'}, 'light-towers': {'mode': 'onboard'},
                      'headset-stand': {'mode': 'solid', 'color': [255, 0, 0], 'brightness_percent': 50}}),
    (0.74, 'key', 7), (0.76, 'key', 3),
    (0.80, 'press', 0), (0.84, 'press', 1),
    (0.88, 'theme', 'ember'),
    (0.92, 'lights', {'mousepad': {'mode': 'scene'}, 'light-towers': {'mode': 'scene'}}),
)


@surface('engine', ('engine', 'controls', 'state', 'telemetry', 'deck', 'galleon', 'st100', 'nightsword', 'mm700',
                    'deck_icons', 'key_icons', 'backdrops', 'monitor', 'timewarp', 'rig'),
         "engine.run itself, frame by frame, its devices recording: the colour of each of the 328 lights "
         "it hands the fans' hub (three bytes a light) and the "
         "Time Warp it asks, what it gives each of the mouse's and of the mousepad's lights, "
         "and every byte the keyboard, the deck (key colours, key "
         "pictures, the screen's pages, the dial rings) and the headset stand are sent through their own "
         "drivers; the frames it publishes and what it plays; while ENGINE_SCRIPT turns the knobs, presses "
         "keys, sets lights through the state and puts a theme on trial. At a fixed 95 a second, and at the "
         "rate it takes by itself on a PC with the fans, whose hub takes every frame. On a tree with the light "
         "towers' driver (lt100.py), what it gives each of their lights too",
         shards=('fixed', 'its own rate'), weight=24.0, optional=('lt100',), there=all_own_there, since=OWN_MOUSE)
def draw_engine(out, shard, frames):
    (engine, controls, state, telemetry, deck, galleon, st100, nightsword, mm700, deck_icons, key_icons,
     backdrops, monitor, timewarp, rig) = app('engine', 'controls', 'state', 'telemetry', 'deck', 'galleon', 'st100',
                                              'nightsword', 'mm700', 'deck_icons', 'key_icons', 'backdrops',
                                              'monitor', 'timewarp', 'rig')
    wires = {'deck': Wire(), 'keyboard': Wire(keyboard_answer(galleon)), 'stand': Wire()}
    for module, wire, node in ((deck, wires['deck'], '/dev/regress-deck'), (galleon, wires['keyboard'], '/dev/regress-keyboard'),
                               (st100, wires['stand'], '/dev/regress-stand')):
        install(module, 'os', wire_os(wire))
        install(module, 'find_node', lambda *_, node=node: node)
    install(deck, 'select', wire_select(wires['deck']))
    install(deck, 'fcntl', wire_fcntl(wires['deck'], deck_firmware(deck)))
    install(galleon, 'select', wire_select(wires['keyboard']))
    sent = {'hub': [], 'mouse': [], 'pad': [], 'time warp': []}
    try:
        lt100, = app('lt100')
    except ImportError:                         # a tree from before the light towers' driver
        lt100 = None
    if lt100 is not None:
        sent['towers'] = []
    held = {}

    class Hub:
        """The fans' hub as engine.run meets it, always there: what it is handed, three bytes a light."""

        def __init__(self, *args, **kwargs):
            self.client, self.connections, self.reason, self.opening = object(), 1, None, None
            held['hub'] = self

        def poll(self, now):
            return True

        def send(self, payload):
            sent['hub'].append(payload)

        def close(self, restore):
            sent['hub'].append(b'closed, restore %d' % restore)

    class Link:
        """Time Warp on its way to the hub: what the frames ask is kept, and the hub takes it at once."""

        def __init__(self, *args, **kwargs):
            self.wanted = {}

        def start(self):
            pass

        def show(self, warp, connection):
            if warp != self.wanted:
                self.wanted = dict(warp)
                sent['time warp'].append(canon((sorted(warp.items()), connection)).encode())

        def holding(self, fans):
            return [ch for ch in fans if self.wanted.get(ch)]

        def close(self):
            sent['time warp'].append(b'closed')

    class Target:
        """The mouse, the pad or the light towers: what each is handed."""

        def __init__(self, name):
            self.name = name

        def send(self, payload):
            sent[self.name].append(payload)

        def close(self, restore):
            sent[self.name].append(b'closed, restore %d' % restore)

    class Toggle:
        def __init__(self, on):
            self.on = on

        def press(self, now=None):
            self.on = not self.on
            return True

    class Pressed:
        def __init__(self):
            self.keys = []

        def press(self, key, now=None):
            self.keys.append(key)
            return True

    class Scripted(controls.Controls):
        """The deck's controls, with stand-ins for what reaches the desktop: the shortcut keys'
        programs, the screen saver and the monitor (a press of theirs starts nothing)."""

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.shortcuts, self.screensaver, self.monitor = Pressed(), Toggle(False), Toggle(True)
            held['controls'] = self

    class Resting:
        def __init__(self, *args, **kwargs):
            pass

        def start(self):
            pass

    class Screens:
        def start(self):
            return {name: MadeUpScreen(name) for name in ('beads', 'ember', 'firefly')}

    bank = made_up_bank(deck_icons, key_icons)
    install(engine, 'Hub', Hub)
    install(engine, 'Peripheral', Synced)
    install(timewarp, 'Link', Link)
    install(nightsword, 'Nightsword', lambda: Target('mouse'))
    install(mm700, 'MM700', lambda: Target('pad'))
    if lt100 is not None:                       # never the real controller: the towers are a Target like the pad
        install(lt100, 'LT100', lambda: Target('towers'))
    install(deck_icons, 'IconBank', lambda *args, **kwargs: bank)
    install(backdrops, 'Bank', Screens)
    install(monitor, 'ScreenRest', Resting)
    install(controls, 'Controls', Scripted)
    menu = getattr(controls, 'theme_menu', None)

    count = max(1, frames // 2)
    script = {}
    for share, what, arg in ENGINE_SCRIPT:
        script.setdefault(min(count - 1, round(share * count)), []).append((what, arg))
    lights = state.State()                  # in the side's own state folder
    lights.controls({'scene': 'ember', 'brightness_percent': 100})
    stop = Stop()

    def key(number):
        held['controls'].on_event(('key', number, True))
        held['controls'].on_event(('key', number, False))

    def act(what, arg, frame=0):
        ctl = held['controls']
        if what == 'theme' and menu is None:    # a tree from before the theme page: the theme's own key
            key(next(k for k, (name, _) in controls.THEME_KEYS.items() if name == arg))
        elif what == 'theme':                   # the theme key, the theme's key on its page, and Back a little later
            key(menu.KEY)
            key(next(k for k, (name, _) in menu.on(menu.sheet_of(arg)).items() if name == arg))
            script.setdefault(min(count - 1, frame + max(1, count // 20)), []).insert(0, ('key', menu.BACK))
        elif what == 'turn':
            ctl.on_event(('rotate',) + arg)
        elif what == 'press':               # down and up again, as a real knob says it: two knobs
            ctl.on_event(('enc', arg, True))    # left down together would be Tornado Mode's hold
            ctl.on_event(('enc', arg, False))
        elif what == 'key':
            ctl.on_event(('key', arg, True))
            ctl.on_event(('key', arg, False))
        elif what == 'lights':          # a light a side's shelf does not have (the towers, on an older tree) is left out
            lights.lighting({light: setting for light, setting in arg.items() if light in state.LIGHTS})
        elif what == 'trial':
            rig.write_trial(lights.path.parent / rig.TRIAL_FILE, list(arg))
        elif what == 'reconnect':
            held['hub'].connections += 1

    class Watched(telemetry.Telemetry):
        def hub_frames(self):
            return 90.0                                                 # the hub takes most frames, all run long

        def publish_frame(self, number, t, payloads):
            super().publish_frame(number, t, payloads)
            parts = [('time', canon(round(t - 1000.0, 9)).encode())]
            for name, payload in zip(('hub', 'keyboard', 'deck keys', 'mouse', 'stand', 'pad', 'towers'), payloads):
                parts.append((name, None if payload is None else bytes(payload) if isinstance(payload, (bytes, bytearray))
                              else canon(payload).encode()))
            for name, wire in sorted(wires.items()):
                parts.append((f'{name} sent', wire.packed()))
            for name, kept in sorted(sent.items()):
                parts.append((f'{name} handed', b''.join(struct.pack('<I', len(x)) + x for x in kept)))
                kept.clear()
            parts.append(('playing', canon(self.playing).encode()))
            out.parts(parts, f'frame {number}')
            if number + 1 >= count:
                stop.set()
            for what, arg in list(script.get(number, ())):
                act(what, arg, number)

    tele = Watched()
    out.channel('frames')
    Clock.now = 1000.0
    engine.run(lights, tele, stop, fps=95 if shard == 'fixed' else None)
    out.channel('the end')
    out.parts([(f'{name} sent', wire.packed()) for name, wire in sorted(wires.items())]
              + [(f'{name} handed', b''.join(kept)) for name, kept in sorted(sent.items())], 'handed back')
    out.value({device: (entry['status'], entry['rendered_colors']) for device, entry in tele.data['outputs'].items()},
              'what the engine says each light shows')
    out.value((held['controls'].shortcuts.keys, held['controls'].screensaver.on, held['controls'].warp,
               held['controls'].pad), 'the deck as left')


def undimmed(call):
    """What else an older tree, from before the night dimming went, hands `call` (case_strip's board_wanted,
    Register.frame and readout_tail): how dim its clock made the light, full here. Nothing
    for a tree since, whose case strip and board no clock dims."""
    import inspect
    return {'dim': 1.0} if 'dim' in inspect.signature(call).parameters else {}


def by_day(pair):
    """A theme's RAM pair by day: an older tree, from before the night dimming went, keeps (day pair, night pair),
    one since keeps the day pair alone."""
    return pair[0] if isinstance(pair[0][0], (tuple, list)) else pair


@surface('case-lights', ('board', 'case_strip', 'ram', 'anims', 'state'),
         "the case's other lights in every scene and new look: the board's three sections "
         "(board.py, case_strip.board_wanted in every mode), the case strip's 13 lights tick by tick "
         "(case_strip.Register, its entropy seeded here), its readout tail, the RAM's pairs and fades, "
         "and every scene's palette", weight=1.0,
         optional=('rig',))
def draw_case_lights(out, shard, frames):
    import random
    board, case_strip, ram, anims, state = app('board', 'case_strip', 'ram', 'anims', 'state')
    plan = every_scene()
    kept = {channel: made for channel, made, name in plan if channel == name}
    news = {channel: made for channel, made, name in plan if channel != name}
    scenes = sorted(kept) + ['a theme from next year']
    out.channel('board')
    for name in scenes:
        palette = anims.scene_palette(name)
        for now in (0.0, 13.7, 61.2, 300.5):
            for dim in (1.0, 0.35):
                programmes, delays = board.look(name, now, dim, palette)
                out.value((programmes, delays), f'{name} at {now} s, dimmed to {dim}')
                out.numbers([board.level(programme, since) for programme in programmes
                             for since in (0.0, 0.3, 1.1, 2.9, 7.7)], f'{name} at {now} s, dimmed to {dim}: levels')
    out.channel('board wanted')
    lit, full = Lit(state.State), undimmed(case_strip.board_wanted)
    for name in ('beads', 'ember', 'firefly', 'cycle'):
        for setting in ({'mode': 'scene', 'brightness_percent': 100}, {'mode': 'scene', 'brightness_percent': 60},
                        {'mode': 'solid', 'color': [255, 64, 0], 'brightness_percent': 40}, {'mode': 'off'},
                        {'mode': 'pixels', 'pixels': [[1, 2, 3], [40, 50, 60], [255, 128, 0]]}):
            settings = {'scene': name, 'lighting': {'board': setting}}
            for held in (None, (255.0, 64.0, 0.0)):
                out.value(case_strip.board_wanted(lit, settings, 12.5, pal=anims.scene_palette(name), held=held, **full),
                          f'{name}, {canon(setting)}, held {held}')
    out.channel('palettes')
    for name in sorted(kept | news):
        made = (kept | news)[name]
        out.lights([getattr(made, 'palette', anims.scene_palette(name))(i / 100) for i in range(101)], name)
    out.channel('ram')
    for name in sorted(kept | news):
        out.value(by_day(getattr((kept | news)[name], 'RAM', ram.DAY)), name)
    out.value(ram.standing_pair(), 'the standing pair')
    out.channel('ram fades')
    near, far = ram.DAY
    grid = [[near] * 5, [far] * 5]
    sticks = Sticks()
    ram.fade_to(sticks, [row[:] for row in grid], [[far] * 5, [near] * 5], 0.6, False)
    out.lights(sticks.shown, 'the two sticks swapping')
    for name in sorted(kept):
        out.value(ram.retint(grid, ram.DAY, ram.standing_pair(name)), f'turned to {name}')
    out.channel('strip')
    for name in ('a theme from next year', 'beads', 'ember', 'firefly'):
        palette, flip = anims.scene_palette(name), name in getattr(case_strip, 'FLIPPED', ())
        install(case_strip, 'rng', random.Random(SEED))      # its hardware entropy, seeded for the comparing
        register = case_strip.Register()
        full = undimmed(register.frame)
        for k in range(max(1, frames // 4)):
            register.tick(1000.0 + k * 0.125)
            out.lights(register.frame(pal=palette, flip=flip, **full), f'{name}: tick {k}')
    out.channel('strip tail')
    full = undimmed(case_strip.readout_tail)
    for name in ('beads', 'ember', 'firefly'):
        for t in (0.1, 0.55, 1.0):
            out.value(case_strip.readout_tail(n=51, t=t, pal=anims.scene_palette(name), **full), f'{name}, {t}')
    out.numbers([case_strip.readout_target(state) for state in range(0, 8192, 97)], 'readout targets')


class MadeUp:
    """A scene made here: every light a slow wave of its own, the same on both sides, so that
    what is compared is the engine's switch and nothing of a theme's own."""

    def __init__(self, seed):
        self.seed = seed

    def _wave(self, lights, t, salt):
        s = self.seed
        for i in range(len(lights)):
            lights[i] = (127.0 + 120.0 * math.sin(0.7 * s * t + 0.13 * i + salt),
                         127.0 + 120.0 * math.sin(0.5 * s * t + 0.29 * i + salt + 1.0),
                         127.0 + 120.0 * math.sin(0.3 * s * t + 0.41 * i + salt + 2.0))

    def render(self, frame, t, dt):
        self._wave(frame.buf, t, 0.0)

    def _desk(self, frame, lights, t, salt, dials):
        """A desk light: its own wave, mixed with a few of the scene's fans as the frame it is
        handed holds them (a theme's desk often reads its own fans: rig_ember's deck keys), its
        show time and the knobs."""
        self._wave(lights, t, salt)
        fans = frame.buf
        knobs = sum(dial.angle + dial.stir + dial.level for dial in dials)
        for i, (r, g, b) in enumerate(lights):
            f = fans[(37 * i + int(11 * salt)) % len(fans)]
            lights[i] = (0.5 * (r + f[0]), 0.5 * (g + f[1]) + (frame.show % 7.0), 0.5 * (b + f[2]) + 3.0 * knobs)

    def render_kb(self, frame, t, dt):
        self._desk(frame, frame.kb, t, 1.0, frame.dials)

    def render_mouse(self, frame, t, dt):
        self._desk(frame, frame.mouse, t, 2.0, frame.dials)

    def render_stand(self, frame, t, dt):
        self._desk(frame, frame.stand, t, 3.0, frame.dials)

    def render_pad(self, frame, t, dt):
        self._desk(frame, frame.pad, t, 4.0, frame.dials)

    def render_rings(self, frame, t, dt, dials):
        self._desk(frame, frame.rings, t, 5.0, dials)

    def render_deck(self, frame, t, dt):
        self._desk(frame, frame.deck_keys, t, 6.0, frame.dials)


@surface('switch', ('engine', 'linkmap', 'controls'),
         "a theme switch rolling out from the deck (engine.Switch: the fans from the rear to the front, "
         "each desk light in its turn, the keys through their painter), pressed again while it fades, "
         "and engine.crossfade, between two scenes made up here", weight=1.0)
def draw_switch(out, shard, frames):
    engine, = app('engine')
    segments = fan_segments()
    out.channel('crossfade')
    frame, old, new = engine.Frame(), MadeUp(1.0), MadeUp(2.0)
    for k in range(40):
        t = k * DT
        frame.clear()
        new.render(frame, t, DT)
        p = max(0.0, min(1.0, (k - 5) / 30.0))
        if k % 2:
            p = [max(0.0, min(1.0, p + 0.002 * i)) for i in range(len(frame.buf))]
        mine = engine.crossfade(frame, old, t, DT, p)
        out.lights(frame.buf, frame_label(k), segments)
        out.lights(mine, frame_label(k) + ', the old scene', segments)
    out.channel('switches')
    scenes = [MadeUp(1.0), MadeUp(2.0), MadeUp(3.0)]
    presses = {int(0.5 / DT): 1, int(1.0 / DT): 2, int(4.0 / DT): 0, int(4.3 / DT): 1, int(4.45 / DT): 2}
    scene, hooks, switch = scenes[0], engine.desk_hooks(scenes[0]), None
    frame, knobs, steps = engine.Frame(), Knobs(), Steps(DT, stalls=True)
    order = [(light, slot) for light, slot, _ in engine.DESK_LIGHTS]
    for k in range(max(1, frames // 2)):
        t, dt = steps.next(k)
        now = 100.0 + t
        if k in presses:
            switch = engine.Switch(scene, hooks, now, switch)
            scene = scenes[presses[k]]
            hooks = engine.desk_hooks(scene)
        frame.dials = knobs.step(k, dt)
        frame.clear()
        frame.show = SHOW + t
        scene.render(frame, t, dt)
        if switch is not None and switch.over(now):
            switch = None
        if switch is not None:
            switch.fans(frame, t, dt, now)
        for light, slot in order:
            args = (frame.dials,) if light == 'rings' else ()
            hooks[light](frame, t, dt, *args)
            if switch is not None:
                switch.light(frame, light, t, dt, now, *args)
        parts = [('fans', frame.buf)] + [(slot, getattr(frame, slot)) for _, slot in order]
        out.lights([c for _, lights in parts for c in lights], f'frame {k} (t {t:.3f} s)',
                   [(name, len(lights)) for name, lights in parts])


# -- the parent: two sides, compared --------------------------------------------------------

Unit = namedtuple('Unit', 'surface shard weight')
Tree = namedtuple('Tree', 'root label hash_seed')


def units(names):
    """Every (surface, shard) to run, the longest first."""
    out = []
    for name in names:
        made = SURFACES[name]
        out += [Unit(name, shard, made.weight / len(made.shards)) for shard in made.shards]
    return sorted(out, key=lambda unit: -unit.weight)


def _git(repo, *args, binary=False):
    done = subprocess.run(['git', '-C', str(repo), *args], capture_output=True)
    if done.returncode != 0:
        raise RuntimeError(f'git {" ".join(args)}: {done.stderr.decode(errors="replace").strip()}')
    return done.stdout if binary else done.stdout.decode(errors='replace').strip()


def git_tree(path):
    """The top of the git working tree at path, or None."""
    try:
        return Path(_git(path, 'rev-parse', '--show-toplevel')).resolve()
    except (RuntimeError, OSError):
        return None


def tree_root(path):
    """A folder to compare: one that holds the app's folder (ledlab/, or orchestratorgb/ in a
    tree that gave it the project's name), or that folder itself."""
    path = Path(path).resolve()
    if path.name in app_files.PACKAGES and not (path / path.name).is_dir():
        return path.parent if (path / '__init__.py').is_file() else path
    return path


def holds_app(root):
    """Whether the folder `root` holds the app's folder under one of its names."""
    return any((Path(root) / name).is_dir() for name in app_files.PACKAGES)


def export(repo, revision, into, workers=1):
    """The revision's ledlab/ put in a folder, by git archive, and compiled there once (a side
    writes no bytecode, into a tree it did not make least of all): (its root, its short name)."""
    import compileall
    short = _git(repo, 'rev-parse', '--short', f'{revision}^{{commit}}')
    listed = _git(repo, 'ls-tree', '--name-only', short).split()
    name = next((name for name in reversed(app_files.PACKAGES) if name in listed), app_files.PACKAGES[0])
    data = _git(repo, 'archive', '--format=tar', short, '--', name, binary=True)
    into.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(into, filter='data')
    compileall.compile_dir(into / name, quiet=1, workers=workers)
    return into, short


def prepare(folder, root):
    """A side's own folder: its home and state folders, with the fixed fan layout, the made-up
    PC's config and build (the side's own files, as a PC's are, in the words of the tree at
    `root`: made_up) and the memory table."""
    for sub in ('home', 'state/rgb', 'cache', 'config', 'data', 'runtime'):
        (folder / sub).mkdir(parents=True, exist_ok=True)
    (folder / 'state' / 'rgb' / 'fan-layout.json').write_text(json.dumps(FAN_LAYOUT, indent=1) + '\n')
    said, built = made_up(root)
    config = folder / 'state' / 'rgb' / 'config.json'
    config.write_text(json.dumps(said, indent=1) + '\n')
    config.chmod(0o600)
    if built is not None:
        (folder / 'state' / 'rgb' / 'build.json').write_text(json.dumps(built, indent=1) + '\n')
    (folder / 'dmi-table').write_text(DMI_TABLE)


def side_env(folder, run, hash_seed):
    keep = {k: v for k, v in os.environ.items() if k in ('PATH', 'LANG', 'LC_ALL', 'LC_CTYPE', 'SYSTEMROOT')}
    return {**keep, 'TZ': 'UTC0', 'HOME': str(folder / 'home'), 'XDG_STATE_HOME': str(folder / 'state'),
            'XDG_CACHE_HOME': str(folder / 'cache'), 'XDG_CONFIG_HOME': str(folder / 'config'),
            'XDG_DATA_HOME': str(folder / 'data'), 'XDG_RUNTIME_DIR': str(folder / 'runtime'),
            'LOCALAPPDATA': str(folder / 'data'), 'TMPDIR': str(folder), 'PYTHONHASHSEED': str(hash_seed),
            'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONIOENCODING': 'utf-8'}


class Stopped(Exception):
    """The run was stopped: no side starts any more. `code` is the exit code a signal asked for."""

    def __init__(self, code=130):
        super().__init__(f'the run was stopped ({code})')
        self.code = code


class Live:
    """The sides running now, so that a stop (Ctrl-C, SIGTERM) ends them and starts no more.

    A stop raises nothing where it lands: an exception raised by a signal handler in the middle
    of the thread pool's own locked steps left a lock held (the run never ended) or a second
    error (exit 1), found by tests/test_regress.py about once in ten runs. So stop() only
    marks the run stopped and kills the sides; the threads then end by themselves, and the
    main thread ends the run where nothing is half done (checkpoint())."""
    lock = threading.RLock()
    changed = threading.Condition(lock)     # a side started: what a test waits on
    processes = set()
    stopped = False
    code = None

    @classmethod
    def begin(cls):
        with cls.lock:
            cls.stopped, cls.code = False, None
            cls.processes = set()

    @classmethod
    def stop(cls, code=None):
        with cls.lock:
            cls.stopped = True
            if cls.code is None:
                cls.code = code
            for process in list(cls.processes):
                try:
                    process.kill()
                except OSError:
                    pass

    @classmethod
    def checkpoint(cls):
        """Where the main thread may end the run: raises Stopped once a stop came."""
        if cls.stopped:
            raise Stopped(cls.code or 130)


def spawn(tool, tree, unit, frames, run, side, legacy):
    folder = run / f'{unit.surface}-{unit.shard or "all"}-{side}'
    home = os.path.expanduser('~')
    argv = [sys.executable, '-P', '-c', BOOT, str(tool), str(tree.root), unit.surface, unit.shard, str(frames),
            str(folder), str(run), home, 'legacy' if legacy else '-']
    with Live.lock:
        if Live.stopped:
            raise Stopped(Live.code or 130)
        prepare(folder, tree.root)
        log = open(folder / 'log.txt', 'w+b')
        try:
            process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=log, cwd=folder,
                                       env=side_env(folder, run, tree.hash_seed))
        except BaseException:
            log.close()
            raise
        process.log = log
        Live.processes.add(process)
        Live.changed.notify_all()
    return process


def records(stream):
    while True:
        try:
            yield pickle.load(stream)
        except EOFError:
            return
        except Exception as error:          # a side that broke off in the middle of a record
            yield ('broken', repr(error))
            return


class Stream:
    """One side's records, read one ahead; a last record (done, failed, absent, the end) stays."""
    LAST = ('done', 'failed', 'absent', 'end', 'broken')

    def __init__(self, records):
        self._records, self.ahead = iter(records), None

    def peek(self):
        if self.ahead is None:
            self.ahead = next(self._records, ('end',))
        return self.ahead

    def take(self):
        record = self.peek()
        if record[0] not in self.LAST:
            self.ahead = None
        return record

    def skip_items(self):
        n = 0
        while self.peek()[0] == 'item':
            self.take()
            n += 1
        return n


def _floats(data):
    values = array('d')
    values.frombytes(data)
    return values


def same(a, b):
    """Two items alike: the same kind, shape and bytes, or the same numbers (a zero's sign aside,
    and a NaN the same as a NaN)."""
    if a[2:] == b[2:]:
        return True
    if a[2] == b[2] and a[2] in ('lights', 'numbers') and a[3] == b[3] and len(a[4]) == len(b[4]):
        return all(p == q or (p != p and q != q) for p, q in zip(_floats(a[4]), _floats(b[4])))
    return False


def _picture(kind, meta, data):
    """An item as a picture (PIL), or None when it is none."""
    from PIL import Image
    try:
        if kind == 'image':
            mode, width, height = meta
            return Image.frombytes(mode, (width, height), data)
        if kind == 'jpeg':
            with Image.open(io.BytesIO(data)) as img:
                return img.convert('RGB')
    except Exception:
        return None
    return None


def picture_said(old, new):
    """How two pictures differ, in words: how many pixels, by how much, and where."""
    from PIL import ImageChops
    if old.size != new.size:
        return f'{old.width}x{old.height} {old.mode}, now {new.width}x{new.height} {new.mode}'
    a, b = old.convert('RGB'), new.convert('RGB')
    r, g, bl = ImageChops.difference(a, b).split()
    most = ImageChops.lighter(ImageChops.lighter(r, g), bl)
    counts = most.histogram()
    changed = sum(counts[1:])
    if not changed:
        return f'the same pixels ({old.mode} to {new.mode})' if old.mode != new.mode else 'the same pixels'
    top = max(v for v in range(256) if counts[v])
    x0, y0, x1, y1 = most.getbbox()
    return f'{changed:,} of {a.width * a.height:,} pixels, by up to {top} of 255, within {x0},{y0} to {x1 - 1},{y1 - 1}'


def numbers_said(meta, a, b, kind):
    """How two runs of numbers differ: how many, by how much, and the first (for lights, which
    light of which part, and which of its red, green and blue)."""
    x, y = _floats(a), _floats(b)
    if len(x) != len(y):
        return f'{len(x)} numbers, now {len(y)}'
    off = [(i, p, q) for i, (p, q) in enumerate(zip(x, y)) if p != q and not (p != p and q != q)]
    if not off:
        return 'the same numbers'
    most = max((abs(p - q) if p == p and q == q else math.inf) for _, p, q in off)
    i, p, q = off[0]
    if kind == 'lights':
        light, where = i // 3, ''
        for name, count in meta:
            if light < count:
                where = f'{name} light {light}' if name else f'light {light}'
                break
            light -= count
        lights = len({j // 3 for j, _, _ in off})
        return (f'{lights:,} of {len(x) // 3:,} lights, by up to {most:.4g} (first {where}, '
                f'{("red", "green", "blue")[i % 3]} {p:.6g} -> {q:.6g})')
    return f'{len(off):,} of {len(x):,} numbers, by up to {most:.4g} (first number {i}: {p:.6g} -> {q:.6g})'


def _clip(text, at, width=70):
    start = max(0, at - width // 3)
    return ('...' if start else '') + text[start:start + width] + ('...' if start + width < len(text) else '')


def value_said(a, b):
    x, y = a.decode('utf-8', 'replace'), b.decode('utf-8', 'replace')
    at = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
    return f'was {_clip(x, at)} now {_clip(y, at)}'


def bytes_said(a, b):
    at = next((i for i, (p, q) in enumerate(zip(a, b)) if p != q), min(len(a), len(b)))
    count = sum(1 for p, q in zip(a, b) if p != q)
    first = f', first at byte {at} (0x{a[at]:02x} -> 0x{b[at]:02x})' if at < min(len(a), len(b)) else ''
    return f'{len(a):,} bytes, now {len(b):,}; {count:,} differ{first}'


def item_said(a, b):
    """Words for how item a became item b, and the two pictures to lay side by side (or None)."""
    _, label, kind, meta, data = a
    _, _, kind_b, meta_b, data_b = b
    if kind != kind_b:
        return f'a {kind} item, now a {kind_b} item', None
    if kind in ('lights', 'numbers'):
        if meta != meta_b:
            return f'its parts were {canon(meta)[:80]}, now {canon(meta_b)[:80]}', None
        return numbers_said(meta, data, data_b, kind), None
    if kind == 'value':
        return value_said(data, data_b), None
    if kind == 'parts':
        if [m[0] for m in meta] != [m[0] for m in meta_b]:
            return f'its parts were {[m[0] for m in meta]}, now {[m[0] for m in meta_b]}'[:200], None
        at_a = at_b = 0
        for (name, size, jpegs), (_, size_b, _) in zip(meta, meta_b):
            piece = data[at_a:at_a + max(size, 0)]
            piece_b = data_b[at_b:at_b + max(size_b, 0)]
            at_a, at_b = at_a + max(size, 0), at_b + max(size_b, 0)
            if size != size_b or piece != piece_b:
                if jpegs and size >= 0 and size_b >= 0:
                    words, pictures = item_said(('item', label, 'jpeg', None, piece), ('item', label, 'jpeg', None, piece_b))
                    return f'{name}: {words}', pictures
                if size < 0 or size_b < 0:
                    return f'{name}: {"none" if size < 0 else "some"}, now {"none" if size_b < 0 else "some"}', None
                return f'{name}: {bytes_said(piece, piece_b)}', None
        return 'the same parts', None
    old, new = _picture(kind, meta, data), _picture(kind, meta_b, data_b)
    if old is not None and new is not None:
        words = picture_said(old, new)
        if kind == 'jpeg':
            words += f' (JPEG {len(data):,} bytes, now {len(data_b):,})'
        return words, (old, new) if old.size == new.size else None
    if kind == 'image' and meta != meta_b:
        return f'{meta[1]}x{meta[2]} {meta[0]}, now {meta_b[1]}x{meta_b[2]} {meta_b[0]}', None
    return bytes_said(data, data_b), None


def _enlarged(img, k):
    from PIL import Image
    if k == 1:
        return img
    return img.transform((img.width * k, img.height * k), Image.AFFINE, (1 / k, 0, 0, 0, 1 / k, 0), Image.NEAREST)


def side_by_side(old, new, path):
    """The old picture, the new one and where they differ (every difference lit up), in a row."""
    from PIL import Image, ImageChops, ImageDraw
    k = max(1, 320 // max(1, old.height))
    a, b = _enlarged(old.convert('RGB'), k), _enlarged(new.convert('RGB'), k)
    diff = ImageChops.difference(a, b).point(lambda v: 0 if v == 0 else min(255, 96 + 4 * v))
    gap, top = 12, 18
    sheet = Image.new('RGB', (3 * a.width + 2 * gap, a.height + top), (32, 32, 36))
    draw = ImageDraw.Draw(sheet)
    for n, (img, word) in enumerate(((a, 'old'), (b, 'new'), (diff, 'where they differ'))):
        sheet.paste(img, (n * (a.width + gap), top))
        draw.text((n * (a.width + gap) + 2, 3), word, fill=(230, 230, 230))
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)
    return path


BROKE = ('failed', 'broken', 'end')      # a side that cannot go on: the comparing stops there


def compare_channel(a, b, name, keep=None):
    """One channel of both sides, item by item. keep(name, index, label, old, new): handed the
    first difference's two pictures."""
    items = differ = 0
    first = longer = None
    while True:
        ra, rb = a.peek(), b.peek()
        if ra[0] == 'item' and rb[0] == 'item':
            a.take()
            b.take()
            if not same(ra, rb):
                differ += 1
                if first is None:
                    words, pictures = item_said(ra, rb)
                    first = {'index': items, 'label': rb[1], 'said': words}
                    if pictures is not None and keep is not None:
                        first['picture'] = keep(name, items, rb[1], *pictures)
            items += 1
            continue
        if ra[0] in BROKE or rb[0] in BROKE:
            break
        if ra[0] == 'item':
            longer = ('old', a.skip_items())
        elif rb[0] == 'item':
            longer = ('new', b.skip_items())
        break
    return {'name': name, 'items': items, 'differ': differ, 'first': first, 'longer': longer, 'only': None}


def side_state(record):
    """What a side's record says of it at the end of the comparing. A side still drawing then
    (the comparing stopped at the other side's failure, or at an absent one) drew well so far."""
    kind = record[0]
    if kind in ('channel', 'item', 'plan'):
        return {'state': 'ran', 'why': None}
    if kind == 'done':
        info = record[1]
        return {'state': 'failed' if info.get('refused') else 'ran', 'seconds': info.get('seconds'),
                'refused': info.get('refused', []), 'why': None}
    if kind == 'failed':
        where, text, refused = record[1], record[2], record[3] if len(record) > 3 else []
        return {'state': 'failed', 'where': where, 'why': text, 'refused': refused}
    if kind == 'absent':
        return {'state': 'absent', 'why': record[1], 'lacks': len(record) > 2}
    return {'state': 'died', 'why': record[1] if len(record) > 1 else 'it stopped without a word'}


def compare(old, new, on_channel=None, keep=None, on_plan=None):
    """Both sides' records, channel by channel (each side names its channels in order, so a
    channel only one side has is found as the two are read together). on_plan(old, new) is
    handed the two lists of channels when the sides say them first."""
    a, b = Stream(old), Stream(new)
    for stream in (a, b):
        if stream.peek()[0] == 'begin':
            stream.take()
    if a.peek()[0] == 'plan' and b.peek()[0] == 'plan':
        plans = a.take()[1], b.take()[1]
        if on_plan is not None:
            on_plan(*plans)
    channels = []
    if a.peek()[0] != 'absent' and b.peek()[0] != 'absent':
        while True:
            ra, rb = a.peek(), b.peek()
            ca = ra[1] if ra[0] == 'channel' else None
            cb = rb[1] if rb[0] == 'channel' else None
            if ca is None and cb is None or ra[0] in BROKE or rb[0] in BROKE:
                break
            if ca == cb:
                a.take()
                b.take()
                done = compare_channel(a, b, ca, keep)
            elif cb is None or (ca is not None and ca < cb):
                a.take()
                done = {'name': ca, 'items': a.skip_items(), 'differ': 0, 'first': None, 'longer': None, 'only': 'old'}
            else:
                b.take()
                done = {'name': cb, 'items': b.skip_items(), 'differ': 0, 'first': None, 'longer': None, 'only': 'new'}
            channels.append(done)
            if on_channel is not None:
                on_channel(done)
    return {'old': side_state(a.peek()), 'new': side_state(b.peek()), 'channels': channels}


def channel_differs(channel):
    return bool(channel['differ'] or channel['longer'] or channel['only'])


def run_unit(tool, unit, old, new, frames, run, legacy=False, on_channel=None, keep=None, on_plan=None):
    """One surface's shard on both sides at once, compared as they draw."""
    started = time.monotonic()
    processes = []
    timer = threading.Timer(UNIT_TIMEOUT, lambda: [p.kill() for p in processes])
    timer.daemon = True
    try:
        for tree, side in ((old, 'old'), (new, 'new')):
            processes.append(spawn(tool, tree, unit, frames, run, side, legacy))
        timer.start()
        result = compare(records(processes[0].stdout), records(processes[1].stdout), on_channel, keep, on_plan)
    finally:
        timer.cancel()
        for process in processes:
            if process.poll() is None:
                process.kill()
            process.wait()
            process.stdout.close()
            with Live.lock:
                Live.processes.discard(process)
        if len(processes) < 2:
            for process in processes:
                process.log.close()
    for side, process in zip(('old', 'new'), processes):
        process.log.seek(0)
        result[side]['log'] = process.log.read().decode('utf-8', 'replace')[-KEEP_LOG:]
        process.log.close()
        if result[side]['state'] == 'died':
            result[side]['why'] = f'it stopped (exit code {process.returncode}) without saying why'
    result.update(surface=unit.surface, shard=unit.shard, seconds=time.monotonic() - started)
    return result


def verdict(name, results, expected):
    """One surface's word: (kind, lines). kind: 'same', 'differs', 'expected', 'expected-same',
    'only-new', 'only-old', 'neither', 'failed'. 'neither': both trees have every module the
    surface asks for and both lack the thing it draws (its `there`): nothing to compare, and
    no fault. A module neither side has is one: the surface could never be drawn."""
    lines, failed = [], []
    states = {side: [r[side]['state'] for r in results] for side in ('old', 'new')}
    if all(s == 'absent' for s in states['old'] + states['new']):
        if all(r[side].get('lacks') for r in results for side in ('old', 'new')):
            return 'neither', [f'on neither side: each {results[0]["new"]["why"]}']
        return 'failed', ['neither side has it']
    if all(s == 'absent' for s in states['old']) and all(s == 'ran' for s in states['new']):
        return 'only-new', [f'new: the old side {results[0]["old"]["why"]}']
    if all(s == 'absent' for s in states['new']) and all(s == 'ran' for s in states['old']):
        return 'only-old', [f'gone: the new side {results[0]["new"]["why"]}']
    differs = False
    for result in results:
        shard = f'[{result["shard"]}] ' if result.get('shard') else ''
        for side in ('new', 'old'):
            state = result[side]
            if state['state'] in ('failed', 'died', 'absent'):
                why = state.get('why') or ''
                if state.get('refused'):
                    why = 'it reached for what a surface may not: ' + '; '.join(state['refused'][:3])
                where = state.get('where')
                at = f' at {where[0]!r}, item {where[1]}' if where and where[0] else ''
                last = why.strip().splitlines()[-1] if why.strip() else ''
                failed.append(f'{shard}the {side} side could not draw it{at}: {last}')
        for channel in result['channels']:
            if not channel_differs(channel):
                continue
            differs = True
            if channel['only']:
                lines.append(f'{shard}{channel["name"]}: only the {channel["only"]} side has it ({channel["items"]:,} items)')
                continue
            words = []
            if channel['first']:
                first = channel['first']
                words.append(f'{first["label"]}: {first["said"]}')
                words.append(f'{channel["differ"]:,} of {channel["items"]:,} differ')
                if first.get('picture'):
                    words.append(f'side by side: {first["picture"]}')
            if channel['longer']:
                side, extra = channel['longer']
                words.append(f'the {side} side has {extra:,} more')
            lines.append(f'{shard}{channel["name"]}: ' + '; '.join(words))
    if failed:
        return 'failed', failed + lines
    if differs:
        return ('expected' if name in expected else 'differs'), lines
    count = sum(len(r['channels']) for r in results)
    items = sum(c['items'] for r in results for c in r['channels'])
    word = f'{count} channel{"s" if count != 1 else ""}, {items:,} items'
    if name in expected:
        return 'expected-same', [f'{word}: the same, though it was expected to differ (the change did nothing here)']
    return 'same', [word]


SAID = {'same': 'identical', 'differs': 'DIFFERS', 'expected': 'differs (expected)',
        'expected-same': 'identical (expected to differ)', 'only-new': 'new', 'only-old': 'GONE',
        'neither': 'on neither side', 'failed': 'FAILED'}
ONE_SIDED = ('only-new', 'only-old', 'neither')     # the kinds in which nothing was compared


def no_stamp(args, only, working, stamp, old_sha, base, old_label, new_root):
    """Why no stamp is written, or None to write one: only for a whole run of the working tree
    against its own HEAD, the commit it stood on when the run began."""
    if args.no_stamp:
        return '--no-stamp'
    if only:
        return 'only some surfaces were compared'
    if not working:
        return f'{new_root} is not a git working tree'
    if stamp is None:
        return 'tools/verify/stamp.py is not there'
    if old_sha is None:
        return f'the old side is a folder ({old_label}), not HEAD'
    if old_sha != base:
        return f'the old side is {old_label}, not HEAD'
    return None


def passed(kinds, expected):
    """Whether a run passes: nothing differs that was not expected, every surface the working
    tree no longer has is expected to be gone, nothing failed to be compared, and at least one
    surface was drawn on both sides."""
    if not any(kind not in ONE_SIDED for kind in kinds.values()):
        return False
    return not any(kind in ('differs', 'failed') or (kind == 'only-old' and name not in expected)
                   for name, kind in kinds.items())


def summary(kinds, names, frames, only, old_label='HEAD'):
    """One plain line for the stamp and the end of the report, saying what the old side was."""
    def of(*wanted):
        return [name for name in names if kinds[name] in wanted]
    same = len(of('same', 'expected-same'))
    parts = [f'against {old_label}: {same} surface{"" if same == 1 else "s"} identical']
    if of('expected'):
        parts.append(f'{len(of("expected"))} {"differs" if len(of("expected")) == 1 else "differ"} as expected '
                     f'({", ".join(of("expected"))})')
    if of('differs'):
        parts.append(f'{len(of("differs"))} {"differs" if len(of("differs")) == 1 else "differ"} unexpectedly '
                     f'({", ".join(of("differs"))})')
    if of('failed'):
        parts.append(f'{len(of("failed"))} could not be compared ({", ".join(of("failed"))})')
    if of('only-new'):
        parts.append(f'{len(of("only-new"))} new in the working tree ({", ".join(of("only-new"))})')
    if of('only-old'):
        parts.append(f'{len(of("only-old"))} gone from the working tree ({", ".join(of("only-old"))})')
    if of('neither'):
        parts.append(f'{len(of("neither"))} on neither side ({", ".join(of("neither"))})')
    if not any(kinds[name] not in ONE_SIDED for name in names):
        parts.append('nothing compared on both sides')
    if of('expected-same'):
        parts.append(f'expected but identical: {", ".join(of("expected-same"))}')
    if frames != FRAMES:
        parts.append(f'{frames} frames')
    if only:
        parts.append('only ' + ', '.join(names))
    return ', '.join(parts)


def _stamp_module(root):
    for folder in (Path(__file__).resolve().parent, Path(root) / 'tools' / 'verify'):
        path = folder / 'stamp.py'
        if path.is_file():
            spec = importlib.util.spec_from_file_location('verify_stamp', path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
    return None


def _judge(root):
    """'HEAD' when this file is HEAD's own tools/verify/regress.py, else 'tree'."""
    try:
        theirs = _git(root, 'show', 'HEAD:tools/verify/regress.py', binary=True)
        return 'HEAD' if theirs == Path(__file__).read_bytes() else 'tree'
    except (RuntimeError, OSError):
        return 'tree'


def parse(argv):
    import argparse
    parser = argparse.ArgumentParser(prog='regress.py', description=__doc__.split('\n\n')[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--old', default='HEAD', help='a revision (default HEAD) or a folder holding ledlab/')
    parser.add_argument('--new', default=None, help='a folder holding ledlab/ (default: the checkout)')
    parser.add_argument('--expect', default='', help='the surfaces allowed to differ, by name, comma separated')
    parser.add_argument('--only', default='', help='compare only these surfaces (no stamp is written)')
    parser.add_argument('--frames', type=int, default=FRAMES, help=f'light frames a surface draws (default {FRAMES})')
    parser.add_argument('--out', default=None, help='a folder for side-by-side pictures of the first difference')
    parser.add_argument('--jobs', type=int, default=max(2, (os.cpu_count() or 4) // 2),
                        help='Pythons at once, two a surface (default: half the processors)')
    parser.add_argument('--hash-seeds', default='0,0', help='PYTHONHASHSEED of the old and the new side (default 0,0): '
                        'two different ones find what depends on the order of a set')
    parser.add_argument('--no-stamp', action='store_true', help='write no stamp')
    parser.add_argument('--list', action='store_true', help='say what each surface draws, and stop')
    return parser.parse_args(argv)


def _names(text):
    return [part.strip() for part in text.split(',') if part.strip()]


def run_folder():
    """The run's temporary folder: under TMPDIR when it is set, else in /dev/shm where there is
    one (a /tmp can keep little), else the system's."""
    where = None
    if not os.environ.get('TMPDIR') and os.path.isdir('/dev/shm') and os.access('/dev/shm', os.W_OK):
        where = '/dev/shm'
    return Path(tempfile.mkdtemp(prefix='regress-', dir=where))


def main(argv=None, say=print):
    args = parse(sys.argv[1:] if argv is None else argv)
    if args.list:
        for name, made in SURFACES.items():
            shards = f' (in {len(made.shards)} parts: {", ".join(made.shards)})' if len(made.shards) > 1 else ''
            since = f'. A tree can be compared here from {made.since} on' if made.since else ''
            say(f'{name:15s} {made.what}{shards}{since}')
        return 0
    expected, only = _names(args.expect), _names(args.only)
    unknown = [name for name in expected + only if name not in SURFACES]
    if unknown:
        say(f'regress: no surface is called {", ".join(unknown)} (--list names them)')
        return 2
    if args.frames < 1:
        say('regress: --frames is at least 1')
        return 2
    try:
        seeds = [int(part) for part in args.hash_seeds.split(',')]
        assert len(seeds) == 2
    except (ValueError, AssertionError):
        say('regress: --hash-seeds is two whole numbers, as 0,1')
        return 2
    started = time.monotonic()
    here = Path(__file__).resolve()
    new_root = tree_root(args.new) if args.new else (git_tree(Path.cwd()) or here.parents[2])
    if not holds_app(new_root):
        say(f'regress: {new_root} holds no ledlab folder')
        return 2
    old_folder = Path(args.old).is_dir()
    if old_folder and not holds_app(tree_root(args.old)):
        say(f'regress: {tree_root(args.old)} holds no ledlab folder')
        return 2
    working = git_tree(new_root) == new_root
    stamp = _stamp_module(new_root) if working and not args.no_stamp and not only else None
    view = stamp.begin(new_root) if stamp is not None else None      # before anything is read
    names = only or list(SURFACES)
    Live.begin()
    run = run_folder()
    old_sha = None
    try:
        if old_folder:
            old = Tree(tree_root(args.old), str(tree_root(args.old)), seeds[0])
        else:
            repo = new_root if working else (git_tree(Path.cwd()) or git_tree(here.parent))
            if repo is None:
                say(f'regress: {args.old} is no folder, and there is no git repository to find it in')
                return 2
            try:
                old_sha = _git(repo, 'rev-parse', f'{args.old}^{{commit}}')
                root, short = export(repo, old_sha, run / 'old', workers=max(1, args.jobs))
            except RuntimeError as error:
                Live.checkpoint()
                say(f'regress: {args.old} could not be taken out of {repo}: {error}')
                return 2
            except Exception:               # Ctrl-C reaches the export's own workers too: a stop, not an error
                Live.checkpoint()
                raise
            old = Tree(root, f'{args.old} ({short})' if args.old != short else short, seeds[0])
        Live.checkpoint()
        new = Tree(new_root, f'the working tree ({new_root})' if working else str(new_root), seeds[1])
        jobs = max(1, args.jobs // 2)
        say(f'regress: {old.label} against {new.label}: {len(names)} surface{"" if len(names) == 1 else "s"}, '
            f'{args.frames} frames, {2 * jobs} Pythons at once')
        pictures = Path(args.out).resolve() if args.out else None

        def keep(surface_name):
            if pictures is None:
                return None

            def kept(channel, index, label, old_img, new_img):
                stem = re.sub(r'[^A-Za-z0-9_.-]+', '-', f'{surface_name}-{channel}-{index}').strip('-')
                return str(side_by_side(old_img, new_img, pictures / f'{stem}.png'))
            return kept

        results = {}
        Live.checkpoint()
        pool = ThreadPoolExecutor(max_workers=jobs)
        try:
            futures = [(unit, pool.submit(run_unit, here, unit, old, new, args.frames, run, False, None,
                                          keep(unit.surface))) for unit in units(names)]
            for unit, future in futures:
                try:
                    result = future.result()
                except Stopped:
                    continue                # stopped: what is left of the run does not count
                except Exception:
                    why = traceback.format_exc()[-KEEP_LOG:]
                    result = {'surface': unit.surface, 'shard': unit.shard, 'seconds': 0.0, 'channels': [],
                              'old': {'state': 'ran', 'why': None}, 'new': {'state': 'failed', 'why': why}}
                results.setdefault(unit.surface, []).append(result)
        except BaseException:               # an exception of the caller's: no side starts, the running ones end
            Live.stop()
            pool.shutdown(wait=False, cancel_futures=True)
            raise
        finally:
            pool.shutdown(wait=True)        # every thread done before the folder goes
        Live.checkpoint()
        kinds, width = {}, max(len(name) for name in names)
        for name in names:
            done = sorted(results[name], key=lambda r: r['shard'])
            kinds[name], lines = verdict(name, done, expected)
            seconds = max(r['seconds'] for r in done)
            first, *rest = lines or ['']
            say(f'  {name:{width}s}  {SAID[kinds[name]]:30s} {first}  [{seconds:.1f} s]')
            for line in rest[:12]:
                say(f'  {"":{width}s}  {"":30s} {line}')
            if len(rest) > 12:
                say(f'  {"":{width}s}  {"":30s} ... and {len(rest) - 12} more')
            if kinds[name] == 'failed':
                for r in done:
                    for side in ('new', 'old'):
                        log = r[side].get('log', '').strip()
                        if r[side]['state'] in ('failed', 'died') and (r[side].get('why') or log):
                            text = (r[side].get('why') or '') + ('\n' + log if log else '')
                            for row in text.strip().splitlines()[-8:]:
                                say(f'      {side}| {row}')
        ok = passed(kinds, expected)
        line = summary(kinds, names, args.frames, only, 'a folder' if old_folder else old.label)
        say(f'regress: {"passed" if ok else "FAILED"}: {line}; {time.monotonic() - started:.1f} s')
    except Stopped as stop:
        say('regress: stopped')
        return stop.code
    except KeyboardInterrupt:
        Live.stop(130)
        say('regress: stopped')
        return 130
    finally:
        shutil.rmtree(run, ignore_errors=True)
    why = no_stamp(args, only, working, stamp, old_sha, view['base'] if view else None, old.label, new_root)
    if why is None:
        path = stamp.record(new_root, 'regress', ok, line, view=view, judge=_judge(new_root))
        say(f'regress: stamped {path}')
    else:
        say(f'regress: no stamp written ({why})')
    return 0 if ok else 1


def stop_on_signals():
    """Ctrl-C and SIGTERM stop the run (Live): every side ends, no more start, and the run ends
    with 128 + the signal's number once its threads are done, taking its folder with it.
    Nothing is raised where the signal lands. For a command's own process, never for a caller
    of main()."""
    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, lambda number, frame: Live.stop(128 + number))


if __name__ == '__main__':
    stop_on_signals()
    sys.exit(main())
