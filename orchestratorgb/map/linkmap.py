"""The twelve-fan stage: the physical LED map of twelve iCUE LINK fans on one hub.

The three kept themes are written on this stage: twelve fans of these kinds on
these channels. A PC has it only where its hub's list is exactly that (the part
`twelve-fans`).

Strand order (what the hub receives = sorted channel ids; PSU ch25 has 0 LEDs):
    ch1 (34) | ch2 (34) | ch3 (18) | ch4 (34) | ch5 (18) | ch6 (34) |
    ch13 (34) | ch14 (18) | ch15 (34) | ch16 (18) | ch17 (18) | ch18 (34)
    = 328 LEDs

ch2-6 (3x QX140 + 2x LX-R 120) are daisy-chained on port 0 after the rear
exhaust. The QX140s are the FRAME 5000D side-panel "cold air intake" row
(mesh strip below the glass on the viewing side, horizontal, front->rear =
ch2, ch4, ch6); the LX-Rs are floor intakes (ch3 rear/PSU end, ch5 front).
Horizontal rows, so NOT in COLUMNS (drip logic assumes vertical columns).

ORIENT: which way a fan's face points relative to the viewer —
"side" = edge-on fans (x squashed), "face" = cold-intake row facing
the viewer (full circle), "floor" = pointing up (y squashed instead).

QX segment layout (protocol order):
    0-11 front outer ring, 12-23 back outer ring, 24-29 front inner, 30-33 back inner
LX segment layout:
    0-11 outer ring, 12-17 inner ring

Ring datum, measured on one PC's fans: first LED of each outer ring sits at
the 4 o'clock position, 30 deg per LED, clockwise on the viewed face.

Case coordinates: x 0 (front) -> 1 (rear), y 0 (top) -> 1 (bottom).

Every LED is a `Led` record; `Led.i` is its position in the strand buffer,
so scenes write `frame.buf[led.i]` directly. FAN_LEDS / FAN_OUTER /
FAN_INNER / column_leds() give the per-fan and per-column subsets, so an
object painted on one fan only touches that fan's LEDs.

The theme palette (PALETTE, palette, make_palette) is in looks.py, which
the looks share; it can still be imported from here.
"""
import math

from ..themes.looks import PALETTE, make_palette, palette

# channel -> (label, fan type, center x, center y)
FANS = {
    1:  ("Rear Exhaust",        "qx", 0.93, 0.20),
    2:  ("Cold Intake Front",   "qx", 0.24, 0.96),
    3:  ("Floor Intake PSU",    "lx", 0.72, 1.00),
    4:  ("Cold Intake Middle",  "qx", 0.47, 0.96),
    5:  ("Floor Intake Front",  "lx", 0.34, 1.00),
    6:  ("Cold Intake Rear",    "qx", 0.70, 0.96),
    15: ("Side Top Intake",     "qx", 0.55, 0.18),
    18: ("Side Middle Intake",  "qx", 0.55, 0.50),
    13: ("Side Bottom Intake",  "qx", 0.55, 0.82),
    14: ("Front Top Intake",    "lx", 0.12, 0.18),
    16: ("Front Middle Intake", "lx", 0.12, 0.50),
    17: ("Front Bottom Intake", "lx", 0.12, 0.82),
}

# columns for gravity-style animations (top fan first)
COLUMNS = {
    "front": [14, 16, 17],
    "side":  [15, 18, 13],
    "rear":  [1],
}

# horizontal rows (front fan first) — the 2.0 groups, not drip columns
ROWS = {
    "cold":  [2, 4, 6],   # side-panel cold air intake, under the glass
    "floor": [5, 3],      # floor intakes pointing up
}

# fan face orientation relative to the viewer (default "side")
ORIENT = {2: "face", 4: "face", 6: "face", 3: "floor", 5: "floor"}

STRAND_ORDER = [1, 2, 3, 4, 5, 6, 13, 14, 15, 16, 17, 18]   # sorted channel ids
LED_COUNT = {"qx": 34, "lx": 18}

R_OUTER = 0.11   # outer ring radius in case units
R_INNER = 0.045  # inner ring radius
X_SQUASH = 0.35  # fans viewed edge-on; flatten x spread within a fan

DATUM = 120.0    # first outer-ring LED at 4 o'clock (deg cw from 12)


class Led:
    """One LED: strand position i, fan channel, index within the fan,
    case-space (x, y), ring angle (rad) and radius; outer = on an outer
    ring (the halo) rather than the inner ring lighting the blade disc."""
    __slots__ = ("i", "ch", "idx", "x", "y", "angle", "radius", "outer")

    def __init__(self, i, ch, idx, x, y, angle, radius):
        self.i, self.ch, self.idx = i, ch, idx
        self.x, self.y, self.angle, self.radius = x, y, angle, radius
        self.outer = radius >= 0.06


def _segments(fan_type):
    """[(start_idx, count, radius)] per fan type."""
    if fan_type == "qx":
        return [(0, 12, R_OUTER), (12, 12, R_OUTER), (24, 6, R_INNER), (30, 4, R_INNER)]
    return [(0, 12, R_OUTER), (12, 6, R_INNER)]


def _build():
    leds = []
    for ch in STRAND_ORDER:
        _label, ftype, cx, cy = FANS[ch]
        orient = ORIENT.get(ch, "side")
        for start, count, radius in _segments(ftype):
            step = 360.0 / count
            for k in range(count):
                theta = math.radians(DATUM + step * k + step / 2)
                if orient == "face":      # facing the viewer: full circle
                    x = cx + radius * math.sin(theta)
                    y = cy - radius * math.cos(theta)
                elif orient == "floor":   # pointing up: depth flattens into y
                    x = cx + radius * math.sin(theta)
                    y = cy - radius * math.cos(theta) * X_SQUASH
                else:                     # edge-on side mount
                    x = cx + radius * math.sin(theta) * X_SQUASH
                    y = cy - radius * math.cos(theta)
                leds.append(Led(len(leds), ch, start + k, x, y, theta, radius))
    return leds


LEDS = _build()                          # strand order; LEDS[i].i == i
STRAND_LEN = len(LEDS)                   # 328
FAN_LEDS = {ch: [l for l in LEDS if l.ch == ch] for ch in FANS}
FAN_OUTER = {ch: [l for l in v if l.outer] for ch, v in FAN_LEDS.items()}
FAN_INNER = {ch: [l for l in v if not l.outer] for ch, v in FAN_LEDS.items()}
# fan-center x -> LEDs of every fan in that vertical column
_COLUMN_LEDS = {cx: [l for l in LEDS if abs(FANS[l.ch][2] - cx) <= 0.01]
                for _, _, cx, _ in FANS.values()}


def column_leds(x):
    """LEDs of the fans whose center x is within 0.01 of x."""
    leds = _COLUMN_LEDS.get(x)
    if leds is None:
        leds = _COLUMN_LEDS[x] = [l for l in LEDS if abs(FANS[l.ch][2] - x) <= 0.01]
    return leds
