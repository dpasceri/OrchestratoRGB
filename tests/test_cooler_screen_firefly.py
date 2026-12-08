"""What must stay true of the firefly theme's pictures for the cooler's round screen
(ledlab/cooler_screens/firefly/), of the picker that chooses among them at every moment of the
night (ledlab/rig_firefly_screen.py), and of the tool that draws them (tools/cooler_screen_firefly.py).

- The pictures are a whole row the screen takes, within the budgets of the hub it shares with the fans,
  also as they are really played (the worst second, with the keeper's resend).
- The picker is a timetable: a pure function of its arguments, in range, quick, changing at most
  `rate` times a second; a folder of other pictures is the plain loop.
- It keeps time with the lights: a crossing shows while the lights' cloud is over the moon, its
  middle at the lights' middle, the same way, as wide; a shooting star only when it falls on this
  tower; the glass's own wisps never with the lights' clouds.
- It keeps one even pace inside every run of pictures, and the glass is never still for long.
- On a change of theme it opens with the moon brightening with the lights, through the real
  follow.Following, as the keeper asks.
- Whatever picture follows whatever picture, measured on the pictures, joins without a jump.
- The moon is the wallpaper's: drawn by the screen saver's own firefly scene's code, not a copy.

Run: python3 -m unittest tests.test_cooler_screen_firefly
"""
import importlib.util
import inspect
import io
import itertools
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import time
import unittest

from PIL import Image, ImageChops, ImageFilter, JpegImagePlugin

from ledlab import coolerscreen, follow, kinds, rig, rig_firefly, rig_firefly_screen as table
from ledlab.looks import hashf

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'ledlab' / 'cooler_screens' / 'firefly'
STILL = ROOT / 'ledlab' / 'cooler_screens' / 'firefly.jpg'
TOOL = ROOT / 'tools' / 'cooler_screen_firefly.py'
SHADERS = ROOT / 'tools' / 'cooler_screen_firefly'
SCENE = ROOT / 'ledlab' / 'screensaver' / 'scenes' / 'firefly'    # the wallpaper (its moon is the scene's own)
T0 = 27_000_000.0                   # a show time in November 2026 (seconds since 2026-01-01)
RATE = table.RATE


def tool():
    """tools/cooler_screen_firefly.py as a module (it is a script, not a package's), loaded once."""
    if 'cooler_screen_firefly' not in sys.modules:
        spec = importlib.util.spec_from_file_location('cooler_screen_firefly', TOOL)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module             # (inspect finds a class's source through it)
        spec.loader.exec_module(module)
    return sys.modules['cooler_screen_firefly']


def alike(test, drawn, kept, what=None):
    """A picture drawn now is the kept one to the eye: both decoded, they are no further apart than one
    graphics driver's rounding is from another's. Mesa 26.0 and 26.2 put a few pixels at a shadow's edge
    on opposite sides: on the pictures these tests draw, the furthest apart is the still moon, a mean of
    0.07 of 255 and 137 pixels of 230,400 more than 8 apart. A changed shader moves every edge, and is
    over both bounds many times."""
    new, old = (Image.open(io.BytesIO(data)).convert('RGB') for data in (drawn, kept))
    test.assertEqual(new.size, old.size, what)
    apart = ImageChops.difference(new, old).convert('L')
    levels = apart.histogram()
    pixels = new.size[0] * new.size[1]
    test.assertLess(sum(level * count for level, count in enumerate(levels)) / pixels, 0.5, what)
    test.assertLess(sum(levels[9:]), pixels // 200, what)


_PICTURES = {}


def picture(number):
    """Picture `number` of the folder, decoded, and blurred as an eye a metre off sees it."""
    if number not in _PICTURES:
        image = Image.open(FOLDER / f'{number:03d}.jpg').convert('RGB')
        _PICTURES[number] = image.filter(ImageFilter.GaussianBlur(2.5))
    return _PICTURES[number]


def jump(a, b):
    """How much picture a changes into picture b: (the largest change of a dot 0..255, the mean change)."""
    diff = ImageChops.difference(picture(a), picture(b)).convert('L')
    hist = diff.histogram()
    return max(i for i, n in enumerate(hist) if n), sum(i * n for i, n in enumerate(hist)) / sum(hist)


def owner(number):
    for clip in table.CLIPS:
        if clip.first <= number < clip.first + clip.count:
            return clip, number - clip.first
    raise AssertionError(f'picture {number} is in no clip')


def night(hours, start=T0, chosen=None):
    """The picture of every tick for `hours` of show time from `start`: [(tick, picture)]."""
    n0 = int(start * RATE)
    return [(n, table.screen_frame((n + 0.5) / RATE, chosen, table.COUNT, RATE)) for n in range(n0, n0 + int(hours * 3600 * RATE))]


_NIGHT = {}


def six_hours():
    if 'six' not in _NIGHT:
        _NIGHT['six'] = night(6)
    return _NIGHT['six']


def settings(theme, at):
    return {'theme': theme, 'theme_at': at, 'brightness': 1.0, 'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0}


def keeper(beats, t0, t1):
    """What keeper.screen_feed shows on every tick from t0 to t1: [(t, theme, picture or None for another
    theme's)], the beats [(show time it arrives, settings)] handed to a real follow.Following."""
    fol, out, b = follow.Following(), [], 0
    for n in range(int(t0 * RATE), int(t1 * RATE)):
        t = (n + 0.5) / RATE
        while b < len(beats) and beats[b][0] <= t:
            fol.take(beats[b][1], beats[b][0])
            b += 1
        theme, chosen = fol.shown(t)
        out.append((t, theme, rig.screen_frame(theme, t, chosen, table.COUNT, RATE) if theme == 'firefly' else None))
    return out


def cut_tick(chosen):
    """The middle of the tick the cut falls in, for a theme chosen at show time `chosen`."""
    return (math.floor((chosen + table.CUT) * RATE) + 0.5) / RATE


def clear_opening_at(start):
    """A show time from `start` on at which a theme chosen would get its whole opening."""
    chosen = start
    for _ in range(1000):
        if table.screen_frame(cut_tick(chosen), chosen, table.COUNT, RATE) == table.BY_NAME['dawn'].first:
            return chosen
        chosen += 7.37
    raise AssertionError(f'no opening from {start} on')


class Pictures(unittest.TestCase):
    """The folder is what the player takes and the screen shows."""

    def test_the_row_is_whole_and_as_the_table_says(self):
        names = sorted(path.name for path in FOLDER.glob('*.jpg'))
        self.assertEqual(names, [f'{n:03d}.jpg' for n in range(table.COUNT)])
        self.assertLessEqual(table.COUNT, coolerscreen.LOOP_MOST)
        self.assertEqual(sum(clip.count for clip in table.CLIPS), table.COUNT)
        self.assertEqual([clip.first for clip in table.CLIPS],
                         [sum(c.count for c in table.CLIPS[:i]) for i in range(len(table.CLIPS))])

    def test_every_picture_is_one_the_screen_takes(self):
        for path in sorted(FOLDER.glob('*.jpg')):
            data = path.read_bytes()
            with self.subTest(path.name):
                self.assertLessEqual(len(data), 40_000)
                coolerscreen.packets(data)
                image = Image.open(io.BytesIO(data))
                self.assertEqual((image.format, image.mode, image.size), ('JPEG', 'RGB', (480, 480)))
                self.assertFalse(image.info.get('progressive') or image.info.get('progression'))
                self.assertIn(b'\xff\xc0', data)                    # baseline (SOF0) ...
                self.assertNotIn(b'\xff\xc2', data)                 # ... not progressive
                self.assertEqual(JpegImagePlugin.get_sampling(image), 2)      # 4:2:0

    def test_loop_json_and_the_player_take_it(self):
        held = json.loads((FOLDER / 'loop.json').read_text(encoding='utf-8'))
        self.assertEqual(held, {'frames_a_second': RATE})
        self.assertIs(type(RATE), int)
        self.assertTrue(coolerscreen.LOOP_RATES[0] <= RATE <= coolerscreen.LOOP_RATES[1])
        rate, frames = coolerscreen.theme_loop('firefly')
        self.assertEqual((rate, len(frames)), (RATE, table.COUNT))

    def test_the_still_is_the_still_moon(self):
        self.assertEqual(STILL.read_bytes(), (FOLDER / f'{table.REST:03d}.jpg').read_bytes())
        self.assertIsNotNone(coolerscreen.theme_picture('firefly'))

    def test_within_the_budgets(self):
        sizes = [path.stat().st_size for path in FOLDER.glob('*.jpg')]
        mean = sum(sizes) / len(sizes)
        self.assertLessEqual(RATE * mean, 450_000)               # what the hub was seen to carry at the most
        self.assertLessEqual(RATE * mean, 380_000)               # and what left the fans' own rate alone
        self.assertLessEqual(sum(sizes) + (FOLDER / 'loop.json').stat().st_size, 8_000_000)

    def test_the_worst_second_as_played(self):
        """The keeper sends a picture when it changes and again after SCREEN_AGAIN s: no second of six hours of
        the night sends more than the fans' own rate was seen to leave alone."""
        sizes = {n: (FOLDER / f'{n:03d}.jpg').stat().st_size for n in range(table.COUNT)}
        per_second, last, sent_at = {}, None, None
        for n, frame in six_hours():
            t = n / RATE
            if frame != last or t - sent_at >= 2.0:
                per_second[n // RATE] = per_second.get(n // RATE, 0) + sizes[frame]
                last, sent_at = frame, t
        self.assertLessEqual(max(per_second.values()), 380_000)


class Picker(unittest.TestCase):
    """screen_frame is a timetable (docs/MULTI_MACHINE.md)."""

    def times(self, count=20_000, span=40 * 86400.0):
        return [T0 + span * hashf(i, 7) for i in range(count)]

    def test_in_range_and_whole_over_a_long_stretch(self):
        for t in self.times(4000) + [T0 + i / 7.0 for i in range(20_000)] + [0.0, 0.05, 1e-9, 1e9, 4.2e9, 1e12]:
            for chosen in (None, t - 2.0, t - 1.0e5, t + 3.0, t + 1e6, 0.0):
                frame = table.screen_frame(t, chosen, table.COUNT, RATE)
                self.assertIs(type(frame), int)
                self.assertTrue(0 <= frame < table.COUNT, (t, chosen, frame))

    def test_pure(self):
        times = self.times(2000)
        first = [table.screen_frame(t, t - 3.0, table.COUNT, RATE) for t in times]
        for cached in (table.slot_crossing, table._stretch):
            cached.cache_clear()
        with ThreadPoolExecutor(6) as pool:
            again = list(pool.map(lambda t: table.screen_frame(t, t - 3.0, table.COUNT, RATE), times))
        self.assertEqual(first, again)

    def test_quick(self):
        """Asked twice a frame by the keeper and by the page: a cold hour of ticks, every stretch worked out
        afresh, in well under a second's work a minute."""
        for cached in (table.slot_crossing, table._stretch):
            cached.cache_clear()
        began = time.thread_time()              # this thread's processor time: a busy PC stretches the clock, not the work
        night(1.0, start=T0 + 5e5)
        self.assertLess(time.thread_time() - began, 3.0)

    def test_it_changes_only_on_the_rate_s_ticks(self):
        for n in range(int(T0 * RATE), int(T0 * RATE) + 3 * 3600 * RATE, 7):
            for chosen in (None, n / RATE - 1.3):
                at = [table.screen_frame((n + f) / RATE, chosen, table.COUNT, RATE) for f in (0.001, 0.4, 0.999)]
                self.assertEqual(len(set(at)), 1, (n, chosen, at))

    def test_other_pictures_are_the_plain_loop(self):
        for t in self.times(300):
            self.assertEqual(table.screen_frame(t, None, 200, 10), int(t * 10) % 200)
            self.assertEqual(table.screen_frame(t, None, table.COUNT, 12), int(t * 12) % table.COUNT)
            self.assertEqual(table.screen_frame(t, None, table.COUNT, float(RATE)), int(t * RATE) % table.COUNT)

    def test_the_player_s_own_call_takes_it(self):
        rig._SCREENS.pop('firefly', None)
        for t in self.times(1000):
            self.assertEqual(rig.screen_frame('firefly', t, t - 5.0, table.COUNT, RATE),
                             table.screen_frame(t, t - 5.0, table.COUNT, RATE))


class Night(unittest.TestCase):
    """The glass keeps time with the lights (rig_firefly): the same cloud, at the same moment, the same way."""

    def test_each_slot_s_cloud_is_read_off_the_lights_whole(self):
        found = 0
        for i in range(int(T0 / table.SLOT), int(T0 / table.SLOT) + 400):
            crossing = table.slot_crossing(i)
            lights = [rig_firefly.cloud(i * table.SLOT + j * 0.05) for j in range(int(table.SLOT / 0.05))]
            lit = [(j, cl) for j, cl in enumerate(lights) if cl is not None]
            self.assertEqual(crossing is None, not lit, i)
            if not lit:
                continue
            found += 1
            first, clip, way = crossing
            (j0, c0), (j1, c1) = lit[0], lit[-1]
            dur = (j1 - j0) * 0.05 / (c1[0] - c0[0])
            half = 0.5 * (clip.span[0] + clip.span[1])
            middle = i * table.SLOT + j0 * 0.05 + ((half if way > 0 else 1.0 - half) - c0[0]) * dur
            self.assertLessEqual(abs((first + table.ticks(clip) / 2) / RATE - middle), 0.06)
            self.assertIs(clip, table.cloud_clip(c0[2]))
            self.assertEqual(way, 1 if c0[3] > 0 else -1)
            # the glass's crossing stays inside its slot, with room on both sides (the stretches between slots rest on it)
            self.assertGreaterEqual(first, i * table.SLOT * RATE + 5)
            self.assertLessEqual(first + table.ticks(clip), (i + 1) * table.SLOT * RATE - 5)
        self.assertGreater(found, 250)

    def test_a_crossing_shows_while_the_lights_cloud_is_over_the_moon(self):
        crossings = {clip.name for clip in table.CLIPS if clip.kind in ('cloud', 'veil')}
        seen = dict.fromkeys(crossings, 0)
        for n, frame in six_hours():
            clip, k = owner(frame)
            if clip.name not in crossings:
                continue
            seen[clip.name] += 1
            t = (n + 0.5) / RATE
            cl = rig_firefly.cloud(t)
            if cl is None:                  # a crossing of the lights' shorter than the glass's: its clear ends only
                self.assertTrue(k < 3 or k > clip.count - 4, (t, clip.name, k))
                continue
            c, _depth, width, way, _lining = cl
            self.assertIs(clip, table.cloud_clip(width))
            # the band where the glass draws it and where the lights have it: the same side, and apart by no
            # more than the glass's even pace makes up at the ends of a crossing (the lights' are 6 to 16 s)
            drawn = table.cloud_x(table.crossing_c(clip, k if way > 0 else clip.count - 1 - k), way)
            self.assertLessEqual(abs(drawn - table.cloud_x(c, way)), 0.65, (t, drawn, c))
        self.assertTrue(all(seen.values()), seen)

    def test_one_even_pace_inside_every_run(self):
        """Every run of pictures is played whole, one picture after the next, each standing the same number of
        ticks: a cloud's a tick, a veil's two, a run of wisps one, two or three. No skipped picture, no stall."""
        frames = six_hours()
        runs, current = [], []
        for _n, frame in frames:
            clip, k = owner(frame)
            if current and current[-1][0] is clip:
                current.append((clip, k))
            else:
                if current:
                    runs.append(current)
                current = [(clip, k)]
        paces = {}
        for run in runs[1:]:                                    # (the first may be cut by the six hours' start)
            clip = run[0][0]
            if clip.kind == 'rest':
                continue
            ks = [k for _, k in run]
            held = [len(list(group)) for _, group in itertools.groupby(ks)]
            order = [k for k, _ in itertools.groupby(ks)]
            with self.subTest(clip=clip.name, at=ks[:3]):
                self.assertIn(order, (list(range(clip.count)), list(range(clip.count - 1, -1, -1))))
                self.assertEqual(len(set(held)), 1, held)
                paces.setdefault(clip.kind, set()).add(held[0])
        self.assertEqual(paces['cloud'], {1})
        self.assertEqual(paces['meteor'], {1})
        self.assertEqual(paces['veil'], {2})
        self.assertLessEqual(paces['wisps'], {1, 2, 3})

    def test_the_glass_is_never_still_for_long(self):
        still = longest = 0
        for _n, frame in six_hours():
            if frame == table.REST:
                still += 1
                longest = max(longest, still)
            else:
                still = 0
        share = sum(1 for _n, frame in six_hours() if frame == table.REST) / len(six_hours())
        self.assertLess(share, 0.25)
        self.assertLessEqual(longest, 8 * RATE)

    def test_wisps_keep_clear_of_the_lights_clouds(self):
        lights = set()
        for n, frame in six_hours():
            if owner(frame)[0].kind in ('cloud', 'veil'):
                lights.add(n)
        for n, frame in six_hours():
            if owner(frame)[0].kind == 'wisps':
                for m in range(n - round(table.CLEAR * RATE), n + round(table.CLEAR * RATE) + 1):
                    self.assertNotIn(m, lights, n)

    def test_the_widths_go_to_the_crossing_drawn_for_them(self):
        self.assertEqual(table.cloud_clip(0.25).name, 'cloud-narrow')
        self.assertEqual(table.cloud_clip(0.45).name, 'cloud-wide')
        self.assertEqual(table.cloud_clip(0.55).name, 'veil')
        self.assertEqual(table.cloud_clip(0.80).name, 'veil')

    def test_a_shooting_star_shows_only_on_this_tower_as_its_head_passes(self):
        shown = 0
        stars = {table.BY_NAME['meteor-to-rear'].name, table.BY_NAME['meteor-to-front'].name}
        frames = six_hours()
        for i, (n, frame) in enumerate(frames):
            clip, k = owner(frame)
            if clip.name not in stars:
                continue
            shown += 1
            star = rig_firefly.shooting_star(n / RATE)
            self.assertIsNotNone(star, n)
            age, here, way = star
            self.assertFalse(here)                                # it falls on the machines that follow
            self.assertEqual(clip.way, 1 if way > 0 else -1)
            self.assertLessEqual(abs(age - table.METEOR_AT - k / RATE), 0.1 + 1e-6)
            for _m, other in frames[max(0, i - 5):i + 6]:          # the clear moon round it
                self.assertIn(owner(other)[0].kind, ('meteor', 'rest'))
        self.assertGreater(shown, 100)

    def test_where_the_cloud_stands_is_where_the_ring_dims(self):
        """cloud_x is rig_firefly.Look._moon's: on a cooler alone, the ring and pump lights dim by the
        lights' own band round the place cloud_x names."""
        centre = (-110.0, 390.5, 0.0)
        lights = []
        for name, kind, z in (('pump', 'titan', -10.8), ('cap', 'cap', 4.0)):
            ring = kinds.KINDS[kind].rings[0]
            for i in range(ring.count):
                a = 2 * math.pi * i / ring.count
                lights.append(rig.Light(name, kind, 0, i, (centre[0] + ring.radius * math.sin(a),
                                                              centre[1] + ring.radius * math.cos(a), z), 1))
        look = rig_firefly.Look(lights)
        for name in ('pump', 'cap'):
            rows = look.moon_rows[name]
            for c, depth, width, way in ((0.3, 0.6, 0.3, 1.0), (0.55, 0.8, 0.42, -1.0), (0.8, 0.3, 0.7, 1.0)):
                clear = look._moon(name, {'t': T0, 'cloud': None})
                cloudy = look._moon(name, {'t': T0, 'cloud': (c, depth, width, way, 0.0)})
                for pos, _part, x, _ang, _share in rows:
                    expect = 1.0 - depth * math.exp(-((x - table.cloud_x(c, way)) / width) ** 2)
                    self.assertAlmostEqual(cloudy[pos][2] / clear[pos][2], expect, places=9)

    def test_the_cloud_thickens_and_thins_as_the_lights_say(self):
        found = 0
        for slot in range(int(T0 / rig_firefly.CLOUD_SLOT), int(T0 / rig_firefly.CLOUD_SLOT) + 300):
            samples = [rig_firefly.cloud(slot * rig_firefly.CLOUD_SLOT + j * 0.05) for j in range(int(rig_firefly.CLOUD_SLOT / 0.05))]
            samples = [s for s in samples if s is not None]
            if not samples:
                continue
            full = max(s[1] for s in samples)                     # its depth where the fade is 1
            for c, depth, *_ in samples:
                self.assertAlmostEqual(depth, full * table.fade(c), places=6)
            found += 1
        self.assertGreater(found, 100)

    def test_the_glass_is_measured_as_the_lights_measure(self):
        self.assertAlmostEqual(tool().SCREEN_R, 0.5 * 53.7 / kinds.KINDS['titan'].rings[0].radius)


class Opening(unittest.TestCase):
    """On a change of theme the screen cuts to the moon CUT s after (follow.Following.shown, as keeper.py asks)."""

    def test_from_another_theme_the_moon_brightens_with_the_lights(self):
        dawn = table.BY_NAME['dawn']
        shown = 0
        for i in range(60):
            chosen = clear_opening_at(T0 + 97.3 * i)
            seen = keeper([(chosen - 100, settings('ember', chosen - 100)), (chosen + 0.3, settings('firefly', chosen))],
                          chosen, chosen + table.CUT + 4.0)
            mine = [(t, frame) for t, theme, frame in seen if theme == 'firefly']
            self.assertTrue(all(theme == 'ember' for t, theme, _ in seen if t < chosen + table.CUT))
            # the cut lands on the dawn (its first picture, or its second when the cut falls late in that tick)
            begin = mine[0][1] - dawn.first
            self.assertIn(begin, (0, 1))
            self.assertEqual([f for _, f in mine[:dawn.count - begin]], list(range(mine[0][1], dawn.first + dawn.count)))
            light = [tool().dawn_light(k) for k in range(dawn.count)]
            self.assertEqual(light, sorted(light))                          # it only brightens
            self.assertLess(light[0], 0.5)
            self.assertGreater(light[-1], 0.97)
            for j in range(200):                # past the stretch it opened in, the night is the night
                t = chosen + 45.0 + j / RATE
                self.assertEqual(table.screen_frame(t, chosen, table.COUNT, RATE), table.screen_frame(t, None, table.COUNT, RATE))
            shown += 1
        self.assertEqual(shown, 60)

    def test_a_cloud_of_the_night_at_the_cut_takes_the_opening_s_place(self):
        taken = 0
        for i in range(int(T0 / table.SLOT), int(T0 / table.SLOT) + 200):
            crossing = table.slot_crossing(i)
            if crossing is None:
                continue
            first, clip, _way = crossing
            chosen = (first + table.ticks(clip) // 2) / RATE - table.CUT
            for j in range(40):
                t = chosen + table.CUT + (j + 0.5) / RATE
                self.assertEqual(table.screen_frame(t, chosen, table.COUNT, RATE), table.screen_frame(t, None, table.COUNT, RATE))
            taken += 1
        self.assertGreater(taken, 100)

    def test_two_changes_close_together(self):
        """firefly -> ember -> firefly two seconds apart: the moon, a cut to ember, a cut back to the dawn."""
        chosen = clear_opening_at(T0 + 4000.0)
        seen = keeper([(chosen - 102, settings('firefly', chosen - 102)), (chosen - 1.7, settings('ember', chosen - 2.0)),
                       (chosen + 0.3, settings('firefly', chosen))], chosen - 3.0, chosen + 6.0)
        themes = [theme for _, theme, _ in seen]
        self.assertEqual(themes[0], 'firefly')
        self.assertIn('ember', themes)
        back = [frame for t, theme, frame in seen if theme == 'firefly' and t > chosen]
        self.assertIn(back[0] - table.BY_NAME['dawn'].first, (0, 1))


class Joins(unittest.TestCase):
    """Every picture that follows another, as the picker plays them, measured on the pictures themselves."""
    MOST_INSIDE = (130, 4.5)        # a cloud's silver edge moving over the crescent (measured: 120 and 3.8 at the most)
    MOST_BETWEEN = (12, 0.5)        # from one run to another (the still moon to a crossing or wisps and back: 0 and 0.0)
    STREAK = (180, 7.0)             # a shooting star's streak coming and going: a bright line, sudden as a real one
    DAWN = (60, 7.0)                # the opening's light rising over 0.6 s, a fade (measured: 46 and 6.4)

    def transitions(self):
        seen = set()
        last = None
        for n, frame in night(24.0):
            if last is not None and frame != last:
                seen.add((last, frame))
            last = frame
        for i in range(300):
            chosen = T0 + 97.31 * i
            run = [table.screen_frame(cut_tick(chosen) + j / RATE, chosen, table.COUNT, RATE) for j in range(6 * RATE)]
            seen.update((a, b) for a, b in zip(run, run[1:]) if a != b)
        return seen

    def test_no_picture_jumps(self):
        for a, b in sorted(self.transitions()):
            (clip_a, k_a), (clip_b, k_b) = owner(a), owner(b)
            most, mean = jump(a, b)
            with self.subTest(f'{clip_a.name} {k_a} -> {clip_b.name} {k_b}'):
                if (clip_b.kind == 'meteor' and k_b == 0) or (clip_a.kind == 'meteor' and k_a == 0):
                    limit = self.STREAK
                elif clip_a.kind == 'dawn' and clip_b.kind == 'dawn':
                    limit = self.DAWN
                elif clip_a is clip_b or (clip_a.kind == 'dawn' and clip_b.kind == 'wisps'):
                    limit = self.MOST_INSIDE
                else:
                    limit = self.MOST_BETWEEN
                self.assertLessEqual(most, limit[0])
                self.assertLessEqual(mean, limit[1])


class Moon(unittest.TestCase):
    """The moon on the glass is the wallpaper's (the firefly scene's), built by its own code."""

    def test_the_tool_builds_it_with_the_scene_s_own_code(self):
        module = tool()
        self.assertEqual(module.scene.__name__, 'ledlab.screensaver.scenes.firefly')
        self.assertEqual(Path(module.SCENE_DIR).resolve(), SCENE.resolve())
        source = inspect.getsource(module.moon)
        self.assertIn('scene.Firefly._moon(', source)
        self.assertIn('return default', inspect.getsource(module.Kit.opt))     # its own knobs, never others
        painter = inspect.getsource(module.Painter)
        for knob in ('scene.MOON_TINT', 'scene.MOON_PEAK', 'scene.SUN_DIR'):
            self.assertIn(knob, painter)
        self.assertIn('scene.AUREOLE', inspect.getsource(module))

    def test_no_moon_of_its_own(self):
        own = {path.name for path in SHADERS.iterdir()}
        for name in ('moon.glsl', 'moon_relief.frag', 'moon_light.frag'):
            self.assertTrue((SCENE / name).is_file(), name)
            self.assertNotIn(name, own)
        screen = (SHADERS / 'screen.frag').read_text(encoding='utf-8')
        self.assertIn('textureLod(uFace', screen)
        for model in ('selene(', 'craterShape', 'SEA[', 'uMoonSun'):
            self.assertNotIn(model, screen)

    def test_the_still_moon_is_drawn_again_from_the_repository(self):
        """The tool, run now, draws picture 0 as it stands in the folder, to the eye (alike(); needs the
        monitor's card; skipped while the screen saver shows or where there is nothing to draw with)."""
        try:
            from ledlab.screensaver import gl, tools as saver_tools     # Linux's own drawing libraries
        except (ImportError, OSError) as missing:
            self.skipTest(f'nothing to draw with here: {missing}')
        if gl._MISSING:
            self.skipTest(f'nothing to draw with here: {gl._MISSING}')
        try:
            saver_tools.card_for('auto', wait=False)
        except saver_tools.Showing:
            self.skipTest('the screen saver is showing')
        if not gl.cards():
            self.skipTest('no graphics card here')
        # The card is there: from here on a fault is the painter's, its context's or its
        # shaders', and fails the test.
        module = tool()
        try:
            with module.Card(wait=False) as ctx:
                image = module.Painter(ctx).picture(module.frame_uniforms(table.CLIPS[table.REST], 0))
        except saver_tools.Showing:                                    # it came between the look above and the card's
            self.skipTest('the screen saver is showing')
        alike(self, module.jpeg(image), (FOLDER / f'{table.REST:03d}.jpg').read_bytes())

    def test_each_picture_looks_at_the_screen_saver_before_it_is_drawn(self):
        """The tool draws its pictures one after another; before each it looks, about once a second,
        whether the screen saver has started (the card's tools.Lookout). Once it shows, nothing more
        is drawn: here the third look finds it showing (no card: the card and the painter are made up)."""
        from unittest.mock import Mock, patch
        module, drawn = tool(), []

        class Card:
            def __init__(self, wait=True):
                self.lookout = Mock(clear=Mock(side_effect=[None, None, RuntimeError('the screen saver is showing')]))

            def __enter__(self):
                return Mock(errors=Mock(return_value=[]))

            def __exit__(self, *error):
                pass

        class Painter:
            def __init__(self, ctx):
                pass

            def picture(self, uniforms):
                drawn.append(uniforms)
                return uniforms
        with patch.object(module, 'Card', Card), patch.object(module, 'Painter', Painter), \
                patch.object(module, 'jpeg', lambda image, quality=None: image), patch.object(module.time, 'sleep'):
            with self.assertRaises(RuntimeError):
                module.draw_all(say=lambda line: None)
        self.assertEqual(len(drawn), 2)


if __name__ == '__main__':
    sys.exit(unittest.main())
