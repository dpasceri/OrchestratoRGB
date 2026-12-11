#!/usr/bin/env python3
"""See the deck screen's fans gauge name the fans' dial's ways, off the hardware.

    python3 tools/gaugeview.py OUT_DIR [--themes ember,beads,firefly] [--start pc1,pc2,sync] [--scale 3]

Plays the knob on each theme's own screen at the LCD's rate (gauges.Dashboard, its
clock replaced by one that steps 1/18 s a frame): the word at rest on the way it
starts in, a double tap at 0.5 s (the row opens), another at 1.5 s (the line slides
on), and the row leaving 1.6 s after that. Writes, for each theme and start:
- strip-THEME-START-PHASE.png: the gauge's lower part, enlarged, every frame of the
  double tap from rest (open), the one while the row stands (step) and the row
  leaving (close), each frame labelled with the seconds since the last step;
- still-THEME-START-MOMENT.png: the whole screen at rest, opening, with the row
  open, closing, and at rest again;
and prints, for each phase, the most the moving word's middle and the line's two
ends moved in one frame (px), so that a hop shows as a number.

Opens nothing: no deck, no hub, no app (it imports the gauges and the theme screens)."""
import argparse
from pathlib import Path
import sys
from unittest import mock

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from orchestratorgb.devices.deck import backdrops, gauges      # noqa: E402
from orchestratorgb.engine.stretch import nearest        # noqa: E402

DT = 1 / 18
CENTER = gauges.CENTERS[1]
CROP = (CENTER[0] - 132, CENTER[1] + 84, CENTER[0] + 132, CENTER[1] + 156)   # the words under the fans' number
WAYS = ('pc1', 'pc2', 'sync')
NUMBERS = {'pc1': 50, 'pc2': 38, 'sync': 30}
TAPS = (0.5, 1.5)          # seconds into the play: the knob steps to the next way
END = 3.6
PHASES = {'open': (0.4, 0.95), 'step': (1.45, 1.95), 'close': (3.05, 3.6)}
MOMENTS = {'rest': 0.4, 'opening': 0.5 + 3 * DT, 'row': 1.3, 'row-next': 2.5, 'closing': 3.1 + 3 * DT,
           'rest-again': END}


class Telemetry:
    def link_mean(self, what, channels):
        return 27.4 if channels == gauges.AIR['in'] else 33.1


def play(theme, start, back):
    """[(t, stepped, screen, (open, mover middle, line front, line back))] a frame each."""
    dash = gauges.Dashboard(Telemetry(), warm=False)
    clock = [1000.0]
    frames = []
    seen = {}
    draw_line = gauges._line_at

    def spy(d, left, length, color, level):     # where the line was drawn, for the hop numbers
        seen['line'] = (left, left + length)
        draw_line(d, left, length, color, level)

    with mock.patch.object(gauges.time, 'monotonic', lambda: clock[0]), \
            mock.patch.object(gauges, '_line_at', spy):
        t = 0.0
        while t <= END + 1e-9:
            taps = [tap for tap in TAPS if t >= tap - 1e-9]
            way = WAYS[(WAYS.index(start) + len(taps)) % 3]
            stepped = t - taps[-1] if taps else None
            img = back.render(20.0 + t).copy() if back else Image.new('RGB', (720, 384), (12, 10, 30))
            seen.clear()
            dash.draw(img, theme, 80, NUMBERS[way], '', None, (way, stepped, 860))
            row = dash.fan.row
            rest, (rx, _) = gauges._word_at(row.mover)
            slot = gauges._row_layout()[row.mover][2]
            mid = rx + rest.width / 2 + (slot - rx - rest.width / 2) * gauges._ease(row.o)
            frames.append((t, stepped, img, (row.o, (row.mover, mid)) + seen.get('line', (None, None))))
            t += DT
            clock[0] += DT
    return frames


def label_font():
    try:
        return ImageFont.truetype(gauges.FONT_FALLBACK, 13)
    except OSError:
        return ImageFont.load_default()


def picked(frames, phase):
    lo, hi = PHASES[phase]
    return [f for f in frames if lo - 1e-9 <= f[0] <= hi + 1e-9]


def strip(frames, scale):
    w, h = (CROP[2] - CROP[0]) * scale, (CROP[3] - CROP[1]) * scale
    sheet = Image.new('RGB', (w, (h + 18) * len(frames)), (40, 40, 40))
    d = ImageDraw.Draw(sheet)
    f = label_font()
    for i, (t, stepped, img, (o, *_)) in enumerate(frames):
        y = i * (h + 18)
        d.text((4, y + 2), f't={t:5.3f}  stepped={"-" if stepped is None else f"{stepped:5.3f}"}  open={o:4.2f}',
               fill=(220, 220, 220), font=f)
        sheet.paste(nearest(img.crop(CROP), (w, h)), (0, y + 18))
    return sheet


def hops(frames):
    """The most the moving word's middle and each of the line's ends moved in one frame."""
    most = [0.0, 0.0, 0.0]
    for a, b in zip(frames, frames[1:]):
        (ma, wa), (mb, wb) = a[3][1], b[3][1]
        if ma == mb:                                # the same word, not the next one to glide
            most[0] = max(most[0], abs(wb - wa))
        for k in (1, 2):
            pa, pb = a[3][1 + k], b[3][1 + k]
            if pa is not None and pb is not None:
                most[k] = max(most[k], abs(pb - pa))
    return most


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('out')
    ap.add_argument('--themes', default='ember,beads,firefly')
    ap.add_argument('--start', default='pc1,pc2,sync')
    ap.add_argument('--scale', type=int, default=3)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    print('most moved in one frame, px: the word\'s middle / the line\'s left end / its right end')
    for theme in args.themes.split(','):
        back = backdrops.create(theme)
        for start in args.start.split(','):
            frames = play(theme, start, back)
            for phase in PHASES:
                strip(picked(frames, phase), args.scale).save(out / f'strip-{theme}-{start}-{phase}.png')
                word, left, right = hops(picked(frames, phase))
                print(f'  {theme:8s} from {start:4s} {phase:5s}  {word:5.1f} / {left:5.1f} / {right:5.1f}')
            for moment, at in MOMENTS.items():
                img = min(frames, key=lambda f: abs(f[0] - at))[2]
                img.save(out / f'still-{theme}-{start}-{moment}.png')
    print(f'pictures in {out}')


if __name__ == '__main__':
    main()
