"""The MM700 RGB Extended 3XL mousepad (1b1c:1bc9, 1220 x 610 mm), lit by the app itself.

The app writes the pad's lighting interface itself, as it writes the keyboard's and the
headset stand's: USB interface 1, the one that takes commands, and no other. Lights only.
It sets nothing else of the pad, saves nothing into it, and never reads: the node is
opened for writing alone, so nothing the pad says there (its answer to each command, or
anything else) can reach the app. A mouse can plug into the pad's own USB hub, which is
another USB device and is not touched.

What is written, each a report of 65 bytes (the report number 0, then 08 and a command):

    08 01 03 00 02                               lit from the PC from here on
    08 0d 00 01                                  its lights opened for writing
    08 06 00  09 00 00 00  R R R  G G G  B B B   the three lights: every red, every green, every blue
    08 12                                        still here: every KEEPALIVE_S while it is lit from the PC
    08 01 03 00 01                               back to the pad's own lighting

The pad answers each report, and nobody here reads the answer. So two reports never go
back to back: SETTLE_S passes after each of the two that take the pad, GAP_S before a
keep-alive that follows a frame, and frames come 1/PAD_HZ apart (engine.py).

It refuses rather than fights. Where another program holds the pad or will (a hub service
that runs on this PC or is set to start with it, or any program with the node open for
writing: linkhub.LinuxDoor.held, read from what the PC says of itself), nothing of the
pad is opened and the reason is said. Once open, the node is locked, so that two programs
of this project never light one pad.

A stale handle never writes to another device. The node is found in /sys by the pad's two
USB ids and the interface's number, and is refused unless it describes itself as a
maker's own page (never a mouse, a keyboard or a media control). Once opened, the open
node's own device number is held against what /sys says of that name, read again; and
before every report the pad's plug-in is looked at (its devnum changes on every re-plug).

LED order (seen by eye one at a time on one pad, a bright red over dim white): EDGE, the
long run of the light edge, from the hub box along the back edge, round the left end and
along the front edge, fading out near the front-right corner; RIGHT, the short right end
from the hub box down to the front-right corner, brightest at that corner; LOGO, the
Corsair logo on the hub box at the back-right corner. On the wire the three stand in that
same order within each colour.

Frame budget: one report a frame. The pad takes 40 frames a second, and the engine keeps
that (PAD_HZ, on its own clock). Nothing faster has been tried on it.

Seen on a real pad: the app took it after a re-plug, and it was lit and then each of the
three lights in a colour of its own, where it belongs (docs/HARDWARE.md, "The mousepad,
lit by the app itself", has that try and what is still not known). Every line is proven
on a made-up pad as well (tests/test_mm700.py).

    python3 -m orchestratorgb.devices.mm700                              what this PC says of the pad; opens nothing
    python3 -m orchestratorgb.devices.mm700 show 255,0,0 0,0,0 0,0,0     the edge, the right end and the logo in those
                                                         colours for --seconds (10), then handed back

Stdlib only."""
import os
import time

from ..pc.sysfs import read_text

VID, PID = 0x1B1C, 0x1BC9
INTERFACE = 1               # the one that takes commands
EDGE, RIGHT, LOGO = range(3)
LED_COUNT = 3
LED_NAMES = ('edge', 'right-end', 'logo')

REPORT = 65                 # report number 0 + the 64 bytes the pad takes
CMD_SOFTWARE_MODE = (0x01, 0x03, 0x00, 0x02)
CMD_HARDWARE_MODE = (0x01, 0x03, 0x00, 0x01)
CMD_OPEN_LIGHTS = (0x0D, 0x00, 0x01)
CMD_KEEPALIVE = (0x12,)
CMD_COLORS = (0x06, 0x00, 3 * LED_COUNT, 0x00, 0x00, 0x00)
KEEPALIVE_S = 15.0          # the pad is known to stay lit from the PC with one every 20 s; 15 leaves room
SETTLE_S = 0.05             # after each of the two reports that take the pad, before the next
GAP_S = 0.005               # between a frame and a keep-alive that follows it

RULE = 'sudo bash deploy/install-hardware.sh "$USER"'      # what lets the app's user open the node (deploy/99-rgb-app.rules)


def report(*body):
    return bytes((0x00, 0x08, *body)).ljust(REPORT, b'\x00')


def _text(*path):
    """What a small file of /sys says, or None when it cannot be read."""
    try:
        return read_text(os.path.join(*path)).strip()
    except (OSError, ValueError):
        return None


def own_page(described):
    """Whether a node's description of its reports (its folder in /sys) starts with a
    maker's own page of usages (06 xx FF), and how it starts, in hex. A mouse, a keyboard
    or a media control starts with one of the standard pages (05 ...)."""
    try:
        with open(os.path.join(described, 'report_descriptor'), 'rb') as file:
            start = file.read(5)
    except OSError:
        return False, 'nothing that can be read'
    return len(start) >= 3 and start[0] == 0x06 and start[2] == 0xFF, start.hex(' ')


def held(node):
    """Who else holds the pad's node or will, each in words; nobody is an empty list.
    The PC's own account of it (linkhub.LinuxDoor.held): nothing is opened or asked."""
    from .linkhub import LinuxDoor
    return LinuxDoor.held(node)


class MM700:
    SYS, DEV = '/sys', '/dev'       # where a PC says what is plugged in, and where its nodes are; a test stands made-up ones here

    @classmethod
    def nodes(cls):
        """[(interface number, node name, the node's folder in /sys, its USB device's
        folder)] of every node of every MM700 plugged in, in the nodes' order. Read in
        /sys: nothing is opened. A node's `device` there is its HID device; above that
        is its USB interface, with its number; above that the USB device, with the ids."""
        found = []
        top = os.path.join(cls.SYS, 'class', 'hidraw')
        try:
            names = sorted(os.listdir(top))
        except OSError:
            return found
        for name in names:
            described = os.path.realpath(os.path.join(top, name, 'device'))
            interface = os.path.dirname(described)
            usb = os.path.dirname(interface)
            if tuple((_text(usb, each) or '').lower() for each in ('idVendor', 'idProduct')) != (f'{VID:04x}', f'{PID:04x}'):
                continue
            try:
                number = int(_text(interface, 'bInterfaceNumber') or '', 16)
            except ValueError:
                continue
            found.append((number, name, described, usb))
        return found

    @classmethod
    def find(cls):
        """(node name, the node's folder in /sys, its USB device's folder) of the first
        pad's lighting interface, or None where no pad is plugged in."""
        return next((rest for number, *rest in cls.nodes() if number == INTERFACE), None)

    @staticmethod
    def _open(node):
        return os.open(node, os.O_WRONLY)       # for writing alone: a read() of this handle fails, and nothing here asks the node anything

    def __init__(self):
        self.fd = None
        found = self.find()
        if found is None:
            raise OSError('MM700 RGB mousepad not plugged in' if os.path.isdir(os.path.join(self.SYS, 'class', 'hidraw'))
                          else f'no {self.SYS} on this system to find the MM700 RGB mousepad by')
        name, described, self.usb = found
        self.path = os.path.join(self.DEV, name)
        own, start = own_page(described)
        if not own:
            raise OSError(f"the MM700 RGB's interface {INTERFACE} does not describe itself as a maker's own page "
                          f'(it starts {start}): it is not opened')
        why = held(self.path)
        if why:
            raise OSError("the MM700 RGB is another program's on this PC, and nothing of it was opened: " + '; '.join(why))
        try:
            fd = self._open(self.path)
        except PermissionError:
            raise OSError(f"this user may not open the MM700 RGB's lighting interface ({self.path}): {RULE} "
                          'puts the rule in place that lets them') from None
        except OSError as error:
            raise OSError(f'the MM700 RGB could not be opened ({error.strerror or error})') from None
        try:
            self._same_node(fd, name)
            self._lock(fd)
            self.devnum = _text(self.usb, 'devnum')
            if self.devnum is None:
                raise OSError('this PC does not say which plug-in the MM700 RGB is (its devnum): nothing was sent')
            self.fd = fd
            self._write(report(*CMD_SOFTWARE_MODE))
            time.sleep(SETTLE_S)
            self._write(report(*CMD_OPEN_LIGHTS))
            time.sleep(SETTLE_S)
        except BaseException:
            self.fd = None
            os.close(fd)
            raise
        self.last_alive = time.monotonic()
        print(f'mousepad: MM700 RGB on {self.path} ({LED_COUNT} LEDs)', flush=True)

    def _same_node(self, fd, name):
        """The node just opened is the one /sys described: its own device number is the
        one /sys gives for that name, and that name is still the pad's lighting
        interface. Between the look and the opening a pad can be unplugged and its
        name given to another device."""
        opened = os.fstat(fd).st_rdev
        number = f'{os.major(opened)}:{os.minor(opened)}'
        if _text(self.SYS, 'class', 'hidraw', name, 'dev') != number or (found := self.find()) is None or found[0] != name:
            raise OSError(f"{self.path} is not the MM700 RGB's lighting interface any more (the pad was unplugged, or the "
                          'nodes were numbered again): nothing was sent')

    def _lock(self, fd):
        import fcntl
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise OSError(f'the MM700 RGB is held by another program of this project (the lock on {self.path} is '
                          'taken): nothing was sent') from None
        except OSError as error:            # no lock, no telling whether another of ours holds it
            raise OSError(f"the MM700 RGB's node could not be locked ({error.strerror or error}): nothing was sent") from None

    def _plugged(self):
        if _text(self.usb, 'devnum') != self.devnum:
            raise OSError('mousepad unplugged')

    def _write(self, data):
        try:
            took = os.write(self.fd, data)
        except OSError as error:
            raise OSError(f'writing to the MM700 RGB failed ({error.strerror or error})') from None
        if took != len(data):
            raise OSError(f'the MM700 RGB took {took} bytes of a report of {len(data)}')

    def send(self, payload):
        """payload: 3 x (r, g, b) bytes, in LED order."""
        if len(payload) != 3 * LED_COUNT:
            raise ValueError(f'the MM700 RGB has {LED_COUNT} lights: {3 * LED_COUNT} bytes, not {len(payload)}')
        self._plugged()
        self._write(report(*CMD_COLORS, *payload[0::3], *payload[1::3], *payload[2::3]))
        now = time.monotonic()
        if now - self.last_alive > KEEPALIVE_S:
            self.last_alive = now
            time.sleep(GAP_S)
            self._write(report(*CMD_KEEPALIVE))

    def close(self, restore):
        """restore = back to the pad's own lighting."""
        if self.fd is None:
            return
        try:
            if restore:
                self._plugged()
                self._write(report(*CMD_HARDWARE_MODE))
        finally:
            fd, self.fd = self.fd, None
            os.close(fd)                        # the lock goes with it


# The front: python3 -m orchestratorgb.devices.mm700 ---------------------------------------------------------

def look():
    """What this PC says of the pad, read in /sys and /proc, nothing opened: None where no
    pad's lighting interface is found, else {node, starts, own_page, may_open, held,
    others}. others: the pad's other nodes, each (interface number, node, how its
    description starts, whether this user may open it)."""
    found = MM700.find()
    if found is None:
        return None
    name, described, _ = found
    node = os.path.join(MM700.DEV, name)
    own, start = own_page(described)
    others = [(number, os.path.join(MM700.DEV, other), own_page(its)[1], os.access(os.path.join(MM700.DEV, other), os.R_OK | os.W_OK))
              for number, other, its, _ in MM700.nodes() if other != name]
    return {'node': node, 'starts': start, 'own_page': own, 'may_open': os.access(node, os.W_OK), 'held': held(node),
            'others': others}


def _rgb(text):
    colour = tuple(int(part) for part in text.split(','))
    if len(colour) != 3 or not all(0 <= part <= 255 for part in colour):
        raise ValueError(f'a colour is three numbers from 0 to 255, like 255,0,0: not {text}')
    return colour


def main(argv=None, say=print, sleep=time.sleep):
    """With nothing: what this PC says of the pad, and whether the app would light it;
    nothing is opened. show: take the pad, light its three lights, hand it back."""
    import argparse
    import signal

    parser = argparse.ArgumentParser(prog='python3 -m orchestratorgb.devices.mm700', description=main.__doc__)
    kinds = parser.add_subparsers(dest='what')
    show = kinds.add_parser('show', help='the edge, the right end and the logo each in a colour for a while, then handed back')
    for light in LED_NAMES:
        show.add_argument(light.replace('-', '_'), type=_rgb, help=f'the {light}: red,green,blue from 0 to 255')
    show.add_argument('--seconds', type=float, default=10)
    args = parser.parse_args(argv)

    if args.what is None:
        seen = look()
        ids = f'USB {VID:04x}:{PID:04x}'
        if seen is None:
            say(f"No MM700 RGB's lighting interface is on this PC ({ids}, interface {INTERFACE}). Nothing was opened.")
            return 1
        say(f"MM700 RGB mousepad ({ids}): its lighting interface is {seen['node']} (interface {INTERFACE}; its "
            f"description starts {seen['starts']}).")
        for number, node, start, may in seen['others']:
            say(f"  Its interface {number} is {node} (starts {start}); this user {'may' if may else 'may not'} open it. "
                'The app never opens it.')
        ready = seen['own_page'] and seen['may_open'] and not seen['held']
        if not seen['own_page']:
            say("  That is not a maker's own page: the app does not open it.")
        say('  This user may open it.' if seen['may_open'] else f'  This user may not open it yet: {RULE} lets them.')
        say('  Nobody else holds it.' if not seen['held'] else
            "  It is another program's, and the app leaves it alone while that stands: " + '; '.join(seen['held']) + '.')
        say(('The app would light it.' if ready else 'The app would not light it.') + ' Nothing was opened and nothing was sent.')
        return 0 if ready else 2

    def leave(*_):
        raise KeyboardInterrupt
    for name in ('SIGTERM', 'SIGHUP'):      # a kill that can be caught, and a closed terminal, leave through the hand-back too
        try:
            signal.signal(getattr(signal, name), leave)
        except (AttributeError, ValueError):
            pass
    try:
        pad = MM700()
    except OSError as error:
        say(str(error))
        return 2
    colours = [getattr(args, light.replace('-', '_')) for light in LED_NAMES]
    say('Lit: ' + ', '.join(f'{light} {",".join(map(str, colour))}' for light, colour in zip(LED_NAMES, colours))
        + f'. For {args.seconds:g} s, then handed back (Ctrl-C hands it back at once).')
    code = 0
    try:
        for _ in range(max(1, round(args.seconds * 10))):       # the same frame ten times a second: the keep-alive goes with it
            pad.send(bytes(part for colour in colours for part in colour))
            sleep(0.1)
    except KeyboardInterrupt:
        pass
    except OSError as error:
        say(str(error))
        code = 2
    finally:
        try:
            pad.close(restore=True)
            say('Handed back to its own lighting.')
        except OSError as error:
            say(f'The hand-back failed: {error}')
            code = 2
    return code


if __name__ == '__main__':
    raise SystemExit(main())
