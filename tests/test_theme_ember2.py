"""The ember theme (ledlab/ember2.py, anims.Ember reworked): flames
with an edge that dances and leaps, a coal bed of lumps that each breath crosses
from front to rear, a flue of two flames, sparks that do not pile up, and the
deck's column keys following the new flames. What it keeps of Ember (the roar's
colours, the knobs, the keys' budget, the desk lights, the streams) is held to
Ember's own limits. Every hook is called as engine.run() calls it: the knobs
stepped onto the frame, then render, mouse, stand, pad, rings, deck."""
import math
import random
import statistics
import unittest
from unittest.mock import patch

from ledlab import anims
from ledlab.anims import DECK_GRID, DECK_KEYS, EMBER_ROAR_AT, Ember, deck_rgb
from ledlab.controls import Dials
from ledlab.ember2 import Ember2
from ledlab.engine import Frame, pack_colors
from ledlab.linkmap import FAN_LEDS, LEDS, ROWS

RANDOM = random.Random
HOOKS = ('mouse', 'stand', 'pad', 'rings', 'deck')
TOP, MID, LOW = (14, 15), (16, 18), (17, 13)        # the two columns' fans, by height


def fire(cls=Ember2, seed=1, catch=True, still=False):
    """A seeded scene (every private stream too). catch=False: the fire does not
    catch on the first frame, so it stays at rest until a breath roars.
    still=True: nothing random happens at all (no sparks, pops, crackle,
    escapes or leaps), so two runs differ only by what a test does to one."""
    random.seed(seed)
    seeds = iter(range(100))
    with patch.object(anims.random, 'Random', lambda: RANDOM(next(seeds))):
        scene = cls()
    if not catch:
        scene.CATCH_S = math.inf
    if still:
        scene.SPARK_RATE = scene.ROAR_SPARKS = scene.STOKE_SPARKS = 0.0
        scene.POP_RATE = scene.CRACKLE_RATE = scene.LEAP_RATE = 0.0
        scene.ESCAPE_EVERY = (math.inf, math.inf)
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


# turns of either knob, a fast one, and presses (the lab's dial script, as Ember's tests use it)
LAB_KNOBS = ([(4.0 + 0.05 * i, 'turn', 0, 1) for i in range(20)] + [(7.0 + 0.03 * i, 'turn', 1, -1) for i in range(20)]
             + [(13.0 + 0.02 * i, 'turn', 0, 2) for i in range(20)]
             + [(9.0, 'press', 0), (11.0, 'press', 1), (16.0, 'press', 0), (16.4, 'press', 1)])


def lights(frame):
    return {'fans': frame.buf[:], 'mouse': frame.mouse[:], 'stand': frame.stand[:],
            'pad': frame.pad[:], 'rings': frame.rings[:], 'deck': [frame.deck_keys[k] for k in DECK_KEYS]}


def green(frame, fans):
    """Mean green of some fans, limited as the hub shows it: how far up the fire's colours they are."""
    leds = [l.i for ch in fans for l in FAN_LEDS[ch]]
    return sum(min(255.0, frame.buf[i][1]) for i in leds) / len(leds)


def glow(frame, fans):
    """Mean red of some fans: how bright they are while still banked (deep red
    to red-orange, where green hardly moves)."""
    leds = [l.i for ch in fans for l in FAN_LEDS[ch]]
    return sum(min(255.0, frame.buf[i][0]) for i in leds) / len(leds)


class FlameTests(unittest.TestCase):
    def test_the_fire_has_a_body_under_an_edge(self):
        """Gold at the foot, banked at the top as Ember is, and in between an
        edge that moves: the middle fans swing far more than Ember's, their
        lower halves in the fire more than their upper halves."""
        seen = {}
        for cls in (Ember, Ember2):
            levels = {'top': [], 'mid': [], 'low': [], 'under': [], 'over': []}
            mid = [l for ch in MID for l in FAN_LEDS[ch]]
            under = [l.i for l in mid if l.y > 0.5]
            over = [l.i for l in mid if l.y < 0.5]
            for _, frame in run(fire(cls, catch=False, still=True), 60.0, 36, skip=HOOKS):
                for name, fans in (('top', TOP), ('mid', MID), ('low', LOW)):
                    levels[name].append(green(frame, fans))
                levels['under'].append(sum(frame.buf[i][1] for i in under) / len(under))
                levels['over'].append(sum(frame.buf[i][1] for i in over) / len(over))
            seen[cls] = levels
        old, new = ({k: statistics.mean(v) for k, v in seen[cls].items()} for cls in (Ember, Ember2))
        self.assertGreater(new['low'], new['mid'] + 30.0)
        self.assertGreater(new['mid'], new['top'] + 20.0)
        self.assertGreater(new['low'], old['low'] + 8.0)            # a hotter foot than Ember's,
        self.assertLess(new['top'], old['top'] + 6.0)               # under tops as dark as Ember's
        self.assertLess(new['top'], 15.0)
        self.assertGreater(new['under'], new['over'] + 15.0)        # the edge stands in the middle fans
        self.assertGreater(statistics.pstdev(seen[Ember2]['mid']), 1.5 * statistics.pstdev(seen[Ember]['mid']))

    def test_a_tongue_leaps_into_the_top_fan_and_falls_back(self):
        rise, length, _ = Ember2.LEAP_SHAPE
        scene, calm = fire(catch=False, still=True), fire(catch=False, still=True)
        more = []
        for (t, frame), (_, other) in zip(run(scene, 4.0, 95, skip=HOOKS), run(calm, 4.0, 95, skip=HOOKS)):
            if not scene.leaps[0] and 2.0 <= t < 2.0 + 1 / 95:
                scene.leaps[0].append((0.0, 1.0))                   # the front column leaps to the top
            self.assertEqual([frame.buf[l.i] for ch in (15, 18, 13) for l in FAN_LEDS[ch]],
                             [other.buf[l.i] for ch in (15, 18, 13) for l in FAN_LEDS[ch]])   # the side one does not
            more.append((t, glow(frame, (14,)) - glow(other, (14,))))
            self.assertLess(green(frame, (14,)), 60.0)              # red-orange up there, never gold
        self.assertTrue(all(m == 0.0 for t, m in more if t < 2.0))
        peak = max(more, key=lambda x: x[1])
        self.assertGreater(peak[1], 40.0)                           # the top fan lights (banked, it is about 100),
        self.assertLess(abs(peak[0] - 2.0 - rise), 0.1)             # as fast as LEAP_SHAPE says,
        self.assertTrue(all(abs(m) < 1e-9 for t, m in more if t > 2.0 + length + 0.05))   # and is banked again
        steps = max(abs(b[1] - a[1]) for a, b in zip(more, more[1:]))
        self.assertLess(steps, 8.0)                                 # of the fan's mean in a frame: no pop

    def test_each_column_leaps_every_few_seconds_and_never_twice_at_once(self):
        scene, starts, tops = fire(catch=False), ([], []), []
        for t, _ in run(scene, 300.0, 36, skip=HOOKS):
            for col in (0, 1):
                if scene.leaps[col] and scene.leaps[col][-1][0] == 0.0:
                    starts[col].append(t)
                    tops.append(scene.leaps[col][-1][1])
        for col in (0, 1):
            rate = len(starts[col]) / 300.0
            self.assertGreater(rate, 0.7 * Ember2.LEAP_RATE, col)   # more in a breath: x (1 + 2 b)
            self.assertLess(rate, 2.2 * Ember2.LEAP_RATE, col)
            self.assertGreaterEqual(min(b - a for a, b in zip(starts[col], starts[col][1:])), Ember2.LEAP_GAP)
        low, high = Ember2.LEAP_TO                                  # each to a height of its own, in the top fan
        self.assertTrue(all(low <= top <= high for top in tops))
        self.assertGreater(max(tops) - min(tops), 0.5 * (high - low))
        self.assertGreater(low, 0.74)                               # the top fan's foot

    def test_a_press_makes_its_column_leap(self):
        for knob in (0, 1):
            scene = fire(catch=False, still=True)
            for _ in run(scene, 1.2, 95, knobs=script((1.0, 'press', knob)), skip=HOOKS):
                pass
            self.assertEqual(scene.leaps[knob], [(scene.leaps[knob][0][0], Ember2.LEAP_TO[1])])   # all the way
            self.assertEqual(scene.leaps[1 - knob], [])

    def test_in_a_roar_the_whole_column_burns_tops_red_orange_and_nothing_goes_white(self):
        """Ember's own limits for the roar (test_theme_ember), and what is new:
        its lift is the edge's, so the top fans burn through it."""
        scene, calm = fire(), fire(catch=False)
        hold = Ember2.ROAR_SHAPE[1]
        columns = [l.i for ch in TOP + MID + LOW for l in FAN_LEDS[ch]]
        top, gold, lift = [], [], []
        for (t, frame), (_, other) in zip(run(scene, 7.0, 95), run(calm, 7.0, 95)):
            for name, colors in lights(frame).items():
                limit = 1000.0 if name == 'fans' else 255.0
                for c in colors:
                    self.assertTrue(all(0.0 <= x <= limit for x in c), (name, t))
                    self.assertGreater(max(c), 0.0, (name, t))
                packed = pack_colors(colors, 1.0)
                for i in range(0, len(packed), 3):
                    r, g, b = packed[i:i + 3]
                    self.assertFalse(max(r, g, b) >= 160 and min(r, g, b) >= 0.7 * max(r, g, b), (name, t))
            if scene.R == 1.0:                                      # the height of the roar
                top.append(green(frame, TOP))
                lift.append(green(frame, TOP) - green(other, TOP))
                gold.append(sum(min(255.0, frame.buf[i][1]) > 170.0 for i in columns) / len(columns))
        self.assertGreater(len(top), int(hold * 95) - 2)
        self.assertLess(statistics.mean(top), 90.0)                 # red-orange (gold is G 180)
        self.assertLess(statistics.mean(gold), 0.2)                 # never uniform gold
        self.assertGreater(statistics.mean(lift), 30.0)             # but burning: far above their banked glow

    def test_a_hard_turn_stokes_the_flames(self):
        turn = [(2.0 + 0.025 * i, 'turn', 1, 2) for i in range(20)]
        heat = {}
        for name, knobs in (('still', None), ('turned', script(*turn))):
            scene = fire(catch=False, still=True)
            heat[name] = statistics.mean(green(f, TOP + MID + LOW)
                                         for t, f in run(scene, 3.2, 95, knobs=knobs, skip=HOOKS) if t >= 2.2)
        self.assertGreater(heat['turned'], heat['still'] + 8.0)     # Ember's own margin

    def test_the_same_fire_at_36_and_95_fps(self):
        """Every phase goes by elapsed time: with nothing random, the flames
        drawn at the same whole second are the same at either rate, and the bed
        within a few of 255 (its breath is caught and let go a frame at a
        time). The flue is left out: its angle is the right knob's draft, which
        the engine steps a frame ahead of the scene. So is the roar: like
        Ember's tongues, the licks race up by R as each frame finds it."""
        flames = [row[0] for row in Ember2.FLAME]
        bed = [row[0] for row in fire().bed]
        shown = {}
        for fps in (36, 95):
            shown[fps] = {round(t): pack_colors(frame.buf, 1.0)
                          for t, frame in run(fire(catch=False, still=True), 12.05, fps, skip=HOOKS)
                          if abs(t - round(t)) < 1e-6}
        self.assertGreaterEqual(len(shown[36]), 12)
        for second, a in shown[36].items():
            b = shown[95][second]
            for leds, limit in ((flames, 2), (bed, 4)):
                self.assertLessEqual(max(abs(a[3 * i + c] - b[3 * i + c]) for i in leds for c in range(3)), limit,
                                     second)


class SparkTests(unittest.TestCase):
    def test_sparks_that_cross_are_held_to_one_sparks_light_and_keep_their_hue(self):
        """One spark is Ember's spark, untouched. Three on the same LEDs would
        pile far past 255 under the engine's limit; here they stop at
        SPARK_TOP, scaled down as the engine scales, so the hue is the same."""
        columns = [row[0] for row in Ember2.FLAME]

        def frames(sparks, top=Ember2.SPARK_TOP):
            scene = fire(catch=False, still=True)
            scene.SPARK_TOP = top
            for _ in range(sparks):
                scene._spark(RANDOM(3), 'side')                     # the same spark each time
            return [[frame.buf[i] for i in columns] for _, frame in run(scene, 0.5, 95, skip=HOOKS)]
        one, piled, free = frames(1), frames(3), frames(3, top=math.inf)
        self.assertEqual(one, frames(1, top=math.inf))              # one spark never reaches the limit
        self.assertGreater(max(max(c) for f in free for c in f), 1.2 * Ember2.SPARK_TOP)
        self.assertGreater(max(max(c) for f in one for c in f), 0.8 * Ember2.SPARK_TOP)
        held = 0
        for a, b in zip(piled, free):
            for x, y in zip(a, b):
                self.assertLessEqual(max(x), Ember2.SPARK_TOP + 1e-6)
                if x != y:
                    held += 1
                    self.assertAlmostEqual(max(x), Ember2.SPARK_TOP, places=6)
                    for c in range(3):                              # the same colour, dimmer
                        self.assertAlmostEqual(x[c] * max(y), y[c] * max(x), delta=1e-3)
        self.assertGreater(held, 20)


class CoalTests(unittest.TestCase):
    def test_lumps_of_coal_with_a_crust_between_the_same_bed_every_time(self):
        self.assertEqual([row[0] for row in fire(seed=1).bed], [c[0] for c in fire(seed=1).coals])
        fixed = [[row[1:5] + row[7:] for row in fire(seed=seed).bed] for seed in (1, 2)]
        self.assertEqual(fixed[0], fixed[1])                        # only the lumps' clocks are drawn
        scene = fire()
        by_led = {row[0]: row for row in scene.bed}
        for ch in ROWS["cold"] + ROWS["floor"]:
            for ring in ([l for l in FAN_LEDS[ch] if l.outer and l.idx < 12],
                         [l for l in FAN_LEDS[ch] if l.outer and l.idx >= 12]):
                if not ring:
                    continue                                        # an LX has one outer ring
                heats = [by_led[l.i][1] for l in ring]
                clocks = {by_led[l.i][5:7] for l in ring}
                self.assertIn(len(clocks), (3, 4), ch)              # lumps on the ring, each on one clock
                self.assertGreater(max(heats) - min(heats), 0.12, ch)     # a heart and a crust
                # each lump is one run of LEDs round the ring, not scattered
                runs = sum(by_led[a.i][5:7] != by_led[b.i][5:7] for a, b in zip(ring, ring[1:] + ring[:1]))
                self.assertEqual(runs, len(clocks), ch)

    def test_a_breath_crosses_the_bed_from_front_to_rear(self):
        """The bellows reach each place along the bed in turn (BED_MPS), and
        the front fan of the cold row flares before the rear one."""
        scene = fire(catch=False, still=True)
        self.assertEqual(scene.bed_lag, sorted(scene.bed_lag))
        self.assertGreater(scene.bed_lag[-1] - scene.bed_lag[0], 0.8)     # s from the first place to the last
        air, fans = [], {2: [], 6: []}
        for t, frame in run(scene, 30.0, 95, skip=HOOKS):
            air.append((t, scene.bed_air[:]))
            for ch in fans:
                fans[ch].append(green(frame, (ch,)))
        t0 = next(t for t, a in air if t > 1.0 and a[0] < 0.02)     # calm at the front, then the next breath
        came = [next(t for t, a in air if t > t0 and a[j] > 0.3) for j in range(Ember2.BED_STEPS)]
        self.assertEqual(came, sorted(came))
        self.assertAlmostEqual(came[-1] - came[0], scene.bed_lag[-1] - scene.bed_lag[0], delta=0.15)
        k0 = next(k for k, (t, _) in enumerate(air) if t >= came[0] - 0.5)
        window = slice(k0, k0 + int(3.5 * 95))
        peaks = {ch: max(range(window.start, window.stop), key=fans[ch].__getitem__) / 95 for ch in fans}
        self.assertGreater(peaks[6], peaks[2] + 0.3)                # the rear fan of the row after the front one
        self.assertGreater(max(fans[2][window]) - min(fans[2][window]), 25.0)   # and it shows

    def test_a_coal_flares_fast_and_cools_slowly(self):
        scene = fire(catch=False, still=True)
        held = [(t, scene.bed_air[0], scene.bellows(t - scene.bed_lag[0]))
                for t, _ in run(scene, 60.0, 95, skip=HOOKS)]
        for _, air, breath in held:
            self.assertTrue(0.0 <= air <= 1.0)
        rising = [breath - air for _, air, breath in held if breath > air + 1e-9]
        falling = [air - breath for _, air, breath in held if air > breath + 1e-9]
        self.assertLess(max(rising), 0.2)                           # it keeps up with a breath coming,
        self.assertGreater(max(falling), 0.3)                       # and holds its heat when the breath has gone
        up, down = Ember2.BED_CATCH
        self.assertLess(up, 0.3)
        self.assertGreater(down, 3 * up)

    def test_it_shimmers_only_while_a_breath_blows(self):
        scene, plain = fire(catch=False, still=True), fire(catch=False, still=True)
        plain.bed = [row[:10] + (0.0,) + row[11:] for row in plain.bed]     # the same bed without its shimmer
        place = {row[0]: row[8] for row in scene.bed}
        calm = blown = 0
        for (_, frame), (_, other) in zip(run(scene, 20.0, 36, skip=HOOKS), run(plain, 20.0, 36, skip=HOOKS)):
            for i, j in place.items():
                air = scene.bed_air[j]
                if air <= Ember2.SHIMMER_FROM:
                    self.assertEqual(frame.buf[i], other.buf[i])
                    calm += 1
                elif air > 0.5:
                    blown += frame.buf[i] != other.buf[i]
        self.assertGreater(calm, 1000)
        self.assertGreater(blown, 1000)


class FlueTests(unittest.TestCase):
    def test_two_arms_turn_with_the_draft_the_back_ring_trailing(self):
        """Each arm is hottest where Ember's is (flue_spin, the right ring's
        draft), the back ring's a little behind; and no LED steps as it passes."""
        scene, fps = fire(catch=False, still=True), 95
        front = [l for l in FAN_LEDS[1] if l.outer and l.idx < 12]
        back = [l for l in FAN_LEDS[1] if l.outer and l.idx >= 12]
        trail = Ember2.FLUE_RINGS[1][2]
        one_led = 2 * math.pi / 12
        prev, calm, worst, shown = None, 0, 0, None

        def off(a, b):                                              # rad apart, two arms to the turn
            return abs((a - b + math.pi / 2) % math.pi - math.pi / 2)
        for t, frame in run(scene, 30.0, fps, fan=0.8, skip=HOOKS):
            hot = max(front, key=lambda l: frame.buf[l.i][1])
            self.assertLess(off(hot.angle, scene.flue_spin), 0.75 * one_led, t)
            hot = max(back, key=lambda l: frame.buf[l.i][1])
            self.assertLess(off(hot.angle, scene.flue_spin - trail), 0.75 * one_led, t)
            draft = 2 * math.pi * 0.6 * frame.dials[1].whirl        # the right ring's arms (render_rings)
            offset = (scene.flue_spin - draft) % (2 * math.pi)
            lag = Ember2.FLUE_LAG                                   # the breath as it reaches the flue
            if prev is not None and scene.bellows(t - lag) == 0.0 and scene.bellows(t - lag - 1 / fps) == 0.0:
                self.assertAlmostEqual(offset, prev, places=9)      # calm: exactly the ring's pace
                calm += 1
            prev = offset
            now = pack_colors([frame.buf[l.i] for l in FAN_LEDS[1]], 1.0)
            if shown is not None:
                worst = max(worst, max(abs(a - b) for a, b in zip(now, shown)))
            shown = now
        self.assertGreater(calm, 5 * fps)
        self.assertLess(worst, 24)                                  # of 255 in a frame, the fans at 80 %


class DeckTests(unittest.TestCase):
    def test_a_window_onto_the_fire_within_the_decks_budget(self):
        for fps in (95, 36):
            scene, prev, writes, rows = fire(), None, 0, {0: [], 1: []}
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

    def test_a_leap_lights_its_columns_top_key(self):
        scene, calm = fire(catch=False, still=True), fire(catch=False, still=True)
        more = {0: [], 1: [], 6: [], 7: []}
        for (t, frame), (_, other) in zip(run(scene, 3.5, 95), run(calm, 3.5, 95)):
            if not scene.leaps[1] and 2.0 <= t < 2.0 + 1 / 95:
                scene.leaps[1].append((0.0, 1.0))                   # the side column leaps to the top
            if 2.2 <= t < 2.6:
                for k in more:
                    more[k].append(frame.deck_keys[k][0] + frame.deck_keys[k][1]
                                   - other.deck_keys[k][0] - other.deck_keys[k][1])
        self.assertGreater(statistics.mean(more[1]), 40.0)          # key 1: the side column's top fan
        for k in (0, 6):                    # the front column's keys: as they were, but for their turn to change
            self.assertLess(max(map(abs, more[k])), 12.0, k)

    def test_the_deck_catches_a_roar_bottom_row_first(self):
        scene = fire()
        frame = Frame()
        frame.dials = Dials().step(1 / 95, (1.0, 0.5))
        scene.render(frame, 0.0, 1 / 95)
        bottom = EMBER_ROAR_AT['keys']
        asked, shown = set(), {}
        for name, roar in (('calm', lambda t, delay=0.0: asked.add(delay) or 0.0),
                           ('bottom', lambda t, delay=0.0: 1.0 if delay == bottom else 0.0)):
            scene.key_painter = anims.KeyPainter()
            with patch.object(scene, 'roar_at', roar):
                scene.render_deck(frame, 0.0, 1 / 95)
            shown[name] = {k: frame.deck_keys[k] for k in DECK_KEYS}
        self.assertEqual(asked, {bottom, bottom + Ember2.KEY_ROW_S})        # it asks for the roar where it is
        for k in DECK_KEYS:
            if DECK_GRID[k][1] == 1:                                # 6-8: the case's bottom fans
                self.assertGreater(sum(shown['bottom'][k]), sum(shown['calm'][k]), k)
            else:
                self.assertEqual(shown['bottom'][k], shown['calm'][k], k)

    def test_the_deck_never_changes_the_other_lights(self):
        def other(skip):
            return [{n: c for n, c in lights(f).items() if n != 'deck'}
                    for _, f in run(fire(), 12.0, 36, knobs=script(*LAB_KNOBS), skip=skip)]
        self.assertEqual(other(()), other(('deck',)))


class KeptTests(unittest.TestCase):
    def test_the_desk_lights_the_palette_and_the_ram_are_embers_own(self):
        for name in ('render_mouse', 'render_stand', 'render_pad', 'render_rings', 'palette', 'RAM',
                     '_spark', '_crackle', '_roar', 'roar_at', '_knobs', '_escape', '_escapes', 'bellows'):
            self.assertIs(getattr(Ember2, name), getattr(Ember, name), name)

    def test_its_stream_comes_after_embers_and_the_fans_follow_the_module_seed_alone(self):
        made = []

        def Random():
            made.append(RANDOM(len(made)))
            return made[-1]
        with patch.object(anims.random, 'Random', Random):
            scene = Ember2()
        self.assertEqual(made, [scene.mouse_rng, scene.stand_rng, scene.pad_rng, scene.ring_rng,
                                scene.roar_rng, scene.crackle_rng, scene.flue_rng, scene.deck_rng,
                                scene.leap_rng])

        def fans():
            random.seed(7)
            scene = Ember2()                # every stream unseeded, as the app makes them
            return [f.buf[:] for _, f in run(scene, 6.0, 36, skip=HOOKS)]
        self.assertEqual(fans(), fans())

    def test_every_led_it_draws_is_one_of_the_fans_and_drawn_once(self):
        flames = [row[0] for row in Ember2.FLAME]
        flue = [row[0] for row in Ember2.FLUE]
        bed = [row[0] for row in fire().bed]
        self.assertEqual(sorted(flames + flue + bed), [l.i for l in LEDS])
        self.assertEqual(flames, [row[0] for row in fire().flame])  # Ember's order, so the two can be read side by side


if __name__ == '__main__':
    unittest.main()
