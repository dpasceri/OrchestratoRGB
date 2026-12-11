#!/usr/bin/env python3
"""See Tornado Mode's show on the deck, off the hardware.

    python3 tools/tornadoview.py OUT_DIR [--themes ember,beads,firefly] [--runs launch,wrong,slow]
                                         [--no-strips]

Plays launches with a made-up clock: a tornado.Storm moved on by hand as
controls.Controls moves it (both knobs held, the code's keys pressed, time going by),
the keys and rings asked at the engine's rate (95 a second) over the theme's own rings
(its scene and two knobs, stepped as the engine steps them), the screen at the LCD's
rate (18 a second) over the theme's own animated screen, and the fans' speeds climbing
after touchdown as fans do. The runs:
- launch: the hold, the code (one key left waiting into its last seconds), the
  countdown, touchdown, the fans climbing, a hold to end it let go too soon, the
  hold that ends it, the calm;
- wrong: three keys of the code, then a wrong one;
- slow: two keys, then none.
Writes, for each theme and run:
- lcd-THEME-MOMENT.png: the screen as sent at a moment of each stage (720 x 384);
- deck-THEME-MOMENT.png: the deck's face then: the two knobs' rings, the screen, the
  twelve keys;
- strip-THEME-PHASE.png: the screen at every LCD frame of a stretch, labelled;
- lights-THEME-PHASE.png: the twelve keys (rows 0-11) and the eight ring lights
  (rows 12-19) at every engine frame of the stretch, one column a frame;
- keys-THEME-PHASE.png: the keys as their 3 x 4 grid and the rings as dots, small, at
  every other engine frame of the stretch;
- sheet-THEME.png: every lcd still of the theme on one page, half size, in order;
and prints, for each stretch, the most any key changed in one engine frame and any ring
light between two of its sends (0-255 a channel), the screen's mean change between two
frames, and each door's cost.

Opens nothing: no deck, no hub, no app, no network."""
import argparse
import math
import random
import sys
import time
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from orchestratorgb.themes import anims
from orchestratorgb.devices.deck import backdrops, controls, gauges, tornado, tornado_show
from orchestratorgb.engine import engine     # noqa: E402
from orchestratorgb.devices.deck.deck import KEYS, LCD_H, LCD_W, RING_ANGLE, RING_STEPS                       # noqa: E402

FPS = 95                 # the engine's frames (keys, rings)
LCD_HZ = engine.LCD_HZ   # the screen's
RING_HZ = engine.RING_HZ
START = 1000.0           # the made-up stopwatch's first second
WIND = dict(fans=26, cards=True, second=True, before=14200.0, top=47650.0, climb=1.6)


# -- the runs ---------------------------------------------------------------------------

def launch_script():
    """[(seconds from the hold, what happens)], the code's presses as 'key' (the lit
    one), 'wrong' (a key that is not), the knobs as 'both' and 'let go'."""
    events = [(0.0, 'both')]
    t = tornado.ARM_S + 0.01
    events.append((t, 'let go'))
    for wait in (0.9, 0.7, 0.8, 1.1, 0.6, 4.6, 0.7, 0.8, 0.6, 0.9):
        t += wait
        events.append((t, 'key'))
    on = t + tornado.COUNT_S
    events += [(on + 6.0, 'both'), (on + 6.9, 'let go'), (on + 9.0, 'both'),
               (on + 9.0 + tornado.STOP_S + 0.05, 'let go')]
    return events, on + 9.0 + tornado.STOP_S + tornado.CALM_S + 0.3


def wrong_script():
    t = tornado.ARM_S + 0.01
    events = [(0.0, 'both'), (t, 'let go')]
    for wait in (0.8, 0.7, 0.9):
        t += wait
        events.append((t, 'key'))
    events.append((t + 1.0, 'wrong'))
    return events, t + 1.0 + tornado.ABORT_S + 0.2


def slow_script():
    t = tornado.ARM_S + 0.01
    events = [(0.0, 'both'), (t, 'let go')]
    for wait in (0.8, 0.9):
        t += wait
        events.append((t, 'key'))
    return events, t + tornado.KEY_S + tornado.ABORT_S + 0.2


RUNS = {'launch': launch_script, 'wrong': wrong_script, 'slow': slow_script}


def wind_at(storm, now):
    """What controls.Controls.wind would say: the fans' speeds climbing after touchdown,
    falling back once it ends."""
    w = WIND
    if storm.stage == 'on':
        t = now - storm.since
        rpm = w['before'] + (w['top'] - w['before']) * (1 - math.exp(-t / w['climb']))
    elif storm.stage == 'calm':
        t = now - storm.since
        rpm = w['before'] + (w['top'] - w['before']) * math.exp(-t / 2.5)
    else:
        rpm = w['before']
    return tornado.Wind(w['fans'], rpm, w['cards'], w['second'])


class Theme:
    """The theme's own rings as the engine makes them: its scene and the two knobs,
    stepped every frame with the brightness at full and the fans' level (full while it
    blows)."""

    def __init__(self, name):
        self.scene = anims.SCENES[name]()
        self.frame = engine.Frame()
        self.dials = controls.Dials()
        self.hook = engine.desk_hooks(self.scene)['rings']

    def rings(self, t, dt, blowing):
        knobs = self.frame.dials = self.dials.step(dt, (1.0, 1.0 if blowing else 0.5))
        self.frame.clear()
        self.scene.render(self.frame, t, dt)
        self.hook(self.frame, t, dt, knobs)
        return list(self.frame.rings)


def play(theme, run, back, cost):
    """Every engine frame of a run: (seconds from the hold, storm, keys, rings, screen or
    None). The screen is drawn at the LCD's rate."""
    events, end = RUNS[run]()
    rng = random.Random(4)
    storm = tornado.OFF
    own = Theme(theme)
    frames = []
    pending = list(events)
    next_lcd = 0.0
    step = 1.0 / FPS
    k = 0
    while True:
        t = k * step
        if t > end + 1e-9:
            break
        now = START + t
        while pending and pending[0][0] <= t + 1e-9:
            _, what = pending.pop(0)
            if what == 'both':
                storm = storm.both(now)
            elif what == 'let go':
                storm = storm.let_go(now)
            elif what == 'key' and storm.target is not None:
                storm = storm.key(storm.target, now)
            elif what == 'wrong' and storm.target is not None:
                storm = storm.key((storm.target + 5) % KEYS, now)
        storm = storm.tick(now, rng)
        if not storm.showing and k and frames and not frames[-1][1].showing and t > 1.0:
            break
        rings = own.rings(20.0 + t, step, storm.blowing)
        keys = None
        if storm.showing:
            a = time.perf_counter()
            keys = tornado_show.keys(storm, now)
            b = time.perf_counter()
            tornado_show.rings(rings, storm, now)
            c = time.perf_counter()
            cost['keys'].append(b - a)
            cost['rings'].append(c - b)
        screen = None
        if t >= next_lcd - 1e-9:
            next_lcd += 1.0 / LCD_HZ
            if storm.showing:
                img = back.render(20.0 + t).copy() if back else Image.new('RGB', (LCD_W, LCD_H), (12, 10, 30))
                a = time.perf_counter()
                screen = tornado_show.lcd(img, storm, now, wind_at(storm, now), theme)
                cost.setdefault(f'lcd {storm.stage}', []).append(time.perf_counter() - a)
        frames.append((t, storm, keys, rings, screen))
        k += 1
    return frames


# -- moments and stretches ----------------------------------------------------------------

def stage_times(frames):
    """When each stage began in a run: {stage: seconds from the hold} (the first time)."""
    out = {}
    for t, storm, *_ in frames:
        out.setdefault(storm.stage, t)
    return out


def moments(run, frames):
    """{name: seconds from the hold} of the stills to write."""
    at = stage_times(frames)
    if run == 'launch':
        code, count, on, calm = at['code'], at['countdown'], at['on'], at['calm']
        five = next(t for t, s, *_ in frames if s.stage == 'code' and s.done == 5)
        hurry = five + 4.55             # the sixth key has waited into its last two seconds
        return {'arming-start': 0.12, 'arming-mid': 1.0, 'arming-end': 1.85, 'code-armed': code + 0.12,
                'code-first': code + 0.6, 'code-pressed': five + 0.04, 'code-five': five + 0.7,
                'code-hurry': hurry, 'countdown-3': count + 0.45, 'countdown-2': count + 1.4,
                'countdown-1': count + 2.5, 'touchdown-flash': on + 0.06, 'touchdown': on + 0.7,
                'on-climbing': on + 2.6, 'on-full': on + 5.5, 'on-let-go': on + 6.75,
                'stopping': on + 9.0 + 0.9, 'calm-start': calm + 0.2, 'calm-mid': calm + 1.5,
                'calm-end': calm + 2.7}
    return {f'aborted-{run}': at['aborted'] + 0.25, f'aborted-{run}-later': at['aborted'] + 1.0,
            f'aborted-{run}-end': at['aborted'] + 1.6}


def stretches(run, frames):
    """{name: (from, to) seconds from the hold} of the strips."""
    at = stage_times(frames)
    if run == 'launch':
        code, count, on, calm = at['code'], at['countdown'], at['on'], at['calm']
        return {'arming': (0.0, code + 0.4), 'code': (code + 0.5, code + 3.6),
                'code-hurry': (code + 5.6, code + 9.0), 'countdown': (count - 0.3, on),
                'touchdown': (on - 0.2, on + 3.0), 'blowing': (on + 3.0, on + 6.0), 'let-go': (on + 5.9, on + 7.4),
                'stopping': (on + 8.9, calm + 0.5), 'calm': (calm, calm + tornado.CALM_S)}
    return {f'aborted-{run}': (at['aborted'] - 0.4, at['aborted'] + tornado.ABORT_S)}


def at_time(frames, t, screen=False):
    pool = [f for f in frames if f[4] is not None] if screen else frames
    return min(pool, key=lambda f: abs(f[0] - t))


def label_font(size=13):
    try:
        return ImageFont.truetype(gauges.FONT_FALLBACK, size)
    except OSError:
        return ImageFont.load_default()


def clamp(c):
    return tuple(max(0, min(255, int(v))) for v in c)


# -- pictures -----------------------------------------------------------------------------

def deck_face(frame):
    """The deck as seen from the chair: the two knobs with their four lights each (at
    RING_ANGLE), the screen, the twelve keys as solid colours."""
    t, storm, keys, rings, screen = frame
    top, key_px, gap = 140, 150, 34
    h = top + LCD_H + 4 * (key_px + gap) + 20
    face = Image.new('RGB', (LCD_W, h), (14, 14, 16))
    d = ImageDraw.Draw(face)
    for e, (cx, _) in enumerate(gauges.CENTERS):
        cy = top // 2
        d.ellipse((cx - 40, cy - 40, cx + 40, cy + 40), fill=(30, 30, 34), outline=(60, 60, 66), width=2)
        for j, a in enumerate(RING_ANGLE):
            ang = math.radians(a * 360 - 90)
            x, y = cx + 52 * math.cos(ang), cy + 52 * math.sin(ang)
            colour = clamp(rings[RING_STEPS * e + j])
            d.ellipse((x - 11, y - 11, x + 11, y + 11), fill=colour)
    if screen is not None:
        face.paste(screen, (0, top))
    for k in range(KEYS):
        row, col = divmod(k, 3)
        x = 60 + col * (key_px + 75)
        y = top + LCD_H + 20 + row * (key_px + gap)
        colour = clamp(keys[k]) if keys is not None and storm.has_keys(START + t) else (40, 40, 44)
        d.rounded_rectangle((x, y, x + key_px, y + key_px), radius=18, fill=colour, outline=(70, 70, 76), width=2)
    d.text((8, 6), f't={t:6.3f}  {storm.stage}', fill=(200, 200, 200), font=label_font())
    return face


def strip(frames, lo, hi, scale=0.5, columns=3):
    shots = [f for f in frames if f[4] is not None and lo - 1e-9 <= f[0] <= hi + 1e-9]
    if not shots:
        return None
    w, h = int(LCD_W * scale), int(LCD_H * scale)
    rows = math.ceil(len(shots) / columns)
    sheet = Image.new('RGB', (columns * (w + 6), rows * (h + 22)), (36, 36, 40))
    d = ImageDraw.Draw(sheet)
    f = label_font()
    for i, (t, storm, _, _, screen) in enumerate(shots):
        x, y = (i % columns) * (w + 6), (i // columns) * (h + 22)
        d.text((x + 4, y + 4), f'{t:6.3f}s  {storm.stage}  +{t - (storm.since - START):5.3f}',
               fill=(220, 220, 220), font=f)
        sheet.paste(screen.resize((w, h), Image.LANCZOS), (x, y + 20))
    return sheet


def lights(frames, lo, hi, cell=6):
    """Each engine frame a column: the twelve keys (rows 0-11), a gap, the eight ring
    lights (rows 12-19)."""
    run = [f for f in frames if lo - 1e-9 <= f[0] <= hi + 1e-9]
    if not run:
        return None
    img = Image.new('RGB', (len(run) * cell + 40, (KEYS + 8) * cell + cell + 16), (24, 24, 28))
    d = ImageDraw.Draw(img)
    d.text((2, 0), f'{lo:.2f}-{hi:.2f}s, 1 column = 1/{FPS} s', fill=(200, 200, 200), font=label_font(11))
    for i, (_, storm, keys, rings, _) in enumerate(run):
        x = 40 + i * cell
        for k in range(KEYS):
            colour = clamp(keys[k]) if keys is not None and storm.has_keys(START + run[i][0]) else (40, 40, 44)
            d.rectangle((x, 16 + k * cell, x + cell - 1, 16 + (k + 1) * cell - 2), fill=colour)
        for j in range(8):
            y = 16 + (KEYS + 1 + j) * cell
            d.rectangle((x, y, x + cell - 1, y + cell - 2), fill=clamp(rings[j]))
    return img


def grids(frames, lo, hi, every=2, per_row=16):
    """The keys as their 3 x 4 grid and the rings as two rings of four dots (at
    RING_ANGLE), small, at every `every`-th engine frame of the stretch, left to right
    and row by row: where a sweep or a whirl goes shows here. A key the deck has back
    for its own page is grey."""
    run = [f for f in frames if lo - 1e-9 <= f[0] <= hi + 1e-9][::every]
    if not run:
        return None
    sq, gap, w, h = 12, 3, 66, 100
    rows = math.ceil(len(run) / per_row)
    sheet = Image.new('RGB', (per_row * w, rows * h + 16), (24, 24, 28))
    d = ImageDraw.Draw(sheet)
    d.text((2, 0), f'{lo:.2f}-{hi:.2f}s, each 1/{FPS / every:.1f} s', fill=(200, 200, 200), font=label_font(11))
    for i, (t, storm, keys, rings, _) in enumerate(run):
        x0, y0 = (i % per_row) * w + 6, (i // per_row) * h + 18
        for e, cx in enumerate((x0 + 12, x0 + 42)):
            for j, a in enumerate(RING_ANGLE):
                ang = math.radians(a * 360 - 90)
                x, y = cx + 8 * math.cos(ang), y0 + 9 + 8 * math.sin(ang)
                d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=clamp(rings[RING_STEPS * e + j]))
        for k in range(KEYS):
            row, col = divmod(k, 3)
            x, y = x0 + 6 + col * (sq + gap), y0 + 24 + row * (sq + gap)
            colour = clamp(keys[k]) if keys is not None and storm.has_keys(START + t) else (40, 40, 44)
            d.rectangle((x, y, x + sq - 1, y + sq - 1), fill=colour)
    return sheet


def contact(shots, columns=4, scale=0.5):
    """[(name, screen)] on one page, half size, labelled, in the order given."""
    w, h = int(LCD_W * scale), int(LCD_H * scale)
    rows = math.ceil(len(shots) / columns)
    page = Image.new('RGB', (columns * (w + 4), rows * (h + 18)), (40, 40, 44))
    d = ImageDraw.Draw(page)
    for i, (name, screen) in enumerate(shots):
        x, y = (i % columns) * (w + 4), (i // columns) * (h + 18)
        d.text((x + 3, y + 2), name, fill=(230, 230, 230), font=label_font(12))
        page.paste(screen.resize((w, h), Image.LANCZOS), (x, y + 16))
    return page


def jumps(frames, lo, hi):
    """The most a key changed in one engine frame, the most a ring light changed
    between two sends (RING_HZ), the screen's mean change between two frames (0-255)."""
    run = [f for f in frames if lo - 1e-9 <= f[0] <= hi + 1e-9]
    key_jump = 0
    for a, b in zip(run, run[1:]):
        if a[2] is None or b[2] is None:
            continue
        for ca, cb in zip(a[2], b[2]):
            key_jump = max(key_jump, max(abs(x - y) for x, y in zip(clamp(ca), clamp(cb))))
    every = max(1, round(FPS / RING_HZ))
    sent = run[::every]
    ring_jump = 0
    for a, b in zip(sent, sent[1:]):
        for ca, cb in zip(a[3], b[3]):
            ring_jump = max(ring_jump, max(abs(x - y) for x, y in zip(clamp(ca), clamp(cb))))
    shots = [f[4] for f in run if f[4] is not None]
    screen = 0.0
    for a, b in zip(shots, shots[1:]):
        screen = max(screen, ImageStat.Stat(ImageChops.difference(a, b).convert('L')).mean[0])
    return key_jump, ring_jump, screen


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('out')
    ap.add_argument('--themes', default='ember,beads,firefly')
    ap.add_argument('--runs', default='launch,wrong,slow')
    ap.add_argument('--no-strips', action='store_true')
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cost = {'keys': [], 'rings': []}
    a = time.perf_counter()
    tornado_show.warm()
    print(f'warm(): {1000 * (time.perf_counter() - a):.0f} ms (the storm\'s still pictures and the words)')
    print('most changed in one step, 0-255: a key (one engine frame) / a ring light (one send) / the screen\'s mean')
    for theme in args.themes.split(','):
        back = backdrops.create(theme)
        stills = []
        for run in args.runs.split(','):
            frames = play(theme, run, back, cost)
            for name, t in moments(run, frames).items():
                shot = at_time(frames, t, screen=True)
                shot[4].save(out / f'lcd-{theme}-{name}.png')
                stills.append((name, shot[4]))
                deck_face(at_time(frames, t)[:4] + (shot[4],)).save(out / f'deck-{theme}-{name}.png')
            for name, (lo, hi) in stretches(run, frames).items():
                key_jump, ring_jump, screen = jumps(frames, lo, hi)
                print(f'  {theme:8s} {name:11s} {key_jump:4d} / {ring_jump:4d} / {screen:5.1f}')
                if not args.no_strips:
                    sheet = strip(frames, lo, hi)
                    if sheet is not None:
                        sheet.save(out / f'strip-{theme}-{name}.png')
                    sheet = lights(frames, lo, hi)
                    if sheet is not None:
                        sheet.save(out / f'lights-{theme}-{name}.png')
                    sheet = grids(frames, lo, hi)
                    if sheet is not None:
                        sheet.save(out / f'keys-{theme}-{name}.png')
        if stills:
            contact(stills).save(out / f'sheet-{theme}.png')
    print('cost of a door, ms: mean / most')
    for name, times in sorted(cost.items()):
        if times:
            times = sorted(times)
            print(f'  {name:16s} {1000 * sum(times) / len(times):7.3f} / {1000 * times[-1]:7.3f}  ({len(times)} calls)')
    print(f'pictures in {out}')


if __name__ == '__main__':
    main()
