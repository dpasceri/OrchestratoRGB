"""Ember on the cooler's round screen: which picture it shows at each moment of the show.

The idea. The cooler is the fire's heart, and the heart keeps the fire's sparks. On its
screen thousands of embers fly as one flock, a murmuration, over the glow of the coals.
The flock flies faster on every breath of the bellows, as the fans brighten. A few seconds
before every roar it draws itself in, into one white-hot knot in the middle, and at the
instant the roar reaches the cooler the knot bursts: the embers fly out past the rim, hang,
and gather into the flock again. When ember is chosen, the screen opens on that knot and
the fire catches with its burst.

The pictures (orchestratorgb/themes/ember/cooler_pictures/NNN.jpg, drawn by tools/cooler_screen_ember.py,
which takes this table from here, so the two cannot disagree):

- frames 0 to LOOP - 1: the flock, a loop. Frame k is the flock k / RATE seconds into it,
  and frame 0 follows frame LOOP - 1 without a seam.
- frames LOOP to LOOP + CLIP - 1: the roar. Clip frame j (frame LOOP + j) is the flock
  (j + 1) / RATE seconds after loop frame HUB: it is drawn into the knot, the knot bursts
  at clip frame RELEASE (the knot at the very instant), and by the clip's last frame the
  embers are back in the flock as it is one frame before loop frame HUB, which follows.

When which picture shows (screen_frame), by the timetable rule (docs/MULTI_MACHINE.md): a
pure function of the show time and of when ember was chosen, the same on every machine. A
roar's moment comes from field.roar_start, as the lights' does (the cooler's own hearth:
SIDE), so the knot bursts as the roar reaches the cooler. Between two performances the
flock's own clock runs faster with each breath of the bellows (push) and is eased, a
little at a time over the whole stretch, so that it reaches frame HUB just as the next
performance must begin.

Every roar is performed. The catch (the burst as ember is chosen) is performed only when
the stretch of flock after it is long enough to be eased gently into the next roar; when a
roar comes too soon after, the screen cuts to ember on the flock instead and keeps the
burst for that roar. Before the screen cuts to ember (CUT after it was chosen) the time it
was chosen is not looked at: a theme chosen again while ember already shows (ember, another
theme, ember, quicker than that other one could show) never jumps the picture before the cut.
"""
import functools
import math

from ...link import follow
from . import field
from .field import BELLOWS, CATCH_S, ROAR_SLOT

# The cooler is on a mapped PC, and a mapped PC is the second hearth (look.Look paints it as
# side SIDE of field.py): the screen goes by that hearth's own bellows and its own roars.
SIDE = 1
BREATH_GAIN = 0.417         # how a thing that goes faster with each breath follows field.breath


def push(t):
    """How far ahead of the show's own pace (or, below 0, behind it) a thing that goes faster
    with each breath of the cooler's hearth has got: BREATH_GAIN times the integral of
    field.breath(t, SIDE), in closed form, so it needs no memory and stays within a second
    of the show for ever. Not field.drive, which also gains with the square of the breath:
    on a screen of 20 pictures a second that swing makes the flock judder (PACE)."""
    a, b, k, u, v = BELLOWS[SIDE]
    return -BREATH_GAIN * (k * a / math.tau * math.cos(math.tau * t / a + u)
                           + (1.0 - k) * b / math.tau * math.cos(math.tau * t / b + v))


def roar_start(n):
    """field.roar_start for the cooler's hearth: when its roar number n begins, in show time."""
    return field.roar_start(n, SIDE)

# -- the table: what the pictures are ----------------------------------------------------------
RATE = 20               # frames a second (loop.json says it to the player)
LOOP = 290              # frames of the flock's loop: 0 .. LOOP - 1
CLIP = 160              # frames of the roar: LOOP .. LOOP + CLIP - 1
HUB = 156               # the loop frame a roar begins after and ends before: the flock gathered into one band across the middle
WIND = 2.4              # s: the flock draws itself into the knot this long before the burst
RELEASE = round(WIND * RATE) - 1    # the clip frame that is the knot at the instant it bursts
COUNT = LOOP + CLIP
LOOP_S = LOOP / RATE    # s: the loop, in the flock's own time
CLIP_S = CLIP / RATE    # s: the roar on the screen

# -- the moments ---------------------------------------------------------------------------------
# s after a roar begins (roar_start) that it reaches the cooler, on the map the pictures are
# timed by: the cooler's own delay in look.Look over that map (fire.Hearth: 415 mm from the
# middle of the lowest front intake to the cooler's, at field.CASE_SPEED, 1.2 m/s). The cap
# ring and the pump ring begin to flare at this instant. The same with a room table and
# without one: it is a distance inside the one case.
DELAY = 0.3457
# s after ember is chosen that the screen cuts to ember's picture: the lights half turned
CUT = follow.ROLL + follow.FADE / 2
# s after ember is chosen that the fire catches at the cooler (field.catch_at)
CATCH = CATCH_S + DELAY
# how the breath drives the flock: its clock runs by push, LAG s late as the cooler's ring
# holds the breath (fire.Hearth: the heart's lag on that map, the same 415 mm at
# field.BED_SPEED): it runs 1 + PACE * BREATH_GAIN * field.breath seconds a second, from 0.73
# of the show's pace between two pushes of the bellows to 1.27 at the height of one (a wider
# swing makes the screen hold one picture for two ticks, or skip one, too often: the flock
# judders)
PACE = 0.64
LAG = 1.1667
# the most the easing toward the next performance may add to or take from the flock's pace, at
# its height (a third of the stretch's middle): past it the flock would crawl or race, so a
# catch that would need more is not performed
EASE = 0.3


def _clock(t):
    """The flock's own clock at show time t, in seconds: the show time, run faster on each
    breath of the bellows and slower between them (on the whole, a second a second)."""
    return t + PACE * push(t - LAG)


def roar_clip(n):
    """(begins, ends): the show times roar number n is performed between on the screen."""
    burst = roar_start(n) + DELAY
    return burst - WIND, burst - WIND + CLIP_S


def catch_clip(chosen):
    """(begins, ends) of the catch: the roar's clip, bursting as the fire catches. The screen
    shows it only from `chosen + CUT`, a little before the burst: the knot almost tight."""
    burst = chosen + CATCH
    return burst - WIND, burst - WIND + CLIP_S


def _roars(t):
    """The roars performed around show time t: [(begins, ends)], in order."""
    n = math.floor(t / ROAR_SLOT)
    return [roar_clip(k) for k in range(n - 3, n + 3)]


def _short(before, after):
    """s of the flock's own time the stretch from `before` to `after` must gain (or, below 0,
    lose) for loop frame HUB to show again just as it ends: the least way round."""
    short = (-(_clock(after) - _clock(before))) % LOOP_S
    return short - LOOP_S if short >= 0.5 * LOOP_S else short


@functools.lru_cache(maxsize=64)
def catch_kept(chosen):
    """Whether the catch of ember chosen at show time `chosen` is performed: no roar is being
    performed as the screen cuts to ember, none overlaps the catch, and the stretch to the
    next one can be eased gently (EASE). A pure function of `chosen` (kept, so it is not
    worked out again on every frame)."""
    cut = chosen + CUT
    begins, ends = catch_clip(chosen)
    roars = _roars(cut)
    if any(b <= cut < e or (b < ends and e > begins) for b, e in roars):
        return False
    after = min(b for b, e in roars if b >= ends)
    return 1.5 * abs(_short(ends, after)) <= EASE * (after - ends)


def performed(t, chosen):
    """The clips the screen performs around show time t (a tick's start): [(begins, ends)],
    in order. Every roar; and the catch, when it is kept, from the tick the screen cuts to
    ember in (the tick that holds CUT after `chosen`: so the cut is a tick's change, never
    a second change within one tick)."""
    roars = _roars(t)
    if chosen is None or t <= chosen + CUT - 1.0 / RATE or not catch_kept(chosen):
        return roars
    return sorted(roars + [catch_clip(chosen)])


def screen_frame(t, chosen, count, rate):
    """The number, 0 to count - 1, of the picture the screen shows at show time t."""
    if count != COUNT or rate != RATE:              # not the pictures this table is for
        return int(t * rate) % count
    if not math.isfinite(t):
        raise ValueError('the show time is not a number')
    if chosen is not None and not math.isfinite(chosen):
        chosen = None
    q = math.floor(t * RATE) / RATE                 # the answer changes at most RATE times a second
    before = after = None
    for begins, ends in performed(q, chosen):
        if begins <= q < ends:
            return LOOP + min(CLIP - 1, max(0, math.floor((q - begins) * RATE)))
        if ends <= q:
            before = ends
        elif after is None:
            after = begins
    # the loop: on from frame HUB where the last performance ended, eased so that frame HUB
    # shows again just as the next one begins
    if before is None:
        return math.floor(_clock(q) * RATE) % LOOP
    run = _clock(q) - _clock(before)
    if after is not None:
        p = (q - before) / (after - before)
        run += _short(before, after) * p * p * (3.0 - 2.0 * p)
    return (HUB + math.floor(run * RATE + 0.5)) % LOOP
