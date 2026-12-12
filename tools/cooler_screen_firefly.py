#!/usr/bin/env python3
"""Draws the firefly theme's pictures for the cooler's round screen: the wallpaper's moon, and
what crosses it: the lights' own clouds and veils, wisps of thin cloud, shooting stars.

    python3 tools/cooler_screen_firefly.py                  writes orchestratorgb/themes/firefly/cooler_pictures/ (000.jpg ...,
                                                            loop.json) and orchestratorgb/themes/firefly/cooler_still.jpg
    python3 tools/cooler_screen_firefly.py --out DIR        writes them under DIR instead (DIR/firefly/cooler_pictures/..., DIR/firefly/cooler_still.jpg)
    python3 tools/cooler_screen_firefly.py --sheets DIR     and the sheets to judge them by (round, at 480 and 60 dots)

The moon IS the wallpaper's: the firefly scene's own code builds it (themes/firefly/screensaver:
its `_moon`, its
moon_relief.frag and moon_light.frag, its knobs MOON_LIT, MOON_FACE, SUN_DIR, MOON_RELIEF,
MOON_LOMMEL and the bake's size MOON_BAKE), run here as the scene runs it; the face is then
shown as the scene shows it (its MOON_TINT, MOON_PEAK, its glow AUREOLE centred on the
crescent, its unlit side giving no light of its own) and turned into an 8-bit picture as the
screen saver's own previews are (post/encode.frag's SDR roll-off). What is the screen's own:
the moon's size on the glass; what lies in front of its unlit side (this glass is IPS, its
black a lit grey: the night's deepest blue, and the crescent's glare); the sky round it (the
wallpaper's night, a little lifted, its blue brightest at the moon's edge so the dark disc stands
out against it as the wallpaper's black disc does, and a few stars); and what crosses it: banks
of heaped cloud, dark in their thick parts and silver where they are thin over the crescent;
veils in which the moon swims in its own glow; small thin wisps; shooting stars; and the
opening, the moon brightening with the lights as the night falls on the tower. A cloud's thin
parts glow with the wallpaper's own haze light (scene.frag's lobe round the crescent).

Which picture is what is orchestratorgb/themes/firefly/cooler_screen.py's table (CLIPS): this tool draws what it
says, and the player picks from it by the same table.

It draws on the monitor's own card in its turn (screensaver.tools.take_card, waiting while the
screen saver shows), looks again about once a second while it draws and waits whenever the
screen saver shows (tools.Lookout), each picture a few milliseconds of the card's time with a
pause after it. The same repository gives the same pictures, byte for byte on one graphics
driver; another version of it may round a few pixels at a shadow's edge the other way.
"""
import argparse
import io
import json
import math
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image, ImageChops, ImageDraw, ImageFilter      # noqa: E402

from orchestratorgb.devices import coolerscreen
from orchestratorgb.themes.firefly import look as rig_firefly, cooler_screen as table
from orchestratorgb.map import kinds    # noqa: E402
from orchestratorgb.link.follow import FADE, ROLL                         # noqa: E402
from orchestratorgb.themes.looks import smoothstep                         # noqa: E402
from orchestratorgb.screensaver import gl as G, tools                 # noqa: E402
from orchestratorgb.screensaver.engine import PREVIEW_HEADROOM       # noqa: E402
from orchestratorgb.themes.firefly import screensaver as scene        # noqa: E402

SCENE_DIR = os.path.dirname(os.path.abspath(scene.__file__))
OWN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cooler_screen_firefly')
PICTURES = ROOT / 'orchestratorgb' / 'themes'

SIZE = 480                  # the screen's dots across
DRAWN = 2 * SIZE            # drawn at twice that and brought down (finish.frag)
QUALITY = 86                # JPEG quality: the screen takes Pillow's plain baseline 4:2:0
GLASS_MM = 53.7             # the round of the glass that is seen (the rest of the square never is)
SCREEN_R = 0.5 * GLASS_MM / kinds.KINDS['titan'].rings[0].radius   # the glass's edge, in the radii the lights measure a cloud in

# the screen's own: where the moon hangs and how big, and the sky round it (linear light, 1.0 the desktop's white)
MOON = (0.0, 0.0, 0.785)                # its middle (screen radii from the glass's middle), its radius
SKY_DEEP = (0.0042, 0.0040, 0.068)      # the night away from the moon: the tower's own deep blue (rig_firefly.NIGHT's top)
SKY_GLOW = ((0.012, 0.024, 0.152), 0.13)   # the moon's light in the blue air all round its disc, at its edge; how far it reaches
                                        # (moon radii): the dark disc stands out against it, as the wallpaper's black disc does
STARS = (16.0, 0.35, 0.25, 1.6)         # stars round it: cells across the glass, share of cells with one, brightness, size (dots drawn)
DUSK = (0.0010, 0.0090, 0.0120)         # the last of the dusk, on the sun's side (the scene's TWILIGHT, lifted)
UNLIT = (0.0005, 0.0014, 0.011)         # in front of the moon's unlit side: the night's deepest blue (this glass's black is grey)
GLARE = (0.030, 0.30)                   # the crescent's glare in the air in front of the disc: how much, how far (moon radii)
AUREOLE = tuple(v * k for v, k in zip(scene.AUREOLE, (1.6, 1.0, 1.0, 1.0)))    # the scene's glow round it, a little
                                        # stronger: on this glass it has to carry the light the OLED's contrast gave
BEHIND = (512, 2.5)                     # the crescent's light as a cloud takes it (behind.frag): dots, moon radii it reaches
FORWARD = (0.80, 0.50, 0.25, 0.10)      # how much of it a thin cloud throws forward, spread 1/8, 1/4, 1/2 and 1 moon radius
VEIL_FORWARD = (0.50, 0.90, 1.00, 0.45)  # a veil's finer drops throw it wider: the moon stands in a glow of its own light
CORONA = 1.0                            # and colour the glow's edge, faintly, as a corona does (0: not at all)
CLOUD_WIDE, VEIL_WIDE = 1.6, 1.6        # how much of the wallpaper's haze light (its lobe round the crescent,
                                        # scene.frag's 0.024) a cloud and a veil give where thin
WIND_TILT = 0.17                        # the wind over the moon: right and a little up (as the wallpaper's haze runs)
WISP_LOOK = {'wisps-a': (0.75, 2.0, 0.17), 'wisps-b': (0.80, 2.3, 0.10)}  # each run of wisps: how much of the sky it
                                        # covers at the most, how brightly it takes the moon's light, its wind's tilt
WISP_TURN = 1.6                         # how far wisps change as they go


def linear(rgb8):
    """An sRGB colour 0..255 as linear light."""
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (v / 255.0 for v in rgb8))


class Card:
    """The monitor's card, in our turn, for as long as the `with` lasts. Its `lookout` looks, about
    once a second as pictures are drawn, whether the screen saver has started: with `wait` it waits
    for it to end (the pictures come out the same), without it raises tools.Showing."""

    def __init__(self, wait=True):
        self.wait = wait

    def __enter__(self):
        self.node = tools.take_card('auto', self.wait)
        try:
            self.ctx = G.Context(self.node)
        except Exception:
            tools.card_done(self.node)
            raise
        self.lookout = tools.Lookout('auto', self.wait, self.ctx.finish)
        return self.ctx

    def __exit__(self, *error):
        self.ctx.close()
        tools.card_done(self.node)


class Kit:
    """What the scene's _moon() asks of a scene's kit, and no more. Its two bakes are handed to
    the card in tiles, each finished before the next (the card is reset under a job of about two
    seconds; these are milliseconds, but the desktop draws on this card too)."""
    TILE = 256

    def __init__(self, ctx):
        self.ctx, self.h = ctx, SIZE

    def opt(self, name, default):
        return default                  # the scene's own knobs, never another value

    def program(self, fs=None, vs=None, cs=None, defines=None):
        return self.ctx.program(fs=fs, vs=vs, cs=cs, defines=defines, dirs=[SCENE_DIR])

    def target(self, scale=1.0, fmt='rgba16f', mips=False, filter=None, wrap='clamp', size=None, depth=False, samples=0):
        return self.ctx.target(*size, fmt, mips, filter, wrap, depth, samples)

    def draw(self, program, target, uniforms=None, blend=None):
        for y in range(0, target.h, self.TILE):
            for x in range(0, target.w, self.TILE):
                G.gl.glEnable(G.SCISSOR_TEST)            # (a draw leaves the scissor as it finds it)
                G.gl.glScissor(x, y, min(self.TILE, target.w - x), min(self.TILE, target.h - y))
                self.ctx.draw(program, target, uniforms, blend)
                self.ctx.finish()
                G.gl.glDisable(G.SCISSOR_TEST)


def moon(ctx):
    """The wallpaper's moon, built by the scene's own _moon(): its face lit, and (the level of detail
    to read it at on this glass, how many radii its picture reaches, the middle of its light)."""
    holder = type('Scene', (), {})()
    holder.kit = Kit(ctx)
    face, (_lod, pad, lx, ly) = scene.Firefly._moon(holder)
    texels = scene.MOON_BAKE / (2.0 * pad) / (MOON[2] * 0.5 * DRAWN)       # of its picture to one dot drawn
    return face, (max(0.0, math.log2(texels)), pad, lx, ly)


def dawn_light(k):
    """How much of its light the moon has in picture k of the opening: the lights' own fade to the night at that
    tick's middle (follow.picture, smoothstep), mixed as they mix it, in 8-bit values, so as light about its square."""
    p = (table.CUT + (k + 0.5) / table.RATE - ROLL) / FADE
    return smoothstep(p) ** 2.2


def frame_uniforms(clip, k):
    """What screen.frag draws picture k of a clip with, besides the moon and the sky."""
    u = {'uCloud': (0.0, 0.0, 1.0, 1.0), 'uCloudLook': (0.0, 0.0, 0.0, 0.0), 'uMeteor': (0.0, 0.0, 1.0, 0.0),
         'uDim': 1.0, 'uWide': CLOUD_WIDE}
    if clip.kind in ('cloud', 'veil'):
        c = table.crossing_c(clip, k)
        u['uCloud'] = (table.cloud_x(c), clip.depth * table.fade(c), clip.width, 1.0)
        u['uCloudLook'] = (clip.seed, 2.5 * c, 0.0 if clip.kind == 'cloud' else 1.0, WIND_TILT)
        if clip.kind == 'veil':
            u['uForward'], u['uCorona'], u['uWide'] = VEIL_FORWARD, CORONA, VEIL_WIDE
    elif clip.kind == 'wisps':
        most, wide, tilt = WISP_LOOK[clip.name]
        u['uCloud'] = (table.wisp_x(clip, k), clip.depth * table.wisp_amount(clip, k), clip.width, most)
        u['uCloudLook'] = (clip.seed, WISP_TURN * k / (clip.count - 1), 2.0, tilt)
        u['uWide'] = wide
    elif clip.kind == 'dawn':
        u = frame_uniforms(table.WISPS[0], table.DAWN_FROM + k)
        u['uDim'] = dawn_light(k)
    elif clip.kind == 'meteor':
        u['uMeteor'] = (1.0 if k == 0 else 2.0, k / table.RATE, float(clip.way), clip.seed)
    return u


class Painter:
    """Draws pictures of the screen on the card: (light at DRAWN dots) -> an RGB picture of SIZE."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.face, look = moon(ctx)
        # the crescent's light alone on its disc, wider than the bake, with its mip levels: what a cloud takes
        dots, reach = BEHIND
        self.behind = ctx.target(dots, dots, 'rgba16f', mips=True)
        ctx.draw(ctx.program(fs='behind.frag', dirs=[OWN_DIR]), self.behind,
                 {'uFace': self.face, 'uPad': look[1], 'uReach': reach, 'uDots': float(dots)})
        self.behind.tex.mipmaps()
        radius_lod = math.log2(dots / (2.0 * reach))           # the level at which one of its dots is a moon radius
        self.screen = ctx.program(fs='screen.frag', dirs=[OWN_DIR])
        self.finish = ctx.program(fs='finish.frag', dirs=[OWN_DIR])
        self.light = ctx.target(DRAWN, DRAWN, 'rgba16f')
        self.out = ctx.target(SIZE, SIZE, 'rgba8')
        self.fixed = {'uRes': (float(DRAWN), float(DRAWN)), 'uFace': self.face, 'uLook': look, 'uMoon': MOON,
                      'uTint': scene.MOON_TINT, 'uPeak': scene.MOON_PEAK, 'uAureole': AUREOLE,
                      'uSun': scene.SUN_DIR, 'uSkyDeep': SKY_DEEP, 'uSkyGlow': SKY_GLOW[0], 'uSkyGlowReach': SKY_GLOW[1],
                      'uDusk': DUSK, 'uStars': STARS, 'uDim': 1.0, 'uWide': CLOUD_WIDE,
                      'uScreenR': SCREEN_R, 'uMeteorColour': linear(rig_firefly.METEOR),
                      'uUnlit': UNLIT, 'uGlare': GLARE, 'uBehind': self.behind, 'uBehindAt': (reach, radius_lod),
                      'uForward': FORWARD, 'uCorona': 0.0}

    def picture(self, uniforms):
        ctx = self.ctx
        ctx.draw(self.screen, self.light, {**self.fixed, **uniforms})
        ctx.draw(self.finish, self.out, {'uLight': self.light, 'uTexel': (1.0 / DRAWN, 1.0 / DRAWN),
                                         'uHeadroom': PREVIEW_HEADROOM, 'uOutside': 0.0})
        ctx.finish()
        data, size = ctx.pixels(self.out)
        return Image.frombytes('RGBA', size, data).convert('RGB')


def jpeg(image, quality=QUALITY):
    buf = io.BytesIO()
    image.save(buf, 'JPEG', quality=quality)
    return buf.getvalue()


def draw_all(quality=QUALITY, say=print):
    """Every picture of the table, in order: [(clip, k, the JPEG's bytes)]."""
    made = []
    card = Card()
    with card as ctx:
        painter = Painter(ctx)
        for clip in table.CLIPS:
            for k in range(clip.count):
                card.lookout.clear()
                made.append((clip, k, jpeg(painter.picture(frame_uniforms(clip, k)), quality)))
                time.sleep(0.01)                                   # the desktop draws on this card too
        errors = ctx.errors()
    if errors:
        raise RuntimeError(f'the card reported {errors}')
    say(f'{len(made)} pictures drawn')
    return made


MOST_BYTES, MOST_A_SECOND, MOST_FOLDER = 40_000, 380_000, 8_000_000     # a picture; the rate times the mean; the folder


def write(made, out):
    """The pictures into out/firefly/cooler_pictures/ (NNN.jpg, loop.json) and out/firefly/cooler_still.jpg; anything else of a
    former run there is taken away, so the row is whole. Pictures past the screen's budgets (the
    screen's USB hub carries the fans as well) are refused before anything is written."""
    sizes = [len(data) for _clip, _k, data in made]
    if max(sizes) > MOST_BYTES or table.RATE * sum(sizes) / len(sizes) > MOST_A_SECOND or sum(sizes) > MOST_FOLDER:
        raise RuntimeError(f'past the budgets: {budget(made)}')
    folder = Path(out) / 'firefly' / 'cooler_pictures'
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob('*.jpg'):
        old.unlink()
    for number, (_clip, _k, data) in enumerate(made):
        coolerscreen.packets(data)                                  # (the screen takes it, or this stops here)
        (folder / f'{number:03d}.jpg').write_bytes(data)
    (folder / 'loop.json').write_text(json.dumps({'frames_a_second': table.RATE}) + '\n', encoding='utf-8')
    (Path(out) / 'firefly' / 'cooler_still.jpg').write_bytes(made[table.REST][2])


def budget(made):
    sizes = [len(data) for _clip, _k, data in made]
    mean = sum(sizes) / len(sizes)
    return {'pictures': len(sizes), 'mean bytes': round(mean), 'largest bytes': max(sizes), 'folder bytes': sum(sizes),
            'bytes a second at the rate': round(mean * table.RATE)}


# --- sheets to judge the pictures by ---------------------------------------------------------------
SURROUND = (38, 38, 40)     # the case round the cooler is no black: a dark grey


def jump(a, b):
    """How much one picture changes into the next, as an eye a metre off would see it: both blurred
    a little, then the largest change of any dot (0..255) and the mean change."""
    blur = ImageFilter.GaussianBlur(2.5)
    diff = ImageChops.difference(a.filter(blur), b.filter(blur)).convert('L')
    hist = diff.histogram()
    total = sum(hist)
    return max(i for i, n in enumerate(hist) if n), sum(i * n for i, n in enumerate(hist)) / total


def _round(image, size):
    """A picture at `size` dots through the glass's round, on the dark grey round the cooler."""
    if image.size != (size, size):
        image = image.resize((size, size), Image.LANCZOS)
    mask = Image.new('L', (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    out = Image.new('RGB', (size, size), SURROUND)
    out.paste(image, (0, 0), mask.resize((size, size), Image.LANCZOS))
    return out


def _at60(image, shown=240):
    """What survives at 60 dots across (a metre or more off), shown `shown` dots wide to be looked at."""
    return _round(image, 60).resize((shown, shown), Image.BICUBIC)


def _label(sheet, xy, text):
    ImageDraw.Draw(sheet).text(xy, text, fill=(210, 210, 210))


def _row(images, labels, size, small=True, gap=12):
    w = len(images) * (size + gap) + gap
    h = size + gap * 2 + 14 + ((size // 2 + gap) if small else 0)
    sheet = Image.new('RGB', (w, h), SURROUND)
    for i, (image, label) in enumerate(zip(images, labels)):
        x = gap + i * (size + gap)
        sheet.paste(_round(image, size), (x, gap))
        if small:
            sheet.paste(_at60(image, size // 2), (x + size // 4, size + gap * 2))
        _label(sheet, (x, h - 16), label)
    return sheet


def wallpaper_moon(seconds=2.0, half=150):
    """The wallpaper's own moon as the screen saver draws it (the firefly scene at the monitor's size, its
    SDR preview), cropped round it; and the moon's radius there in dots."""
    rig = tools.Rig('firefly', tools.FULL, card='auto', wait=True, step_hz=30.0)
    try:
        rig.advance_to(seconds)
        x, y = scene.moon_place(seconds)
        h = tools.FULL[1]
        cx, cy = round(tools.FULL[0] / 2 + x * h), round(h / 2 - y * h)
        image = rig.picture('sdr', (cx - half, cy - half, 2 * half, 2 * half))
    finally:
        rig.close()
    return image, scene.MOON_RADIUS * h


def timeline(start, seconds, width=1400):
    """The lights' night against the glass for `seconds` of show time from `start`: the moonlight the
    lights give (rig_firefly.moonlight), and which clip the glass shows, picture by picture."""
    colours = {'rest': (60, 70, 110), 'cloud-narrow': (200, 200, 205), 'cloud-wide': (150, 150, 160),
               'veil': (230, 190, 120), 'wisps-a': (110, 150, 120), 'wisps-b': (90, 130, 100),
               'meteor-to-rear': (140, 200, 255), 'meteor-to-front': (90, 160, 255), 'dawn': (220, 120, 200)}
    owner = {}
    for clip in table.CLIPS:
        for k in range(clip.count):
            owner[clip.first + k] = clip.name
    h = 220
    sheet = Image.new('RGB', (width, h), SURROUND)
    d = ImageDraw.Draw(sheet)
    last = None
    for x in range(width):
        t = start + seconds * x / width
        light = rig_firefly.moonlight(t)
        y = 20 + round((1.0 - light) * 100)
        if last is not None:
            d.line((x - 1, last, x, y), fill=(240, 240, 160))
        last = y
        frame = table.screen_frame(t, None, table.COUNT, table.RATE)
        d.line((x, 140, x, 190), fill=colours[owner[frame]])
    for s in range(0, int(seconds) + 1, 30):
        x = round(s / seconds * width)
        d.line((x, 192, x, 198), fill=(200, 200, 200))
        _label(sheet, (x + 2, 200), f'{s} s')
    _label(sheet, (6, 4), "the lights' moonlight (1 at the top line, cloud dips below it)")
    _label(sheet, (6, 124), 'the glass: blue still moon, greys clouds, amber veil, greens wisps, light blue shooting star')
    return sheet


def sheets(made, folder, say=print):
    folder.mkdir(parents=True, exist_ok=True)
    pictures = [Image.open(io.BytesIO(data)).convert('RGB') for _clip, _k, data in made]
    rest = pictures[table.REST]

    # the still moon, at 480 and at 60 dots
    sheet = Image.new('RGB', (480 + 240 + 48, 480 + 40), SURROUND)
    sheet.paste(_round(rest, 480), (16, 16))
    sheet.paste(_at60(rest), (480 + 32, 16 + 120))
    _label(sheet, (16, 500), 'the still moon (picture 0): at 480 dots, and at 60 (right, shown 4 times as wide)')
    sheet.save(folder / 'rest.png')

    # everything, small
    cols, size = 16, 90
    rows = -(-len(pictures) // cols)
    sheet = Image.new('RGB', (cols * (size + 6) + 6, rows * (size + 18) + 6), SURROUND)
    for i, (image, (clip, k, _data)) in enumerate(zip(pictures, made)):
        x, y = 6 + (i % cols) * (size + 6), 6 + (i // cols) * (size + 18)
        sheet.paste(_round(image, size), (x, y))
        _label(sheet, (x, y + size + 2), f'{i} {clip.name[:9]}')
    sheet.save(folder / 'whole.png')

    # a strip through each clip, and every join measured: a run's ends against the still moon (the opening's
    # last against the wisps it hands on to)
    lines = []
    for clip in table.CLIPS[1:]:
        ks = sorted(set([0] + list(range(0, clip.count, max(1, clip.count // 9))) + [clip.count - 1]))
        _row([pictures[clip.first + k] for k in ks], [f'{clip.name} {k}' for k in ks], 200).save(folder / f'strip-{clip.name}.png')
        steps = [(jump(pictures[clip.first + k], pictures[clip.first + k + 1]), k) for k in range(clip.count - 1)]
        worst = max(steps)
        if clip.kind == 'dawn':
            into = (0, 0.0)                                     # it follows a cut from another theme's picture
            out_of = jump(pictures[clip.first + clip.count - 1],
                          pictures[table.WISPS[0].first + table.DAWN_FROM + table.DAWN_PICTURES])
        else:
            into, out_of = jump(rest, pictures[clip.first]), jump(pictures[clip.first + clip.count - 1], rest)
        lines.append((clip.name, into, out_of, worst))
        a, b = pictures[clip.first + worst[1]], pictures[clip.first + worst[1] + 1]
        joins = [rest, pictures[clip.first], pictures[clip.first + clip.count - 1], rest, a, b]
        diff = ImageChops.difference(a, b).point(lambda v: min(255, v * 4))
        _row(joins + [diff], ['still', 'first', 'last', 'still', f'step {worst[1]}', f'{worst[1] + 1}', 'its change x4'],
             160, small=False).save(folder / f'joins-{clip.name}.png')
    with open(folder / 'joins.txt', 'w', encoding='utf-8') as text:
        text.write('largest change of a dot (0..255) and the mean, both pictures blurred 2.5 dots, between:\n')
        for name, into, out_of, worst in lines:
            text.write(f'{name:16} still -> first {into[0]:3d} ({into[1]:.2f})   last -> next {out_of[0]:3d} ({out_of[1]:.2f})'
                       f'   worst step inside {worst[0][0]:3d} ({worst[0][1]:.2f}) at {worst[1]}\n')
    say((folder / 'joins.txt').read_text(encoding='utf-8'))

    # the opening: what the glass shows from the cut, the theme just chosen (a moment with no cloud of the night then)
    chosen = 27_000_000.0 + 3.0
    cut = lambda chosen: (math.floor((chosen + table.CUT) * table.RATE) + 0.5) / table.RATE     # noqa: E731 (the cut's tick)
    for _ in range(1000):
        if table.screen_frame(cut(chosen), chosen, table.COUNT, table.RATE) == table.BY_NAME['dawn'].first:
            break
        chosen += 7.37
    every = [0, 1, 2, 3, 4, 5, 6, 10, 16, 24, 32, 38]
    shown = [table.screen_frame(cut(chosen) + j / table.RATE, chosen, table.COUNT, table.RATE) for j in every]
    _row([pictures[n] for n in shown], [f'{j / table.RATE:.1f} s: {n}' for j, n in zip(every, shown)], 160).save(folder / 'opening.png')

    # the sync: ten minutes of the lights' night against the glass
    timeline(27_000_000.0, 600.0).save(folder / 'timeline.png')

    # this moon beside the wallpaper's own
    theirs, their_r = wallpaper_moon()
    ours_r = MOON[2] * SIZE / 2
    scale = their_r / ours_r
    small = rest.resize((round(SIZE * scale), round(SIZE * scale)), Image.LANCZOS)
    big = theirs.resize((round(theirs.width / scale), round(theirs.height / scale)), Image.BICUBIC)
    big = big.crop(((big.width - SIZE) // 2, (big.height - SIZE) // 2, (big.width + SIZE) // 2, (big.height + SIZE) // 2))
    side = Image.new('RGB', (16 + theirs.width + 16 + small.width + 32 + SIZE + 16 + SIZE + 16, max(theirs.height, SIZE) + 52), SURROUND)
    side.paste(theirs, (16, 16 + (SIZE - theirs.height) // 2))
    side.paste(_round(small, small.width), (16 + theirs.width + 16, 16 + (SIZE - small.height) // 2))
    x = 16 + theirs.width + 16 + small.width + 32
    side.paste(big, (x, 16))
    side.paste(_round(rest, SIZE), (x + SIZE + 16, 16))
    _label(side, (16, side.height - 18), "the wallpaper's moon (the screen saver's own picture, 2 s in) and the glass's at the"
           " wallpaper's size; then both at the glass's size (the wallpaper's blown up from its 60 dots)")
    side.save(folder / 'beside-wallpaper.png')
    say(f'sheets in {folder}')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--out', default=str(PICTURES), help='the folder that stands for orchestratorgb/themes')
    parser.add_argument('--quality', type=int, default=QUALITY)
    parser.add_argument('--sheets', help='also write the sheets to judge the pictures by into this folder')
    args = parser.parse_args(argv)
    began = time.perf_counter()
    made = draw_all(args.quality)
    if len(made) != table.COUNT:
        raise RuntimeError(f'{len(made)} pictures for a table of {table.COUNT}')
    write(made, args.out)
    print(f'written under {args.out} in {time.perf_counter() - began:.1f} s: {budget(made)}')
    if args.sheets:
        sheets(made, Path(args.sheets))
    return 0


if __name__ == '__main__':
    sys.exit(main())
