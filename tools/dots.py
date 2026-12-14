#!/usr/bin/env python3
"""The room as bare points: every light a dot where it is, and nothing else drawn.

    python3 tools/dots.py --out DIR            the PC's room table as it stands, each device a colour

For whoever designs a theme (docs/THEMES.md): the 3D copy shows how a theme looks; this
shows what it is. A fan here is not a fan, it is thirty-odd points that happen to sit on
two rings, and the keyboard beside it is a hundred more in the same millimetres. What reads
as one thing across those points is one thing in the room; what reads only fan by fan was
drawn fan by fan. tools/theme.py view NAME lights paints a theme on these points beside
its pictures of the 3D copy (dots-*.png, dots.webp).

picture() draws one moment: the room from a corner above the desk and from straight above,
side by side, each fitted to the points. A light seen in several places (the mouse pad's
edge) is a dot at each. moving() makes a short film of many moments. Both take the table
(orchestratorgb/themes/room.py) and a colour for each of its lights, and need only Pillow:
no page, no graphics card, no device."""
import argparse
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SIZE = (1600, 800)              # a picture: two views of 800 x 800 side by side
DARK = (4, 5, 8)
WORDS = (150, 158, 170)
UNLIT = (38, 40, 46)            # a light the painting does not name


def spots_of(light):
    """Where a light of the table shows: every spot of it, or its one place, or nowhere."""
    if light.get('spots'):
        return light['spots']
    return [light['at']] if light.get('at') is not None else []


def colours(table, now, second=None):
    """A colour for each light of the table (None for one that is not painted): this PC's
    from `now`, {slot: its colours, in the order a Scene paints them} (the table's `slot` and
    `i` of each light), the other PC's from `second`, {(device, ring, index): colour}."""
    second = second or {}
    row = []
    for light in table['lights']:
        if light['pc'] == 'this':
            painted = now.get(light.get('slot'))
            row.append(painted[light['i']] if painted is not None and light['i'] < len(painted) else None)
        else:
            row.append(second.get((light['device'], light.get('ring'), light['index'])) if light['pc'] == 'second' else None)
    return row


def views(points):
    """{name: project(point) -> (x, y, depth) in a square of one unit} for the two views,
    each fitted to `points`: `corner`, from above the desk's far corner looking back at
    both PCs, and `above`, straight down with +x up the picture."""
    lo = [min(p[k] for p in points) for k in range(3)]
    hi = [max(p[k] for p in points) for k in range(3)]
    mid = [(a + b) / 2.0 for a, b in zip(lo, hi)]
    reach = max(b - a for a, b in zip(lo, hi)) or 1.0

    def corner():
        yaw, pitch, dist = 3.75, 0.55, 2.4 * reach
        eye = (mid[0] + dist * math.cos(pitch) * math.sin(yaw), mid[1] + dist * math.sin(pitch),
               mid[2] + dist * math.cos(pitch) * math.cos(yaw))
        f = [(m - e) / dist for m, e in zip(mid, eye)]
        n = math.hypot(f[2], f[0])
        r = (f[2] / n, 0.0, -f[0] / n)
        u = (r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0])

        def project(p):
            d = [a - e for a, e in zip(p, eye)]
            depth = sum(a * b for a, b in zip(d, f))
            return sum(a * b for a, b in zip(d, r)) / depth, sum(a * b for a, b in zip(d, u)) / depth, depth
        return project

    def above():
        return lambda p: ((p[2] - mid[2]) / reach, (p[0] - mid[0]) / reach, hi[1] - p[1] + reach)
    out = {}
    for name, project in (('corner', corner()), ('above', above())):
        flat = [project(p) for p in points]
        left, right = min(q[0] for q in flat), max(q[0] for q in flat)
        low, high = min(q[1] for q in flat), max(q[1] for q in flat)
        scale = 0.86 / max(right - left, high - low, 1e-9)
        near = min(q[2] for q in flat)
        out[name] = (lambda p, project=project, left=left, right=right, low=low, high=high, scale=scale, near=near:
                     (0.5 + scale * (project(p)[0] - (left + right) / 2.0), 0.5 - scale * (project(p)[1] - (low + high) / 2.0),
                      project(p)[2] / near))
    return out


def picture(table, colours, words='', looking=None):
    """One moment: an image of the table's lights as dots, `colours[n]` the (r, g, b) of the
    table's n-th light (None: a light the painting does not name, drawn dim). `looking`:
    views(...) made once for many moments."""
    from PIL import Image, ImageDraw
    lights = table['lights']
    dots = [(spot, colours[n]) for n, light in enumerate(lights) for spot in spots_of(light)]
    looking = looking or views([spot for spot, _ in dots])
    img = Image.new('RGB', SIZE, DARK)
    draw = ImageDraw.Draw(img)
    side = SIZE[1]
    for k, name in enumerate(('corner', 'above')):
        project = looking[name]
        flat = sorted(((project(spot), colour) for spot, colour in dots), key=lambda item: -item[0][2])
        for (x, y, depth), colour in flat:
            r = max(1.6, 3.4 / depth)
            draw.ellipse((k * side + x * side - r, y * side - r, k * side + x * side + r, y * side + r),
                         fill=UNLIT if colour is None else tuple(max(0, min(255, round(c))) for c in colour))
        draw.text((k * side + 14, side - 24), 'from a corner above the desk' if name == 'corner' else 'from straight above', fill=WORDS)
    if words:
        draw.text((14, 10), words, fill=WORDS)
    return img


def moving(table, moments, out, colours_at, words='', ms=70):
    """A film of `moments` (show seconds), `colours_at(s)` the colours of the table's lights
    at each, written to `out` (an animated WebP)."""
    looking = views([spot for light in table['lights'] for spot in spots_of(light)])
    frames = [picture(table, colours_at(s), words, looking) for s in moments]
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=ms, loop=0, quality=82)


def tints(table):
    """A colour for each light of the table by what it is on: one for each PC's fans and one
    for each other device, so the bare table can be read."""
    def group(light):
        return light['pc'] + (': fans' if light['device'].startswith('fan-') or light['pc'] != 'this' else ': ' + light['device'])
    groups = sorted({group(light) for light in table['lights']})

    def hue(h):
        h = h % 1.0 * 6.0
        k, f = int(h), h - int(h)
        r, g, b = [(1, f, 0), (1 - f, 1, 0), (0, 1, f), (0, 1 - f, 1), (f, 0, 1), (1, 0, 1 - f)][k]
        return 255 * r, 255 * g, 255 * b
    # neighbours in the list far apart round the wheel, so two devices side by side read apart
    tint = {name: hue(i * 0.381966) for i, name in enumerate(groups)}
    return [tint[group(light)] for light in table['lights']], tint


def main(argv=None):
    from orchestratorgb.themes import room
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--out', required=True, help='a folder for room-points.png')
    args = parser.parse_args(argv)
    table = room.read()
    if table is None:
        print(f'no room table yet ({room.path()}): python3 tools/theme.py room')
        return 1
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    colours, tint = tints(table)
    placed = sum(1 for light in table['lights'] if spots_of(light))
    img = picture(table, colours, f'{placed} of {len(table["lights"])} lights have a place; one frame, millimetres')
    from PIL import ImageDraw
    draw = ImageDraw.Draw(img)
    for i, (name, colour) in enumerate(tint.items()):
        draw.ellipse((16, 34 + 18 * i, 26, 44 + 18 * i), fill=tuple(round(c) for c in colour))
        draw.text((34, 32 + 18 * i), name, fill=WORDS)
    img.save(out / 'room-points.png')
    print(f'{out}/room-points.png: {placed} lights as bare points')
    return 0


if __name__ == '__main__':
    sys.exit(main())
