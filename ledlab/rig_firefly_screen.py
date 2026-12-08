"""Which picture the cooler's screen shows in the firefly theme, at every moment of the night.

The screen is the tower's moon (rig_firefly.py: the cooler is the moon, its ring of 24
lights the halo round it). Its pictures (ledlab/cooler_screens/firefly/) are the
wallpaper's own moon, the crescent of the screen saver's firefly scene, drawn by
tools/cooler_screen_firefly.py from that scene's own shaders. The moon itself does not
move: it hangs still, as the real one does. The sky in front of it is never still for long:

- A cloud. rig_firefly.cloud(t) sends a cloud over the moon of both towers about once in
  26 s; the ring's lights dim where its body is and the moonlight leaves the towers. The
  same cloud crosses this glass at the same time, the same way, its middle over the
  glass's middle when the lights' cloud is half way across: a bank of heaps, dark in its
  thick parts and silver where it is thin over the crescent. The lights' clouds come in
  two widths and as thin veils; so do the pictures (a narrow bank, a wide one, a veil), the
  one nearest the lights' width being shown. A cloud that goes the other way (one in four)
  is the same pictures played backwards. The glass's cloud keeps one even pace, a picture
  a tick (a veil's, one every two), so it never hitches; it is therefore exactly where the
  lights' cloud is at the middle of the crossing and a little ahead or behind at its ends.
- Wisps. Between the lights' clouds, small thin clouds form over the moon, drift and
  thin away, as they do on a summer night. They are too thin to take the moonlight off
  the towers, so the lights do not show them. They fill the clear stretches: as many runs
  as fit, each as slow as its room allows, with the clear moon for a moment round each.
- A shooting star. When rig_firefly.shooting_star(t) falls on the machines that follow
  (the tower this cooler is in), its head passes over the cooler METEOR_AT s after it
  starts; the glass shows its streak across the top of the moon, and its train fading.
- The opening. When the theme is chosen, the screen cuts to the moon as the tower's
  lights are half turned to the night (CUT s after): the moon comes in at half its light
  and brightens with the lights as they finish turning, and the wisps over it drift off.
- Otherwise, for a moment between those: the moon, still (picture 0).

The swarm, the gusts and the stars of the lights do not reach the glass: nothing of a
meadow reaches the moon.

Every run of pictures begins and ends with the sky clear (the opening's first picture
follows a cut from another theme's), so whatever picture follows whatever picture joins
without a jump. Played straight through as the plain loop (what the player falls back to)
they are a night too, with a jump only into and out of the opening's six pictures, last
in the row.

This file is the one place that says which picture is what: the drawing tool takes its
table (CLIPS) from here, so the pictures and the picker cannot disagree. It is a timetable
(docs/MULTI_MACHINE.md): a pure function of its arguments, no dice, no clock of its own,
no memory but caches of answers already worked out.
"""
from collections import namedtuple
from functools import lru_cache
import math

from . import rig_firefly as night
from .follow import FADE, ROLL
from .looks import hashf, smoothstep

RATE = 10                   # pictures a second (loop.json)

# One run of pictures: its name, the number of its first picture, how many, its kind, and what the drawing tool
# draws in it. 'cloud' and 'veil': a crossing of the lights' cloud, picture k with the band's middle at c from
# span[0] to span[1] (rig_firefly.cloud's c, so x = cloud_x(c); a bank's first and last pictures have it just
# off the glass, a veil's run the whole way), at `width` and `depth` as the lights measure them, `seed` the
# cloud's own; played `hold` ticks a picture. 'wisps': the band's middle from
# span[0] to span[1] (the lights' radii), thickening in and thinning out; played one, two or three ticks a
# picture, as its stretch allows (`hold` is the slowest). 'meteor': a shooting star going `way` (1: front to
# rear, as the lights run it). 'dawn': pictures DAWN_FROM on of wisps-a, at less light.
Clip = namedtuple('Clip', 'name first count kind width depth seed hold span way')

CLOUD_PICTURES = 64         # a cloud's crossing: 6.4 s, a picture a tick
VEIL_PICTURES = 46          # a veil's: 9.2 s, a picture every two ticks
WISP_PICTURES = 36          # wisps: 3.6, 7.2 or 10.8 s, a picture every one, two or three ticks
METEOR_PICTURES = 5         # a shooting star's streak and its train
DAWN_PICTURES = 6           # the opening's first 0.6 s
DAWN_FROM = 14              # the wisps-a picture the opening begins on
METEOR_AT = 0.30            # s after a shooting star starts that its head passes over the cooler (on the
                            # map the pictures are timed by: front 204 mm, rear -251 mm, the cooler at -110 mm)
NARROW_WIDE = 0.36          # the lights' clouds are 0.25 to 0.45 wide (veils 0.55 to 0.8): under this, the narrow one
VEIL_FROM = 0.50            # and from this, a veil


def _clips():
    made, first = [], 1
    for name, count, kind, width, depth, seed, hold, span, way in (
            ('cloud-narrow', CLOUD_PICTURES, 'cloud', 0.30, 0.62, 3.0, 1, (0.111, 0.905), 1),
            ('cloud-wide', CLOUD_PICTURES, 'cloud', 0.42, 0.72, 11.0, 1, (0.111, 0.937), 1),
            ('veil', VEIL_PICTURES, 'veil', 0.67, 0.28, 5.0, 2, (0.0, 1.0), 1),
            ('wisps-a', WISP_PICTURES, 'wisps', 0.50, 0.30, 7.0, 3, (-0.55, 0.20), 1),
            ('wisps-b', WISP_PICTURES, 'wisps', 0.55, 0.26, 41.0, 3, (-0.35, 0.40), 1),
            ('meteor-to-rear', METEOR_PICTURES, 'meteor', 0.0, 0.0, 1.0, 1, None, 1),
            ('meteor-to-front', METEOR_PICTURES, 'meteor', 0.0, 0.0, 2.0, 1, None, -1),
            ('dawn', DAWN_PICTURES, 'dawn', 0.0, 0.0, 0.0, 1, None, 1)):
        made.append(Clip(name, first, count, kind, width, depth, seed, hold, span, way))
        first += count
    return (Clip('rest', 0, 1, 'rest', 0.0, 0.0, 0.0, 1, None, 1),) + tuple(made)


CLIPS = _clips()
BY_NAME = {clip.name: clip for clip in CLIPS}
COUNT = sum(clip.count for clip in CLIPS)      # pictures in the folder
REST = 0
WISPS = (BY_NAME['wisps-a'], BY_NAME['wisps-b'])


def fade(c):
    """How much of its depth a cloud has c of the way across: rig_firefly.cloud's own fade in and out."""
    return smoothstep(c / 0.15) * smoothstep((1.0 - c) / 0.15)


def cloud_x(c, way=1):
    """Where a cloud's middle stands c of the way across, as rig_firefly.Look._moon puts it on the cooler:
    in radii of the pump's ring of lights from the cooler's middle, toward its right (the case's front)."""
    return -1.4 + 2.8 * (c if way > 0 else 1.0 - c)


def crossing_c(clip, k):
    """How far across (rig_firefly.cloud's c) the cloud is in picture k of a crossing."""
    return clip.span[0] + (clip.span[1] - clip.span[0]) * k / (clip.count - 1)


def wisp_amount(clip, k):
    """How much of its thickness a run of wisps has in its picture k: it forms, holds and thins away."""
    u = k / (clip.count - 1)
    return smoothstep(u / 0.30) * smoothstep((1.0 - u) / 0.30)


def wisp_x(clip, k):
    """Where the wisps' band stands in picture k (the lights' radii)."""
    return clip.span[0] + (clip.span[1] - clip.span[0]) * k / (clip.count - 1)


def cloud_clip(width):
    """The crossing drawn for a cloud of the lights' `width`."""
    if width >= VEIL_FROM:
        return BY_NAME['veil']
    return BY_NAME['cloud-wide'] if width >= NARROW_WIDE else BY_NAME['cloud-narrow']


def ticks(clip, hold=None):
    """How many ticks a run of pictures stands for, played at `hold` ticks a picture (its own by default)."""
    return clip.count * (clip.hold if hold is None else hold)


# --- the lights' clouds, slot by slot ---------------------------------------------------------------------------
SLOT = night.CLOUD_SLOT     # at most one cloud or veil in each (rig_firefly.cloud)
FIND_STEP = 0.5             # s: how finely a slot is searched for its cloud (the lights' last 6 s at the least)


@lru_cache(maxsize=1024)
def slot_crossing(i):
    """The crossing of the lights' cloud in slot i, as the glass shows it: (its first tick, the clip, which way),
    or None when the slot has none. The glass's crossing is the clip played at its own even pace, its middle
    at the moment the lights' cloud stands where the clip's middle picture has it (about half way across); the
    cloud's start and length are read off rig_firefly.cloud itself, whose c runs evenly with the time."""
    base = i * SLOT
    for j in range(int(SLOT / FIND_STEP)):
        t = base + j * FIND_STEP
        cl = night.cloud(t)
        if cl is None:
            continue
        c, _depth, width, way, _lining = cl
        t2 = t + 0.1 if c < 0.5 else t - 0.1
        c2 = night.cloud(t2)[0]
        dur = abs(t2 - t) / abs(c2 - c)
        clip = cloud_clip(width)
        half = 0.5 * (clip.span[0] + clip.span[1])                  # where the clip's middle picture has the cloud
        middle = t + ((half if way > 0 else 1.0 - half) - c) * dur  # when the lights' cloud stands there too
        first = math.floor(middle * RATE - ticks(clip) / 2.0 + 0.5)
        return first, clip, (1 if way > 0 else -1)
    return None


def _anchor(i):
    """Slot i's mark on the night, in ticks: (from, to) of its cloud's crossing on the glass, or a mark of no
    length in its middle when it has none, so that every clear stretch lies between two neighbouring slots' marks."""
    crossing = slot_crossing(i)
    if crossing is None:
        middle = round((i + 0.5) * SLOT * RATE)
        return middle, middle
    first, clip, _way = crossing
    return first, first + ticks(clip)


# --- shooting stars, the opening and the wisps in a clear stretch ----------------------------------------------
CLEAR = 0.5                 # s of clear moon at least next to a crossing of the lights' cloud or the opening
STAR_CLEAR = 0.5            # and next to a shooting star
BETWEEN = 1.0               # and between two runs of wisps
CUT = ROLL + FADE / 2       # follow.Following.shown: the screen takes the new theme's picture 1.18 s after it was chosen
STAR_LOOK = 0.5             # s between two looks for a shooting star (one is told of for STAR_FLY + 0.4 = 1.02 s)


@lru_cache(maxsize=512)
def _stars_in(a, b):
    """The shooting stars the glass shows between ticks a and b: ((first tick, clip), ...). Only those on this
    cooler's tower (rig_firefly.shooting_star's `here` False), each as its head passes over the cooler, and
    only where the clear moon round it is wholly in the stretch. rig_firefly.shooting_star answers for a star
    while it flies (STAR_FLY + 0.4 s), so asking every STAR_LOOK s finds each one and when it started."""
    found, seen = [], set()
    t, end = a / RATE - 1.0, b / RATE
    while t < end:
        star = night.shooting_star(t)
        t += STAR_LOOK
        if star is None or star[1]:
            continue
        age, _here, way = star
        start = t - STAR_LOOK - age
        key = round(start * 1000)
        if key in seen:
            continue
        seen.add(key)
        first = math.ceil((start + METEOR_AT) * RATE - 1e-6)
        clip = BY_NAME['meteor-to-rear' if way > 0 else 'meteor-to-front']
        pad = round(STAR_CLEAR * RATE)
        if a + pad <= first and first + clip.count + pad <= b:
            found.append((first, clip))
    return tuple(found)


def _opening_ticks(chosen):
    """The opening's ticks for a theme chosen at show time `chosen`: (its first tick, the tick after its last)."""
    first = math.floor((chosen + CUT) * RATE)
    return first, first + DAWN_PICTURES + (WISP_PICTURES - DAWN_FROM - DAWN_PICTURES) * 2


def _tile(a, b, seed):
    """Runs of wisps between ticks a and b (the clear moon already left round them): [(first tick, clip, hold,
    backwards)]. Each run takes the slowest pace that still fits (10.8, 7.2 or 3.6 s), one after another with
    BETWEEN s of clear sky between them, and what room is left is shared out evenly round them."""
    gap, run = round(BETWEEN * RATE), WISP_PICTURES
    holds, left = [], b - a
    while True:
        need = gap if holds else 0
        hold = next((h for h in (3, 2, 1) if run * h + need <= left), None)
        if hold is None:
            break
        holds.append(hold)
        left -= run * hold + need
    if not holds:
        return []
    if len(holds) > 1 and hashf(seed, 53) < 0.5:
        holds.reverse()
    share = left // (len(holds) + 1)
    out, at = [], a + share
    for j, hold in enumerate(holds):
        clip = WISPS[0] if hashf(seed + j, 51) < 0.5 else WISPS[1]
        out.append((at, clip, hold, hashf(seed + j, 52) < 0.5))
        at += run * hold + gap + share
    return out


@lru_cache(maxsize=512)
def _stretch(a, b, opening):
    """What the glass shows in the clear stretch between ticks a and b (two neighbouring slots' marks):
    [(first tick, clip, hold, backwards)] for the shooting stars, the opening (`opening`: its ticks, or None)
    and the wisps between them, in order. A function of the stretch alone, so every tick of it agrees."""
    events = []
    clear, star_clear = round(CLEAR * RATE), round(STAR_CLEAR * RATE)
    if opening is not None:
        events.append((opening[0], opening[1], 'opening'))
    for first, clip in _stars_in(a, b):
        if opening is None or first + clip.count + star_clear <= opening[0] or first - star_clear >= opening[1]:
            events.append((first, first + clip.count, clip))
    events.sort(key=lambda e: e[0])
    out, at = [], a + clear
    for first, end, what in events:
        pad = clear if what == 'opening' else star_clear
        out += _tile(at, first - pad, at)
        if what != 'opening':
            out.append((first, what, 1, False))
        at = end + (clear if what == 'opening' else star_clear)
    out += _tile(at, b - clear, at)
    return tuple(out)


def _night(n, chosen):
    """The picture of tick n (show time n / RATE), and whether the opening holds it."""
    i = math.floor(n / (SLOT * RATE))
    marks = {j: _anchor(j) for j in (i - 1, i, i + 1)}
    for j in (i - 1, i, i + 1):
        crossing = slot_crossing(j)
        if crossing is not None and marks[j][0] <= n < marks[j][1]:
            first, clip, way = crossing
            k = (n - first) // clip.hold
            return clip.first + (k if way > 0 else clip.count - 1 - k)
    if n < marks[i][0]:
        a, b = marks[i - 1][1], marks[i][0]
    else:
        a, b = marks[i][1], marks[i + 1][0]
    opening = None
    if chosen is not None:
        first, end = _opening_ticks(chosen)
        if a <= first and end + round(CLEAR * RATE) <= b:       # a cloud of the night's own crossing then takes its place
            opening = (first, end)
            if first <= n < end:
                k = n - first
                if k < DAWN_PICTURES:
                    return BY_NAME['dawn'].first + k
                return WISPS[0].first + DAWN_FROM + DAWN_PICTURES + (k - DAWN_PICTURES) // 2
    for first, clip, hold, backwards in _stretch(a, b, opening):
        if first <= n < first + clip.count * hold:
            k = (n - first) // hold
            return clip.first + (clip.count - 1 - k if backwards else k)
    return REST


def screen_frame(t, chosen, count, rate):
    """The number, 0 to count - 1, of the picture the screen shows at show time t (rig.screen_frame);
    `chosen` is the show time the theme was chosen at, or None. A folder that is not these pictures
    (another count or rate) is played as the plain loop."""
    if count != COUNT or rate != RATE or type(rate) is not int:
        return int(t * rate) % count
    return _night(int(t * rate), None if chosen is None else float(chosen))
