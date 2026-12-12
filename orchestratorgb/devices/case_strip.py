"""The board chip's worker: "the register" on the front ARGB strip, and the
sender for the board's own three light sections.

The 13-LED case strip plugs into the IT8297's D_LED pipe (header 7, data
pipe 0x58, GRB wire order). The board's own sections (`board.py`) sit on the
same chip, so this one worker sends for both: the chip drops packets that
come too close together. The strip keeps its own timing; the board's packets
go out one a pass, in the gaps.

While the deck's Time Warp page holds the fans in a colour, the board's three
sections stand in it too (warp_match.py). The strip
does not: it keeps the theme.

Which of the two a PC has is its own (parts.py: `it8297-strip`, `x570-aorus-xtreme`), and the
worker goes by the lights the state holds: it claims, writes, reports and hands
back only the share that is this PC's, and the other is never written. The app
starts it where a PC has either, or the fans on the chip's second plug.

Those fans (`it8297-fans`, plug_fans.py) are devices of this PC's own map, lit by
the keeper, which never opens the chip: it leaves its newest frame for them, and
this worker sends it on the second plug's pipe, one packet a pass and only in a
pass where neither the strip nor the board sent one, within that pass's own wait,
so what those two are sent, and when, is as it was. Their plug is claimed with the strip's (assert_strip) or,
on a PC without the strip, by itself (assert_plug), and handed back with every
other engine of the chip at the stop.

The strip's look: a 13-bit LFSR computing from hardware entropy, bits
crawling in the theme palette; irregular machine rhythm (run / burst / hold),
no loop, ever. A trial with its own case picture fades over the register
and gives the board's three hardware fades their colours.

"""
import random
import time

from . import board, plug_fans
from ..engine import warp_match
from .it8297 import (IT8297, EFFECT_NONE, HDR_STRIP, HDR_STRIP_DATA,
                    STRIP_MASK, PLUG_DATA, PLUG_MASK, CLASS_MOST)
from ..themes.anims import scene_palette
from ..map.linkmap import palette

STRIP_LEN = 13
CLOCKED_LEN = 64             # LED-count class 1: the chip clocks 64 positions
PACKET_LEDS = 19             # LEDs per 0x58 data packet
PACKET_GAP = 0.03            # EC drops packets in unpaced bursts

# Past the 13 strip LEDs, positions 13 and 14 show at the left end of the same
# light line and nothing after them is seen (seen on photos of test frames;
# docs/HARDWARE.md). The power button is not among them: its
# three lights repeat strip LEDs 0-2. Any clocked position we never
# write shows a stale frozen slice of the builtin rainbow — so every
# position through CLOCKED_LEN gets painted. The section is the register's
# READOUT: its color chases the LFSR's current value through the theme
# palette, gliding at most READOUT_STEP per tick. Ticks are rate-limited
# because repainting the tail costs a 4-packet full push (~110 ms).
READOUT_TICK = 4.0
READOUT_STEP = 0.20

# the shared theme palette has a green "crown" stop at t=0.00 for the
# fans; the strip's look is teal->pink, so sample
# from the cyan stop onward
PALETTE_LO, PALETTE_HI = 0.10, 1.00
# Scenes whose colours run the other way along the strip. The power button
# shows strip LEDs 0-2, and in firefly it is green, not blue: there the
# palette's green end goes to LED 0.
FLIPPED = frozenset({'firefly'})

# The board's sections in Time Warp's colour (warp_match.py). A section cannot
# fade, so it steps when the fans are half turned; and it shows a step about
# this long after it is decided (a picture is looked at every board.PERIOD at
# most, then a packet a pass), so it is decided that much ahead. Measured
# on this worker with a stand-in chip paced as the real one, 18
# steps a theme: the first section's packet 0.09 to 0.10 s after the choice,
# the third's 0.16 s (medians), 0.36 s at worst.
BOARD_LAG = 0.15

rng = random.SystemRandom()


def readout_tail(n, t, pal=palette):
    """n positions after the strip (the first two are seen) at palette position t."""
    r, g, b = pal(t)
    return [(int(r), int(g), int(b))] * n


def readout_target(state):
    """The register's value as a palette position (strip's sampling range)."""
    return PALETTE_LO + (PALETTE_HI - PALETTE_LO) * (state / 8191.0)


class Register:
    """13-bit LFSR (x^13+x^4+x^3+x^1) with entropy injection — the sequence
    never repeats. Bits ease in/out so steps feel like relays, not strobes."""

    def __init__(self):
        self.state = rng.randrange(1, 1 << 13)
        self.level = [0.0] * STRIP_LEN
        self.mode = "run"
        self.burst_left = 0
        self.next_step = 0.0

    def _shift(self):
        new = bin(self.state & 0x100D).count("1") & 1
        self.state = ((self.state << 1) | new) & 0x1FFF
        if rng.random() < 0.008:                 # cosmic ray
            self.state ^= 1 << rng.randrange(13)
        if self.state == 0:
            self.state = rng.randrange(1, 1 << 13)

    def tick(self, now):
        if now < self.next_step:
            return
        self._shift()
        if self.mode == "burst":
            self.burst_left -= 1
            self.next_step = now + 0.08
            if self.burst_left <= 0:
                self.mode = "run"
            return
        roll = rng.random()
        if roll < 0.06:                          # sudden computation
            self.mode = "burst"
            self.burst_left = rng.randrange(5, 10)
            self.next_step = now + 0.08
        elif roll < 0.11:                        # lost in thought
            self.next_step = now + rng.uniform(1.5, 4.0)
        else:                                    # steady clock, jittered
            self.next_step = now + rng.uniform(0.32, 0.55)

    def frame(self, pal=palette, flip=False):
        """pal: the active scene's palette — the strip follows the theme.
        flip: lay the palette the other way round (FLIPPED)."""
        out = []
        for i in range(STRIP_LEN):
            target = 1.0 if (self.state >> i) & 1 else 0.05
            self.level[i] += (target - self.level[i]) * 0.35
            at = STRIP_LEN - 1 - i if flip else i
            r, g, b = pal(
                PALETTE_LO + (PALETTE_HI - PALETTE_LO) * at / (STRIP_LEN - 1))
            v = self.level[i]
            out.append((int(r * v), int(g * v), int(b * v)))
        return out


ONBOARD_REASON = 'onboard lighting selected; the app leaves it alone'


def assert_strip(dev, plug=None):
    """(Re)claim the strip: its effect engine idle, D_LED builtin off, length
    class set. The mask is the strip's bit alone: the board's sections are
    painted by the chip's engine from their effect slots, so every other
    engine stays on. The EC randomly drops packets and the chip is
    write-only, so this is re-run periodically. With fans on the second plug
    (`plug`, a plug_fans.Chain) that plug's bit is in the mask too, and its
    class is the chain's: one command sets both plugs' classes."""
    dev.effect(HDR_STRIP, EFFECT_NONE)
    time.sleep(PACKET_GAP)
    dev.apply(1 << HDR_STRIP)
    time.sleep(PACKET_GAP)
    if plug is None:
        dev.builtin_mask(STRIP_MASK)         # bit0 only
        dev.set_led_counts(d1=1)
    else:
        dev.builtin_mask(STRIP_MASK | PLUG_MASK)
        dev.set_led_counts(d1=1, d2=plug.led_class)
    time.sleep(PACKET_GAP)


def assert_plug(dev, plug):
    """(Re)claim the second plug on a PC with fans there and no strip: its
    builtin engine off and its class the chain's (plug_fans.led_class). One
    command sets every plug's class, so the plugs that are not the app's (the
    first, and D_LED3 and D_LED4) are given the largest (CLASS_MOST): whatever
    the chip runs on them itself is cut by none. Re-run periodically, as
    assert_strip is."""
    dev.builtin_mask(PLUG_MASK)
    dev.set_led_counts(d1=CLASS_MOST, d2=plug.led_class, d3=CLASS_MOST, d4=CLASS_MOST)
    time.sleep(PACKET_GAP)


def board_handed_back(settings):
    """Whether the board's sections are left on the chip's own colour cycle."""
    return settings['lighting'].get('board', {}).get('mode') == 'onboard'


def board_wanted(state, settings, now, pal, held=None, picture=None):
    """(programmes, delays) for the board's sections: the scene's own look,
    all three steady in `held` while the deck's Time Warp page holds the fans
    in that colour (warp_match.Tint.step), or the colours set through the
    API, steady."""
    setting = settings['lighting'].get('board', {'mode': 'scene'})
    if setting['mode'] == 'scene':
        k = setting.get('brightness_percent', 100) / 100
        if held is not None:
            return [board.steady(tuple(part * k for part in held))] * board.LEDS, board.TOGETHER
        # The strip can still be fading out the previous theme. Its board
        # colours must never start a new programme under another name.
        if picture is not None and picture.theme in (None, settings['scene']):
            if settings['scene'] == 'ember':
                # All three must take a held colour together. Staggered
                # starts would keep the queue busy through the next press.
                return ([board.fade(tuple(part * k for part in c), up, down, hold, floor)
                         for c, (_, _, up, down, hold, floor, _) in zip(picture.board, board.LOOKS['ember'])],
                        board.TOGETHER)
            # One long swell per rain slot, staggered down the board. The
            # chip runs them itself. Only a change of dye starts them over.
            return ([board.fade(tuple(part * k for part in c), 1600, 1600, held=400, floor=72)
                     for c in picture.board], (0., 1.2, 2.4))
        return board.look(settings['scene'], now, k, pal)
    colors = state.colors('board', [(0, 0, 0)] * board.LEDS, settings)
    return [board.steady(color) for color in colors], board.TOGETHER


def run(stop, state, telemetry, plug=None):
    """The chip's one worker, until `stop`. `plug`: the fans on the chip's second
    plug (plug_fans.Chain), where this PC has them; None where it has not, and
    then nothing is ever sent to that plug."""
    # which of the chip's two this PC has (state.State.lights): the other is never written
    strip, lit = 'case-strip' in state.lights, 'board' in state.lights
    sending = None if plug is None else plug_fans.Sending(plug)
    while not stop:
        dev = None
        try:
            dev = IT8297()
            time.sleep(1.0)          # let the chip settle post wake/reset
            sections = board.Board(dev)
            ours = lit and not board_handed_back(state.view())
            for _ in range(3 if strip else 0):
                assert_strip(dev, plug)
                time.sleep(0.5)
            for _ in range(3 if plug is not None and not strip else 0):
                assert_plug(dev, plug)
                time.sleep(0.5)
            if sending is not None:
                sending.forget()
            if ours:
                sections.claim()
            if plug is not None:
                plug.fault = None            # the chip is reached: the keeper says the fans are lit again
            said = 'claimed' if ours else 'left on their own cycle' if lit else "not this PC's"
            print((f"strip claimed — the register is computing (board lights {said})" if strip
                   else f"no strip is this PC's (board lights {said})")
                  + ('' if plug is None else f"; the second plug's {len(plug.rows)} fans claimed"), flush=True)

            reg = Register()
            tint = warp_match.Tint()         # Time Warp's colour on the board's sections
            tail_t = readout_target(reg.state)
            last_frame = None
            last_setting = None
            last_pal = None
            last_colors = [(0, 0, 0)] * CLOCKED_LEN
            trial_board = False
            next_push = 0.0
            next_assert = 0.0
            next_tick = time.monotonic() + READOUT_TICK
            while not stop:
                now = time.monotonic()
                picture = getattr(telemetry, 'case_lights', None)
                settings = state.view()
                setting = settings['lighting'].get('case-strip')
                pal = scene_palette(settings['scene'])
                flip = settings['scene'] in FLIPPED
                sent = False         # whether this pass sent the chip anything: the plug's packets go in passes that did not
                if lit and board_handed_back(settings) == sections.ours:
                    sections.release() if sections.ours else sections.claim()
                    sent = True
                full = now >= next_assert or setting != last_setting or pal is not last_pal
                last_setting = setting
                last_pal = pal
                if now >= next_tick:
                    step = readout_target(reg.state) - tail_t
                    step = max(-READOUT_STEP, min(READOUT_STEP, step))
                    if abs(step) > 0.01:
                        tail_t += step
                        full = True
                    next_tick = now + READOUT_TICK
                if full:
                    if now >= next_assert:
                        if strip:
                            assert_strip(dev, plug)
                        elif plug is not None:
                            assert_plug(dev, plug)
                        sent = strip or plug is not None
                        sections.forget(now)
                        next_assert = now + 60.0
                    if strip:
                        colors = (reg.frame(pal, flip)
                                  + readout_tail(CLOCKED_LEN - STRIP_LEN, tail_t, pal))
                        if picture is not None:
                            colors = picture.over(colors, picture.strip)
                        last_colors = state.colors('case-strip', colors, settings)
                        dev.strip_data(HDR_STRIP_DATA, last_colors)
                        sent = True
                    last_frame = None
                reg.tick(now)
                if strip and now >= next_push:
                    frame = (reg.frame(pal, flip)
                             + readout_tail(PACKET_LEDS - STRIP_LEN, tail_t, pal))
                    if picture is not None:
                        frame = picture.over(frame, picture.strip[:PACKET_LEDS])
                    if setting and setting['mode'] != 'scene':
                        frame = state.colors('case-strip', last_colors, settings)[:PACKET_LEDS]
                    elif setting:
                        factor = setting.get('brightness_percent', 100) / 100
                        frame = [tuple(c * factor for c in color) for color in frame]
                    if frame != last_frame:
                        last_frame = frame
                        dev.strip_data(HDR_STRIP_DATA, frame)
                        last_colors[:len(frame)] = frame
                        sent = True
                    next_push = now + 0.125
                if strip:
                    telemetry.output('case-strip', True, last_colors)
                # the board: one packet a pass, after the strip's own, timed by the
                # clock as it stands once those have gone (up to a quarter of a
                # second), so that a section's packet goes when its time has come
                # and a fade is counted from when it went
                tint.see(telemetry.playing, now)
                turn = time.monotonic()
                if sections.ours and (picture is not None or trial_board):
                    # Start the board's own long rise at the first frame,
                    # without queuing a different drop under the fade.
                    sections.trial(turn, *board_wanted(state, settings, now, pal, tint.step(now + BOARD_LAG), picture))
                    trial_board = picture is not None
                elif sections.due(turn):
                    sections.show(turn, *board_wanted(state, settings, now, pal, tint.step(now + BOARD_LAG)))
                sent = sections.step(turn) or sent
                if sections.ours:
                    telemetry.output('board', True, sections.picture(turn))
                elif lit:
                    telemetry.output('board', False, reason=ONBOARD_REASON)
                gap = 0.03
                if sending is not None and not sent:     # the plug's next packet, in a pass the strip and the board left free,
                    began = time.monotonic()             # and within that pass's own wait, so no pass grows by it
                    if sending.step(dev, PLUG_DATA, turn):
                        gap = max(0.0, gap - (time.monotonic() - began))
                stop.wait(gap)
        except OSError as e:
            if stop:
                break
            if plug is not None:
                plug.fault = str(e)          # the keeper says why the fans on the plug are not lit (Keeper.look_at_plug)
            if strip:
                telemetry.output('case-strip', False, reason=str(e))
            if lit:
                telemetry.output('board', False, reason=str(e))
            print(f"hid error ({e}) — retrying in 5s", flush=True)
            stop.wait(5)
        finally:
            if dev is not None:
                dev.close()

    try:
        dev = IT8297()
        if strip:
            dev.builtin_mask(0x00)
            time.sleep(PACKET_GAP)
            dev.colorcycle(HDR_STRIP)
            time.sleep(PACKET_GAP)
            dev.apply(1 << HDR_STRIP)
            time.sleep(PACKET_GAP)
        elif plug is not None:       # the second plug back to the chip's own engine (with the strip, the mask above did it)
            dev.builtin_mask(0x00)
            time.sleep(PACKET_GAP)
        if lit:
            board.Board(dev).release()
        dev.close()
        print("stopped — strip and board lights back on the chip's own cycle", flush=True)
    except OSError:
        print("stopped — device unreachable; power cycle restores factory",
              flush=True)
