"""The iCUE LT100 Smart Lighting Towers starter kit (1b1c:0c23): the driver of its two towers.

The kit's two towers are one USB device to the PC: a controller, and the two towers on it,
27 lights each, the first tower's 27 on the wire before the second's. Which tower is the
first, a person tells by a test frame (one tower in one colour, the other in another). The
app writes the controller's one interface, 0, which describes itself as a maker's own page
and takes reports of 64 bytes. Lights only: it sets no effect and no brightness of the
towers' own lighting, saves nothing into them, and never reads: the node is opened for
writing alone, so nothing the controller says (it answers each report with 16 bytes) can
reach the app.

A tower's lights (seen, below): BASE, its one light, which lights the whole band round the
bottom of the tower's foot, on all four sides; then STRIP, the 26 up the post, each its own
spot, from the very bottom of the strip to its top. The strip is on one face of the post,
and the post fits its foot either way round, so the strip faces the person or the wall
(read, in the maker's quick start guide): which way is a person's word, a tower at a time.
The maker counts 46 LEDs a tower (its product page and its quick start guide). Two LEDs a
strip light would already be 52, so each strip light is one LED, and the band is the other
20, lit as one (worked out, not counted).

What is written, each a report of 65 bytes (the report number 0, then the command):

    38 00 02                                 lit from the PC from here on
    32 00 SS NN CC  v v v ...                one colour (CC: 00 red, 01 green, 02 blue) of the
                                             NN lights from light SS on, up to 50 in a report
    33 ff                                    show what was written
    38 00 01  33 ff                          back to the towers' own lighting

A frame is the first three lines. The controller holds the lights of four towers (SLOTS),
and every frame writes all of them, the kit's 54 and the rest dark: 38 00 02, nine colour
reports (COLOUR_REPORTS) and 33 ff, eleven reports. What is not written is the controller's
own effect: no report here sets one, so the hand-back finds the towers' own lighting as it
was.

The controller answers every report and nobody here reads the answer, so GAP_S passes after
each report: about the time an answer takes to come.

It refuses rather than fights. Where another program holds the towers or will (a hub service
that runs on this PC or is set to start with it, or any program with the node open for
writing: linkhub.LinuxDoor.held, read from what the PC says of itself), nothing of them is
opened and the reason is said. Once open, the node is locked, so that two programs of this
project never light one controller.

A stale handle never writes to another device. The node is found in /sys by the controller's
two USB ids and the interface's number, and is refused unless it describes itself as a
maker's own page. Once opened, the open node's own device number is held against what /sys
says of that name, read again; and before every report the controller's plug-in is looked at
(its devnum changes on every re-plug).

How sure each line is (docs/PARTS.md has the words). Seen, on one starter kit, by a person
looking at test frames this file's `show` sent: the towers lit from the PC with the reports
above and nothing more, every light in one colour; the hand-back put them back to their own
lighting; the first 27 lights are one tower and the next 27 the other (one tower in one
colour, the other in another); on each tower light 0 is the foot and the strip runs up
from light 1 at its very bottom to light 26 at its top (a rainbow along each tower's 27
lights, then its first three in red, green and blue); every other strip light alone shows
as that many separate spots; and light 0 alone lights the band round the foot on all four
sides. Built from a reading: that the controller holds 108 lights, and GAP_S. Worked out:
the band's 20 LEDs.

Frame budget: eleven reports a frame, each followed by GAP_S: writing one took 22 ms
(measured on one PC), so up to about 45 frames a second.

    python3 -m orchestratorgb.devices.lt100                          what this PC says of the towers; opens nothing
    python3 -m orchestratorgb.devices.lt100 show 255,0,0             every light red for --seconds (10), then handed back
    python3 -m orchestratorgb.devices.lt100 show 255,0,0 --lights 0-26 --over 20,20,20
                                                     the first tower red over the rest in a dim white
    python3 -m orchestratorgb.devices.lt100 show 0,0,0 --mark 0=255,0,0 --mark 27=0,0,255 --seconds 86400
                                                     each tower's foot in a colour of its own, the rest
                                                     dark, until stopped (its stop hands them back)

Stdlib only."""
import os
import time

from .mm700 import RULE, _text, held, own_page

VID, PID = 0x1B1C, 0x0C23
NAME = 'LT100'
INTERFACE = 0               # the controller's one interface, the one that takes commands
TOWERS = 2                  # the starter kit's
PER_TOWER = 27
LED_COUNT = TOWERS * PER_TOWER
BASE = 0                    # a tower's light in its foot, by its number within the tower
STRIP = range(1, PER_TOWER)     # up the tower's strip, from its very bottom to its top
SLOTS = 108                 # the lights the controller holds, four towers' worth: past the kit's they are sent dark

REPORT = 65                 # report number 0 + the 64 bytes the controller takes
CMD_SOFTWARE_MODE = (0x38, 0x00, 0x02)
CMD_HARDWARE_MODE = (0x38, 0x00, 0x01)
CMD_SHOW = (0x33, 0xFF)
CMD_COLOUR = (0x32, 0x00)
# A frame's colour reports in the order they are written, each (colour: 0 red, 1 green,
# 2 blue; its first light; how many lights): every colour's first hundred lights, then every
# colour's last eight.
COLOUR_REPORTS = (tuple((colour, first, 50) for colour in range(3) for first in (0, 50))
                  + tuple((colour, 100, SLOTS - 100) for colour in range(3)))
GAP_S = 0.001               # after every report: about the time the controller's answer takes to come
SETTLE_S = 0.05             # after the report that takes the towers, before the first frame


def report(*body):
    return bytes((0x00, *body)).ljust(REPORT, b'\x00')


def frame(payload):
    """The reports of one frame, in the order they are written. payload: 54 x (r, g, b)
    bytes, in the towers' order."""
    if len(payload) != 3 * LED_COUNT:
        raise ValueError(f'the {NAME} kit has {LED_COUNT} lights: {3 * LED_COUNT} bytes, not {len(payload)}')
    lights = bytes(payload) + bytes(3 * (SLOTS - LED_COUNT))
    return ([report(*CMD_SOFTWARE_MODE)]
            + [report(*CMD_COLOUR, first, count, colour, *lights[3 * first + colour:3 * (first + count):3])
               for colour, first, count in COLOUR_REPORTS]
            + [report(*CMD_SHOW)])


HAND_BACK = (report(*CMD_HARDWARE_MODE), report(*CMD_SHOW))


class LT100:
    SYS, DEV = '/sys', '/dev'       # where a PC says what is plugged in, and where its nodes are; a test stands made-up ones here

    @classmethod
    def nodes(cls):
        """[(interface number, node name, the node's folder in /sys, its USB device's
        folder)] of every node of every LT100 controller plugged in, in the nodes' order.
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
        controller's lighting interface, or None where no LT100 is plugged in."""
        return next((rest for number, *rest in cls.nodes() if number == INTERFACE), None)

    @staticmethod
    def _open(node):
        return os.open(node, os.O_WRONLY)       # for writing alone: a read() of this handle fails, and nothing here asks the node anything

    def __init__(self):
        self.fd = None
        found = self.find()
        if found is None:
            raise OSError(f'{NAME} light towers not plugged in' if os.path.isdir(os.path.join(self.SYS, 'class', 'hidraw'))
                          else f'no {self.SYS} on this system to find the {NAME} light towers by')
        name, described, self.usb = found
        self.path = os.path.join(self.DEV, name)
        own, start = own_page(described)
        if not own:
            raise OSError(f"the {NAME}'s interface {INTERFACE} does not describe itself as a maker's own page "
                          f'(it starts {start}): it is not opened')
        why = held(self.path)
        if why:
            raise OSError(f"the {NAME} light towers are another program's on this PC, and nothing of them was opened: "
                          + '; '.join(why))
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
            self._report(report(*CMD_SOFTWARE_MODE))
            time.sleep(SETTLE_S)
        except BaseException:
            self.fd = None
            os.close(fd)
            raise
        print(f'light towers: {NAME} on {self.path} ({TOWERS} towers, {LED_COUNT} LEDs)', flush=True)

    def _same_node(self, fd, name):
        """The node just opened is the one /sys described: its own device number is the
        one /sys gives for that name, and that name is still the controller's lighting
        interface. Between the look and the opening a controller can be unplugged and its
        name given to another device."""
        opened = os.fstat(fd).st_rdev
        number = f'{os.major(opened)}:{os.minor(opened)}'
        if _text(self.SYS, 'class', 'hidraw', name, 'dev') != number or (found := self.find()) is None or found[0] != name:
            raise OSError(f"{self.path} is not the {NAME}'s lighting interface any more (the towers were unplugged, or the "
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

    def _report(self, data):
        """One report: written only while the controller is the one that was opened, and
        GAP_S after it."""
        if _text(self.usb, 'devnum') != self.devnum:
            raise OSError('light towers unplugged')
        try:
            took = os.write(self.fd, data)
        except OSError as error:
            raise OSError(f'writing to the {NAME} failed ({error.strerror or error})') from None
        if took != len(data):
            raise OSError(f'the {NAME} took {took} bytes of a report of {len(data)}')
        time.sleep(GAP_S)

    def send(self, payload):
        """payload: 54 x (r, g, b) bytes, in the towers' order."""
        for data in frame(payload):
            self._report(data)

    def close(self, restore):
        """restore = back to the towers' own lighting."""
        if self.fd is None:
            return
        try:
            if restore:
                for data in HAND_BACK:
                    self._report(data)
        finally:
            fd, self.fd = self.fd, None
            os.close(fd)                        # the lock goes with it


# The front: python3 -m orchestratorgb.devices.lt100 --------------------------------------------------------

def look():
    """What this PC says of the towers, read in /sys and /proc, nothing opened: None where
    no LT100's lighting interface is found, else {node, starts, own_page, may_open, held}."""
    found = LT100.find()
    if found is None:
        return None
    name, described, _ = found
    node = os.path.join(LT100.DEV, name)
    own, start = own_page(described)
    return {'node': node, 'starts': start, 'own_page': own, 'may_open': os.access(node, os.W_OK), 'held': held(node)}


def _rgb(text):
    colour = tuple(int(part) for part in text.split(','))
    if len(colour) != 3 or not all(0 <= part <= 255 for part in colour):
        raise ValueError(f'a colour is three numbers from 0 to 255, like 255,0,0: not {text}')
    return colour


def _lights(text):
    """Lights by their number on the wire, 0 to 53: all, 5, 0-26 or 0,13,26."""
    if text == 'all':
        return frozenset(range(LED_COUNT))
    chosen = set()
    for piece in text.split(','):
        first, _, last = piece.partition('-')
        first, last = int(first), int(last or first)
        if not 0 <= first <= last < LED_COUNT:
            raise ValueError(f'lights are numbered 0 to {LED_COUNT - 1}: not {piece}')
        chosen.update(range(first, last + 1))
    return frozenset(chosen)


def _mark(text):
    """One light in a colour of its own: 0=255,0,0."""
    light, _, colour = text.partition('=')
    lights = _lights(light)
    if len(lights) != 1 or not colour:
        raise ValueError(f'a mark is one light and its colour, like 0=255,0,0: not {text}')
    return next(iter(lights)), _rgb(colour)


def main(argv=None, say=print, sleep=time.sleep):
    """With nothing: what this PC says of the towers, and whether the app would light them;
    nothing is opened. show: take the towers, light them, hand them back."""
    import argparse
    import signal

    parser = argparse.ArgumentParser(prog='python3 -m orchestratorgb.devices.lt100', description=main.__doc__)
    kinds = parser.add_subparsers(dest='what')
    show = kinds.add_parser('show', help='some lights in a colour, the rest in another, for a while, then handed back')
    show.add_argument('colour', type=_rgb, help='red,green,blue from 0 to 255')
    show.add_argument('--lights', type=_lights, default='all',
                      help=f'which lights take the colour, by number on the wire (0 to {LED_COUNT - 1}; the first '
                           f'tower is 0 to {PER_TOWER - 1}): all, 5, 0-26 or 0,13,26')
    show.add_argument('--over', type=_rgb, default=(0, 0, 0), help='the colour of every other light (dark if not given)')
    show.add_argument('--mark', type=_mark, action='append', default=[], metavar='LIGHT=R,G,B',
                      help='one light in a colour of its own, over the rest: 0=255,0,0 (as many marks as wanted)')
    show.add_argument('--seconds', type=float, default=10)
    args = parser.parse_args(argv)

    if args.what is None:
        seen = look()
        ids = f'USB {VID:04x}:{PID:04x}'
        if seen is None:
            say(f"No {NAME}'s lighting interface is on this PC ({ids}, interface {INTERFACE}). Nothing was opened.")
            return 1
        say(f"{NAME} light towers ({ids}): the controller's lighting interface is {seen['node']} (interface "
            f"{INTERFACE}; its description starts {seen['starts']}).")
        ready = seen['own_page'] and seen['may_open'] and not seen['held']
        if not seen['own_page']:
            say("  That is not a maker's own page: the app does not open it.")
        say('  This user may open it.' if seen['may_open'] else f'  This user may not open it yet: {RULE} lets them.')
        say('  Nobody else holds it.' if not seen['held'] else
            "  It is another program's, and the app leaves it alone while that stands: " + '; '.join(seen['held']) + '.')
        say(('The app would light them.' if ready else 'The app would not light them.') + ' Nothing was opened and nothing was sent.')
        return 0 if ready else 2

    def leave(*_):
        raise KeyboardInterrupt
    for name in ('SIGTERM', 'SIGHUP'):      # a kill that can be caught, and a closed terminal, leave through the hand-back too
        try:
            signal.signal(getattr(signal, name), leave)
        except (AttributeError, ValueError):
            pass
    colours = [args.colour if light in args.lights else args.over for light in range(LED_COUNT)]
    for light, colour in args.mark:
        colours[light] = colour
    payload = bytes(part for colour in colours for part in colour)
    lit = 'every light' if len(args.lights) == LED_COUNT else f'{len(args.lights)} of the {LED_COUNT} lights'
    towers, code = None, 0
    try:
        towers = LT100()            # in the try: a stop that comes once they are taken still hands them back
        say(f'Lit: {lit} {",".join(map(str, args.colour))}'
            + (f', the rest {",".join(map(str, args.over))}' if len(args.lights) < LED_COUNT else '')
            + ''.join(f'; light {light} {",".join(map(str, colour))}' for light, colour in args.mark)
            + f'. For {args.seconds:g} s, then handed back (Ctrl-C hands them back at once).')
        for step in range(max(1, round(args.seconds * 10))):    # the same frame ten times a second
            started = time.monotonic()
            towers.send(payload)
            if step == 0:
                say(f'The first frame, {len(COLOUR_REPORTS) + 2} reports, took {1000 * (time.monotonic() - started):.1f} ms to write.')
            sleep(0.1)
    except KeyboardInterrupt:
        pass
    except OSError as error:
        say(str(error))
        code = 2
    finally:
        if towers is not None:
            try:
                towers.close(restore=True)
                say('Handed back to their own lighting.')
            except OSError as error:
                say(f'The hand-back failed: {error}')
                code = 2
    return code


if __name__ == '__main__':
    raise SystemExit(main())
