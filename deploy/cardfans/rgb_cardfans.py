#!/usr/bin/python3 -I
"""The graphics cards' fans for Tornado Mode: the one program on this PC that moves
them for the RGB app, and all it can do is make them blow, and stop.

Tornado Mode (orchestratorgb/devices/deck/tornado.py) puts every fan at its most, the graphics cards' too.
The cards keep their fans to themselves: the only
thing they let anyone set is the slowest their fans may turn (a floor, as a percent),
and only root may set it. The app is not root and is not made root for this. It asks
this helper instead, and the helper is built so that nothing wider can come out of it:

- It can reach one file for each card and nothing else: the card's fan floor
  (.../gpu_od/fan_ctrl/fan_minimum_pwm). It opens nothing: systemd opens those files
  and the socket and hands them over (rgb-cardfans.service, written by
  deploy/install-cardfans.sh for the cards that are in this PC), and the service runs
  as a user of its own with no group, no device, no network and no disk it can write.
- A message carries no number. BLOW puts each card's floor at the top of the range
  the card itself gives; REST puts it back where it was. The card refuses a floor
  under its own least, so no fan can ever be made slower than the card would have
  it: the worst this door can do is make the cards loud.
- The blow must be kept up: when no fresh BLOW has come for HOLD_NS (the app sends
  one a second), the floors go back by themselves. So an app that stops, hangs or is
  restarted in the middle leaves no card blowing.
- A message carries the sender's clock (the time since boot) and is dropped when it is
  not fresh, as in the number pad's typist: nothing waits in a queue and blows later.
- It ends by putting the floors back, whatever ends it. One left at its top by a
  helper that was killed is put back to the card's own least the next time (nobody
  sets a floor to its very top but this helper).

Who may ask: the socket belongs to the app's user alone (rgb-cardfans.socket).

It is installed as root's file by deploy/install-cardfans.sh and never runs from the
checkout, so changing the checkout cannot widen what it does.
"""
import os
import signal
import socket
import struct
import sys
import time

BLOW, REST = ord('!'), ord('.')
WAKE = ord('?')                     # moves nothing: only starts this helper
MESSAGE = struct.Struct('<BQ')      # BLOW, REST or WAKE; the sender's CLOCK_BOOTTIME in ns
FRESH_NS = 500_000_000              # a message older than this, or from the future, is dropped
HOLD_NS = 5_000_000_000             # the floors go back this long after the last fresh BLOW
APART_NS = 1_000_000_000            # at least this long between going back and blowing again
FIRST_FD = 3                        # systemd hands descriptors over from here (sd_listen_fds)
CARD = 'card-'                      # a card's file is handed over under a name that begins so
MOST = 16                           # cards at most


def handed():
    """(socket, {a card's name: its file}) as systemd handed them over: the one
    descriptor whose name does not begin with CARD is the socket."""
    if os.environ.get('LISTEN_PID') != str(os.getpid()):
        raise SystemExit('rgb-cardfans: started without systemd; it opens nothing itself')
    names = os.environ.get('LISTEN_FDNAMES', '').split(':')
    count = int(os.environ.get('LISTEN_FDS', '0'))
    doors = [at for at, name in enumerate(names) if not name.startswith(CARD)]
    if count != len(names) or len(doors) != 1 or not 0 <= count - 1 <= MOST:
        raise SystemExit("rgb-cardfans: expected the socket and the cards' files from systemd")
    cards = {name: FIRST_FD + at for at, name in enumerate(names) if at != doors[0]}
    if len(cards) != count - 1:
        raise SystemExit('rgb-cardfans: two cards were handed over under one name')
    return socket.socket(fileno=FIRST_FD + doors[0]), cards


def stands(text):
    """(the floor, the least, the most) a card's file says, as whole percents, or
    None when it does not read as such a file."""
    lines = text.split('\n')
    try:
        floor = int(lines[lines.index('FAN_MINIMUM_PWM:') + 1])
        said = next(line for line in lines if line.startswith('MINIMUM_PWM:')).split()
        least, most = int(said[1]), int(said[2])
    except (ValueError, IndexError, StopIteration):
        return None
    return (floor, least, most) if 0 <= least <= floor <= most <= 100 else None


class Card:
    """One card's fan floor, through the file systemd handed over. Every read asks
    the card anew; a write is a number of percent and then the card's word to take
    it ('c'), and nothing else is ever written."""

    def __init__(self, name, fd):
        self.name, self.fd = name, fd
        self.before = None              # the floor it had before it was raised; None: not raised

    def read(self):
        try:
            return stands(os.pread(self.fd, 4096, 0).decode('ascii'))
        except (OSError, ValueError):
            return None

    def _set(self, percent):
        os.pwrite(self.fd, f'{percent}\n'.encode('ascii'), 0)
        os.pwrite(self.fd, b'c\n', 0)

    def blow(self):
        """The floor to the top of the card's own range; True when it is there."""
        said = self.read()
        if said is None:
            return False
        floor, least, most = said
        if self.before is None:         # one already at its top was left so by a helper that was killed
            self.before = least if floor == most else floor
        try:
            self._set(most)
        except OSError:
            return False
        return True

    def rest(self):
        """The floor back where it was before; True when nothing is left to put back."""
        if self.before is None:
            return True
        said = self.read()
        back = self.before if said is None else max(said[1], min(said[2], self.before))
        try:
            self._set(back)
        except OSError:
            return False
        self.before = None
        return True


def asked(message, now):
    """BLOW or REST when a message asks for it and is fresh, else None (WAKE too)."""
    if len(message) != MESSAGE.size:
        return None
    what, sent = MESSAGE.unpack(message)
    if not 0 <= now - sent <= FRESH_NS or what not in (BLOW, REST):
        return None
    return what


def boottime():
    """The time since boot in ns, sleep included: the clock the app stamps a message with."""
    return time.clock_gettime_ns(time.CLOCK_BOOTTIME)


def all_rest(cards, say=print):
    failed = [card.name for card in cards if not card.rest()]
    say("rgb-cardfans: the cards' fans are their own again"
        + (f' (but not {", ".join(failed)})' if failed else ''), flush=True)
    return not failed


def serve(sock, cards, clock=boottime, say=print, turns=None):
    """Blow while it is kept up, for as long as this runs. `turns`: for a test, how
    many times to wait for a message before returning."""
    until = None                        # the floors go back at this time; None: nothing is raised
    rested = clock() - APART_NS
    while turns is None or turns > 0:
        if turns is not None:
            turns -= 1
        sock.settimeout(None if until is None else max(0.05, (until - clock()) / 1e9))
        try:
            message = sock.recv(64)
        except TimeoutError:
            message = b''
        now = clock()
        what = asked(message, now)
        if what == BLOW and (until is not None or now - rested >= APART_NS):
            if until is None:
                done = [card.name for card in cards if card.blow()]
                say(f"rgb-cardfans: the fans of {len(done)} of {len(cards)} cards to their most", flush=True)
            until = now + HOLD_NS
        elif until is not None and (what == REST or now >= until):
            all_rest(cards, say)
            until, rested = None, now
    return until


def drain(sock):
    """Throw away what waits on the socket, so leaving never starts this helper again at once."""
    try:
        sock.setblocking(False)
        while True:
            sock.recv(64)
    except OSError:                 # nothing left
        pass


def main():
    sock, files = handed()
    cards = [Card(name, fd) for name, fd in sorted(files.items())]
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))       # stopped: the floors go back on the way out
    try:
        there = [card.name for card in cards if card.read() is not None]
        print(f'rgb-cardfans: ready ({len(there)} of {len(cards)} cards: blow and rest, nothing else)', flush=True)
        serve(sock, cards)
    except Exception as error:      # say why, and leave
        said = getattr(error, 'strerror', None) or type(error).__name__
        print(f'rgb-cardfans: stopping ({said})', file=sys.stderr, flush=True)
        drain(sock)
        return 1
    finally:
        if any(card.before is not None for card in cards):
            all_rest(cards)


if __name__ == '__main__':
    sys.exit(main())
