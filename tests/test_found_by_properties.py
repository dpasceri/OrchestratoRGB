"""Bugs the property tests found (tests/test_prop_*.py), each held here by one plain
example, so a fix is never undone unnoticed. Each example failed before its fix.

- api: a Content-Length that is not plain digits ('+26', '2_6') was taken.
- timewarp.valid: True and 1.0 passed for whole numbers, which the hub's door refuses.
- schema: the served description left the board out of the lights that take onboard.
- fan_speeds.sizes: a file nested too deep to read let a RecursionError out.
- anims (syrup): the frame a snap ended on, after a stall, painted a negative colour.
- engine.crossfade: one number past 1 was not held to 0..1, as its docstring says.
- rig_firefly: a held flash came out a hair over 255 (255.00000000000003).
"""
import json
import os
import random
import socket
import tempfile
import threading
import unittest

from ledlab import anims, engine, fan_speeds, rig_firefly, schema, timewarp
from ledlab.api import AppAPI, Server
from ledlab.state import State
from ledlab.telemetry import Telemetry
from tests.test_rig_firefly import LIGHTS


class Found(unittest.TestCase):
    def test_a_length_is_plain_digits(self):
        server = Server(('127.0.0.1', 0), AppAPI(State(None), Telemetry(), hardware=False))
        thread = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        body = b'{"brightness_percent": 40}'

        def status(length):
            with socket.create_connection(('127.0.0.1', server.server_port), timeout=3) as sock:
                sock.sendall(b'PUT /v1/controls HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\n'
                             b'Content-Length: ' + length + b'\r\nConnection: close\r\n\r\n' + body)
                answer = b''
                while chunk := sock.recv(4096):
                    answer += chunk
            return int(answer.split()[1])

        for length in (b'+26', b'2_6', b'0026_'):
            self.assertEqual(status(length), 400, length)
        self.assertEqual(status(b'26'), 202)

    def test_a_time_warp_setting_is_whole_numbers(self):
        self.assertFalse(timewarp.valid((True, 1, False)))
        self.assertFalse(timewarp.valid((1.0, timewarp.SLOW, False)))
        self.assertFalse(timewarp.valid((timewarp.FROZEN, 0.0, False)))
        self.assertFalse(timewarp.valid((timewarp.FROZEN, timewarp.SLOW, 0)))
        self.assertTrue(timewarp.valid(timewarp.frozen()))
        self.assertTrue(timewarp.valid(timewarp.turning(clockwise=False, speed=timewarp.FAST)))

    def test_the_served_description_names_the_board_with_onboard(self):
        self.assertIn('headset-stand, mousepad and board', json.dumps(schema.document()))

    def test_a_sizes_file_too_deep_to_read_is_none(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'fan-sizes.json')
            with open(path, 'w') as stream:
                stream.write('[' * 100_000 + ']' * 100_000)
            self.assertEqual(fan_speeds.sizes(path), {})

    def test_the_syrup_snap_never_paints_a_negative_colour(self):
        random.seed(5)
        scene, frame = anims.SCENES['syrup'](), engine.Frame()
        t, dt = 0.0, 1 / 36
        for _ in range(2000):                           # until a strand snaps
            t += dt
            frame.clear()
            scene.render(frame, t, dt)
            if any(s['phase'] == 'snap' for s in scene.strands):
                break
        else:
            self.fail('no strand snapped: the example no longer reaches the snap')
        t += 2.6                                        # a stall while it snaps, as a busy PC has
        frame.clear()
        scene.render(frame, t, 2.6)
        for colour in frame.buf:
            self.assertGreaterEqual(min(colour), 0.0, colour)

    def test_one_crossfade_number_past_one_is_all_new(self):
        class Old:
            def render(self, frame, t, dt):
                frame.buf[:] = [(200.0, 10.0, 0.0)] * len(frame.buf)

        for p, expect in ((3.0, (0.0, 0.0, 255.0)), (-2.0, (200.0, 10.0, 0.0))):
            frame = engine.Frame()
            frame.buf[:] = [(0.0, 0.0, 255.0)] * len(frame.buf)
            engine.crossfade(frame, Old(), 0.0, 0.0, p)
            self.assertEqual(frame.buf[0], expect)

    def test_firefly_holds_a_flash_at_255_exactly(self):
        look = rig_firefly.Look(LIGHTS)
        seen = 0
        for k in range(400):
            t = 41_232_667.121401 + k * 0.137
            for colour in look.frame(t):
                self.assertLessEqual(max(colour), 255.0, (t, colour))
                seen += max(colour) == 255.0
        self.assertGreater(seen, 0, 'no flash was held at the top: the example no longer reaches it')


if __name__ == '__main__':
    unittest.main()
