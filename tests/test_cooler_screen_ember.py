"""Ember on the cooler's round screen (ledlab/rig_ember_screen.py, its pictures in
ledlab/cooler_screens/ember, drawn by tools/cooler_screen_ember.py): every picture one the
screen takes, the budgets as the keeper really sends them, which picture shows when (a pure
function, in range, in step with the lights' roar, breath and catch, through the same player
the keeper and the 3D page use), and every join the screen makes free of a pop, measured on
the pictures."""
import io
import itertools
import json
import math
from pathlib import Path
import random
import struct
import threading
import unittest

from PIL import Image, ImageChops, ImageStat

from ledlab import coolerscreen, follow, rig
from ledlab import rig_ember as ember
from ledlab import rig_ember_screen as screen

FOLDER = Path(screen.__file__).with_name('cooler_screens')
LOOP_DIR = FOLDER / 'ember'
TOOL = Path(screen.__file__).resolve().parents[1] / 'tools' / 'cooler_screen_ember.py'
SHOW = 27_600_090.0             # a show time on 2026-11-15 (seconds since 2026-01-01)
L, C, H, R = screen.LOOP, screen.CLIP, screen.HUB, screen.RATE
KNOT, BURST = L + screen.RELEASE, L + screen.RELEASE + 1        # the knot at the instant, and the burst's first picture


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

# A slave's map as made on the mapper, as the line tells it,
# for the cooler's own moments (rig_ember.Look): (name, kind, lights, place, facing, turn, layer)
ROWS = (
    ('34CD-1', 'qx', 34, 'tray-1', 'out', 135, 'outer'), ('34CD-2', 'qx', 34, 'tray-2', 'out', 135, 'outer'),
    ('34CD-3', 'qx', 34, 'tray-3', 'out', 135, 'outer'), ('34CD-4', 'qx', 34, 'tray-4', 'out', 135, 'outer'),
    ('34CD-13', 'titan', 20, 'cpu', 'out', 342, 'outer'), ('34CD-14', 'cap', 24, 'cpu-cap', 'out', 15, 'outer'),
    ('34CD-25', 'other', 0, None, None, None, None), ('AB12-1', 'qx', 34, 'rear-1', 'in', 165, 'outer'),
    ('AB12-2', 'rx', 8, 'top-3', 'in', 45, 'outer'), ('AB12-3', 'lx', 18, 'top-3', 'out', 240, 'inner'),
    ('AB12-4', 'rx', 8, 'top-1', 'in', 45, 'outer'), ('AB12-5', 'lx', 18, 'top-2', 'in', 240, 'inner'),
    ('AB12-6', 'lx', 18, 'top-1', 'out', 240, 'inner'), ('AB12-7', 'rx', 8, 'top-2', 'in', 45, 'outer'),
    ('AB12-13', 'lx', 18, 'front-1', 'out', 60, 'outer'), ('AB12-14', 'lx', 18, 'front-2', 'out', 60, 'outer'),
    ('AB12-15', 'lx', 18, 'front-3', 'out', 60, 'outer'), ('AB12-16', 'lx', 18, 'front-4', 'out', 60, 'outer'),
    ('7550-1', 'aorus', 5, None, None, None, None),
)
FIELDS = ('name', 'kind', 'lights', 'place', 'facing', 'turn', 'layer')
TOLD = {'case': '7000d', 'devices': [dict(zip(FIELDS, row)) for row in ROWS]}


def frame_at(t, chosen=None):
    """The picture through the player itself, as the keeper and the 3D page ask for it."""
    return rig.screen_frame('ember', t, chosen, screen.COUNT, screen.RATE)


def played(start, seconds, chosen=None, offset=0.013):
    """The frames the screen shows, a tick at a time, from show time `start`."""
    return [frame_at(start + k / R + offset, chosen) for k in range(int(seconds * R))]


def join_kind(a, b):
    """What kind of step the screen takes from picture a to picture b, or None when the
    pictures were not made to follow one another."""
    if a < L and b < L:
        d = (b - a) % L
        return f'loop +{d}' if d <= 2 else None
    if a < L <= b:
        return 'into the roar' if b == L and (H - a) % L in (0, 1) else None
    if a >= L and b >= L:
        return 'roar' if b == a + 1 else None
    return 'out of the roar' if a == L + C - 1 and (b - H) % L in (0, 1) else None


def burst_tick(arrives):
    """The first tick at or after show time `arrives`."""
    return math.ceil(arrives * R) / R


class Keeper:
    """The keeper's screen loop, as ledlab/keeper.py screen_feed runs it: a beat brings each
    change of theme `latency` s after it was chosen (follow.Following.take), the theme that
    shows and when it was chosen come from Following.shown, the frame from rig.screen_frame,
    looked at every 0.5 / RATE s. shows() gives, a tick at a time, what stands on the screen:
    ember's frame number, or the name of the theme shown instead."""

    def __init__(self, changes, first=('firefly', SHOW - 5000.0), latency=0.2):
        self.changes = sorted(changes)
        self.first, self.latency = first, latency

    def shows(self, start, seconds):
        settings = {'theme': self.first[0], 'theme_at': self.first[1], 'brightness': 1.0, 'warp': False,
                    'warp_colour': (0, 0, 0), 'warp_turn': 0}
        following = follow.Following()
        following.take(dict(settings), start - 10.0)
        pending = [(at + self.latency, at, theme) for at, theme in self.changes]
        out, standing, t, tick = [], None, start, math.ceil(start * R) / R
        while t < start + seconds:
            while pending and pending[0][0] <= t:
                _, at, theme = pending.pop(0)
                settings = dict(settings, theme=theme, theme_at=at)
                following.take(dict(settings), t)
            theme, chosen = following.shown(t)
            standing = frame_at(t, chosen) if theme == 'ember' else theme
            while tick <= t:
                out.append((tick, standing))
                tick += 1.0 / R
            t += 0.5 / R
        return out


class Pictures(unittest.TestCase):
    """The pictures themselves: the row, the kind of JPEG the screen takes, the budgets."""

    @classmethod
    def setUpClass(cls):
        cls.files = sorted(p for p in LOOP_DIR.iterdir() if p.suffix == '.jpg')
        cls.sizes = [p.stat().st_size for p in cls.files]

    def test_the_row_is_whole_and_is_the_tables(self):
        self.assertEqual([p.name for p in self.files], [f'{n:03d}.jpg' for n in range(screen.COUNT)])
        self.assertLessEqual(screen.COUNT, coolerscreen.LOOP_MOST)
        self.assertEqual(screen.COUNT, L + C)
        self.assertTrue(0 <= H < L and 0 < screen.RELEASE < C - 1)

    def assert_takes(self, jpeg):
        coolerscreen.packets(jpeg)                      # refused if not whole, or too large
        self.assertEqual(jpeg[:2], b'\xff\xd8')
        markers, at = [], 2
        while at < len(jpeg) - 1:                       # the markers up to the picture's data
            if jpeg[at] != 0xFF:
                break
            kind = jpeg[at + 1]
            markers.append(kind)
            if kind == 0xDA:
                break
            at += 2 + struct.unpack('>H', jpeg[at + 2:at + 4])[0]
        self.assertIn(0xC0, markers, 'baseline (SOF0)')
        self.assertNotIn(0xC2, markers, 'not progressive')
        with Image.open(io.BytesIO(jpeg)) as picture:
            self.assertEqual((picture.format, picture.mode, picture.size), ('JPEG', 'RGB', (480, 480)))
            self.assertNotIn('progressive', picture.info)
            self.assertEqual([layer[1:3] for layer in picture.layer], [(2, 2), (1, 1), (1, 1)], '4:2:0')

    def test_every_picture_is_one_the_screen_takes(self):
        for path in self.files:
            with self.subTest(path.name):
                self.assert_takes(path.read_bytes())
        self.assert_takes((FOLDER / 'ember.jpg').read_bytes())

    def test_the_budgets(self):
        mean = sum(self.sizes) / len(self.sizes)
        self.assertLessEqual(R * mean, 450_000, 'frames a second times the mean size')
        self.assertLessEqual(R * mean, 380_000, 'and under what has been seen to leave the fans alone')
        self.assertLessEqual(sum(self.sizes) + (LOOP_DIR / 'loop.json').stat().st_size, 8_000_000, 'the whole folder')
        self.assertLessEqual(max(self.sizes), 40_000, 'one picture')
        self.assertLessEqual((FOLDER / 'ember.jpg').stat().st_size, 40_000)

    def test_no_picture_takes_more_than_eighteen_reports(self):
        """Each picture goes over in at most 18 of the screen's reports of 1,024 bytes
        (coolerscreen.packets), so even a second of nothing but the busiest pictures, 20 of
        them, is 368,640 bytes on the wire: under the 380,000 a second seen to leave the
        fans' frame rate alone on a hub the screen shares with them."""
        for path in self.files:
            self.assertLessEqual(len(coolerscreen.packets(path.read_bytes())), 18, path.name)

    def test_no_second_as_played_sends_more_than_the_hub_can_spare(self):
        """Each second the screen shows over an hour with a theme change and its catch in it,
        counted as the keeper sends (a picture only when the frame changes, each cut into
        reports of 1,024 bytes): never over 380,000 bytes."""
        reports = [len(coolerscreen.packets(p.read_bytes())) * coolerscreen.REPORT for p in self.files]
        shown = played(SHOW, 3600.0, SHOW + 3.0)
        sent = [reports[b] if b != a else 0 for a, b in zip([None] + shown, shown)]
        self.assertLessEqual(max(sum(sent[k:k + R]) for k in range(len(sent) - R)), 380_000)

    def test_loop_json_says_the_pace_and_the_player_takes_the_folder(self):
        self.assertEqual(json.loads((LOOP_DIR / 'loop.json').read_text(encoding='utf-8')), {'frames_a_second': R})
        self.assertIs(type(R), int)
        self.assertTrue(coolerscreen.LOOP_RATES[0] <= R <= coolerscreen.LOOP_RATES[1])
        got = coolerscreen.theme_loop('ember', FOLDER)
        self.assertIsNotNone(got)
        self.assertEqual((got[0], len(got[1])), (R, screen.COUNT))
        self.assertIsNotNone(coolerscreen.theme_picture('ember', FOLDER))


class WhichPicture(unittest.TestCase):
    """screen_frame: pure, quick, in range, a whole number; the player takes its word."""

    def test_the_player_asks_this_function(self):
        self.assertIs(rig.screen_picker('ember'), screen.screen_frame)

    def test_in_range_and_a_whole_number_over_a_long_stretch_and_at_odd_times(self):
        for chosen in (None, SHOW + 100.0, SHOW - 5000.0, SHOW + 9e6):
            for t in (SHOW + k * 0.0371 for k in range(100_000)):
                f = screen.screen_frame(t, chosen, screen.COUNT, screen.RATE)
                if type(f) is not int or not 0 <= f < screen.COUNT:
                    self.fail(f'{f!r} at {t} (chosen {chosen})')
        for t in (0.0, 0.01, -1.0, -500.0, 1e9, 1e12, 1e15):
            for chosen in (None, t, t - 1.0, t + 1.0, 0.0):
                f = screen.screen_frame(t, chosen, screen.COUNT, screen.RATE)
                self.assertIs(type(f), int)
                self.assertTrue(0 <= f < screen.COUNT, (t, chosen, f))

    def test_pure_the_same_answer_in_any_order_and_on_any_thread(self):
        times = [SHOW + k * 0.05 + 0.01 for k in range(20 * 600)]
        chosen = SHOW + 37.0
        first = [frame_at(t, chosen) for t in times]
        order = list(range(len(times)))
        random.Random(7).shuffle(order)
        again = [None] * len(times)
        for k in order:
            again[k] = frame_at(times[k], chosen)
        self.assertEqual(first, again)
        screen.catch_kept.cache_clear()
        results = {}

        def ask(name, ks):
            results[name] = [(k, frame_at(times[k], chosen)) for k in ks]
        threads = [threading.Thread(target=ask, args=(n, order[n::6])) for n in range(6)]
        for th in threads:
            th.start()
        for th in threads:
            th.join()
        for got in results.values():
            for k, f in got:
                self.assertEqual(f, first[k])

    def test_it_changes_at_most_rate_times_a_second(self):
        rng = random.Random(4)
        for k in range(4000):
            chosen = SHOW + rng.uniform(-30.0, 30.0)
            tick = math.floor((SHOW + 0.37 * k) * R)
            answers = {frame_at(tick / R + d / (7.0 * R), chosen) for d in range(7)}
            self.assertEqual(len(answers), 1)
        for k in range(2000):                           # the tick that holds the cut changes once, at its start
            chosen = SHOW + rng.uniform(0.0, 50_000.0)
            tick = math.floor((chosen + screen.CUT) * R)
            answers = {frame_at(tick / R + d / (7.0 * R), chosen) for d in range(7)}
            self.assertEqual(len(answers), 1)

    def test_other_pictures_or_a_bad_time_get_the_plain_loop_or_an_error(self):
        self.assertEqual(rig.screen_frame('ember', SHOW + 1.23, None, 120, 12), int((SHOW + 1.23) * 12) % 120)
        self.assertEqual(rig.screen_frame('ember', SHOW + 1.23, None, screen.COUNT, R + 1), int((SHOW + 1.23) * (R + 1)) % screen.COUNT)
        self.assertEqual(rig.screen_frame('ember', SHOW + 1.23, None, screen.COUNT - 1, R), int((SHOW + 1.23) * R) % (screen.COUNT - 1))
        with self.assertRaises(ValueError):
            screen.screen_frame(float('nan'), None, screen.COUNT, screen.RATE)
        self.assertEqual(frame_at(SHOW + 3.0, float('nan')), frame_at(SHOW + 3.0, None))
        self.assertEqual(frame_at(SHOW + 3.0, float('inf')), frame_at(SHOW + 3.0, None))

    def test_quick(self):
        import time
        # this thread's processor time, not the clock's: a busy PC stretches the clock, not the work
        began = time.thread_time()
        for k in range(20_000):
            frame_at(SHOW + k * 0.05, SHOW)
        self.assertLess((time.thread_time() - began) / 20_000, 200e-6)


class Steps(unittest.TestCase):
    """Every step the screen takes is one the pictures were made for; the flock never stalls."""

    def assert_steps(self, shown, why):
        for a, b in zip(shown, shown[1:]):
            if join_kind(a, b) is None:
                self.fail(f'{a} -> {b} ({why})')

    def test_every_step_is_one_the_pictures_were_made_for(self):
        """Six hours with no theme change known, and a theme chosen at many moments: from the
        cut to ember on, every step is a loop frame to the same, the next or the one after,
        frame to frame through the roar, or into and out of it at the hub."""
        self.assert_steps(played(SHOW, 6 * 3600.0), 'no theme known')
        rng = random.Random(11)
        for _ in range(150):
            chosen = SHOW + rng.uniform(0.0, 3e6)
            self.assert_steps(played(chosen + screen.CUT, 200.0, chosen), f'theme chosen at {chosen}')

    def test_the_flock_never_stalls_nor_races(self):
        """No loop picture stays more than three ticks (two at most with no theme change), also
        in the stretch after a catch, and over a second the flock flies between 0.35 and 1.65
        times its own pace."""
        rng = random.Random(12)
        runs = [played(SHOW, 3 * 3600.0)]
        for _ in range(150):
            chosen = SHOW + rng.uniform(0.0, 3e6)
            runs.append(played(chosen + screen.CUT, 150.0, chosen))
        for k, shown in enumerate(runs):
            for f, same in itertools.groupby(shown):
                if f < L:
                    self.assertLessEqual(len(list(same)), 2 if k == 0 else 3, f)
            for k in range(0, len(shown) - R, R):
                window = shown[k:k + R + 1]
                if all(f < L for f in window):
                    pace = sum((b - a) % L for a, b in zip(window, window[1:])) / R
                    self.assertTrue(0.35 <= pace <= 1.65, pace)

    def test_ember_chosen_again_while_it_shows_never_jumps_before_the_cut(self):
        """Ember, another theme and ember again quicker than that one could show (follow.ROLL):
        the beat then says ember was chosen a moment ago while ember never stopped showing.
        Until the cut the screen goes on as it was, step by step."""
        rng = random.Random(13)
        for _ in range(60):
            a = SHOW + rng.uniform(0.0, 3e6)
            keeper = Keeper([(a, 'beads'), (a + 0.3, 'ember')], first=('ember', a - 5000.0))
            shown = [f for _, f in keeper.shows(a - 2.0, 2.0 + 0.3 + screen.CUT - 0.06)]
            self.assertTrue(all(type(f) is int for f in shown))
            self.assert_steps(shown, f'chosen again at {a + 0.3}')

    def test_a_cut_to_ember_through_the_keeper(self):
        """Another theme, then ember: the screen shows the other theme until the cut (no
        picture of ember before it), then ember, and from then on only the steps above."""
        rng = random.Random(14)
        for _ in range(40):
            a = SHOW + rng.uniform(0.0, 3e6)
            keeper = Keeper([(a, 'ember')])
            shots = keeper.shows(a - 1.0, 30.0)
            cut = a + screen.CUT
            before = [f for t, f in shots if t < cut - 1.0 / R]
            after = [f for t, f in shots if t > cut + 0.05]
            self.assertTrue(all(f == 'firefly' for f in before))
            self.assertTrue(all(type(f) is int for f in after))
            self.assert_steps(after, f'chosen at {a}')


class InStep(unittest.TestCase):
    """The screen and the lights on one clock: the roar, the catch, the breath."""

    def test_its_moments_are_the_coolers_own_on_a_slave(self):
        look = ember.Look(rig.told_lights(TOLD))
        for name in ('34CD-13', '34CD-14'):               # the pump's ring and the cap's
            self.assertAlmostEqual(look.rows[name]['roar'], screen.DELAY, delta=0.001)
            self.assertAlmostEqual(look.rows[name]['lag'], screen.LAG, delta=0.001)
        self.assertAlmostEqual(screen.CUT, follow.ROLL + follow.FADE / 2)
        self.assertAlmostEqual(screen.CATCH, ember.CATCH_S + screen.DELAY)

    def test_the_rings_flare_as_the_knot_bursts(self):
        """On that slave's map the cap's and the pump's lights stand still before the
        instant the knot bursts and are flaring a tick after it."""
        look = ember.Look(rig.told_lights(TOLD))
        n = math.floor(SHOW / ember.ROAR_SLOT) + 4
        arrives = ember.roar_start(n) + screen.DELAY
        for name in ('34CD-13', '34CD-14'):
            row = look.rows[name]
            self.assertEqual(ember.roar_at(arrives - 0.01, row['roar']), 0.0)
            self.assertGreater(ember.roar_at(burst_tick(arrives) + 0.05, row['roar']), 0.0)

    @staticmethod
    def first_shown(frames, around, chosen=None, seconds=12.0):
        """The first tick within `seconds` either side of show time `around` at which one of
        `frames` shows: (its show time, the frame shown on the tick before)."""
        k0 = math.floor(around * R) - int(seconds * R)
        before = None
        for k in range(int(2 * seconds * R)):
            t = (k0 + k) / R + 0.001
            f = frame_at(t, chosen)
            if f in frames:
                return t, before
            before = f
        return None, before

    def assert_bursts_at(self, arrives, chosen=None):
        t, before = self.first_shown({BURST}, arrives, chosen, seconds=3.0)
        self.assertIsNotNone(t, arrives)
        self.assertTrue(arrives <= t < arrives + 1.0 / R + 0.002, (arrives, t))
        self.assertEqual(before, KNOT)                                  # the knot, at the very instant

    def test_the_knot_bursts_as_the_roar_reaches_the_cooler(self):
        n0 = math.floor(SHOW / ember.ROAR_SLOT)
        for n in range(n0, n0 + 40):
            arrives = ember.roar_start(n) + screen.DELAY
            self.assert_bursts_at(arrives)
            # the knot is drawn in from the hub WIND seconds before, and the roar ends at the hub
            t, before = self.first_shown({L}, arrives - screen.WIND)
            self.assertTrue(arrives - screen.WIND <= t < arrives - screen.WIND + 1.0 / R + 0.002, n)
            self.assertIn(before, ((H - 1) % L, H), n)
            ends = arrives - screen.WIND + screen.CLIP_S
            t, before = self.first_shown(set(range(L)), ends + 0.5, seconds=0.6)
            self.assertTrue(ends <= t < ends + 1.0 / R + 0.002, n)
            self.assertEqual(before, L + C - 1, n)
            self.assertIn(frame_at(t), (H, (H + 1) % L), n)

    def test_every_roar_bursts_on_the_screen_also_just_after_ember_is_chosen(self):
        """Whenever ember was chosen, every roar that reaches the cooler after the cut bursts
        on the screen at that instant: none is left to the lights alone."""
        rng = random.Random(3)
        for _ in range(300):
            chosen = SHOW + rng.uniform(0.0, 3e6)
            cut = chosen + screen.CUT
            n = math.floor(chosen / ember.ROAR_SLOT)
            for k in range(n - 1, n + 3):
                arrives = ember.roar_start(k) + screen.DELAY
                if cut + 0.3 < arrives < cut + 200.0:
                    self.assert_bursts_at(arrives, chosen)

    def test_the_fire_catches_on_the_screen_when_it_can(self):
        """When the catch is kept the screen opens on the knot almost tight and it bursts as
        the fire catches at the cooler; it is kept whenever no roar is near (here: none within
        60 s after), and most of the time in all."""
        rng = random.Random(5)
        kept = 0
        for _ in range(400):
            chosen = SHOW + rng.uniform(0.0, 3e6)
            n = math.floor(chosen / ember.ROAR_SLOT)
            starts = [ember.roar_start(k) for k in range(n - 1, n + 3)]
            alone = not any(-10.0 < s - chosen < 60.0 for s in starts)
            if alone:
                self.assertTrue(screen.catch_kept(chosen), chosen)
            if not screen.catch_kept(chosen):
                continue
            kept += 1
            cut = frame_at(chosen + screen.CUT + 0.001, chosen)
            self.assertTrue(KNOT - 8 <= cut <= KNOT, cut)
            self.assert_bursts_at(chosen + screen.CATCH, chosen)
        self.assertGreater(kept / 400, 0.6)

    def test_a_roar_running_as_ember_is_chosen_is_shown_from_there(self):
        n = math.floor(SHOW / ember.ROAR_SLOT) + 3
        begins, ends = screen.roar_clip(n)
        chosen = begins + 1.0 - screen.CUT                  # the screen cuts to ember a second into the roar's clip
        self.assertFalse(screen.catch_kept(chosen))
        self.assertIn(frame_at(begins + 1.0 + 0.001, chosen), (L + R - 1, L + R))
        self.assert_bursts_at(ember.roar_start(n) + screen.DELAY, chosen)

    def test_the_flock_flies_faster_on_each_breath(self):
        push, rest = [], []
        shown = played(SHOW, 3600.0)
        for k in range(len(shown) - 1):
            a, b = shown[k], shown[k + 1]
            if a >= L or b >= L:
                continue
            breath = ember.bellows(SHOW + k / R + 0.013 - screen.LAG)
            if breath > 0.5:
                push.append((b - a) % L)
            elif breath == 0.0:
                rest.append((b - a) % L)
        self.assertGreater(sum(push) / len(push), 1.15)
        self.assertLess(sum(rest) / len(rest), 0.92)


class Joins(unittest.TestCase):
    """Every join the screen makes, measured on the pictures at 60 dots, where a pop shows as
    a jump in the large shapes (a spark moving is not one)."""

    @classmethod
    def setUpClass(cls):
        cls.small = []
        for n in range(screen.COUNT):
            with Image.open(LOOP_DIR / f'{n:03d}.jpg') as picture:
                cls.small.append(picture.convert('L').resize((60, 60), Image.LANCZOS))
        cls.loop_steps = [cls.step(k, (k + 1) % L) for k in range(L - 1)]       # the loop's own steps, the seam left out

    @classmethod
    def step(cls, a, b):
        return ImageStat.Stat(ImageChops.difference(cls.small[a], cls.small[b])).mean[0]

    def test_the_loop_has_no_seam(self):
        self.assertLessEqual(self.step(L - 1, 0), 1.2 * max(self.loop_steps))

    def test_a_breath_skipping_a_frame_is_no_more_than_two_steps(self):
        for k in range(L):
            self.assertLessEqual(self.step(k, (k + 2) % L), 2.0 * max(self.loop_steps) + 0.5, k)

    def test_into_and_out_of_the_roar(self):
        most = max(self.loop_steps)
        self.assertLessEqual(self.step(H, L), 1.2 * most)                     # hub -> the roar's first frame
        self.assertLessEqual(self.step((H - 1) % L, L), 2.0 * most + 0.5)     # ... from the frame before it
        self.assertLessEqual(self.step(L + C - 1, H), 1.2 * most)             # the roar's last frame -> hub
        self.assertLessEqual(self.step(L + C - 1, (H + 1) % L), 2.0 * most + 0.5)
        self.assertLessEqual(self.step(L, (H + 1) % L), 0.5)                  # the roar begins as the loop's next frame
        self.assertLessEqual(self.step(L + C - 1, (H - 1) % L), 0.5)          # ... and ends as the frame before the hub

    def test_the_pictures_are_what_the_table_says(self):
        """The clip's frame RELEASE is the knot: a small bright ball in the middle of a dimmed
        round; a few frames on, the burst has reached the rim; the loop's frames are the flock,
        never a knot."""
        def light(n, inner):
            with Image.open(LOOP_DIR / f'{n:03d}.jpg') as picture:
                grey = picture.convert('L').resize((96, 96), Image.BOX)
            inside = outside = 0.0
            for y in range(96):
                for x in range(96):
                    r = math.hypot(x - 47.5, y - 47.5) / 48.0
                    if r < inner:
                        inside = max(inside, grey.getpixel((x, y)))
                    elif 0.6 < r < 0.95:
                        outside += grey.getpixel((x, y))
            return inside, outside
        knot_in, knot_out = light(KNOT, 0.2)
        burst_in, burst_out = light(KNOT + 6, 0.2)
        calm_in, calm_out = light(H, 0.2)
        self.assertGreater(knot_in, 230)                    # white-hot in the middle
        self.assertLess(knot_out, 0.8 * calm_out)           # the round dimmed round it
        self.assertGreater(burst_out, 2.0 * knot_out)       # flung out to the rim

    def test_through_the_roar_only_the_burst_is_sudden(self):
        most = max(self.loop_steps)
        burst = range(screen.RELEASE, screen.RELEASE + 10)
        for j in range(C - 1):
            limit = 25.0 if j in burst else 1.5 * most
            self.assertLessEqual(self.step(L + j, L + j + 1), limit, j)


class Generator(unittest.TestCase):
    """tools/cooler_screen_ember.py draws these pictures from the table in rig_ember_screen."""

    def test_it_takes_its_table_from_the_module(self):
        text = TOOL.read_text(encoding='utf-8')
        self.assertIn('from ledlab import rig_ember_screen as table', text)
        for name in ('LOOP', 'CLIP', 'COUNT', 'RATE', 'HUB', 'WIND'):
            self.assertIn(f'table.{name}', text)

    def test_it_draws_the_same_pictures_again(self):
        """Three frames drawn afresh are the files, to the eye (alike(); on the monitor's card;
        skipped while the screen saver shows or where there is no card)."""
        import importlib.util
        try:
            from ledlab.screensaver import gl, tools as T          # Linux's own drawing libraries
        except (ImportError, OSError) as missing:
            self.skipTest(f'nothing to draw with here: {missing}')
        if gl._MISSING:
            self.skipTest(f'nothing to draw with here: {gl._MISSING}')
        try:
            T.card_for('auto', wait=False)
        except T.Showing:
            self.skipTest('the screen saver is showing')
        if not gl.cards():
            self.skipTest('no graphics card here')
        # The card is there: from here on a fault is the painter's or its shaders', and fails
        # the test. A fault of the painter taken for "no card" and skipped would let a broken
        # shader read as passed.
        spec = importlib.util.spec_from_file_location('cooler_screen_ember', TOOL)
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        try:
            painter = tool.Painter(wait=False)
        except T.Showing:
            self.skipTest('the screen saver is showing')
        painter.lookout.stop = self.skipTest                   # ... or starts while it draws
        try:
            for n in (H, L + screen.RELEASE + 3, L + C - 20):
                out = io.BytesIO()
                tool.save(painter.frame(n), out)
                alike(self, out.getvalue(), (LOOP_DIR / f'{n:03d}.jpg').read_bytes(), n)
        finally:
            painter.close()

    def test_each_frame_looks_at_the_screen_saver_before_it_draws(self):
        """The tool draws its 450 frames one after another; before each it looks, about once a
        second, whether the screen saver has started (tools.Lookout). Once it shows, nothing more is
        drawn: here a look that finds it showing, and the card untouched."""
        import importlib.util
        from unittest.mock import Mock
        spec = importlib.util.spec_from_file_location('cooler_screen_ember', TOOL)
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        painter = Mock(lookout=Mock(clear=Mock(side_effect=RuntimeError('the screen saver is showing'))),   # (no card)
                       half=[Mock(), Mock()], small=[Mock(), Mock()])
        painter.ctx.pixels.return_value = (bytes(4), (1, 1))
        with self.assertRaises(RuntimeError):
            tool.Painter.frame(painter, H)
        painter.lookout.clear.assert_called_once_with()
        self.assertEqual(painter.ctx.mock_calls, [])


if __name__ == '__main__':
    unittest.main()
