"""The board's own lights: which packets go to the chip, when, and in what order.

No test here opens the real chip: every one hands the code a recorder."""
import random
import threading
import time
import unittest
from unittest.mock import patch

from ledlab import board, case_strip, it8297
from ledlab.app import StopEvent
from ledlab.lighting_layout import describe
from ledlab.state import LIGHTS, State
from ledlab.telemetry import Telemetry

wait = time.sleep                # the real one: the tests below silence the code's own pacing
ALL = sum(1 << slot for slot in it8297.BOARD_SLOTS)
# The longest pass of the strip's worker outside its minute, on the made-up clock: its
# 0.03 s wait, then the strip's whole frame of 64 lights and a frame of 19, five packets
# of 0.025 s each, 0.155 s in all. A section's packet goes in the first pass after its
# time has come.
PASS = 0.16


class Chip:
    """Records what the worker and `Board` send, in order."""

    def __init__(self, *_, **__):
        self.calls = []

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.calls.append((name, args, kwargs))
        return call

    def named(self, name):
        return [(args, kwargs) for called, args, kwargs in self.calls if called == name]

    def clear_slots(self, slots, gap=0):        # no pacing in a test
        self.calls.append(('clear_slots', (tuple(slots),), {}))

    def board_effects(self):
        return [(args, kwargs) for args, kwargs in self.named('effect') if args[0] in it8297.BOARD_SLOTS]


def static(slot, color):
    return ((slot, it8297.EFFECT_STATIC), {'color': color})


def fading(slot, programme):
    _, color, up, down, held, floor = programme
    return ((slot, it8297.EFFECT_PULSE), {'color': color, 'p0': up, 'p1': down, 'p2': held, 'floor': floor})


def steady(*colors):
    return [board.steady(color) for color in colors]


class BoardPackets(unittest.TestCase):
    def setUp(self):
        sleeping = patch.object(board.time, 'sleep')
        sleeping.start()
        self.addCleanup(sleeping.stop)
        self.chip = Chip()
        self.board = board.Board(self.chip)

    def test_the_light_is_top_left_bottom_left_bottom_right(self):
        self.assertEqual(LIGHTS['board'], board.LEDS)
        self.assertEqual(board.LED_NAMES, ('top left', 'bottom left', 'bottom right'))
        self.assertEqual(it8297.BOARD_SLOTS, (it8297.SLOT_COVER, it8297.SLOT_LEFT, it8297.SLOT_RIGHT))
        self.assertEqual(describe('board', LIGHTS['board'])['led_names'], list(board.LED_NAMES))
        self.assertNotIn('led_names', describe('board', 8), 'a count the names do not cover stays generic')

    def test_claim_empties_the_slots_before_anything_else(self):
        """Until its slots are emptied the chip runs its own cycle over what a slot is sent."""
        self.board.claim()
        names = [name for name, _, _ in self.chip.calls]
        self.assertEqual(names[:2], ['clear_slots', 'apply'])
        self.assertEqual(self.chip.named('clear_slots')[0][0], (tuple(range(7)),))
        self.assertNotIn(it8297.HDR_STRIP, range(7), 'the strip\'s slot is its worker\'s')
        self.assertEqual(self.chip.named('beat'), [((False,), {})])
        self.assertTrue(self.board.ours)

    def test_nothing_is_sent_before_the_claim(self):
        self.board.show(0.0, steady((1, 2, 3), (1, 2, 3), (1, 2, 3)))
        self.assertFalse(self.board.step(0.0))
        self.assertEqual(self.chip.calls, [])

    def test_steady_colours_are_three_effects_and_one_apply_naming_them(self):
        self.board.claim()
        self.chip.calls.clear()
        self.board.show(0.0, steady((1, 2, 3), (4, 5, 6), (7, 8, 9)))
        self.board.flush()
        self.assertEqual([name for name, _, _ in self.chip.calls], ['effect', 'effect', 'effect', 'apply'])
        self.assertEqual(self.chip.named('effect'), [static(it8297.SLOT_COVER, (1, 2, 3)),
                                                     static(it8297.SLOT_LEFT, (4, 5, 6)),
                                                     static(it8297.SLOT_RIGHT, (7, 8, 9))])
        self.assertEqual(self.chip.named('apply'), [((ALL,), {})])
        self.assertEqual(self.board.picture(0.0), [(1, 2, 3), (4, 5, 6), (7, 8, 9)])

    def test_only_the_steady_colour_that_changed_is_sent(self):
        self.board.claim()
        self.board.show(0.0, steady((1, 2, 3), (4, 5, 6), (7, 8, 9)))
        self.board.flush()
        self.chip.calls.clear()
        self.board.show(1.0, steady((1, 2, 3), (4, 5, 6), (7, 8, 9)))
        self.assertFalse(self.board.step(1.0), 'the same picture again sends nothing')
        self.board.show(2.0, steady((1, 2, 3), (4, 5, 6), (9, 9, 9)))
        self.board.flush()
        self.assertEqual(self.chip.named('effect'), [static(it8297.SLOT_RIGHT, (9, 9, 9))])
        self.assertEqual(self.chip.named('apply'), [((1 << it8297.SLOT_RIGHT,), {})])

    def test_one_step_is_one_section_and_a_new_picture_waits_for_the_last(self):
        self.board.claim()
        self.chip.calls.clear()
        self.board.show(0.0, steady((1, 1, 1), (2, 2, 2), (3, 3, 3)))
        self.assertFalse(self.board.due(10.0), 'packets of the last picture still wait')
        self.assertTrue(self.board.step(0.0))
        self.assertEqual(len(self.chip.calls), 1)
        self.board.show(10.0, steady((8, 8, 8), (8, 8, 8), (8, 8, 8)))
        self.board.flush()
        self.assertEqual(len(self.chip.named('effect')), 3, 'the picture offered meanwhile was not taken')

    def test_a_picture_is_looked_at_no_faster_than_the_period(self):
        self.board.claim()
        self.board.show(0.0, steady((1, 1, 1), (1, 1, 1), (1, 1, 1)))
        self.board.flush()
        self.assertFalse(self.board.due(board.PERIOD / 2))
        self.assertTrue(self.board.due(board.PERIOD))

    def test_forget_sends_steady_colours_again(self):
        self.board.claim()
        self.board.show(0.0, steady((1, 1, 1), (1, 1, 1), (1, 1, 1)))
        self.board.flush()
        self.chip.calls.clear()
        self.board.forget(60.0)
        self.board.show(60.0, steady((1, 1, 1), (1, 1, 1), (1, 1, 1)))
        self.board.flush()
        self.assertEqual([name for name, _, _ in self.chip.calls], ['effect', 'effect', 'effect', 'apply'])

    def test_release_puts_all_three_back_on_the_chips_cycle(self):
        self.board.claim()
        self.board.show(0.0, steady((1, 1, 1), (1, 1, 1), (1, 1, 1)))
        self.chip.calls.clear()
        self.board.release()
        self.assertEqual([args[0] for args, _ in self.chip.named('colorcycle')], list(it8297.BOARD_SLOTS))
        self.assertEqual(self.chip.named('apply'), [((ALL,), {})])
        self.assertFalse(self.board.ours)
        self.assertFalse(self.board.step(1e9), 'what waited for the chip is dropped')

    def test_colours_are_whole_numbers_in_range(self):
        self.assertEqual(board.steady((300.7, -4, 12.9)), ('steady', (255, 0, 12)))
        self.assertEqual(board.fade((1.5, 2.5, 3.5), 1600.0, 1200.9), ('fade', (1, 2, 3), 1600, 1200, 200, 0))

    # ---- fades the chip runs by itself

    def test_a_fade_goes_with_its_times_and_its_own_apply(self):
        self.board.claim()
        self.chip.calls.clear()
        glow = board.fade((10, 200, 30), 1600, 1400, 200, 70)
        self.board.show(0.0, [glow, board.steady((0, 0, 0)), board.steady((0, 0, 0))])
        self.board.flush()
        self.assertEqual(self.chip.named('effect')[0], fading(it8297.SLOT_COVER, glow))
        self.assertEqual([args for args, _ in self.chip.named('apply')],
                         [(1 << slot,) for slot in it8297.BOARD_SLOTS],
                         'each section with its own apply, which is believed to leave the others running (it8297.py)')

    def test_a_running_fade_is_not_sent_again_by_another_look(self):
        """A fade is believed to start over whenever it is sent (it8297.py)."""
        self.board.claim()
        look = [board.fade((10, 200, 30), 1600, 1600)] * 3
        self.board.show(0.0, look)
        self.board.flush()
        self.chip.calls.clear()
        for n in range(1, 2000):
            self.board.show(n * board.PERIOD, look)
            self.assertFalse(self.board.step(n * board.PERIOD))
        self.assertEqual(self.chip.calls, [])

    def steps(self, start, end, every=0.01):
        """Step the board every `every` s from `start` to before `end`, as the worker
        does once a pass: (time, slot, the masks of the applies with it) for each
        section's packet sent."""
        went, now = [], start
        while now < end:
            before = len(self.chip.calls)
            self.board.step(now)
            calls = self.chip.calls[before:]
            masks = [with_it[0] for called, with_it, _ in calls if called == 'apply']
            went += [(now, args[0], masks) for name, args, _ in calls if name == 'effect']
            now = round(now + every, 6)
        return went

    def test_forget_sends_each_fade_again_once_as_its_own_cycle_starts_over(self):
        """The worker's minute: the chip cannot be read and drops a packet now and
        then. A fade is believed to start over whenever it is sent, so it goes again
        at a moment its own cycle starts over anyway, counted from when it went, by
        itself with its own apply, and no sooner than LEAD."""
        self.board.claim()
        looks = [board.fade((10, 200, 30), 1600, 1600), board.fade((200, 10, 30), 1400, 1400),
                 board.fade((30, 10, 200), 600, 1600)]
        self.board.show(100.0, looks, (0.0, 0.0, 0.3))
        first = {slot: at for at, slot, _ in self.steps(100.0, 101.0)}
        self.assertEqual(sorted(first), sorted(it8297.BOARD_SLOTS))
        self.chip.calls.clear()
        self.board.forget(160.0)
        self.assertTrue(self.board.due(160.0 + board.PERIOD), 'a fade waiting to go again holds no picture up')
        again = self.steps(160.0, 175.0)
        self.assertEqual(sorted(slot for _, slot, _ in again), sorted(it8297.BOARD_SLOTS), 'each once')
        went = {slot: (at, masks) for at, slot, masks in again}
        for slot, (_, _, up, down, held, _) in zip(it8297.BOARD_SLOTS, looks):
            (at, masks), cycle = went[slot], (up + held + down) / 1000
            self.assertEqual(masks, [1 << slot])
            self.assertGreaterEqual(at, 160.0 + board.LEAD)
            self.assertLess(at, 160.0 + board.LEAD + cycle + 0.01)
            into = (at - first[slot] + 1e-9) % cycle
            self.assertLess(into, 0.01 + 1e-6, f'slot {slot} went again {into:.3f} s into a cycle')

    def test_a_new_picture_takes_the_place_of_a_fade_waiting_to_go_again(self):
        self.board.claim()
        self.board.show(0.0, [board.fade((10, 200, 30), 1600, 1600)] * 3)
        self.steps(0.0, 1.0)
        self.chip.calls.clear()
        self.board.forget(60.0)
        self.board.show(60.0, steady((1, 1, 1), (2, 2, 2), (3, 3, 3)))
        self.steps(60.0, 70.0)
        self.assertEqual(self.chip.named('effect'), [static(it8297.SLOT_COVER, (1, 1, 1)),
                                                     static(it8297.SLOT_LEFT, (2, 2, 2)),
                                                     static(it8297.SLOT_RIGHT, (3, 3, 3))])

    def test_forget_leaves_a_section_whose_fade_still_waits_to_go(self):
        self.board.claim()
        drop = board.fade((0, 0, 255), 600, 1600)
        self.board.show(100.0, [drop] * 3, (0.0, 0.8, 1.6))
        self.board.step(100.0)
        self.board.forget(100.1)                  # the minute falls while the drop is on its way
        went = self.steps(100.01, 103.0)
        self.assertEqual([(round(at, 2), slot) for at, slot, _ in went],
                         [(100.8, it8297.SLOT_LEFT), (101.6, it8297.SLOT_RIGHT), (102.4, it8297.SLOT_COVER)],
                         'the two still waiting go once, at their times; the first again as its cycle starts over')

    def test_sections_start_at_their_own_times_in_that_order(self):
        self.board.claim()
        self.chip.calls.clear()
        drop = board.fade((0, 0, 255), 600, 1600)
        self.board.show(100.0, [drop, drop, drop], (0.0, 0.8, 1.6))
        self.assertTrue(self.board.step(100.0))
        self.assertFalse(self.board.step(100.5), 'the second waits for its time')
        self.assertTrue(self.board.step(100.8))
        self.assertFalse(self.board.step(101.5))
        self.assertTrue(self.board.step(101.6))
        self.assertEqual([args[0] for args, _ in self.chip.named('effect')], list(it8297.BOARD_SLOTS))
        self.assertTrue(self.board.due(101.6 + board.PERIOD))

    def test_a_change_of_look_sends_all_three_again(self):
        self.board.claim()
        self.board.show(0.0, [board.fade((10, 200, 30), 1600, 1600)] * 3)
        self.board.flush()
        self.chip.calls.clear()
        self.board.show(5.0, steady((1, 1, 1), (2, 2, 2), (3, 3, 3)))
        self.board.flush()
        self.assertEqual(len(self.chip.named('effect')), 3)

    def test_the_colour_reported_for_a_fade_follows_its_times(self):
        glow = board.fade((200, 100, 0), 1000, 1000, 200, 0)
        self.assertEqual(board.level(glow, 0.0), 0.0)
        self.assertAlmostEqual(board.level(glow, 0.5), 0.5)
        self.assertEqual(board.level(glow, 1.1), 1.0)
        self.assertAlmostEqual(board.level(glow, 1.7), 0.5)
        self.assertAlmostEqual(board.level(glow, 2.2 + 0.5), 0.5, msg='and round again')
        self.assertAlmostEqual(board.level(board.fade((1, 1, 1), 1000, 1000, 200, 255), 0.0), 1.0)
        self.assertEqual(board.level(board.steady((1, 1, 1)), 123.0), 1.0)
        self.board.claim()
        self.board.show(10.0, [glow] * 3)
        self.board.flush()
        self.assertEqual(self.board.picture(10.5), [(100, 50, 0)] * 3)

    # ---- what the themes ask for

    def test_each_theme_has_fades_of_its_own_none_slower_than_those_seen(self):
        """Fades longer than 1,600 ms have not been seen to work, and of those
        shorter only firefly's have been seen at all (docs/HARDWARE.md)."""
        from ledlab.anims import scene_palette
        seen = {}
        for scene in ('ember', 'beads', 'firefly'):
            programmes, delays = board.look(scene, 12.0, 1.0, scene_palette(scene))
            seen[scene] = (programmes, delays)
            with self.subTest(scene=scene):
                self.assertEqual(len(programmes), board.LEDS)
                self.assertEqual(len(delays), board.LEDS)
                for kind, color, up, down, held, floor in programmes:
                    self.assertEqual(kind, 'fade')
                    self.assertTrue(0 < up <= 1600 and 0 < down <= 1600, 'longer ones have not been seen to work')
                    self.assertEqual(held, 200)
                    self.assertTrue(0 <= floor <= 255)
                    self.assertGreater(max(color), 150)
                self.assertEqual(board.look(scene, 999.0, 1.0, scene_palette(scene)), (programmes, delays),
                                 'a theme\'s fades do not change with the time, or they would keep starting over')
        self.assertEqual(len({str(value) for value in seen.values()}), 3)
        paces = [(up, down) for _, _, up, down, _, _ in seen['firefly'][0]]
        self.assertEqual(len(set(paces)), 3, 'three fireflies, three paces')
        self.assertEqual(sorted(paces), [(1200, 1200), (1400, 1400), (1600, 1600)],
                         'the fades seen to run on a real board (docs/HARDWARE.md says firefly\'s are those)')
        self.assertEqual({floor for *_, floor in seen['firefly'][0]}, {0})
        self.assertEqual(seen['firefly'][1], board.TOGETHER)
        swells = {(up, held, down) for _, _, up, down, held, _ in seen['beads'][0]}
        self.assertEqual(len(swells), 1, 'one drop, the same on all three')
        third = sum(swells.pop()) / 1000 / 3
        for n, delay in enumerate(seen['beads'][1]):
            self.assertAlmostEqual(delay, n * third, msg='top left first, then down the board, a third of a round apart')
        self.assertGreater(min(floor for *_, floor in seen['ember'][0]), 0,
                           'coals meant never to go out: a floor, believed and not seen (it8297.py)')

    def test_a_theme_is_dimmer_at_night(self):
        from ledlab.anims import scene_palette
        for scene in ('ember', 'beads', 'firefly', 'theme'):
            day, _ = board.look(scene, 12.0, 1.0, scene_palette(scene))
            night, _ = board.look(scene, 12.0, case_strip.NIGHT_DIM, scene_palette(scene))
            with self.subTest(scene=scene):
                self.assertTrue(all(n <= d for dp, np_ in zip(day, night) for d, n in zip(dp[1], np_[1])))
                self.assertLess(sum(sum(p[1]) for p in night), sum(sum(p[1]) for p in day))

    def test_other_scenes_are_steady_and_move_in_small_steps(self):
        """Sent a few times a second from here: a step must not show as a jump."""
        from ledlab.anims import scene_palette
        pal, worst = scene_palette('theme'), 0
        before, delays = board.look('theme', 0.0, 1.0, pal)
        self.assertEqual(delays, board.TOGETHER)
        for n in range(1, 2000):
            after, _ = board.look('theme', n * board.PERIOD, 1.0, pal)
            self.assertTrue(all(p[0] == 'steady' for p in after))
            worst = max(worst, max(abs(a - b) for pa, pb in zip(before, after) for a, b in zip(pa[1], pb[1])))
            before = after
        self.assertLessEqual(worst, 6)


class DriverPackets(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.dev = object.__new__(it8297.IT8297)
        self.dev._feature = lambda payload: self.sent.append(bytes(payload))
        sleeping = patch.object(it8297.time, 'sleep')
        sleeping.start()
        self.addCleanup(sleeping.stop)

    def test_emptying_slots_sends_an_all_zero_effect_to_each(self):
        self.dev.clear_slots(range(7))
        self.assertEqual([packet[:4] for packet in self.sent],
                         [bytes((it8297.REPORT_ID, 0x20 + slot, 0, 0)) for slot in range(7)])

    def test_a_steady_colour_names_its_slot_and_packs_blue_green_red(self):
        self.dev.effect(it8297.SLOT_LEFT, it8297.EFFECT_STATIC, color=(0x11, 0x22, 0x33))
        packet = self.sent[0]
        self.assertEqual(packet[:2], bytes((it8297.REPORT_ID, 0x20 + it8297.SLOT_LEFT)))
        self.assertEqual(int.from_bytes(packet[2:6], 'little'), 1 << it8297.SLOT_LEFT)
        self.assertEqual(packet[11], it8297.EFFECT_STATIC)
        self.assertEqual(packet[12], 255, 'full brightness: the colour carries the level')
        self.assertEqual(packet[14:17], bytes((0x33, 0x22, 0x11)))

    def test_the_strip_keeps_its_own_engine_bit_and_sends_no_apply(self):
        """The strip's lights take data as it arrives; an apply would reach the board's slots too."""
        self.assertEqual(it8297.STRIP_MASK, 0x01)
        self.dev.strip_data(it8297.HDR_STRIP_DATA, [(1, 2, 3)] * 64)
        self.assertEqual([packet[1] for packet in self.sent], [it8297.HDR_STRIP_DATA] * 4)
        self.assertEqual([int.from_bytes(packet[2:4], 'little') for packet in self.sent], [0, 57, 114, 171])
        self.assertEqual(self.sent[0][5:8], bytes((2, 1, 3)), 'green, red, blue on the wire')

    def test_beat_off(self):
        self.dev.beat(False)
        self.assertEqual(self.sent[0][:4], bytes((it8297.REPORT_ID, 0x31, 0, 0)))


class WorkerSendsForBoth(unittest.TestCase):
    """`case_strip.run` with a recorder for the chip."""

    def run_worker(self, state, seconds, during=None):
        chips = []

        def chip(*args, **kwargs):
            chips.append(Chip())
            return chips[-1]
        telemetry, stop = Telemetry(), StopEvent()
        with patch.object(case_strip, 'IT8297', chip), patch.object(case_strip.time, 'sleep'), \
                patch('builtins.print'):
            worker = threading.Thread(target=case_strip.run, args=(stop, state, telemetry), daemon=True)
            worker.start()
            wait(seconds)
            if during:
                during(telemetry)
                wait(seconds)
            outputs = telemetry.outputs()
            stop.set()
            worker.join(5)
        self.assertFalse(worker.is_alive())
        return chips, outputs

    def test_the_board_is_claimed_painted_and_reported(self):
        state = State(None)
        state.controls({'scene': 'theme'})
        chips, outputs = self.run_worker(state, 1.0)
        live, last = chips[0], chips[-1]
        # the engine mask stays the strip's bit: the chip's engine paints the board's sections
        self.assertEqual({args[0] for args, _ in live.named('builtin_mask')}, {it8297.STRIP_MASK})
        self.assertTrue(live.named('strip_data'))
        self.assertEqual({args[0] for args, _ in live.board_effects()}, set(it8297.BOARD_SLOTS))
        first = next(i for i, (name, args, _) in enumerate(live.calls) if name == 'effect' and args[0] in it8297.BOARD_SLOTS)
        self.assertIn('clear_slots', [name for name, _, _ in live.calls[:first]])
        self.assertEqual(outputs['board']['status'], 'ok')
        self.assertEqual(len(outputs['board']['rendered_colors']), LIGHTS['board'])
        self.assertEqual(outputs['case-strip']['status'], 'ok')
        # stopping hands the strip and the board back
        self.assertEqual(last.named('builtin_mask'), [((0x00,), {})])
        self.assertEqual([args[0] for args, _ in last.named('colorcycle')], [it8297.HDR_STRIP, *it8297.BOARD_SLOTS])

    def test_a_pixel_setting_reaches_the_chip(self):
        state = State(None)
        pixels = [[255, 0, 0], [9, 8, 7], [6, 5, 4]]
        state.lighting({'board': {'mode': 'pixels', 'pixels': pixels}})
        chips, outputs = self.run_worker(state, 1.0)
        self.assertEqual(outputs['board']['rendered_colors'], pixels)
        self.assertEqual(chips[0].board_effects(), [static(it8297.SLOT_COVER, (255, 0, 0)),
                                                    static(it8297.SLOT_LEFT, (9, 8, 7)),
                                                    static(it8297.SLOT_RIGHT, (6, 5, 4))])
        self.assertIn(((ALL,), {}), chips[0].named('apply'))

    def test_off_is_black_on_all_three(self):
        state = State(None)
        state.lighting({'board': {'mode': 'off'}})
        chips, outputs = self.run_worker(state, 1.0)
        self.assertEqual(outputs['board']['rendered_colors'], [[0, 0, 0]] * 3)
        self.assertEqual([kwargs['color'] for _, kwargs in chips[0].board_effects()], [(0, 0, 0)] * 3)

    def test_onboard_hands_the_board_back_and_scene_takes_it_again(self):
        state = State(None)
        state.controls({'scene': 'theme'})
        state.lighting({'board': {'mode': 'onboard'}})
        seen = {}
        with patch.object(board.Board, 'claim', autospec=True, side_effect=board.Board.claim) as claim:
            def take_back(telemetry):
                seen['handed'] = telemetry.outputs()['board']
                seen['claims'] = claim.call_count
                state.lighting({'board': {'mode': 'scene'}})
            chips, outputs = self.run_worker(state, 1.0, take_back)
        self.assertEqual(seen['handed']['status'], 'unavailable')
        self.assertEqual(seen['handed']['reason'], case_strip.ONBOARD_REASON)
        self.assertEqual(seen['claims'], 0, 'while handed back the app leaves the sections alone')
        self.assertEqual(claim.call_count, 1)
        self.assertEqual(outputs['board']['status'], 'ok')
        self.assertEqual({args[0] for args, _ in chips[0].board_effects()}, set(it8297.BOARD_SLOTS))


class Clock:
    """A made-up time.monotonic: it moves only when the code sleeps or waits."""

    def __init__(self, now=1000.0):
        self.now = now

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class Until:
    """The worker's stop on the made-up clock: each wait moves the clock on, and it
    is set once `end` has come."""

    def __init__(self, clock, end):
        self.clock, self.end = clock, end

    def __bool__(self):
        return self.clock.now >= self.end

    def wait(self, seconds):
        self.clock.now += seconds
        return bool(self)


class PacedChip(Chip):
    """A recorder on the made-up clock, paced as it8297.py paces the real chip: a
    strip packet of 19 lights takes 0.025 s, the engine mask 0.05 s, emptying a slot
    the gap it is given. It keeps what each of the board's slots shows: an effect
    packet puts a programme in its slot, and an apply naming the slot puts it on show
    (`shown`: slot, programme, time). `lose(name, args)` says which packets it drops,
    as the real chip now and then does (`lost`: name, args, time)."""

    def __init__(self, clock, lose=None):
        super().__init__()
        self.clock, self.lose = clock, lose or (lambda name, args: False)
        self.held, self.shown, self.lost = {}, [], []

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            if self.lose(name, args):
                self.lost.append((name, args, self.clock.now))
                return
            if name == 'effect':
                self.held[args[0]] = (args[1], kwargs.get('color'), kwargs.get('p0', 0), kwargs.get('p1', 0),
                                      kwargs.get('p2', 0), kwargs.get('floor', 0))
            elif name == 'apply':
                mask = args[0] if args else 0xFF
                self.shown += [(slot, self.held.get(slot), self.clock.now)
                               for slot in it8297.BOARD_SLOTS if mask >> slot & 1]
            elif name == 'builtin_mask':
                self.clock.sleep(0.05)
        return call

    def clear_slots(self, slots, gap=0.03):
        self.calls.append(('clear_slots', (tuple(slots),), {}))
        for slot in slots:
            self.held.pop(slot, None)
            self.clock.sleep(gap)

    def strip_data(self, data_id, colors):
        for _ in range(0, len(colors), case_strip.PACKET_LEDS):
            self.calls.append(('strip_data', (data_id,), {}))
            self.clock.sleep(0.025)

    def fades(self, slot):
        """(programme, time) for each fade put on show in a board slot."""
        return [(programme, at) for shown_in, programme, at in self.shown
                if shown_in == slot and programme is not None and programme[0] == it8297.EFFECT_PULSE]


def first(name, slot):
    """A `lose` for PacedChip: the first packet `name` to `slot` never arrives."""
    gone = []

    def lose(called, args):
        if called == name and args[0] == slot and not gone:
            gone.append(args)
            return True
        return False
    return lose


class WorkerOnAMadeUpClock(unittest.TestCase):
    """`case_strip.run` in the test's own thread on a made-up clock: the worker's
    sleeps and waits move the clock, the chip is paced as the real one and the
    strip's dice are seeded, so every packet has the time it went and nothing
    waits for real."""

    def run_worker(self, state, seconds, lose=None):
        clock, chips, telemetry = Clock(), [], Telemetry()

        def chip(*_, **__):
            chips.append(PacedChip(clock, lose))
            return chips[-1]
        with patch.object(case_strip, 'IT8297', chip), patch.object(case_strip, 'time', clock), \
                patch.object(board, 'time', clock), patch.object(case_strip, 'night_now', return_value=False), \
                patch.object(case_strip, 'rng', random.Random(8297)), patch('builtins.print'):
            case_strip.run(Until(clock, clock.now + seconds), state, telemetry)
        return chips[0], telemetry.outputs()

    def scene(self, name):
        state = State(None)
        state.controls({'scene': name})
        return state

    def test_beads_starts_each_section_a_third_of_a_round_after_the_one_before(self):
        """Beads' drop passes down the board: top left, bottom left, bottom right, each
        a third of a round of the swell after the one before, once each."""
        live, outputs = self.run_worker(self.scene('beads'), 8.0)
        firsts = [live.fades(slot) for slot in it8297.BOARD_SLOTS]
        self.assertEqual([len(sent) for sent in firsts], [1, 1, 1], 'once each, and not again while they run')
        swells = {programme[2:5] for (programme, _), in firsts}
        self.assertEqual(len(swells), 1, 'one drop, the same swell on all three')
        up, down, held = swells.pop()
        third = (up + held + down) / 1000 / 3
        (_, top), = firsts[0]
        for n, ((_, at),) in enumerate(firsts):
            self.assertAlmostEqual(at - top, n * third, delta=PASS,
                                   msg=f'{board.LED_NAMES[n]} {at - top:.3f} s after the top left')
        self.assertEqual(outputs['board']['status'], 'ok')
        self.assertEqual(len(outputs['board']['rendered_colors']), LIGHTS['board'])
        for name, args, _ in live.calls:
            if name == 'apply' and args and args[0] != 1 << it8297.HDR_STRIP:
                self.assertIn(args[0], [1 << slot for slot in it8297.BOARD_SLOTS], 'each section its own apply')

    def test_each_fade_goes_again_every_minute_as_its_own_cycle_starts_over(self):
        """A fade the chip lost must come back, as a steady colour does, so each goes
        again once a minute; and a fade is believed to start over whenever it is sent,
        so it goes as its own cycle starts over anyway, never in the middle of one."""
        for scene in sorted(board.LOOKS):
            with self.subTest(scene=scene):
                live, _ = self.run_worker(self.scene(scene), 200.0)
                for slot in it8297.BOARD_SLOTS:
                    sent = live.fades(slot)
                    (programme,) = {programme for programme, _ in sent}
                    cycle = sum(programme[2:5]) / 1000
                    times = [at for _, at in sent]
                    self.assertGreaterEqual(len(times), 4, 'the first, then once a minute')
                    for before, after in zip(times, times[1:]):
                        self.assertLess(after - before, 60.0 + board.LEAD + cycle + PASS, 'about a minute apart')
                        into = (after - before + 1e-9) % cycle
                        self.assertLess(into, PASS, f'slot {slot}: {after - before:.3f} s after the last, '
                                                    f'{into:.3f} s into a cycle of {cycle} s')

    def test_a_lost_fade_is_back_within_about_a_minute_as_a_lost_steady_colour_is(self):
        """The chip drops a packet now and then and cannot be read back: what it
        lost is sent again within about a minute, a fade as a steady colour."""
        pixels = [[255, 0, 0], [9, 8, 7], [6, 5, 4]]
        for scene, setting in (('firefly', None), ('firefly', {'mode': 'pixels', 'pixels': pixels})):
            with self.subTest(setting=setting):
                state = self.scene(scene)
                if setting:
                    state.lighting({'board': setting})
                live, _ = self.run_worker(state, 90.0, first('effect', it8297.SLOT_LEFT))
                (_, _, dropped), = live.lost
                shown = [(programme, at) for slot, programme, at in live.shown if slot == it8297.SLOT_LEFT and at >= dropped]
                self.assertIsNone(shown[0][0], 'the apply after it showed nothing new')
                back = next((at for programme, at in shown if programme is not None), None)
                self.assertIsNotNone(back, 'never sent again')
                kind, _, up, down, held, _ = next(programme for programme, _ in shown if programme is not None)
                # the worker's minute; then a fade as its own cycle starts over, a steady
                # colour with the rest of its picture, three packets a pass apart
                then = board.LEAD + (up + held + down) / 1000 + PASS if kind == it8297.EFFECT_PULSE else 3 * PASS
                self.assertLess(back - dropped, 60.0 + then, f'back {back - dropped:.3f} s after it was lost')


if __name__ == '__main__':
    unittest.main()
