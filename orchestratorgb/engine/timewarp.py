"""Time Warp: the fans' own frozen-blade look, as one more thing a scene paints.

A fan in Time Warp flashes its own LEDs in step with its own blades, so the
blades look frozen, or slowly turning either way. The fan does it; the app only
says which fans, and how. A scene says so every frame, like a color:

    frame.warp[18] = timewarp.frozen()
    frame.warp[13] = timewarp.turning(clockwise=False, speed=timewarp.FAST)

A fan the scene leaves out of frame.warp is not in Time Warp. The engine
shows Link, below, what each frame asks; whoever holds the hub (the keeper,
keeper.Keeper.play) sets each change on it behind the frame that asked it,
and nothing while nothing changes.

What was seen by eye on real fans, at about 1,000 RPM:

- frozen: the blades stand still (side QX fans, and an LX fan seen through the
  glass; from the front of the case the LX looked as if it still moved);
- turning, mode CLOCKWISE at SLOW: slowly turning; mode COUNTER at FAST:
  turning medium or fast counter clockwise (cold row, seen face on);
- frozen with double blades: wispy, a ghostly look, not a crisp one;
- the light must be STILL: under ember's flicker the frozen look was rough and
  went in and out; with still light it was clean. A still pattern in the
  theme's own colors looks good: the theme stays and the colors match;
- still means not changing at all. A light that only breathed slowly (60-100 %
  over 5 s), and one whose color only drifted over 8 s, both on frozen fans,
  were a violent strobe. Every new color a fan in Time Warp is sent
  disturbs its flashing, however small the change. One sudden jump of
  brightness every 2 s left the blades calm, but flashing at the jump.

A fan in Time Warp is dimmer, because its LEDs are only on in flashes: by eye, a
frozen fan sent full brightness matched a normal fan beside it at 22 %, and with
the make-up below at that figure the frozen fan was still a little darker (so
DIM is 0.2). The engine makes up for it: while the hub holds a fan
in Time Warp it sends that whole fan up to GAIN times the numbers, as far as
0-255 allows (engine.warp_boost). "While the hub holds" is as the hub last
answered (Link.holding): from the answer to the request that takes the fan to
the answer to the one that lets it go, so the numbers stand still through the
let-go while the hub may still hold it; RELEASE_S after the let-go the make-up
ends anyway. So a scene paints the colors it wants seen,
and a frozen fan shows them as bright as asked up to DIM of full output; a
brighter fan sits at that ceiling while frozen, its pattern and hues kept.

Nothing on the PC's side makes the flashes longer or stronger. Frozen fans
compared by eye: nearly twice the fan speed maybe a little brighter, double
blades the same, speed SLOW against FAST about the same. And the hub's firmware
(4.1.656) passes a fan three numbers only, mode, speed and blades, refusing any
other value. Scenes are not dimmed to hide the drop: do not compensate by making
them darker.

What it costs (measured on real fans): the hub takes about HOLD_BASE_MS +
HOLD_FAN_MS for every fan in the request to apply a change, and no fan gets a
new color for that long (hold_ms). One fan is about 45 ms, three about 90, all
twelve about 270. The fans' once-a-second sensor read already holds the lights
about 38 ms, which nobody sees. Fans that are not in a request keep what they
had, so the engine only ever sends the fans that changed.

Corsair says the look stops above about 2,000 RPM (not tested here): the fan
then just shows its light, blades blurred. And a hub may refuse a request. So a
scene's light has to look right without the freeze too.

The limits below are what tests/warp_check.py holds every scene to.
"""
import threading

from ..map.linkmap import FAN_LEDS

RETRY_S = 5.0            # the hub refused a request: the same is asked again this much later

OFF, FROZEN, CLOCKWISE, COUNTER = 0, 1, 2, 3    # mode (Corsair's StrobingMode)
SLOW, MEDIUM, FAST = 0, 1, 2                    # how fast the blades seem to turn

# -- still light ------------------------------------------------------------------
# While a fan is in Time Warp, and RELEASE_S after the scene lets it go (the hub
# may still be applying the change), every LED of it keeps exactly the color it
# had on the frame the scene asked: the same numbers, frame after frame.
RELEASE_S = 0.4

# -- brightness -------------------------------------------------------------------
DIM = 0.2                # a fan in Time Warp looks this bright next to a normal one (by eye)
GAIN = 1 / DIM           # so the engine sends it this much more, where there is room

# -- how often ---------------------------------------------------------------------
# A scene is held to both (tests/warp_check.py). The deck's Time Warp page keeps
# MIN_STATE_S for the left dial's places (fanhold.Hold asks the newest place no
# sooner than MIN_STATE_S after the fans' last change) but never holds Off back,
# since Off ends the hold, and the budget is not the page's: going on, one place and
# Off are already three requests for all twelve fans (about 830 ms), and a hand on
# the dial can make one every MIN_STATE_S. The budget keeps a scene's holds rare,
# for no fan gets a new colour while the hub applies a request and a scene's other
# fans are moving; the page holds every fan the theme lights still, so its holds
# show on none of them. What waits for one is the hub's other work (a fan lit
# another way through the API, the once-a-second sensor read, a change of fan
# speed), one hold at most. docs/TIMEWARP.md, "The left dial while Time Warp is on".
MIN_STATE_S = 0.8        # a fan keeps what it has (off counts) at least this long
HOLD_BASE_MS = 25.0      # one request to the hub holds every fan's light this long,
HOLD_FAN_MS = 21.0       # plus this for each fan in it
BUDGET_MS = 600.0        # the holds of any BUDGET_WINDOW_S add up to this at most
BUDGET_WINDOW_S = 10.0


def frozen(double=False):
    """Blades standing still; double: twice the blades, a wispy look."""
    return (FROZEN, MEDIUM, bool(double))


def turning(clockwise=True, speed=SLOW):
    """Blades that seem to turn slowly one way or the other."""
    return (CLOCKWISE if clockwise else COUNTER, speed, False)


def hold_ms(fans):
    """How long the hub holds every fan's light to apply a change to `fans` fans."""
    return HOLD_BASE_MS + HOLD_FAN_MS * fans if fans else 0.0


def valid(setting):
    """True for what frame.warp may hold for a fan: (mode, speed, double), double
    only on a frozen fan."""
    try:
        mode, speed, double = setting
    except (TypeError, ValueError):
        return False
    # whole numbers and a plain yes or no, exactly: True == 1 and 1.0 == 1 in Python, and
    # what reaches a fan is held to the few values a fan has
    return (type(mode) is int and type(speed) is int and type(double) is bool
            and mode in (FROZEN, CLOCKWISE, COUNTER) and speed in (SLOW, MEDIUM, FAST)
            and (mode == FROZEN or not double))


class Link:
    """The scenes' Time Warp on its way to the hub.

    The engine shows it what the frame asks every frame (show) and asks it which
    fans the hub holds (holding). It sends nothing itself: one program writes to
    a hub, on one thread, and that is whoever holds it (keeper.Keeper.play).
    Behind each frame the hub has taken, the holder asks what is due for the
    Time Warp that frame was asked with (due), sets it on the hub, and says how
    the hub answered (answered). Only the fans whose setting changed are named,
    and the newest wish wins: what a frame that was never sent asked is never
    set. What the hub holds is not known when the app starts or after the hub
    came back, so the first request then names every fan, off included (the one
    long hold), unless the holder saw to it as it took the hub (known). While
    there is no hub nothing is due; after a refusal the same is due again
    RETRY_S later, and it is said once."""

    def __init__(self, fans=tuple(sorted(FAN_LEDS))):
        self.fans = fans
        self.lock = threading.Lock()
        self.wanted = {}            # fan -> setting, as the engine last showed it (replaced whole, never edited)
        self.connection = None      # the hub connection that is for (None: no hub)
        self.sent = None            # fan -> setting the hub holds; None: not known
        self.sent_for = None        # the hub connection `sent` belongs to
        self.not_before = 0.0       # nothing is due before this (after a refusal)
        self.reason = None          # why the last request failed, or None
        self.requests = 0

    def show(self, warp, connection):
        """What the frame asks: {fan: setting}; connection: the hub's count of
        the times it was taken (stage.Stage.connections), or None while there
        is no hub."""
        if warp != self.wanted or connection != self.connection:
            with self.lock:
                self.wanted = {ch: s for ch, s in warp.items() if ch in self.fans and valid(s)}
                self.connection = connection

    def holding(self, fans):
        """The fans of `fans` the hub holds in Time Warp as far as it last
        answered. A fan just asked for is not in it until the hub has answered the
        request that takes it; a fan let go stays in it until the hub has answered
        the request that lets it go (and, while that fails, until the caller stops
        asking about it). engine.run asks about warp_held, the fans asked and those
        let go less than RELEASE_S ago, for the make-up (engine.warp_boost)."""
        sent = self.sent
        if not fans or not sent or self.sent_for != self.connection:
            return ()
        return [ch for ch in fans if sent.get(ch)]

    def known(self, connection):
        """The hub of this connection holds no fan in Time Warp: its holder took
        every one out as it took the hub, and the hub answered."""
        with self.lock:
            self.sent, self.sent_for = {}, connection

    def due(self, wanted, connection, now):
        """The fans to set now, for the Time Warp a frame was asked with (`wanted`,
        as show() kept it) on the hub of `connection`: [(fan, setting or None for
        out)], empty when nothing is. Every fan while what the hub holds is not
        known; nothing before a refused request may be asked again."""
        with self.lock:
            if now < self.not_before:
                return []
            if self.sent is None or self.sent_for != connection:
                return [(ch, wanted.get(ch)) for ch in self.fans]
            return [(ch, wanted.get(ch)) for ch in self.fans if wanted.get(ch) != self.sent.get(ch)]

    def answered(self, due, connection, problem, now):
        """How the hub answered the request for `due` (due()'s): `problem` None
        when it took it, else why not in a few words."""
        with self.lock:
            self.requests += 1
            if problem is None:
                if self.sent is not None and self.sent_for == connection:
                    self.sent.update(due)
                elif {ch for ch, _ in due} >= set(self.fans):
                    self.sent, self.sent_for = dict(due), connection
                # else: what the hub holds was not known, and a request that named some fans says nothing of the others
                again, self.reason = self.reason is not None, None
            else:
                again, said = False, problem != self.reason
                self.reason, self.not_before = problem, now + RETRY_S
        if problem is None and again:
            print('time warp: the hub takes it again', flush=True)
        elif problem is not None and said:
            print(f'time warp: not set ({problem}) - asking again every {RETRY_S:g} s', flush=True)

    def close(self):
        """The engine asks for no Time Warp any more. The fans the hub holds in it
        come out as its holder lets the hub go (linkhub.Hub.hand_back)."""
        with self.lock:
            self.wanted, self.connection = {}, None
