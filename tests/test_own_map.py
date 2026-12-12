"""The mapper's orders for the PC it runs on (docs/MULTI_MACHINE.md, "The map over the line").

A PC whose own hubs the app drives has a map of its own, and the mapper's page maps it by
the clicks it maps a slave by. Such an order is one more value of `machine` in the one
contract (map_order.THIS_PC) and nothing else new: it comes in by the same narrow door
(the viewer's POST /api/map: a browser on this PC, on this viewer's own page), is read
again at every hop, and is done on this PC's own map by the app's keeper's own
machine.Mapper (ownshow.Shown.order), the code a typed command and a master's order on a
slave go through. It never goes near the line between PCs: these tests hold that no
slave's line is asked, no message of the beat is made of it and no socket is opened.

Every app and viewer here is the real one over a made-up keeper and a map in a folder of
the test's own. No network but this machine's own address, no hub, no file of this PC."""
import http.client
import json
from pathlib import Path
import socket
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from orchestratorgb.engine import api, ownshow
from orchestratorgb.page import fan_map
from orchestratorgb.link import beat, beatlink, leading, map_order
from orchestratorgb.map import machine
from orchestratorgb.engine.state import State
from orchestratorgb.engine.telemetry import Telemetry

OWN = map_order.THIS_PC
FOUND = [('C0DE-1', 'qx', 34), ('C0DE-2', 'lx', 18), ('C0DE-3', 'rx', 8), ('C0DE-13', 'titan', 20), ('C0DE-14', 'cap', 24)]
HUBS = {'parts': ['icue-link-hub'], 'drawn': [], 'second': False}
ENTRY = {'machine': OWN, 'order': 'entry', 'device': 'C0DE-1', 'place': 'front-2', 'facing': 'out', 'turn': 135, 'layer': 'outer'}
TEST = {'machine': OWN, 'order': 'test', 'picture': 'split', 'device': 'C0DE-1', 'minutes': 10}
AIR = {'machine': OWN, 'order': 'air', 'device': 'C0DE-1', 'air': 'intake'}
FORGET = {'machine': OWN, 'order': 'forget', 'device': 'C0DE-1'}


class FakeCaller:
    """A slave's line as leading.Slaves uses one: it keeps what it was handed."""

    def __init__(self):
        self.orders = []

    def numbers(self):
        return {'live': True}

    def order(self, name, *values, sent=None):
        self.orders.append((name, *values))
        return 'ok'


def no_network(*_, **__):
    raise AssertionError('an order for this PC itself opened a socket')


class Rig(unittest.TestCase):
    def own(self, case='plain', held=True, rate=None):
        """(what the app says and does of this PC's own hubs, over a made-up keeper; the folder its map is in)."""
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        if case:
            machine.set_case(case, folder)
        mapper = machine.Mapper(folder)
        mapper.found(FOUND)
        shown = ownshow.Shown(rate)
        # (no settings are played on it: these tests are of its map; the fans' word is the keeper's own and asked for with every report)
        shown.keeper = SimpleNamespace(holds=1 if held else 0, live=bool(held), gave_way=None, mapper=mapper, following=None, listener=None,
                                       number=lambda: None, cooled=True, dialled=lambda listener: None)
        return shown, folder

    def placed(self, folder):
        return {name: (entry['place'], entry['facing'], entry['turn'], entry['layer'], entry.get('air')) for name, entry in machine.read(folder)['devices'].items()}


class ContractTests(unittest.TestCase):
    def test_this_pc_is_one_more_value_of_machine_and_nothing_else_is_loosened(self):
        self.assertEqual(OWN, 'own')
        self.assertNotIn(OWN, map_order.MACHINES)
        self.assertEqual(map_order.MACHINES, ('1', '2', '3', '4', '5', '6', '7', '8'))       # a slave's numbers
        for order in (ENTRY, TEST, AIR, FORGET, dict(TEST, picture='off', device='', minutes=1), dict(AIR, air='')):
            raw = json.dumps(order).encode()
            self.assertEqual(map_order.parse(raw), order)
            self.assertEqual(list(map_order.parse(raw)), ['machine', 'order', *map_order.ORDERS[order['order']]])     # rebuilt, in its own order
            # the very fields a slave's order of that shape has, checked by the very rules
            self.assertEqual(map_order.values(order), map_order.values(dict(order, machine='1')))
        # nothing near it is it: matched whole, a string, this spelling
        for near in ('Own', 'OWN', 'own ', ' own', 'own\n', 'ow', 'owns', 'own-1', '1own', 'own1', 'this', 'here', 'self', 'master', '0', '9', '', '*', 'own​'):
            with self.subTest(machine=near), self.assertRaises(ValueError):
                map_order.check(dict(FORGET, machine=near))
        for near in (['own'], {'own': 1}, True, None, 0, 1, 1.0):
            with self.subTest(machine=near), self.assertRaises(ValueError):
                map_order.check(dict(FORGET, machine=near))
        # every string of such an order is still matched whole against its short pattern: none is a file's name, a command or an address
        for bad in (dict(ENTRY, place='../../x'), dict(ENTRY, place='front-2; rm'), dict(ENTRY, device='c0de-1'), dict(ENTRY, device='../devices'), dict(ENTRY, facing='sideways'),
                    dict(ENTRY, turn=360), dict(ENTRY, turn='90'), dict(ENTRY, layer='middle'), dict(ENTRY, more=1), dict(TEST, picture='run'), dict(TEST, picture=[255, 0, 0]),
                    dict(TEST, minutes=61), dict(TEST, minutes=10.0), dict(TEST, device='192.0.2.5'), dict(AIR, air='sideways'), dict(FORGET, device=None),
                    {key: value for key, value in ENTRY.items() if key != 'layer'}, dict(FORGET, order='colours'), dict(FORGET, order='beat'), dict(FORGET, order='map')):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                map_order.parse(json.dumps(bad).encode())
        self.assertRaises(ValueError, map_order.parse, b'{"machine":"own","machine":"1","order":"forget","device":"C0DE-1"}')
        self.assertRaises(ValueError, map_order.parse, json.dumps(FORGET).encode() + b' ' * 300)
        # a fan's size for a fan of this PC's own is the viewer's own order still, and no other hop's
        size = {'machine': OWN, 'order': 'size', 'device': 'C0DE-1', 'size': 140}
        self.assertEqual(map_order.parse(json.dumps(size).encode(), own=True), size)
        self.assertRaises(ValueError, map_order.parse, json.dumps(size).encode())

    def test_the_line_has_no_word_for_this_pc(self):
        # beat.py: no message of the line names a machine at all, and none has this value's name
        self.assertNotIn('machine', {field for fields in beat.FIELDS.values() for field, _ in fields})
        self.assertNotIn(OWN, beat.FIELDS)
        self.assertEqual(set(map_order.ORDERS), set(beat.MAP_ORDERS))


class OwnOrderTests(Rig):
    def test_an_order_is_done_on_this_pcs_own_map_by_the_keepers_own_mapper(self):
        shown, folder = self.own()
        self.assertEqual(self.placed(folder), {})
        self.assertEqual(shown.order(map_order.check(ENTRY)), 'ok')
        self.assertEqual(self.placed(folder), {'C0DE-1': ('front-2', 'out', 135, 'outer', None)})
        self.assertEqual(shown.order(map_order.check(AIR)), 'ok')
        self.assertEqual(self.placed(folder)['C0DE-1'][4], 'intake')
        self.assertEqual(shown.order(map_order.check(TEST)), 'ok')
        standing = machine.order(folder)
        self.assertEqual((standing['picture'], standing['device']), ('split', 'C0DE-1'))
        # what the app then says of its map is the file as it stands, never what was ordered
        told = shown.report()['map']
        self.assertEqual((told['test'], told['test_device']), ('split', 'C0DE-1'))
        self.assertEqual([(d['name'], d['place'], d['turn'], d['air']) for d in told['devices'] if d['place']], [('C0DE-1', 'front-2', 135, 'intake')])
        self.assertEqual(shown.order(map_order.check(dict(TEST, picture='off', device='', minutes=1))), 'ok')
        self.assertIsNone(machine.order(folder))
        self.assertEqual(shown.order(map_order.check(FORGET)), 'ok')
        self.assertEqual(self.placed(folder), {})
        # it is the very mapper a typed command and a master's order on a slave go through: a device put where another sits takes its place
        shown.order(map_order.check(ENTRY))
        shown.order(map_order.check(dict(ENTRY, device='C0DE-2')))
        self.assertEqual(self.placed(folder), {'C0DE-2': ('front-2', 'out', 135, 'outer', None)})

    def test_the_mapper_checks_it_again_as_if_typed_here_and_what_it_refuses_changes_nothing(self):
        shown, folder = self.own()
        shown.order(map_order.check(ENTRY))
        before = self.placed(folder)
        # each passes the contract (a place's name is a short word) and is no order for this PC's case, or for a device that has no entry
        for order in (dict(ENTRY, place='tray-9'), dict(ENTRY, place='side-1'), dict(ENTRY, device='C0DE-13', place='cpu', layer='inner'), dict(AIR, device='C0DE-3')):
            with self.subTest(order=order):
                self.assertEqual(shown.order(map_order.check(order)), 'refused')
                self.assertEqual(self.placed(folder), before)
        # with no case said nothing can be placed
        bare, folder = self.own(case=None)
        self.assertEqual(bare.order(map_order.check(ENTRY)), 'refused')
        self.assertEqual(self.placed(folder), {})
        self.assertEqual(bare.order(map_order.check(TEST)), 'ok')           # a device can still be lit alone

    def test_with_no_hub_held_nothing_is_ordered(self):
        for shown, folder in (self.own(held=False), self.own()):
            if shown.keeper.holds:
                shown.keeper.mapper = None                  # the keeper has not looked at a hub yet
            for order in (ENTRY, TEST):
                self.assertEqual(shown.order(map_order.check(order)), 'unavailable')
            self.assertEqual((self.placed(folder), machine.order(folder)), ({}, None))
        self.assertEqual(ownshow.Shown().order(map_order.check(ENTRY)), 'unavailable')       # before the app has made its keeper

    def test_the_rate_is_the_mappers_one_rate_over_slaves_and_this_pc(self):
        now = [0.0]                         # the rate's clock, moved by this test alone
        slaves, caller = leading.Slaves(map_order.Rate(clock=lambda: now[0])), FakeCaller()
        slaves.update({'192.0.2.1': caller})
        shown, folder = self.own(rate=slaves.rate)
        self.assertIs(shown.rate, slaves.rate)
        said = [shown.order(map_order.check(dict(ENTRY, turn=turn))) if turn % 2 else slaves.order(map_order.check(dict(ENTRY, machine='1', turn=turn))) for turn in range(12)]
        self.assertEqual(said, ['ok'] * map_order.BURST + ['busy'] * 2)
        self.assertEqual(self.placed(folder)['C0DE-1'][2], 9)                # the last one of this PC's that was let through
        self.assertEqual(len(caller.orders), 5)
        # a tenth of a second on, one more may go, whichever PC it is for; the next one waits again
        now[0] += 1 / map_order.RATE
        self.assertEqual(shown.order(map_order.check(dict(ENTRY, turn=45))), 'ok')
        self.assertEqual(slaves.order(map_order.check(dict(ENTRY, machine='1', turn=46))), 'busy')
        self.assertEqual((self.placed(folder)['C0DE-1'][2], len(caller.orders)), (45, 5))
        # the app hands its own hubs the slaves' rate (app.py)
        self.assertIn('ownshow.Shown(slaves.rate)', (Path(ownshow.__file__).parent / 'app.py').read_text())

    def test_an_order_for_this_pc_reaches_no_line_and_opens_no_socket(self):
        now = [0.0]                         # the rate's clock: a second passes before each order, so that none is held back
        shown, folder = self.own(rate=map_order.Rate(clock=lambda: now[0]))
        slaves, caller = leading.Slaves(), FakeCaller()
        slaves.update({'192.0.2.1': caller})
        app = api.AppAPI(State(None), Telemetry(), slaves=slaves, own=shown)
        orders = [ENTRY, AIR, TEST, dict(TEST, picture='off', device='', minutes=1), FORGET]

        def no_line(*_, **__):
            raise AssertionError('an order for this PC itself was handed to a line')
        made = {name: getattr(beat, name) for name in beat.MAP_ORDERS}
        lines = []                          # every message of the line that is made while such an order is taken
        with patch.object(socket, 'socket', no_network), patch.object(socket, 'create_connection', no_network), \
                patch.object(socket, 'create_server', no_network), patch.object(socket, 'socketpair', no_network), \
                patch.object(beatlink.Caller, 'order', no_line), patch.object(beatlink.Caller, 'start', no_line), \
                patch.object(leading.Slaves, 'order', no_line), patch.object(leading.Copy, 'take', no_line):
            for order in orders:
                now[0] += 1.0
                # the contract's own check builds a line's text in memory to read it by the beat's rules, as for every order
                checked = map_order.check(order)
                # ... and from there on no message of the line is made at all: each builder is watched, and none may be called
                with patch.multiple(beat, **{name: (lambda *a, _name=name, **k: lines.append(_name) or made[_name](*a, **k)) for name in made}):
                    self.assertEqual(shown.order(checked), 'ok', order)
                self.assertEqual(lines, [], order)
                self.assertEqual(app.dispatch('POST', '/v1/machines/order', dict(order)), (200, {'ok': True}), order)
        self.assertEqual(caller.orders, [])                                  # the slave that is paired was told nothing of it
        self.assertEqual(self.placed(folder), {})                            # placed, said, lit, unlit and forgotten: the map is as the last order left it
        # and an order for the slave goes to the slave's line as ever, and never to this PC's map
        now[0] += 1.0
        self.assertEqual(shown.order(map_order.check(ENTRY)), 'ok')
        mine = self.placed(folder)
        self.assertEqual(mine, {'C0DE-1': ('front-2', 'out', 135, 'outer', None)})
        self.assertEqual(app.dispatch('POST', '/v1/machines/order', dict(ENTRY, machine='1', device='AB12-3', place='top-1')), (200, {'ok': True}))
        self.assertEqual(caller.orders, [('entry', 'AB12-3', 'top-1', 'out', 135, 'outer')])
        self.assertEqual(self.placed(folder), mine)
        # to an app that drives no hub of its own, this PC is no machine: refused
        self.assertEqual(api.AppAPI(State(None), Telemetry(), slaves=slaves).dispatch('POST', '/v1/machines/order', dict(ENTRY)), (422, {'ok': False, 'error': 'refused'}))
        self.assertEqual(caller.orders, [('entry', 'AB12-3', 'top-1', 'out', 135, 'outer')])


class DoorTests(Rig):
    """The whole path of a click, on real servers: the viewer's POST /api/map, the app's POST /v1/machines/order, this PC's own map."""

    def setUp(self):
        self.now = [0.0]                    # the mapper's rate's clock, which stands still: ten orders may go in a test, and no wait gives one more
        self.shown, self.folder = self.own(rate=map_order.Rate(clock=lambda: self.now[0]))
        self.slaves, self.caller = leading.Slaves(), FakeCaller()
        self.slaves.update({'192.0.2.1': self.caller})
        self.app = api.Server(('127.0.0.1', 0), api.AppAPI(State(None), Telemetry(), slaves=self.slaves, own=self.shown))
        state = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.viewer = fan_map.Server(('127.0.0.1', 0), f'http://127.0.0.1:{self.app.server_port}', layout_path=state / 'layout.json',
                                     sizes_path=state / 'sizes.json', display_path=state / 'displays.json', has=HUBS)
        for server in (self.app, self.viewer):
            thread = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
            thread.start()
            self.addCleanup(thread.join)
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
        self.page = {'Origin': f'http://127.0.0.1:{self.viewer.server_port}'}

    def ask(self, server, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=4)
        raw = None if body is None else body if isinstance(body, bytes) else json.dumps(body).encode()
        connection.request(method, path, raw, {'Content-Type': 'application/json', **(headers or {})} if raw is not None else (headers or {}))
        response = connection.getresponse()
        answer = response.status, json.loads(response.read())
        connection.close()
        return answer

    def test_a_click_on_the_page_places_a_device_of_this_pc_and_the_page_is_told_the_map_as_the_app_has_it(self):
        status, said = self.ask(self.viewer, 'GET', '/api/machines')
        self.assertEqual((status, sorted(said), said['own']['machine'], said['own']['live']), (200, ['machines', 'own'], OWN, True))
        self.assertEqual([device['place'] for device in said['own']['map']['devices']], [None] * 5)
        self.assertEqual(sorted(said['own']['drawn']['places'])[:3], ['bottom-1', 'bottom-2', 'bottom-3'])       # the places of its own kind of case
        self.assertEqual(self.ask(self.viewer, 'POST', '/api/map', ENTRY, self.page), (200, {'ok': True}))
        self.assertEqual(self.placed(self.folder), {'C0DE-1': ('front-2', 'out', 135, 'outer', None)})
        told = self.ask(self.viewer, 'GET', '/api/machines')[1]['own']
        self.assertEqual([(d['name'], d['place'], d['facing'], d['turn'], d['layer']) for d in told['map']['devices'] if d['place']], [('C0DE-1', 'front-2', 'out', 135, 'outer')])
        self.assertIn('C0DE-1', told['drawn']['devices'])
        # the map file is the truth: a typed command shows on the page as a click does
        machine.put('C0DE-2', 'top-1', 'in', 0, 'outer', self.folder)
        self.assertEqual([d['place'] for d in self.ask(self.viewer, 'GET', '/api/machines')[1]['own']['map']['devices']][:2], ['front-2', 'top-1'])
        self.assertEqual(self.caller.orders, [])
        # what the map refuses comes back as refused, and what is over the rate as busy; neither changes it
        before = self.placed(self.folder)
        self.assertEqual(self.ask(self.viewer, 'POST', '/api/map', dict(ENTRY, place='tray-9'), self.page), (422, {'ok': False, 'error': 'refused'}))
        self.shown.rate.allowance = 0.0
        self.assertEqual(self.ask(self.viewer, 'POST', '/api/map', dict(ENTRY, turn=0), self.page), (429, {'ok': False, 'error': 'busy'}))
        self.assertEqual(self.placed(self.folder), before)

    def test_who_may_order_for_this_pc_is_who_may_order_for_a_slave_and_no_one_more(self):
        port = self.viewer.server_port
        # Home Assistant's server (no Origin), another site's page, a page by another name, another port's page: none may map this PC
        for headers in ({}, {'Origin': 'https://example.com'}, {'Origin': 'null'}, {'Origin': 'http://127.0.0.1:1'}, {'Origin': f'http://localhost:{port}'},
                        {'Host': 'example.com', 'Origin': 'http://example.com'}, {'Host': f'evil.test:{port}', 'Origin': f'http://evil.test:{port}'}):
            for order in (ENTRY, TEST, {'machine': OWN, 'order': 'size', 'device': 'C0DE-1', 'size': 140}):
                with self.subTest(headers=headers, order=order['order']):
                    self.assertEqual(self.ask(self.viewer, 'POST', '/api/map', order, headers)[0], 403)
        self.assertEqual((self.placed(self.folder), machine.order(self.folder), self.viewer.sizes.path.exists()), ({}, None, False))
        # the app's own route keeps the rules of every write: no browser's page, no other name
        self.assertEqual(self.ask(self.app, 'POST', '/v1/machines/order', ENTRY, {'Origin': 'https://example.com'})[0], 403)
        self.assertEqual(self.ask(self.app, 'POST', '/v1/machines/order', ENTRY, {'Host': 'example.com'})[0], 403)
        self.assertEqual(self.placed(self.folder), {})
        # what is not an order never leaves the viewer, whichever machine it names
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=AssertionError('nothing refused is forwarded')):
            for raw in (b'{"machine":"own","order":"entry","device":"C0DE-1","place":"../../x","facing":"out","turn":90,"layer":"outer"}',
                        b'{"machine":"Own","order":"forget","device":"C0DE-1"}', b'{"machine":"own","order":"colours"}', b'{"machine":"own"}'):
                self.assertEqual(self.ask(self.viewer, 'POST', '/api/map', raw, self.page), (422, {'ok': False, 'error': 'refused'}))

    def test_the_viewer_forwards_such_an_order_as_its_own_request_rebuilt(self):
        sent = []

        class Answer:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self, _=None):
                return b'{"ok":true}'

        def app(request, timeout=None):
            sent.append((request.get_method(), request.full_url, request.data, dict(request.header_items())))
            return Answer()
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=app):
            self.assertEqual(self.ask(self.viewer, 'POST', '/api/map', b' { "order" : "forget" , "device" : "C0DE-1" , "machine" : "own" } ', self.page), (200, {'ok': True}))
        self.assertEqual(sent, [('POST', f'http://127.0.0.1:{self.app.server_port}/v1/machines/order', b'{"machine":"own","order":"forget","device":"C0DE-1"}',
                                 {'Content-type': 'application/json'})])

    def test_a_fan_of_this_pcs_own_has_its_size_kept_by_the_viewer_as_a_slaves_has(self):
        size = {'machine': OWN, 'order': 'size', 'device': 'C0DE-1', 'size': 140}
        self.assertEqual(self.ask(self.viewer, 'POST', '/api/map', size, self.page), (200, {'ok': True}))
        self.assertEqual(self.viewer.sizes.read(), {'C0DE-1': 140})
        sizes = {d['name']: d['size'] for d in self.ask(self.viewer, 'GET', '/api/machines')[1]['own']['map']['devices']}
        self.assertEqual(sizes, {'C0DE-1': 140, 'C0DE-2': 120, 'C0DE-3': 120, 'C0DE-13': None, 'C0DE-14': None})
        # only for a fan this PC's own hubs have: the cooler has no size, a slave's fan is not this PC's, and the app is never sent one
        for refused in (dict(size, device='C0DE-13'), dict(size, device='AB12-1')):
            self.assertEqual(self.ask(self.viewer, 'POST', '/api/map', refused, self.page), (422, {'ok': False, 'error': 'refused'}))
        self.assertEqual(self.ask(self.app, 'POST', '/v1/machines/order', size), (422, {'ok': False, 'error': 'refused'}))
        self.assertEqual(self.viewer.sizes.read(), {'C0DE-1': 140})
        self.assertEqual((self.placed(self.folder), self.caller.orders), ({}, []))

    def test_a_pc_without_hubs_is_told_no_own_and_cannot_order_for_one(self):
        state = Path(self.enterContext(tempfile.TemporaryDirectory()))
        plain = fan_map.Server(('127.0.0.1', 0), f'http://127.0.0.1:{self.app.server_port}', layout_path=state / 'layout.json', sizes_path=state / 'sizes.json',
                               display_path=state / 'displays.json', has={'parts': ['galleon-100-sd'], 'drawn': [], 'second': False})
        self.addCleanup(plain.server_close)
        self.assertEqual(sorted(plain.read_machines()), ['machines'])        # no `own` at all
        # there this PC is no machine: the viewer refuses it and sends nothing on, and so does the app
        refused = (422, {'ok': False, 'error': 'refused'})
        with patch('orchestratorgb.page.fan_map.urlopen', side_effect=AssertionError('nothing is asked of the app')):
            for order in (ENTRY, TEST, AIR, FORGET, {'machine': OWN, 'order': 'size', 'device': 'C0DE-1', 'size': 140}):
                with self.subTest(order=order['order']):
                    self.assertEqual(plain.order(map_order.check(order, own=True)), refused)
        self.assertFalse(plain.sizes.path.exists())
        bare = api.AppAPI(State(None), Telemetry(), slaves=self.slaves)
        self.assertEqual(bare.dispatch('POST', '/v1/machines/order', dict(ENTRY)), refused)
        self.assertEqual((self.placed(self.folder), self.caller.orders), ({}, []))


if __name__ == '__main__':
    unittest.main()
