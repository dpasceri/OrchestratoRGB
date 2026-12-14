"""Where the twelve fans' lights are, for a theme's scene: one table, asked for.

A scene for a PC with the twelve fans paints `frame.buf`, the fans' 328 lights in the
order they are sent (engine.Frame). `fan_lights()` gives each of those lights with what a
designer needs to paint by place and not by number: which fan it is on, which ring of the
fan, its angle round that ring, and where it is in the case's millimetres (+x toward the
case's front, +y up, +z toward the glass, the floor under the case's middle at 0, 0, 0:
the frame the desk's places are in too, looks.PLACES).

The places are the engine's answer (docs/THEMES.md, "Where the twelve fans' lights are"):
each fan's middle and turn from the 3D page's saved layout, a copy where there is none,
and each light's angle round its ring from linkmap.py: one answer, worked out in one place
(themes/beads/look.py, stood_fans and fan_places, which this asks) and taken by every look
that asks here or asks the room (room.slots).

Plain Python, and nothing here opens a device."""
from collections import namedtuple
from functools import lru_cache

# One light of the fans:
#   i       its place in frame.buf
#   fan     its fan's channel on the hub (linkmap.FANS names each: 1 the rear exhaust, ...)
#   kind    'qx' (two outer rings, front and back, and lights on the hub lighting the blades)
#           or 'lx' (one outer ring and the blades' lights)
#   outer   True on an outer ring (the halo round the fan), False for the lights that light
#           the blades (the fan's face: the canvas)
#   back    True on a QX's rings that face away from its lit face
#   index   its number within its fan
#   angle   round its ring in radians, clockwise from the top as the lit face is seen
#   at      (x, y, z) in the case's millimetres
FanLight = namedtuple('FanLight', 'i fan kind outer back index angle at')


@lru_cache(maxsize=None)
def fan_lights(path=None):
    """Every light of the twelve fans, in the order of frame.buf (fan_lights()[i].i == i).
    `path`: a saved layout of the 3D page to stand the fans by, in place of this PC's."""
    from ..map import linkmap
    from .beads import look as beads
    places = beads.fan_places(beads.stood_fans(path))
    out = []
    for led, at in zip(linkmap.LEDS, places):
        kind = linkmap.FANS[led.ch][1]
        back = kind == 'qx' and (12 <= led.idx < 24 or led.idx >= 30)
        out.append(FanLight(led.i, led.ch, kind, led.outer, back, led.idx, led.angle, at))
    return tuple(out)


def fans(path=None):
    """{fan's channel: its lights, in the fan's own order}."""
    by = {}
    for light in fan_lights(path):
        by.setdefault(light.fan, []).append(light)
    return {fan: tuple(lights) for fan, lights in by.items()}
