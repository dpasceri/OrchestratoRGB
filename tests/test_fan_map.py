"""Layout persistence is independent of the live hardware API."""
from copy import deepcopy
import gzip
import http.client
import io
import json
from pathlib import Path
import posixpath
import re
import socket
import tempfile
import threading
import unittest
from unittest.mock import patch

from ledlab.fan_map import ASSETS, Server, case_strip_snapshot, engine_lights, motion_snapshot
from ledlab import api, build, fan_map, lighting_layout
from ledlab.lighting_layout import describe, layout, lit_ram, memory_snapshot, ram_modules
from ledlab.state import LIGHTS, STATE_DIR
from ledlab.linkmap import STRAND_ORDER


class LayoutHTTPTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / 'layout.json'
        self.server = Server(('127.0.0.1', 0), 'http://127.0.0.1:27600', layout_path=self.path)
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        self.thread.start()
        self.layout = {'version': 2, 'fans': {f'fan-{ch}': {
            'position': [ch / 10, -2, 3], 'rotation': [-90, 0, 45], 'airflow': 1,
        } for ch in STRAND_ORDER}}

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.directory.cleanup()

    def request(self, method='GET', path='/api/layout', value=None, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        body = json.dumps(value) if value is not None else None
        connection.request(method, path, body, {'Content-Type': 'application/json', **(headers or {})})
        response = connection.getresponse()
        result = response.status, response.read()
        connection.close()
        return result

    def test_layout_round_trip_is_separate_from_hardware(self):
        self.assertEqual(self.request(), (200, b'null'))
        with patch('ledlab.fan_map.urlopen', side_effect=AssertionError('No hardware request allowed')):
            self.assertEqual(self.request('PUT', value=self.layout)[0], 200)
            self.assertEqual(json.loads(self.request()[1]), self.layout)
        self.assertEqual(json.loads(self.path.read_text(encoding='utf-8')), self.layout)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_invalid_edits_preserve_saved_layout(self):
        self.request('PUT', value=self.layout)
        before = self.path.read_bytes()
        for field, value in [('airflow', True), ('airflow', 2), ('position', [0, float('inf'), 0]),
                             ('rotation', [0, 0]), ('position', ['1', 0, 0])]:
            invalid = deepcopy(self.layout)
            invalid['fans']['fan-1'][field] = value
            with self.subTest(field=field, value=value):
                self.assertEqual(self.request('PUT', value=invalid)[0], 422)
                self.assertEqual(self.path.read_bytes(), before)
        invalid = deepcopy(self.layout)
        invalid['fans']['fan-25'] = invalid['fans'].pop('fan-1')
        self.assertEqual(self.request('PUT', value=invalid)[0], 422)
        self.assertEqual(self.path.read_bytes(), before)

    def test_routes_and_origin_do_not_expose_hardware_writes_or_files(self):
        self.assertEqual(self.request('PUT', '/api/fans', self.layout)[0], 404)
        self.assertEqual(self.request('PUT', value=self.layout, headers={'Origin': 'https://example.com'})[0], 403)
        self.assertEqual(self.request(headers={'Host': 'example.com'})[0], 403)
        self.assertEqual(self.request(path='/assets/../../state.py')[0], 404)
        for path in ASSETS:
            self.assertEqual(self.request(path=path)[0], 200)
        self.assertFalse(self.path.exists())

    def send(self, method, path, length, body, more=b''):
        """The status of a request written out byte for byte, its Content-Length as given."""
        host = b'127.0.0.1:%d' % self.server.server_port
        with socket.create_connection(('127.0.0.1', self.server.server_port), timeout=3) as sock:
            sock.sendall(b'%s %s HTTP/1.1\r\nHost: %s\r\nContent-Type: application/json\r\nContent-Length: %s\r\n'
                         b'%sConnection: close\r\n\r\n%s' % (method, path, host, length, more, body))
            answer = b''
            while chunk := sock.recv(4096):
                answer += chunk
        return int(answer.split()[1])

    # Lengths int() reads as n and the app's rule refuses (api._length, 1255768): a sign, an
    # underscore, more than 12 digits, white space that is not a space or a tab.
    NOT_PLAIN = (b'+%d', b'0_%d', b'000000000000%d', b'\xa0%d', b'%d\x0c')

    def test_a_layout_whose_length_is_not_plain_digits_is_not_saved(self):
        body = json.dumps(self.layout).encode()
        for length in (form % len(body) for form in self.NOT_PLAIN):
            with self.subTest(length=length):
                self.assertEqual(int(length.decode('latin-1')), len(body))
                self.assertEqual(self.send(b'PUT', b'/api/layout', length, body), 422)
                self.assertFalse(self.path.exists())
        self.assertEqual(self.send(b'PUT', b'/api/layout', b' %d\t' % len(body), body), 200)     # the spaces and tabs are the header's own
        self.assertEqual(json.loads(self.path.read_text(encoding='utf-8')), self.layout)

    def test_a_press_or_an_order_whose_length_is_not_plain_digits_is_refused_unread(self):
        """Refused (422) and never forwarded, as the app refuses one (docs/API.md: malformed
        framing); the same press and order with the length in plain digits go on."""
        sent = []

        class Answer(io.BytesIO):
            status = 200

        def app(request, timeout=None):
            sent.append(request.full_url)
            return Answer(b'{"ok":true}')
        own = b'Origin: http://127.0.0.1:%d\r\n' % self.server.server_port      # the mapper's door: this viewer's own page
        with patch('ledlab.fan_map.urlopen', side_effect=app):
            for path, body, more, to in ((b'/api/press', b'{"key":"warp:red"}', b'', '/v1/deck/press'),
                                         (b'/api/map', b'{"machine":"1","order":"forget","device":"AB12-3"}', own, '/v1/machines/order')):
                sent.clear()
                for length in (form % len(body) for form in self.NOT_PLAIN):
                    with self.subTest(path=path, length=length):
                        self.assertEqual(int(length.decode('latin-1')), len(body))
                        self.assertEqual(self.send(b'POST', path, length, body, more), 422)
                        # unread: with the body held back the answer still comes (a viewer that read
                        # first would wait for it, and send() would time out)
                        self.assertEqual(self.send(b'POST', path, length, b'', more), 422)
                        self.assertEqual(sent, [], 'Never forwarded')
                with self.subTest(path=path, length='plain'):
                    self.assertEqual(self.send(b'POST', path, b' %d\t' % len(body), body, more), 200)
                    self.assertEqual(sent, ['http://127.0.0.1:27600' + to])

    def test_the_viewer_reads_a_length_as_the_app_does(self):
        """fan_map._length is the app's rule (api._length) written again: the two read every
        length alike, even another script's digits, which int() takes and no request can
        carry (its header is read as Latin-1)."""
        for text in ('26', ' 26\t', '0', '000000000026', '999999999999', '0000000000026', '+26', '-26', '2_6', '0_26', '26 26',
                     '', ' \t', '\xa026', '26\x0c', '\x0b26', '\u0662\u0666', '\uff12\uff16', '\u00b2', '1e3', '0x1a', '26.0'):
            with self.subTest(text=text):
                self.assertEqual(fan_map._length(text), api._length(text))
        self.assertEqual(fan_map._length(' 26\t'), 26)
        self.assertEqual(int('\u0662\u0666'), 26)
        self.assertIsNone(fan_map._length('\u0662\u0666'), "another script's digits: int() takes them, neither door does")

    def test_the_monitors_remembered_socket_lives_in_the_state_directory_unless_told(self):
        self.assertEqual(self.server.displays.path, STATE_DIR / 'displays.json')
        self.assertIsNone(self.server.displays.remembered, 'Nothing is read before a stream asks')
        path = Path(self.directory.name) / 'displays.json'
        other = Server(('127.0.0.1', 0), 'http://127.0.0.1:27600', layout_path=self.path, display_path=path)
        self.addCleanup(other.server_close)
        self.assertEqual(other.displays.path, path)

    def test_unreadable_existing_layout_is_not_treated_as_empty(self):
        self.path.write_text('{broken')
        self.assertEqual(self.request()[0], 503)
        self.assertEqual(self.path.read_text(encoding='utf-8'), '{broken')

    def test_live_strip_is_read_through_existing_engine_api(self):
        pixels = [[i, i + 20, i + 40] for i in range(13)]
        lighting = {'case-strip': {'observed': {
            'status': 'ok', 'rendered_colors': pixels + [[22, 33, 44]] * 51}}}
        with patch('ledlab.fan_map.urlopen', return_value=io.BytesIO(json.dumps(lighting).encode())) as get:
            status, body = self.request(path='/api/fans')
        self.assertEqual(status, 200)
        request = get.call_args.args[0]
        self.assertEqual(request.get_method(), 'GET')
        self.assertEqual(request.full_url, 'http://127.0.0.1:27600/v1/lighting')
        data = json.loads(body)
        self.assertEqual(len(data['fans']), 12)
        self.assertEqual(data['case_strip']['colors'], pixels)
        self.assertEqual(data['case_strip']['led_count'], 13)
        self.assertEqual(data['case_strip']['tail_color'], [22, 33, 44])
        with patch('ledlab.fan_map.urlopen', side_effect=OSError('offline')):
            status, body = self.request(path='/api/fans')
        self.assertEqual(status, 503)
        self.assertIsNone(json.loads(body)['case_strip']['colors'])
        self.assertEqual(self.request('PUT', '/api/fans', lighting)[0], 404)

    def test_lighting_snapshot_describes_and_carries_every_light(self):
        lighting = {device: {'led_count': count, 'desired': {'mode': 'scene'},
                             'observed': {'status': 'ok', 'reason': None, 'rendered_colors': [[1, 2, 3]] * count}}
                    for device, count in LIGHTS.items()}
        lighting['keyboard'].update(desired={'mode': 'onboard'}, observed={
            'status': 'unavailable', 'reason': 'onboard lighting selected', 'rendered_colors': None})
        with patch('ledlab.fan_map.urlopen', return_value=io.BytesIO(json.dumps(lighting).encode())):
            status, body = self.request(path='/api/lighting')
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(set(data['devices']), set(LIGHTS))
        self.assertEqual(data['devices']['mouse']['colors'], [[1, 2, 3]] * 4)
        self.assertEqual(data['devices']['keyboard'], {'mode': 'onboard', 'status': 'unavailable',
                                                       'reason': 'onboard lighting selected', 'colors': None})
        self.assertEqual(data['layout']['format'], 'rgb8-lights-v1')
        with patch('ledlab.fan_map.urlopen', side_effect=OSError('offline')):
            status, body = self.request(path='/api/lighting')
        self.assertEqual(status, 503)
        self.assertTrue(all(d['colors'] is None for d in json.loads(body)['devices'].values()))

    def test_motion_reads_measured_sensors_and_has_no_write_route(self):
        state = {'observed': {'link_sensors': {'channels': {'1': {'rpm': {
            'value': 1500, 'status': 'ok', 'sample_age_seconds': 1.5}, 'temperature_c': {
            'value': 23.9, 'status': 'ok', 'sample_age_seconds': .5}}}}}}
        with patch('ledlab.fan_map.urlopen', return_value=io.BytesIO(json.dumps(state).encode())) as get:
            status, body = self.request(path='/api/motion')
        self.assertEqual(status, 200)
        self.assertEqual(get.call_args.args[0].get_method(), 'GET')
        self.assertEqual(get.call_args.args[0].full_url, 'http://127.0.0.1:27600/v1/state')
        values = {v['id']: v for v in json.loads(body)['fans']}
        self.assertEqual(values['fan-1']['rpm'], 1500)
        self.assertEqual(values['fan-1']['valid_for_ms'], 3500)
        self.assertEqual(values['fan-1']['temperature_c'], {'value': 23.9, 'status': 'ok', 'valid_for_ms': 4500})
        self.assertIsNone(values['psu']['rpm'])
        self.assertEqual(self.request('PUT', '/api/motion', state)[0], 404)
        with patch('ledlab.fan_map.urlopen', side_effect=OSError('offline')):
            status, body = self.request(path='/api/motion')
        self.assertEqual(status, 503)
        self.assertTrue(all(v['rpm'] is None for v in json.loads(body)['fans']))
        self.assertTrue(all(v.get('temperature_c', {}).get('value') is None for v in json.loads(body)['fans']))


class MotionSnapshotTests(unittest.TestCase):
    def test_qx_temperatures_map_to_their_own_fans_and_expire_independently(self):
        channels = {str(ch): {'temperature_c': {'value': 20 + ch / 10, 'status': 'ok', 'sample_age_seconds': 2}}
                    for ch in (1, 2, 3, 4, 5, 6, 13, 14, 15, 16, 17, 18, 25)}
        state = {'observed': {'link_sensors': {'channels': channels}}}
        values = {v['id']: v for v in motion_snapshot(state)['fans']}
        qx = {1, 2, 4, 6, 13, 15, 18}
        self.assertEqual({v['id'] for v in values.values() if 'temperature_c' in v}, {f'fan-{ch}' for ch in qx})
        for ch in qx:
            item = values[f'fan-{ch}']
            self.assertIsNone(item['rpm'])
            self.assertEqual(item['temperature_c'], {'value': 20 + ch / 10, 'status': 'ok', 'valid_for_ms': 3000})
        channels['1']['rpm'] = {'value': 1500, 'status': 'ok', 'sample_age_seconds': 1}
        for value, age, status in [(0, 1, 'ok'), (22, 5, 'ok'), (22, -1, 'ok'), (True, 1, 'ok'),
                                   (float('nan'), 1, 'ok'), (22, float('inf'), 'ok'),
                                   (-41, 1, 'ok'), (151, 1, 'ok'), (22, 1, 'unavailable')]:
            with self.subTest(value=value, age=age, status=status):
                channels['1']['temperature_c'] = {'value': value, 'sample_age_seconds': age, 'status': status}
                item = next(v for v in motion_snapshot(state)['fans'] if v['id'] == 'fan-1')
                self.assertEqual(item['rpm'], 1500)
                self.assertEqual(item['temperature_c']['value'], 0 if value == 0 else None)
        state['observed']['link_sensors']['status'] = 'unavailable'
        self.assertTrue(all(v.get('temperature_c', {}).get('value') is None for v in motion_snapshot(state)['fans']))

    def test_zero_rpm_is_live_but_stale_or_invalid_samples_are_unknown(self):
        state = {'desired': {'fan_percent': 100}, 'observed': {'link_sensors': {'channels': {}}}}
        channels = state['observed']['link_sensors']['channels']
        channels['25'] = {'rpm': {'value': 0, 'status': 'ok', 'sample_age_seconds': 1}}
        values = {v['id']: v for v in motion_snapshot(state)['fans']}
        self.assertEqual(len(values), 13)
        self.assertEqual(values['psu'], {'id': 'psu', 'rpm': 0, 'status': 'ok', 'valid_for_ms': 4000})
        self.assertIsNone(values['fan-1']['rpm'])
        for value, age, status in [(1500, 5, 'ok'), (1500, -1, 'ok'), (True, 1, 'ok'),
                                   (-5, 1, 'ok'), (float('nan'), 1, 'ok'),
                                   (1000, float('inf'), 'ok'), (1000, 1, 'unavailable')]:
            with self.subTest(value=value, age=age, status=status):
                channels['1'] = {'rpm': {'value': value, 'sample_age_seconds': age, 'status': status}}
                item = next(v for v in motion_snapshot(state)['fans'] if v['id'] == 'fan-1')
                self.assertIsNone(item['rpm'])
                self.assertEqual(item['valid_for_ms'], 0)


class CaseStripSnapshotTests(unittest.TestCase):
    def test_padding_is_not_exposed_as_physical_leds_or_guessed_tail_mapping(self):
        pixels = [[1, 2, 3]] * 13
        value = {'case-strip': {'observed': {'status': 'ok',
                 'rendered_colors': pixels + [[4, 5, 6], [7, 8, 9]]}}}
        result = case_strip_snapshot(value)
        self.assertEqual(result['colors'], pixels)
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['tail_status'], 'unmapped')
        self.assertIsNone(result['tail_color'])

    def test_unavailable_and_malformed_pixels_never_keep_old_colors(self):
        for status, colors in [('unavailable', [[1, 2, 3]] * 64),
                               ('ok', [[1, 2, 3]] * 12),
                               ('ok', [[True, 2, 3]] * 13),
                               ('ok', [[-1, 2, 3]] * 13),
                               ('ok', [[1, 2, 256]] * 13),
                               ('ok', None)]:
            with self.subTest(status=status, colors=colors):
                result = case_strip_snapshot({'case-strip': {'observed': {
                    'status': status, 'rendered_colors': colors}}})
                self.assertEqual(result['status'], 'unavailable')
                self.assertIsNone(result['colors'])
                self.assertIsNone(result['tail_color'])


class LightingLayoutTests(unittest.TestCase):
    def test_every_registered_light_is_described_with_maps_that_cover_it(self):
        value = layout(tuple(LIGHTS.items()))
        self.assertEqual([d['id'] for d in value['devices']], list(LIGHTS))
        self.assertEqual(value['led_total'], sum(LIGHTS.values()))
        first = 0
        for device in value['devices']:
            with self.subTest(device=device['id']):
                self.assertNotEqual(device['kind'], 'unknown')
                self.assertEqual(device['led_count'], LIGHTS[device['id']])
                self.assertEqual(device['first_led'], first)
                first += device['led_count']
                if 'zones' in device:
                    self.assertEqual(sum(z['count'] for z in device['zones']), device['led_count'])
        devices = {d['id']: d for d in value['devices']}
        self.assertEqual([z['name'] for z in devices['fan-1']['zones']],
                         ['front outer ring', 'back outer ring', 'front inner ring', 'back inner ring'])
        self.assertEqual([z['count'] for z in devices['fan-3']['zones']], [12, 6])
        self.assertEqual(devices['mouse']['led_names'], ['front', 'scroll', 'logo', 'rear'])
        self.assertEqual(devices['headset-stand']['led_names'], ['back', 'back-right', 'right', 'front-right', 'logo',
                                                               'front', 'front-left', 'left', 'back-left'])
        self.assertEqual(devices['mousepad']['led_names'], ['edge', 'right-end', 'logo'])
        self.assertEqual(len(devices['keyboard']['keys']), 146)
        self.assertIn('A', devices['keyboard']['keys'])
        self.assertIsNone(devices['keyboard']['keys'][0], 'Slots without a key are null, not "none"')
        # The top light bar: its seven blocks' slots, left to right as the owner
        # sits, slots no key sits in.
        self.assertEqual(devices['keyboard']['bar'], [139, 140, 141, 142, 143, 144, 145])
        self.assertTrue(all(devices['keyboard']['keys'][slot] is None for slot in devices['keyboard']['bar']))
        self.assertEqual(devices['case-strip']['zones'][1], {'name': 'downstream', 'start': 13, 'count': 51, 'mapped': False,
                         'note': 'After the strip: positions 13 and 14 show at the left end of the front light line, the rest are not seen'})

    def test_new_or_changed_hardware_is_described_generically_never_dropped_or_mismapped(self):
        self.assertEqual(describe('cpu-cooler', 24), {'id': 'cpu-cooler', 'kind': 'unknown', 'name': 'cpu-cooler', 'led_count': 24})
        self.assertNotIn('zones', describe('mouse', 5))
        self.assertNotIn('led_names', describe('headset-stand', 8))
        self.assertNotIn('led_names', describe('mousepad', 4))
        self.assertNotIn('keys', describe('keyboard', 100))
        # The bar's slots are the firmware 2 keyboard's: on any other count it is left out.
        for count in (100, 142, 145, 147):
            self.assertNotIn('bar', describe('keyboard', count), count)
        self.assertNotIn('grid', describe('deck-keys', 15))
        self.assertNotIn('zones', describe('case-strip', 10))
        self.assertEqual(describe('fan-99', 34)['kind'], 'unknown')

    def test_ram_takes_its_slots_and_models_from_the_firmware_table(self):
        # This board's table today: one unlit and one lit stick per channel,
        # and an empty slot the firmware lists without a size.
        rows = [(0, 'DIMM 0', 'A', 'F4-3600C14-16GVKA'), (1, 'DIMM 1', 'A', 'F4-3200C14-16GTZR'),
                (2, 'DIMM 0', 'B', 'F4-3600C14-16GVKA'), (3, 'DIMM 1', 'B', 'F4-3200C14-16GTZR')]
        stick = lambda n, dimm, channel, part, size=17179869184: (
            f'E:MEMORY_DEVICE_{n}_SIZE={size}\nE:MEMORY_DEVICE_{n}_LOCATOR={dimm}\n'
            f'E:MEMORY_DEVICE_{n}_BANK_LOCATOR=P0 CHANNEL {channel}\nE:MEMORY_DEVICE_{n}_PART_NUMBER={part}\n')
        with tempfile.TemporaryDirectory() as directory:
            table = Path(directory) / '+dmi:id'
            table.write_text('I:1\nE:MEMORY_ARRAY_NUM_DEVICES=5\n' + ''.join(stick(*row) for row in reversed(rows))
                             + 'E:MEMORY_DEVICE_4_LOCATOR=DIMM 2\nE:MEMORY_DEVICE_4_BANK_LOCATOR=P0 CHANNEL A\n')
            ripjaws, trident = {'model': 'Ripjaws V', 'part': 'F4-3600C14-16GVKA', 'lit': False}, {'model': 'Trident Z RGB', 'part': 'F4-3200C14-16GTZR', 'lit': True}
            self.assertEqual(ram_modules(table), ({'slot': 'DDR4_A1', **ripjaws}, {'slot': 'DDR4_B1', **ripjaws},
                                                  {'slot': 'DDR4_A2', **trident}, {'slot': 'DDR4_B2', **trident}))
            self.assertEqual(lit_ram(table), ({'slot': 'DDR4_A2', 'model': 'Trident Z RGB', 'part': 'F4-3200C14-16GTZR'},
                                              {'slot': 'DDR4_B2', 'model': 'Trident Z RGB', 'part': 'F4-3200C14-16GTZR'}))
            with patch.object(lighting_layout, 'DMI_TABLE', table):
                self.assertEqual(describe('ram-0', 5), {'id': 'ram-0', 'kind': 'ram', 'name': 'Trident Z RGB in DDR4_A2', 'led_count': 5,
                                                        'position': 'near', 'slot': 'DDR4_A2', 'model': 'Trident Z RGB', 'part': 'F4-3200C14-16GTZR'})
                self.assertEqual(describe('ram-1', 5)['slot'], 'DDR4_B2')
                self.assertEqual(memory_snapshot(), {'modules': [dict(m) for m in ram_modules(table)]})
            # The engine numbers lit sticks DIMM 0 of each channel first, then
            # DIMM 1; a series not known here keeps its part number, unlit.
            table.write_text(stick(0, 'DIMM 1', 'A', 'F4-3200C14-16GTZR') + stick(1, 'DIMM 0', 'B', 'F4-3200C14-16GTZR')
                             + stick(2, 'DIMM 0', 'A', 'CMK16GX4M2B3200C16'))
            ram_modules.cache_clear()
            self.assertEqual([s['slot'] for s in lit_ram(table)], ['DDR4_B1', 'DDR4_A2'])
            self.assertEqual(ram_modules(table)[0], {'slot': 'DDR4_A1', 'model': 'CMK16GX4M2B3200C16', 'part': 'CMK16GX4M2B3200C16', 'lit': False})
            with patch.object(lighting_layout, 'DMI_TABLE', Path(directory) / 'missing'):
                self.assertEqual(lit_ram(Path(directory) / 'missing'), ())
                self.assertEqual(memory_snapshot(), {'modules': []})
                # Without the table a stick is still described, just not placed.
                self.assertEqual(describe('ram-1', 5), {'id': 'ram-1', 'kind': 'ram', 'name': 'RAM stick (far)', 'led_count': 5, 'position': 'far'})

    def test_revision_changes_exactly_when_the_layout_does(self):
        lights = tuple(LIGHTS.items())
        self.assertEqual(layout(lights)['revision'], layout(tuple(list(lights)))['revision'])
        self.assertNotEqual(layout(lights)['revision'], layout(lights + (('cpu-cooler', 24),))['revision'])
        self.assertNotEqual(layout(lights)['revision'], layout(tuple((i, c + (i == 'ram-1')) for i, c in lights))['revision'])

    def test_engine_lights_rejects_malformed_inventories(self):
        self.assertEqual(engine_lights({'mouse': {'led_count': 4}}), (('mouse', 4),))
        for bad in [{}, [], {'mouse': {'led_count': True}}, {'mouse': {'led_count': -1}},
                    {'mouse': {'led_count': '4'}}, {'mouse': 4}, {'mouse': {}}]:
            with self.subTest(bad=bad):
                self.assertIsNone(engine_lights(bad))


class CasePageTests(unittest.TestCase):
    """The case page Home Assistant shows: a loader before any script, every
    module it loads served and preloaded, and only the lighting events read."""
    root = Path(__file__).resolve().parent.parent / 'ledlab'

    def test_the_page_paints_a_loader_before_any_script(self):
        page = (self.root / 'case-view.html').read_text(encoding='utf-8')
        loader = re.search(r'<div id="loader"[^>]*>', page).group(0)
        self.assertNotIn('hidden', loader)
        css = re.search(r'<style>(.*?)</style>', page, re.S).group(1)
        self.assertIn('html.ready #loader,html.failed #loader{opacity:0}', css)
        self.assertIn('html.ready canvas{opacity:1}', css)

    def test_every_module_the_page_loads_is_served_and_preloaded(self):
        page = (self.root / 'case-view.html').read_text(encoding='utf-8')
        imports = re.findall(r"""import\(['"]\./([^'"]+)['"]\)""", page)
        imports += ['assets/' + p for p in re.findall(r'"three":"\./assets/([^"]+)"', page)]
        seen, queue = set(), list(imports)
        served = {path.lstrip('/'): name for path, name in ASSETS.items()}
        while queue:
            route = queue.pop()
            if route in seen:
                continue
            seen.add(route)
            self.assertIn(route, served, route)
            # a module the viewer writes itself is read as it is answered, not from a file
            source = served[route]() if callable(served[route]) else (self.root / served[route]).read_text(encoding='utf-8')
            base = posixpath.dirname(route)
            for spec in re.findall(r"""(?:from|import)\s*\(?\s*['"](\.{1,2}/[^'"]+)['"]""", source):
                queue.append(posixpath.normpath(posixpath.join(base, spec)))
        preloaded = {'assets/' + p for p in re.findall(r'<link rel="modulepreload" href="\./assets/([^"]+)">', page)}
        self.assertEqual(preloaded, seen - {'case'})

    def test_the_view_reads_only_the_lighting_events(self):
        live = (self.root / 'case-live.js').read_text(encoding='utf-8')
        listened = set(re.findall(r"listen\('([a-z-]+)'", live))
        # ('machines': the paired slaves' placed devices, for a slave's fans in its drawn case)
        self.assertEqual(listened, {'lighting-layout', 'lighting-clock', 'lighting', 'lighting-state', 'usb', 'memory', 'gpus', 'cpu',
                                    'screen', 'display', 'deck', 'deck-screen', 'machines', 'machine-lighting', 'machine-screen', 'machine-screen-pictures',
                                    'motion', 'layout', 'heartbeat'})

    def test_the_decks_pictures_come_only_from_the_stream_as_data_images(self):
        # The page's policy allows `data:` images and nothing fetched; blob: URLs are refused there.
        live = (self.root / 'case-live.js').read_text(encoding='utf-8')
        self.assertIn("'data:image/jpeg;base64,'", live)
        for name in ('fetch(', 'new Blob', 'XMLHttpRequest'):
            self.assertNotIn(name, live)
        for path in sorted(self.root.glob('case-*.js')):
            for name in ('createObjectURL', 'blob:'):
                self.assertNotIn(name, path.read_text(encoding='utf-8'), f'{path.name} uses {name}')

    def test_a_press_names_only_what_the_stream_names(self):
        # The name a press sends is the app's own, from the deck event: the page never makes one up.
        for name in ('case-view.js', 'case-live.js', 'case-keyboard.js', 'case-parent.js'):
            code = re.sub(r'//[^\n]*|/\*.*?\*/', '', (self.root / name).read_text(encoding='utf-8'), flags=re.S)
            self.assertIsNone(re.search(r'''['"`](theme|warp|key|dial):''', code), name)
        # Only the parent bridge speaks to the Home Assistant card, with the contract's message.
        for path in sorted(self.root.glob('case-*.js')):
            self.assertEqual('rgb-viewer-press' in path.read_text(encoding='utf-8'), path.name == 'case-parent.js', path.name)

    def test_pressing_listens_to_no_key(self):
        # Taps on the model and clicks on a card's buttons only: the page's own key handling is what
        # it was (Escape closes its cards, the arrow keys move the camera), and nothing reads typing.
        listened = [(path.name, kind) for path in sorted(self.root.glob('case-*.js'))
                    for kind in re.findall(r"""addEventListener\(['"](key\w*|input|beforeinput|composition\w*|paste)['"]""", path.read_text(encoding='utf-8'))]
        self.assertEqual(listened, [('case-view.js', 'keydown')])
        self.assertEqual(sum(path.read_text(encoding='utf-8').count('listenToKeyEvents') for path in self.root.glob('case-*.js')), 1)

    def test_the_page_uses_no_storage_its_sandbox_refuses(self):
        # Home Assistant shows this page in an opaque-origin sandbox, where these all throw.
        for path in sorted(self.root.glob('case-*.js')):
            for name in ('localStorage', 'sessionStorage', 'indexedDB', 'document.cookie'):
                self.assertNotIn(name, path.read_text(encoding='utf-8'), f'{path.name} uses {name}')


class BuildModuleTests(unittest.TestCase):
    """GET /assets/case-build.js: this PC's build as a module for the page, which the page's files import
    as ./case-build.js. The viewer writes it from the checked build (ledlab/build.py) and from nothing
    else, and answers it as it answers the page's files. The file of that name in ledlab/ is the sample
    build written the same way, and is never what is answered."""
    ADDRESS = '/assets/case-build.js'
    FILE = Path(fan_map.__file__).parent / 'case-build.js'

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.server = Server(('127.0.0.1', 0), 'http://127.0.0.1:27600', layout_path=self.folder / 'layout.json')
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        self.thread.start()
        self.addCleanup(self.stop)

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def get(self, path=ADDRESS, **headers):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        connection.request('GET', path, headers=headers)
        response = connection.getresponse()
        result = response.status, {name.lower(): value for name, value in response.getheaders()}, response.read()
        connection.close()
        return result

    def held(self, value):
        """The build of a PC whose folder holds `value` as its build.json, as build.read gives it."""
        (self.folder / 'build.json').write_text(value if isinstance(value, str) else json.dumps(value), encoding='utf-8')
        return build.read(self.folder)

    def said(self, text):
        """The data a module's text holds, which is all it holds: a line of comment, then one line that is
        one export of one JSON value (json.loads takes nothing that goes on after the value's end)."""
        self.assertTrue(text.isascii(), 'every character past plain ASCII is an escape')
        comment, line, end = text.split('\n')
        self.assertTrue(comment.startswith('// ') and end == '', text[:120])
        self.assertTrue(line.startswith('export const BUILD = {') and line.endswith('};'), line[:120])
        return json.loads(line[len('export const BUILD = '):-1])

    @staticmethod
    def plain(built):
        """A build as JSON holds it: a place as a list."""
        return json.loads(json.dumps(built))

    def test_the_address_is_one_of_the_pages_modules_and_what_is_answered_is_written(self):
        self.assertIn(self.ADDRESS, ASSETS)
        self.assertIs(ASSETS[self.ADDRESS], fan_map.build_module)
        # the shape a parent that passes the page through lets by (AGENTS.md, "The case viewer is what Home Assistant shows")
        self.assertRegex(self.ADDRESS, r'\A/assets/[a-z][a-z0-9-]*\.js\Z')
        self.assertEqual([path for path, name in ASSETS.items() if not isinstance(name, str)], [self.ADDRESS], 'the one module that is written')
        self.assertNotIn(self.FILE.name, [name for name in ASSETS.values() if isinstance(name, str)], 'no address is answered with the file')
        self.assertEqual(self.get('/assets/build.js')[0], 404)       # the name it had before the page's files read it

    def test_the_file_of_its_name_is_the_sample_build_written_the_same_way(self):
        """ledlab/case-build.js: what the tests that load the page's files from the folder import, and what a
        reader of the code finds. It is what build_module writes of the sample, byte for byte, so a sample
        that changes without it (or the other way round) fails here: python3 -c "from ledlab import build,
        fan_map; open('ledlab/case-build.js', 'wb').write(fan_map.build_module(build.sample()).encode('ascii'))"
        writes it again."""
        self.assertEqual(self.FILE.read_bytes(), fan_map.build_module(build.sample()).encode('ascii'))
        self.assertEqual(self.said(self.FILE.read_text(encoding='ascii')), self.plain(build.sample()))

    def test_the_file_is_never_what_is_answered(self):
        found = self.held({'places': {'mouse': [1, 2, 3]}, 'poses': {'pad': [-900, 700, 80]}})
        self.assertEqual(found.problems, ())
        with patch.object(fan_map.build, 'get', lambda: build.read(self.folder).build), \
                patch.object(fan_map.Handler, 'static_reply', side_effect=AssertionError('a file was read for it')):
            status, _, body = self.get()
        self.assertEqual(status, 200)
        self.assertNotEqual(body, self.FILE.read_bytes())
        told = self.said(body.decode('ascii'))
        self.assertEqual((told['places']['mouse'], told['poses']['pad']), ([1.0, 2.0, 3.0], [-900.0, 700.0, 80.0]))

    def test_it_answers_the_checked_build_as_one_export_of_plain_data(self):
        status, headers, body = self.get()
        self.assertEqual((status, headers['content-type']), (200, 'text/javascript; charset=utf-8'))
        self.assertEqual(body.decode('ascii'), fan_map.build_module())
        told = self.said(body.decode('ascii'))
        self.assertEqual(told, self.plain(build.get()))
        self.assertEqual(list(told), list(build.PARTS))
        self.assertTrue(all(type(at) is list and len(at) == 3 and all(type(n) is float for n in at)
                            for part in ('fans', 'places', 'poses') for at in told[part].values()))
        self.assertTrue(all(type(length) is float for length in told['distances'].values()))
        self.assertTrue(all(type(word) is str for part in ('names', 'about', 'cards', 'second-pc') for word in told[part].values()))
        self.assertEqual(self.said(fan_map.build_module(build.sample())), self.plain(build.sample()))

    def test_it_is_kept_and_asked_about_again_as_the_pages_files_are(self):
        status, headers, body = self.get()
        _, of_a_file, _ = self.get('/assets/case-parent.js')
        self.assertEqual(sorted(headers), sorted(of_a_file))
        for name in ('cache-control', 'vary', 'content-type', 'x-content-type-options', 'content-security-policy'):
            self.assertEqual(headers[name], of_a_file[name], name)
        self.assertEqual(headers['cache-control'], 'private, no-cache')
        self.assertEqual(self.get(**{'If-None-Match': headers['etag']})[::2], (304, b''))
        status, packed, small = self.get(**{'Accept-Encoding': 'gzip'})
        self.assertEqual((status, packed['content-encoding'], gzip.decompress(small)), (200, 'gzip', body))
        self.assertNotEqual(packed['etag'], headers['etag'])
        self.assertEqual(self.get(**{'Host': 'example.com'})[0], 403)

    def test_a_wrong_build_json_gives_the_sample(self):
        of_the_sample = fan_map.build_module(build.sample())
        for wrong in ('{', {'places': {'mouse': [1, 2, 3], 'sofa': [1, 2, 3]}}, {'names': {'case-strip': 'a\nb'}}, {'programs': ['x']}, [],
                      {'cards': {'card-top': 'a card nobody has drawn'}}, {'poses': {'pad': [0, 0, 1e9]}}, {'second-pc': {'cooler': True}},
                      {'about': {'antenna': 'a\u2028b'}}, {'distances': {'eyes': -1}}):
            with self.subTest(wrong=wrong):
                found = self.held(wrong)
                self.assertTrue(found.problems)
                self.assertEqual(fan_map.build_module(found.build), of_the_sample)
                with patch.object(fan_map.build, 'get', lambda: build.read(self.folder).build):
                    self.assertEqual(self.get()[2].decode('ascii'), of_the_sample)

    def test_a_right_build_json_is_what_the_page_is_told(self):
        found = self.held({'places': {'mouse': [-600, 20.5, 300]}, 'names': {'power-supply': 'A made-up supply'},
                           'poses': {'mouse': [-600, 300, 90]}, 'distances': {'keyboard': 60}, 'cards': {'card-top': 'powercolor'},
                           'second-pc': {'card': 'none', 'head': 'front'}, 'about': {'antenna': 'A radio.'}})
        with patch.object(fan_map.build, 'get', lambda: build.read(self.folder).build):
            told = self.said(self.get()[2].decode('ascii'))
        self.assertEqual(told, self.plain(found.build))
        self.assertEqual((told['places']['mouse'], told['names']['power-supply']), ([-600.0, 20.5, 300.0], 'A made-up supply'))
        self.assertEqual(told['places']['stand'], list(build.sample()['places']['stand']))
        self.assertEqual((told['poses']['mouse'], told['distances']['keyboard'], told['cards'], told['about']['antenna']),
                         ([-600.0, 300.0, 90.0], 60.0, {'card-top': 'powercolor', 'card-middle': 'turbo', 'card-bottom': 'powercolor'}, 'A radio.'))
        self.assertEqual(told['second-pc'], {**build.sample()['second-pc'], 'card': 'none', 'head': 'front'})

    def test_nothing_but_the_checked_data_is_in_it(self):
        """No text of the PC's file, no path, and nothing else of the folder, where keys are kept."""
        (self.folder / 'beat.key').write_text('A-MARK-IN-ANOTHER-FILE')
        found = self.held('{"places":\t{"mouse": [6.0E2,   2e1, -3.00000]},\n\n "names": {"case-strip": "A\\u0020strip"}}')
        self.assertEqual((found.problems, found.build['places']['mouse'], found.build['names']['case-strip']), ((), (600.0, 20.0, -3.0), 'A strip'))
        text = fan_map.build_module(found.build)
        self.assertEqual(self.said(text), self.plain(found.build))
        self.assertIn('"mouse":[600.0,20.0,-3.0]', text)
        for absent in ('6.0E2', '2e1', '3.00000', '\t', 'u0020', str(self.folder), self.folder.name, 'build.json', 'beat.key', 'A-MARK-IN-ANOTHER-FILE'):
            self.assertNotIn(absent, text)
        # a build handed over with more in it than a build has: only the parts are written
        more = {**found.build, 'folder': str(self.folder), 'problems': ['a line about the file']}
        self.assertEqual(fan_map.build_module(more), text)

    def test_an_odd_label_is_one_string_of_the_module_whatever_it_holds(self):
        for label in ('"; export const X = 1; //', '</script><script>alert(1)</script>', 'a \\ and a \\" and a \\\\', "' ` ${BUILD} */ /*",
                      'Größe 電源 №7', '};\\nexport default 1'):
            with self.subTest(label=label):
                found = self.held({'names': {'case-strip': label, 'page': label}, 'about': {'antenna': label}})
                self.assertEqual(found.problems, ())
                told = self.said(fan_map.build_module(found.build))
                self.assertEqual((told['names']['case-strip'], told['names']['page'], told['about']['antenna']), (label,) * 3)
        # ... and a label the checker refuses, were one ever handed over all the same: still one line, one string
        refused = 'a\u2028b\u2029c\nd\re\x00f\ud800g";\nexport const X = 1;'
        self.assertTrue(self.held({'names': {'case-strip': refused}}).problems)
        handed = {**build.sample(), 'names': {'power-supply': refused, 'case-strip': refused, 'page': refused}, 'about': {'antenna': refused}}
        told = self.said(fan_map.build_module(handed))
        self.assertEqual((told['names'], told['about']), (handed['names'], handed['about']))
