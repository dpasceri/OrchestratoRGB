"""The deck's Time Warp page on the fans (orchestratorgb/engine/fanhold.py): the hold alone, frame by
frame as engine.run() hands it each frame: a picked colour fades in with nothing asked,
then stands still and is asked; a new place of the left dial (warp_page.TURNS) reaches the
fans no sooner than timewarp.MIN_STATE_S after their last change, the newest winning; Off
is never held back, and lets the fans go at once. The helpers below (a HubModel behind
timewarp.Link, scenes, run_engine: engine.run() on a virtual clock with every device and
the hub's door faked) are for tests that send the hold through the engine."""
from collections import namedtuple
import contextlib
import io
import math
import types
import unittest
from unittest.mock import Mock, patch

from orchestratorgb.themes import anims
from orchestratorgb.engine import engine, fanhold, timewarp
from orchestratorgb.themes.anims import smoothstep
from orchestratorgb.engine.engine import Frame
from orchestratorgb.engine.fanhold import FADE_IN_S, FADE_OUT_S, FROZEN, SPANS, Hold
from orchestratorgb.map.linkmap import FAN_LEDS, STRAND_LEN
from orchestratorgb.engine.state import State
from orchestratorgb.devices.deck.warp_page import TURNS

FPS = 95
ALL = frozenset(FAN_LEDS)
RELEASE_S = timewarp.RELEASE_S
RED, GREEN, BLUE = (255.0, 0.0, 0.0), (0.0, 255.0, 0.0), (0.0, 60.0, 255.0)
CW_SLOW, CCW_FAST = TURNS[4], TURNS[0]      # clockwise slow, counterclockwise fast
Row = namedtuple('Row', 't live shown warp held')


def scene(t, which=0.0):
    """A scene that never stands still: every LED its own colour, all moving every frame."""
    return [(120.0 + 100.0 * math.sin(3.1 * t + 0.37 * i + 2.0 * which),
             60.0 + 50.0 * math.sin(1.7 * t + 0.11 * i - which),
             40.0 + 30.0 * math.cos(2.3 * t + 0.05 * i + 3.0 * which)) for i in range(STRAND_LEN)]


def mix(a, b, x):
    """a toward b by x, as the hold mixes (fanhold._part)."""
    y = 1.0 - x
    return (a[0] * y + b[0] * x, a[1] * y + b[1] * x, a[2] * y + b[2] * x)


def drive(frames, choices=None, fans=None, switch=None, asks=None, turns=None):
    """[Row] for frames 0 .. frames-1 at FPS, as engine.run() hands them to one
    Hold: the scene paints, then the hold. choices: {frame: the owner's choice
    from that frame on} (None before the first); fans: {frame: the fans in
    scene mode from then on} (all before); switch: (first, last) frames a theme
    switch fades, the next scene mixed in over it and alone after it; asks:
    the scene's own Time Warp, put in frame.warp every frame; turns: {frame:
    the left dial's setting from then on} (standing still before)."""
    choices, fans, turns = choices or {}, fans or {}, turns or {}
    hold, frame, rows = Hold(), Frame(), []
    choice, own, setting = None, ALL, FROZEN
    for n in range(frames):
        t = 10.0 + n / FPS
        choice, own, setting = choices.get(n, choice), fans.get(n, own), turns.get(n, setting)
        switching = switch is not None and switch[0] <= n <= switch[1]
        which = 0.0 if switch is None or n < switch[0] else 1.0 if n > switch[1] else (
            (n - switch[0] + 1) / (switch[1] - switch[0] + 2))
        frame.clear()
        frame.buf[:] = [mix(a, b, which) for a, b in zip(scene(t), scene(t, 1.0))] if 0 < which < 1 else (
            scene(t, which))
        frame.warp.update(asks or {})
        live = frame.buf[:]
        held = hold.apply(frame, choice, t, own, switching, setting)
        rows.append(Row(t, live, frame.buf[:], dict(frame.warp), held))
    return rows, hold


def part(buf, ch):
    a, b = SPANS[ch]
    return buf[a:b]


def first(rows, test, start=0):
    return next(n for n in range(start, len(rows)) if test(rows[n]))


def changes(asks, start=0):
    """[(frame, setting)] of what the held fans are asked, frame by frame (each
    frame's {fan: setting}): the setting on `start`, then each frame it changes
    on, None while nothing is asked. Every fan asked is asked the same."""
    out = []
    for n in range(start, len(asks)):
        settings = set(asks[n].values())
        assert len(settings) <= 1, (n, asks[n])
        setting = settings.pop() if settings else None
        if not out or out[-1][1] != setting:
            out.append((n, setting))
    return out


class HoldTests(unittest.TestCase):
    def asked(self, row, fans=ALL):
        self.assertEqual(row.warp, {ch: FROZEN for ch in fans})
        self.assertEqual(set(row.held), set(fans))

    def not_asked(self, row):
        self.assertEqual(row.warp, {})
        self.assertEqual(row.held, ())

    def same(self, got, want, msg=None):
        self.assertEqual(len(got), len(want), msg)
        for a, b in zip(got, want):
            for x, y in zip(a, b):
                self.assertAlmostEqual(x, y, places=9, msg=msg)

    def test_a_colour_fades_in_with_nothing_asked_then_stands_still_and_is_asked(self):
        rows, _ = drive(220, {40: ('color', RED)})
        t0 = rows[40].t
        still = first(rows, lambda r: r.held)
        self.assertGreaterEqual(rows[still].t - t0, FADE_IN_S - 1e-9)       # the first frame it has faded
        self.assertLess(rows[still - 1].t - t0, FADE_IN_S)
        self.assertEqual(still - 40, math.ceil(FADE_IN_S * FPS))
        for n, row in enumerate(rows):
            if n < 40:
                self.assertEqual(row.shown, row.live)
                self.not_asked(row)
            elif n < still:                                 # smoothstep from the moving theme, nothing asked
                self.not_asked(row)
                x = smoothstep((row.t - t0) / FADE_IN_S)
                self.same(row.shown, [mix(c, RED, x) for c in row.live], n)
            else:
                self.assertEqual(row.shown, [RED] * STRAND_LEN)
                self.asked(row)

    def assert_lets_go(self, rows, off, still):
        """From frame `off` nothing is asked; the fans keep `still` exactly until
        RELEASE_S after it, then fade back to the moving scene over FADE_OUT_S
        by smoothstep and are the scene alone after. Returns the frame the fade began."""
        t_off = rows[off].t
        moving = first(rows, lambda r: r.shown != still, off)
        fade = moving - 1                                   # its first frame is still the still picture
        self.assertGreaterEqual(rows[fade].t - t_off, RELEASE_S - 1e-9)
        self.assertLess(rows[fade - 1].t - t_off, RELEASE_S)
        t1 = rows[fade].t
        for n, row in enumerate(rows[off:], off):
            self.not_asked(row)
            if n <= fade:
                self.assertEqual(row.shown, still)
            elif row.t - t1 < FADE_OUT_S:
                x = smoothstep((row.t - t1) / FADE_OUT_S)
                self.same(row.shown, [mix(a, b, x) for a, b in zip(still, row.live)], n)
            else:
                self.assertEqual(row.shown, row.live)
        return fade

    def test_off_lets_go_at_once_rests_then_fades_back_to_the_moving_theme(self):
        rows, hold = drive(400, {10: ('color', GREEN), 150: None})
        self.assert_lets_go(rows, 150, [GREEN] * STRAND_LEN)
        self.assertIsNone(hold.look)                        # done: nothing more to do
        rows, hold = drive(400, {10: ('theme', 1), 150: None})
        self.assert_lets_go(rows, 150, rows[10].live)
        self.assertIsNone(hold.look)

    # -- the dial's places, MIN_STATE_S apart ---------------------------------
    def test_a_quick_turn_is_one_change_at_once_and_the_newest_place_min_state_s_later(self):
        """The dial turned across three places in a quarter of a second, long after
        the fans stood still: the first place is asked at once, the newest one on the
        first frame MIN_STATE_S after it, and the one in between never. A place a
        while later goes at once again, and Off a tenth of a second after it is never
        held back."""
        quick, off = 200, 410
        turns = {quick: TURNS[4], quick + 12: TURNS[5], quick + 24: TURNS[6], quick + 200: TURNS[2]}
        for choice in (('color', RED), ('theme', 1)):
            rows, _ = drive(off + 100, {20: choice, off: None}, turns=turns)
            on = first(rows, lambda r: r.held)
            newest = first(rows, lambda r: r.t - rows[quick].t >= timewarp.MIN_STATE_S, quick)
            self.assertEqual(changes([r.warp for r in rows], on),
                             [(on, FROZEN), (quick, TURNS[4]), (newest, TURNS[6]), (quick + 200, TURNS[2]),
                              (off, None)], choice)
            self.assertLess(rows[newest - 1].t - rows[quick].t, timewarp.MIN_STATE_S)


class HubModel:
    """The hub behind timewarp.Link, as the engine learns of it: one request at
    a time, the newest wish going next, each answered timewarp.hold_ms(fans in
    it) after it went (seconds(n) to change that), and what the hub holds known
    only from an answer (Link.sent, so Link.holding). lets_go=False: a door that
    refuses every request that lets a fan go. applying: (from, to) of each
    request, while the hub holds every fan's colours (the door's strobingSet
    keeps the device to itself)."""

    def __init__(self, seconds=lambda n: timewarp.hold_ms(n) / 1000.0, lets_go=True):
        self.seconds, self.lets_go = seconds, lets_go
        self.sent, self.wanted, self.going, self.until, self.applying = {}, {}, None, None, []
        self.not_before = float('-inf')

    def at(self, t):
        if self.going is not None and t >= self.until:
            if self.lets_go or all(self.going.values()):
                self.sent.update(self.going)
            else:                               # refused: Link asks again RETRY_S later
                self.not_before = t + timewarp.RETRY_S
            self.going = None
        if self.going is None and t >= self.not_before:
            due = {ch: self.wanted.get(ch) for ch in FAN_LEDS if self.wanted.get(ch) != self.sent.get(ch)}
            if due:
                self.going, self.until = due, t + self.seconds(len(due))
                self.applying.append((t, self.until))

    def show(self, warp, t):
        self.wanted = dict(warp)
        self.at(t)

    def holding(self, fans):
        return [ch for ch in fans if self.sent.get(ch)]

    def held(self):
        return {ch for ch, setting in self.sent.items() if setting}


Sent = namedtuple('Sent', 't out plain asked made hub busy')


class Moving:
    """A scene for engine.run(): its fans never stand still; the desk lights get the washes."""
    WHICH = 0.0

    def render(self, frame, t, dt):
        frame.buf[:] = scene(t, self.WHICH)


class Other(Moving):
    WHICH = 1.0


class Dim(Moving):
    """Moving, at a fifth: every fan's brightest LED under 45 of 255, so a
    picture of it held at full brightness gets the whole make-up (timewarp.GAIN)."""
    def render(self, frame, t, dt):
        frame.buf[:] = dim(t)


def dim(t):
    return [(r * 0.2, g * 0.2, b * 0.2) for r, g, b in scene(t)]


class FakeLink:
    """timewarp.Link without the door: what run() showed it, frame by frame,
    and a HubModel behind it on run()'s own clock (FakeLink.clock)."""
    made = []
    clock = None
    hub_model = HubModel

    def __init__(self, *args, **kwargs):
        self.shown, self.hub = [], FakeLink.hub_model()
        FakeLink.made.append(self)

    def start(self):
        pass

    def show(self, warp, connection):
        self.shown.append(dict(warp))
        self.hub.show(warp, FakeLink.clock())

    def holding(self, fans):
        self.hub.at(FakeLink.clock())
        return self.hub.holding(fans)

    def close(self):
        pass


def run_engine(seconds, actions=(), hold=True, hub=HubModel, scene='test-a', watch=None):
    """engine.run() on a virtual clock at 95 fps with every device faked, the
    hub's door too (FakeLink, with hub() behind it), and Controls' shortcuts,
    monitor and screen saver mocked: actions [(s, act(ctl, state))] run on the
    first frame at or after s (Controls reads the same clock, so a press's time
    is that frame's). Returns (sent, link, ctl): sent[device] = [(s, payload)]."""
    from orchestratorgb.devices.deck import controls
    clock, sent, made, todo = [1000.0], {}, [], sorted(actions, key=lambda a: a[0])

    class Device:
        def __init__(self, name, opener=None):
            self.name, self.opening, self.reason = name, None, None
            self.client, self.connections = object(), 1

        def poll(self, now, wanted=True):
            return True

        def submit(self, payload):
            if self.name == 'deck':
                payload = payload[0]
            sent.setdefault(self.name, []).append((clock[0] - 1000.0, payload))
        send = submit

        def submit_lcd(self, payload):
            pass

        def submit_rings(self, payload):
            sent.setdefault('rings', []).append((clock[0] - 1000.0, payload))

        def healthy(self):
            return True

        def close(self, restore):
            pass

    class Stop:
        def is_set(self):
            return clock[0] - 1000.0 >= seconds

        def wait(self, delay):
            clock[0] += delay
            return False

    def published(n, now, payloads):
        if watch is not None:                   # what the engine says it plays, as that frame left it
            watch(now, telemetry.playing)
        while todo and now - 1000.0 >= todo[0][0]:
            todo.pop(0)[1](made[0], state)

    real = controls.Controls

    def mocked(state, telemetry):
        ctl = real(state, telemetry)
        ctl.shortcuts, ctl.monitor, ctl.screensaver = Mock(), Mock(on=False), Mock(on=False)
        made.append(ctl)
        return ctl
    state = State(None)
    telemetry = Mock()
    telemetry.publish_frame.side_effect = published
    fake_time = types.SimpleNamespace(monotonic=lambda: clock[0], perf_counter=lambda: clock[0],
                                      time=lambda: clock[0], sleep=lambda s: None)
    FakeLink.made.clear()
    FakeLink.clock, FakeLink.hub_model = (lambda: clock[0] - 1000.0), hub
    with ExitStack() as stack:
        for patcher in (patch.dict(anims.SCENES, {'test-a': Moving, 'test-b': Other, 'test-dim': Dim}),
                        patch.object(engine, 'time', fake_time), patch.object(engine, 'Peripheral', Device),
                        patch.object(controls, 'time', fake_time),
                        patch.object(engine, 'Hub', lambda: Device('fans')),
                        patch.object(engine.deck_icons, 'IconBank', lambda: None),
                        patch.object(engine.timewarp, 'Link', FakeLink),
                        patch.object(engine.controlsmod, 'Controls', mocked),
                        contextlib.redirect_stdout(io.StringIO())):
            stack.enter_context(patcher)
        if not hold:
            stack.enter_context(patch.object(fanhold.Hold, 'apply', lambda self, *args: ()))
        state.controls({'scene': scene})
        engine.run(state, telemetry, Stop(), fps=95)
    return sent, FakeLink.made[0], made[0]


ExitStack = contextlib.ExitStack


def fan_lights(payload):
    return [tuple(payload[i:i + 3]) for i in range(0, len(payload), 3)]


if __name__ == '__main__':
    unittest.main()
