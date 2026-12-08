"""Time Warp's colour on the RAM and the board's sections (ledlab/warp_match.py).

Held here: only a colour is
matched; the tint comes and goes as the fans do (fanhold.py's times); both
sticks and all three sections stand in the colour; the strip keeps the theme;
a light the owner set through the API is left alone."""
import threading
import time
import unittest
from unittest.mock import patch

from ledlab import board, case_strip, fanhold, it8297, ram, timewarp, warp_match, warp_menu
from ledlab.app import StopEvent
from ledlab.state import State
from ledlab.telemetry import Telemetry
from tests.sample import RAM

RED, GREEN, BLUE = (255.0, 0.0, 0.0), (0.0, 255.0, 0.0), (0.0, 60.0, 255.0)
IN, OUT, REST = fanhold.FADE_IN_S, fanhold.FADE_OUT_S, timewarp.RELEASE_S
wait = time.sleep                # the real one: a test below silences the code's own pacing


def playing(choice, scene='beads'):
    """What the engine says it plays (telemetry.playing) with this Time Warp choice."""
    return (scene, 0.0, 1.0, choice, 0)


def held(colour):
    """What the engine says it plays while the page holds the fans in `colour`."""
    return playing(('color', colour))


OFF, PICTURE = playing(None), playing(('theme', 1))


class Chosen(unittest.TestCase):
    def test_only_a_colour_is_matched(self):
        self.assertEqual(warp_match.chosen(None), (None, False), 'before the engine has played a frame')
        self.assertEqual(warp_match.chosen(OFF), (None, False), 'Time Warp off')
        self.assertEqual(warp_match.chosen(playing(('theme', 3))), (None, True),
                         "the theme's picture: the fans stand still, the lights keep the theme")
        self.assertEqual(warp_match.chosen(held((255, 64, 0))), ((255.0, 64.0, 0.0), True))

    def test_every_colour_of_the_page_is_matched_as_it_is(self):
        for name, rgb in warp_menu.COLORS.values():
            self.assertEqual(warp_match.chosen(held(rgb)), (tuple(map(float, rgb)), True), name)


class TintInStep(unittest.TestCase):
    """The tint beside what fanhold.Hold does on the fans."""

    def test_nothing_chosen_is_the_lights_own_look(self):
        tint, own = warp_match.Tint(), [(1, 2, 3)] * 5
        tint.see(OFF, 5.0)
        tint.see(None, 5.0)                     # and before the engine has played a frame
        self.assertEqual(tint.at(5.0), (None, 0.0))
        self.assertIs(tint.over(own, 5.0), own)
        self.assertIsNone(tint.step(5.0))

    def test_a_colour_fades_in_as_the_fans_do(self):
        tint = warp_match.Tint()
        tint.see(held(RED), 10.0)
        self.assertEqual(tint.at(10.0), (RED, 0.0))
        shares = [tint.at(10.0 + IN * x)[1] for x in (0.25, 0.5, 0.75)]
        self.assertEqual(shares, sorted(shares))
        self.assertAlmostEqual(shares[1], 0.5)
        self.assertEqual(tint.at(10.0 + IN), (RED, 1.0))
        self.assertEqual(tint.over([(0, 100, 200)] * 2, 10.0 + IN), [RED] * 2)
        mixed = tint.over([(0, 100, 200)], 10.0 + IN / 2)[0]
        for got, want in zip(mixed, (127.5, 50.0, 100.0)):
            self.assertAlmostEqual(got, want)

    def test_another_colour_while_it_stands_is_one_step(self):
        tint = warp_match.Tint()
        tint.see(held(RED), 10.0)
        tint.see(held(GREEN), 12.0)
        self.assertEqual(tint.at(12.0), (GREEN, 1.0))

    def test_a_colour_seen_again_changes_nothing(self):
        tint = warp_match.Tint()
        tint.see(held(RED), 10.0)
        before = tint.at(10.2)
        tint.see(held(RED), 10.2)
        self.assertEqual(tint.at(10.2), before)
        self.assertEqual(tint.at(10.0 + IN), (RED, 1.0))

    def test_off_rests_with_the_fans_then_fades_out(self):
        tint = warp_match.Tint()
        tint.see(held(RED), 10.0)
        tint.see(OFF, 20.0)
        self.assertEqual(tint.at(20.0), (RED, 1.0))
        self.assertEqual(tint.at(20.0 + REST), (RED, 1.0), 'the fans keep their numbers this long')
        self.assertAlmostEqual(tint.at(20.0 + REST + OUT / 2)[1], 0.5)
        self.assertEqual(tint.at(20.0 + REST + OUT)[1], 0.0)
        self.assertEqual(tint.over([(9, 9, 9)], 20.0 + REST + OUT), [(9, 9, 9)])

    def test_a_colour_chosen_in_the_rest_steps(self):
        tint = warp_match.Tint()
        tint.see(held(RED), 10.0)
        tint.see(OFF, 20.0)
        tint.see(held(BLUE), 20.0 + REST / 2)
        self.assertEqual(tint.at(20.0 + REST / 2), (BLUE, 1.0))

    def test_a_colour_chosen_in_the_fade_out_starts_from_what_shows(self):
        tint = warp_match.Tint()
        tint.see(held(RED), 10.0)
        tint.see(OFF, 20.0)
        at = 20.0 + REST + OUT / 2
        tint.see(held(BLUE), at)
        colour, share = tint.at(at)
        self.assertEqual(colour, RED)
        self.assertAlmostEqual(share, 0.5)
        colour, share = tint.at(at + IN / 2)
        self.assertGreater(share, 0.5)
        self.assertTrue(all(min(a, b) <= c <= max(a, b) for a, b, c in zip(RED, BLUE, colour)))
        self.assertEqual(tint.at(at + IN), (BLUE, 1.0))

    def test_off_while_still_fading_in_turns_back_without_a_rest(self):
        tint = warp_match.Tint()
        tint.see(held(RED), 10.0)
        tint.see(OFF, 10.0 + IN / 2)
        self.assertAlmostEqual(tint.at(10.0 + IN / 2)[1], 0.5)
        self.assertLess(tint.at(10.0 + IN / 2 + OUT / 2)[1], 0.5)
        self.assertEqual(tint.at(10.0 + IN / 2 + OUT)[1], 0.0)

    def test_the_theme_picture_from_a_colour_is_one_step_out_as_on_the_fans(self):
        tint = warp_match.Tint()
        tint.see(held(RED), 10.0)
        tint.see(PICTURE, 20.0)
        self.assertEqual(tint.at(20.0)[1], 0.0)
        self.assertIsNone(tint.step(20.0))
        self.assertEqual(tint.over([(9, 9, 9)], 20.0), [(9, 9, 9)])

    def test_a_colour_from_the_theme_picture_is_one_step_in_as_on_the_fans(self):
        tint = warp_match.Tint()
        tint.see(PICTURE, 10.0)
        self.assertEqual(tint.at(10.0), (None, 0.0), 'the picture alone lays nothing over the lights')
        tint.see(held(GREEN), 12.0)
        self.assertEqual(tint.at(12.0), (GREEN, 1.0))

    def test_the_theme_picture_taken_in_the_rest_steps_out_and_in_the_fade_changes_nothing(self):
        tint = warp_match.Tint()
        tint.see(held(RED), 10.0)
        tint.see(OFF, 20.0)
        tint.see(PICTURE, 20.0 + REST / 2)              # the fans still stand in red: they step onto the picture
        self.assertEqual(tint.at(20.0 + REST / 2)[1], 0.0)
        tint = warp_match.Tint()
        tint.see(held(RED), 10.0)
        tint.see(OFF, 20.0)
        at = 20.0 + REST + OUT / 2
        tint.see(PICTURE, at)
        self.assertAlmostEqual(tint.at(at)[1], 0.5)
        self.assertEqual(tint.at(20.0 + REST + OUT)[1], 0.0)

    def test_the_picture_let_go_changes_nothing(self):
        tint = warp_match.Tint()
        tint.see(PICTURE, 10.0)
        tint.see(OFF, 12.0)
        self.assertEqual(tint.at(12.0), (None, 0.0))
        tint.see(held(BLUE), 13.0)
        self.assertEqual(tint.at(13.0), (BLUE, 0.0), 'off again: a colour fades in')
        self.assertEqual(tint.at(13.0 + IN), (BLUE, 1.0))

    def test_the_tints_colour_takes_the_lights_own_dimness(self):
        tint = warp_match.Tint()
        tint.see(held((255, 64, 0)), 10.0)
        self.assertEqual(tint.over([(1, 1, 1)], 11.0, 0.5), [(127.5, 32.0, 0.0)])

    def test_a_light_that_cannot_fade_steps_when_the_fans_are_half_turned(self):
        tint = warp_match.Tint()
        tint.see(held(RED), 10.0)
        self.assertIsNone(tint.step(10.0 + IN * 0.4))
        self.assertEqual(tint.step(10.0 + IN * 0.6), RED)
        tint.see(OFF, 20.0)
        self.assertEqual(tint.step(20.0 + REST + OUT * 0.4), RED)
        self.assertIsNone(tint.step(20.0 + REST + OUT * 0.6))

    def test_a_step_is_the_colour_chosen_never_a_mix(self):
        tint = warp_match.Tint()
        tint.see(held(RED), 10.0)
        tint.see(OFF, 20.0)
        tint.see(held(BLUE), 20.0 + REST + OUT * 0.2)           # red still shows for the most part
        self.assertEqual(tint.step(20.0 + REST + OUT * 0.2), BLUE)
        tint.see(OFF, 20.0 + REST + OUT * 0.2 + 0.05)    # let go on the way from red to blue
        self.assertEqual(tint.step(20.0 + REST + OUT * 0.2 + 0.05), BLUE)


class Sticks:
    """Stands in for ram.ENEDirect: what each stick was last sent, and every write."""

    def __init__(self):
        self.shown = {0: None, 1: None}
        self.writes = []

    def update_leds(self, dev, colors):
        colors = [tuple(int(part) for part in color) for color in colors]
        if colors != self.shown[dev]:
            self.writes.append((time.monotonic(), dev, colors))
        self.shown[dev] = colors

    def close(self):
        pass


GRID = [[(0, 168, 255)] * ram.RAM_LEDS_PER, [(38, 56, 255)] * ram.RAM_LEDS_PER]


class RamFollows(unittest.TestCase):
    def setUp(self):
        self.state, self.telemetry, self.sticks = State(None), Telemetry(), Sticks()
        self.out = ram.RamOutput(self.sticks, self.state, self.telemetry)
        self.clock = patch.object(ram.time, 'monotonic', return_value=100.0)
        self.now = self.clock.start()
        self.addCleanup(self.clock.stop)
        night = patch.object(ram, 'night_now', return_value=False)
        self.night = night.start()
        self.addCleanup(night.stop)

    def at(self, now):
        """Both sticks as painted for `now`: the worker paints the tint as it will stand ram.TINT_AHEAD later."""
        self.now.return_value = now - ram.TINT_AHEAD
        ram.paint(self.out, GRID)
        return [self.sticks.shown[0], self.sticks.shown[1]]

    def test_without_time_warp_the_sticks_show_their_own_look(self):
        self.assertEqual(self.at(100.0), GRID)
        self.telemetry.playing = playing(None)
        self.assertEqual(self.at(101.0), GRID)
        self.telemetry.playing = playing(('theme', 1))
        self.assertEqual(self.at(102.0), GRID)
        self.assertFalse(self.out.due())

    def test_both_sticks_stand_in_the_colour_and_come_back(self):
        self.at(100.0)
        self.telemetry.playing = playing(('color', (255, 64, 0)))
        self.assertTrue(self.out.due(), 'the worker paints at once')
        half = self.at(100.0 + IN / 2)
        self.assertNotIn(half[0][0], (GRID[0][0], (255, 64, 0)), 'on the way: a mix')
        self.assertEqual(half[0], [half[0][0]] * ram.RAM_LEDS_PER)
        self.assertEqual(self.at(100.0 + IN), [[(255, 64, 0)] * ram.RAM_LEDS_PER] * 2)
        self.assertFalse(self.out.due(), 'standing: nothing to paint')
        self.assertEqual(self.telemetry.outputs()['ram-1']['rendered_colors'], [[255, 64, 0]] * ram.RAM_LEDS_PER)
        self.telemetry.playing = playing(None)
        held = [[(255, 64, 0)] * ram.RAM_LEDS_PER] * 2
        self.now.return_value = 110.0
        self.assertFalse(self.out.due(), 'let go, seen at 110: nothing moves yet')
        self.assertEqual(self.at(110.0 + REST), held, 'the fans rest: so do the sticks')
        self.now.return_value = 110.0 + REST + OUT / 2
        self.assertTrue(self.out.due(), 'fading out: painted every tick')
        self.now.return_value = 110.0 - ram.TINT_AHEAD + REST + OUT / 2
        ram.paint(self.out, GRID)
        for got, colour, own in zip(self.sticks.shown[0][0], (255, 64, 0), GRID[0][0]):
            self.assertAlmostEqual(got, (colour + own) / 2, delta=1, msg='half gone when the fans are')
        self.assertEqual(self.at(110.0 + REST + OUT), GRID)
        self.assertFalse(self.out.due())

    def test_the_swaps_go_on_under_the_colour(self):
        self.telemetry.playing = playing(('color', (0, 255, 0)))
        self.at(100.0)
        self.at(101.0)
        traded = [row[:] for row in GRID]
        traded[0][2], traded[1][2] = traded[1][2], traded[0][2]
        self.now.return_value = 102.0
        ram.paint(self.out, traded)
        self.assertEqual(self.sticks.shown[0], [(0, 255, 0)] * ram.RAM_LEDS_PER)
        self.telemetry.playing = playing(None)
        self.now.return_value = 110.0
        ram.paint(self.out, traded)                 # the let-go is seen here
        self.assertEqual(self.sticks.shown[0], [(0, 255, 0)] * ram.RAM_LEDS_PER, 'resting')
        self.now.return_value = 110.0 + REST + OUT
        ram.paint(self.out, traded)
        self.assertEqual([self.sticks.shown[0], self.sticks.shown[1]], traded, 'back where the trade has got to')

    def test_night_keeps_the_sticks_night_dimness(self):
        self.night.return_value = True
        self.telemetry.playing = playing(('color', (255, 255, 255)))
        self.at(100.0)
        self.assertEqual(self.at(101.0), [[(0x1C, 0x1C, 0x1C)] * ram.RAM_LEDS_PER] * 2)
        self.night.return_value = False
        self.assertTrue(self.out.due(), 'morning: painted again')
        self.assertEqual(self.at(102.0), [[(255, 255, 255)] * ram.RAM_LEDS_PER] * 2)

    def test_a_stick_set_through_the_api_is_left_alone(self):
        self.state.lighting({'ram-0': {'mode': 'solid', 'color': [1, 2, 3]},
                             'ram-1': {'mode': 'scene', 'brightness_percent': 50}})
        self.telemetry.playing = playing(('color', (255, 0, 130)))
        self.at(100.0)
        shown = self.at(101.0)
        self.assertEqual(shown[0], [(1, 2, 3)] * ram.RAM_LEDS_PER)
        self.assertEqual(shown[1], [(127, 0, 65)] * ram.RAM_LEDS_PER, 'its own brightness setting stays')


class RamWorker(unittest.TestCase):
    """ram.run itself, with stand-in sticks and a made-up PC's word for them (the worker lights
    no stand-in without it: tests/test_ram.py), on the real clock."""

    def test_the_worker_turns_the_sticks_within_the_fans_fade_and_back(self):
        state, telemetry, stop = State(None), Telemetry(), StopEvent()
        state.controls({'scene': 'ember'})
        made = []

        def sticks():
            made.append(Sticks())
            return made[-1]
        with patch.object(ram, 'ENEDirect', sticks), patch.object(ram, 'word', lambda: RAM), \
                patch.object(ram, 'night_now', return_value=False), \
                patch.object(ram, 'print', lambda *_, **__: None, create=True):
            worker = threading.Thread(target=ram.run, args=(stop, state, telemetry), daemon=True)
            worker.start()
            try:
                wait(0.5)
                live = made[0]
                self.assertEqual({color[2] for dev in (0, 1) for color in live.shown[dev]}, {0}, 'ember has no blue')
                chose = time.monotonic()
                telemetry.playing = playing(('color', (0, 60, 255)), 'ember')
                wait(IN + 0.35)
                held = [(0, 60, 255)] * ram.RAM_LEDS_PER
                self.assertEqual([live.shown[0], live.shown[1]], [held, held])
                first = next(at for at, _, colors in live.writes if at >= chose)
                self.assertLess(first - chose, 0.25, 'seen within a tick or two, not after a dwell')
                wait(1.5)                           # swaps go on underneath: nothing of them shows
                self.assertEqual([live.shown[0], live.shown[1]], [held, held])
                telemetry.playing = playing(None, 'ember')
                wait(REST + OUT + 0.9)              # the rest, the fade, and a swap that may be crossing
                for dev in (0, 1):
                    for color in live.shown[dev]:
                        self.assertEqual(color[2], 0, 'ember has no blue: the colour is gone')
            finally:
                stop.set()
                worker.join(5)
        self.assertFalse(worker.is_alive())


class BoardFollows(unittest.TestCase):
    def wanted(self, state, held, dim=1.0):
        return case_strip.board_wanted(state, state.view(), 50.0, dim, lambda t: (10.0, 200.0, 90.0), held)

    def test_all_three_sections_stand_steady_in_the_colour(self):
        state = State(None)
        state.controls({'scene': 'beads'})
        programmes, delays = self.wanted(state, (255.0, 160.0, 0.0))
        self.assertEqual(programmes, [board.steady((255, 160, 0))] * board.LEDS)
        self.assertEqual(delays, board.TOGETHER)
        self.assertEqual(self.wanted(state, None)[0][0][0], 'fade', 'nothing held: the theme')

    def test_the_night_rule_and_the_boards_own_brightness_stay(self):
        state = State(None)
        state.lighting({'board': {'mode': 'scene', 'brightness_percent': 50}})
        programmes, _ = self.wanted(state, (255.0, 0.0, 130.0), case_strip.NIGHT_DIM)
        k = case_strip.NIGHT_DIM * 0.5
        self.assertEqual(programmes, [board.steady((255 * k, 0, 130 * k))] * board.LEDS)

    def test_colours_set_through_the_api_are_left_alone(self):
        state = State(None)
        pixels = [[255, 0, 0], [9, 8, 7], [6, 5, 4]]
        state.lighting({'board': {'mode': 'pixels', 'pixels': pixels}})
        programmes, _ = self.wanted(state, (0.0, 255.0, 0.0))
        self.assertEqual(programmes, [board.steady(color) for color in pixels])

    def test_the_boards_lag_is_shorter_than_half_a_fade(self):
        # decided that much ahead, it must still fall inside the fans' fade
        self.assertLess(case_strip.BOARD_LAG, IN / 2)
        self.assertLess(case_strip.BOARD_LAG, REST + OUT / 2)


class Chip:
    """Records what the strip's worker sends, in order."""

    def __init__(self, *_, **__):
        self.calls = []

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.calls.append((name, args, kwargs))
        return call

    def clear_slots(self, slots, gap=0):
        self.calls.append(('clear_slots', (tuple(slots),), {}))

    def board_effects(self):
        return [(args, kwargs) for name, args, kwargs in self.calls if name == 'effect' and args[0] in it8297.BOARD_SLOTS]


class BoardWorker(unittest.TestCase):
    """case_strip.run with a recorder for the chip."""

    def test_the_sections_take_the_colour_the_strip_keeps_the_theme_and_off_gives_the_theme_back(self):
        state, telemetry, stop = State(None), Telemetry(), StopEvent()
        state.controls({'scene': 'ember'})
        chips = []

        def chip(*_, **__):
            chips.append(Chip())
            return chips[-1]
        with patch.object(case_strip, 'IT8297', chip), patch.object(case_strip.time, 'sleep'), \
                patch.object(case_strip, 'night_now', return_value=False), \
                patch.object(case_strip, 'print', lambda *_, **__: None, create=True):
            worker = threading.Thread(target=case_strip.run, args=(stop, state, telemetry), daemon=True)
            worker.start()
            try:
                wait(1.0)
                live = chips[0]
                themed = len(live.board_effects())
                self.assertEqual([args[1] for args, _ in live.board_effects()], [it8297.EFFECT_PULSE] * 3, "ember's fades")
                strip_before = len([1 for name, _, _ in live.calls if name == 'strip_data'])
                telemetry.playing = playing(('color', (140, 0, 255)), 'ember')
                wait(IN + 0.5)
                held = live.board_effects()[themed:]
                self.assertEqual(held, [((slot, it8297.EFFECT_STATIC), {'color': (140, 0, 255)}) for slot in it8297.BOARD_SLOTS])
                self.assertEqual(telemetry.outputs()['board']['rendered_colors'], [[140, 0, 255]] * 3)
                strip = [args[1] for name, args, _ in live.calls if name == 'strip_data'][strip_before:]
                self.assertTrue(strip, 'the strip goes on')
                for frame in strip:
                    self.assertNotIn((140, 0, 255), [tuple(color) for color in frame], 'and keeps the theme')
                telemetry.playing = playing(('color', (255, 0, 0)), 'ember')
                wait(0.6)
                self.assertEqual(live.board_effects()[themed + 3:],
                                 [((slot, it8297.EFFECT_STATIC), {'color': (255, 0, 0)}) for slot in it8297.BOARD_SLOTS])
                telemetry.playing = playing(None, 'ember')
                wait(REST + OUT + 0.6)
                back = live.board_effects()[themed + 6:]
                self.assertEqual([args for args, _ in back], [(slot, it8297.EFFECT_PULSE) for slot in it8297.BOARD_SLOTS])
            finally:
                stop.set()
                worker.join(5)
        self.assertFalse(worker.is_alive())


if __name__ == '__main__':
    unittest.main()
