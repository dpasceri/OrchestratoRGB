"""Time Warp's limits (orchestratorgb/engine/timewarp.py), held against a scene's own frames.

Feed it every frame a scene draws, in order, as engine.run() would have it:

    check = warp_check.Check()
    for t, frame in run(scene, 180, 95):
        check.feed(t, frame)
    told = check.done()

feed() raises AssertionError at the first frame that breaks a limit, naming the
fan, the time and the amount. The limits:

- frame.warp holds only fans, each with a timewarp.valid() setting;
- still light: while a fan is in Time Warp, and timewarp.RELEASE_S after it is let
  go, every LED of it keeps exactly the color it had on the frame the scene asked
  (colors as the engine sends them at full brightness);
- a fan keeps what it has, off included, for MIN_STATE_S at least;
- the hub's holds (timewarp.hold_ms of the fans changed in one frame) add up to
  BUDGET_MS at most over any BUDGET_WINDOW_S.

done() returns what the scene did, for a test to ask more of:
    'seconds'   the time fed
    'changes'   [(t, fan, setting before, setting after)], None for off
    'share'     {fan: the share of the time it was in Time Warp}
    'drift'     the most any LED of a fan in Time Warp moved (0 in a run that passed)
    'budget'    the most the holds of a window added up to, in ms
"""
from collections import deque

from orchestratorgb.engine import timewarp
from orchestratorgb.engine.engine import clamp_colors
from orchestratorgb.map.linkmap import FAN_LEDS

STILL = 1e-6         # two colors this close are the same color


class Check:
    def __init__(self):
        self.state = {ch: None for ch in FAN_LEDS}
        self.since = {ch: None for ch in FAN_LEDS}              # None: as the run began
        self.steady_until = {ch: float('-inf') for ch in FAN_LEDS}
        self.held = {ch: None for ch in FAN_LEDS}               # the colors a fan must keep, and since when
        self.holds = deque()                                    # (t, ms)
        self.changes = []
        self.time_in = {ch: 0.0 for ch in FAN_LEDS}
        self.first = self.prev_t = None
        self.drift = self.budget = 0.0

    def feed(self, t, frame):
        if self.first is None:
            self.first = t
        dt = 0.0 if self.prev_t is None else t - self.prev_t
        assert dt >= 0.0, f"frames out of order at t={t:.3f}"
        self.prev_t = t
        warp = dict(frame.warp)
        for ch, setting in warp.items():
            assert ch in FAN_LEDS, f"t={t:.3f}: frame.warp names {ch!r}, which is not a fan"
            assert timewarp.valid(setting), f"t={t:.3f}: fan {ch} is given {setting!r}; see timewarp.valid"
        changed = 0
        for ch in FAN_LEDS:
            new, old = warp.get(ch), self.state[ch]
            if new == old:
                continue
            kept = None if self.since[ch] is None else t - self.since[ch]
            assert kept is None or kept >= timewarp.MIN_STATE_S - 1e-6, (
                f"t={t:.3f}: fan {ch} goes from {old} to {new} after {kept:.2f} s; "
                f"a fan keeps what it has for {timewarp.MIN_STATE_S} s at least")
            if new is None:
                self.steady_until[ch] = t + timewarp.RELEASE_S
            self.changes.append((t, ch, old, new))
            self.state[ch], self.since[ch] = new, t
            changed += 1
        if changed:
            self.holds.append((t, timewarp.hold_ms(changed)))
            while self.holds[0][0] <= t - timewarp.BUDGET_WINDOW_S:
                self.holds.popleft()
            spent = sum(ms for _, ms in self.holds)
            self.budget = max(self.budget, spent)
            assert spent <= timewarp.BUDGET_MS + 1e-6, (
                f"t={t:.3f}: changing {changed} fan(s) brings the hub's holds to {spent:.0f} ms in "
                f"{timewarp.BUDGET_WINDOW_S:g} s; the limit is {timewarp.BUDGET_MS:g} ms")
        for ch, leds in FAN_LEDS.items():
            if self.state[ch] is None and t >= self.steady_until[ch]:
                self.held[ch] = None
                continue
            self.time_in[ch] += dt if self.state[ch] is not None else 0.0
            colors = [c for rgb in clamp_colors([frame.buf[led.i] for led in leds], 1) for c in rgb]
            if self.held[ch] is None:
                self.held[ch] = (t, colors)
                continue
            since, kept = self.held[ch]
            worst, at = max((abs(c - k), i) for i, (c, k) in enumerate(zip(colors, kept)))
            self.drift = max(self.drift, worst)
            assert worst <= STILL, (
                f"t={t:.3f}: fan {ch} ({self.state[ch] or 'just let go'}) LED {at // 3} moved by {worst:.2f} "
                f"since t={since:.3f}; a fan in Time Warp keeps exactly the colors it had when the scene "
                f"asked, and for {timewarp.RELEASE_S} s after it is let go")

    def done(self):
        seconds = 0.0 if self.first is None else self.prev_t - self.first
        return {'seconds': seconds, 'changes': self.changes,
                'share': {ch: (spent / seconds if seconds else 0.0) for ch, spent in self.time_in.items()},
                'drift': self.drift, 'budget': self.budget}
