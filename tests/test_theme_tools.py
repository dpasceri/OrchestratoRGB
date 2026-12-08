"""The shared tools the themes draw with (anims.py): flashes, comets and streaks
that look the same at 36 and 95 fps, spots on the desk lights' rings, triggers,
the desk in case millimetres and the deck keys' write budget."""
import math
import random
import re
import unittest
from pathlib import Path

from ledlab import anims, build, st100
from ledlab.anims import (DECK_GRID, DECK_KEYS, FAN_MM, PLACES, RING_TURNS, KeyPainter, Trigger,
                          deck_neighbours, deck_rgb, flash, hashf, ring_comet, ring_spot, streak,
                          travel, window)
from ledlab.deck import RING_ANGLE
from ledlab.engine import Frame
from ledlab.linkmap import FAN_INNER, FAN_LEDS, FAN_OUTER, FANS

TWO_PI = 2 * math.pi
LEDLAB = Path(__file__).resolve().parents[1] / 'ledlab'


def light(colors):
    return sum(map(sum, colors))


class FlashTests(unittest.TestCase):
    def test_it_rises_then_falls_to_exactly_zero(self):
        rise, length = 0.05, 0.4
        self.assertEqual(flash(-0.1, rise, length), 0.0)
        self.assertEqual(flash(0.0, rise, length), 0.0)
        self.assertAlmostEqual(flash(rise / 2, rise, length), 0.5)      # smoothstep's middle
        self.assertEqual(flash(rise, rise, length), 1.0)
        mid = rise + (length - rise) / 2
        self.assertAlmostEqual(flash(mid, rise, length), 0.25)          # (1 - 0.5) ** 2
        self.assertAlmostEqual(flash(mid, rise, length, power=3.0), 0.125)
        self.assertGreater(flash(length - 1e-6, rise, length), 0.0)
        self.assertEqual(flash(length, rise, length), 0.0)
        self.assertEqual(flash(length + 1.0, rise, length), 0.0)
        ages = [i * 0.001 for i in range(401)]
        up = [flash(a, rise, length) for a in ages if a <= rise]
        down = [flash(a, rise, length) for a in ages if a >= rise]
        self.assertEqual(up, sorted(up))
        self.assertEqual(down, sorted(down, reverse=True))

    def test_a_window_is_the_mean_of_four_samples_over_it(self):
        for age in (0.0, 0.012, 0.03, 0.05, 0.07):
            w = 1 / 30
            expect = sum(flash(age - w * (j + 0.5) / 4, 0.01, 0.045) for j in range(4)) / 4
            self.assertAlmostEqual(flash(age, 0.01, 0.045, window=w), expect)
        self.assertEqual(flash(0.0, 0.01, 0.045, window=1 / 30), 0.0)  # nothing before it starts
        self.assertEqual(flash(0.045 + 1 / 30, 0.01, 0.045, window=1 / 30), 0.0)

    def test_a_short_flash_keeps_its_light_on_a_slow_device(self):
        """A 45 ms flash on the rings (30 frames a second): sampled, the light it
        gives lands anywhere from nothing to double; averaged over the window it
        is always about the flash's own."""
        rise, length, period = 0.01, 0.045, 1 / 30
        whole = sum(flash(i * 1e-5, rise, length) for i in range(4500)) * 1e-5
        sampled, windowed = [], []
        for phase in range(20):
            ts = [phase / 20 * period + k * period for k in range(-2, 5)]
            sampled.append(sum(flash(t, rise, length) for t in ts) * period / whole)
            windowed.append(sum(flash(t, rise, length, window=period) for t in ts) * period / whole)
        self.assertLess(min(sampled), 0.5)
        self.assertGreater(max(sampled), 1.5)
        for x in windowed:
            self.assertAlmostEqual(x, 1.0, delta=0.15)

    def test_window_is_the_device_period_or_dt(self):
        self.assertEqual(window('mouse', 1 / 95), 1 / 47.5)
        self.assertEqual(window('pad', 1 / 95), 1 / 40)
        self.assertEqual(window('rings', 1 / 95), 1 / 30)
        self.assertEqual(window('stand', 1 / 95), 1 / 95)
        self.assertEqual(window('mouse', 1 / 36), 1 / 36)


class CometTests(unittest.TestCase):
    PAINTER = anims.Painter()
    COLOR = (100.0, 40.0, 0.0)          # dim enough never to reach paint's 255 limit

    def lap(self, fps, turns, seconds=2.0, ch=1, **kw):
        """Per frame: the light it put on each of fan ch's LEDs, on a black fan."""
        dt, speed = 1 / fps, TWO_PI * turns
        for k in range(int(seconds * fps)):
            frame = Frame()
            ring_comet(self.PAINTER, frame, ch, speed * k * dt, self.COLOR, speed=speed, dt=dt, **kw)
            yield k * dt, frame

    def test_it_keeps_its_light_from_36_to_95_fps(self):
        for turns in (1.0, 4.0, -4.0):
            mean = {}
            for fps in (36, 95):
                lights = [light(f.buf) for _, f in self.lap(fps, turns)]
                mean[fps] = sum(lights) / len(lights)
            self.assertAlmostEqual(mean[36] / mean[95], 1.0, delta=0.1, msg=turns)

    def test_it_lights_both_faces_of_the_outer_ring_only(self):
        frame = Frame()
        ring_comet(self.PAINTER, frame, 1, 1.0, self.COLOR, speed=3.0, dt=1 / 95)
        lit = {i for i, c in enumerate(frame.buf) if max(c) > 0.0}
        self.assertTrue(lit <= {l.i for l in FAN_OUTER[1]})
        self.assertFalse(lit & {l.i for l in FAN_INNER[1]})
        front, back = FAN_OUTER[1][:12], FAN_OUTER[1][12:]
        self.assertEqual([frame.buf[l.i] for l in front], [frame.buf[l.i] for l in back])

    def test_it_moves_the_right_way_with_its_tail_behind(self):
        def centre(frame):
            z = sum(max(frame.buf[l.i]) * complex(math.cos(l.angle), math.sin(l.angle)) for l in FAN_OUTER[1])
            return math.atan2(z.imag, z.real)
        for turns in (1.0, -1.0):
            frames = [f for _, f in self.lap(95, turns, seconds=0.2)]
            for a, b in zip(frames, frames[1:]):
                step = (centre(b) - centre(a) + math.pi) % TWO_PI - math.pi
                self.assertGreater(step * turns, 0.0)
            head = 2.0
            frame = Frame()
            ring_comet(self.PAINTER, frame, 1, head, self.COLOR, speed=TWO_PI * turns, dt=1 / 95)
            ahead = behind = 0.0
            for l in FAN_OUTER[1]:
                d = (l.angle - head + math.pi) % TWO_PI - math.pi
                if 1.2 < abs(d) < 2.5:              # past the head's own light
                    if d * turns > 0:
                        ahead += max(frame.buf[l.i])
                    else:
                        behind += max(frame.buf[l.i])
            self.assertEqual(ahead, 0.0)
            self.assertGreater(behind, 0.0)

    def test_standing_still_it_has_no_tail_and_the_far_side_stays_dark(self):
        frame = Frame()
        ring_comet(self.PAINTER, frame, 14, FAN_OUTER[14][3].angle, self.COLOR)
        lit = [max(frame.buf[l.i]) for l in FAN_OUTER[14]]
        self.assertAlmostEqual(lit[2], lit[4])                    # symmetric round the head
        self.assertEqual(max(lit), lit[3])
        frame = Frame()
        ring_comet(self.PAINTER, frame, 14, FAN_OUTER[14][3].angle + 1e-3, self.COLOR,
                   speed=TWO_PI, tail=3.0, dt=1 / 95)
        far = max(frame.buf[FAN_OUTER[14][9].i])                  # half a ring behind the head
        self.assertLess(far, 0.01 * max(lit))

    def test_no_led_jumps_as_it_goes_round(self):
        for fps in (95, 36):
            frames = [[max(f.buf[l.i]) for l in FAN_OUTER[1]] for _, f in self.lap(fps, 1.0)]
            steps = [max(abs(x - y) for x, y in zip(a, b)) for a, b in zip(frames, frames[1:])]
            self.assertLess(max(steps), 40.0 if fps == 95 else 80.0, fps)

    def still(self):
        frame = Frame()
        ring_comet(self.PAINTER, frame, 1, FAN_OUTER[1][0].angle, self.COLOR, tail=0.0)
        return frame

    def test_a_fast_head_keeps_the_light_of_a_still_one(self):
        """At 8 turns a second the blur spreads the head 1.7 times as wide at 36
        fps and 1.1 at 95; its light stays that of a head standing still."""
        still = light(self.still().buf)
        for fps in (36, 95):
            for turns in (8.0, -8.0):
                lights = [light(f.buf) for _, f in self.lap(fps, turns, tail=0.0)]
                self.assertAlmostEqual(sum(lights) / len(lights) / still, 1.0, delta=0.05, msg=(fps, turns))

    def test_a_fast_head_smears_over_the_leds_it_passed(self):
        """At 8 turns a second and 36 fps the head moves 1.4 rad a frame, 2.7
        LEDs: blurred, every LED it passed lights in that frame or the one
        before (0.24 of a still head's brightest); unblurred, the middle ones
        get 0.07."""
        top = max(max(c) for c in self.still().buf)
        for turns in (8.0, -8.0):
            speed, dt, prev = TWO_PI * turns, 1 / 36, None
            for t, frame in self.lap(36, turns, seconds=1.0, tail=0.0):
                if prev is not None:
                    for l in FAN_OUTER[1]:
                        passed = ((l.angle - speed * (t - dt)) * math.copysign(1.0, turns)) % TWO_PI
                        if passed <= abs(speed) * dt:
                            lit = max(max(frame.buf[l.i]), max(prev.buf[l.i]))
                            self.assertGreater(lit, 0.15 * top, (turns, t, l.i))
                prev = frame

    def test_easing_to_a_stop_or_round_draws_the_tail_in(self):
        """Easing the speed through 0 steps no LED much more than turning on at
        1 turn a second does; with a full tail down to the last moment it
        vanished in one frame at 0 (or flipped round), stepping twice as much."""
        def ease(x):
            x = min(1.0, max(0.0, x))
            return x * x * (3 - 2 * x)

        def worst(speed_at, fps=95):
            dt, head, prev, most = 1 / fps, 0.0, None, 0.0
            for k in range(int(3 * fps)):
                speed = speed_at(k * dt)
                head += speed * dt
                frame = Frame()
                ring_comet(self.PAINTER, frame, 1, head, self.COLOR, speed=speed, dt=dt)
                lit = [max(frame.buf[l.i]) for l in FAN_OUTER[1]]
                if prev is not None:
                    most = max(most, max(abs(a - b) for a, b in zip(lit, prev)))
                prev = lit
            return most
        steady = worst(lambda t: TWO_PI)
        self.assertLessEqual(worst(lambda t: TWO_PI * (1 - ease((t - 1.0) / 0.5))), 1.3 * steady)
        self.assertLessEqual(worst(lambda t: TWO_PI * (1 - 2 * ease((t - 1.0) / 0.5))), 1.3 * steady)


class StreakTests(unittest.TestCase):
    PAINTER = anims.Painter()
    COLOR = (100.0, 60.0, 20.0)
    SIDE_X = FANS[15][2]

    def fall(self, fps, speed, seconds=3.0, glow=False):
        """Down the side column and round again, frame by frame (or a plain
        glow_point there, for comparing)."""
        dt = 1 / fps
        top, bottom = 0.06, 0.94
        for k in range(int(seconds * fps)):
            y = top + (speed * k * dt) % (bottom - top)
            py = y - speed * dt
            frame = Frame()
            if glow:
                self.PAINTER.glow_point(frame, self.SIDE_X, y, 0.03, self.COLOR, 1.8, only_x=self.SIDE_X, body=1.3)
            else:
                streak(self.PAINTER, frame, self.SIDE_X, y, self.SIDE_X, py, self.COLOR, only_x=self.SIDE_X)
            yield y, frame

    def test_it_keeps_its_light_from_36_to_95_fps(self):
        for speed in (0.5, 1.5, 3.0):
            mean = {}
            for fps in (36, 95):
                lights = [light(f.buf) for _, f in self.fall(fps, speed)]
                mean[fps] = sum(lights) / len(lights)
            self.assertAlmostEqual(mean[36] / mean[95], 1.0, delta=0.1, msg=speed)

    def test_a_slow_light_steps_no_led_more_than_a_glow_would(self):
        """Most theme speeds move a light less than its own width a frame; then
        the streak must slide like a glow, not cut a hard edge through it (with
        the full taper across a short path, each LED it passed stepped by about
        its own light in one frame: 152/255 against a glow's 5 at 0.1 a second)."""
        def worst(fps, speed, glow):
            prev, most = None, 0.0
            for y, frame in self.fall(fps, speed, glow=glow):
                lit = [max(c) for c in frame.buf]
                if prev is not None and y > prev[0]:        # not the jump back to the top
                    most = max(most, max(abs(a - b) for a, b in zip(lit, prev[1])))
                prev = y, lit
            return most
        for fps in (95, 36):
            for speed in (0.1, 0.3, 1.0):
                self.assertLessEqual(worst(fps, speed, False), 1.1 * worst(fps, speed, True) + 2,
                                     (fps, speed))

    def test_standing_still_it_is_a_plain_glow(self):
        a, b = Frame(), Frame()
        streak(self.PAINTER, a, 0.55, 0.5, 0.55, 0.5, self.COLOR, gain=1.6, body=1.4, only_x=0.55)
        self.PAINTER.glow_point(b, 0.55, 0.5, 0.03, self.COLOR, 1.6, only_x=0.55, body=1.4)
        self.assertEqual(a.buf, b.buf)

    def test_the_head_is_brighter_than_the_back(self):
        frame = Frame()
        streak(self.PAINTER, frame, self.SIDE_X, 0.80, self.SIDE_X, 0.25, self.COLOR, only_x=self.SIDE_X)
        leds = FAN_LEDS[13] + FAN_LEDS[18] + FAN_LEDS[15]
        near = max(max(frame.buf[l.i]) for l in leds if abs(l.y - 0.80) < 0.05)
        far = max(max(frame.buf[l.i]) for l in leds if abs(l.y - 0.25) < 0.05)
        self.assertGreater(near, 1.5 * far)
        self.assertGreater(far, 0.0)

    def test_it_moves_the_right_way_on_its_column_only(self):
        column = {l.i for ch in (15, 18, 13) for l in FAN_LEDS[ch]}
        prev = None
        for y, frame in self.fall(95, 1.0, seconds=0.5):
            lit = {i for i, c in enumerate(frame.buf) if max(c) > 0.0}
            self.assertTrue(lit <= column)
            weight = sum(max(frame.buf[i]) for i in lit)
            centre = sum(anims.LEDS[i].y * max(frame.buf[i]) for i in lit) / weight
            if prev is not None:
                self.assertGreater(centre, prev - 0.02)
            prev = centre
        self.assertGreater(prev, 0.4)


class RingSpotTests(unittest.TestCase):
    def test_it_blends_toward_the_colour_and_never_past_255(self):
        lights = [(200.0, 10.0, 10.0)] * st100.LED_COUNT
        ring_spot(lights, st100.ANGLE, st100.ANGLE[st100.LEFT], 0.0625, (0.0, 0.0, 255.0))
        self.assertEqual(lights[st100.LEFT], (0.0, 0.0, 255.0))
        near = lights[st100.FRONT_LEFT]
        self.assertTrue(0.0 < near[0] < 200.0 and 10.0 < near[2] < 255.0)
        self.assertEqual(lights[st100.RIGHT], (200.0, 10.0, 10.0))  # the far side
        self.assertEqual(lights[st100.LOGO], (200.0, 10.0, 10.0))   # not on the band
        hot = [(250.0, 250.0, 0.0)] * st100.LED_COUNT
        ring_spot(hot, st100.ANGLE, 0.3, 0.3, (600.0, 150.0, 0.0), weight=5.0)
        for c in hot:
            self.assertLessEqual(max(c), 255.0)
        self.assertAlmostEqual(hot[st100.RIGHT][1] / hot[st100.RIGHT][0], 0.25)   # the hue kept

    def test_it_wraps_round_the_ring(self):
        a = [(0.0, 0.0, 0.0)] * 8
        b = [(0.0, 0.0, 0.0)] * 8
        ring_spot(a, RING_TURNS[0], 0.95, 0.125, (0.0, 200.0, 0.0))
        ring_spot(b, RING_TURNS[0], 0.05, 0.125, (0.0, 200.0, 0.0))
        self.assertAlmostEqual(a[0][1], b[0][1])                    # the top LED, either side
        self.assertEqual(a[4:], [(0.0, 0.0, 0.0)] * 4)              # the other ring untouched

    def test_ring_turns_follow_the_deck(self):
        self.assertEqual(RING_TURNS[0], {0: 0.0, 1: 0.75, 2: 0.5, 3: 0.25})
        self.assertEqual(RING_TURNS[1], {4 + j: a for j, a in enumerate(RING_ANGLE)})


class TriggerTests(unittest.TestCase):
    def test_the_first_call_only_arms_it(self):
        fire = Trigger(0.8, 0.3)
        self.assertFalse(fire(0.9))         # selected mid-peak: no fire
        self.assertFalse(fire(0.95))
        self.assertFalse(fire(0.5))         # between the two: still not armed
        self.assertFalse(fire(0.9))
        self.assertFalse(fire(0.2))         # below lo: armed
        self.assertTrue(fire(0.85))
        self.assertFalse(fire(0.9))         # once per crossing
        self.assertFalse(fire(0.5))
        self.assertFalse(fire(0.85))        # hysteresis: a dip to 0.5 does not re-arm
        self.assertFalse(fire(0.1))
        self.assertTrue(fire(0.81))
        low = Trigger(0.8, 0.3)
        self.assertFalse(low(0.1))          # armed by its first value, never fires on it
        self.assertTrue(low(0.9))

    def test_a_pure_signal_fires_on_its_peaks(self):
        fire, times = Trigger(0.8, 0.3), []
        for k in range(int(60 * 95)):
            t = k / 95
            if fire(anims.Ember.bellows(t)):
                times.append(t)
        self.assertTrue(times)
        for t in times:
            self.assertGreater(anims.Ember.bellows(t), 0.8)


class HashTests(unittest.TestCase):
    def test_hashf_is_the_same_every_run_and_draws_nothing(self):
        state = random.getstate()
        values = [hashf(n, k) for n in range(-50, 500) for k in (0, 1, 7)]
        self.assertEqual(random.getstate(), state)
        self.assertEqual(values, [hashf(n, k) for n in range(-50, 500) for k in (0, 1, 7)])
        self.assertTrue(all(0.0 <= v < 1.0 for v in values))
        self.assertAlmostEqual(sum(values) / len(values), 0.5, delta=0.03)
        self.assertNotEqual(hashf(3), hashf(3, 1))
        self.assertNotEqual(hashf(3), hashf(4))
        self.assertEqual(hashf(3), hashf(3, 0))


class KeyPainterTests(unittest.TestCase):
    @staticmethod
    def busy(n):
        """A want that changes every key, as the deck shows it, every frame."""
        return {k: ((n * 8 + 40 * j) % 256, (n * 12 + 70 * j) % 256, 128.0) for j, k in enumerate(DECK_KEYS)}

    def test_the_first_frame_shows_every_key_at_once(self):
        frame, keys = Frame(), KeyPainter()
        want = {k: (200.0, 50.0 + k, 10.0) for k in DECK_KEYS}
        self.assertEqual(keys.show(frame, want, 1 / 95), len(DECK_KEYS))
        for k in DECK_KEYS:
            self.assertEqual(frame.deck_keys[k], want[k])
        for k in set(range(12)) - set(DECK_KEYS):
            self.assertEqual(frame.deck_keys[k], (0.0, 0.0, 0.0))  # theirs to paint

    def test_two_keys_a_frame_and_per_s_a_second_at_most(self):
        for fps in (95, 36):
            frame, keys = Frame(), KeyPainter()
            prev, changes, per_key = None, [], dict.fromkeys(DECK_KEYS, 0)
            for n in range(int(10 * fps)):
                frame.clear()
                keys.show(frame, self.busy(n), 1 / fps)
                now = {k: deck_rgb(frame.deck_keys[k]) for k in DECK_KEYS}
                if prev is not None:
                    moved = [k for k in DECK_KEYS if now[k] != prev[k]]
                    changes.append(len(moved))
                    for k in moved:
                        per_key[k] += 1
                prev = now
            self.assertLessEqual(max(changes), 2, fps)
            self.assertLessEqual(sum(changes) / 10, keys.per_s, fps)
            self.assertGreater(sum(changes) / 10, 0.9 * keys.per_s, fps)
            self.assertGreater(min(per_key.values()), 0.5 * max(per_key.values()), fps)   # all get turns

    def test_the_largest_change_goes_first_and_the_rest_catch_up(self):
        frame, keys = Frame(), KeyPainter(per_s=100.0, per_frame=1)     # a change a frame at 95
        keys.show(frame, {k: (100.0, 100.0, 100.0) for k in DECK_KEYS}, 1 / 95)
        want = {k: (100.0 + 10 * j, 100.0, 100.0) for j, k in enumerate(DECK_KEYS)}
        self.assertEqual(keys.show(frame, want, 1 / 95), 1)
        self.assertEqual(frame.deck_keys[8], want[8])                 # the biggest step
        self.assertEqual(frame.deck_keys[0], (100.0, 100.0, 100.0))
        self.assertEqual(keys.pending, 4)
        for _ in range(10):
            keys.show(frame, want, 1 / 95)
        self.assertEqual([frame.deck_keys[k] for k in DECK_KEYS], [want[k] for k in DECK_KEYS])
        self.assertEqual(keys.pending, 0)

    def test_a_change_the_deck_cannot_show_costs_nothing(self):
        frame, keys = Frame(), KeyPainter()
        keys.show(frame, {k: (100.0, 100.0, 100.0) for k in DECK_KEYS}, 1 / 95)
        for _ in range(20):
            self.assertEqual(keys.show(frame, {k: (101.5, 102.9, 100.2) for k in DECK_KEYS}, 1 / 95), 0)
        self.assertEqual(frame.deck_keys[0], (100.0, 100.0, 100.0))
        self.assertEqual(deck_rgb((101.5, 102.9, 100.2)), (100, 100, 100))
        self.assertEqual(deck_rgb((300.0, 150.0, -2.0)), (252, 124, 0))   # limited, hue kept

    def test_tokens_save_up_only_a_short_burst(self):
        frame, keys = Frame(), KeyPainter(per_s=60.0, per_frame=2)
        keys.show(frame, self.busy(0), 1 / 95)
        keys.show(frame, self.busy(0), 5.0)              # a long quiet spell
        self.assertEqual(keys.tokens, keys.per_frame + 4)
        moved = sum(keys.show(frame, self.busy(n), 1 / 95) for n in range(1, 20))
        self.assertLessEqual(moved, keys.per_frame + 4 + 60 * 19 / 95 + 1e-9)


class DeskTests(unittest.TestCase):
    def test_travel_is_metres_either_way(self):
        self.assertEqual(set(FAN_MM), set(FANS))
        self.assertAlmostEqual(travel('keys', 1), 0.695, places=3)
        self.assertEqual(travel('keys', 1), travel(1, 'keys'))
        self.assertEqual(travel('stand', 'stand'), 0.0)
        self.assertEqual(travel(1, FAN_MM[1]), 0.0)
        self.assertAlmostEqual(travel((0.0, 0.0, 0.0), (300.0, 400.0, 0.0)), 0.5)
        # from the deck: the mouse and pad beside it, the case rear first, the
        # front column, then the stand out in front of the case
        order = ['mouse', 'pad-right', 1, 16, 'stand']
        self.assertEqual(sorted(order, key=lambda p: travel('keys', p)), order)

    def test_the_desk_matches_the_case_view(self):
        fans = (LEDLAB / 'case-fans.js').read_text(encoding='utf-8')
        for ch, xyz in FAN_MM.items():
            m = re.search(rf"'fan-{ch}': {{position: \[([^\]]+)\]", fans)
            self.assertEqual(tuple(float(v) for v in m.group(1).split(',')), xyz, ch)

        # Where the page stands the things on the desk is a build's own too: its `poses`, each [x, z, turn], which
        # the page's files take from the build (tests/test_case_build.mjs). The sample build's places, which the
        # themes time by, and its poses, which the page draws by, are one desk.
        sample = build.sample()
        places, poses = sample['places'], sample['poses']
        self.assertEqual(PLACES, places)        # in the checks' own PC, which has no build of its own
        x, z, _ = poses['stand']
        self.assertEqual((places['stand'][0], places['stand'][2]), (x, z))
        self.assertEqual(places['stand-logo'][0], x)
        self.assertAlmostEqual(places['stand-logo'][2], z - 53.47, delta=0.5)   # case-stand.js J.inner
        x, z, _ = poses['mouse']
        self.assertEqual((places['mouse'][0], places['mouse'][2]), (x, z))
        px, pz, turn = poses['pad']
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))

        def pad(u, w):                      # case-mousepad.js padToCase
            return round(px + u * c + w * s), round(pz - u * s + w * c)
        self.assertEqual(pad(610 - 31, 305 - 31), (places['pad-right'][0], places['pad-right'][2]))
        self.assertEqual(pad(610 - 75, -305 - 2.5), (places['pad-logo'][0], places['pad-logo'][2]))
        self.assertEqual(pad(-610, 0), (places['pad-edge'][0], places['pad-edge'][2]))

    def test_the_deck_grid_is_the_free_keys_as_the_owner_sees_them(self):
        self.assertEqual(set(DECK_GRID), set(DECK_KEYS))
        for k, (col, row) in DECK_GRID.items():
            self.assertEqual(k, (0 if row == 0 else 6) + col)
        self.assertEqual(deck_neighbours(0), (1, 6))
        self.assertEqual(deck_neighbours(7), (1, 6, 8))
        for k in DECK_KEYS:
            for j in deck_neighbours(k):
                self.assertIn(k, deck_neighbours(j))


if __name__ == '__main__':
    unittest.main()
