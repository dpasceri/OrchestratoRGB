"""The viewer tells the page of a PC's own hubs as it tells it of a slave (orchestratorgb/page/fan_map.py).

On a PC whose config names the part `icue-link-hub` the app drives its own iCUE LINK hubs, lit by that
PC's own map, and says what stands on them (GET /v1/own: orchestratorgb/engine/ownshow.py). Held here: the
viewer makes the `machines` event's `own` of it in a slave's shape, every device with lights in
its hub's order, the placed ones with their pose, and the plan the frames run over.

The app here is the real API over a made-up keeper and a map in a folder of the test's own:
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

from orchestratorgb.engine import api, ownshow
from orchestratorgb.page import fan_map
from orchestratorgb.themes import rig
from orchestratorgb.link import follow
from orchestratorgb.map import kinds, machine
from orchestratorgb.page.fan_map import OWN_MACHINE, Server, standing_of
from orchestratorgb.engine.state import State
from orchestratorgb.engine.telemetry import Telemetry
from tests import sample

HUBS = {'parts': ['icue-link-hub'], 'drawn': [], 'second': False}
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
        shown.keeper = SimpleNamespace(holds=1 if held else 0, live=bool(held), gave_way=None, mapper=mapper, following=following, number=lambda: None, cooled=True,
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
        with patch('orchestratorgb.engine.engine.light_frame', lambda lights, payloads, telemetry: (b'', b'')), patch.object(viewer, 'read_engine', side_effect=state):
            threading.Thread(target=engine, daemon=True).start()
            viewer.push_frames(publish)
        stop.set()
        return lit, started, got


if __name__ == '__main__':
    unittest.main()
