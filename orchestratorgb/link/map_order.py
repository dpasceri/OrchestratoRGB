"""An order from this PC's mapper, to one of its slaves or to this PC itself: the one shape every hop checks.

docs/MULTI_MACHINE.md, "The map over the line". The mapper is a page of the viewer
(machine-map.html) that is open on the master itself; what it asks goes page -> viewer
(POST /api/map, fan_map.py) -> the app (POST /v1/machines/order, api.py) -> the beat's
line to that slave (leading.Slaves, beatlink.Caller.order). Each hop reads the body with
parse() and forwards only what parse() rebuilt, never a caller's bytes, as a press on
the drawn deck is handled (deck_press.py). An order is exactly one of

    {"machine": "1", "order": "test", "picture": "split", "device": "AB12-3", "minutes": 10}
    {"machine": "1", "order": "entry", "device": "AB12-3", "place": "front-2", "facing": "out",
     "turn": 90, "layer": "outer"}
    {"machine": "1", "order": "forget", "device": "AB12-3"}
    {"machine": "1", "order": "air", "device": "AB12-3", "air": "intake"}

`machine` is the slave's number on this master, "1" to "8" (leading.Slaves: its paired
slaves in the order of their addresses; an address is never in an order or an answer).
Or it is "own" (THIS_PC): this PC itself, where the app lights devices of its own map
(a part of parts.MAPPED: its own hubs, fans on a plug of its board's light chip). Such an
order is one of the same four, checked here word for
word as any other. The app then does it on this PC's own map, by the keeper's own
machine.Mapper (ownshow.Shown.order): the code a typed command and a master's order on a
slave go through. It goes on no line: no caller is handed it, and no message of the
beat is made of it.
The rest are a map message's own fields and are checked by the beat's own rules
(beat.FIELDS): a test picture by its name ("all", "one", "split", or "off"), for one
device or ("" ) for all, for 1 to 60 minutes; a device by its name; a place by its
name. Nothing in an order is a colour, a frame, a file's name, a command or an address.

One more order is the viewer's own (OWN), and no line carries it:

    {"machine": "1", "order": "size", "device": "AB12-1", "size": 140}

how big one fan is, in millimetres, 120, 140 or 200: the owner's word, a fact for drawing and
for the deck's fans gauge, as which way a fan blows is a fact. The viewer keeps it itself
(fan_map.Sizes; the app reads that file for the gauge, fan_speeds.Second) and sends
nothing of it on. Only the viewer takes it (check's `own`); every other hop refuses it, as it
refuses anything that is not a message the line carries.

The body's rules: UTF-8 JSON, one object, at most MAX_BODY bytes, no name twice,
exactly the names of its order. An answer is {"ok": true} (the order waits for the
line; the slave says nothing back, so as it goes out the app does it on its own copy
of that slave's map, GET /v1/machines) or {"ok": false,
"error": a code of CODES}; a hop that gets anything else from the next answers 503
unavailable, and nothing is ever sent twice.

Standard library and beat.py only, so the viewer imports it without the engine.
"""
import json
import threading
import time

from . import beat

MAX_BODY = 256                                      # bytes; the longest order is about 120
MACHINES = tuple(str(number) for number in range(1, 9))
# This PC itself, where the app lights devices of its own map: the one value of `machine` that is no slave's number.
THIS_PC = 'own'
# An order's fields, in the order the beat's builder takes them.
ORDERS = {name: tuple(field for field, _ in beat.FIELDS[name]) for name in beat.MAP_ORDERS}
SIZES = (120, 140, 200)                             # a fan's size in millimetres; one not said is a 120


def _size(field, value):
    if type(value) is not int or value not in SIZES:
        raise beat.Refused(f'{field}: 120, 140 or 200, a whole number of millimetres')
    return value


# The viewer's own orders: each field with its kind, in the order an order has them.
OWN = {'size': (('device', beat.DEVICE), ('size', _size))}
RATE, BURST = 10.0, 10                              # orders a second, after a burst
# A failed order's code and its HTTP status. refused: not an order. busy: too many at
# once. unavailable: no such slave, or no line to it; for this PC itself, none of its mapped devices lit now.
CODES = {'refused': 422, 'busy': 429, 'unavailable': 503}


def answer(code):
    """A failed order's answer, as every hop gives it."""
    return {'ok': False, 'error': code}


def _once(pairs):
    names = [name for name, _ in pairs]
    if len(set(names)) != len(names):
        raise ValueError('A name appears twice')
    return dict(pairs)


def _no_constant(name):
    raise ValueError(f'{name} is not a number')


def parse(raw, own=False):
    """A request body (bytes) as the order it is, rebuilt by check(); ValueError for
    anything else. `own` as check() has it."""
    if not isinstance(raw, (bytes, bytearray)) or not 0 < len(raw) <= MAX_BODY:
        raise ValueError(f'An order is 1 to {MAX_BODY} bytes')
    text = bytes(raw).decode('utf-8')                   # a UnicodeDecodeError is a ValueError
    return check(json.loads(text, object_pairs_hook=_once, parse_constant=_no_constant), own)


def check(value, own=False):
    """`value` (a parsed JSON body) as an order the contract allows, rebuilt from
    scratch; ValueError (a 422) for anything else. `own`: the viewer's own orders (OWN)
    are taken too, which only the viewer, the one that keeps them, asks for."""
    if not isinstance(value, dict):
        raise ValueError('An order is one JSON object')
    machine, name = value.get('machine'), value.get('order')
    if type(machine) is not str or (machine not in MACHINES and machine != THIS_PC):
        raise ValueError('machine is "1" to "8", or "own" for this PC itself')
    if type(name) is not str or not (name in ORDERS or own and name in OWN):
        raise ValueError('order is test, entry, forget or air' + (', or size' if own else ''))
    fields = ORDERS[name] if name in ORDERS else tuple(field for field, _ in OWN[name])
    if set(value) != {'machine', 'order', *fields}:
        raise ValueError(f'A {name} order has exactly: machine, order' + ''.join(f', {field}' for field in fields))
    try:
        if name in OWN:
            return {'machine': machine, 'order': name, **{field: kind(field, value[field]) for field, kind in OWN[name]}}
        told = beat.from_leader(getattr(beat, name)(*(value[field] for field in ORDERS[name])))
    except (beat.Refused, TypeError) as error:
        raise ValueError(str(error)) from None
    return {'machine': machine, 'order': name, **{field: told[field] for field in ORDERS[name]}}


def values(order):
    """A checked order's fields, as beatlink.Caller.order takes them after the name. The
    viewer's own orders have none: they never go on a line."""
    if order['order'] not in ORDERS:
        raise ValueError(f"{order['order']} is the viewer's own and goes on no line")
    return tuple(order[field] for field in ORDERS[order['order']])


class Rate:
    """At most RATE orders a second after a burst of BURST, over every slave and this PC itself."""

    def __init__(self, rate=RATE, burst=BURST, clock=time.monotonic):
        self.lock = threading.Lock()
        self.rate, self.burst, self.clock = rate, burst, clock
        self.allowance, self.at = float(burst), clock()

    def take(self):
        """True when one more order may go now."""
        with self.lock:
            now = self.clock()
            self.allowance = min(float(self.burst), self.allowance + (now - self.at) * self.rate)
            self.at = now
            if self.allowance < 1.0:
                return False
            self.allowance -= 1.0
            return True
