"""The beat test's own code, against the made-up hubs and a made-up show time.

It proves that the test lights every hub from the show time and from nothing else and
writes every frame down, touches nothing until a beat has come, and hands every hub back,
also when one of them stops answering. It says nothing of how late a real hub is: the
made-up ones answer at once, or by a made-up clock.
"""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest

from orchestratorgb.link import beat, beatlink, pair
from orchestratorgb.engine import keeper
from orchestratorgb.devices import linkhub
from test_linkhub import COLOUR_PACKET, hub_at, made_up_plain_a, made_up_plain_b, timed

PATH = Path(__file__).resolve().parents[1] / 'tools' / 'windows' / 'beat_test.py'
spec = importlib.util.spec_from_file_location('beat_test', PATH)
beat_test = importlib.util.module_from_spec(spec)
sys.modules['beat_test'] = beat_test
spec.loader.exec_module(beat_test)

A, B = '7A00MADEUPSERIALOFHUBA0000000041', 'B400MADEUPSERIALOFHUBB00000000D6'
SHOW = 27_451_590.25            # a show time as large as the real one is in 2026, a quarter past a whole second
BLUE = (0, 110, 255)


def coolant():
    """What the made-up hub A gives as the coolant."""
    with hub_at(made_up_plain_a(), pump=linkhub.PUMP_USUAL) as asked:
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


class Paired(unittest.TestCase):
    """A folder as a pairing leaves it: a key file of its owner's alone and the master's address beside it."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.key = beatlink.new_key()
        pair.keep(pair.leader_key_file(self.folder.name), self.key, '127.0.0.1')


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
        door = timed(made_up_plain_a())
        code, said, results, rows = self.kept({A: door}, '--seconds', seconds, *more, stopwatch=lambda: door.now)
        self.assertEqual(code, 0, said)
        return door, results, rows

    # What is drawn, and what is written down.

    def test_every_frame_is_drawn_from_the_show_time_and_from_nothing_else(self):
        door, results, rows = self.by_its_own_clock()
        self.assertGreater(len(rows), 200)
        self.assertEqual(len(door.frames), len(rows))
        for sent, (hub, drawn, taken, late, first, acknowledged) in zip(door.frames, rows):
            self.assertEqual(sent, beat_test.look(drawn, keeper.SOFT_WHITE) * 106)     # the look of the show time written down, on every light
            self.assertTrue(acknowledged)
        self.assertEqual(results['the colour'], list(keeper.SOFT_WHITE))               # the keeper's, with no colour chosen

    # Both hubs, and the ways out.

    def test_both_hubs_are_lit_and_handed_back_and_the_listener_is_stopped(self):
        doors = {A: made_up_plain_a(), B: made_up_plain_b()}
        code, said, results, rows = self.kept(doors, '--seconds', '0.3')
        self.assertEqual(code, 0, said)
        self.assertEqual(set(results['hubs']), {linkhub.short(A), linkhub.short(B)})
        for serial, lights in ((A, 106), (B, 120)):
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
        doors, stopped = {A: made_up_plain_a(), B: made_up_plain_b()}, []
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

    def test_a_hub_that_stops_answering_ends_the_test_and_the_other_is_handed_back(self):
        doors = {A: made_up_plain_a(), B: made_up_plain_b()}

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


if __name__ == '__main__':
    unittest.main()
