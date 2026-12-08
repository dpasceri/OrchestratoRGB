"""The beat test's own code, against the made-up hubs and a made-up show time.

It proves that the test lights every hub from the show time and from nothing else, writes
down both times of every frame and counts how late each is, keeps the pump and the fans as
the keeper does, touches nothing until a beat has come, and hands back. One test runs the
real line, a caller and a listener on this machine alone. It says nothing of how late a
real hub is: the made-up ones answer at once, or by a made-up clock.
"""
import importlib.util
import json
import math
import os
from pathlib import Path
import socket
import sys
import tempfile
import time
import unittest
from unittest import mock

from ledlab import beat, beatlink, keeper, linkhub, pair
from test_linkhub import COLOUR_PACKET, QUESTION, hub_at, made_up_a, made_up_b, questions_between_frames, timed

PATH = Path(__file__).resolve().parents[1] / 'tools' / 'windows' / 'beat_test.py'
spec = importlib.util.spec_from_file_location('beat_test', PATH)
beat_test = importlib.util.module_from_spec(spec)
sys.modules['beat_test'] = beat_test
spec.loader.exec_module(beat_test)

A, B = '7A00MADEUPSERIALOFHUBA0000000041', 'B400MADEUPSERIALOFHUBB00000000D6'
SHOW = 27_451_590.25            # a show time as large as the real one is in 2026, a quarter past a whole second
BLUE = (0, 110, 255)
FRAME = 2 * COLOUR_PACKET       # what a made-up hub with a clock takes over one frame: both real hubs' frames are two packets


def coolant():
    """What the made-up hub A gives as the coolant."""
    with hub_at(made_up_a(), pump=linkhub.PUMP_USUAL) as asked:
        asked.start()
        return asked.table(linkhub.TEMPERATURES)[13]


class Told:
    """A made-up listener. Its clock is a player's real one (beat.PlayerClock), told one
    beat as it starts: the show time is `show` at that moment and runs on with the
    stopwatch. With `beats` false no beat ever comes."""

    def __init__(self, stopwatch=time.monotonic, show=SHOW, beats=True):
        self.stopwatch, self.show, self.beats = stopwatch, show, beats
        self.clock = beat.PlayerClock(stopwatch)
        self.started = self.stopped = False

    def __enter__(self):
        self.started = True
        if self.beats:
            self.clock.heard(1, self.show, 0.0, self.stopwatch())
        return self

    def __exit__(self, *error):
        self.stopped = True

    def numbers(self):
        return {'beats': int(self.beats), 'missed': 0, 'stale': 0, 'lines': int(self.beats), 'longest': 0.0,
                'live': self.beats, 'retaken': self.clock.retaken, 'refused': {}, 'ended': {}, 'settings': None}


class LookTests(unittest.TestCase):
    def test_full_at_the_whole_second_and_dark_from_half_past_it(self):
        self.assertEqual(beat_test.look(SHOW - 0.25, BLUE), bytes(BLUE))
        self.assertEqual(beat_test.look(SHOW, BLUE), bytes((0, 55, 128)))       # a quarter past: half of it
        self.assertEqual(beat_test.look(SHOW + 0.25, BLUE), bytes(3))
        self.assertEqual(beat_test.look(SHOW + 0.5, BLUE), bytes(3))
        self.assertEqual(beat_test.look(SHOW + 0.74999, BLUE), bytes(3))

    def test_it_only_ever_fades_until_the_next_whole_second(self):
        steps = [beat_test.look(SHOW - 0.25 + step / 1000, BLUE)[2] for step in range(1000)]
        self.assertEqual(steps, sorted(steps, reverse=True))
        self.assertEqual((steps[0], steps[-1]), (255, 0))

    def test_the_same_show_time_gives_the_same_look_whoever_asks(self):
        self.assertEqual(beat_test.look(1234.1, BLUE), beat_test.look(SHOW - 0.25 + 0.1, BLUE))    # only the part of a second counts
        self.assertEqual(beat_test.look(SHOW, BLUE), beat_test.look(SHOW, BLUE))


class LateTests(unittest.TestCase):
    def test_the_usual_the_one_99_in_100_are_under_and_the_largest(self):
        found = beat_test.late([0.008] * 98 + [0.012, 0.030])
        self.assertEqual(found, {'usual ms': 8.0, '99 in 100 under ms': 30.0, 'largest ms': 30.0})
        self.assertEqual(beat_test.late([0.008] * 199 + [0.030])['99 in 100 under ms'], 8.0)

    def test_nothing_acknowledged_is_nothing_said(self):
        self.assertIsNone(beat_test.late([]))


class Paired(unittest.TestCase):
    """A folder as a pairing leaves it: a key file of its owner's alone and the master's address beside it."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.key = beatlink.new_key()
        pair.keep(pair.leader_key_file(self.folder.name), self.key, '127.0.0.1')


class LineTests(Paired):
    def test_the_line_is_where_the_pairing_kept_it(self):
        key_file, bind, leader = beat_test.line(self.folder.name, '127.0.0.9')
        self.assertEqual((key_file, bind, leader), (pair.leader_key_file(self.folder.name), '127.0.0.9', '127.0.0.1'))
        self.assertEqual(beatlink.read_key(key_file), self.key)

    def test_this_pcs_one_network_is_listened_on_and_two_must_be_told_apart(self):
        with mock.patch.object(pair, 'wired_networks', return_value=[('192.0.2.3', None)]):
            self.assertEqual(beat_test.line(self.folder.name)[1], '192.0.2.3')
        with mock.patch.object(pair, 'wired_networks', return_value=[('192.0.2.3', None), ('198.51.100.9', None)]):
            with self.assertRaisesRegex(pair.Wrong, '--bind'):
                beat_test.line(self.folder.name)

    def test_no_pairing_is_said_and_no_listener_is_made(self):
        with tempfile.TemporaryDirectory() as empty:
            doors, said, made = {A: made_up_a()}, [], []
            code = beat_test.main(['--folder', empty, '--bind', '127.0.0.1'], find=lambda: dict.fromkeys(doors),
                                  open_door=lambda serial, write=True: doors[serial], say=said.append, stop_keeper=False,
                                  listen=0, sleep=lambda seconds: None, hear=lambda *where: made.append(where))
        self.assertEqual(code, 5, said)
        self.assertIn('holds no pairing', said[0])
        self.assertEqual((made, doors[A].log), ([], []))

    def test_a_key_file_others_may_read_is_refused_and_nothing_is_touched(self):
        with tempfile.TemporaryDirectory() as open_folder:
            key_file = pair.leader_key_file(open_folder)
            key_file.write_bytes(self.key.hex().encode('ascii') + b'\n')        # the usual way: with its folder's permissions
            if os.name == 'posix':
                os.chmod(key_file, 0o644)
            pair.peer_file(key_file).write_text(json.dumps({'address': '127.0.0.1'}), encoding='utf-8')
            doors, said = {A: made_up_a()}, []
            code = beat_test.main(['--folder', open_folder, '--bind', '127.0.0.1'], find=lambda: dict.fromkeys(doors),
                                  open_door=lambda serial, write=True: doors[serial], say=said.append, stop_keeper=False,
                                  listen=0, sleep=lambda seconds: None)
        self.assertEqual(code, 5, said)
        self.assertIn('others may read', said[0])
        self.assertNotIn(self.key.hex()[:16], said[0])
        self.assertEqual(doors[A].log, [])


class RunTests(Paired):
    def run_test(self, doors, *more, told=None, stopwatch=time.monotonic, listen=0, stop_keeper=False):
        said = []
        self.told = told or Told(stopwatch)
        code = beat_test.main(['--folder', self.folder.name, '--bind', '127.0.0.1', *more], find=lambda: dict.fromkeys(doors),
                              open_door=lambda serial, write=True: doors[serial], say=said.append, stop_keeper=stop_keeper,
                              listen=listen, sleep=lambda seconds: None, hear=lambda *where: self.told, stopwatch=stopwatch)
        return code, '\n'.join(said)

    def kept(self, doors, *more, **how):
        """A run, with what it kept: the code, what it said, the counts, and every frame's
        line as (hub, drawn for, acknowledged at, late ms, a flash's first light, acknowledged)."""
        out, frames = Path(self.folder.name) / 'beat.json', Path(self.folder.name) / 'frames.csv'
        code, said = self.run_test(doors, '--out', str(out), '--frames', str(frames), *more, **how)
        rows = []
        if frames.exists():
            for row in frames.read_text(encoding='utf-8').splitlines()[1:]:
                hub, drawn, taken, late, first, acknowledged = row.split(',')
                rows.append((hub, float(drawn), float(taken), float(late), first == '1', acknowledged == '1'))
        return code, said, json.loads(out.read_text(encoding='utf-8')), rows

    def by_its_own_clock(self, *more, seconds='3'):
        """Hub A alone, with a clock of its own that is the stopwatch and the show time's too: no real time passes."""
        door = timed(made_up_a())
        code, said, results, rows = self.kept({A: door}, '--seconds', seconds, *more, stopwatch=lambda: door.now)
        self.assertEqual(code, 0, said)
        return door, results, rows

    # What is drawn, and what is written down.

    def test_every_frame_is_drawn_from_the_show_time_and_from_nothing_else(self):
        door, results, rows = self.by_its_own_clock()
        self.assertGreater(len(rows), 200)
        self.assertEqual(len(door.frames), len(rows))
        for sent, (hub, drawn, taken, late, first, acknowledged) in zip(door.frames, rows):
            self.assertEqual(sent, beat_test.look(drawn, keeper.SOFT_WHITE) * 180)     # the look of the show time written down, on every light
            self.assertTrue(acknowledged)
        self.assertEqual(results['the colour'], list(keeper.SOFT_WHITE))               # the keeper's, with no colour chosen

    def test_both_show_times_of_every_frame_are_written_down_and_their_difference_is_how_late(self):
        door, results, rows = self.by_its_own_clock()
        for hub, drawn, taken, late, first, acknowledged in rows:
            self.assertEqual(hub, linkhub.short(A))
            self.assertAlmostEqual(taken - drawn, FRAME, places=6)                      # the hub's two packets and nothing else
            self.assertAlmostEqual(late, 1000 * FRAME, places=2)
        self.assertGreater(rows[0][1], SHOW)                                            # the show time, not the stopwatch
        self.assertEqual([drawn for _, drawn, *_ in rows], sorted(drawn for _, drawn, *_ in rows))
        found = results['hubs'][linkhub.short(A)]
        self.assertEqual(found['late'], {'usual ms': 8.0, '99 in 100 under ms': 8.0, 'largest ms': 8.0})
        self.assertEqual(found['frames acknowledged'], len(rows))
        self.assertEqual(found['refused'], 0)
        self.assertAlmostEqual(results['lasted s'], 3.0, delta=0.05)

    def test_a_question_behind_a_frame_does_not_make_that_frame_late(self):
        door, results, rows = self.by_its_own_clock()
        found = results['hubs'][linkhub.short(A)]
        self.assertGreater(door.log.count('read 21'), 2)                                # readings went on meanwhile
        self.assertEqual(max(questions_between_frames(door.log)), 1)                    # one behind a frame, never two
        self.assertEqual(found['between two frames']['usual ms'], 1000 * FRAME)
        self.assertEqual(found['between two frames']['longest ms'], round(1000 * (FRAME + QUESTION), 2))    # the wait grows by the question ...
        self.assertEqual(found['late']['largest ms'], 1000 * FRAME)                     # ... and the lateness does not

    def test_the_first_frame_after_each_whole_second_is_a_flashs_first_light(self):
        door, results, rows = self.by_its_own_clock()
        firsts = [(at, row) for at, row in enumerate(rows) if row[4]]
        self.assertEqual(len(firsts), math.floor(rows[-1][1]) - math.floor(rows[0][1]))
        self.assertEqual(len(firsts), 3)
        for at, (hub, drawn, taken, late, first, acknowledged) in firsts:
            self.assertLess(math.floor(rows[at - 1][1]), math.floor(drawn))             # the frame before it was of the second before
            self.assertLess(drawn - math.floor(drawn), FRAME + QUESTION + 1e-6)         # no later than one frame and a question after it
            self.assertGreater(door.frames[at][0], 0.97 * keeper.SOFT_WHITE[0])         # nearly in full: the flash's first light
            self.assertLess(door.frames[at - 1][0], 0.03 * keeper.SOFT_WHITE[0] + 1)    # and dark just before
        found = results['hubs'][linkhub.short(A)]
        self.assertEqual(found['flashes'], 3)
        self.assertEqual(found["late, a flash's first light"], {'usual ms': 8.0, '99 in 100 under ms': 8.0, 'largest ms': 8.0})
        after = found["a flash's first light after its whole second"]
        self.assertGreaterEqual(after['usual ms'], 8.0)
        self.assertLessEqual(after['largest ms'], 1000 * (2 * FRAME + QUESTION) + 0.001)

    def test_the_owners_colour_is_the_flash(self):
        (Path(self.folder.name) / 'keeper.json').write_text(json.dumps({'colour': list(BLUE)}), encoding='utf-8')
        door, results, rows = self.by_its_own_clock(seconds='1.2')
        self.assertEqual(results['the colour'], list(BLUE))
        self.assertEqual({frame[0] for frame in door.frames}, {0})                      # no red in it, ever
        self.assertGreater(max(frame[2] for frame in door.frames), 240)

    # The keeper's work.

    def test_the_pump_is_set_first_and_the_fans_as_the_keeper_would(self):
        door, results, rows = self.by_its_own_clock()
        self.assertEqual(door.speed_writes[0], {13: linkhub.PUMP_USUAL})                # before any fan and any colour
        self.assertLess(door.log.index('speeds'), door.log.index('colours'))
        fans = round(keeper.at(keeper.COOLER_CURVE, coolant()))
        self.assertEqual(door.speed_writes[-1], {1: fans, 2: fans, 3: fans, 4: fans, 13: linkhub.PUMP_USUAL})
        self.assertEqual(results['fans'][linkhub.short(A)]['fans percent, lowest and highest'], [fans, fans])
        self.assertEqual(door.mode, 'hardware', 'not handed back')
        self.assertTrue(door.closed)

    def test_the_temperatures_every_second_and_the_speeds_every_fifth(self):
        door, results, rows = self.by_its_own_clock('--speeds-every', '5', seconds='11.5')
        self.assertEqual(door.log.count('read 17'), 3)                                  # at the take-over, and after 5 and 10 seconds
        self.assertGreaterEqual(door.log.count('read 21'), 11)                          # at the take-over, and every second since
        self.assertEqual(max(questions_between_frames(door.log)), 1)
        fans = results['fans'][linkhub.short(A)]
        self.assertGreaterEqual(fans['readings'], 11)                                   # the fans were decided on at every one
        self.assertEqual(fans['rpm at the end'], fans['rpm at the start'])              # the speeds last read are kept meanwhile
        self.assertTrue(fans['rpm at the end'])
        self.assertEqual(results['seconds between readings of the speeds'], 5.0)
        every = door.log.count('read 21')
        again, _, _ = self.by_its_own_clock(seconds='11.5')
        self.assertEqual(again.log.count('read 17'), again.log.count('read 21'))        # unless told, both with every reading
        self.assertEqual(again.log.count('read 21'), every)

    def test_the_readings_are_never_so_far_apart_that_the_coolant_is_late(self):
        for more in (('--keep-every', '6'), ('--speeds-every', '6'), ('--keep-every', '2', '--speeds-every', '1')):
            with self.subTest(more=more), self.assertRaises(SystemExit):
                self.run_test({A: made_up_a()}, *more)

    # Both hubs, and the ways out.

    def test_both_hubs_are_lit_and_handed_back_and_the_listener_is_stopped(self):
        doors = {A: made_up_a(), B: made_up_b()}
        code, said, results, rows = self.kept(doors, '--seconds', '0.3')
        self.assertEqual(code, 0, said)
        self.assertEqual(set(results['hubs']), {linkhub.short(A), linkhub.short(B)})
        for serial, lights in ((A, 180), (B, 184)):
            door, mine = doors[serial], [row for row in rows if row[0] == linkhub.short(serial)]
            self.assertGreater(len(door.frames), 0)
            self.assertEqual(len(door.frames), len(mine))
            self.assertTrue(all(frame == frame[:3] * lights for frame in door.frames))      # every light the one colour
            self.assertTrue(all(taken >= drawn for _, drawn, taken, *_ in mine))
            self.assertEqual(door.mode, 'hardware', 'not handed back')
            self.assertTrue(door.closed)
        self.assertTrue(self.told.started and self.told.stopped)
        self.assertEqual(results['the listener']['beats'], 1)
        self.assertEqual(results['the listener']['the show time found moved'], 0)
        self.assertIn('every hub handed back', said)
        self.assertEqual(set(doors[B].speed_writes[-1].values()), {round(keeper.at(keeper.CASE_CURVE, coolant()))})

    def test_until_a_beat_has_come_no_hub_is_touched_and_the_keeper_is_left_running(self):
        doors, stopped = {A: made_up_a(), B: made_up_b()}, []
        code, said, results, rows = self.kept(doors, '--first-beat', '0.05', told=Told(beats=False),
                                              stop_keeper=lambda: stopped.append('stop') or 0)
        self.assertEqual(code, 4, said)
        self.assertIn('no beat came', said)
        self.assertEqual(stopped, [])
        for door in doors.values():
            self.assertEqual(door.log, [])
            self.assertFalse(door.closed)
        self.assertTrue(self.told.stopped)
        self.assertEqual(results['the listener']['beats'], 0)                           # what the listener counted is kept all the same
        self.assertEqual(rows, [])

    def test_the_keeper_is_stopped_once_a_beat_has_come_and_before_a_hub_is_taken(self):
        doors, order = {A: made_up_a()}, []
        code, said = self.run_test(doors, '--seconds', '0.1', stop_keeper=lambda: order.append(list(doors[A].log)) or 0)
        self.assertEqual(code, 0, said)
        self.assertEqual(order, [[]])                                                   # once, with nothing sent to the hub yet
        self.assertIn('the keeper was running and stopped', said)

    def test_one_hub_can_be_named_and_the_other_is_not_opened(self):
        doors = {A: made_up_a(), B: made_up_b()}
        code, said = self.run_test(doors, '--seconds', '0.2', '--hub', 'B400')
        self.assertEqual(code, 0, said)
        self.assertEqual(doors[A].log, [])
        self.assertFalse(doors[A].closed)
        self.assertGreater(len(doors[B].frames), 0)
        self.assertEqual(doors[B].mode, 'hardware')
        # with no coolant to read (the cooler is on the other hub) its fans go loud, as the keeper's would
        self.assertEqual(set(doors[B].speed_writes[-1].values()), {keeper.LOUD})

    def test_a_hub_another_program_drives_means_none_is_touched(self):
        doors = {A: made_up_a(), B: made_up_b()}
        doors[B].chatter = 5
        code, said = self.run_test(doors, '--seconds', '0.2', listen=0.05)
        self.assertEqual(code, 3, said)
        self.assertIn('left alone', said)
        for door in doors.values():
            self.assertNotIn('take over', door.log)
            self.assertEqual(door.frames, [])
            self.assertTrue(door.closed)
        self.assertTrue(self.told.stopped)

    def test_a_hub_that_stops_answering_ends_the_test_and_the_other_is_handed_back(self):
        doors = {A: made_up_a(), B: made_up_b()}

        class Gone(type(doors[B])):
            def send(self, sent):
                if len(self.frames) >= 3:
                    raise OSError('the hub is gone')
                return super().send(sent)
        doors[B].__class__ = Gone
        code, said = self.run_test(doors, '--seconds', '5')
        self.assertEqual(code, 2, said)
        self.assertIn('stopped', said)
        self.assertEqual(doors[A].mode, 'hardware')
        self.assertTrue(doors[A].closed)
        self.assertTrue(self.told.stopped)

    def test_no_hub_is_said_plainly(self):
        code, said = self.run_test({})
        self.assertEqual(code, 1, said)
        self.assertIn('No hub is plugged in.', said)

    # The real line, on this machine alone.

    def test_a_real_caller_and_listener_light_the_made_up_hubs_from_the_callers_show_time(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as free:
            free.bind(('127.0.0.1', 0))
            port = free.getsockname()[1]
        caller = beatlink.Caller(self.key, '127.0.0.1', None, port, every=0.05, pause=0.05)
        caller.settings = beatlink.made_up(caller.show)
        doors, said = {A: made_up_a(), B: made_up_b()}, []
        out, frames = Path(self.folder.name) / 'beat.json', Path(self.folder.name) / 'frames.csv'
        before = caller.show.now()
        with caller:
            code = beat_test.main(['--folder', self.folder.name, '--bind', '127.0.0.1', '--port', str(port), '--seconds', '0.6',
                                   '--first-beat', '20', '--out', str(out), '--frames', str(frames)],
                                  find=lambda: dict.fromkeys(doors), open_door=lambda serial, write=True: doors[serial],
                                  say=said.append, stop_keeper=False, listen=0, sleep=lambda seconds: None)
            numbers = caller.numbers()
        after = caller.show.now()
        self.assertEqual(code, 0, said)
        heard = json.loads(out.read_text(encoding='utf-8'))['the listener']
        self.assertGreaterEqual(heard['beats'], 5)                                      # 0.6 s at twenty a second, and the take-over before
        self.assertEqual(heard['beats missed by their numbers'], 0)
        self.assertEqual(heard['callers refused'], {})
        self.assertEqual((numbers['beats'] >= 5, numbers['thrown']), (True, 0))             # the caller's beats went out, and nothing came back
        rows = frames.read_text(encoding='utf-8').splitlines()[1:]
        self.assertGreater(len(rows), 10)
        for row in rows:
            drawn = float(row.split(',')[1])
            self.assertTrue(before - 0.05 <= drawn <= after + 0.05, (before, drawn, after))    # the caller's show time, not this test's
        for door in doors.values():
            self.assertGreater(len(door.frames), 0)
            self.assertEqual(door.mode, 'hardware')


if __name__ == '__main__':
    unittest.main()
