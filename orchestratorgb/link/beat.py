"""The beat: the show time, the messages a leader and a player say, and the clocks.

docs/MULTI_MACHINE.md, "The beat, as it is built", is the design this file is
built to, and "What may cross the network" holds the rules it keeps. It loads on any
machine and touches nothing: no network (the line is beatlink.py), no device, and no
clock of its own. Every clock is handed in: a wall clock (seconds since 1970, as
time.time gives) and a stopwatch (seconds that only ever count on, as time.monotonic
gives).

The show time is the seconds since 2026-01-01 00:00:00 UTC, the same date on every
machine. The leader's ShowClock reads the wall clock once, when it is made, and counts
on from there with its stopwatch, so the show time never jumps while it runs: a wall
clock set while it runs moves nothing.

A message is one line: a JSON object and a newline, 4096 bytes at most with the
newline. Its "name" says what it is, and these are the names, with no others:

    from the leader   beat, fans, hold, tornado, and for the map: test, entry, forget, air
    from the player   nothing

**A player says nothing.** No message of a player's exists: a leader reads nothing a
player sends (beatlink.Caller throws it away unread), and so nothing here reads a
player's line.

The fans' message: the percent the leader's dial says this player's fans are to turn at
(fans). It is a setting like the
beat's, sent again and again, and it is a message of its own so that the beat keeps its
shape for a player that has not fetched yet. What a player makes of it is the player's
own (keeper.py): its floors, its own rule when its coolant is hot, and its own curves
again when the message stops coming. Nothing comes back for it.

The hold: that Time Warp holds the leader's fans on the theme's picture,
and the show time that picture was taken at (hold). A beat can say only that Time Warp
holds a colour; this is the other choice of the deck's Time Warp page, and like the fans' it is a
message of its own so that the beat keeps its shape. No picture crosses for it: a player
draws its own lights' picture for that show time and holds its own fans on it
(follow.py). It is said again and again while it stands and once when it ends, and is
not answered.

Tornado Mode (the deck's easter egg that puts every fan at its most, the graphics card's
among them): that the leader's Tornado Mode blows, or no longer does (tornado). The fans'
message already says
100 percent while it does; this one is for the fans a player has that its dial never
moves. It is one flag, a state and never a press, said again and again while it blows
and once when it ends; what a player makes of it is the player's own (keeper.py), and it
is not answered.

The map's messages (docs/MULTI_MACHINE.md, "The map over the line"): the leader orders
one of the map's test pictures (test), says where one device sits (entry), that it sits
nowhere (forget), or which way a fan blows (air). None is answered. A test is the name
of a picture and never a colour or a frame; an entry is a place by its name, a facing,
a turn and a layer. What they mean is the player's own to check again (machine.py):
this file only says what a line may hold.

Each name has a fixed list of fields (FIELDS), each of one kind and in one range.
Nothing else is in a message, no field may be missing and none may come twice. No field
is a key press, anything typed, a file's name, a command or a place to fetch from, and
no field is added that docs/MULTI_MACHINE.md does not name.

from_leader(line) is what a player believes: the one strict reading, check(). Whatever
arrives, the reading ends in a message or in Refused, which says why in plain words. It
looks at 4096 bytes at most, and before any of them is read as JSON it refuses what
could make the reading deep or slow: a second { or a second [ (no message has more than
one of each), a number written with more than 32 characters.
The builders (beat, fans, hold, tornado, test, entry, forget, air) read their own line back the same way
before they hand it out, so nothing is ever sent that a player would refuse.

A map written down (told): a master keeps its own copy of each slave's map, for drawing
and for its mapper's page (leading.py). It is the same rows a player's own program
prints (machine.Mapper.report), read here by the same strict rules, though no line
carries them.
"""
from collections import deque
import json
import math
import re

EPOCH = 1767225600          # 2026-01-01 00:00:00 UTC, in the wall clock's seconds since 1970
MOST = 4096                 # bytes in a line, its newline included
NUMBER_CHARS = 32           # a number is written with at most this many characters
COUNT_MOST = 2 ** 53 - 1    # a count: the largest whole number every JSON reader keeps exact
SHOW_MOST = 3_155_760_000   # a show time: a hundred years of seconds, to 2126
TURN_MOST = 3               # the blades' way: -3 counterclockwise fast .. 0 standing .. 3 clockwise fast
                            # (warp_page.Warp.turn, warp_page.MOST each side; the test holds them alike)

MAP_ORDERS = ('test', 'entry', 'forget', 'air')     # the leader's, for the map: none is answered
LEADER = ('beat', 'fans', 'hold', 'tornado') + MAP_ORDERS       # a player believes only these; a leader believes nothing
FAN_LEAST = 10              # the least a fans message may say: the dial's own lowest (a player has floors of its own)
DEVICES_MOST = 64           # devices in a map: with the longest names a line of them stays under MOST
LIGHTS_MOST = 512           # lights one device may say it has
MINUTES_MOST = 60           # how long a test picture may be ordered for (machine.TEST_MOST)


class Refused(ValueError):
    """A line that is not a message this side believes. str() is the reason, in plain
    words; it never repeats what arrived."""


# The kinds a field can be. Each takes (field, value) and gives the value as it is kept,
# or refuses. A bool is not a number, and a whole number is never written as 1.0.

def _whole(low, high):
    def whole(field, value):
        if type(value) is not int:
            raise Refused(f'{field}: not a whole number')
        if not low <= value <= high:
            raise Refused(f'{field}: out of its range, {low} to {high}')
        return value
    return whole


def _number(low, high):
    def number(field, value):
        if type(value) is not int and type(value) is not float:
            raise Refused(f'{field}: not a number')
        if not low <= value <= high:        # exact for whole numbers of any size; NaN fails it too
            raise Refused(f'{field}: out of its range, {low} to {high}')
        return float(value)
    return number


def _letters(pattern, words):
    pattern = re.compile(pattern, re.ASCII)

    def letters(field, value):
        if type(value) is not str:
            raise Refused(f'{field}: not a string')
        if not pattern.fullmatch(value):
            raise Refused(f'{field}: not {words}')
        return value
    return letters


def _flag(field, value):
    if type(value) is not bool:
        raise Refused(f'{field}: not true or false')
    return value


def _colour(field, value):
    if type(value) is not list or len(value) != 3:
        raise Refused(f'{field}: not a colour of three numbers')
    if any(type(part) is not int or not 0 <= part <= 255 for part in value):
        raise Refused(f'{field}: a colour is three whole numbers from 0 to 255')
    return tuple(value)


# A device of a map: one string, its parts one space apart and none of them free text.
#     name kind lights                           a device that has no place
#     name kind lights place facing turn layer   a device that has one
#     ... place facing turn layer intake         ... and of which its owner said which way it blows (or exhaust)
# (One string a device: a list in a list would be nesting, which nothing here has.) device()
# takes one apart. A player's own program prints these rows (machine.Mapper.report) and a
# master keeps them as its copy of that player's map (told, below); no line carries them.
_NAME = r'[0-9A-F]{4}-[0-9]{1,2}'           # four letters of its hub and its channel (machine.NAME)
_PLACE = r'[a-z][a-z0-9-]{0,11}'            # a place of a case, by its name (kinds.CASES): front-2, cpu
_ROW = re.compile(rf'({_NAME}) ([a-z][a-z0-9]{{0,7}}) ([0-9]{{1,3}})(?: ({_PLACE}) (out|in) ([0-9]{{1,3}}) (outer|inner)(?: (intake|exhaust))?)?', re.ASCII)


def device(row):
    """One device of a map, taken apart: (name, kind, lights, place, facing, turn, layer,
    air), the last five None for a device that has no place, and air None for one of
    which nobody said which way it blows. Refused when it is not one."""
    found = _ROW.fullmatch(row) if type(row) is str else None
    if not found:
        raise Refused('devices: not a device')
    name, kind, lights, place, facing, turn, layer, air = found.groups()
    if int(lights) > LIGHTS_MOST or (turn is not None and int(turn) > 359):
        raise Refused('devices: a count of lights or a turn out of its range')
    return (name, kind, int(lights), place, facing, None if turn is None else int(turn), layer, air)


def _rows(field, value):
    if type(value) is not list:
        raise Refused(f'{field}: not a list')
    if len(value) > DEVICES_MOST:
        raise Refused(f'{field}: more than {DEVICES_MOST}')
    names = [device(row)[0] for row in value]
    if len(set(names)) != len(names):
        raise Refused(f'{field}: a device twice')
    return tuple(value)


COUNT = _whole(0, COUNT_MOST)
SHOW = _number(0, SHOW_MOST)
TRIP = _number(0, 1)                # seconds, one way
SHARE = _number(0, 1)               # the brightness: 0 dark, 1 full
TURN = _whole(-TURN_MOST, TURN_MOST)
THEME = _letters(r'[a-z][a-z0-9_-]{0,31}', 'a short name of small letters, digits, _ and -')
VERSION = _letters(r'[A-Za-z0-9][A-Za-z0-9._+-]{0,39}', 'a short version of letters, digits and . _ + -')
DEVICE = _letters(_NAME, "a device's name: four letters of its hub, a dash, its channel")
DEVICE_OR_NONE = _letters(rf'(?:{_NAME})?', "a device's name, or nothing")
PICTURE = _letters(r'all|one|split|off', 'a test picture: all, one, split, or off')
PLACE = _letters(_PLACE, 'a place by its name')
CASE = _letters(r'(?:[a-z0-9][a-z0-9-]{0,11})?', 'a kind of case by its name, or nothing')
FACING = _letters(r'out|in', 'out or in')
LAYER = _letters(r'outer|inner', 'outer or inner')
AIR = _letters(r'(?:intake|exhaust)?', 'intake, exhaust, or nothing')
DEGREES = _whole(0, 359)
MINUTES = _whole(1, MINUTES_MOST)
PERCENT = _whole(FAN_LEAST, 100)

# Every name's fields, in the order the builders write them. A beat's theme is looked up
# in the player's own themes, and is never a file's name.
FIELDS = {
    'beat': (('number', COUNT),         # counts up by one with every beat the leader sends
             ('show', SHOW),            # the leader's show time as the beat left
             ('trip', TRIP),            # always 0: no player answers, so no trip is measured (about 0.2 ms on
                                        # a wired network, which no light shows). The field stays until the beat's
                                        # shape next changes, so a player on older code still takes the beat
             ('theme', THEME),
             ('theme_at', SHOW),        # the show time the theme was chosen at
             ('brightness', SHARE),
             ('warp', _flag),           # Time Warp on or off
             ('warp_colour', _colour),  # the colour it holds the fans in (red, green, blue); nothing while off
             ('warp_turn', TURN),       # the blades' way as this PC's held fans are asked it (a place of
                                        # warp_page.Warp.turn, spaced by fanhold.Hold)
             ('version', VERSION)),     # the leader's version of the project
    'fans': (('percent', PERCENT),),    # what the leader's dial says this player's fans turn at; never answered
    'hold': (('held', _flag),           # Time Warp holds the leader's fans on the theme's picture, or no longer does
             ('at', SHOW)),             # the show time that picture was taken at; 0 when none is held. Never answered
    'tornado': (('on', _flag),),        # the leader's Tornado Mode blows (every fan at its most), or no longer does
    # The map: the leader's orders, none of them answered.
    'test': (('picture', PICTURE),      # which of the map's test pictures (machine.picture), or off: none
             ('device', DEVICE_OR_NONE),    # the one device it is for; nothing: every device
             ('minutes', MINUTES)),     # it ends by itself after this long
    'entry': (('device', DEVICE),       # where one device sits, as someone saw it (machine.put)
              ('place', PLACE),
              ('facing', FACING),       # its lit face looks out of the case, or into it
              ('turn', DEGREES),        # where its first light is, clockwise from up seen from the lit face
              ('layer', LAYER)),        # the outer or the inner of two in one place
    'forget': (('device', DEVICE),),    # that device sits nowhere any more
    'air': (('device', DEVICE),         # which way one fan blows, as its owner says (machine.say_air): their word,
            ('air', AIR)),              # never worked out from its lights; nothing: the word is taken back
}
SETTINGS = ('theme', 'theme_at', 'brightness', 'warp', 'warp_colour', 'warp_turn', 'version')


# Reading a line --------------------------------------------------------------------------

def _pairs(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise Refused('a field twice')
    return fields


def _written(text):
    if len(text) > NUMBER_CHARS:
        raise Refused(f'a number written with more than {NUMBER_CHARS} characters')


def _int(text):
    _written(text)
    return int(text)


def _float(text):
    _written(text)
    value = float(text)
    if not math.isfinite(value):
        raise Refused('a number too large to be finite')
    return value


def _constant(text):
    raise Refused('NaN or infinity')


_JSON = json.JSONDecoder(object_pairs_hook=_pairs, parse_int=_int, parse_float=_float,
                         parse_constant=_constant)


def check(line):
    """The leader's message in `line`, as {field: value} with 'name' among them, or
    Refused. `line` is the bytes as they came, up to and with the newline."""
    try:
        return _check(line)
    except Refused:
        raise
    except Exception:           # a last guard: whatever the reading did not foresee is refused too
        raise Refused('a line that could not be read') from None


def _check(line):
    if not isinstance(line, (bytes, bytearray)):
        raise Refused('not bytes')
    if len(line) > MOST:
        raise Refused(f'longer than {MOST} bytes')
    if not line.endswith(b'\n') or line.count(b'\n') != 1:
        raise Refused('not one line ending in a newline')
    try:
        text = bytes(line).decode('utf-8')
    except UnicodeDecodeError:
        raise Refused('not UTF-8') from None
    if text.count('{') > 1 or text.count('[') > 1:
        raise Refused('nesting where none belongs')     # no message has more than one of each
    try:
        message = _JSON.decode(text)
    except Refused:
        raise
    except (ValueError, RecursionError):
        raise Refused('not JSON') from None
    if type(message) is not dict:
        raise Refused('not one JSON object')
    if 'name' not in message:
        raise Refused('no name')
    name = message['name']
    if type(name) is not str or name not in FIELDS:
        raise Refused('an unknown name')
    kept = {'name': name}
    for field, kind in FIELDS[name]:
        if field not in message:
            raise Refused(f'{field} missing')
        kept[field] = kind(field, message[field])
    if len(message) != len(kept):
        raise Refused('a field too many')
    return kept


def from_leader(line):
    """A line from the leader, as a player believes it: a beat or one of the map's
    orders, or Refused."""
    return check(line)


# Writing a line --------------------------------------------------------------------------

def _line(name, values):
    fields = {'name': name}
    try:
        # a colour that is not a list of numbers is refused here too, never a TypeError
        # (tests/test_prop_door.py found one: a colour given as one number)
        for (field, _), value in zip(FIELDS[name], values):
            fields[field] = list(value) if field in ('warp_colour', 'devices') else value
        line = (json.dumps(fields, separators=(',', ':'), allow_nan=False) + '\n').encode('ascii')
    except (TypeError, ValueError, RecursionError):     # a value nested too deep to write, too
        raise Refused(f'a {name} that cannot be written') from None
    check(line)
    return line


def beat(number, show, trip, theme, theme_at, brightness, warp, warp_colour, warp_turn, version):
    """A beat's line, from the leader. Refused for a field out of its kind or range."""
    return _line('beat', (number, show, trip, theme, theme_at, brightness, warp, warp_colour,
                                  warp_turn, version))


def fans(percent):
    """The percent the leader's dial says this player's fans turn at, a whole number."""
    return _line('fans', (percent,))


def hold(held, at=0.0):
    """That Time Warp holds the leader's fans on the theme's picture taken at show time
    `at`, or (`held` False) that it no longer holds one."""
    return _line('hold', (held, at if held is True else 0.0))


def tornado(on):
    """That the leader's Tornado Mode blows (every fan a player has at its most), or
    (`on` False) that it no longer does."""
    return _line('tornado', (on,))


def test(picture, device='', minutes=10):
    """The leader's order for one of the map's test pictures ('all', 'one', 'split'), for
    one device or ('' ) for every one, or 'off' for none."""
    return _line('test', (picture, device, minutes))


def entry(device, place, facing, turn, layer):
    """Where one device sits, from the leader's mapper."""
    return _line('entry', (device, place, facing, turn, layer))


def forget(device):
    """That one device sits nowhere any more, from the leader's mapper."""
    return _line('forget', (device,))


def air(device, air):
    """Which way one fan blows, 'intake' or 'exhaust', as the owner told the leader's
    mapper; '' takes the word back."""
    return _line('air', (device, air))


def told(case, devices):
    """A machine's map as it is written down: its kind of case ('' when not said) and
    every device it has, one string each (see device()), read by this file's rules:
    {'case', 'devices': [(name, kind, lights, place, facing, turn, layer, air), ...]},
    or Refused. No line carries a map: this is the shape of the copy a master keeps of
    a slave's map (leading.py), in the rows the slave's own program prints."""
    return {'case': CASE('case', case), 'devices': [device(row) for row in _rows('devices', devices)]}


def settings(message):
    """The settings a beat carries, as they stand: what a player hands on to its lights."""
    return {field: message[field] for field in SETTINGS}


# The leader's side of the time -----------------------------------------------------------

class ShowClock:
    """The leader's show time. The wall clock is read once, here; from then on the show
    time counts with the stopwatch, so it never jumps while the leader runs. A leader
    whose wall clock is before 2026 (or past 2126) leads nothing: no player would take
    its beats."""

    def __init__(self, wall, stopwatch):
        self.stopwatch = stopwatch
        self.started = stopwatch()
        began = wall() - EPOCH
        if not 0 <= began <= SHOW_MOST:
            raise ValueError("this machine's wall clock is not between 2026 and 2126: set it first")
        self.began = float(began)

    def now(self, at=None):
        """The show time now, or at a stopwatch reading `at`."""
        return self.began + ((self.stopwatch() if at is None else at) - self.started)


# The player's side of the time -----------------------------------------------------------

class PlayerClock:
    """The player's clock: one number, how far its stopwatch is from the leader's show
    time. The player's show time is its stopwatch plus the number (now()).

    Each beat gives a reading of the number: the show time the beat left at, plus the
    trip, less the stopwatch as the beat arrived. What is done with the readings was
    decided as below, each with its reason; tests/test_beat.py has a test for each.

    - The first reading ever is taken whole.
    - After that the number moves toward the best of the last KEEP near readings, by GAIN
      of the way on each beat and never more than STEP. The best is the largest: a beat
      can only arrive late, never early (late on the wire, or late to be read by a busy
      player), and lateness only ever makes a reading smaller, so the least late of the
      last few says the most. It is the mirror of the leader taking the smallest wait.
      STEP is 0.5 ms a beat, 2 ms a second at four beats a second: while it catches up the
      show runs at most 0.2 % fast or slow, which no light shows (a frame is about 10 ms).
      Two stopwatches part by far less than that: one PC's was measured 20 ppm off true
      (against its own uncorrected clock), 0.02 ms a second. What it
      costs: a stopwatch that runs fast by 50 ppm leaves the number about 0.15 ms ahead,
      because the largest of the last two seconds is then also the oldest. A second
      number for the rate would take that away; the design keeps the clock to one.
    - One wild reading changes nothing. A reading more than WILD (5 ms) from the number is
      set aside: on a wired network a trip varies by well under a millisecond, so 5 ms is a
      stall, not the time.
    - When every reading has moved: RUN set-aside readings in a row (two seconds), all on
      one side of the number and within WILD of each other, say that the show itself has
      moved: a leader that restarted with its wall clock set, or this player's stopwatch
      standing still through a sleep. The number is then taken whole again, from the
      largest of them. That is one jump, where the leader's own lights started over too;
      easing at 2 ms a second would leave the lights out of step for minutes, or hours.
      A move back (readings below the number) is believed only on a line's first beats,
      before any near reading: within one line the leader's show time never goes back, so
      readings below the number there are late beats, however many come in a row.
    - With no beat the number stays, and the player plays on by its own stopwatch. (The
      settings it had stay with the line: beatlink.Listener keeps the last ones.)
    - A beat whose number is not above the last one taken on its line (out of order, or
      twice) changes nothing. A new line (begin_line) counts again from the start: a
      leader that restarted counts from 1."""

    GAIN = 0.25             # of the way toward the best reading, each beat
    STEP = 0.0005           # seconds: the most the number moves on one beat
    WILD = 0.005            # seconds: a reading further than this from the number is set aside
    KEEP = 8                # near readings the best is taken from: two seconds of beats
    RUN = 8                 # set-aside readings in a row that say the show has moved

    def __init__(self, stopwatch):
        self.stopwatch = stopwatch
        self.number = None          # the leader's show time less this stopwatch; None before any beat
        self.near = deque(maxlen=self.KEEP)
        self.far = deque(maxlen=self.RUN)
        self.last = None            # the number of the last beat taken on this line
        self.back = True            # a move back may still be believed on this line
        self.retaken = 0            # how often the show was found moved

    def begin_line(self):
        """A new line from the leader: the beats count again, and on its first beats the
        show may have moved either way (the leader may have restarted)."""
        self.last = None
        self.back = True
        self.far.clear()

    def now(self, at=None):
        """The player's show time now, or at a stopwatch reading `at`; None before any beat."""
        if self.number is None:
            return None
        return (self.stopwatch() if at is None else at) + self.number

    def heard(self, number, show, trip, arrived):
        """A beat: its number, the show time it left at, its trip, and the stopwatch as it
        arrived. Says what it did: 'first', 'eased', 'set aside', 'retaken', or 'stale' for
        a beat out of order or twice, which changed nothing."""
        if self.last is not None and number <= self.last:
            return 'stale'
        self.last = number
        reading = show + trip - arrived
        if self.number is None:
            self.number = reading
            self.near.append(reading)
            return 'first'
        gap = reading - self.number
        if abs(gap) <= self.WILD:
            self.far.clear()
            self.back = False
            self.near.append(reading)
            move = self.GAIN * (max(self.near) - self.number)
            self.number += max(-self.STEP, min(self.STEP, move))
            return 'eased'
        if self.far and (self.far[0] > self.number) != (gap > 0):
            self.far.clear()                # the other side: a new run
        self.far.append(reading)
        if (len(self.far) == self.RUN and max(self.far) - min(self.far) <= self.WILD
                and (gap > 0 or self.back)):
            self.number = max(self.far)
            self.near.clear()
            self.near.extend(self.far)
            self.far.clear()
            self.retaken += 1
            return 'retaken'
        return 'set aside'
