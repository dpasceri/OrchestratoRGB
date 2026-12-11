"""Not a theme: a check of the monitor's highlights, for the owner's eyes.

White discs on black, each told to be a given number of times the desktop's
white. Where two neighbours look the same, the monitor has run out: that is its
real limit. The plain question is two discs: "is the right one brighter than the
left, or the same?"

    RGB_HDRCHECK=3,6 python3 -m orchestratorgb.screensaver show --scene hdrcheck --headroom 8 --seconds 20

Without RGB_HDRCHECK it shows six (1, 1.5, 2, 3, 4, 6), numbered by the dots under
them. The headroom must be above the brightest disc, or the encode bends it.
"""
import os

from ...engine import Scene

LEVELS = (1.0, 1.5, 2.0, 3.0, 4.0, 6.0)


class HdrCheck(Scene):
    def setup(self):
        asked = os.environ.get('RGB_HDRCHECK', '')
        self.levels = [float(v) for v in asked.split(',') if v.strip()][:6] or list(LEVELS)
        self.program = self.kit.program('discs.frag')
        self.out = self.kit.target()

    def render(self, frame):
        levels = self.levels + [0.0] * (6 - len(self.levels))
        self.kit.draw(self.program, self.out, frame.uniforms(uLevels=('1fv', levels), uCount=len(self.levels)))
        return self.out


SCENE = HdrCheck
