"""A worked example, not a theme: a dark field, motes that drift on a flow and
leave fading trails, and one slow light. It shows the kit's four tools in use:
a full-screen program, a half-size target for soft things, a pair that feeds on
its own last frame, and instanced sprites placed from a storage buffer.
"""
from ...engine import Scene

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
        kit.draw(self.field, self.soft, u)
        # trails: fade what was there, then add this frame's motes on top
        kit.draw(self.fade, self.trails.back, {**u, 'uLast': self.trails.front})
        kit.draw_instances(self.mote, self.trails.back, MOTES, uniforms=u, blend='add',
                           buffers={0: self.motes})
        self.trails.swap()
        kit.draw(self.join, self.out, {**u, 'uSoft': self.soft, 'uTrails': self.trails})
        return self.out


SCENE = Example
