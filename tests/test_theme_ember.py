"""Ember's moments: the roar and the fire catching, sparks that fly,
crackle and the gust, the knobs working the fire, escaping embers and the deck
keys as a window onto the fire. Every hook is called as engine.run() calls it:
the knobs stepped onto the frame, then render, mouse, stand, pad, rings, deck."""
import math
import random
import statistics
import unittest
from unittest.mock import patch

from ledlab import anims, mm700
from ledlab.anims import (DECK_GRID, DECK_KEYS, EMBER_AIR, EMBER_ROAR_AT, EMBER_ROAR_MPS, FAN_MM,
                          Ember, deck_rgb, hashf, spark_color, travel)
from ledlab.controls import Dials
from ledlab.engine import FAN_DELAY, SWITCH_S, Frame, pack_colors
from ledlab.linkmap import FAN_LEDS, LEDS
from ledlab.nightsword import REAR

RANDOM = random.Random
HOOKS = ('mouse', 'stand', 'pad', 'rings', 'deck')


def ember(seed=1, catch=True):
    """A seeded Ember (every private stream too); catch=False: the fire does not
    catch on the first frame, so the theme stays at rest until a breath roars."""
    random.seed(seed)
    seeds = iter(range(100))
    with patch.object(anims.random, 'Random', lambda: RANDOM(next(seeds))):
        scene = Ember()
    if not catch:
        scene.CATCH_S = math.inf
    return scene


def run(scene, seconds, fps, start=0.0, fan=0.5, knobs=None, skip=()):
    """(t, frame) after each frame drawn as engine.run draws it; knobs(dials, s)
    turns or presses them s into the run; skip: hooks left out."""
    dials, frame, dt = Dials(), Frame(), 1 / fps
    for k in range(int(round(seconds * fps))):
        t = start + k * dt
        if knobs is not None:
            knobs(dials, k * dt)
        frame.clear()
        knob = frame.dials = dials.step(dt, (1.0, fan))
        scene.render(frame, t, dt)
        for hook in HOOKS:
            if hook not in skip:
                args = (knob,) if hook == 'rings' else ()
                getattr(scene, 'render_' + hook)(frame, t, dt, *args)
        yield t, frame


def script(*events):
    """knobs() for run(): each (s, 'turn', knob, units) or (s, 'press', knob)
    happens on the first frame at or after s."""
    todo = sorted(events)

    def knobs(dials, s):
        while todo and todo[0][0] <= s + 1e-9:
            _, what, knob, *units = todo.pop(0)
            dials.turn(knob, *units) if what == 'turn' else dials.press(knob)
    return knobs


# the lab's dial script: turns of either knob, a fast one, and presses
LAB_KNOBS = ([(4.0 + 0.05 * i, 'turn', 0, 1) for i in range(20)] + [(7.0 + 0.03 * i, 'turn', 1, -1) for i in range(20)]
             + [(13.0 + 0.02 * i, 'turn', 0, 2) for i in range(20)]
             + [(9.0, 'press', 0), (11.0, 'press', 1), (16.0, 'press', 0), (16.4, 'press', 1)])


def lights(frame):
    return {'fans': frame.buf[:], 'mouse': frame.mouse[:], 'stand': frame.stand[:],
            'pad': frame.pad[:], 'rings': frame.rings[:], 'deck': [frame.deck_keys[k] for k in DECK_KEYS]}


def green(colors):
    return sum(min(255.0, c[1]) for c in colors) / len(colors)


class RoarTests(unittest.TestCase):
    def test_it_eases_in_holds_and_eases_out(self):
        scene = ember()
        scene.roar_t0 = 10.0
        rise, hold, fall = Ember.ROAR_SHAPE
        vals = [scene.roar_at(10.0 + k / 95) for k in range(-10, int((rise + hold + fall + 0.2) * 95))]
        self.assertEqual(vals[0], 0.0)
        self.assertEqual(vals[-1], 0.0)
        self.assertEqual(max(vals), 1.0)
        self.assertLess(max(abs(b - a) for a, b in zip(vals, vals[1:])), 0.035)   # no pop, either end
        for delay in (0.27, 0.9):                                   # a place further on sees it later
            self.assertAlmostEqual(scene.roar_at(10.0 + delay + 0.3, delay), scene.roar_at(10.3), places=9)

    def test_the_fire_catches_a_moment_after_the_theme_is_chosen(self):
        self.assertLess(min(FAN_DELAY.values()), Ember.CATCH_S)     # the switch's fade has begun
        self.assertLess(Ember.CATCH_S, SWITCH_S)
        scene, chosen = ember(), 500.0
        for t, _ in run(scene, 3.0, 95, start=chosen):
            if t < chosen + Ember.CATCH_S:
                self.assertEqual(scene.R, 0.0, t)
            elif 0.0 < t - chosen - Ember.CATCH_S - Ember.ROAR_SHAPE[0] < Ember.ROAR_SHAPE[1]:
                self.assertEqual(scene.R, 1.0, t)                   # its height
        self.assertEqual(scene.roar_t0, chosen + Ember.CATCH_S)

    def test_a_breath_roars_every_70_to_140_s_and_never_on_a_beat(self):
        scene, fps = ember(), 36
        scene._first(0.0, 1 / fps)
        starts, last = [], scene.roar_t0
        for k in range(int(1200 * fps)):
            t = k / fps
            scene._roar(t, scene.bellows(t))
            if scene.roar_t0 != last:
                last = scene.roar_t0
                starts.append(t)
                self.assertGreater(scene.bellows(t), Ember.ROAR_ON)              # grows out of a breath
                self.assertLessEqual(scene.bellows(t - 1 / fps), Ember.ROAR_ON)  # as it rises
        gaps = [b - a for a, b in zip([0.0] + starts, starts)]
        self.assertGreaterEqual(len(starts), 6)
        self.assertGreaterEqual(min(gaps), 70.0)
        self.assertLess(max(gaps), 140.0 + 30.0)                    # and the next breath that rises
        self.assertGreater(statistics.pstdev(gaps), 5.0)

    def test_the_desk_catches_it_in_order_of_distance_from_the_fire(self):
        places = ('stand', 'pad-right', 'mouse', 'keys', 'rings', 'pad-logo', 'pad-edge')
        self.assertEqual(tuple(sorted(places, key=EMBER_ROAR_AT.get)), places)
        for place in places:      # its heat spreads from the nearest fan the breath has reached
            self.assertAlmostEqual(EMBER_ROAR_AT[place], min(EMBER_AIR[ch] + travel(ch, place) / EMBER_ROAR_MPS
                                                             for ch in FAN_MM))
        self.assertEqual(EMBER_AIR[14], 0.0)                        # in at the front intakes,
        self.assertAlmostEqual(EMBER_AIR[1], (FAN_MM[14][0] - FAN_MM[1][0]) / 1000 / EMBER_ROAR_MPS)  # out the back
        # and each hook asks for the roar where its light is
        scene = ember()
        frame = Frame()
        knob = frame.dials = Dials().step(1 / 95, (1.0, 0.5))
        scene.render(frame, 0.0, 1 / 95)
        at = EMBER_ROAR_AT
        want = {'mouse': {at['mouse']}, 'stand': {at['stand']},
                'pad': {at['pad-edge'], at['pad-right'], at['pad-logo']}, 'rings': {at['rings']},
                'deck': {at['keys'], at['keys'] + Ember.KEY_ROW_S}}
        for hook in HOOKS:
            asked = set()
            with patch.object(scene, 'roar_at', lambda t, delay=0.0: asked.add(delay) or 0.0):
                getattr(scene, 'render_' + hook)(frame, 0.0, 1 / 95, *((knob,) if hook == 'rings' else ()))
            self.assertEqual(asked, want[hook], hook)

    def test_the_deck_catches_it_bottom_row_first(self):
        scene = ember()
        frame = Frame()
        frame.dials = Dials().step(1 / 95, (1.0, 0.5))
        scene.render(frame, 0.0, 1 / 95)
        bottom = EMBER_ROAR_AT['keys']
        shown = {}
        for name, roar in (('calm', lambda t, delay=0.0: 0.0),
                           ('bottom', lambda t, delay=0.0: 1.0 if delay == bottom else 0.0)):
            scene.key_painter = anims.KeyPainter()
            with patch.object(scene, 'roar_at', roar):
                scene.render_deck(frame, 0.0, 1 / 95)
            shown[name] = {k: frame.deck_keys[k] for k in DECK_KEYS}
        for k in DECK_KEYS:
            row = DECK_GRID[k][1]
            if row == 1:                                            # 6-8: the case's bottom fans
                self.assertGreater(sum(shown['bottom'][k]), sum(shown['calm'][k]), k)
            else:
                self.assertEqual(shown['bottom'][k], shown['calm'][k], k)

    def test_tops_stay_red_orange_and_nothing_goes_white(self):
        scene = ember()
        rise, hold, _ = Ember.ROAR_SHAPE
        top = [l.i for ch in (14, 15) for l in FAN_LEDS[ch]]
        columns = [l.i for ch in (14, 16, 17, 15, 18, 13) for l in FAN_LEDS[ch]]
        hot = {}
        for t, frame in run(scene, 7.0, 95):
            seen = lights(frame)
            for name, colors in seen.items():
                limit = 1000.0 if name == 'fans' else 255.0
                for c in colors:
                    self.assertTrue(all(0.0 <= x <= limit for x in c), (name, t))
                    self.assertGreater(max(c), 0.0, (name, t))
                packed = pack_colors(colors, 1.0)
                for i in range(0, len(packed), 3):
                    r, g, b = packed[i:i + 3]
                    self.assertFalse(max(r, g, b) >= 160 and min(r, g, b) >= 0.7 * max(r, g, b), (name, t))
            if scene.R == 1.0:                                      # the height of the roar
                hot.setdefault('top', []).append(green([frame.buf[i] for i in top]))
                hot.setdefault('gold', []).append(sum(min(255.0, frame.buf[i][1]) > 170.0 for i in columns)
                                                  / len(columns))
        self.assertGreater(len(hot['top']), int(hold * 95) - 2)
        self.assertLess(statistics.mean(hot['top']), 90.0)          # red-orange (gold is G 180)
        self.assertLess(statistics.mean(hot['gold']), 0.2)          # never uniform gold

    def test_every_desk_light_runs_hotter_in_the_roar(self):
        rise, hold, _ = Ember.ROAR_SHAPE
        frm, to = Ember.CATCH_S + max(EMBER_ROAR_AT.values()) + rise, Ember.CATCH_S + 1.3 + rise + hold
        means = {}
        for catch in (True, False):
            sums = {}
            for t, frame in run(ember(catch=catch), to, 95):
                if t >= frm:
                    for name, colors in lights(frame).items():
                        sums.setdefault(name, []).append(green(colors))
            means[catch] = {name: statistics.mean(v) for name, v in sums.items()}
        for name in ('fans', 'mouse', 'stand', 'pad', 'rings', 'deck'):
            self.assertGreater(means[True][name], means[False][name] * 1.05, name)

    def test_the_tongues_speed_up_without_a_jump_and_every_light_licks_with_them(self):
        scene, dt = ember(), 1 / 95
        prev = None
        for t, _ in run(scene, 4.0, 95):
            if prev is not None:
                for j, (_, f, _) in enumerate(Ember.TONGUES):
                    step = (scene.tph[j] - prev[j]) % (2 * math.pi)
                    self.assertAlmostEqual(step, 2 * math.pi * f * (1 + Ember.ROAR_PACE * scene.R) * dt, places=9)
                    if scene.R == 1.0:                              # they race up at its height
                        self.assertGreater(step, 2.0 * 2 * math.pi * f * dt)
            prev = scene.tph[:]
        frame = Frame()                      # the mouse's front licks with the shared phases
        mouse = ember(catch=False)
        mouse.render(frame, 0.0, dt)
        mouse.tph = [1.0, 2.0, 3.0]
        mouse.render_mouse(frame, 0.0, dt)
        if mouse.mouse_pop is None and not mouse.mouse_sparks:
            flame = sum(a * Ember.TONGUE_AMP * math.sin(mouse.tph[j] + 1.7 * j)
                        for j, (_, _, a) in enumerate(Ember.TONGUES))
            self.assertEqual(frame.mouse[0], anims.EMBER_PALETTE(0.58 + 0.14 * Ember.bellows(0.0) + flame))


class SparkTests(unittest.TestCase):
    def sparks(self, seconds, fps, knobs=None, seed=1):
        """{id: (born t, column, launch speed, last y)} of every spark of a calm run."""
        scene, seen = ember(seed, catch=False), {}
        for t, _ in run(scene, seconds, fps, knobs=knobs, skip=HOOKS):
            for s in scene.sparks:
                if s['age'] > 0.0:
                    n = s.setdefault('test', len(seen))
                    born = seen.get(n, (t, s['col'], s['v'] / math.exp(-s['age'] / Ember.SPARK_DRAG)))
                    seen[n] = born[:3] + (s['y'],)
        return list(seen.values())

    def test_they_dart_up_and_hang_in_the_dark_top_fan(self):
        sparks = self.sparks(150.0, 36)
        rate = len(sparks) / 150.0
        self.assertGreater(rate, 0.85)              # about 1.1 a second at rest
        self.assertLess(rate, 1.4)
        self.assertGreater(min(v for _, _, v, _ in sparks), 1.0)          # they dart
        top = sum(1 for *_, y in sparks if y < 0.29) / len(sparks)
        self.assertGreater(top, 0.4)                # most reach the top fan (0.07-0.29)
        self.assertGreater(statistics.median(y for *_, y in sparks), 0.15)    # and hang there
        pairs = sum(1 for (t1, c1, _, _), (t2, c2, _, _) in zip(sparks, sparks[1:])
                    if c1 == c2 and 0.0 < t2 - t1 < 0.1)
        self.assertGreater(pairs, 0.15 * len(sparks) / 2)           # often two together

    def test_one_spark_gives_the_same_light_at_36_and_95_fps(self):
        def light(fps):
            """What one spark adds to the fans over its life (the green it brings)."""
            scenes = [ember(catch=False), ember(catch=False)]
            for scene in scenes:
                scene.SPARK_RATE = scene.CRACKLE_RATE = scene.POP_RATE = 0.0
            scenes[0]._spark(RANDOM(3), 'side')
            total = 0.0
            for (_, a), (_, b) in zip(run(scenes[0], 1.5, fps, skip=HOOKS), run(scenes[1], 1.5, fps, skip=HOOKS)):
                total += sum(x[1] - y[1] for x, y in zip(a.buf, b.buf)) / fps
            return total
        self.assertAlmostEqual(light(36) / light(95), 1.0, delta=0.15)


class CrackleTests(unittest.TestCase):
    def test_glints_burst_on_neighbouring_coals_up_to_1_5_a_second_when_calm(self):
        scene, bursts = ember(catch=False), []
        real = scene._burst

        def burst(rng, t, glints, throw):
            before = len(scene.crackles)
            real(rng, t, glints, throw)
            bursts.append([led for _, led in scene.crackles[before:]])
        scene._burst = burst
        self.assertLessEqual(Ember.CRACKLE_HEAT, 1.2)               # gold, never WHITE_HOT
        for _ in run(scene, 120.0, 36, skip=HOOKS):
            pass
        self.assertLess(len(bursts) / 120.0, 1.5)
        self.assertGreater(len(bursts) / 120.0, 0.4)
        coals = {c[0] for c in scene.coals}
        for leds in bursts:
            self.assertTrue(1 <= len(leds) <= 3)
            self.assertTrue(set(leds) <= coals)
            for led in leds[1:]:
                self.assertIn(led, scene.coal_nb[leds[0]])

    def test_a_glint_shows_at_36_fps_too(self):
        rise, length = Ember.CRACKLE_FLICK
        for fps in (36, 95):
            dt = 1 / fps
            peak = max(anims.flash(k * dt + dt * 0.37, rise, length, window=dt) for k in range(10))
            self.assertGreater(peak, 0.25, fps)


class KnobTests(unittest.TestCase):
    def test_the_flue_turns_with_the_fans_draft_in_step_with_the_right_ring(self):
        scene, fps = ember(catch=False), 95
        prev, calm = None, 0
        for t, frame in run(scene, 30.0, fps, fan=0.8):
            draft = 2 * math.pi * 0.6 * frame.dials[1].whirl        # the right ring's arms (render_rings)
            offset = (scene.flue_spin - draft) % (2 * math.pi)
            if prev is not None and scene.bellows(t) == 0.0 and scene.bellows(t - 1 / fps) == 0.0:
                self.assertAlmostEqual(offset, prev, places=9)      # calm: exactly the ring's pace
                calm += 1
            prev = offset
        self.assertGreater(calm, 5 * fps)

    def test_a_hard_turn_stokes_the_flames_and_throws_sparks(self):
        turn = [(2.0 + 0.025 * i, 'turn', 1, 2) for i in range(20)]
        flames = [l.i for ch in (14, 16, 17, 15, 18, 13) for l in FAN_LEDS[ch]]
        heat, born = {}, {}
        for name, knobs in (('still', None), ('turned', script(*turn))):
            scene, seen, g = ember(catch=False), set(), []
            scene.CRACKLE_RATE = scene.POP_RATE = 0.0
            for t, frame in run(scene, 4.0, 95, knobs=knobs, skip=HOOKS):
                if 2.2 <= t < 3.2:
                    g.append(green([frame.buf[i] for i in flames]))
                    for s in scene.sparks:
                        seen.add(s.setdefault('test', len(seen)))
            heat[name], born[name] = statistics.mean(g), len(seen)
            scene = ember(catch=False)                              # and without its sparks
            scene.SPARK_RATE = scene.STOKE_SPARKS = scene.CRACKLE_RATE = scene.POP_RATE = 0.0
            heat[name, 'lift'] = statistics.mean(green([f.buf[i] for i in flames])
                                                 for t, f in run(scene, 3.2, 95, knobs=knobs and script(*turn),
                                                                 skip=HOOKS) if t >= 2.2)
        self.assertGreater(heat['turned'], heat['still'] + 8.0)
        self.assertGreater(heat['turned', 'lift'], heat['still', 'lift'] + 8.0)    # the flames lift
        self.assertGreater(born['turned'], born['still'] + 2)                     # and throw sparks

    def test_a_press_pokes_the_coals_and_throws_sparks_up_its_column(self):
        for knob, column in ((0, 'front'), (1, 'side')):
            scene = ember(catch=False)
            frames = run(scene, 2.0, 95, knobs=script((1.0, 'press', knob)), skip=HOOKS)
            for t, _ in frames:
                if t >= 1.0:
                    break
            crackles = len(scene.crackles)
            new = [s for s in scene.sparks if s['age'] < 0.0]       # still to leave, POKE_GAP apart
            self.assertGreaterEqual(crackles, 4, knob)
            self.assertGreaterEqual(len(new), Ember.POKE_SPARKS[0], knob)
            self.assertEqual({s['col'] for s in new}, {column}, knob)


class EscapeTests(unittest.TestCase):
    def test_a_spark_drawn_into_the_flue_whips_round_it_and_lands_on_the_pad(self):
        """A spark high in the side column goes out of the column, the rear fan
        whips round once, then the pad's corner flares gold and the glow runs up
        its right end to the logo (and on under the mouse when hashf says so)."""
        fps, dt = 95, 1 / 95
        scene, calm = ember(catch=False), ember(catch=False)
        runs = (run(scene, 30.0, fps), run(calm, 30.0, fps))
        next(runs[0]), next(runs[1])                                # the first frame schedules them
        scene.escape_due, calm.escape_due = 0.0, math.inf           # the next spark that can, goes
        scene.escape_n = next(n for n in range(50) if hashf(n + 1, 7) < Ember.ESCAPE_MOUSE)
        rear = [l.i for l in anims.FAN_OUTER[1]]
        t0 = None
        for (t, frame), (_, other) in zip(*runs):
            if t0 is None and scene.escapes:
                t0 = scene.escapes[0]['t0']
                drawn = [s for s in scene.sparks if s['out'] is not None]
                self.assertEqual(len(drawn), 1)
                self.assertEqual(drawn[0]['col'], 'side')
                self.assertLess(drawn[0]['y'], Ember.ESCAPE_Y)
            if t0 is None:
                continue
            tau = t - t0
            land = Ember.ESCAPE_WHIP + Ember.ESCAPE_FLY
            if 0.1 < tau < Ember.ESCAPE_WHIP - 0.1:                 # the whip on the rear fan
                self.assertGreater(green([frame.buf[i] for i in rear]), green([other.buf[i] for i in rear]))
            if land + 0.1 < tau < land + 0.3:                       # the corner flares
                self.assertGreater(frame.pad[mm700.RIGHT][1], other.pad[mm700.RIGHT][1] + 20.0)
            if land + 0.5 < tau < land + 0.7:                       # the glow reaches the logo
                glow = spark_color(0.9)
                self.assertLess(math.dist(frame.pad[mm700.LOGO], glow), math.dist(other.pad[mm700.LOGO], glow))
            roll = land + Ember.ESCAPE_ROLL
            if roll + 0.15 < tau < roll + 0.3:                      # and rolls on under the mouse
                self.assertGreater(frame.mouse[REAR][1], other.mouse[REAR][1] + 20.0)
            if tau > 3.0:
                break
        self.assertIsNotNone(t0)

    def test_one_every_15_to_40_s_and_two_or_three_in_a_roar(self):
        scene, starts, roars = ember(), [], set()
        for t, _ in run(scene, 200.0, 36, skip=HOOKS):
            starts += [e['t0'] for e in scene.escapes if e['t0'] not in starts]
            roars.add(scene.roar_t0)
        roaring = [(r, r + sum(Ember.ROAR_SHAPE)) for r in roars]
        catch = [s for s in starts if Ember.CATCH_S <= s < Ember.CATCH_S + sum(Ember.ROAR_SHAPE)]
        self.assertIn(len(catch), (2, 3))
        self.assertGreaterEqual(min(b - a for a, b in zip(catch, catch[1:])), 0.6)
        later = [s for s in starts if not any(a <= s < b + 6.0 for a, b in roaring)]
        self.assertGreaterEqual(len(later), 4)
        self.assertGreaterEqual(min(b - a for a, b in zip(later, later[1:])), Ember.ESCAPE_EVERY[0] - 1)


class DeckTests(unittest.TestCase):
    def test_a_window_onto_the_fire_within_the_decks_budget(self):
        for fps in (95, 36):
            scene, prev, writes, rows = ember(), None, 0, {0: [], 1: []}
            for t, frame in run(scene, 40.0, fps, knobs=script(*LAB_KNOBS)):
                keys = [deck_rgb(frame.deck_keys[k]) for k in DECK_KEYS]
                for k in DECK_KEYS:
                    rows[DECK_GRID[k][1]].append(sum(frame.deck_keys[k]))
                    self.assertTrue(all(c == 0.0 or c >= 4.0 for c in frame.deck_keys[k]), (fps, k))
                if prev is not None:
                    changed = sum(a != b for a, b in zip(keys, prev))
                    self.assertLessEqual(changed, 2, (fps, t))
                    writes += changed
                prev = keys
            self.assertLessEqual(writes / 40.0, 60.0, fps)
            self.assertGreater(writes / 40.0, 15.0, fps)            # alive, never static
            self.assertLess(statistics.mean(rows[0]), statistics.mean(rows[1]), fps)   # banked top, hot bottom

    def test_a_spark_lights_the_key_of_its_fan(self):
        scene, near, far = ember(catch=False), [], []
        for t, frame in run(scene, 60.0, 95):
            here = [s for s in scene.sparks if s['col'] == 'front' and s['age'] > 0.0 and s['env'] > 0.5]
            g = frame.deck_keys[6][1]                               # the front column's bottom fan
            if any(abs(s['y'] - 0.82) < 0.04 for s in here):
                near.append(g)
            elif not any(abs(s['y'] - 0.82) < Ember.KEY_REACH for s in here):
                far.append(g)
        self.assertGreater(len(near), 20)
        self.assertGreater(statistics.mean(near), statistics.mean(far) + 25.0)

    def test_the_deck_never_changes_the_other_lights(self):
        def other(skip):
            return [{n: c for n, c in lights(f).items() if n != 'deck'}
                    for _, f in run(ember(), 12.0, 36, knobs=script(*LAB_KNOBS), skip=skip)]
        self.assertEqual(other(()), other(('deck',)))


class StreamTests(unittest.TestCase):
    def test_new_streams_come_after_the_old_ones(self):
        made = []

        def Random():
            made.append(RANDOM(len(made)))
            return made[-1]
        with patch.object(anims.random, 'Random', Random):
            scene = Ember()
        self.assertEqual(made, [scene.mouse_rng, scene.stand_rng, scene.pad_rng, scene.ring_rng,
                                scene.roar_rng, scene.crackle_rng, scene.flue_rng, scene.deck_rng])

    def test_the_fans_still_follow_the_module_seed_alone(self):
        def fans():
            random.seed(7)
            scene = Ember()                 # every stream unseeded, as the app makes them
            return [f.buf[:] for _, f in run(scene, 6.0, 36, skip=HOOKS)]
        self.assertEqual(fans(), fans())


if __name__ == '__main__':
    unittest.main()
