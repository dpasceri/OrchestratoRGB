"""Tornado Mode's show (ledlab/tornado_show.py): what the keys, the knobs' rings and the
screen do at every stage, read off the doors themselves with storms moved on by hand as
controls.Controls moves them. No deck, no hub, no app: the clock is the test's own.

tests/test_tornado.py holds the stages and the doors' shapes through a real Controls;
tools/tornadoview.py shows the pictures."""
import math
import random
import unittest

from PIL import Image, ImageChops, ImageStat

from ledlab import tornado, tornado_show
from ledlab.deck import KEYS, LCD_H, LCD_W, RING_ANGLE, RING_STEPS

ENGINE_FPS = 95          # the keys and rings are asked every engine frame
RING_HZ = 30             # the rings are sent this often
LCD_HZ = 18              # the screen this often
THEME_RINGS = [(200.0, 40.0, 10.0), (220.0, 90.0, 0.0), (160.0, 20.0, 0.0), (240.0, 140.0, 20.0)] * 2
WIND = tornado.Wind(26, 47650.0, True, True)


def armed(at=0.0, seed=7):
    """A storm whose code began at `at` + ARM_S (the knobs held from `at`)."""
    return tornado.OFF.both(at).tick(at + tornado.ARM_S, random.Random(seed))


def launch(waits=(0.8,) * tornado.CODE):
    """[(seconds from the hold, storm)] at every engine frame of a whole launch: the hold,
    the code (each key pressed after its wait), the countdown, a while blowing, a hold to
    end it given up too soon, the hold that ends it, the calm, until it is off."""
    events = [(0.0, 'both'), (tornado.ARM_S + 0.01, 'let go')]
    t = tornado.ARM_S + 0.01
    for wait in waits:
        t += wait
        events.append((t, 'key'))
    on = t + tornado.COUNT_S
    events += [(on + 5.5, 'both'), (on + 6.3, 'let go'), (on + 8.0, 'both'),
               (on + 8.0 + tornado.STOP_S + 0.05, 'let go')]
    return play(events, on + 8.0 + tornado.STOP_S + tornado.CALM_S + 0.5)


def abort(wrong=True):
    """The same for a launch called off after three keys: a wrong key, or none in time."""
    events = [(0.0, 'both'), (tornado.ARM_S + 0.01, 'let go')]
    t = tornado.ARM_S + 0.01
    for _ in range(3):
        t += 0.7
        events.append((t, 'key'))
    if wrong:
        events.append((t + 1.0, 'wrong'))
    return play(events, t + tornado.KEY_S + tornado.ABORT_S + 0.5)


def play(events, end, rate=ENGINE_FPS):
    storm, rng, out = tornado.OFF, random.Random(3), []
    pending = list(events)
    for k in range(int(end * rate) + 1):
        t = k / rate
        while pending and pending[0][0] <= t + 1e-9:
            _, what = pending.pop(0)
            if what == 'both':
                storm = storm.both(t)
            elif what == 'let go':
                storm = storm.let_go(t)
            elif what == 'key' and storm.target is not None:
                storm = storm.key(storm.target, t)
            elif what == 'wrong' and storm.target is not None:
                storm = storm.key((storm.target + 5) % KEYS, t)
        storm = storm.tick(t, rng)
        out.append((t, storm))
    return out


def ring_lights(storm, now, theme=THEME_RINGS):
    lights = list(theme)
    tornado_show.rings(lights, storm, now)
    return lights


def lit(colour):
    return max(colour) > 0.0


def as_sent(colour):
    """A light as the deck is sent it: whole numbers 0-255 a channel."""
    return tuple(max(0, min(255, int(c))) for c in colour)


def jump(a, b):
    return max(abs(x - y) for x, y in zip(as_sent(a), as_sent(b)))


class DoorTests(unittest.TestCase):
    """Every door at every stage and any time: the right shapes, and never an error. The
    screen door says it once and draws the plain words should its drawing ever fail
    (tornado_show.lcd): here it never has to."""

    def setUp(self):
        tornado_show._failed.clear()

    def tearDown(self):
        self.assertEqual(tornado_show._failed, [], 'the screen fell back to its plain words')

    def test_every_door_answers_at_every_moment_of_every_run(self):
        img = Image.new('RGB', (LCD_W, LCD_H), (30, 20, 50))
        winds = (WIND, tornado.Wind(0, None, False, False), tornado.Wind(12, 0.0, False, False),
                 tornado.Wind(3, 1e9, True, False), None)
        seen = set()
        for run in (launch(), abort(True), abort(False)):
            for i, (t, storm) in enumerate(run):
                if not storm.showing:
                    continue
                seen.add(storm.stage)
                keys = tornado_show.keys(storm, t)
                self.assertEqual(len(keys), KEYS)
                for colour in keys:
                    self.assertEqual(len(colour), 3)
                    self.assertTrue(all(0.0 <= c <= 255.0 for c in colour), colour)
                lights = ring_lights(storm, t)
                self.assertEqual(len(lights), 2 * RING_STEPS)
                for colour in lights:
                    self.assertEqual(len(colour), 3)
                    self.assertTrue(all(0.0 <= c <= 255.0 for c in colour), colour)
                if i % 9 == 0:          # the screen at about its own rate
                    out = tornado_show.lcd(img.copy(), storm, t, winds[i % len(winds)], 'ember')
                    self.assertEqual((out.size, out.mode), ((LCD_W, LCD_H), 'RGB'))
        self.assertEqual(seen, {'arming', 'code', 'countdown', 'on', 'calm', 'aborted'})

    def test_long_after_a_stage_began_and_with_odd_inputs_nothing_fails(self):
        storms = [armed(), armed().key(armed().target, 3.0)]
        storm = armed()
        for key in storm.code:
            storm = storm.key(key, 3.0)
        storms += [storm, storm.tick(6.0), storm.tick(6.0).both(7.0), storm.tick(6.0).both(7.0).tick(9.0)]
        storms.append(armed().key((armed().target + 1) % KEYS, 3.0))
        storms.append(tornado.OFF.both(0.0))
        for storm in storms:
            for later in (0.0, 0.001, 1.0, 59.0, 3600.0, 1e6, -5.0):
                now = storm.since + later
                self.assertEqual(len(tornado_show.keys(storm, now)), KEYS)
                self.assertEqual(len(ring_lights(storm, now)), 8)
                for scene in ('ember', 'beads', 'firefly', 'lavalamp', 'no such theme', ''):
                    out = tornado_show.lcd(Image.new('RGB', (LCD_W, LCD_H)), storm, now, WIND, scene)
                    self.assertEqual(out.size, (LCD_W, LCD_H))
        for odd in (tornado.Wind(-3, float('nan'), None, None), tornado.Wind(float('inf'), float('inf'), 1, 1),
                    tornado.Wind('12', '40000', True, False), tornado.Wind(None, None, None, None)):
            self.assertEqual(tornado_show.lcd(Image.new('RGB', (LCD_W, LCD_H)), storms[3], 10.0, odd, 'beads').size,
                             (LCD_W, LCD_H))
        for now in (float('nan'), float('inf')):            # a clock gone wrong turns nothing for good
            tornado_show.lcd(Image.new('RGB', (LCD_W, LCD_H)), storms[3], now, WIND, 'beads')
        self.assertTrue(math.isfinite(tornado_show._spin['turns']))
        small = Image.new('RGBA', (100, 50))            # not the screen's picture at all: still a whole screen
        self.assertEqual(tornado_show.lcd(small, storms[3], 10.0, WIND, 'beads').size, (LCD_W, LCD_H))

    def test_a_storm_with_no_code_in_the_code_stage_lights_nothing_and_fails_nothing(self):
        storm = tornado.Storm('code', 0.0, (), 0, 0.0, None, '')
        self.assertEqual(tornado_show.keys(storm, 1.0), [tornado_show.BLACK] * KEYS)
        self.assertEqual(tornado_show.lcd(Image.new('RGB', (LCD_W, LCD_H)), storm, 1.0, WIND, 'ember').size,
                         (LCD_W, LCD_H))


class KeyTests(unittest.TestCase):
    def test_the_code_begins_on_twelve_dark_keys_and_the_beacon_is_out_by_then(self):
        storm = tornado.OFF.both(0.0)
        self.assertTrue(any(lit(c) for c in tornado_show.keys(storm, 1.0)))     # the beacon sweeps while held
        for c in tornado_show.keys(storm, 1.0):
            self.assertGreaterEqual(c[0], c[1])                                 # amber, nothing else
            self.assertEqual(c[2], 0.0)
        self.assertFalse(any(lit(c) for c in tornado_show.keys(storm, tornado.ARM_S)))
        code = storm.tick(tornado.ARM_S, random.Random(1))
        self.assertFalse(any(lit(c) for c in tornado_show.keys(code, tornado.ARM_S)))

    def test_through_the_code_only_the_lit_key_shows_and_it_is_green(self):
        storm = armed()
        t = storm.since
        for wait in (0.5, 1.7, 5.9, 0.3, 2.2, 4.0, 0.9, 1.1, 0.4, 3.3):
            key_at = storm.key_at
            for k in range(1, int(wait * ENGINE_FPS)):
                now = key_at + k / ENGINE_FPS
                keys = tornado_show.keys(storm, now)
                shown = {i for i, c in enumerate(keys) if lit(c)}
                pressed = storm.code[storm.done - 1] if storm.done else None
                if now - key_at < 0.25 and pressed is not None:       # a key just pressed may die away
                    self.assertLessEqual(shown, {storm.target, pressed})
                else:
                    self.assertEqual(shown, {storm.target})
                r, g, b = keys[storm.target]
                self.assertGreater(g, max(r, b))
                if now - key_at >= tornado_show.KEY_IN:                # up, and never dimmed below 0.55
                    self.assertGreaterEqual(g, 0.55 * 255)
            t = key_at + wait
            if storm.done + 1 < len(storm.code):
                storm = storm.key(storm.target, t)

    def test_a_key_just_pressed_is_dark_within_a_quarter_of_a_second(self):
        storm = armed()
        pressed = storm.target
        storm = storm.key(pressed, 3.0)
        self.assertTrue(lit(tornado_show.keys(storm, 3.05)[pressed]))
        self.assertFalse(lit(tornado_show.keys(storm, 3.0 + 0.25)[pressed]))

    def test_the_keys_go_back_to_the_deck_dark(self):
        storm = armed()
        for key in storm.code:
            storm = storm.key(key, 3.0)
        on = storm.tick(3.0 + tornado.COUNT_S)
        self.assertTrue(all(c == tornado_show.WHITE or max(c) > 200 for c in tornado_show.keys(on, on.since)))
        self.assertEqual({as_sent(c) for c in tornado_show.keys(on, on.since + tornado.SHOW_S - 0.01)}, {(0, 0, 0)})

    def test_red_runs_out_from_the_key_that_was_due_when_it_is_called_off(self):
        storm = armed()
        due = storm.target
        wrong = (due + 4) % KEYS
        off = storm.key(wrong, 2.5)
        early = tornado_show.keys(off, 2.5 + 0.06)
        far = max(range(KEYS), key=lambda k: math.hypot(tornado_show._KX[k] - tornado_show._KX[due],
                                                         tornado_show._KY[k] - tornado_show._KY[due]))
        self.assertGreater(early[due][0], early[far][0])
        self.assertGreater(early[due][0], early[due][1])                  # red by now
        self.assertFalse(any(lit(c) for c in tornado_show.keys(off, 2.5 + tornado.ABORT_S)))

    def test_no_key_jumps_in_one_frame_beyond_a_press_or_a_beat(self):
        """The largest change of a key from one engine frame to the next, through a whole
        launch and both kinds of called-off one: the flashes come up over a few frames."""
        for run in (launch(), abort(True), abort(False)):
            worst = 0
            for (_, a), (t, b) in zip(run, run[1:]):
                if not (a.has_keys(t) and b.has_keys(t)):
                    continue
                ka, kb = tornado_show.keys(a, t - 1 / ENGINE_FPS), tornado_show.keys(b, t)
                worst = max(worst, max(jump(x, y) for x, y in zip(ka, kb)))
            self.assertLessEqual(worst, 90)


class RingTests(unittest.TestCase):
    def test_the_hold_fills_both_rings_clockwise_from_the_top(self):
        storm = tornado.OFF.both(0.0)
        order = sorted(range(RING_STEPS), key=lambda j: RING_ANGLE[j])       # top, right, bottom, left
        for quarter in range(1, RING_STEPS + 1):
            lights = ring_lights(storm, tornado.ARM_S * quarter / RING_STEPS)
            for e in (0, 1):
                for n, j in enumerate(order):
                    colour = lights[RING_STEPS * e + j]
                    if n < quarter:
                        self.assertEqual(as_sent(colour), as_sent(tornado_show.AMBER))
                    else:
                        self.assertNotEqual(as_sent(colour), as_sent(tornado_show.AMBER))

    def test_the_hold_begins_on_the_themes_own_rings_and_the_end_gives_them_back(self):
        start = tornado.OFF.both(0.0)
        self.assertEqual(ring_lights(start, 0.0), THEME_RINGS)
        storm = armed()
        for key in storm.code:
            storm = storm.key(key, 3.0)
        calm = storm.tick(6.0).both(20.0).tick(20.0 + tornado.STOP_S)
        self.assertEqual(calm.stage, 'calm')
        for a, b in zip(ring_lights(calm, calm.since + tornado.CALM_S), THEME_RINGS):
            self.assertLessEqual(jump(a, b), 1)
        off = armed().key((armed().target + 1) % KEYS, 3.0)
        for a, b in zip(ring_lights(off, off.since + tornado.ABORT_S), THEME_RINGS):
            self.assertLessEqual(jump(a, b), 1)

    def test_the_hold_that_ends_it_fills_white_and_runs_back_out_when_let_go(self):
        storm = armed()
        for key in storm.code:
            storm = storm.key(key, 3.0)
        on = storm.tick(6.0)
        held = on.both(30.0)
        full = ring_lights(held, 30.0 + tornado.STOP_S * 0.999)
        self.assertTrue(all(min(as_sent(c)) >= 250 for c in full))
        half = ring_lights(held, 30.0 + tornado.STOP_S / 2)
        let_go = held.let_go(30.0 + tornado.STOP_S / 2)
        after = ring_lights(let_go, 30.0 + tornado.STOP_S / 2 + 1 / ENGINE_FPS)
        self.assertLessEqual(max(jump(a, b) for a, b in zip(half, after)), 30)     # no snap back
        gone = ring_lights(let_go, 30.0 + tornado.STOP_S / 2 + tornado_show.LET_GO + 0.01)
        self.assertLess(sum(min(as_sent(c)) >= 250 for c in gone), sum(min(as_sent(c)) >= 250 for c in half))

    def test_no_ring_light_jumps_between_two_sends(self):
        for run in (launch(), abort(True)):
            sent = run[::round(ENGINE_FPS / RING_HZ)]
            worst = 0
            for (ta, a), (tb, b) in zip(sent, sent[1:]):
                if a.showing and b.showing:
                    worst = max(worst, max(jump(x, y) for x, y in zip(ring_lights(a, ta), ring_lights(b, tb))))
            self.assertLessEqual(worst, 80)


class ScreenTests(unittest.TestCase):
    def setUp(self):
        self.back = Image.linear_gradient('L').resize((LCD_W, LCD_H)).convert('RGB')

    def mean_change(self, a, b):
        return ImageStat.Stat(ImageChops.difference(a, b).convert('L')).mean[0]

    def test_the_hold_comes_in_from_the_themes_own_screen(self):
        storm = tornado.OFF.both(10.0)
        first = tornado_show.lcd(self.back.copy(), storm, 10.0, WIND, 'beads')
        self.assertLess(self.mean_change(first, self.back), 1.0)
        later = tornado_show.lcd(self.back.copy(), storm, 11.0, WIND, 'beads')
        self.assertGreater(self.mean_change(later, self.back), 10.0)     # darker, the storm, the words

    def test_the_calm_and_a_launch_called_off_end_on_the_themes_own_screen(self):
        storm = armed()
        for key in storm.code:
            storm = storm.key(key, 3.0)
        calm = storm.tick(6.0).both(20.0).tick(20.0 + tornado.STOP_S)
        for done in (calm, armed().key((armed().target + 1) % KEYS, 3.0)):
            end = done.since + (tornado.CALM_S if done.stage == 'calm' else tornado.ABORT_S) - 0.01
            tornado_show.lcd(self.back.copy(), done, end - 0.1, WIND, 'ember')
            last = tornado_show.lcd(self.back.copy(), done, end, WIND, 'ember')
            self.assertLess(self.mean_change(last, self.back), 2.0, done.stage)

    def test_the_storm_is_grey_until_it_touches_down_and_the_themes_after(self):
        grey = tornado_show._palette('ember', 0, 0, 0)
        fire = tornado_show._palette('ember', 32, 0, 0)
        r, g, b = grey[3 * 180:3 * 181]
        self.assertLess(max(r, g, b) - min(r, g, b), 60)
        self.assertLessEqual(r, b)
        r, g, b = fire[3 * 180:3 * 181]
        self.assertGreater(r, b + 100)
        storm = armed()
        for key in storm.code:
            storm = storm.key(key, 3.0)
        self.assertEqual(tornado_show._sky(storm, 4.0, WIND)['theme'], 0.0)
        self.assertEqual(tornado_show._sky(storm.tick(6.0), 7.0, WIND)['theme'], 1.0)

    def test_the_storm_turns_anticlockwise_as_seen(self):
        storm = armed()
        for key in storm.code:
            storm = storm.key(key, 3.0)
        on = storm.tick(6.0)
        black = Image.new('RGB', (LCD_W, LCD_H))
        frames = [tornado_show.lcd(black.copy(), on, 40.0 + i / LCD_HZ, WIND, 'ember').convert('L') for i in range(2)]

        def ring(img, r, n=720):         # brightness round an ellipse of the storm, clockwise as seen
            return [img.getpixel((round(LCD_W / 2 + r * math.cos(TAU * k / n)),
                                  round(LCD_H / 2 + r * tornado_show.SLANT * math.sin(TAU * k / n)))) for k in range(n)]
        TAU = 2 * math.pi
        for r in (220, 300):
            a, b = ring(frames[0], r), ring(frames[1], r)
            moved = max(range(-90, 91), key=lambda s: sum(a[k] * b[(k + s) % 720] for k in range(720)))
            self.assertLess(moved, 0, r)                    # its pattern went the way angles fall: anticlockwise

    def test_the_beacon_crosses_the_screen_from_right_to_left_as_it_crosses_the_keys(self):
        storm = tornado.OFF.both(0.0)
        crossing = [(t, tornado_show._beacon(storm, t)) for t in (k / 180 for k in range(0, 360))]
        xs = [b[0] for t, b in crossing if b is not None and 0.5 < t < 1.5]     # its second time across
        self.assertTrue(xs)
        self.assertTrue(all(a > b for a, b in zip(xs, xs[1:])))
        top = [k for k in range(KEYS) if k // 3 == 0]       # the keys' top row lights right to left too
        when = {k: max((t for t, _ in crossing if 0.5 < t < 1.5), key=lambda t: tornado_show.keys(storm, t)[k][0])
                for k in top}
        self.assertLess(when[2], when[1])
        self.assertLess(when[1], when[0])

    def test_the_total_says_what_is_known_and_nothing_else(self):
        number, unit, parts = tornado_show._total(WIND, 47648.0)
        self.assertEqual((number, unit), ('47,650', 'RPM'))
        self.assertEqual(parts, [('26', True), ('FANS AT', False), ('100 %', True), ('·', False), ('BOTH PCS', True)])
        number, unit, parts = tornado_show._total(tornado.Wind(12, 22140.0, False, False), 22140.0)
        self.assertEqual((number, unit, parts[-1]), ('22,140', 'RPM', ('100 %', True)))
        self.assertEqual(tornado_show._total(tornado.Wind(12, None, False, False), None)[:2], ('12', 'FANS'))
        number, unit, parts = tornado_show._total(tornado.Wind(0, None, False, False), None)
        self.assertEqual((number, unit, parts), ('100', '%', [('EVERY FAN', False)]))

    def test_the_total_counts_up_to_a_new_reading_instead_of_jumping(self):
        storm = armed()
        for key in storm.code:
            storm = storm.key(key, 3.0)
        on = storm.tick(6.0)
        tornado_show._shown.update(since=None, rpm=None, now=None)
        self.assertEqual(tornado_show._shown_rpm(on, 7.0, tornado.Wind(12, 20000.0, False, False)), 20000.0)
        climb = tornado.Wind(12, 40000.0, False, False)
        first = tornado_show._shown_rpm(on, 7.0 + 1 / LCD_HZ, climb)
        self.assertTrue(20000.0 < first < 40000.0)
        now = 7.0 + 1 / LCD_HZ
        while now < 9.0:
            now += 1 / LCD_HZ
            shown = tornado_show._shown_rpm(on, now, climb)
        self.assertAlmostEqual(shown, 40000.0, delta=200.0)          # within half a percent in two seconds

    def test_every_stages_words_stay_on_the_screen(self):
        storm = armed()
        for key in storm.code:
            storm = storm.key(key, 3.0)
        on = storm.tick(6.0)
        wide = tornado.Wind(80, 1234567.0, True, True)
        hold = tornado.ARM_S            # the code begins this long after the knobs went down
        moments = [(tornado.OFF.both(0.0), [0.3, hold / 2, hold - 0.1]), (armed(), [hold, hold + 0.5, hold + 5.0]),
                   (storm, [3.1, 4.0, 5.5]),
                   (on, [6.05, 6.5, 8.5, 20.0]), (on.both(30.0), [30.7]),
                   (armed().key(0 if armed().target else 1, hold + 0.4), [hold + 0.45, hold + 1.0])]
        for done in (tornado.OFF.both(0.0).tick(tornado.ARM_S, random.Random(9)),):
            for key in done.code[:4]:
                done = done.key(key, 2.5)
            moments.append((done, [2.6]))
        calm = on.both(40.0).tick(40.0 + tornado.STOP_S)
        moments.append((calm, [calm.since + 0.1, calm.since + 1.0]))
        for storm, times in moments:
            for now in times:
                out = Image.new('RGB', (LCD_W, LCD_H))
                words = {'arming': lambda: tornado_show._arming_words(out, storm, now, 1.0),
                         'code': lambda: tornado_show._code_words(out, storm, now, 1.0),
                         'countdown': lambda: tornado_show._countdown_words(out, storm, now),
                         'on': lambda: tornado_show._on_words(out, storm, now, wide, 'beads'),
                         'calm': lambda: tornado_show._calm_words(out, storm, now, wide, 'beads'),
                         'aborted': lambda: tornado_show._aborted_words(out, storm, now)}[storm.stage]
                words()
                box = out.convert('L').point(lambda v: 255 if v > 24 else 0).getbbox()
                self.assertIsNotNone(box, (storm.stage, now))
                self.assertGreaterEqual(box[0], 6, (storm.stage, now, box))
                self.assertGreaterEqual(box[1], 6, (storm.stage, now, box))
                self.assertLessEqual(box[2], LCD_W - 6, (storm.stage, now, box))
                self.assertLessEqual(box[3], LCD_H - 6, (storm.stage, now, box))

    def test_the_storm_is_made_once_and_symmetric_half_a_turn_round(self):
        fields = tornado_show._fields()
        self.assertIs(tornado_show._fields(), fields)
        for name in ('cloud', 'wisps', 'radius', 'wind', 'gusts'):
            picture = getattr(fields, name)
            turned = picture.transpose(Image.Transpose.ROTATE_180)
            self.assertIsNone(ImageChops.difference(picture, turned).getbbox(), name)


if __name__ == '__main__':
    unittest.main()
