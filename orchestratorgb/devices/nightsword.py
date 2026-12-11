"""The NIGHTSWORD RGB mouse (1b1c:1b5c), lit by the app itself.

The app writes the mouse's lighting interface itself, as it writes the mousepad's: USB
interface 1, the one that takes commands, and no other. Lights only. It never opens
interface 0, the one the PC takes the mouse's movement, buttons and wheel from; it never
reads: the node is opened for writing alone, so nothing the mouse says there can reach the
app; it sets no DPI step, no button and no key, and saves nothing into the mouse.

What is written, each a report of 65 bytes (the report number 0, then 07 and a command):

    07 04 02                                     lit from the PC from here on
    07 22 04 01  01 R G B  02 R G B  04 R G B  06 R G B
                                                 the four lights, each by the mouse's own number
                                                 for it: front 1, logo 2, wheel 4, back 6
    07 04 01                                     back to the mouse's own lighting

What that costs. The mode the mouse is lit in from the PC (07 04 02) takes its DPI up,
DPI down and sniper buttons out of the mouse's own hands: a program on the PC is then
meant to act on them, and this app never does, because it reads no button. So while the
app lights the mouse those three buttons do nothing, and the DPI stays at the step it
had. The left, right, middle, back and forward buttons, the wheel and the movement are
the PC's as ever. Those three are held to be buttons that are not sensitive, and are off
by default; acting on them is left to a person's own agent (docs/HARDWARE.md, "The
mouse, lit by the app itself", has what that agent needs for it). With `onboard` chosen
for the mouse (docs/API.md) or the app stopped, the mouse is in its own mode again and
its buttons are its own.

The DPI lamp is the mouse's light number 3 and is never set here.

It refuses rather than fights. Where another program holds the mouse or will (a hub service
that runs on this PC or is set to start with it, or any program with the node open for
writing: linkhub.LinuxDoor.held, read from what the PC says of itself), nothing of the
mouse is opened and the reason is said. Once open, the node is locked, so that two programs
of this project never light one mouse.

A stale handle never writes to another device. The node is found in /sys by the mouse's two
USB ids and the interface's number, and is refused unless it describes itself as a maker's
own page (the mouse's interface 0 describes itself as a mouse and is never taken for it).
Once opened, the open node's own device number is held against what /sys says of that name,
read again; and before every report the mouse's plug-in is looked at (its devnum changes on
every re-plug).

LED order (seen by eye on a real mouse: red, green, blue, white landed on front, wheel,
logo, back): FRONT, SCROLL, LOGO, REAR. On the wire the four go by the mouse's own
numbers, in rising order: front, logo, wheel, back.

Frame budget: one report a frame, on an endpoint the mouse asks for every millisecond. It
takes every second fan frame (47.5 a second, 21 ms apart), and the engine keeps that
(engine.mouse_every).

    python3 -m orchestratorgb.devices.nightsword                         what this PC says of the mouse; opens nothing
    python3 -m orchestratorgb.devices.nightsword show 255,0,0 0,255,0 0,0,255 255,255,255
                                                         the front, the wheel, the logo and the back in
                                                         those colours for --seconds (10), then handed back

Stdlib only."""
import os
import time

from .mm700 import RULE, _text, held, own_page

VID, PID = 0x1B1C, 0x1B5C
NAME = 'NIGHTSWORD RGB'
INTERFACE = 1               # the one that takes commands; interface 0 is the mouse itself and is never opened
FRONT, SCROLL, LOGO, REAR = range(4)
LED_COUNT = 4
LED_NAMES = ('front', 'scroll', 'logo', 'rear')
POS = (0.0, 0.25, 0.7, 1.0)        # front -> back along the mouse, rough

REPORT = 65                 # report number 0 + the 64 bytes the mouse takes
CMD_SOFTWARE_MODE = (0x04, 0x02)
CMD_HARDWARE_MODE = (0x04, 0x01)
CMD_COLORS = (0x22, LED_COUNT, 0x01)
# The mouse's own number for each light, and the order they go on the wire in: (its number, which of ours).
ON_THE_WIRE = ((1, FRONT), (2, LOGO), (4, SCROLL), (6, REAR))
SETTLE_S = 0.05             # after the report that takes the mouse, before the first frame


def report(*body):
    return bytes((0x00, 0x07, *body)).ljust(REPORT, b'\x00')


def colours(payload):
    """The report for one frame. payload: 4 x (r, g, b) bytes, in LED order."""
    if len(payload) != 3 * LED_COUNT:
        raise ValueError(f'the {NAME} has {LED_COUNT} lights: {3 * LED_COUNT} bytes, not {len(payload)}')
    body = []
    for number, light in ON_THE_WIRE:
        body += (number, *payload[3 * light:3 * light + 3])
    return report(*CMD_COLORS, *body)


class Nightsword:
    SYS, DEV = '/sys', '/dev'       # where a PC says what is plugged in, and where its nodes are; a test stands made-up ones here

    @classmethod
    def nodes(cls):
        """[(interface number, node name, the node's folder in /sys, its USB device's
        folder)] of every node of every NIGHTSWORD RGB plugged in, in the nodes' order.
        Read in /sys: nothing is opened. A node's `device` there is its HID device; above
        that is its USB interface, with its number; above that the USB device, with the ids."""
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
        mouse's lighting interface, or None where no such mouse is plugged in."""
        return next((rest for number, *rest in cls.nodes() if number == INTERFACE), None)

    @staticmethod
    def _open(node):
        return os.open(node, os.O_WRONLY)       # for writing alone: a read() of this handle fails, and nothing here asks the node anything

    def __init__(self):
        self.fd = None
        found = self.find()
        if found is None:
            raise OSError(f'{NAME} mouse not plugged in' if os.path.isdir(os.path.join(self.SYS, 'class', 'hidraw'))
                          else f'no {self.SYS} on this system to find the {NAME} mouse by')
        name, described, self.usb = found
        self.path = os.path.join(self.DEV, name)
        own, start = own_page(described)
        if not own:
            raise OSError(f"the {NAME}'s interface {INTERFACE} does not describe itself as a maker's own page "
                          f'(it starts {start}): it is not opened')
        why = held(self.path)
        if why:
            raise OSError(f"the {NAME} is another program's on this PC, and nothing of it was opened: " + '; '.join(why))
        try:
            fd = self._open(self.path)
        except PermissionError:
            raise OSError(f"this user may not open the {NAME}'s lighting interface ({self.path}): {RULE} "
                          'puts the rule in place that lets them') from None
        except OSError as error:
            raise OSError(f'the {NAME} could not be opened ({error.strerror or error})') from None
        try:
            self._same_node(fd, name)
            self._lock(fd)
            self.devnum = _text(self.usb, 'devnum')
            if self.devnum is None:
                raise OSError(f'this PC does not say which plug-in the {NAME} is (its devnum): nothing was sent')
            self.fd = fd
            self._write(report(*CMD_SOFTWARE_MODE))
            time.sleep(SETTLE_S)
        except BaseException:
            self.fd = None
            os.close(fd)
            raise
        print(f'mouse: {NAME} on {self.path} ({LED_COUNT} LEDs; its DPI and sniper buttons rest while the app lights it)', flush=True)

    def _same_node(self, fd, name):
        """The node just opened is the one /sys described: its own device number is the
        one /sys gives for that name, and that name is still the mouse's lighting
        interface. Between the look and the opening a mouse can be unplugged and its
        name given to another device."""
        opened = os.fstat(fd).st_rdev
        number = f'{os.major(opened)}:{os.minor(opened)}'
        if _text(self.SYS, 'class', 'hidraw', name, 'dev') != number or (found := self.find()) is None or found[0] != name:
            raise OSError(f"{self.path} is not the {NAME}'s lighting interface any more (the mouse was unplugged, or the "
                          'nodes were numbered again): nothing was sent')

    def _lock(self, fd):
        import fcntl
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise OSError(f'the {NAME} is held by another program of this project (the lock on {self.path} is '
                          'taken): nothing was sent') from None
        except OSError as error:            # no lock, no telling whether another of ours holds it
            raise OSError(f"the {NAME}'s node could not be locked ({error.strerror or error}): nothing was sent") from None

    def _plugged(self):
        if _text(self.usb, 'devnum') != self.devnum:
            raise OSError('mouse unplugged')

    def _write(self, data):
        try:
            took = os.write(self.fd, data)
        except OSError as error:
            raise OSError(f'writing to the {NAME} failed ({error.strerror or error})') from None
        if took != len(data):
            raise OSError(f'the {NAME} took {took} bytes of a report of {len(data)}')

    def send(self, payload):
        """payload: 4 x (r, g, b) bytes, in LED order."""
        data = colours(payload)
        self._plugged()
        self._write(data)

    def close(self, restore):
        """restore = back to the mouse's own lighting, and its buttons its own again."""
        if self.fd is None:
            return
        try:
            if restore:
                self._plugged()
                self._write(report(*CMD_HARDWARE_MODE))
        finally:
            fd, self.fd = self.fd, None
            os.close(fd)                        # the lock goes with it


# The front: python3 -m orchestratorgb.devices.nightsword ----------------------------------------------------

def look():
    """What this PC says of the mouse, read in /sys and /proc, nothing opened: None where no
    such mouse's lighting interface is found, else {node, starts, own_page, may_open, held,
    others}. others: the mouse's other nodes, each (interface number, node, how its
    description starts)."""
    found = Nightsword.find()
    if found is None:
        return None
    name, described, _ = found
    node = os.path.join(Nightsword.DEV, name)
    own, start = own_page(described)
    others = [(number, os.path.join(Nightsword.DEV, other), own_page(its)[1])
              for number, other, its, _ in Nightsword.nodes() if other != name]
    return {'node': node, 'starts': start, 'own_page': own, 'may_open': os.access(node, os.W_OK), 'held': held(node),
            'others': others}


def _rgb(text):
    colour = tuple(int(part) for part in text.split(','))
    if len(colour) != 3 or not all(0 <= part <= 255 for part in colour):
        raise ValueError(f'a colour is three numbers from 0 to 255, like 255,0,0: not {text}')
    return colour


def main(argv=None, say=print, sleep=time.sleep):
    """With nothing: what this PC says of the mouse, and whether the app would light it;
    nothing is opened. show: take the mouse, light its four lights, hand it back."""
    import argparse
    import signal

    parser = argparse.ArgumentParser(prog='python3 -m orchestratorgb.devices.nightsword', description=main.__doc__)
    kinds = parser.add_subparsers(dest='what')
    show = kinds.add_parser('show', help='the front, the wheel, the logo and the back each in a colour for a while, then handed back')
    for light in LED_NAMES:
        show.add_argument(light, type=_rgb, help=f'the {light}: red,green,blue from 0 to 255')
    show.add_argument('--seconds', type=float, default=10)
    args = parser.parse_args(argv)

    if args.what is None:
        seen = look()
        ids = f'USB {VID:04x}:{PID:04x}'
        if seen is None:
            say(f"No {NAME}'s lighting interface is on this PC ({ids}, interface {INTERFACE}). Nothing was opened.")
            return 1
        say(f"{NAME} mouse ({ids}): its lighting interface is {seen['node']} (interface {INTERFACE}; its "
            f"description starts {seen['starts']}).")
        for number, node, start in seen['others']:
            say(f'  Its interface {number} is {node} (starts {start}). The app never opens it.')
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
        mouse = Nightsword()
    except OSError as error:
        say(str(error))
        return 2
    chosen = [getattr(args, light) for light in LED_NAMES]
    say('Lit: ' + ', '.join(f'{light} {",".join(map(str, colour))}' for light, colour in zip(LED_NAMES, chosen))
        + f'. For {args.seconds:g} s, then handed back (Ctrl-C hands it back at once).')
    code = 0
    try:
        for _ in range(max(1, round(args.seconds * 10))):       # the same frame ten times a second
            mouse.send(bytes(part for colour in chosen for part in colour))
            sleep(0.1)
    except KeyboardInterrupt:
        pass
    except OSError as error:
        say(str(error))
        code = 2
    finally:
        try:
            mouse.close(restore=True)
            say('Handed back to its own lighting.')
        except OSError as error:
            say(f'The hand-back failed: {error}')
            code = 2
    return code


if __name__ == '__main__':
    raise SystemExit(main())
