"""The motherboard's own lights: three sections on the case strip's chip.

Seen through the glass: the cover by the rear ports (top left), a light at
the bottom left and one at the bottom right. Each takes one colour. The
light `board` is those three, in that order.

A section shows a programme: a steady colour, or a fade the chip runs by
itself (up, held, down, again), far finer than anything sent from here could
be. Ember, beads and firefly each give the three sections fades of their own
(`LOOKS`); any other scene, and a colour set through the API, is steady.
Only firefly's kind of fade has been seen to run.

They share the IT8297 with the case strip, so the strip's worker
(`case_strip.run`) sends for both: the chip drops packets that come too
close together, and one sender is the only way to pace them. `Board` plans
the packets and hands the worker one at a time, in the gaps between the
strip's own.

How the sections are reached, why the cover's six lights are driven as one,
and what the fades rest on that nobody has looked at, is in `it8297.py`
(`IT8297.effect`) and docs/HARDWARE.md ("The board's light chip").
"""
from collections import deque
import math
import time

from .it8297 import EFFECT_PULSE, EFFECT_STATIC, BOARD_SLOTS

LED_NAMES = ('top left', 'bottom left', 'bottom right')     # BOARD_SLOTS' order
LEDS = len(LED_NAMES)
PERIOD = 0.15                    # a new picture is looked at this often at most
GAP = 0.03                       # between packets the worker does not pace itself
LEAD = 0.5                       # a fade sent again goes this long after forget() at the soonest
TOGETHER = (0.0,) * LEDS

LO, HI = 0.10, 1.00              # the palette range the case strip uses too


def steady(color):
    return ('steady', tuple(max(0, min(255, int(c))) for c in color))


def fade(color, up, down, held=200, floor=0):
    """A fade the chip runs: `up` ms to the colour, `held` ms there, `down` ms
    back down, over and over. `floor` is believed to be how far down it comes
    (0 dark, 255 the colour itself); nobody has looked (it8297.py)."""
    return ('fade', steady(color)[1], int(up), int(down), int(held), int(floor))


# What each section does in a theme: where in the theme's palette its colour
# is, how bright that colour is made (its largest channel), the fade's ms up,
# down and held, its floor, and how many seconds after the others it starts.
# What has been seen of the chip's fades (docs/HARDWARE.md): firefly's, 1,200
# to 1,600 ms with the rise as long as the fall, 200 held and no floor, run
# smoothly; longer ones have not been seen to work. Beads' 600 ms rise,
# ember's rises shorter than their falls and ember's floor have not been
# looked at, nor whether one slot's apply leaves the others running, which
# beads' one-after-another start rests on (it8297.py).
LOOKS = {
    # three fireflies, each glowing at its own pace, so they drift in and out
    # of step (these paces were seen to fade smoothly on a real board). The
    # bottom right one is the palette's teal, made bright: the palette's
    # yellow-green shows as orange on that light.
    'firefly': ((0.72, 230, 1600, 1600, 200, 0, 0.0),
                (0.35, 200, 1400, 1400, 200, 0, 0.0),
                (0.22, 240, 1200, 1200, 200, 0, 0.0)),
    # coals: slow swells that never quite go out, deep red low on the board,
    # amber by the ports
    'ember': ((0.70, 255, 1600, 1600, 200, 70, 0.0),
              (0.30, 230, 1500, 1600, 200, 70, 0.0),
              (0.90, 255, 1400, 1500, 200, 70, 0.0)),
    # a drop passing down the board: the same swell on all three, each
    # starting a third of a round after the one before
    'beads': ((0.30, 255, 600, 1600, 200, 0, 0.0),
              (0.60, 255, 600, 1600, 200, 0, 0.8),
              (0.90, 255, 600, 1600, 200, 0, 1.6)),
}


def look(scene, now, dim, pal):
    """(programmes, delays) for the three sections in a scene."""
    def at(t, peak=None):
        r, g, b = pal(LO + (HI - LO) * min(1.0, max(0.0, t)))
        k = dim if peak is None else dim * peak / max(1.0, r, g, b)
        return (r * k, g * k, b * k)
    if scene in LOOKS:
        parts = LOOKS[scene]
        return ([fade(at(t, peak), up, down, held, floor) for t, peak, up, down, held, floor, _ in parts],
                tuple(part[-1] for part in parts))
    # any other scene: three places in its colours, each swaying slowly
    return ([steady(at(0.50 + 0.22 * math.sin(now * math.tau / 37.0))),
             steady(at(0.14 + 0.10 * math.sin(now * math.tau / 53.0))),
             steady(at(0.86 + 0.10 * math.sin(now * math.tau / 43.0 + 1.0)))], TOGETHER)


def level(programme, since):
    """How bright a programme stands `since` seconds after it was sent, 0 to
    1. For a fade this is worked out, not read: the chip cannot be asked. It
    counts a cycle as up, held, then down, from the bottom at the moment the
    fade was sent, which is how the chip is believed to run it (it8297.py)."""
    if programme[0] == 'steady':
        return 1.0
    _, _, up, down, held, floor = programme
    t = (since * 1000.0) % max(1, up + held + down)
    rise = t / up if t < up else 1.0 if t < up + held else 1.0 - (t - up - held) / down
    return floor / 255 + (1 - floor / 255) * rise


class Board:
    """The three sections' packets. The worker calls `show` with the
    programmes wanted and `step` whenever the chip is free for one more."""

    def __init__(self, dev):
        self.dev = dev
        self.queue = deque()                 # (not before, section, programme, apply mask)
        self.sent = [None] * LEDS            # each section's programme as last queued
        self.since = [0.0] * LEDS            # when it goes, or went, to the chip
        self.again = [None] * LEDS           # when a section's fade goes to the chip again (forget)
        self.ours = False
        self.next_show = 0.0

    def claim(self):
        """Take the sections from the chip's own colour cycle."""
        dev = self.dev
        dev.clear_slots(range(7), GAP)       # slot 7 is the strip's; its worker keeps it idle
        dev.apply()
        time.sleep(GAP)
        dev.beat(False)
        time.sleep(GAP)
        self.ours = True
        self.sent = [None] * LEDS
        self.again = [None] * LEDS
        self.next_show = 0.0

    def release(self):
        """Hand the sections back to the chip's own colour cycle."""
        dev = self.dev
        self.queue.clear()
        for slot in BOARD_SLOTS:
            dev.colorcycle(slot)
            time.sleep(GAP)
        dev.apply(sum(1 << slot for slot in BOARD_SLOTS))
        time.sleep(GAP)
        self.ours = False
        self.sent = [None] * LEDS
        self.again = [None] * LEDS
        self.next_show = 0.0

    def forget(self, now):
        """Send everything again: the chip cannot be read back and drops a
        packet now and then. The worker calls this once a minute, so what the
        chip lost is back within about a minute. A steady colour goes again at
        the next look. A fade goes again by itself, with its own apply, at the
        moment its own cycle starts over anyway (`restart`): a fade is believed
        to start over whenever it is sent, so sent then, nothing shows. That
        moment is at least LEAD away, past the worker's pass that calls this,
        which first sends the strip's whole frame (about a quarter of a second
        of paced packets). A section whose packet still waits is left to it."""
        if not any(p is not None and p[0] == 'fade' for p in self.sent):
            self.sent = [None] * LEDS
            self.next_show = 0.0
            return
        waiting = {i for _, i, _, _ in self.queue}
        for i, programme in enumerate(self.sent):
            if programme is None or i in waiting or self.again[i] is not None:
                continue
            self.again[i] = self.restart(i, now + LEAD) if programme[0] == 'fade' else now

    def restart(self, i, after):
        """The first moment from `after` on at which section i's fade starts a
        new cycle, counted from when it went to the chip, as `level` counts."""
        _, _, up, down, held, _ = self.sent[i]
        cycle = max(1, up + held + down) / 1000.0
        return self.since[i] + max(0, math.ceil((after - self.since[i]) / cycle)) * cycle

    def due(self, now):
        """Whether `show` would look at a picture now."""
        return self.ours and not self.queue and now >= self.next_show

    def picture(self, now):
        """The three colours as they stand now, or None before the first.
        A fading section's is worked out from when its fade was sent."""
        if None in self.sent:
            return None
        return [tuple(int(c * level(programme, max(0.0, now - since))) for c in programme[1])
                for programme, since in zip(self.sent, self.since)]

    def trial(self, now, programmes, delays=TOGETHER):
        """A trial entering or leaving, or an override over it. Do not let
        a staggered fade send the old colour seconds after the change.
        A fade is applied one section at a time and show replaces all three.
        Leave a steady packet group to finish its one shared apply."""
        if self.queue and programmes != self.sent and any(p[0] == 'fade' for _, _, p, _ in self.queue):
            self.queue.clear()
            self.next_show = now
        self.show(now, programmes, delays)

    def show(self, now, programmes, delays=TOGETHER):
        """Queue what differs from what the chip has. Steady colours go
        section by section, the last bringing one apply for all that changed.
        A picture with a fade in it, or replacing one, goes whole, each
        section's packet with its own apply at its own start time. That an
        apply naming one slot leaves the other slots' fades running, which is
        what keeps each fade where it was put, is believed, not seen
        (it8297.py). Nothing new is taken while packets still wait; a fade
        waiting to go again (`forget`) does not hold a new picture up, and
        the new picture takes its place."""
        if not self.due(now):
            return
        self.next_show = now + PERIOD
        programmes = list(programmes)
        if programmes == self.sent:
            return
        fading = any(p is not None and p[0] == 'fade' for p in programmes + self.sent)
        changed = [i for i in range(LEDS) if fading or programmes[i] != self.sent[i]]
        mask = sum(1 << BOARD_SLOTS[i] for i in changed)
        self.again = [None] * LEDS
        for n, i in enumerate(sorted(changed, key=lambda i: delays[i])):
            slot, programme, start = BOARD_SLOTS[i], programmes[i], now + delays[i]
            if fading:
                apply_mask = 1 << slot
            else:
                apply_mask = mask if n == len(changed) - 1 else None
            self.queue.append((start, i, programme, apply_mask))
            self.sent[i], self.since[i] = programme, start

    def _send(self, slot, programme, apply_mask):
        if programme[0] == 'fade':
            _, color, up, down, held, floor = programme
            self.dev.effect(slot, EFFECT_PULSE, color=color, p0=up, p1=down, p2=held, floor=floor)
        else:
            self.dev.effect(slot, EFFECT_STATIC, color=programme[1])
        if apply_mask is not None:
            self.dev.apply(apply_mask)

    def step(self, now):
        """Send one waiting packet whose time has come, a picture's before a
        fade that goes again. True if one went out. `now` is when it goes: a
        fade's cycle is counted from there."""
        if self.queue and self.queue[0][0] <= now:
            _, i, programme, apply_mask = self.queue.popleft()
        else:
            due = [i for i in range(LEDS) if self.again[i] is not None and self.again[i] <= now]
            if not due:
                return False
            i = min(due, key=lambda i: self.again[i])
            self.again[i], programme, apply_mask = None, self.sent[i], 1 << BOARD_SLOTS[i]
        self._send(BOARD_SLOTS[i], programme, apply_mask)
        if programme == self.sent[i]:
            self.since[i] = now
        return True

    def flush(self):
        """Send everything waiting, paced, whatever its time. For tests."""
        while self.queue:
            _, i, programme, apply_mask = self.queue.popleft()
            self._send(BOARD_SLOTS[i], programme, apply_mask)
            time.sleep(GAP)
