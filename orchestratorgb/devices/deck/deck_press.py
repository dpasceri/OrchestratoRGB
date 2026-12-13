"""Presses on the case viewer's drawn Stream Deck: the one shape every hop
checks, and the queue that takes them to the deck.

The drawn deck is the real deck's mirror, and a press on it does what the same
press on the real deck does (docs/VIEWER_API.md, "Pressing the drawn deck", has the
whole contract). A press is exactly one of

    {"key": "<what the key showed>"}
    {"dial": "left" | "right", "turn": <whole number -10..10, not 0>}
    {"dial": "left" | "right", "press": true}

A key is named by what it showed (KEYS), never by its number: the page's
picture can be a moment behind the deck, and a number would then press
whatever the deck shows there now. Both dials, each as its real knob. Never:
the three app keys (they open windows on the owner's desktop), the monitor and
screen saver keys, key numbers, raw events, other scenes, bytes, anything for
the keyboard itself.

The body's rules are the same at every check: UTF-8 JSON, one object, at most
MAX_BODY bytes, no name twice, exactly the names above, `turn` a whole number
(not true or false, not 2.0), `press` exactly true. parse() is the lighting
app's gate (api.py) and the viewer's second look (fan_map.py); each hop
forwards only what parse() rebuilt, never a caller's bytes. An answer is
{"ok": true} (accepted: the lights follow on the stream) or {"ok": false,
"error": <a code of CODES>}; a hop that gets anything else from the next
answers 503 unavailable, and nothing is ever sent twice. The whole contract is
docs/VIEWER_API.md, "Pressing the drawn deck".

Presses holds the checked ones until the deck's own input thread takes them
(engine.Deck), with a small rate limit. Standard library only, so the viewer
imports it without the engine.
"""
from collections import deque
import json
import threading
import time

from . import theme_menu, warp_menu

THEMES = theme_menu.NAMES                          # the themes the deck's theme page offers, each by its key
PAGE = ('open', 'back', 'prev', 'next')            # the theme key, and the theme page's Back and its two arrows
WARP = ('open', 'back', 'off', 'theme') + tuple(name for name, _ in warp_menu.COLORS.values())
# Every name a key may be pressed by: controls.REMOTE_KEYS says what each does (a test ties them).
KEYS = frozenset([f'theme:{name}' for name in THEMES] + [f'themes:{name}' for name in PAGE]
                 + [f'warp:{name}' for name in WARP])
DIALS = ('left', 'right')                          # the brightness (or the blades' way), the fans' speed
TURN = 10                                          # clicks one press may turn, either way
MAX_BODY = 256                                     # bytes; a press is about 30
RATE = 10.0                                        # presses a second, after a burst of
BURST = 10
# A failed press's code and its HTTP status; `timeout` (no answer in time) has none.
CODES = {'refused': 422, 'busy': 429, 'forbidden': 403, 'unavailable': 503}


def answer(code):
    """A failed press's answer, as every hop gives it."""
    return {'ok': False, 'error': code}


def _once(pairs):
    names = [name for name, _ in pairs]
    if len(set(names)) != len(names):
        raise ValueError('A name appears twice')
    return dict(pairs)


def _no_constant(name):
    raise ValueError(f'{name} is not a number')


def parse(raw):
    """A request body (bytes) as the press it is, rebuilt by check(); ValueError
    for anything else: more than MAX_BODY bytes, not UTF-8, not JSON, a name twice."""
    if not isinstance(raw, (bytes, bytearray)) or not 0 < len(raw) <= MAX_BODY:
        raise ValueError(f'A press is 1 to {MAX_BODY} bytes')
    text = bytes(raw).decode('utf-8')                  # a UnicodeDecodeError is a ValueError
    return check(json.loads(text, object_pairs_hook=_once, parse_constant=_no_constant))


def check(value):
    """`value` (a parsed JSON body) as a press the contract allows, rebuilt
    from scratch; ValueError (a 422) for anything else."""
    if not isinstance(value, dict):
        raise ValueError('A press is one JSON object')
    fields = set(value)
    if fields == {'key'}:
        key = value['key']
        if type(key) is not str or key not in KEYS:
            raise ValueError('That key cannot be pressed from here')
        return {'key': key}
    if fields in ({'dial', 'turn'}, {'dial', 'press'}):
        dial = value['dial']
        if type(dial) is not str or dial not in DIALS:
            raise ValueError('A dial is "left" or "right"')
        if 'press' in fields:
            if value['press'] is not True:
                raise ValueError('press must be true')
            return {'dial': dial, 'press': True}
        turn = value['turn']
        if type(turn) is not int or not 0 < abs(turn) <= TURN:
            raise ValueError(f'turn must be a whole number from -{TURN} to {TURN}, not 0')
        return {'dial': dial, 'turn': turn}
    raise ValueError('A press is {"key": ...}, {"dial": ..., "turn": ...} or {"dial": ..., "press": true}')


class Presses:
    """Checked presses on their way to the deck's input thread, where the real
    deck's own presses arrive (engine.Deck takes them between its reads), so a
    remote and a real press never run at once and go through the same code.
    Only while a deck is open; at most RATE a second after a burst of BURST."""

    def __init__(self, rate=RATE, burst=BURST, clock=time.monotonic):
        self.lock = threading.Lock()
        self.rate, self.burst, self.clock = rate, burst, clock
        self.pending = deque(maxlen=2 * burst)
        self.open = False
        self.allowance, self.at = float(burst), clock()

    def attach(self):
        """A deck is open and its input thread takes presses."""
        with self.lock:
            self.open = True

    def detach(self):
        """The deck is gone: nothing is taken, and what waited is dropped."""
        with self.lock:
            self.open = False
            self.pending.clear()

    def put(self, press):
        """'ok' when queued, 'closed' without a deck, 'busy' over the rate."""
        with self.lock:
            if not self.open:
                return 'closed'
            now = self.clock()
            self.allowance = min(float(self.burst), self.allowance + (now - self.at) * self.rate)
            self.at = now
            if self.allowance < 1.0:
                return 'busy'
            self.allowance -= 1.0
            self.pending.append(press)
            return 'ok'

    def take(self):
        """Every press waiting, oldest first (the deck's input thread)."""
        with self.lock:
            out = list(self.pending)
            self.pending.clear()
        return out
