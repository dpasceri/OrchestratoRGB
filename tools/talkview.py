#!/usr/bin/env python3
"""See the deck's dictation page off the hardware, and what it costs.

    python3 tools/talkview.py OUT_DIR [--themes ember,beads,firefly] [--seconds 8]

Plays a made-up voice (no microphone: a few phrases worked out from the time alone, with
pauses, the same every run) through the page's own code: the numbers as a dictation
service sends them, dictation.Meter, dictation_art's picture, and panel.Panel's parts as
they would go to a deck. Writes, for each theme:
- page-THEME-NN.png: the whole glass at twelve moments, from the page opening through
  quiet, talk and a pause;
- keys-THEME-NN.png: the same as it is seen on a deck, the screen whole and each key a
  window, with what the keys' frame covers left dark;
- sheet-THEME.png: those twelve side by side, small, the second row as seen on a deck;
- door-THEME.png: the key on the main page, awake and asleep;
and prints, for each theme: how long a picture takes to draw (the middle one and the
slowest, in ms), how much of the glass changes a frame and how many kilobytes that is on
the wire, and how many pictures a second the deck would get of it. That last number is
worked out on the careful side: every part is counted in the whole 1 KB pages it is sent
in, at the slowest rate a deck was seen to take pages (about 1,070 a second), and the
time to draw and pack each picture is added. The page asks for 30.

Opens nothing: no deck, no microphone, no service, no app."""
import argparse
import math
from pathlib import Path
import sys
import time

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from orchestratorgb.devices.deck import deck as deckmod, dictation, panel      # noqa: E402
from orchestratorgb.devices.deck.deck_icons import _asleep     # noqa: E402

FEED_HZ = 62.5              # a service's frames a second
PAGE = deckmod.OUT_LEN - 16 # the bytes of JPEG in one page of a region write (deck.Deck.lcd_jpeg)
DECK_PAGES_S = 1070.0       # what a deck takes: the slowest it was seen to, in pages a second
STARTING_S = 0.4            # the made-up service says it listens this long after the page opens
MOMENTS = 12


def _noise(n):
    """0..1, the same for the same n: no dice."""
    n = (n * 2654435761) & 0xFFFFFFFF
    n ^= n >> 15
    return ((n * 2246822519) & 0xFFFFFFFF) / 0xFFFFFFFF


def voice(at):
    """The made-up voice's frame at second `at`, as a service sends it: FRAME bytes. Phrases of
    about two seconds with a breath between, syllables four a second, two bands of strength
    that wander as vowels do, a hiss now and then, over a steady low noise."""
    phrase = at % 2.6
    talking = phrase < 2.0
    syllable = max(0.0, math.sin(math.pi * ((at * 4.2) % 1.0))) ** 0.7 if talking else 0.0
    swell = math.sin(math.pi * min(1.0, phrase / 2.0)) ** 0.5 if talking else 0.0
    first = 3.0 + 3.0 * (0.5 + 0.5 * math.sin(at * 2.1))          # the lower strong band wanders
    second = 10.0 + 5.0 * (0.5 + 0.5 * math.sin(at * 1.3 + 1.0))  # and the higher one
    hiss = talking and (at * 4.2) % 5.0 > 4.2
    bands, loudest = [], -100.0
    for band in range(dictation.BANDS):
        level = -74.0 + 4.0 * _noise(int(at * FEED_HZ) * 31 + band)        # the room
        if syllable:
            shape = (26.0 * math.exp(-((band - first) / 2.2) ** 2) + 20.0 * math.exp(-((band - second) / 2.6) ** 2)
                     + (22.0 * math.exp(-((band - 20.0) / 2.5) ** 2) if hiss else 0.0) - 0.5 * band)
            level = max(level, -52.0 + shape * (0.35 + 0.65 * syllable * swell) + 3.0 * _noise(int(at * FEED_HZ) * 17 + band))
        bands.append(level)
        loudest = max(loudest, level)
    numbers = [loudest + 3.0] + bands
    return bytes([dictation.MARK] + [max(0, min(255, round((db + 100.0) * 2.55))) for db in numbers])


def most(frames):
    """What Line.take hands over: each byte the most it was in `frames`."""
    out = None
    for frame in frames:
        out = frame if out is None else bytes(map(max, out, frame))
    return out


def seen(img):
    """img as a deck shows it: the screen whole, each key a window, the rest dark."""
    out = Image.new('RGB', img.size, (14, 14, 16))
    out.paste(img.crop(panel.SCREEN), panel.SCREEN[:2])
    for key in range(deckmod.KEYS):
        box = panel.key_box(key)
        out.paste(img.crop(box), box[:2])
    return out


def play(theme, seconds, out):
    art, meter, glass = dictation.Art(), dictation.Meter(), panel.Panel()
    stills_at = [seconds * n / (MOMENTS - 1) for n in range(MOMENTS)]
    stills, draws, sizes, shares = [], [], [], []
    now, fed, frames, listening_at = 0.0, 0, 0, None
    while now <= seconds:
        state = 'starting' if now < STARTING_S else 'listening'
        if state == 'listening' and listening_at is None:
            listening_at = now
        upto = int(now * FEED_HZ)
        heard = most(voice(n / FEED_HZ) for n in range(fed, upto + 1)) if state == 'listening' else None
        fed = upto + 1
        levels = meter.step(heard, now) if state == 'listening' else dictation.SILENT
        began = time.perf_counter()
        img = art.panel(theme, levels, state, now, now - (listening_at or 0.0))
        draws.append(time.perf_counter() - began)
        parts = glass.parts(img)
        pages = sum(math.ceil(len(deckmod.Deck.jpeg(img.crop(box))) / PAGE) for box in parts)
        work = time.perf_counter() - began          # drawn, compared and packed: the deck's worker does all three
        size = pages * deckmod.OUT_LEN
        glass.shown = img
        if frames:                      # the first picture goes whole: it is no measure of the rest
            sizes.append(size)
            shares.append(sum((r - l) * (b - t) for l, t, r, b in parts) / (panel.W * panel.H))
        while stills_at and now >= stills_at[0]:
            stills.append(img)
            stills_at.pop(0)
        frames += 1
        now += max(1.0 / dictation.HZ, work + pages / DECK_PAGES_S)      # the next one goes when this one is made and in
    stills.extend([img] * len(stills_at))       # a moment the play stopped just short of: its last picture
    for n, img in enumerate(stills):
        img.save(out / f'page-{theme}-{n:02d}.png')
        seen(img).save(out / f'keys-{theme}-{n:02d}.png')
    sheet = Image.new('RGB', (len(stills) * 184 + 4, 2 * 324 + 4), (40, 40, 44))
    for n, img in enumerate(stills):
        sheet.paste(img.reduce(4), (4 + n * 184, 4))
        sheet.paste(seen(img).reduce(4), (4 + n * 184, 328))
    sheet.save(out / f'sheet-{theme}.png')
    door = Image.new('RGB', (2 * deckmod.KEY_PX + 12, deckmod.KEY_PX + 8), (40, 40, 44))
    door.paste(art.door(theme), (4, 4))
    door.paste(_asleep(art.door(theme)), (deckmod.KEY_PX + 8, 4))
    door.save(out / f'door-{theme}.png')
    draws.sort()
    said = (f'{theme}: a picture takes {draws[len(draws) // 2] * 1000:.1f} ms to draw (the slowest {draws[-1] * 1000:.1f}); '
            f'{100 * sum(shares) / len(shares):.0f} % of the glass changes a frame, {sum(sizes) / len(sizes) / 1024:.1f} KB; '
            f'the deck would get {(frames - 1) / seconds:.0f} pictures a second of {dictation.HZ}')
    if art.failed:
        said += f"; FAILED and shown plain: {', '.join(sorted(art.failed))}"
    return said


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('out', type=Path)
    ap.add_argument('--themes', default=','.join(dictation.THEMES))
    ap.add_argument('--seconds', type=float, default=8.0)
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    for theme in args.themes.split(','):
        if theme not in dictation.THEMES:
            ap.error(f'no theme {theme}: one of {", ".join(dictation.THEMES)}')
        print(play(theme, args.seconds, args.out), flush=True)
    print(f'pictures in {args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
