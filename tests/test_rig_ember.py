"""Ember's moments (orchestratorgb/themes/ember/look.py): every machine shares them, so they come from
the show time alone. The other names here are helpers a PC's own tests import."""
from pathlib import Path
import unittest
import unittest.mock


from orchestratorgb.devices.deck import controls
from orchestratorgb.engine import engine
from orchestratorgb.themes.ember import look as ember

SHOW = 27_600_090.0             # a show time on 2026-11-15 (seconds since 2026-01-01)
LOOP = Path(ember.__file__).with_name('cooler_pictures')
NO_LAYOUT = Path(__file__).with_name('no-such-fan-layout.json')     # no saved layout: the scene stands POSES


def ember_scene():
    """This PC's scene with its fans where POSES stands them, whatever the state folder holds."""
    return ember.Scene(layout=NO_LAYOUT)


def sent(row):
    """A row as its lights are sent: whole numbers 0 to 255."""
    return [tuple(0 if v <= 0.0 else 255 if v >= 255.0 else int(v) for v in colour) for colour in row]


def worst_step(rows):
    """The largest change of one part of one light between two rows next to each other."""
    worst = 0
    for before, now in zip(rows, rows[1:]):
        for a, b in zip(before, now):
            worst = max(worst, abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2]))
    return worst


def warm(colour):
    r, g, b = colour
    return r + 1e-6 >= g and g + 1e-6 >= b


def run_scene(scene, start, seconds, fps=95.0, dials=None, levels=(1.0, 0.5), each=None):
    """Draw a scene as engine.run asks it: render(), then every desk light. Returns the frame."""
    frame = engine.Frame()
    hooks = engine.desk_hooks(scene)
    dials = dials or controls.Dials()
    dt = 1.0 / fps
    for n in range(int(seconds * fps)):
        t = n * dt
        frame.dials = dials.step(dt, levels)
        frame.clear()
        frame.show = start + t
        scene.render(frame, t, dt)
        for name in ('kb', 'mouse', 'stand', 'pad'):
            hooks[name](frame, t, dt)
        hooks['rings'](frame, t, dt, frame.dials)
        hooks['deck'](frame, t, dt)
        if each is not None:
            each(n, frame)
    return frame


class ClockTests(unittest.TestCase):
    """The moments every machine shares come from the show time alone."""

    def test_roars_come_as_often_as_before_and_grow_out_of_a_breath(self):
        starts = [ember.roar_start(n) for n in range(262_000, 263_000)]
        gaps = [b - a for a, b in zip(starts, starts[1:])]
        self.assertTrue(all(g > 40.0 for g in gaps))
        self.assertTrue(all(g < 172.0 for g in gaps))
        self.assertAlmostEqual(sum(gaps) / len(gaps), 105.0, delta=4.0)    # as the dice had it: 70 to 140 s, then a breath
        for start in starts[:50]:
            self.assertAlmostEqual(ember.bellows(start), ember.ROAR_ON, delta=0.02)
            self.assertGreater(ember.bellows(start + 0.05), ember.bellows(start - 0.05))
        # the same answer however it is asked, and a roar is whole in its own slot
        start = ember.roar_start(262_857)
        ember.roar_start.cache_clear()
        self.assertEqual(ember.roar_start(262_857), start)
        self.assertEqual(ember.roar_at(start + 1.0), 1.0)
        self.assertEqual(ember.roar_at(start - 0.01), 0.0)
        self.assertEqual(ember.roar_at(start + ember.ROAR_LONG + 0.01), 0.0)



class ChosenAgainTests(unittest.TestCase):
    """Ember chosen again while its scene still fades out under another theme: engine.run brings
    that scene back and tells it (Scene.chosen_again). The fire catches again, as one made new
    would and as every other machine's does, and a catch that still burns is not cut short."""

    def test_several_times_are_the_strongest_of_their_catches_and_one_alone_is_itself(self):
        one, two = SHOW, SHOW + 2.0
        for k in range(130):
            t = SHOW - 0.5 + 0.1 * k
            for delay in (0.0, 0.3, 1.1):
                each = max(ember.catch_at(t, one, delay), ember.catch_at(t, two, delay))
                self.assertEqual(ember.catch_at(t, (one, two), delay), each, (t - SHOW, delay))
                self.assertEqual(ember.catch_at(t, (two,), delay), ember.catch_at(t, two, delay))
            self.assertEqual(ember.catching(t, (one, two)), ember.catching(t, one) or ember.catching(t, two))
            self.assertEqual(ember.logo_heat(t, (one, two)), max(ember.logo_heat(t, one), ember.logo_heat(t, two)))
        # once the last catch is at its height it is the whole of it: the fire that came back
        # and a fire made new at that moment catch alike from there on
        height = two + ember.CATCH_S + ember.ROAR_SHAPE[0]
        for k in range(80):
            self.assertEqual(ember.catch_at(height + 0.1 * k, (one, two)), ember.catch_at(height + 0.1 * k, two))

    def test_chosen_again_keeps_the_catches_that_burn_and_no_others(self):
        over = ember.CATCH_S + ember.ROAR_LONG + 2.5
        self.assertEqual(ember.chosen_again(100.0, 102.0), (100.0, 102.0))
        self.assertEqual(ember.chosen_again((100.0, 102.0), 104.0), (100.0, 102.0, 104.0))
        self.assertEqual(ember.chosen_again((100.0, 102.0), 100.5 + over), (102.0, 100.5 + over))
        self.assertEqual(ember.chosen_again(100.0, 101.0 + over), 101.0 + over)    # one time alone: as a fire chosen once
        self.assertEqual(ember.chosen_again((100.0, 102.0), 103.0 + over), 103.0 + over)
        # a catch that had not begun is put off to the new time: chosen again and again, there
        # is one catch to come, CATCH_S after the last, however often it was
        self.assertEqual(ember.chosen_again(100.0, 100.5), 100.5)
        self.assertEqual(ember.chosen_again((100.0, 102.0), 103.0), (100.0, 103.0))
        chosen = 100.0
        for k in range(1, 60):
            chosen = ember.chosen_again(chosen, 100.0 + 0.15 * k)
        self.assertEqual(chosen, 100.0 + 0.15 * 59)

    def test_a_fire_brought_back_catches_again_and_its_catch_is_not_cut(self):
        scene, heat = ember_scene(), []

        def each(n, frame):
            heat.append((frame.show, ember.catch_at(frame.show, scene.chosen)))
        run_scene(scene, SHOW, 2.0, each=each)          # chosen at SHOW: its catch is at its height 1.7 s in
        before = heat[-1][1]
        self.assertEqual(before, 1.0)
        scene.chosen_again()                            # chosen again 2 s in, as engine.run says it
        run_scene(scene, SHOW + 2.0, 0.1, each=each)
        self.assertEqual(scene.chosen, (SHOW, SHOW + 2.0))
        run_scene(scene, SHOW + 2.1, 6.9, each=each)
        self.assertEqual(scene.chosen, SHOW + 2.0, 'The first catch is over: one time alone again')
        self.assertEqual(heat[190][1], 1.0, 'The catch that burned was cut as the fire was chosen again')
        steps = [abs(b[1] - a[1]) for a, b in zip(heat, heat[1:])]
        self.assertLess(max(steps), 0.04, 'The catch jumped')       # its steepest: 1.5 / 0.5 s, a 95th of a second a frame
        again = SHOW + 2.0 + ember.CATCH_S + ember.ROAR_SHAPE[0]
        late = [c for show, c in heat if again + 0.05 < show < again + ember.ROAR_SHAPE[1] - 0.05]
        self.assertGreater(len(late), 80)
        self.assertEqual(set(late), {1.0}, 'It catches again, 1.2 s after it was chosen again')
        alone = ember.catch_at(again + 0.6, SHOW)       # where a fire never chosen again would be by then
        self.assertLess(alone, 0.9)

    def test_a_fire_chosen_once_takes_no_notice(self):
        scene = ember_scene()
        run_scene(scene, SHOW, 0.5)
        self.assertEqual(scene.chosen, SHOW)
        run_scene(scene, SHOW + 0.5, 0.5)
        self.assertEqual(scene.chosen, SHOW)


if __name__ == '__main__':
    unittest.main()
