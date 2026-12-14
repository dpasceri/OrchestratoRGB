"""THEME: its lights. Say the theme's idea here, in a paragraph, before anything else.

THE STARTER. This file is a plain look that keeps every rule the check holds a theme to, so
it is a worked example of the agreement and nothing more: one slow wave of two colours
crossing the room. Draw over all of it. Keep the names the app asks for (`Scene` and its
methods, `Look` and its two) and what each must give; everything else here is yours.

Two halves, one theme:

- `Scene` is the theme on the PC with the twelve fans, and its desk: the fans (render), the
  keyboard, the mouse, the mousepad, the headset stand, the deck's keys and the rings round
  its two knobs (render_kb, render_mouse, render_pad, render_stand, render_deck,
  render_rings), and the case's light strip, its two lit memory sticks and the board's
  three lights (render_case). The engine makes one Scene when the theme is chosen and asks
  it about 95 times a second. Chosen again while that Scene still fades out under another
  theme (within two seconds of being left), it is the same Scene that comes back: one that
  begins with something of its own when chosen may have a `chosen_again(self)`, which the
  engine calls then (docs/ENGINE.md).
- `Look` is the theme on the other PC, whose lights have a map: it is handed every light
  with its place and gives each a colour (orchestratorgb/themes/rig.py, at the top, is the
  whole agreement).

What holds for both (tools/theme.py check says where a file breaks one):

- A colour is (r, g, b), three numbers from 0 to 255, at full brightness. The brightness
  dial, the fade between two themes and Time Warp are the engine's, not a theme's.
- THE SHOW TIME IS THE ONLY CLOCK. Every colour comes from the show time (`frame.show` in a
  Scene, `t` in a Look) and from where the light is. No random numbers drawn while it
  runs, no time.time(), nothing remembered from one frame to the next: a Scene made new
  and asked for second 500 gives exactly what one that has run for 500 seconds gives. That
  is what keeps two PCs in step and lets the previewer show any moment. Chance without
  dice is `hashf(a, b)`: the same number for the same two whole numbers, every time.
  The one exception: render_rings may answer the knobs (`dials`), which are not on the clock.
- No light is ever put out, and no light jumps. Dim, never black; and a thing that appears
  or goes does it over a fifth of a second or more, never in one frame.
- It is quick: all of a frame's painting in well under a thousandth of a second. Work out
  in __init__ whatever does not change with the time.
"""
import math

from .. import kb_looks, stage
from ..anims import DECK_KEYS
from ..looks import PLACES, RING_ANGLE, make_palette
from ...devices import mm700, nightsword, st100

TAU = 2.0 * math.pi

# The theme's colours, as a palette: palette(0.0) its deepest, palette(1.0) its brightest.
# The deck's screen and everything that shows the theme by a plain wash takes this too.
MAIN = (0.0, 200.0, 255.0)
palette = make_palette([(0.0, tuple(0.16 * c for c in MAIN)), (0.62, MAIN),
                        (1.0, tuple(c + 0.32 * (255.0 - c) for c in MAIN))])

WAVE_S = 9.0            # seconds the wave takes to cross its own length
WAVE_MM = 900.0         # its length along the room, front to back


def wave(s, x_mm):
    """0..1 at show time s for a thing x_mm toward the case's front: the one wave everything rides."""
    return 0.5 + 0.5 * math.sin(TAU * (s / WAVE_S - x_mm / WAVE_MM))


def logo(s):
    """The four Corsair logos on the desk (the keyboard's, the mouse's, the pad's, the stand's)
    are one voice: the same colour at the same moment on all four, bold enough to read. What
    they do is the theme's own; here they breathe."""
    return palette(0.70 + 0.25 * math.sin(TAU * s / 6.0))


class Scene:
    """The theme on the PC with the twelve fans, and its desk."""
    palette = staticmethod(palette)

    def __init__(self):
        # every light of the twelve fans with its fan, its ring and its place in millimetres
        # (stage.FanLight): x toward the case's front, y up, z toward the glass
        self.fans = stage.fan_lights()
        self.fan_x = tuple(light.at[0] for light in self.fans)
        # the blades' lights (outer False) are the fan's face and carry a thing's body; the
        # outer ring is its halo
        self.fan_level = tuple(1.0 if not light.outer else 0.8 for light in self.fans)
        # the keyboard: every key as (its place in frame.kb, x, y) in key widths, x from the
        # left edge and y from the F row down (kb_looks.KEYS); the bar above the keys as seven
        # blocks (kb_looks.BAR: (place in frame.kb, x)), the middle one the Corsair logo
        self.keys = kb_looks.KEYS
        self.bar = kb_looks.BAR

    # -- the twelve fans: frame.buf, 328 colours, self.fans[i] is light i ------------------
    def render(self, frame, t, dt):
        s = frame.show
        buf = frame.buf
        for i, x in enumerate(self.fan_x):
            r, g, b = palette(0.25 + 0.6 * wave(s, x))
            k = self.fan_level[i]
            buf[i] = (r * k, g * k, b * k)

    # -- the keyboard: frame.kb, 146 colours ------------------------------------------------
    def render_kb(self, frame, t, dt):
        s = frame.show
        kb = frame.kb
        for slot, x, y in self.keys:
            kb[slot] = palette(0.2 + 0.55 * wave(s, PLACES['keys'][0] + 19.05 * (x - 9.0)) + 0.03 * y)
        for slot, x in self.bar:
            kb[slot] = palette(0.55)
        kb[kb_looks.LOGO] = logo(s)

    # -- the mouse: frame.mouse, four lights (nightsword.FRONT, SCROLL, LOGO, REAR) ----------
    def render_mouse(self, frame, t, dt):
        s = frame.show
        x = PLACES['mouse'][0]
        for led in (nightsword.FRONT, nightsword.SCROLL, nightsword.REAR):
            frame.mouse[led] = palette(0.25 + 0.6 * wave(s, x))
        frame.mouse[nightsword.LOGO] = logo(s)

    # -- the mousepad: frame.pad, three lights (mm700.EDGE its long edge, RIGHT its right end, LOGO)
    def render_pad(self, frame, t, dt):
        s = frame.show
        frame.pad[mm700.EDGE] = palette(0.25 + 0.6 * wave(s, PLACES['pad-edge'][0]))
        frame.pad[mm700.RIGHT] = palette(0.25 + 0.6 * wave(s, PLACES['pad-right'][0]))
        frame.pad[mm700.LOGO] = logo(s)

    # -- the headset stand: frame.stand, nine lights: eight round its foot (st100.BAND, each at
    #    st100.ANGLE[led] turns round it) and the logo on its post (st100.LOGO)
    def render_stand(self, frame, t, dt):
        s = frame.show
        for led in st100.BAND:
            frame.stand[led] = palette(0.45 + 0.3 * math.sin(TAU * (st100.ANGLE[led] - s / 12.0)))
        frame.stand[st100.LOGO] = logo(s)

    # -- the deck's keys: frame.deck_keys, twelve (three across, four down, from the top left).
    #    A theme colours the six of DECK_KEYS (the top row and the third row); most of them
    #    wear a picture over the colour, and the bottom row shows the third row's again.
    def render_deck(self, frame, t, dt):
        s = frame.show
        for key in DECK_KEYS:
            frame.deck_keys[key] = palette(0.35 + 0.4 * wave(s, PLACES['keys'][0] + 30.0 * (key % 3)))

    # -- the rings round the deck's two knobs: frame.rings, the left knob's four lights then
    #    the right's, each at RING_ANGLE[j] turns clockwise from the top. `dials` is the two
    #    knobs (controls.Dial: angle, spin, stir, pressed, level), or empty in a tool.
    def render_rings(self, frame, t, dt, dials):
        s = frame.show
        for knob in range(2):
            for j, a in enumerate(RING_ANGLE):
                frame.rings[4 * knob + j] = palette(0.5 + 0.35 * math.sin(TAU * (a + s / 8.0 + 0.5 * knob)))

    # -- under the glass: the strip on the case's front, the two lit memory sticks, the board
    def render_case(self, s):
        """(strip, (stick, stick), board) at show time s: the strip is 64 colours, of which the
        first 15 show (its first three bend round the power button); each stick five, the
        top one first; the board three, one for each of its lit sections, which fade slowly
        and take a new colour only now and then, so keep them steady."""
        strip = [palette(0.3 + 0.5 * wave(s, 240.0 - 14.0 * i)) for i in range(15)]
        sticks = [[palette(0.4 + 0.08 * i + 0.2 * math.sin(TAU * s / 7.0 + side)) for i in range(5)] for side in range(2)]
        return strip + [strip[-1]] * (64 - len(strip)), sticks, [palette(0.5), palette(0.65), palette(0.8)]


class Look:
    """The theme on a PC whose lights have a map (the other PC)."""

    def __init__(self, lights):
        # `lights`: every light of that PC, in the order it lights them, each a
        # rig.Light(device, kind, ring, index, at, face): its device's name, the device's kind
        # (qx, lx, rx, titan the cooler, cap, a plain fan, the graphics card ...), which ring of
        # the device and its number in it, its place (x, y, z) in that case's millimetres or
        # None where the place is not known, and which face its ring is on
        self.lights = tuple(lights)
        self.x = tuple(light.at[0] if light.at is not None else 0.0 for light in self.lights)

    def frame(self, t, devices=None):
        """The colours at show time t for the lights of the devices named in `devices` (a set
        of names; None for every device), in the order of `lights`. Asked by several threads
        at once, each for its own devices: it keeps nothing between calls."""
        s = float(t)
        return [palette(0.25 + 0.6 * wave(s, x))
                for light, x in zip(self.lights, self.x)
                if devices is None or light.device in devices]
