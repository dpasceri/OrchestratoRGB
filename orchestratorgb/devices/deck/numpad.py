"""The deck's number pad page: which key does what, the page as a value, the
way a key gets typed, and the players that draw it.

The keyboard (GALLEON 100 SD) has a Stream Deck where a number pad would be.
The top-left key of the main page (KEY) opens the page, which then has all
twelve keys until Back:

      7    | 8 | 9
      4    | 5 | 6
      1    | 2 | 3
      back | 0 | .

a number pad's own three columns; Back stands in the left half of its wide 0.

Typing is the one thing here the rest of the app must never grow into, so it
is fenced on every side (docs/HARDWARE.md, "The number pad and typing"):

- The app cannot type. A key of the page is handed to the typist, a helper
  outside the app that can type 0 to 9 and the full stop and nothing else
  (deploy/numpad/rgb_numpad.py). Typer is the whole of the app's side: one
  small message a key, never a held key, never anything but CHARS.
- Only a press on the real deck types. Controls calls Typer from its handler
  of the deck's own key events and from nowhere else; a press from the case
  viewer's drawn deck (Controls.remote) has no name for a key of this page
  (deck_press.KEYS has none, and no hop would pass one), so nothing that comes
  in over the network can type.
- The app says, keeps and sends nothing of what is typed. No digit is printed,
  counted, put in the API or on the stream: the journal says only that the
  page went on or off. The page's pictures stand still (a key's `steady` tag
  is its sign and the theme, never a press), so the drawn deck shows the page
  and never a press on it. The only trace of a press is the time its key went
  down, kept while its squeeze shows on the real deck (PRESS_S, a fifth of a
  second): the deck's output thread lets it go at its first pass after that
  (Controls.pad_settled), whether another key comes or not. The pictures the
  page has drawn are kept in the order they were first made and never moved
  for being used (_Still), so their order says nothing of the keys pressed.
- A key types only once the deck has drawn the page (Controls.pad_shown): a
  slow or hung deck that still shows the main page types nothing.
- Without the typist the page still opens, its keys asleep, and types nothing.

What none of this can do: keep the digits from a program that already runs as
the owner. The deck's presses come in over a USB node the app's user may read
(or the app could not read the deck), and so may every program of that user.

Pad is the page as one value, never changed once made, like warp_page.Warp:
Controls (the deck's input thread) replaces it whole on a press, the deck's
output thread reads whole ones. It lives in memory only, so after a restart
the main page shows.
"""
from collections import OrderedDict, namedtuple
import os
import socket
import stat
import struct
import time
from types import MappingProxyType

from . import pad_keys
from .deck import KEYS
from .deck_icons import PRESS_S, _asleep
from .warp_page import FLIP_KEYS, _Keys

KEY = 0                         # on the main page: opens this one
BACK = 9                        # on the page: leaves it
# the page's keys that type: key -> its character
CHARS = MappingProxyType({0: '7', 1: '8', 2: '9',
                          3: '4', 4: '5', 5: '6',
                          6: '1', 7: '2', 8: '3',
                          10: '0', 11: '.'})
GUARD_S = 0.35                  # the page types nothing this long after it opens: a second
                                # press of the key that opened it must not type the 7 now under it
QUIET_S = 1.0                   # after Back the main page's keys act only once the deck has had
                                # no press this long: a slip onto Back (it stands in the wide 0)
                                # must not turn the digits that follow into the main page's keys
                                # (the app launchers, the monitor's sleep, the screen saver, a theme)
_NO_PRESSES = MappingProxyType({})

# -- the typist's door (deploy/numpad/rgb_numpad.py; a test ties these to it) ----
SOCKET = '/run/rgb-numpad.sock'
MESSAGE = struct.Struct('<BQ')  # a key (or WAKE), this PC's CLOCK_BOOTTIME in ns: typed at once or never
WAKE = ord('?')                 # types nothing: starts the typist before the first key
TYPED = frozenset(CHARS.values())
READY_EVERY_S = 1.0             # how often the door and the typist's keyboard are looked at
DEVICES = '/proc/bus/input/devices'             # the kernel's list of input devices: names, no events
KEYBOARD = b'N: Name="RGB number pad"\n'        # the typist's keyboard in it (rgb_numpad.NAME)


def clock():
    """This PC's time since it started, sleep included, in ns: the typist reads
    the same clock, so a message that waited through a suspend is old."""
    return time.clock_gettime_ns(time.CLOCK_BOOTTIME)


class Pad(namedtuple('Pad', 'page since pressed', defaults=(False, 0.0, _NO_PRESSES))):
    """page: the page is on the keys. since: when it opened. pressed: the
    page's own key presses (key -> monotonic time) for their squeeze, empty
    again once the page closes."""
    __slots__ = ()

    def opened(self, now):
        return Pad(True, now)

    def press(self, key, now):
        """A key of the real deck pressed on the page: (the next Pad, the
        character to type or None)."""
        if key == BACK:
            return Pad(), None
        char = CHARS.get(key)
        if char is None or now - self.since < GUARD_S:
            return self, None
        # only the presses whose squeeze still shows are kept: never a history of keys
        pressed = {k: at for k, at in self.pressed.items() if now - at < PRESS_S}
        pressed[key] = now
        return self._replace(pressed=MappingProxyType(pressed)), char

    def settled(self, now):
        """This Pad without the presses whose squeeze is over: itself when there is
        none to let go."""
        if all(now - at < PRESS_S for at in self.pressed.values()):
            return self
        kept = {k: at for k, at in self.pressed.items() if now - at < PRESS_S}
        return self._replace(pressed=MappingProxyType(kept) if kept else _NO_PRESSES)


class NoTyper:
    """No typist: nothing is ever typed. What Controls has unless it is handed
    a Typer, so a test, a tool or a second engine can never type into the
    owner's desktop by pressing keys."""

    def tap(self, char):
        return False

    def wake(self):
        return False

    def ready(self, now=None):
        return False


class Typer:
    """The app's whole way to type: one message to the typist's door a key.
    Never blocks (the deck's input thread calls it) and never raises; a message
    that cannot be handed over is lost, not kept for later."""

    def __init__(self, path=SOCKET, devices=DEVICES):
        self.path, self.devices = path, devices
        self.sock = None
        self._ready = (float('-inf'), False)

    def _send(self, byte):
        try:
            if self.sock is None:
                self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM | socket.SOCK_NONBLOCK | socket.SOCK_CLOEXEC)
            self.sock.sendto(MESSAGE.pack(byte, clock()), self.path)
            return True
        except OSError:
            return False

    def tap(self, char):
        """Have char typed once; True when it was handed over. Only TYPED."""
        return char in TYPED and self._send(ord(char))

    def wake(self):
        """Start the typist if it sleeps, so its keyboard is there before the first key."""
        return self._send(WAKE)

    def ready(self, now=None):
        """The typist's door is there, this app may write to it, and the
        typist's keyboard exists (looked at once every READY_EVERY_S). Only for
        how the keys look: a press is handed over whatever this says."""
        now = time.monotonic() if now is None else now
        at, ready = self._ready
        if now - at >= READY_EVERY_S:
            try:
                ready = stat.S_ISSOCK(os.stat(self.path).st_mode) and os.access(self.path, os.W_OK)
                if ready:
                    with open(self.devices, 'rb') as listed:
                        ready = KEYBOARD in listed.read()
            except OSError:
                ready = False
            self._ready = (now, ready)
        return ready


def warm():
    """Make the pictures ahead of the first flip (engine.Deck starts it)."""
    pad_keys.warm()


class _Still(OrderedDict):
    """The page's pictures, in the order they were first made. Using one moves
    nothing: an order kept by use would be the order the page's keys were pressed."""

    def move_to_end(self, key, last=True):
        pass


class _PadPictures(_Keys):
    """What DoorKey and PageKeys share: a tag is ('pad', family, label, awake),
    its picture the family's own, asleep while the typist is not there. Its
    pictures are kept as made (_Still), never by use."""

    def __init__(self):
        super().__init__()
        self.drawn, self.cache = _Still(), _Still()

    def _kept(self, tag):
        """A steady picture, made once and kept: the page has 23 a family (its twelve signs,
        awake and asleep, Back always awake), 69 for the project's three, and the key that
        opens it one a family, so none is ever dropped (_Keys drops the oldest past 64) and
        made again at the end, which would put the keys pressed in order."""
        img = self.drawn.get(tag)
        if img is None:
            img = self.drawn[tag] = self._make(tag)
        return img

    def _call(self, tag):
        _, family, label, awake = tag
        img = pad_keys.picture(family, label)
        return img if awake else _asleep(img)


class DoorKey(_PadPictures):
    """The key on the main page that opens the page, in the theme's family."""

    def __init__(self, key=KEY):
        super().__init__()
        self.key = key

    def ready_keys(self):
        return {self.key}

    def pictures(self, scene, k, now, pressed):
        """{key: jpeg} when its picture changed. pressed: Controls.pressed, the
        main page's presses."""
        tag = ('pad', pad_keys.style(scene), 'door', True)
        self.steady[self.key] = tag
        out = {}
        self._show(out, self.key, tag, k, now - pressed.get(self.key, -10.0))
        return out


class PageKeys(_PadPictures):
    """The page's twelve keys: the eleven that type and Back, each a steady
    picture of the theme's family. Nothing a key shows standing depends on a
    press: `steady` is its sign, the family and whether the typist is there."""

    def __init__(self):
        super().__init__()
        self.behind = False               # the last pass stopped at its limit: keys still to come

    def pictures(self, pad, scene, ready, k, now, limit=None):
        """{key: jpeg} for the page's keys whose picture changed. pad:
        Controls.pad; scene: the lights' scene; ready: the typist is there; k:
        the brightness the keys get. limit: at most this many, in key order (a
        page flip rolling in), the rest on the next passes."""
        family, out = pad_keys.style(scene), {}
        self.behind = False
        for key in range(KEYS):
            if limit is not None and len(out) >= limit:
                self.behind = True
                break
            if key == BACK:
                tag = ('pad', family, 'back', True)     # Back always works
            else:
                tag = ('pad', family, CHARS[key], bool(ready))
            self.steady[key] = tag
            self._show(out, key, tag, k, now - pad.pressed.get(key, -10.0))
        return out


__all__ = ['BACK', 'CHARS', 'DoorKey', 'FLIP_KEYS', 'KEY', 'NoTyper', 'Pad', 'PageKeys', 'Typer', 'warm']
