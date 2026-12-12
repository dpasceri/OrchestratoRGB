"""The same room and ray paths as Beads, lit by the new rain.

Keep the pool, the pearl pairs, the optics and the limits on hairlines and
highlights together with the original. Only the dye and the drift change.
"""
import math
from pathlib import Path

from .. import screensaver as room


def dye():
    """The lights' mint, ink and rose in the glass. Keep the deep blue
    luminous enough to see the far rows through the beads in front."""
    stops = [(0., (96, 255, 207)), (.19, (0, 230, 215)), (.38, (8, 126, 243)),
             (.55, (58, 43, 212)), (.73, (156, 77, 255)), (.91, (255, 71, 147)),
             (1., (255, 161, 159))]
    colours = [(x, room._oklab(tuple(room._linear(v) for v in c))) for x, c in stops]
    table = []
    for i in range(256):
        t = i / 255
        for (a, left), (b, right) in zip(colours, colours[1:]):
            if t <= b:
                lab = tuple(l + (r - l) * ((t - a) / (b - a)) for l, r in zip(left, right))
                table.extend(max(0., v) for v in room._from_oklab(lab))
                table.append(1.)
                break
    return table


def glide(t, period):
    """An even traverse from -1 to 1 and back, rounding just the last
    few percent at either end so the eye never waits there."""
    x = 1.0 - abs(4.0 * ((t / period + .25) % 1.0) - 2.0)
    if abs(x) <= .94:
        return x
    return math.copysign(.97 - (1.0 - abs(x)) ** 2 / .12, x)


class Rain(room.Beads):
    def setup(self):
        self.kit.folder = str(Path(room.__file__).parent)
        super().setup()
        self.pal.write(self.kit.floats(dye()))
        # Pick the starting phase once. Wrapping a running clock would cut
        # through the middle of every fall. Leave ample room in uTicks.
        if self.kit.showing is not None:
            self.start += self.kit.showing % 86400.0

    def eye(self, t):
        # While x turns, y and z keep moving. Different periods also keep a
        # near bead from repeatedly passing in front of the same far pearl.
        return (self.sway * (.335 * glide(t, 169.) + .062 * math.sin(.022 * t + 1.3)),
                self.sway * .035 * glide(t + 23., 113.),
                self.sway * .093 * glide(t + 47., 237.))


SCENE = Rain
