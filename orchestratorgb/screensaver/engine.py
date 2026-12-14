"""What a screen saver scene is, and what turns its light into the screen's signal.

A scene lives in a folder of its own (a theme's in `themes/<name>/screensaver/`, any
other in `scenes/<name>/`: scene_place) and draws linear light into a float target
every frame (`Scene.render`). The `Renderer` runs it, adds the glow the scene
asked for, and encodes the result: HDR for the window, or an 8-bit picture for
the previews the tools write. Scenes never touch the screen and never know
whether they are being shown or only measured.
"""
import ctypes as C
import importlib
import os
import random
import struct

from . import gl as G
from ..themes import own, room

HERE = os.path.dirname(os.path.abspath(__file__))
NAMES = ('ember', 'beads', 'firefly') + own.having('screensaver')     # ... and this PC's own themes that bring a scene (themes/own.py)
REFERENCE_NITS = 203.0            # the desktop's white: what 1.0 means
PREVIEW_HEADROOM = 3.0            # the previews' limit over that white: a 604-nit monitor's


class Frame:
    """One frame's facts. t: seconds since the scene started (it only grows). dt: seconds
    since the last frame (one refresh on the screen, 1/165 at 165 Hz; the tools may step
    coarser). n: the frame's number. w, h: the picture's size in pixels. headroom: how many
    times brighter than white (1.0) the screen can go. show: the show time of this frame,
    in seconds on the clock the lights go by (the lights' engine.Frame.show, beat.EPOCH):
    what a scene takes from it shows the same moment as the lights round the screen. On
    the monitor it is the app's own clock (show.py asks the app); where nothing says one
    (the app is not running, a test, an off-screen tool without --show) it is `t`."""
    __slots__ = ('t', 'dt', 'n', 'w', 'h', 'headroom', 'show')

    def __init__(self, t, dt, n, w, h, headroom, show=None):
        self.t, self.dt, self.n, self.w, self.h, self.headroom = t, dt, n, w, h, headroom
        self.show = t if show is None else show

    def turn(self, seconds, ahead=0.0):
        """How far the show is through a round that takes `seconds`, 0 to under 1 (`ahead`:
        that many rounds further on). The show time is tens of millions of seconds, which a
        shader's float keeps only to a second or two: a motion on the show's clock is
        handed to a shader as this, worked out here, never as the show time itself."""
        return (self.show / seconds + ahead) % 1.0

    def uniforms(self, **more):
        """The uniforms every shader may declare: uRes, uTime, uDt, uFrame, uHeadroom."""
        return {'uRes': (float(self.w), float(self.h)), 'uTime': float(self.t), 'uDt': float(self.dt),
                'uFrame': int(self.n), 'uHeadroom': float(self.headroom), **more}


# The picture's glass where the PC has no room table (themes/room.py): flat, 900 mm across in the picture's own
# shape, upright, its middle 400 mm over the middle of the room's floor, facing the room's +x. A scene that draws
# by where its glass is then draws the same way, on a glass that is nowhere in particular.
STAND_IN_MM, STAND_IN_UP = 900.0, 400.0


def stand_in(w, h):
    """The stand-in glass for a w x h picture, as a room.Screen."""
    half, high = STAND_IN_MM / 2.0, STAND_IN_MM * h / w
    return room.Screen({'name': 'monitor', 'pc': 'this', 'shape': 'rect', 'pixels': [int(w), int(h)],
                        'grid': [[[0.0, STAND_IN_UP + high / 2.0, half], [0.0, STAND_IN_UP + high / 2.0, -half]],
                                 [[0.0, STAND_IN_UP - high / 2.0, half], [0.0, STAND_IN_UP - high / 2.0, -half]]]})


def glass_of(folder=None):
    """The monitor's picture in this PC's room table (room.Screen), or None: no table, a
    table made before the screens were in it, or one this PC has no monitor in."""
    try:
        return room.screens(room.read(folder)).get('monitor')
    except Exception:                   # a table that cannot be read is no table: the scene draws on the stand-in
        return None


class Bloom:
    """Glow round bright things: the picture blurred at several widths and summed.
    `weights[i]` is how much the i-th width counts (first = tightest, each next one
    twice as wide), so a scene can ask for a tight halo, a wide veil, or both."""

    def __init__(self, ctx, w, h, weights):
        self.ctx, self.weights = ctx, list(weights)
        self.down_program = ctx.program(fs='post/down.frag')
        self.up_program = ctx.program(fs='post/up.frag')
        self.down, self.up = [], []
        for _ in self.weights:
            w, h = max(2, w // 2), max(2, h // 2)
            self.down.append(ctx.target(w, h, 'rgba16f'))
            self.up.append(ctx.target(w, h, 'rgba16f'))

    def run(self, source):
        """Returns a half-size texture: the glow, to be ADDED times an amount."""
        ctx, previous = self.ctx, source
        for i, level in enumerate(self.down):
            ctx.draw(self.down_program, level, {'uSrc': previous, 'uFirst': int(i == 0),
                                                'uTexel': (1.0 / previous.w, 1.0 / previous.h)})
            previous = level.tex
        total = sum(self.weights) or 1.0
        wide = None
        for i in range(len(self.down) - 1, -1, -1):
            uniforms = {'uHere': self.down[i].tex, 'uWeight': self.weights[i] / total, 'uHasWide': int(wide is not None)}
            if wide is not None:
                uniforms.update(uWide=wide, uTexel=(1.0 / wide.w, 1.0 / wide.h))
            ctx.draw(self.up_program, self.up[i], uniforms)
            wide = self.up[i].tex
        return wide

    def delete(self):
        for thing in (self.down_program, self.up_program, *self.down, *self.up):
            thing.delete()


class Kit:
    """Everything a scene builds with. Sizes are in pixels of the picture; `scale`
    makes a target a fraction of it (soft things can be drawn smaller and stay soft)."""

    def __init__(self, ctx, w, h, folder, headroom, seed, options=None, showing=None, glass=None):
        self.ctx, self.w, self.h, self.folder, self.headroom = ctx, w, h, folder, headroom
        self.rng = random.Random(seed)
        self.seed = seed
        self.options = dict(options or {})  # the scene's named switches (see `opt`)
        self.read = set()                   # ... and the names of the ones the scene asked for
        # The showing's own moment, in seconds on a clock the show picks (show.moment), or None. A scene
        # that must not lie on the same pixels every showing starts its slow motion there (firefly's sky).
        # None (the tests, the off-screen tools) gives the scene's one fixed start, the same every run.
        self.showing = showing
        # Where the picture is in the room: the monitor's picture as the PC's room table has it (room.Screen:
        # at(u, v), middle, right, up, out, size, radius), and `placed`, whether that is this PC's own glass
        # (True) or the stand-in every PC without a table is given (stand_in).
        self.placed = glass is not None
        self.glass = glass if glass is not None else stand_in(w, h)
        self._made = []                    # everything built, so a theme switch can free it

    def room(self, **more):
        """The uniforms of lib/room.glsl, which gives a shader roomAt(uv): where a point of the
        picture is in the room, in the frame and the millimetres the lights' places have
        (themes/room.py). Hand them with the frame's own: {**frame.uniforms(), **kit.room()}."""
        glass = self.glass
        return {'uGlassMid': tuple(glass.middle), 'uGlassRight': tuple(glass.right), 'uGlassUp': tuple(glass.up),
                'uGlassOut': tuple(glass.out), 'uGlassSize': tuple(float(v) for v in glass.size),
                'uGlassBend': float(glass.radius), **more}

    def opt(self, name, default):
        """A named switch of the scene: `default` unless a tool was run with `--set name=value`.
        For measuring what one part of a scene costs (`bench ember --set risers=0`); the
        screen saver itself always runs the defaults. A scene asks for its switches as it is
        built, and the tools refuse a name it did not ask for (`unread`)."""
        self.read.add(name)
        return self.options.get(name, default)

    def unread(self):
        """The switches set that the scene has not asked for, sorted: they would change nothing."""
        return sorted(set(self.options) - self.read)

    def _keep(self, thing):
        self._made.append(thing)
        return thing

    def dispose(self):
        for thing in reversed(self._made):
            thing.delete()
        self._made.clear()

    def program(self, fs=None, vs=None, cs=None, defines=None):
        """Shader files from the scene's own folder (or the shared glsl folder)."""
        return self._keep(self.ctx.program(fs=fs, vs=vs, cs=cs, defines=defines, dirs=[self.folder]))

    def _size(self, scale, size):
        return size or (max(1, round(self.w * scale)), max(1, round(self.h * scale)))

    def target(self, scale=1.0, fmt='rgba16f', mips=False, filter=None, wrap='clamp', size=None,
               depth=False, samples=0):
        return self._keep(self.ctx.target(*self._size(scale, size), fmt, mips, filter, wrap, depth, samples))

    def pair(self, scale=1.0, fmt='rgba16f', filter=None, wrap='clamp', size=None):
        return self._keep(self.ctx.pair(*self._size(scale, size), fmt, filter, wrap))

    def texture(self, w, h, fmt='rgba16f', mips=False, filter=None, wrap='clamp', data=None, depth=0):
        return self._keep(self.ctx.texture(w, h, fmt, mips, filter, wrap, data, depth))

    def floats(self, values):
        """Pack numbers for a storage buffer or a float texture."""
        return struct.pack(f'{len(values)}f', *values)

    def buffer(self, size=0, data=None):
        return self._keep(self.ctx.buffer(size, data))

    def bloom(self, weights, scale=1.0):
        w, h = self._size(scale, None)
        return self._keep(Bloom(self.ctx, w, h, weights))

    # the drawing calls, so a scene needs nothing but its kit
    def draw(self, *a, **k): return self.ctx.draw(*a, **k)
    def draw_instances(self, *a, **k): return self.ctx.draw_instances(*a, **k)
    def compute(self, *a, **k): return self.ctx.compute(*a, **k)
    def clear(self, *a, **k): return self.ctx.clear(*a, **k)
    def resolve(self, *a, **k): return self.ctx.resolve(*a, **k)


class Scene:
    """Subclass this in the scene's __init__.py (scene_place) and name the class `SCENE` there.

    setup() builds programs and targets once. render(frame) draws one frame and
    returns the target (or texture) holding it: linear light, sRGB primaries,
    1.0 = the desktop's white, the full picture size, 'rgba16f'.

    BLOOM is how much shared glow the renderer adds on top (0 = none; a scene may
    instead make its own with kit.bloom). BLOOM_WEIGHTS shapes it."""
    BLOOM = 0.0
    BLOOM_WEIGHTS = (1.0, 1.0, 1.0, 1.0, 1.0, 1.0)

    def __init__(self, kit):
        self.kit = kit
        self.setup()

    def setup(self):
        pass

    def render(self, frame):
        raise NotImplementedError


def scene_place(name):
    """Where the scene `name` is: (its module, its folder). A theme's scene (NAMES) is in its
    theme's folder, themes/<name>/screensaver/ (for a theme of this PC's own, that theme's
    folder in the PC's own folder: themes/own.py), and a reworked version of it beside it
    (<name>_next: themes/<name>/screensaver_next/); any other scene is a folder under scenes/."""
    theme = name[:-len('_next')] if name.endswith('_next') else name
    if theme in NAMES:
        folder = 'screensaver' + name[len(theme):]
        mine = own.named(theme)                 # a theme of this PC's own is in the PC's folder
        home = str(mine.folder) if mine is not None else os.path.join(os.path.dirname(HERE), 'themes', theme)
        return f"{__package__.rpartition('.')[0]}.themes.{theme}.{folder}", os.path.join(home, folder)
    return f'{__package__}.scenes.{name}', os.path.join(HERE, 'scenes', name)


def load(name, ctx, w, h, headroom, seed=1, options=None, showing=None, glass=None):
    """Build the scene `name` (scene_place says where it is) for a w x h picture. glass:
    where the picture is in the room (room.Screen); None for the stand-in (Kit)."""
    module = importlib.import_module(scene_place(name)[0])
    return module.SCENE(Kit(ctx, w, h, os.path.dirname(os.path.abspath(module.__file__)), headroom, seed, options,
                            showing, glass))


class Renderer:
    """Runs one scene and encodes its frames. mode: 'hdr' (the PQ signal, 10 bits),
    'sdr' (an 8-bit picture whose highlights roll off: also what the previews are),
    'zones' (brightness bands in false colour) or 'clip' (everything above white cut)."""
    MODES = {'hdr': 0, 'sdr': 1, 'zones': 2, 'clip': 3}

    def __init__(self, ctx, w, h, headroom=PREVIEW_HEADROOM, reference=REFERENCE_NITS, glass=None):
        self.ctx, self.w, self.h, self.headroom, self.reference = ctx, w, h, headroom, reference
        self.glass = glass                # where its pictures are in the room (glass_of), or None: the stand-in (Kit)
        self.encode_program = ctx.program(fs='post/encode.frag')
        self.stats_program = None
        self.scene, self.name, self.bloom = None, None, None
        self.t, self.n = 0.0, 0
        self.show_from = None             # the show time as the scene started, where a tool names one (start)
        self.black = ctx.texture(1, 1, 'rgba16f', data=struct.pack('4f', 0, 0, 0, 0))
        self._last = (self.black, self.black)

    def clear(self):
        """Free the scene (and its glow): a theme switch, before the next one is built."""
        if self.scene is not None:
            self.scene.kit.dispose()
            if self.bloom:
                self.bloom.delete()
            self.scene, self.name, self.bloom, self._last = None, None, None, (self.black, self.black)

    def start(self, name, seed=1, options=None, showing=None, show=None):
        """Build the scene. show: the show time as the scene starts, for a tool that draws a
        moment of the show (each frame's is then that plus the scene's own time); None where
        step is told each frame's, or nothing says one."""
        self.clear()
        self.scene = load(name, self.ctx, self.w, self.h, self.headroom, seed, options, showing, self.glass)
        self.name, self.t, self.n, self.show_from = name, 0.0, 0, show
        self.bloom = (Bloom(self.ctx, self.w, self.h, self.scene.BLOOM_WEIGHTS)
                      if self.scene.BLOOM > 0 else None)
        return self.scene

    def step(self, dt, show=None):
        """Advance the scene by dt seconds and draw its frame (not yet encoded). show: the
        show time of this frame, where the caller has the lights' clock (Frame.show)."""
        self.t += dt
        if show is None and self.show_from is not None:
            show = self.show_from + self.t
        frame = Frame(self.t, dt, self.n, self.w, self.h, self.headroom, show)
        self.n += 1
        drawn = self.scene.render(frame)
        picture = drawn.tex if isinstance(drawn, (G.Target, G.Pair)) else drawn
        self._last = (picture, self.bloom.run(picture) if self.bloom else self.black)
        return picture

    def _post(self, **more):
        picture, glow = self._last
        return {'uScene': picture, 'uBloom': glow, 'uHeadroom': float(self.headroom),
                'uBloomAmount': float(self.scene.BLOOM if self.bloom else 0.0), **more}

    def encode(self, target, mode='sdr', fade=1.0, flip=False):
        """Write the last drawn frame into `target` as the signal `mode` names."""
        self.ctx.draw(self.encode_program, target, self._post(
            uKeepBlack=int(getattr(self.scene, 'KEEP_BLACK', False)),
            uFade=float(fade), uReference=float(self.reference), uMode=self.MODES[mode],
            uLevels=1023.0 if mode == 'hdr' else 255.0, uFlip=int(flip), uFrame=int(self.n)))

    def stats(self):
        """The last frame measured: mean brightness (1.0 = white), the share of the
        picture above white, the share near the screen's limit, and the brightest value."""
        if self.stats_program is None:
            self.stats_program = self.ctx.program(fs='post/stats.frag')
            self.block = 16
            self.stats_target = self.ctx.target(-(-self.w // self.block), -(-self.h // self.block), 'rgba32f')
        self.ctx.draw(self.stats_program, self.stats_target, self._post(uBlock=self.block))
        target = self.stats_target
        raw = (C.c_float * (target.w * target.h * 4))()
        G.gl.glBindFramebuffer(G.FRAMEBUFFER, target.fbo)
        G.gl.glReadPixels(0, 0, target.w, target.h, G.RGBA, G.FLOAT, raw)
        values, pixels = list(raw), self.w * self.h
        return {'mean': sum(values[0::4]) / pixels, 'above_white': sum(values[1::4]) / pixels,
                'near_limit': sum(values[2::4]) / pixels, 'peak': max(values[3::4])}
