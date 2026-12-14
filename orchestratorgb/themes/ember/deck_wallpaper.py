"""Ember's wallpaper for the deck's glass, and nothing but pictures.

This file draws. It decides nothing: when the page opens, what a key does and how the
picture is sent to the deck are wallpaper.py's and panel.py's (orchestratorgb/devices/deck).
The whole glass is 720 x 1280. The screen and the twelve keys are thirteen
windows on that one picture. Back always lives at the foot of the left-hand river.

panel(t, show) takes local page time for Ember's own fountain, drifting ash
and rivers. Only an occasional gust comes through from the room on the show
clock. Each call hands back a fresh picture. back_sign() gives the 160 x 160
mask of the arrow, white on black.

The caldera at night. Light from the vent catches the underside of the ash cloud.
Rivers of fire wind down the mountain and cool to black glass in the foreground.
"""
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from ...devices.deck import panel as glass
from .. import room
from .field import Draft, ROAR_LONG, ROAR_SLOT, dot, gust_age, pressure, roar_shape, sub, unit


_SIZE = (glass.W, glass.H)
_SKY = (glass.W, glass.SCREEN[3])
_KEPT = {}
_PATCH = (240, 32)
_MOUTH = (93, 150)  # centre in the fountain's own 192 x 176 picture

# Temperature of the rock, from soot in shadow through the red of the reflected
# light, to the tint of the hottest sparks in Ember's key.
_FIRE = ((0, (3, 1, 4)), (22, (22, 6, 7)), (46, (62, 10, 9)),
         (75, (119, 12, 5)), (108, (190, 20, 1)), (142, (250, 42, 0)),
         (175, (255, 85, 1)), (210, (255, 145, 8)), (234, (255, 190, 44)),
         (255, (255, 230, 137)))


def _temperature(v):
    for (a, ca), (b, cb) in zip(_FIRE, _FIRE[1:]):
        if v <= b:
            return tuple(round(i + (j - i) * (v - a) / (b - a)) for i, j in zip(ca, cb))


_RGB = tuple(zip(*(_temperature(v) for v in range(256))))


def _light(heat):
    return Image.merge('RGB', tuple(heat.point(table) for table in _RGB))


def _noise(n):
    n = (n * 2654435761) & 0xFFFFFFFF
    n ^= n >> 15
    return ((n * 2246822519) & 0xFFFFFFFF) / 0xFFFFFFFF


def _scale(img, gain, bias=0):
    return img.point(lambda v: v * gain + bias)


def _blur(img, r):
    return img.filter(ImageFilter.GaussianBlur(r))


def _ramp(size, stops):
    """Vertical gradient, held at the end colours outside the stops."""
    column = Image.new('L', (1, size[1]), stops[0][1])
    draw = ImageDraw.Draw(column)
    for (a, p), (b, q) in zip(stops, stops[1:]):
        for y in range(a, b):
            draw.point((0, y), fill=round(p + (q - p) * (y - a) / (b - a)))
    draw.line((0, stops[-1][0], 0, size[1]), fill=stops[-1][1])
    return column.resize(size)


def _glow(size, x, y, w, h, strength):
    disc = Image.radial_gradient('L').point(lambda v: strength * max(0, 1 - v / 178) ** 2)
    img = Image.new('L', size)
    img.paste(disc.resize((w * 2, h * 2)), (x - w, y - h))
    return img


def _grain(size, seed):
    w, h = size
    grid = Image.new('L', size)
    grid.putdata([int(_noise(seed * 1777 + i) * 256) for i in range(w * h)])
    return grid


def _cloud(size, seed, dx, dy, octaves=5, decay=0.66):
    """A field of eddies. The finest grain repeats under the larger scales."""
    w, h = size
    weight = 1.0
    total = 0
    for octave in range(octaves):
        nx, ny = max(2, round(w / dx)), max(2, round(h / dy))
        tile = _grain((min(nx, 256), min(ny, 256)), seed + octave)
        field = Image.new('L', (nx, ny))
        for y in range(0, ny, tile.height):
            for x in range(0, nx, tile.width):
                field.paste(tile, (x, y))
        field = field.resize(size, Image.Resampling.BICUBIC)
        total += weight
        cloud = field if not octave else Image.blend(cloud, field, weight / total)
        dx, dy, weight = dx / 2.07, dy / 2.07, weight * decay
    return cloud


def _warp(size, seed, dx, dy, cell):
    """Shared displacement for all the marks on a surface."""
    w, h = size
    cols, rows = math.ceil(w / cell) + 1, math.ceil(h / cell) + 1
    u = _cloud((cols, rows), seed, 5, 6, 3).load()
    v = _cloud((cols, rows), seed + 7, 4, 4, 3).load()
    points = [[(x * cell + (u[x, y] - 127) * dx / 60,
                y * cell + (v[x, y] - 127) * dy / 60)
               for x in range(cols)] for y in range(rows)]
    return [((x * cell, y * cell, (x + 1) * cell, (y + 1) * cell),
             points[y][x] + points[y + 1][x] + points[y + 1][x + 1] + points[y][x + 1])
            for y in range(rows - 1) for x in range(cols - 1)]


def _bend(img, mesh):
    return img.transform(img.size, Image.Transform.MESH, mesh, Image.Resampling.BILINEAR)


def _ridge(points, seed, amplitude):
    """Midpoint subdivision for the far silhouettes."""
    for step in range(8):
        line = [points[0]]
        for i, ((x, y), (u, v)) in enumerate(zip(points, points[1:])):
            if u - x > 1:
                offset = (_noise(seed + 817 * step + i) - 0.5) * amplitude
                line.append(((x + u) // 2, round((y + v) / 2 + offset)))
            line.append((u, v))
        points = line
        amplitude *= 0.64
    return points


def _atmosphere():
    """Backlit ridges, then the shadowed lobes and incandescent edges of the plume."""
    sky = _ramp(_SKY, ((0, 4), (120, 11), (177, 31), (242, 128), (380, 48)))
    veil = _cloud(_SKY, 97, 106, 21, 6, 0.79)
    sky = ImageChops.add(sky, _scale(veil, 0.43, 65), offset=-126)
    sky = ImageChops.add(sky, _glow(_SKY, 324, 174, 427, 273, 57))
    # The underside of each billow sees the vent. The dark upper side occludes
    # the one behind it, even where the two share a bright edge.
    puffs = Image.new('L', _SKY)
    draw = ImageDraw.Draw(puffs)
    for x, y, radius in ((474, -12, 155), (323, 14, 114), (533, 59, 101),
                         (406, 72, 91), (296, 84, 67), (352, 121, 37)):
        for i in range(24):
            a = i * 2.4
            r = radius * (0.25 + 0.18 * _noise(x + i))
            u = x + math.cos(a) * radius * 0.86
            v = y + math.sin(a) * radius * 0.52
            draw.ellipse((u - r, v - r, u + r, v + r), fill=205)
    mist = _cloud(_SKY, 182, 66, 52, 6, 0.78)
    smoke = ImageChops.add(_blur(puffs, 20), _scale(mist, 1.45, -54), offset=-117)
    smoke = _bend(smoke, _warp(_SKY, 149, 12, 9, 7))
    smoke = _blur(smoke, 1.6)
    relief = ImageChops.subtract(smoke, ImageChops.offset(smoke, 1, -6))
    coal = _glow(_SKY, 341, 168, 506, 311, 192)
    ash = ImageChops.add(_scale(mist, 0.41, -54), ImageChops.multiply(
        coal, _scale(_blur(relief, 1.4), 3.5, 26)))
    sky.paste(ash, (0, 0), _scale(smoke, 1.8, -31))
    sky = ImageChops.add(sky, _glow(_SKY, 333, 183, 209, 157, 43))
    for j, profile in enumerate((
            (240, 211, 232, 192, 244, 252, 288, 274, 218, 171, 201, 198, 161),
            (228, 253, 230, 270, 259, 315, 328, 291, 268, 257, 208, 239, 214),
            (245, 257, 293, 316, 341, 343, 370, 349, 313, 297, 293, 260, 229))):
        peaks = _ridge([(i * 60, y) for i, y in enumerate(profile)], 863 * (j + 1), 32)
        shape = Image.new('L', _SKY)
        ImageDraw.Draw(shape).polygon(peaks + [(720, 384), (0, 384)], fill=255)
        haze = _ramp(_SKY, ((190, 49 - 21 * j), (308, 105 - 35 * j), (380, 131 - 39 * j)))
        haze = ImageChops.add(haze, _scale(mist, 0.32), offset=-40)
        rim = ImageChops.subtract(shape, ImageChops.offset(shape, 2, 3))
        sky.paste(ImageChops.add(haze, _blur(_scale(rim, 0.16), 2)), (0, 0), _blur(shape, 0.9))
    return ImageChops.multiply(sky, _ramp(_SKY, ((8, 0), (46, 255))))


# Knots along the currents, in perspective, with the full width at each knot.
# Several branches disappear behind the crags and meet again lower down.
_RIVERS = (
    ((326, 178, 27), (323, 206, 24), (288, 254, 13), (267, 308, 31),
     (216, 356, 30), (177, 415, 58), (118, 465, 33), (99, 519, 66),
     (170, 565, 41), (207, 620, 59), (131, 724, 109), (154, 761, 88),
     (285, 810, 92), (432, 821, 114)),
    ((346, 179, 24), (337, 225, 18), (364, 278, 46), (380, 312, 27),
     (350, 377, 57), (357, 416, 40), (397, 479, 73), (334, 548, 95),
     (316, 581, 141), (338, 626, 122), (362, 714, 144), (432, 805, 147)),
    ((362, 183, 15), (391, 227, 19), (448, 269, 18), (457, 309, 44),
     (504, 351, 24), (593, 419, 67), (606, 481, 38), (543, 529, 84),
     (560, 562, 77), (640, 605, 55), (664, 650, 92), (601, 738, 128),
     (533, 762, 78), (421, 802, 126)),
    ((288, 181, 7), (267, 222, 10), (212, 258, 8), (164, 316, 19),
     (129, 335, 9), (74, 353, 24), (55, 393, 21), (-38, 461, 38)),
    ((373, 180, 10), (400, 209, 8), (432, 236, 10), (486, 274, 13),
     (548, 312, 8), (581, 331, 14), (648, 364, 12), (690, 403, 21), (742, 429, 18)),
    ((316, 196, 9), (292, 227, 8), (252, 246, 12), (242, 282, 21),
     (215, 292, 15), (171, 334, 18), (120, 420, 23), (125, 454, 9)),
    ((369, 274, 15), (424, 324, 17), (441, 369, 22), (481, 417, 35),
     (482, 456, 15), (545, 520, 45)),
    ((271, 285, 10), (299, 330, 18), (264, 397, 23), (207, 494, 35),
     (245, 518, 27), (334, 551, 41)),
    ((-40, 649, 56), (50, 695, 39), (155, 742, 66)),
    ((551, 310, 6), (570, 323, 10), (588, 348, 22), (648, 411, 27), (607, 452, 18)),
    ((381, 788, 153), (511, 811, 170), (614, 883, 158),
     (564, 941, 182), (337, 967, 235), (223, 1024, 166), (320, 1115, 235),
     (515, 1149, 226), (634, 1229, 275), (544, 1410, 330)),
    ((304, 824, 43), (224, 888, 69), (96, 941, 145), (87, 980, 110),
     (245, 1032, 127)),
    ((655, 661, 36), (685, 754, 53), (759, 820, 74)),
    ((489, 981, 38), (553, 1024, 73), (722, 1059, 88)),
)


def _spline(knots):
    """Catmull-Rom through position and width. Keep a normal at each sample."""
    line = []
    controls = (knots[0],) + knots + (knots[-1],)
    for a, b, c, d in zip(controls, controls[1:], controls[2:], controls[3:]):
        n = int(math.dist(b[:2], c[:2]) / 3) + 1
        for i in range(n):
            t = i / n
            line.append(tuple(q + 0.5 * t * (r - p + t * (2*p - 5*q + 4*r - s +
                               t * (3*(q - r) + s - p))) for p, q, r, s in zip(a, b, c, d)))
    line.append(knots[-1])
    path = []
    for i, (x, y, width) in enumerate(line):
        p, q = line[max(0, i - 1)], line[min(i + 1, len(line) - 1)]
        k = width * 0.5 / max(0.1, math.dist(p[:2], q[:2]))
        path.append((x, y, (q[1] - p[1]) * k, (p[0] - q[0]) * k))
    return path


def _channels():
    course = Image.new('L', _SIZE)
    threads = Image.new('L', _SIZE, 128)
    marks = ImageDraw.Draw(threads)
    for j, knots in enumerate(_RIVERS):
        path = _spline(knots)
        water = Image.new('L', _SIZE)
        draw = ImageDraw.Draw(water)
        for i in range(16):
            width = (1.24 - i * 0.075) * (0.68 if j < 3 or j > 9 else 0.77)
            a = [(x + u * width, y + v * width) for x, y, u, v in path]
            b = [(x - u * width, y - v * width) for x, y, u, v in path]
            draw.polygon(a + b[::-1], fill=57 + i * 12)
        course = ImageChops.lighter(course, water)
        for k in range(116):
            seed = j * 873 + k * 7
            start = int(_noise(seed) * len(path))
            section = path[start:start + 8 + int(48 * _noise(seed + 1))]
            side = _noise(seed + 2) * 2.2 - 1.1
            pts = []
            for i, (x, y, u, v) in enumerate(section):
                f = side + 0.06 * math.sin(0.14 * i + k)
                pts.append((x + f * u, y + f * v))
            marks.line(pts, fill=int(255 * _noise(seed + 3)), width=1 + int(2.6 * _noise(seed + 4)))
        # Slender folding lines in the hotter, more viscous foreground.
        if j in (0, 1, 2, 10, 11):
            for k in range(68):
                seed = 181 * j + k
                start = int(_noise(seed + 97) * len(path))
                section = path[start:start + 20 + round(55 * _noise(seed + 54))]
                if section[0][1] < 395:
                    continue
                pts = []
                for i, (x, y, u, v) in enumerate(section):
                    f = 1.28 * _noise(seed + 473) - 0.64 + 0.045 * math.sin(0.12*i + k)
                    pts.append((x + f * u, y + f * v))
                marks.line(pts, fill=232 if k % 4 == 0 else 59, width=1)
    mesh = _warp(_SIZE, 213, 9, 6, 9)
    return _bend(_blur(course, 1.6), mesh), _bend(_blur(threads, 0.6), mesh)


def _project(ground, relief, edge):
    """Look across the height field, near to far. A high ridge hides the
    surface behind it. Cliff faces facing the eye catch less of the skylight.
    """
    w, h = _SIZE
    colour = ground.tobytes()
    lift = relief.tobytes()
    out = bytearray(w * h)
    horizon = []
    for x in range(w):
        last = h
        for y in range(h - 1, edge[x] - 1, -1):
            i = y * w + x
            top = y - lift[i]
            if top >= last:
                continue
            value = colour[i]
            out[top * w + x] = value
            if last > top + 1:
                wall = (2 * value + out[last * w + x]) // 3 if last < h else value
                for j in range(top + 1, last):
                    out[j * w + x] = wall
            last = top
        horizon.append((x, last))
    img = Image.new('L', _SIZE)
    img.putdata(out)
    mask = Image.new('L', _SKY)
    ImageDraw.Draw(mask).polygon(horizon + [(720, 384), (0, 384)], fill=255)
    return img, mask


def _plates():
    """Broken plates of basalt. The difference between the two closest cones
    gives distance to a joint. Larger, flatter faces near the viewer.
    """
    nearest = Image.new('L', _SIZE)
    second = nearest.copy()
    cone = Image.radial_gradient('L').point(lambda v: max(0, 255 - 1.45*v)).resize((96, 96))
    row = 0
    for y, r in ((150, 10), (300, 14), (490, 20), (720, 27), (960, 38), (1170, 51)):
        for v in range(y - r, y + 240, r):
            row += 1
            for i, x in enumerate(range(-r, glass.W + r, r)):
                seed = 317 * row + i * 5
                w = round(r * (1.7 + _noise(seed)))
                h = round(w * (0.33 + 0.43 * _noise(seed + 1)))
                left = x + round(r * _noise(seed + 2)) - w
                top = v + round(r * _noise(seed + 3)) - h
                box = (left, top, left + 2*w, top + 2*h)
                piece = cone.resize((2*w, 2*h), Image.Resampling.BILINEAR)
                current = nearest.crop(box)
                runner = ImageChops.lighter(second.crop(box), ImageChops.darker(current, piece))
                second.paste(runner, box)
                nearest.paste(ImageChops.lighter(current, piece), box)
    joints = ImageChops.subtract(nearest, second)
    return _bend(joints, _warp(_SIZE, 812, 6, 4, 7))


def _basalt(cliffs, course, grit, joints):
    """Oblique light over the ridges. The cracks go cold and the broken
    facets facing the river catch its reflection.
    """
    faces = joints.point(lambda v: min(85, 6*v) + v * 0.85)
    crags = Image.blend(faces, cliffs, 0.57)
    slope = ImageChops.subtract(crags, ImageChops.offset(crags, 2, 3), offset=13)
    surf = _blur(crags, 3)
    glints = ImageChops.subtract(surf, ImageChops.offset(surf, 5, 8), offset=14)
    lit = ImageChops.add(_scale(slope, 1.65), _scale(glints, 2.3))
    light = ImageChops.add(_scale(_blur(course, 14), 1.55), _scale(_blur(course, 51), 0.84))
    bounced = ImageChops.multiply(lit, light)
    stone = ImageChops.add(_scale(lit, 0.10, 1), _scale(bounced, 0.53))
    stone = ImageChops.add(stone, _scale(grit, 0.19), offset=-24)
    return stone


def _mountain():
    course, threads = _channels()
    crags = _cloud(_SIZE, 431, 67, 103, 7, 0.8)
    facets = _cloud(_SIZE, 570, 32, 21, 6, 0.81)
    grit = _cloud(_SIZE, 850, 9, 6, 4, 0.82)
    # Intersecting ridges with sharp crests. A smaller ripple breaks up the
    # reflections on the flats between them.
    strata = crags.point(lambda v: 238 - abs(128 - v) * 3)
    cliffs = Image.blend(strata, _scale(facets, 2.3, -154), 0.41)
    joints = _plates()
    rock = ImageChops.subtract(cliffs, _scale(course, 1.8))
    height = _ramp(_SIZE, ((170, 6), (370, 15), (580, 21), (855, 33),
                           (1020, 43), (1170, 50), (1279, 0)))
    lift = _blur(ImageChops.multiply(_blur(rock, 3.6), height), 1.8)
    stone = _basalt(cliffs, course, grit, joints)
    # The thicker the cooled skin the further the open orange cuts extend
    # into it. Fine streaks of incandescent glass follow the run of the flow.
    channels = ImageChops.add(course, _scale(facets, 0.66, 44), offset=-128)
    channels = ImageChops.add(channels, _scale(grit, 0.26), offset=-32)
    skin = ImageChops.add(_blur(facets, 1.6), _scale(grit, 0.21), offset=-27)
    crust = ImageChops.add(skin, _scale(joints, 0.83), offset=-17)
    cooled = crust.point(lambda v: max(0, (v - 127) * 4.6))
    depth = _ramp(_SIZE, ((180, 103), (460, 174), (920, 235), (1280, 255)))
    hot = _scale(channels, 0.51, 52)
    hot = ImageChops.add(hot, _scale(threads, 0.97), offset=-124)
    hot = ImageChops.subtract(hot, ImageChops.multiply(depth, cooled))
    magma = ImageChops.add(hot, _scale(crags, 0.61), offset=-76)
    # Light grazes the underside of the rafts of cooled glass. A thin
    # red edge separates them from the darker band of wake behind each one.
    rafts = _scale(magma, -4, 373)
    reflected = ImageChops.multiply(_blur(magma, 7), rafts)
    lip = ImageChops.subtract(rafts, ImageChops.offset(rafts, 0, -3))
    shine = ImageChops.multiply(reflected, _scale(lip, 0.62, 45))
    veins = _scale(joints, -17, 122)
    veins = ImageChops.multiply(veins, _scale(cooled, 2, -106))
    glassy = ImageChops.add(_scale(stone, 0.53), _scale(veins, 0.67))
    magma = ImageChops.add(ImageChops.lighter(magma, glassy), shine)
    ground = Image.composite(magma, stone, _scale(channels, 6, -531))
    # A thin lip in front of the vent. The skyline slopes away on both sides.
    rim = _ridge([(0, 359), (57, 344), (133, 304), (187, 272), (238, 225),
                  (272, 207), (284, 183), (306, 187), (328, 189), (357, 190),
                  (382, 183), (392, 193), (411, 207), (455, 244), (531, 296),
                  (608, 331), (678, 352), (720, 371)], 763, 11)
    edge = [v for x, v in rim if x < 720]
    return _project(ground, lift, edge)


def _cinders(heat):
    """Out-of-focus light in the ash behind the summit. The nearest sparks
    and the sharp shower over the crater are drawn separately in motion.
    """
    haze = Image.new('L', _SKY)
    dust = Image.new('L', _SKY)
    draw = ImageDraw.Draw(dust)
    for i in range(293):
        seed = 5 * i + 127
        x = int(720 * _noise(seed))
        y = int(365 * _noise(seed + 1))
        distance = math.hypot((x - 330) * 0.45, y - 160)
        v = round((43 + 91 * _noise(seed + 2)) * max(0, 1 - distance / 209))
        if i % 5:
            draw.point((x, y), fill=v)
        else:
            r = 3 + round(10 * _noise(seed + 4))
            a = _glow((2*r, 2*r), r, r, r, r, round(0.65 * v))
            haze.paste(a, (x - r, y - r))
    firelight = ImageChops.add(haze, _blur(dust, 0.45))
    heat.paste(ImageChops.add(heat.crop(glass.SCREEN), firelight), (0, 0))


def _steam(heat):
    """Pale fumes feather the edges of the runs, lit mostly from below."""
    source = _scale(heat, 2, -171)
    low = _blur(source, 21)
    high = _blur(source, 54)
    jet = ImageChops.add(_scale(ImageChops.offset(low, 4, -34), 1.8),
                         _scale(ImageChops.offset(high, 13, -87), 1.9))
    ash = _cloud(_SIZE, 197, 71, 92, 6, 0.71)
    mist = ImageChops.multiply(jet, _scale(ash, 1.9, -222))
    mist = ImageChops.multiply(mist, _ramp(_SIZE, ((300, 0), (450, 255), (1160, 184), (1190, 0))))
    return ImageChops.screen(heat, _scale(mist, 0.61))


def _volcano():
    sky = _atmosphere()
    land, mask = _mountain()
    land.paste(sky, (0, 0), ImageChops.invert(_blur(mask, 0.55)))
    vent = _glow(_SIZE, 334, 182, 73, 26, 68)
    land = ImageChops.add(land, vent)
    white = _scale(land, 1.8, -146)
    land = ImageChops.add(land, _scale(_blur(white, 5), 0.13))
    land = ImageChops.add(land, _scale(_blur(white, 23), 0.15))
    land = _steam(_blur(land, 0.5))
    _cinders(land)
    return land


def _sign():
    """A left arrow split into the black rock. Keep the arrow's long edges
    slightly rough and carry hairline cracks out from the corners.
    """
    shape = Image.new('L', (480, 480))
    outline = [(26, 80), (79, 34), (80, 64), (115, 66), (136, 71),
               (134, 89), (112, 94), (78, 96), (80, 126)]
    ImageDraw.Draw(shape).polygon([(3*x, 3*y) for x, y in outline], fill=255)
    return _bend(shape, _warp(shape.size, 601, 3, 3, 9)).resize((160, 160), Image.Resampling.LANCZOS)


def back_sign():
    """Back's luminous cut, white on black."""
    if 'sign' not in _KEPT:
        _KEPT['sign'] = _sign()
    return _KEPT['sign'].copy()


def _back(heat):
    left, top, right, bottom = glass.key_box(9)
    sign = back_sign()
    cracks = Image.new('L', sign.size)
    draw = ImageDraw.Draw(cracks)
    for path in (((32, 79), (13, 85), (3, 98)), ((71, 45), (76, 34), (74, 20), (87, 5)),
                 ((70, 114), (64, 134), (57, 136), (50, 151)),
                 ((128, 84), (141, 92), (146, 104), (160, 109)),
                 ((101, 75), (109, 58), (121, 52), (126, 41))):
        for j, (p, q) in enumerate(zip(path, path[1:])):
            draw.line((p, q), fill=235 - 55 * j, width=2 if j < 2 else 1)
        x, y = path[1]
        draw.line(((x, y), (x - 6, y - 6), (x - 8, y - 14)), fill=139)
    fractures = _bend(cracks, _warp(sign.size, 618, 2, 2, 5))
    cut = ImageChops.lighter(sign, _scale(fractures, 0.74))
    stone = heat.crop((left, top, right, bottom))
    stone = ImageChops.add(stone, _scale(_blur(cut, 15), 0.47))
    stone = ImageChops.add(stone, _scale(_blur(cut, 3), 0.87))
    stone = ImageChops.add(stone, _scale(fractures, 0.46))
    bevel = ImageChops.subtract(sign, ImageChops.offset(sign, -2, 3))
    stone = ImageChops.add(stone, _scale(_blur(ImageChops.offset(bevel, 2, -2), 0.72), 0.38))
    core = _scale(_blur(sign, 3), 0.56, 82)
    core = ImageChops.add(core, _scale(_cloud(sign.size, 116, 9, 8, 4), 0.28), offset=-36)
    stone.paste(core, (0, 0), sign)
    heat.paste(stone, (left, top))

    # Convection under the opening in the rock. Leave the rim and the thin
    # fractures fixed so Back holds its silhouette at the lowest ebb.
    centre = stone.crop((40, 32, 136, 128))
    mask = ImageChops.multiply(sign.crop((40, 32, 136, 128)),
                               _glow(centre.size, 45, 47, 59, 51, 255))
    mask = _scale(mask, 2.3)
    drift = _waves(96, 197)
    under = []
    for step in range(96):
        phase = math.tau * step / 96
        x = round(48 + 47 * math.sin(phase * 2))
        y = step * 2
        ripple = drift.crop((x, y, x + 96, y + 96))
        pulse = round(9 * math.sin(phase * 4) + 5 * math.cos(phase * 7))
        seam = ImageChops.add(centre, _scale(ripple, 0.53), offset=-66 + pulse)
        under.append(_light(Image.composite(seam, centre, mask)))
    _KEPT['under'] = under


# The top left of each moving patch, then the direction of the current.
# The patches sit on the deck's strip grid. The stagger lets the river
# breathe all the way down the glass without sending a whole slope at once.
_RUNS = (
    (48, 448, -1, 2), (336, 432, -1, 2), (528, 448, -1, 1),
    (96, 672, -1, 2), (336, 656, 1, 2), (528, 688, -2, 1),
    (96, 896, -2, 1), (336, 896, -2, 1), (528, 880, -1, 1),
    (288, 1104, 2, 1), (528, 1120, 1, 1),
)


def _waves(size, seed):
    tile = _cloud((size, size), seed, 28, 20, 5, 0.72)
    waves = Image.new('L', (size * 3, size * 3))
    for row in range(3):
        strip = tile if row != 1 else tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        for col in range(3):
            patch = strip if col != 1 else strip.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            waves.paste(patch, (col * size, row * size))
    return waves


def _currents(heat):
    """A slow roll of heat behind the cooled skin. Only open lava moves
    at full strength. Faster ripples overtake the main flow.
    """
    runs = []
    size = (96, 112)
    feather = Image.new('L', size)
    ImageDraw.Draw(feather).rounded_rectangle((14, 14, 81, 97), radius=22, fill=255)
    feather = _blur(feather, 5.5)
    for i, (x, y, vx, vy) in enumerate(_RUNS):
        bed = heat.crop((x, y, x + size[0], y + size[1]))
        glow = ImageChops.multiply(feather, _scale(bed, 2.1, -34))
        waves = _blur(_waves(120, 785 + i * 7), 2.1)
        run = []
        steps = 145 + (7 * i) % 21
        for step in range(steps):
            p = step / steps
            dx = round(32 * i - vx * p * 240) % 240
            dy = round(71 * i - vy * p * 240) % 240
            bed_wave = waves.crop((dx, dy, dx + bed.width, dy + bed.height))
            dx = round(106 - vx * p * 480) % 240
            dy = round(63 - vy * p * 480) % 240
            ripple = waves.crop((dx, dy, dx + bed.width, dy + bed.height))
            eddy = Image.blend(bed_wave, ripple, 0.24)
            pulse = round(22 * math.sin(math.tau * 4 * p + i) + 9 * math.sin(math.tau * 7 * p))
            temp = ImageChops.add(bed, _scale(eddy, 1.58, -73), offset=-120 + pulse)
            run.append(_light(Image.composite(temp, bed, glow)))
        runs.append(run)
    return runs


def _flow(img, t):
    for i, ((x, y, _, _), run) in enumerate(zip(_RUNS, _KEPT['runs'])):
        step = math.floor(t * 5 + (5 * i) / len(_RUNS))
        img.paste(run[step % len(run)], (x, y))


def _ejecta():
    """Globs ejected from the vent, in a slow fan. Sample their arcs at
    twice the display resolution, including the trail left on the eye.
    """
    sprays = []
    for n in range(210):
        img = Image.new('L', (384, 352))
        draw = ImageDraw.Draw(img)
        for i in range(215):
            seed = 1234 + 5 * i
            # Different numbers of flights in seven seconds. Faster drops
            # trace shorter arcs under the same gravity.
            flights = 3 + i % 5
            age = (n * flights / 210 + _noise(seed + 1)) % 1
            launch = n / 210 - age / flights
            angle = math.tau * launch
            strength = 0.75 + 0.19 * math.sin(angle * 2) + 0.06 * math.sin(angle * 5)
            lift = strength * (3 / flights) ** 2 * (57 + 79 * _noise(seed + 2))
            fan = _noise(seed + 3) * 2 - 1
            x = 2 * _MOUTH[0] + 2 * (17 + 76 * age) * fan
            y = 2 * _MOUTH[1] - 8 * lift * age * (1 - age) + 5 * fan
            streak = 0.034 * flights / 7
            power = min(1, age * 22) * (1 - age ** 4)
            glow = round(power * (98 + 157 * _noise(seed + 4)))
            width = 2 + (i % 5 == 0) + (i % 17 == 0)
            draw.line((x, y, x - 152 * fan * streak, y + 8 * lift * (1 - 2 * age) * streak),
                      fill=glow, width=width)
        drops = img.resize((192, 176), Image.Resampling.BILINEAR)
        sprays.append(ImageChops.add(drops, _scale(_blur(drops, 2.6), 0.68)))
    return sprays


def _plume(heat):
    """Slow smoke over the vent. Two counter-drifting noise fields curl
    through one another. The bellows light the foot of the rising column.
    """
    size = (192, 176)
    base = heat.crop((240, 32, 432, 208))
    falloff = _ramp(size, ((138, 255), (162, 0)))
    core = ImageChops.multiply(_glow(size, 94, 148, 47, 119, 171), falloff)
    halo = ImageChops.multiply(_glow(size, 96, 107, 96, 115, 161), falloff)
    waves = _waves(192, 343)
    smoke = []
    for n in range(312):
        phase = n / 312
        pulse = math.sin(phase * math.tau * 2) * 26 + math.sin(phase * math.tau * 5) * 13
        x = round(45 + 44 * math.sin(math.tau * phase))
        y = round(phase * 768) % 384
        a = waves.crop((x, y, x + 192, y + 176))
        x = round(235 - 74 * math.sin(math.tau * phase))
        y = round(phase * 384) % 384
        b = waves.crop((x, y, x + 192, y + 176))
        cloud = Image.blend(a, b, 0.4)
        ash = cloud.point(lambda v: (v - 128) * 2.1 + 37 + pulse)
        mist = ImageChops.multiply(halo, ash)
        bright = ImageChops.multiply(core, _scale(a, 1.65, -71 + pulse))
        smoke.append(ImageChops.add(base, ImageChops.add(bright, mist)))
    return smoke


def _vent():
    """Find the mouth of the fountain in the plane of the actual glass."""
    table = room.read()
    surface = room.screens(table).get('deck') if table else None
    if not surface:
        return (), ()
    draft = Draft(table)
    point = surface.at((_PATCH[0] + _MOUTH[0]) / glass.W, (_PATCH[1] + _MOUTH[1]) / glass.H)
    slopes = tuple(dot(unit(sub(point, flue)), surface.right) for _, flue, _ in draft.sources)
    return draft.paths(point), slopes


def _throw(age, paths, slopes, number):
    """One short spurt breaking through the slower seven-second fountain.

    The pressure when a drop was *born* sets its kick. Integrate gravity
    and linear drag in the crosswind, including the length of a 30 Hz
    exposure. Flakes continue their own flight as the gust dies away.
    """
    drops = Image.new('L', (384, 352))
    draw = ImageDraw.Draw(drops)
    start = min(delay for delay, _ in paths)
    dt = age - start
    last = math.floor(dt * 40)
    for i in range(max(0, last-56), last+1):
        key = number * 1973 + i * 11
        birth = start + (i + _noise(key)) / 40
        a = age - birth
        if not 0.0 < a < 1.4:
            continue
        dose = pressure(birth, paths)
        if dose < 0.025:
            continue
        push = sum(slope * gain * roar_shape(birth - delay)
                   for (delay, gain), slope in zip(paths, slopes))
        fan = _noise(key+1)*2 - 1
        size = _noise(key+2)
        drag = 1.42 - 0.62*size
        terminal = 650.0 / drag
        kick = min(491.0, (399 + 109 * _noise(key+3)) * (0.62 + 0.49*dose))
        side = (113 - 26*size)*fan
        breeze = 67*push

        def point(t):
            span = (1 - math.exp(-drag*t)) / drag
            x = _MOUTH[0] + 6*fan + breeze*t + (side-breeze)*span
            y = _MOUTH[1] + terminal*t - (terminal+kick)*span
            return x, y

        x, y = point(a)
        if y >= _MOUTH[1] or not 2 < x < 190:
            continue
        x0, y0 = point(max(0.0, a-1/30))
        rise = min(1.0, (_MOUTH[1]-y)/21, (x-2)/16, (190-x)/16)
        power = min(1.0, 27*a) * (1 - (a/1.4)**2) * rise * dose
        glow = round((207 + 167 * size) * power)
        draw.line((2*x0, 2*y0, 2*x, 2*y), fill=min(255, glow), width=2+round(2*size))
    tiny = drops.resize((192, 176), Image.Resampling.BILINEAR)
    return ImageChops.add(tiny, _scale(_blur(tiny, 2.7), 0.83))


def _fountain(img, t, show):
    """The two layers have different periods so the light keeps changing."""
    spray = _KEPT['spray'][round(t * 30) % 210]
    vapour = _KEPT['plume'][round(t * 30) % 312]
    heat = ImageChops.add(spray, vapour)
    age = gust_age(show)
    paths, slopes = _KEPT['vent']
    if (age is not None and paths and min(delay for delay, _ in paths) < age
            < max(delay for delay, _ in paths) + ROAR_LONG + 1.4):
        strength = pressure(age, paths)
        if strength > 0.0:
            # Back-light only the rolling ash above the rim of the crater.
            ash = ImageChops.multiply(_KEPT['jet'], _scale(vapour, 1.55, 28))
            heat = ImageChops.screen(heat, _scale(ash, 0.55*strength))
        heat = ImageChops.screen(heat, _throw(age, paths, slopes, math.floor(show / ROAR_SLOT)))
    img.paste(_light(heat), _PATCH)


def _spark():
    """A tumbling flake in front of the mountain. A golden tip trails off
    through orange to a dull red. Add the light to what lies behind it.
    """
    size = (20, 24)
    flare = _glow(size, 10, 12, 10, 12, 104)
    trail = _glow(size, 9, 14, 4, 9, 170)
    edge = Image.new('L', size)
    ImageDraw.Draw(edge).polygon(((8, 14), (10, 9), (11, 8), (11, 11)), fill=255)
    spark = ImageChops.add(ImageChops.add(flare, trail), _blur(edge, 0.72))
    return [Image.merge('RGB', (_scale(spark, v / 21), _scale(spark, v / 31),
                                _scale(spark, v / 97))) for v in range(24)]


def _motes(img, t):
    for i in range(5):
        seed = 911 + i * 7
        phase = (t / (4 + 3 * _noise(seed)) + _noise(seed + 1)) % 1
        x = round(93 + 525 * _noise(seed + 2) + 19 * math.sin(i + t * 1.42) + 31 * phase)
        y = round(248 + 237 * i - 244 * phase)
        power = math.sin(phase * math.pi) * (0.83 + 0.17 * math.cos(i + 3.6 * t))
        spark = _KEPT['sparks'][round(23 * power)]
        behind = img.crop((x - 10, y - 12, x + 10, y + 12))
        img.paste(ImageChops.add(behind, spark), (x - 10, y - 12))


def _bake():
    heat = _volcano()
    _back(heat)
    _KEPT['runs'] = _currents(heat)
    _KEPT['plume'] = _plume(heat)
    _KEPT['spray'] = _ejecta()
    _KEPT['sparks'] = _spark()
    _KEPT['vent'] = _vent()
    _KEPT['jet'] = _glow((192, 176), 94, 109, 68, 88, 222)
    _KEPT['base'] = _light(heat)


def panel(t, show):
    """Page time drives the mountain. Show time drives the extra spurt."""
    if 'base' not in _KEPT:
        _bake()
    img = _KEPT['base'].copy()
    _flow(img, t)
    _fountain(img, t, show)
    left, top, _, _ = glass.key_box(9)
    img.paste(_KEPT['under'][int(t * 4) % 96], (left + 40, top + 32))
    _motes(img, t)
    return img
