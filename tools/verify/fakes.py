#!/usr/bin/env python3
"""The whole app on fake devices, for the end-to-end check (tools/verify/e2e.py).

Two commands, each a process of its own that e2e.py starts and stops:

    python3 tools/verify/fakes.py app --dir SANDBOX --tree TREE --ports api=P,control=P [--pc NAME]
    python3 tools/verify/fakes.py viewer --dir SANDBOX --tree TREE --port P --api-url http://127.0.0.1:P

`app` runs the app itself, ledlab/app.py's main() from TREE: the real API, the
engine, the case strip's and the RAM's workers, the keeper of the fans' hub, the
hwmon poll and the beat. Every device under them is a fake
that records what it is sent: the deck (its pictures, key colours, rings and
screen; it presses its keys and turns its dials as the real deck reports them),
the keyboard (each colour frame put back together from its packets as the
keyboard takes them, and counted by its size and by the bytes that say it is
colours), the headset stand, the board's light chip (the strip and the board's
three sections), the RAM, the mouse pad and the mouse (each a made-up node on a
made-up PC, MadeUpPad and MadeUpMouse), and the fans' hub: a made-up hub of the part
`twelve-fans` behind the hub file's own way to one (FansHub), twelve fans and the power
supply it is built into. What that hub is told is recorded: each colour frame as the
light `hub`, a Time Warp write once applied as `door`, each fan's speed as its duty,
and whether the app drives it (`integrated`). An older tree handed the
fans, the mouse or the mouse pad to a second program on the PC; nothing here stands
that program up, and such a tree is refused in words (patch_app), with the commit
from which on a tree can be run. The launchers, the screen saver, the monitor's power
switch and the number pad's typist are fakes too: a launcher only records its
command, the screen saver only takes and drops its lock in the sandbox, the
monitor's switch only keeps its power mode; each takes only the desktop's own
commands, written out whole here (never taken from the app, so a typo there is
not what is expected here), and refuses any other as the desktop would. The
typist and the graphics cards' fans' helper are sockets in the sandbox that
record what they are handed. The screen saver's rest for the monitor comes after
REST_S, not 30 minutes. Nothing is paired, so the beat has nobody to call. A
control door (`control`) lets e2e.py press the fake deck, wait for what the
fakes receive, and read it.

The PC that is made up is `first`, with every part SAMPLE_CONFIG names and every drawing
SAMPLE_BUILD names, unless `--pc` names another (PCS): `hubs` is a PC whose config names
only the part `icue-link-hub`, a PC with an iCUE LINK hub that no hub service holds, which
the app drives itself (ledlab/linkhub.py, ledlab/keeper.py); `hubs-keyboard` has the
keyboard as well; `hubs-fans` is the first of them with a hub of fans alone, no liquid
cooler; and `plug` is a PC with no hub at all, whose config names only the part
`it8297-fans`: three fans chained on the second plug of the board's light chip
(PLUG_CHAIN), lit by the app's keeper through the chip's one worker, its fake chip
(FakeIT8297) recording what that plug is sent as the light `plug-fans`.
A PC's build.json (BUILDS) is written by e2e.py before the app and the viewer start,
since a program reads its build once, as it starts; its config.json is written here.
On each of them a made-up hub stands behind the hub file's own way to one
(OwnHub): it answers as a real hub was heard to, keeps what it is told, and
records each colour frame as the light `own-hub`. Such a PC is given a map of
that hub's devices (OWN_MAP), as a person would have made one; the PC `plug` a map of its
plug's fans (PLUG_MAP). What is ready,
what is put back between features and what is calibrated go by the PC's parts.

`viewer` runs the real case viewer (ledlab/fan_map.py) from TREE, told the
sandbox app's address with --api-url, its files in the sandbox's state folder.

Never the real PC. Before anything of the app is imported, each process installs
the guard (install_guard), which ends the process at once, saying why, on opening
a device node, on starting any program at all (systemd-run, systemctl, ptyxis,
xdg-open, ddcutil, gdbus, the typist, ...), on connecting anywhere but the
sandbox's own ports on this machine (never the live app 27600, the viewer 27602,
the hub service 27003 and 6743, the Time Warp door 27004 or the beat 27610), on
the number pad's real door, and on writing anywhere outside the sandbox folder.
It ends the process (os._exit) rather than raising, so no `except` in the app can
swallow a trip. It is installed always: the suite's own guard (`--guard sandbox`)
can be added on top of it, never in its place."""
import argparse
import builtins
from collections import deque
import colorsys
import importlib
import importlib.util
import io
import ipaddress
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import threading
import time
import traceback

# Where a file of the app is in a tree laid out either way (layout.py beside this file).
_SPEC = importlib.util.spec_from_file_location('verify_layout', Path(__file__).resolve().with_name('layout.py'))
app_files = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(app_files)
TREE = None             # the tree the app or the viewer runs from (run_app, run_viewer)


def mod(name, tree=None):
    """The tree's own module `name`, named as it was before the app's code had folders
    ('engine', 'linkhub', 'screensaver.control'): app_files.module says where it is now."""
    tree = tree or TREE
    return importlib.import_module(app_files.module(tree, name) or f'{app_files.package(tree) or "ledlab"}.{name}')

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[1]

# -- the guard -------------------------------------------------------------------

GUARD_EXIT = 86
LIVE_PORTS = {27600: 'the live app', 27602: 'the live viewer', 27003: "the hub service's REST",
              6743: "the hub service's light socket", 27004: 'the Time Warp door', 27610: 'the beat'}
TYPIST_DOOR = '/run/rgb-numpad.sock'                    # numpad.SOCKET: the real typist
DEVICE_OK = frozenset({'/dev/null', '/dev/zero', '/dev/full', '/dev/random', '/dev/urandom'})
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC


class GuardTripped(BaseException):
    """What the guard raises in its 'raise' mode (tests): not an Exception, so an
    `except Exception` in the code under it does not swallow it."""


class Guard:
    """The checks themselves; install_guard() hangs them on the system calls."""

    def __init__(self, sandbox, ports, mode='exit', log=None):
        self.sandbox = os.path.realpath(sandbox)
        self.ports = frozenset(int(p) for p in ports)
        self.mode = mode
        self.log = log
        self.tripped = []
        import pwd                                          # Linux's; imported here so this file loads anywhere
        home = pwd.getpwuid(os.getuid()).pw_dir            # the real one, whatever HOME says
        self.live = tuple(os.path.realpath(os.path.join(home, p)) for p in (
            '.local/state/rgb', '.local/state/rgb-psu', '.config/rgb', '.cache/rgb'))
        self._open, self._os_open = builtins.open, os.open  # the guard's own, for its log

    # -- a trip ---------------------------------------------------------------
    def trip(self, what):
        self.tripped.append(what)
        line = f'GUARD: {what}: the sandbox stops here (tools/verify/fakes.py)'
        try:                    # where it came from, without reading any source file (open may be anybody's)
            frames = traceback.StackSummary.extract(traceback.walk_stack(sys._getframe(1)), limit=14, lookup_lines=False)
            stack = ''.join(f'  {f.filename}:{f.lineno} in {f.name}\n' for f in reversed(frames))
        except BaseException:
            stack = ''
        if self.log:
            try:
                fd = self._os_open(self.log, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
                try:
                    os.write(fd, (json.dumps({'what': what, 'when': time.time(), 'stack': stack}) + '\n').encode())
                finally:
                    os.close(fd)
            except OSError:
                pass
        try:
            sys.stderr.write(line + '\n' + stack)
            sys.stderr.flush()
        except Exception:
            pass
        if self.mode == 'exit':
            os._exit(GUARD_EXIT)
        raise GuardTripped(what)

    # -- files ----------------------------------------------------------------
    def _inside(self, path):
        return path == self.sandbox or path.startswith(self.sandbox + os.sep)

    def path(self, file, writing, doing='opening', dir_fd=None):
        """Trip on a device node, on the live app's own files, and on writing
        outside the sandbox. An open file number is let through (its file was
        checked when it was opened)."""
        if isinstance(file, int):
            return
        try:
            name = os.fsdecode(os.fspath(file))
        except TypeError:
            return
        if dir_fd is not None and not os.path.isabs(name):
            try:
                name = os.path.join(os.readlink(f'/proc/self/fd/{dir_fd}'), name)
            except OSError:
                pass
        plain = os.path.abspath(name)
        real = os.path.realpath(name)
        for seen in (plain, real):
            if seen.startswith('/dev/') and seen not in DEVICE_OK and not seen.startswith('/dev/shm/'):
                self.trip(f'{doing} the device node {seen}')
        for seen in (plain, real):
            for live in self.live:
                if seen == live or seen.startswith(live + os.sep):
                    self.trip(f"{doing} {seen}, the live app's own files")
        if writing and real not in DEVICE_OK and not self._inside(real):
            self.trip(f'{doing} {real} for writing, outside the sandbox folder {self.sandbox}')

    # -- network ----------------------------------------------------------------
    def address(self, family, address, doing):
        if family == socket.AF_UNIX:
            if isinstance(address, (bytes, bytearray)):
                address = bytes(address).decode('utf-8', 'surrogateescape')
            if not address or address[0] == '\0':
                self.trip(f'{doing} an abstract socket {address!r}')
            real = os.path.realpath(address)
            if real == TYPIST_DOOR or os.path.abspath(address) == TYPIST_DOOR:
                self.trip(f"{doing} the number pad's typist ({TYPIST_DOOR})")
            if not self._inside(real):
                self.trip(f'{doing} the socket {real}, outside the sandbox folder')
            return
        if family in (socket.AF_INET, socket.AF_INET6):
            host, port = address[0], int(address[1])
            try:
                local = ipaddress.ip_address(host.split('%')[0]).is_loopback
            except ValueError:
                local = host == 'localhost'
            if not local:
                self.trip(f'{doing} {host}:{port}, off this machine')
            if port in LIVE_PORTS:
                self.trip(f'{doing} port {port} ({LIVE_PORTS[port]})')
            if port not in self.ports and not (doing == 'listening on' and port == 0):
                self.trip(f"{doing} port {port}, not one of the sandbox's ({', '.join(map(str, sorted(self.ports)))})")
            return
        self.trip(f'{doing} an address of family {family} ({address!r})')

    def lookup(self, host):
        if host is None:
            return
        if isinstance(host, bytes):
            host = host.decode('ascii', 'replace')
        try:
            if ipaddress.ip_address(host.split('%')[0]).is_loopback:
                return
        except ValueError:
            if host == 'localhost':
                return
        self.trip(f'looking up {host}, off this machine')

    # -- programs -----------------------------------------------------------------
    def program(self, args, how):
        if isinstance(args, (str, bytes, os.PathLike)):
            shown = os.fsdecode(args)
            name = shown.split()[0] if shown.split() else shown
        else:
            parts = [os.fsdecode(a) if isinstance(a, (str, bytes, os.PathLike)) else str(a) for a in args]
            shown, name = ' '.join(parts), (parts[0] if parts else '')
        self.trip(f'starting {os.path.basename(name) or name!r} ({how}: {shown[:160]})')


def install_guard(sandbox, ports, mode='exit', log=None):
    """Hang the guard on open, os.open, the file system calls that write, sockets,
    name lookups and every way to start a program. Returns the Guard."""
    guard = Guard(sandbox, ports, mode, log)
    real_open = builtins.open

    def guarded_open(file, mode='r', *args, **kwargs):
        guard.path(file, any(c in mode for c in 'wax+'))
        return real_open(file, mode, *args, **kwargs)

    builtins.open = guarded_open
    io.open = guarded_open
    real_os_open = os.open

    def guarded_os_open(path, flags, mode=0o777, *, dir_fd=None):
        guard.path(path, bool(flags & _WRITE_FLAGS), dir_fd=dir_fd)
        return real_os_open(path, flags, mode, dir_fd=dir_fd)

    os.open = guarded_os_open
    for name in ('remove', 'unlink', 'rmdir', 'mkdir', 'mkfifo', 'mknod', 'truncate', 'chmod', 'chown'):
        _wrap_path_call(guard, name)
    for name in ('rename', 'replace', 'symlink', 'link'):
        _wrap_two_paths(guard, name)
    real_connect, real_connect_ex = socket.socket.connect, socket.socket.connect_ex
    real_bind, real_sendto, real_sendmsg = socket.socket.bind, socket.socket.sendto, socket.socket.sendmsg

    def connect(sock, address):
        guard.address(sock.family, address, 'connecting to')
        return real_connect(sock, address)

    def connect_ex(sock, address):
        guard.address(sock.family, address, 'connecting to')
        return real_connect_ex(sock, address)

    def bind(sock, address):
        guard.address(sock.family, address, 'listening on')
        return real_bind(sock, address)

    def sendto(sock, data, *rest):
        guard.address(sock.family, rest[-1], 'sending to')
        return real_sendto(sock, data, *rest)

    def sendmsg(sock, buffers, *rest):
        if len(rest) >= 3 and rest[2] is not None:
            guard.address(sock.family, rest[2], 'sending to')
        return real_sendmsg(sock, buffers, *rest)

    socket.socket.connect, socket.socket.connect_ex = connect, connect_ex
    socket.socket.bind, socket.socket.sendto, socket.socket.sendmsg = bind, sendto, sendmsg
    real_getaddrinfo = socket.getaddrinfo

    def getaddrinfo(host, *args, **kwargs):
        guard.lookup(host)
        return real_getaddrinfo(host, *args, **kwargs)

    socket.getaddrinfo = getaddrinfo

    def popen_init(self, args, *rest, **kwargs):
        guard.program(args, 'subprocess')

    subprocess.Popen.__init__ = popen_init
    for name in ('system', 'popen'):
        if hasattr(os, name):
            setattr(os, name, lambda command, *a, _how=name, **k: guard.program(command, 'os.' + _how))
    for name in ('posix_spawn', 'posix_spawnp', 'execv', 'execve', 'execvp', 'execvpe', 'execl', 'execle',
                 'execlp', 'execlpe', 'spawnv', 'spawnve', 'spawnvp', 'spawnvpe', 'spawnl', 'spawnle',
                 'spawnlp', 'spawnlpe'):
        if hasattr(os, name):
            setattr(os, name, lambda *a, _how=name, **k: guard.program(
                a[1] if _how.startswith(('spawn',)) and len(a) > 1 else (a[0] if a else '?'), 'os.' + _how))
    for name in ('fork', 'forkpty'):
        if hasattr(os, name):
            setattr(os, name, lambda *a, _how=name, **k: guard.program(['(a copy of this process)'], 'os.' + _how))
    return guard


def _wrap_path_call(guard, name):
    real = getattr(os, name, None)
    if real is None:
        return

    def call(path, *args, **kwargs):
        guard.path(path, True, doing=f'os.{name} on', dir_fd=kwargs.get('dir_fd'))
        return real(path, *args, **kwargs)

    setattr(os, name, call)


def _wrap_two_paths(guard, name):
    real = getattr(os, name, None)
    if real is None:
        return

    def call(src, dst, *args, **kwargs):
        if name not in ('symlink',):
            guard.path(src, True, doing=f'os.{name} from', dir_fd=kwargs.get('src_dir_fd'))
        guard.path(dst, True, doing=f'os.{name} to', dir_fd=kwargs.get('dst_dir_fd'))
        return real(src, dst, *args, **kwargs)

    setattr(os, name, call)


# -- what the fakes received -----------------------------------------------------

KEEP = 1400                     # entries kept per light (about 15 s of the fans' frames)


class Records:
    """Everything the fakes were sent, numbered in one sequence: each light's
    frames as RGB bytes in the API's LED order, the deck's pictures, and events
    (a launcher's command, a typed character, a door request, ...). `changed` is
    told of every new entry, so a wait for something wakes when it may have come."""

    def __init__(self):
        self.changed = threading.Condition()
        self.lock = threading.Lock()
        self.seq = 0
        self.frames = {}                        # light -> deque of (seq, monotonic, rgb bytes)
        self.counts = {}                        # light -> frames ever received
        self.events = deque(maxlen=4000)        # (seq, monotonic, source, what)
        self.pictures = {}                      # deck key -> deque of (seq, monotonic, jpeg)
        self.picture_counts = [0] * 12
        self.lcd = deque(maxlen=60)             # (seq, monotonic, jpeg)
        self.lcd_count = 0

    def _next(self):
        self.seq += 1
        return self.seq

    def _tell(self):
        with self.changed:
            self.changed.notify_all()

    def frame(self, light, rgb):
        with self.lock:
            entry = (self._next(), time.monotonic(), bytes(rgb))
            self.frames.setdefault(light, deque(maxlen=KEEP)).append(entry)
            self.counts[light] = self.counts.get(light, 0) + 1
        self._tell()

    def event(self, source, what):
        with self.lock:
            self.events.append((self._next(), time.monotonic(), source, what))
        self._tell()

    def picture(self, key, jpeg):
        with self.lock:
            self.pictures.setdefault(key, deque(maxlen=40)).append((self._next(), time.monotonic(), bytes(jpeg)))
            self.picture_counts[key] += 1
        self._tell()

    def screen(self, jpeg):
        with self.lock:
            self.lcd.append((self._next(), time.monotonic(), bytes(jpeg)))
            self.lcd_count += 1
        self._tell()

    def since(self, light, seq):
        with self.lock:
            return [entry for entry in self.frames.get(light, ()) if entry[0] > seq]

    def latest(self, light):
        with self.lock:
            entries = self.frames.get(light)
            return entries[-1] if entries else None

    def events_since(self, seq, source=None):
        with self.lock:
            return [e for e in self.events if e[0] > seq and (source is None or e[2] == source)]

    def wait(self, timeout):
        with self.changed:
            self.changed.wait(timeout)


# The keyboard's colour frame as the keyboard itself takes it, written out here and never
# taken from its driver (ledlab/galleon.py's numbers are what is checked): the frame's first
# packet comes after the command 06 01 and the rest after 07 01, each with room for 123 bytes
# (the 128-byte report less its three-byte header and the command's two), zeros after what the
# driver put in; the frame is as long as its first two bytes say; the next four are 00 00 12 00,
# the 12 00 saying that what follows is colours; and its colours begin six bytes in, three
# bytes for each of the keyboard's 146 slots. The keyboard takes its whole 440 bytes and
# nothing shorter: with 438 the right end of the top bar stays on its stored lighting (seen
# by eye on a real one). e2e.py holds every frame of a run to that.
KB_FIRST, KB_MORE = b'\x06\x01', b'\x07\x01'
KB_ROOM = 123
KB_COLOURS = b'\x00\x00\x12\x00'       # the four bytes after a colour frame's length
KB_SLOTS = 146


class KeyboardFrames:
    """The keyboard's colour frames put back together from its packets, as the keyboard
    takes them. Each whole frame's colours are recorded as the keyboard's light, and
    every frame's size is counted in `sizes` (bytes -> frames; 'cut short' for one that
    did not come whole before the next began or the keyboard was closed). Colours alone
    would not tell: a frame of 438 bytes carries all 146 slots (one planted passes every
    feature). A frame whose four bytes after its length are
    not 00 00 12 00 is not a colour frame as the keyboard takes one: it is counted under
    the bytes it had there, and its colours are not taken as the keyboard's light (with
    the driver's 12 00 made 13 00, a run would still pass)."""

    def __init__(self, rec):
        self.rec = rec
        self.part = None                # the frame coming in, as many packets of it as have come
        self.sizes = {}

    def take(self, command, payload):
        """One packet the driver sent the keyboard: `command`, then `payload`."""
        command = bytes(command)
        if command == KB_FIRST:
            self.cut()
            self.part = bytearray()
        elif command != KB_MORE or self.part is None:
            return
        self.part += bytes(payload[:KB_ROOM]).ljust(KB_ROOM, b'\0')
        size = struct.unpack_from('<H', self.part)[0]
        if len(self.part) >= 6 + size:
            kind, data, self.part = bytes(self.part[2:6]), bytes(self.part[6:6 + size]), None
            if kind != KB_COLOURS:
                self._count(f'with {kind.hex(" ")} after its length, where a colour frame has {KB_COLOURS.hex(" ")}')
                return
            self._count(size)
            self.rec.frame('keyboard', data[:3 * KB_SLOTS])

    def cut(self):
        """A frame begun and never finished, now that it cannot be."""
        if self.part is not None:
            self.part = None
            self._count('cut short')

    def _count(self, size):
        self.sizes[size] = self.sizes.get(size, 0) + 1


def rgb_of_rgbx(payload, start, count):
    """RGB bytes of `count` RGBx LEDs from byte `start` of the fans' frame as the records keep it."""
    out = bytearray(3 * count)
    stop = start + 4 * count
    out[0::3] = payload[start:stop:4]
    out[1::3] = payload[start + 1:stop:4]
    out[2::3] = payload[start + 2:stop:4]
    return bytes(out)


def colors(rgb):
    """[(r, g, b), ...] of RGB bytes."""
    return [tuple(rgb[i:i + 3]) for i in range(0, len(rgb) - 2, 3)]


# -- colour signatures: which theme a light shows ----------------------------------

BINS = 12                       # hues, 30 degrees each; one more bin for grey and white


def signature(rgb_frames):
    """How a light's colours fall into hues over some frames: BINS + 1 shares
    adding up to 1 (hues, then grey), each colour weighted by its brightness, a
    hue split between the two bins nearest it. Unlit LEDs count for nothing."""
    bins = [0.0] * (BINS + 1)
    for rgb in rgb_frames:
        for i in range(0, len(rgb) - 2, 3):
            r, g, b = rgb[i], rgb[i + 1], rgb[i + 2]
            top = max(r, g, b)
            if top < 12:
                continue
            h, s, _ = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            if s < 0.18:
                bins[BINS] += top
                continue
            at = h * BINS - 0.5
            low = int(at // 1) % BINS
            part = at - (at // 1)
            bins[low] += top * (1 - part)
            bins[(low + 1) % BINS] += top * part
    total = sum(bins)
    return [b / total for b in bins] if total else None


def distance(a, b):
    """Half the L1 distance of two signatures: 0 the same, 1 nothing shared."""
    if a is None or b is None:
        return 1.0
    return sum(abs(x - y) for x, y in zip(a, b)) / 2


def nearest(sig, refs):
    """[(distance, theme)] to each reference, nearest first."""
    return sorted((round(distance(sig, ref), 4), theme) for theme, ref in refs.items() if ref is not None)


def coverage(sig, ref, least=0.01):
    """The share of a signature's light in the hues (and grey) a reference has at
    least `least` of: 1 when every colour seen is one the reference showed, in
    any proportion. A light that shows a few colours in changing shares (the RAM
    trades its two places one LED at a time; the strip's register lights a
    changing set) stays at 1 in its own theme while its distance from the
    reference swings."""
    if sig is None or ref is None:
        return 0.0
    return sum(s for s, r in zip(sig, ref) if r >= least)


# A light shows a theme when more of its light is in that theme's colours than in
# the rival's by this much. Measured over five whole runs (435 checks): a
# light in its new theme was never under 0.65 (its own share 0.65 to 1.00, the old
# theme's 0 to 0.33); a light left in the old theme scores the mirror, about -0.3 or
# lower. So 0.3 leaves room both ways.
THEME_GAP = 0.3


def theme_verdict(sig, refs, target, rivals, gap=THEME_GAP):
    """(holds?, in words): whether a light's signature shows `target` rather than
    any of `rivals`, by their references (coverage), the distances said too."""
    if sig is None:
        return False, 'the light was dark all through the window'
    covered = {t: round(coverage(sig, ref), 3) for t, ref in refs.items()}
    ok = covered[target] - max(covered[t] for t in rivals) >= gap
    far = ', '.join(f"{t} {d:.2f}" for d, t in nearest(sig, refs))
    return ok, (f"in {target}'s colours {covered[target]:.2f}, " +
                ', '.join(f"in {t}'s {covered[t]:.2f}" for t in rivals) + f" (distances {far})")


# -- the sandbox app ------------------------------------------------------------------

THEMES = ('ember', 'beads', 'firefly')
# The first commits whose app drives the fans' hub, the mouse pad and the mouse itself: an older
# tree handed them to a second program, which nothing here stands up (patch_app refuses it).
OWN_HUB_SINCE, OWN_PAD_SINCE, OWN_MOUSE_SINCE = 'b0ee5fc', '2a0eaf5', 'e21b7ea'
NAMED_BY_PRODUCT_SINCE = '3bbe6e5'        # the parts named by their products, the 3D list in the build
# the keys of the deck's main page that have a still for the drawn deck once every picture is drawn: the number
# pad's, the monitor's, the three launchers', the theme key, the screen saver's and Time Warp's
MAIN_STILLS = [0, 2, 3, 4, 5, 6, 7, 8]
# The sandbox PC's own config (config.json in its state folder, ledlab/config.py): the deck's
# three launcher keys. An older tree has the same three
# written into shortcuts.py and does not read the file's launchers.
# And a person's word that its two memory sticks are a kind the app lights (`ram`): a tree that
# asks for that word before it writes to the sticks asks for it before it lights their stand-in
# here too (FakeENE). A tree from before then lights them unasked, does not know the part, and
# says so once in its log. The board's name is made up: nothing here reads a board's.
# And every part the project knows, by name (each by its product: ledlab/parts.py): the sandbox PC
# has them all, so that every feature has its devices. A tree that drives every part whatever a
# config says does not read the list (one whose config knows no `parts` says so in a line and goes on).
# The sandbox PC's own build (build.json in its state folder, ledlab/build.py) names every drawing of a
# thing the app lights nothing of (`drawn`): the sandbox PC's page draws them all, so that the page's
# tabs are all there to draw. A tree whose page draws the whole desk on any PC does not read it.
# The launchers, the parts and the drawings are written out here and again in
# tools/verify/regress.py, on purpose: tests/test_parts.py and tests/test_drawings.py read each
# from its file's text, without loading the file, and hold both and the tests' own made-up PC
# (tests/sample.py) to the two shelves. The word for the memory is this file's alone: regress.py
# writes to no stick and stands no stand-in for one up.
SAMPLE_CONFIG = {'launchers': [{'picture': 'claude', 'run': ['gtk-launch', 'com.anthropic.Claude']},
                               {'picture': 'terminal', 'run': ['ptyxis', '--new-window']},
                               {'picture': 'chatgpt', 'run': ['gtk-launch', 'chatgpt']}],
                 'ram': {'kind': 'trident-z-rgb-ddr4', 'board': 'the sandbox PC', 'addresses': ['0x73', '0x74']},
                 'parts': ['twelve-fans', 'galleon-100-sd', 'galleon-100-sd-deck', 'nightsword-rgb', 'it8297-strip',
                           'trident-z-rgb-ddr4', 'st100-rgb', 'mm700-rgb', 'x570-aorus-xtreme', 'lt100-starter-kit',
                           'icue-link-psu', 'card-fans']}
SAMPLE_BUILD = {'drawn': ['board', 'memory', 'processor', 'card-top', 'card-middle', 'card-bottom', 'power-supply',
                          'monitor', 'palm-rest', 'antenna']}
# The PCs that can be made up, by name (--pc), each as its config.json: the sandbox PC with every
# part above (`first`); a PC whose own iCUE LINK hub the app drives itself and nothing else (`hubs`); and
# that one with a keyboard too. (`icue-link-hub` and `twelve-fans` are never one PC's:
# one hub cannot be driven two ways.) And that PC with a hub of fans alone (`hubs-fans`): most
# people's, a hub and some fans and no liquid cooler. Those with a hub name no drawing: no
# feature of theirs looks at the page, and they have no build.json (BUILDS), so the sample's stands.
# And a PC with no hub whose fans are chained on the second plug of the board's light chip (`plug`): its config says
# them, nearest the plug first (PLUG_CHAIN), and its map places them (PLUG_MAP).
PLUG_CHAIN = [{'lights': 24, 'size': 120}, {'lights': 24, 'size': 140}, {'lights': 16, 'size': 120}]
PCS = {'first': SAMPLE_CONFIG, 'hubs': {'parts': ['icue-link-hub']},
       'hubs-keyboard': {'parts': ['galleon-100-sd', 'icue-link-hub']}, 'hubs-fans': {'parts': ['icue-link-hub']},
       'plug': {'parts': ['it8297-fans'], 'chain': PLUG_CHAIN}}
PLUG_MAP = {'case': 'plain', 'devices': {
    '8297-1': {'place': 'front-1', 'facing': 'out', 'turn': 0, 'layer': 'outer', 'air': 'intake'},
    '8297-2': {'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer', 'air': 'intake'},
    '8297-3': {'place': 'rear-1', 'facing': 'in', 'turn': 180, 'layer': 'outer', 'air': 'exhaust'}}}
PLUG_LIGHTS = sum(fan['lights'] for fan in PLUG_CHAIN)
# The chip's own words for the plug (it8297.py's, written out here): its data pipe, its bit of the builtin-engine mask
# and the command that sets that mask.
PLUG_PIPE, PLUG_BIT, ENGINES = 0x59, 0x02, 0x32
# Each made-up PC's build.json, by its name (PCS), where it has one.
BUILDS = {'first': SAMPLE_BUILD}

# An iCUE LINK hub of the PC's own (the part `icue-link-hub`), in a hub's own words, written out here and
# never taken from the hub file (ledlab/linkhub.py), whose numbers are what is checked;
# docs/windows/hub.md has what the real hubs were heard to say. A packet to a hub is 513 bytes:
# a zero, whom it is for, a one, then the command. A reply is 512: who answers, an error, the
# command it answers, a status, then what was asked for.
OWN_SERIAL = '7A00MADEUPSERIALOFHUBA0000000041'     # no real hub's
OWN_PACKET, OWN_REPLY = 513, 512
OWN_QX, OWN_LX, OWN_TITAN = (1, 0, 34), (2, 0, 18), (17, 2, 20)       # (kind, model, lights), as a hub lists them
OWN_PLUGGED = {1: OWN_QX, 2: OWN_QX, 3: OWN_QX, 4: OWN_QX, 5: OWN_LX, 13: OWN_TITAN}   # 174 lights: a frame of two packets
OWN_PUMP = 13                                       # the cooler's channel: its pump is no fan
OWN_FANS_ALONE = {channel: plugged for channel, plugged in OWN_PLUGGED.items() if channel != OWN_PUMP}     # 154 lights, no cooler
# what is plugged into each made-up PC's hub of its own, by the PC's name (PCS)
OWN_HUBS = {'hubs': OWN_PLUGGED, 'hubs-keyboard': OWN_PLUGGED, 'hubs-fans': OWN_FANS_ALONE}
OWN_COOLANT = 33.0      # degrees, read at the cooler: where the keeper's curve has the fans above the least one is ever set
OWN_PACKET_S = 0.004                                # about what a real hub took over a colour packet
OWN_STILL = bytes((128, 112, 96))                   # the keeper's one still colour, before it has a theme to show
OWN_SETTLE_S = 3.0      # a change of theme or brightness has settled on such a hub by then: it is heard within half
                        # a second, begins to show 0.58 s after it was chosen and fades for 1.2 s (ledlab/follow.py)
# The lights the app lights by the themes' looks on a made-up PC's own map (a hub of its own, the fans on the board's
# plug), and how long the calibration watches each theme on them. Such a PC has few lights, and a look shows a stretch
# of its palette on them at a time, moving: over the 3 s every other light is watched, beads and firefly read from
# 0.20 to 0.50 apart on the plug's fans, by the moment the run began, and a light left in beads' look through both
# windows up to 0.29, so no bar could tell the two apart (e2e.BEADS_FIREFLY failed one healthy run in eight). Over
# OWN_WINDOW_S the two never meet: worked out with the app's own looks at every moment of an hour, at three or four
# points of the year for each made-up PC, a healthy plug read 0.27 at least and one left in beads' look 0.18 at most;
# a hub of its own 0.34 and 0.13.
OWN_LIGHTS = ('own-hub', 'plug-fans')
OWN_WINDOW_S = 8.0
OWN_FLOOR = 20          # the least a fan of a hub the app drives itself is ever set to, whatever is asked
# The hub of the part `twelve-fans`, where the app takes it itself: twelve fans in the layout the kept themes were written for
# (seven QX and five LX, 328 lights) and the power supply the hub is built into, on channel 25, which has no light.
OWN_SUPPLY = (11, 2, 0)
FANS_PLUGGED = {**{channel: OWN_QX for channel in (1, 2, 4, 6, 13, 15, 18)}, **{channel: OWN_LX for channel in (3, 5, 14, 16, 17)},
                25: OWN_SUPPLY}
# What that power supply answers to a read of its volts (0x28) and of its amps (0x29), as one was heard to
# (docs/windows/hub.md): the type, three rails, and for each the sensor, a status and the reading. 12.000 V at 9.00 A,
# 5.046 V at 5.18 A and 3.312 V at 1.75 A: 139.93 W.
SUPPLY_SAYS = {0x28: bytes.fromhex('230003000200f00c0100b6130000e02e'), 0x29: bytes.fromhex('240003000500af000400060203008403')}
SUPPLY_WATTS = 139.93
# That PC's map of the hub's devices (devices.json in its state folder, ledlab/machine.py), as a
# person makes one at the mapper's page: which place of the case each sits in, how it is turned.
OWN_MAP = {'case': '7000d', 'devices': {
    '7A00-1': {'place': 'front-1', 'facing': 'out', 'turn': 0, 'layer': 'outer'},
    '7A00-2': {'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer'},
    '7A00-3': {'place': 'front-3', 'facing': 'in', 'turn': 180, 'layer': 'outer'},
    '7A00-4': {'place': 'top-1', 'facing': 'out', 'turn': 0, 'layer': 'outer'},
    '7A00-5': {'place': 'rear-1', 'facing': 'out', 'turn': 135, 'layer': 'outer'},
    '7A00-13': {'place': 'cpu', 'facing': 'out', 'turn': 0, 'layer': 'outer'}}}
FIRMWARE = b'1.4.fake'
TEMPERATURES = {2: 24.5, 4: 24.5, 6: 24.5}     # the cold-intake row; every other QX reads WARM
WARM = 31.0

# The desktop's own commands, written out whole here and never taken from the app: a
# typo there must not become what is expected here. Each fake answers only these and
# refuses anything else as the desktop would (a failed exit and its words), and a
# refused call is recorded with 'refused' in front, so the checks see it.
LAUNCH = ['systemd-run', '--user', '--collect', '--quiet', '-p', 'ExitType=cgroup', '--']
APPS = {'claude': ['gtk-launch', 'com.anthropic.Claude'], 'terminal': ['ptyxis', '--new-window'],
        'chatgpt': ['gtk-launch', 'chatgpt']}
SAVER_STOP = ['systemctl', '--user', 'stop', 'rgb-screensaver.service']
BUS = ['gdbus', 'call', '--session', '--dest', 'org.gnome.Mutter.DisplayConfig',
       '--object-path', '/org/gnome/Mutter/DisplayConfig', '--method']
POWER_SAVE = ['org.gnome.Mutter.DisplayConfig', 'PowerSaveMode']
REST_S = 8.0        # the monitor's rest after 30 minutes of screen saver (monitor.ScreenRest), shortened
                    # past the 4 to 7 s the screen saver feature shows it, so only monitor-rest sees it


def saver_start(tree):
    """The screen saver's start as the desktop must be handed it: its own user unit,
    run from the tree the app runs from, the keyboard and pointer held."""
    return ['systemd-run', '--user', '--collect', '--quiet', '--unit=rgb-screensaver', '-p', f'WorkingDirectory={tree}',
            '-p', 'Environment=PYTHONUNBUFFERED=1', '--', sys.executable, '-m', app_files.module(tree, 'screensaver'), 'show',
            '--hold']


class Box:
    """What the sandbox holds: the app's own objects as they were made (state,
    telemetry, the deck's controls, the engine's devices), the records and the
    fakes' own state."""

    def __init__(self, sandbox, ports):
        self.sandbox, self.ports = sandbox, ports
        self.rec = Records()
        self.pc, self.parts = 'first', list(SAMPLE_CONFIG['parts'])     # which PC is made up, and the parts it has (PCS)
        # the made-up hub of the PC's own (OwnHub): what is plugged into it, who drives it, how often it was taken
        # over, what its fans and pump were set to since it last was, and every percent a fan of it was ever sent
        # (a list of at most the 101 there are)
        self.plugged = OWN_PLUGGED
        self.own = {'mode': 'its own', 'taken': 0, 'speeds': {}, 'ever': [], 'opened': 0, 'closed': 0}
        self.keyboard = KeyboardFrames(self.rec)    # the keyboard's frames as it takes them, all run long
        self.state = self.telemetry = self.ctl = self.presses = self.slaves = None
        self.peripherals = {}
        self.hub_link = None
        self.second = False             # the stand-in for "a slave's fans are on the dial"
        self.saver_fd = None            # the fake screen saver's lock, while it "shows"
        self.monitor_mode = 0           # the fake desktop's power mode for the screens (0 on, 3 off)
        self.door = {}                  # fan channel -> (mode, speed, double), the Time Warp the fans' hub holds
        self.duty = {}                  # fan channel -> the percent the fans' hub was last sent for it
        self.integrated = {}            # 'fans' -> whether the app drives the fans' hub (FansHub says)
        self.pad = None                 # what the made-up pad counted, where the PC has one (MadeUpPad)
        self.towers = None              # and the made-up light towers (MadeUpTowers)
        self.mouse = None               # the same of the mouse (MadeUpMouse)
        self.strip = [(0, 0, 0)] * 64
        self.plug = [(0, 0, 0)] * PLUG_LIGHTS   # the lights of the fans on the chip's second plug, where the PC has them
        self.engines = None                     # the chip's builtin-engine mask as last sent
        self.board = {6: (0, 0, 0), 2: (0, 0, 0), 3: (0, 0, 0)}
        self.board_mode = {6: None, 2: None, 3: None}
        self.deck_keys = [(0, 0, 0)] * 12
        self.rings = [(0, 0, 0)] * 8
        self.refs = {}                  # theme -> {light: signature, 'deck': revision}
        self.lines = deque(maxlen=6000) # what the app printed, numbered with the records' sequence


class MadeUpPad:
    """The mousepad as a PC shows it, made up in the sandbox for a tree that lights the pad
    itself (ledlab/mm700.py), and the pad's own file pointed at it. Nothing of the file is
    stood in for: it finds the pad, holds its guards and writes its reports as on a PC.

    What is made up: a /sys of plain folders with the pad's two USB ids, its two interfaces
    (the first describes a keyboard, the second a maker's own page) and its plug-in; a
    /proc in which no hub service runs, for the hub file's account of who else holds a
    device (linkhub.LinuxDoor.held), which the pad's file goes by; and a pipe with a name
    where each interface's node would be. A pipe is no device, so its device number is
    0:0 and the made-up /sys says 0:0.

    The pad's reports are written out here and never taken from the app's file, whose
    numbers are what is checked: 65 bytes, the report number 0, then 08 and the command.
    A frame is 08 06 00, the count of 9 in four bytes, then every red, every green and
    every blue; it is recorded as the light `mousepad`, red, green and blue for each
    light. The four other
    reports are events of `mousepad`. A report that is none of the five is counted, and
    so is anything written to the first interface (`box.pad`: how often the pad was
    taken, its frames, the reports it does not know and the first of them); e2e.py
    fails the run for one."""
    AT = '1-6.4.1'                                  # where the made-up pad hangs: port 1 of its own hub
    REPORT = 65
    SAID = {bytes((0, 8, 1, 3, 0, 2)): 'taken', bytes((0, 8, 0x0D, 0, 1)): 'its lights opened',
            bytes((0, 8, 0x12)): 'keep-alive', bytes((0, 8, 1, 3, 0, 1)): 'handed back to its own lighting'}
    FRAME = bytes((0, 8, 6, 0, 9, 0, 0, 0))

    def __init__(self, box, mm700):
        self.box, self.mm700 = box, mm700
        self.pc = box.sandbox / 'pad-pc'
        box.pad = {'taken': 0, 'frames': 0, 'strange': 0, 'first': None}

    def stand(self):
        linkhub = mod('linkhub')
        sys_, proc, dev, units = (self.pc / name for name in ('sys', 'proc', 'dev', 'units'))
        for each in (sys_ / 'class' / 'hidraw', proc / 'net', proc / '1' / 'fd', dev, units):
            each.mkdir(parents=True, exist_ok=True)
        (proc / '1' / 'comm').write_text('systemd\n')
        (proc / '1' / 'cmdline').write_bytes(b'systemd\0')
        usb = sys_ / 'devices' / 'usb1' / self.AT
        usb.mkdir(parents=True, exist_ok=True)
        (usb / 'idVendor').write_text('1b1c\n')
        (usb / 'idProduct').write_text('1bc9\n')
        (usb / 'devnum').write_text('9\n')
        for interface, start in ((0, '05010906a101'), (1, '0642ff0901a101')):
            name = f'hidraw{7 + interface}'
            described = usb / f'{self.AT}:1.{interface}' / f'0003:1B1C:1BC9.{7 + interface:04X}'
            (described / 'hidraw' / name).mkdir(parents=True, exist_ok=True)
            (described.parent / 'bInterfaceNumber').write_text(f'{interface:02x}\n')
            (described / 'report_descriptor').write_bytes(bytes.fromhex(start))
            (described / 'hidraw' / name / 'dev').write_text('0:0\n')
            for link, to in ((described / 'hidraw' / name / 'device', described), (sys_ / 'class' / 'hidraw' / name, described / 'hidraw' / name)):
                if not link.is_symlink():
                    os.symlink(to, link)
            if not (dev / name).exists():
                os.mkfifo(dev / name, 0o600)
            reader = os.open(dev / name, os.O_RDWR)                 # held open: the app's opening for writing never waits
            threading.Thread(target=self.read, args=(reader, interface == 1), name=f'fake-pad-{interface}', daemon=True).start()
        self.mm700.MM700.SYS, self.mm700.MM700.DEV = str(sys_), str(dev)
        linkhub.LinuxDoor.SYS, linkhub.LinuxDoor.PROC, linkhub.LinuxDoor.UNITS = str(sys_), str(proc), (str(units),)

    def read(self, reader, lights):
        rec, counted = self.box.rec, self.box.pad
        while True:
            try:
                report = os.read(reader, self.REPORT)
            except OSError:
                return
            if not report:
                return
            said = self.SAID.get(report.rstrip(b'\0')) if len(report) == self.REPORT else None
            if lights and len(report) == self.REPORT and report[:8] == self.FRAME and not any(report[17:]):
                red, green, blue = report[8:11], report[11:14], report[14:17]
                counted['frames'] += 1
                rec.frame('mousepad', bytes(part for light in zip(red, green, blue) for part in light))
            elif lights and said:
                counted['taken'] += said == 'taken'
                rec.event('mousepad', said)
            else:
                counted['strange'] += 1
                if counted['first'] is None:
                    counted['first'] = (f'{len(report)} bytes, {report[:17].hex(" ")}' if lights else
                                        f'its first interface was written {report[:8].hex(" ")}')


class MadeUpMouse:
    """The mouse as a PC shows it, made up in the sandbox for a tree that lights the mouse
    itself (ledlab/nightsword.py), and the mouse's own file pointed at it, as MadeUpPad does
    for the pad. It stands in the same made-up PC as the pad: the hub file's account of who
    else holds a device reads one /sys and one /proc.

    What is made up: the mouse's two USB ids, its plug-in, and its two interfaces. The first
    describes a mouse: it is the one the PC takes the mouse's movement, buttons and wheel
    from, and the app must never open it. The second describes a maker's own page: it takes
    the commands. A pipe with a name stands where each interface's node would be.

    The mouse's reports are written out here and never taken from the app's file, whose
    numbers are what is checked: 65 bytes, the report number 0, then 07 and the command.
    07 04 02 takes the mouse (lit from the PC), 07 04 01 hands it back to its own lighting;
    both are events of `mouse`. A frame is 07 22 04 01, then four lights, each the mouse's
    own number for it and its red, green and blue, in the order front 1, logo 2, wheel 4,
    back 6. It is recorded as the light `mouse`, red, green and blue for each light in the
    app's order for them (front, wheel, logo, back). A report that is none of the three is counted, and so is
    anything written to the first interface (`box.mouse`: how often the mouse was taken,
    its frames, the reports it does not know and the first of them); e2e.py fails the run
    for one."""
    AT = '1-6.4.2'                                  # where the made-up mouse hangs: port 2 of the pad's hub
    REPORT = 65
    SAID = {bytes((0, 7, 4, 2)): 'taken', bytes((0, 7, 4, 1)): 'handed back to its own lighting'}
    FRAME = bytes((0, 7, 0x22, 4, 1))
    NUMBERS = (1, 2, 4, 6)                          # the mouse's own numbers for front, logo, wheel, back, as they go on the wire
    APP_ORDER = (0, 2, 1, 3)                        # front, wheel, logo, back: which of the wire's four each is

    def __init__(self, box, nightsword):
        self.box, self.nightsword = box, nightsword
        self.pc = box.sandbox / 'pad-pc'
        box.mouse = {'taken': 0, 'frames': 0, 'strange': 0, 'first': None}

    def stand(self):
        linkhub = mod('linkhub')
        sys_, proc, dev, units = (self.pc / name for name in ('sys', 'proc', 'dev', 'units'))
        for each in (sys_ / 'class' / 'hidraw', proc / 'net', proc / '1' / 'fd', dev, units):
            each.mkdir(parents=True, exist_ok=True)
        (proc / '1' / 'comm').write_text('systemd\n')
        (proc / '1' / 'cmdline').write_bytes(b'systemd\0')
        usb = sys_ / 'devices' / 'usb1' / self.AT
        usb.mkdir(parents=True, exist_ok=True)
        (usb / 'idVendor').write_text('1b1c\n')
        (usb / 'idProduct').write_text('1b5c\n')
        (usb / 'devnum').write_text('11\n')
        for interface, start in ((0, '05010902a101'), (1, '0642ff0901a101')):
            name = f'hidraw{4 + interface}'
            described = usb / f'{self.AT}:1.{interface}' / f'0003:1B1C:1B5C.{4 + interface:04X}'
            (described / 'hidraw' / name).mkdir(parents=True, exist_ok=True)
            (described.parent / 'bInterfaceNumber').write_text(f'{interface:02x}\n')
            (described / 'report_descriptor').write_bytes(bytes.fromhex(start))
            (described / 'hidraw' / name / 'dev').write_text('0:0\n')
            for link, to in ((described / 'hidraw' / name / 'device', described), (sys_ / 'class' / 'hidraw' / name, described / 'hidraw' / name)):
                if not link.is_symlink():
                    os.symlink(to, link)
            if not (dev / name).exists():
                os.mkfifo(dev / name, 0o600)
            reader = os.open(dev / name, os.O_RDWR)                 # held open: the app's opening for writing never waits
            threading.Thread(target=self.read, args=(reader, interface == 1), name=f'fake-mouse-{interface}', daemon=True).start()
        self.nightsword.Nightsword.SYS, self.nightsword.Nightsword.DEV = str(sys_), str(dev)
        linkhub.LinuxDoor.SYS, linkhub.LinuxDoor.PROC, linkhub.LinuxDoor.UNITS = str(sys_), str(proc), (str(units),)

    def read(self, reader, lights):
        rec, counted = self.box.rec, self.box.mouse
        while True:
            try:
                report = os.read(reader, self.REPORT)
            except OSError:
                return
            if not report:
                return
            whole = len(report) == self.REPORT
            said = self.SAID.get(report.rstrip(b'\0')) if whole else None
            if (lights and whole and report[:5] == self.FRAME and tuple(report[5:21:4]) == self.NUMBERS
                    and not any(report[21:])):
                colours = [report[6 + 4 * at:9 + 4 * at] for at in range(4)]
                counted['frames'] += 1
                rec.frame('mouse', b''.join(colours[at] for at in self.APP_ORDER))
            elif lights and said:
                counted['taken'] += said == 'taken'
                rec.event('mouse', said)
            else:
                counted['strange'] += 1
                if counted['first'] is None:
                    counted['first'] = (f'{len(report)} bytes, {report[:21].hex(" ")}' if lights else
                                        f'its first interface was written {report[:8].hex(" ")}')


class MadeUpTowers:
    """The LT100 light towers' controller as a PC shows it, made up in the sandbox for a tree
    that has their driver (lt100.py), and the driver pointed at it, as MadeUpPad does for the
    pad and in the same made-up PC. Nothing of the driver is stood in for.

    What is made up: the controller's two USB ids, its plug-in and its one interface, 0,
    which describes a maker's own page; a pipe with a name where its node would be.

    Its reports are written out here and never taken from the driver: 65 bytes, the report
    number 0, then the command. 38 00 02 puts the towers in the PC's hands, 38 00 01 hands
    them back; 32 00, the first light, how many, the colour (00 red, 01 green, 02 blue) and
    a value a light writes one colour of some lights, of the 108 the controller holds; 33 ff
    shows them. Each 33 ff after colour reports, while the towers are the PC's, is recorded
    as the light `light-towers`: red, green and blue for each of the kit's 54 lights. Taking
    and handing back are events of `light-towers`, a take counted only when the towers were
    not the PC's already (every frame begins with 38 00 02). A report that is none of these
    is counted (`box.towers`), and e2e.py fails the run for one."""
    AT = '1-6.4.3'                                  # where the made-up controller hangs: port 3 of the pad's hub
    REPORT = 65
    SLOTS, KIT = 108, 54
    TAKE, BACK, SHOW = bytes((0, 0x38, 0, 2)), bytes((0, 0x38, 0, 1)), bytes((0, 0x33, 0xFF))

    def __init__(self, box, lt100):
        self.box, self.lt100 = box, lt100
        self.pc = box.sandbox / 'pad-pc'
        box.towers = {'taken': 0, 'frames': 0, 'lit': 0, 'strange': 0, 'first': None}

    def stand(self):
        linkhub = mod('linkhub')
        sys_, proc, dev, units = (self.pc / name for name in ('sys', 'proc', 'dev', 'units'))
        for each in (sys_ / 'class' / 'hidraw', proc / 'net', proc / '1' / 'fd', dev, units):
            each.mkdir(parents=True, exist_ok=True)
        (proc / '1' / 'comm').write_text('systemd\n')
        (proc / '1' / 'cmdline').write_bytes(b'systemd\0')
        usb = sys_ / 'devices' / 'usb1' / self.AT
        usb.mkdir(parents=True, exist_ok=True)
        (usb / 'idVendor').write_text('1b1c\n')
        (usb / 'idProduct').write_text('0c23\n')
        (usb / 'devnum').write_text('11\n')
        name = 'hidraw9'
        described = usb / f'{self.AT}:1.0' / '0003:1B1C:0C23.0009'
        (described / 'hidraw' / name).mkdir(parents=True, exist_ok=True)
        (described.parent / 'bInterfaceNumber').write_text('00\n')
        (described / 'report_descriptor').write_bytes(bytes.fromhex('06c0ff0901a101'))
        (described / 'hidraw' / name / 'dev').write_text('0:0\n')
        for link, to in ((described / 'hidraw' / name / 'device', described), (sys_ / 'class' / 'hidraw' / name, described / 'hidraw' / name)):
            if not link.is_symlink():
                os.symlink(to, link)
        if not (dev / name).exists():
            os.mkfifo(dev / name, 0o600)
        reader = os.open(dev / name, os.O_RDWR)                     # held open: the app's opening for writing never waits
        threading.Thread(target=self.read, args=(reader,), name='fake-towers', daemon=True).start()
        self.lt100.LT100.SYS, self.lt100.LT100.DEV = str(sys_), str(dev)
        linkhub.LinuxDoor.SYS, linkhub.LinuxDoor.PROC, linkhub.LinuxDoor.UNITS = str(sys_), str(proc), (str(units),)

    def read(self, reader):
        rec, counted = self.box.rec, self.box.towers
        lights, theirs, written = bytearray(3 * self.SLOTS), False, False
        while True:
            try:
                report = os.read(reader, self.REPORT)
            except OSError:
                return
            if not report:
                return
            whole = len(report) == self.REPORT
            first, count, colour = (report[3], report[4], report[5]) if whole else (0, 0, 0)
            if whole and report == self.TAKE.ljust(self.REPORT, b'\0'):
                if not theirs:
                    counted['taken'] += 1
                    rec.event('light-towers', 'taken')
                theirs = True
            elif whole and report == self.BACK.ljust(self.REPORT, b'\0'):
                theirs, written = False, False
                rec.event('light-towers', 'handed back to their own lighting')
            elif whole and report == self.SHOW.ljust(self.REPORT, b'\0'):
                if theirs and written:
                    counted['frames'] += 1
                    counted['lit'] += any(lights[:3 * self.KIT])
                    rec.frame('light-towers', bytes(lights[:3 * self.KIT]))
                written = False
            elif (whole and report[:3] == bytes((0, 0x32, 0)) and colour < 3 and 0 < count <= 50
                  and first + count <= self.SLOTS and not any(report[6 + count:])):
                lights[3 * first + colour:3 * (first + count):3] = report[6:6 + count]
                written = True
            else:
                counted['strange'] += 1
                if counted['first'] is None:
                    counted['first'] = f'{len(report)} bytes, {report[:8].hex(" ")}'


def patch_app(box, tree):
    """Put the fakes under the app (ledlab from `tree`, already importable)."""
    package = importlib.import_module(app_files.package(tree) or 'ledlab')
    if not Path(package.__file__).resolve().is_relative_to(tree):
        raise SystemExit(f'{package.__name__} came from {package.__file__}, not from {tree}')
    (app, case_strip, controls, deckmod, engine, galleon, it8297, leading, mm700, monitor, nightsword, numpad, psu, ram,
     shortcuts, st100, telemetrymod, timewarp) = (
        mod(name, tree) for name in ('app', 'case_strip', 'controls', 'deck', 'engine', 'galleon', 'it8297', 'leading',
                                     'mm700', 'monitor', 'nightsword', 'numpad', 'psu', 'ram', 'shortcuts', 'st100',
                                     'telemetry', 'timewarp'))
    # A tree that hands the fans' frames, the mouse pad's or the mouse's to a second program on the PC (every
    # older tree did): nothing here stands that program up, so such a tree cannot be run, and says so.
    for theirs, since, what in ((hasattr(engine, 'hub_ready'), OWN_HUB_SINCE, "the fans' hub"),
                                (hasattr(mm700, 'HEADER'), OWN_PAD_SINCE, 'the mouse pad'),
                                (hasattr(nightsword, 'HEADER'), OWN_MOUSE_SINCE, 'the mouse')):
        if theirs:
            raise SystemExit(f"this tree's app does not drive {what} itself: it hands its frames to another program, which the "
                             f'whole-app check no longer stands up. A tree can be run here from {since} on')
    if not hasattr(controls, 'THEMES_KEY'):
        raise SystemExit("this tree's deck has three theme keys and no theme page, and the features here choose a theme on "
                         'that page. A tree can be run here from the one that has the deck\'s theme_page.py on')
    if 'galleon-100-sd' not in mod('parts', tree).SHELF:
        raise SystemExit("this tree names its parts otherwise (before they were named by their products), and the made-up PCs "
                         f'here name them by product. A tree can be run here from {NAMED_BY_PRODUCT_SINCE} on')
    try:                                # Tornado Mode and the cards' helper: a tree before them has neither
        cardfans, tornado = mod('cardfans', tree), mod('tornado', tree)
    except ImportError:
        cardfans = tornado = None
    saver = mod('screensaver.control', tree)
    FAN_LEDS, STRAND_ORDER = mod('linkmap', tree).FAN_LEDS, mod('linkmap', tree).STRAND_ORDER
    rec, sandbox = box.rec, box.sandbox
    run_dir = Path(os.environ['XDG_RUNTIME_DIR'])

    # -- the app's own objects, kept as they are made --------------------------------
    class State(app.State):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            box.state = self

        def commit(self, new):
            out = super().commit(new)
            rec._tell()
            return out

    class Telemetry(app.Telemetry):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            box.telemetry = self

    class Presses(app.deck_press.Presses):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            box.presses = self

    real_slaves = leading.Slaves

    class Slaves(real_slaves):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            box.slaves = self

        def dial(self):
            # Nothing is paired, so no slave's fans are ever on the dial: the stand-in
            # says so when a feature drives the dial's three ways.
            return box.second or real_slaves.dial(self)

    class Controls(controls.Controls):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            box.ctl = self

    real_peripheral_init = engine.Peripheral.__init__

    def peripheral_init(self, name, opener):
        real_peripheral_init(self, name, opener)
        box.peripherals[name] = self

    class Hub(engine.Hub):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            box.hub_link = self

    app.State, app.Telemetry, app.deck_press.Presses, app.leading.Slaves = State, Telemetry, Presses, Slaves
    controls.Controls = Controls
    engine.Peripheral.__init__ = peripheral_init
    engine.Hub = Hub

    # -- the fans' hub's answer to a Time Warp, said as it comes ----------------------------
    real_answered = timewarp.Link.answered

    def answered(self, due, connection, problem, now):
        # the moment the app has the hub's answer: a freeze has settled from the frames after it
        real_answered(self, due, connection, problem, now)
        rec.event('door-answered', {'ok': problem is None, 'fans': [ch for ch, setting in due if setting is not None]})

    timewarp.Link.answered = answered

    # -- the mouse pad, the mouse and the light towers: each a made-up node on a made-up PC --
    if 'mm700-rgb' in box.parts:
        MadeUpPad(box, mm700).stand()
    if 'nightsword-rgb' in box.parts:
        MadeUpMouse(box, nightsword).stand()
    if 'lt100-starter-kit' in box.parts:     # the PC's parts are those the tree's shelf has (main)
        MadeUpTowers(box, mod('lt100', tree)).stand()


    # -- the deck ---------------------------------------------------------------------
    RealDeck = deckmod.Deck

    class FakeDeck(RealDeck):
        """deck.Deck with its USB node replaced: every write is recorded (and takes
        about the wire's time), and its input comes from the control door, as the
        deck's own reports."""
        page_s, ctrl_s = 0.00025, 0.0004
        inputs = deque()
        arrived = threading.Condition()

        def __init__(self, path=None):
            self.path = 'fake-deck'
            self.fd = -1
            self._locks()
            self.last_ping = 0.0
            self.keys_down = [False] * deckmod.KEYS
            self.enc_down = [False, False]
            self._sent = {}
            self._parts = {}
            rec.event('deck', 'opened')

        def _ioctl(self, request, buf):
            time.sleep(self.ctrl_s)
            if request & 0xFF == 0x07:                  # a feature read
                if buf[0] == 0x05:
                    buf[1] = 4 + len(FIRMWARE)
                    buf[6:6 + len(FIRMWARE)] = FIRMWARE
                return
            if buf[1] == 0x06:
                box.deck_keys[buf[2]] = (buf[3], buf[4], buf[5])
                rec.frame('deck-keys', bytes(c for rgb in box.deck_keys for c in rgb))
            elif buf[1] == 0x24:
                p = buf[2]
                enc = 0 if p >= 4 else 1
                j = (p - deckmod.RING_BASE[enc] + deckmod.RING_OFFSET[enc]) % deckmod.RING_STEPS
                box.rings[4 * enc + j] = (buf[3], buf[4], buf[5])
                rec.frame('deck-rings', bytes(c for rgb in box.rings for c in rgb))
            elif buf[1] == 0x08:
                rec.event('deck', f'brightness {buf[2]}')
            elif buf[1] == 0x02:
                rec.event('deck', 'reset to its logo')

        def _write(self, packet):
            time.sleep(self.page_s)
            if packet[1] == 0x07:
                key, last = packet[2], packet[3]
                n, part = struct.unpack_from('<HH', packet, 4)
                data = packet[8:8 + n]
                slot = ('key', key)
            elif packet[1] == 0x0C:
                x, y, w, h, last, part, n = struct.unpack_from('<HHHHBHH', packet, 2)
                data = packet[16:16 + n]
                slot = ('lcd', (x, y, w, h))
            else:
                return
            if part == 0:
                self._parts[slot] = bytearray()
            self._parts.setdefault(slot, bytearray()).extend(data)
            if last:
                whole = bytes(self._parts.pop(slot))
                if slot[0] == 'key':
                    rec.picture(slot[1], whole)
                elif slot[1] == (0, 0, deckmod.LCD_W, deckmod.LCD_H):
                    rec.screen(whole)

        def read(self, timeout=0.0):
            with FakeDeck.arrived:
                if not FakeDeck.inputs and timeout > 0:
                    FakeDeck.arrived.wait(timeout)
                return FakeDeck.inputs.popleft() if FakeDeck.inputs else b''

        def close(self):
            rec.event('deck', 'closed')

    deckmod.Deck = FakeDeck
    box.FakeDeck = FakeDeck

    # -- the keyboard -------------------------------------------------------------------
    class FakeGalleon(galleon.Galleon):
        """galleon.Galleon with its USB node replaced: every packet the driver's own
        write_raw sends reaches the fake, which puts each colour frame back together as
        the keyboard takes it (KeyboardFrames), so what is recorded is what was sent."""

        def __init__(self, path=None, timeout=0.5):
            self.path = 'fake-keyboard'
            self.fd = -1
            self.timeout = timeout
            self.last_ka = time.monotonic()
            self.firmware = None
            rec.event('keyboard', 'opened')

        def _drain(self):
            pass

        def transfer(self, endpoint, payload=b''):
            time.sleep(0.0003)
            box.keyboard.take(endpoint, payload)
            if endpoint == galleon.CMD_HARDWARE_MODE:
                rec.event('keyboard', 'handed back to its own lighting')
            reply = bytearray(galleon.PKT)
            reply[galleon.REPLY_CMD] = endpoint[0]
            if endpoint == galleon.CMD_GET_FIRMWARE:
                reply[5], reply[6] = 2, 3
                struct.pack_into('<H', reply, 7, 88)
            return bytes(reply)

        def close(self, restore=True):
            if restore:
                self.hardware_mode()
            box.keyboard.cut()
            rec.event('keyboard', 'closed')

    galleon.Galleon = FakeGalleon

    # -- the headset stand ------------------------------------------------------------------
    class FakeStand(st100.Stand):
        def __init__(self, path=None):
            self.path = 'fake-stand'
            self.fd = -1
            self._write(st100.packet(*st100.CMD_SOFTWARE_MODE))
            self.last_sw = time.monotonic()
            rec.event('headset-stand', 'opened')

        def _write(self, data):
            time.sleep(0.001)
            body = tuple(data[1:5])
            if body == st100.CMD_COLORS:
                rec.frame('headset-stand', bytes(data[5:5 + 3 * st100.LED_COUNT]))
            elif body[:3] == st100.CMD_HARDWARE_MODE:
                rec.event('headset-stand', 'handed back to its own lighting')

        def close(self, restore):
            if restore:
                self._write(st100.packet(*st100.CMD_HARDWARE_MODE))
            rec.event('headset-stand', 'closed')

    st100.Stand = FakeStand

    # -- the board's light chip: the case strip and the board's three sections ---------------
    class FakeIT8297(it8297.IT8297):
        def __init__(self, path=None, byte_order=(0, 1, 2)):
            self.fd = None
            self.product = 'IT8297 (fake)'
            self.bo = byte_order
            self._feature(bytes((it8297.REPORT_ID, 0x60, 0x00)))
            rec.event('board-chip', 'opened')

        def _feature(self, payload):
            buf = bytes(payload) + bytes(it8297.BUF - len(payload))
            time.sleep(0.0005)
            chip_packet(box, buf)

        def close(self):
            rec.event('board-chip', 'closed')

    case_strip.IT8297 = FakeIT8297

    # -- the RAM -----------------------------------------------------------------------------
    class FakeENE:
        def __init__(self):
            self.shadow = {0: None, 1: None}
            rec.event('ram', 'opened')

        def update_leds(self, dev, values):
            now = tuple((int(r) & 0xFF, int(g) & 0xFF, int(b) & 0xFF) for r, g, b in values)
            if now != self.shadow[dev]:
                time.sleep(0.0004)
                self.shadow[dev] = now
                rec.frame(f'ram-{dev}', bytes(c for rgb in now for c in rgb))

        def close(self):
            rec.event('ram', 'closed')

    ram.ENEDirect = FakeENE

    # -- kernel sensors: a small hwmon tree of the sandbox's own ------------------------------
    root = sandbox / 'sys' / 'class' / 'hwmon'
    root.mkdir(parents=True, exist_ok=True)
    for n, (chip, where, files) in enumerate((
            ('amdgpu', '0000:06:00.0', {'temp1_input': '45000', 'temp1_label': 'edge', 'fan1_input': '1180',
                                        'power1_average': '41000000'}),
            ('k10temp', '0000:00:18.3', {'temp1_input': '52500', 'temp1_label': 'Tctl'}))):
        device = sandbox / 'sys' / 'devices' / where / 'hwmon' / f'hwmon{n}'
        device.mkdir(parents=True, exist_ok=True)
        (device / 'name').write_text(chip + '\n')
        for name, value in files.items():
            (device / name).write_text(value + '\n')
        if not (root / f'hwmon{n}').exists():
            os.symlink(device, root / f'hwmon{n}')
    telemetrymod.hwmon_sensors.__defaults__ = (root,)

    # -- the launchers, the screen saver, the monitor's power switch ---------------------------
    # Each answers only its whole command (the literals at the top of this file).
    def refuse(source, command, said):
        rec.event(source, ['refused'] + [str(word) for word in command])
        return subprocess.CompletedProcess(command, 1, b'', said.encode())

    def launch(command, **_):
        if not any(list(command) == LAUNCH + app for app in APPS.values()):
            return refuse('launcher', command, 'Failed to start transient service unit: not a command this desktop takes')
        rec.event('launcher', list(command))
        return subprocess.CompletedProcess(command, 0, None, b'')

    def saver_call(command, **_):
        if list(command) == saver_start(tree):
            rec.event('screensaver', list(command))
            if box.saver_fd is None:
                box.saver_fd = saver.hold_lock()        # the screen saver's own lock, in the sandbox's run folder
        elif list(command) == SAVER_STOP:
            rec.event('screensaver', list(command))
            if box.saver_fd is not None:
                os.close(box.saver_fd)
                box.saver_fd = None
        else:
            return refuse('screensaver', command, 'not a command this desktop takes')
        return subprocess.CompletedProcess(command, 0, None, b'')

    def desktop(words, **_):
        words = list(words)
        if words == BUS + ['org.freedesktop.DBus.Properties.Get'] + POWER_SAVE:
            rec.event('monitor', ['get', box.monitor_mode])
            return subprocess.CompletedProcess(words, 0, f'(<<int32 {box.monitor_mode}>>,)\n'.encode(), b'')
        if words[:-1] == BUS + ['org.freedesktop.DBus.Properties.Set'] + POWER_SAVE and words[-1] in ('<int32 0>', '<int32 3>'):
            box.monitor_mode = int(words[-1][7:-1])
            rec.event('monitor', ['set', box.monitor_mode])
            return subprocess.CompletedProcess(words, 0, b'()\n', b'')
        return refuse('monitor', words, 'Error: GDBus.Error:org.freedesktop.DBus.Error.UnknownMethod: '
                                        'not a call this desktop takes')

    shortcuts.Shortcuts.__init__.__defaults__ = (launch,)
    saver.Switch.__init__.__defaults__ = (saver_call, saver.running)
    monitor.MonitorSwitch.__init__.__defaults__ = (desktop, lambda: True)
    monitor.ScreenRest.__init__.__defaults__ = (REST_S,)

    # -- the number pad's typist: a socket in the sandbox, read by the fake ----------------------
    door = run_dir / 'rgb-numpad.sock'
    devices = run_dir / 'input-devices'
    devices.write_bytes(b'I: Bus=0006 Vendor=0000 Product=0000 Version=0000\n' + numpad.KEYBOARD + b'\n')
    typist = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    typist.bind(str(door))
    os.chmod(door, 0o600)

    def typing():
        while True:
            try:
                data = typist.recv(64)
            except OSError:
                return
            if len(data) == numpad.MESSAGE.size:
                byte, _ = numpad.MESSAGE.unpack(data)
                rec.event('typist', 'wake' if byte == numpad.WAKE else chr(byte))

    threading.Thread(target=typing, name='fake-typist', daemon=True).start()
    numpad.Typer.__init__.__defaults__ = (str(door), str(devices))
    box.typist = typist

    # -- the graphics cards' fans' helper (Tornado Mode): a socket in the sandbox, read by the fake --
    if cardfans is not None:
        cards_door = run_dir / 'rgb-cardfans.sock'
        cards = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        cards.bind(str(cards_door))
        os.chmod(cards_door, 0o600)
        said = {cardfans.BLOW: 'blow', cardfans.REST: 'rest', cardfans.WAKE: 'wake'}

        def card_fans():
            while True:
                try:
                    data = cards.recv(64)
                except OSError:
                    return
                if len(data) == cardfans.MESSAGE.size:
                    rec.event('cards', said.get(cardfans.MESSAGE.unpack(data)[0], 'something else'))

        threading.Thread(target=card_fans, name='fake-cardfans', daemon=True).start()
        cardfans.Cards.__init__.__defaults__ = (str(cards_door),)
        box.cards = cards
    # -- an iCUE LINK hub of the PC's own: the hub file's way to one leads to the made-up hub ----
    # (an older tree has no hub file; one that has it asks it only where the PC's
    # config names `icue-link-hub`, or never, as `first`'s does not)
    try:
        linkhub = mod('linkhub', tree)
    except ImportError:
        linkhub = None
    if linkhub is not None and hasattr(linkhub, 'hubs') and hasattr(linkhub, 'door'):
        fans_hub = 'twelve-fans' in box.parts          # the twelve-fans hub, taken by the app itself
        if fans_hub:
            box.plugged = FANS_PLUGGED
        linkhub.hubs = lambda: {OWN_SERIAL: 'a made-up hub'}
        linkhub.door = lambda serial, write=True: (FansHub if fans_hub else OwnHub)(box)
    return {'FAN_LEDS': FAN_LEDS, 'STRAND_ORDER': STRAND_ORDER, 'STRIP_SEEN': case_strip.STRIP_LEN + SHOWN_AFTER_STRIP,
            'engine': engine, 'numpad': numpad,
            'warp_page': mod('warp_page', tree), 'controls': controls, 'tornado': tornado}


class OwnHub:
    """The door to a made-up iCUE LINK hub, as the hub file's door() gives one: send(),
    receive(), close(). What it answers to a take-over, a hand-back, a question, a write
    of speeds, a colour packet and a Time Warp write is as the real hubs were heard to
    (one that drives itself refuses its list; taken over it gives it; a Time Warp write
    is taken and applied, as the keeper's "off" at every take-over is). Any other write
    it refuses with the hubs' own status for that (3). It keeps what it is told in the
    box (who drives it, how often it was taken over, the speeds since, every percent a
    fan was ever sent), and records each whole colour frame as the light `own-hub` and
    each thing done to it as an event of that name. What is plugged into it is the box's
    (`plugged`): with a cooler and its pump, or fans alone."""

    def __init__(self, box):
        self.box, self.rec = box, box.rec
        self.waiting = deque()
        self.place, self.reads, self.frame = None, 0, None
        box.own['opened'] += 1
        self.rec.event('own-hub', 'opened')

    def _list(self):
        """What is plugged in: the type, 25 channels, and for each eight bytes and an id."""
        data = bytes((0x21, 0, 25))
        for channel in range(1, 26):
            if channel in self.box.plugged:
                kind, model, _ = self.box.plugged[channel]
                ident = f'0100MADEUP{channel:02d}'.ljust(26, '0').encode()
                data += bytes((0, 0, kind, model, 0, 0, 5, len(ident))) + ident
            else:
                data += bytes(8)
        return data

    def _table(self, kind, count, value):
        """A table of speeds or of temperatures: three bytes a channel, from 0 up. `value`: the one reading every
        channel with something on it gives, or what gives a channel's own (None: nothing answers there)."""
        data = bytes((kind, 0, count))
        for channel in range(count):
            read = (value(channel) if callable(value) else value) if channel in self.box.plugged else None
            data += bytes((1, 0, 0)) if read is None else struct.pack('<Bh', 0, read)
        return data

    def _speeds(self):
        return self._table(0x25, 26, 900)

    def _temperatures(self):
        return self._table(0x10, 52, round(OWN_COOLANT * 10))

    def _supply(self, place):
        """What the power supply behind the hub answers to a read: (status, data). This hub has none."""
        return 3, b''

    def _colours(self, frame):
        self.rec.frame('own-hub', frame)

    def _time_warp(self, written):
        self.rec.event('own-hub', {'time warp': [[written[at], written[at + 1]] for at in range(1, 1 + 4 * written[0], 4)]})

    def _applied(self):
        pass

    def send(self, sent):
        if len(sent) != OWN_PACKET or sent[0] != 0 or sent[2] != 1:
            raise OSError('not a packet a hub takes')
        who, body = sent[1], bytes(sent[3:])
        own, status, data = self.box.own, 0, b''
        if body[:4] == bytes((0x01, 0x03, 0x00, 0x02)):
            own['mode'], own['taken'], own['speeds'] = 'the app', own['taken'] + 1, {}
            self.rec.event('own-hub', 'taken over')
        elif body[:4] == bytes((0x01, 0x03, 0x00, 0x01)):
            own['mode'] = 'its own'
            self.rec.event('own-hub', 'handed back')
        elif body[:2] == bytes((0x02, 0x13)):           # its firmware
            data = bytes((4, 1)) + (656).to_bytes(2, 'little')
        elif body[:2] == bytes((0x0d, 0x00)):           # the colours' place, opened: it stays open
            pass
        elif body[:2] == bytes((0x0d, 0x01)):
            self.place, self.reads = body[2], 0
        elif body[:3] == bytes((0x05, 0x01, 0x01)):
            self.place = None
        elif body[:2] == bytes((0x08, 0x01)):
            self.reads += 1
            if self.place != body[2]:
                status = 3
            elif who == 25:                             # asked of the power supply behind the hub
                status, data = self._supply(self.place)
            elif self.place == 0x36:                    # what is plugged in: a hub that drives itself does not say
                listed = self._list()[(self.reads - 1) * 508:self.reads * 508] if own['mode'] == 'the app' else None
                status, data = (3, b'') if listed is None else (0, listed)
            elif self.place == 0x17:
                data = self._speeds()
            elif self.place == 0x21:
                data = self._temperatures()
            else:
                status = 3
        elif body[:2] == bytes((0x06, 0x01)):           # a write: the fans' speeds, and the pump's
            written = body[8:8 + int.from_bytes(body[2:4], 'little') - 2]
            if self.place == 0x18 and body[6] == 0x07 and own['mode'] == 'the app':
                speeds = {written[1 + 4 * at]: written[3 + 4 * at] for at in range(written[0])}
                own['speeds'].update(speeds)
                own['ever'] = sorted(set(own['ever']) | {percent for channel, percent in speeds.items() if channel != OWN_PUMP})
                self.rec.event('own-hub', {'speeds': {str(channel): percent for channel, percent in sorted(speeds.items())}})
            elif self.place == 0x37 and body[6] == 0x35 and own['mode'] == 'the app':
                self._time_warp(written)
            else:
                status = 3
        elif body[:2] == bytes((0x06, 0x00)):           # the first packet of a colour frame
            time.sleep(OWN_PACKET_S)
            total = int.from_bytes(body[2:4], 'little') - 2
            self.frame = [total, body[8:8 + min(total, 502)]]
            self._whole()
        elif body[:2] == bytes((0x07, 0x00)):           # ... and each further one
            time.sleep(OWN_PACKET_S)
            if self.frame is not None:
                self.frame[1] += body[2:2 + min(self.frame[0] - len(self.frame[1]), 508)]
                self._whole()
        elif body[:2] == bytes((0x15, 0x01)):           # a Time Warp change, applied
            self._applied()
        else:
            status = 1
        self.waiting.append((bytes((who, 0, body[0], status)) + data).ljust(OWN_REPLY, b'\0'))

    def _whole(self):
        if self.frame is not None and len(self.frame[1]) >= self.frame[0]:
            self._colours(self.frame[1][:self.frame[0]])
            self.frame = None

    def receive(self, seconds):
        if self.waiting:
            return self.waiting.popleft()
        time.sleep(min(max(seconds, 0.0), 0.01))        # a quiet hub: nothing comes
        return None

    def close(self):
        self.box.own['closed'] += 1
        self.rec.event('own-hub', 'closed')


class FansHub(OwnHub):
    """The door to the hub of the part `twelve-fans`, made up, where the app takes that hub itself: the twelve fans
    and the power supply it is built into (FANS_PLUGGED). It answers as OwnHub does, and the power supply
    behind it answers a read of its volts and of its amps (SUPPLY_SAYS). What it is told is kept for the
    checks:

    - each whole colour frame as the light `hub`, in the shape the records keep the fans' frame in
      (its length, the count of lights, then four bytes a light, of which the fourth is nothing);
    - a Time Warp write, once applied, as an event of `door` and in what the hub holds (`box.door`);
    - each fan's speed as its duty, a percent, and as an event of `hub`;
    - whether the app drives the hub, as `integrated`'s `fans`.

    A fan's speed as read is by the duty it is set to; a QX fan has a temperature, the cold-intake row
    its own."""

    def __init__(self, box):
        super().__init__(box)
        self.written = {}

    def send(self, sent):
        was = self.box.own['mode']
        super().send(sent)
        if self.box.own['mode'] != was:                 # taken over, or handed back
            self.box.integrated['fans'] = self.box.own['mode'] == 'the app'
        speeds = self.box.own['speeds']
        if any(self.box.duty.get(channel) != percent for channel, percent in speeds.items()):
            changed = {channel: percent for channel, percent in speeds.items() if self.box.duty.get(channel) != percent}
            self.box.duty.update(speeds)
            self.rec.event('hub', ['speeds', {str(channel): percent for channel, percent in sorted(changed.items())}])

    def _speeds(self):
        return self._table(0x25, 26, lambda channel: 0 if channel == 25 else 400 + 16 * self.box.own['speeds'].get(channel, 0))

    def _temperatures(self):
        return self._table(0x10, 52, lambda channel: 412 if channel == 25 else int(10 * TEMPERATURES.get(channel, WARM))
                           if self.box.plugged[channel] == OWN_QX else None)

    def _supply(self, place):
        return (0, SUPPLY_SAYS[place]) if place in SUPPLY_SAYS else (3, b'')

    def _colours(self, frame):
        count = len(frame) // 3
        rgbx = bytearray(4 * count)
        rgbx[0::4], rgbx[1::4], rgbx[2::4] = frame[0::3], frame[1::3], frame[2::3]
        self.rec.frame('hub', struct.pack('<IH', 6 + 4 * count, count) + bytes(rgbx))

    def _time_warp(self, written):
        self.written = {written[at]: (written[at + 1], written[at + 2], bool(written[at + 3]))
                        for at in range(1, 1 + 4 * written[0], 4)}

    def _applied(self):
        written, self.written = self.written, {}
        if written:
            self.box.door.update(written)
            self.rec.event('door', {'fans': [{'channel': channel, 'mode': mode, 'speed': speed, 'double': double}
                                             for channel, (mode, speed, double) in sorted(written.items())]})


def chip_packet(box, buf):
    """One feature report to the board's light chip, as the strip and the board's
    sections take it."""
    rec, kind = box.rec, buf[1]
    if kind == 0x58:                                # the strip's data pipe: GRB, 19 LEDs a packet
        offset, length = struct.unpack_from('<H', buf, 2)[0], buf[4]
        data = buf[5:5 + length]
        strip = box.strip
        for i in range(length // 3):
            at = offset // 3 + i
            if at < len(strip):
                strip[at] = (data[3 * i + 1], data[3 * i], data[3 * i + 2])
        rec.frame('case-strip', bytes(c for rgb in strip for c in rgb))
    elif 0x20 <= kind <= 0x27:                      # an effect slot (or its clearing)
        slot = kind - 0x20
        if slot in box.board:
            etype = buf[11]
            color0 = struct.unpack_from('<I', buf, 14)[0]
            color = ((color0 >> 16) & 0xFF, (color0 >> 8) & 0xFF, color0 & 0xFF)
            box.board_mode[slot] = {0: 'off', 1: 'steady', 2: 'pulse', 4: "the chip's own cycle"}.get(etype, etype)
            box.board[slot] = color if etype in (1, 2) else (0, 0, 0)
            rec.frame('board', bytes(c for s in (6, 2, 3) for c in box.board[s]))
    elif kind == PLUG_PIPE:                         # the second plug's data pipe: GRB, 19 LEDs a packet
        offset, length = struct.unpack_from('<H', buf, 2)[0], buf[4]
        data, plug = buf[5:5 + length], box.plug
        for i in range(length // 3):
            at = offset // 3 + i
            if at < len(plug):
                plug[at] = (data[3 * i + 1], data[3 * i], data[3 * i + 2])
        if offset // 3 + length // 3 >= len(plug):  # the chain's last light: a whole frame has come
            rec.frame('plug-fans', bytes(c for rgb in plug for c in rgb))
    elif kind == ENGINES:
        before, box.engines = box.engines, buf[2]
        if before is not None and before & PLUG_BIT and not buf[2] & PLUG_BIT:
            rec.event('board-chip', "the plug's own engine on again")
    elif kind == 0x60:
        rec.event('board-chip', 'woken')


def mapped(parts):
    """Whether a made-up PC's parts bring devices onto its own map, lit by the app's keeper (the tree's
    parts.MAPPED, written out here: the parts of a hub of its own and of fans on the board's plug)."""
    return any(part in parts for part in ('icue-link-hub', 'it8297-fans'))


# -- what a light shows, read from the records ---------------------------------------------

HELD = ('deck-keys', 'deck-free-keys', 'deck-rings', 'case-strip', 'ram-0', 'ram-1', 'board', 'plug-fans')   # sent only what changed
FREE_KEYS = (1, 9, 10, 11)      # the main page's keys with no picture over the scene's colours: the top row's
                                # middle one (this made-up PC has no dictation service) and the empty bottom row
SETTLE_FRAMES = 2               # fan frames after the hub's answer to a freeze that may still be the
                                # engine's from before it read the answer (the one in flight); then it has settled
WHOLE = ('still',)              # checks judged over their whole window, when it has run out


def window(box, light, seq, start):
    """The RGB frames `light` showed from monotonic `start` on (and since `seq`).
    A light that is only sent what changed keeps showing what it was sent last,
    so its window begins with the frame standing at `start`."""
    frames = light_frames(box, light, 0 if light in HELD else seq)
    inside = [rgb for s, t, rgb in frames if t >= start and s > seq]
    if light in HELD:
        before = [rgb for s, t, rgb in frames if t < start or s <= seq]
        inside = before[-1:] + inside
    return inside


# The board chip is sent 64 places for the case strip, so that none keeps a stale slice of
# its own rainbow, but a person sees the strip's own lights and the two places after them,
# at the left end of the same light line; nothing after those is seen (case_strip.py,
# lighting_layout.py). The other 49 all hold the readout's one colour, which drifts along
# the theme's palette by a fifth at most every four seconds: counted in, it outweighed what
# is seen, and a theme check whose window found it far from where calibration had found it
# failed with every colour right (theme-firefly: one ember-to-firefly window in eleven,
# simulated with the strip's own code; none in a thousand with the places that show).
SHOWN_AFTER_STRIP = 2


def seen(box, light, frames):
    """A light's frames as a person sees them: the case strip's cut to the places that show
    (SHOWN_AFTER_STRIP), every other light's whole. What a theme looks like on a light is
    judged on this, in the calibration and in the checks alike."""
    if light != 'case-strip':
        return frames
    keep = 3 * box.facts['STRIP_SEEN']
    return [rgb[:keep] for rgb in frames]


def light_frames(box, light, seq):
    """[(seq, monotonic, rgb bytes)] of `light` since `seq`: a fan's own LEDs are
    cut out of the hub's frames; 'fans' is every fan together."""
    facts = box.facts
    if light == 'fans' or light.startswith('fan-'):
        channels = facts['STRAND_ORDER'] if light == 'fans' else [int(light[4:])]
        out = []
        for s, t, payload in box.rec.since('hub', seq):
            rgb = b''.join(rgb_of_rgbx(payload, 6 + 4 * facts['FAN_LEDS'][ch][0].i, len(facts['FAN_LEDS'][ch]))
                           for ch in channels)
            out.append((s, t, rgb))
        return out
    if light == 'deck-free-keys':           # cut out of the deck's twelve key colours, as a fan out of the hub's frames
        return [(s, t, b''.join(rgb[3 * k:3 * k + 3] for k in FREE_KEYS)) for s, t, rgb in box.rec.since('deck-keys', seq)]
    if light == 'deck-lcd':
        out = []
        from PIL import Image
        for s, t, jpeg in list(box.rec.lcd):
            if s > seq:
                img = Image.open(io.BytesIO(jpeg)).convert('RGB').reduce(16)
                out.append((s, t, img.tobytes()))
        return out
    return box.rec.since(light, seq)


# -- the control door ------------------------------------------------------------------------

class Control:
    """What e2e.py asks of the sandbox, as JSON over HTTP on the control port."""

    def __init__(self, box):
        self.box = box

    # -- driving the fake deck -----------------------------------------------------------
    def deck_input(self, reports):
        deck = self.box.FakeDeck
        with deck.arrived:
            deck.inputs.extend(reports)
            deck.arrived.notify_all()

    @staticmethod
    def _report(kind, values):
        return (bytes((0x01, kind, 0x00, 0x00)) + bytes(values)).ljust(512, b'\0')

    def key(self, key, times=1):
        """`times` presses of one key, queued together: they reach the deck's input
        thread one after another, however slowly the caller came round."""
        down = [0] * 12
        down[key] = 1
        self.deck_input([r for _ in range(times) for r in (self._report(0x00, down), self._report(0x00, [0] * 12))])
        return {'pressed': key, 'times': times}

    def dial(self, dial, turn=None, press=False, double=False):
        if turn:
            step = 1 if turn > 0 else -1
            values = [0, 0]
            values[dial] = step & 0xFF
            self.deck_input([self._report(0x03, [0x01] + values) for _ in range(abs(turn))])
            return {'turned': dial, 'by': turn}
        down = [0x00, 0, 0]
        down[1 + dial] = 1
        presses = 2 if double else 1
        self.deck_input([r for _ in range(presses) for r in (self._report(0x03, down), self._report(0x03, [0x00, 0, 0]))])
        return {'pressed': dial, 'times': presses}

    # -- marks and waits -------------------------------------------------------------------
    def mark(self):
        box = self.box
        with box.rec.lock:
            return {'seq': box.rec.seq, 'at': time.monotonic(), 'pictures': list(box.rec.picture_counts)}

    def expect(self, spec):
        """Wait until `spec` holds or its time runs out: {'ok', 'saw', 'after_s'}.
        A check over a whole stretch of time (WHOLE) is judged once, when its
        window has run out, never on its first good look."""
        kind = spec['kind']
        check = getattr(self, 'check_' + kind.replace('-', '_'))
        mark = spec.get('mark') or self.mark()
        within = float(spec.get('within_s', 3.0))
        start = time.monotonic()
        not_before = mark['at'] + float(spec.get('after_s', 0.0))
        deadline = max(start, not_before) + within
        while True:
            now = time.monotonic()
            if now >= not_before and (kind not in WHOLE or now >= deadline):
                try:
                    ok, saw = check(spec, mark)
                except Exception as error:       # a check's own fault is a finding, said plainly
                    ok, saw = False, f'the check itself failed: {error!r}'
                if ok or now >= deadline:
                    return {'ok': bool(ok), 'saw': saw, 'after_s': round(now - mark['at'], 3)}
                self.box.rec.wait(min(0.2, max(0.005, deadline - now)))
            elif now >= not_before:
                self.box.rec.wait(min(0.2, max(0.005, deadline - now)))
            else:
                time.sleep(min(0.05, not_before - now))

    # -- the checks: (holds?, what was seen) ---------------------------------------------------
    def _state_value(self, path):
        value = self.box.state.data
        for part in path.split('.'):
            value = value[part]
        return value

    def check_state(self, spec, mark):
        value = self._state_value(spec['path'])
        return value == spec['equals'], value

    def check_solid(self, spec, mark):
        """Every LED of the light's newest frame is this colour (within `tolerance`):
        one sent since the step before, or, for a light only sent what changes,
        whatever it shows now."""
        held = spec['light'] in HELD
        frames = light_frames(self.box, spec['light'], 0 if held else mark['seq'])
        if not frames:
            return False, 'nothing received since the step before' if not held else 'nothing ever received'
        rgb = frames[-1][2]
        want, tol = spec['color'], spec.get('tolerance', 1)
        seen = colors(rgb)
        bad = [c for c in seen if any(abs(a - b) > tol for a, b in zip(c, want))]
        said = (f'all {len(seen)} LEDs {list(seen[0])}' if not bad else
                f'{len(bad)} of {len(seen)} LEDs not {want}, e.g. {list(bad[0])}')
        return (bool(bad) if spec.get('not') else not bad), said

    def _freeze(self, mark):
        """(asked, settled) of the door's first freeze request since the step before:
        its record, and the sequence number after which it has settled, which is
        once the app's own Time Warp link (timewarp.Link) has the hub's answer and
        SETTLE_FRAMES fan frames have gone by. (None, None) without a request,
        (asked, None) while it has not settled."""
        rec = self.box.rec
        asked = next((e for e in rec.events_since(mark['seq'], 'door')
                      if any(int(fan.get('mode', 0)) for fan in (e[3] or {}).get('fans', ()))), None)
        if asked is None:
            return None, None
        answered = next((e for e in rec.events_since(asked[0], 'door-answered') if e[3].get('ok')), None)
        frames = rec.since('hub', answered[0]) if answered is not None else []
        return asked, (frames[SETTLE_FRAMES - 1][0] if len(frames) >= SETTLE_FRAMES else None)

    def check_still(self, spec, mark):
        """The light did not change at all from the moment the freeze settled (the
        hub answered the door's first freeze request since the step before, _freeze)
        to the end of the window: every frame byte for byte the same, at least
        `frames` of them. A fan in Time Warp sent one new number flashes
        (docs/TIMEWARP.md), so one change anywhere fails it. Judged when the window
        has run out (WHOLE)."""
        asked, settled = self._freeze(mark)
        if asked is None:
            return False, 'the door was never asked to freeze a fan'
        if settled is None:
            return False, 'the hub never answered the freeze, as far as the app knows'
        frames = [rgb for _, _, rgb in light_frames(self.box, spec['light'], settled)]
        n = int(spec.get('frames', 30))
        if len(frames) < n:
            return False, f'only {len(frames)} frames since the freeze settled'
        changes = sum(1 for a, b in zip(frames, frames[1:]) if a != b)
        return not changes, (f'the same bytes in all {len(frames)} frames since the freeze settled' if not changes else
                             f'{changes} changes among the {len(frames)} frames since the freeze settled')

    def check_made_up(self, spec, mark):
        """Every fan held in Time Warp got the make-up for its dimness (engine.warp_boost):
        its brightest byte, held, is about timewarp.GAIN (5) times the one on the frame
        before the freeze, as far as 255 lets it. 4 times is asked, for the theme moving
        between that frame and the picture. A fan that was already near 255, or dark, has
        no room and is left out; at least one fan must have room."""
        asked, settled = self._freeze(mark)
        if asked is None:
            return False, 'the door was never asked to freeze a fan'
        if settled is None:
            return False, 'the hub never answered the freeze, as far as the app knows'
        frames = self.box.rec.since('hub', 0)
        before = [payload for s, _, payload in frames if s < asked[0]]
        after = [payload for s, _, payload in frames if s > settled]
        if not before or not after:
            return False, 'no fan frame before the freeze, or none since it settled'
        leds = self.box.facts['FAN_LEDS']
        room, short = [], []
        for ch in self.box.facts['STRAND_ORDER']:
            first, count = 6 + 4 * leds[ch][0].i, len(leds[ch])
            was, held = max(rgb_of_rgbx(before[-1], first, count)), max(rgb_of_rgbx(after[-1], first, count))
            if 12 <= was < 230:
                room.append(f'fan {ch} {was} -> {held}')
                if held < min(245, 4 * was):
                    short.append(f'fan {ch} {was} -> {held}')
        if not room:
            return False, 'no fan had room for the make-up: nothing to judge'
        return not short, (f'made up: {", ".join(room)}' if not short else f'not made up: {", ".join(short)}')

    def check_moving(self, spec, mark):
        frames = light_frames(self.box, spec['light'], mark['seq'])
        n = int(spec.get('frames', 30))
        if len(frames) < n:
            return False, f'only {len(frames)} frames so far'
        tail = [rgb for _, _, rgb in frames[-n:]]
        changes = len({rgb for rgb in tail})
        return changes > 1, f'{changes} different frames among the last {n}'

    def check_level(self, spec, mark):
        """How bright the light is over its newest `frames` frames since the step before:
        its brightest byte in percent of full, at most `most`, at least `least`."""
        frames = [rgb for _, _, rgb in light_frames(self.box, spec['light'], mark['seq']) if rgb]
        n = int(spec.get('frames', 20))
        if len(frames) < n:
            return False, f'only {len(frames)} frames so far'
        percent = 100.0 * max(max(rgb) for rgb in frames[-n:]) / 255
        ok = ('most' not in spec or percent <= spec['most'] + 0.5) and ('least' not in spec or percent >= spec['least'])
        return ok, f'its brightest light at {percent:.0f} % of full over the newest {n} frames'

    def check_own_hub(self, spec, mark):
        """The made-up hub of the PC's own (OwnHub): who drives it (`mode`: 'the app' or
        'its own'), how often it was taken over since the app started (`taken`), what
        every one of its fans (`fans`) and its pump (`pump`) were last set to since it
        was, in percent, and a percent no fan of it was ever sent since the app started
        (`never`). A fan that was never set is one that is not at `fans`."""
        own = self.box.own
        fans = {channel: own['speeds'].get(channel) for channel in sorted(self.box.plugged) if channel != OWN_PUMP}
        saw = {'mode': own['mode'], 'taken': own['taken'], 'fans': {str(channel): percent for channel, percent in fans.items()},
               'pump': own['speeds'].get(OWN_PUMP), 'ever': list(own['ever'])}
        ok = (('mode' not in spec or saw['mode'] == spec['mode']) and ('taken' not in spec or saw['taken'] == spec['taken'])
              and ('fans' not in spec or set(fans.values()) == {spec['fans']})
              and ('pump' not in spec or saw['pump'] == spec['pump'])
              and ('never' not in spec or spec['never'] not in own['ever']))
        return ok, saw

    def check_frames(self, spec, mark):
        """At least `count` new frames reached the light (it is being driven)."""
        got = len(light_frames(self.box, spec['light'], mark['seq']))
        return got >= int(spec.get('count', 1)), f'{got} new frames'

    def check_theme(self, spec, mark):
        """The light's colours over `window_s` are the colours it showed in `theme`
        when the sandbox was calibrated, more than those of the theme it came
        from (`from`, or either other theme when none is named), by `gap`
        (theme_verdict). Beads and firefly share blues on some fans, so the map
        has each theme come from one that shares no colour with it (ember with
        either)."""
        target = spec['theme']
        rivals = [spec['from']] if spec.get('from') else [t for t in THEMES if t != target]
        refs = {t: self.box.refs.get(t, {}).get(spec['light']) for t in THEMES}     # all three, for the words
        if any(refs[t] is None for t in [target] + rivals):
            return False, f"no calibration for {spec['light']}"
        start = time.monotonic() - float(spec.get('window_s', 1.5))
        frames = seen(self.box, spec['light'], window(self.box, spec['light'], mark['seq'], start))
        if not frames:
            return False, 'nothing received in the window'
        return theme_verdict(signature(frames), refs, target, rivals, float(spec.get('gap', THEME_GAP)))

    def check_door(self, spec, mark):
        """The Time Warp door holds every fan (or `fans`) in `mode` (0 off,
        1 frozen, 2 clockwise, 3 counter), at `speed` when given, with single
        blades unless the step says `double` (double ones look wispy,
        docs/TIMEWARP.md); `double` null: either."""
        fans = spec.get('fans') or list(self.box.facts['STRAND_ORDER'])
        held = {ch: self.box.door.get(ch) for ch in fans}
        want_mode, want_speed, want_double = spec['mode'], spec.get('speed'), spec.get('double', False)
        bad = [ch for ch, s in held.items() if (s[0] if s else 0) != want_mode or
               (want_speed is not None and s and s[1] != want_speed) or
               (want_double is not None and bool(s and s[2]) != bool(want_double))]
        return not bad, ('every fan as asked' if not bad else
                         f'fans {bad} hold {[held[ch] for ch in bad][:4]} (mode, speed, double blades)')

    def check_events(self, spec, mark):
        """Events of one source since the step before: `equals` (their list),
        `count`, or `none`."""
        events = [what for _, _, _, what in self.box.rec.events_since(mark['seq'], spec['source'])]
        if spec['source'] == 'typist' and not spec.get('wakes', False):
            events = [e for e in events if e != 'wake']
        if 'equals' in spec:
            return events == spec['equals'], events
        if 'count' in spec:
            return len(events) == spec['count'], events
        if 'has' in spec:
            return spec['has'] in events, events
        return not events, events

    def check_launched(self, spec, mark):
        """The launcher was handed exactly LAUNCH and `command`, once, since the step
        before; without `command`, nothing at all (a refused try counts too)."""
        events = [what for _, _, _, what in self.box.rec.events_since(mark['seq'], 'launcher')]
        want = spec.get('command')
        if want is None:
            return not events, events or 'nothing launched'
        return events == [LAUNCH + list(want)], events or 'nothing launched'

    def check_saver(self, spec, mark):
        calls = [what[:4] for _, _, _, what in self.box.rec.events_since(mark['seq'], 'screensaver')]
        running = self.box.saver_fd is not None
        want_calls = spec.get('calls')
        ok = running == spec['running'] and (want_calls is None or len(calls) == want_calls)
        return ok, f"{'showing' if running else 'not showing'}; calls {calls}"

    def check_monitor(self, spec, mark):
        sets = [what[1] for _, _, _, what in self.box.rec.events_since(mark['seq'], 'monitor') if what[0] == 'set']
        want = spec.get('set')
        if want is None:
            return not sets, f'set {sets}' if sets else 'nothing set'
        return sets == [want], f'set {sets}' if sets else 'nothing set'

    def check_duty(self, spec, mark):
        """This PC's fans are all set to `percent`: every fan of the fans' hub was last sent it, and none
        less than the least a fan of such a hub is ever set to (OWN_FLOOR)."""
        box = self.box
        want = max(spec['percent'], OWN_FLOOR)
        sent = {channel: box.duty.get(channel) for channel in box.facts['STRAND_ORDER']}
        return set(sent.values()) == {want}, f'the fans were last sent {sorted(set(map(str, sent.values())))} %, for {want}'

    def check_deck(self, spec, mark):
        """The drawn deck's stills as the API hands them (GET /v1/deck)."""
        answer = self.box.telemetry.deck.answer()
        saw = {'present': answer['present'], 'page': answer['page'],
               'stills': [i for i, k in enumerate(answer['keys']) if k],
               'names': answer['names'], 'dials': answer['dials'], 'revision': answer['revision']}
        ok = True
        if 'page' in spec:
            ok &= answer['page'] == spec['page']
        if 'stills' in spec:
            ok &= saw['stills'] == spec['stills']
        if 'names' in spec:                     # the map writes "" for a key with no name (TOML has no null)
            ok &= answer['names'] == [name or None for name in spec['names']]
        if 'dials' in spec:
            ok &= all(answer['dials'].get(d, {}).get('value') == v for d, v in spec['dials'].items())
        if 'theme' in spec:
            want = self.box.refs.get(spec['theme'], {}).get('deck')
            ok &= want is not None and answer['revision'] == want
            saw['revision of ' + spec['theme']] = want
        if spec.get('same_as_mark'):
            ok &= answer['revision'] == mark.get('deck')
            saw['revision then'] = mark.get('deck')
        if spec.get('differs_from_mark'):
            ok &= answer['revision'] != mark.get('deck')
            saw['revision then'] = mark.get('deck')
        return ok, saw

    def check_pictures(self, spec, mark):
        """New pictures reached the fake deck's keys: at least `least` each for
        `keys`, at most `most` each for `quiet`."""
        counts = self.box.rec.picture_counts
        before = [0] * 12 if spec.get('ever') else mark['pictures']     # ever: since the sandbox began
        got = {k: counts[k] - before[k] for k in range(12)}
        ok = all(got[k] >= spec.get('least', 1) for k in spec.get('keys', ()))
        ok &= all(got[k] <= spec.get('most', 0) for k in spec.get('quiet', ()))
        return ok, {k: v for k, v in got.items() if v}

    def check_journal(self, spec, mark):
        lines = [line for seq, line in list(self.box.lines) if seq > mark['seq']]
        if 'has' in spec:
            return any(spec['has'] in line for line in lines), lines[-6:]
        if 'lacks' in spec:
            hits = [line for line in lines if spec['lacks'] in line]
            return not hits, hits[:6] or 'nothing of it'
        return True, lines[-6:]

    def check_open(self, spec, mark):
        """Which of the engine's devices are open: `open` and `closed` lists."""
        peripherals = self.box.peripherals
        is_open = {name: p.dev is not None for name, p in peripherals.items()}
        ok = all(is_open.get(n) for n in spec.get('open', ())) and not any(is_open.get(n) for n in spec.get('closed', ()))
        return ok, is_open

    def check_integrated(self, spec, mark):
        """Whose hub the app drives now (`held`) or has handed back (`back`): `fans`, the fans' hub."""
        held = dict(self.box.integrated)
        ok = all(held.get(n) for n in spec.get('held', ())) and not any(held.get(n) for n in spec.get('back', ()))
        return ok, held

    def check_pad(self, spec, mark):
        """Whether the mousepad was handed back to its own lighting (`is`: 'handed back') or
        taken again ('taken') since the step before: the app tells the pad, and the made-up
        pad says each as it is told."""
        back = spec['is'] == 'handed back'
        events = [what for _, _, _, what in self.box.rec.events_since(mark['seq'], 'mousepad')]
        return ('handed back to its own lighting' if back else 'taken') in events, events

    def check_towers(self, spec, mark):
        """The same of the light towers: handed back to their own lighting or taken again since
        the step before, as the made-up controller says each as it is told."""
        back = spec['is'] == 'handed back'
        events = [what for _, _, _, what in self.box.rec.events_since(mark['seq'], 'light-towers')]
        return ('handed back to their own lighting' if back else 'taken') in events, events

    def check_mouse(self, spec, mark):
        """The same of the mouse: handed back to its own lighting or taken again since the
        step before: the app tells the mouse, and the made-up mouse says each as it is told."""
        back = spec['is'] == 'handed back'
        events = [what for _, _, _, what in self.box.rec.events_since(mark['seq'], 'mouse')]
        return ('handed back to its own lighting' if back else 'taken') in events, events

    def check_quiet_network(self, spec, mark):
        """Nothing but the sandbox's own ports: the guard would have ended the
        process; here, that the beat has no caller and the API lists no slave."""
        slaves = self.box.slaves
        callers = len(getattr(slaves, '_callers', {}) or {})
        machines = slaves.report()
        return callers == 0 and machines == [], f'{callers} callers, machines {machines}'

    # -- readiness, reset, calibration ------------------------------------------------------
    def lights(self):
        """The lights of the made-up PC that the checks look at, by the parts it has: each
        part's own, and `own-hub` for a hub the app drives itself."""
        box, parts = self.box, self.box.parts
        lights = ['fans'] + [f'fan-{ch}' for ch in box.facts['STRAND_ORDER']] if 'twelve-fans' in parts else []
        for part, its in (('galleon-100-sd', ['keyboard']), ('nightsword-rgb', ['mouse']), ('mm700-rgb', ['mousepad']),
                          ('st100-rgb', ['headset-stand']), ('galleon-100-sd-deck', ['deck-free-keys', 'deck-rings', 'deck-lcd']),
                          ('it8297-strip', ['case-strip']), ('trident-z-rgb-ddr4', ['ram-0', 'ram-1']),
                          ('x570-aorus-xtreme', ['board']), ('lt100-starter-kit', ['light-towers']),
                          ('icue-link-hub', ['own-hub']), ('it8297-fans', ['plug-fans'])):
            if part in parts:
                lights += its
        return lights

    def ready(self):
        """Whether every device of the made-up PC's parts is open and lit, and what is
        still missing."""
        box, parts = self.box, self.box.parts
        missing = []
        if box.ctl is None or box.state is None or box.telemetry is None:
            return {'ready': False, 'missing': ['the engine']}
        for name, part in (('keyboard', 'galleon-100-sd'), ('deck', 'galleon-100-sd-deck'), ('mouse', 'nightsword-rgb'),
                           ('headset-stand', 'st100-rgb'), ('mousepad', 'mm700-rgb'),
                           ('light-towers', 'lt100-starter-kit')):        # each device by its part
            p = box.peripherals.get(name)
            if part in parts and (p is None or p.dev is None):
                missing.append(name)
        if 'twelve-fans' in parts:
            if box.hub_link is None or box.hub_link.client is None:
                missing.append('the fans (hub)')
            fps = box.telemetry.data.get('engine', {}).get('target_fps')
            if fps != box.facts['engine'].PACED_FPS:
                missing.append(f'pacing at {box.facts["engine"].PACED_FPS} fps (now {fps})')
        busy = [t.name for t in threading.enumerate() if t.name in ('deck-icons', 'deck-backdrops', 'warp-keys', 'pad-keys')]
        missing += [f'{name} still building' for name in busy]
        if 'galleon-100-sd-deck' in parts:
            answer = box.telemetry.deck.answer()
            stills = [i for i, k in enumerate(answer['keys']) if k]
            if answer['page'] != 'main' or stills != MAIN_STILLS:
                missing.append(f"the deck's stills (page {answer['page']}, stills on {stills})")
        mine = self.lights()
        for light in ('case-strip', 'ram-0', 'ram-1', 'board', 'keyboard', 'mouse', 'mousepad', 'headset-stand', 'light-towers'):
            if light in mine and not box.rec.counts.get(light):
                missing.append(light)
        if 'icue-link-hub' in parts:                # taken by the app, and lit by a theme: no longer the keeper's still colour
            newest = box.rec.latest('own-hub')
            if box.own['mode'] != 'the app':
                missing.append('the hub of its own, taken by the app')
            elif newest is None or newest[2] == OWN_STILL * (len(newest[2]) // 3):
                missing.append('the hub of its own, lit by the theme')
        if 'it8297-fans' in parts:                  # the fans on the chip's plug, lit by a theme: no longer the keeper's still colour
            newest = box.rec.latest('plug-fans')
            if newest is None or newest[2] == OWN_STILL * PLUG_LIGHTS:
                missing.append("the fans on the chip's plug, lit by the theme")
        return {'ready': not missing, 'missing': missing, 'guard': getattr(box, 'guarded', None)}

    def reset(self, settle=True):
        """Back to the known state between features: the theme beads at 100 %,
        the fans at 50 % with the dial on this PC alone, no light set through
        the API, Time Warp and Tornado Mode off, the main page on the deck, the
        fakes as at the start (screen saver not showing, monitor lit), the keys'
        wait times over.
        Returns once the lights have settled into it."""
        box, facts = self.box, self.box.facts
        ctl, state = box.ctl, box.state
        warp_page, numpad = facts['warp_page'], facts['numpad']
        with state.lock:
            changed_scene = state.data['scene'] != 'beads'
            changed_level = state.data['brightness_percent'] != 100
            held = ctl.warp.choice is not None
            ctl.warp = warp_page.Warp()
            ctl.pad, ctl.pad_left = numpad.Pad(), float('-inf')
            ctl.picker, ctl.picker_left = type(ctl.picker)(), float('-inf')     # the theme page shut, its wait after Back over
            if facts['tornado'] is not None:
                ctl.storm, ctl.down, ctl.before, ctl.storm_keys = facts['tornado'].OFF, [None, None], [None, None], False
                state.blow(False)
            box.second = False
            ctl.way_shown = ctl.way_at = ctl.press_at = None
            ctl.pressed = {}
            ctl.shortcuts.last = {}
            ctl.monitor.last, ctl.monitor._dark, ctl.monitor._checked = float('-inf'), False, -1.0
            ctl.screensaver.last = ctl.screensaver.started = float('-inf')
            ctl.screensaver._checked = -1.0
            new = json.loads(json.dumps(state.data))
            new.update(scene='beads', brightness_percent=100, fan_percent=50, fans={}, lighting={},
                       fan_dial={'way': 'pc1', 'pc1': 50, 'pc2': 50, 'sync': 50})
            if new != state.data:
                state.commit(new)
        if box.saver_fd is not None:
            os.close(box.saver_fd)
            box.saver_fd = None
        box.monitor_mode = 0
        if box.presses is not None:
            with box.presses.lock:
                box.presses.allowance, box.presses.at = float(box.presses.burst), box.presses.clock()
        if not settle:
            return {'reset': True}
        deadline = time.monotonic() + 20
        wait_s = 0.0
        if changed_scene:
            wait_s = max(wait_s, facts['engine'].SWITCH_S + 0.3)
        if held:
            wait_s = max(wait_s, 1.6)
        if mapped(box.parts) and (changed_scene or changed_level):     # its fade begins later and lasts longer (OWN_SETTLE_S)
            wait_s = max(wait_s, OWN_SETTLE_S)
        end = time.monotonic() + wait_s
        while time.monotonic() < end:
            time.sleep(0.05)
        known = box.refs.get('beads', {}).get('deck')       # the deck's stills in the known state, once calibrated
        began, waited_for = time.monotonic(), set()
        while time.monotonic() < deadline:
            r = self.ready()
            door_quiet = all((s or (0,))[0] == 0 for s in box.door.values())
            stills = known is None or box.telemetry.deck.answer()['revision'] == known
            if r['ready'] and door_quiet and stills:
                return {'reset': True, 'waited_s': round(wait_s, 2), 'then_s': round(time.monotonic() - began, 2),
                        'waited_for': sorted(waited_for)}
            waited_for.update(r['missing'] + ([] if door_quiet else ['the door to let go']) +
                              ([] if stills else ["the deck's stills of the known state"]))
            box.rec.wait(0.2)
        return {'reset': False, 'missing': self.ready()['missing'], 'door': box.door,
                'deck': {'revision': box.telemetry.deck.answer()['revision'], 'known': known}}

    def calibrate(self, window_s=2.5):
        """Each theme's own colours on every light, taken from the sandbox itself:
        the theme set as the API sets it, its switch left to finish, then a
        window of every light's frames; and the drawn deck's stills' revision.
        The lights of a PC's own map (OWN_LIGHTS) are watched on, from the same
        moment, for OWN_WINDOW_S in all."""
        box, facts = self.box, self.box.facts
        lights = self.lights()
        settle = max(facts['engine'].SWITCH_S + 1.2, OWN_SETTLE_S if mapped(box.parts) else 0.0)
        for theme in THEMES:
            box.state.controls({'scene': theme})
            time.sleep(settle)
            mark = self.mark()
            time.sleep(window_s)
            box.refs[theme] = {light: signature(seen(box, light, window(box, light, mark['seq'], mark['at'])))
                               for light in lights}
            # The two RAM sticks trade their two colours one LED at a time, and rest with each stick
            # all in one of them: a window that falls in such a rest sees one colour on a stick, and
            # that stick then fails every later check that finds it holding the other (seen
            # once: "in firefly's colours 0.19", one LED of five). The two together always
            # show both, so a theme's colours on either stick are what both showed.
            if 'ram-0' in lights:
                box.refs[theme]['ram-0'] = box.refs[theme]['ram-1'] = signature(
                    [rgb for stick in ('ram-0', 'ram-1') for rgb in window(box, stick, mark['seq'], mark['at'])])
            answer = box.telemetry.deck.answer()
            box.refs[theme]['deck'] = answer['revision'] if answer['page'] == 'main' else None
            mapped_lights = [light for light in lights if light in OWN_LIGHTS]
            if mapped_lights and OWN_WINDOW_S > window_s:
                time.sleep(max(0.0, mark['at'] + OWN_WINDOW_S - time.monotonic()))
                for light in mapped_lights:
                    box.refs[theme][light] = signature(seen(box, light, window(box, light, mark['seq'], mark['at'])))
        box.state.controls({'scene': 'beads'})
        separation = {}
        for light in lights:
            row = {}
            for a in THEMES:
                for b in THEMES:
                    if a < b:
                        row[f'{a}-{b}'] = round(distance(box.refs[a][light], box.refs[b][light]), 3)
            separation[light] = row
        dark = {theme: [light for light in lights if box.refs[theme][light] is None] for theme in THEMES}
        return {'separation': separation, 'dark': {t: d for t, d in dark.items() if d},
                'deck': {t: box.refs[t]['deck'] for t in THEMES}}

    def snapshot(self):
        """Everything worth a look after a failure, as plain data."""
        box = self.box
        last = {}
        for light in ['fans', 'keyboard', 'mouse', 'mousepad', 'headset-stand', 'deck-keys', 'deck-rings',
                      'case-strip', 'ram-0', 'ram-1', 'board', 'own-hub', 'plug-fans']:
            frames = light_frames(box, light, max(0, box.rec.seq - 400))
            if frames:
                seen = colors(frames[-1][2])
                last[light] = seen if len(seen) <= 16 else seen[:16] + [f'... {len(seen)} LEDs']
        events = [(source, what) for _, _, source, what in list(box.rec.events)[-40:]]
        return {'state': json.loads(json.dumps(box.state.data)) if box.state else None,
                'deck': {k: v for k, v in box.telemetry.deck.answer().items() if k != 'keys'} if box.telemetry else None,
                'pc': box.pc, 'parts': box.parts, 'own': box.own,
                'door': box.door, 'duty': box.duty, 'last_frames': last, 'events': events,
                'journal': [line for _, line in list(box.lines)[-40:]]}

    def deck_picture(self):
        """The fake deck as it stands: its screen over its twelve keys, as a PNG."""
        from PIL import Image
        box = self.box
        canvas = Image.new('RGB', (720, 384 + 4 * 200 + 40), (12, 12, 14))
        if box.rec.lcd:
            canvas.paste(Image.open(io.BytesIO(box.rec.lcd[-1][2])).convert('RGB'), (0, 0))
        for key in range(12):
            row, col = divmod(key, 3)
            x, y = 60 + col * 220, 384 + 40 + row * 200
            pictures = box.rec.pictures.get(key)
            color = box.deck_keys[key]
            img = Image.new('RGB', (160, 160), color)
            if pictures and (box.ctl is None or key not in self._colored_keys()):
                try:
                    img = Image.open(io.BytesIO(pictures[-1][2])).convert('RGB')
                except Exception:
                    pass
            canvas.paste(img, (x, y))
        out = io.BytesIO()
        canvas.save(out, 'PNG')
        return out.getvalue()

    def _colored_keys(self):
        answer = self.box.telemetry.deck.answer()
        return {i for i, k in enumerate(answer['keys']) if not k} if answer['present'] else set(range(12))


def serve_control(box, control):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _reply(self, value, status=200, kind='application/json'):
            data = value if isinstance(value, bytes) else json.dumps(value, default=str).encode()
            self.send_response(status)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == '/ready':
                self._reply(control.ready())
            elif self.path == '/mark':
                self._reply(control.mark() | {'deck': box.telemetry.deck.answer()['revision'] if box.telemetry else None})
            elif self.path == '/snapshot':
                self._reply(control.snapshot())
            elif self.path == '/deck.png':
                self._reply(control.deck_picture(), kind='image/png')
            else:
                self._reply({'error': 'no such door'}, 404)

        def do_POST(self):
            length = int(self.headers.get('Content-Length') or 0)
            body = json.loads(self.rfile.read(length)) if length else {}
            try:
                if self.path == '/key':
                    self._reply(control.key(int(body['key']), int(body.get('times', 1))))
                elif self.path == '/dial':
                    self._reply(control.dial(int(body['dial']), body.get('turn'), body.get('press', False),
                                             body.get('double', False)))
                elif self.path == '/expect':
                    self._reply(control.expect(body))
                elif self.path == '/second':
                    box.second = bool(body['on'])
                    self._reply({'second': box.second})
                elif self.path == '/reset':
                    self._reply(control.reset(body.get('settle', True)))
                elif self.path == '/calibrate':
                    self._reply(control.calibrate(float(body.get('window_s', 2.5))))
                elif self.path == '/lighting':        # harness setup: lights set as the API sets them
                    self._reply({'desired': box.state.lighting(body)['lighting']})
                else:
                    self._reply({'error': 'no such door'}, 404)
            except Exception as error:
                self._reply({'error': repr(error), 'trace': traceback.format_exc()}, 500)

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    server = Server(('127.0.0.1', box.ports['control']), Handler)
    threading.Thread(target=server.serve_forever, args=(0.2,), name='control-door', daemon=True).start()
    return server


class Lines(io.TextIOBase):
    """The app's printed lines: on to its journal file, and kept (numbered in the
    records' sequence) for the journal checks."""

    def __init__(self, box, stream):
        self.box, self.stream, self.part = box, stream, ''
        self.lock = threading.Lock()

    def write(self, text):
        with self.lock:
            self.stream.write(text)
            self.part += text
            while '\n' in self.part:
                line, self.part = self.part.split('\n', 1)
                with self.box.rec.lock:
                    self.box.lines.append((self.box.rec._next(), line))
        return len(text)

    def flush(self):
        self.stream.flush()


def final_record(box, code):
    """What the app left when it stopped, for e2e.py's last checks (final.json): its
    exit code; every event the fakes still hold, each with its number in the records'
    sequence, so that e2e.py counts as the stop's own only those after the mark it took
    as the stop began (a keyboard handed back in a feature before it is not the stop's
    hand-back); whether the app still drives the fans' hub, the Time Warp its fans hold and the
    board's sections as the stop left them; and every frame the keyboard was sent, all
    run long, counted by its size or by what it had where a colour frame says so
    (KeyboardFrames). And which PC was made up, with its parts, and the made-up hub of
    its own as the stop left it: who drives it, and what its fans were last set to. And
    what the made-up mouse pad counted all run long, where the PC has one (`pad`,
    MadeUpPad), and the same of the mouse (`mouse`, MadeUpMouse)."""
    with box.rec.lock:
        events = [[seq, source, what] for seq, _, source, what in box.rec.events]
    sizes = dict(box.keyboard.sizes)        # copied at once: a keyboard thread that outlived the stop may still add
    return {'code': code, 'events': events, 'integrated': box.integrated, 'door': box.door,
            'board_mode': box.board_mode, 'keyboard_frames': {str(size): count for size, count in sizes.items()},
            'pc': box.pc, 'parts': box.parts, 'own': box.own, 'pad': box.pad, 'mouse': box.mouse, 'towers': box.towers}


def guard_on(args, sandbox, ports):
    """Install this file's guard, always: what guards this process, or None. The
    suite's guard (`--guard sandbox`, put on the path by e2e.py from the judge's own
    folder, never the tree under test) can only add to it, never stand in for it:
    a guard that is missing, stale or switched off must not leave the app unguarded."""
    install_guard(sandbox, ports, 'exit', sandbox / 'guard.log')
    mine = f"fakes.py's guard (ports {', '.join(map(str, sorted(ports)))})"
    if args.guard == 'mine':
        return mine
    loaded = sys.modules.get('sitecustomize')
    where = getattr(loaded, '__file__', None) or ''
    if where and 'sandbox' in Path(where).resolve().parts and getattr(loaded, 'INSTALLED', False):
        return f"{mine}, with the suite's guard armed as well ({where})"
    return None                     # the suite's was asked for and is not there, or not armed: nothing runs


def run_app(args):
    sandbox = Path(args.dir).resolve()
    ports = dict(part.split('=') for part in args.ports.split(','))
    ports = {name: int(port) for name, port in ports.items()}
    guarded = guard_on(args, sandbox, ports.values())
    print(f'fakes: the guard: {guarded}', flush=True)
    if guarded is None:
        return 3
    global TREE
    tree = TREE = Path(args.tree).resolve()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(tree))
    box = Box(sandbox, ports)
    box.guarded = guarded
    box.pc, box.parts, box.plugged = args.pc, list(PCS[args.pc]['parts']), OWN_HUBS.get(args.pc, OWN_PLUGGED)
    on_shelf = mod('parts', tree).SHELF
    box.parts = [part for part in box.parts if part in on_shelf]   # a part from after the tree is not made up for it
    sys.stdout = Lines(box, sys.stdout)
    sys.stderr = Lines(box, sys.stderr)
    facts = patch_app(box, tree)
    app = mod('app', tree)
    box.facts = facts
    control = Control(box)
    door = serve_control(box, control)
    own = sandbox / 'state' / 'rgb'
    own.mkdir(parents=True, exist_ok=True)
    if not (own / 'config.json').exists():
        (own / 'config.json').write_text(json.dumps(PCS[args.pc], indent=1) + '\n')
        (own / 'config.json').chmod(0o600)
    if 'icue-link-hub' in box.parts and not (own / 'devices.json').exists():        # its map, as a person would have made it
        placed = {name: entry for name, entry in OWN_MAP['devices'].items() if int(name.split('-')[1]) in box.plugged}
        (own / 'devices.json').write_text(json.dumps(dict(OWN_MAP, devices=placed), indent=1, sort_keys=True) + '\n')
    if 'it8297-fans' in box.parts and not (own / 'devices.json').exists():          # the plug's fans' map, the same way
        (own / 'devices.json').write_text(json.dumps(PLUG_MAP, indent=1, sort_keys=True) + '\n')
    sys.argv = ['ledlab', '--port', str(ports['api']), '--state-dir', str(own)]
    code = app.main()
    (sandbox / 'final.json').write_text(json.dumps(final_record(box, code), default=str))
    door.shutdown()
    sys.stdout.flush()
    sys.stderr.flush()
    return code


def run_viewer(args):
    sandbox = Path(args.dir).resolve()
    api_port = int(args.api_url.rsplit(':', 1)[1].strip('/'))
    guarded = guard_on(args, sandbox, (args.port, api_port))
    print(f'fakes: the guard: {guarded}', flush=True)
    if guarded is None:
        return 3
    global TREE
    tree = TREE = Path(args.tree).resolve()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(tree))
    package = importlib.import_module(app_files.package(tree) or 'ledlab')
    if not Path(package.__file__).resolve().is_relative_to(tree):
        raise SystemExit(f'{package.__name__} came from {package.__file__}, not from {tree}')
    fan_map = mod('fan_map', tree)
    sys.argv = ['fan_map', '--port', str(args.port), '--api-url', args.api_url]
    fan_map.main()
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = parser.add_subparsers(dest='what', required=True)
    one = sub.add_parser('app', help='the app on fake devices')
    one.add_argument('--dir', required=True)
    one.add_argument('--tree', default=str(CHECKOUT))
    one.add_argument('--ports', required=True, help='api=P,control=P')
    one.add_argument('--guard', choices=('mine', 'sandbox'), default='mine')
    one.add_argument('--pc', choices=sorted(PCS), default='first', help='which PC is made up (PCS): `first`, the one with every part, unless said')
    two = sub.add_parser('viewer', help='the case viewer, pointed at the sandbox app')
    two.add_argument('--dir', required=True)
    two.add_argument('--tree', default=str(CHECKOUT))
    two.add_argument('--port', type=int, required=True)
    two.add_argument('--api-url', required=True)
    two.add_argument('--guard', choices=('mine', 'sandbox'), default='mine')
    args = parser.parse_args(argv)
    return run_app(args) if args.what == 'app' else run_viewer(args)


if __name__ == '__main__':
    sys.exit(main())
