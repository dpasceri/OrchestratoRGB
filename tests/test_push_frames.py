"""The engine's pushed lighting frames: byte-identical to the sampled ones, no hardware."""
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

from orchestratorgb.engine import api, engine, keeper
from orchestratorgb.themes import rig
from orchestratorgb.link import beat, follow, leading
from orchestratorgb.map import machine
from orchestratorgb.page.fan_map import Server, lights_plan, standing_of
from orchestratorgb.map.linkmap import FAN_LEDS, STRAND_LEN
from orchestratorgb.map.lighting_layout import layout
from orchestratorgb.engine.state import LIGHTS, State
from orchestratorgb.engine.telemetry import Telemetry
from orchestratorgb.page.viewer_stream import LiveFeed, deck_event, lighting_frame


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


if __name__ == '__main__':
    unittest.main()
