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


if __name__ == '__main__':
    unittest.main()
