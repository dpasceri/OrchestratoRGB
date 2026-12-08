"""The fun facts' art: the ORCHESTRATORGB logo and Corsair's sails getting pwned.

The project's name is OrchestratoRGB: an orchestrator
whose last letter is the R of RGB. The logo sets it in one line of block
letters, white up to the R, then R, G and B each in its own colour.

The logo's R, G and B each throw a bolt of their colour onto the sails, the
sails crack and fall apart, a PWNED stamp slams down, and under it "By Pac" is
stamped in green hacker writing that flashes and stays lit. On the one-screen
page the R, G and B are lit like lights too: they breathe, a shine runs
across them, and each one powers up and flashes white as it fires. The art is pixels,
two to a text line (half blocks, 24-bit colour), drawn in place frame by frame.

tools/funfacts_page.py puts it on the screen: top left of the one-screen page,
looping (new cracks and sparks each time) until Ctrl-C, or played once above the
facts where the page is printed top to bottom. The masthead's big numbers there
are set in the logo's own lettering (DIGITS).
"""

import math
import random
import re
import shutil
import sys
import time

LOGO = {  # block letters, one list of six rows per letter
    'C': [' ██████╗', '██╔════╝', '██║     ', '██║     ', '╚██████╗', ' ╚═════╝'],
    'O': [' ██████╗ ', '██╔═══██╗', '██║   ██║', '██║   ██║', '╚██████╔╝', ' ╚═════╝ '],
    'S': ['███████╗', '██╔════╝', '███████╗', '╚════██║', '███████║', '╚══════╝'],
    'R': ['██████╗ ', '██╔══██╗', '██████╔╝', '██╔══██╗', '██║  ██║', '╚═╝  ╚═╝'],
    'G': [' ██████╗ ', '██╔════╝ ', '██║  ███╗', '██║   ██║', '╚██████╔╝', ' ╚═════╝ '],
    'B': ['██████╗ ', '██╔══██╗', '██████╔╝', '██╔══██╗', '██████╔╝', '╚═════╝ '],
    'H': ['██╗  ██╗', '██║  ██║', '███████║', '██╔══██║', '██║  ██║', '╚═╝  ╚═╝'],
    'E': ['███████╗', '██╔════╝', '█████╗  ', '██╔══╝  ', '███████╗', '╚══════╝'],
    'T': ['████████╗', '╚══██╔══╝', '   ██║   ', '   ██║   ', '   ██║   ', '   ╚═╝   '],
    'A': [' █████╗ ', '██╔══██╗', '███████║', '██╔══██║', '██║  ██║', '╚═╝  ╚═╝'],
}
DIGITS = {  # the same lettering, for the page's big numbers
    '0': [' ██████╗ ', '██╔═══██╗', '██║   ██║', '██║   ██║', '╚██████╔╝', ' ╚═════╝ '],
    '1': [' ██╗', '███║', '╚██║', ' ██║', ' ██║', ' ╚═╝'],
    '2': ['██████╗ ', '╚════██╗', ' █████╔╝', '██╔═══╝ ', '███████╗', '╚══════╝'],
    '3': ['██████╗ ', '╚════██╗', ' █████╔╝', ' ╚═══██╗', '██████╔╝', '╚═════╝ '],
    '4': ['██╗  ██╗', '██║  ██║', '███████║', '╚════██║', '     ██║', '     ╚═╝'],
    '5': ['███████╗', '██╔════╝', '███████╗', '╚════██║', '███████║', '╚══════╝'],
    '6': [' ██████╗ ', '██╔════╝ ', '███████╗ ', '██╔═══██╗', '╚██████╔╝', ' ╚═════╝ '],
    '7': ['███████╗', '╚════██║', '    ██╔╝', '   ██╔╝ ', '   ██║  ', '   ╚═╝  '],
    '8': [' █████╗ ', '██╔══██╗', '╚█████╔╝', '██╔══██╗', '╚█████╔╝', ' ╚════╝ '],
    '9': [' █████╗ ', '██╔══██╗', '╚██████║', ' ╚═══██║', ' █████╔╝', ' ╚════╝ '],
}
WORD = 'ORCHESTRATORGB'      # OrchestratoRGB, the project's name
LIT = 3                      # its last letters are the lit ones: R, G and B
WHITE = (240, 240, 240)
RED, GREEN, BLUE = (230, 40, 40), (40, 220, 80), (50, 120, 255)
# Two words at a glance, sharing a letter: white up to the R, then R, G and B.
LETTER_COLOUR = {'R': RED, 'G': GREEN, 'B': BLUE}
INDENT = 2
# The letters stand shoulder to shoulder (each brings its own shadow): the logo's width.
LOGO_W = sum(len(LOGO[ch][0]) for ch in WORD)

SAIL, SAIL_EDGE, SAIL_FAINT = (236, 236, 236), (160, 160, 168), (90, 90, 98)
STAMP = (235, 30, 40)
DARK = (12, 12, 16)      # what a dying spark fades toward
W, H = 100, 44           # the art in pixels; two pixel rows make one text line
SIDE = 74                # the sails and their fall keep to the left 74; the signature hangs past
# The logo is wider than the art, and its R, G and B stand past the art's right edge.
# So the art's top text line alone runs as far as the logo (REACH): the bolts leave
# the letters there and are inside W by the line below. Nothing else may be drawn
# past W: the page puts its panels there (render holds this, whatever a frame has).
REACH = max(W, LOGO_W)
TOP = 2                  # the pixel rows of that top line
CX = 38                  # the pixel column the sails stand around

# Corsair's sails, upright as in their logo, traced from its outline at this
# size: '#' sail, '+' and '-' its softer edges (they keep the gaps between sails).
SAILS = [
    '..................-..............',
    '..................+#-............',
    '...................##-...........',
    '...................###+..........',
    '...................-####.........',
    '....................#####........',
    '...........++.......#####+.......',
    '...........-##..-+..+#####-......',
    '............###..##...-####......',
    '............###-.+##-...+##+.....',
    '....+-......+##+.-###+...-##.....',
    '.....##-.+#..-+#..#####....#.....',
    '.....###..##-.....######-..-.....',
    '.....+##..###+....#######-.......',
    '.....-##+.#####-..+#######+......',
    '..-#-.....+#####-.+########+.....',
    '...###-...-#####+.+##########....',
    '...#####-.-#####+.############...',
    '...+#####.-#####+.############+..',
    '...+#####.-#####+.#############+.',
    '...-#####.+#####+.##############.',
    '...-#####.+#####-+##############+',
    '...+#####.######-################',
    '...+#####.######.################',
    '...######-######+###############+',
    '...#####+##########+-.......+###-',
    '..-#####+#####+-..............+#.',
    '..+########+-....................',
    '..######+........................',
    '.+###+-..........................',
    '-##-.............................',
    '+................................',
]
SAIL_TONE = {'#': SAIL, '+': SAIL_EDGE, '-': SAIL_FAINT}
SAIL_TOP = 5                # the sails' top row, leaving the bolts room to fall
HITS = (19, 12, 5)          # where R, G and B strike: columns of SAILS, one per mast. The letters stand to the
                            # right of the sails, so R takes the tallest mast and the three bolts never cross

TINY = {  # 3x5 letters for the word under the sails
    'C': ['###', '#..', '#..', '#..', '###'], 'O': ['###', '#.#', '#.#', '#.#', '###'],
    'R': ['##.', '#.#', '##.', '#.#', '#.#'], 'S': ['###', '#..', '###', '..#', '###'],
    'A': ['.#.', '#.#', '###', '#.#', '#.#'], 'I': ['###', '.#.', '.#.', '.#.', '###'],
}
# The signature on the PWNED stamp: "By Pac" in hacker green, drawn as pen strokes
# in a slanted joined hand, rising like a signature, hung off the stamp's bottom
# right corner: '#' ink, '+' its softer edge, '-' its glow.
SIGN = [
    '...........................------',
    '.......................---++####+-',
    '......................--####+--##-',
    '......------..........-##+#--.-##-..---.-----',
    '..---++####-..........+#-##-.--#+--++#+--###-',
    '.--####+--#+..........---##--+##--####+-##++-',
    '--##-##---#-....----....-#####+--##-##-+#+-',
    '-##--##--##--+---##-...-+##+----+#--##-##--++',
    '-#---#++##--###--#+-...-##--...-##-+#+###-+#+',
    '----+#####++###-+#-....-##-....-##-########+-',
    '...-##---+####+-##-...--#+-....-######+-++--',
    '...-##-.-+##+#--##-...-##-.....--+-----',
    '...-#+---##-##-##+-...-##-',
    '---+#---##--+####-....----',
    '-########--.---##-',
    '--+##++-------+#--',
    '..----....-#++#+-',
    '..........-+##+-',
    '...........----',
]
HACKER = {'#': (40, 255, 90), '+': (0, 175, 55), '-': (0, 40, 16)}
HACKER_HOT = {'#': (200, 255, 210), '+': (90, 255, 130), '-': (0, 100, 38)}
HACKER_FLASH = {'#': (255, 255, 255), '+': (255, 255, 255), '-': (0, 120, 45)}

BIG = {  # 5x7 letters for the stamp
    'P': ['####.', '#...#', '#...#', '####.', '#....', '#....', '#....'],
    'W': ['#...#', '#...#', '#...#', '#.#.#', '#.#.#', '##.##', '#...#'],
    'N': ['#...#', '##..#', '#.#.#', '#.#.#', '#..##', '#...#', '#...#'],
    'E': ['#####', '#....', '#....', '####.', '#....', '#....', '#####'],
    'D': ['####.', '#...#', '#...#', '#...#', '#...#', '#...#', '####.'],
}


def fg(c):
    return f'\033[38;2;{c[0]};{c[1]};{c[2]}m'


def letters():
    """The logo's letters in order: (the letter, the pixel column it starts at, whether
    it is one of the lit R, G and B)."""
    x, out = 0, []
    for i, ch in enumerate(WORD):
        out.append((ch, x, i >= len(WORD) - LIT))
        x += len(LOGO[ch][0])
    return out


def logo_lines(color, cols=None):
    """The logo's six lines; in a window too narrow for them (`cols`), the name in one
    line of plain letters."""
    if cols is not None and cols < INDENT + LOGO_W:
        name = ''.join((f'\033[1m{fg(LETTER_COLOUR[ch] if lit else WHITE)}{ch}\033[0m' if color else ch)
                       for ch, _, lit in letters())
        return [' ' * INDENT + name]
    rows = []
    for r in range(6):
        line = ' ' * INDENT
        for ch, _, lit in letters():
            text = LOGO[ch][r]
            line += f'\033[1m{fg(LETTER_COLOUR[ch] if lit else WHITE)}{text}\033[0m' if color else text
        rows.append(line if color else line.rstrip())
    return rows


def letter_centres():
    """The art's pixel column under the middle of each lit letter."""
    return {ch: x + (len(LOGO[ch][0]) - 1) / 2 for ch, x, lit in letters() if lit}


def sail_pixels(cx):
    """Corsair's sails and the word under them, as {(x, y): colour}."""
    px = {}
    left = cx - len(SAILS[0]) // 2
    for j, row in enumerate(SAILS):
        for i, c in enumerate(row):
            if c != '.':
                px[(left + i, SAIL_TOP + j)] = SAIL_TONE[c]
    word = 'CORSAIR'
    x, y = round(cx - (4 * len(word) - 1) / 2), SAIL_TOP + len(SAILS) + 1
    for ch in word:
        for j, row in enumerate(TINY[ch]):
            for i, c in enumerate(row):
                if c == '#':
                    px[(x + i, y + j)] = SAIL_EDGE
        x += 4
    return px


def line_pts(x0, y0, x1, y1):
    n = max(abs(x1 - x0), abs(y1 - y0), 1)
    return [(round(x0 + (x1 - x0) * k / n), round(y0 + (y1 - y0) * k / n)) for k in range(n + 1)]


def toward(a, b, f):
    return tuple(round(a[i] + (b[i] - a[i]) * f) for i in range(3))


def frames(seed=7):
    """Every frame as (grid, seconds to hold it, letters that fire their bolt as it
    shows); grid[y][x] is a colour or None."""
    rng = random.Random(seed)
    centres = letter_centres()
    cx = CX
    base = sail_pixels(cx)
    bolts = []
    left = cx - len(SAILS[0]) // 2
    for ch, colour, col in zip('RGB', (RED, GREEN, BLUE), HITS):
        hit_x = left + col
        hit_y = min(y for (x, y) in base if x == hit_x)
        bolts.append((line_pts(round(centres[ch]), 0, hit_x, hit_y), colour, hit_x, hit_y))
    cracks = []  # a jagged crack down from each hit: {y: x}
    for _, _, hx, hy in bolts:
        xs, x = {}, hx
        for y in range(hy, H):
            x = max(hx - 2, min(hx + 2, x + rng.choice((-1, 0, 0, 1))))
            xs[y] = x
        cracks.append(xs)

    def piece_of(x, y):
        return sum(x >= xs.get(y, xs[min(xs)]) for xs in cracks)

    pieces = {p: piece_of(*p) for p in base}
    motion = [(-9.0, 2, -0.35), (-3.0, 5, 0.15), (3.0, 4, -0.15), (9.0, 1, 0.35)]  # dx, drop, tilt
    piece_cx = {}
    for k in range(4):
        xs = [x for (x, _), kk in pieces.items() if kk == k]
        piece_cx[k] = sum(xs) / len(xs) if xs else cx
    sparks, out = [], []

    def blank():
        return [[None] * REACH for _ in range(H)]

    def put(g, x, y, c):
        if 0 <= y < H and 0 <= x < (REACH if y < TOP else W):
            g[y][x] = c

    def fly(g, fade, keep):
        for s in sparks:
            s[0] += s[2]
            s[1] += s[3]
            s[3] += 0.35
            s[5] *= fade
            x, y = round(s[0]), round(s[1])
            on_sail = 0 <= x < REACH and 0 <= y < H and g[y][x] is not None
            if s[5] > keep and (s[5] > 0.5 or not on_sail):  # a dim spark on a sail reads as a hole
                put(g, x, y, toward(DARK, s[4], s[5]))

    # 1. The sails wipe in from the top.
    for step in range(6):
        g = blank()
        for (x, y), c in base.items():
            if y < (step + 1) * H / 6:
                put(g, x, y, c)
        out.append((g, 0.05, ''))
    out.append((out[-1][0], 0.35, ''))
    # 2. R, G and B each drop a bolt, one after another; sparks fly where they land.
    for step in range(12):
        g = blank()
        for (x, y), c in base.items():
            put(g, x, y, c)
        for n, (pts, colour, hx, hy) in enumerate(bolts):
            head = (step - 2 * n) / 4
            if head <= 0:
                continue
            shown = pts[:max(1, round(len(pts) * min(1.0, head)))]
            for i, (x, y) in enumerate(shown):
                put(g, x, y, (255, 255, 255) if i >= len(shown) - 2 and head < 1 else colour)
            if head >= 1:
                for _ in range(5):
                    a = rng.uniform(math.pi, 2 * math.pi)
                    sparks.append([hx, hy, math.cos(a) * rng.uniform(0.6, 2.2),
                                   math.sin(a) * rng.uniform(0.6, 2.0), colour, 1.0])
        fly(g, 0.82, 0.0)
        out.append((g, 0.05, ''.join(ch for n, ch in enumerate('RGB') if step == 2 * n + 1)))
    # 3. Cracks run down from the hits, then the pieces fall apart.
    for step in range(16):
        g = blank()
        grow = min(1.0, (step + 1) / 4)
        u = max(0.0, (step - 4) / 11)
        for (x, y), c in base.items():
            k = pieces[(x, y)]
            dx, drop, tilt = motion[k]
            if u == 0 and any(xs.get(y) == x and y <= min(xs) + (H - min(xs)) * grow for xs in cracks):
                continue
            nx = x + dx * u
            ny = y + drop * u * u + tilt * (x - piece_cx[k]) * u
            put(g, math.floor(nx + 0.5), math.floor(ny + 0.5), c)
        if u == 0:
            for (_, colour, hx, hy), xs in zip(bolts, cracks):
                for y, x in xs.items():  # the crack, two pixels wide, glowing at the hit
                    if y <= hy + (H - hy) * grow and (x, y) in base:
                        put(g, x - 1, y, toward(colour, (255, 255, 255), 0.3) if y - hy < 3 else None)
        fly(g, 0.85, 0.08)
        out.append((g, 0.06, ''))
    wreck = out[-1][0]
    # 4. The stamp slams down: a white flash, then red.
    word = 'PWNED'
    sw, sh = 6 * len(word) - 1 + 6, 7 + 6
    sx, sy = cx - sw // 2 + 1, 17
    for colour, secs in ((( 255, 255, 255), 0.07), (STAMP, 0.0)):
        g = [row[:] for row in wreck]
        for x in range(sx + 1, sx + sw - 1):
            for y in range(sy + 1, sy + sh - 1):
                put(g, x, y, None)
        for x in range(sx, sx + sw):
            put(g, x, sy, colour)
            put(g, x, sy + sh - 1, colour)
        for y in range(sy, sy + sh):
            put(g, sx, y, colour)
            put(g, sx + sw - 1, y, colour)
        x = sx + 3
        for ch in word:
            for j, row in enumerate(BIG[ch]):
                for i, c in enumerate(row):
                    if c == '#':
                        put(g, x + i, sy + 3 + j, colour)
            x += 6
        out.append((g, secs, ''))
    # 5. "By Pac" is stamped across the stamp's bottom right corner, hanging off to
    #    the side: the picture jolts, the writing lands white with green sparks off
    #    both ends, flashes, and stays lit.
    pwned = out[-1][0]
    out[-1] = (pwned, 0.45, '')
    left, top = sx + sw - 9, H - len(SIGN)
    ink = {(left + i, top + j): c for j, row in enumerate(SIGN) for i, c in enumerate(row) if c != '.'}
    sparks.clear()
    solid = [p for p, c in ink.items() if c == '#']
    ends = (min(solid), max(solid))        # the writing's two ends: B's tail and c's
    for _ in range(12):
        for (x, y), lo in zip(ends, (1.0, 1.65)):  # the left end flies left, the right end right
            a = rng.uniform(lo, lo + 0.35) * math.pi
            sparks.append([x, y, math.cos(a) * rng.uniform(1.0, 2.8),
                           math.sin(a) * rng.uniform(0.6, 2.0), HACKER['#'], 1.0])
    for n, (tone, secs) in enumerate(((HACKER_FLASH, 0.06), (HACKER, 0.07), (HACKER_HOT, 0.05),
                                      (HACKER, 0.07), (HACKER_HOT, 0.05), (HACKER, 0.06),
                                      (HACKER, 0.0))):
        g = [row[:] for row in pwned]
        for x, y in ink:                   # clear round the writing so no wreck touches it
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    put(g, x + dx, y + dy, None)
        for (x, y), c in ink.items():
            put(g, x, y, tone[c])
        if n < 6:
            fly(g, 0.84, 0.12)
        if n == 0:
            g = [[None] * REACH] + g[:-1]  # the jolt: everything one pixel down for a beat
        out.append((g, secs, ''))
    return out


def render(grid, width=REACH):
    """Text lines for a grid's left `width` pixels: each cell shows a top and a
    bottom pixel. Only the top line goes past W."""
    lines = []
    for y in range(0, H, 2):
        line, state = ' ' * INDENT, None
        for x in range(width if y < TOP else min(width, W)):
            top, bot = grid[y][x], grid[y + 1][x] if y + 1 < H else None
            if top is None and bot is None:
                want, ch = ('', ''), ' '
            elif bot is None or top == bot:
                want, ch = (fg(top), ''), '▀' if bot is None else '█'
            elif top is None:
                want, ch = (fg(bot), ''), '▄'
            else:
                want, ch = (fg(top), f'\033[48;2;{bot[0]};{bot[1]};{bot[2]}m'), '▀'
            if want != state:
                line += '\033[0m' + want[0] + want[1]
                state = want
            line += ch
        lines.append(line.rstrip() + '\033[0m')
    return lines


def show(color, animate):
    """Print the logo, then the sails' fall: played in place, or its last frame."""
    cols, rows = shutil.get_terminal_size()
    for line in logo_lines(color, cols if color else None):
        print(line, flush=True)
    if not color:
        return  # the art needs colour to read
    shots = frames()
    width = max(0, min(REACH, cols - INDENT - 1))  # a narrow window cuts the right side off
    if not animate or width < SIDE or rows < H // 2 + 8:
        for line in render(shots[-1][0], width):
            print(line)
        sys.stdout.flush()
        return
    sys.stdout.write('\033[?25l')  # hide the cursor while it plays
    try:
        for n, (grid, secs, _) in enumerate(shots):
            if n:
                sys.stdout.write(f'\033[{H // 2}F')
            sys.stdout.write(''.join(line + '\033[K\n' for line in render(grid, width)))
            sys.stdout.flush()
            time.sleep(secs)
        time.sleep(0.6)
    finally:
        sys.stdout.write('\033[?25h')
        sys.stdout.flush()


# Where the page puts it: the logo, then the art right under it.
ART_ROWS = 6 + H // 2
ART_COLS = INDENT + W
HOLD = 2.5                                 # seconds the signed stamp stays up each loop
ANSI = re.compile(r'\033\[[0-9;?]*[A-Za-z]')


def visible(text):
    return len(ANSI.sub('', text))


class ArtLoop:
    """The sails' fall, played again and again at one place on the screen."""

    def __init__(self, top):
        self.top, self.seed, self.n, self.due = top, 7, 0, 0.0
        self.shots = frames(self.seed)
        self.fires = {}                    # letter: when it fires its bolt (monotonic seconds)

    def draw(self, grid):
        out = []
        for i, line in enumerate(render(grid)):
            room = INDENT + REACH if i == 0 else ART_COLS      # its top line reaches under the whole logo
            out.append(f'\033[{self.top + i};1H{line}' + ' ' * (room - visible(line)))
        sys.stdout.write(''.join(out))

    def tick(self, now):
        if now < self.due:
            return
        if self.n == 0:                    # a new fall: note when each letter will fire
            t = now
            for _, secs, fired in self.shots:
                for ch in fired:
                    self.fires[ch] = t
                t += secs
        grid, secs, _ = self.shots[self.n]
        self.draw(grid)
        self.n += 1
        if self.n == len(self.shots):      # the stamp is up: hold it, then a new fall
            secs = HOLD
            self.seed += 1
            self.shots, self.n = frames(self.seed), 0
        self.due = now + secs


# The logo's R, G and B, lit like lights.
GLOW_FPS = 30
BREATH = 3.0                               # seconds for one slow breath, passing R to G to B
SHINE_EVERY, SHINE_TIME, SHINE_BAND = 4.0, 0.9, 5.0  # a shine runs across them now and then
CHARGE = 0.4                               # seconds a letter powers up before it fires
HOT = (255, 255, 255)


class Glow:
    """R, G and B lit like lights: a slow breath passing from one to the next,
    a shine running across them every few seconds, and each one powering up,
    crackling, then flashing white as it fires its bolt (when: ArtLoop.fires)."""

    def __init__(self, top, fires):
        self.top, self.fires, self.due = top, fires, 0.0
        self.rng = random.Random(1)
        self.cells = []                    # (row, screen column, char, letter, x)
        for ch, at, lit in letters():
            if lit:
                x = INDENT + at
                for r, text in enumerate(LOGO[ch]):
                    self.cells += [(r, x + i + 1, c, ch, x + i) for i, c in enumerate(text) if c != ' ']
        self.run = (min(c[4] for c in self.cells), max(c[4] for c in self.cells))

    def colour(self, ch, x, now, crackle):
        k = 'RGB'.index(ch)
        breath = 0.8 + 0.1 * (1 + math.cos(2 * math.pi * (now / BREATH - k / 3)))
        base = tuple(round(v * breath) for v in LETTER_COLOUR[ch])
        lo, hi = self.run
        centre = lo - SHINE_BAND + (hi - lo + 2 * SHINE_BAND) * (now % SHINE_EVERY) / SHINE_TIME
        d = abs(x - centre) / SHINE_BAND
        heat = 0.55 * (1 - d * d) ** 2 if d < 1 else 0.0
        since = now - self.fires.get(ch, -99.0)
        if -CHARGE < since < 0:
            heat = max(heat, 0.6 * (1 + since / CHARGE) ** 2 * crackle)
        elif since >= 0:
            heat = max(heat, math.exp(-since / 0.25))
        return toward(base, HOT, heat)

    def draw(self, now, still=False):
        crackle = {ch: self.rng.uniform(0.55, 1.0) for ch in 'RGB'}
        out, at, ink = ['\033[1m'], None, None
        for r, col, c, ch, x in self.cells:
            if at != (r, col):
                out.append(f'\033[{self.top + r};{col}H')
            colour = LETTER_COLOUR[ch] if still else self.colour(ch, x, now, crackle[ch])
            if colour != ink:
                out.append(fg(colour))
                ink = colour
            out.append(c)
            at = (r, col + 1)
        out.append('\033[0m')
        sys.stdout.write(''.join(out))
        self.due = now + 1 / GLOW_FPS

    def tick(self, now):
        if now >= self.due:
            self.draw(now)
