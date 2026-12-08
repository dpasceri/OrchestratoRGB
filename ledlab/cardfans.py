"""The graphics cards' fans in Tornado Mode: this app's side of it.

Tornado Mode (tornado.py) puts every fan at its most, the graphics cards' too. The
cards let nobody but root touch their fans, and this app is not root. So it asks a
small helper that is (deploy/cardfans/rgb_cardfans.py, installed once by the owner
with deploy/install-cardfans.sh), and all that helper can be asked is to make the
cards' fans blow and to stop: a message carries no number. While Tornado Mode blows
this sends BLOW once a second; the helper puts the cards back by itself when that
stops coming, so an app that dies in the middle leaves no card blowing.

Without the helper nothing here does anything, and Tornado Mode is every other fan.
A test or a tool has NoCards unless it is handed Cards, as with the number pad's
typist.

What the app can never do through this: slow a card's fans (the helper only ever
raises their slowest speed, and the card refuses less than its own least), or reach
anything but those fans.
"""
import os
import socket
import stat
import struct
import time

SOCKET = '/run/rgb-cardfans.sock'       # the helper's door (deploy/cardfans/rgb-cardfans.socket)
MESSAGE = struct.Struct('<BQ')          # BLOW, REST or WAKE; this machine's time since boot in ns
BLOW, REST, WAKE = ord('!'), ord('.'), ord('?')
EVERY_S = 1.0                           # a BLOW this often while Tornado Mode blows (the helper lets go after 5 s without)
LOOK_S = 0.1                            # how often run() looks whether Tornado Mode went on or off
READY_EVERY_S = 2.0                     # how often ready() looks whether the door is there


def clock():
    """The time since boot in ns, sleep included: what the helper measures a message's age by."""
    return time.clock_gettime_ns(time.CLOCK_BOOTTIME)


class NoCards:
    """No helper: no card's fans are ever moved."""

    def blow(self):
        return False

    def rest(self):
        return False

    def ready(self, now=None):
        return False


class Cards:
    """The app's whole way to the cards' fans: a message to the helper's door. Never
    blocks and never raises; a message that cannot be handed over is lost."""

    def __init__(self, path=SOCKET):
        self.path = path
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

    def blow(self):
        """The cards' fans to their most, for the next few seconds; True when it was handed over."""
        return self._send(BLOW)

    def rest(self):
        """The cards' fans their own again, now."""
        return self._send(REST)

    def ready(self, now=None):
        """The helper's door is there and this app may write to it (looked at once
        every READY_EVERY_S). Only for what Tornado Mode's screen counts: a message is
        sent whatever this says."""
        now = time.monotonic() if now is None else now
        at, ready = self._ready
        if now - at >= READY_EVERY_S:
            try:
                ready = stat.S_ISSOCK(os.stat(self.path).st_mode) and os.access(self.path, os.W_OK)
            except OSError:
                ready = False
            self._ready = (now, ready)
        return ready


def run(stop, state, cards, every=EVERY_S, look=LOOK_S, stopwatch=time.monotonic):
    """The app's worker for the cards' fans: while Tornado Mode blows (state.State.blast)
    a BLOW every `every` seconds, the first within `look` of its going on; a REST when
    it goes off, and on the way out."""
    blowing, sent = False, None
    try:
        while not stop.is_set():
            now = stopwatch()
            if state.blast:
                if sent is None or now - sent >= every:
                    cards.blow()
                    sent = now
                blowing = True
            elif blowing:
                cards.rest()
                blowing, sent = False, None
            stop.wait(look)
    finally:
        if blowing:
            cards.rest()
