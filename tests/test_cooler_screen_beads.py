"""The cooler's screen in beads (ledlab/rig_beads_screen.py, the pictures in
ledlab/cooler_screens/beads/, drawn by tools/cooler_screen_beads.py): what must hold.

- The pictures are a whole row the screen takes: every one a 480 x 480 baseline JPEG, RGB,
  4:2:0, that coolerscreen.packets() takes; loop.json says the rate; the still is there.
- The budgets: frames a second times the mean picture at most 450,000 bytes a second, the
  folder at most 8 MB, no picture over 40 kB; and as really played (a picture sent each time
  the number changes), no second sends more than 380,000 bytes, the most seen to leave the
  fans' frame rate alone on a hub the screen shares with the fans.
- screen_frame() is a pure function of the show time that answers a picture in range at once,
  the same from several threads, changing at most RATE times a second; for pictures it was
  not made for it is the plain loop. When beads was chosen changes nothing: the screen cuts
  straight into the rain, never to a dark ring.
- No pop: every step from one picture to the next that the timetable can make, joins between
  clips included, measured on the pictures as a person sees them (the round at 60 dots).
- Never black: the heavy drop dims the film, as the lights hush; the
  darkest picture keeps a good part of the film's light.
- It is tied to the lights' moments (rig_beads): when the main path's drop strikes the top of
  the cooler, the screen's drop strikes, in its colour; nothing comes on a slot the main path
  rests; the bead at the bottom hangs and lets go with the lights' bead; the heavy drop comes
  with the heavy drop, the film dims while the machine holds its breath, and the shock runs
  up the screen as it lands, in every window: the main path rests on no heavy slot, and the
  two `hush` clips drawn for one that did are played by nothing.
These read the pictures and the timetable only: nothing here draws (that needs the monitor's
card, tools/cooler_screen_beads.py). Of the tool itself, with no card: a picture is drawn in
its turn on the card, and the screen saver is looked at once that turn is had.
"""
import json
import math
from pathlib import Path
import threading
import time
import unittest

from PIL import Image, ImageChops, ImageDraw, ImageStat

from ledlab import coolerscreen, follow, rig, rig_beads as rb, rig_beads_screen as rs

FOLDER = Path(rs.__file__).with_name('cooler_screens') / 'beads'
TOOL = Path(rs.__file__).resolve().parents[1] / 'tools' / 'cooler_screen_beads.py'
STILL = FOLDER.with_name('beads.jpg')
TOLD = {'case': '7000d', 'devices': [dict(zip(('name', 'kind', 'lights', 'place', 'facing', 'turn', 'layer'), d)) for d in (
    ('34CD-13', 'titan', 20, 'cpu', 'out', 342, 'outer'), ('34CD-14', 'cap', 24, 'cpu-cap', 'out', 15, 'outer'),
    ('AB12-2', 'rx', 8, 'top-3', 'in', 45, 'outer'), ('AB12-3', 'lx', 18, 'top-3', 'out', 240, 'inner'),
    ('7550-1', 'aorus', 5, None, None, None, None))]}
T0 = 9.0e6                                  # a show time in 2026
HOURS = 3
TEAL_RGB, PINK_RGB = rb.TEAL, rb.PINK

_cache = {}


def picture(n):
    if n not in _cache:
        _cache[n] = Image.open(FOLDER / f'{n:03d}.jpg').convert('RGB')
    return _cache[n]


def frame_at(t, chosen=None):
    return rs.screen_frame(t, chosen, rs.COUNT, rs.RATE)


def mean_rgb(img, box):
    return tuple(ImageStat.Stat(img.crop(box)).mean)


def far(a, b):
    return math.dist(a, b)


_masks = {}


def mask(size):
    if size not in _masks:
        m = Image.new('L', (size * 4, size * 4), 0)
        ImageDraw.Draw(m).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
        _masks[size] = m.resize((size, size), Image.LANCZOS)
    return _masks[size]


def step(a, b, size=60, over=40):
    """(mean change, share of the round changing by more than `over`) from picture a to b, at 60 dots."""
    mk = mask(size).load()
    d = ImageChops.difference(a.resize((size, size), Image.BOX), b.resize((size, size), Image.BOX)).load()
    vals = [max(d[x, y]) for y in range(size) for x in range(size) if mk[x, y] > 128]
    return sum(vals) / len(vals), sum(1 for v in vals if v > over) / len(vals)


_light = {}


def light(n):
    """How bright picture n stands over the round, as the eye sees it from a chair: its mean
    luma at 60 dots (0..255)."""
    if n not in _light:
        _light[n] = ImageStat.Stat(picture(n).resize((60, 60), Image.BOX).convert('L'), mask(60)).mean[0]
    return _light[n]


def film_alone(k, t):
    """The film as it stands at show time t in slot k's screen slot, without the drop."""
    i = int(t * rs.RATE) - (k * rs.SLOT_TICKS - rs.LEAD)
    return picture(rs.film((k % 2) * rs.SLOT_TICKS, i))


def strike_time(k):
    """When the main path's drop of slot k strikes the top of the cooler, as the lights have it."""
    journey = rb.Look(rig.told_lights(TOLD)).main.journey
    return k * rb.SLOT + rb.LAND_MAIN - (journey.land - journey.splashes[1])


def examples():
    """Slots of every kind, near T0: a teal drop's, a pink drop's, a resting one; heavy drops of
    both colours; a heavy slot the main path's rests would have taken."""
    k0 = int(T0 // rb.SLOT)
    normal, rest = {}, None
    for k in range(k0, k0 + 600):
        if rs.heavy_block(k) is None and rs.heavy_block(k - 1) is None:
            if rb.rests(k, rs.MAIN_SALT):
                rest = rest if rest is not None else k
            else:
                normal.setdefault(k % 2, k)
    heavy, heavy_rest = {}, None
    for w in range(k0 // rb.HEAVY_EVERY, k0 // rb.HEAVY_EVERY + 400):
        h = rb.heavy_slot(w)
        if rb.rests(h, rs.MAIN_SALT):
            heavy_rest = heavy_rest if heavy_rest is not None else h
        else:
            heavy.setdefault(h % 2, h)
    return normal, rest, heavy, heavy_rest


_played = None


def played():
    """Three hours as the screen plays them, a tick at a time: [the picture at each tick]."""
    global _played
    if _played is None:
        n0 = int(T0 * rs.RATE)
        _played = [frame_at((n + 0.5) / rs.RATE) for n in range(n0, n0 + HOURS * 3600 * rs.RATE)]
    return _played


class PicturesTests(unittest.TestCase):
    def test_the_row_is_whole_and_the_screen_takes_every_picture(self):
        names = sorted(p.name for p in FOLDER.glob('*.jpg'))
        self.assertEqual(names, [f'{n:03d}.jpg' for n in range(rs.COUNT)])
        self.assertLessEqual(rs.COUNT, coolerscreen.LOOP_MOST)
        for name in names:
            jpeg = (FOLDER / name).read_bytes()
            self.assertLessEqual(len(coolerscreen.packets(jpeg)), coolerscreen.PIECES, name)
            with Image.open(FOLDER / name) as img:
                self.assertEqual((img.format, img.mode, img.size), ('JPEG', 'RGB', (480, 480)), name)
                self.assertFalse(img.info.get('progressive') or img.info.get('progression'), name)
                self.assertEqual(img.layer[0][1:3], (2, 2), name)          # 4:2:0: the first plane twice the others
                self.assertEqual([layer[1:3] for layer in img.layer[1:]], [(1, 1), (1, 1)], name)

    def test_loop_json_and_the_still(self):
        loop = json.loads((FOLDER / 'loop.json').read_text(encoding='utf-8'))
        self.assertEqual(loop, {'frames_a_second': rs.RATE})
        self.assertTrue(1 <= rs.RATE <= 30)
        played_ = coolerscreen.theme_loop('beads', FOLDER.parent)
        self.assertIsNotNone(played_)
        self.assertEqual((played_[0], len(played_[1])), (rs.RATE, rs.COUNT))
        self.assertIsNotNone(coolerscreen.theme_picture('beads', FOLDER.parent))
        with Image.open(STILL) as img:
            self.assertEqual((img.format, img.size), ('JPEG', (480, 480)))

    def test_the_budgets(self):
        sizes = [(FOLDER / f'{n:03d}.jpg').stat().st_size for n in range(rs.COUNT)]
        self.assertLessEqual(max(sizes), 40_000)
        self.assertLessEqual(rs.RATE * sum(sizes) / len(sizes), 450_000)
        self.assertLessEqual(sum(p.stat().st_size for p in FOLDER.iterdir()), 8_000_000)

    def test_the_bytes_really_sent_each_second(self):
        """The keeper sends a picture each time the number changes: over three hours, no
        second (any second, tick to tick) carries more than 380,000 bytes."""
        sizes = [(FOLDER / f'{n:03d}.jpg').stat().st_size for n in range(rs.COUNT)]
        frames = played()
        sent = [sizes[f] if i == 0 or f != frames[i - 1] else 0 for i, f in enumerate(frames)]
        window = most = 0
        for i, s in enumerate(sent):
            window += s - (sent[i - rs.RATE] if i >= rs.RATE else 0)
            most = max(most, window)
        self.assertLessEqual(most, 380_000)


class FunctionTests(unittest.TestCase):
    def test_pure_in_range_and_quick_over_a_long_stretch(self):
        frames = played()
        self.assertTrue(all(type(f) is int and 0 <= f < rs.COUNT for f in frames))
        unplayed = {n for n in range(rs.COUNT) if rs.moment(n)[0].startswith('hush')}     # drawn for a heavy slot that rested
        self.assertEqual(len(unplayed), 48)
        self.assertEqual(set(frames), set(range(rs.COUNT)) - unplayed)          # every other picture is shown in three hours
        started = time.thread_time()            # this thread's processor time: a busy PC stretches the clock, not the work
        for i in range(20_000):
            rs.screen_frame(T0 + i * 0.0137, T0 - 5.0, rs.COUNT, rs.RATE)
        self.assertLess(time.thread_time() - started, 1.0)  # asked up to ~100 times a second

    def test_same_answer_every_time_and_from_several_threads(self):
        times = [T0 + 0.731 * i for i in range(4000)]
        chosen = [None if i % 3 else T0 + 0.5 * (i % 50) for i in range(4000)]
        first = [rs.screen_frame(t, c, rs.COUNT, rs.RATE) for t, c in zip(times, chosen)]
        found = {}

        def ask(name):
            found[name] = [rs.screen_frame(t, c, rs.COUNT, rs.RATE) for t, c in zip(times, chosen)]
        threads = [threading.Thread(target=ask, args=(i,)) for i in range(6)]
        for th in threads:
            th.start()
        for th in threads:
            th.join()
        for answer in found.values():
            self.assertEqual(answer, first)

    def test_changes_at_most_rate_times_a_second(self):
        for n in range(int(T0 * rs.RATE), int(T0 * rs.RATE) + 2000):
            inside = [(n + f) / rs.RATE for f in (0.01, 0.3, 0.6, 0.99)]
            self.assertEqual(len({frame_at(t) for t in inside}), 1)

    def test_anything_odd_is_answered_in_range(self):
        for t in (0.0, -3.7, T0, 1e12):
            for chosen in (None, T0, int(T0), float('nan'), float('inf'), -1e9, 'beads', [1], True):
                f = rs.screen_frame(t + 3.0, chosen, rs.COUNT, rs.RATE)
                self.assertIs(type(f), int)
                self.assertTrue(0 <= f < rs.COUNT)
                self.assertEqual(rig.screen_frame('beads', t + 3.0, chosen, rs.COUNT, rs.RATE), f)
        # pictures it was not made for: the plain loop
        self.assertEqual(rs.screen_frame(T0, None, 144, 20), int(T0 * 20) % 144)
        self.assertEqual(rs.screen_frame(T0, None, rs.COUNT, 20), int(T0 * 20) % rs.COUNT)
        self.assertEqual(rs.screen_frame(T0, None, rs.COUNT + 1, rs.RATE), int(T0 * rs.RATE) % (rs.COUNT + 1))

    def test_when_beads_was_chosen_changes_nothing(self):
        """The screen cuts straight into the rain where it is: at any moment after beads was
        chosen (just now, long ago, in the middle of a heavy drop, or not known) the picture is
        the rain's own, the one every machine and the 3D page show."""
        for i in range(400):
            chosen = T0 + 7.31 * i + 0.013 * (i % 11)
            for later in (follow.ROLL + follow.FADE / 2, 1.5, 3.0, 5.0, 60.0):
                t = chosen + later
                self.assertEqual(frame_at(t, chosen), frame_at(t, None))
                self.assertEqual(frame_at(t, chosen), rs.regular(int(t * rs.RATE)))

    def test_the_table_and_the_generator_are_one(self):
        source = (Path(rs.__file__).parents[1] / 'tools' / 'cooler_screen_beads.py').read_text(encoding='utf-8')
        self.assertIn('rig_beads_screen as rs', source)
        self.assertIn('rs.moment(', source)
        self.assertEqual(rs.COUNT, len(rs.FRAMES))
        self.assertEqual(sorted(rs.FIRST.values()), [rs.FIRST[name] for name, _ in rs.CLIPS])
        for n in range(rs.COUNT):
            name, tick, film = rs.moment(n)
            self.assertEqual(rs.clip_frame(name, math.floor(tick)) if name != 'base' else rs.film(0, math.floor(tick)), n)


class JoinTests(unittest.TestCase):
    """Every step one picture can make to the next, measured as a person sees the round."""

    @classmethod
    def setUpClass(cls):
        frames = played()
        cls.steps = {(a, b) for a, b in zip(frames, frames[1:]) if a != b}

    def test_no_step_jumps(self):
        """Inside a clip the film moves; nothing but the shock's sweep (the tails) changes as
        much as an eighth of the round at once, and that sweep no more than a quarter."""
        for a, b in sorted(self.steps):
            mean, share = step(picture(a), picture(b))
            sweep = rs.moment(a)[0].startswith('tail') and rs.moment(b)[0].startswith('tail')
            self.assertLess(share, 0.25 if sweep else 0.125, (rs.moment(a), rs.moment(b), mean, share))
            self.assertLess(mean, 35.0 if sweep else 20.0, (rs.moment(a), rs.moment(b), mean, share))

    def test_joins_between_clips_are_as_quiet_as_the_film(self):
        """From one clip to another (the film to a drop and back, the film to a heavy block, a
        heavy block's landing to its tail, a tail to the film): no join changes more of the round
        than the film itself does from one of its own pictures to the next (it moves at 7.5
        pictures a second when nothing comes)."""
        joins = [(a, b) for a, b in self.steps if rs.moment(a)[0] != rs.moment(b)[0]]
        kinds = {(rs.moment(a)[0], rs.moment(b)[0]) for a, b in joins}
        for wanted in (('base', 'teal'), ('base', 'pink'), ('teal', 'base'), ('pink', 'base'),
                       ('base', 'heavy-teal'), ('base', 'heavy-pink'), ('heavy-teal', 'tail-teal'),
                       ('heavy-pink', 'tail-pink'), ('tail-teal', 'base'), ('tail-pink', 'base')):
            self.assertIn(wanted, kinds)
        film = max(step(picture(rs.FIRST['base'] + i), picture(rs.FIRST['base'] + (i + 1) % (rs.BASE_TICKS // 2)))[1]
                   for i in range(rs.BASE_TICKS // 2))
        self.assertLess(film, 0.08)                     # the film's own largest step
        for a, b in joins:
            mean, share = step(picture(a), picture(b))
            self.assertLessEqual(share, film + 0.005, (rs.moment(a), rs.moment(b), mean, share, film))

    def test_the_film_comes_back_to_itself(self):
        """The film's own loop joins round: its last picture to its first is a step like any other
        of its own, no bigger than its middle ones."""
        n = rs.BASE_TICKS // 2
        steps = [step(picture(rs.FIRST['base'] + i), picture(rs.FIRST['base'] + i + 1)) for i in range(n - 1)]
        mean, share = step(picture(rs.FIRST['base'] + n - 1), picture(rs.FIRST['base']))
        self.assertLessEqual(share, max(s for _, s in steps))
        self.assertLessEqual(mean, max(m for m, _ in steps))

    def test_never_black(self):
        """However far the heavy drop dims the film, the round keeps a good part of its light:
        no picture is under half as bright as the film alone at its dullest, and none is near
        the dull grey of the lit IPS black round it."""
        film = [light(rs.FIRST['base'] + i) for i in range(rs.BASE_TICKS // 2)]
        darkest = min(light(n) for n in range(rs.COUNT))
        self.assertGreater(darkest, 0.5 * min(film), (darkest, min(film)))
        self.assertGreater(darkest, 45.0)


class MomentTests(unittest.TestCase):
    """The screen and the lights, at the same moments."""

    @classmethod
    def setUpClass(cls):
        cls.normal, cls.rest, cls.heavy, cls.heavy_rest = examples()

    def test_the_timing_is_the_lights(self):
        look = rb.Look(rig.told_lights(TOLD))
        self.assertEqual([b.name for b in look.main.stops], ['AB12-3', '34CD-13'])
        self.assertEqual(look.main.salt, rs.MAIN_SALT)
        j, h = look.main.journey, look.main.heavy
        self.assertAlmostEqual(rs.STRIKE, j.land - j.splashes[1])
        self.assertAlmostEqual(rs.HEAVY_STRIKE, h.land - h.splashes[1])
        self.assertEqual(rs.SLOT_TICKS, round(rb.SLOT * rs.RATE))
        self.assertAlmostEqual(rs.SLOT_TICKS, rb.SLOT * rs.RATE)

    def test_a_drop_strikes_the_screen_as_it_strikes_the_cooler_in_its_colour(self):
        for parity, k in self.normal.items():
            s = strike_time(k)
            colour, rgb = ('teal', TEAL_RGB) if rb.bead_colour(k) == rb.TEAL else ('pink', PINK_RGB)
            self.assertEqual(colour, 'teal' if parity == 0 else 'pink')
            name, tick, film = rs.moment(frame_at(s + 0.01))
            self.assertEqual(name, colour)
            self.assertLessEqual(abs(tick - rs.SPLASH), 1.0)          # struck within a tick of the lights
            # its colour comes in at the top, where it struck: nearer the drop's colour than the film without it
            box = (190, 18, 290, 110)
            self.assertLess(far(mean_rgb(picture(frame_at(s + 0.45)), box), rgb),
                            far(mean_rgb(film_alone(k, s + 0.45), box), rgb) - 25, colour)
            # and down both sides of the rim with the lights' rivulets, by the time they reach the bottom
            for box in ((22, 200, 52, 280), (428, 200, 458, 280)):
                self.assertLess(far(mean_rgb(picture(frame_at(s + 0.9)), box), rgb),
                                far(mean_rgb(film_alone(k, s + 0.9), box), rgb) - 15, (colour, box))

    def test_the_bead_hangs_and_lets_go_with_the_lights(self):
        """The lights' bead hangs at the cooler's bottom from the end of the rivulets' run until
        FALL_T before the drop lands in the card; the screen's bead with it: there at the bottom
        of the round while the lights' hangs, gone once the lights' has landed."""
        box = (220, 410, 260, 450)                                    # the bottom of the round

        def apart(t, k):
            d = ImageChops.difference(picture(frame_at(t)).crop(box), film_alone(k, t).crop(box))
            return sum(d.resize((1, 1), Image.BOX).getpixel((0, 0))) / 3
        for parity, k in self.normal.items():
            land = k * rb.SLOT + rb.LAND_MAIN
            hanging, gone = apart(land - rb.FALL_T - 0.1, k), apart(land + 0.3, k)
            self.assertGreater(hanging, 15, parity)
            self.assertLess(gone, hanging / 2, parity)

    def test_nothing_comes_on_a_slot_that_rests(self):
        k = self.rest
        start = k * rb.SLOT - rs.LEAD / rs.RATE
        for i in range(rs.SLOT_TICKS):
            self.assertEqual(rs.moment(frame_at(start + (i + 0.5) / rs.RATE))[0], 'base', i)

    def test_the_heavy_drop(self):
        for parity, h in self.heavy.items():
            colour = 'teal' if parity == 0 else 'pink'
            rgb = TEAL_RGB if parity == 0 else PINK_RGB
            land = h * rb.SLOT + rb.LAND_MAIN
            # the two slots before it make way: no drop of their own on the screen
            for m in (1, 2):
                s = strike_time(h - m)
                self.assertNotIn(rs.moment(frame_at(s + 0.3))[0], ('teal', 'pink'))
            # it strikes as the lights' heavy drop strikes the cooler
            self.assertEqual(rs.moment(frame_at(land - rs.HEAVY_STRIKE + 0.05))[0], 'heavy-' + colour)
            # holding its breath: by the end of its hang the film has dimmed at the top (dimmed,
            # not blacked out: the sum of its colours a half to three quarters of the film's, as
            # the lights round it keep about half their light), and its light is in the bead
            t = land - rb.FALL_T - 0.2
            held = picture(frame_at(t))
            alone = picture(rs.film(rs.PHASE['heavy-' + colour], int(t * rs.RATE) - (h * rs.SLOT_TICKS - rs.LAND)))
            top = (160, 40, 320, 160)
            self.assertLess(sum(mean_rgb(held, top)), 0.75 * sum(mean_rgb(alone, top)))
            self.assertGreater(sum(mean_rgb(held, top)), 0.45 * sum(mean_rgb(alone, top)))
            bottom = (205, 395, 275, 455)
            self.assertLess(far(mean_rgb(held, bottom), rgb), far(mean_rgb(held, top), rgb) - 60)
            # it lands: the tail; the shock has run up through the screen within a second
            self.assertEqual(rs.moment(frame_at(land + 0.01))[0], 'tail-' + colour)
            after = picture(frame_at(land + 0.85))
            self.assertGreater(sum(mean_rgb(after, (160, 40, 320, 160))) / 3, 80)

    def test_a_heavy_slot_the_rests_would_have_taken_plays_as_any_heavy_drop(self):
        """Tick for tick the pictures of another heavy drop of its colour, through its three
        screen slots: the drop, the dimming film with the bead, the tail."""
        h = self.heavy_rest
        self.assertTrue(rb.rests(h, rs.MAIN_SALT))
        other = self.heavy[h % 2]
        colour = 'teal' if h % 2 == 0 else 'pink'
        clips = set()
        for b in range(rs.BLOCK):
            mine, theirs = (frame_at(((slot - 2) * rs.SLOT_TICKS - rs.LEAD + b + 0.5) / rs.RATE) for slot in (h, other))
            self.assertEqual(mine, theirs, b)
            clips.add(rs.moment(mine)[0])
        self.assertEqual(clips, {'base', 'heavy-' + colour, 'tail-' + colour})


class ToolTests(unittest.TestCase):
    """tools/cooler_screen_beads.py with no card: what it asks of the card, and in what order."""

    def test_each_picture_looks_at_the_screen_saver_once_its_turn_on_the_card_comes(self):
        """A picture is drawn in the tool's turn on the monitor's card, and the screen saver is looked
        at once that turn is had: the turn can be a long wait behind another tool, and the screen
        saver may have started in it."""
        import importlib.util
        from unittest.mock import Mock
        spec = importlib.util.spec_from_file_location('cooler_screen_beads', TOOL)
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        asked = Mock()
        asked.ctx.pixels.return_value = (bytes(4), (1, 1))
        painter = tool.Painter.__new__(tool.Painter)                   # (no card)
        painter.T, painter.ctx, painter.node, painter.program, painter.target = asked.T, asked.ctx, 'node', 'film', 'target'
        painter.paint({})
        names = [name for name, _, _ in asked.mock_calls]
        self.assertEqual(names[:3], ['T.card_turn', 'T.card_for', 'ctx.draw'])
        self.assertEqual(names[-1], 'T.card_done')
        asked.T.card_for.assert_called_once_with('auto', wait=True)


if __name__ == '__main__':
    unittest.main()
