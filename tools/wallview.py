#!/usr/bin/env python3
"""See the deck's wallpaper page off the hardware, and what it costs.

    python3 tools/wallview.py OUT_DIR [--themes ember,beads,firefly] [--seconds 8] [--from 0] [--film] [--own [DIR]]

Draws each theme's wallpaper (orchestratorgb/themes/<theme>/deck_wallpaper.py) through the
page's own code, wallpaper.Art's guard and panel.Panel's parts as they would go to a deck,
for `--seconds` from second `--from` of the page. Writes, for each theme:
- page-THEME-NN.png: the whole glass at twelve moments;
- keys-THEME-NN.png: the same as it is seen on a deck, the screen whole and each key a
  window, with what the keys' frame covers left dark;
- sheet-THEME.png: those twelve side by side, small, the second row as seen on a deck;
- dim-THEME.png: the picture as seen on a deck with the lights turned down to 40 %, beside
  the same at full;
- parts-THEME.png: one frame as seen on a deck, with the parts of it that had changed since
  the frame before framed in white: where the picture's bytes go;
- with --film, film-THEME.png: the seconds as seen on a deck, a moving picture (APNG), half size;
and prints, for each theme: how long the first picture takes (what is made once) and a
picture after it (the middle one and the slowest, in ms), how much of the glass changes
a frame and how many kilobytes a second a deck would be sent, and how many pictures a
second the deck would get of it. The last two are worked out on the careful side: every
part is counted in the whole 1 KB pages it is sent in, at the slowest rate a deck was seen
to take pages (about 1,070 a second), and the time to draw and pack each picture is added.
The page asks for 30 pictures a second and may cost a deck up to 1,000 KB a second, all
its line takes (wallpaper.MOST_KB_S; tests/wallpaper_art.py holds a theme's file to that).

With --own a theme this PC has a picture of its own for is drawn from that (wallpaper.OWN in
the PC's own folder, or DIR), as the app shows it, and the line says which it was. Without it
the project's are drawn, whatever the PC has.

Opens nothing: no deck, no screen saver, no app."""
import argparse
import math
from pathlib import Path
import sys
import time

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from orchestratorgb.devices.deck import deck as deckmod, deck_icons, panel, wallpaper      # noqa: E402
from orchestratorgb.engine.state import state_dir       # noqa: E402

PAGE = deckmod.OUT_LEN - 16 # the bytes of JPEG in one page of a region write (deck.Deck.lcd_jpeg)
DECK_PAGES_S = 1070.0       # what a deck takes: the slowest it was seen to, in pages a second
MOST_KB_S = wallpaper.MOST_KB_S     # what the page may cost a deck, in KB a second
MOMENTS = 12
DIM = 0.4


def seen(img):
    """img as a deck shows it: the screen whole, each key a window, the rest dark."""
    out = Image.new('RGB', img.size, (14, 14, 16))
    out.paste(img.crop(panel.SCREEN), panel.SCREEN[:2])
    for key in range(deckmod.KEYS):
        box = panel.key_box(key)
        out.paste(img.crop(box), box[:2])
    return out


def cost(glass, img):
    """What sending img after what the glass shows would cost a deck: (its parts, the 1 KB
    pages they are sent in). The glass then shows img."""
    parts = glass.parts(img)
    pages = sum(math.ceil(len(deckmod.Deck.jpeg(img.crop(box))) / PAGE) for box in parts)
    glass.shown = img
    return parts, pages


def play(theme, start, seconds, out, film, own=None):
    art, glass = wallpaper.Art(own=own), panel.Panel()
    began = time.perf_counter()
    art.panel(theme, start)                     # what is made once is made
    first = time.perf_counter() - began
    stills_at = [start + seconds * n / (MOMENTS - 1) for n in range(MOMENTS)]
    stills, draws, sizes, shares, reel = [], [], [], [], []
    marked = None
    now, frames = start, 0
    while now <= start + seconds:
        began = time.perf_counter()
        img = art.panel(theme, now)
        draws.append(time.perf_counter() - began)
        parts, pages = cost(glass, img)
        work = time.perf_counter() - began          # drawn, compared and packed: the deck's worker does all three
        if frames:                      # the first picture goes whole: it is no measure of the rest
            sizes.append(pages * deckmod.OUT_LEN)
            shares.append(sum((r - l) * (b - t) for l, t, r, b in parts) / (panel.W * panel.H))
            if marked is None and parts and now - start >= seconds / 2:
                marked = seen(img)
                draw = ImageDraw.Draw(marked)
                for box in parts:
                    draw.rectangle((box[0], box[1], box[2] - 1, box[3] - 1), outline=(255, 255, 255))
        while stills_at and now >= stills_at[0]:
            stills.append(img)
            stills_at.pop(0)
        if film:
            reel.append(seen(img).reduce(2))
        frames += 1
        now += max(1.0 / wallpaper.HZ, work + pages / DECK_PAGES_S)      # the next one goes when this one is made and in
    stills.extend([img] * len(stills_at))       # a moment the play stopped just short of: its last picture
    for n, img in enumerate(stills):
        img.save(out / f'page-{theme}-{n:02d}.png')
        seen(img).save(out / f'keys-{theme}-{n:02d}.png')
    sheet = Image.new('RGB', (len(stills) * 184 + 4, 2 * 324 + 4), (40, 40, 44))
    for n, img in enumerate(stills):
        sheet.paste(img.reduce(4), (4 + n * 184, 4))
        sheet.paste(seen(img).reduce(4), (4 + n * 184, 328))
    sheet.save(out / f'sheet-{theme}.png')
    middle = stills[len(stills) // 2]
    dim = Image.new('RGB', (2 * panel.W + 12, panel.H + 8), (40, 40, 44))
    dim.paste(seen(deck_icons._scaled(middle, DIM)), (4, 4))
    dim.paste(seen(middle), (panel.W + 8, 4))
    dim.save(out / f'dim-{theme}.png')
    (marked if marked is not None else seen(middle)).save(out / f'parts-{theme}.png')
    if film and reel:
        reel[0].save(out / f'film-{theme}.png', save_all=True, append_images=reel[1:],
                     duration=round(1000 * seconds / len(reel)), loop=0)
    draws.sort()
    rate = (frames - 1) / seconds
    kb_s = sum(sizes) / 1024 / seconds if sizes else 0.0
    said = (f'{theme}: the first picture takes {first * 1000:.0f} ms; a picture takes {draws[len(draws) // 2] * 1000:.1f} ms '
            f'to draw (the slowest {draws[-1] * 1000:.1f}); '
            f'{100 * sum(shares) / max(1, len(shares)):.0f} % of the glass changes a frame, {kb_s:.0f} KB a second '
            f'of the {MOST_KB_S} a deck takes; the deck would get {rate:.0f} pictures a second of {wallpaper.HZ}')
    if kb_s > MOST_KB_S:
        said += "; TOO MUCH: more than a deck's line takes"
    if theme in art.mine:
        said += "; this PC's own picture"
    if art.failed:
        said += f"; FAILED and shown plain: {', '.join(sorted(art.failed))}"
    return said


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('out', type=Path)
    ap.add_argument('--themes', default=','.join(wallpaper.THEMES))
    ap.add_argument('--seconds', type=float, default=8.0)
    ap.add_argument('--from', dest='start', type=float, default=0.0, help='the second of the page the play starts at')
    ap.add_argument('--film', action='store_true', help='also write the play as a moving picture (film-THEME.png)')
    ap.add_argument('--own', nargs='?', type=Path, const=True, default=None, metavar='DIR',
                    help="draw this PC's own pictures where it has them (from its own folder, or from DIR)")
    args = ap.parse_args(argv)
    if args.seconds <= 0:
        ap.error('--seconds must be more than 0')
    args.out.mkdir(parents=True, exist_ok=True)
    own = state_dir() / wallpaper.OWN if args.own is True else args.own
    for theme in args.themes.split(','):
        if theme not in wallpaper.THEMES:
            ap.error(f'no theme {theme}: one of {", ".join(wallpaper.THEMES)}')
        print(play(theme, args.start, args.seconds, args.out, args.film, own), flush=True)
    print(f'pictures in {args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
