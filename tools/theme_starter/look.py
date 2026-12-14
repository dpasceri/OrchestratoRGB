"""THEME: its lights. Say the theme's idea here, in a paragraph, before anything else.

THE STARTER. This file is a plain look that keeps every rule the check holds a theme to, so
it is a worked example of the agreement and nothing more: one slow wave of two colours
crossing the room. Draw over all of it. Keep the names the app asks for (`Scene` and its
methods, `Look` and its two) and what each must give; everything else here is yours.

What it shows: EVERY LIGHT HAS ITS PLACE IN THE ROOM, and a colour is worked out from that
place and the show time. The places come from the room table
(orchestratorgb/themes/room.py: `python3 tools/theme.py room` makes it for a PC), one
frame for everything, millimetres. That is what a theme is written on: mathematics of
place and time, of the designer's own choosing. The starter passes one wave (`wave`, in
field.py, which the wallpaper and the deck's glass ask too) through every light alike, so
that the wiring is plain to read. A theme need not, and most should not: the fans, the
keys, the mouse, the stand and the other PC may each have a life of their own inside the
theme, each must be worth looking at with everything else off, and what they do together,
and when, is the theme's to decide (docs/THEMES.md, "Every part stands by itself").

Two halves, one theme:

- `Scene` is the theme on the PC with the twelve fans, and its desk: the fans (render), the
  keyboard, the mouse, the mousepad, the headset stand, the two light towers, the deck's
  keys and the rings round its two knobs (render_kb, render_mouse, render_pad, render_stand,
  render_towers, render_deck, render_rings), and the case's light strip, its two lit memory sticks and the board's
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

from .. import kb_looks, room, stage
from ..anims import DECK_KEYS
from ..looks import PLACES, make_palette
from ...devices import lt100, mm700, nightsword, st100
from .field import TAU, along, wave

# The theme's colours, as a palette: palette(0.0) its deepest, palette(1.0) its brightest.
# What its own Scene leaves unpainted on the desk is washed in this. What shows the theme by
# a wash from outside this file (the gauges on the deck's screen, the theme's plain picture)
# takes the two colours of theme.toml instead, `key` and `accent`: set both. The last stop
# here is the key's colour made paler, as a starter has nothing better: a red's is pink, an
# orange's yellow. Give the palette real colours of the theme's own.
MAIN = (0.0, 200.0, 255.0)
palette = make_palette([(0.0, tuple(0.16 * c for c in MAIN)), (0.62, MAIN),
                        (1.0, tuple(c + 0.32 * (255.0 - c) for c in MAIN))])


def logo(s):
    """The four Corsair logos on the desk (the keyboard's, the mouse's, the pad's, the stand's)
    are one voice: the same colour at the same moment on all four, bold enough to read. What
    they do is the theme's own; here they breathe."""
    return palette(0.70 + 0.25 * math.sin(TAU * s / 6.0))


def placed(places, slot, count, fallback):
    """Where each of a slot's `count` lights is, as how far along the wave it stands: from
    the room table, and at `fallback` (a place the PC's build gives for the whole device)
    for a light the table has no place for, and on a PC that has made no table yet."""
    known = places.get(slot, ())
    return tuple(along(known[i] if i < len(known) and known[i] is not None else fallback) for i in range(count))


class Scene:
    """The theme on the PC with the twelve fans, and its desk."""
    palette = staticmethod(palette)

    def __init__(self):
        # Where every light is, by where it is painted: places['kb'][i] is the place of
        # frame.kb[i], (x, y, z) in the room's millimetres (x toward the first PC's front, y
        # up, z toward its glass). Worked out once, here: what each light needs of its place.
        places = room.slots()
        # the twelve fans, with which of a fan's lights is which (stage.FanLight): the blades'
        # lights (outer False) are the fan's face and carry a thing's body, the outer ring is its halo
        fans = stage.fan_lights()
        self.fans = tuple((along(light.at), 1.0 if not light.outer else 0.8) for light in fans)
        slots = [slot for slot, _, _ in kb_looks.KEYS] + [slot for slot, _ in kb_looks.BAR]
        self.kb = placed(places, 'kb', max(slots) + 1, PLACES['keys'])
        self.mouse = placed(places, 'mouse', nightsword.LED_COUNT, PLACES['mouse'])
        self.pad = placed(places, 'pad', mm700.LED_COUNT, PLACES['pad-edge'])
        self.stand = placed(places, 'stand', st100.LED_COUNT, PLACES['stand'])
        self.towers = placed(places, 'towers', lt100.LED_COUNT, PLACES['keys'])
        self.deck = placed(places, 'deck_keys', 12, PLACES['keys'])
        self.rings = placed(places, 'rings', 8, PLACES['rings'])
        self.strip = placed(places, 'strip', 15, (240.0, 60.0, 0.0))
        self.sticks = tuple(placed(places, f'ram-{side}', 5, (-50.0, 400.0, -30.0)) for side in range(2))
        # the keyboard's lights by what they are (kb_looks): every key (its place in frame.kb,
        # x, y in key widths), the bar above the keys as seven blocks, the middle one the logo
        self.keys = tuple(slot for slot, _, _ in kb_looks.KEYS)
        self.bar = tuple(slot for slot, _ in kb_looks.BAR)

    # -- the twelve fans: frame.buf, 328 colours, light i of stage.fan_lights() ----------------
    def render(self, frame, t, dt):
        s = frame.show
        buf = frame.buf
        for i, (far, k) in enumerate(self.fans):
            r, g, b = palette(0.25 + 0.6 * wave(s, far))
            buf[i] = (r * k, g * k, b * k)

    # -- the keyboard: frame.kb, 146 colours ------------------------------------------------
    def render_kb(self, frame, t, dt):
        s = frame.show
        kb, far = frame.kb, self.kb
        for slot in self.keys:
            kb[slot] = palette(0.2 + 0.6 * wave(s, far[slot]))
        for slot in self.bar:
            kb[slot] = palette(0.35 + 0.4 * wave(s, far[slot]))
        kb[kb_looks.LOGO] = logo(s)

    # -- the mouse: frame.mouse, four lights (nightsword.FRONT, SCROLL, LOGO, REAR) ----------
    def render_mouse(self, frame, t, dt):
        s = frame.show
        for led in (nightsword.FRONT, nightsword.SCROLL, nightsword.REAR):
            frame.mouse[led] = palette(0.25 + 0.6 * wave(s, self.mouse[led]))
        frame.mouse[nightsword.LOGO] = logo(s)

    # -- the mousepad: frame.pad, three lights (mm700.EDGE its long edge, RIGHT its right end, LOGO)
    def render_pad(self, frame, t, dt):
        s = frame.show
        frame.pad[mm700.EDGE] = palette(0.25 + 0.6 * wave(s, self.pad[mm700.EDGE]))
        frame.pad[mm700.RIGHT] = palette(0.25 + 0.6 * wave(s, self.pad[mm700.RIGHT]))
        frame.pad[mm700.LOGO] = logo(s)

    # -- the headset stand: frame.stand, nine lights: eight round its foot (st100.BAND) and the
    #    logo on its post (st100.LOGO)
    def render_stand(self, frame, t, dt):
        s = frame.show
        for led in st100.BAND:
            frame.stand[led] = palette(0.3 + 0.55 * wave(s, self.stand[led]))
        frame.stand[st100.LOGO] = logo(s)

    # -- the two light towers: frame.towers, 54 lights, 27 a tower (lt100.PER_TOWER), the first
    #    tower's first: a tower's foot (lt100.BASE, one band round its base), then its strip from
    #    the bottom up (lt100.STRIP). Painted only on a PC that has them; without this method
    #    they show a plain wash in the theme's palette.
    def render_towers(self, frame, t, dt):
        s = frame.show
        for j, far in enumerate(self.towers):
            frame.towers[j] = palette(0.3 + 0.55 * wave(s, far))

    # -- the deck's keys: frame.deck_keys, twelve (three across, four down, from the top left).
    #    A theme colours the six of DECK_KEYS (the top row and the third row); most of them
    #    wear a picture over the colour, and the bottom row shows the third row's again.
    def render_deck(self, frame, t, dt):
        s = frame.show
        for key in DECK_KEYS:
            frame.deck_keys[key] = palette(0.35 + 0.4 * wave(s, self.deck[key]))

    # -- the rings round the deck's two knobs: frame.rings, the left knob's four lights then
    #    the right's. `dials` is the two knobs (controls.Dial: angle, spin, stir, pressed,
    #    level), or empty in a tool: the one thing a theme may answer that is not on the clock.
    def render_rings(self, frame, t, dt, dials):
        s = frame.show
        for j, far in enumerate(self.rings):
            frame.rings[j] = palette(0.45 + 0.4 * wave(s, far))

    # -- under the glass: the strip on the case's front, the two lit memory sticks, the board
    def render_case(self, s):
        """(strip, (stick, stick), board) at show time s: the strip is 64 colours, of which the
        first 15 show (its first three bend round the power button); each stick five, the
        top one first; the board three, one for each of its lit sections, which fade slowly
        and take a new colour only now and then, so keep them steady."""
        strip = [palette(0.3 + 0.5 * wave(s, far)) for far in self.strip]
        sticks = [[palette(0.35 + 0.45 * wave(s, far)) for far in stick] for stick in self.sticks]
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
        # each light in the room: room.place() stands a light of this PC's own case where the
        # room table has that case (None for a light with no place, and with no table: then the
        # light's own place in its case, and the middle of the case, serve)
        self.far = tuple(along(room.place(light.at) or light.at or (0.0, 250.0, 0.0)) for light in self.lights)

    def frame(self, t, devices=None):
        """The colours at show time t for the lights of the devices named in `devices` (a set
        of names; None for every device), in the order of `lights`. Asked by several threads
        at once, each for its own devices: it keeps nothing between calls."""
        s = float(t)
        return [palette(0.25 + 0.6 * wave(s, far))
                for light, far in zip(self.lights, self.far)
                if devices is None or light.device in devices]
