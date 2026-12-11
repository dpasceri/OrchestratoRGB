"""The board's own lights: which packets go to the chip, and that the app hands all three
sections back to the chip's own cycle. The recorders and the made-up clock here (Chip,
PacedChip, Clock, Until, ...) are shared with other files.

No test here opens the real chip: every one hands the code a recorder."""
import time
import unittest
from unittest.mock import patch

from orchestratorgb.devices import board, case_strip, it8297

wait = time.sleep                # the real one: the tests below silence the code's own pacing
ALL = sum(1 << slot for slot in it8297.BOARD_SLOTS)
# The longest pass of the strip's worker outside its minute, on the made-up clock: its
# 0.03 s wait, then the strip's whole frame of 64 lights and a frame of 19, five packets
# of 0.025 s each, 0.155 s in all. A section's packet goes in the first pass after its
# time has come.
PASS = 0.16


class Chip:
    """Records what the worker and `Board` send, in order."""

    def __init__(self, *_, **__):
        self.calls = []

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.calls.append((name, args, kwargs))
        return call

    def named(self, name):
        return [(args, kwargs) for called, args, kwargs in self.calls if called == name]

    def clear_slots(self, slots, gap=0):        # no pacing in a test
        self.calls.append(('clear_slots', (tuple(slots),), {}))

    def board_effects(self):
        return [(args, kwargs) for args, kwargs in self.named('effect') if args[0] in it8297.BOARD_SLOTS]


def static(slot, color):
    return ((slot, it8297.EFFECT_STATIC), {'color': color})


def fading(slot, programme):
    _, color, up, down, held, floor = programme
    return ((slot, it8297.EFFECT_PULSE), {'color': color, 'p0': up, 'p1': down, 'p2': held, 'floor': floor})


def steady(*colors):
    return [board.steady(color) for color in colors]


class BoardPackets(unittest.TestCase):
    def setUp(self):
        sleeping = patch.object(board.time, 'sleep')
        sleeping.start()
        self.addCleanup(sleeping.stop)
        self.chip = Chip()
        self.board = board.Board(self.chip)

    def test_steady_colours_are_three_effects_and_one_apply_naming_them(self):
        self.board.claim()
        self.chip.calls.clear()
        self.board.show(0.0, steady((1, 2, 3), (4, 5, 6), (7, 8, 9)))
        self.board.flush()
        self.assertEqual([name for name, _, _ in self.chip.calls], ['effect', 'effect', 'effect', 'apply'])
        self.assertEqual(self.chip.named('effect'), [static(it8297.SLOT_COVER, (1, 2, 3)),
                                                     static(it8297.SLOT_LEFT, (4, 5, 6)),
                                                     static(it8297.SLOT_RIGHT, (7, 8, 9))])
        self.assertEqual(self.chip.named('apply'), [((ALL,), {})])
        self.assertEqual(self.board.picture(0.0), [(1, 2, 3), (4, 5, 6), (7, 8, 9)])

    def test_release_puts_all_three_back_on_the_chips_cycle(self):
        self.board.claim()
        self.board.show(0.0, steady((1, 1, 1), (1, 1, 1), (1, 1, 1)))
        self.chip.calls.clear()
        self.board.release()
        self.assertEqual([args[0] for args, _ in self.chip.named('colorcycle')], list(it8297.BOARD_SLOTS))
        self.assertEqual(self.chip.named('apply'), [((ALL,), {})])
        self.assertFalse(self.board.ours)
        self.assertFalse(self.board.step(1e9), 'what waited for the chip is dropped')

    # ---- fades the chip runs by itself

    def test_a_running_fade_is_not_sent_again_by_another_look(self):
        """A fade is believed to start over whenever it is sent (it8297.py)."""
        self.board.claim()
        look = [board.fade((10, 200, 30), 1600, 1600)] * 3
        self.board.show(0.0, look)
        self.board.flush()
        self.chip.calls.clear()
        for n in range(1, 2000):
            self.board.show(n * board.PERIOD, look)
            self.assertFalse(self.board.step(n * board.PERIOD))
        self.assertEqual(self.chip.calls, [])


class Clock:
    """A made-up time.monotonic: it moves only when the code sleeps or waits."""

    def __init__(self, now=1000.0):
        self.now = now

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class Until:
    """The worker's stop on the made-up clock: each wait moves the clock on, and it
    is set once `end` has come."""

    def __init__(self, clock, end):
        self.clock, self.end = clock, end

    def __bool__(self):
        return self.clock.now >= self.end

    def wait(self, seconds):
        self.clock.now += seconds
        return bool(self)


class PacedChip(Chip):
    """A recorder on the made-up clock, paced as it8297.py paces the real chip: a
    strip packet of 19 lights takes 0.025 s, the engine mask 0.05 s, emptying a slot
    the gap it is given. It keeps what each of the board's slots shows: an effect
    packet puts a programme in its slot, and an apply naming the slot puts it on show
    (`shown`: slot, programme, time). `lose(name, args)` says which packets it drops,
    as the real chip now and then does (`lost`: name, args, time)."""

    def __init__(self, clock, lose=None):
        super().__init__()
        self.clock, self.lose = clock, lose or (lambda name, args: False)
        self.held, self.shown, self.lost = {}, [], []

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            if self.lose(name, args):
                self.lost.append((name, args, self.clock.now))
                return
            if name == 'effect':
                self.held[args[0]] = (args[1], kwargs.get('color'), kwargs.get('p0', 0), kwargs.get('p1', 0),
                                      kwargs.get('p2', 0), kwargs.get('floor', 0))
            elif name == 'apply':
                mask = args[0] if args else 0xFF
                self.shown += [(slot, self.held.get(slot), self.clock.now)
                               for slot in it8297.BOARD_SLOTS if mask >> slot & 1]
            elif name == 'builtin_mask':
                self.clock.sleep(0.05)
        return call

    def clear_slots(self, slots, gap=0.03):
        self.calls.append(('clear_slots', (tuple(slots),), {}))
        for slot in slots:
            self.held.pop(slot, None)
            self.clock.sleep(gap)

    def strip_data(self, data_id, colors):
        for _ in range(0, len(colors), case_strip.PACKET_LEDS):
            self.calls.append(('strip_data', (data_id,), {}))
            self.clock.sleep(0.025)

    def fades(self, slot):
        """(programme, time) for each fade put on show in a board slot."""
        return [(programme, at) for shown_in, programme, at in self.shown
                if shown_in == slot and programme is not None and programme[0] == it8297.EFFECT_PULSE]


def first(name, slot):
    """A `lose` for PacedChip: the first packet `name` to `slot` never arrives."""
    gone = []

    def lose(called, args):
        if called == name and args[0] == slot and not gone:
            gone.append(args)
            return True
        return False
    return lose


if __name__ == '__main__':
    unittest.main()
