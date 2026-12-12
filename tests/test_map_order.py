"""The mapper's orders on the master: the one shape every hop checks (map_order.py), the
slaves the app holds for it (leading.Slaves), the app's two routes (api.py) and the
viewer's narrow door (fan_map.py). No network but this machine's own, no hub."""
import http.client
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from orchestratorgb.link import beat, leading, map_order
from orchestratorgb.engine.api import AppAPI, Server as AppServer
from orchestratorgb.page.fan_map import Server as ViewerServer

GOOD = [({'machine': '1', 'order': 'forget', 'device': 'AB12-3'}, ('AB12-3',)),
        ({'machine': '1', 'order': 'test', 'picture': 'split', 'device': 'AB12-3', 'minutes': 10}, ('split', 'AB12-3', 10)),
        ({'machine': '8', 'order': 'test', 'picture': 'off', 'device': '', 'minutes': 1}, ('off', '', 1)),
        ({'machine': '1', 'order': 'entry', 'device': 'AB12-3', 'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer'},
         ('AB12-3', 'front-2', 'out', 90, 'outer')),
        ({'machine': '2', 'order': 'forget', 'device': '34CD-13'}, ('34CD-13',))]
BAD = [b'', b'[]', b'"ask"', b'nope', b'\xff\xfe', b'{"machine":"9","order":"forget","device":"AB12-3"}', b'{"machine":"0","order":"forget","device":"AB12-3"}', b'{"machine":1,"order":"forget","device":"AB12-3"}',
       b'{"order":"forget","device":"AB12-3"}', b'{"machine":"1"}', b'{"machine":"1","order":"forget","device":"AB12-3","more":1}', b'{"machine":"1","order":"colours"}',
       b'{"machine":"1","order":"beat"}', b'{"machine":"1","order":"map"}', b'{"machine":"1","order":"ask"}', b'{"machine":"1","order":"hello"}', b'{"machine":"192.0.2.5","order":"forget","device":"AB12-3"}',
       b'{"machine":"1","order":"test","picture":"split","device":"AB12-3"}',
       b'{"machine":"1","order":"test","picture":"split","device":"AB12-3","minutes":10.0}',
       b'{"machine":"1","order":"test","picture":"split","device":"AB12-3","minutes":true}',
       b'{"machine":"1","order":"test","picture":"split","device":"AB12-3","minutes":61}',
       b'{"machine":"1","order":"test","picture":[255,0,0],"device":"","minutes":1}',
       b'{"machine":"1","order":"test","picture":"run","device":"","minutes":1}',
       b'{"machine":"1","order":"entry","device":"AB12-3","place":"../../x","facing":"out","turn":90,"layer":"outer"}',
       b'{"machine":"1","order":"entry","device":"AB12-3","place":"front-2","facing":"out","turn":"90","layer":"outer"}',
       b'{"machine":"1","order":"entry","device":"AB12-3","place":"front-2","facing":"out","turn":360,"layer":"outer"}',
       b'{"machine":"1","order":"entry","device":"AB12-3","place":"front-2","facing":"out","turn":90}',
       b'{"machine":"1","order":"forget","device":"AB12-3; rm -rf"}', b'{"machine":"1","order":"forget","device":null}',
       b'{"machine":"1","machine":"1","order":"forget","device":"AB12-3"}', b'{"machine":"1","order":"forget","device":"AB12-3"}' + b' ' * 300,
       b'{"machine":"1","order":"forget","device":"AB12-3","x":NaN}', b'[' * 200]
# The viewer's own order: how big one fan is, the owner's word (map_order.OWN). Checked as strictly as the others,
# and refused by every hop but the viewer, which keeps it (fan_map.Sizes).
SIZE = {'machine': '1', 'order': 'size', 'device': 'AB12-1', 'size': 140}
BAD_SIZES = [b'{"machine":"1","order":"size","device":"AB12-1","size":130}', b'{"machine":"1","order":"size","device":"AB12-1","size":"140"}',
             b'{"machine":"1","order":"size","device":"AB12-1","size":140.0}', b'{"machine":"1","order":"size","device":"AB12-1","size":true}',
             b'{"machine":"1","order":"size","device":"AB12-1","size":null}', b'{"machine":"1","order":"size","device":"AB12-1"}',
             b'{"machine":"1","order":"size","device":"AB12-1","size":140,"place":"rear-1"}', b'{"machine":"1","order":"size","size":140}',
             b'{"machine":"1","order":"size","device":"","size":140}', b'{"machine":"1","order":"size","device":"ab12-1","size":140}',
             b'{"machine":"1","order":"size","device":"../fan-layout","size":140}', b'{"machine":"9","order":"size","device":"AB12-1","size":140}',
             b'{"machine":"1","order":"size","device":"AB12-1","size":140,"size":120}', b'{"machine":"1","order":"sizes","device":"AB12-1","size":140}',
             b'{"order":"size","device":"AB12-1","size":140}']


class FakeCaller:
    """A slave's caller as leading.Slaves uses one."""

    def __init__(self, live=True, says='ok'):
        self.live, self.says = live, says
        self.orders = []

    def numbers(self):
        return {'live': self.live}

    def order(self, name, *values, sent=None):
        if self.says == 'ok' and sent is not None:
            sent()                              # as the line's thread tells whoever ordered, once it has gone out
        self.orders.append((name, *values))
        return self.says


class OrderTests(unittest.TestCase):
    def test_an_order_is_rebuilt_as_exactly_one_of_its_shapes(self):
        for order, values in GOOD:
            raw = json.dumps(order).encode()
            self.assertEqual(map_order.parse(raw), order)
            self.assertEqual(map_order.parse(b'  ' + json.dumps(dict(reversed(order.items()))).encode() + b' \n'), order)
            self.assertEqual(list(map_order.parse(raw)), ['machine', 'order', *map_order.ORDERS[order['order']]])     # rebuilt, in its own order
            self.assertEqual(map_order.values(order), values)
            getattr(beat, order['order'])(*values)                  # and it is a message the line carries

    def test_anything_else_is_refused(self):
        for raw in BAD:
            with self.subTest(raw=raw[:60]), self.assertRaises(ValueError):
                map_order.parse(raw)
        for value in (None, 7, 'ask', [], [{'machine': '1', 'order': 'forget', 'device': 'AB12-3'}]):
            with self.assertRaises(ValueError):
                map_order.check(value)

    def test_its_fields_are_the_beats_own_and_its_orders_the_maps_four(self):
        self.assertEqual(set(map_order.ORDERS), set(beat.MAP_ORDERS))
        self.assertEqual(map_order.ORDERS['entry'], ('device', 'place', 'facing', 'turn', 'layer'))
        self.assertEqual(map_order.MACHINES, ('1', '2', '3', '4', '5', '6', '7', '8'))
        self.assertGreater(map_order.MAX_BODY, max(len(json.dumps(order)) for order, _ in GOOD) + 60)
        self.assertEqual(map_order.CODES, {'refused': 422, 'busy': 429, 'unavailable': 503})
        self.assertEqual(map_order.answer('busy'), {'ok': False, 'error': 'busy'})

    def test_a_fans_size_is_the_viewers_own_order_and_no_other_hop_takes_it(self):
        for size in (140, 200, 120):
            order = dict(SIZE, size=size)
            raw = json.dumps(order).encode()
            self.assertEqual(map_order.parse(raw, own=True), order)
            self.assertEqual(list(map_order.parse(json.dumps(dict(reversed(order.items()))).encode(), own=True)), ['machine', 'order', 'device', 'size'])
            with self.assertRaises(ValueError):
                map_order.parse(raw)                                # as the app and every other hop read it: not an order
            with self.assertRaises(ValueError):
                map_order.check(order)
        for raw in BAD_SIZES:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                map_order.parse(raw, own=True)
        # Taking the viewer's own changes nothing else: every order of the line and every refusal is as it was.
        for order, _ in GOOD:
            self.assertEqual(map_order.parse(json.dumps(order).encode(), own=True), order)
        for raw in BAD:
            with self.subTest(raw=raw[:60]), self.assertRaises(ValueError):
                map_order.parse(raw, own=True)
        # It has nothing a line could carry, and no message of the line has its name.
        with self.assertRaises(ValueError):
            map_order.values(SIZE)
        self.assertEqual(set(map_order.OWN) & set(beat.FIELDS), set())
        self.assertEqual({name: [field for field, _ in fields] for name, fields in map_order.OWN.items()}, {'size': ['device', 'size']})
        self.assertEqual(map_order.SIZES, (120, 140, 200))
        self.assertGreater(map_order.MAX_BODY, len(json.dumps(dict(SIZE, device='AB12-16'))) + 60)

    def test_the_rate_lets_a_burst_through_and_then_ten_a_second(self):
        now = [100.0]
        rate = map_order.Rate(clock=lambda: now[0])
        self.assertEqual([rate.take() for _ in range(12)], [True] * 10 + [False] * 2)
        now[0] += 0.25
        self.assertEqual([rate.take() for _ in range(4)], [True, True, False, False])
        now[0] += 60
        self.assertEqual(sum(rate.take() for _ in range(30)), 10)


class FakeCopy:
    """This master's own copy of a slave's map as leading.Slaves uses one (leading.Copy)."""

    def __init__(self, told=None):
        self.map, self.taken = told, []

    def told(self):
        return self.map

    def take(self, message):
        self.taken.append(message)


class SlavesTests(unittest.TestCase):
    def test_slaves_are_numbered_by_their_addresses_and_an_address_never_shows(self):
        slaves = leading.Slaves()
        self.assertEqual(slaves.report(), [])
        told = {'case': '7000d', 'test': 'split', 'test_device': '', 'age': 0.3149,
                'devices': [('AB12-3', 'lx', 18, 'front-2', 'out', 90, 'outer', 'intake'), ('34CD-13', 'titan', 44, None, None, None, None, None)]}
        near, far, later = FakeCaller(), FakeCaller(live=False), FakeCaller()
        slaves.update({'192.0.2.100': far, '192.0.2.55': near, '192.0.2.200': later}, {'192.0.2.55': FakeCopy(told), '192.0.2.200': FakeCopy()})
        report = slaves.report()
        self.assertEqual([one['machine'] for one in report], ['1', '2', '3'])       # by the number an address is, not by its letters
        self.assertEqual(report[0], {'machine': '1', 'live': True, 'map': {
            'case': '7000d', 'test': 'split', 'test_device': '', 'age': 0.3, 'devices': [
                {'name': 'AB12-3', 'kind': 'lx', 'lights': 18, 'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer', 'air': 'intake'},
                {'name': '34CD-13', 'kind': 'titan', 'lights': 44, 'place': None, 'facing': None, 'turn': None, 'layer': None, 'air': None}]}})
        self.assertEqual(report[1], {'machine': '2', 'live': False, 'map': None})       # this PC holds no map of it
        self.assertEqual(report[2], {'machine': '3', 'live': True, 'map': None})        # nor of this one: its copy is empty
        self.assertNotIn('192.0.2', json.dumps(report))
        slaves.update({})
        self.assertEqual(slaves.report(), [])

    def test_an_order_goes_to_its_slaves_line_and_to_no_other(self):
        slaves = leading.Slaves()
        one, two = FakeCaller(), FakeCaller()
        slaves.update({'192.0.2.1': one, '192.0.2.2': two})
        self.assertEqual(slaves.order(map_order.check({'machine': '2', 'order': 'entry', 'device': 'AB12-3', 'place': 'front-2',
                                                       'facing': 'out', 'turn': 90, 'layer': 'outer'})), 'ok')
        self.assertEqual((one.orders, two.orders), ([], [('entry', 'AB12-3', 'front-2', 'out', 90, 'outer')]))
        self.assertEqual(slaves.order({'machine': '3', 'order': 'forget', 'device': 'AB12-3'}), 'unavailable')      # no such slave
        for says, heard in (('offline', 'unavailable'), ('refused', 'unavailable'), ('busy', 'busy'), ('ok', 'ok')):
            one.says = says
            self.assertEqual(slaves.order({'machine': '1', 'order': 'forget', 'device': 'AB12-3'}), heard)

    def test_an_order_is_done_on_this_pcs_copy_of_that_slaves_map_only_when_it_went_out(self):
        slaves = leading.Slaves()
        one, two = FakeCaller(), FakeCaller()
        ours, theirs = FakeCopy(), FakeCopy()
        slaves.update({'192.0.2.1': one, '192.0.2.2': two}, {'192.0.2.1': ours, '192.0.2.2': theirs})
        entry = {'machine': '2', 'order': 'entry', 'device': 'AB12-3', 'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer'}
        self.assertEqual(slaves.order(map_order.check(entry)), 'ok')
        self.assertEqual((ours.taken, theirs.taken), ([], [{'name': 'entry', 'device': 'AB12-3', 'place': 'front-2', 'facing': 'out',
                                                            'turn': 90, 'layer': 'outer'}]))      # the very message the line carries
        self.assertEqual(beat.from_leader(beat.entry('AB12-3', 'front-2', 'out', 90, 'outer')), theirs.taken[0])
        for says in ('offline', 'refused', 'busy'):                 # what never went out is never done here either
            two.says = says
            slaves.order(map_order.check(entry))
        self.assertEqual(len(theirs.taken), 1)

    def test_the_viewers_own_order_never_reaches_a_line_even_if_handed_one(self):
        slaves = leading.Slaves()
        one = FakeCaller()
        slaves.update({'192.0.2.1': one})
        with self.assertRaises(ValueError):
            slaves.order(map_order.check(SIZE, own=True))
        self.assertEqual(one.orders, [])

    def test_orders_over_the_rate_are_busy_and_never_reach_a_line(self):
        now = [5.0]
        slaves = leading.Slaves(map_order.Rate(clock=lambda: now[0]))
        one = FakeCaller()
        slaves.update({'192.0.2.1': one})
        said = [slaves.order({'machine': '1', 'order': 'forget', 'device': 'AB12-3'}) for _ in range(15)]
        self.assertEqual((said.count('ok'), said.count('busy'), len(one.orders)), (10, 5, 10))

    def test_the_beats_thread_tells_which_callers_run_and_takes_them_away_when_it_stops(self):
        from orchestratorgb.link import beatlink, pair, role
        from orchestratorgb.engine import telemetry
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        role.write('master', folder.name)
        pair.keep(pair.player_key_file('127.0.0.1', folder.name), beatlink.new_key(), '127.0.0.1')
        heard, stop, slaves = telemetry.Telemetry(), threading.Event(), leading.Slaves()
        heard.playing = ('ember', 0.0, 0.8, None, 0)
        thread = threading.Thread(target=leading.run, args=(stop, heard), kwargs=dict(folder=folder.name, port=1, look=0.05, slaves=slaves,
                                                                                    every=0.05, pause=0.05, connect=0.2), daemon=True)
        thread.start()
        try:
            deadline = __import__('time').monotonic() + 3
            while not slaves.report() and __import__('time').monotonic() < deadline:
                __import__('time').sleep(0.02)
            self.assertEqual(slaves.report(), [{'machine': '1', 'live': False, 'map': None}])
            self.assertEqual(slaves.order({'machine': '1', 'order': 'forget', 'device': 'AB12-3'}), 'unavailable')     # nothing listens there
        finally:
            stop.set()
            thread.join(5)
        self.assertEqual(slaves.report(), [])


class AppRouteTests(unittest.TestCase):
    """GET /v1/machines and POST /v1/machines/order on the app's own API."""

    def setUp(self):
        from orchestratorgb.engine.state import State
        from orchestratorgb.engine.telemetry import Telemetry
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.slaves, self.caller = leading.Slaves(), FakeCaller()
        self.slaves.update({'192.0.2.1': self.caller})
        self.api = AppAPI(State(Path(self.folder.name) / 'settings.json'), Telemetry(), hardware=False, slaves=self.slaves)
        self.server = AppServer(('127.0.0.1', 0), self.api)
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        self.thread.start()
        self.addCleanup(self.thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def ask(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=4)
        raw = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
        c.request(method, path, raw, {'Content-Type': 'application/json', **(headers or {})} if raw is not None else (headers or {}))
        r = c.getresponse()
        out = r.status, json.loads(r.read())
        c.close()
        return out

    def test_the_slaves_are_told_and_an_app_with_none_tells_none(self):
        self.assertEqual(self.ask('GET', '/v1/machines'), (200, {'machines': [{'machine': '1', 'live': True, 'map': None}]}))
        self.assertEqual(AppAPI(self.api.state, self.api.telemetry, hardware=False).dispatch('GET', '/v1/machines'), (200, {'machines': []}))
        self.assertIn('/v1/machines', self.ask('GET', '/openapi.json')[1]['paths'])
        self.assertIn('/v1/machines/order', self.ask('GET', '/openapi.json')[1]['paths'])

    def test_an_order_is_checked_and_handed_to_its_slave(self):
        for order, values in GOOD[:2] + GOOD[3:4]:
            self.assertEqual(self.ask('POST', '/v1/machines/order', order), (200, {'ok': True}))
        self.assertEqual(self.caller.orders, [('forget', 'AB12-3'), ('test', 'split', 'AB12-3', 10), ('entry', 'AB12-3', 'front-2', 'out', 90, 'outer')])
        self.assertEqual(self.ask('POST', '/v1/machines/order', GOOD[4][0]), (503, {'ok': False, 'error': 'unavailable'}))     # slave 2: none
        self.caller.says = 'busy'
        self.assertEqual(self.ask('POST', '/v1/machines/order', GOOD[0][0]), (429, {'ok': False, 'error': 'busy'}))
        self.assertEqual(AppAPI(self.api.state, self.api.telemetry, hardware=False).dispatch('POST', '/v1/machines/order', GOOD[0][0]),
                         (503, {'ok': False, 'error': 'unavailable'}))

    def test_what_is_not_an_order_is_refused_and_reaches_no_line(self):
        for raw in BAD:
            if raw:
                with self.subTest(raw=raw[:60]):
                    self.assertEqual(self.ask('POST', '/v1/machines/order', raw), (422, {'ok': False, 'error': 'refused'}))
        # A fan's size is the viewer's own: the app cannot send it, and refuses it as it refuses anything else.
        self.assertEqual(self.ask('POST', '/v1/machines/order', SIZE), (422, {'ok': False, 'error': 'refused'}))
        self.assertEqual(self.api.dispatch('POST', '/v1/machines/order', SIZE), (422, {'ok': False, 'error': 'refused'}))
        self.assertEqual(self.caller.orders, [])
        # A browser's page on another site, and a name that is not this machine's, get nowhere near it.
        self.assertEqual(self.ask('POST', '/v1/machines/order', GOOD[0][0], {'Origin': 'https://example.com'})[0], 403)
        self.assertEqual(self.ask('POST', '/v1/machines/order', GOOD[0][0], {'Host': 'example.com'})[0], 403)
        self.assertIn(self.ask('PUT', '/v1/machines/order', GOOD[0][0])[0], (404, 405))
        self.assertIn(self.ask('POST', '/v1/machines', GOOD[0][0])[0], (404, 405))
        self.assertEqual(self.caller.orders, [])


class ViewerDoorTests(unittest.TestCase):
    """POST /api/map and GET /api/machines on the viewer: only this machine's own page may order."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.server = ViewerServer(('127.0.0.1', 0), 'http://127.0.0.1:27600', layout_path=Path(self.folder.name) / 'layout.json',
                                   sizes_path=Path(self.folder.name) / 'sizes.json')
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        self.thread.start()
        self.addCleanup(self.thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.own = {'Origin': f'http://127.0.0.1:{self.server.server_port}'}

    def post(self, body, headers=None, path='/api/map'):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        c = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=4)
        c.request('POST', path, raw, {'Content-Type': 'application/json', **(headers or {})})
        r = c.getresponse()
        out = r.status, json.loads(r.read())
        c.close()
        return out

    def test_an_order_from_this_viewers_own_page_is_checked_again_and_forwarded_as_the_viewers_own_request(self):
        sent = []

        class Answer(io.BytesIO):
            status = 200

        def app(request, timeout=None):
            sent.append((request.get_method(), request.full_url, request.data, dict(request.header_items()), timeout))
            return Answer(b'{"ok":true}')
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=app):
            self.assertEqual(self.post(b' { "order" : "forget" , "device" : "AB12-3" , "machine" : "1" } ', self.own), (200, {'ok': True}))
            self.assertEqual(self.post(GOOD[3][0], self.own), (200, {'ok': True}))
        self.assertEqual([s[:3] for s in sent], [
            ('POST', 'http://127.0.0.1:27600/v1/machines/order', b'{"machine":"1","order":"forget","device":"AB12-3"}'),
            ('POST', 'http://127.0.0.1:27600/v1/machines/order',
             b'{"machine":"1","order":"entry","device":"AB12-3","place":"front-2","facing":"out","turn":90,"layer":"outer"}')])
        self.assertEqual(sent[0][3], {'Content-type': 'application/json'}, "Built here: one header, nothing of the caller's")

    def test_no_one_else_may_order(self):
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=AssertionError('Nothing from elsewhere is forwarded')):
            for body in (GOOD[0][0], SIZE):             # the viewer's own order has the same door, no wider
                # Home Assistant's server, which may press the drawn deck, sends no Origin: not the mapper's door.
                self.assertEqual(self.post(body)[0], 403)
                # Another site's page in a browser on this machine, a page by another name, another port's page.
                for headers in ({'Origin': 'https://example.com'}, {'Origin': 'null'}, {'Origin': 'http://127.0.0.1:1'},
                                {'Origin': f'http://localhost:{self.server.server_port}'},      # not the name this request came by
                                {'Host': 'example.com', 'Origin': 'http://example.com'},
                                {'Host': f'evil.test:{self.server.server_port}', 'Origin': f'http://evil.test:{self.server.server_port}'}):
                    with self.subTest(body=body['order'], headers=headers):
                        self.assertEqual(self.post(body, headers)[0], 403)
                self.assertEqual(self.post(body, self.own, path='/api/maps')[0], 404)
        self.assertFalse(self.server.sizes.path.exists())

    def test_what_is_not_an_order_never_leaves_the_viewer(self):
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=AssertionError('Nothing refused is forwarded')):
            for raw in BAD:
                if raw:
                    with self.subTest(raw=raw[:60]):
                        self.assertEqual(self.post(raw, self.own), (422, {'ok': False, 'error': 'refused'}))
            for raw in BAD_SIZES:
                with self.subTest(raw=raw):
                    self.assertEqual(self.post(raw, self.own), (422, {'ok': False, 'error': 'refused'}))
            # a press is not an order, and an order is not a press
            self.assertEqual(self.post({'key': 'warp:red'}, self.own), (422, {'ok': False, 'error': 'refused'}))
            self.assertEqual(self.post(GOOD[0][0], self.own, path='/api/press'), (422, {'ok': False, 'error': 'refused'}))
            self.assertEqual(self.post(SIZE, self.own, path='/api/press'), (422, {'ok': False, 'error': 'refused'}))
        self.assertFalse(self.server.sizes.path.exists())

    def test_the_apps_answers_come_back_as_the_contracts_and_anything_else_is_unavailable(self):
        from urllib.error import HTTPError

        def refusing(code, body=b'{"ok":false,"error":"x"}'):
            def app(request, timeout=None):
                raise HTTPError(request.full_url, code, 'no', {}, io.BytesIO(body))
            return app
        for code, heard in ((422, (422, 'refused')), (429, (429, 'busy')), (503, (503, 'unavailable')), (500, (503, 'unavailable')), (401, (503, 'unavailable'))):
            with patch('orchestratorgb.page.fan_map.urlopen', side_effect=refusing(code)):
                self.assertEqual(self.post(GOOD[0][0], self.own), (heard[0], {'ok': False, 'error': heard[1]}))
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=OSError('down')):
            self.assertEqual(self.post(GOOD[0][0], self.own), (503, {'ok': False, 'error': 'unavailable'}))

        class Odd(io.BytesIO):
            status = 200
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=lambda request, timeout=None: Odd(b'{"ok":true,"more":1}')):
            self.assertEqual(self.post(GOOD[0][0], self.own), (503, {'ok': False, 'error': 'unavailable'}))

    def test_the_slaves_are_read_through_and_rebuilt_field_by_field(self):
        told = {'machines': [{'machine': '1', 'live': True, 'behind': False, 'extra': 'dropped', 'map': {
            'case': '7000d', 'test': 'split', 'test_device': '', 'age': 0.3, 'more': 1, 'devices': [
                {'name': 'AB12-3', 'kind': 'lx', 'lights': 18, 'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer', 'air': 'exhaust', 'x': 1},
                {'name': '34CD-13', 'kind': 'titan', 'lights': 44, 'place': None, 'facing': None, 'turn': None, 'layer': None}]}},
            {'machine': '2', 'live': False, 'behind': True, 'map': None}]}

        class Answer(io.BytesIO):
            status = 200

        def get(path='/api/machines'):
            c = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=4)
            c.request('GET', path)
            r = c.getresponse()
            out = r.status, json.loads(r.read())
            c.close()
            return out
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=lambda request, timeout=None: Answer(json.dumps(told).encode())):
            status, value = get()
        self.assertEqual(status, 200)
        drawn = value['machines'][0].pop('drawn')                   # the same map, drawn (DrawnMapTests)
        self.assertEqual((set(drawn), set(drawn['devices'])), ({'places', 'stack', 'devices', 'kinds'}, {'AB12-3'}))
        self.assertEqual(set(drawn['devices']['AB12-3']), {'rings', 'faces', 'pose', 'lit', 'colours', 'way'})
        # The same, as the stream's `machines` event carries it to the 3D view: each placed device with its
        # pose and the owner's word on its air; its lights one by one only while a split test shows it.
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=lambda request, timeout=None: Answer(json.dumps(told).encode())):
            event = self.server.stream_machines()
        self.assertEqual([(one['machine'], one['live'], one['case'], len(one['devices'])) for one in event['machines']],
                         [('1', True, '7000d', 1), ('2', False, '', 0)])
        fan = event['machines'][0]['devices'][0]
        self.assertEqual({key: fan[key] for key in ('name', 'kind', 'lights', 'place', 'layer', 'air', 'size')},
                         {'name': 'AB12-3', 'kind': 'lx', 'lights': 18, 'place': 'front-2', 'layer': 'outer', 'air': 'exhaust', 'size': 120})
        self.assertEqual((fan['at'], fan['up'], fan['lit'], fan['out'], fan['rings']), ([204.5, 360.0, 0.0], [0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [1.0, 0.0, 0.0], [[90, 1], [90, 1]]))
        self.assertEqual(len(fan['colours']), 18)                   # the split test of this map stands on every device
        self.assertEqual(sum(colour == [255, 255, 255] for colour in fan['colours']), 1)
        self.assertNotIn('age', json.dumps(event))                  # nothing that changes by itself: the event is sent again only when a map does
        # Its key names its drawn devices; a frame of its own colours (machine-lighting) carries the same. While a
        # test picture stands there it shows no theme, so no such frame is made for it.
        self.assertRegex(event['machines'][0]['key'], '^[0-9a-f]{8}$')
        self.assertEqual(self.server.machine_plans, ())
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=lambda request, timeout=None: Answer(json.dumps(
                {'machines': [dict(told['machines'][0], map=dict(told['machines'][0]['map'], test=''))]}).encode())):
            self.assertIsNone(self.server.stream_machines()['machines'][0]['devices'][0]['colours'])       # no test: no lights told
        (number, plan), = self.server.machine_plans                 # it follows the beat: its lights are drawn from it
        self.assertEqual((number, plan['key'], plan['hubs'], plan['devices']), ('1', event['machines'][0]['key'], {'AB12': 18, '34CD': 44}, [('AB12', 0, 18)]))
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=lambda request, timeout=None: Answer(json.dumps(
                {'machines': [dict(told['machines'][0], live=False, map=dict(told['machines'][0]['map'], test=''))]}).encode())):
            self.server.stream_machines()
        self.assertEqual(self.server.machine_plans, ())             # not on the line: nobody knows what it shows
        # A graphics card's lights are in no place of the map: the page stands the card by its own drawing. It is in
        # the event without a pose, after the hubs' devices, so its lights travel in machine-lighting like any other's:
        # a row of its own, by its name's first four letters.
        carded = {'machines': [dict(told['machines'][0], map=dict(told['machines'][0]['map'], test='', devices=told['machines'][0]['map']['devices'] + [
            {'name': '7550-1', 'kind': 'aorus', 'lights': 5, 'place': None, 'facing': None, 'turn': None, 'layer': None, 'air': None}]))]}
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=lambda request, timeout=None: Answer(json.dumps(carded).encode())):
            event = self.server.stream_machines()
        card = event['machines'][0]['devices'][-1]
        self.assertEqual((card['name'], card['kind'], card['lights'], card['place'], card['at'], card['rings'], card['colours'], card['size']),
                         ('7550-1', 'aorus', 5, None, None, None, None, None))
        (_, plan), = self.server.machine_plans
        self.assertEqual((plan['hubs']['7550'], plan['devices'][-1], plan['names'][-1]), (5, ('7550', 0, 5), '7550-1'))
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=OSError('down')):
            self.assertEqual(self.server.stream_machines(), {'machines': []})
        self.assertEqual(self.server.machine_plans, ())
        # Each device also says its size, which is the viewer's and not the slave's: a fan's, 120 when nothing
        # was said; none for a device that is no fan.
        self.assertEqual(value['machines'][0], {'machine': '1', 'live': True, 'map': {
            'case': '7000d', 'test': 'split', 'test_device': '', 'age': 0.3, 'devices': [
                {'name': 'AB12-3', 'kind': 'lx', 'lights': 18, 'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer', 'air': 'exhaust',
                 'size': 120},
                {'name': '34CD-13', 'kind': 'titan', 'lights': 44, 'place': None, 'facing': None, 'turn': None, 'layer': None, 'air': None,
                 'size': None}]}})
        self.assertEqual(value['machines'][1], {'machine': '2', 'live': False, 'map': None, 'drawn': None})
        for broken in (OSError('down'), lambda request, timeout=None: Answer(b'{"machines":[{"machine":"1"}]}'),
                       lambda request, timeout=None: Answer(b'not json')):
            with patch('orchestratorgb.page.fan_map.urlopen', side_effect=broken):
                self.assertEqual(get(), (200, {'machines': []}))

    # A slave's map as an app holds it, made up: two fans and a cooler, each in a place.
    TOLD = {'machines': [{'machine': '1', 'live': False, 'behind': False, 'map': {
        'case': 'plain', 'test': '', 'test_device': '', 'age': 30.0, 'devices': [
            {'name': 'AB12-1', 'kind': 'qx', 'lights': 34, 'place': 'front-1', 'facing': 'out', 'turn': 135, 'layer': 'outer', 'air': 'intake'},
            {'name': 'AB12-2', 'kind': 'rx', 'lights': 8, 'place': 'top-2', 'facing': 'in', 'turn': 90, 'layer': 'outer', 'air': 'exhaust'},
            {'name': '34CD-13', 'kind': 'titan', 'lights': 20, 'place': 'cpu', 'facing': 'out', 'turn': 36, 'layer': 'outer', 'air': None}]}}]}

    def app_that_tells(self, sent):
        """The app as the viewer reads it, saying TOLD; every request is kept in `sent`, and anything
        but a read of the slaves' maps fails the test."""
        class Answer(io.BytesIO):
            status = 200

        def app(request, timeout=None):
            sent.append((request.get_method(), request.full_url))
            if request.get_method() != 'GET' or not request.full_url.endswith('/v1/machines'):
                raise AssertionError('Nothing of a size goes to the app')
            return Answer(json.dumps(self.TOLD).encode())
        return app

    def test_a_fans_size_is_kept_by_the_viewer_and_goes_to_no_one(self):
        sent, path = [], self.server.sizes.path
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=self.app_that_tells(sent)):
            self.assertEqual(self.post(SIZE, self.own), (200, {'ok': True}))
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')), {'version': 1, 'sizes': {'AB12-1': 140}})
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            # Both answers say it: the mapper's read and the 3D view's event. A fan not said is a 120; the cooler is no fan.
            listed = self.server.read_machines()['machines'][0]['map']['devices']
            self.assertEqual([(d['name'], d['size']) for d in listed], [('AB12-1', 140), ('AB12-2', 120), ('34CD-13', None)])
            event = self.server.stream_machines()['machines'][0]['devices']
            self.assertEqual([(d['name'], d['size']) for d in event], [('AB12-1', 140), ('AB12-2', 120), ('34CD-13', None)])
            # A 200 is kept as a 140 is.
            self.assertEqual(self.post(dict(SIZE, size=200), self.own), (200, {'ok': True}))
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')), {'version': 1, 'sizes': {'AB12-1': 200}})
            self.assertEqual(self.server.read_machines()['machines'][0]['map']['devices'][0]['size'], 200)
            # Saying 120 takes the name out: a fan not named is a 120.
            self.assertEqual(self.post(dict(SIZE, size=120), self.own), (200, {'ok': True}))
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')), {'version': 1, 'sizes': {}})
            self.assertEqual(self.server.read_machines()['machines'][0]['map']['devices'][0]['size'], 120)
            # Only for a fan that slave told this master it has: not its cooler, not a device it does not have, not
            # for a slave that is not paired. Nothing is kept for them.
            before = path.read_bytes()
            self.assertEqual(self.post(dict(SIZE, device='34CD-13'), self.own), (422, {'ok': False, 'error': 'refused'}))
            self.assertEqual(self.post(dict(SIZE, device='AB12-9'), self.own), (422, {'ok': False, 'error': 'refused'}))
            self.assertEqual(self.post(dict(SIZE, machine='2'), self.own), (503, {'ok': False, 'error': 'unavailable'}))
            self.assertEqual(path.read_bytes(), before)
        self.assertEqual({method for method, _ in sent}, {'GET'})          # the app was only read, the slaves' maps
        # While the app cannot say what that slave has, nothing is kept.
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=OSError('down')):
            self.assertEqual(self.post(SIZE, self.own), (503, {'ok': False, 'error': 'unavailable'}))
        self.assertEqual(path.read_bytes(), before)

    def test_sizes_past_the_mappers_rate_are_busy(self):
        now = [1.0]
        self.server.own_rate = map_order.Rate(clock=lambda: now[0])
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=self.app_that_tells([])):
            said = [self.post(dict(SIZE, size=(140, 120)[n % 2]), self.own) for n in range(12)]
            self.assertEqual([status for status, _ in said], [200] * 10 + [429] * 2)
            self.assertEqual(said[-1][1], {'ok': False, 'error': 'busy'})
            now[0] += 1
            self.assertEqual(self.post(SIZE, self.own), (200, {'ok': True}))

    def test_the_viewers_file_is_read_back_strictly(self):
        from orchestratorgb.page import fan_map
        from orchestratorgb.engine.state import STATE_DIR
        path = Path(self.folder.name) / 'other-sizes.json'
        sizes = fan_map.Sizes(path)
        self.assertEqual(sizes.read(), {})                          # no file: nothing said
        good = {'version': 1, 'sizes': {'AB12-1': 140, 'AB12-2': 200, '34CD-2': 120}}
        path.write_text(json.dumps(good))
        self.assertEqual(sizes.read(), {'AB12-1': 140, 'AB12-2': 200, '34CD-2': 120})
        # Anything that is not exactly its shape is as if nothing was said: every fan a 120.
        named = [json.dumps({'version': 1, 'sizes': {name: size}}) for name, size in (
            ('ab12-1', 140), ('AB12-123', 140), ('../fan-layout', 140), ('', 140), ('AB12-1 ', 140),
            ('AB12-1', 130), ('AB12-1', '140'), ('AB12-1', 140.0), ('AB12-1', True), ('AB12-1', None))]
        for broken in ('{broken', '[]', '"AB12-1"', json.dumps({'sizes': good['sizes']}), json.dumps(dict(good, version=2)),
                       json.dumps(dict(good, version=True)), json.dumps(dict(good, version=1.0)), json.dumps(dict(good, more=1)),
                       json.dumps(dict(good, sizes=[['AB12-1', 140]])), *named,
                       '{"version": 1, "sizes": {"AB12-1": 140, "AB12-1": 120}}',
                       json.dumps({'version': 1, 'sizes': {f'{n:04X}-1': 140 for n in range(fan_map.SIZES_MOST + 1)}})):
            with self.subTest(broken=broken[:60]):
                path.write_text(broken)
                self.assertEqual(sizes.read(), {})
        # At most every device of every slave a master can have: one more name is not kept, and nothing is written.
        self.assertEqual(fan_map.SIZES_MOST, len(map_order.MACHINES) * beat.DEVICES_MOST)
        path.write_text(json.dumps({'version': 1, 'sizes': {f'{n:04X}-1': 140 for n in range(fan_map.SIZES_MOST)}}))
        self.assertEqual(len(sizes.read()), fan_map.SIZES_MOST)
        before = path.read_bytes()
        self.assertFalse(sizes.say('FFFF-9', 140))
        self.assertEqual(path.read_bytes(), before)
        self.assertTrue(sizes.say('0000-1', 120))                   # a name said to be 120 is taken out
        self.assertNotIn('0000-1', sizes.read())
        self.assertTrue(sizes.say('FFFF-9', 140))
        # The viewer's own file, in its state folder beside the fans' layout, unless it is told another.
        self.assertEqual(self.server.sizes.path, Path(self.folder.name) / 'sizes.json')
        other = ViewerServer(('127.0.0.1', 0), 'http://127.0.0.1:27600', layout_path=Path(self.folder.name) / 'layout.json')
        self.addCleanup(other.server_close)
        self.assertEqual(other.sizes.path, STATE_DIR / 'fan-sizes.json')


class DrawnMapTests(unittest.TestCase):
    """What the mapper's page draws: worked out by the viewer from the slave's map, with the looks' own code."""

    TOLD = {'case': '7000d', 'test': '', 'test_device': '', 'age': 0.1, 'devices': [
        {'name': 'AB12-3', 'kind': 'lx', 'lights': 18, 'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer'},
        {'name': 'AB12-1', 'kind': 'qx', 'lights': 34, 'place': 'top-1', 'facing': 'in', 'turn': 0, 'layer': 'inner'},
        {'name': 'AB12-2', 'kind': 'rx', 'lights': 8, 'place': 'nowhere', 'facing': 'out', 'turn': 0, 'layer': 'outer'},
        {'name': 'AB12-4', 'kind': 'rx', 'lights': 8, 'place': 'cpu', 'facing': 'out', 'turn': 0, 'layer': 'inner'},
        {'name': 'AB12-9', 'kind': 'unheard', 'lights': 5, 'place': 'front-1', 'facing': 'out', 'turn': 0, 'layer': 'outer'},
        {'name': '34CD-13', 'kind': 'titan', 'lights': 44, 'place': None, 'facing': None, 'turn': None, 'layer': None}]}

    def test_the_places_are_the_cases_own_and_every_light_is_where_the_looks_code_puts_it(self):
        from orchestratorgb.page import fan_map
        from orchestratorgb.map import kinds, machine
        drawn = fan_map.drawn_map(self.TOLD)
        self.assertEqual(set(drawn['places']), set(kinds.CASES['7000d']))
        # a place's up and side: a turn is counted from the one, the split picture's lit half is on the other
        self.assertEqual(drawn['places']['front-2'], {'at': [204.5, 360.0, 0.0], 'out': [1, 0, 0], 'up': [0.0, 1.0, 0.0], 'side': [0.0, 0.0, 1.0],
                                                      'clockwise': 'in'})
        # `clockwise`: the facing with which a device there is lit as one with no place is (way 1), so putting it there changes nothing it shows
        for name, place in drawn['places'].items():
            self.assertEqual(machine.runs(kinds.CASES['7000d'][name].out, place['clockwise']), 1, name)
        self.assertEqual((drawn['places']['top-1']['up'], drawn['places']['top-1']['side']), ([1.0, 0.0, 0.0], [0.0, 0.0, 1.0]))
        self.assertEqual((drawn['places']['cpu']['up'], drawn['places']['cpu']['side']), ([0.0, 1.0, 0.0], [1.0, 0.0, 0.0]))
        self.assertEqual(drawn['stack'], kinds.STACK)
        # Only a device whose entry is one here, of a kind known here, is drawn; the rest show as not placed.
        self.assertEqual(set(drawn['devices']), {'AB12-3', 'AB12-1'})
        self.assertEqual([len(ring) for ring in drawn['devices']['AB12-1']['rings']], [12, 12, 6, 4])
        self.assertEqual(drawn['devices']['AB12-1']['faces'], [1, -1, 1, -1])
        held = {'case': '7000d', 'devices': {'AB12-3': {'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer'}}}
        wanted = [list(where) for _, ring, _, where in machine.lights([('AB12-3', 'lx', 18)], held) if ring == 0]
        self.assertEqual(drawn['devices']['AB12-3']['rings'][0], wanted)
        # turned 90: its first light is to the right of someone looking at the front from outside (the case's -Z)
        self.assertEqual(drawn['devices']['AB12-3']['rings'][0][0], [204.5, 360.0, -55.4])
        # The split's colours are the ones the slave sends for that entry, light for light: the
        # same bytes as its picture, and so the drawn fan is the picture a right entry gives.
        for name, kind, count in (('AB12-3', 'lx', 18), ('AB12-1', 'qx', 34)):
            entry = next(device for device in self.TOLD['devices'] if device['name'] == name)
            way = machine.runs(kinds.CASES['7000d'][entry['place']].out, entry['facing'])
            self.assertEqual(drawn['devices'][name]['way'], way)
            order = {'picture': 'split', 'device': name, 'colour': (255, 255, 255), 'until': 0, 'sits': ((name, entry['turn'], way),)}
            sent = machine.picture(order, [(name, count, kind)], [name])
            flat = [colour for ring in drawn['devices'][name]['colours'] for colour in ring]
            self.assertEqual(bytes(part for colour in flat for part in colour), sent)
        self.assertEqual((drawn['devices']['AB12-3']['way'], drawn['devices']['AB12-1']['way']), (-1, -1))
        # Every device's picture is the same in the room, however it is turned: the white light is the
        # lowest one and its tail is on the place's side (here: the front fan's glass side). Only its
        # outer ring is lit.
        ring, colours = drawn['devices']['AB12-3']['rings'][0], drawn['devices']['AB12-3']['colours'][0]
        white = ring[colours.index([255, 255, 255])]
        self.assertEqual([white[0], white[1], abs(white[2])], [204.5, 360.0 - 55.4, 0.0])
        self.assertTrue(all(spot[2] > 0 for spot, colour in zip(ring, colours) if colour == [0, 110, 0]))
        self.assertEqual([sum(colour == [0, 110, 0] for colour in colours), sum(colour == [0, 0, 0] for colour in colours)], [2, 9])
        self.assertEqual(drawn['devices']['AB12-3']['lit'], [True, False])
        self.assertEqual(drawn['devices']['AB12-3']['colours'][1], [[0, 0, 0]] * 6)
        self.assertNotIn('split', drawn)
        # Each kind's upright turn and its step: a QX's first light is at half past four on its own face.
        fan = {'mark': 180, 'meet': False}                      # the white light itself, at the bottom
        self.assertEqual(drawn['kinds'], {'qx': {'turn': 135, 'step': 30, **fan}, 'lx': {'turn': 0, 'step': 30, **fan},
                                          'rx': {'turn': 0, 'step': 45, **fan}, 'cap': {'turn': 0, 'step': 15, **fan},
                                          # the cooler: green and white meet half way up its side, where its light shows
                                          'titan': {'turn': 0, 'step': 18, 'mark': 90, 'meet': True}})
        self.assertEqual(set(drawn['places']) - set(kinds.CASES['7000d']), set())
        self.assertIn('cpu-cap', drawn['places'])               # the cooler's screen cap has a place of its own
        # The QX's back rings are the mirror of its front rings, so both outer rings show the same: the
        # tail on the place's side of the line (top-1: the glass side), one white light each, at the
        # same spot. Its hub rings are dark.
        qx = drawn['devices']['AB12-1']
        self.assertEqual(qx['lit'], [True, True, False, False])
        whites = []
        for ring, colours, lit in zip(qx['rings'], qx['colours'], qx['lit']):
            self.assertTrue(all(spot[2] > 0 for spot, colour in zip(ring, colours) if colour == [0, 110, 0]), ring)
            self.assertEqual(sum(colour == [255, 255, 255] for colour in colours), 1 if lit else 0)
            self.assertEqual(sum(colour == [0, 110, 0] for colour in colours), 2 if lit else 0)
            whites += [spot for spot, colour in zip(ring, colours) if colour == [255, 255, 255]]
        self.assertEqual([round(n, 1) for n in whites[0][::2]], [round(n, 1) for n in whites[1][::2]])       # (the two faces are a fan's depth apart)
        json.dumps(drawn, allow_nan=False)

    def test_each_placed_device_has_the_pose_the_3d_view_stands_it_in(self):
        from orchestratorgb.page import fan_map
        from orchestratorgb.map import kinds
        drawn = fan_map.drawn_map(self.TOLD)
        # In front, its lit face out, turned 90: its middle the place's, up the case's up, each ring from the turn on.
        self.assertEqual(drawn['devices']['AB12-3']['pose'], {'at': [204.5, 360.0, 0.0], 'up': [0.0, 1.0, 0.0], 'lit': [1.0, 0.0, 0.0],
                                                             'out': [1.0, 0.0, 0.0], 'rings': [[90, 1], [90, 1]]})
        # The inner one of two on top, its lit face into the case: a fan and a radiator down from the place,
        # the front its up, and a QX's back rings from their own place the other way round.
        pose = drawn['devices']['AB12-1']['pose']
        self.assertEqual(pose['at'], [105.0, 556.0 - kinds.STACK, 0.0])
        self.assertEqual((pose['up'], pose['lit'], pose['out']), ([1.0, 0.0, 0.0], [0.0, -1.0, 0.0], [0.0, 1.0, 0.0]))
        self.assertEqual(pose['rings'], [list(turn) for turn in kinds.ring_turns('qx', 34, 0)])
        self.assertEqual(pose['rings'], [[0, 1], [90, -1], [0, 1], [90, -1]])

    def test_a_case_this_project_does_not_know_is_not_drawn_and_not_guessed(self):
        from orchestratorgb.page import fan_map
        self.assertIsNone(fan_map.drawn_map(dict(self.TOLD, case='')))
        self.assertIsNone(fan_map.drawn_map(dict(self.TOLD, case='tower-9')))

    def test_a_pc_in_the_plain_case_is_drawn_from_that_cases_own_places(self):
        # A PC whose case nobody has drawn says `plain`: the page is told that case's places, the floor's
        # and the glass side's among them, and where each light of a fan there is, as for any case.
        from orchestratorgb.page import fan_map
        from orchestratorgb.map import kinds, machine
        told = {'case': 'plain', 'test': '', 'test_device': '', 'age': 0.1, 'devices': [
            {'name': 'B400-1', 'kind': 'lx', 'lights': 18, 'place': 'bottom-2', 'facing': 'out', 'turn': 0, 'layer': 'outer'},
            {'name': 'B400-2', 'kind': 'lx', 'lights': 18, 'place': 'glass-1', 'facing': 'out', 'turn': 0, 'layer': 'outer'},
            {'name': 'B400-3', 'kind': 'qx', 'lights': 34, 'place': 'bottom-2', 'facing': 'in', 'turn': 135, 'layer': 'inner'},
            {'name': 'B400-4', 'kind': 'lx', 'lights': 18, 'place': 'side-1', 'facing': 'out', 'turn': 0, 'layer': 'outer'}]}
        drawn = fan_map.drawn_map(told)
        self.assertEqual(list(drawn['places']), list(kinds.CASES['plain']))
        self.assertEqual(len(drawn['places']), 24)
        for name, place in drawn['places'].items():
            self.assertEqual(machine.runs(kinds.CASES['plain'][name].out, place['clockwise']), 1, name)
        # On the floor a fan lies flat: the front is its up and the glass its side, as at the top.
        self.assertEqual(drawn['places']['bottom-2'], {'at': [60.0, 40.0, 0.0], 'out': [0, -1, 0], 'up': [1.0, 0.0, 0.0], 'side': [0.0, 0.0, 1.0],
                                                       'clockwise': 'in'})
        # Against the glass it stands: the case's up is its up and the front its side, as the cooler's head.
        self.assertEqual(drawn['places']['glass-1'], {'at': [180.0, 130.0, 104.0], 'out': [0, 0, 1], 'up': [0.0, 1.0, 0.0], 'side': [1.0, 0.0, 0.0],
                                                      'clockwise': 'out'})
        self.assertEqual(set(drawn['devices']), {'B400-1', 'B400-2', 'B400-3'})                 # `side-1` is no place of it: not placed
        # The split picture, drawn from where the map puts each light: on the floor the white light is
        # toward the back and its tail on the glass side; against the glass the white light is at the
        # bottom and its tail toward the front.
        for name, low, beside in (('B400-1', 0, 2), ('B400-2', 1, 0)):
            ring, colours = drawn['devices'][name]['rings'][0], drawn['devices'][name]['colours'][0]
            middle = kinds.CASES['plain'][next(d['place'] for d in told['devices'] if d['name'] == name)].at
            white = ring[colours.index([255, 255, 255])]
            self.assertEqual(round(white[low] - middle[low], 1), -55.4, name)
            tail = [spot for spot, colour in zip(ring, colours) if colour == [0, 110, 0]]
            self.assertEqual(len(tail), 2, name)
            self.assertTrue(all(spot[beside] > middle[beside] for spot in tail), name)
        # The inner one of two on the floor stands a fan and a radiator further in, which is up.
        self.assertEqual(drawn['devices']['B400-3']['pose']['at'], [60.0, 40.0 + kinds.STACK, 0.0])
        self.assertEqual(drawn['devices']['B400-3']['pose']['lit'], [0.0, 1.0, 0.0])
        json.dumps(drawn, allow_nan=False)


class PageTests(unittest.TestCase):
    """The mapper's page as a file: what it may and may not do, read from its source."""

    def setUp(self):
        folder = Path(__file__).parent.parent / 'orchestratorgb' / 'page'
        self.script = (folder / 'machine-map.js').read_text(encoding='utf-8')
        self.page = (folder / 'machine-map.html').read_text(encoding='utf-8')
        import re
        self.code = re.sub(r'//[^\n]*', '', self.script)

    def test_it_asks_the_viewer_and_no_one_else(self):
        import re
        asked = set(re.findall(r"fetch\('([^']*)'", self.code))
        self.assertEqual(asked, {'/api/machines', '/api/map'})
        for word in ('XMLHttpRequest', 'WebSocket', 'EventSource', 'sendBeacon', 'localStorage', 'sessionStorage', 'indexedDB',
                     'document.cookie', 'postMessage', 'eval(', 'Function(', 'innerHTML', 'outerHTML', 'insertAdjacentHTML', 'document.write'):
            self.assertNotIn(word, self.code, word)
        self.assertNotIn('http://', self.code)
        self.assertNotIn('https://', self.code)

    def test_what_the_other_pc_told_is_only_ever_shown_as_text(self):
        # Names, kinds and places come from the less trusted machine: they go into the page as text and never as markup.
        self.assertIn('textContent', self.code)
        self.assertIn('fillText', self.code)                        # a label in the drawing: text drawn on a canvas

    def test_its_only_keys_are_its_own_shortcuts_and_none_is_sent(self):
        import re
        self.assertEqual(re.findall(r"addEventListener\('(key\w+)'", self.code), ['keydown'])
        keys = set(re.findall(r"event\.key === '([^']+)'", self.code))
        self.assertEqual(keys, {'ArrowLeft', 'ArrowRight', 'f', 'F'})
        self.assertNotIn('event.key', re.sub(r"event\.key === '[^']+'", '', self.code))       # a key is compared, never kept or sent
        self.assertNotIn('event.code', self.code)

    def test_the_drawn_fan_stands_still_and_the_buttons_turn_the_real_ones_lights(self):
        import re
        # Every button the script reaches for is in the page, and the page has no button the script does not know.
        reached = set(re.findall(r"\$\('([a-z-]+)'\)", self.code)) | set(re.findall(r"'((?:turn|flip|forget)[a-z-]*)'", self.code))
        in_page = set(re.findall(r'id="([a-z-]+)"', self.page))
        self.assertLessEqual(reached, in_page)
        self.assertEqual({name for name in in_page if name.startswith(('turn', 'fine', 'flip'))}, {'turn-left', 'turn-right', 'flip'})
        # One light at a time, by what the viewer says a light's step is for that kind of device.
        self.assertIn("machine.drawn.kinds?.[d.kind] ?? {turn: 0, step: 30, mark: 180, meet: false}", self.code)
        self.assertIn("turn: placeOf(d) ? d.turn : sortOf(d).turn", self.code)        # a new one starts upright, as the slave lights it
        # The facing's button sends the other facing and leaves the turn: the white light stays at the
        # bottom and the tail goes across.
        self.assertIn("const flipped = d => ({facing: d.facing === 'out' ? 'in' : 'out'});", self.code)
        self.assertNotIn('d.turn + 180', self.code)
        # The drawn fan is a sign that stands still: nothing of it is drawn from an entry's turn or
        # facing or from a light's colour, so no press can move it (dots drawn where the entry put them
        # move with every press, so the real fan and the drawn one could never be lined up).
        drawing = self.code[self.code.index('function showScene()'):self.code.index('function show()')]
        for word in ('d.turn', 'd.facing', 'colours', '.way'):
            self.assertNotIn(word, drawing, word)
        self.assertIn('place.up', drawing)
        self.assertNotIn('split_colour', self.code)
        for word in ('blue', 'orange'):
            self.assertNotIn(word, self.page.lower(), word)

    def test_which_way_a_fan_blows_is_the_owners_word_from_two_buttons_and_never_worked_out(self):
        # Which way a fan blows is said by hand: two buttons, sent as they are (map_order's "air"), shown
        # as the map tells them back. The page works no such word out of the lights or the facing.
        self.assertIn('id="intake"', self.page)
        self.assertIn('id="exhaust"', self.page)
        self.assertIn("order({order: 'air', device: d.name, air})", self.code)
        self.assertIn("d.air ?? 'intake or exhaust: not said'", self.code)          # shown only as the other PC told it
        self.assertEqual(self.code.count("'intake'"), 5)            # the buttons' two, and a normal fan's rule for its lit face: nowhere else
        # They are for a fan only. The row is hidden for anything else, and its own `display: flex` must not
        # show it anyway: what is hidden must stay hidden, and nothing is sent for a device that is no fan.
        self.assertIn("$('air-row').hidden = !fan;", self.code)
        self.assertIn("const FANS = new Set(['qx', 'lx', 'rx', 'fan120', 'fan140', 'fan200']);", self.code)    # a plain fan is a fan too
        self.assertIn("if (!d || !placeOf(d) || !FANS.has(d.kind)) return;", self.code)
        self.assertIn('[hidden] { display: none !important; }', self.page)
        for word in ('blows', 'airflow'):
            self.assertNotIn(word, self.code.lower(), word)
        self.assertIn('Tail is on the wrong side', self.page)
        self.assertNotIn('Flip', self.page)
        self.assertEqual(self.page.count('<select'), 0)
        # The cooler and its screen cap each have the one place they can be in, whichever of the two rings is clicked.
        self.assertIn("const HOME = {titan: 'cpu', cap: 'cpu-cap'};", self.code)

    def test_a_second_ring_is_offered_only_in_the_rows_said_to_have_a_radiator(self):
        # A second ring (a radiator behind the fan) is offered in the rows said to have one, not behind
        # every placed fan. The top starts chosen.
        self.assertIn("const deep = new Set(['top']);", self.code)
        self.assertIn("deep.has(rowOf(name)) ? ['outer', 'inner'] : ['outer']", self.code)
        self.assertIn('id="deep"', self.page)
        self.assertNotIn("taken[name]?.outer ? ['outer']", self.code)       # not behind whatever fan was placed

    def test_every_order_it_builds_is_one_of_the_contracts(self):
        import re
        orders = set(re.findall(r"order: '([a-z]+)'", self.code))
        self.assertEqual(orders, set(map_order.ORDERS) | set(map_order.OWN))
        self.assertEqual(set(re.findall(r"picture: '([a-z]+)'", self.code)), {'split', 'off'})
        # The three it can send, as the page writes them.
        for body in ({'machine': '1', 'order': 'test', 'picture': 'split', 'device': 'AB12-3', 'minutes': 10},
                     {'machine': '1', 'order': 'test', 'picture': 'off', 'device': '', 'minutes': 1},
                     {'machine': '1', 'order': 'entry', 'device': 'AB12-3', 'place': 'front-2', 'facing': 'out', 'turn': 0, 'layer': 'outer'}):
            self.assertEqual(map_order.check(body), body)
        # And the viewer's own, which only the viewer takes.
        self.assertEqual(map_order.check(SIZE, own=True), SIZE)

    def test_a_fans_size_is_the_owners_word_from_three_buttons_for_a_fan_only(self):
        # The fan hub tells no size, so it is the owner's to say, as which way a fan blows is: three buttons beside
        # Intake and Exhaust, in their style, for a
        # placed fan only (hidden for the cooler and its cap, and nothing sent for a device that is no fan).
        import re
        self.assertEqual([int(size) for size in re.findall(r'data-size="(\d+)"', self.page)], list(map_order.SIZES))
        self.assertIn('<div class="row" id="size-row" hidden>', self.page)
        self.assertLess(self.page.index('id="air-row"'), self.page.index('id="size-row"'))
        self.assertLess(self.page.index('id="size-row"'), self.page.index('id="match"'))
        self.assertIn("const SIZED = new Set(['qx', 'lx', 'rx']);", self.code)       # a plain fan's size is its kind's, said in the config
        self.assertIn("$('size-row').hidden = !sized;", self.code)
        self.assertIn("if (!d || !placeOf(d) || !SIZED.has(d.kind) || d.size === size) return;", self.code)
        self.assertIn("order({order: 'size', device: d.name, size});", self.code)
        # Nothing is worked out for it: the page names no size of its own and shows what the viewer tells back.
        self.assertEqual(re.findall(r'\b1[24]0\b', self.code), [])
        self.assertIn('d.size === Number(button.dataset.size)', self.code)

    def test_the_page_loads_only_its_own_script_and_the_viewer_serves_both(self):
        import re
        from orchestratorgb.page.fan_map import ASSETS
        self.assertEqual(re.findall(r'<script[^>]*src="([^"]+)"', self.page), ['./assets/machine-map.js'])
        self.assertIn('/assets/machine-map.js', ASSETS)
        for module in re.findall(r"from '\./([^']+)'", self.script):
            self.assertIn('/assets/' + module, ASSETS, module)


if __name__ == '__main__':
    unittest.main()
