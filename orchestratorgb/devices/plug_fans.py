"""Fans chained on the second D_LED plug of the board's light chip (IT8297): the part `it8297-fans`.

docs/MULTI_MACHINE.md, "For anyone's PC". However a fan is plugged in, it is a device of this
PC's own map like any other (machine.py): placed, faced and turned on the mapper's page, drawn
on the 3D page where the map puts it, and lit by the themes' looks. A fan on a hub comes onto
the map by what the hub says of it. A fan on a plug of the board cannot: a plug carries
nothing but lights, and says nothing of what is on it. So the person says it, in the
config's `chain` (config.py): the fans one after another along the chain from the plug, each
with how many lights it has and its size. From that word alone:

- Each fan is a device of the map named PLUG, a dash and its number along the chain, 1 the
  one nearest the plug: 8297-1, 8297-2, ... (rows). Its kind is a plain fan of its size
  (kinds.PLAIN: fan120, fan140 or fan200), one ring of its lights.
- The chain is one row of lights, the fans' lights one after another in the chain's order,
  as a hub's devices are one row. The keeper lights it as it lights a hub's row (keeper.py,
  `plug_feed`): from the same looks on the same map, with the same plain picture, fade,
  brightness and test pictures, and it writes the fans down with what else it found
  (found.json). The master's page draws the chain by the same rule (fan_map.lights_plan: one
  row for a name's four letters).
- What turns these fans is not here: a plug carries their lights alone.

One chip, one holder. The chip is the case strip's and the board's own sections' as well,
and one worker sends everything it is sent (case_strip.run): it drops packets that come too
close together. The keeper never opens it. It leaves its newest frame for the plug here
(Chain.put), and the worker takes it (Sending): one packet of PACKET_LEDS lights a pass, and
only in a pass where neither the strip nor the board sent one, so what those two are sent,
and when, is as it was. A frame is sent whole before the next is taken. A frame that has not
changed goes again every AGAIN seconds, since the chip cannot be read back and now and then
drops a packet. A chain of 72 lights is four packets, so it shows about eight frames a
second where nothing else is on the chip, and fewer beside a strip: that is the chip's own
pace, and nothing else waits for it.

What the chip is told for the plug (case_strip.assert_plug, it8297.py): its builtin engine
off (it8297.PLUG_MASK), and how many lights it clocks, the smallest of its classes that
holds the chain (led_class). One command sets every plug's class: beside the app's strip
the first plug's is the strip's, and on a PC without it every plug that is not the app's
gets the largest, so that nothing the chip runs there itself is cut. At the worker's stop the builtin engines are on again, the plug's with
them, so the chain shows the chip's own cycle. Nothing has been seen on a real chain: its
wire order is taken to be the strip's, GRB, the order such lights usually take.

Stdlib only, and kinds.py. Nothing here opens a device or reads a file.
"""
import threading
import time

from ..map import kinds

PLUG = '8297'               # the plug's four letters in a device's name: the board light chip's own number (its USB product id)
FANS_MOST = 16              # the most fans a chain may have: two figures of a name's number
LIGHTS_MOST = 64            # the most lights one fan may have
CHAIN_MOST = 256            # the most lights in all: the largest of the chip's classes taken here (led_class)
SIZES = tuple(kinds.PLAIN.values())     # a fan's size in millimetres: one of a plain fan's kinds
PACKET_LEDS = 19            # lights in one packet (it8297.PACKET_LEDS)
AGAIN = 1.0                 # seconds after which a frame that has not changed is sent again
CLASSES = ((32, 0), (64, 1), (256, 2))  # how many lights the chip clocks on a plug, and its number for that class
SAYS = "a fan on the second D_LED plug of the board's light chip (on no hub)"    # found.json's word for one


def names(count):
    """The map's names of a chain of `count` fans, nearest the plug first."""
    return tuple(f'{PLUG}-{number}' for number in range(1, count + 1))


def kind(size):
    """A plain fan's kind for its size (kinds.PLAIN)."""
    return next(key for key, mm in kinds.PLAIN.items() if mm == size)


def rows(fans):
    """The chain as the map's devices: (name, kind, how many lights) for each fan, in the
    chain's order. `fans`: (how many lights, its size) for each, as config.py's `chain` is."""
    return tuple((name, kind(size), lights) for name, (lights, size) in zip(names(len(fans)), fans))


def led_class(lights):
    """The chip's number for the smallest class of lights it clocks on a plug that holds
    `lights` (it8297.IT8297.set_led_counts)."""
    return next(number for most, number in CLASSES if lights <= most)


class Chain:
    """The fans on the plug, shared by the keeper, which draws their frames, and the chip's
    worker, which sends them. `fans`: the config's `chain`, (how many lights, size) for each.

        chain.rows          the map's devices: (name, kind, how many lights), in order
        chain.lights        how many lights the chain has in all
        chain.put(frame)    the keeper: the newest frame, three bytes a light
        chain.take(number)  the worker: (its number, the frame) when one newer than `number`
                            stands; None when none does
        chain.fault         the worker: why the chip cannot be reached, in words, while it
                            cannot (it tries again every few seconds); None while it is, and
                            before it has tried. The keeper goes by it (Keeper.look_at_plug)

    Safe from any thread: nothing waits on anything here."""

    def __init__(self, fans):
        self.fans = tuple((int(lights), int(size)) for lights, size in fans)
        self.rows = rows(self.fans)
        self.lights = sum(lights for lights, _ in self.fans)
        self.led_class = led_class(self.lights)
        self._lock = threading.Lock()
        self._frame, self._number = None, 0
        self.fault = None

    def put(self, frame):
        frame = bytes(frame)
        if len(frame) != 3 * self.lights:
            raise ValueError(f'{len(frame) // 3} lights for a chain of {self.lights}')
        with self._lock:
            self._frame, self._number = frame, self._number + 1

    def take(self, number=0):
        with self._lock:
            return (self._number, self._frame) if self._frame is not None and self._number != number else None


class Sending:
    """The chip worker's side of a Chain: step() sends one packet of the frame in hand, or
    takes the newest frame first when the last one went whole (or a frame that has not
    changed, AGAIN seconds after it last went), and says whether a packet went."""

    def __init__(self, chain, again=AGAIN):
        self.chain, self.again = chain, again
        self.number, self.frame, self.at, self.went = 0, None, 0, None

    def step(self, dev, data_id, now=None):
        now = time.monotonic() if now is None else now
        if self.frame is None or self.at >= len(self.frame):
            taken = self.chain.take(self.number)
            if taken is not None:
                self.number, self.frame = taken
            elif self.frame is None or now - self.went < self.again:
                return False
            self.at = 0
        chunk = self.frame[self.at:self.at + 3 * PACKET_LEDS]
        dev.data_packet(data_id, self.at // 3, chunk)
        self.at += len(chunk)
        if self.at >= len(self.frame):
            self.went = now
        return True

    def forget(self):
        """The chip was opened again: the frame that stands goes whole at the next step."""
        self.at, self.went = len(self.frame) if self.frame is not None else 0, float('-inf')
