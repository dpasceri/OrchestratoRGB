"""The airborne ember belongs to the clock, not to the keyboard or the last frame."""
from collections import Counter
import unittest

from orchestratorgb.devices import board, case_strip, lt100
from orchestratorgb.engine.engine import CaseLights, Frame, Guarded, FADE_S, lights_sound
from orchestratorgb.themes.ember import field, look, screensaver_next


class Hearth(unittest.TestCase):
    def setUp(self):
        self.scene = look.Scene()
        self.scene.chosen = 0.
        self.frame = Frame()

    def towers(self, t):
        self.frame.show = t
        self.scene.render_towers(self.frame, 0., 0.)
        return tuple(self.frame.towers)

    def test_wall_does_not_need_a_keyboard_or_a_previous_frame(self):
        walls = {t: self.towers(t) for t in (40. + 7.3 * k for k in range(40))}
        for wall in walls.values():
            self.assertEqual(len(wall), lt100.LED_COUNT)
            self.assertTrue(all(0 < r <= 255 and 0 <= b <= g <= r for r, g, b in wall))
        self.assertGreater(len(set(walls.values())), 30)        # it moves
        self.assertTrue(any(wall[:lt100.PER_TOWER] != wall[lt100.PER_TOWER:] for wall in walls.values()))
        for t, wall in list(walls.items())[::7]:                # the same whatever was drawn before it, and in any order
            self.frame.show = t
            self.scene.render_kb(self.frame, 1000., 0.)
            self.assertEqual(wall, self.towers(t))

    def test_towers_change_gently_even_in_a_roar(self):
        t = field.roar_start(0) - 1.
        wall = self.towers(t)
        for i in range(1, 301):
            after = self.towers(t + i / 30.)
            self.assertLess(max(abs(x - y) for a, b in zip(wall, after) for x, y in zip(a, b)), 32.)
            wall = after

    def test_board_fades_alone_while_the_strip_and_sticks_move(self):
        strip, sticks, board = self.scene.render_case(12.)
        self.assertEqual(len(sticks), 2)
        for row, count in zip((strip, *sticks, board), (64, 5, 5, 3)):
            self.assertTrue(lights_sound(row, count))  # the guard must accept every row
        self.frame.show = 29.
        self.scene.render(self.frame, 100., 1/95)
        new_strip, new_sticks, new_board = self.scene.render_case(29.)
        self.assertEqual(board, new_board)
        self.assertNotEqual(strip[:15], new_strip[:15])
        self.assertNotEqual(sticks, new_sticks)
        self.assertEqual((strip, sticks, board), self.scene.render_case(12.))

    def test_guard_and_workers_receive_a_whole_frame(self):
        guard = Guarded(self.scene, lambda: self.scene, 'ember')
        self.frame.show = 12.
        guard.render(self.frame, 91., 1 / 95)
        self.assertIsNone(guard.failed)
        picture = guard.case_lights
        self.assertEqual(picture, CaseLights.picture(self.scene.render_case(12.))._replace(theme='ember'))
        settings = {'scene': 'ember', 'lighting': {}}
        fades, delays = case_strip.board_wanted(None, settings, 0., None, picture=picture)
        self.assertEqual(delays, board.TOGETHER)
        self.assertEqual([f[1] for f in fades], list(picture.board))
        other = {'scene': 'firefly', 'lighting': {}}
        pal = lambda t: (12., 40., 70.)
        self.assertEqual(case_strip.board_wanted(None, other, 0., pal, picture=picture),
                         board.look('firefly', 0., 1., pal))
        held = (80, 120, 180)
        self.assertEqual(case_strip.board_wanted(None, settings, 0., None, held, picture),
                         ([board.steady(held)] * 3, board.TOGETHER))

    def test_case_picture_fades_without_restarting_the_board(self):
        old = CaseLights.picture(self.scene.render_case(12.))
        old = old._replace(board=((10, 41, 69),) * 3)
        new = CaseLights.picture(self.scene.render_case(28.))
        self.assertEqual(new.between(old, 0.).board, new.board)
        self.assertEqual(new.between(old, 0.).strip, old.strip)
        self.assertEqual(new.between(old, FADE_S), new)
        half = new.between(old, FADE_S / 2.)
        self.assertEqual(half.board, new.board)
        for a, b, c in zip((old.strip, *old.ram), (new.strip, *new.ram), (half.strip, *half.ram)):
            self.assertEqual(c, tuple(tuple((i + j) / 2 for i, j in zip(x, y)) for x, y in zip(a, b)))


class Wallpaper(unittest.TestCase):
    def test_drift_covers_the_margin_during_a_half_hour(self):
        drift = screensaver_next.drift
        margin = round(2160 * screensaver_next.MARGIN)
        self.assertNotEqual(drift(0, None, margin), drift(0, 35., margin))
        path = [drift(i / 10., 35., margin) for i in range(18000)]
        self.assertTrue(all(abs(c) < margin for p in path for c in p))
        visits = Counter((round(x), round(y)) for x, y in path)
        self.assertLess(max(visits.values()), 60)    # under six seconds in total on any single pixel
        for start in range(0, len(path) - 40, 20):
            # Even on a turn, neither axis parks for four seconds.
            for axis in zip(*path[start:start + 41]):
                self.assertGreater(max(axis) - min(axis), 1.5)
                self.assertLess(max(axis) - min(axis), 5.)
