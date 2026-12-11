"""The shared tools the themes draw with (anims.py): a flash keeps its light on a slow
device, so it looks the same at any frame rate; and the deck keys' painter keeps to the deck's
write budget, two keys a frame and its rate a second at most. The other names here are helpers
a PC's own tests import."""
import math
import unittest
from pathlib import Path

from orchestratorgb.themes.anims import DECK_KEYS, KeyPainter, deck_rgb, flash
from orchestratorgb.engine.engine import Frame

TWO_PI = 2 * math.pi
LEDLAB = Path(__file__).resolve().parents[1] / 'orchestratorgb'


def light(colors):
    return sum(map(sum, colors))


class FlashTests(unittest.TestCase):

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


class KeyPainterTests(unittest.TestCase):
    @staticmethod
    def busy(n):
        """A want that changes every key, as the deck shows it, every frame."""
        return {k: ((n * 8 + 40 * j) % 256, (n * 12 + 70 * j) % 256, 128.0) for j, k in enumerate(DECK_KEYS)}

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


if __name__ == '__main__':
    unittest.main()
