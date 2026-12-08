"""The firefly theme (firefly2.Firefly2, anims.Firefly reworked):
the swarm is anims.Firefly's to the frame; what is new is the moon's light on
every fan, the standing stars, the mist, a gust's crest and trough, the light
a flash leaves on the leaves and on the fans next door, the far fireflies and
the one that drifts by."""
import cmath
import math
import random
import unittest
from unittest.mock import patch

from ledlab import anims, firefly2, st100
from ledlab.anims import DECK_KEYS, FLY, Firefly
from ledlab.controls import Dials
from ledlab.engine import Frame, pack_colors
from ledlab.firefly2 import AFTER, DESK_MOON, LEAVES, MOON_DISC, STARFIELD, STARS, Firefly2
from ledlab.linkmap import FAN_INNER, FAN_LEDS, FAN_OUTER, FANS, LEDS, STRAND_LEN
from ledlab.nightsword import LOGO, REAR

RANDOM = random.Random
TWO_PI = 2 * math.pi
HOOKS = ('mouse', 'stand', 'pad', 'rings', 'deck')
SKY, TREES, MEADOW = firefly2.SKY_FANS, firefly2.TREE_FANS, firefly2.MEADOW_FANS
STILL = staticmethod(lambda t: 0.0)             # no wind
GALE = staticmethod(lambda t: 1.0)              # a full gust, held
DENSE = (1.0, 6.0, 0.8, 0.05, 1)                # a dense cloud from t = 1 for 6 s, drifting the usual way


def scene(seed=1, kind=Firefly2):
    """A scene with the fans' stream seeded and every private stream too (the
    ones anims.Firefly makes get the same seeds in either kind)."""
    random.seed(seed)
    seeds = iter(range(100 * seed, 100 * seed + 100))
    with patch.object(anims.random, 'Random', lambda: RANDOM(next(seeds))):
        return kind()


def run(seconds, fps=36, hooks=HOOKS, presses=(), seed=1, sc=None, kind=Firefly2):
    """(t, scene, frame) each frame, every hook called as engine.run() calls
    it, the knobs stepped first and on the frame; presses: (s, knob)."""
    sc = sc or scene(seed, kind)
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


def night(sc, t=0.0, cloud=None, stars=True):
    """The night alone at t: no swarm, the moon clear or under `cloud`."""
    sc.t0 = 0.0
    sc.next_cloud, sc.cloud_ev = 1e9, cloud
    buf = [(0.0, 0.0, 0.0)] * STRAND_LEN
    sc._night(buf, t)
    if stars:
        sc._standing_stars(buf, t)
    sc._moon(buf, t)
    return buf


def facing(ch, toward_moon=True):
    """The outer LED of fan ch that faces the moon most squarely (or least)."""
    mx, my = FANS[1][2], FANS[1][3]
    lean = math.atan2(mx - FANS[ch][2], FANS[ch][3] - my)
    pick = max if toward_moon else min
    return pick(FAN_OUTER[ch], key=lambda led: math.cos(led.angle - lean))


def lone_flash(sc, ch, led, pulses=1):
    """Every firefly dark but number 0, about to flash on `led` of fan ch."""
    for fly in sc.flies:
        fly['flash'] = None
    fly = sc.flies[0]
    fly.update(fan=ch, x=led.x, y=led.y, veer=0.0, leds=FAN_LEDS[ch], flash=0.0)
    fly['from'] = None
    fly['wide'] = sc._wide(fly)
    sc.fly_n[0] = pulses
    return fly


def lag(sc, flies):
    """Each fly's phase behind the swarm's, in cycles (-0.5..0.5)."""
    z = sum(cmath.exp(2j * math.pi * f['phase']) for f in sc.flies)
    return [cmath.phase(cmath.exp(2j * math.pi * f['phase']) * abs(z) / z) / TWO_PI for f in flies]


class SwarmTests(unittest.TestCase):
    def test_the_swarm_the_clouds_and_the_shooting_stars_are_anims_fireflys(self):
        """Same seeds, same knobs: every flash at the same moment on the same
        fan with the same pulses, every cloud and shooting star the same. The
        far fireflies and the drifter draw from streams of their own, made
        after anims.Firefly's, and never nudge the swarm."""
        def story(kind):                # one scene at a time: they share the fans' random stream
            return [(t, list(sc.flashes), [(f['fan'], f['x'], f['y'], f['phase'], f['flash']) for f in sc.flies],
                     sc.cloud_ev, sc.last_meteor, sc.wave_n)
                    for t, sc, _ in run(60, hooks=(), presses=((9.0, 0), (33.0, 1)), kind=kind)]
        old, new = story(Firefly), story(Firefly2)
        self.assertEqual(len(old), len(new))
        for a, b in zip(old, new):
            self.assertEqual(a, b, a[0])
        self.assertGreater(sum(len(flashes) for _, flashes, *_ in new), 1000)
        self.assertGreater(len({cloud for *_, cloud, _, _ in new}), 2)

    def test_the_desk_hears_the_swarm_as_before(self):
        """The mouse's, the stand's, the rings' and the keys' fireflies flash
        at the same moments as under anims.Firefly."""
        def story(kind):
            return [[(f['phase'], f['flash']) for f in [sc.mouse_fly] + sc.stand_flies + sc.ring_flies + sc.deck_flies]
                    for t, sc, _ in run(50, presses=((9.0, 0),), kind=kind)]
        self.assertEqual(story(Firefly), story(Firefly2))

    def test_mashing_the_knobs_never_cuts_a_flash_short(self):
        presses = ((9.0, 0), (9.15, 0), (9.3, 1), (9.45, 0), (9.6, 1),
                   (36.0, 0), (36.15, 1), (36.3, 0), (36.45, 1), (36.6, 0))
        prev, cut = {}, []
        for t, sc, f in run(40, fps=95, presses=presses):
            flies = sc.flies + sc.far + [sc.mouse_fly] + sc.stand_flies + sc.deck_flies
            for j, fly in enumerate(flies):
                a, b = prev.get(j), fly['flash']
                if a is not None and a > 0.05 and b is not None and b < a:
                    cut.append((round(t, 3), j))
                prev[j] = b
        self.assertEqual(cut, [])


class IsolationTests(unittest.TestCase):
    def test_the_fans_never_read_the_desk_even_with_the_knobs(self):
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
        """The desk never past 255; the fans a little past it at most (the
        engine scales those down hue-true), and no LED ever dark."""
        for fps in (95, 36):
            for _, _, f in run(80, fps=fps, presses=((9.0, 0), (33.0, 1))):
                for name in ('mouse', 'stand', 'pad', 'rings'):
                    for c in getattr(f, name):
                        self.assertTrue(all(0.0 <= x <= 255.0 for x in c), (fps, name, c))
                self.assertTrue(all(max(c) > 0.0 for c in f.mouse))
                self.assertTrue(all(min(c) >= 0.0 and 0.0 < max(c) < 400.0 for c in f.buf))


class MoonTests(unittest.TestCase):
    def test_the_moon_is_the_brightest_light_and_never_white(self):
        buf = night(scene())
        disc = [buf[led.i] for led in FAN_INNER[1]]
        corona = [buf[led.i] for led in FAN_OUTER[1]]
        self.assertGreater(max(map(max, disc)), 240.0)
        self.assertGreater(max(MOON_DISC), 1.5 * max(anims.MOON))         # anims.Firefly's: 158
        for r, g, b in disc + corona:
            self.assertTrue(b > g > r)
            self.assertLess(r, 0.6 * b)                                   # periwinkle, not white
        self.assertGreater(min(map(max, disc)), 0.4 * 248)                # a disc all round,
        self.assertLess(min(map(max, disc)), 0.6 * max(map(max, disc)))   # its far limb in shadow
        self.assertLess(max(c[0] for c in corona), min(c[0] for c in disc))    # the haze is bluer than the disc
        sky = [max(buf[led.i]) for ch in SKY for led in FAN_INNER[ch]]
        self.assertLess(max(sky), min(map(max, corona)))                  # and brighter than the sky
        sc = scene()
        drift = [max(night(sc, t)[led.i]) for t in range(0, 120, 7) for led in FAN_OUTER[1]]
        self.assertGreater(min(drift), max(sky))                          # wherever its lobes have drifted to,
        self.assertLessEqual(max(drift), 255.0)                           # and never past what a LED shows
        self.assertGreater(max(drift) - min(drift), 40.0)

    def test_its_light_lands_on_every_fan_from_where_it_hangs(self):
        """With no wind, each crown and each patch of grass is lit on the
        side that faces the moon and darker on the other; the sky is lighter
        toward the moon, and lighter on the fan beside it."""
        with patch.object(Firefly2, 'gust', STILL):
            buf = night(scene(), stars=False)
        for ch in TREES + MEADOW:
            lit, dark = buf[facing(ch).i], buf[facing(ch, False).i]
            self.assertGreater(sum(lit), (1.8 if ch in TREES else 1.4) * sum(dark), ch)
            self.assertGreater(lit[2], 1.4 * dark[2], ch)                 # cool light: its blue goes up too
        for ch in SKY:
            self.assertGreater(buf[facing(ch).i][2], buf[facing(ch, False).i][2] + 15.0, ch)
        mean = {ch: sum(buf[led.i][2] for led in FAN_INNER[ch]) / len(FAN_INNER[ch]) for ch in SKY}
        self.assertGreater(mean[15], mean[14] + 20.0)
        for ch in SKY:                                                    # a deep blue, never grey
            for led in FAN_INNER[ch]:
                r, g, b = buf[led.i]
                self.assertTrue(b > 2.5 * g > 2.5 * r, (ch, buf[led.i]))

    def test_the_night_is_brighter_than_anims_fireflys_and_still_night(self):
        """About a third more light on the fans, most of it in the sky; the
        trees stay the darkest band and every colour stays deep."""
        def levels(kind):
            total, n = dict.fromkeys(FANS, 0.0), 0
            for t, sc, f in run(60, hooks=(), kind=kind):
                for ch in FANS:
                    total[ch] += sum(max(f.buf[led.i]) for led in FAN_LEDS[ch]) / len(FAN_LEDS[ch])
                n += 1
            return {ch: x / n for ch, x in total.items()}
        old, new = levels(Firefly), levels(Firefly2)

        def mean(levels_, fans):
            return sum(levels_[ch] * len(FAN_LEDS[ch]) for ch in fans) / sum(len(FAN_LEDS[ch]) for ch in fans)
        ratio = mean(new, FANS) / mean(old, FANS)
        self.assertTrue(1.25 < ratio < 1.6, ratio)
        self.assertLess(mean(new, TREES), 0.8 * mean(new, MEADOW))
        self.assertLess(mean(new, MEADOW), mean(new, SKY))
        self.assertLess(mean(new, MEADOW), 1.5 * mean(old, MEADOW))       # the meadow stays dark for the flashes
        sat = []
        for t, sc, f in run(20, hooks=()):
            sat.extend((max(c) - min(c)) / max(c) for c in f.buf)
        self.assertGreater(sum(sat) / len(sat), 0.8)

    def test_a_cloud_takes_the_moonlight_off_the_whole_case_and_gives_it_back(self):
        with patch.object(Firefly2, 'gust', STILL):
            sc = scene()
            clear, under = night(sc, 4.0, stars=False), night(sc, 4.0, DENSE, stars=False)
            self.assertEqual(night(sc, 8.0, DENSE), night(sc, 8.0))               # gone by: all of it back
        for ch in TREES + MEADOW:
            led, far = facing(ch), facing(ch, False)
            self.assertLess(sum(under[led.i]), 0.75 * sum(clear[led.i]), ch)      # the lit edge goes,
            self.assertLess(sum(under[far.i]), 0.95 * sum(clear[far.i]), ch)      # the far side dims a little,
            self.assertGreater(sum(under[far.i]), 0.55 * sum(clear[far.i]), ch)   # and nothing goes black
        for ch in SKY:
            self.assertLess(under[facing(ch).i][2], clear[facing(ch).i][2] - 8.0, ch)

    def test_the_stars_come_out_while_the_moon_is_covered(self):
        sc = scene()
        sc.t0, sc.next_cloud = 0.0, 1e9

        def starlight(t, cloud):
            sc.cloud_ev = cloud
            lit = [(0.0, 0.0, 0.0)] * STRAND_LEN
            sc._standing_stars(lit, t)
            return sum(max(c) for c in lit)
        self.assertGreater(starlight(4.0, DENSE), 1.2 * starlight(4.0, None))

    def test_the_shadow_comes_from_the_side_the_cloud_drifts_in_from(self):
        sc = scene()
        sc.t0, sc.next_cloud = 0.0, 1e9

        def darkest(x, way):
            sc.cloud_ev = DENSE[:4] + (way,)
            return min(range(100, 700), key=lambda k: sc.moonlight(k / 100, x)) / 100
        self.assertLess(darkest(0.12, 1), darkest(0.55, 1))               # the usual way: the front first
        self.assertLess(darkest(0.55, 1), darkest(0.93, 1))
        self.assertGreater(darkest(0.12, -1), darkest(0.55, -1))          # the other way: the rear first
        self.assertAlmostEqual(darkest(0.93, 1), 4.0, delta=0.02)         # over the moon as the moon is darkest

    def test_nothing_steps_where_a_cloud_starts_or_ends(self):
        """The whole case fades into a cloud's shadow and out of it: with and
        without the cloud, no LED differs in its first or last 50 ms, and
        the moons on the mouse and the stand never jump."""
        for ev in (DENSE, (1.0, 10.0, 0.35, 0.09, -1)):
            sc = scene()
            prev, worst, apart = None, 0.0, 0.0
            for k in range(int(12.0 * 95)):
                t = k / 95
                on = ev if t < ev[0] + ev[1] else None
                frame = Frame()
                frame.buf[:] = night(sc, t, on)
                sc.render_mouse(frame, t, 1 / 95)
                sc.render_stand(frame, t, 1 / 95)
                edge = min(abs(t - ev[0]), abs(t - ev[0] - ev[1])) < 0.05
                if edge:
                    clear = night(sc, t, None)
                    sc.cloud_ev = on
                    apart = max(apart, max(max(abs(a - b) for a, b in zip(x, y)) for x, y in zip(frame.buf, clear)))
                now = [frame.mouse[LOGO], frame.stand[st100.LOGO]]
                if prev is not None and edge:
                    worst = max(worst, max(max(abs(a - b) for a, b in zip(x, y)) for x, y in zip(now, prev)))
                prev = now
            self.assertLess(apart, 3.0, ev)
            self.assertLess(worst, 6.0, ev)


class StarTests(unittest.TestCase):
    def test_the_same_sky_every_night(self):
        """The standing stars are set by hand, not drawn from a stream: on the
        sky fans' outer rings, of several magnitudes, fewer bright ones by
        the moon and no two bright ones side by side."""
        skies = []
        for seed in (1, 2):
            buf = [(0.0, 0.0, 0.0)] * STRAND_LEN
            sc = scene(seed)
            sc.t0, sc.next_cloud = 0.0, 1e9
            sc._standing_stars(buf, 12.3)
            skies.append(buf)
        self.assertEqual(skies[0], skies[1])
        outer = {led.i: led for ch in SKY for led in FAN_OUTER[ch]}
        self.assertEqual({i for i, *_ in STARFIELD}, {i for i, c in enumerate(skies[0]) if max(c) > 0.0})
        self.assertTrue({i for i, *_ in STARFIELD} <= set(outer))
        self.assertEqual(set(STARS), set(SKY))
        self.assertGreater(max(STARS[14].values()), max(STARS[15].values()))
        for ch, stars in STARS.items():
            self.assertGreaterEqual(len({round(m, 2) for m in stars.values()}), 4)
            bright = [FAN_LEDS[ch][k] for k, m in stars.items() if m >= 0.36]
            for a in bright:
                for b in bright:
                    if a is not b:
                        self.assertGreater(anims.ang_dist(a.angle, b.angle), math.radians(45), ch)

    def test_they_shimmer_slowly_and_never_past_their_magnitude(self):
        sc = scene()
        sc.t0, sc.next_cloud = 0.0, 1e9
        top = Firefly2.STAR_LEVEL * anims.STAR[2]
        seen = {i: [] for i, *_ in STARFIELD}
        for k in range(60 * 95):
            buf = [(0.0, 0.0, 0.0)] * STRAND_LEN
            sc._standing_stars(buf, k / 95)
            for i in seen:
                seen[i].append(buf[i][2])
        for (i, mag, *_), blue in zip(STARFIELD, seen.values()):
            self.assertLessEqual(max(blue), top * mag + 1e-9)
            self.assertGreaterEqual(min(blue), top * mag * (1.0 - 2 * Firefly2.STAR_SHIMMER) - 1e-9)
            self.assertGreater(max(blue) - min(blue), 0.3 * top * mag)    # it does shimmer
            steps = [abs(a - b) for a, b in zip(blue, blue[1:])]
            self.assertLess(max(steps), 5.0)                               # of 255 a frame: no flicker

    def test_the_old_stars_still_swell_up_among_them(self):
        self.assertIs(Firefly2._stars, Firefly._stars)
        self.assertIs(Firefly2._meteors, Firefly._meteors)
        plain = {led.i for ch in SKY for led in FAN_OUTER[ch]} - {i for i, *_ in STARFIELD}
        swelled = set()
        for t, sc, f in run(120, hooks=()):
            sky = night(sc, t, sc.cloud_ev)
            swelled |= {i for i in plain if f.buf[i][2] > sky[i][2] + 30.0 and f.buf[i][2] > 2 * f.buf[i][1]}
        self.assertGreater(len(swelled), 5)


class WindTests(unittest.TestCase):
    def grass(self, gust, seconds=8.0):
        """A grass LED's green through two crests, in a held gust."""
        led = facing(4, False)                  # no dew on it, no mist
        with patch.object(Firefly2, 'gust', gust):
            sc = scene()
            return [night(sc, k / 95)[led.i][1] for k in range(int(seconds * 95))]

    def test_a_gust_is_a_bright_crest_with_a_dark_trough(self):
        still, gale = self.grass(STILL), self.grass(GALE)
        self.assertEqual(max(still), min(still))                          # nothing moves it in still air
        self.assertGreater(max(gale), still[0] + 40.0)
        self.assertLess(min(gale), still[0] * (1.0 - 0.9 * Firefly2.TROUGH))
        self.assertLess(max(abs(a - b) for a, b in zip(gale, gale[1:])), 2.5)   # smooth at 95 fps

    def test_the_crests_roll_as_anims_fireflys_do(self):
        """The desk's grass reads the same wind, so the case's crest must
        pass each LED when anims.Firefly's does."""
        led = facing(4, False)
        gale = self.grass(GALE)
        new = max(range(len(gale)), key=gale.__getitem__)
        old = max(range(len(gale)), key=lambda k: math.sin(TWO_PI * 2.0 * led.x - 1.6 * k / 95))
        period = 95 * TWO_PI / 1.6                          # frames from one crest to the next
        apart = abs(new - old) % period
        self.assertLessEqual(min(apart, period - apart), 1.5)

    def test_the_crowns_rock_only_in_the_gusts(self):
        """A crown's lit edge shifts along its ring as the gust rocks it; in
        still air it holds (a LED above the mist, the moon clear)."""
        clear = [l for l in FAN_OUTER[18] if abs(l.y - firefly2.MIST_Y) > 0.22]
        led = max(clear, key=lambda l: l.x)                 # at the top, on the moon's side
        levels = {}
        for name, gust in (('still', STILL), ('gale', GALE)):
            with patch.object(Firefly2, 'gust', gust):
                sc = scene()
                levels[name] = [sum(night(sc, k / 95)[led.i]) for k in range(8 * 95)]
        self.assertAlmostEqual(max(levels['still']), min(levels['still']), delta=1e-6)
        self.assertGreater(max(levels['gale']) - min(levels['gale']), 15.0)
        self.assertLess(max(abs(a - b) for a, b in zip(levels['gale'], levels['gale'][1:])), 3.0)

    def test_dew_glistens_on_the_lit_edge_only(self):
        with patch.object(Firefly2, 'gust', STILL):
            sc = scene()
            lit = [night(sc, k / 95)[facing(6).i][1] for k in range(6 * 95)]
            dark = [night(sc, k / 95)[facing(6, False).i][1] for k in range(6 * 95)]
        self.assertGreater(max(lit) - min(lit), 8.0)
        self.assertEqual(max(dark), min(dark))
        self.assertLess(max(abs(a - b) for a, b in zip(lit, lit[1:])), 1.5)


class MistTests(unittest.TestCase):
    def test_it_lies_between_the_trees_and_the_meadow(self):
        misty = {i: mist for _, _, rows in firefly2.TREES for i, *_, mist, _, _ in rows if mist}
        misty.update({i: mist for _, _, rows in firefly2.MEADOW for i, *_, mist, _, _ in rows if mist})
        fans = {LEDS[i].ch for i in misty}
        self.assertEqual(fans, {16, 18, 17, 13})
        for i, mist in misty.items():
            self.assertTrue(0.36 < LEDS[i].y < 0.88, LEDS[i].y)
        thick = max(misty, key=misty.get)
        self.assertAlmostEqual(LEDS[thick].y, firefly2.MIST_Y, delta=0.03)

    def test_its_wisps_rise_and_the_moon_lights_them(self):
        with patch.object(Firefly2, 'gust', STILL):
            sc = scene()
            low, high = max(FAN_INNER[16], key=lambda l: l.y), min(FAN_INNER[16], key=lambda l: l.y)
            self.assertGreater(low.y - high.y, 0.05)
            series = {led.i: [night(sc, k / 20)[led.i][2] for k in range(40 * 20)] for led in (low, high)}

            def crests(blue):
                return [k / 20 for k in range(1, len(blue) - 1) if blue[k - 1] < blue[k] >= blue[k + 1]]
            first = crests(series[low.i])[1]
            after = min(t for t in crests(series[high.i]) if t > first)
            self.assertLess(after - first, 6.0)             # the same wisp, higher up a few seconds later
            self.assertGreater(after - first, 1.0)
            led = max(FAN_OUTER[16], key=lambda l: l.y)     # deep in it, on the crown's far side
            clear, under = night(sc, 4.0)[led.i], night(sc, 4.0, DENSE)[led.i]
            self.assertLess(under[2], 0.8 * clear[2])
            self.assertGreater(under[2], 0.3 * clear[2])    # it does not go out


class FlashTests(unittest.TestCase):
    def play(self, ch, led, pulses=1, seconds=5.0, fps=95):
        """A lone flash on `led`, painted over the still night: per frame
        (t since it began, the LEDs' colours, the envelope, the scene)."""
        with patch.object(Firefly2, 'gust', STILL):
            sc = scene()
            base = night(sc)
            fly = lone_flash(sc, ch, led, pulses)
            dt = 1 / fps
            for k in range(1, int(seconds * fps)):
                buf = base[:]
                sc._afterglow(buf, dt)
                sc._flashes(buf, dt)
                a = fly['flash']
                yield k * dt, buf, (sc.train(a, pulses) if a is not None else 0.0), sc, base

    def test_a_flash_is_as_bright_as_anims_fireflys_hotter_inside_and_greener_round_it(self):
        led = facing(4, False)
        ring = sorted(FAN_OUTER[4][:12], key=lambda l: math.hypot(l.x - led.x, l.y - led.y))
        near, far = ring[3], ring[-1]                               # two LEDs along the ring, and across it
        t, buf, env, sc, base = max(self.play(4, led, seconds=0.5), key=lambda x: x[2])
        r, g, b = pack_colors([buf[led.i]], 1.0)
        self.assertEqual(g, 255)                                    # FLY's full green, as before
        self.assertGreater(r, FLY[0])                               # a shade toward yellow at its middle
        self.assertLess(b, 60)                                      # never white
        nr, ng, nb = buf[near.i]
        self.assertGreater(ng, base[near.i][1] + 30.0)              # its light on the leaves round it
        self.assertLess(nr / ng, 0.5 * r / g)                       # is greener there,
        self.assertGreater(buf[far.i][1], base[far.i][1])           # and reaches right across the fan
        for other in FAN_LEDS[2]:                                   # painted on its own fan only
            self.assertEqual(buf[other.i], base[other.i])

    def test_it_leaves_its_light_where_the_firefly_sat_and_the_light_cools_away(self):
        led = facing(4, False)
        far = max(FAN_OUTER[4], key=lambda l: math.hypot(l.x - led.x, l.y - led.y))
        left = {}
        for t, buf, env, sc, base in self.play(4, led, seconds=6.0):
            if t > Firefly.FLASH_T + 0.02:
                left[round(t, 3)] = (tuple(x - y for x, y in zip(buf[led.i], base[led.i])),
                                     max(x - y for x, y in zip(buf[far.i], base[far.i])))
        times = sorted(left)
        glow = [left[t][0][1] for t in times]
        self.assertGreater(glow[0], 25.0)                           # still there as the flash ends,
        self.assertTrue(all(a >= b - 1e-9 for a, b in zip(glow, glow[1:])))   # ebbing all the way
        at = {s: left[min(times, key=lambda t: abs(t - Firefly.FLASH_T - s))] for s in (0.5, 1.5, 4.5)}
        self.assertGreater(at[0.5][0][1], 12.0)
        self.assertLess(at[1.5][0][1], 0.5 * at[0.5][0][1])
        self.assertEqual(at[4.5][0], (0.0, 0.0, 0.0))               # and gone
        self.assertEqual(sc.after, {})
        warmth = [buf[led.i][0] / buf[led.i][1] for t, buf, env, sc, base in self.play(4, led, seconds=3.0)
                  if t > Firefly.FLASH_T + 0.02]
        self.assertLess(warmth[0], 0.6 * FLY[0] / FLY[1])           # greener than the flash as it takes over,
        self.assertTrue(all(a >= b - 1e-9 for a, b in zip(warmth, warmth[1:])))     # and cooling all the way
        self.assertLess(max(wide for _, wide in left.values()), 8.0)    # the fan's far side keeps next to none
        self.assertLess(AFTER[0][0] / AFTER[0][1], AFTER[1][0] / AFTER[1][1])   # cooling as it fades

    def test_the_sky_and_the_moon_keep_none(self):
        self.assertEqual(LEAVES, {led.i for ch in TREES + MEADOW for led in FAN_LEDS[ch]})
        led = FAN_OUTER[15][0]
        for t, buf, env, sc, base in self.play(15, led, seconds=1.0):
            self.assertEqual(sc.after, {})
        self.assertGreater(max(buf[led.i]), 0.0)

    def test_a_train_stays_dark_between_its_pulses(self):
        """Only a train's last pulse leaves its light, so the pulses before
        it still start and end dark, as anims.Firefly's do."""
        led = facing(4, False)
        gaps = after_it = 0
        for t, buf, env, sc, base in self.play(4, led, pulses=3, seconds=3.0):
            last = t >= 2 * Firefly.TRAIN_GAP
            if not last and env == 0.0:
                self.assertEqual(buf[led.i], base[led.i], t)
                gaps += 1
            if t > Firefly.train_len(3) + 0.05 and t < Firefly.train_len(3) + 0.5:
                self.assertGreater(buf[led.i][1], base[led.i][1] + 10.0, t)
                after_it += 1
        self.assertGreater(gaps, 10)
        self.assertGreater(after_it, 10)

    def test_its_light_lands_on_the_fans_next_door_most_under_the_crowns(self):
        """A flash on the side column's bottom fan lifts the crown above it,
        its underside and its mist most; the sky and the moon take none, and
        even a whole wave next door stays a glow, far under a flash."""
        with patch.object(Firefly2, 'gust', STILL):
            sc = scene()
            dark = night(sc)
            sc.lit[13] = 1.0
            one = night(sc)
            for ch in sc.lit:
                sc.lit[ch] = 3.0
            wave = night(sc)
        under, top = max(FAN_OUTER[18], key=lambda l: l.y), min(FAN_OUTER[18], key=lambda l: l.y)
        self.assertGreater(one[under.i][1], dark[under.i][1] + 6.0)
        self.assertGreater(one[under.i][1] - dark[under.i][1], 2.0 * (one[top.i][1] - dark[top.i][1]))
        for ch in SKY + (1,):
            for led in FAN_LEDS[ch]:
                self.assertEqual(wave[led.i], dark[led.i])
        lift = max(wave[led.i][1] - dark[led.i][1] for ch in TREES + MEADOW for led in FAN_LEDS[ch])
        self.assertLess(lift, 60.0)
        self.assertLess(max(wave[led.i][1] for ch in TREES + MEADOW for led in FAN_LEDS[ch]), 190.0)

    def test_a_wave_ebbs_out_of_the_meadow(self):
        """In the waves, the grass still holds a wave's light when its last
        trains have gone dark (2 s after its first flash), and has let most
        of it go before the next wave."""
        held, later = [], []
        for t, sc, f in run(46, fps=95, hooks=()):
            age = t - sc.wave_t
            if t > 30.0 and 1.95 <= age < 2.0:
                held.append(sum(sc.after.values()))
            if t > 30.0 and 3.25 <= age < 3.3:
                later.append(sum(sc.after.values()))
        self.assertGreater(len(later), 8)
        self.assertGreater(sum(held) / len(held), 5.0)      # about that many LEDs' worth of a flash
        self.assertLess(sum(later) / len(later), 0.4 * sum(held) / len(held))


class FarTests(unittest.TestCase):
    def test_one_led_each_in_the_trees_and_the_grass(self):
        sc = scene()
        self.assertEqual(len(sc.far), sum(Firefly2.FAR_HOMES.values()))
        self.assertTrue(set(Firefly2.FAR_HOMES) <= set(TREES + MEADOW))
        self.assertEqual(sum(Firefly2.FAR_HOMES[ch] for ch in TREES), 4)
        for t, sc, f in run(40, hooks=()):
            for fly in sc.far:
                self.assertTrue(fly['led'].outer)
                self.assertIn(fly['led'], fly['outer'])
        sc = scene()
        base = night(sc)
        most = 0.0
        for k in range(20 * 36):
            buf = base[:]
            sc._far_flies(buf, k / 36, 1 / 36)
            changed = [i for i in range(STRAND_LEN) if buf[i] != base[i]]
            self.assertLessEqual(len(changed), len(sc.far))
            self.assertTrue(set(changed) <= {fly['led'].i for fly in sc.far})
            most = max([most] + [buf[i][0] - base[i][0] for i in changed])
        self.assertGreater(most, 60.0)                      # a firefly's yellow, smaller
        self.assertLess(most, 0.75 * FLY[0])                # and fainter than the swarm's

    def test_they_take_up_the_waves_a_moment_late(self):
        lags = []
        for t, sc, f in run(50, fps=95, hooks=()):
            if 30.0 <= t < 50.0:
                lags.extend(lag(sc, sc.far))
        self.assertLess(sum(map(abs, lags)) / len(lags), 0.12)
        self.assertLess(sum(lags) / len(lags), -0.02)       # behind the swarm
        scattered = []
        for t, sc, f in run(8, fps=36, hooks=()):
            scattered.extend(lag(sc, sc.far))
        self.assertGreater(sum(map(abs, scattered)) / len(scattered), 0.15)


class DrifterTests(unittest.TestCase):
    def passes(self, seconds=240, seed=1):
        """(start, end, the firefly) of every drift, and the scene."""
        out, last = [], None
        for t, sc, f in run(seconds, hooks=(), seed=seed):
            if sc.drifter is not last:
                if last is not None:
                    out[-1][1] = t
                last = sc.drifter
                if last is not None:
                    out.append([t, None, last])
        return out, sc

    def test_one_drifts_by_soon_after_the_key_and_now_and_then_after(self):
        for seed in (1, 2, 3):
            passes, sc = self.passes(seed=seed)
            lo, hi = Firefly2.DRIFT_FIRST
            self.assertTrue(lo <= passes[0][0] <= hi + 0.05, (seed, passes[0][0]))
            self.assertGreaterEqual(len(passes), 8, seed)
            gaps = [b[0] - a[1] for a, b in zip(passes, passes[1:]) if a[1] is not None]
            self.assertGreaterEqual(min(gaps), Firefly2.DRIFT_GAP[0] - 0.05, seed)
            self.assertGreater(max(gaps) - min(gaps), 3.0, seed)            # never on a beat
            for start, end, fly in passes:
                self.assertLess(sc.coupling(start), 0.5 * Firefly.KICK, (seed, start))   # not in the waves
                (x0, y0), (x1, y1) = fly['from'], fly['to']
                self.assertTrue(0.15 < math.hypot(x1 - x0, y1 - y0) < 0.36, fly)        # a fan or so
        paths = {(round(fly['from'][1], 2) == 0.9 and round(fly['to'][1], 2) == 0.9) for _, _, fly in passes}
        self.assertEqual(paths, {True, False})                              # the row, and a column

    def test_it_is_a_soft_light_that_glides_and_leaves_a_trail(self):
        with patch.object(Firefly2, 'gust', STILL):
            sc = scene()
            base = night(sc)
            sc.next_drifter = 0.0
            sc.drift_rng = RANDOM(5)
            prev, steps, peak, centre = None, [], 0.0, []
            for k in range(int(4.0 * 95)):
                buf = base[:]
                sc._drifter(buf, k / 95)            # its own light alone, without its trail under it
                fly = sc.drifter
                if fly is None:
                    break
                lit = {led.i: (buf[led.i][0] - base[led.i][0]) / (FLY[0] - base[led.i][0]) for led in fly['leds']}
                peak = max(peak, max(lit.values()))
                best = max(fly['leds'], key=lambda led: lit[led.i])
                if lit[best.i] > 0.2:
                    centre.append((best.x, best.y))
                if prev is not None:
                    steps.append(max(max(abs(a - b) for a, b in zip(buf[led.i], prev[led.i])) for led in fly['leds']))
                prev = buf
            self.assertIsNone(sc.drifter)
            self.assertTrue(0.4 < peak <= Firefly2.DRIFT_LEVEL + 1e-9, peak)
            self.assertLess(max(steps), 8.0)                                # of 255 a frame: it never pops
            self.assertGreater(math.hypot(centre[-1][0] - centre[0][0], centre[-1][1] - centre[0][1]), 0.1)
            self.assertGreater(len(sc.after), 10)                           # what it left along its way
            self.assertLessEqual(max(sc.after.values()), Firefly2.DRIFT_TRAIL * Firefly2.DRIFT_LEVEL)
            self.assertTrue(set(sc.after) <= LEAVES)


class DeskTests(unittest.TestCase):
    def test_the_mouse_and_the_stand_wear_the_new_moon_and_the_cloud_crosses_it(self):
        sc = scene()
        sc.t0, sc.next_cloud = 0.0, 1e9
        frame = Frame()
        for name in ('mouse', 'stand'):
            getattr(sc, 'render_' + name)(frame, 0.0, 1 / 95)
        for fly in [sc.mouse_fly] + sc.stand_flies:
            self.assertIsNone(fly['flash'])
        self.assertEqual(frame.mouse[LOGO], DESK_MOON)
        self.assertEqual(frame.stand[st100.LOGO], DESK_MOON)
        self.assertGreater(max(DESK_MOON), 1.3 * max(anims.MOON))
        self.assertTrue(DESK_MOON[2] > DESK_MOON[1] > DESK_MOON[0] and DESK_MOON[0] < 0.6 * DESK_MOON[2])
        sc.cloud_ev = DENSE
        for name in ('mouse', 'stand'):
            getattr(sc, 'render_' + name)(frame, 4.0, 1 / 95)
        self.assertLess(max(frame.mouse[LOGO]), 0.4 * max(DESK_MOON))
        self.assertLess(max(frame.stand[st100.LOGO]), 0.4 * max(DESK_MOON))

    def test_their_fireflies_leave_their_light_behind_and_the_moon_keeps_none(self):
        held = {'mouse': 0.0, 'stand': 0.0}
        for t, sc, f in run(40, fps=95, hooks=('mouse', 'stand')):
            self.assertEqual(sc.stand_after[st100.LOGO], 0.0)
            if sc.mouse_fly['flash'] is None:
                held['mouse'] = max(held['mouse'], sc.mouse_after[REAR])
            if all(fly['flash'] is None for fly in sc.stand_flies):
                held['stand'] = max([held['stand']] + sc.stand_after)
                for led in st100.BAND:
                    h = sc.stand_after[led]
                    if h > 0.3:                                 # a green ember on the grass
                        r, g, b = f.stand[led]
                        self.assertGreater(g, 1.5 * r)
            for h in sc.mouse_after + sc.stand_after:
                self.assertTrue(0.0 <= h <= 1.0)
        self.assertGreater(held['mouse'], 0.5)
        self.assertGreater(held['stand'], 0.5)
        sc = scene()
        sc.t0, sc.next_cloud = 0.0, 1e9
        sc.mouse_after[:] = [1.0] * 4
        sc.stand_after[:] = [1.0] * st100.LED_COUNT
        sc.mouse_fly['phase'] = sc.stand_flies[0]['phase'] = sc.stand_flies[1]['phase'] = 0.0
        frame = Frame()
        for k in range(int(2.5 * 95)):
            sc.render_mouse(frame, k / 95, 1 / 95)
            sc.render_stand(frame, k / 95, 1 / 95)
        self.assertLess(max(sc.mouse_after + sc.stand_after), 0.1)      # it ebbs away in a couple of seconds

    def test_the_pad_the_rings_and_the_keys_are_anims_fireflys_on_the_new_grass(self):
        for hook in ('render_pad', 'render_rings', 'render_deck', '_wheel_star', '_penlight'):
            self.assertIs(getattr(Firefly2, hook), getattr(Firefly, hook), hook)
        self.assertIs(Firefly2.palette, Firefly.palette)
        self.assertIs(Firefly2.RAM, Firefly.RAM)
        old, new = scene(kind=Firefly), scene()
        for a, b in zip(old.stand_band, new.stand_band):
            self.assertEqual(a[:3], b[:3])
            self.assertGreater(b[3][1], a[3][1])                # a little more green in it
            self.assertLess(b[3][0], 0.1 * b[3][1])             # and cooler
        for ring_a, ring_b in zip(old.ring_grass, new.ring_grass):
            for a, b in zip(ring_a, ring_b):
                self.assertEqual(a[:2], b[:2])
                self.assertGreater(b[2][1], a[2][1])
        self.assertGreater(Firefly2.PAD_GRASS[1], Firefly.PAD_GRASS[1])
        self.assertGreater(Firefly2.MOUSE_SKY[2], 1.5 * Firefly.MOUSE_SKY[2])


class RateTests(unittest.TestCase):
    def test_36_and_95_fps_look_alike(self):
        def means(fps):
            fans = pad = keys = stand = n = 0.0
            for t, sc, f in run(60, fps=fps):
                fans += sum(map(max, f.buf)) / len(f.buf)
                pad += sum(map(max, f.pad)) / 3
                stand += sum(map(max, f.stand)) / 9
                keys += sum(max(f.deck_keys[k]) for k in DECK_KEYS) / 6
                n += 1
            return fans / n, pad / n, stand / n, keys / n
        for a, b in zip(means(36), means(95)):
            self.assertAlmostEqual(a / b, 1.0, delta=0.05)

    def test_no_more_flicker_than_anims_firefly(self):
        """Frame to frame, as the hub gets them: the same seeds give the same
        flashes and shooting stars, and the new night adds no step to speak
        of to the biggest ones or to the everyday ones."""
        def steps(kind, fps):
            out, prev = [], None
            for t, sc, f in run(80, fps=fps, hooks=(), kind=kind):
                now = pack_colors(f.buf, 1.0)
                if prev is not None:
                    out.extend(abs(a - b) for a, b in zip(now, prev))
                prev = now
            out.sort()
            return out[int(0.99 * len(out))], out[-1]
        for fps in (95, 36):
            (old99, old_max), (new99, new_max) = steps(Firefly, fps), steps(Firefly2, fps)
            self.assertLessEqual(new99, old99 + 3, fps)
            self.assertLessEqual(new_max, old_max + 5, fps)


if __name__ == '__main__':
    unittest.main()
