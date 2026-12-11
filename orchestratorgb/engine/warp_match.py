"""Time Warp's colour on the lights in the case that are not fans: the RAM and
the board's three sections.

While the deck's Time Warp page holds the fans in a colour
(warp_page.py, fanhold.py), both sticks and all three sections stand in that
colour, and go back to the theme's look when the fans do. Nothing else follows
it: the case strip, the keyboard, the mouse, the pad, the stand and the deck
keep the theme.

Only a colour is matched. While the fans hold the theme's picture they show
the theme's own colours, and so do these lights already; off is the theme too.

These lights are not in Time Warp (it is a switch inside a fan), so their
light may move. A Tint keeps them in step with what fanhold does on the fans:

- a colour chosen while the fans move: the fans fade into it over
  fanhold.FADE_IN_S, and so does the tint;
- a colour chosen while they stand still (in another colour, on the theme's
  picture, or resting after a let-go): the fans step on one frame, and so
  does the tint;
- the theme's picture chosen while they stand in a colour: the fans step onto
  it, and the tint is gone in that step;
- off: the fans keep their numbers timewarp.RELEASE_S and fade back over
  fanhold.FADE_OUT_S; the tint rests and fades out with them.

The RAM can fade, and shows the tint as it comes and goes (Tint.over). A
section of the board cannot (about seven changes a second at best,
docs/HARDWARE.md), so it steps, when the fans are half turned (Tint.step).

Each worker keeps a Tint of its own and shows it what the engine says it plays
(Tint.see with telemetry.playing, set whole once a frame), so nothing is shared between
threads but that one value. How bright the colour stands is each light's own
business: its night rule and the brightness set for it through the API stay as
they are, and a light the owner set some other way through the API is left
alone (ram.RamOutput, case_strip.board_wanted).
"""
from . import fanhold, timewarp
from ..themes.looks import smoothstep

HALF = 0.5               # a light that can only step turns when the fans are half turned


def chosen(playing):
    """What the Time Warp page holds, from what the engine says it plays
    (telemetry.playing): (the colour it holds the fans in, or None: nothing
    played yet, Time Warp off, or the theme's picture held; whether it holds
    the fans still at all, in a colour or on the picture)."""
    choice = None if playing is None else playing[3]
    if choice is None:
        return None, False
    if choice[0] != 'color':
        return None, True
    return tuple(float(part) for part in choice[1]), True


class Tint:
    """How much of Time Warp's colour lies over a light, moment by moment. It
    keeps no clock: see() and the readers are handed the time."""

    def __init__(self):
        self.held = None            # what the page holds, as last seen: a colour or None,
        self.still = False          # and whether it holds the fans still at all
        self.last = None            # the last colour it held
        self.colour = None          # the colour that lies over the light once the glide is over,
        self.before = None          # and the one it glides from, while one comes in over another
        self.a = self.b = 0.0       # the share it glides from and to, 0 (the theme) to 1 (the colour)
        self.t0 = self.length = 0.0     # the glide; t0 lies ahead while the fans rest

    def see(self, playing, now):
        """What the engine says it plays at `now` (telemetry.playing). The
        same choice seen again changes nothing."""
        colour, still = chosen(playing)
        if colour == self.held and still == self.still:
            return
        shown, share = self.at(now)
        was, stood = self.held, self.still
        self.held, self.still = colour, still
        if colour is not None:
            self.last = colour
        if colour is None:
            if was is None and not (still and share >= 1.0):
                return                      # the picture taken or let go with no colour standing: the tint goes on as it was
            self.colour = self.before = shown
            if still:                       # the theme's picture: the fans step onto it, the tint goes in that step
                self.a = self.b = self.t0 = self.length = 0.0
            else:                           # off: rest with the fans if it stood whole, then fade out
                self.a, self.b = share, 0.0
                self.t0, self.length = (now + timewarp.RELEASE_S if share >= 1.0 else now), fanhold.FADE_OUT_S
        elif share >= 1.0 or stood:         # the fans stand still: one step
            self.colour = self.before = colour
            self.a = self.b = 1.0
            self.t0 = self.length = 0.0
        else:                               # from what shows, as the fans fade in
            self.colour, self.before = colour, (colour if shown is None or share <= 0.0 else shown)
            self.a, self.b = share, 1.0
            self.t0, self.length = now, fanhold.FADE_IN_S

    def at(self, now):
        """(the colour over the light, its share 0 to 1) at `now`."""
        if now >= self.t0 + self.length:
            return self.colour, self.b
        if now <= self.t0:
            return self.before, self.a
        x = smoothstep((now - self.t0) / self.length)
        p, q = self.before, self.colour
        return (q if p == q else tuple(c + (d - c) * x for c, d in zip(p, q))), self.a + (self.b - self.a) * x

    def over(self, colors, now, k=1.0):
        """`colors` (a light's own look) with the tint laid over them at `now`,
        the tint's colour times k (the light's own dimness)."""
        colour, share = self.at(now)
        if colour is None or share <= 0.0:
            return colors
        r, g, b = (part * k for part in colour)
        if share >= 1.0:
            return [(r, g, b)] * len(colors)
        rest = 1.0 - share
        return [(c[0] * rest + r * share, c[1] * rest + g * share, c[2] * rest + b * share) for c in colors]

    def step(self, now):
        """For a light that cannot fade: the colour it stands in at `now`, or
        None for its own look. It turns when the fans are half turned, and
        takes the colour chosen, never a mix on the way to it."""
        colour, share = self.at(now)
        if colour is None or share < HALF:
            return None
        return self.last
