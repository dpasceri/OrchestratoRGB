"""Probe, cache and streaming behavior without touching real hardware."""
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

from ledlab.fan_map import Server, fan_snapshot, motion_snapshot
from ledlab.lighting_layout import layout
from ledlab.state import LIGHTS
from ledlab.viewer_stream import (NO_DECK, NO_DECK_SCREEN, compact_colors, deck_event, deck_screen_event, event_bytes,
                                  lighting_frame, lighting_state, remaining_motion)
from ledlab.linkmap import STRAND_ORDER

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
        self.usb = {'devices': [{'vendor': '1b1c', 'product': '1b5c', 'location': '0x80000204', 'hubs': []}]}
        patcher = patch('ledlab.fan_map.read_usb', lambda: self.usb)
        patcher.start(); self.addCleanup(patcher.stop)
        self.memory = {'modules': [{'slot': 'DDR4_A2', 'model': 'Trident Z RGB', 'part': 'F4-3200C14-16GTZR', 'lit': True}]}
        patcher = patch('ledlab.fan_map.memory_snapshot', lambda: self.memory)
        patcher.start(); self.addCleanup(patcher.stop)
        self.gpus = {'cards': [{'vendor': '1002', 'device': '7551', 'subsystem_vendor': '148c', 'subsystem_device': '2443'}]}
        patcher = patch('ledlab.fan_map.read_gpus', lambda: self.gpus)
        patcher.start(); self.addCleanup(patcher.stop)
        self.cpu = {'model': 'AMD Ryzen 9 5900XT 16-Core Processor', 'temperature_c': 62}
        patcher = patch('ledlab.fan_map.read_cpu', lambda: self.cpu)
        patcher.start(); self.addCleanup(patcher.stop)
        # The screen reading gets its scene from the server; the rest is fixed here.
        patcher = patch('ledlab.fan_map.read_screen', lambda scene: {'saver': True, 'scene': scene, 'lit': False})
        patcher.start(); self.addCleanup(patcher.stop)
        self.display = {'displays': [{'connector': 'DP', 'port': 4, 'ports': 4, 'connected': False, 'width': 5120, 'height': 2160,
                                      'card': {'vendor': '1002', 'device': '7551', 'subsystem_vendor': '148c', 'subsystem_device': '2443'},
                                      'nth': 1, 'alike': 1}]}
        patcher = patch('ledlab.fan_map.Displays.read', lambda displays: self.display)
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
        with patch('ledlab.fan_map.urlopen', side_effect=AssertionError('No engine reads for discovery')):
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

    def test_asset_compression_conditional_cache_and_encoding_variants(self):
        c, r = self.get('/assets/case-live.js', {'Accept-Encoding': 'gzip'})
        self.assertEqual(r.getheader('Content-Encoding'), 'gzip')
        body, etag = r.read(), r.getheader('ETag')
        self.assertEqual(gzip.decompress(body), (Path(__file__).resolve().parent.parent / 'ledlab/case-live.js').read_bytes())
        self.assertLess(len(body), len(gzip.decompress(body)))
        c.close()
        c, r = self.get('/assets/case-live.js', {'Accept-Encoding': 'gzip', 'If-None-Match': etag})
        self.assertEqual(r.status, 304)
        self.assertEqual(r.read(), b'')
        c.close()
        for encoding in ['gzip;q=0', 'gzip;q=bad']:
            c, r = self.get('/assets/case-live.js', {'Accept-Encoding': encoding, 'If-None-Match': etag})
            self.assertEqual(r.status, 200)
            self.assertIsNone(r.getheader('Content-Encoding'))
            self.assertEqual(r.read(), gzip.decompress(body))
            c.close()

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
        with patch('ledlab.fan_map.urlopen', side_effect=engine):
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

    def test_the_screen_takes_its_scene_from_the_motion_read_and_asks_the_engine_nothing(self):
        state = {'desired': {'scene': 'ember'}, 'observed': {'link_sensors': {'channels': {'1': {
            'rpm': {'value': 900, 'status': 'ok', 'sample_age_seconds': 1}}}}}}
        reads = []
        def engine(request, **_):
            reads.append(request.full_url)
            return io.BytesIO(json.dumps(state).encode())
        self.assertIsNone(self.server.feed.read_screen()['scene'], 'Not known before the engine is read')
        with patch('ledlab.fan_map.urlopen', side_effect=engine):
            for scene, shown in [('ember', 'ember'), ('beads', 'beads'), ('firefly', 'firefly'), ('candydrip', 'beads')]:
                with self.subTest(scene=scene):
                    state['desired']['scene'] = scene
                    self.assertEqual(self.server.stream_motion(), motion_snapshot(state), 'The motion event is unchanged')
                    self.assertEqual(self.server.feed.read_screen()['scene'], shown)
        self.assertEqual(reads, ['http://127.0.0.1:27600/v1/state'] * 4, 'One state read serves motion and screen')
        for failure in [OSError('offline'), ValueError('not JSON')]:
            with patch('ledlab.fan_map.urlopen', side_effect=failure):
                self.assertEqual(self.server.stream_motion(), motion_snapshot({}))
            self.assertIsNone(self.server.feed.read_screen()['scene'], 'Engine down: the scene is not known')
        with patch('ledlab.fan_map.urlopen', return_value=io.BytesIO(b'[1, 2]')):
            self.assertEqual(self.server.stream_motion(), motion_snapshot({}))
        self.assertIsNone(self.server.feed.read_screen()['scene'])

    def test_the_deck_events_carry_the_engines_stills_and_replay_on_connect(self):
        state = {'desired': {'scene': 'beads'}, 'observed': {'deck': {'revision': DECK['revision'], 'page': 'main'}}}
        reads = []
        def engine(request, **_):
            self.assertEqual(request.get_method(), 'GET')
            path = request.full_url.split('27600', 1)[1]
            reads.append(path)
            value = {'/v1/state': state, '/v1/deck': DECK, '/v1/deck/screen': SCREEN}.get(path, {})
            return io.BytesIO(json.dumps(value).encode())
        def events(response, names=('deck', 'deck-screen')):
            result, name = {}, None
            while not set(names) <= result.keys():
                line = response.readline().decode().strip()
                if line.startswith('event: '):
                    name = line[7:]
                elif line.startswith('data: ') and name in names:
                    result[name] = json.loads(line[6:])
            return result
        with patch('ledlab.fan_map.urlopen', side_effect=engine):
            c1, r1 = self.get('/api/stream')
            first = events(r1)
            c2, r2 = self.get('/api/stream')
            second = events(r2)
            self.assertEqual(first, second, 'Each connection gets the latest replayed')
            self.assertEqual(second['deck'], DECK, 'The key stills pass through as the engine made them')
            self.assertEqual(second['deck-screen'], SCREEN)
            r1.close(); c1.close(); r2.close(); c2.close()
        self.assertEqual(reads.count('/v1/deck'), 1, 'The stills are read once for their revision')
        self.assertGreaterEqual(reads.count('/v1/deck/screen'), 1)
        self.assertLess(len(event_bytes('deck', DECK)), 1000)

    def test_the_deck_is_read_only_when_its_revision_changes(self):
        state, deck, reads = {'observed': {'deck': {'revision': 'aaaa0001', 'page': 'main'}}}, dict(DECK, revision='aaaa0001'), []
        def engine(request, **_):
            path = request.full_url.split('27600', 1)[1]
            reads.append(path)
            return io.BytesIO(json.dumps(state if path == '/v1/state' else deck).encode())
        def tick():
            self.server.stream_motion()
            return self.server.stream_deck()
        with patch('ledlab.fan_map.urlopen', side_effect=engine):
            for _ in range(3):
                self.assertEqual(tick()['revision'], 'aaaa0001')
            self.assertEqual(reads.count('/v1/deck'), 1)
            state['observed']['deck']['revision'] = deck['revision'] = 'aaaa0002'
            self.assertEqual(tick()['revision'], 'aaaa0002')
            self.assertEqual(tick()['revision'], 'aaaa0002')
            self.assertEqual(reads.count('/v1/deck'), 2)
        with patch('ledlab.fan_map.urlopen', side_effect=OSError('rgb-app restarting')):
            self.assertEqual(tick(), NO_DECK, 'Engine down: no deck')
        with patch('ledlab.fan_map.urlopen', side_effect=engine):
            self.assertEqual(tick()['revision'], 'aaaa0002', 'Back: read again')
            self.assertEqual(reads.count('/v1/deck'), 3)
            del state['observed']['deck']                               # an engine from before the stills
            self.assertEqual(tick(), NO_DECK)
            self.assertEqual(tick(), NO_DECK)
        self.assertEqual(reads.count('/v1/deck'), 3, 'Never asked of an engine that does not name them')
        with patch('ledlab.fan_map.urlopen', side_effect=lambda request, **_: io.BytesIO(
                json.dumps({'observed': {'deck': {'revision': 'ffff0000', 'page': None}}} if request.full_url.endswith('/v1/state')
                           else {'revision': 'ffff0000', 'present': False, 'page': None, 'level': None, 'keys': [None] * 12}).encode())):
            self.assertEqual(tick(), dict(NO_DECK, revision='ffff0000'), 'No deck on the engine: none here')

    def test_the_deck_screen_is_read_only_while_the_deck_is_there(self):
        reads = []
        def engine(request, **_):
            reads.append(request.full_url)
            return io.BytesIO(json.dumps(SCREEN).encode())
        with patch('ledlab.fan_map.urlopen', side_effect=engine):
            self.assertEqual(self.server.stream_deck_screen(), NO_DECK_SCREEN)
            self.assertEqual(reads, [], 'No deck: the screen is not asked for')
            self.server.deck = DECK
            self.assertEqual(self.server.stream_deck_screen(), SCREEN)
            self.assertEqual(self.server.stream_deck_screen(), SCREEN)
        self.assertEqual(reads, ['http://127.0.0.1:27600/v1/deck/screen'] * 2)
        with patch('ledlab.fan_map.urlopen', side_effect=OSError('busy')):
            self.assertEqual(self.server.stream_deck_screen(), SCREEN, 'One failed read keeps the last picture')
        self.server.deck = NO_DECK
        self.assertEqual(self.server.stream_deck_screen(), NO_DECK_SCREEN)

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
        with patch('ledlab.fan_map.urlopen', side_effect=app):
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
        with patch('ledlab.fan_map.urlopen', side_effect=AssertionError('Nothing refused is forwarded')):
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
        with patch('ledlab.fan_map.urlopen', side_effect=AssertionError('Nothing unauthorised is forwarded')):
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
            with self.subTest(reply=reply), patch('ledlab.fan_map.urlopen', side_effect=app):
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
    def test_lighting_frame_is_sized_and_ordered_by_its_layout(self):
        lights = tuple(LIGHTS.items())
        value = layout(lights)
        lighting = {device: {'observed': {'status': 'ok', 'rendered_colors': [[n, i % 256, 7] for i in range(count)]}}
                    for n, (device, count) in enumerate(lights)}
        lighting['fan-2']['observed']['status'] = 'unavailable'
        lighting['ram-0']['observed']['rendered_colors'][0] = [256, 0, 0]
        frame = base64.b64decode(lighting_frame(value, lighting))
        n = len(value['devices'])
        self.assertEqual(frame[0], 1)
        self.assertEqual(frame[1:5].hex(), value['revision'])
        self.assertEqual(len(frame), 5 + (n + 7) // 8 + 3 * value['led_total'])
        for i, device in enumerate(value['devices']):
            with self.subTest(device=device['id']):
                live = bool(frame[5 + i // 8] & (1 << (i % 8)))
                start = 5 + (n + 7) // 8 + 3 * device['first_led']
                pixels = frame[start:start + 3 * device['led_count']]
                if device['id'] in ('fan-2', 'ram-0'):
                    self.assertFalse(live)
                    self.assertEqual(pixels, bytes(len(pixels)))
                else:
                    self.assertTrue(live)
                    self.assertEqual(list(pixels), [c for rgb in lighting[device['id']]['observed']['rendered_colors'] for c in rgb])

    def test_legacy_frame_is_unchanged_by_the_lights_it_does_not_carry(self):
        lighting = {device: {'observed': {'status': 'ok', 'rendered_colors': [[9, 9, 9]] * count}}
                    for device, count in LIGHTS.items() if not device.startswith('fan-') and device != 'case-strip'}
        self.assertEqual(base64.b64decode(compact_colors(fan_snapshot(lighting))), bytes(1028),
                         'Bundled v1 readers reject any other frame size')

    def test_malformed_engine_entries_read_as_unavailable_instead_of_stopping_the_stream(self):
        value = layout(tuple(LIGHTS.items()))
        lighting = {'mouse': {'observed': 'broken', 'desired': ['scene']}, 'ram-0': None,
                    'ram-1': {'observed': {'status': 'ok', 'rendered_colors': 'nope'}}}
        frame = base64.b64decode(lighting_frame(value, lighting))
        self.assertEqual(frame[5:5 + (len(value['devices']) + 7) // 8], bytes((len(value['devices']) + 7) // 8))
        state = lighting_state(value, lighting)['devices']
        self.assertEqual(state['mouse'], {'mode': None, 'status': 'unavailable', 'reason': None})
        self.assertEqual(state['ram-1']['status'], 'ok')

    def test_lighting_state_says_why_a_light_is_dark(self):
        value = layout(tuple(LIGHTS.items()))
        lighting = {'keyboard': {'desired': {'mode': 'onboard'}, 'observed': {
            'status': 'unavailable', 'reason': 'onboard lighting selected', 'rendered_colors': None}}}
        state = lighting_state(value, lighting)
        self.assertEqual(state['revision'], value['revision'])
        self.assertEqual(state['devices']['keyboard'], {'mode': 'onboard', 'status': 'unavailable', 'reason': 'onboard lighting selected'})
        self.assertEqual(lighting_state(value, {})['devices']['mouse']['reason'], 'Engine unavailable')

    def test_deck_answers_that_are_not_stills_read_as_no_deck(self):
        self.assertEqual(deck_event(DECK), DECK)
        self.assertEqual(deck_event(dict(DECK, page='time-warp', level=1))['level'], 1.0)
        self.assertEqual(deck_event(dict(DECK, page='number-pad'))['page'], 'number-pad')
        self.assertEqual(deck_event(dict(DECK, level=7))['level'], 1.0)
        for bad in [None, [], 'deck', dict(DECK, present='yes'), dict(DECK, page='settings'), dict(DECK, level=True),
                    dict(DECK, level=float('nan')), dict(DECK, keys=DECK['keys'][:11]), dict(DECK, keys=DECK['keys'] + [None]),
                    dict(DECK, keys=[7] + DECK['keys'][1:]), dict(DECK, keys=['not base64!'] + DECK['keys'][1:]),
                    dict(DECK, keys=['A' * 40000] + DECK['keys'][1:]), dict(DECK, keys='nope')]:
            with self.subTest(bad=str(bad)[:60]):
                event = deck_event(bad)
                self.assertFalse(event['present'])
                self.assertEqual(event['keys'], [None] * 12)
        self.assertEqual(set(deck_event(DECK)), {'revision', 'present', 'page', 'level', 'keys', 'names', 'dials'})
        # what a press calls each key, and the dials it may turn: only the contract's, else none
        names = deck_event(dict(DECK, names=['theme:claude', 'warp:open', 7, 'key 9'] + [None] * 7 + ['warp:red']))['names']
        self.assertEqual(names, [None, 'warp:open', None, None] + [None] * 7 + ['warp:red'])
        self.assertEqual(deck_event(dict(DECK, names=['warp:open'] * 11))['names'], [None] * 12)
        dials = {'left': {'sets': 'blades', 'value': 'clockwise, slow'}, 'right': {'sets': 'fans', 'value': '50 %'},
                 'middle': {'sets': 'fans', 'value': '1 %'}}
        self.assertEqual(deck_event(dict(DECK, dials=dials))['dials'], {'left': {'sets': 'blades', 'value': 'clockwise, slow'},
                                                                        'right': {'sets': 'fans', 'value': '50 %'}})
        for bad in ([], 'left', {'left': {'sets': 'brightness', 'value': 7}}, {'left': {'sets': 'volume', 'value': '1'}}):
            self.assertEqual(deck_event(dict(DECK, dials=bad))['dials'], {})
        self.assertEqual(deck_screen_event(SCREEN), SCREEN)
        for bad in [None, {}, dict(SCREEN, jpeg=None), dict(SCREEN, jpeg='%%%'), dict(SCREEN, width=True),
                    dict(SCREEN, height=0), dict(SCREEN, width=4000), dict(SCREEN, jpeg='A' * 200000)]:
            with self.subTest(bad=str(bad)[:60]):
                self.assertEqual(deck_screen_event(bad), NO_DECK_SCREEN)

    def test_replayed_telemetry_ages_without_mutating_shared_samples(self):
        sample = motion_snapshot({'observed': {'link_sensors': {'channels': {'1': {
            'rpm': {'value': 0, 'status': 'ok', 'sample_age_seconds': 1},
            'temperature_c': {'value': 24, 'status': 'ok', 'sample_age_seconds': 4}}}}}})
        value = remaining_motion(sample, 1500)['fans'][0]
        self.assertEqual(value['rpm'], 0)
        self.assertEqual(value['valid_for_ms'], 2500)
        self.assertIsNone(value['temperature_c']['value'])
        self.assertEqual(sample['fans'][0]['temperature_c']['value'], 24)


if __name__ == '__main__':
    unittest.main()
