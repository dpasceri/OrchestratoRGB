"""RAM bit-swap: the two sticks trade their LEDs one at a time, forever.

Near stick wears one standing color, far stick the other. Each pass
draws a fresh order of the five rows from SystemRandom (hardware entropy —
no seed, no repeating cycle) and swaps them 1:1 across the sticks with a
short crossfade, until the sides have fully exchanged; then again, new order.

Transport: raw i2c single-byte register writes straight to the ENE
controllers. Block-style writes silently wedge on this PIIX4/ENE combo
(survives warm reset, only a cold power-off clears it); single-byte register
writes keep working, so that's all we use. This worker is the sole RAM
writer, so there is no bus contention; no other RGB program may write the
sticks (docs/HARDWARE.md, "Ownership and timing").

Only where this PC's config's `ram` says so. A board's memory bus carries
more than lit sticks, and the places written here (two that are the PC's own,
and 0x77, where every controller of this family wakes) may on another PC be
another maker's light controller, a bus switch or something else: a write
there is a write to a stranger's hardware. So no bus's device file is opened,
nothing is read from a bus and nothing is written to one unless this PC's own
config says that its sticks are the kind this file speaks to (config.py,
`ram`: the kind, the board they are in, the two places they stand at). That
word permits. What the kernel says for sure, read under /sys with no bus
touched, can only take the permission away (allowed). Without the word the
worker says once why it lights nothing, reports both sticks as not there and
waits for its stop.

    python3 -m orchestratorgb.devices.ram     what this PC says for sure, what its config says of its
                              sticks, and whether the app would write. It opens no bus.

While the deck's Time Warp page holds the fans in a colour, both sticks stand
in that colour. It lies over the swaps as a tint
(warp_match.py) that comes and goes with the fans; the swaps go on under it,
so the sticks come back wherever the trade has got to.

The main brightness (the deck's left dial, the API's `brightness_percent`)
dims both sticks as it dims the fans. The worker sets only the colour of each
light, so a dimmer stick is sent darker colours and at 0 every light is sent
black. It takes the brightness the engine says every light is at
(telemetry.playing), so the sticks are at full while Time Warp is on, as the
fans are (RamOutput)."""
import ctypes
import glob
import json
import os
import random
import time

try:
    import fcntl                  # the SMBus writes are Linux ioctls
except ImportError:               # not Linux: this file still loads, and find_bus finds no bus
    fcntl = None

from ..pc import config
from ..engine import warp_match
from ..map import kinds
from ..themes.anims import SCENES

RAM_LEDS_PER = 5             # LEDs per stick
KIND = 'trident-z-rgb-ddr4'  # the one kind of stick this file speaks to (kinds.STICKS)

# What the kernel says for sure is read under here (a test points it at a made-up one): its
# own name for the bus the sticks are on, of which this is a part ("SMBus PIIX4 adapter port 0
# at 0b00" on one PC), and its name for the driver that bus belongs to.
SYS = '/sys'
BUS_NAME = 'PIIX4 adapter port 0'
BUS_DRIVER = 'piix4_smbus'

# PIIX4 is SMBus-protocol-only (raw i2c writes -> ENOTSUP), so we speak the
# kernel's I2C_SMBUS ioctl directly, same as i2c-tools.
I2C_SLAVE = 0x0703
I2C_SMBUS = 0x0720
SMBUS_WRITE = 0
SMBUS_READ = 1
SMBUS_BYTE = 1
SMBUS_BYTE_DATA = 2
SMBUS_WORD_DATA = 3


class _SMBusData(ctypes.Union):
    _fields_ = [("byte", ctypes.c_ubyte), ("word", ctypes.c_ushort),
                ("block", ctypes.c_ubyte * 34)]


class _SMBusIoctl(ctypes.Structure):
    _fields_ = [("read_write", ctypes.c_ubyte), ("command", ctypes.c_ubyte),
                ("size", ctypes.c_uint), ("data", ctypes.POINTER(_SMBusData))]

# standing per-stick colors (near, far)
DAY = ((0x00, 0xA8, 0xFF), (0x26, 0x38, 0xFF))
# The tint is painted as it will stand this much later: a paint of all ten
# lights takes about 0.06 s on the bus (0.03 s a stick) and the worker comes
# round every 0.1 s, so painted as it stands at that moment a fade reached
# the sticks about a quarter of a second after the fans (read off a live
# app: whole in the colour 0.75 s after the press, the fans 0.5).
TINT_AHEAD = 0.1

FPS = 10                     # SMBus-safe cadence
FADE_S = 0.7                 # crossfade of one swapped pair
GAP_S = (0.6, 1.4)           # dwell between swaps
PASS_PAUSE_S = (1.8, 3.5)    # dwell after a full exchange
REFUSED_S = 2.0              # how often a worker that may not write says so again to the API

rng = random.SystemRandom()


class Refused(Exception):
    """Why nothing is written to this PC's memory bus, in words."""


def _text(path):
    with open(path, encoding='utf-8', errors='replace') as file:
        return file.read().strip()


def board():
    """This PC's board by the name it gives itself, or None where it gives none."""
    try:
        return _text(f"{SYS}/class/dmi/id/board_name")
    except OSError:
        return None


def find_bus():
    """The number of the bus the kernel names BUS_NAME. OSError when it names none: the
    worker looks again, since a bus's driver may load late. Refused when it names more than
    one: nothing read here says which of them the sticks are on."""
    found = sorted(int(p.rsplit("i2c-", 1)[1].split("/")[0])
                   for p in glob.glob(f"{SYS}/bus/i2c/devices/i2c-*/name") if BUS_NAME in _text(p))
    if not found:
        raise OSError("PIIX4 SMBus port 0 not found")
    if len(found) > 1:
        raise Refused(f'the kernel names {len(found)} buses "{BUS_NAME}" '
                      f'({", ".join(f"i2c-{bus}" for bus in found)}), and which the sticks are on cannot be read')
    return found[0]


def bus_driver(bus):
    """The kernel's name for the driver of the device that bus `bus` is part of, or None
    where it names none."""
    owner = os.path.dirname(os.path.realpath(f"{SYS}/bus/i2c/devices/i2c-{bus}"))
    try:
        return os.path.basename(os.readlink(os.path.join(owner, "driver")))
    except OSError:
        return None


def kernel_devices(bus):
    """{place: the kernel's name for it} for every device the kernel itself keeps on bus
    `bus` (a stick's own data, its thermometer, a bus switch), from their names alone. A
    device whose name cannot be read is there all the same."""
    found = {}
    for p in glob.glob(f"{SYS}/bus/i2c/devices/{bus}-*"):
        try:
            place = int(os.path.basename(p).split("-", 1)[1], 16)
        except ValueError:
            continue
        try:
            found[place] = _text(os.path.join(p, "name"))
        except OSError:
            found[place] = "its name cannot be read"
    return found


def word():
    """The word that this PC's sticks are the kind this file speaks to, as the PC's
    own config has it: {'kind', 'board', 'addresses'} (config.py, `ram`). Refused when the
    config holds no such word."""
    said = config.get()['ram']
    if said is None:
        raise Refused("this PC's config does not say that its memory sticks are a kind the app lights "
                      "(its config.json has no `ram` part that is right; orchestratorgb/pc/config.py says what one holds)")
    if said['kind'] != KIND:
        raise Refused(f"the config's sticks are of the kind {said['kind']}, which this file does not speak to")
    return said


def allowed():
    """Where on this PC this file may write: (the bus's number, (the near stick's place, the
    far one's)). The config's word permits (word). What the kernel says for sure can only
    take the permission away, which it does with Refused: the board is not the one the word
    was said for (a config carried to another PC, or a board changed under it); more than
    one bus has the name; the bus is not its driver's; or the kernel keeps a device of its
    own at a place this file would write to. OSError when the kernel names no such bus.
    Reads the config and /sys. Opens no bus."""
    said = word()
    here = board()
    if here != said['board']:
        raise Refused(f"the config's word was said for the board {json.dumps(said['board'])}, and this PC "
                      + ("does not name its board" if here is None else f"names its board {json.dumps(here)}"))
    bus = find_bus()
    driver = bus_driver(bus)
    if driver != BUS_DRIVER:
        raise Refused(f"i2c-{bus} has the name but " + ("no driver the kernel names" if driver is None
                                                         else f"the driver {driver}") + f", not {BUS_DRIVER}")
    theirs = kernel_devices(bus)
    for place in (ENEDirect.PARK, *said['addresses']):
        if place in theirs:
            raise Refused(f"the kernel keeps a device of its own at {place:#04x} of i2c-{bus} ({theirs[place]}): "
                          "that is no stick's light controller")
    return bus, said['addresses']


class ENEDirect:
    """The two ENE DRAM controllers, driven register-by-register.
    Register map (verified on one PC's sticks): pointer via cmd 0x00 (reg high,
    reg low), data via cmd 0x01, colors at 0x8000+3*led in R,B,G order,
    apply latch at 0x80A0. A shadow copy makes update_leds() delta-only,
    keeping bus load ~an order of magnitude under PIIX4 saturation.

    Made only where allowed() permits: the first thing its making does is ask,
    and with no permission it has opened nothing. The two places it writes to
    (`addr`: 0 the near stick's, 1 the far one's) are the config's, 0x73 and
    0x74 on one PC."""

    PARK = 0x77                  # all ENE chips wake here after a cold boot
    SLOT_INDEX, I2C_ADDRESS = 0x80F8, 0x80F9
    COLORS, APPLY = 0x8000, 0x80A0
    DIRECT, MODE = 0x8020, 0x8021
    MODE_STATIC = 0x01

    def __init__(self):
        self.bus, places = allowed()
        self.addr = dict(enumerate(places))
        # cold boot parks every ENE controller at the shared default 0x77;
        # the sticks' own places don't exist until each stick is assigned its
        # address via the slot-index remap
        if not all(self._acks(a) for a in self.addr.values()):
            self._remap()
        self.fd = {}
        try:
            for dev, addr in self.addr.items():
                fd = os.open(f"/dev/i2c-{self.bus}", os.O_RDWR)
                self.fd[dev] = fd
                fcntl.ioctl(fd, I2C_SLAVE, addr)
            self.shadow = {d: [None] * RAM_LEDS_PER for d in self.addr}
            # cold boots also reset the chips to builtin rainbow mode —
            # program static mode + direct flag explicitly
            for dev in self.addr:
                self._reg(dev, self.DIRECT, 0x01)
                self._reg(dev, self.MODE, self.MODE_STATIC)
                self._reg(dev, self.APPLY, 0x01)
        except Exception:
            self.close()
            raise

    def _acks(self, addr):
        try:
            fd = os.open(f"/dev/i2c-{self.bus}", os.O_RDWR)
            fcntl.ioctl(fd, I2C_SLAVE, addr)
            data = _SMBusData()
            arg = _SMBusIoctl(read_write=SMBUS_READ, command=0,
                              size=SMBUS_BYTE, data=ctypes.pointer(data))
            fcntl.ioctl(fd, I2C_SMBUS, arg)
            os.close(fd)
            return True
        except OSError:
            try:
                os.close(fd)
            except (OSError, UnboundLocalError):
                pass
            return False

    def _remap(self):
        """Move the sticks from the place they all wake at to their own.

        A cold start parks every controller of this family at PARK, all of
        them answering there at once and none at a place of its own, so until
        each is moved one stick cannot be told from the other. The move: all
        of them are told a slot's number (SLOT_INDEX) and then a new place
        (I2C_ADDRESS), and the one in that slot takes it; slot after slot,
        until both of the config's places answer.

        This is the most dangerous write in the file: PARK is shared by every
        controller of the family on the bus, and on another PC something else
        may answer there. It is reached from __init__ alone, after allowed():
        under the config's word and no sooner."""
        if not self._acks(self.PARK):
            raise OSError("no ENE controllers found (neither mapped nor parked)")
        fd = os.open(f"/dev/i2c-{self.bus}", os.O_RDWR)
        fcntl.ioctl(fd, I2C_SLAVE, self.PARK)
        targets = [a for a in self.addr.values() if not self._acks(a)]
        try:
            for slot in range(8):
                if not targets or not self._acks(self.PARK):
                    break
                self._reg_fd(fd, self.SLOT_INDEX, slot)
                self._reg_fd(fd, self.I2C_ADDRESS, targets[0] << 1)
                time.sleep(0.02)
                if self._acks(targets[0]):
                    print(f"remapped parked ENE (slot {slot}) to "
                          f"{targets[0]:#04x}", flush=True)
                    targets.pop(0)
        finally:
            os.close(fd)
        if targets:
            raise OSError(f"ENE remap incomplete, still missing {targets}")

    @staticmethod
    def _reg_fd(fd, reg, val):
        # pointer: word write on cmd 0x00, register byte-swapped (wire order
        # = reg high byte, reg low byte); then data byte on cmd 0x01
        for cmd, size, data in (
                (0x00, SMBUS_WORD_DATA,
                 _SMBusData(word=((reg >> 8) | ((reg & 0xFF) << 8)))),
                (0x01, SMBUS_BYTE_DATA, _SMBusData(byte=val & 0xFF))):
            arg = _SMBusIoctl(read_write=SMBUS_WRITE, command=cmd, size=size,
                              data=ctypes.pointer(data))
            fcntl.ioctl(fd, I2C_SMBUS, arg)

    def _reg(self, dev, reg, val):
        self._reg_fd(self.fd[dev], reg, val)

    def update_leds(self, dev, colors):
        dirty = False
        for i, (r, g, b) in enumerate(colors):
            c = (int(r) & 0xFF, int(g) & 0xFF, int(b) & 0xFF)
            if self.shadow[dev][i] == c:
                continue
            base = self.COLORS + 3 * i
            self._reg(dev, base, c[0])
            self._reg(dev, base + 1, c[2])
            self._reg(dev, base + 2, c[1])
            self.shadow[dev][i] = c
            dirty = True
        if dirty:
            self._reg(dev, self.APPLY, 0x01)

    def close(self):
        for fd in self.fd.values():
            try:
                os.close(fd)
            except OSError:
                pass


NAME, NAME_LENGTH, READ_COMMAND = 0x1000, 16, 0x81


def ene_name(fd):
    """What the controller answering on `fd` calls itself: NAME_LENGTH bytes.

    CALLED BY NOTHING, and not to be until it has been tried on the real
    sticks with the owner there. It is here as a second lock for later:
    asked before the first write to a place, the name would tell a stick's
    controller from anything else that answers there. Each byte is two
    transfers: the pointer as for a write (a word on command 0x00), then a
    byte read on READ_COMMAND, which reads the register pointed at.

    Not known, each to be seen on the real sticks before anything leans on it:
    - whether a register read is safe on this bus at all. Block writes wedge
      it until a cold power-off, and nobody has read a register of these
      sticks back since the app took them over (the one read it makes is the
      bare byte that asks whether a place answers, _acks);
    - that READ_COMMAND and NAME are right for these sticks, and what they
      answer. Both are how this family's controllers are believed to be read,
      and no name is written down here to compare with;
    - what comes back from PARK after a cold start, where both sticks answer
      at once.

    And it is no pure read: the pointer is a write of three bytes to whatever
    answers there, before anything is known of it."""
    name = bytearray()
    for at in range(NAME, NAME + NAME_LENGTH):
        pointer = _SMBusData(word=((at >> 8) | ((at & 0xFF) << 8)))
        fcntl.ioctl(fd, I2C_SMBUS, _SMBusIoctl(read_write=SMBUS_WRITE, command=0x00, size=SMBUS_WORD_DATA,
                                              data=ctypes.pointer(pointer)))
        data = _SMBusData()
        fcntl.ioctl(fd, I2C_SMBUS, _SMBusIoctl(read_write=SMBUS_READ, command=READ_COMMAND, size=SMBUS_BYTE_DATA,
                                              data=ctypes.pointer(data)))
        name.append(data.byte)
    return bytes(name)


def standing_pair(scene=None):
    """(near, far) colors in the scene's theme (its RAM attribute) or the
    standing look above."""
    return getattr(SCENES.get(scene), 'RAM', DAY)


def lerp(a, b, p):
    return tuple(x + (y - x) * p for x, y in zip(a, b))


def smoothstep(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


def paint(client, grid):
    shown = client.tinted(grid)
    for dev in (0, 1):
        client.update_leds(dev, shown[dev])


def fade_to(client, grid, target, secs, stop):
    steps = max(2, round(secs * FPS))
    start = [row[:] for row in grid]
    for k in range(1, steps + 1):
        if stop:
            break
        p = smoothstep(k / steps)
        for dev in (0, 1):
            grid[dev] = [lerp(a, b, p) for a, b in zip(start[dev], target[dev])]
        paint(client, grid)
        time.sleep(1.0 / FPS)
    for dev in (0, 1):
        grid[dev] = list(target[dev])
    paint(client, grid)


def dwell(client, grid, secs, stop, pair):
    """Idle, repainting ~1/s so anything a stray writer did gets undone, and
    every tick while Time Warp's colour comes or goes over the sticks or the
    main brightness moves; cut short when the standing pair changes (theme
    switched)."""
    end = time.monotonic() + secs
    last = 0.0
    while not stop and time.monotonic() < end and client.pair() == pair:
        if client.due() or time.monotonic() - last >= 1.0:
            paint(client, grid)
            last = time.monotonic()
        time.sleep(1.0 / FPS)


def retint(grid, old, new):
    """A theme change: every LED holding a color of the old pair moves to its
    counterpart in the new one; swap positions are preserved."""
    swap = dict(zip(old, new))
    return [[swap.get(tuple(c), tuple(c)) for c in row] for row in grid]


def run_passes(client, grid, state, stop):
    while not stop:
        order = list(range(RAM_LEDS_PER))
        rng.shuffle(order)
        for i in order:
            if stop:
                return
            pair = client.pair()
            if pair != state["pair"]:
                print("theme change — retinting", flush=True)
                fade_to(client, grid, retint(grid, state["pair"], pair), 1.5, stop)
                state["pair"] = pair

            target = [row[:] for row in grid]
            target[0][i], target[1][i] = target[1][i], target[0][i]
            fade_to(client, grid, target, FADE_S, stop)
            dwell(client, grid, rng.uniform(*GAP_S), stop, state["pair"])
        dwell(client, grid, rng.uniform(*PASS_PAUSE_S), stop, state["pair"])


class RamOutput:
    def __init__(self, client, state, telemetry):
        self.client, self.state, self.telemetry = client, state, telemetry
        self.tint = warp_match.Tint()       # Time Warp's colour over the sticks
        self.level = 1.0                    # the main brightness both sticks are painted at, 0 to 1 (tinted)
        self.showed_case = False
        self.painted = None                 # what was last painted: (the tint's colour, its share, the main brightness)

    def pair(self):
        return standing_pair(self.state.view()['scene'])

    def _now(self):
        """What to paint now: (the time the tint is painted for, (the tint's colour, its
        share, the main brightness)), all from one look at what the engine says it plays
        (telemetry.playing). The main brightness is the one every light is at there: what
        the left dial or the API set, and full while Time Warp is on. So the sticks dim
        with the fans. Before the engine's first frame it is the one the settings hold."""
        playing = self.telemetry.playing
        now = time.monotonic()
        self.tint.see(playing, now)
        now += TINT_AHEAD
        level = self.state.view()['brightness_percent'] / 100 if playing is None else playing[2]
        return now, (*self.tint.at(now), level)

    def due(self):
        """Whether the tint or the main brightness has moved since the last paint:
        while the tint comes or goes, or the dial turns, the worker paints every tick."""
        # A moving scene needs the normal tick through a swap's dwell as
        # well. Paint once more when it ends to uncover the standing pair.
        return self.showed_case or getattr(self.telemetry, 'case_lights', None) is not None or self._now()[1] != self.painted

    def tinted(self, grid):
        """Both sticks' colours with Time Warp's colour over them, at one moment for
        both; that moment's main brightness is kept for both as well (update_leds)."""
        now, self.painted = self._now()
        self.level = self.painted[2]
        picture = getattr(self.telemetry, 'case_lights', None)
        self.showed_case = picture is not None
        if self.showed_case:
            grid = [picture.over(row, colours) for row, colours in zip(grid, picture.ram)]
        return [self.tint.over(row, now) for row in grid]

    def update_leds(self, dev, colors):
        colors = self.state.colors(f'ram-{dev}', colors)
        if self.level != 1.0:           # the main brightness, over whatever is set for the stick itself
            colors = [tuple(part * self.level for part in color) for color in colors]
        self.client.update_leds(dev, colors)
        self.telemetry.output(f'ram-{dev}', True, colors)

    def close(self):
        self.client.close()


def run(stop, state, telemetry):
    refused = None
    while not stop and refused is None:
        client = None
        try:
            word()          # asked here as well: a stand-in for the sticks is lit no sooner than they are
            client = RamOutput(ENEDirect(), state, telemetry)
            animation = {"pair": client.pair()}
            grid = [[animation["pair"][0]] * RAM_LEDS_PER,
                    [animation["pair"][1]] * RAM_LEDS_PER]
            paint(client, grid)
            print("standing colors on — passes begin", flush=True)
            run_passes(client, grid, animation, stop)
        except Refused as why:
            refused = str(why)
        except OSError as e:
            if stop:
                break
            for dev in (0, 1):
                telemetry.output(f'ram-{dev}', False, reason=str(e))
            print(f"i2c error ({e}) — retrying in 5s", flush=True)
            stop.wait(5)
        finally:
            if client is not None:
                client.close()

    if refused is not None:
        # no permission: said once, both sticks reported as not there for as long as the app
        # runs, and nothing touched. The word is read again when the app next starts.
        print(f"the RAM's lights are left alone: {refused}", flush=True)
        while not stop:
            for dev in (0, 1):
                telemetry.output(f'ram-{dev}', False, reason=refused)
            stop.wait(REFUSED_S)
        return

    # land back on the clean standing look
    try:
        client = ENEDirect()
        pair = standing_pair(state.view()['scene'])
        for dev in (0, 1):
            client.update_leds(dev, [pair[dev]] * RAM_LEDS_PER)
        client.close()
        print("stopped — standing colors restored", flush=True)
    except OSError:
        print("stopped — could not reach the i2c bus to restore", flush=True)
    except Refused as why:              # the word was taken away while the worker ran
        print(f"stopped — the sticks are left as they stand: {why}", flush=True)


def main(say=print):
    """python3 -m orchestratorgb.devices.ram: what the kernel says for sure, what this PC's config says of
    its sticks, and whether the app would write to its memory bus. Opens no bus."""
    here = board()
    say("this PC's board, as a config's `ram` part names it: "
        + ("the PC does not name it" if here is None else json.dumps(here)))
    try:
        bus = find_bus()
        name = _text(f"{SYS}/bus/i2c/devices/i2c-{bus}/name")
        theirs = kernel_devices(bus)
        say(f'the memory bus: i2c-{bus}, "{name}", driver {bus_driver(bus)}')
        say("the kernel's own devices on it: "
            + (", ".join(f"{place:#04x} {theirs[place]}" for place in sorted(theirs)) or "none"))
    except (OSError, Refused) as why:
        say(f"the memory bus: {why}")
    said = config.get()['ram']
    say("the config's word: " + ("none" if said is None else
                                 f"{kinds.STICKS[said['kind']].name}, in the board {json.dumps(said['board'])}, at "
                                 + " and ".join(f"{place:#04x}" for place in said['addresses'])))
    try:
        bus, places = allowed()
        say(f"the app writes the lights of two sticks at {places[0]:#04x} and {places[1]:#04x} of i2c-{bus}; after a "
            f"cold start it first writes to {ENEDirect.PARK:#04x}, to move the sticks there")
        code = 0
    except (OSError, Refused) as why:
        say(f"nothing is written to the memory bus: {why}")
        code = 1
    say("This command opened no bus and wrote nothing.")
    return code


if __name__ == '__main__':
    raise SystemExit(main())
