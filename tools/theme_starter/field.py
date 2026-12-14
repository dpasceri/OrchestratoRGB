"""THEME: what it is, as one function of where and when. Say the theme's idea here.

THE STARTER: one slow wave of light crossing the room. Draw over it.

What to keep of its shape: THE THEME IS ONE THING IN THE ROOM, AND THIS FILE IS THAT THING.
Every surface asks it for its own part and none makes up one of its own:

- the lights (look.py): each light's place in the room, from the room table;
- the wallpaper on the monitor (screensaver/): each pixel's place on the glass, where the
  room table has the monitor's picture, worked out in the shader (lib/room.glsl) from the
  numbers below;
- the deck's glass (deck_wallpaper.py): where that glass is.

Places are the room table's (orchestratorgb/themes/room.py: `python3 tools/theme.py room`
makes a PC's): one frame for everything, millimetres, from the middle of the floor under
the first PC's case, +x toward that case's front, +y up, +z toward its glass side. The
time is the show time, the one clock the lights go by: `frame.show` in a Scene, `t` in a
Look, `frame.show` in a wallpaper scene, `show` in the deck's `panel(t, show)`. So a wave
that is on the keyboard now is on the monitor behind it a moment later, and it is the same
wave.

Only numbers and mathematics here: nothing is loaded but `math`, so every one of the
theme's files can load this one.
"""
import math

TAU = 2.0 * math.pi

WAVE_S = 9.0            # seconds the wave takes to cross its own length
WAVE_MM = 900.0         # its length
# the way it runs through the room: toward the first PC's front, a little up, and across the desk away
# from that PC's glass (made one long)
WAVE_WAY = tuple(v / math.hypot(0.80, 0.25, -0.55) for v in (0.80, 0.25, -0.55))


def along(p):
    """How far along the wave's way a place of the room is, in wave lengths."""
    return (p[0] * WAVE_WAY[0] + p[1] * WAVE_WAY[1] + p[2] * WAVE_WAY[2]) / WAVE_MM


def wave(s, far):
    """0..1 at show time s for a place `far` wave lengths along the wave's way (along): the one
    wave everything in the room rides."""
    return 0.5 + 0.5 * math.sin(TAU * (s / WAVE_S - far))
