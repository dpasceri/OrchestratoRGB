"""The engine's pushed lighting frames: byte-identical to the sampled ones, in order, no hardware."""
import base64
import http.client
import json
from pathlib import Path
import random
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ledlab import api, beat, engine, follow, keeper, leading, machine, rig
from ledlab.fan_map import Server, lights_plan, standing_of
from ledlab.linkmap import FAN_LEDS, STRAND_LEN
from ledlab.lighting_layout import layout
from ledlab.state import LIGHTS, State
from ledlab.telemetry import Telemetry
from ledlab.viewer_stream import LiveFeed, deck_event, lighting_frame


def engine_frame(telemetry, seed, number=1):
    """One frame recorded the way engine.run records it: outputs and the pushed payloads."""
    rnd = random.Random(seed)
    buf = [(rnd.random() * 300, rnd.random() * 255, rnd.random() * 255) for _ in range(STRAND_LEN)]
    deck = [(rnd.random() * 255, rnd.random() * 255, 0.0) for _ in range(12)]
    mouse = [(rnd.random() * 255, 0.0, rnd.random() * 255) for _ in range(4)]
    stand = [(0.0, rnd.random() * 255, rnd.random() * 255) for _ in range(9)]
    pad = [(rnd.random() * 255, rnd.random() * 255, 0.0) for _ in range(3)]
    k = .8
    for ch, leds in FAN_LEDS.items():
        telemetry.output(f'fan-{ch}', True, engine.clamp_colors([buf[l.i] for l in leds], k))
    telemetry.output('keyboard', False, reason='onboard lighting selected; the app leaves it alone')
    telemetry.output('deck-keys', True, engine.clamp_colors(deck, k))
    telemetry.output('mouse', True, engine.clamp_colors(mouse, k))
    telemetry.output('headset-stand', True, engine.clamp_colors(stand, k))
    telemetry.output('mousepad', True, engine.clamp_colors(pad, k))
    telemetry.output('case-strip', True, [(i, 2 * i, 3) for i in range(64)])
    telemetry.output('ram-0', True, [(9, 8, 7)] * 5)
    telemetry.output('deck-rings', True, [(255, 255, 255)] * 8)
    payloads = engine.FramePayloads(engine.pack_colors(buf, k), None,
                                    engine.clamp_colors(deck, k), engine.pack_colors(mouse, k),
                                    engine.pack_colors(stand, k), engine.pack_colors(pad, k))
    telemetry.publish_frame(number, time.monotonic(), payloads)
    return payloads


class PushTests(unittest.TestCase):
    def test_pushed_frame_matches_the_sampled_frame(self):
        telemetry = Telemetry()
        payloads = engine_frame(telemetry, 1)
        lights = tuple(LIGHTS.items())
        sampled = api.AppAPI(State(None), telemetry).dispatch('GET', '/v1/lighting')[1]
        described = layout(lights)
        expected = base64.b64decode(lighting_frame(described, sampled))[5:]
        mask, pixels = engine.light_frame(lights, payloads, telemetry)
        self.assertEqual(mask + pixels, expected)
        # the keyboard (onboard) and the RAM stick with no output are unavailable, as sampled
        self.assertFalse(mask[list(LIGHTS).index('keyboard') // 8] & 1 << list(LIGHTS).index('keyboard') % 8)

    def test_feed_sends_layout_then_clock_then_frame_and_stops_sampled_frames(self):
        feed = LiveFeed(lambda: {}, lambda: {}, lambda: {}, lambda: {})
        feed.clients = 1
        self.assertTrue(feed.publish_frame({'revision': 'aaaaaaaa'}, {'frame': 3}, 'AQ=='))
        updates, _, _ = feed.wait(0, timeout=0)
        self.assertEqual([name for _, name, _ in updates], ['lighting-layout', 'lighting-clock', 'lighting'])
        self.assertTrue(feed.pushing())
        # an unchanged frame sends nothing new, not even its clock
        feed.publish_frame({'revision': 'aaaaaaaa'}, {'frame': 6}, 'AQ==')
        self.assertEqual(feed.wait(updates[-1][0], timeout=0)[0], [])

    def test_viewer_relays_engine_frames(self):
        telemetry = Telemetry()
        engine_api = api.Server(('127.0.0.1', 0), api.AppAPI(State(None), telemetry))
        threading.Thread(target=engine_api.serve_forever, args=(.05,), daemon=True).start()
        self.addCleanup(engine_api.server_close)
        self.addCleanup(engine_api.shutdown)
        stop = threading.Event()
        self.addCleanup(stop.set)

        def frames():
            number = 0
            while not stop.is_set():
                number += 1
                engine_frame(telemetry, number, number)
                stop.wait(.01)
        threading.Thread(target=frames, daemon=True).start()
        viewer = Server(('127.0.0.1', 0), f'http://127.0.0.1:{engine_api.server_port}', lighting_hz=50)
        self.addCleanup(viewer.server_close)
        got = []

        def publish(described, clock, frame):
            got.append((described, clock, frame))
            return len(got) < 5
        with patch.object(viewer, 'read_engine', return_value={'observed': {'engine': {'target_fps': 100}}}):
            viewer.push_frames(publish)
        numbers = [clock['frame'] for _, clock, _ in got]
        self.assertEqual([b - a for a, b in zip(numbers, numbers[1:])], [2, 2, 2, 2])
        described, clock, frame = got[-1]
        raw = base64.b64decode(frame)
        self.assertEqual(raw[0], 1)
        self.assertEqual(raw[1:5].hex(), described['revision'])
        self.assertEqual(len(raw), 5 + (len(described['devices']) + 7) // 8 + 3 * described['led_total'])
        self.assertEqual(json.loads(json.dumps(clock))['revision'], described['revision'])

    def test_engine_names_new_deck_stills_on_the_frame_stream(self):
        """The frame stream says which stills /v1/deck holds, at its start and the
        moment they change: their revision and nothing else."""
        telemetry = Telemetry()
        engine_api = api.Server(('127.0.0.1', 0), api.AppAPI(State(None), telemetry))
        threading.Thread(target=engine_api.serve_forever, args=(.05,), daemon=True).start()
        self.addCleanup(engine_api.server_close)
        self.addCleanup(engine_api.shutdown)
        connection = http.client.HTTPConnection('127.0.0.1', engine_api.server_port, timeout=3)
        self.addCleanup(connection.close)
        connection.request('GET', '/v1/lighting/frames?every=1')
        response = connection.getresponse()

        def events(until):
            """(event, data) pairs up to and including the first `until` event."""
            out, event = [], None
            while True:
                line = response.readline().rstrip(b'\n')
                if line.startswith(b'event: '):
                    event = line[7:].decode()
                elif line.startswith(b'data: '):
                    out.append((event, line[6:].decode()))
                    if event == until:
                        return out
        engine_frame(telemetry, 1, 1)
        first = events('frame')
        self.assertEqual([event for event, _ in first], ['lights', 'deck', 'frame'])
        self.assertEqual(first[1][1], telemetry.deck.summary()['revision'])
        engine_frame(telemetry, 2, 2)
        self.assertEqual([event for event, _ in events('frame')], ['frame'])       # unchanged: not said again
        with telemetry.deck._lock:
            telemetry.deck._answer = {**telemetry.deck._answer, 'revision': 'feedbeef'}
        engine_frame(telemetry, 3, 3)
        self.assertEqual(events('frame')[0], ('deck', 'feedbeef'))

    def test_viewer_sends_new_deck_stills_at_once(self):
        """A revision the frame stream names is fetched and sent on without waiting for
        the one-second look; the one already sent is not fetched again."""
        viewer = Server(('127.0.0.1', 0), 'http://127.0.0.1:9', lighting_hz=50)
        self.addCleanup(viewer.server_close)
        viewer.feed.clients = 1
        answer = {'revision': 'feedbeef', 'present': True, 'page': 'main', 'level': 1.0, 'keys': [None] * 12,
                  'names': [None] * 12, 'dials': {}}
        with patch.object(viewer, 'read_engine', return_value=answer) as read:
            viewer.deck_pushed('feedbeef')
            deadline = time.monotonic() + 2
            updates = []
            while not updates and time.monotonic() < deadline:
                updates, _, _ = viewer.feed.wait(0, timeout=.05)
            self.assertEqual([(name, value) for _, name, value in updates], [('deck', deck_event(answer))])
            read.assert_called_once_with('/v1/deck')
            viewer.deck_pushed('feedbeef')
            time.sleep(.1)
            read.assert_called_once_with('/v1/deck')
            self.assertEqual(viewer.feed.wait(updates[-1][0], timeout=0)[0], [])

    def test_engine_names_what_a_slave_makes_of_the_beat_on_the_frame_stream(self):
        """A PC that may lead slaves says, at the stream's start and whenever it changes,
        what a slave makes of the beat as it stands: `null` while it calls nobody."""
        telemetry, slaves = Telemetry(), leading.Slaves()
        engine_api = api.Server(('127.0.0.1', 0), api.AppAPI(State(None), telemetry, slaves=slaves))
        threading.Thread(target=engine_api.serve_forever, args=(.05,), daemon=True).start()
        self.addCleanup(engine_api.server_close)
        self.addCleanup(engine_api.shutdown)
        connection = http.client.HTTPConnection('127.0.0.1', engine_api.server_port, timeout=3)
        self.addCleanup(connection.close)
        connection.request('GET', '/v1/lighting/frames?every=1')
        response = connection.getresponse()

        def events(until):
            out, event = [], None
            while True:
                line = response.readline().rstrip(b'\n')
                if line.startswith(b'event: '):
                    event = line[7:].decode()
                elif line.startswith(b'data: '):
                    out.append((event, line[6:].decode()))
                    if event == until:
                        return out
        engine_frame(telemetry, 1, 1)
        first = events('frame')
        self.assertEqual([event for event, _ in first], ['lights', 'deck', 'beat', 'frame'])
        self.assertEqual(first[2][1], 'null')                           # it calls nobody
        engine_frame(telemetry, 2, 2)
        self.assertEqual([event for event, _ in events('frame')], ['frame'])       # unchanged: not said again
        # A slave is called and a beat goes out: said at once, as a slave would hold it.
        show = beat.ShowClock(lambda: beat.EPOCH + 1000.0, lambda: 50.0)
        settings = leading.settings_of(('ember', 49.0, 0.8, None, 0), show)
        slaves.update({'127.0.0.1': object()})
        slaves.heard(settings, show, 50.0)
        engine_frame(telemetry, 3, 3)
        said = events('frame')
        self.assertEqual([event for event, _ in said], ['beat', 'frame'])
        told = json.loads(said[0][1])
        self.assertEqual((told['ahead'], told['settings']['theme'], told['before'], told['came_from'], told['since']), (950.0, 'ember', None, 0.8, 1000.0))
        self.assertEqual(standing_of(told)['held'], (settings, None, 0.8, 1000.0))
        slaves.heard(settings, show, 50.25)                             # the same settings again: nothing new to say
        engine_frame(telemetry, 4, 4)
        self.assertEqual([event for event, _ in events('frame')], ['frame'])

    def test_viewer_draws_a_slaves_lights_from_the_beat_with_the_code_the_slave_runs(self):
        """machine-lighting: each hub one row as the keeper lights it, cut into the drawn
        devices, for the moment of this PC's own frame."""
        viewer = Server(('127.0.0.1', 0), 'http://127.0.0.1:9', lighting_hz=50)
        self.addCleanup(viewer.server_close)
        told = [{'name': '34CD-1', 'lights': 34}, {'name': '34CD-13', 'lights': 20}, {'name': '34CD-14', 'lights': 24},
                {'name': '34CD-25', 'lights': 0}, {'name': 'AB12-1', 'lights': 34}, {'name': 'AB12-2', 'lights': 8}]
        plan = lights_plan(told, {'34CD-1', '34CD-14', 'AB12-2'})       # the cooler and a fan are not placed: not drawn
        self.assertEqual((plan['hubs'], plan['devices']), ({'34CD': 78, 'AB12': 42}, [('34CD', 0, 34), ('34CD', 54, 24), ('AB12', 34, 8)]))
        self.assertEqual(len(plan['key']), 8)
        self.assertNotEqual(plan['key'], lights_plan(told, {'34CD-1', 'AB12-2'})['key'])
        self.assertEqual(viewer.machine_lighting(1000.0), {'machines': []})        # no beat known: nobody's lights are made up
        before = {'theme': 'beads', 'theme_at': 0.0, 'brightness': 0.5, 'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0}
        settings = dict(before, theme='ember', theme_at=1000.0, brightness=0.8)
        viewer.standing = standing_of(json.loads(json.dumps({'ahead': 950.0, 'settings': settings, 'before': before, 'came_from': 0.5, 'since': 1000.0})))
        viewer.machine_plans = (('1', plan),)
        slave = follow.Following()                                       # the slave itself, handed the same two beats
        slave.take(before, 900.0)
        slave.take(settings, 1000.0)
        for stopwatch in (50.1, 50.6, 53.0):                             # in the fade and the ease, in the fade, after both
            show = stopwatch + 950.0
            row_a, row_b = slave.frame(show, 78), slave.frame(show, 42)
            self.assertEqual(viewer.machine_lighting(stopwatch * 1000), {'machines': [{'machine': '1', 'key': plan['key'], 'rgb': base64.b64encode(
                row_a[:102] + row_a[162:234] + row_b[102:126]).decode()}]})
        self.assertNotEqual(viewer.machine_lighting(50100.0), viewer.machine_lighting(53000.0))
        viewer.standing = None                                           # this PC leads nobody any more
        self.assertEqual(viewer.machine_lighting(53000.0), {'machines': []})

    def test_viewer_draws_a_fade_a_new_theme_cut_into_as_the_slave_shows_it(self):
        """Beads chosen while firefly still faded in over ember: the slave fades firefly on under beads (follow.py),
        and the page draws the same, from what the app says of it: the ones before with their own 'before'."""
        viewer = Server(('127.0.0.1', 0), 'http://127.0.0.1:9', lighting_hz=50)
        self.addCleanup(viewer.server_close)
        plan = lights_plan([{'name': 'AB12-1', 'lights': 34}], {'AB12-1'})
        viewer.machine_plans = (('1', plan),)
        slave = follow.Following()
        ember = {'theme': 'ember', 'theme_at': 50.0, 'brightness': 0.8, 'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0}
        for theme, chosen in (('ember', 50.0), ('firefly', 1000.0), ('beads', 1001.0)):
            slave.take(dict(ember, theme=theme, theme_at=chosen), chosen + 0.05)
        settings, before, came_from, since = slave.held()
        self.assertEqual(before['before']['theme'], 'ember')
        said = {'ahead': 950.0, 'settings': settings, 'before': before, 'came_from': came_from, 'since': since}
        viewer.standing = standing_of(json.loads(json.dumps(said)))
        for stopwatch in (51.1, 51.4, 51.7, 53.0):                       # firefly fading in, both fading in, all faded
            (got,) = viewer.machine_lighting(stopwatch * 1000)['machines']
            self.assertEqual(base64.b64decode(got['rgb']), slave.frame(stopwatch + 950.0, 34), stopwatch)

    def test_viewer_draws_the_fans_time_warp_holds_on_the_themes_picture_as_the_slave_holds_them(self):
        """The settings' `warp_picture`: the fans a hub puts into Time Warp (the map's qx and
        lx) stand on the slave's picture of that show time; an RX, the cooler and its
        cap go on with the theme. Drawn before the make-up, as the eye sees such a fan."""
        viewer = Server(('127.0.0.1', 0), 'http://127.0.0.1:9', lighting_hz=50)
        self.addCleanup(viewer.server_close)
        told = [{'name': '34CD-1', 'kind': 'qx', 'lights': 34}, {'name': '34CD-13', 'kind': 'titan', 'lights': 20},
                {'name': '34CD-14', 'kind': 'cap', 'lights': 24}, {'name': '34CD-25', 'kind': 'other', 'lights': 0},
                {'name': 'AB12-2', 'kind': 'rx', 'lights': 8}, {'name': 'AB12-3', 'kind': 'lx', 'lights': 18},
                {'name': 'AB12-5', 'kind': 'lx', 'lights': 18}]
        plan = lights_plan(told, {device['name'] for device in told})
        self.assertEqual(plan['held'], {'34CD': ((0, 34),), 'AB12': ((8, 18), (26, 18))})
        self.assertEqual(lights_plan([{'name': '34CD-13', 'kind': 'titan', 'lights': 20}], {'34CD-13'})['held'], {})
        moving = {'theme': 'ember', 'theme_at': 900.0, 'brightness': 0.8, 'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0}
        settings = dict(moving, brightness=1.0, warp_picture=1000.0)
        viewer.standing = standing_of(json.loads(json.dumps({'ahead': 950.0, 'settings': settings, 'before': moving, 'came_from': 0.8, 'since': 1000.2})))
        viewer.machine_plans = (('1', plan),)
        slave = follow.Following()
        slave.take(moving, 900.0)
        slave.take(settings, 1000.2)
        frames = []
        for stopwatch in (50.3, 51.0, 58.0):
            show = stopwatch + 950.0
            row_a, row_b = slave.frame(show, 78, held=plan['held']['34CD']), slave.frame(show, 44, held=plan['held']['AB12'])
            (got,) = viewer.machine_lighting(stopwatch * 1000)['machines']
            self.assertEqual(base64.b64decode(got['rgb']), row_a + row_b)
            frames.append(row_a + row_b)
        taken = follow.picture(dict(moving, brightness=1.0), None, 1000.0, 78)
        for frame in frames:
            self.assertEqual(frame[:102], taken[:102])                   # the QX stands on the picture of show time 1000
            self.assertEqual(frame[3 * 86:3 * 122], frames[0][3 * 86:3 * 122])      # and so do the two LX
        self.assertNotEqual(frames[0][102:234], frames[2][102:234])      # the cooler and its cap go on
        self.assertNotEqual(frames[0][234:258], frames[2][234:258])      # and the RX, which no hub puts into Time Warp
        self.assertEqual(len(viewer.machine_stills), 2)                  # one picture a hub, made once

    def test_a_slave_with_a_look_is_drawn_through_the_code_it_lights_itself_by(self):
        """rows_of: each hub's row from the slave's own look on the map it told (rig.py),
        the same call its keeper makes, so the page shows what its real lights show."""
        class ByPlace:
            def __init__(self, lights):
                self.lights = lights

            def frame(self, t, devices=None):
                return [(10.0, 0.0, 0.0) if light.at is None else (0.0, 250.0, float(light.ring)) for light in self.lights
                        if devices is None or light.device in devices]

        viewer = Server(('127.0.0.1', 0), 'http://127.0.0.1:9', lighting_hz=50)
        self.addCleanup(viewer.server_close)
        told = {'case': '7000d', 'test': '', 'devices': [
            {'name': 'AB12-1', 'kind': 'qx', 'lights': 34, 'place': 'rear-1', 'facing': 'out', 'turn': 135, 'layer': 'outer'},
            {'name': 'AB12-2', 'kind': 'rx', 'lights': 8, 'place': None, 'facing': None, 'turn': None, 'layer': None},
            {'name': '7550-1', 'kind': 'aorus', 'lights': 5, 'place': None, 'facing': None, 'turn': None, 'layer': None}]}
        plan = lights_plan(told['devices'], {'AB12-1', 'AB12-2', '7550-1'})
        settings = {'theme': 'ember', 'theme_at': 0.0, 'brightness': 1.0, 'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0}
        viewer.standing = standing_of(json.loads(json.dumps({'ahead': 950.0, 'settings': settings, 'before': None, 'came_from': 1.0, 'since': 0.0})))
        with patch.object(rig, '_class', lambda theme: ByPlace if theme == 'ember' else None):
            plan['row_of'] = viewer.rows_of('1', told)
            self.assertEqual(set(plan['row_of']), {'AB12', '7550'})
            viewer.machine_plans = (('1', plan),)
            (got,) = viewer.machine_lighting(50_000.0)['machines']
            fan = bytes((0, 250, 0)) * 12 + bytes((0, 250, 1)) * 12 + bytes((0, 250, 2)) * 6 + bytes((0, 250, 3)) * 4
            self.assertEqual(base64.b64decode(got['rgb']), fan + bytes((10, 0, 0)) * 13)
            kept = viewer.machine_looks['1'][1]
            viewer.rows_of('1', told)
            self.assertIs(viewer.machine_looks['1'][1], kept)            # the same map: the looks are not made again
            viewer.rows_of('1', {**told, 'devices': told['devices'][:2]})
            self.assertIsNot(viewer.machine_looks['1'][1], kept)         # a map that changed: made again
        # A plan that was handed no look, and a hub's row that is not as long as its devices' lights: the plain picture.
        del plan['row_of']
        (plain,) = viewer.machine_lighting(50_000.0)['machines']
        slave = follow.Following()
        slave.take(settings, 0.0)
        self.assertEqual(base64.b64decode(plain['rgb']), slave.frame(1000.0, 42) + slave.frame(1000.0, 5))

    # The slave and the page, each with its own copy of the slave's looks.
    TOLD = {'case': '7000d', 'test': '', 'devices': [
        {'name': 'AB12-1', 'kind': 'qx', 'lights': 34, 'place': 'rear-1', 'facing': 'out', 'turn': 135, 'layer': 'outer'},
        {'name': 'AB12-2', 'kind': 'rx', 'lights': 8, 'place': None, 'facing': None, 'turn': None, 'layer': None}]}
    SETTINGS = {'theme': 'ember', 'theme_at': 0.0, 'brightness': 1.0, 'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0}

    def slave_and_page(self, look):
        """The slave's own copy of its looks, made as its keeper makes it (see_map, on its own
        map and what its hub found), and the page's, made here as the viewer makes it
        (rows_of, on the map this PC keeps of that PC): (what the slave's hub shows at a show
        time, what the page draws of it then, the viewer). Both maps say the same."""
        where = Path(self.enterContext(tempfile.TemporaryDirectory()))
        machine.write({'case': '7000d', 'devices': {'AB12-1': {'place': 'rear-1', 'facing': 'out', 'turn': 135, 'layer': 'outer'}}}, where)
        slave, hub = keeper.Keeper(where=where), SimpleNamespace(row=[('AB12-1', 34, 'qx'), ('AB12-2', 8, 'rx')])
        viewer = Server(('127.0.0.1', 0), 'http://127.0.0.1:9', lighting_hz=50)
        self.addCleanup(viewer.server_close)
        self.enterContext(patch.object(rig, '_class', lambda theme: look if theme == 'ember' else None))
        slave.see_map([hub])
        plan = lights_plan(self.TOLD['devices'], {'AB12-1', 'AB12-2'})
        plan['row_of'] = viewer.rows_of('1', self.TOLD)
        viewer.machine_plans = (('1', plan),)
        viewer.standing = standing_of(json.loads(json.dumps({'ahead': 500.0, 'settings': self.SETTINGS, 'before': None, 'came_from': 1.0,
                                                             'since': 0.0})))
        self.assertEqual(slave.looks.lights, viewer.machine_looks['1'][1].lights)        # the same lights: the same input
        self.assertIsNot(slave.looks, viewer.machine_looks['1'][1])
        following = follow.Following()
        following.take(self.SETTINGS, 0.0)

        def page(t):
            (got,) = viewer.machine_lighting((t - 500.0) * 1000)['machines']
            return base64.b64decode(got['rgb'])
        return (lambda t: following.frame(t, 42, hub.row_of)), page, viewer

    def test_a_slave_whose_look_gives_a_colour_it_cannot_show_is_drawn_as_it_shows_it(self):
        """The plain picture where the look gives a NaN, on the page as on the slave, and the
        look again after (rig.Machine.row checks every colour of every row). Were the NaN
        to reach follow.py, machine_lighting would raise, the frames' relay swallow it and
        the page's drawing of that PC stand still."""
        class Spoiled:
            def __init__(self, lights):
                self.lights = lights

            def frame(self, t, devices=None):
                row = [(0.0, 250.0, float(light.ring)) for light in self.lights if devices is None or light.device in devices]
                if 600.0 <= t < 601.0:
                    row[0] = (float('nan'), 250.0, 0.0)
                return row

        slave, page, _ = self.slave_and_page(Spoiled)
        plain = follow.Following()
        plain.take(self.SETTINGS, 0.0)
        for t in (300.0, 600.5, 640.0):
            self.assertEqual(page(t), slave(t), t)
            self.assertEqual(slave(t) == plain.frame(t, 42), t == 600.5, t)       # the plain picture in the gap, the look else

    def test_the_page_and_the_slave_fall_alike_whatever_each_drew_before(self):
        """The slave draws at the moments of its own hubs and the page at those of this PC's
        frames: what either draws at a show time never depends on what it drew before. The
        look here cannot draw for one second of show time: the slave drew a frame in it and
        the page did not, and both show the look again after it; and a copy the page makes
        anew a minute before that second shows the look there."""
        class Gap:
            def __init__(self, lights):
                self.lights = lights

            def frame(self, t, devices=None):
                if 600.0 <= t < 601.0:
                    raise ZeroDivisionError('a gap')
                return [(10.0, 0.0, 0.0) if light.at is None else (0.0, 250.0, float(light.ring)) for light in self.lights
                        if devices is None or light.device in devices]

        slave, page, viewer = self.slave_and_page(Gap)
        for t in (300.0, 600.5, 640.0):         # the slave's hub draws a frame in the gap
            slave(t)
        for t in (100.0, 700.0):                # the page does not
            page(t)
        for t in (100.0, 300.0, 600.5, 640.0, 700.0, 1000.0):
            self.assertEqual(page(t), slave(t), t)
        viewer.machine_looks.clear()            # the page makes its copy anew (the viewer restarted, the map changed)
        viewer.machine_plans[0][1]['row_of'] = viewer.rows_of('1', self.TOLD)
        for t in (539.0, 600.5, 700.0):
            self.assertEqual(page(t), slave(t), t)
        self.assertNotEqual(slave(539.0), slave(600.5))     # the look at 539, the plain picture in the gap

    def test_what_the_app_says_of_the_beat_is_rebuilt_field_by_field(self):
        good = {'ahead': 950.0, 'settings': {'theme': 'ember', 'theme_at': 1000.0, 'brightness': 0.8, 'warp': True, 'warp_colour': [0, 110, 255],
                                              'warp_turn': -2}, 'before': None, 'came_from': 0.8, 'since': 1000.0}
        self.assertEqual(standing_of(dict(good, more='x'))['held'][0], dict(good['settings'], warp_colour=(0, 110, 255), warp_picture=None))
        held = dict(good, settings=dict(good['settings'], warp=False, warp_picture=1234.5))       # the theme's picture, held
        self.assertEqual(standing_of(held)['held'][0]['warp_picture'], 1234.5)
        self.assertIsNone(standing_of(dict(good, settings=dict(good['settings'], warp_picture='soon'))))
        self.assertIsNone(standing_of(dict(good, settings=dict(good['settings'], warp_picture=float('nan')))))
        self.assertEqual(standing_of(dict(good, settings=dict(good['settings'], brightness=7)))['held'][0]['brightness'], 1.0)
        for bad in (None, [], 'beat', {}, dict(good, ahead='x'), dict(good, ahead=float('nan')), dict(good, since=float('inf')),
                    dict(good, settings=None), dict(good, settings=dict(good['settings'], warp_colour=[1, 2])),
                    dict(good, settings=dict(good['settings'], warp_colour='abc')), dict(good, before='ember'),
                    {key: value for key, value in good.items() if key != 'came_from'}):
            self.assertIsNone(standing_of(bad), bad)

    def test_engine_rejects_a_bad_rate(self):
        engine_api = api.Server(('127.0.0.1', 0), api.AppAPI(State(None), Telemetry()))
        threading.Thread(target=engine_api.serve_forever, args=(.05,), daemon=True).start()
        self.addCleanup(engine_api.server_close)
        self.addCleanup(engine_api.shutdown)
        import http.client
        connection = http.client.HTTPConnection('127.0.0.1', engine_api.server_port, timeout=2)
        connection.request('GET', '/v1/lighting/frames?every=0')
        self.assertEqual(connection.getresponse().status, 422)


if __name__ == '__main__':
    unittest.main()
