#!/usr/bin/env python3
"""The room as bare points: every light a dot where it is, every screen its bare edge, and
nothing else drawn.

    python3 tools/dots.py --out DIR            the PC's room table as it stands, each device a colour
    python3 tools/dots.py samples SCENE --at 0,2,4 --out FILE
                                               a wallpaper scene at those show seconds as rows of dots
                                               (for tools/theme.py, which stands them on the monitor's glass)

For whoever designs a theme (docs/THEMES.md): the 3D copy shows how a theme looks; this
shows what it is. A fan here is not a fan, it is thirty-odd points that happen to sit on
two rings, and the keyboard beside it is a hundred more in the same millimetres. What reads
as one thing across those points is one thing in the room; what reads only fan by fan was
drawn fan by fan. tools/theme.py view NAME lights paints a theme on these points beside
its pictures of the 3D copy (dots-*.png, dots.webp).

picture() draws one moment: the room from a corner above the desk and from straight above,
side by side, each fitted to the points. A light seen in several places (the mouse pad's
edge) is a dot at each. A screen of the table (the monitor's picture, the deck's glass, a
cooler's round screen) is the line round its picture, so a designer sees where the glass
is among the lights; and what a screen shows can be stood on it as dots too, a grid of
small ones, each the colour of its part of the picture at its place in the room (sampled,
and `glass` below), so that the lights and the screens are judged as one room of points.
moving() makes a short film of many moments. Both take the table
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
GLASS = (92, 112, 150)          # the line round a screen's picture
ROUND = 40                      # steps round a round screen
ACROSS = 64                     # a screen's picture as dots: this many across its longer side at most


def spots_of(light):
    """Where a light of the table shows: every spot of it, or its one place, or nowhere."""
    if light.get('spots'):
        return light['spots']
    return [light['at']] if light.get('at') is not None else []


def edge_of(screen):
    """The line round a screen's picture, a closed run of points: round its grid (along a
    curved one's curve), or for a round screen the disc inside its square."""
    grid = screen['grid']
    if screen.get('shape') == 'round':
        a, b, c = grid[0][0], grid[0][-1], grid[-1][0]                # top left, top right, bottom left
        mid = [(b[k] + c[k]) / 2.0 for k in range(3)]
        right, up = [(b[k] - a[k]) / 2.0 for k in range(3)], [(a[k] - c[k]) / 2.0 for k in range(3)]
        return [[mid[k] + math.cos(2 * math.pi * n / ROUND) * right[k] + math.sin(2 * math.pi * n / ROUND) * up[k] for k in range(3)]
                for n in range(ROUND + 1)]
    return [*grid[0], *(row[-1] for row in grid[1:-1]), *reversed(grid[-1]), *(row[0] for row in reversed(grid[1:-1])), grid[0][0]]


def points_of(table):
    """Every point a picture of the table is fitted to: each light's spots, and each screen's
    edge."""
    return ([spot for light in table['lights'] for spot in spots_of(light)]
            + [point for screen in table.get('screens', ()) for point in edge_of(screen)])


def grid_of(screen):
    """How many dots a screen's picture is stood on it as: (across, down), ACROSS along its
    longer side and the other in the picture's own shape (`screen`: a room.Screen)."""
    across, down = screen.size
    if across >= down:
        return ACROSS, max(1, round(ACROSS * down / across))
    return max(1, round(ACROSS * across / down)), ACROSS


def sampled(screen, img, cols, rows):
    """A picture on a screen as dots: [(place, (r, g, b))], cols x rows of them, each the mean
    colour of its part of `img` (the screen's whole picture) at the middle of that part in
    the room; on a round screen only those inside its disc. `screen`: a room.Screen."""
    from PIL import Image
    small = img.convert('RGB').resize((cols, rows), Image.BOX)
    px, out = small.load(), []
    for j in range(rows):
        for i in range(cols):
            u, v = (i + 0.5) / cols, (j + 0.5) / rows
            if screen.shape == 'round' and (u - 0.5) ** 2 + (v - 0.5) ** 2 > 0.25:
                continue
            out.append((screen.at(u, v), px[i, j]))
    return out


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


def picture(table, colours, words='', looking=None, names=False, glass=()):
    """One moment: an image of the table's lights as dots, `colours[n]` the (r, g, b) of the
    table's n-th light (None: a light the painting does not name, drawn dim), and the line
    round each of its screens (with its name beside it when `names`). `glass`: what the
    screens show, as more dots, [(place, colour)] (sampled), drawn smaller than a light.
    `looking`: views(...) made once for many moments."""
    from PIL import Image, ImageDraw
    lights = table['lights']
    dots = [(spot, colours[n], 1.0) for n, light in enumerate(lights) for spot in spots_of(light)]
    dots += [(spot, colour, 0.5) for spot, colour in glass]
    looking = looking or views(points_of(table))
    img = Image.new('RGB', SIZE, DARK)
    draw = ImageDraw.Draw(img)
    side = SIZE[1]
    for k, name in enumerate(('corner', 'above')):
        project = looking[name]
        for screen in table.get('screens', ()):
            line = [(round(k * side + x * side), round(y * side)) for x, y, _ in map(project, edge_of(screen))]
            draw.line(line, fill=GLASS, width=1)
            if names:
                draw.text((min(x for x, _ in line), min(y for _, y in line) - 14),
                          screen['name'] if screen['pc'] == 'this' else f"{screen['pc']}: {screen['name']}", fill=GLASS)
        flat = sorted(((project(spot), colour, size) for spot, colour, size in dots), key=lambda item: -item[0][2])
        for (x, y, depth), colour, size in flat:
            r = size * max(1.6, 3.4 / depth)
            draw.ellipse((k * side + x * side - r, y * side - r, k * side + x * side + r, y * side + r),
                         fill=UNLIT if colour is None else tuple(max(0, min(255, round(c))) for c in colour))
        draw.text((k * side + 14, side - 24), 'from a corner above the desk' if name == 'corner' else 'from straight above', fill=WORDS)
    if words:
        draw.text((14, 10), words, fill=WORDS)
    return img


def moving(table, moments, out, colours_at, words='', ms=70, glass_at=None):
    """A film of `moments` (show seconds), `colours_at(s)` the colours of the table's lights
    at each and `glass_at(s)` what its screens show then (picture's `glass`; None: nothing),
    written to `out` (an animated WebP)."""
    looking = views(points_of(table))
    frames = [picture(table, colours_at(s), words, looking, glass=glass_at(s) if glass_at else ()) for s in moments]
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


def samples(argv, wait=True):
    """A wallpaper scene drawn off-screen at each show second asked for, each picture cut
    down to COLS x ROWS dots: written to FILE as those pictures one after the other, RGB, a
    byte a part. The scene starts at 0 and is stepped to each moment, its show time its own
    time, as the screen saver's own tools draw it (orchestratorgb/screensaver/tools.py);
    drawn small, at ten pixels a dot. Never beside the screen saver: it waits for it to end.

    `wait` False is a test's way: it never waits for the screen saver. While it shows, at
    any look from before the card is taken to the last dot, tools.Showing is raised at once
    (the test skips), where a run by hand or by tools/theme.py waits for it to end."""
    from PIL import Image
    from orchestratorgb.screensaver import tools as saver
    parser = argparse.ArgumentParser(prog='dots.py samples', description=samples.__doc__.split('\n\n')[0])
    parser.add_argument('scene')
    parser.add_argument('--at', required=True, help='show seconds, comma separated, rising')
    parser.add_argument('--dots', default=f'{ACROSS}x27', help='how many dots a picture is cut down to: ACROSSxDOWN')
    parser.add_argument('--out', required=True, help='the file the dots are written to')
    parser.add_argument('--card', default='auto')
    parser.add_argument('--step-hz', type=float, default=60.0)
    args = parser.parse_args(argv)
    cols, rows = (int(n) for n in args.dots.lower().split('x'))
    times = [float(word) for word in args.at.split(',')]
    rig = saver.Rig(args.scene, (cols * 10, rows * 10), args.card, step_hz=args.step_hz, wait=wait)
    try:
        with open(args.out, 'wb') as out:
            for seconds in times:
                rig.advance_to(seconds)
                out.write(rig.picture('sdr').resize((cols, rows), Image.BOX).tobytes())
    finally:
        rig.close()
    print(f'{args.scene}: {len(times)} moments as {cols} x {rows} dots each, in {args.out}')
    return 0


def main(argv=None):
    from orchestratorgb.themes import room
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ['samples']:
        return samples(argv[1:])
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
    glass = len(table.get('screens', ()))
    img = picture(table, colours, f'{placed} of {len(table["lights"])} lights have a place, and {glass} screen{"" if glass == 1 else "s"}; '
                                  'one frame, millimetres', names=True)
    from PIL import ImageDraw
    draw = ImageDraw.Draw(img)
    for i, (name, colour) in enumerate(tint.items()):
        draw.ellipse((16, 34 + 18 * i, 26, 44 + 18 * i), fill=tuple(round(c) for c in colour))
        draw.text((34, 32 + 18 * i), name, fill=WORDS)
    img.save(out / 'room-points.png')
    print(f'{out}/room-points.png: {placed} lights as bare points, and the line round each of {glass} screen{"" if glass == 1 else "s"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
