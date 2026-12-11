"""Tornado Mode as the deck shows it: its twelve keys, its two knobs' rings and its screen.

tornado.py holds what the mode is and when each stage begins; this file only draws a
Storm at a moment, and nothing here decides anything. Three doors, each asked by the
engine while something of the mode shows (Storm.showing):

  keys(storm, now)                     the twelve keys' colours, while the show has the keys
  rings(rings, storm, now)             the two knobs' rings, changed in place
  lcd(img, storm, now, wind, scene)    the screen

`now` is the deck's stopwatch, the one the Storm's times are on (controls.Controls.clock).
Every door must be quick (the keys and rings every frame, the screen 18 times a second)
and must never raise: a show that fails must not take the deck down.

The one idea: a storm gathers on the deck under the owner's hands, and touches down.
The screen holds it as a vortex seen from above at a slant, its eye in the middle:
clouds winding in and streaks of wind circling the eye. Each frame turns the colours
of a few still pictures made once (_Fields), so the whole storm costs a few
milliseconds. Until it touches down it is storm grey; as it does it takes the theme's
colours (a fire whirl in ember, a candy one in beads, a night gale in firefly), and
from then on it turns as fast as the fans do (Wind.rpm).

  arming     TORNADO WARNING. The sky darkens and the storm begins to turn as the hold
             goes on; under the two knobs a line runs in from each, meeting in the middle
             as it is armed; the knobs' rings fill amber; an amber beacon sweeps round the
             keys, its light crossing the screen each time it passes the top, and goes out
             just before the code.
  code       LAUNCH CODE: ten cells, each filled with the number of the key pressed
             (keys 01-12); the cell waiting glows green and its line runs down over the
             key's six seconds. On the keys only the one green key, which breathes,
             quicker in its last two seconds; a key just pressed flashes and is gone
             within a quarter of a second. Each press is lightning in the storm, which
             turns harder with every key; the rings fill green, a tenth a key.
  countdown  CODE ACCEPTED, then 3, 2, 1, each with lightning and a shock ring; the storm
             spins up; on the keys and rings a whirl spins up with it, green to white.
  on         TOUCHDOWN: a white flash, the storm in the theme's colours, a whirl on the
             keys dying away as they go back to the deck. Then the total: every driven
             fan's speed added up, counting as they climb, how many fans, and how to end
             it; on the fans' knob a white-hot light runs round for as long as it blows.
             Holding both knobs runs the line in from both ends again, white, and fills
             both rings white.
  calm       ALL CLEAR: the storm winds down and gives the theme's screen back.
  aborted    LAUNCH ABORTED and why: the code's cells shake, red runs out across the
             keys from the key that was due, the storm collapses.

tools/tornadoview.py plays whole launches off the hardware and writes their pictures.
"""
import math
import random
import traceback
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from . import tornado
from ...themes.anims import scene_palette
from .deck import COLS, KEYS, LCD_H, LCD_W, RING_ANGLE, RING_STEPS
from .gauges import ACCENT, CENTERS, font, text_mask

BLACK = (0.0, 0.0, 0.0)
GREEN = (20.0, 255.0, 70.0)        # the code's lit key
AMBER = (255.0, 150.0, 0.0)        # TORNADO WARNING
RED = (255.0, 36.0, 18.0)          # a launch called off
WHITE = (255.0, 255.0, 255.0)
WIND = (225.0, 235.0, 255.0)       # the wind on the keys after touchdown
PRESS = (190.0, 255.0, 210.0)      # a key of the code as it is pressed
HOT = (255.0, 245.0, 230.0)        # the light that runs round the fans' knob while it blows
TAU = 2.0 * math.pi

# -- timing (seconds) --------------------------------------------------------------
KEY_IN = 0.1         # the code's lit key comes up (quickly, not at once)
PRESSED = 0.22       # a key just pressed flashes and is gone by then (under a quarter second)
HURRY = 2.0          # the lit key breathes quicker in its last this-many seconds
BEACON = 0.9         # turns a second of the beacon sweeping the keys while the knobs are held
TOUCHDOWN = 2.0      # TOUCHDOWN shows this long, then the total takes its place
PRE_FLASH = 0.2      # the countdown's last moment whitens toward touchdown's flash
LET_GO = 0.5         # a hold to end it given up too soon runs back out over this
RING_SPIN = 1.5      # turns a second of the light round a ring at its fastest (sent 30 times a second)


# -- small sums ----------------------------------------------------------------------

def _clamp(v, lo=0.0, hi=1.0):
    """v kept between lo and hi; lo when it is not a number at all."""
    if v >= hi:
        return hi
    return v if v >= lo else lo


def _ease(u):
    """0..1 -> 0..1, slow at both ends."""
    u = _clamp(u)
    return u * u * (3.0 - 2.0 * u)


def _mix(a, b, w):
    return (a[0] + (b[0] - a[0]) * w, a[1] + (b[1] - a[1]) * w, a[2] + (b[2] - a[2]) * w)


def _scale(c, k):
    return (c[0] * k, c[1] * k, c[2] * k)


def _age(storm, now):
    return _clamp(now - storm.since, 0.0, 1e7)


def _sane(storm, now):
    """The stopwatch as the doors take it: a time that is not a number at all (a clock
    gone wrong) is taken as the moment the stage began."""
    return now if isinstance(now, (int, float)) and math.isfinite(now) else storm.since


def _target(storm):
    """The code's lit key, or None (Storm.target, without trusting the code's length)."""
    if storm.stage != 'code' or not 0 <= storm.done < len(storm.code):
        return None
    return storm.code[storm.done]


def _due(storm):
    """The key of the code that was waiting when the launch was called off, or None."""
    return storm.code[storm.done] if 0 <= storm.done < len(storm.code) else None


def _pressed(storm, now):
    """The key pressed last and how long ago, or (None, None): in the code the key before
    the lit one (pressed as the lit one was lit), in the countdown the code's last."""
    if storm.stage == 'code' and 0 < storm.done <= len(storm.code):
        return storm.code[storm.done - 1], max(0.0, now - storm.key_at)
    if storm.stage == 'countdown' and storm.code:
        return storm.code[-1], _age(storm, now)
    return None, None


def _spun_up(age, start, end):
    """Turns made in `age` seconds of the countdown by something going from `start` to
    `end` turns a second over it, evenly."""
    age = _clamp(age, 0.0, tornado.COUNT_S)
    return start * age + (end - start) * age * age / (2.0 * tornado.COUNT_S)


def _pre_flash(age):
    """0..1: how far the countdown's last moment has whitened toward touchdown."""
    return _ease((age - (tornado.COUNT_S - PRE_FLASH)) / PRE_FLASH)


# -- the keys -----------------------------------------------------------------------

# where each key sits, in key widths from the middle of the 3 x 4 grid (y down)
_KX = tuple(k % COLS - (COLS - 1) / 2 for k in range(KEYS))
_KY = tuple(k // COLS - (KEYS // COLS - 1) / 2 for k in range(KEYS))
_KA = tuple(math.atan2(y, x) for x, y in zip(_KX, _KY))
_KR = tuple(math.hypot(x, y) for x, y in zip(_KX, _KY))
KEY_WHIRL = (0.6, 2.4)      # turns a second of the keys' whirl at the countdown's start and end
KEY_WIND = 2.4              # and after touchdown


def _sweep(angle, beam, lead=0.28, trail=0.9):
    """How lit a key at `angle` is by a beam pointing at `beam`, turning anticlockwise
    as seen (its angle falling): a sharp front and a glow it leaves behind."""
    d = (angle - beam) % TAU            # how far the beam has gone past it
    if d > math.pi:                     # still to come
        return math.exp(-((TAU - d) / lead) ** 2)
    return math.exp(-d / trail)


def _whirl(turns, colour, ambient, level):
    """A two-armed whirl round the middle of the keys, `turns` turned anticlockwise:
    each key lit by the nearer arm (curved a little, so the outer keys lag), over a glow
    of `ambient` on every key, all of it at `level`."""
    beam = -TAU * turns
    out = []
    for a, r in zip(_KA, _KR):
        bent = a - 0.55 * r
        lit = max(_sweep(bent, beam, 0.5, 0.7), _sweep(bent, beam + math.pi, 0.5, 0.7))
        out.append(_scale(colour, level * min(1.0, ambient + (1.0 - ambient) * lit)))
    return out


def _code_key_level(lit_for):
    """The code's lit key: up within KEY_IN, then breathing, quicker and deeper in its
    last HURRY seconds, never below 0.55 of full."""
    if lit_for < 0.0:
        return 0.0
    rise = _ease(lit_for / KEY_IN)
    slow = 0.86 + 0.14 * math.cos(TAU * 0.7 * lit_for)
    hurry = _ease((lit_for - (tornado.KEY_S - HURRY)) / 0.4)
    if hurry <= 0.0:
        return rise * slow
    fast = 0.775 + 0.225 * math.cos(TAU * 3.0 * lit_for)
    return rise * (slow + (fast - slow) * hurry)


def _flash(ago):
    """A key of the code just pressed: from its green up to a bright flash in a few
    frames, then gone by PRESSED."""
    return _mix(GREEN, PRESS, _ease(ago / 0.03)), (1.0 - ago / PRESSED) ** 2


def keys(storm, now):
    """The twelve keys (row * 3 + col), as (r, g, b) floats at full brightness."""
    now = _sane(storm, now)
    out = [BLACK] * KEYS
    stage, age = storm.stage, _age(storm, now)
    if stage == 'arming':
        # an amber beacon sweeping round the keys, stronger as the hold goes on and out
        # by the time it is armed, so that the code begins on twelve dark keys
        held = storm.armed(now)
        level = _ease(age / 0.3) * (0.45 + 0.55 * held) * (1.0 - _ease((held - 0.8) / 0.2))
        if level > 0.0:
            beam = -TAU * BEACON * age - math.pi / 2
            out = [_scale(AMBER, level * _sweep(a, beam)) for a in _KA]
    elif stage == 'code':
        key, ago = _pressed(storm, now)
        if key is not None and ago < PRESSED:       # the key just pressed: a flash, gone at once
            out[key] = _scale(*_flash(ago))
        target = _target(storm)
        if target is not None:
            out[target] = _scale(GREEN, _code_key_level(now - storm.key_at))
    elif stage == 'countdown':
        c = _clamp(age / tornado.COUNT_S)
        out = _whirl(_spun_up(age, *KEY_WHIRL), _mix(GREEN, WHITE, _ease(c)), 0.12 + 0.3 * c, _ease(age / 0.3))
        beat = age % 1.0                            # each number of the countdown: the keys flash with it
        flash = min(1.0, beat / 0.04) * math.exp(-beat / 0.12) * 0.55 if age >= 0.95 else 0.0
        white = max(flash, _pre_flash(age))
        out = [_mix(col, WHITE, white) for col in out]
        key, ago = _pressed(storm, now)
        if key is not None and ago < PRESSED:
            colour, level = _flash(ago)
            out[key] = _mix(out[key], colour, level)
    elif stage == 'on' and age < tornado.SHOW_S:
        # touchdown: every key white, the whirl going on at full tilt and dying away
        # as the keys go back to the deck
        fade = 1.0 - _ease((age - 1.2) / (tornado.SHOW_S - 1.4))
        turns = _spun_up(tornado.COUNT_S, *KEY_WHIRL) + KEY_WIND * age
        out = _whirl(turns, WIND, 0.1 * fade, fade)
        if age < 2.0:                               # touchdown's white, gone by then
            out = [_mix(col, WHITE, math.exp(-age / 0.25)) for col in out]
    elif stage == 'aborted':
        # red runs out across the keys from the key that was due, which was green
        due = _due(storm)
        fade = 1.0 - _ease((age - 1.1) / (tornado.ABORT_S - 1.1))
        for k in range(KEYS):
            far = 0.0 if due is None else math.hypot(_KX[k] - _KX[due], _KY[k] - _KY[due])
            u = age - 0.07 * far
            hit = 0.0 if u < 0 else _ease(u / 0.08) * (0.25 + 0.75 * math.exp(-u / 0.35))
            out[k] = _scale(RED, hit * fade)
            if k == due:
                out[k] = _mix(GREEN, out[k], _ease(age / 0.08))
    return out


# -- the knobs' rings ----------------------------------------------------------------

_FILL_AT = tuple(a * RING_STEPS for a in RING_ANGLE)    # each light's place in a fill clockwise from the top
_let_go_rings = {'since': None, 'share': 0.0, 'at': 0.0}


def _filled(light, share):
    """How much of ring light `light` (0-3, RING_ANGLE order) a fill of `share` (0..1,
    clockwise from the top) covers."""
    return _clamp(share * RING_STEPS - _FILL_AT[light])


def _round(light, head):
    """How lit ring light `light` is by a light going round anticlockwise whose middle
    is at `head` turns (clockwise from the top): broad, so that on four lights sent 30
    times a second it glides round instead of hopping, a little longer behind it."""
    d = (RING_ANGLE[light] - head + 0.5) % 1.0 - 0.5       # -0.5..0.5, behind it when > 0
    reach = 0.24 if d > 0 else 0.17
    return math.exp(-(d / reach) ** 2)


def _held_share(storm, now, memory):
    """The hold that ends it, 0..1: Storm.stopping, and for LET_GO after a hold given up
    it runs back out from where it stood (memory: the door's own note of it)."""
    share = storm.stopping(now)
    if share is not None:
        memory.update(since=storm.since, share=share, at=now)
        return share
    if storm.stage == 'on' and memory['since'] == storm.since and 0.0 <= now - memory['at'] < LET_GO:
        return memory['share'] * (1.0 - _ease((now - memory['at']) / LET_GO))
    return 0.0


def _ring_turns(stage, age):
    """How far the light round the rings has gone: spun up over the countdown to
    RING_SPIN, on at that while it blows, slowing to a stop in the calm."""
    up = _spun_up(age if stage == 'countdown' else tornado.COUNT_S, 0.4, RING_SPIN)
    if stage == 'on':
        return up + RING_SPIN * age
    if stage == 'calm':
        c = _clamp(age / tornado.CALM_S)
        return up + RING_SPIN * tornado.CALM_S * (c - c * c / 2)
    return up


def rings(rings, storm, now):
    """The knobs' rings (the left knob's four lights, then the right's), the theme's own
    colours already in them: the holds fill them, the code fills them green, a light
    spins round them from the countdown on, and they go back to the theme's as it ends."""
    now = _sane(storm, now)
    stage, age = storm.stage, _age(storm, now)
    own = list(rings)
    for light in range(len(rings)):
        j = light % RING_STEPS
        theme = own[light]
        if stage == 'arming':
            base = _mix(theme, _scale(theme, 0.22), _ease(age / 0.25))
            colour = _mix(base, AMBER, _filled(j, storm.armed(now)))
        elif stage == 'code':
            colour = _mix(_code_ring(j, storm, now, storm.done, storm.key_at), AMBER, 1.0 - _ease(age / 0.35))
        elif stage == 'countdown':
            c = _clamp(age / tornado.COUNT_S)
            lit = _round(j, -_ring_turns(stage, age) % 1.0)
            colour = _mix(_scale(GREEN, 0.35 + 0.3 * c), _mix(GREEN, WHITE, 0.4 + 0.6 * c), lit)
            colour = _mix(_code_ring(j, storm, now, len(storm.code), storm.since), colour, _ease(age / 0.3))
            colour = _mix(colour, WHITE, _pre_flash(age))
        elif stage == 'on':
            colour = _on_ring(light, theme, storm, now, age)
        elif stage == 'calm':
            colour = _calm_ring(light, theme, age)
        elif stage == 'aborted':
            was = _code_ring(j, storm, storm.since, storm.done, storm.key_at)
            red = _ease(age / 0.15) * (1.0 - _ease((age - 0.3) / (tornado.ABORT_S - 0.4)))
            colour = _mix(_mix(was, theme, _ease((age - 0.1) / (tornado.ABORT_S - 0.2))), RED, red)
        else:
            colour = theme
        rings[light] = colour


def _code_ring(j, storm, now, done, key_at):
    """The code's fill with `done` keys in, the last pressed at key_at: green, a tenth
    more with each key (eased in), on a dim green, shimmering slowly."""
    grow = _ease((now - key_at) / 0.25) if done else 1.0
    share = (done - 1 + grow) / tornado.CODE if done else 0.0
    shimmer = 0.82 + 0.18 * math.cos(TAU * (RING_ANGLE[j] + 0.6 * now))
    return _mix(_scale(GREEN, 0.1), _scale(GREEN, shimmer), _filled(j, share))


def _on_ring(light, theme, storm, now, age):
    """While it blows: touchdown's white going out into the theme's own on the left knob
    (the brightness knob is its own again) and, on the right (the fans'), a white-hot
    light running round over the theme's for as long as it blows; the hold that ends it
    fills both white."""
    j = light % RING_STEPS
    colour = theme
    if light >= RING_STEPS:
        colour = _mix(theme, HOT, 0.85 * _round(j, -_ring_turns('on', age) % 1.0))
    colour = _mix(colour, WHITE, math.exp(-age / 0.35))
    share = _held_share(storm, now, _let_go_rings)
    if share > 0.0:
        colour = _mix(_scale(colour, 1.0 - 0.6 * min(1.0, share * 4)), WHITE, _filled(j, share))
    return colour


def _calm_ring(light, theme, age):
    """It ended: the white of the hold that ended it goes out, the light round the fans'
    knob slows and fades, and both rings are the theme's own again."""
    j = light % RING_STEPS
    colour = theme
    if light >= RING_STEPS:
        fade = 1.0 - _ease(age / tornado.CALM_S)
        colour = _mix(theme, HOT, 0.85 * fade * _round(j, -_ring_turns('calm', age) % 1.0))
    return _mix(colour, WHITE, 1.0 - _ease(age / 0.5))


# -- the screen: the storm ------------------------------------------------------------

CX, CY = LCD_W / 2, LCD_H / 2
SLANT = 0.6          # the vortex seen at a slant: its circles are ellipses this flat
HALF = 2             # the cloud is drawn at half the screen's size (it is soft), the wind at full

# Each theme's storm once it has touched down, by how bright a point of it is: dark to
# its colour to white-hot. Before that every theme's is the storm's grey.
SKIES = {
    'storm': ((0.0, (0, 0, 0)), (0.22, (24, 31, 46)), (0.48, (78, 98, 132)), (0.74, (166, 186, 216)),
              (1.0, (238, 246, 255))),
    'bolt': ((0.0, (0, 0, 0)), (0.2, (40, 50, 90)), (0.5, (130, 150, 230)), (0.75, (210, 220, 255)),
             (1.0, (255, 255, 255))),
    'red': ((0.0, (0, 0, 0)), (0.25, (60, 4, 2)), (0.55, (190, 24, 12)), (0.8, (255, 96, 70)), (1.0, (255, 220, 210))),
    'ember': ((0.0, (0, 0, 0)), (0.18, (70, 6, 0)), (0.42, (200, 36, 0)), (0.66, (255, 116, 8)),
              (0.86, (255, 196, 80)), (1.0, (255, 246, 214))),
    'beads': ((0.0, (0, 0, 0)), (0.2, (24, 12, 86)), (0.44, (84, 36, 226)), (0.64, (214, 30, 176)),
              (0.84, (110, 214, 255)), (1.0, (232, 255, 255))),
    'firefly': ((0.0, (0, 0, 0)), (0.2, (0, 36, 44)), (0.45, (10, 120, 50)), (0.66, (110, 210, 20)),
                (0.86, (200, 250, 70)), (1.0, (245, 255, 200))),
}


def _accent(scene):
    """The theme's accent, as the gauges have it (their numbers' glow and sub-lines)."""
    try:
        return ACCENT.get(scene) or tuple(int(c) for c in scene_palette(scene)(1.0))
    except Exception:
        return (255, 255, 255)


@lru_cache(maxsize=8)
def _sky_stops(scene):
    """A theme's storm colours; a theme without its own gets them from its palette."""
    if scene in SKIES:
        return SKIES[scene]
    try:
        pal = scene_palette(scene)
        mid, top = tuple(int(c) for c in pal(0.4)), tuple(int(c) for c in pal(1.0))
    except Exception:
        mid, top = (60, 60, 90), (200, 200, 230)
    return ((0.0, (0, 0, 0)), (0.2, tuple(c // 4 for c in mid)), (0.5, mid), (0.8, top), (1.0, (255, 255, 255)))


@lru_cache(maxsize=16)
def _sky_table(scene):
    """256 colours for a storm: what each brightness of the vortex is drawn in."""
    stops = _sky_stops(scene)
    out = []
    for v in range(256):
        t = v / 255.0
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t <= t1:
                f = (t - t0) / (t1 - t0) if t1 > t0 else 1.0
                out.append(tuple(a + (b - a) * f for a, b in zip(c0, c1)))
                break
        else:
            out.append(tuple(float(c) for c in stops[-1][1]))
    return out


@lru_cache(maxsize=256)
def _palette(scene, theme32, bolt16, red16):
    """The vortex's 768-number palette: the storm's grey turned toward the theme's
    (theme32/32), lightning (bolt16/16) and red (red16/16)."""
    grey, own = _sky_table('storm'), _sky_table(scene)
    bolt, red = _sky_table('bolt'), _sky_table('red')
    w, b, r = theme32 / 32, bolt16 / 16, red16 / 16
    out = []
    for v in range(256):
        c = _mix(grey[v], own[v], w)
        if b:
            c = _mix(c, bolt[v], b)
        if r:
            c = _mix(c, red[v], r)
        out.extend(int(_clamp(x, 0.0, 255.0)) for x in c)
    return out


def _polar(size, step):
    """The angle and radius of the slanted vortex at each pixel of the upper half of the
    screen (step 1) or of it at half size (step 2), row by row: two lists."""
    w, h = size
    xs = [(x + 0.5) * step - CX for x in range(w)]
    atan2, hypot = math.atan2, math.hypot
    angles, radii = [], []
    for y in range(h // 2):
        dy = ((y + 0.5) * step - CY) / SLANT
        angles.extend([atan2(dy, dx) for dx in xs])
        radii.extend([hypot(dx, dy) for dx in xs])
    return angles, radii


def _whole(size, upper):
    """An L picture from the bytes of its upper half, its lower half the upper turned
    half a turn: every field here is the same half a turn round (each of its spirals
    and rings turns an even number of times), so only half of it is worked out."""
    w, h = size
    half = Image.frombytes('L', (w, h // 2), bytes(upper))
    out = Image.new('L', (w, h))
    out.paste(half, (0, 0))
    out.paste(half.transpose(Image.Transpose.ROTATE_180), (0, h // 2))
    return out


class _Fields:
    """The vortex's still pictures, which each frame turns the colours of.
    cloud, wisps: half size, spirals of four arms and of ten made wavy (each wave turns
    an even number of times too), whose value is where along an arm's turn a point is;
    radius: half size, how far out a point is (2 px a step), for the eye, the edge and
    the shock rings; wind: full size, rings 4 px wide, each with its own even number of
    streaks (more the farther out, so they are as far apart everywhere) at its own
    offset; gusts: which of those rings carry wind, softened at their edges."""

    RING = 4.0       # px across a ring of the wind

    def __init__(self):
        rng = random.Random(1717)
        log, sin = math.log, math.sin
        (m0, p0, h0, a0), (m1, p1, h1, a1), (m2, p2, h2, a2), (m3, p3, h3, a3), (m4, p4, h4, a4) = [
            (rng.choice((2, 4, 6)), rng.uniform(2.0, 6.0), rng.uniform(0, TAU), rng.uniform(0.02, 0.06))
            for _ in range(5)]
        q0, q1, q2, q3, q4 = p0 * 1.3, p1 * 1.3, p2 * 1.3, p3 * 1.3, p4 * 1.3
        size = (LCD_W // HALF, LCD_H // HALF)
        angles, radii = _polar(size, HALF)
        logs = [log(r + 20) for r in radii]
        k4, k10 = 4 / TAU, 10 / TAU
        self.cloud = _whole(size, [
            int(((k4 * a + 1.5 * lr + a0 * sin(m0 * a + p0 * lr + h0) + a1 * sin(m1 * a + p1 * lr + h1)
                  + a2 * sin(m2 * a + p2 * lr + h2) + a3 * sin(m3 * a + p3 * lr + h3)
                  + a4 * sin(m4 * a + p4 * lr + h4)) % 1.0) * 256) for a, lr in zip(angles, logs)])
        self.wisps = _whole(size, [
            int(((k10 * a + 2.6 * lr + 1.6 * (a0 * sin(m0 * a + q0 * lr + h0 + 1.0 + m0 * 1.3)
                                              + a1 * sin(m1 * a + q1 * lr + h1 + 1.0 + m1 * 1.3)
                                              + a2 * sin(m2 * a + q2 * lr + h2 + 1.0 + m2 * 1.3)
                                              + a3 * sin(m3 * a + q3 * lr + h3 + 1.0 + m3 * 1.3)
                                              + a4 * sin(m4 * a + q4 * lr + h4 + 1.0 + m4 * 1.3))) % 1.0) * 256)
            for a, lr in zip(angles, logs)])
        self.radius = _whole(size, [min(255, int(r / 2)) for r in radii])
        ring = self.RING
        count = int(1000 / ring) + 2
        offsets = [rng.random() for _ in range(count)]
        weights = [(0.35 + 0.65 * rng.random()) if rng.random() < 0.5 else 0.0 for _ in range(count)]
        turns = [2 * max(1, round(i * ring / 64)) / TAU for i in range(count)]
        # how much wind a pixel at each 1/16 px of radius carries: its ring's weight, none
        # in the eye, softened toward the ring's edges
        fine = 16
        gusts = []
        for k in range(int(1000 * fine)):
            r = k / fine
            i, f = int(r / ring), r / ring - int(r / ring)
            gusts.append(int(255 * weights[i] * _clamp((r - 92) / 46) * max(0.0, 1.0 - abs(f - 0.5) * 2.4)))
        size = (LCD_W, LCD_H)
        angles, radii = _polar(size, 1)
        self.wind = _whole(size, [int(((turns[int(r / ring)] * a + offsets[int(r / ring)]) % 1.0) * 256)
                                  for a, r in zip(angles, radii)])
        self.gusts = _whole(size, [gusts[int(r * fine)] for r in radii])


@lru_cache(maxsize=1)
def _fields():
    return _Fields()


@lru_cache(maxsize=64)
def _arm_profile(width100, power10):
    """Brightness across a cloud arm (256 steps of where along its turn): a soft bump."""
    width, power = width100 / 100, power10 / 10
    out = []
    for v in range(256):
        u = v / 256.0
        out.append(math.cos(math.pi * (u - 0.5) / width) ** power if abs(u - 0.5) < width / 2 else 0.0)
    return out


@lru_cache(maxsize=64)
def _streak_profile(length100):
    """Brightness along a streak of wind: a bright head and a tail behind it, longer the
    faster the wind (length100/100 of the way round to the next streak)."""
    length = max(0.03, length100 / 100)
    out = []
    for v in range(256):
        u = v / 256.0
        if u < 0.015:
            out.append(u / 0.015)
        elif u < length:
            out.append(math.exp(-4.0 * (u - 0.015) / length))
        else:
            out.append(0.0)
    return out


def _turned(profile, shift, gain):
    """A profile turned by `shift` (0..1 of the way round) at `gain`, as a point() table."""
    s = int(shift * 256) & 255
    g = 255.0 * gain
    return [min(255, int(g * profile[(v - s) & 255])) for v in range(256)]


@lru_cache(maxsize=64)
def _eye_table(eye4, gain32):
    """How much of the cloud shows at each radius step (2 px): none in the eye (eye4*4
    px across its long way), all of it a little farther out, less toward the corners."""
    eye, gain = eye4 * 4, gain32 / 32
    out = []
    for v in range(256):
        r = v * 2.0
        inner = _ease((r - eye) / 110.0)
        outer = 1.0 - 0.7 * _clamp((r - 260.0) / 260.0)
        out.append(min(255, int(255 * gain * inner * outer)))
    return out


@lru_cache(maxsize=128)
def _shock_table(reach4, level16):
    """A shock ring at reach4*4 px (the long way) on the radius steps: a bright front
    and a faint wake inside it, at level16/16."""
    reach, level = reach4 * 4.0, level16 / 16
    out = []
    for v in range(256):
        r = v * 2.0
        front = math.exp(-((r - reach) / 9.0) ** 2)
        wake = 0.3 * math.exp(-(reach - r) / 45.0) if r < reach else 0.0
        out.append(min(255, int(255 * level * max(front, wake))))
    return out


@lru_cache(maxsize=64)
def _dim_table(level64):
    k = level64 / 64
    return [int(v * k) for v in range(256)] * 3


@lru_cache(maxsize=32)
def _flash_table(level32):
    k = level32 / 32
    return [int(v + (255 - v) * k) for v in range(256)] * 3


def _vortex(out, sky, scene, turns):
    """The storm over the darkened screen `out`, in place: the cloud's arms and wisps
    turned `turns` round (half size, stretched), a shock ring if one is going out, the
    wind's streaks circling the eye (full size), coloured by brightness in the sky's
    palette and laid over the screen as thick as it is bright."""
    f = _fields()
    energy = sky['energy']
    gain = min(1.4, energy * (1.0 + 1.2 * sky['bolt']))
    # the turn runs each picture's values down: anticlockwise as seen, the arms winding
    # in toward the eye. The cloud's four arms go half way round in a turn, its wisps
    # three quarters, so the storm's body turns slower than the wind in it
    cloud = f.cloud.point(_turned(_arm_profile(70, 15), -2 * turns, 0.5 * gain))
    wisps = f.wisps.point(_turned(_arm_profile(35, 20), -7.5 * turns, 0.32 * gain))
    shape = f.radius.point(_eye_table(int(sky['eye'] / 4), min(48, round(32 * min(1.5, energy + 0.2)))))
    storm = ImageChops.multiply(ImageChops.add(cloud, wisps), shape)
    if sky['shock'] is not None:
        reach, level = sky['shock']
        storm = ImageChops.add(storm, f.radius.point(_shock_table(int(reach / 4), round(16 * _clamp(level)))))
    storm = storm.resize((LCD_W, LCD_H), Image.BILINEAR)
    tail = int(_clamp(sky['tail'], 0.05, 0.6) * 100)
    wind = f.wind.point(_turned(_streak_profile(tail), -sky['gust'], min(1.0, 0.25 + 0.9 * energy)))
    storm = ImageChops.add(storm, ImageChops.multiply(wind, f.gusts))
    colour = storm.copy()
    colour.putpalette(_palette(scene, round(32 * _clamp(sky['theme'])), round(16 * _clamp(sky['bolt'])),
                               round(16 * _clamp(sky['red']))))
    out.paste(colour.convert('RGB'), (0, 0), storm)


def _wind_share(wind, age):
    """How hard the fans blow, 0..1.15, from their speeds added up: the mean fan's speed
    over a range from a quiet fan to one at its most. Without a reading, the climb a fan
    makes to its most, guessed at four seconds."""
    fans, rpm = _wind_rpm(wind)
    if rpm:
        return _clamp((rpm / fans - 500.0) / 1700.0, 0.0, 1.15)
    return _clamp(age / 4.0)


def _code_sky(storm, now):
    frac = _clamp(storm.done / max(1, len(storm.code)))
    bolt = math.exp(-max(0.0, now - storm.key_at) / 0.16)       # each press, and the moment it was armed
    return dict(dim=0.45 - 0.08 * frac, energy=0.8 + 0.15 * frac, speed=0.2 + 0.18 * frac, bolt=bolt,
                tail=0.2 + 0.12 * frac)


def _on_sky(share, age):
    gusts = 1.0 + 0.07 * math.sin(TAU * 0.23 * age) + 0.05 * math.sin(TAU * 0.61 * age + 1.0)
    return dict(energy=(0.85 + 0.2 * share) * gusts, speed=0.3 + 0.8 * share, tail=0.32 + 0.25 * share)


def _sky(storm, now, wind):
    """The storm at a moment: dim (how much of the theme's screen shows, 1 all of it),
    energy (how strong the vortex is), speed (turns a second), theme (0 storm grey, 1 the
    theme's colours), bolt (lightning), red, flash (the whole screen toward white), tail
    (how long the wind's streaks are), eye (px across the eye's long way), shock (a
    shock ring going out: how far, how bright; or None)."""
    stage, age = storm.stage, _age(storm, now)
    sky = dict(dim=1.0, energy=0.0, speed=0.0, theme=0.0, bolt=0.0, red=0.0, flash=0.0, tail=0.15, eye=150.0,
               shock=None)
    if stage == 'arming':
        held, come = storm.armed(now), _ease(age / 0.35)
        sky.update(dim=1.0 - come * (0.35 + 0.25 * held), energy=come * (0.4 + 0.45 * held),
                   speed=0.08 + 0.12 * held)
    elif stage == 'code':
        sky.update(_code_sky(storm, now))
    elif stage == 'countdown':
        c = _clamp(age / tornado.COUNT_S)
        beat = age % 1.0
        sky.update(dim=0.37 - 0.05 * c, energy=0.95 + 0.2 * c, speed=0.38 + 0.9 * c * c, tail=0.3 + 0.25 * c,
                   bolt=max(math.exp(-age / 0.16), 0.5 * math.exp(-beat / 0.14) if age >= 0.95 else 0.0),
                   flash=_pre_flash(age), eye=150.0 + 20 * c, shock=_shock(beat, 520.0))
    elif stage == 'on':
        share = _wind_share(wind, age)
        sky.update(_on_sky(share, age))
        kick = math.exp(-age / 0.8)
        sky.update(dim=0.32, theme=1.0, energy=sky['energy'] + 0.3 * kick, speed=sky['speed'] + 0.4 * kick,
                   flash=math.exp(-age / 0.3), eye=190.0 - 20 * math.exp(-age / 0.6), shock=_shock(age, 600.0))
    elif stage == 'calm':
        c = _clamp(age / tornado.CALM_S)
        was = _on_sky(_wind_share(wind, 10.0), 0.0)
        w = _ease(c / 0.85)
        sky.update(dim=0.32 + 0.68 * w, energy=was['energy'] * (1.0 - w), theme=1.0,
                   speed=was['speed'] * (1.0 - _ease(c)), tail=was['tail'], eye=190.0)
    elif stage == 'aborted':
        was = _code_sky(storm, storm.since)
        fall, back = _ease(age / 0.7), _ease(age / tornado.ABORT_S)
        sky.update(dim=was['dim'] + (1.0 - was['dim']) * back, energy=was['energy'] * (1.0 - fall),
                   speed=was['speed'] * (1.0 - fall), red=math.exp(-age / 0.6), tail=was['tail'])
    return sky


def _shock(u, reach):
    """A shock ring u seconds after it left the middle: (how far, how bright), or None."""
    if not 0.0 <= u < 0.8:
        return None
    return 60.0 + reach * _ease(u / 0.8) ** 0.75, 1.1 * (1.0 - _ease(u / 0.8))


# how far the storm has turned: summed frame by frame as its speed changes (only the
# screen's thread asks), so a change of speed never makes it jump
_spin = {'now': None, 'turns': 0.0}


def _turn(now, speed):
    if not (math.isfinite(now) and math.isfinite(speed)):
        return _spin['turns']
    last = _spin['now']
    dt = 0.0 if last is None else _clamp(now - last, 0.0, 0.25)
    _spin['now'] = now
    _spin['turns'] = (_spin['turns'] + speed * dt) % 1000.0
    return _spin['turns']


# -- the screen: words and marks ---------------------------------------------------------

@lru_cache(maxsize=256)
def _level_table(level):
    return [v * level // 255 for v in range(256)]


_kept = {}           # (id of a lasting mask, level) -> (the mask, it at that level)


def _dimmed(mask, alpha, lasting=False):
    """The mask at alpha (0..1) of itself: ImageDraw.bitmap on an RGB picture takes the
    colour of its fill and not its alpha, so a word fades only through its mask. A
    lasting mask (one kept in a cache, the same picture every frame) is kept at each
    level it is asked at, so a word that stands still costs nothing to fade."""
    level = int(round(255 * _clamp(alpha)))
    if level >= 255:
        return mask
    if not lasting:
        return mask.point(_level_table(level))
    key = (id(mask), level)
    hit = _kept.get(key)
    if hit is not None and hit[0] is mask:
        return hit[1]
    if len(_kept) > 300:
        _kept.clear()
    faded = mask.point(_level_table(level))
    _kept[key] = (mask, faded)
    return faded


def _put(out, mask, xy, colour, alpha=1.0, lasting=True):
    if alpha > 0.004:
        out.paste(tuple(int(c) for c in colour), xy, _dimmed(mask, alpha, lasting))


_HALO = [min(255, v * 3) for v in range(256)]     # a word's glow three times over: its dark halo
_halos = {}


def _halo(soft):
    hit = _halos.get(id(soft))
    if hit is not None and hit[0] is soft:
        return hit[1]
    if len(_halos) > 200:
        _halos.clear()
    halo = soft.point(_HALO)
    _halos[id(soft)] = (soft, halo)
    return halo


def _say(out, text, size, cx, cy, colour, alpha=1.0, glow=None, glow_level=0.5, width=100, weight=700,
         spacing=0, halo=0.0, scale=1.0):
    """A word centred on (cx, cy), the middle of its ink there: over a dark halo (halo
    0..1) and its glow in `glow`, at alpha; scale grows or shrinks it about its middle.
    Returns its ink box."""
    if alpha <= 0.004 or not text:
        return None
    mask, soft = text_mask(text, size, width, weight, spacing)
    lasting = scale == 1.0
    halo_mask = _halo(soft) if halo else None
    if not lasting:
        w, h = max(1, round(mask.width * scale)), max(1, round(mask.height * scale))
        mask, soft = mask.resize((w, h), Image.BILINEAR), soft.resize((w, h), Image.BILINEAR)
        halo_mask = halo_mask.resize((w, h), Image.BILINEAR) if halo else None
    x, y = round(cx - mask.width / 2), round(cy - mask.height / 2)
    if halo:
        _put(out, halo_mask, (x, y), (0, 0, 0), halo * alpha, lasting)
    if glow is not None:
        _put(out, soft, (x, y), glow, glow_level * alpha, lasting)
    _put(out, mask, (x, y), colour, alpha, lasting)
    pad = 10 * scale
    return (x + pad, y + pad, x + mask.width - pad, y + mask.height - pad)


GLYPH_PAD = 24       # room round a glyph of the big number for its glow


@lru_cache(maxsize=96)
def _glyph(ch, size, width, weight):
    """One character of the big number, so a number that changes every frame (the speeds
    counting up) is laid from cached glyphs: (mask, glow, halo, advance, top of a
    digit's ink, bottom of it), the masks GLYPH_PAD wider than the character all round."""
    f = font(size, width, weight)
    asc, desc = f.getmetrics()
    advance = f.getlength(ch)
    w, h = math.ceil(advance) + 2 * GLYPH_PAD, asc + desc + 2 * GLYPH_PAD
    m = Image.new('L', (w, h))
    ImageDraw.Draw(m).text((GLYPH_PAD, GLYPH_PAD), ch, font=f, fill=255)
    box = f.getbbox('0')
    soft = m.filter(ImageFilter.GaussianBlur(7))
    return m, soft, soft.point(_HALO), advance, GLYPH_PAD + box[1], GLYPH_PAD + box[3]


def _number_width(text, size, width=82, weight=800):
    return sum(_glyph(ch, size, width, weight)[3] for ch in text)


@lru_cache(maxsize=24)
def _number_masks(text, size, width, weight, glow255, halo255):
    """A whole number laid from its glyphs, once for each number shown: (mask, its glow
    at glow255/255, its dark halo at halo255/255, its advance, the top and bottom of its
    digits' ink), the masks GLYPH_PAD wider than it all round, so that a frame pastes
    three masks, at full unless the number is fading, instead of three a digit."""
    glyphs = [_glyph(ch, size, width, weight) for ch in text]
    total = sum(g[3] for g in glyphs)
    w, h = math.ceil(total) + 2 * GLYPH_PAD, glyphs[0][0].height
    layers = [Image.new('L', (w, h)) for _ in range(3)]
    x = 0.0
    for glyph in glyphs:
        for layer, part in zip(layers, glyph[:3]):
            layer.paste(255, (round(x), 0), part)
        x += glyph[3]
    mask, soft, dark = layers
    return (mask, soft.point(_level_table(glow255)), dark.point(_level_table(halo255)), total,
            glyphs[0][4], glyphs[0][5])


def _number(out, text, size, cx, cy, colour, glow, alpha=1.0, width=82, weight=800, glow_level=0.55, halo=0.6):
    """The big number, its digits' ink centred on (cx, cy), drawn as the gauges draw
    theirs (white over its glow): returns its ink's left, top, right and bottom. Its
    masks are new whenever the number changes, so none is kept at the levels it fades
    through (_dimmed)."""
    mask, soft, dark, total, top, bottom = _number_masks(text, size, width, weight, round(255 * _clamp(glow_level)),
                                                         round(255 * _clamp(halo)))
    xy = (round(cx - total / 2) - GLYPH_PAD, round(cy - (top + bottom) / 2))
    _put(out, dark, xy, (0, 0, 0), alpha, lasting=False)
    _put(out, soft, xy, glow, alpha, lasting=False)
    _put(out, mask, xy, colour, alpha, lasting=False)
    return cx - total / 2, xy[1] + top, cx + total / 2, xy[1] + bottom


def _line(out, parts, cx, cy, size, alpha, accent, spacing=1, gap=9):
    """A line of pieces [(text, hot)], the hot ones in the accent, centred on cx, over a
    faint dark halo."""
    masks = [(text_mask(text, size, 100, 700 if hot else 600, spacing), hot) for text, hot in parts if text]
    if not masks:
        return
    width = sum(m.width - 20 for (m, _), _ in masks) + gap * (len(masks) - 1)
    x = round(cx - width / 2) - 10
    for (m, soft), hot in masks:
        xy = (x, round(cy - m.height / 2))
        _put(out, _halo(soft), xy, (0, 0, 0), alpha * 0.45)
        _put(out, m, xy, accent if hot else (255, 255, 255), alpha * (1.0 if hot else 0.8))
        x += m.width - 20 + gap


@lru_cache(maxsize=16)
def _soft_dot(r10, halo10):
    """A round dot r10/10 px with a halo reaching about halo10/10 px: a mask, odd-sized."""
    r, reach = r10 / 10, halo10 / 10
    n = int(2 * reach + 6) | 1
    k = 4
    m = Image.new('L', (n * k, n * k))
    c = n * k / 2
    ImageDraw.Draw(m).ellipse((c - r * k, c - r * k, c + r * k, c + r * k), fill=255)
    halo = m.filter(ImageFilter.GaussianBlur(reach * k / 2.2)).point(lambda v: min(255, v * 2))
    return ImageChops.lighter(m, halo.point(lambda v: v * 6 // 10)).resize((n, n), Image.LANCZOS)


def _dot(out, x, y, r, colour, alpha=1.0, reach=None):
    m = _soft_dot(max(5, round(r * 10)), round((reach or r * 3) * 10))
    _put(out, m, (round(x - m.width / 2), round(y - m.height / 2)), colour, alpha)


@lru_cache(maxsize=2)
def _knob_mark():
    """The mark under each knob at the ends of the hold's line, a ring round a dot, and
    its glow: masks."""
    n, k = 41, 4
    m = Image.new('L', (n * k, n * k))
    c = n * k / 2
    d = ImageDraw.Draw(m)
    d.ellipse((c - 12 * k, c - 12 * k, c + 12 * k, c + 12 * k), outline=255, width=int(2.2 * k))
    d.ellipse((c - 5 * k, c - 5 * k, c + 5 * k, c + 5 * k), fill=255)
    sharp = m.resize((n, n), Image.LANCZOS)
    return sharp, sharp.filter(ImageFilter.GaussianBlur(4))


@lru_cache(maxsize=4)
def _beam(length):
    """A line of light `length` px long: a 3 px core in a soft glow, as a mask 25 px tall."""
    h = 25
    col = Image.new('L', (1, h))
    for y in range(h):
        d = abs(y - h // 2)
        col.putpixel((0, y), max(255 if d <= 1 else 0, int(150 * math.exp(-(d / 4.0) ** 2))))
    return col.resize((length, h))


@lru_cache(maxsize=512)
def _beam_part(length, run):
    return _beam(length).crop((0, 0, run, 25))


def _track(out, share, cy, colour, alpha):
    """The hold's line under the two knobs: a faint line from one knob's mark to the
    other's, and light running in from each end, meeting in the middle at share 1."""
    if alpha <= 0.004:
        return
    (left, _), (right, _) = CENTERS
    half = int((right - left) / 2)
    ImageDraw.Draw(out, 'RGBA').rectangle((left, cy - 1, right, cy), fill=(255, 255, 255, int(40 * alpha)))
    run = int(half * _clamp(share))
    if run >= 1:
        part = _beam_part(half, run)
        _put(out, part, (left, cy - 12), colour, alpha)
        _put(out, part, (right - run, cy - 12), colour, alpha)
        for x in (left + run, right - run):
            _dot(out, x, cy, 2.6, (255, 255, 255), alpha * 0.9, 9)
    sharp, soft = _knob_mark()
    for x in (left, right):
        xy = (round(x - sharp.width / 2), round(cy - sharp.height / 2))
        _put(out, soft, xy, colour, 0.8 * alpha)
        _put(out, sharp, xy, colour, alpha)


def _met(out, cy, colour, age):
    """Where the two lines of a hold met, `age` seconds ago: a burst of light along the
    line, gone within half a second."""
    alpha = math.exp(-age / 0.2) * (1.0 - _ease(age / 0.5))
    if alpha > 0.01:
        _dot(out, CX, cy, 6.0, (255, 230, 190), alpha, 40)
        length = int(LCD_W * 0.8)
        _put(out, _beam(length), (round(CX - length / 2), cy - 12), colour, alpha)


# -- the screen: the code's cells ----------------------------------------------------------

CELL_W, CELL_H, CELL_GAP = 56, 78, 9
ROW_Y = 168          # the cells' middle
SWEEP = 0.02         # s from one cell to the next of the flash that runs along them as the code is accepted


@lru_cache(maxsize=2)
def _cell():
    """One cell of the code: dark glass, rounded, its rim catching light from above:
    (rgb, alpha) to paste, the edge and its glow (a mask) for the cell that waits, and
    the room round the cell in each."""
    k, pad = 4, 16
    w, h = (CELL_W + 2 * pad) * k, (CELL_H + 2 * pad) * k
    box = (pad * k, pad * k, (pad + CELL_W) * k - 1, (pad + CELL_H) * k - 1)
    glass = Image.new('RGBA', (w, h))
    ImageDraw.Draw(glass).rounded_rectangle(box, radius=11 * k, fill=(6, 8, 14, 190))
    rim = Image.new('L', (w, h))
    ImageDraw.Draw(rim).rounded_rectangle(box, radius=11 * k, outline=255, width=int(1.3 * k))
    shade = Image.linear_gradient('L').resize((w, h)).point(lambda v: int(95 - 70 * v / 255))
    glass.alpha_composite(_tinted((255, 255, 255), ImageChops.multiply(rim, shade)))
    glass = glass.resize((w // k, h // k), Image.LANCZOS)
    edge = Image.new('L', (w, h))
    ImageDraw.Draw(edge).rounded_rectangle(box, radius=11 * k, outline=255, width=int(2.0 * k))
    edge = edge.resize((w // k, h // k), Image.LANCZOS)
    glow = edge.filter(ImageFilter.GaussianBlur(5)).point(lambda v: min(255, v * 3))
    return glass.convert('RGB'), glass.getchannel('A'), ImageChops.lighter(edge, glow), pad


def _tinted(colour, mask):
    layer = Image.new('RGBA', mask.size, colour + (0,))
    layer.putalpha(mask)
    return layer


def _cells_x():
    total = tornado.CODE * CELL_W + (tornado.CODE - 1) * CELL_GAP
    left = (LCD_W - total) / 2
    return [left + i * (CELL_W + CELL_GAP) for i in range(tornado.CODE)]


def _code_row(out, storm, now, alpha, mode):
    """The launch code's ten cells. mode 'code': the keys pressed so far as their numbers
    (01-12), the cell waiting for a key glowing green, its time running down under it,
    the rest dark; 'accepted' (the countdown's start): every number in, a flash of green
    running along them; 'aborted': the cell that waited red (an X for a wrong key, its
    time run out for a slow one), the row shaking."""
    if alpha <= 0.004:
        return
    age = _age(storm, now)
    glass, glass_alpha, edge, pad = _cell()
    code = storm.code[:tornado.CODE]
    done = min(storm.done, len(code))
    shake = 13.0 * math.exp(-age / 0.2) * math.sin(TAU * 9.0 * age) if mode == 'aborted' else 0.0
    top = round(ROW_Y - CELL_H / 2)
    draw = ImageDraw.Draw(out, 'RGBA')
    for i, x in enumerate(_cells_x()):
        x = round(x + shake)
        out.paste(glass, (x - pad, top - pad), _dimmed(glass_alpha, alpha, True))
        mid = x + CELL_W / 2
        waiting = i == done and mode == 'code'
        failed = i == done and mode == 'aborted'
        if waiting:
            lit_for = max(0.0, now - storm.key_at)
            pulse = _code_key_level(lit_for)
            _put(out, edge, (x - pad, top - pad), GREEN, alpha * (0.45 + 0.55 * pulse) * _ease(lit_for / KEY_IN))
            left = _clamp(1.0 - lit_for / tornado.KEY_S)
            if left > 0:
                bar = (CELL_W - 18) * left
                draw.rectangle((round(mid - bar / 2), top + CELL_H - 12, round(mid + bar / 2), top + CELL_H - 10),
                               fill=(20, 255, 70, int(255 * alpha * pulse)))
            _dot(out, mid, ROW_Y - 4, 3.2, GREEN, alpha * pulse * _ease(lit_for / KEY_IN), 8)
        elif failed:
            _put(out, edge, (x - pad, top - pad), RED, alpha * (0.6 + 0.4 * math.exp(-age / 0.4)))
            if storm.why == 'a wrong key':
                _say(out, 'X', 36, mid, ROW_Y - 2, (255, 90, 70), alpha, glow=RED, glow_level=0.6, width=82,
                     weight=800)
            else:                                   # its time ran out: the line under it, empty and red
                draw.rectangle((round(mid - (CELL_W - 18) / 2), top + CELL_H - 12, round(mid + (CELL_W - 18) / 2),
                                top + CELL_H - 10), fill=(255, 60, 40, int(200 * alpha)))
        if i < done or (mode == 'accepted' and i < len(code)):
            number = f'{code[i] + 1:02d}'
            fresh = (mode == 'code' and i == done - 1) or (mode == 'accepted' and i == len(code) - 1)
            grow = _ease((now - (storm.key_at if mode == 'code' else storm.since)) / 0.16) if fresh else 1.0
            flash = 0.0
            if mode == 'accepted':                  # a flash of green runs along the cells
                flash = math.exp(-(age - SWEEP * i) / 0.15) if age >= SWEEP * i else 0.0
            elif fresh:
                flash = math.exp(-max(0.0, now - storm.key_at) / 0.25)
            colour = _mix(WHITE, PRESS, flash)
            _say(out, number, 40, mid, ROW_Y, colour, alpha * grow, glow=GREEN, glow_level=0.35 + 0.5 * flash,
                 width=82, weight=800, scale=1.0 + 0.3 * (1.0 - grow))
            if mode == 'accepted':
                _put(out, edge, (x - pad, top - pad), GREEN, alpha * flash)
        elif not waiting and not failed:
            _dot(out, mid, ROW_Y, 2.2, (255, 255, 255), alpha * 0.28, 5)


# -- the screen: each stage ---------------------------------------------------------------

TRACK_Y = 262        # the hold's line while arming
STOP_Y = 330         # and while holding to end it


BEAM_REACH = 0.75   # radians either side of straight up in which the keys' beacon crosses the screen
BEAM_FAR = 470.0    # px from the middle of the keys up to the screen, as the beam's sweep is drawn


@lru_cache(maxsize=1)
def _beam_band():
    """The beacon's light on the screen as it sweeps across: a soft upright band, a mask
    the screen's height."""
    w = 301
    row = Image.new('L', (w, 1))
    for x in range(w):
        row.putpixel((x, 0), int(255 * math.exp(-((x - w // 2) / 62.0) ** 2)))
    return row.resize((w, LCD_H))


def _beacon(storm, now):
    """The amber beacon on the keys as it crosses the screen: (x of its middle, 0..1 how
    bright there), or None while it points elsewhere. It turns anticlockwise, so it
    crosses from right to left."""
    if storm.stage != 'arming':
        return None
    age, held = _age(storm, now), storm.armed(now)
    level = _ease(age / 0.3) * (0.45 + 0.55 * held) * (1.0 - _ease((held - 0.8) / 0.2))
    # how far the beam is turned from straight up at the screen, clockwise as seen: it
    # falls through 0 as the beam sweeps from the screen's right to its left
    up = (-TAU * BEACON * age + math.pi) % TAU - math.pi
    if level <= 0.0 or abs(up) >= BEAM_REACH:
        return None
    return CX + BEAM_FAR * math.tan(up), level * (1.0 - (up / BEAM_REACH) ** 2)


def _arming_words(out, storm, now, alpha):
    """TORNADO WARNING over KEEP HOLDING, the title's glow lit by the keys' beacon as it
    sweeps across the screen, and the hold's line."""
    held = storm.armed(now) if storm.stage == 'arming' else 1.0
    beam = _beacon(storm, now)
    lit = 0.0
    if beam is not None:
        x, lit = beam
        band = _beam_band()
        _put(out, band, (round(x - band.width / 2), 0), AMBER, 0.2 * lit * alpha)
    _say(out, 'TORNADO WARNING', 52, CX, 118, (255, 190, 70), alpha, glow=(255, 150, 0),
         glow_level=0.35 + 0.65 * lit, weight=800, spacing=4, halo=0.5)
    _say(out, 'KEEP HOLDING', 21, CX, 183, (255, 255, 255), alpha * 0.85, spacing=3, halo=0.5)
    _track(out, held, TRACK_Y, AMBER, alpha)


def _code_words(out, storm, now, alpha, row=True):
    _say(out, 'LAUNCH CODE', 24, CX, 50, (120, 255, 150), alpha, glow=GREEN, glow_level=0.5, spacing=4, halo=0.5)
    if row:
        _code_row(out, storm, now, alpha, 'code')
    _say(out, 'PRESS THE GREEN KEY', 17, CX, 266, (255, 255, 255), alpha * 0.6, spacing=2, weight=600, halo=0.5)


def _countdown_words(out, storm, now):
    """CODE ACCEPTED, the code's cells lit along once and gone, then the countdown's
    numbers, each coming in large and settling, going out as the next comes; TOUCHDOWN IN
    over them from its second second."""
    age = _age(storm, now)
    first = 1.0 - _ease((age - 0.7) / 0.3)
    _code_words(out, storm, now, 1.0 - _ease(age / 0.1), row=False)
    _say(out, 'CODE ACCEPTED', 22, CX, 44, (120, 255, 150), first * _ease((age - 0.08) / 0.17), glow=GREEN,
         glow_level=0.5, spacing=4, halo=0.5)
    _say(out, 'TOUCHDOWN IN', 22, CX, 44, (255, 255, 255), (1.0 - first) * 0.9, spacing=4, halo=0.5)
    _code_row(out, storm, now, 1.0 - _ease((age - 0.2) / 0.18), 'accepted')
    n = max(1, math.ceil(tornado.COUNT_S - age - 1e-9))
    u = age - (tornado.COUNT_S - n)             # how far into this number's second
    shown = u - (0.32 if n == 3 else 0.0)       # the first comes once the cells have gone
    go = _ease((u - 0.8) / 0.2)
    _say(out, str(n), 210, CX, 212, (255, 255, 255), _ease(shown / 0.14) * (1.0 - go), glow=(255, 160, 40),
         glow_level=0.7, width=82, weight=800, halo=0.6, scale=(1.22 - 0.22 * _ease(shown / 0.22)) * (1.0 - 0.12 * go))


def _on_words(out, storm, now, wind, scene):
    age = _age(storm, now)
    accent = _accent(scene)
    down = (1.0 - _ease((age - (TOUCHDOWN - 0.4)) / 0.4)) * _ease(age / 0.12)
    _say(out, 'TOUCHDOWN', 72, CX, 186, (255, 255, 255), down, glow=accent, glow_level=0.9, weight=800,
         spacing=6, halo=0.3, scale=1.0 + 0.14 * (1.0 - _ease(age / 0.45)))
    total = _ease((age - (TOUCHDOWN - 0.3)) / 0.5)
    shown = _shown_rpm(storm, now, wind)            # from touchdown on, so it counts up as the fans climb
    if total > 0.0:
        _readout(out, total, wind, scene, shown)
    share = _held_share(storm, now, _let_go_screen)
    lit = _ease(share * 6)
    _say(out, 'HOLD BOTH KNOBS TO END', 16, CX, 362, (255, 255, 255), total * 0.5 * (1.0 - lit), spacing=2,
         weight=600, halo=0.5)
    if lit > 0.0:
        _track(out, share, STOP_Y, (235, 240, 255), lit)
        _say(out, 'KEEP HOLDING TO END', 16, CX, 362, (255, 255, 255), lit * 0.9, spacing=2, weight=700, halo=0.5)


_let_go_screen = {'since': None, 'share': 0.0, 'at': 0.0}

# the total as shown: it glides toward each new reading (only the screen's thread asks),
# so the speeds count up as the fans climb instead of jumping a second apart
_shown = {'since': None, 'rpm': None, 'now': None}


def _wind_rpm(wind):
    """(fans, their speeds added up or None) of a Wind, whatever it holds."""
    try:
        fans = int(getattr(wind, 'fans', 0) or 0)
        rpm = getattr(wind, 'rpm', None)
        rpm = None if rpm is None or fans <= 0 else float(rpm)
        if rpm is not None and not (rpm >= 0.0 and rpm < 1e7):
            rpm = None
        return max(0, fans), rpm
    except (TypeError, ValueError, OverflowError):
        return 0, None


def _shown_rpm(storm, now, wind):
    rpm = _wind_rpm(wind)[1]
    if rpm is None:
        _shown.update(since=None, rpm=None, now=None)
        return None
    if _shown['since'] != storm.since or _shown['rpm'] is None or _shown['now'] is None:
        _shown.update(since=storm.since, rpm=rpm, now=now)
        return rpm
    dt = _clamp(now - _shown['now'], 0.0, 1.0)
    _shown['rpm'] += (rpm - _shown['rpm']) * (1.0 - math.exp(-dt / 0.35))
    _shown['now'] = now
    return _shown['rpm']


def _total(wind, shown):
    """What the readout says, from the Wind and the speeds as shown (_shown_rpm): (the big
    number, its unit, the line under TORNADO MODE as pieces [(text, in the accent)]).
    With a reading: every driven fan's speed added up, to the nearest ten, and how many
    fans; without one, how many fans; knowing none, 100 %. And whether a slave's fans
    are in it."""
    fans = _wind_rpm(wind)[0]
    if shown is not None:
        number, unit = f'{int(round(shown / 10.0) * 10):,}', 'RPM'
        parts = [(str(fans), True), ('FANS AT', False), ('100 %', True)]
    elif fans:
        number, unit = str(fans), 'FANS'
        parts = [('EVERY ONE AT', False), ('100 %', True)]
    else:
        number, unit = '100', '%'
        parts = [('EVERY FAN', False)]
    if getattr(wind, 'second', False):
        parts += [('·', False), ('BOTH PCS', True)]
    return number, unit, parts


def _readout(out, alpha, wind, scene, shown):
    """What the wind is (_total): the big number with its unit beside it, as the gauges
    have their % beside theirs, TORNADO MODE under it, and the line under that."""
    accent = _accent(scene)
    number, unit, parts = _total(wind, shown)
    size = 112 if len(number) <= 6 else 96
    unit_mask, unit_soft = text_mask(unit, 30, 90, 700, 1)
    gap = 10
    digits = _number_width(number, size)
    left = CX - (digits + gap + unit_mask.width - 20) / 2
    box = _number(out, number, size, left + digits / 2, 152, (255, 255, 255), accent, alpha)
    xy = (round(box[2] + gap - 10), round(box[1] - 10 + 4))
    _put(out, _halo(unit_soft), xy, (0, 0, 0), alpha * 0.5)
    _put(out, unit_mask, xy, accent, alpha)
    _say(out, 'TORNADO MODE', 21, CX, 238, (255, 255, 255), alpha * 0.85, spacing=3, halo=0.5)
    _line(out, parts, CX, 266, 19, alpha, accent)


def _calm_words(out, storm, now, wind, scene):
    age = _age(storm, now)
    accent = _accent(scene)
    leave = 1.0 - _ease(age / 0.25)
    come = _ease((age - 0.18) / 0.3)
    go = 1.0 - _ease((age - (tornado.CALM_S - 0.8)) / 0.7)
    if leave > 0.0:             # the total as it last stood and the hold's line go out, then ALL CLEAR comes in
        _readout(out, leave, wind, scene, _shown['rpm'])
        _track(out, 1.0, STOP_Y, (235, 240, 255), leave)
        _say(out, 'KEEP HOLDING TO END', 16, CX, 362, (255, 255, 255), leave * 0.9, spacing=2, weight=700, halo=0.5)
    _met(out, STOP_Y, (235, 240, 255), age)
    _say(out, 'ALL CLEAR', 64, CX, 168, (255, 255, 255), come * go, glow=accent, glow_level=0.7, weight=800,
         spacing=5, halo=0.4)
    _say(out, 'FANS BACK TO NORMAL', 19, CX, 230, (255, 255, 255), come * go * 0.8, spacing=2, halo=0.5)


def _aborted_words(out, storm, now):
    age = _age(storm, now)
    go = 1.0 - _ease((age - (tornado.ABORT_S - 0.55)) / 0.5)
    leave = 1.0 - _ease(age / 0.1)
    come = _ease((age - 0.07) / 0.15)
    _say(out, 'LAUNCH CODE', 24, CX, 50, (120, 255, 150), leave, glow=GREEN, glow_level=0.5, spacing=4, halo=0.5)
    _say(out, 'PRESS THE GREEN KEY', 17, CX, 266, (255, 255, 255), leave * 0.6, spacing=2, weight=600, halo=0.5)
    _say(out, 'LAUNCH ABORTED', 50, CX, 58, (255, 90, 70), come * go, glow=RED, glow_level=0.8, weight=800,
         spacing=4, halo=0.4)
    _code_row(out, storm, now, go, 'aborted')
    why = {'a wrong key': 'WRONG KEY', 'too slow': 'TOO SLOW'}.get(storm.why, (storm.why or 'called off').upper())
    _say(out, why, 21, CX, 266, (255, 255, 255), come * go * 0.9, spacing=3, halo=0.5)


# -- the screen door -------------------------------------------------------------------

_failed = []


def lcd(img, storm, now, wind, scene):
    """The screen (720 x 384). `img` is the theme's own screen of this moment, which the
    storm darkens and covers; `wind` is what can be said of the air (tornado.Wind);
    `scene` the theme's name. Returns the picture to send. Should drawing ever fail, it
    is said once and the frame is the theme's own screen with the stage's name on it."""
    try:
        return _screen(img, storm, now, wind, scene)
    except Exception:
        if not _failed:
            _failed.append(True)
            traceback.print_exc()
        return _plain(img, storm)


def _plain(img, storm):
    try:
        out = img.convert('RGB')
        word = {'arming': 'TORNADO WARNING', 'code': 'LAUNCH CODE', 'countdown': 'TOUCHDOWN IN',
                'on': 'TORNADO MODE', 'calm': 'ALL CLEAR', 'aborted': 'LAUNCH ABORTED'}.get(storm.stage, '')
        _say(out, word, 52, CX, CY, (255, 255, 255), 1.0, weight=800, spacing=4, halo=0.8)
        return out
    except Exception:
        return img


def _screen(img, storm, now, wind, scene):
    now = _sane(storm, now)
    if img.size != (LCD_W, LCD_H) or img.mode != 'RGB':
        img = img.convert('RGB').resize((LCD_W, LCD_H))
    stage, age = storm.stage, _age(storm, now)
    sky = _sky(storm, now, wind)
    turns = _turn(now, sky['speed'])
    sky['gust'] = (turns * 1.6) % 1.0
    out = img.point(_dim_table(round(64 * _clamp(sky['dim'])))) if sky['dim'] < 0.995 else img.copy()
    if sky['energy'] > 0.01 or sky['shock'] is not None:
        _vortex(out, sky, scene, turns)
    if stage == 'arming':
        _arming_words(out, storm, now, _ease(age / 0.2))
    elif stage == 'code':
        _arming_words(out, storm, now, 1.0 - _ease(age / 0.18))
        _met(out, TRACK_Y, AMBER, age)
        _code_words(out, storm, now, _ease((age - 0.1) / 0.25))
    elif stage == 'countdown':
        _countdown_words(out, storm, now)
    elif stage == 'on':
        _on_words(out, storm, now, wind, scene)
    elif stage == 'calm':
        _calm_words(out, storm, now, wind, scene)
    elif stage == 'aborted':
        _aborted_words(out, storm, now)
    if sky['flash'] > 0.01:
        out = out.point(_flash_table(round(32 * _clamp(sky['flash']))))
    return out


def warm():
    """Make everything the show draws from, now: the storm's still pictures (about a
    tenth of a second), its words and marks, by drawing a frame of each stage where
    nobody sees it, so that the first Tornado Mode since the app started does not wait
    for them on the deck's screen thread. Nothing it draws is kept but the caches, and
    the show's own notes (how far the storm has turned, the total as shown) are as they
    were. Never raises."""
    kept = dict(_spin), dict(_shown), dict(_let_go_screen)
    try:
        _fields()
        img = Image.new('RGB', (LCD_W, LCD_H))
        wind = tornado.Wind(26, 47650.0, True, True)
        hold = tornado.OFF.both(-100.0)
        code = hold.tick(hold.since + tornado.ARM_S, random.Random(0))
        pressed = code.key(code.target, code.since + 0.5)
        counting = code
        for key in code.code:
            counting = counting.key(key, code.since + 1.0)
        on = counting.tick(counting.since + tornado.COUNT_S)
        ending = on.both(on.since + 5.0)
        calm = ending.tick(ending.held + tornado.STOP_S)
        wrong = code.key((code.target + 1) % KEYS, code.since + 1.0)
        slow = code.tick(code.since + tornado.KEY_S)
        for storm, later in ((hold, 1.0), (code, 0.2), (pressed, 0.55), (counting, 0.1), (counting, 0.5),
                             (counting, 1.5), (on, 0.3), (on, 2.0), (ending, 5.7), (calm, 0.1), (calm, 1.0),
                             (wrong, 0.1), (slow, 0.3)):
            _screen(img.copy(), storm, storm.since + later, wind, 'ember')
        _screen(img.copy(), on, on.since + 2.5, tornado.Wind(0, None, False, False), 'ember')
        _screen(img.copy(), on, on.since + 2.6, tornado.Wind(12, None, False, False), 'ember')
        for ch in '0123456789,':
            _glyph(ch, 96, 82, 800)
    except Exception:
        traceback.print_exc()
    finally:
        _spin.clear()
        _spin.update(kept[0])
        _shown.clear()
        _shown.update(kept[1])
        _let_go_screen.clear()
        _let_go_screen.update(kept[2])
