"""The frame test's own code, against the two made-up hubs.

It proves that the test draws the real themes onto every hub, counts what the hubs
acknowledged, and hands every hub back, also when one of them stops answering. It says
nothing of how fast a real hub is: the made-up ones answer at once.
"""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

from orchestratorgb.devices import linkhub
from test_linkhub import made_up_plain_a, made_up_plain_b

PATH = Path(__file__).resolve().parents[1] / 'tools' / 'windows' / 'frame_test.py'
spec = importlib.util.spec_from_file_location('frame_test', PATH)
frame_test = importlib.util.module_from_spec(spec)
sys.modules['frame_test'] = frame_test
spec.loader.exec_module(frame_test)

A, B = '7A00MADEUPSERIALOFHUBA0000000041', 'B400MADEUPSERIALOFHUBB00000000D6'


class RunTests(unittest.TestCase):
    def run_test(self, doors, *more):
        said = []
        code = frame_test.main(['--seconds', '0.3', *more], find=lambda: dict.fromkeys(doors),
                               open_door=lambda serial, write=True: doors[serial], say=said.append,
                               stop_keeper=False, listen=0, sleep=lambda seconds: None)
        return code, '\n'.join(said)

    def test_every_theme_reaches_both_hubs_and_both_are_handed_back(self):
        doors = {A: made_up_plain_a(), B: made_up_plain_b()}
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
        for serial, lights in ((A, 106), (B, 120)):
            door = doors[serial]
            self.assertEqual(door.mode, 'hardware', 'not handed back')
            self.assertTrue(door.closed)
            self.assertTrue(all(len(frame) == 3 * lights for frame in door.frames))
            self.assertEqual(len(door.frames), acknowledged[linkhub.short(serial)])
        self.assertIn('every hub handed back', said)

    def test_a_hub_that_stops_answering_ends_the_test_and_the_other_is_handed_back(self):
        doors = {A: made_up_plain_a(), B: made_up_plain_b()}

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


if __name__ == '__main__':
    unittest.main()
