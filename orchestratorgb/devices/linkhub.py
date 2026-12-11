"""An iCUE LINK System Hub (1b1c:0c3f): the one file that knows how it is spoken to.

It loads by itself: Python's own library and nothing from the app, so it runs
on Windows and on Linux alike. What a hub is told and what it answers was read
in the hub service's source and heard on two real hubs (docs/windows/hub.md has
both, and says which is which).

A packet is 512 bytes either way. Going out: who it is for (0 the hub, 25 the
power supply behind it), a 1, the command, then what belongs to the command.
Coming back: who answers, an error byte, the command again, a status byte, then
the answer. Both systems want a report number, 0, in front of what is written, so
what is written is 513 bytes. Windows puts that number in front of what is read
too (WindowsDoor takes it off); Linux gives the 512 as they came (LinuxDoor).

Stdlib only.
"""
import atexit
from collections import namedtuple
import os
import struct
import sys
import threading
import time

REPORT = 512                # a packet, either way
OUT = REPORT + 1            # what is written: the report number the system wants in front, then the packet
FIRST = 508                 # how much of a write one packet holds
HUB, SUPPLY = 0, 25         # who a packet is for

SOFTWARE = bytes((0x01, 0x03, 0x00, 0x02))      # we drive the hub
HANDBACK = bytes((0x01, 0x03, 0x00, 0x01))      # the hub drives itself again
FIRMWARE = bytes((0x02, 0x13))
OPEN = bytes((0x0d, 0x01))                      # then the place
CLOSE = bytes((0x05, 0x01, 0x01))               # then the place
READ = bytes((0x08, 0x01))                      # then the place
WRITE = bytes((0x06, 0x01))
OPEN_COLOURS = bytes((0x0d, 0x00))              # then the colours' place; it stays open
WRITE_COLOURS = bytes((0x06, 0x00))             # the first packet of a colour frame
MORE_COLOURS = bytes((0x07, 0x00))              # each further one

# The places a hub keeps things in, and the type each one's data carries.
LIST, SPEEDS, TEMPERATURES, SET_SPEEDS, COLOURS = 0x36, 0x17, 0x21, 0x18, 0x22
LIST_TYPE, SPEEDS_TYPE, TEMPERATURES_TYPE, SET_SPEEDS_TYPE, COLOURS_TYPE = 0x21, 0x25, 0x10, 0x07, 0x12
WARP, WARP_TYPE = 0x37, 0x35                    # each fan's Time Warp ("playback strobing" in the hub's own words)
# The two places of a power supply behind a hub (asked of the supply, not of the hub): its rails' volts and their amps.
SUPPLY_VOLTS, SUPPLY_AMPS = 0x28, 0x29
SUPPLY_PLACES = (SUPPLY_VOLTS, SUPPLY_AMPS)
APPLY = bytes((0x15, 0x01))                     # after a Time Warp write: apply it

Reply = namedtuple('Reply', 'who error command status data')
Reply.ok = property(lambda reply: not reply.error and not reply.status)
Reply.type = property(lambda reply: int.from_bytes(reply.data[:2], 'little'))


def packet(command, rest=b'', to=HUB):
    """The 513 bytes to write: one command for the hub, or for what is behind it."""
    body = bytes((0, to, 1)) + bytes(command) + bytes(rest)
    if len(body) > OUT:
        raise ValueError(f'{len(body) - 3} bytes do not fit one packet ({REPORT - 2})')
    return body.ljust(OUT, b'\0')


def as_it_came(reply):
    """A reply's bytes again, from who answers on: what a reader of the hub's own replies is handed."""
    return bytes((reply.who, reply.error, reply.command, reply.status)) + bytes(reply.data)


def read_reply(raw):
    """A reply as it came, with or without Windows' report number in front."""
    raw = bytes(raw)
    if len(raw) == OUT:
        raw = raw[1:]
    if len(raw) < 4:
        raise ValueError('a reply has at least four bytes')
    return Reply(raw[0], raw[1], raw[2], raw[3], raw[4:])


def write_packets(first, more, kind, data, to=HUB):
    """The packets of one write: a 16-bit length (the data and its type), two zeros,
    the type, the data. What does not fit the first packet goes in further ones."""
    data = bytes(data)
    body = (len(data) + 2).to_bytes(2, 'little') + b'\0\0' + kind.to_bytes(2, 'little') + data
    pieces = [body[at:at + FIRST] for at in range(0, len(body), FIRST)]
    return [packet(more if index else first, piece, to) for index, piece in enumerate(pieces)]


def colour_packets(colours):
    """One colour frame: three bytes a light (red, green, blue), every lit device in
    the order of its channel."""
    return write_packets(WRITE_COLOURS, MORE_COLOURS, COLOURS_TYPE, colours)


# What is plugged in ---------------------------------------------------------------------

Device = namedtuple('Device', 'channel kind model id name lights role known')
Device.pump = property(lambda device: device.role in ('cooler', 'pump'))
Device.speed = property(lambda device: device.role in ('fan', 'cooler', 'pump', 'supply'))
Device.supply = property(lambda device: device.role == 'supply')

CAP_LIGHTS = 24             # a cooler's screen cap adds these to the cooler's own

# kind: (models or None for any, name, lights, role). A cooler is a pump, a radiator's fans
# and lights as one device on one channel; a 'pump' is a pump with a reservoir.
KINDS = {
    1: ((None, 'iCUE LINK QX RGB', 34, 'fan'),),
    2: ((None, 'iCUE LINK LX RGB', 18, 'fan'),),
    3: ((None, 'iCUE LINK RX RGB MAX', 8, 'fan'),),
    4: ((None, 'iCUE LINK RX MAX', 0, 'fan'),),
    15: ((None, 'iCUE LINK RX RGB', 8, 'fan'),),
    19: ((None, 'iCUE LINK RX', 0, 'fan'),),
    16: ((None, 'VRM Cooler Module', 0, 'fan'),),
    27: ((None, 'iCUE COMMANDER DUO', 0, 'fan'),),
    10: ((None, 'iCUE LINK XG3 HYBRID', 22, 'fan'),),
    7: (((0, 4), 'iCUE LINK H100i', 20, 'cooler'), ((1,), 'iCUE LINK H115i', 20, 'cooler'),
        ((2, 5), 'iCUE LINK H150i', 20, 'cooler'), ((3,), 'iCUE LINK H170i', 20, 'cooler')),
    17: (((0, 4), 'iCUE LINK TITAN 240', 20, 'cooler'), ((1,), 'iCUE LINK TITAN 280', 20, 'cooler'),
         ((2, 5), 'iCUE LINK TITAN 360', 20, 'cooler'), ((3,), 'iCUE LINK TITAN 420', 20, 'cooler')),
    12: ((None, 'iCUE LINK XD5 ELITE', 22, 'pump'),),
    25: ((None, 'iCUE LINK XD6 ELITE', 22, 'pump'),),
    9: ((None, 'iCUE LINK XC7 ELITE', 24, 'block'),),
    13: ((None, 'iCUE LINK XG7 RGB', 16, 'block'),),
    5: ((None, 'iCUE LINK ADAPTER', 0, 'other'),),
    11: (((0,), 'HX1000i', 0, 'supply'), ((1,), 'HX1200i', 0, 'supply'), ((2,), 'HX1500i', 0, 'supply')),
    6: ((None, "a cooler's screen cap", 0, 'cap'),),
    14: ((None, "an XD5 ELITE's screen", 0, 'cap'),),
}


def describe(kind, model):
    """(name, lights, role, known) for a kind and model. A kind this file has never heard of
    is kept as it is: no lights, nothing to set. A model it has not heard of, of a kind it
    has, is taken for that kind, so that a pump is never missed."""
    known = KINDS.get(kind)
    if not known:
        return f'kind {kind}, model {model}', 0, 'other', False
    for models, name, count, role in known:
        if models is None or model in models:
            return name, count, role, True
    _, name, count, role = known[0]
    return f'{name} (model {model})', count, role, False


def devices(data):
    """What is plugged in, from the data of the list (a reply's bytes from 4 on, and when the
    list took more than one read, the reads joined): the type, a count of channels, then for
    each channel from 1 up eight bytes and an id. The third of the eight is the kind, the
    fourth the model, the eighth the id's length; no id means nothing is there."""
    data = bytes(data)
    found = []
    if len(data) < 3:
        return found
    at = 3
    for channel in range(1, data[2] + 1):
        if at + 8 > len(data):
            break
        kind, model, length = data[at + 2], data[at + 3], data[at + 7]
        at += 8
        if not length:
            continue
        ident = data[at:at + length].decode('ascii', 'replace')
        at += length
        name, count, role, known = describe(kind, model)
        found.append(Device(channel, kind, model, ident, name, count, role, known))
    if any(device.role == 'cap' for device in found):
        found = [device._replace(lights=device.lights + CAP_LIGHTS) if device.role == 'cooler' else device
                 for device in found]
    return found


def lights(found):
    """How many lights a hub's devices have together: a colour frame is three bytes each."""
    return sum(device.lights for device in found)


# Speeds and temperatures ----------------------------------------------------------------

TABLES = {SPEEDS_TYPE: 'rpm', TEMPERATURES_TYPE: 'temperature_c'}
PLACES = {SPEEDS: 'rpm', TEMPERATURES: 'temperature_c'}         # what the table read at each place is of


def table(reply):
    """A hub's own table of speeds or of temperatures, from its reply to a read:
    ('rpm' or 'temperature_c', {channel: value, or None where nothing answers}).
    None for any reply that is not one. After the type comes a count, then three bytes a
    channel from 0 up: a status, 0 when something answers there, and a signed 16-bit number,
    rpm as it stands and temperatures in tenths of a degree. A fan standing still is 0, not
    None. The listener (tools/windows/hub_listen.py) reads with this too."""
    if not isinstance(reply, Reply):
        try:
            reply = read_reply(reply)
        except ValueError:
            return None
    if reply.who != HUB or reply.command != READ[0] or not reply.ok or len(reply.data) < 3:
        return None
    what = TABLES.get(reply.type)
    count = reply.data[2]
    if what is None or not 1 <= count <= 128 or len(reply.data) < 3 + 3 * count:
        return None
    values = {}
    for channel in range(count):
        status, raw = struct.unpack_from('<Bh', reply.data, 3 + 3 * channel)
        values[channel] = None if status else (raw if what == 'rpm' else raw / 10)
    return what, values


# Colours --------------------------------------------------------------------------------

def layout(found):
    """Where each device's lights sit in its hub's frame: (channel, first light, how many),
    in the order of the channels. Which light is where in the case is not known here: that
    is the map, and the map is made with someone looking."""
    places, at = [], 0
    for device in sorted(found, key=lambda device: device.channel):
        if device.lights:
            places.append((device.channel, at, device.lights))
            at += device.lights
    return places


def frame(found, paint):
    """One colour frame for a hub: three bytes a light, red, green, blue. `paint` is one
    colour for every light, or {channel: a colour for that device, or its lights one by one}.
    A device that is not named stays dark."""
    places = layout(found)
    colours = bytearray(3 * sum(count for _, _, count in places))
    if not isinstance(paint, dict):
        paint = {channel: paint for channel, _, _ in places}
    lit = {channel: (at, count) for channel, at, count in places}
    for channel, colour in paint.items():
        if channel not in lit:
            raise ValueError(f'channel {channel} has no lights on this hub')
        at, count = lit[channel]
        colour = bytes(colour)
        if len(colour) == 3:
            colour *= count
        if len(colour) != 3 * count:
            raise ValueError(f'channel {channel} has {count} lights: {3 * count} bytes, not {len(colour)}')
        colours[3 * at:3 * (at + count)] = colour
    return bytes(colours)


PORT_BUDGET = 238           # what one port's lights may draw: this many lights at full white


def port(channel):
    """Which of a hub's two ports a channel is on: 1 to 12 are one, 13 to 24 the other."""
    return 1 if channel <= 12 else 2


def budgeted(found, colours):
    """The frame as it may go out, and {port: how far it was dimmed} for the ports it was.

    A port's budget is in what its lights draw for this very frame, never in a count of
    devices: a light at full white counts 1, at half white a half, black nothing, and a
    port may carry PORT_BUDGET of that. A frame is dimmed only if it would go over, only
    on the port that would, and only as far as needed to come back to the budget, every
    light on that port alike. A picture that never reaches the budget is never touched.

    Every light counts as the heaviest kind measured (a QX fan's; docs/windows/limits.md),
    so the kinds that draw less are held a little short of what they could take. Like the
    floors for a fan and a pump this cannot be switched off, and a larger budget is the
    owner's word, not a setting."""
    colours = bytes(colours)
    places = layout(found)
    if len(colours) != 3 * sum(count for _, _, count in places):
        raise ValueError(f'this hub has {sum(count for _, _, count in places)} lights: '
                         f'a frame is {3 * sum(count for _, _, count in places)} bytes, not {len(colours)}')
    spans = {}
    for channel, at, count in places:
        spans.setdefault(port(channel), []).append((3 * at, 3 * (at + count)))
    dimmed, out = {}, None
    for where, parts in spans.items():
        load = sum(sum(colours[start:end]) for start, end in parts) / 765
        if load > PORT_BUDGET:
            share = PORT_BUDGET / load
            out = out or bytearray(colours)
            for start, end in parts:
                out[start:end] = bytes(int(value * share) for value in colours[start:end])
            dimmed[where] = share
    return (bytes(out) if out else colours), dimmed


class Newest:
    """The one frame waiting to go. A newer frame takes its place: the newest wins and none
    is queued, so the lights never run behind what was last asked for."""

    def __init__(self):
        self._waiting = threading.Condition()
        self._frame = None
        self.overtaken = 0          # frames a newer one replaced before they could go

    def put(self, colours):
        with self._waiting:
            if self._frame is not None:
                self.overtaken += 1
            self._frame = colours
            self._waiting.notify()

    def take(self, timeout=None):
        """The waiting frame, or None when none came in `timeout` seconds."""
        with self._waiting:
            if self._frame is None:
                self._waiting.wait(timeout)
            colours, self._frame = self._frame, None
            return colours


# Speeds, with floors that cannot be turned off -------------------------------------------

FAN_FLOOR = 20              # a fan is never set under this, whatever is asked
PUMP_FLOOR = 50             # nor a pump under this
PUMP_USUAL = 70             # what a pump is given until the owner says otherwise


class PumpNotGiven(ValueError):
    """A hub with a pump on it is not driven, nor its speeds written, without the pump's
    speed: once we drive a hub nothing else keeps its pump turning."""


def speeds(found, wanted, pump=None):
    """What one speed write sets, {channel: percent}, from what is wanted for the fans.

    The floors are applied here and nowhere can they be switched off. Every pump on the
    hub is in every write, at `pump` percent, so a write can never leave it out; with a
    pump plugged in and no `pump` given this refuses. A pump is not named in `wanted`:
    its speed has the one way in. The power supply's own fan is left to the power supply
    unless its channel is named."""
    by_channel = {device.channel: device for device in found}
    pumps = [device for device in found if device.pump]
    if pumps and pump is None:
        raise PumpNotGiven(f'channel {pumps[0].channel} is a pump ({pumps[0].name}): give its speed')
    setting = {}
    for channel, percent in wanted.items():
        device = by_channel.get(channel)
        if device is None or not device.speed:
            raise ValueError(f'channel {channel} has nothing whose speed can be set')
        if device.pump:
            raise ValueError(f'channel {channel} is a pump: its speed is given as pump, not among the fans')
        setting[channel] = max(FAN_FLOOR, min(100, int(round(percent))))
    for device in pumps:
        setting[device.channel] = max(PUMP_FLOOR, min(100, int(round(pump))))
    return dict(sorted(setting.items()))


def speed_data(setting):
    """A speed write's data: a count, then four bytes a channel: the channel, a mode
    (0 is percent), the percent, a zero."""
    return bytes((len(setting),)) + b''.join(bytes((channel, 0, percent, 0)) for channel, percent in sorted(setting.items()))


# Time Warp: a fan's own frozen-blade look ---------------------------------------------------
#
# A switch in each fan, not a pattern of colours: the fan's own controller flashes its
# lights in step with its blades, so the blades look frozen or slowly turning while the
# fan goes on spinning (docs/TIMEWARP.md has what was seen by eye on real fans). The hub
# is only told, for each fan, a mode, a speed and single or double blades. The light of a
# fan in Time Warp must not change at all, and that is the caller's to see to.

WARP_OFF, WARP_FROZEN, WARP_CLOCKWISE, WARP_COUNTER = 0, 1, 2, 3     # a fan's mode
WARP_SLOW, WARP_MEDIUM, WARP_FAST = 0, 1, 2                           # how fast its blades seem to turn
WARP_OUT = (WARP_OFF, WARP_SLOW, False)                               # a fan that is not in Time Warp
# The fans a hub applies it for: QX and LX, seen frozen on real fans, and two real hubs took
# them. An RX RGB (kind 15) the hub refuses: it takes the write and answers the apply with
# status 7, and then applies it for none of the fans named with it. RX fans cannot do Time
# Warp, so an RX is never named.
WARP_KINDS = (1, 2)

Device.warps = property(lambda device: device.role == 'fan' and device.kind in WARP_KINDS)


def warp_data(setting):
    """A Time Warp write's data: a count, then four bytes a fan: the channel, the mode,
    the speed, and 1 for double blades. `setting`: {channel: (mode, speed, double)}."""
    out = bytes((len(setting),))
    for channel, (mode, speed, double) in sorted(setting.items()):
        if not 0 < channel < 256:
            raise ValueError(f'channel {channel} is not a fan')
        if mode not in (WARP_OFF, WARP_FROZEN, WARP_CLOCKWISE, WARP_COUNTER) or speed not in (WARP_SLOW, WARP_MEDIUM, WARP_FAST):
            raise ValueError(f'channel {channel}: mode {mode} and speed {speed} are not ones a fan has')
        out += bytes((channel, mode, speed, 1 if double else 0))
    return out


def warps(reply):
    """{channel: (mode, speed, double)} from a hub's reply to a read of its Time Warp
    settings (as it came, or read already); None when the reply is not that."""
    if not isinstance(reply, Reply):
        try:
            reply = read_reply(reply)
        except ValueError:          # too short to be a reply at all
            return None
    data = reply.data
    if not reply.ok or len(data) < 3 or reply.type != WARP_TYPE or 3 + 4 * data[2] > len(data):
        return None
    return {data[at]: (data[at + 1], data[at + 2], bool(data[at + 3])) for at in range(3, 3 + 4 * data[2], 4)}


# One hub: asking it, driving it, handing it back ------------------------------------------

class Busy(OSError):
    """The hub is answering someone: another program is driving it. Two writers on one hub
    get each other's answers, so nothing is sent."""


class Held(Busy):
    """The hub is another program's on this PC, or will be when that program starts: said
    by the PC itself, before anything of the hub was opened (LinuxDoor.held), or by the
    lock on its node. Nothing was sent."""


class Silent(OSError):
    """The hub did not answer in time."""


class Reading:
    """A hub's speeds and temperatures, asked one question at a time so the lights never
    wait for them.

    A table is four questions (close, in case the place was left open; open; read; close)
    and a reading is two tables. Asked in a row they held the real hubs' lights for about
    50 ms, once a second, which is six frames. So a reading from Hub.reading() asks ONE
    question behind each frame that show() sends, and between two frames there is never
    more than that one. `done` says when it is whole; `tables` then has {place: {channel:
    value}}, as Hub.table() gives each. With no frames going, finish() asks what is left
    in a row.

    A hub has one place open for questions at a time. When something else uses it while a
    reading is in hand (a speed is set, the list is read), the table in hand is asked
    again from its start: a speed is never put off for a reading.

    A place of the power supply's (SUPPLY_PLACES) is asked the same way, each of its four
    questions of the supply behind the hub. What it answers is no table of the hub's:
    `tables` then has the reply to the read as it came (as_it_came), for whoever knows a
    power supply's rails (psu.py), whatever its status. A supply is given SUPPLY_ANSWER
    for each question, less than the hub, because the lights wait meanwhile. One that
    does not answer a question is no hub that stopped answering: `tables` has None for that place, the
    rest of its questions and the supply's other places are left (the lights wait once
    for it and not once a place), and the reading goes on."""

    QUESTIONS = (CLOSE, OPEN, READ, CLOSE)

    def __init__(self, hub, places=(SPEEDS, TEMPERATURES)):
        self.hub, self.places = hub, tuple(places)
        self.tables = {}
        self._place = self._question = 0
        self._quiet = False             # the power supply left a question unanswered in this reading
        self.done = not self.places

    def step(self):
        """Ask the next question. True when the reading is whole."""
        if self.done:
            return True
        while self._quiet and self._question == 0 and self.places[self._place] in SUPPLY_PLACES:
            self.tables.setdefault(self.places[self._place], None)     # a supply that said nothing is not waited for twice
            self._place += 1
            if self._place == len(self.places):
                self.done = True
                return True
        place, question = self.places[self._place], self.QUESTIONS[self._question]
        if place in SUPPLY_PLACES:
            try:
                reply = self.hub.command(question, bytes((place,)), SUPPLY, self.hub.SUPPLY_ANSWER)
            except Silent:
                self.tables.setdefault(place, None)             # what it had answered to the read stands
                self._question = len(self.QUESTIONS) - 1        # this place's other questions are left
                self._quiet = True                              # ... and the supply's other places, for this reading
            else:
                if question == READ:
                    self.tables[place] = as_it_came(reply)
        else:
            reply = self.hub.command(question, bytes((place,)))
            if question == READ:
                found = table(reply)                # a table of another kind than the place's own is no table of it
                self.tables[place] = found[1] if found and found[0] == PLACES.get(place, found[0]) else {}
        self._question += 1
        if self._question == len(self.QUESTIONS):
            self._place, self._question = self._place + 1, 0
            self.done = self._place == len(self.places)
        return self.done

    def again(self):
        """The hub's place for questions was used for something else: ask the table in
        hand from its start."""
        self._question = 0

    def finish(self):
        """Ask whatever is left, in a row, and give the tables."""
        while not self.step():
            pass
        return self.tables


class Hub:
    """One hub, through a door: anything with send(the 513 bytes), receive(seconds) giving
    one reply or None, and close(). The door is how packets get there and back and knows
    nothing else; this class knows nothing of Windows or Linux.

        with Hub(door, pump=PUMP_USUAL) as hub:     # listens first: Busy if someone drives it
            hub.start()                             # takes the hub; the pump's speed goes first
            hub.paint((255, 0, 0))
        # here the hub has been handed back to itself, whatever happened inside

    Asking (firmware, what is plugged in, speeds, temperatures) takes nothing over and
    hands nothing back. Driving does: from start() on, leaving the `with` always sends the
    hand-back, also when an error or Ctrl-C ends it, and once more when the program exits
    if it was never reached. Every fan this put into Time Warp (set_warp) is taken out of
    it on each of those ways out, before the hand-back: a fan left in it would go on
    flashing by itself."""

    ANSWER = 0.5            # seconds a hub is given to answer
    # ... and a power supply behind it, for one question. A supply that has gone quiet is waited for on the thread
    # that sends the lights, so it is given little: the picture stands still for as long. Not yet seen on a real
    # supply how long an answer takes; the hub's own come within a few milliseconds.
    SUPPLY_ANSWER = 0.1
    WARP_ANSWER = 2.0       # ... and to apply a Time Warp change: it holds every light while it does
    SETTLE = 0.5            # the wait after taking a hub over, as the hub service waits
    HANDBACKS = 3           # how often the hand-back is tried before giving up
    SPEED_TRIES = 20        # how often a speed write the hub refuses is sent again

    def __init__(self, door, pump=None, listen=2.0, sleep=time.sleep):
        self.door = door
        self.pump = pump                # percent for every pump on this hub, or None
        self.listen = listen            # seconds to listen for another driver before a session
        self.sleep = sleep
        self.devices = []
        self.dimmed = {}                # {port: share} of the last frame, where a port's budget cut it
        self.took = False               # the take-over was sent and no hand-back since
        self.driving = False            # ... and the hub is ready for colours
        self.warped = {}                # {channel: (mode, speed, double)}: the fans this put into Time Warp, or may have
        self.warp_said = None           # the hub's answers to the last Time Warp change: {'open', 'write', 'apply'}
        self.light_took = []            # how long the hub took to answer each packet of the last frame (light())
        self._lock = threading.Lock()
        self._reading = None            # the Reading that show() asks on with, one question a frame

    def __enter__(self):
        if self.listen:
            try:
                heard = self.heard(self.listen)
            except BaseException:               # the listening itself failed: nothing leaves through __exit__, so the door is closed here
                self.door.close()
                raise
            if heard:
                self.door.close()
                raise Busy(f'{heard} replies in {self.listen} s: another program is driving this hub')
        return self

    def __exit__(self, *error):
        self.stop()

    def heard(self, seconds):
        """How many replies the hub gives in `seconds` when nothing is asked of it."""
        count, end = 0, time.monotonic() + seconds
        while True:
            left = end - time.monotonic()
            if left <= 0:
                return count
            if self.door.receive(min(left, 0.1)) is not None:
                count += 1

    def exchange(self, sent, answer=None):
        """Send one packet and give its reply: the one from whom it was for, to its command.
        `answer`: seconds the hub is given, when it is not the usual."""
        who, command = sent[1], sent[3]
        with self._lock:
            self.door.send(sent)
            end = time.monotonic() + (self.ANSWER if answer is None else answer)
            while True:
                raw = self.door.receive(max(0.0, end - time.monotonic()))
                if raw is None:
                    raise Silent(f'no answer to command 0x{command:02x}')
                reply = read_reply(raw)
                if (reply.who, reply.command) == (who, command):
                    return reply

    def command(self, command, rest=b'', to=HUB, answer=None):
        return self.exchange(packet(command, rest, to), answer)

    # Asking: nothing here takes the hub over.

    def firmware(self):
        data = self.command(FIRMWARE).data
        return f'{data[0]}.{data[1]}.{int.from_bytes(data[2:4], "little")}'

    def read(self, place, twice=False, to=HUB):
        """What is in a place: its first reply, and its data (of both reads when the place
        may hold more than one packet, as the list of a full hub does)."""
        where = bytes((place,))
        self._place_used()
        self.command(CLOSE, where, to)              # in case it was left open
        self.command(OPEN, where, to)
        first = self.command(READ, where, to)
        data = first.data
        if twice and first.ok:
            data += self.command(READ, where, to).data
        self.command(CLOSE, where, to)
        return first, data

    def plugged(self):
        """Ask what is plugged in, and remember it."""
        first, data = self.read(LIST, twice=True)
        self.devices = devices(data) if first.ok and first.type == LIST_TYPE else []
        return self.devices

    def table(self, place):
        """{channel: value} of the speeds (SPEEDS) or the temperatures (TEMPERATURES), with
        None where nothing answers; {} when the hub gave no table. Its four questions go
        in a row: while frames are going, reading() does not hold them up."""
        found = table(self.read(place)[0])
        return found[1] if found else {}

    def reading(self, places=(SPEEDS, TEMPERATURES)):
        """Begin to read the speeds and the temperatures without holding the lights: from
        here on show() asks one question behind each frame, until the Reading this gives is
        `done` (see Reading). One at a time: a new one takes the place of one in hand."""
        self._reading = Reading(self, places)
        return self._reading

    def _place_used(self):
        """The hub's one place for questions is about to be used: a reading in hand asks
        its table again afterwards."""
        if self._reading is not None and not self._reading.done:
            self._reading.again()

    def ask(self):
        """Questions only: the firmware, what is plugged in, speeds, temperatures."""
        return {'firmware': self.firmware(), 'devices': self.plugged(),
                'rpm': self.table(SPEEDS), 'temperature_c': self.table(TEMPERATURES)}

    def warp(self):
        """What the hub's Time Warp place holds: {channel: (mode, speed, double)}; None
        when it does not say. A question: nothing is taken over and nothing is changed.
        Heard on two real hubs: it is the last write, fan for fan, a fan
        taken out listed as out, and it stays through a hand-back. It is not a list of
        the fans that are in Time Warp; `warped` is this file's own count of those."""
        return warps(self.read(WARP)[0])

    # Driving.

    def start(self):
        """Take the hub over. Refused, before anything is taken, when the hub has a pump
        and no speed was given for it, or when it cannot be told whether it has one. The
        pump's speed is the first thing written after the take-over."""
        try:
            self.plugged()
        except Silent:
            self.devices = []
        if self.pump is None and (not self.devices or any(device.pump for device in self.devices)):
            why = 'has a pump' if self.devices else 'does not say what is plugged in'
            raise PumpNotGiven(f'this hub {why}: give the pump\'s speed before driving it')
        self.took = True
        atexit.register(self._last_resort)
        self.command(SOFTWARE)
        self.sleep(self.SETTLE)
        self.plugged()
        if any(device.pump for device in self.devices):
            self.set_speeds({})                     # the pump, before anything else
        self.command(CLOSE, bytes((COLOURS,)))
        self.command(OPEN_COLOURS, bytes((COLOURS,)))
        self.driving = True
        return self.devices

    def set_speeds(self, wanted):
        """Set fans' speeds in percent, {channel: percent}; what was set comes back, with
        the floors applied and every pump in it. Raises when the hub will not take it."""
        if not self.took:
            raise RuntimeError('speeds are set only on a hub that was taken over with start()')
        setting = speeds(self.devices, wanted, self.pump)
        if not setting:
            return setting
        where = bytes((SET_SPEEDS,))
        (write,) = write_packets(WRITE, WRITE, SET_SPEEDS_TYPE, speed_data(setting))
        self._place_used()                          # a speed is not put off for a reading in hand
        for attempt in range(self.SPEED_TRIES + 1):
            if attempt:
                self.sleep(0.1)
            self.command(CLOSE, where)
            self.command(OPEN, where)
            taken = self.exchange(write)
            self.command(CLOSE, where)
            if taken.ok:
                return setting
        raise OSError(f'the hub refused the speeds {self.SPEED_TRIES + 1} times (status {taken.status})')

    def set_warp(self, wanted):
        """Put fans into Time Warp, change how, or take them out: {channel: (mode, speed,
        double)}, and None for out. A fan that is not named keeps what it had. True when
        the hub took the write and applied it; `warp_said` then has its answers, also when
        it did not. A refusal is no error: the lights and the fans go on as they were.

        Only fans are named, never a pump, a cooler or a power supply, and only on a hub
        that was taken over. The hub holds every fan's light while it applies a change:
        about 25 ms and 21 ms more for each fan named, as measured on one PC."""
        if not self.took:
            raise RuntimeError('Time Warp is set only on a hub that was taken over with start()')
        setting = {channel: WARP_OUT if value is None else (value[0], value[1], bool(value[2])) for channel, value in wanted.items()}
        if not setting:
            return True
        fans = {device.channel for device in self.devices if device.role == 'fan'}
        for channel in setting:
            if channel not in fans:
                raise ValueError(f'channel {channel} has no fan: Time Warp is a fan\'s')
        (write,) = write_packets(WRITE, WRITE, WARP_TYPE, warp_data(setting))
        where = bytes((WARP,))
        self._place_used()                          # a reading in hand asks its table again afterwards
        self.command(CLOSE, where)
        opened = self.command(OPEN, where)
        taken = self.exchange(write)
        self.command(CLOSE, where)
        applied = self.exchange(packet(APPLY), self.WARP_ANSWER) if taken.ok else None
        self.warp_said = {'open': opened, 'write': taken, 'apply': applied}
        done = taken.ok and applied is not None and applied.ok
        for channel, value in setting.items():
            if value[0] != WARP_OFF:
                self.warped[channel] = value        # also when the hub's answer was no: it may hold it all the same
            elif done:
                self.warped.pop(channel, None)
        return done

    def unwarp(self):
        """Take out of Time Warp every fan this put into it. False when the hub would
        not; never an error, since this is on every way out."""
        if not self.warped or not self.took:
            return True
        try:
            return self.set_warp(dict.fromkeys(self.warped))
        except (OSError, ValueError):
            return False

    def light(self, colours):
        """Send one frame (see frame()) and nothing behind it. True when the hub acknowledged
        every packet of it; when this comes back the hub has the whole frame, which is the
        moment to take the time at. The frame goes out within each port's budget, always
        (see budgeted()); `dimmed` says which ports the last frame was dimmed on, and how
        far."""
        if not self.driving:
            raise RuntimeError('colours go only to a hub that was taken over with start()')
        colours, self.dimmed = budgeted(self.devices, colours)
        took, acknowledged = [], True
        for sent in colour_packets(colours):
            began = time.monotonic()
            acknowledged = self.exchange(sent).ok and acknowledged
            took.append(time.monotonic() - began)
        self.light_took = took          # how long the hub took to answer each packet of this frame, in seconds
        return acknowledged

    def show(self, colours):
        """Send one frame (light()). True when the hub acknowledged every packet of it.
        Behind the frame goes one question of a reading in hand (see reading()), and never
        more than one."""
        acknowledged = self.light(colours)
        if self._reading is not None and not self._reading.done:
            self._reading.step()
        return acknowledged

    def paint(self, paint):
        """One colour for everything, or {channel: colours}: frame() and show() in one."""
        return self.show(frame(self.devices, paint))

    def run(self, newest, stop):
        """Send whatever is newest in `newest` until `stop` (a threading.Event) is set. A
        frame put while another is on its way waits; a newer one replaces it. A reading in
        hand is asked on with when no frame comes, so it ends whether or not frames go."""
        sent = 0
        while not stop.is_set():
            asking = self._reading is not None and not self._reading.done
            colours = newest.take(0.0 if asking else 0.1)
            if colours is not None:
                self.show(colours)
                sent += 1
            elif asking:
                self._reading.step()
        return sent

    # Handing back.

    def hand_back(self):
        """Tell the hub to drive itself again. True when it answered. Sent whether or not
        this session took the hub: it is also the way out of a session that died. Before
        it, every fan this put into Time Warp is taken out of it."""
        self.unwarp()
        answered = False
        for _ in range(self.HANDBACKS):
            try:
                answered = self.command(HANDBACK).ok
            except OSError:
                continue
            if answered:
                break
        self.took = self.driving = False
        self.warped = {}
        atexit.unregister(self._last_resort)
        return answered

    def stop(self):
        """Leave the hub: hand it back if it was taken, then close the door. Always."""
        try:
            if self.took:
                self.hand_back()
        finally:
            self.door.close()

    def _last_resort(self):
        """When the program ends and stop() was never reached."""
        if self.took:
            try:
                self.hand_back()
            except Exception:           # the program is ending: nothing useful is left to do with it
                pass


# Reaching a hub ----------------------------------------------------------------------------

VID, PID = 0x1B1C, 0x0C3F
INTERFACE = 0               # the hub's control interface: the one its replies come on


def short(serial):
    """A serial as it is printed and written down: its two ends."""
    return f'{serial[:4]}...{serial[-4:]}' if serial and len(serial) > 10 else str(serial)


def pick(serials, wanted):
    """The one serial among `serials` that `wanted` names: all of it, or its start. A hub is
    picked by its serial and never by the order the system lists hubs in, so no name, a
    name no hub has and a name two hubs share are all refused."""
    wanted = (wanted or '').strip().upper()
    matches = [serial for serial in serials if wanted and serial.upper().startswith(wanted)]
    if len(matches) == 1:
        return matches[0]
    here = ', '.join(sorted(short(serial) for serial in serials)) or 'none'
    if not wanted:
        raise LookupError(f'say which hub, by the start of its serial (here: {here})')
    raise LookupError(f'{"no" if not matches else "more than one"} hub\'s serial starts with {wanted} (here: {here})')


class WindowsDoor:
    """The Windows way to a hub: its control interface opened as a file, through ctypes and
    Windows' own libraries, nothing installed. send(), receive() and close() are all a Hub
    needs; the Linux way in (LinuxDoor) stands beside this one with the same three.

    Opened for listening only (write=False) it can hear a hub that another program drives
    and cannot send. A hub is found by its USB ids and told from its twin by its serial,
    which Windows is asked for, not the hub."""

    _GENERIC_READ, _GENERIC_WRITE = 0x80000000, 0x40000000
    _SHARE_READ_WRITE, _OPEN_EXISTING, _OVERLAPPED = 3, 3, 0x40000000
    _IO_PENDING, _WAIT_OBJECT_0 = 997, 0
    _libraries = None

    @classmethod
    def _windows(cls):
        """kernel32, cfgmgr32 and hid, with what each call takes and gives spelled out."""
        if cls._libraries:
            return cls._libraries
        import ctypes
        from ctypes import wintypes as wt

        class Guid(ctypes.Structure):
            _fields_ = [('a', wt.DWORD), ('b', wt.WORD), ('c', wt.WORD), ('d', ctypes.c_ubyte * 8)]

        class Overlapped(ctypes.Structure):
            _fields_ = [('Internal', ctypes.c_size_t), ('InternalHigh', ctypes.c_size_t),
                        ('Offset', wt.DWORD), ('OffsetHigh', wt.DWORD), ('hEvent', wt.HANDLE)]

        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        cfgmgr32 = ctypes.WinDLL('cfgmgr32')
        hid = ctypes.WinDLL('hid')
        pointer = ctypes.POINTER
        kernel32.CreateFileW.restype = wt.HANDLE
        kernel32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.HANDLE]
        kernel32.CreateEventW.restype = wt.HANDLE
        kernel32.CreateEventW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.BOOL, wt.LPCWSTR]
        for call in (kernel32.ReadFile, kernel32.WriteFile):
            call.restype = wt.BOOL
            call.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.DWORD, pointer(wt.DWORD), pointer(Overlapped)]
        kernel32.WaitForSingleObject.restype = wt.DWORD
        kernel32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
        kernel32.GetOverlappedResult.restype = wt.BOOL
        kernel32.GetOverlappedResult.argtypes = [wt.HANDLE, pointer(Overlapped), pointer(wt.DWORD), wt.BOOL]
        for call in (kernel32.ResetEvent, kernel32.CancelIo, kernel32.CloseHandle):
            call.restype = wt.BOOL
            call.argtypes = [wt.HANDLE]
        hid.HidD_GetHidGuid.argtypes = [pointer(Guid)]
        hid.HidD_GetPreparsedData.restype = wt.BOOLEAN
        hid.HidD_GetPreparsedData.argtypes = [wt.HANDLE, pointer(ctypes.c_void_p)]
        hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
        hid.HidP_GetCaps.restype = ctypes.c_long
        hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        cfgmgr32.CM_Get_Device_Interface_List_SizeW.argtypes = [pointer(wt.ULONG), pointer(Guid), wt.LPCWSTR, wt.ULONG]
        cfgmgr32.CM_Get_Device_Interface_ListW.argtypes = [pointer(Guid), wt.LPCWSTR, ctypes.c_void_p, wt.ULONG, wt.ULONG]
        cfgmgr32.CM_Locate_DevNodeW.argtypes = [pointer(wt.DWORD), wt.LPCWSTR, wt.ULONG]
        cfgmgr32.CM_Get_Parent.argtypes = [pointer(wt.DWORD), wt.DWORD, wt.ULONG]
        cfgmgr32.CM_Get_Device_IDW.argtypes = [wt.DWORD, ctypes.c_void_p, wt.ULONG, wt.ULONG]
        cls._libraries = ctypes, wt, kernel32, cfgmgr32, hid, Guid, Overlapped
        return cls._libraries

    @classmethod
    def find(cls):
        """{serial: path} of every hub's control interface that is plugged in."""
        ctypes, wt, _, cfgmgr32, hid, Guid, _ = cls._windows()
        guid = Guid()
        hid.HidD_GetHidGuid(ctypes.byref(guid))
        size = wt.ULONG(0)
        if cfgmgr32.CM_Get_Device_Interface_List_SizeW(ctypes.byref(size), ctypes.byref(guid), None, 0):
            return {}
        names = ctypes.create_unicode_buffer(size.value)
        if cfgmgr32.CM_Get_Device_Interface_ListW(ctypes.byref(guid), None, names, size, 0):
            return {}
        wanted = f'vid_{VID:04x}&pid_{PID:04x}&mi_{INTERFACE:02x}'
        found = {}
        for path in ctypes.wstring_at(names, size.value).split('\0'):
            if wanted in path.lower():
                serial = cls._serial(path)
                if serial:
                    found[serial] = path
        return found

    @classmethod
    def _serial(cls, path):
        """Two steps up Windows' tree of devices from the interface is the USB device, whose
        name ends in its serial."""
        ctypes, wt, _, cfgmgr32, _, _, _ = cls._windows()
        node = wt.DWORD()
        if cfgmgr32.CM_Locate_DevNodeW(ctypes.byref(node), path[4:].rsplit('#', 1)[0].replace('#', '\\'), 0):
            return None
        for _ in range(2):
            parent = wt.DWORD()
            if cfgmgr32.CM_Get_Parent(ctypes.byref(parent), node, 0):
                return None
            node = parent
        name = ctypes.create_unicode_buffer(400)
        if cfgmgr32.CM_Get_Device_IDW(node, name, 400, 0):
            return None
        return name.value.rsplit('\\', 1)[-1]

    def __init__(self, serial, write=True):
        ctypes, wt, kernel32, _, hid, _, Overlapped = self._windows()
        found = self.find()
        self.serial = pick(found, serial)
        self.writes = write
        access = self._GENERIC_READ | (self._GENERIC_WRITE if write else 0)
        self._handle = kernel32.CreateFileW(found[self.serial], access, self._SHARE_READ_WRITE, None,
                                            self._OPEN_EXISTING, self._OVERLAPPED, None)
        if self._handle in (None, wt.HANDLE(-1).value):
            self._handle = None
            raise OSError(f'hub {short(self.serial)} could not be opened (Windows error {ctypes.get_last_error()})')
        try:
            parsed = ctypes.c_void_p()
            if not hid.HidD_GetPreparsedData(self._handle, ctypes.byref(parsed)):
                raise OSError(f'Windows gave no description of hub {short(self.serial)}\'s reports')
            sizes = (ctypes.c_ushort * 32)()
            hid.HidP_GetCaps(parsed, sizes)
            hid.HidD_FreePreparsedData(parsed)
            self.length = sizes[2]                  # one reply, Windows' report number in front
            if (sizes[2], sizes[3]) != (OUT, OUT):
                raise OSError(f'hub {short(self.serial)} takes packets of {sizes[3] - 1} and gives {sizes[2] - 1}, not {REPORT}')
            self._reading, self._writing = Overlapped(), Overlapped()
            self._reading.hEvent = kernel32.CreateEventW(None, True, False, None)
            self._writing.hEvent = kernel32.CreateEventW(None, True, False, None)
            self._buffer = ctypes.create_string_buffer(self.length)
            self._got = wt.DWORD()
            self._pending = False
        except Exception:
            self.close()
            raise

    def send(self, sent):
        ctypes, wt, kernel32, _, _, _, _ = self._windows()
        if not self.writes:
            raise OSError('this door was opened for listening only')
        if len(sent) != OUT:
            raise ValueError(f'a packet is {OUT} bytes, not {len(sent)}')
        done = wt.DWORD()
        kernel32.ResetEvent(self._writing.hEvent)
        if not kernel32.WriteFile(self._handle, bytes(sent), OUT, ctypes.byref(done), ctypes.byref(self._writing)):
            error = ctypes.get_last_error()
            if error != self._IO_PENDING:
                raise OSError(f'writing to hub {short(self.serial)} failed (Windows error {error})')
            if kernel32.WaitForSingleObject(self._writing.hEvent, 1000) != self._WAIT_OBJECT_0:
                kernel32.CancelIo(self._handle)
                raise OSError(f'hub {short(self.serial)} did not take a packet within a second')
        if not kernel32.GetOverlappedResult(self._handle, ctypes.byref(self._writing), ctypes.byref(done), True):
            raise OSError(f'writing to hub {short(self.serial)} failed (Windows error {ctypes.get_last_error()})')

    def receive(self, seconds):
        """One reply, without Windows' report number, or None when none came in time."""
        ctypes, _, kernel32, _, _, _, _ = self._windows()
        if not self._pending:
            kernel32.ResetEvent(self._reading.hEvent)
            if not kernel32.ReadFile(self._handle, self._buffer, self.length, ctypes.byref(self._got),
                                     ctypes.byref(self._reading)):
                error = ctypes.get_last_error()
                if error != self._IO_PENDING:
                    raise OSError(f'reading hub {short(self.serial)} stopped (Windows error {error})')
            self._pending = True
        if kernel32.WaitForSingleObject(self._reading.hEvent, int(max(0.0, seconds) * 1000)) != self._WAIT_OBJECT_0:
            return None
        self._pending = False
        if not kernel32.GetOverlappedResult(self._handle, ctypes.byref(self._reading), ctypes.byref(self._got), False):
            raise OSError(f'reading hub {short(self.serial)} stopped (Windows error {ctypes.get_last_error()})')
        return self._buffer.raw[1:self._got.value]

    def close(self):
        if self._handle is None:
            return
        ctypes, _, kernel32, _, _, _, _ = self._windows()
        if getattr(self, '_pending', False):
            kernel32.CancelIo(self._handle)
            kernel32.GetOverlappedResult(self._handle, ctypes.byref(self._reading), ctypes.byref(self._got), True)
        for event in (getattr(self, '_reading', None), getattr(self, '_writing', None)):
            if event is not None and event.hEvent:
                kernel32.CloseHandle(event.hEvent)
        kernel32.CloseHandle(self._handle)
        self._handle = None


def report_sizes(descriptor):
    """(the bytes of one reply, the bytes of one packet, whether a report number travels
    with them), from a device's own description of its reports as Linux keeps it in /sys
    (`report_descriptor`). It is what Windows answers when asked for a device's sizes.
    ValueError for a description that is cut short."""
    data = bytes(descriptor)
    size = count = number = at = 0
    numbered, kept = False, []
    bits = {0x80: {}, 0x90: {}}                     # what comes in and what goes out, for each report number
    while at < len(data):
        head = data[at]
        if head == 0xFE:                            # a long item: its own length in the next byte
            if at + 2 >= len(data) or at + 3 + data[at + 1] > len(data):
                raise ValueError("the description of the hub's reports is cut short")
            at += 3 + data[at + 1]
            continue
        length = (0, 1, 2, 4)[head & 3]
        if at + 1 + length > len(data):
            raise ValueError("the description of the hub's reports is cut short")
        value = int.from_bytes(data[at + 1:at + 1 + length], 'little')
        at += 1 + length
        item = head & 0xFC
        if item == 0x74:                            # how many bits a field has
            size = value
        elif item == 0x94:                          # how many fields
            count = value
        elif item == 0x84:                          # a report number: this device's reports carry one
            number, numbered = value, True
        elif item == 0xA4:                          # put the three aside, and take them back
            kept.append((size, count, number))
        elif item == 0xB4 and kept:
            size, count, number = kept.pop()
        elif item in bits:                          # fields that come in (0x80) or go out (0x90)
            bits[item][number] = bits[item].get(number, 0) + size * count
    gives, takes = (max((-(-each // 8) for each in bits[item].values()), default=0) for item in (0x80, 0x90))
    return gives, takes, numbered


class LinuxDoor:
    """The Linux way to a hub: the node of its control interface (/dev/hidraw*), with
    Python's own library. What a WindowsDoor gives its callers this gives too: find(),
    serial, send(), receive(), close(), and a door for listening only (write=False).

    Finding opens nothing. Every hub is read out of /sys: the node whose USB device has
    the hub's two ids and whose interface is the control one, and that device's serial.
    From /sys comes too what the hub's reports are (report_sizes): a hub that does not
    give and take 512 bytes with no report number is not opened.

    It refuses rather than fights. A PC's hub may be another program's, such as the hub
    service, which drives the fans through it. Two programs driving one hub
    get each other's answers, and that is how lights strobe. So before a door for
    writing opens anything, the PC is asked who else holds the hub (held()), and any
    answer but "nobody" is Held, in words, with the node never opened. Once open, the
    node is locked for as long as the door stands, so that two of these doors never hold
    one hub, whoever runs them.

    What differs from Windows:
    - written: the same 513 bytes, the report number 0 in front. Linux takes it off
      before the hub gets them, for a device whose reports carry no number;
    - read: 512 bytes with nothing in front. Every read asks for more room than that,
      so a reply of any other length shows itself and is an error;
    - a read never hangs: the node is opened not to wait, and receive() waits with poll.

    Seen on one real hub only (docs/windows/hub.md, "The Linux way to a hub", has what a
    first real try must see). So a wrong guess must fail at the first packet: until the
    hub has answered the first packet of this door (a reply of the right length, from
    whom the packet was for, to its command), the door sends no other packet. The same
    packet may go again, as a hand-back that got no answer does."""

    SYS, PROC, DEV = '/sys', '/proc', '/dev'        # where a PC says what it has and what runs; a test stands made-up ones here
    SERVICE = 'OpenLinkHub'                         # the hub service as a PC knows it: its unit OpenLinkHub.service, its program's name
    SERVICE_PORT = 27003                            # ... and the port its REST listens on
    UNITS = ('/etc/systemd/system', '/run/systemd/system', '/usr/lib/systemd/system', '/lib/systemd/system',
             '~/.config/systemd/user')              # where a unit is set to start with the PC, or with its user
    ROOM = 2 * REPORT                               # asked of every read: more than a reply, so a longer one shows itself

    @staticmethod
    def _text(*path):
        """What a small file of /sys or /proc says, or None when it cannot be read."""
        try:
            with open(os.path.join(*path), encoding='ascii', errors='replace') as file:
                return file.read().strip()
        except OSError:
            return None

    @staticmethod
    def _open(node, flags):
        return os.open(node, flags)

    @classmethod
    def _found(cls):
        """{serial: (node, the folder of /sys that describes its reports)} of every hub.
        A node's device in /sys is its HID device; above that is its USB interface, and
        above that the USB device, which has the ids and the serial."""
        found = {}
        top = os.path.join(cls.SYS, 'class', 'hidraw')
        try:
            names = sorted(os.listdir(top))
        except OSError:
            return found
        for name in names:
            described = os.path.realpath(os.path.join(top, name, 'device'))
            interface = os.path.dirname(described)
            usb = os.path.dirname(interface)
            ids = tuple((cls._text(usb, each) or '').lower() for each in ('idVendor', 'idProduct'))
            if ids != (f'{VID:04x}', f'{PID:04x}') or cls._text(interface, 'bInterfaceNumber') != f'{INTERFACE:02x}':
                continue
            serial = cls._text(usb, 'serial')
            if serial:
                found[serial] = (os.path.join(cls.DEV, name), described)
        return found

    @classmethod
    def find(cls):
        """{serial: node} of every hub's control interface that is plugged in. Read in
        /sys: nothing is opened."""
        return {serial: node for serial, (node, _) in cls._found().items()}

    @classmethod
    def held(cls, node):
        """Who else holds the hub behind `node`, or will: a list of what was found, each
        in words, and empty when nothing was. Read from what the PC says of itself (/proc,
        /sys, the folders of units). The hub and its node are not touched, and no program
        is started or spoken to.

        - the hub service running: a program of its name, or its unit with a program in
          it, or, when neither shows, something listening on its port;
        - the hub service set to start with the PC, though it is not running now: it
          would take the hub at the next start;
        - any program that has the node open for writing, as far as this user may see
          another program's open files (the lock on the node covers the rest of our own).
          One that has it open for reading only is taken for a listener: it cannot write
          a packet to the node;
        - a PC that does not say what runs on it: then it cannot be told, and that is
          said as a reason too. Refusing when unsure is right."""
        why, runs = [], False
        service, unit = cls.SERVICE.lower(), cls.SERVICE + '.service'
        try:
            pids = sorted((name for name in os.listdir(cls.PROC) if name.isdigit()), key=int)
        except OSError:
            pids = []
        if not pids:
            why.append(f'what runs on this PC cannot be read ({cls.PROC}), so it cannot be told whether another program holds the hub')
        for pid in pids:
            name = cls._text(cls.PROC, pid, 'comm') or ''
            program = os.path.basename((cls._text(cls.PROC, pid, 'cmdline') or '').split('\0')[0])
            if service in name.lower() or service in program.lower():
                why.append(f'the hub service runs here ({name or program}, process {pid})')
                runs = True
                continue
            try:
                opened = os.listdir(os.path.join(cls.PROC, pid, 'fd'))
            except OSError:                         # another user's program, or one that has just ended
                continue
            for each in opened:
                try:
                    if os.readlink(os.path.join(cls.PROC, pid, 'fd', each)) != node:
                        continue
                except OSError:
                    continue
                flags = [line.split()[-1] for line in (cls._text(cls.PROC, pid, 'fdinfo', each) or '').splitlines()
                         if line.startswith('flags:')]
                try:
                    listens = int(flags[0], 8) & 3 == 0     # opened for reading only: it cannot write a packet
                except (IndexError, ValueError):
                    listens = False                 # it does not say: taken for one that can
                if not listens:
                    why.append(f'another program has it open for writing ({name or "no name"}, process {pid})')
                    break
        if not runs and cls._text(cls.SYS, 'fs', 'cgroup', 'system.slice', unit, 'cgroup.procs'):
            why.append(f"the hub service's unit is running ({unit})")
            runs = True
        if not runs:
            for table in ('tcp', 'tcp6'):           # a line of it: a number, the local address:port in hex, the far one, the state (0A listens)
                lines = [line.split() for line in (cls._text(cls.PROC, 'net', table) or '').splitlines()[1:]]
                if any(len(line) > 3 and line[3] == '0A' and line[1].rsplit(':', 1)[-1].upper() == f'{cls.SERVICE_PORT:04X}'
                       for line in lines):
                    why.append(f"something listens on the hub service's port ({cls.SERVICE_PORT})")
                    break
        for root in cls.UNITS:
            root = os.path.expanduser(root)
            try:
                wanted = [name for name in os.listdir(root) if name.endswith(('.wants', '.requires'))]
            except OSError:
                continue
            if any(os.path.lexists(os.path.join(root, name, unit)) for name in wanted):
                why.append(f'the hub service is set to start with this PC ({unit})')
                break
        return why

    def __init__(self, serial, write=True):
        found = self._found()
        self.serial = pick(found, serial)
        self.node, described = found[self.serial]
        self.writes = write
        self._fd = self._poller = None
        self._first, self._answered = None, False   # the first packet this door sent, and whether the hub has answered it
        try:
            with open(os.path.join(described, 'report_descriptor'), 'rb') as file:
                gives, takes, numbered = report_sizes(file.read())
        except (OSError, ValueError) as error:
            raise OSError(f'this PC does not say what hub {short(self.serial)} takes and gives ({error}): it is not opened') from None
        if (gives, takes, numbered) != (REPORT, REPORT, False):
            raise OSError(f'hub {short(self.serial)} takes packets of {takes} and gives {gives}'
                          + (', each with a report number' if numbered else '') + f', not {REPORT}: it is not opened')
        if write:
            why = self.held(self.node)
            if why:
                raise Held(f"hub {short(self.serial)} is another program's on this PC, and nothing of it was opened: " + '; '.join(why))
        import select
        try:
            self._fd = self._open(self.node, (os.O_RDWR if write else os.O_RDONLY) | os.O_NONBLOCK)
        except PermissionError:
            raise OSError(f'this user may not open hub {short(self.serial)} ({self.node}): the rule that lets the user '
                          'signed in at the PC is deploy/70-rgb-hub.rules, for a PC with no hub service') from None
        except OSError as error:
            raise OSError(f'hub {short(self.serial)} could not be opened ({error.strerror or error})') from None
        try:
            if write:
                import fcntl
                try:
                    fcntl.flock(self._fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise Held(f'hub {short(self.serial)} is held by another door of this project (the lock on '
                               f'{self.node} is taken): nothing was sent') from None
                except OSError as error:            # no lock, no telling whether another door holds it
                    raise OSError(f"hub {short(self.serial)}'s node could not be locked ({error.strerror or error}): "
                                  'nothing was sent') from None
            self._poller = select.poll()
            self._poller.register(self._fd, select.POLLIN)
        except BaseException:
            self.close()
            raise

    def send(self, sent):
        if not self.writes:
            raise OSError('this door was opened for listening only')
        if len(sent) != OUT:
            raise ValueError(f'a packet is {OUT} bytes, not {len(sent)}')
        if self._fd is None:
            raise OSError(f'the door to hub {short(self.serial)} is closed')
        sent = bytes(sent)
        if self._first is None:
            self._first = sent
        elif not self._answered and sent != self._first:
            raise OSError(f'hub {short(self.serial)} has not answered the first packet this door sent it: no other packet is sent')
        try:
            took = os.write(self._fd, sent)
        except OSError as error:
            raise OSError(f'writing to hub {short(self.serial)} failed ({error.strerror or error})') from None
        if took != OUT:
            raise OSError(f'hub {short(self.serial)} took {took} bytes of a packet of {OUT}')

    def receive(self, seconds):
        """One reply as the hub gave it, 512 bytes with nothing in front, or None when none
        came in time. A reply of any other length is an error. The hub has answered this
        door's first packet when a reply comes from whom that packet was for, to its
        command: the two bytes a Hub matches every reply by."""
        if self._fd is None:
            raise OSError(f'the door to hub {short(self.serial)} is closed')
        if not self._poller.poll(max(0.0, seconds) * 1000):
            return None
        try:
            raw = os.read(self._fd, self.ROOM)
        except BlockingIOError:                     # it was ready and is not: nothing came
            return None
        except OSError as error:
            raise OSError(f'reading hub {short(self.serial)} stopped ({error.strerror or error})') from None
        if len(raw) != REPORT:
            raise OSError(f'hub {short(self.serial)} is gone: its node gave nothing' if not raw else
                          f'hub {short(self.serial)} gave {len(raw)} bytes where a reply is {REPORT}: this door does not read it rightly')
        if self._first is not None and (raw[0], raw[2]) == (self._first[1], self._first[3]):
            self._answered = True
        return raw

    def close(self):
        fd, self._fd, self._poller = self._fd, None, None
        if fd is not None:
            os.close(fd)                            # the lock goes with it


def hubs():
    """{serial: path or node} of the hubs plugged into this machine."""
    if sys.platform == 'win32':
        return WindowsDoor.find()
    if sys.platform.startswith('linux'):
        return LinuxDoor.find()
    raise NotImplementedError('the way to a hub is written for Windows and for Linux')


def door(serial, write=True):
    """The way to the hub whose serial starts with `serial`, by the system this runs on."""
    if sys.platform == 'win32':
        return WindowsDoor(serial, write)
    if sys.platform.startswith('linux'):
        return LinuxDoor(serial, write)
    raise NotImplementedError('the way to a hub is written for Windows and for Linux')


# The front: python -m orchestratorgb.devices.linkhub -----------------------------------------------------

def _rgb(text):
    colour = tuple(int(part) for part in text.split(','))
    if len(colour) != 3 or not all(0 <= part <= 255 for part in colour):
        raise ValueError(f'a colour is three numbers from 0 to 255, like 255,0,0: not {text}')
    return colour


def _asked(hub, serial, args, say, sleep, rows):
    answers = hub.ask()
    say(f'firmware {answers["firmware"]}')
    listed = set()
    for device in answers['devices']:
        listed.add(device.channel)
        rpm, degrees = answers['rpm'].get(device.channel), answers['temperature_c'].get(device.channel)
        say(f'  channel {device.channel:2}: {device.name} (kind {device.kind}, model {device.model}), '
            f'{device.lights} lights'
            + (', a pump' if device.pump else '') + ('' if device.known else ', not known to this file')
            + (f', {rpm} rpm' if rpm is not None else '') + (f', {degrees} C' if degrees is not None else ''))
    if not answers['devices']:
        say('  the hub did not say what is plugged in')
    for what, unit in (('rpm', 'rpm'), ('temperature_c', 'C')):
        others = {channel: value for channel, value in answers[what].items() if value is not None and channel not in listed}
        if others:
            say(f'  answering in the table of {what} but not in the list: '
                + ', '.join(f'channel {channel}: {value} {unit}' for channel, value in others.items()))
    if not args.every:
        return
    start = time.monotonic()
    while time.monotonic() - start < args.seconds:
        at = time.monotonic() - start
        speeds_now, degrees_now = hub.table(SPEEDS), hub.table(TEMPERATURES)
        for what, values in (('rpm', speeds_now), ('temperature_c', degrees_now)):
            rows.extend((f'{at:.2f}', short(serial), what, channel, value) for channel, value in values.items() if value is not None)
        say(f'  {at:6.1f} s  rpm ' + ' '.join(f'{channel}:{value}' for channel, value in speeds_now.items() if value is not None)
            + '  C ' + ' '.join(f'{channel}:{value}' for channel, value in degrees_now.items() if value is not None))
        sleep(max(0.0, args.every - (time.monotonic() - start - at)))


def main(argv=None, find=hubs, open_door=door, say=print, sleep=time.sleep):
    """ask: questions only. colour: take one hub, one plain colour, hand it back. handback:
    tell a hub to drive itself again. Every session listens first and leaves a hub alone
    that is answering another program."""
    import argparse
    import csv
    import signal

    parser = argparse.ArgumentParser(prog='python -m orchestratorgb.devices.linkhub', description=main.__doc__)
    kinds = parser.add_subparsers(dest='what', required=True)
    ask = kinds.add_parser('ask', help='the firmware, what is plugged in, speeds, temperatures; takes nothing over')
    ask.add_argument('--hub', default='', help="the start of one hub's serial; without it, every hub in turn")
    ask.add_argument('--every', type=float, default=0, help='then ask speeds and temperatures again every so many seconds')
    ask.add_argument('--for', dest='seconds', type=float, default=10, help='for how many seconds --every goes on')
    ask.add_argument('--out', help='keep every reading of --every in this CSV file')
    colour = kinds.add_parser('colour', help='one plain colour on one hub for a while, then hand back')
    colour.add_argument('--hub', required=True, help="the start of the hub's serial")
    colour.add_argument('--rgb', type=_rgb, default=(255, 0, 0), help='red,green,blue from 0 to 255')
    colour.add_argument('--seconds', type=float, default=5)
    colour.add_argument('--every', type=float, default=0.05,
                        help='seconds between two frames; 0 sends the next as soon as the hub took the last')
    colour.add_argument('--pump', type=float, default=PUMP_USUAL, help='percent for a pump on this hub (never under 50)')
    colour.add_argument('--fans', type=float, help='also set every fan to this percent (never under 20); left as they are without it')
    handback = kinds.add_parser('handback', help='tell one hub to drive itself again')
    handback.add_argument('--hub', required=True, help="the start of the hub's serial")
    for kind in (ask, colour, handback):
        kind.add_argument('--listen', type=float, default=2.0, help='seconds to listen for another driver first')
    args = parser.parse_args(argv)

    def leave(*_):
        raise KeyboardInterrupt
    # a kill that can be caught leaves through the hand-back too; so does a closed terminal, which on Linux ends a program (SIGHUP)
    for name in ('SIGTERM', 'SIGBREAK', 'SIGHUP'):
        try:
            signal.signal(getattr(signal, name), leave)
        except (AttributeError, ValueError):
            pass

    try:
        found = find()
        if args.what == 'ask':
            serials = [pick(found, args.hub)] if args.hub else sorted(found)
            if not serials:
                say('No hub is plugged in.')
                return 1
            rows, failed = [], 0
            for serial in serials:
                say(f'=== hub {short(serial)} ===')
                try:
                    with Hub(open_door(serial), listen=args.listen, sleep=sleep) as hub:
                        _asked(hub, serial, args, say, sleep, rows)
                except OSError as error:
                    say(f'  {error}')
                    failed = 2
            if args.out and rows:
                with open(args.out, 'w', newline='') as file:
                    csv.writer(file).writerows([('seconds', 'hub', 'what', 'channel', 'value')] + rows)
                say(f'Every reading is in {args.out}')
            return failed
        serial = pick(found, args.hub)
        if args.what == 'handback':
            with Hub(open_door(serial), listen=args.listen, sleep=sleep) as hub:
                answered = hub.hand_back()
            say(f'hub {short(serial)}: ' + ('handed back' if answered else 'did not answer the hand-back'))
            return 0 if answered else 2
        with Hub(open_door(serial), pump=args.pump, listen=args.listen, sleep=sleep) as hub:
            plugged = hub.start()
            pumps = [device.channel for device in plugged if device.pump]
            say(f'hub {short(serial)} taken: {lights(plugged)} lights on {len(layout(plugged))} devices'
                + (f'; the pump on channel {pumps[0]} set to {max(PUMP_FLOOR, min(100, int(round(args.pump))))} %' if pumps else ''))
            if args.fans is not None:
                fans = [device.channel for device in plugged if device.speed and not device.pump and not device.supply]
                say('speeds set: ' + ', '.join(f'{channel}: {percent} %' for channel, percent in
                                               hub.set_speeds(dict.fromkeys(fans, args.fans)).items()))
            colours = frame(plugged, args.rgb)
            sent = taken = 0
            began = time.monotonic()
            while time.monotonic() - began < args.seconds:
                taken += hub.show(colours)
                sent += 1
                if args.every > 0:
                    sleep(args.every)
            took = time.monotonic() - began
            say(f'{sent} frames of {args.rgb} sent in {took:.1f} s; the hub acknowledged {taken}: '
                f'{taken / took:.1f} a second')
        say(f'hub {short(serial)} handed back')
        return 0
    except KeyboardInterrupt:
        say('stopped; a hub that was taken has been handed back')
        return 130
    except (LookupError, ValueError, OSError, NotImplementedError) as error:
        say(str(error))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
