"""THEME's wallpaper on the monitor: a scene painted live, every frame, at the monitor's own
size (5120 x 2160) and rate (165 a second), in HDR.

THE STARTER: the project's small worked example, not a theme: a dark field, motes that
drift on a flow and leave fading trails, and one slow light. It shows the kit's four tools
in use: a full-screen program, a half-size target for soft things, a pair that feeds on its
own last frame, and instanced sprites placed from a storage buffer. Draw over all of it,
and add as many shader files beside this one as the scene needs.

What it shows: THE PICTURE HAS A PLACE IN THE ROOM AND THE LIGHTS' CLOCK, so a scene can
take part in what the lights do. The starter's field swells with the wave its lights ride
(field.py), at the same moment, to show that wiring: the shader asks where each pixel is
in the room (`roomAt`, lib/room.glsl, by the kit's `room()` numbers) and how far the show
is through the wave's round (`frame.turn`: the show time is the lights' clock, and a
shader's float cannot hold it, so a round's share is handed instead). On a PC whose room
table has no monitor yet the glass is a stand-in and the scene draws the same way. Whether
a theme's wallpaper joins its lights, and when, is the theme's own. The wallpaper shows
only when the owner starts it: the lights are whole without it, and it without them.

docs/SCREENSAVER.md, "Writing a scene", is the whole agreement: the kit, light and colour
(linear light, 1.0 the desktop's white, true black, up to about three times white for
highlights), time and size (dt-based, measured in picture heights, hours without a visible
loop), and the budget `bench` checks (a median of 4.5 ms a frame at 5120 x 2160).
"""
from ....screensaver.engine import Scene
from ..field import WAVE_MM, WAVE_S, WAVE_WAY

MOTES = 400


class Example(Scene):
    BLOOM = 0.35                               # shared glow on top (0 = none)
    BLOOM_WEIGHTS = (0.2, 0.5, 1.0, 1.0, 0.8, 0.5)

    def setup(self):
        kit = self.kit
        self.field = kit.program('field.frag')            # full-screen, soft: drawn at half size
        self.fade = kit.program('fade.frag')              # last frame's trails, dimmed
        self.mote = kit.program(fs='mote.frag', vs='mote.vert')
        self.join = kit.program('join.frag')
        self.soft = kit.target(scale=0.5)
        self.trails = kit.pair()
        self.out = kit.target()
        # each mote: x, y (0..1 across the picture), size, phase
        rng = kit.rng
        self.motes = kit.buffer(data=kit.floats(
            [v for _ in range(MOTES) for v in (rng.random(), rng.random(), rng.uniform(0.5, 1.6), rng.random())]))

    def render(self, frame):
        kit, u = self.kit, frame.uniforms()
        # the room's wave on the glass: where the glass is, the wave's way and length, and how far the show is
        # through its round
        kit.draw(self.field, self.soft, kit.room(**u, uWaveWay=WAVE_WAY, uWaveMm=WAVE_MM, uWaveTurn=frame.turn(WAVE_S)))
        # trails: fade what was there, then add this frame's motes on top
        kit.draw(self.fade, self.trails.back, {**u, 'uLast': self.trails.front})
        kit.draw_instances(self.mote, self.trails.back, MOTES, uniforms=u, blend='add',
                           buffers={0: self.motes})
        self.trails.swap()
        kit.draw(self.join, self.out, {**u, 'uSoft': self.soft, 'uTrails': self.trails})
        return self.out


SCENE = Example
