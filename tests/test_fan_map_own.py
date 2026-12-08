"""The viewer tells the page of a PC's own hubs as it tells it of a slave (ledlab/fan_map.py).

On a PC whose config names the part `hubs` the app drives its own iCUE LINK hubs, lit by that
PC's own map, and says what stands on them and what their lights stand on (GET /v1/own, the
frame stream's `own`: ledlab/ownshow.py). The viewer makes the `machines` event's `own` of it
and, for the moment of each frame, the colours those hubs show, with the code the keeper lights
them by. A PC without `hubs` is never asked, and its events are as they were.

Every app here is the real API over a made-up keeper and a map in a folder of the test's own:
no hub, no network but this machine's own address, no file of this PC."""
import base64
import json
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ledlab import api, fan_map, follow, kinds, machine, ownshow, rig
from ledlab.fan_map import OWN_MACHINE, Server, standing_of
from ledlab.state import State
from ledlab.telemetry import Telemetry
from tests import sample

HUBS = {'parts': ['hubs'], 'drawn': [], 'second': False}
# One hub's devices as its keeper finds them: three fans placed in a plain case, one fan nobody has placed, one device with no lights.
FOUND = [('C0DE-1', 'qx', 34), ('C0DE-2', 'lx', 18), ('C0DE-3', 'rx', 8), ('C0DE-4', 'lx', 18), ('C0DE-25', 'other', 0)]
PLACED = {'C0DE-1': ('front-1', 'out', 135), 'C0DE-2': ('top-2', 'in', 0), 'C0DE-3': ('rear-1', 'out', 0)}
SETTINGS = {'theme': 'ember', 'theme_at': 1000.0, 'brightness': 0.8, 'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0, 'warp_picture': None}
AHEAD = 950.0           # the show time less this machine's stopwatch


class OwnTests(unittest.TestCase):
    def app(self, held=True, settings=SETTINGS, case='plain', placed=PLACED, found=FOUND):
        """(the app's API with a made-up keeper of this PC's own hubs behind it, the folder its map is in)."""
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        if case:
            machine.set_case(case, folder)
            for name, (place, facing, turn) in placed.items():
                machine.put(name, place, facing, turn, 'outer', folder)
        mapper = machine.Mapper(folder)
        mapper.found(found)
        following = follow.Following()
        if settings is not None:
            following.take(dict(settings), 1000.0)
        shown = ownshow.Shown()
        shown.keeper = SimpleNamespace(holds=1 if held else 0, gave_way=None, mapper=mapper, following=following, number=lambda: None, cooled=True,
                                       listener=SimpleNamespace(own=True, clock=SimpleNamespace(now=lambda at=None: AHEAD + (at or 0.0))))
        return api.AppAPI(State(None), Telemetry(), own=shown), folder

    def viewer(self, app=None, has=HUBS):
        """A viewer told what its PC has, whose reads of the app are answered by `app` itself; and every path it asked."""
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        viewer = Server(('127.0.0.1', 0), 'http://127.0.0.1:9', sizes_path=folder / 'sizes.json', layout_path=folder / 'layout.json',
                        display_path=folder / 'displays.json', has=has)
        self.addCleanup(viewer.server_close)
        asked = []

        def read(path):
            asked.append(path)
            if app is None:
                raise OSError('no app')
            return json.loads(json.dumps(app.dispatch('GET', path)[1]))        # as it comes over HTTP
        viewer.read_engine = read
        return viewer, asked

    def test_a_pc_without_hubs_is_never_asked_and_its_events_have_no_own(self):
        app, _ = self.app()
        for has in (None, {'parts': sample.PARTS, 'drawn': sample.DRAWN, 'second': True}, {'parts': [], 'drawn': [], 'second': False}):
            viewer, asked = self.viewer(app, has)
            self.assertFalse(viewer.owns())
            self.assertIsNone(viewer.read_own())
            self.assertEqual(viewer.stream_machines(), {'machines': []})        # no `own` name at all, as before
            self.assertEqual(asked, ['/v1/machines'])                           # and the app was never asked for it
            self.assertIsNone(viewer.own_plan)
            viewer.own_standing = standing_of({'ahead': AHEAD, 'settings': SETTINGS, 'before': None, 'came_from': 0.8, 'since': 1000.0})
            self.assertEqual(viewer.machine_lighting(50000.0), {'machines': []})

    def test_whether_the_pc_has_hubs_is_its_config_as_it_stands_looked_at_every_few_seconds(self):
        has, now = dict(HUBS), [100.0]
        viewer, _ = self.viewer(None, lambda: has)
        with patch.object(fan_map.time, 'monotonic', lambda: now[0]):
            self.assertTrue(viewer.owns())
            has['parts'] = []
            self.assertTrue(viewer.owns())                  # not read again yet
            now[0] += fan_map.OWNS_EVERY
            self.assertFalse(viewer.owns())
            has['parts'] = ['keyboard', 'hubs']
            now[0] += fan_map.OWNS_EVERY
            self.assertTrue(viewer.owns())
        broken, _ = self.viewer(None, lambda: 1 / 0)       # what the PC has cannot be said: not one with hubs
        self.assertFalse(broken.owns())

    def test_the_machines_event_says_this_pcs_own_hubs_in_a_slaves_shape(self):
        app, _ = self.app()
        viewer, asked = self.viewer(app)
        event = viewer.stream_machines()
        self.assertEqual(sorted(event), ['machines', 'own'])
        self.assertEqual(asked, ['/v1/machines', '/v1/own'])
        own = event['own']
        self.assertEqual({key: own[key] for key in ('machine', 'live', 'follows', 'mapped', 'case', 'test')},
                         {'machine': OWN_MACHINE, 'live': True, 'follows': 'own', 'mapped': True, 'case': 'plain', 'test': ''})
        # every device that has lights, in the hub's order: the placed with their pose, the one nobody placed without
        self.assertEqual([(device['name'], device['kind'], device['lights'], device['place']) for device in own['devices']],
                         [('C0DE-1', 'qx', 34, 'front-1'), ('C0DE-2', 'lx', 18, 'top-2'), ('C0DE-3', 'rx', 8, 'rear-1'), ('C0DE-4', 'lx', 18, None)])
        fan, loose = own['devices'][0], own['devices'][3]
        self.assertEqual((fan['at'], fan['out'], fan['size'], fan['colours']), (list(kinds.CASES['plain']['front-1'].at), [1.0, 0.0, 0.0], 120, None))
        self.assertEqual({key: loose[key] for key in ('at', 'up', 'lit', 'out', 'rings', 'size', 'colours')}, dict.fromkeys(('at', 'up', 'lit', 'out', 'rings', 'size', 'colours')))
        # its frames run over those devices, each where it is in its hub's row
        plan = viewer.own_plan
        self.assertEqual((own['key'], plan['hubs'], plan['devices'], plan['names']),
                         (plan['key'], {'C0DE': 78}, [('C0DE', 0, 34), ('C0DE', 34, 18), ('C0DE', 52, 8), ('C0DE', 60, 18)], ['C0DE-1', 'C0DE-2', 'C0DE-3', 'C0DE-4']))
        self.assertEqual(plan['held'], {'C0DE': ((0, 34), (34, 18), (60, 18))})      # the fans a hub puts into Time Warp, as its keeper has them
        self.assertEqual(set(plan['row_of']), {'C0DE'})
        self.assertEqual(viewer.machine_plans, ())                                  # no slave: this PC alone
        json.dumps(event, allow_nan=False)                                          # and it travels as the stream sends it

    def test_what_stands_on_the_hubs_while_they_show_no_theme_and_no_frame_is_made_then(self):
        cases = [(dict(held=False), {'live': False, 'follows': None, 'mapped': True, 'case': 'plain'}),            # the hub is lost
                 (dict(settings=None), {'live': True, 'follows': None, 'mapped': True, 'case': 'plain'}),          # the still colour
                 (dict(case=None, placed={}), {'live': True, 'follows': 'own', 'mapped': True, 'case': ''})]       # no case said: nothing has a place
        for given, expected in cases:
            app, _ = self.app(**given)
            viewer, _ = self.viewer(app)
            own = viewer.stream_machines()['own']
            self.assertEqual({key: own[key] for key in expected}, expected, given)
            self.assertEqual(len(own['devices']), 4, given)                         # lit or not, placed or not: each one that has lights
            if own['follows'] is None:
                self.assertIsNone(viewer.own_plan, given)
        # with no case said the devices are lit all the same (the plain picture), and their frames are made
        self.assertIsNotNone(viewer.own_plan)
        self.assertEqual([device['place'] for device in own['devices']], [None] * 4)
        # a test picture for the map stands: the page is told which, the "split" one's colours on the device it is on, and no frame is made
        app, folder = self.app()
        viewer, _ = self.viewer(app)
        machine.start_test('split', 'C0DE-2', folder=folder)
        own = viewer.stream_machines()['own']
        self.assertEqual((own['test'], viewer.own_plan), ('split', None))
        self.assertEqual([device['colours'] is not None for device in own['devices']], [False, True, False, False])
        self.assertEqual(len(own['devices'][1]['colours']), 18)
        machine.end_test(folder)
        self.assertEqual(viewer.stream_machines()['own']['test'], '')
        self.assertIsNotNone(viewer.own_plan)

    def test_a_placed_device_of_a_kind_the_map_does_not_know_keeps_its_place_and_has_no_pose(self):
        found = FOUND + [('C0DE-7', 'other', 9)]
        app, _ = self.app(found=found, placed=dict(PLACED, **{'C0DE-7': ('bottom-1', 'out', 0)}))
        viewer, _ = self.viewer(app)
        own = viewer.stream_machines()['own']
        strange = own['devices'][-1]
        # it has a place in the map, so nobody is told to place it; it has no pose, so it is drawn nowhere; its lights are in the frames
        self.assertEqual({key: strange[key] for key in ('name', 'kind', 'lights', 'place', 'layer', 'at', 'rings')},
                         {'name': 'C0DE-7', 'kind': 'other', 'lights': 9, 'place': 'bottom-1', 'layer': 'outer', 'at': None, 'rings': None})
        self.assertEqual((viewer.own_plan['hubs'], viewer.own_plan['devices'][-1]), ({'C0DE': 87}, ('C0DE', 78, 9)))
        # the one nobody placed still has none
        self.assertEqual([(device['name'], device['place']) for device in own['devices'] if device['at'] is None], [('C0DE-4', None), ('C0DE-7', 'bottom-1')])
        # a slave's event is as it was: such a device is not in it at all
        told = fan_map.told_of(json.loads(json.dumps(app.dispatch('GET', '/v1/own')[1]['own']['map'])), {})
        self.assertEqual([device['name'] for device in fan_map.shown_devices(told, fan_map.drawn_map(told))], ['C0DE-1', 'C0DE-2', 'C0DE-3'])

    def test_an_app_that_does_not_answer_or_drives_no_hub_is_said_as_none(self):
        for app in (None, api.AppAPI(State(None), Telemetry())):                    # down; up, and started without `hubs`
            viewer, asked = self.viewer(app)
            self.assertEqual(viewer.stream_machines(), {'machines': [], 'own': None})
            self.assertIn('/v1/own', asked)
            self.assertIsNone(viewer.own_plan)
        # an app that has not looked at a hub yet tells no map: said, with nothing in it
        app, _ = self.app(held=False)
        app.own.keeper.mapper = None
        viewer, _ = self.viewer(app)
        own = viewer.stream_machines()['own']
        self.assertEqual((own['mapped'], own['live'], own['case'], own['devices'], viewer.own_plan), (False, False, '', [], None))

    def test_the_colours_are_the_ones_the_keeper_sends_its_hub_for_that_moment(self):
        app, folder = self.app()
        viewer, _ = self.viewer(app)
        own = viewer.stream_machines()['own']
        self.assertEqual(viewer.machine_lighting(50000.0), {'machines': []})        # the app has not said what the lights stand on yet
        viewer.own_standing = standing_of(json.loads(json.dumps(app.dispatch('GET', '/v1/own')[1]['own']['standing'])))
        # the keeper's own way to a hub's row (keeper.Keeper.see_map, feed): this machine's looks on its map, the hub's devices in order
        looks = rig.Machine(rig.lights_of([row for row in FOUND], machine.read(folder)))
        row_of = rig.row_of(looks, [name for name, _, _ in FOUND])
        keeper = follow.Following(app.own.keeper.following.held())
        for stopwatch in (50.2, 50.9, 300.0):
            row = keeper.frame(stopwatch + AHEAD, 78, row_of, viewer.own_plan['held']['C0DE'], False)
            self.assertEqual(viewer.machine_lighting(stopwatch * 1000), {'machines': [
                {'machine': OWN_MACHINE, 'key': own['key'], 'rgb': base64.b64encode(row).decode()}]})        # every device has lights and is in it: the whole row
        self.assertNotEqual(viewer.machine_lighting(50200.0), viewer.machine_lighting(50900.0))
        viewer.own_standing = None                                                  # the hubs show no theme any more
        self.assertEqual(viewer.machine_lighting(50900.0), {'machines': []})

    def test_a_pc_that_leads_a_slave_too_sends_both_in_one_event_the_slaves_first(self):
        app, _ = self.app()
        viewer, _ = self.viewer(app)
        viewer.stream_machines()
        standing = standing_of(json.loads(json.dumps(app.dispatch('GET', '/v1/own')[1]['own']['standing'])))
        viewer.own_standing = viewer.standing = standing
        plan = fan_map.lights_plan([{'name': 'AB12-1', 'lights': 34}], {'AB12-1'})
        viewer.machine_plans = (('1', plan),)
        sent = viewer.machine_lighting(51000.0)['machines']
        self.assertEqual([one['machine'] for one in sent], ['1', OWN_MACHINE])
        self.assertEqual(sent[0], {'machine': '1', 'key': plan['key'], 'rgb': base64.b64encode(follow.Following(standing['held']).frame(51.0 + AHEAD, 34)).decode()})
        viewer.own_plan = None                                                      # this PC's hubs show a test picture: the slave's lights go on
        self.assertEqual(viewer.machine_lighting(51000.0)['machines'], sent[:1])

    def relay(self, viewer, app, fps, frames=4, between=True):
        """push_frames against the app's own frame stream, the engine making a frame every few milliseconds:
        (what light_machines was asked for, what light_between found when it was started: its period and what the
        hubs stood on then; each frame's moment). `fps`: what the engine says its pace is, None for an engine that
        cannot be asked. `between` False: light_between is the viewer's own, and what is second is whether its
        thread ran while each frame was relayed."""
        telemetry = app.telemetry
        served = api.Server(('127.0.0.1', 0), app)
        threading.Thread(target=served.serve_forever, args=(.05,), daemon=True).start()
        self.addCleanup(served.server_close)
        self.addCleanup(served.shutdown)
        stop = threading.Event()
        self.addCleanup(stop.set)

        def engine():
            number = 0
            while not stop.is_set():
                number += 1
                telemetry.publish_frame(number, time.monotonic(), None)
                stop.wait(.01)
        viewer.api_url = f'http://127.0.0.1:{served.server_port}'
        lit, started, got = [], [], []
        viewer.light_machines = lit.append
        if between:
            viewer.light_between = lambda halt, period: started.append((period, viewer.own_standing))
        vars(viewer).pop('read_engine', None)               # its own reads again, of the app that is served

        def state(path):
            if fps is None:
                raise OSError('the engine cannot be asked')
            return {'observed': {'engine': {'target_fps': fps}}}

        def publish(described, clock, frame):
            got.append(clock['engine_ms'])
            if not between:
                started.append(any(thread.name == 'viewer-own' and thread.is_alive() for thread in threading.enumerate()))
            return len(got) < frames
        # (a PC with none of the engine's lights: its frames carry no colour, only their number and their moment)
        with patch('ledlab.engine.light_frame', lambda lights, payloads, telemetry: (b'', b'')), patch.object(viewer, 'read_engine', side_effect=state):
            threading.Thread(target=engine, daemon=True).start()
            viewer.push_frames(publish)
        stop.set()
        return lit, started, got

    def test_the_relay_hears_what_the_hubs_stand_on_and_lights_them_at_each_frame(self):
        app, _ = self.app()
        app.state = SimpleNamespace(lights={})              # a PC with none of the engine's own lights
        viewer, _ = self.viewer(app)
        viewer.lighting_hz = 30
        lit, between, got = self.relay(viewer, app, fps=95)
        self.assertEqual(viewer.own_standing, standing_of(json.loads(json.dumps(app.own.standing()))))
        self.assertEqual((lit, between), (got[:-1], []))    # at the moment of each frame relayed (the last ended the relay), and by nothing else

    def test_where_the_engines_frames_come_slowly_the_hubs_are_lit_between_them(self):
        app, _ = self.app()
        app.state = SimpleNamespace(lights={})
        viewer, _ = self.viewer(app)
        viewer.lighting_hz = 30
        viewer.own_standing = viewer.standing = 'what an earlier stream said'
        lit, between, got = self.relay(viewer, app, fps=4)  # engine.IDLE_FPS: a PC with none of the engine's lights
        # left to the one that lights them between the frames, started once, and only when what an earlier stream said was gone
        self.assertEqual((lit, [period for period, _ in between]), ([], [1 / 30]))
        self.assertIn(between[0][1], (None, standing_of(json.loads(json.dumps(app.own.standing())))))
        self.assertEqual(len(got), 4)
        # an engine that cannot say its pace is taken for a slow one on such a PC
        lit, between, got = self.relay(viewer, app, fps=None)
        self.assertEqual((lit, len(between)), ([], 1))
        # a PC without hubs is never lit between frames, however slowly they come or whatever the engine says: its relay is as it was
        for fps in (4, None):
            plain, _ = self.viewer(app, {'parts': [], 'drawn': [], 'second': False})
            plain.lighting_hz = 30
            lit, between, got = self.relay(plain, app, fps=fps)
            self.assertEqual((lit, between), (got[:-1], []), fps)
            self.assertIsNone(plain.own_plan)

    def test_the_one_that_lights_between_frames_runs_for_as_long_as_its_relay_and_no_longer(self):
        app, _ = self.app()
        app.state = SimpleNamespace(lights={})
        viewer, _ = self.viewer(app)
        viewer.lighting_hz = 30
        lit, ran, got = self.relay(viewer, app, fps=4, between=False)
        self.assertEqual(ran, [True] * 4)                   # its own thread, there at every frame relayed
        self.assertEqual([thread.name for thread in threading.enumerate() if thread.name == 'viewer-own'], [])      # and gone with the relay
        self.assertTrue(all(type(moment) is float for moment in lit))       # whatever it lit, it lit by a moment of the stopwatch

    def test_between_frames_the_moment_is_this_machines_stopwatch(self):
        viewer, _ = self.viewer(None)
        asked, waits, now = [], iter([False, False, False, True]), [70.0]
        viewer.light_machines = asked.append

        def wait(period):
            now[0] += period
            return next(waits)
        with patch.object(fan_map.time, 'monotonic', lambda: now[0]):
            viewer.light_between(SimpleNamespace(wait=wait), 0.5)
        self.assertEqual(asked, [70500.0, 71000.0, 71500.0])


if __name__ == '__main__':
    unittest.main()
