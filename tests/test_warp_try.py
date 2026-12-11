"""The Time Warp try's own code (tools/windows/warp_try.py), against two made-up hubs
arranged like no PC's (tests/test_linkhub.py's plain ones).

It proves that the try names only fans (never the pump, and a channel with no fan is
refused before anything is changed), keeps what the hub answered and the fans' speeds
meanwhile, leaves alone a hub another program drives, and leaves no fan in Time Warp when
it is stopped by hand. What a real hub answers is not here: the made-up one's answers to
Time Warp are built from the hub service's source.
"""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

from orchestratorgb.devices import linkhub
from test_linkhub import made_up_plain_a, made_up_plain_b

PATH = Path(__file__).resolve().parents[1] / 'tools' / 'windows' / 'warp_try.py'
spec = importlib.util.spec_from_file_location('warp_try', PATH)
warp_try = importlib.util.module_from_spec(spec)
sys.modules['warp_try'] = warp_try
spec.loader.exec_module(warp_try)

A, B = '7A00MADEUPSERIALOFHUBA0000000041', 'B400MADEUPSERIALOFHUBB00000000D6'
FROZEN = (linkhub.WARP_FROZEN, linkhub.WARP_MEDIUM, False)
BLUE = bytes((0, 110, 255))
PLAIN_B_FANS = [1, 3, 4, 13]                   # the plain hub B's QX, two LX and second QX: the fans that can. Its RX are on 2 and 14


class TryTests(unittest.TestCase):
    def setUp(self):
        self.doors = {A: made_up_plain_a(), B: made_up_plain_b()}
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.out = Path(self.folder.name) / 'warp.json'

    def run_try(self, *more, hub='B400', **how):
        said, now = [], [0.0]

        def sleep(seconds):                                         # a clock that only moves when someone sleeps: no waiting
            now[0] += seconds
        how = {'sleep': sleep, 'clock': lambda: now[0], 'listen': 0, **how}
        self.sleep = sleep
        code = warp_try.main(['--hub', hub, '--colour', '0,110,255', '--seconds', '0.05', '--out', str(self.out), *more],
                             find=lambda: dict.fromkeys(self.doors), open_door=lambda serial, write=True: self.doors[serial],
                             say=said.append, stop_keeper=False, **how)
        kept = json.loads(self.out.read_text(encoding='utf-8')) if self.out.exists() else None
        return code, '\n'.join(said), kept

    def test_one_fan_goes_in_and_out_and_what_the_hub_answered_is_kept(self):
        code, said, kept = self.run_try('--fan', '1')
        door = self.doors[B]
        self.assertEqual(code, 0, said)
        self.assertEqual(door.warp_writes, [{1: FROZEN}, {1: linkhub.WARP_OUT}])
        self.assertEqual((door.warp, door.log[-1], door.mode), ({}, 'hand back', 'hardware'))
        into, out = kept['changes']
        self.assertEqual((into['fans'], into['taken'], out['taken']), ([1], True, True))
        self.assertEqual({(answer['error'], answer['status']) for answer in into['answers'].values()}, {(0, 0)})
        self.assertEqual(set(into['answers']), {'open', 'write', 'apply'})
        self.assertEqual(kept['the hub holds, before anything']['fans'], {})
        self.assertEqual(kept['the hub holds, with it in']['fans'], {'1': [1, 1, False]})
        self.assertEqual(kept['the hub holds, with it out']['fans'], {'1': [0, 0, False]})     # listed as out, as the real hubs do
        self.assertIn('the hub took it', said)
        self.assertEqual(self.doors[A].log, [])                     # one hub at a time: the other is not opened

    def test_the_fans_speeds_are_kept_meanwhile_and_the_pump_is_never_named(self):
        code, said, kept = self.run_try('--all', hub='7A00')
        door = self.doors[A]
        self.assertEqual(code, 0, said)
        self.assertEqual(door.speed_writes[0], {13: linkhub.PUMP_USUAL})        # the pump, before anything else
        self.assertEqual(set(door.speed_writes[-1]), {1, 2, 3, 13})
        self.assertEqual(door.speed_writes[-1][13], linkhub.PUMP_USUAL)
        self.assertEqual(door.warp_writes[0], dict.fromkeys([1, 2, 3], FROZEN))     # the three fans, and not the cooler on 13
        self.assertGreater(door.log.count('read 21'), 0)

    def test_a_channel_with_no_fan_is_refused_before_anything_is_changed(self):
        for hub, channel in (('7A00', '13'), ('B400', '9')):                # the cooler with its pump; nothing there
            with self.subTest(channel=channel):
                self.doors = {A: made_up_plain_a(), B: made_up_plain_b()}
                code, said, kept = self.run_try('--fan', channel, hub=hub)
                door = self.doors[A if hub == '7A00' else B]
                self.assertEqual(code, 2, said)
                self.assertIn('no fan on channel', said)
                self.assertEqual(door.warp_writes, [])
                self.assertEqual(door.log[-1], 'hand back')

    def test_stopped_by_hand_no_fan_is_left_in_it(self):
        now = [0.0]

        def sleep(seconds):
            now[0] += seconds
            if self.doors[B].warp:                                  # in the hold, the fans in Time Warp
                raise KeyboardInterrupt
        code, said, kept = self.run_try('--all', '--seconds', '30', sleep=sleep, clock=lambda: now[0])
        door = self.doors[B]
        self.assertEqual(code, 130, said)
        self.assertIn('stopped by hand', said)
        self.assertEqual(door.warp_writes[-1], dict.fromkeys(PLAIN_B_FANS, linkhub.WARP_OUT))
        self.assertEqual((door.warp, door.log[-2:], door.mode), ({}, ['apply', 'hand back'], 'hardware'))

    def test_a_hub_another_program_drives_is_left_alone(self):
        self.doors[B].chatter = 5
        code, said, kept = self.run_try('--fan', '1', listen=0.05)
        self.assertEqual(code, 3, said)
        self.assertNotIn('take over', self.doors[B].log)
        self.assertEqual(self.doors[B].warp_writes, [])


if __name__ == '__main__':
    unittest.main()
