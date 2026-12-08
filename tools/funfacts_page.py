"""The fun facts' page: where everything goes on the screen.

tools/funfacts.py says what the page says and tools/funfacts_art.py draws the logo
and the sails; this file lays the page out.

In a colour terminal wide and tall enough, everything is on one screen, on a grid:

    ORCHESTRATORGB logo ......  | the masthead: big numbers in the logo's lettering
    the sails' fall  | panels                | panels                | panels
    panels           |                       |                       |

The logo and the art keep the top left, looping until Ctrl-C. The logo is wider than
the art's column, so the masthead's numbers take the places to the right of it. Every
panel is PANEL characters wide, so their headings and columns line up down the page,
and the panels are flowed into the columns in their order so that the columns end as
level as they can. The row between the masthead and the panels stays empty: the art's
bolts cross it from the logo's R, G and B. The panels' colours run through the
spectrum in reading order, red to pink. Lines come up one by one (for filming), or
all at once with fast.

Anywhere else (a narrow or short window, a pipe, no colour) the same panels are
printed top to bottom and the art plays once.
"""

import colorsys
import shutil
import sys
import textwrap
import time

import funfacts_art as art

PANEL = 86                     # a panel's width in characters
CELL = PANEL // 2              # a masthead number with its words: two to a column
GAP = 4                        # spaces between columns, at least
MARGIN = art.INDENT            # the page's left edge is the logo's
MAST_ROWS = 6                  # the masthead is as tall as the logo
LINE_S, PANEL_S, CELL_S = 0.03, 0.3, 0.22   # seconds before a line, a panel's heading, a masthead number

# Greys, so that the weight of a line comes from its brightness: a terminal's font may be
# bold throughout, and bold on bold shows nothing.
VALUE = '1;38;5;231'           # what a line is about: white
TEXT = '38;5;252'              # a line that is all words: nearly white
LABEL = '38;5;247'             # what a line is called: grey
NOTE = '38;5;244'              # the aside after a value: a little darker
FAINT = '38;5;239'             # rules and leader dots


def tint(rgb, bold=False):
    return ('1;' if bold else '') + '38;2;%d;%d;%d' % rgb


def spectrum(i, n):
    """The colour of the i-th of n things in reading order: red through to pink."""
    h = 0.0 if n < 2 else 0.86 * i / (n - 1)
    r, g, b = colorsys.hsv_to_rgb(h, 0.62, 1.0)
    return (round(255 * r), round(255 * g), round(255 * b))


class Line:
    """One line of the page: spans of (style, text), a style being what goes between
    ESC[ and m, or '' for none."""

    def __init__(self, *spans, wait=LINE_S):
        self.spans = [(s, t) for s, t in spans if t]
        self.wait = wait

    @property
    def width(self):
        return sum(len(t) for _, t in self.spans)

    def show(self, color):
        if not color:
            return ''.join(t for _, t in self.spans).rstrip()
        return ''.join(f'\033[{s}m{t}\033[0m' if s else t for s, t in self.spans)


class Panel:
    """One section: a heading, a sentence that says what it is, and its lines.

    row(label, value, note) lines are a table: every label in the panel is as wide as
    its widest, the values start under one another, and so do the notes after the
    short values. A note too long for the line goes on under itself."""

    SHORT = 24                 # values up to this long share a column; a longer one pushes its own note

    def __init__(self, title, lede=''):
        self.title, self.lede, self.items, self.colour = title, lede, [], (255, 255, 255)

    def row(self, label, value='', note=''):
        self.items.append(('row', label, str(value), note))

    def add(self, *spans):
        """A line of its own, as spans; it must fit PANEL."""
        self.items.append(('line', Line(*spans)))

    def gap(self):
        self.items.append(('line', Line()))

    def lines(self):
        c = self.colour
        chip = f' {self.title} '
        out = [Line(('1;38;5;16;48;2;%d;%d;%d' % c, chip), (tint(c), '━' * (PANEL - len(chip))), wait=PANEL_S)]
        for text in textwrap.wrap(self.lede, PANEL):
            out.append(Line((tint(c), text)))
        rows = [i for i in self.items if i[0] == 'row']
        lw = max((len(i[1]) for i in rows), default=0)
        lw += 2 if lw else 0               # a panel whose rows have no label starts at its edge
        vw = max((len(i[2]) for i in rows if len(i[2]) <= self.SHORT), default=0)
        for item in self.items:
            if item[0] == 'line':
                out.append(item[1])
                continue
            _, label, value, note = item
            head = [(LABEL, label.ljust(lw))]
            at = lw
            if value:
                head.append((VALUE, value))
                at += len(value)
            if not note:
                out.append(Line(*head))
                continue
            style = NOTE if value else TEXT            # words with no value before them are the line itself
            if value:
                pad = max(2, lw + vw + 2 - at)
                head.append(('', ' ' * pad))
                at += pad
            words = textwrap.wrap(note, max(20, PANEL - at)) or ['']
            out.append(Line(*head, (style, words[0])))
            out.extend(Line(('', ' ' * at), (style, more)) for more in words[1:])
        return out


class Stat:
    """A masthead number: big digits in the logo's lettering, its words beside them,
    a line each, folded where the digits leave a line too little room in the cell."""

    def __init__(self, number, title, *words):
        self.number, self.title, self.words, self.colour = str(number), title, words, (255, 255, 255)

    def lines(self):
        glyphs = [art.DIGITS[ch] for ch in self.number if ch in art.DIGITS]
        wide = sum(len(g[0]) for g in glyphs) + len(glyphs) - 1
        room = CELL - wide - 3                        # two spaces after the digits, one before the next cell
        text = []
        if room >= 6:                                 # a number that fills its cell stands alone
            text = [(VALUE, t) for t in textwrap.wrap(self.title, room)]
            text += [(LABEL, t) for words in self.words for t in textwrap.wrap(words, room)]
            text = [(s, t[:room]) for s, t in text[:MAST_ROWS]]
        first = (MAST_ROWS - len(text)) // 2          # the words stand in the middle of the digits' height
        out = []
        for r in range(MAST_ROWS):
            digits = ' '.join(g[r] for g in glyphs)[:CELL]      # a number wider than its cell is cut, not spilt
            style, word = text[r - first] if 0 <= r - first < len(text) else ('', '')
            line = Line((tint(self.colour, bold=True), digits), ('', '  ' if word else ''), (style, word), wait=0.0)
            out.append(Line(*line.spans, ('', ' ' * (CELL - line.width)), wait=0.0))
        out[0].wait = CELL_S
        return out

    def plain(self):
        return f'{self.number} {self.title} ' + ' '.join(self.words)


def colour_in(stats, panels):
    for i, panel in enumerate(panels):
        panel.colour = spectrum(i, len(panels))
    for i, stat in enumerate(stats):
        stat.colour = spectrum(i, len(stats))


def flow(heights, room):
    """Panels down columns in their order, a blank line between two, each column
    holding at most its room: columns of panel indexes, or None when they do not fit."""
    columns, i = [], 0
    for most in room:
        column, used = [], 0
        while i < len(heights) and used + bool(column) + heights[i] <= most:
            used += bool(column) + heights[i]
            column.append(i)
            i += 1
        columns.append(column)
    return columns if i == len(heights) else None


def arrange(panels, cols, rows):
    """The one-screen grid for this window, or None when the page cannot fit it:
    (each column's left edge, each column's first row, the columns' panels)."""
    side = (cols - 2 * MARGIN - art.W) // (PANEL + GAP)        # panel columns beside the art
    if side < 1:
        return None
    spare = cols - 2 * MARGIN - art.W - side * (PANEL + GAP)
    gap = GAP + min(4, spare // side)                          # a wide window spreads the columns a little
    left = MARGIN + 1
    xs = [left] + [left + art.W + gap + i * (PANEL + gap) for i in range(side)]
    tops = [art.ART_ROWS + 2] + [MAST_ROWS + 2] * side
    last = rows - 4                # then a clear row, the footer, and the row the cursor waits on
    heights = [len(p.lines()) for p in panels]
    for bottom in range(min(tops), last + 1):                  # the highest bottom edge that holds them all
        columns = flow(heights, [bottom - top + 1 for top in tops])
        if columns is not None:
            return xs, tops, columns
    return None


def mast_places(xs):
    """Where the masthead's numbers go: two to a column beside the art, left to right,
    in every place that is clear of the logo."""
    logo_end = art.INDENT + art.LOGO_W
    return [x for column in xs[1:] for x in (column, column + CELL) if x > logo_end + 2]


def scroll(stats, panels, footer, color, fast):
    """Top to bottom, as a small window, a plain terminal or a pipe sees it."""
    cols = shutil.get_terminal_size().columns
    print()
    art.show(color, animate=not fast)
    print()
    across = (cols - MARGIN) // CELL if color else 0
    if across:
        for i in range(0, len(stats), across):
            cells = [s.lines() for s in stats[i:i + across]]
            for r in range(MAST_ROWS):
                print(' ' * MARGIN + ''.join(c[r].show(color) for c in cells))
            print()
    else:
        for stat in stats:
            print(' ' * MARGIN + stat.plain())
        print()
    for panel in panels:
        for line in panel.lines():
            if not fast:
                time.sleep(line.wait)
            print(' ' * MARGIN + line.show(color), flush=True)
        print()
    for text in textwrap.wrap(footer, min(PANEL, max(20, cols - 2 * MARGIN))):
        print(' ' * MARGIN + Line((NOTE, text)).show(color))


def present(stats, panels, footer, color, fast):
    """Show the logo, the art, the masthead numbers and the panels."""
    colour_in(stats, panels)
    cols, rows = shutil.get_terminal_size()
    plan = arrange(panels, cols, rows) if color else None
    if plan is None:
        scroll(stats, panels, footer, color, fast)
        return
    xs, tops, columns = plan
    placed = []                            # (row, column, text, seconds to wait first), in reading order
    for stat, x in zip(stats, mast_places(xs)):
        placed += [(1 + r, x, line.show(True), line.wait) for r, line in enumerate(stat.lines())]
    for x, top, column in zip(xs, tops, columns):
        y = top
        for i in column:
            for line in panels[i].lines():
                placed.append((y, x, line.show(True), line.wait))
                y += 1
            y += 1
    foot = (rows - 2, xs[0], Line((NOTE, footer[:cols - 2 * MARGIN])).show(True), PANEL_S)
    wait_row = rows - 1                    # where the cursor waits, and where ^C echoes
    out = sys.stdout
    loop = art.ArtLoop(MAST_ROWS + 1)
    glow = art.Glow(1, loop.fires)
    try:
        out.write('\033[2J\033[H\033[?25l')
        for i, line in enumerate(art.logo_lines(True)):
            out.write(f'\033[{1 + i};1H{line}')
        if fast:
            for y, x, text, _ in placed + [foot]:
                out.write(f'\033[{y};{x}H{text}')
            loop.draw(loop.shots[-1][0])
            return
        placed.append(foot)
        due, k = time.monotonic() + 0.8, 0             # the facts start once the sails are up
        while True:
            now = time.monotonic()
            loop.tick(now)
            glow.tick(now)
            while k < len(placed) and now >= due:
                y, x, text, _ = placed[k]
                out.write(f'\033[{y};{x}H{text}')
                k += 1
                if k < len(placed):
                    due += placed[k][3]
            out.write(f'\033[{wait_row};1H')
            out.flush()
            nxt = min(loop.due, glow.due, due if k < len(placed) else float('inf'))
            time.sleep(max(0.0, nxt - time.monotonic()))
    except KeyboardInterrupt:
        pass
    finally:
        glow.draw(0.0, still=True)         # leave R, G and B in their own colours
        out.write(f'\033[0m\033[{wait_row};1H\033[?25h\n')
        out.flush()
