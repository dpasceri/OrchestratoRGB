"""The viewer's doors and its stream, without touching real hardware.

Probes only read and wake no engine; the stream replays its latest snapshot and stops when its
clients leave; a press is checked again and sent on as the viewer's own request, once, and one
outside the contract never leaves; the network needs a token of its own; and an engine entry
that is broken reads as not there instead of stopping the stream."""
import base64
import contextlib
import gzip
import http.client
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from orchestratorgb.page.fan_map import Server, fan_snapshot, motion_snapshot
from orchestratorgb.map.lighting_layout import layout
from orchestratorgb.engine.state import LIGHTS
from orchestratorgb.page.viewer_stream import (NO_DECK, NO_DECK_SCREEN, compact_colors, deck_event, deck_screen_event, event_bytes,
                                       lighting_frame, lighting_state, remaining_motion)
from orchestratorgb.map.linkmap import STRAND_ORDER

STILL = base64.b64encode(b'\xff\xd8 an 80 px still \xff\xd9').decode()
DECK = {'revision': '1a2b3c4d', 'present': True, 'page': 'main', 'level': 0.8,
        'keys': [None, None, None] + [base64.b64encode(f'still {k}'.encode()).decode() for k in range(3, 12)],
        'names': [None] * 8 + ['warp:open', 'theme:ember', 'theme:beads', 'theme:firefly'],
        'dials': {'left': {'sets': 'brightness', 'value': '80 %'}}}
SCREEN = {'revision': '5e6f7a8b', 'jpeg': STILL, 'width': 240, 'height': 128}


class ViewerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / 'layout.json'
        self.layout = {'version': 2, 'fans': {f'fan-{ch}': {
            'position': [0, 0, 0], 'rotation': [0, 0, 0], 'airflow': 1} for ch in STRAND_ORDER}}
        self.path.write_text(json.dumps(self.layout))
        # No test reads this machine's USB tree, memory table, PCI devices, CPU, monitor
        # sockets or screen saver lock, or writes its state directory.
        # What they would say is made up, arranged like no PC's.
        self.usb = {'devices': [{'vendor': '1234', 'product': 'abcd', 'location': '0x80000999', 'hubs': [2]}]}
        patcher = patch('orchestratorgb.page.fan_map.read_usb', lambda: self.usb)
        patcher.start(); self.addCleanup(patcher.stop)
        self.memory = {'modules': [{'slot': 'DIMM_C1', 'model': 'A made-up stick', 'part': 'MADE-UP-0001', 'lit': True}]}
        patcher = patch('orchestratorgb.page.fan_map.memory_snapshot', lambda: self.memory)
        patcher.start(); self.addCleanup(patcher.stop)
        self.gpus = {'cards': [{'vendor': '1234', 'device': '0042', 'subsystem_vendor': 'abcd', 'subsystem_device': '0001'}]}
        patcher = patch('orchestratorgb.page.fan_map.read_gpus', lambda: self.gpus)
        patcher.start(); self.addCleanup(patcher.stop)
        self.cpu = {'model': 'A made-up processor', 'temperature_c': 57}
        patcher = patch('orchestratorgb.page.fan_map.read_cpu', lambda: self.cpu)
        patcher.start(); self.addCleanup(patcher.stop)
        # The screen reading gets its scene from the server; the rest is fixed here.
        patcher = patch('orchestratorgb.page.fan_map.read_screen', lambda scene: {'saver': True, 'scene': scene, 'lit': False})
        patcher.start(); self.addCleanup(patcher.stop)
        self.display = {'displays': [{'connector': 'DP', 'port': 2, 'ports': 3, 'connected': False, 'width': 2560, 'height': 1440,
                                      'card': {'vendor': '1234', 'device': '0042', 'subsystem_vendor': 'abcd', 'subsystem_device': '0001'},
                                      'nth': 1, 'alike': 1}]}
        patcher = patch('orchestratorgb.page.fan_map.Displays.read', lambda displays: self.display)
        patcher.start(); self.addCleanup(patcher.stop)
        self.server = Server(('127.0.0.1', 0), 'http://127.0.0.1:27600', layout_path=self.path,
                             display_path=Path(self.directory.name) / 'displays.json')
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.directory.cleanup()

    def get(self, path, headers=None):
        c = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=4)
        c.request('GET', path, headers=headers or {})
        return c, c.getresponse()

    def test_probes_are_read_only_and_do_not_wake_the_engine(self):
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=AssertionError('No engine reads for discovery')):
            for path in ['/health', '/api/viewer', '/api/topology']:
                c, r = self.get(path)
                self.assertEqual(r.status, 200)
                value = json.load(r)
                if path == '/api/viewer':
                    self.assertEqual(value['stream']['color_encoding'], 'rgb8-base64-v1')
                    self.assertEqual(value['stream']['lighting']['encoding'], 'rgb8-lights-v1')
                    self.assertEqual(value['stream']['legacy_events'], ['colors'])
                    self.assertEqual((value['stream']['screen_event'], value['stream']['display_event']), ('screen', 'display'))
                    self.assertEqual((value['stream']['deck_event'], value['stream']['deck_screen_event']), ('deck', 'deck-screen'))
                    self.assertEqual(value['hardware_access'], 'read-only-and-deck-presses', 'One route presses the deck')
                    self.assertEqual(value['press'], {'url': '/api/press', 'method': 'POST', 'access': 'local-only'})
                c.close()
        self.assertFalse(self.server.feed.started)


    def test_stream_replays_latest_snapshot_and_stops_when_clients_leave(self):
        state = {'desired': {'scene': 'firefly'}, 'observed': {'link_sensors': {'channels': {'1': {
            'rpm': {'value': 1500, 'status': 'ok', 'sample_age_seconds': 1},
            'temperature_c': {'value': 24.3, 'status': 'ok', 'sample_age_seconds': 2}}}}}}
        def engine(request, **_):
            self.assertEqual(request.get_method(), 'GET')
            value = state if request.full_url.endswith('/v1/state') else {}
            return io.BytesIO(json.dumps(value).encode())
        def events(response):
            result, name = {}, None
            while not {'colors', 'lighting-layout', 'lighting', 'lighting-state', 'motion', 'layout', 'usb', 'memory', 'gpus', 'cpu',
                       'screen', 'display', 'deck', 'deck-screen', 'machines', 'machine-screen-pictures'} <= result.keys():
                line = response.readline().decode().strip()
                if line.startswith('event: '):
                    name = line[7:]
                elif line.startswith('data: '):
                    result[name] = line[6:] if name in ('colors', 'lighting') else json.loads(line[6:])
            return result
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=engine):
            c1, r1 = self.get('/api/stream')
            self.assertEqual(r1.getheader('Content-Type'), 'text/event-stream')
            first = events(r1)
            c2, r2 = self.get('/api/stream')
            second = events(r2)
            self.assertEqual(self.server.feed.clients, 2)
            self.assertEqual(first['colors'], second['colors'])
            self.assertEqual(second['layout'], self.layout)
            self.assertEqual(second['motion']['fans'][0]['rpm'], 1500)
            self.assertLessEqual(second['motion']['fans'][0]['valid_for_ms'], 4000)
            self.assertEqual(second['lighting-layout'], layout(tuple(LIGHTS.items())), 'The registry describes lights while the engine is silent')
            self.assertEqual(base64.b64decode(second['lighting'], validate=True)[1:5].hex(), second['lighting-layout']['revision'],
                             'Frames are bare base64, not JSON strings')
            base64.b64decode(second['colors'], validate=True)
            self.assertEqual(second['lighting-state']['devices']['mouse']['reason'], 'Engine unavailable')
            self.assertEqual(second['usb'], self.usb, 'Which socket each USB device is in rides the stream')
            self.assertEqual(second['memory'], self.memory, 'Which stick is in which DIMM slot rides the stream')
            self.assertEqual(second['gpus'], self.gpus, 'Which graphics cards the PC sees rides the stream')
            self.assertEqual(second['cpu'], self.cpu, "The processor's temperature rides the stream")
            self.assertEqual(second['screen'], {'saver': True, 'scene': 'firefly', 'lit': False},
                             "What the monitor's glass shows rides the stream, its scene from the engine's state")
            self.assertEqual(second['display'], self.display, 'Which card socket the monitor is on rides the stream')
            self.assertEqual((second['deck'], second['deck-screen']), (NO_DECK, NO_DECK_SCREEN),
                             'An engine without stills of its deck: no deck, no screen')
            self.assertEqual(second['machine-screen-pictures'], {'themes': []},
                             "No slave with a cooler screen follows the beat: no pictures are sent to anyone")
            self.assertEqual(len(self.server.feed.latest), 16)
            # The paired slaves' placed devices, for the 3D view: no slave here (the app's answer has none).
            self.assertEqual(second['machines'], {'machines': []})
            r1.close(); c1.close(); r2.close(); c2.close()
            with self.server.feed.condition:
                self.assertTrue(self.server.feed.condition.wait_for(lambda: not self.server.feed.clients, 4))
            before = dict(self.server.feed.checked)
            threading.Event().wait(.25)
            self.assertEqual(before, self.server.feed.checked)


    def post(self, body, headers=None, path='/api/press'):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        c = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=4)
        c.request('POST', path, raw, {'Content-Type': 'application/json', **(headers or {})})
        r = c.getresponse()
        status, value = r.status, json.loads(r.read())
        c.close()
        return status, value

    def test_a_press_is_checked_again_and_forwarded_as_the_viewers_own_request(self):
        sent = []

        class Answer(io.BytesIO):
            status = 200

        def app(request, timeout=None):
            sent.append((request.get_method(), request.full_url, request.data, dict(request.header_items()), timeout))
            return Answer(b'{"ok":true}')
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=app):
            # Home Assistant's server sends no Origin: a local request all the same
            self.assertEqual(self.post(b' { "press" : true , "dial" : "left" } '), (200, {'ok': True}))
            # this viewer's own page, same origin
            self.assertEqual(self.post({'key': 'warp:red'}, {'Origin': f'http://127.0.0.1:{self.server.server_port}'}), (200, {'ok': True}))
            self.assertEqual(self.post({'turn': -3, 'dial': 'right'}), (200, {'ok': True}))
            self.assertEqual(self.post({'key': 'warp:off'}, {'Content-Type': 'text/plain'}), (200, {'ok': True}),
                             'Never refused for its content type alone')
        self.assertEqual([s[:3] for s in sent], [('POST', 'http://127.0.0.1:27600/v1/deck/press', b'{"dial":"left","press":true}'),
                                                 ('POST', 'http://127.0.0.1:27600/v1/deck/press', b'{"key":"warp:red"}'),
                                                 ('POST', 'http://127.0.0.1:27600/v1/deck/press', b'{"dial":"right","turn":-3}'),
                                                 ('POST', 'http://127.0.0.1:27600/v1/deck/press', b'{"key":"warp:off"}')])
        self.assertTrue(all(s[3].get('Content-type') == 'application/json' for s in sent), 'Sent as JSON, its length declared by urllib')
        self.assertEqual(sent[0][3], {'Content-type': 'application/json'}, 'Built here: one header, nothing of the caller\'s')
        self.assertEqual(sent[0][4], 3, 'It waits 3 s: less than every hop before it')

    def test_a_press_that_is_not_the_contracts_never_leaves_the_viewer(self):
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=AssertionError('Nothing refused is forwarded')):
            for body in ({'key': 9}, {'key': 'claude'}, {'key': 'monitor'}, {'key': 'wallpaper'}, {'dial': 'middle', 'turn': 1},
                         {'dial': 'left', 'turn': 0}, {'dial': 'left', 'turn': True}, {'key': 'theme:ember', 'x': 1},
                         b'{"key":"theme:ember","key":"warp:red"}', b'{"key":"warp:red"}' + b' ' * 239, b'\xff', b'nope'):
                with self.subTest(body=body):
                    self.assertEqual(self.post(body), (422, {'ok': False, 'error': 'refused'}))
            c = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=4)    # no declared length: refused unread
            # the refusal can come back, and the line close, before the body has followed the
            # headers out (a broken pipe, under load): it is read all the same
            with contextlib.suppress(BrokenPipeError, ConnectionResetError):
                c.request('POST', '/api/press', iter([b'{"key":"warp:red"}']), {'Content-Type': 'application/json'}, encode_chunked=True)
            r = c.getresponse()
            self.assertEqual((r.status, json.loads(r.read())), (422, {'ok': False, 'error': 'refused'}))
            c.close()
            self.assertEqual(self.post({'key': 'warp:red'}, {'Origin': 'https://elsewhere.example'})[0], 403)
            self.assertEqual(self.post({'key': 'warp:red'}, {'Host': 'rgb.example'})[0], 403)
            self.assertEqual(self.post({'key': 'warp:red'}, path='/api/presses')[0], 404)
        self.server.access_token = 'v' * 40
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=AssertionError('Nothing unauthorised is forwarded')):
            self.assertEqual(self.post({'key': 'warp:red'})[0], 401)

    def test_the_apps_answer_comes_back_and_anything_else_is_unavailable_and_never_resent(self):
        from urllib.error import HTTPError, URLError

        class Answer(io.BytesIO):
            status = 200
        cases = [(Answer(b'{"ok":true}'), (200, {'ok': True})), (Answer(b'{"ok":"yes"}'), (503, {'ok': False, 'error': 'unavailable'})),
                 (422, (422, {'ok': False, 'error': 'refused'})), (429, (429, {'ok': False, 'error': 'busy'})),
                 (503, (503, {'ok': False, 'error': 'unavailable'})), (405, (503, {'ok': False, 'error': 'unavailable'})),
                 (403, (503, {'ok': False, 'error': 'unavailable'})), (500, (503, {'ok': False, 'error': 'unavailable'})),
                 (URLError('refused'), (503, {'ok': False, 'error': 'unavailable'})),
                 (TimeoutError('timed out'), (503, {'ok': False, 'error': 'unavailable'}))]
        for reply, want in cases:
            calls = []

            def app(request, timeout=None):
                calls.append(request.full_url)
                if isinstance(reply, int):
                    raise HTTPError(request.full_url, reply, 'no', {}, io.BytesIO(b'{"ok":false,"error":"whatever"}'))
                if isinstance(reply, Exception):
                    raise reply
                reply.seek(0)
                return reply
            with self.subTest(reply=reply), patch('orchestratorgb.page.fan_map.urlopen', side_effect=app):
                self.assertEqual(self.post({'dial': 'left', 'turn': 2}), want)
                self.assertEqual(len(calls), 1, 'Sent once, never again: a turn would count twice')

    def test_network_access_requires_a_separate_viewer_token(self):
        with self.assertRaises(ValueError):
            Server(('0.0.0.0', 0), 'http://127.0.0.1:27600')
        self.server.access_token = 'test-viewer-token-' + 'x' * 32
        c, r = self.get('/health'); self.assertEqual(r.status, 401); r.read(); c.close()
        c, r = self.get('/health', {'Authorization': 'Bearer ' + self.server.access_token})
        self.assertEqual(r.status, 200); r.read(); c.close()
        self.assertIsNone(self.server.token, 'Viewer access must not overwrite upstream authentication')


class FrameTests(unittest.TestCase):


    def test_malformed_engine_entries_read_as_unavailable_instead_of_stopping_the_stream(self):
        value = layout(tuple(LIGHTS.items()))
        lighting = {'mouse': {'observed': 'broken', 'desired': ['scene']}, 'ram-0': None,
                    'ram-1': {'observed': {'status': 'ok', 'rendered_colors': 'nope'}}}
        frame = base64.b64decode(lighting_frame(value, lighting))
        self.assertEqual(frame[5:5 + (len(value['devices']) + 7) // 8], bytes((len(value['devices']) + 7) // 8))
        state = lighting_state(value, lighting)['devices']
        self.assertEqual(state['mouse'], {'mode': None, 'status': 'unavailable', 'reason': None})
        self.assertEqual(state['ram-1']['status'], 'ok')


if __name__ == '__main__':
    unittest.main()
