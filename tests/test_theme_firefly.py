"""The firefly theme's moments (anims.Firefly): the deck's meadow
keys, the climax's flash trains, shooting stars, clouds that never repeat, a
knob's penlight, the J-stroke and the desk where the case view draws it."""
import cmath
import math
import random
import unittest
from unittest.mock import patch

from ledlab import anims, mm700, st100
from ledlab.anims import DECK_KEYS, Firefly, deck_rgb, travel
from ledlab.controls import Dials
from ledlab.engine import Frame
from ledlab.linkmap import FAN_LEDS, LEDS
from ledlab.nightsword import LOGO, SCROLL

RANDOM = random.Random
TWO_PI = 2 * math.pi
HOOKS = ('mouse', 'stand', 'pad', 'rings', 'deck')


def scene(seed=1):
    """A Firefly with the fans' stream seeded and every private stream too."""
    random.seed(seed)
    seeds = iter(range(100 * seed, 100 * seed + 100))
    with patch.object(anims.random, 'Random', lambda: RANDOM(next(seeds))):
        return Firefly()


def run(seconds, fps=36, hooks=HOOKS, presses=(), seed=1, sc=None):
    """(t, scene, frame) each frame, every hook called as engine.run() calls
    it, the knobs stepped first and on the frame; presses: (s, knob)."""
    sc = sc or scene(seed)
    frame, dials, dt = Frame(), Dials(), 1 / fps
    due = sorted(presses)
    for k in range(int(seconds * fps)):
        t = k * dt
        while due and due[0][0] <= t:
            dials.press(due.pop(0)[1])
        frame.clear()
        knobs = frame.dials = dials.step(dt, (1.0, 0.5))
        sc.render(frame, t, dt)
        for name in hooks:
            if name == 'rings':
                sc.render_rings(frame, t, dt, knobs)
            else:
                getattr(sc, 'render_' + name)(frame, t, dt)
        yield t, sc, frame


def lag(sc, flies):
    """Each fly's phase behind the swarm's, in cycles (-0.5..0.5)."""
    z = sum(cmath.exp(2j * math.pi * f['phase']) for f in sc.flies)
    return [cmath.phase(cmath.exp(2j * math.pi * f['phase']) * abs(z) / z) / TWO_PI for f in flies]


def starts(flash, prev):
    """True when a flash has just begun (its age went up from None or reset)."""
    return flash is not None and flash > 0.0 and (prev is None or prev <= 0.0 or flash < prev)


class IsolationTests(unittest.TestCase):
    def test_the_fans_never_read_the_desk_even_with_the_knobs(self):
        """render() may read the knobs (input), never a desk hook's state: with
        a press in the scattered time and one in the waves, the fans are the
        same with every hook as with none."""
        presses = ((9.0, 0), (33.0, 1))
        alone = [f.buf[:] for _, _, f in run(40, hooks=(), presses=presses)]
        every = [f.buf[:] for _, _, f in run(40, presses=presses)]
        self.assertEqual(alone, every)

    def test_the_deck_never_changes_any_other_light(self):
        def lights(hooks):
            return [(f.buf[:], f.mouse[:], f.stand[:], f.pad[:], f.rings[:])
                    for _, _, f in run(30, hooks=hooks, presses=((9.0, 0),))]
        self.assertEqual(lights(HOOKS[:-1]), lights(HOOKS))

    def test_every_light_stays_in_range_at_either_rate(self):
        for fps in (95, 36):
            for _, _, f in run(60, fps=fps, presses=((9.0, 0), (33.0, 1))):
                for name in ('mouse', 'stand', 'pad', 'rings'):
                    for c in getattr(f, name):
                        self.assertTrue(all(0.0 <= x <= 255.0 for x in c), (fps, name, c))
                self.assertTrue(all(max(c) > 0.0 for c in f.mouse))
                self.assertTrue(all(max(c) > 0.0 and max(c) < 1000.0 for c in f.buf))


class DeckKeyTests(unittest.TestCase):
    def test_six_dark_meadow_keys_with_fireflies_of_their_own(self):
        """Near-black keys whose every lit channel survives the deck's &~3,
        lit chartreuse by the key fireflies now and then; at most 2 keys
        change a frame and 60 a second; only the free keys are painted."""
        for fps in (95, 36):
            prev, changes, levels, peak = None, [], [], 0.0
            for t, sc, f in run(60, fps=fps):
                for k in set(range(12)) - set(DECK_KEYS):
                    self.assertEqual(f.deck_keys[k], (0.0, 0.0, 0.0))
                shown = {k: deck_rgb(f.deck_keys[k]) for k in DECK_KEYS}
                for c in shown.values():
                    self.assertTrue(all(x == 0 or x >= 4 for x in c), c)
                levels.extend(max(c) / 255 for c in shown.values())
                peak = max(peak, max(c[1] for c in shown.values()))
                if prev is not None:
                    changes.append(sum(shown[k] != prev[k] for k in DECK_KEYS))
                prev = shown
            self.assertLessEqual(max(changes), 2, fps)
            self.assertLessEqual(sum(changes) / 60, 60, fps)
            self.assertLess(sum(levels) / len(levels), 0.25, fps)      # the wash was 0.48
            self.assertGreater(peak, 180, fps)                          # a firefly lit one
        for row, (r, g, b) in enumerate(Firefly.KEY_GRASS):
            self.assertTrue(all(x == 0 or x >= 6 for x in (r, g, b)), row)
            for x, sheen in zip((r, g, b), Firefly.KEY_SHEEN):
                self.assertTrue(x > 0 or sheen == 0, row)          # no channel creeps in under 4
        self.assertGreater(Firefly.KEY_GRASS[0][2], Firefly.KEY_GRASS[1][2])    # under the LCD: teal

    def test_key_fireflies_join_the_waves_and_ripple_from_the_case(self):
        lags, waves, prev = [], [], {}
        for t, sc, f in run(80):
            if 30.0 <= t < 50.0:
                lags.extend(abs(x) for x in lag(sc, sc.deck_flies))
            for j, fly in enumerate(sc.deck_flies):
                if 24.0 <= t < 50.0 and starts(fly['flash'], prev.get(j)):
                    if waves and t - waves[-1][-1][0] < 1.0:
                        waves[-1].append((t, fly['key']))
                    else:
                        waves.append([(t, fly['key'])])
                prev[j] = fly['flash']
        self.assertLess(sum(lags) / len(lags), 0.1)
        full = [w for w in waves if len(w) == 3]
        self.assertGreaterEqual(len(full), 4)
        rows = []
        for w in full:
            keys = [k for _, k in w]
            row = 0 if keys[0] < 3 else 1
            self.assertEqual(keys, [c + 6 * row for c in Firefly.KEY_RIPPLE], w)
            gaps = [b[0] - a[0] for a, b in zip(w, w[1:])]
            self.assertGreaterEqual(min(gaps), Firefly.KEY_STAGGER - 1 / 36, w)
            rows.append(row)
        self.assertTrue(any(a != b for a, b in zip(rows, rows[1:])))   # the other row next wave

    def test_no_two_key_flashes_start_together(self):
        """A smooth rise takes most of the painter's writes: a penlight that
        sets all three key fireflies off still lights them in turn."""
        begun, prev = [], {}
        for t, sc, f in run(30, fps=95, presses=((9.0, 0), (9.3, 1), (16.0, 0), (16.4, 1))):
            for j, fly in enumerate(sc.deck_flies):
                if starts(fly['flash'], prev.get(j)):
                    begun.append(t)
                prev[j] = fly['flash']
        gaps = [b - a for a, b in zip(begun, begun[1:])]
        self.assertGreaterEqual(min(gaps), Firefly.KEY_STAGGER - 1.5 / 95)


class ClimaxTests(unittest.TestCase):
    def test_trains_build_in_the_middle_of_the_lock_and_relax(self):
        """Single glows while the swarm converges, then waves of 2 and 3
        unison pulses, then single glows again before it drifts apart; every
        firefly of a wave flashes the same count."""
        waves, last = [], None
        for t, sc, f in run(80):
            if sc.wave_t != last:
                last = sc.wave_t
                waves.append((t, sc.wave_n, sc.sync))
            for j, fly in enumerate(sc.flies):
                if fly['flash'] is not None and t - sc.wave_t < 0.5 and fly['flash'] < t - sc.wave_t + 1e-9:
                    self.assertEqual(sc.fly_n[j], sc.wave_n, (t, j))
        counts = [n for _, n, _ in waves]
        self.assertEqual(max(counts), Firefly.TRAIN_MAX)
        trains = [t for t, n, _ in waves if n > 1]
        self.assertGreater(min(trains), 26.0)                   # after the lock formed (~22 s)
        self.assertLess(max(trains), 50.0)                      # before it relaxes (~54 s)
        self.assertGreaterEqual(len(trains), 3)                 # about 12 s of trains
        busy = [n for t, n, _ in waves if min(trains) <= t <= max(trains)]
        self.assertEqual(busy[0], 2)                            # it builds
        self.assertEqual(busy[-1], 2)                           # and relaxes
        for t, n, sync in waves:
            if n > 1:
                self.assertGreater(sync, Firefly.TRAIN_SYNC[0])

    def test_every_train_of_a_wave_blinks_on_its_beat(self):
        """A firefly that joins a wave late waits dark for the wave's next
        beat, so all the lit ones blink together; the desk's too."""
        checked = 0
        for t, sc, f in run(50, fps=95):
            if sc.wave_n < 2:
                continue
            flies = [(n, fl) for n, fl in zip(sc.fly_n, sc.flies)]
            flies += [(fl['n'], fl) for fl in [sc.mouse_fly] + sc.stand_flies + sc.ring_flies]
            for n, fl in flies:
                a = fl['flash']
                if n > 1 and a is not None and a > 0.0:
                    # its age counts its first frame
                    beats = (t + 1 / 95 - a - sc.wave_t) / Firefly.TRAIN_GAP
                    self.assertAlmostEqual(beats, round(beats), delta=1e-6)
                    checked += 1
        self.assertGreater(checked, 1000)

    def test_a_train_is_crisp_pulses_that_start_and_end_dark(self):
        self.assertGreaterEqual(Firefly.TRAIN_RISE, 0.06)
        for n in (2, 3):
            length = Firefly.train_len(n)
            dt = 1e-3
            env = [Firefly.train(k * dt, n) for k in range(int(length / dt) + 2)]
            self.assertEqual(env[0], 0.0)
            self.assertEqual(env[-1], 0.0)
            peaks = [k for k in range(1, len(env) - 1)
                     if env[k] > 0.9 and env[k] >= env[k - 1] and env[k] > env[k + 1]]
            self.assertEqual(len(peaks), n)
            for a, b in zip(peaks, peaks[1:]):
                self.assertAlmostEqual((b - a) * dt, Firefly.TRAIN_GAP, delta=0.01)
                self.assertEqual(min(env[a:b]), 0.0)            # dark between pulses
            up = next(k for k in range(len(env)) if env[k] >= 0.9)
            self.assertGreaterEqual(up * dt, 0.05)              # no pop on: >= 30 ms to rise
        self.assertEqual(Firefly.train(0.3, 1), Firefly.glow(0.5))

    def test_mashing_the_knobs_never_cuts_a_flash_short(self):
        """Five presses in 0.6 s bring flashes due while others still show;
        each waits for the one showing to end, on the case and the desk."""
        presses = ((9.0, 0), (9.15, 0), (9.3, 1), (9.45, 0), (9.6, 1),
                   (36.0, 0), (36.15, 1), (36.3, 0), (36.45, 1), (36.6, 0))
        prev, cut = {}, []
        for t, sc, f in run(40, fps=95, presses=presses):
            flies = sc.flies + [sc.mouse_fly] + sc.stand_flies + sc.deck_flies
            for j, fly in enumerate(flies):
                a, b = prev.get(j), fly['flash']
                if a is not None and a > 0.05 and b is not None and b < a:
                    cut.append((round(t, 3), j))
                prev[j] = b
        self.assertEqual(cut, [])

    def test_the_desk_follows_the_trains(self):
        seen = {'mouse': 0, 'stand': 0, 'rings': 0, 'keys': 0}
        for t, sc, f in run(50):
            if sc.mouse_fly['flash'] is not None and sc.mouse_fly['n'] > 1:
                seen['mouse'] += 1
            seen['stand'] += sum(fl['flash'] is not None and fl['n'] > 1 for fl in sc.stand_flies)
            seen['rings'] += sum(fl['flash'] is not None and fl['n'] > 1 for fl in sc.ring_flies)
            seen['keys'] += sum(fl['flash'] is not None and fl['blink'] for fl in sc.deck_flies)
        self.assertTrue(all(seen.values()), seen)


class ShootingStarTests(unittest.TestCase):
    def test_rare_never_on_a_beat_never_white_and_echoed_on_the_desk(self):
        stars, wheel, ring, prev_meteor = [], [], [], None
        sky = Firefly.MOUSE_SKY
        for t, sc, f in run(200, presses=()):
            m = sc.last_meteor
            if m is not prev_meteor:
                prev_meteor = m
                stars.append(m[0])
            if sc.meteor is not None:
                fans = sc.meteor[1]
                busy = {fl['fan'] for fl in sc.flies if fl['flash'] is not None}
                busy |= {fl['from'][0] for fl in sc.flies if fl['flash'] is not None and fl['from']}
                for ch in fans:
                    if ch in busy:
                        continue
                    for led in FAN_LEDS[ch]:
                        r, g, b = f.buf[led.i]
                        self.assertGreaterEqual(b, g)           # blue-white, not white
                        self.assertLess(min(r, g, b), 0.7 * max(r, g, b), (t, ch))
            if m is not None:
                due = sc._meteor_echo('mouse')
                if due <= t < due + Firefly.WHEEL_FLARE[1]:
                    wheel.append(f.mouse[SCROLL][2] - sky[2])
                due = sc._meteor_echo('rings')
                if due <= t < due + Firefly.RING_LAP[0]:
                    ring.append(max(c[2] for c in f.rings))
        self.assertGreaterEqual(len(stars), 4)
        self.assertGreaterEqual(stars[0], Firefly.METEOR_FIRST[0])
        gaps = [b - a for a, b in zip(stars, stars[1:])]
        self.assertGreaterEqual(min(gaps), Firefly.METEOR_GAP[0])
        self.assertLessEqual(max(gaps), Firefly.METEOR_GAP[1] + 10.0)   # + its waits for waves
        self.assertGreater(max(gaps) - min(gaps), 3.0)                  # no beat
        self.assertGreater(max(wheel), 60.0)                             # the wheel's star flares
        self.assertGreater(max(ring), 60.0)                              # a spot laps the rings

    def test_it_crosses_the_top_fans_and_fades_in_and_out(self):
        sc = scene()
        frame = Frame()
        sc.t0 = 0.0
        sc.next_meteor = 1.0
        sc.meteor_rng = RANDOM(1)        # its first draw: front to rear
        dt, lit = 1 / 95, []
        for k in range(int(2.0 / dt)):
            t = k * dt
            frame.clear()
            frame.buf[:] = sc.night
            sc._meteors(frame, t, dt)
            lit.append({ch: sum(max(frame.buf[l.i]) - max(sc.night[l.i]) for l in FAN_LEDS[ch])
                        for ch in Firefly.METEOR_FANS})
        on = [k for k, x in enumerate(lit) if any(v > 1.0 for v in x.values())]
        first, last = on[0], on[-1]
        self.assertLess(sum(lit[first].values()), 0.1 * max(sum(x.values()) for x in lit))    # it fades in
        self.assertLess(sum(lit[last].values()), 0.1 * max(sum(x.values()) for x in lit))     # and out
        brightest = [max(x, key=x.get) for x in lit[first:last + 1] if max(x.values()) > 50.0]
        order = [ch for i, ch in enumerate(brightest) if i == 0 or ch != brightest[i - 1]]
        fans = sc.last_meteor[1]
        self.assertEqual(order, [ch for ch in fans if ch in order])
        self.assertGreaterEqual(len(order), 2)
        self.assertAlmostEqual((last - first) * dt, 0.66, delta=0.1)


    def test_a_firefly_flashing_on_its_way_outshines_it(self):
        """Where a firefly is flashing the meteor gives way to it (the two
        lights mixed read as white)."""
        def light_on_15(fly_lit):
            sc = scene()
            sc.t0, sc.next_meteor, sc.meteor_rng = 0.0, 1.0, RANDOM(1)     # front to rear
            if fly_lit:
                fly = sc.flies[0]
                fly['fan'], fly['from'], fly['flash'] = 15, None, 0.18 * Firefly.FLASH_T   # its peak
                sc.fly_n[0] = 1
            frame, dt, most = Frame(), 1 / 95, 0.0
            for k in range(int(2.0 / dt)):
                frame.buf[:] = sc.night
                sc._meteors(frame, k * dt, dt)
                most = max(most, sum(max(frame.buf[l.i]) - max(sc.night[l.i]) for l in FAN_LEDS[15]))
            return most
        self.assertGreater(light_on_15(False), 50.0)
        self.assertLess(light_on_15(True), 1.0)


class CloudTests(unittest.TestCase):
    def test_clouds_and_veils_never_repeat(self):
        clouds = []
        for seed in (1, 2, 3):
            last = None
            for t, sc, f in run(300, hooks=(), seed=seed):
                if sc.cloud_ev is not last:
                    last = sc.cloud_ev
                    if last is not None:
                        clouds.append(last)
        kinds = {'veil' if depth < 0.4 else 'cloud' for _, _, depth, _, _ in clouds}
        self.assertEqual(kinds, {'veil', 'cloud'})
        self.assertEqual(len({round(dur, 6) for _, dur, _, _, _ in clouds}), len(clouds))
        self.assertIn(-1, {way for *_, way in clouds})
        self.assertIn(1, {way for *_, way in clouds})

    def test_the_moon_is_crossed_at_least_as_much_as_by_the_old_cloud(self):
        """The old cloud crossed the moon 7 s of every 29; now a cloud or a
        veil is over it more of the time, and it is never clear for longer
        than the longest gap. A veil fills a gap (a short one either side of
        it, never two veils running), so it never makes a long still spell."""
        veils = 0
        for seed in (1, 2, 3):
            covered, clear, longest, frames, events, last = 0, 0.0, 0.0, 0, [], None
            for t, sc, f in run(300, hooks=(), seed=seed):
                frames += 1
                if sc.cloud(t) < 1.0:
                    covered += 1
                    clear = 0.0
                else:
                    clear += 1 / 36
                    if t > Firefly.CLOUD_FIRST[1]:
                        longest = max(longest, clear)
                if sc.cloud_ev is not last:
                    last = sc.cloud_ev
                    if last is not None:
                        events.append((last[0], last[0] + last[1], last[2] < 0.4))
            self.assertGreater(covered / frames, 7.0 / 29.0, seed)
            self.assertLessEqual(longest, Firefly.CLOUD_GAP[1] + 0.1, seed)
            veils += sum(veil for *_, veil in events)
            for (s0, e0, v0), (s1, e1, v1) in zip(events, events[1:]):
                self.assertFalse(v0 and v1, seed)
                lo, hi = Firefly.CLOUD_VEIL_GAP if v0 or v1 else Firefly.CLOUD_GAP
                self.assertTrue(lo - 0.05 <= s1 - e0 <= hi + 0.05, (seed, s1 - e0, v0, v1))
        self.assertGreaterEqual(veils, 2)

    def test_every_moon_sees_the_same_cloud_at_the_same_moment(self):
        moon = [l.i for l in FAN_LEDS[1] if not l.outer]
        darkest = None
        for t, sc, f in run(100, hooks=('mouse', 'stand', 'pad')):
            m = sum(max(f.buf[i]) for i in moon) / len(moon)
            if darkest is None or m < darkest[0]:
                darkest = (m, max(f.mouse[LOGO]), max(f.stand[st100.LOGO]), sc.cloud(t))
        clear = max(anims.MOON)
        m, mouse, stand, c = darkest
        self.assertLess(c, 1.0)
        self.assertLess(m, 0.75 * clear)
        self.assertLess(mouse, 0.85 * clear)
        self.assertLess(stand, 0.85 * clear)

    def test_nothing_steps_where_a_cloud_starts_or_ends(self):
        """The moon, both logos and the shadows on the stand and the pad fade
        in and out with the cloud (the old cloud stepped the moon by 28/255
        and the stand's band by about a quarter where it began)."""
        for ev in ((1.0, 5.0, 0.8, 0.05, 1), (1.0, 10.0, 0.35, 0.09, -1)):
            sc = scene()
            prev, worst = None, 0.0
            for k in range(int(12.0 * 95)):
                t = k / 95
                if sc.t0 is None:
                    sc.t0 = 0.0
                sc.next_cloud, sc.cloud_ev = 1e9, (ev if t < ev[0] + ev[1] else None)
                frame = Frame()
                frame.buf[:] = sc.night
                sc._moon(frame.buf, t)
                sc.render_mouse(frame, t, 1 / 95)
                sc.render_stand(frame, t, 1 / 95)
                sc.render_pad(frame, t, 1 / 95)
                now = [frame.buf[l.i] for l in FAN_LEDS[1]] + [frame.mouse[LOGO], frame.stand[st100.LOGO]]
                now += [frame.stand[led] for led in st100.BAND]
                now += [frame.pad[mm700.EDGE], frame.pad[mm700.RIGHT]]
                if prev is not None and min(abs(t - ev[0]), abs(t - ev[0] - ev[1])) < 0.05:
                    worst = max(worst, max(max(abs(a - b) for a, b in zip(x, y)) for x, y in zip(now, prev)))
                prev = now
            self.assertLess(worst, 6.0, ev)


class PenlightTests(unittest.TestCase):
    def flashes(self, presses, seconds=12.0):
        """(t, firefly, its fan before the flash) of every case flash."""
        out, prev, fans = [], {}, {}
        for t, sc, f in run(seconds, fps=95, hooks=(), presses=presses):
            for j, fly in enumerate(sc.flies):
                if starts(fly['flash'], prev.get(j)):
                    out.append((round(t, 4), j, fans[j]))
                prev[j], fans[j] = fly['flash'], fly['fan']
        return out, sc

    def test_a_press_is_answered_nearest_first(self):
        """The fireflies the call pushes over the edge flash as it reaches
        them, 0.8-1.1 s after the press, the nearest first; a few, not all."""
        quiet, _ = self.flashes(())
        called, sc = self.flashes(((9.0, 0),))
        self.assertEqual([x for x in called if x[0] < 9.0], [x for x in quiet if x[0] < 9.0])
        answers = [(t, ch) for t, j, ch in called
                   if abs(t - 9.0 - sc._call(ch)[0]) < 2.5 / 95 and (t, j, ch) not in quiet]
        self.assertGreaterEqual(len(answers), 2)
        for t, ch in answers:
            self.assertGreater(t, 9.75)
            self.assertLess(t, 10.2)
        dist = [travel('rings', ch) for _, ch in sorted(answers)]
        self.assertEqual(dist, sorted(dist))                            # nearest first
        self.assertLess(len(answers), Firefly.COUNT / 2)                # a few, not all

    def test_in_the_waves_a_press_brings_the_next_wave_early(self):
        """Pressed just after a wave has rolled past, the next one comes well
        before its time (0.7-1.0 s early over seeds 1-6)."""
        def next_wave(presses, after):
            for t, sc, f in run(45, fps=95, hooks=(), presses=presses):
                if sc.wave_t > after:
                    return sc.wave_t
        flashes, _ = self.flashes((), seconds=40.0)
        wave = next_wave((), 32.0)                      # in the waves
        last = max(t for t, _, _ in flashes if wave <= t < wave + Firefly.WAVE_S)
        press = last + 0.1
        self.assertLess(next_wave(((press, 0),), press), next_wave((), press) - 0.5)

    def test_the_call_fades_with_distance(self):
        sc = scene()
        near, far = sc._call(6), sc._call(14)
        self.assertLess(near[0], far[0])
        self.assertAlmostEqual(near[1], Firefly.CALL_ADVANCE, delta=0.01)
        self.assertLess(far[1], 0.5 * near[1])


class FlightTests(unittest.TestCase):
    def test_a_flash_draws_a_j(self):
        fly = {'x': 0.5, 'y': 0.5, 'veer': 0.0, 'from': None}
        ys = [scene()._stroke(fly, p * Firefly.FLASH_T, 1)[1] - 0.5 for p in (0.0, 0.15, 0.3, 0.6, 0.9)]
        self.assertEqual(ys[0], 0.0)
        self.assertGreater(ys[1], 0.01)                         # down first (y grows downward)
        self.assertLess(ys[3], -0.02)                           # then up
        self.assertLess(ys[4], -0.05)                           # about a LED by the end
        led = 2 * math.pi * 0.11 / 12                           # outer LED spacing, case units
        self.assertGreater(-ys[4], 0.6 * led)

    def test_a_wanderer_glides_off_toward_its_new_fan(self):
        sc = scene()
        fly = {'x': 0.6, 'y': 0.9, 'veer': 0.0, 'from': (6, 0.7, 0.96)}
        x0, _ = sc._stroke(fly, 0.0, 1)
        x1, _ = sc._stroke(fly, 0.95 * Firefly.FLASH_T, 1)
        self.assertAlmostEqual(x0, 0.7)
        self.assertAlmostEqual(x1, 0.6, delta=0.01)

    def test_no_fan_ever_holds_more_than_crowd(self):
        for seed in range(1, 6):
            most = 0
            for t, sc, f in run(240, hooks=(), seed=seed):
                if int(t * 36) % 9 == 0:
                    counts = {}
                    for fly in sc.flies:
                        counts[fly['fan']] = counts.get(fly['fan'], 0) + 1
                    most = max(most, max(counts.values()))
            self.assertLessEqual(most, Firefly.CROWD, seed)

    def test_no_fan_starts_crowded(self):
        for seed in range(40):
            sc = scene(seed)
            counts = {}
            for fly in sc.flies:
                counts[fly['fan']] = counts.get(fly['fan'], 0) + 1
                self.assertIn(fly['fan'], Firefly.HOMES)
                self.assertIn((fly['x'], fly['y']), {(l.x, l.y) for l in FAN_LEDS[fly['fan']]})
            self.assertLessEqual(max(counts.values()), Firefly.CROWD, seed)


class StarTests(unittest.TestCase):
    def test_stars_twinkle_gently_and_never_outshine_the_old_ones(self):
        self.assertLessEqual(Firefly.TWINKLE, 0.25)
        sc = scene()
        i, rate, ph = sc.stars[0]
        t = (math.pi / 2 - ph) / rate                           # its peak
        while t < 0:
            t += TWO_PI / rate
        ratios = []
        for k in range(200):
            tt = t + (k - 100) * 0.004
            buf = [(0.0, 0.0, 0.0)] * len(sc.night)
            sc._stars(buf, tt)
            s = math.sin(rate * tt + ph)
            plain = ((s - 0.96) / 0.04) ** 2 * 0.55 * anims.STAR[2] if s > 0.96 else 0.0
            if plain > 1.0:
                ratios.append(buf[i][2] / plain)
        self.assertGreater(len(ratios), 50)
        self.assertGreaterEqual(min(ratios), 1.0 - 2 * Firefly.TWINKLE - 1e-9)
        self.assertLessEqual(max(ratios), 1.0 + 1e-9)
        self.assertGreater(max(ratios) - min(ratios), 0.1)              # it does twinkle

    def test_twinkle_off_brings_back_the_old_sky_in_one_line(self):
        """TWINKLE = 0: the stars swell smoothly and the wheel's star glints
        every 14.3 s, as before."""
        with patch.object(Firefly, 'TWINKLE', 0.0):
            sc = scene()
            for k in range(0, 36 * 60, 7):
                t = k / 36
                buf = list(sc.night)
                sc._stars(buf, t)
                for i, rate, ph in sc.stars:
                    s = math.sin(rate * t + ph)
                    w = ((s - 0.96) / 0.04) ** 2 * 0.55 if s > 0.96 else 0.0
                    want = tuple(a + b * w for a, b in zip(sc.night[i], anims.STAR))
                    self.assertEqual(buf[i], want if w else sc.night[i])
                s = math.sin(TWO_PI * 0.07 * t + 1.0)
                old = anims.toward(Firefly.MOUSE_SKY, anims.STAR, ((s - 0.96) / 0.04) ** 2 * 0.55) \
                    if s > 0.96 else Firefly.MOUSE_SKY
                self.assertEqual(sc._wheel_star(t), old)

    def test_the_wheel_star_glints_at_irregular_times(self):
        glints, on = [], False
        for t, sc, f in run(240, hooks=('mouse',)):
            lit = f.mouse[SCROLL][2] > Firefly.MOUSE_SKY[2] + 8.0 and sc.wheel is not None
            if lit and not on:
                glints.append(t)
            on = lit
        gaps = [b - a for a, b in zip(glints, glints[1:])]
        self.assertGreaterEqual(len(glints), 8)
        self.assertGreater(max(gaps) - min(gaps), 5.0)


class DeskPlaceTests(unittest.TestCase):
    def test_the_stand_is_reached_first_and_the_pads_rim_last(self):
        def mean(place):
            return sum(travel(ch, place) for ch in Firefly.HOMES) / len(Firefly.HOMES)
        order = ['stand', 'pad-right', 'mouse', 'keys', 'rings', 'pad-logo']
        self.assertEqual(sorted(order, key=mean), order)

    def test_desk_fireflies_answer_the_waves_in_that_order(self):
        """In the waves the stand flashes first after the case, then the mouse;
        the pad's corner glows before its rim."""
        first, prev = None, {}
        after, peaks = {'stand': [], 'mouse': [], 'rings': []}, {'right': [], 'edge': []}
        series = []
        for t, sc, f in run(56, fps=95):
            if not 26.0 <= t < 54.0:
                continue
            case = [fl for fl in sc.flies if starts(fl['flash'], prev.get(id(fl)))]
            if case and (first is None or t - first > 2.0):
                if series:
                    for name, i in (('right', mm700.RIGHT), ('edge', mm700.EDGE)):
                        peaks[name].append(max(series, key=lambda s: s[1][i])[0] - first)
                first, series = t, []
            groups = (('stand', sc.stand_flies), ('mouse', [sc.mouse_fly]), ('rings', sc.ring_flies))
            for name, flies in groups:
                for fl in flies:
                    if starts(fl['flash'], prev.get(id(fl))) and first is not None and t - first < 2.0:
                        after[name].append(t - first)
            for fl in sc.flies + [fl for _, flies in groups for fl in flies]:
                prev[id(fl)] = fl['flash']
            if first is not None:
                series.append((t, [c[1] for c in f.pad]))
        mean = {k: sum(v) / len(v) for k, v in after.items()}
        self.assertLess(mean['stand'], mean['mouse'])
        self.assertLess(mean['mouse'], 1.2)
        self.assertGreater(min(mean.values()), 0.0)                      # all after the case
        self.assertLess(sum(peaks['right']) / len(peaks['right']), sum(peaks['edge']) / len(peaks['edge']))

    def test_the_pads_logo_still_glows_full_at_the_waves(self):
        """A train gives the pad as much light as a soft glow, and the logo
        reaches the full firefly colour at most locked waves."""
        sc = scene()
        dose = [sum(sc.train(k * 1e-3, n) * sc.pad_share[n] for k in range(1000)) for n in (1, 2, 3)]
        for x in dose[1:]:
            self.assertAlmostEqual(x / dose[0], 1.0, delta=1e-6)
        waves, prev, first = [], {}, None
        for t, sc, f in run(56, hooks=('mouse', 'pad')):
            if not 26.0 <= t < 54.0:
                continue
            if any(starts(fl['flash'], prev.get(j)) for j, fl in enumerate(sc.flies)):
                if first is None or t - first > 2.0:
                    first = t
                    waves.append(0.0)
            for j, fl in enumerate(sc.flies):
                prev[j] = fl['flash']
            if waves:
                waves[-1] = max(waves[-1], f.pad[mm700.LOGO][1])
        self.assertGreaterEqual(len(waves), 5)
        self.assertGreater(sum(g > 0.98 * anims.FLY[1] for g in waves), len(waves) / 2, waves)

    def test_mouse_ring_and_stand_fireflies_join_the_waves_at_95(self):
        lags = {'mouse': [], 'rings': [], 'stand': []}
        for t, sc, f in run(50, fps=95):
            if 30.0 <= t < 50.0:
                lags['mouse'].extend(lag(sc, [sc.mouse_fly]))
                lags['rings'].extend(lag(sc, sc.ring_flies))
                lags['stand'].extend(lag(sc, sc.stand_flies))
        for name, v in lags.items():
            self.assertLess(sum(map(abs, v)) / len(v), 0.1, name)


class RateTests(unittest.TestCase):
    def test_36_and_95_fps_look_alike(self):
        def means(fps):
            fans = pad = keys = n = 0.0
            for t, sc, f in run(60, fps=fps):
                fans += sum(map(max, f.buf)) / len(f.buf)
                pad += sum(map(max, f.pad)) / 3
                keys += sum(max(f.deck_keys[k]) for k in DECK_KEYS) / 6
                n += 1
            return fans / n, pad / n, keys / n
        for a, b in zip(means(36), means(95)):
            self.assertAlmostEqual(a / b, 1.0, delta=0.05)


if __name__ == '__main__':
    unittest.main()
