"""Firefly's own picture of a lantern resting above forget-me-nots.

One 720 × 1280 plate under the screen and all twelve key windows. All
the original motion uses page time t. During one exchange a little of
the light from the groves reaches this garden. Only that reflection uses
the common show clock, even if the page opened halfway through a call.
A frame is always a fresh copy. Back is the lower left window.
"""
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from ...devices.deck import panel as glass
from .. import room
from .field import Night, passing_light

BACK = 9
TAU = 2 * math.pi
_KEPT = {}


def _noise(n):
    """0..1, the same for the same n."""
    n = (n * 2654435761) & 0xFFFFFFFF
    n ^= n >> 15
    return ((n * 2246822519) & 0xFFFFFFFF) / 0xFFFFFFFF


def _mix(a, b, t):
    return tuple(round(u + (v - u) * t) for u, v in zip(a, b))


def _shade(colour, k):
    return tuple(min(255, round(c * k)) for c in colour)


def _curve(a, b, c, d, count=32):
    pts = []
    for i in range(count + 1):
        t = i / count
        u = 1 - t
        p, q, r, s = u ** 3, 3 * u * u * t, 3 * u * t * t, t ** 3
        pts.append((a[0]*p + b[0]*q + c[0]*r + d[0]*s, a[1]*p + b[1]*q + c[1]*r + d[1]*s))
    return pts


def _path(a, *points):
    out = [a]
    for i in range(0, len(points), 3):
        out.extend(_curve(out[-1], *points[i:i + 3], count=20)[1:])
    return out


def _dot(draw, x, y, r, colour):
    draw.ellipse((x-r, y-r, x+r, y+r), fill=colour)


def _add(img, light, x, y):
    box = (x, y, x + light.width, y + light.height)
    img.paste(ImageChops.add(img.crop(box), light), box)


def _ramp(size, stops):
    strip = Image.new('RGB', (1, size[1]))
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        for y in range(a, b):
            strip.putpixel((0, y), _mix(ca, cb, (y - a) / (b - a)))
    return strip.resize(size)


def _tint(m, rgb):
    return m.convert('RGB').point([round(i * c / 255) for c in rgb for i in range(256)])


def _pool(w, h, colour, power=2):
    disk = Image.radial_gradient('L').resize((w, h))
    return _tint(disk.point(lambda i: 255 * (max(0, 1 - (i / 178) ** 2)) ** power), colour)


def _bloom(img, x, y, rx, ry, colour, power=2):
    _add(img, _pool(2*rx, 2*ry, colour, power), x-rx, y-ry)


def _air():
    """Three distances of leaf shade and defocused circles of light."""
    size = glass.W, glass.H
    img = _ramp(size, [(0, (7, 14, 52)), (265, (1, 36, 53)), (545, (2, 18, 40)),
                       (778, (2, 37, 51)), (1020, (3, 22, 37)), (1280, (1, 12, 23))])
    for x, y, rx, ry, col in (
            (397, 130, 422, 298, (20, 60, 104)), (80, 78, 282, 299, (6, 19, 57)),
            (45, 481, 313, 311, (3, 46, 62)), (649, 382, 279, 318, (2, 46, 61)),
            (400, 697, 436, 399, (4, 44, 79)), (660, 913, 306, 410, (5, 61, 56)),
            (98, 1001, 370, 360, (3, 51, 66)), (500, 1200, 232, 247, (8, 38, 72))):
        _bloom(img, x, y, rx, ry, col)
    for layer in range(2):
        d = ImageDraw.Draw(img)
        for i in range(25):
            j = 6000 + layer * 220 + i * 6
            x, y = 1100 * _noise(j) - 190, 1700 * _noise(j+1) - 20
            lean = 690 * _noise(j+2) - 345
            height = 630 * _noise(j+3) + 120
            if y-height < 360 and 80 < x+lean < 640:
                continue
            w = 100 * _noise(j+4) + 20
            tip = (x + lean, y-height)
            shape = _curve((x-w, y), (x-w, y-height*.5), (x+lean*.4, y-height*.9), tip)
            shape += _curve(tip, (x+lean*.4, y-height*.76), (x+w, y-height*.48), (x+w, y))
            d.polygon(shape, _mix((1, 6, 21), (0, 52, 61), _noise(j+5)))
        img = img.filter(ImageFilter.GaussianBlur(32 - 14 * layer))
        for i in range(138):
            j = 1000 + layer*520 + i*4
            x, y = int(760*_noise(j)-20), int(1340*_noise(j+1)-30)
            r = int(6 + (60 - layer * 35) * _noise(j+2) ** 2)
            c = ((12, 40, 116), (13, 84, 93), (110, 145, 23), (49, 110, 123))[i % 4]
            if 120 < x < 570 and y < 295:
                continue
            disk = Image.new('L', (4*r, 4*r))
            d = ImageDraw.Draw(disk)
            d.ellipse((r, r, 3*r, 3*r), fill=164, outline=255, width=max(1, r//10))
            disk = disk.filter(ImageFilter.GaussianBlur(r*(.31 if i % 3 else .14)))
            _add(img, _tint(disk, _shade(c, .14 + _noise(j+3)**2 * .73)), x-2*r, y-2*r)
    # Defocused lanterns strung through the gaps in the leaves.
    for x, y, r, k in ((38, 57, 30, .35), (127, 183, 13, .38), (62, 265, 53, .22),
                       (196, 211, 18, .23), (541, 48, 33, .3), (670, 173, 18, .41),
                       (281, 586, 24, .39), (491, 503, 12, .62), (184, 698, 39, .23),
                       (351, 715, 40, .32), (404, 668, 14, .27), (622, 856, 29, .28),
                       (89, 962, 31, .37), (581, 1104, 20, .26), (465, 1249, 42, .36)):
        disk = Image.new('L', (4*r, 4*r))
        _dot(ImageDraw.Draw(disk), 2*r, 2*r, r, 255)
        disk = disk.filter(ImageFilter.GaussianBlur(.26*r))
        _add(img, _tint(disk, _shade((152, 187, 28), k)), x-2*r, y-2*r)
        _bloom(img, x, y, 4*r, 4*r, _shade((45, 97, 8), k))
    return img


def _leaf(img, spine, width, lean, seed, exposure=1.0, dew=None):
    """An arcing blade from point to stem. Draw along the fibres, rolling the
    two faces into the light separately. The upper lip catches the sky.
    """
    path = _curve(*spine, count=84)
    reach = abs(lean) + width + 6
    x0 = int(min(x for x, y in path) - reach)
    y0 = int(min(y for x, y in path) - reach)
    w = int(max(x for x, y in path) + reach) - x0
    h = int(max(y for x, y in path) + reach) - y0
    plate = Image.new('RGBA', (w*2, h*2))
    d = ImageDraw.Draw(plate)
    rows = []
    for i, (x, y) in enumerate(path):
        t = i / 84
        f = (math.sin(t * 2.46) ** .83 + .04*t)
        rows.append((2*(x-x0), 2*(y-y0), 2*lean*f, 2*width*f))
    last = []
    for n in range(141):
        u = n / 140
        pts = [(x + dx*u, y + dy*u) for x, y, dx, dy in rows]
        sheen = .5 + .5*math.cos(u*8.8 + .65)
        k = .24 + .74 * sheen if u < .48 else .2 + .41 * sheen
        k += .63 * math.exp(-((u-.48)*49)**2) + .25 * math.exp(-((u-.945)*19)**2)
        k += _noise(seed+n) * .09 + (.086 if n % 9 == 0 else 0)
        c = _mix((5, 88, 87), (46, 139, 191), max(0, (1-u*3)))
        if last:
            d.polygon(pts + last[::-1], _shade(c, k * exposure))
        last = pts
    for n in range(165):
        j = seed + n*5
        a, u = int(80 * _noise(j)), _noise(j+1)
        b = a + int(4 + 19 * _noise(j+2))
        pts = [(x + dx*u, y + dy*u) for x, y, dx, dy in rows[a:b]]
        d.line(pts, _shade((12, 102, 124), exposure * (.25 + _noise(j+3)*.69) * (1-u*.53)))
    for i, (x, y, dx, dy) in enumerate(rows):
        if 1 < i < 83:
            for n in range(5):
                k = seed+1100+i*15+n*3
                f = _noise(k) ** 2
                _dot(d, x+dx*f, y+dy*f, 1.9*_noise(k+1), _shade((85, 201, 229), exposure*(.22+.78*_noise(k+2)**2)))
    # Reflected strip of sky rolls off at both ends.
    for i in range(84):
        d.line([rows[i][:2], rows[i+1][:2]], _shade((127, 224, 255),
               exposure*(.4+.59*math.sin(math.pi*i/84))), 3)
    plate = plate.resize((w, h), Image.Resampling.LANCZOS)
    # Shade from overlapping leaves further up the stalk.
    band = Image.new('L', (32, 32))
    band.putdata([round(160 + 70*math.sin(i*.22+seed + j*.12) + _noise(seed+i+32*j)*24)
                  for j in range(32) for i in range(32)])
    band = band.resize((w, h), Image.Resampling.BICUBIC)
    surface = ImageChops.multiply(plate.convert('RGB'), band.convert('RGB'))
    img.paste(surface, (x0, y0), plate)
    if dew:
        for index, r, lit in dew:
            x, y = path[index]
            a, b = path[index-1]
            c, d = path[index+1]
            _dew(img, x, y, r, math.atan((d-b)/(c-a or .001)), lit)
        for j in range(25):
            index = int(3+_noise(seed+j)*80)
            x, y = path[index]
            x += lean*.24*_noise(seed+2*j)
            y += width*.18*_noise(seed+2*j)
            radius = int(2 + _noise(seed+j+1)**5 * 3)
            _dew(img, x, y, radius, 0, False)


def _dew(img, x, y, r, angle, lit):
    """A convex drop. An inverted image in the lower bowl, a caustic on
    the leaf and two quite separate reflections on the front surface.
    """
    gold = (215, 255, 63) if lit else (96, 231, 255)
    # Centre it on the normal to the blade. Bend the light onto the far lip.
    size = 2*r
    glow = Image.new('RGB', (4*r, 4*r))
    _bloom(glow, size, size+round(.19*r), 2*r, max(1, round(.6*r)), _shade(gold, .64))
    glow = glow.rotate(-math.degrees(angle), Image.Resampling.BICUBIC)
    _add(img, glow, round(x)-size, round(y)-size)
    x = round(x+.77*r*math.sin(angle))
    y = round(y-.77*r*math.cos(angle))
    rad = 2*r
    n = 2*rad+1
    drop = Image.new('RGBA', (n, n))
    px = drop.load()
    for j in range(n):
        v = (j-rad)/rad
        for i in range(n):
            u = (i-rad)/rad
            q = u*u + v*v
            if q > 1:
                continue
            z = math.sqrt(1-q)
            # The image of a bank of leaves against a bright opening.
            s = v + .27*u + .12*math.sin(4*u) + .035*math.sin(16*u) - .06
            sky = max(0, min(1, s*8)) * (.7 + .3*math.cos(4*u))
            light = math.exp(-((u-.27)**2*5 + (v-.7)**2*33))
            rim = max(0, 1-z)**3 * (1.2-.7*v)
            glint = math.exp(-((u+.39)**2*35 + (v+.53)**2*67 + 44*(u+.39)*(v+.53)))
            sky += .18*math.exp(-((v+.68)/.24)**2)
            glare = math.exp(-((z-.34)/.19)**2)*max(0, -v+.22*u)
            c = _mix((1, 9, 24), (18, 79, 143), sky)
            px[i, j] = tuple(min(255, int(col + (light+.58*rim)*ref + 255*glint + 105*glare))
                             for col, ref in zip(c, gold)) + (244,)
    d = ImageDraw.Draw(drop)
    _dot(d, rad*.76, rad*.32, rad*.065, (247, 255, 255))
    _dot(d, rad*.46, rad*.53, rad*.115, (253, 255, 236))
    d.arc((rad*.085, rad*.085, rad*1.915, rad*1.915), 38, 110, fill=_shade(gold, .95), width=max(1, rad//20))
    _dot(d, rad*1.54, rad*.61, rad*.042, (180, 230, 255))
    drop = drop.resize((2*r, 2*r), Image.Resampling.LANCZOS)
    img.paste(drop, (x-r, y-r), drop)


def _flower(img, x, y, radius, angle, tilt, exposure):
    """Five overlapping lobes, radially pleated, with a ring of pollen."""
    r = 3*radius
    patch = Image.new('RGBA', (r*2, r*2))
    d = ImageDraw.Draw(patch)
    for i in range(5):
        a = angle + TAU * i/5
        ca, sa = math.cos(a), math.sin(a)
        length = r * (.79 + .19*_noise(x+i))
        skew = .28*_noise(y+i) - .14
        def petal(u, v):
            return (r + length*(ca*u - sa*v), r + tilt*length*(sa*u + ca*v - .12*v*v))

        def section(f):
            v = f*1.97
            q = .50*math.sin(v) + skew
            p = .57 + .42*math.cos(v) - .05*math.exp(-((f+skew)*10)**2) + .013*math.sin(18*f+i*3)
            return _curve(petal(0, 0), petal(.22, q*.27), petal(.34 + .62*p, q*1.3), petal(p, q), 21)

        prev = section(-1)
        for j in range(1, 69):
            f = j/34 - 1
            edge = section(f)
            k = (.82 + .17*math.cos(f*5 + i*2) + .07*math.sin(f*27+i) + .06*_noise(i*400+j))
            k *= exposure*(.86 - sa*.16)
            for n in range(21):
                u = n/20
                shine = math.exp(-((u-.83+f*.28)/.28)**2)
                c = _mix((20, 38, 103), (60, 128, 242), u**.8)
                c = _mix(c, (129, 205, 255), shine*.54)
                c = _mix(c, (173, 239, 255), math.exp(-((u-.37)/.18)**2 - f*f*26))
                d.polygon([prev[n], edge[n], edge[n+1], prev[n+1]], _shade(c, k))
            d.line([prev[-1], edge[-1]], _shade((164, 221, 255), k*1.12), max(1, r//59))
            prev = edge
        for j in range(13):
            f = _noise(y+i*51+j) * 1.4 - .7
            d.line(section(f)[6:int(10+10*_noise(i*51+j))], _shade((115, 175, 255), exposure*.71), 1)
    _dot(d, r, r, r*.20, _shade((14, 26, 49), exposure))
    for j in range(5):
        a = TAU*j/5 + angle
        u, v = r*(1+.172*math.cos(a)), r*(1+.172*tilt*math.sin(a))
        _dot(d, u, v, r*.099, _shade((206, 128, 27), exposure))
        _dot(d, u, v-.021*r, r*.087, _shade((253, 194, 46), exposure))
        _dot(d, u-r*.008, v-r*.054, r*.051, _shade((255, 244, 148), exposure))
    for j in range(124):
        a = j*2.4
        rad = _noise(x+2*j)**.67*.29
        u, v = r*(1+rad*math.cos(a)), r*(1+rad*tilt*math.sin(a))
        _dot(d, u, v, r*.018, _shade((255, 234, 133), exposure*(.35+_noise(x+2*j+1))))
    patch = patch.resize((radius*2, radius*2), Image.Resampling.LANCZOS)
    img.paste(patch, (x-radius, y-radius), patch)


def _garden():
    img = _air()
    for curve, width, lean in (
            (((261, 542), (168, 555), (57, 667), (-30, 981)), 20, 66),
            (((440, 816), (532, 641), (666, 580), (755, 599)), 63, 18),
            (((101, 730), (346, 996), (152, 1205), (492, 1308)), 32, -78),
            (((567, 945), (543, 1054), (685, 1214), (734, 1366)), 54, -88),
            (((653, 370), (621, 236), (674, 123), (754, 72)), 70, 12)):
        _leaf(img, curve, width, lean, 478, .48)
    for petals in ((233, 454, 42), (116, 470, 41), (649, 665, 74),
                   (298, 1140, 51), (210, 1302, 91)):
        _flower(img, *petals, 1.3, .85, .62)
    img = img.filter(ImageFilter.GaussianBlur(3.7))

    # Hooked stems behind the flowers and buds.
    stems = Image.new('RGBA', (2*glass.W, 2*glass.H))
    stroke, fill, dab = _brush(stems, 0, 0, 2)
    for path in (_curve((-35, 1034), (243, 735), (-14, 602), (178, 489)),
                 _curve((742, 1091), (638, 942), (718, 786), (535, 704)),
                 _curve((196, 1358), (248, 1102), (405, 1277), (465, 1113)),
                 _curve((104, 921), (296, 833), (360, 777), (396, 714))):
        for w, col in ((10, (1, 14, 22)), (8, (5, 34, 41)), (6, (7, 60, 59)),
                       (3, (14, 85, 82)), (1, (56, 133, 135))):
            stroke([(x+w*.30, y+w*.30) for x, y in path], col, w)
    stems = stems.resize(img.size, Image.Resampling.LANCZOS)
    img.paste(stems, (0, 0), stems)
    d = ImageDraw.Draw(img)
    for x, y, r in ((402, 702, 10), (428, 1127, 10),
                    (97, 552, 19), (601, 714, 22), (321, 1181, 15)):
        for i in range(r):
            _dot(d, x, y-i*.54, r-i, _mix((1, 26, 45), (99, 178, 233), i/r))
        for j in range(3):
            d.line([(x+r*(j-1)*.3, y+r*.8), (x+r*(j-1)*.88, y-r*.25)],
                   (22, 102, 89), max(1, r//6))

    # In-focus layer winds from right to left through the windows.
    for i, (curve, width, lean, k, drops) in enumerate((
            (((482, 394), (482, 770), (695, 813), (741, 1224)), 8, 67, .55, None),
            (((429, 489), (390, 732), (150, 803), (-43, 1074)), 51, 13, .69, None),
            (((20, 637), (128, 619), (218, 820), (398, 1312)), 17, -57, .88, None),
            (((281, 736), (124, 696), (42, 798), (-48, 896)), 68, 6, 1.02,
             ((26, 28, True), (38, 8, False))),
            (((419, 844), (600, 846), (592, 685), (777, 603)), 46, 34, .97, None),
            (((514, 833), (301, 957), (275, 1175), (-70, 1304)), 62, 60, 1.12,
             ((27, 25, False), (21, 8, False))),
            (((121, 1024), (255, 1071), (325, 1100), (389, 1330)), 46, -64, .86, None),
            (((464, 1178), (582, 962), (719, 1007), (780, 839)), 71, 38, .99, None),
            (((483, 975), (598, 891), (711, 928), (761, 754)), 43, 25, .98,
             ((31, 17, True), (41, 9, False))),
            (((62, 408), (331, 211), (578, 167), (710, 602)), 117, -45, 1.09,
             ((14, 12, True), (54, 8, False), (61, 24, False), (70, 7, False))))):
        _leaf(img, curve, width, lean, 1725*i+51, k, drops)

    # Water on the face, rather than the lip, of the steeply tilted blade.
    _dew(img, 611, 491, 21, .29, False)
    _dew(img, 631, 521, 7, .32, False)
    _dew(img, 595, 451, 5, .3, False)

    for petals in ((70, 576, 53, .4, .74, .72), (181, 481, 43, 2.5, .67, .95),
                   (123, 527, 62, .2, .93, 1.08), (631, 787, 47, 2, .65, .82),
                   (377, 737, 35, 1.1, .68, .86), (405, 706, 21, .7, .83, .74),
                   (564, 718, 80, -.6, .85, 1.15), (450, 1115, 52, 1, .61, .86),
                   (397, 1193, 59, .71, .91, .9), (329, 1145, 68, .97, .72, 1.07)):
        _flower(img, *petals)
    for x, y, r in ((123, 527, 44), (564, 718, 53), (329, 1145, 47), (397, 1193, 34)):
        _bloom(img, x, y, r, r, (28, 19, 0))
    return img


def _brush(img, x0, y0, scale):
    """Pen, filled contour and round dab in glass coordinates."""
    d = ImageDraw.Draw(img)

    def pts(points):
        return [(round((x-x0)*scale), round((y-y0)*scale)) for x, y in points]

    def stroke(path, colour, width=1):
        d.line(pts(path), colour, max(1, round(width*scale)), joint='curve')

    def fill(path, colour):
        d.polygon(pts(path), colour)

    def dab(x, y, r, colour):
        _dot(d, (x-x0)*scale, (y-y0)*scale, r*scale, colour)
    return stroke, fill, dab


def _wing(img, far):
    """The folded fan of the flight wing, its ribs and cross veins. The two
    membranes are transparent even where they overlap.
    """
    stroke, fill, dab = _brush(img, 144, 0, 3)
    if far:
        root = (388, 177)
        rim = _path(root, (356, 145), (303, 53), (315, 31),
                    (327, 9), (361, 27), (372, 56), (388, 85), (375, 133), root)
        tint = (86, 137, 220)
    else:
        root = (383, 176)
        rim = _path(root, (335, 162), (192, 119), (170, 75),
                    (151, 38), (206, 29), (260, 48), (324, 70), (357, 125), root)
        tint = (81, 158, 224)
    fill(rim, tint + (66,))
    # Graded interference colours follow the curved corrugations. The veins
    # follow those same curves, branching at the outer third of the wing.
    ribs = []
    for i in range(1, 60):
        x, y = rim[i]
        rib = _curve(root,
                     (root[0]+.32*(x-root[0]), root[1]+.42*(y-root[1])),
                     (x+.3*(root[0]-x), y+.19*(root[1]-y)), (x, y))
        if ribs:
            prev = ribs[-1]
            for k in range(32):
                p = math.exp(-((k-19 + 4*math.cos(i*.14))/4.7)**2)
                sheen = .5+.5*math.sin(i*1.27+k*.12)
                colour = _mix(tint, (145, 254, 243), p)
                colour = _mix(colour, (198, 151, 251), .38*math.exp(-((k-25+i*.09)/3.4)**2))
                fill([prev[k], rib[k], rib[k+1], prev[k+1]],
                     colour + (round(37+43*sheen+88*p*sheen),))
        ribs.append(rib)
    indices = (11, 16, 19, 23, 26, 30, 35, 39, 44, 49)
    for i, a in enumerate(indices):
        path = ribs[a]
        if i:
            b = indices[i-1]
            prev = ribs[b]
            for k in (16+i % 4, 23-i % 3, 27+i % 2):
                vein = _curve(prev[k], ribs[b+1][k+2], ribs[a-1][k], path[k+1])
                stroke(vein, (27, 72, 123, 146), .5)
                stroke([(x, y-.4) for x, y in vein], (202, 251, 255, 136), .33)
            stroke(_curve(path[22], path[26], ribs[a-1][29], ribs[a-2][-1]),
                   (26, 59, 82, 177), .55)
        stroke(path, (16, 51, 72, 192), 1.16)
        stroke([(x, y-.6) for x, y in path], (164, 233, 255, 179), .51)
    stroke(rim, (148, 212, 251, 197), 1.05)
    stroke(rim[20:38], (224, 251, 255, 240), .9)
    for i in range(77):
        x, y = ribs[13+i % 31][int(_noise(821+i)*32)]
        dab(x+_noise(224+i)*2, y-2, .77*_noise(230+i), (208, 255, 255, 185))


def _abdomen(stroke, dab):
    # Cross-sections of the lantern and the overlapping ventral plates.
    top = _curve((229, 246), (231, 214), (344, 174), (389, 171), 250)
    bottom = _curve((229, 246), (234, 290), (354, 254), (392, 194), 250)
    for i in range(251):
        u = i/250
        x, y = top[i]
        a, b = bottom[i]
        seam = (u-.387)*9
        w = seam % 1
        p = min(1, u*6, 4*(1-u))
        section = _curve((x, y), (x+12*p, y+3), (a+10*p, b-11*p), (a, b), 40)
        for n in range(40):
            v = n/40
            if seam < 0:
                z = .63*math.sin(v*math.pi) + .32*(1-u)
                c = _mix((65, 109, 11), (230, 253, 49), z)
                c = _shade(c, .92+.08*math.sin(math.pi*w))
            else:
                k = math.exp(-((v-.34)*6)**2)
                c = _mix((6, 12, 19), (40, 63, 78), k)
                c = _mix(c, (140, 152, 22), math.exp(-4*(u-.39))*(.5+.5*v))
                c = _shade(c, (.38+.62*min(1, 8*w))*(.88+.12*math.sin(w*math.pi)))
                if w > .93:
                    c = _mix(c, (149, 176, 99), .47*v+.19*k)
            stroke(section[n:n+2], c, 1.75)
        if i % 3 == 0:
            dab(*section[int(3+33*_noise(i))], .55, (237, 251, 112) if seam < 0 else (89, 100, 72))


def _beetle():
    """The front plane of the large firefly. All six feet are at different
    distances from the bright edge. Leave the wings on a hinge behind this.
    """
    img = Image.new('RGBA', (486*3, 336*3))
    stroke, fill, dab = _brush(img, 136, 0, 3)
    black = (4, 9, 21)

    def leg(a, knee, ankle, toe, close):
        joint = (a[0]*.27+knee[0]*.73, a[1]*.27+knee[1]*.73)
        c = (9, 17, 30) if close else (9, 37, 49)
        rim = (119, 162, 182) if close else (39, 78, 101)
        for start, end, w in ((a, joint, 7), (joint, knee, 5.3), (knee, ankle, 3.7), (ankle, toe, 2.2)):
            stroke([start, end], c, w)
            dab(*end, w*.58, c)
            stroke([(x-.8, y-w*.33) for x, y in (start, end)], rim, .7)
        for j in range(5):
            f = j/8
            x, y = knee[0]*(1-f)+ankle[0]*f, knee[1]*(1-f)+ankle[1]*f
            stroke([(x-1, y), (x-3.3, y+1.7)], c, .7)
        stroke([(toe[0]-2, toe[1]+1), toe, (toe[0]+4, toe[1]+2)], c, 1.84)
        dab(*knee, 1.85, (41, 59, 74))
        dab(knee[0]-1, knee[1]-1, .88, rim)
        stroke([toe, (toe[0]+3, toe[1]+3)], black, 1.1)

    leg((385, 192), (356, 203), (309, 278), (296, 284), False)
    leg((398, 189), (392, 230), (403, 265), (418, 266), False)
    leg((423, 192), (467, 214), (470, 275), (480, 279), False)

    _abdomen(stroke, dab)
    fill(_path((360, 183), (345, 233), (432, 226), (447, 192),
               (462, 143), (362, 151), (360, 183)), black)
    leg((382, 197), (342, 219), (348, 273), (328, 277), True)
    leg((403, 200), (400, 230), (435, 270), (453, 274), True)
    leg((421, 199), (477, 228), (502, 290), (518, 299), True)

    # Head, palps and glossy compound eye, with two reflected openings.
    fill(_path((414, 158), (439, 148), (469, 151), (479, 180),
               (484, 210), (439, 203), (418, 187)), black)
    stroke(_path((431, 156), (449, 151), (467, 158), (475, 170)), (145, 204, 227), 2)
    stroke([(469, 192), (481, 198), (489, 196)], black, 3)
    stroke([(472, 186), (483, 193), (492, 190)], black, 2)
    dab(453, 178, 17, (32, 49, 70))
    dab(454, 178, 15.8, black)
    for i in range(18):
        dab(453-i*.15, 177-i*.41, 13-i*.58, _mix((2, 8, 19), (68, 112, 166), i/18))
    for i in range(65):
        a, r = i*2.4, math.sqrt(i)*1.7
        dab(454+r*math.cos(a), 178+r*math.sin(a), .65, (18, 37, 58))
    dab(450, 169, 3.2, (209, 243, 255))
    dab(456, 168, 1.3, (235, 255, 255))
    dab(460, 186, 1.55, (134, 186, 80))

    # Convex vermilion hood with a dark central marking.
    hood = _path((381, 176), (384, 140), (423, 126), (446, 156),
                 (435, 165), (435, 187), (437, 196), (416, 205), (392, 189), (381, 176))
    fill(hood, (123, 45, 27))
    for i in range(44):
        t = i/44
        pts = [(411 + (x-411)*(1-t*.84), 152+(y-152)*(1-t*.89)) for x, y in hood]
        fill(pts, _mix((176, 50, 19), (255, 145, 72), t**.64))
    stroke(hood[:21], (255, 190, 132), 2)
    stroke(hood[7:15], (255, 241, 215), 1.7)
    mark = _path((400, 152), (423, 140), (417, 165), (428, 167),
                 (426, 186), (391, 175), (400, 152))
    fill(mark, (37, 18, 22))
    stroke(mark[:9], (114, 81, 83), 2)
    for i in range(165):
        x, y = 396 + _noise(507+i)*34, 146 + _noise(855+i)*38
        if x < 400 or y > 176 or x > 425:
            dab(x, y, .72*_noise(166+i), (253, 167, 86))
    for j in range(10):
        dab(405, 154, 5-.42*j, _mix((54, 32, 37), (146, 114, 109), j/10))
    dab(402, 154, 1.65, (255, 211, 181))

    # The raised near elytron. Long grooves pick up the blue sky on top,
    # a hairline of gold below and the hot reflection of the lantern.
    upper = _curve((181, 139), (201, 93), (384, 121), (398, 168), 100)
    lower = _curve((181, 139), (163, 160), (367, 219), (398, 168), 100)
    def shell(i, f):
        a, b = upper[i], lower[i]
        return (a[0]+(b[0]-a[0])*f, a[1]+(b[1]-a[1])*f)
    for j in range(175):
        u = j/174
        cool = math.exp(-((u-.21)/.19)**2)
        warm = math.exp(-((u-.956)/.11)**2)
        c = _mix((8, 13, 22), (50, 88, 125), cool)
        c = _mix(c, (125, 89, 32), .82*warm)
        c = _shade(c, .81+.15*_noise(760+j)+.11*math.sin(53*u))
        stroke([shell(i, u) for i in range(101)], c, 1.17)
    for j in range(5):
        u = .23 + .128*j
        stroke([shell(i, u+.032*math.sin(.055*i)) for i in range(6, 93)], (7, 12, 23), .9)
        stroke([shell(i, u+.024+.032*math.sin(.055*i)) for i in range(13, 74)],
               _mix((73, 116, 146), (85, 71, 41), j/4), .48)
    for i in range(1140):
        k = i*4
        at, f = int(99*_noise(k+1)), _noise(k+2)
        x, y = shell(at, f)
        dab(x, y, .46, _shade((89, 131, 151), .27+_noise(k+3)**4*.72))
    stroke(upper, (112, 172, 220), 1.8)
    stroke(upper[14:47], (208, 241, 255), 1.38)
    stroke(lower, (216, 158, 65), 1.82)
    stroke(lower[13:51], (253, 233, 127), 1)
    return img.resize((486, 336), Image.Resampling.LANCZOS)


def _lift(garden):
    """The wing tips rise and settle on the hinge. Store only that small
    rectangle, with the stationary foreground occluding the moving fan.
    """
    front = _beetle()
    rect = (144, 0, 398, 181)
    wings = []
    for far in (True, False):
        wing = Image.new('RGBA', (254*3, 181*3))
        _wing(wing, far)
        wings.append(wing.resize((254, 181), Image.Resampling.LANCZOS))
    frames = []
    for i in range(36):
        tile = garden.crop(rect)
        for j, wing in enumerate(wings):
            a = i / 35 * (.14 if j else .23)
            moved = wing if not i else wing.transform(
                tile.size, Image.Transform.AFFINE, (1, 0, 0, a, 1+.17*a, -267*a),
                Image.Resampling.BICUBIC)
            tile.paste(moved, (0, 0), moved)
        tile.paste(front, (-8, 0), front)
        frames.append(tile)
    garden.paste(front, (136, 0), front)
    return frames


def _feelers(garden):
    tips = []
    for i in range(34):
        img = Image.new('RGBA', (152*3, 111*3))
        stroke, fill, dab = _brush(img, 462, 62, 3)
        k = i/33
        for path in (_curve((469, 166), (483, 154), (491, 92), (561, 74+23*k)),
                     _curve((466, 168), (503, 162), (520, 114), (599-8*k, 146-27*k))):
            for j in range(16):
                a, b = path[2*j], path[2*j+2]
                stroke([a, b], (5, 13, 25), 2.6-j*.08)
                stroke([(x, y-1.1+j*.029) for x, y in (a, b)], (104, 158, 179), .54)
                dab(*b, 1.73-.04*j, (6, 16, 29))
                dab(b[0]-.46, b[1]-.84, .61, (132, 198, 219))
            dab(*path[-1], 1.87, (3, 16, 28))
        img = img.resize((152, 111), Image.Resampling.LANCZOS)
        tile = garden.crop((462, 62, 614, 173))
        tile.paste(img, (0, 0), img)
        tips.append(tile)
    return tips


def _lantern(garden):
    """Light scattered in air, then in the translucent leaf. The gold wash
    along the blade is strongest just under the end of the abdomen.
    """
    light = Image.new('RGB', (324, 242))
    _bloom(light, 157, 106, 157, 108, (47, 78, 0), 2)
    _bloom(light, 153, 104, 96, 81, (72, 110, 1), 2)
    _bloom(light, 148, 104, 61, 49, (96, 151, 16))
    _bloom(light, 149, 104, 45, 34, (124, 138, 151))
    wash = Image.new('L', light.size)
    d = ImageDraw.Draw(wash)
    lip = _curve((-50, 267), (219, 70), (466, 26), (598, 461), 140)
    d.polygon(lip + [(600, 320), (-50, 320)], 118)
    d.line(lip, 255, 5)
    for i in range(55):
        d.line([(x-i*.28, y+i) for x, y in lip], int(255*(1-i/55)**1.5))
    wash = ImageChops.multiply(wash, _pool(324, 242, (255, 255, 255)).getchannel(0))
    _add(light, _tint(wash, (172, 182, 0)), 0, 0)
    _bloom(light, 78, 174, 15, 18, (144, 126, 0))
    # Fade out before the hinge. Pre-light just this patch at each intensity.
    light = light.crop((0, 40, 324, 242))
    edge = Image.new('L', (1, 202))
    edge.putdata([round(255*math.sin(min(1, y/46)*math.pi*.5)**2) for y in range(202)])
    light = ImageChops.multiply(light, edge.resize(light.size).convert('RGB'))
    base = garden.crop((112, 181, 436, 383))
    return [ImageChops.add(base, glow) for glow in _levels(light, 92)]


def _back(img):
    """One long exposure of a firefly's trail, ending at the left point."""
    sign = Image.new('L', (640, 640))
    stroke, fill, dab = _brush(sign, 0, 0, 4)
    for path in (_curve((129, 99), (107, 75), (83, 73), (34, 79)),
                 _curve((72, 39), (56, 59), (45, 68), (34, 79)),
                 _curve((75, 114), (57, 99), (47, 89), (34, 79))):
        for i, (x, y) in enumerate(path):
            dab(x, y, 3.2 + 4.5*(i/32)**.65, 255)
    sign = sign.resize((160, 160), Image.Resampling.LANCZOS)
    box = glass.key_box(BACK)
    key = img.crop(box)
    for radius, c in ((18, (97, 191, 7)), (6, (74, 119, 8)), (1.7, (106, 124, 15))):
        key = ImageChops.add(key, _tint(sign.filter(ImageFilter.GaussianBlur(radius)), c))
    gold = _ramp(key.size, [(0, (128, 213, 20)), (64, (194, 249, 61)),
                            (80, (240, 255, 140)), (110, (175, 232, 32)), (160, (151, 208, 12))])
    key.paste(gold, (0, 0), sign)
    for i in range(50):
        u = _noise(i*2+55)
        x, y = 34+99*u, 79-12*u+28*u*u
        y += (_noise(i*2+56)-.5)*27
        _bloom(key, round(x), round(y), 2, 2, (196, 238, 134))
    img.paste(key, box[:2])
    _bloom(img, box[0]+35, box[1]+79, 23, 23, (102, 140, 85), 4)
    return sign


def _afterglow(garden):
    """The last bit of the trail slowly runs along the arrow to its tip."""
    left, top, right, bottom = glass.key_box(BACK)
    tile = garden.crop((left+8, top+48, right-8, top+112))
    steps = []
    for i in range(32):
        u = 1-i/31
        key = tile.copy()
        x, y = round(26+94*u), round(31-13*u+29*u*u)
        level = math.sin(math.pi*u)**.65
        _bloom(key, x, y, 29, 28, _shade((94, 135, 49), level))
        _bloom(key, x, y, 13, 13, _shade((169, 237, 212), level))
        steps.append(key)
    return steps


def _visitor(angle, size, dx, dy):
    """Little fireflies in flight, seen from above against the dark."""
    frames = []
    r = size//2
    halo = _spark(94, 0)
    mask = halo.getchannel(1)
    gold = Image.new('RGB', mask.size, (137, 255, 3))
    gold = ImageChops.add(gold, _tint(halo.getchannel(2), (252, 0, 103)))
    _bloom(gold, 47, 47, 12, 12, (122, 41, 151))
    lights = []
    for j in range(24):
        glow = Image.new('RGBA', (118, 118))
        glow.paste(gold, (12+dx, 12+dy))
        opacity = Image.new('L', glow.size)
        opacity.paste(mask.point(lambda p: p*(.25+.75*j/23)), (12+dx, 12+dy))
        glow.putalpha(opacity)
        lights.append(glow)
    for n in range(12):
        im = Image.new('RGBA', (240, 240))
        stroke, fill, dab = _brush(im, -60, -60, 2)
        for s in (-1, 1):
            stroke([(s*3, -21), (s*9, -32), (s*16, -37)], (141, 175, 173), 1)
            for j in range(3):
                stroke([(0, -8+j*5), (s*14, -11+j*9), (s*20, -8+j*12)], (13, 27, 34), 1.8)
            f = (.14+.86*n/11) * (1 if s == 1 else .89)
            wing = _path((0, -7), (s*32*f, -18), (s*45*f, -42), (s*51*f, -22),
                         (s*56*f, 4), (s*18*f, 5), (0, -7))
            fill(wing, (97, 166, 215, 113))
            stroke(wing, (180, 230, 255, 192), 1.5)
            for h in (-22, -13, -4):
                rib = _curve((0, -7), (s*27*f, -7), (s*34*f, h), (s*47*f, h))
                stroke(rib, (145, 214, 235, 151), 1.2)
            stroke(wing[8:23], (197, 249, 255, 241), 1.4)
            for j in range(6):
                dab(s*(32+2*j)*f, -6-2*j, 1, (236, 252, 255, 158))
        dab(0, -19, 7, (9, 18, 24))
        dab(0, 15, 10, (79, 106, 15))
        dab(0, 21, 10, (119, 166, 14))
        dab(0, 22, 9, (179, 222, 28))
        dab(-2, 23, 6.5, (222, 246, 71))
        stroke([(-8, 18), (-1, 19), (8, 18)], (167, 190, 32), 1.4)
        for s in (-1, 1):
            cover = _path((0, -12), (s*12, -14), (s*14, 3), (s*14, 18),
                          (s*9, 21), (s*2, 9), (0, -12))
            fill(cover, (9, 20, 30))
            stroke(cover[:20], (210, 180, 94), 1.5)
            stroke([(s*6, -6), (s*9, 7)], (58, 91, 120), 2)
            dab(s*4, -21, 3, (18, 29, 51))
            dab(s*4-.75, -22, 1.35, (116, 181, 241))
        dab(0, -13, 9, (174, 44, 21))
        dab(-1, -14, 8, (230, 76, 26))
        dab(0, -15, 5, (32, 19, 22))
        dab(-5, -17, 1.5, (250, 182, 119))
        flyer = Image.new('RGBA', (118, 118))
        flyer.paste(im.rotate(angle, Image.Resampling.BICUBIC).resize((size, size), Image.Resampling.LANCZOS),
                    (59-r, 59-r))
        frames.append([Image.alpha_composite(flyer, glow) for glow in lights])
    return frames


def _spark(size, core):
    r = size//2
    img = _pool(size, size, (37, 83, 0), 3)
    _bloom(img, r, r, r//2, r//2, (85, 119, 3), 3)
    if core:
        _bloom(img, r, r, core*2, core*2, (142, 130, 15))
        _bloom(img, r, r, core, core, (202, 221, 192))
    else:
        _bloom(img, r, r, r//3, r//3, (151, 176, 95))
    return img


def _pinpoints(size, core):
    light = _spark(size, core)
    intensity = light.getchannel(1)
    colour = Image.new('RGB', light.size, (142, 255, 11))
    colour = ImageChops.add(colour, _tint(light.getchannel(2), (239, 0, 187)))
    frames = []
    for n in range(34):
        sprite = colour.copy()
        sprite.putalpha(intensity.point(lambda x: x*n/33))
        frames.append(sprite)
    return frames


def _levels(img, count):
    return [img.point([round(v*i/(count-1)) for v in range(256)]*3) for i in range(count)]


_GLINTS = ((612, 479), (154, 710), (344, 959), (600, 905),
           (146, 537), (551, 724), (380, 1187))


def _reflections(garden):
    layers = []
    for i, (x, y) in enumerate(_GLINTS):
        tile = garden.crop((x-52, y-52, x+52, y+52))
        light = _pool(104, 104, (39, 81, 2), 3)
        if i < 4:
            _bloom(light, 53, 54, 15, 10, (92, 110, 13))
            _bloom(light, 58, 48, 6, 6, (197, 202, 93))
        else:
            # The paler ridges of the petals return more of the light.
            light = ImageChops.multiply(light, tile.getchannel(2).convert('RGB'))
        layers.append([ImageChops.add(tile, glow) for glow in _levels(light, 25)])
    return layers


def _bake():
    img = _garden()
    sign = _back(img)
    wings = _lift(img)
    for i in range(870):
        x = int(720*_noise(i*4+9400))
        y = int(1280*_noise(i*4+9401))
        if (140 < x < 594 and y < 310) or (x < 216 and y > 1100):
            continue
        c = (213, 245, 158) if i % 3 else (92, 206, 255)
        v = _noise(i*4+9402)**4
        if v > .46:
            _bloom(img, x, y, 7, 7, _shade(c, .16*v), 3)
        if v > .12:
            _bloom(img, x, y, 2, 2, _shade(c, .77*v), 1.5)
    night = Night(room.read())
    dew = []
    if night.deck:
        for x, y in _GLINTS:
            q = night.deck.at(x / glass.W, y / glass.H)
            # A little of the lantern comes back off the nearest
            # droplets and petals. Beyond the leaf there is no spill.
            d = math.dist(night.lantern, q)
            dew.append((q, max(0., 1. - (d / 62.) ** 2) ** 2))
    _KEPT.update(night=night, dew=dew,
                 base=img, sign=sign, wings=wings, antennae=_feelers(img), trail=_afterglow(img),
                 lantern=_lantern(img),
                 visitors=[_visitor(-36, 100, -11, 16), _visitor(28, 92, 8, 15), _visitor(43, 108, 14, 15)],
                 reflections=_reflections(img),
                 low=_pinpoints(58, 5), high=_pinpoints(38, 3))


def back_sign():
    if not _KEPT:
        _bake()
    return _KEPT['sign'].copy()


def _pulse(t):
    return (.5+.5*math.cos(t))**3


def _exposure(cue, point, elapsed, rate):
    """Mean incident light during an existing exposure of the plate.

    Two Gauss points integrate each cubic side of the flash exactly.
    Keep the original staggered drawing times of the lantern and dew
    even when the show clock and the page clock have different origins.
    """
    start, end, age = cue
    mid = age - elapsed + .5 / rate
    h = .5 / (math.sqrt(3.) * rate)
    return .5 * (passing_light((start, end, mid - h), point)
                 + passing_light((start, end, mid + h), point))


def _visit(img, i, t, x, y, cue=None):
    k = t*(.83+.1*i) + 5*i
    x += round(27*math.sin(k) + 6*math.sin(2.13*k))
    y += round(14*math.sin(1.36*k) + 8*math.cos(2.27*k))
    beat = round(5.5+5.5*math.sin(t*(13.1+i*.63)+i))
    light = _pulse(1.67*t-i*2.21+.4*math.sin(k))
    if cue:
        # The visitor just below her. Follow the spot on the abdomen
        # as it moves within the first row of key windows.
        here = _KEPT['night'].deck.at((x - 11) / glass.W, (y + 16) / glass.H)
        light += .69 * (1. - light) * passing_light(cue, here)
    frame = _KEPT['visitors'][i][beat][round(23*light)]
    img.paste(frame, (x-59, y-59), frame)


def panel(t, show):
    """One answer to the light above, then another further down the stem."""
    if not _KEPT:
        _bake()
    night = _KEPT['night']
    cue = night.passing(show) if night.deck else None
    img = _KEPT['base'].copy()
    # Put the slow opening of the wings between light changes, so the
    # broadest moving surfaces don't compete for the same frame.
    u = math.floor(t*12+.5)/12
    w = .5+.405*math.sin(.88*u)+.095*math.sin(1.97*u+.7)
    img.paste(_KEPT['wings'][round(35*w)], (144, 0))
    a = .5+.35*math.cos(.84*t)+.15*math.sin(2.05*t+.7)
    img.paste(_KEPT['antennae'][round(33*a)], (462, 62))
    u = math.floor(t*12)/12
    light = .27+.73*_pulse(1.59*u+.37*math.sin(.53*u))
    if cue:
        light += .88 * (1. - light) * _exposure(cue, night.lantern, t - u, 12.)
    img.paste(_KEPT['lantern'][round(91*light)], (112, 181))
    # A returned flash on the water and the petal edges nearest it.
    for i, (x, y) in enumerate(_GLINTS):
        u = math.floor(t*6.5 + i/7)/6.5
        phase = 1.59*u - (i+1)*.93 + .55*math.sin(.62*u+i)
        glow = _pulse(phase)
        if cue:
            point, amount = _KEPT['dew'][i]
            if amount:
                elapsed = t - u + (i / 7) / 6.5
                glow += amount * (1. - glow) * _exposure(cue, point, elapsed, 6.5)
        k = round(24 * glow)
        if k:
            img.paste(_KEPT['reflections'][i][k], (x-52, y-52))
    trail = int(12*t) % 49
    if trail < 32:
        left, top, right, bottom = glass.key_box(BACK)
        img.paste(_KEPT['trail'][trail], (left+8, top+48))
    _visit(img, 0, t, 352, 491, cue)
    _visit(img, 1, t, 145, 943)
    _visit(img, 2, t, 582, 1161)
    for i, (x, y) in enumerate((
            (67, 122), (115, 237), (642, 92), (616, 239), (75, 434), (393, 551),
            (539, 510), (343, 685), (400, 742), (83, 982), (297, 894),
            (637, 979), (195, 1184), (638, 1208))):
        u = math.floor(t*6 + i/14)/6
        v = 1.43*u+2.3*i+.74*math.sin(.49*u+i)
        glow = _pulse(v)
        if glow > .016:
            sprites = _KEPT['low' if i % 3 == 0 else 'high']
            spark = sprites[round(33*glow)]
            r = spark.width//2
            img.paste(spark, (x-r+round(18*math.cos(.54*u+i)), y-r+round(17*math.sin(.97*u+i))), spark)
    return img
