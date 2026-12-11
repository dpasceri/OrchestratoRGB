"""The monitor key's picture: the curved monitor with a power mark on its glass
and a slow band of light crossing it. It plays while the monitor is awake and
sleeps (dim, grey) while the monitor does. The frame is _screen.py's."""
import math

from . import _screen as m
from ._screen import LOOP_S

POSTER_S = 3.0
MARK = (232, 240, 255)


def _glass(draw, p):
    S = m.S
    draw.rectangle((m._LEFT, m._TOP, m._LEFT + m._W, m._TOP + m._H), fill=(5, 8, 16))
    # a band of light leaning across the glass, off the picture at both ends of the loop
    x = m._LEFT + (1.7 * p - 0.35) * m._W
    for k, level in enumerate((14, 26, 40, 26, 14)):
        left = x + (k - 2) * 6 * S
        draw.polygon(((left, m._TOP + m._H), (left + 6 * S, m._TOP + m._H),
                      (left + 6 * S + 0.35 * m._H, m._TOP), (left + 0.35 * m._H, m._TOP)),
                     fill=(level // 2, round(level * 0.7), level))
    # the power mark: a ring open at the top, and the bar in the opening
    breath = 0.86 + 0.14 * math.sin(m.TAU * p)
    mark = tuple(round(c * breath) for c in MARK)
    cx, cy, r, w = m.CX * S, m.CY * S, 14 * S, round(3.2 * S)
    draw.arc((cx - r, cy - r, cx + r, cy + r), start=-55, end=235, fill=mark, width=w)
    draw.rounded_rectangle((cx - w / 2, cy - r - 3 * S, cx + w / 2, cy - 2 * S), radius=w / 2, fill=mark)


def render(t):
    return m.compose(_glass, 'monitor', t)
