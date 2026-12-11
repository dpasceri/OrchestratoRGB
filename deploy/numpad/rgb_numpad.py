#!/usr/bin/python3 -I
"""The number pad's typist: the one program on this PC that types for the RGB
app, and all it can type is 0 to 9 and the full stop.

The deck's number pad page (orchestratorgb/devices/deck/numpad.py) needs its keys typed into
whatever window has the focus. The rule for the whole project is that the app
never has access to keystrokes, so the app is given no way
to type by itself. It hands each key to this helper instead, and the helper is
built so that nothing wider can come out of it:

- It makes one keyboard through the kernel's uinput door and tells the kernel
  that keyboard has exactly the keys in CODES. The kernel then refuses any
  other key from it; `B: KEY=` of "RGB number pad" in /proc/bus/input/devices
  shows the list.
- It only ever writes to that keyboard. It opens nothing: systemd opens
  /dev/uinput and the socket and hands both over (rgb-numpad.service), the
  service runs as a user of its own with no group, no device nodes, no network
  and no writable disk, so it cannot read a keyboard either.
- A message is one tap, key down and up together, so no key can be left held
  down. Nothing but a tap can be asked for.
- A message carries the sender's clock (the time since boot, sleep included)
  and is dropped when it is not fresh (FRESH_NS), so a key is typed within
  half a second of being handed over or never: nothing waits in a queue, or
  through a suspend, and lands in another window later. More than RATE taps a
  second are dropped too.
- It prints nothing about what it types.

Who may ask: the socket belongs to the app's user alone (rgb-numpad.socket), so
every program of that user can have these eleven keys typed, and nothing more.

It is installed as root's file by deploy/install-numpad.sh and never runs from
the checkout, so changing the checkout cannot widen what it types.
"""
import fcntl
import os
import socket
import struct
import sys
import time

NAME = b'RGB number pad'
# Linux key codes (linux/input-event-codes.h): the digit row and the full stop.
# The digit row, not the keypad's own codes: those turn into arrows when
# NumLock is off, and this keyboard has no NumLock key to put it back.
CODES = {ord('1'): 2, ord('2'): 3, ord('3'): 4, ord('4'): 5, ord('5'): 6, ord('6'): 7,
         ord('7'): 8, ord('8'): 9, ord('9'): 10, ord('0'): 11, ord('.'): 52}
WAKE = ord('?')                     # types nothing: only starts this helper before the first key
MESSAGE = struct.Struct('<BQ')      # a key (or WAKE), the sender's CLOCK_BOOTTIME in ns
FRESH_NS = 500_000_000              # a message older than this, or from the future, is dropped
RATE, BURST = 25.0, 12              # taps a second, after a burst
HOLD_S = 0.004                      # a key stays down this long
SETTLE_S = 1.0                      # the desktop takes a new keyboard in before the first key

# linux/uinput.h and linux/input.h
UI_DEV_CREATE = 0x5501
UI_DEV_DESTROY = 0x5502
UI_DEV_SETUP = 0x405C5503           # struct uinput_setup: input_id, name[80], ff_effects_max
UI_SET_EVBIT = 0x40045564
UI_SET_KEYBIT = 0x40045565
EV_SYN, EV_KEY = 0, 1
BUS_VIRTUAL = 0x06
SETUP = struct.Struct('HHHH80sI')
EVENT = struct.Struct('llHHi')      # struct input_event: a timeval the kernel fills in, type, code, value
SYNC = EVENT.pack(0, 0, EV_SYN, 0, 0)
FIRST_FD = 3                        # systemd hands descriptors over from here (sd_listen_fds)


def handed():
    """(socket, uinput): the two descriptors systemd handed over, told apart by
    their names (rgb-numpad.service names the device `uinput`)."""
    if os.environ.get('LISTEN_PID') != str(os.getpid()):
        raise SystemExit('rgb-numpad: started without systemd; it opens nothing itself')
    names = os.environ.get('LISTEN_FDNAMES', '').split(':')
    count = int(os.environ.get('LISTEN_FDS', '0'))
    if count != 2 or len(names) != 2 or names.count('uinput') != 1:
        raise SystemExit('rgb-numpad: expected the socket and the uinput device from systemd')
    device = FIRST_FD + names.index('uinput')
    sock = socket.socket(fileno=FIRST_FD + 1 - names.index('uinput'))
    sock.setblocking(True)
    return sock, device


def make(device):
    """The keyboard: EV_KEY with exactly the keys of CODES, and nothing else."""
    fcntl.ioctl(device, UI_SET_EVBIT, EV_KEY)
    for code in sorted(CODES.values()):
        fcntl.ioctl(device, UI_SET_KEYBIT, code)
    fcntl.ioctl(device, UI_DEV_SETUP, SETUP.pack(BUS_VIRTUAL, 0, 0, 1, NAME, 0))
    fcntl.ioctl(device, UI_DEV_CREATE)


def tap(device, code, sleep=time.sleep):
    """One key down and up again. The release is written even if the wait fails."""
    os.write(device, EVENT.pack(0, 0, EV_KEY, code, 1) + SYNC)
    try:
        sleep(HOLD_S)
    finally:
        os.write(device, EVENT.pack(0, 0, EV_KEY, code, 0) + SYNC)


class Limit:
    """At most RATE taps a second after a burst of BURST; the rest are dropped."""

    def __init__(self, now):
        self.allowance, self.at = float(BURST), now

    def take(self, now):
        self.allowance = min(float(BURST), self.allowance + (now - self.at) * RATE / 1e9)
        self.at = now
        if self.allowance < 1.0:
            return False
        self.allowance -= 1.0
        return True


def key_of(message, now):
    """The key code a message asks for, or None: not this message's shape, not
    fresh, WAKE, or a key that is not one of CODES."""
    if len(message) != MESSAGE.size:
        return None
    key, sent = MESSAGE.unpack(message)
    if not 0 <= now - sent <= FRESH_NS:
        return None
    return CODES.get(key)


def boottime():
    """The time since boot in ns, sleep included: the clock the app stamps a message with."""
    return time.clock_gettime_ns(time.CLOCK_BOOTTIME)


def serve(sock, device, clock=boottime, sleep=time.sleep):
    """Type what is asked, one message at a time, for as long as the keyboard is there."""
    limit = Limit(clock())
    while True:
        message = sock.recv(64)
        now = clock()
        code = key_of(message, now)
        if code is not None and limit.take(now):
            tap(device, code, sleep)


def drain(sock):
    """Throw away what waits on the socket, so leaving never starts this helper again at once."""
    try:
        sock.setblocking(False)
        while True:
            sock.recv(64)
    except OSError:                 # nothing left
        pass


def main():
    sock, device = handed()
    try:
        make(device)
        print('rgb-numpad: ready (0-9 and the full stop, nothing else)', flush=True)
        time.sleep(SETTLE_S)
        serve(sock, device)
    except Exception as error:      # the keyboard is gone or was never there: say why, never what was asked
        said = getattr(error, 'strerror', None) or type(error).__name__
        print(f'rgb-numpad: stopping ({said})', file=sys.stderr, flush=True)
        drain(sock)
        return 1


if __name__ == '__main__':
    sys.exit(main())
