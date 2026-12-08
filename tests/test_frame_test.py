"""The frame test's own code, against the two made-up hubs.

It proves that the test draws the real themes, lays a frame onto the hubs as it says,
counts what the hubs acknowledged, keeps the pump and the fans as the keeper does and
hands back. It says nothing of how fast a real hub is: the made-up ones answer at once.
"""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

from ledlab import keeper, linkhub
from test_linkhub import hub_at, made_up_a, made_up_b, questions_between_frames

PATH = Path(__file__).resolve().parents[1] / 'tools' / 'windows' / 'frame_test.py'
spec = importlib.util.spec_from_file_location('frame_test', PATH)
frame_test = importlib.util.module_from_spec(spec)
sys.modules['frame_test'] = frame_test
spec.loader.exec_module(frame_test)

A, B = '7A00MADEUPSERIALOFHUBA0000000041', 'B400MADEUPSERIALOFHUBB00000000D6'


class LayTests(unittest.TestCase):
    def test_a_strand_is_laid_in_order_and_round_again(self):
        strand = bytes(range(12))                                   # four lights
        first, second = frame_test.lay(strand, [3, 3])
        self.assertEqual(first, bytes(range(9)))
        self.assertEqual(second, bytes((9, 10, 11)) + bytes(range(6)))      # the fourth light, then round again

    def test_the_real_hubs_take_364_lights_from_328(self):
        strand = bytes(light % 251 for light in range(328) for _ in range(3))
        a, b = frame_test.lay(strand, [180, 184])
        self.assertEqual((len(a), len(b)), (540, 552))
        self.assertEqual(a + b[:3 * 148], strand)
        self.assertEqual(b[3 * 148:], strand[:3 * 36])

    def test_a_hub_with_fewer_lights_takes_the_strands_start(self):
        self.assertEqual(frame_test.lay(bytes(range(30)), [2]), [bytes(range(6))])


class DrawTests(unittest.TestCase):
    def test_each_theme_is_drawn_by_the_apps_own_scene(self):
        from ledlab import anims
        for name in frame_test.THEMES:
            with self.subTest(theme=name):
                self.assertIn(name, anims.SCENES)
                draw = frame_test.drawer(name)
                frames = [draw(step / 100, 0.01) for step in range(1, 120)]
                self.assertTrue(all(len(frame) == 3 * 328 for frame in frames))
                self.assertTrue(any(frames[-1]), 'nothing is lit after a second')
                self.assertGreater(len(set(frames)), 1, 'the picture never moves')

    def test_the_test_picture_goes_the_same_way(self):
        draw = frame_test.drawer(frame_test.PICTURE)
        self.assertEqual(len(draw(0.0, 0.0)), 3 * 328)
        self.assertNotEqual(draw(0.0, 0.0), draw(1.0, 0.01))


class WaitsTests(unittest.TestCase):
    def test_the_usual_the_longest_and_the_long_ones(self):
        found = frame_test.waits([0.008] * 98 + [0.012, 0.050])
        self.assertEqual(found['usual ms'], 8.0)
        self.assertEqual(found['longest ms'], 50.0)
        self.assertEqual(found['over 20 ms'], 1)
        self.assertEqual(found['99 in 100 under ms'], 50.0)

    def test_nothing_acknowledged_is_nothing_said(self):
        self.assertIsNone(frame_test.waits([]))

    def test_the_waits_are_counted_by_their_length(self):
        self.assertEqual(frame_test.spread([0.0079, 0.0081, 0.016, 0.0492]), {8: 2, 16: 1, 49: 1})


class RunTests(unittest.TestCase):
    def run_test(self, doors, *more):
        said = []
        code = frame_test.main(['--seconds', '0.3', *more], find=lambda: dict.fromkeys(doors),
                               open_door=lambda serial, write=True: doors[serial], say=said.append,
                               stop_keeper=False, listen=0, sleep=lambda seconds: None)
        return code, '\n'.join(said)

    def test_every_theme_reaches_both_hubs_and_both_are_handed_back(self):
        doors = {A: made_up_a(), B: made_up_b()}
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / 'frames.json'
            code, said = self.run_test(doors, '--out', str(out))
            results = json.loads(out.read_text(encoding='utf-8'))
        self.assertEqual(code, 0, said)
        self.assertEqual(list(results['themes']), ['ember', 'beads', 'firefly', 'picture'])
        acknowledged = {short: 0 for short in (linkhub.short(A), linkhub.short(B))}
        for name, theme in results['themes'].items():
            self.assertGreater(theme['drawn'], 0, name)
            for short, hub in theme['hubs'].items():
                self.assertGreater(hub['acknowledged'], 0, (name, short))
                self.assertEqual(hub['refused'], 0, (name, short))
                # every frame drawn ended as acknowledged or as overtaken by a newer one: none is lost at a theme's end
                self.assertEqual(hub['acknowledged'] + hub['overtaken'], theme['drawn'], (name, short))
                acknowledged[short] += hub['acknowledged']
        for serial, lights in ((A, 180), (B, 184)):
            door = doors[serial]
            self.assertEqual(door.mode, 'hardware', 'not handed back')
            self.assertTrue(door.closed)
            self.assertTrue(all(len(frame) == 3 * lights for frame in door.frames))
            self.assertEqual(len(door.frames), acknowledged[linkhub.short(serial)])
        self.assertIn('every hub handed back', said)

    def test_what_a_hub_shows_is_the_theme_laid_on_it(self):
        doors = {A: made_up_a(), B: made_up_b()}
        code, said = self.run_test(doors, '--theme', 'picture')
        self.assertEqual(code, 0, said)
        for door in doors.values():
            self.assertGreater(len(set(door.frames)), 1, 'the picture never moved on the hub')
            self.assertNotEqual(door.frames[-1][:3], door.frames[-1][3:6])      # a wheel of colours, not one colour

    def test_one_hub_can_be_named_and_the_other_is_not_opened(self):
        doors = {A: made_up_a(), B: made_up_b()}
        code, said = self.run_test(doors, '--theme', 'picture', '--hub', 'B400')
        self.assertEqual(code, 0, said)
        self.assertEqual(doors[A].log, [])
        self.assertFalse(doors[A].closed)
        self.assertGreater(len(doors[B].frames), 0)
        self.assertEqual(doors[B].mode, 'hardware')
        # with no coolant to read (the cooler is on the other hub) its fans go loud, as the keeper's would
        self.assertEqual(set(doors[B].speed_writes[-1].values()), {keeper.LOUD})

    def test_the_pump_is_set_first_and_the_fans_as_the_keeper_would(self):
        doors = {A: made_up_a(), B: made_up_b()}
        code, said = self.run_test(doors, '--theme', 'picture')
        self.assertEqual(code, 0, said)
        first = doors[A].speed_writes[0]
        self.assertEqual(first, {13: linkhub.PUMP_USUAL})           # before any fan and any colour
        self.assertLess(doors[A].log.index('speeds'), doors[A].log.index('colours'))
        with hub_at(made_up_a(), pump=linkhub.PUMP_USUAL) as asked:  # what the made-up hub gives as the coolant
            asked.start()
            coolant = asked.table(linkhub.TEMPERATURES)[13]
        fans_a = round(keeper.at(keeper.COOLER_CURVE, coolant))
        fans_b = round(keeper.at(keeper.CASE_CURVE, coolant))
        self.assertEqual(doors[A].speed_writes[-1], {1: fans_a, 2: fans_a, 3: fans_a, 4: fans_a, 13: linkhub.PUMP_USUAL})
        self.assertEqual(set(doors[B].speed_writes[-1].values()), {fans_b})
        self.assertNotIn(linkhub.SUPPLY, doors[A].speed_writes[-1])  # the power supply's own fan is never written

    def test_a_clock_can_set_the_pace(self):
        doors = {A: made_up_a(), B: made_up_b()}
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / 'frames.json'
            code, said = self.run_test(doors, '--theme', 'picture', '--rate', '50', '--out', str(out))
            drawn = json.loads(out.read_text(encoding='utf-8'))['themes']['picture']['drawn']
        self.assertEqual(code, 0, said)
        self.assertLessEqual(drawn, 17)                             # 0.3 s at 50 a second, and one for the start

    def test_the_readings_can_be_further_apart_but_never_so_far_that_the_coolant_is_late(self):
        doors = {A: made_up_a(), B: made_up_b()}
        code, said = self.run_test(doors, '--theme', 'picture', '--keep-every', '0.1')
        self.assertEqual(code, 0, said)
        often = doors[A].log.count('read 21')
        doors = {A: made_up_a(), B: made_up_b()}
        code, said = self.run_test(doors, '--theme', 'picture', '--keep-every', '5')
        self.assertEqual(code, 0, said)
        self.assertEqual(doors[A].log.count('read 21'), 1)          # the one at the take-over
        self.assertGreater(often, 1)
        with self.assertRaises(SystemExit):
            self.run_test({A: made_up_a()}, '--keep-every', '6')

    def test_a_reading_never_puts_more_than_one_question_between_two_frames(self):
        doors = {A: made_up_a(), B: made_up_b()}
        code, said = self.run_test(doors, '--theme', 'picture', '--keep-every', '0.05')
        self.assertEqual(code, 0, said)
        for door in doors.values():
            between = questions_between_frames(door.log)
            self.assertGreater(door.log.count('read 17'), 2, 'the speeds were not read as the frames went')
            self.assertGreaterEqual(between.count(1), 8)
            self.assertEqual(max(between), 1)                       # where it was eight in a row

    def test_the_way_it_was_is_kept_to_compare_with(self):
        doors = {A: made_up_a(), B: made_up_b()}
        code, said = self.run_test(doors, '--theme', 'picture', '--keep-every', '0.05', '--at-once')
        self.assertEqual(code, 0, said)
        self.assertIn('all at once', said)
        for door in doors.values():
            self.assertEqual(max(questions_between_frames(door.log)), 8)

    def test_a_hub_another_program_drives_means_none_is_touched(self):
        doors = {A: made_up_a(), B: made_up_b()}
        doors[B].chatter = 5
        said = []
        code = frame_test.main(['--seconds', '0.2'], find=lambda: dict.fromkeys(doors),
                               open_door=lambda serial, write=True: doors[serial], say=said.append,
                               stop_keeper=False, listen=0.05, sleep=lambda seconds: None)
        self.assertEqual(code, 3, said)
        self.assertIn('left alone', '\n'.join(said))
        for door in doors.values():
            self.assertNotIn('take over', door.log)
            self.assertEqual(door.frames, [])
            self.assertTrue(door.closed)

    def test_a_hub_that_stops_answering_ends_the_test_and_the_other_is_handed_back(self):
        doors = {A: made_up_a(), B: made_up_b()}

        class Gone(type(doors[B])):
            def send(self, sent):
                if len(self.frames) >= 3:
                    raise OSError('the hub is gone')
                return super().send(sent)
        doors[B].__class__ = Gone
        code, said = self.run_test(doors, '--theme', 'picture')
        self.assertEqual(code, 2, said)
        self.assertIn('stopped', said)
        self.assertEqual(doors[A].mode, 'hardware')
        self.assertTrue(doors[A].closed)

    def test_no_hub_is_said_plainly(self):
        code, said = self.run_test({})
        self.assertEqual((code, said), (1, 'No hub is plugged in.'))


if __name__ == '__main__':
    unittest.main()
