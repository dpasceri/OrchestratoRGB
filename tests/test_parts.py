"""The app drives and lists only the parts this PC's config names (ledlab/parts.py).

docs/MULTI_MACHINE.md, "For anyone's PC": the capability is the same on every PC, and which
of it a PC has is its config's `parts`. A PC that names none starts, serves its API, lights
nothing and opens nothing; one that names some has exactly those; one that names them all has
them all, light for light.

Every device here is a recorder made in the test, and no worker that could reach a real one
is ever run: the app's workers are stand-ins, the engine's hub and peripherals are recorders,
the board's chip is tests/test_board.py's. The beat's worker is always a stand-in. The hub
of a PC that has `hubs` is the hub file's own made-up hub (tests/test_linkhub.py), stood
behind the hub file's way to one."""
import ast
import base64
import collections
import contextlib
import http.client
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest.mock import Mock, patch

from ledlab import (app, board, case_strip, cardfans, config, engine, fan_map, follow, it8297, keeper, linkhub, machine, parts, psu, rig,
                    schema)
from ledlab.api import AppAPI
from ledlab.lighting_layout import layout as lighting_layout
from ledlab.linkmap import FANS
from ledlab.state import LIGHTS, State
from ledlab.telemetry import Telemetry
from ledlab.viewer_stream import lighting_frame, lighting_state
from tests import sample
from tests.test_board import Clock, PacedChip, Until
from tests.test_keeper import degrees
from tests.test_linkhub import A_SPEEDS, B_SPEEDS, B_TEMPERATURES, HUB_A, HUB_B, SERIAL_A, SERIAL_B, MadeUpHub

ROOT = Path(__file__).resolve().parents[1]
# Every light as the API listed it and the stream carried it before the shelf was made
# (state.LIGHTS): the order is the stream's, and a reader decodes by it.
AS_EVER = [('fan-1', 34), ('fan-2', 34), ('fan-3', 18), ('fan-4', 34), ('fan-5', 18), ('fan-6', 34), ('fan-15', 34),
           ('fan-18', 34), ('fan-13', 34), ('fan-14', 18), ('fan-16', 18), ('fan-17', 18), ('keyboard', 146),
           ('deck-keys', 12), ('deck-rings', 8), ('deck-lcd', 1), ('mouse', 4), ('case-strip', 64), ('ram-0', 5),
           ('ram-1', 5), ('headset-stand', 9), ('mousepad', 3), ('board', 3)]
FAN_LIGHTS = [f'fan-{ch}' for ch in FANS]
DECK_LIGHTS = ['deck-keys', 'deck-rings', 'deck-lcd']
# the devices engine.run looks for, by the name each is made under, with every part
ENGINE_DEVICES = ['fans', 'keyboard', 'deck', 'mouse', 'headset-stand', 'mousepad']


def sample_config(tool):
    """SAMPLE_CONFIG as a checks' file writes it, read from its text: the file is not loaded."""
    tree = ast.parse((ROOT / 'tools' / 'verify' / tool).read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(target, 'id', None) == 'SAMPLE_CONFIG' for target in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f'{tool} has no SAMPLE_CONFIG')


class ShelfTests(unittest.TestCase):
    def test_every_part_named_is_every_light_as_ever_in_the_same_order(self):
        self.assertEqual(list(LIGHTS.items()), AS_EVER)
        self.assertEqual(list(parts.lights(parts.NAMES).items()), AS_EVER)
        self.assertEqual(list(parts.lights().items()), AS_EVER)

    def test_a_light_is_brought_by_one_part(self):
        brought = [light for part in parts.SHELF.values() for light in part.lights]
        self.assertEqual(len(brought), len(set(brought)))
        self.assertEqual(set(brought), set(LIGHTS))

    def test_the_lights_of_some_parts_are_in_the_shelfs_order_whatever_order_they_are_named_in(self):
        self.assertEqual(parts.lights(()), {})
        self.assertEqual(list(parts.lights(['deck'])), DECK_LIGHTS)
        self.assertEqual(list(parts.lights(['board', 'keyboard', 'deck'])), ['keyboard', *DECK_LIGHTS, 'board'])
        self.assertEqual(parts.lights(['power-supply', 'card-fans', 'hubs']), {})       # they bring no light of the shelf's

    def test_named_keeps_the_shelfs_own_each_once(self):
        self.assertEqual(parts.named(['mouse', 'keyboard', 'mouse', 'a-toaster']), ('keyboard', 'mouse'))
        self.assertEqual(parts.named([]), ())

    def test_one_name_by_itself_is_that_part_and_not_every_part_whose_name_is_in_it(self):
        self.assertEqual(parts.named('keyboard'), ('keyboard',))                # 'board' is in the word, and is another part
        self.assertEqual(parts.named(iter(['mouse', 'keyboard'])), ('keyboard', 'mouse'))      # names that can be read once
        self.assertEqual(list(parts.lights('keyboard')), ['keyboard'])
        self.assertEqual(list(State(None, 'keyboard').lights), ['keyboard'])
        self.assertEqual((list(Telemetry('keyboard').lights), Telemetry('keyboard').psu), (['keyboard'], False))

    def test_every_part_says_what_it_is_in_a_line(self):
        for name, part in parts.SHELF.items():
            self.assertTrue(part.says and '\n' not in part.says, name)

    def test_the_made_up_pcs_of_the_tests_and_the_checks_name_every_part_but_hubs(self):
        """Every part but `hubs`: twelve fans are lit by `twelve-fans`, and
        one hub is never driven two ways. The PCs that have `hubs` are made up apart
        (tools/verify/fakes.py, PCS)."""
        first = [name for name in parts.NAMES if name != 'hubs']
        self.assertEqual(sample.PARTS, first)
        for tool in ('regress.py', 'fakes.py'):
            self.assertEqual(sample_config(tool)['parts'], first, tool)

    def test_hubs_is_the_last_part_and_brings_none_of_the_shelfs_lights(self):
        self.assertEqual(parts.NAMES[-1], 'hubs')
        self.assertEqual(parts.SHELF['hubs'].lights, {})
        self.assertEqual(list(parts.lights(['keyboard', 'hubs'])), ['keyboard'])
        self.assertIn('twelve-fans', parts.SHELF['hubs'].says)


class ConfigTests(unittest.TestCase):
    """`parts` in a PC's config.json: checked like every part of that file."""

    def test_none_named_is_none(self):
        for nothing in ({}, {'parts': []}):
            said, faults = config.check(nothing)
            self.assertEqual((said['parts'], faults), ((), []))

    def test_every_part_a_pc_can_have_may_be_named_and_comes_back_in_the_shelfs_order(self):
        said, faults = config.check({'parts': list(reversed(sample.PARTS))})
        self.assertEqual((said['parts'], faults), (tuple(sample.PARTS), []))
        said, faults = config.check({'parts': ['deck', 'keyboard']})
        self.assertEqual((said['parts'], faults), (('keyboard', 'deck'), []))
        every_other = [name for name in parts.NAMES if name != 'twelve-fans']     # with hubs in the fans' place
        said, faults = config.check({'parts': list(reversed(every_other))})
        self.assertEqual((said['parts'], faults), (tuple(every_other), []))

    def test_hubs_beside_twelve_fans_is_said_in_words_and_hubs_is_left_out(self):
        """One hub cannot be driven two ways. A config with `twelve-fans` can never lose its fans
        to this: whatever else is named, and in whatever order, `twelve-fans` stands."""
        for names in (['hubs', 'twelve-fans'], ['twelve-fans', 'hubs'], list(parts.NAMES), list(reversed(parts.NAMES)),
                      ['hubs', 'keyboard', 'twelve-fans', 'hubs']):
            said, faults = config.check({'parts': names})
            self.assertEqual(said['parts'], tuple(name for name in parts.NAMES if name in names and name != 'hubs'), names)
            self.assertIn('twelve-fans', said['parts'])
            mine = [fault for fault in faults if 'two ways' in fault]
            self.assertEqual(len(mine), 1, faults)
            self.assertTrue(mine[0].startswith('parts: hubs and twelve-fans are both named'), mine)
            self.assertIn('hubs is left out', mine[0])
            self.assertNotIn('\n', mine[0])
        for names in (['hubs'], ['keyboard', 'hubs'], ['hubs', 'power-supply', 'mouse']):      # without the fans it is no fault
            said, faults = config.check({'parts': names})
            self.assertEqual((said['parts'], faults), (parts.named(names), []), names)

    def test_the_command_says_it_and_ends_badly(self):
        with tempfile.TemporaryDirectory() as folder:
            self.addCleanup(config.use, None)
            config.use(folder)
            (Path(folder) / 'config.json').write_text(json.dumps({'parts': [*sample.PARTS, 'hubs']}))
            lines = []
            self.assertEqual(config.main(['check'], lines.append), 1)
            self.assertEqual(len([line for line in lines if 'one hub cannot be driven two ways' in line]), 1, lines)
            self.assertTrue(lines[-1].endswith(': 1 wrong'), lines)
            self.assertEqual(config.read()[0]['parts'], tuple(sample.PARTS))

    def test_a_name_the_shelf_has_not_is_said_and_left_out_and_the_others_stand(self):
        for wrong in ('fans', 'Keyboard', '', 5, None, True, ['keyboard'], {'keyboard': True}, 'key\nboard'):
            said, faults = config.check({'parts': ['deck', wrong, 'mouse']})
            self.assertEqual(said['parts'], ('deck', 'mouse'), wrong)
            self.assertEqual(len(faults), 1, wrong)
            self.assertTrue(faults[0].startswith('parts: '), faults)
            self.assertNotIn('\n', faults[0])
        said, faults = config.check({'parts': ['keyboard'], 'night': 'noon'})     # another part's fault is its own
        self.assertEqual((said['parts'], len(faults)), (('keyboard',), 1))

    def test_a_name_twice_is_said_and_taken_once(self):
        said, faults = config.check({'parts': ['deck', 'deck']})
        self.assertEqual((said['parts'], len(faults)), (('deck',), 1))

    def test_what_is_no_list_names_none(self):
        for wrong in ('keyboard', {'keyboard': True}, 3, True, None):
            said, faults = config.check({'parts': wrong})
            self.assertEqual((said['parts'], len(faults)), ((), 1), wrong)

    def test_a_file_with_every_part_checks_right_and_the_command_says_them(self):
        with tempfile.TemporaryDirectory() as folder:
            self.addCleanup(config.use, None)
            config.use(folder)
            (Path(folder) / 'config.json').write_text(json.dumps({'parts': sample.PARTS}))
            lines = []
            self.assertEqual(config.main(['check'], lines.append), 0)
            self.assertEqual([line for line in lines if 'lights nothing' in line], [])
            self.assertTrue(lines[-1].endswith(': right'), lines)
            self.assertEqual(config.read()[0]['parts'], tuple(sample.PARTS))
            lines.clear()
            self.assertEqual(config.main([], lines.append), 0)
            self.assertIn('parts: ' + ', '.join(sample.PARTS), lines)
            (Path(folder) / 'config.json').write_text('{"night": false}')
            lines.clear()
            self.assertEqual(config.main([], lines.append), 0)
            self.assertTrue(lines[-2].startswith('parts: none'), lines)
            lines.clear()
            self.assertEqual(config.main(['check'], lines.append), 0)       # right, and said all the same
            self.assertEqual(len([line for line in lines if 'lights nothing' in line]), 1, lines)
            self.assertTrue(lines[-1].endswith(': right'), lines)

    def test_a_file_that_cannot_be_read_names_no_parts_and_says_so(self):
        with tempfile.TemporaryDirectory() as folder:
            self.addCleanup(config.use, None)
            config.use(folder)
            (Path(folder) / 'config.json').write_text('{"parts": ["keyboard"], "night": {"from": "22:30" "to": "09:00"}}')
            said, faults = config.read()
            self.assertEqual(said['parts'], ())
            self.assertEqual(len(faults), 1)
            self.assertIn('not JSON', faults[0])
            lines = []
            self.assertEqual(config.main(['check'], lines.append), 1)


class StateTests(unittest.TestCase):
    def test_not_told_it_has_every_part_and_told_none_it_has_none(self):
        self.assertEqual((State(None).parts, State(None).lights), (parts.NAMES, LIGHTS))
        bare = State(None, parts=())
        self.assertEqual((bare.parts, bare.lights), ((), {}))
        self.assertEqual(list(State(None, ['deck', 'keyboard', 'a-toaster']).lights), ['keyboard', *DECK_LIGHTS])

    def test_a_light_that_is_not_this_pcs_is_one_it_does_not_know(self):
        state = State(None, ['keyboard', 'deck'])
        state.lighting({'keyboard': {'mode': 'solid', 'color': [1, 2, 3]}, 'deck-rings': {'mode': 'off'}})
        for light in ('mouse', 'fan-1', 'ram-0', 'board', 'case-strip', 'a-toaster'):
            with self.subTest(light=light), self.assertRaises(KeyError):
                state.lighting({light: {'mode': 'off'}})
        before = state.snapshot()
        with self.assertRaises(KeyError):                           # a batch is taken whole or not at all
            state.lighting({'keyboard': {'mode': 'off'}, 'mouse': {'mode': 'off'}})
        self.assertEqual(state.snapshot(), before)
        with self.assertRaises(KeyError):
            state.fan('fan-1', {'percent': 40})
        self.assertEqual(state.fan(None, {'percent': 40})['fan_percent'], 40)      # the number is kept; no fan is this PC's
        self.assertEqual(state.fan(None, {'profile': 'Quiet'})['fans'], {})

    def test_with_no_parts_nothing_can_be_set_for_any_light(self):
        state = State(None, ())
        for light in LIGHTS:
            with self.subTest(light=light), self.assertRaises(KeyError):
                state.lighting({light: {'mode': 'off'}})
        self.assertEqual(state.controls({'scene': 'ember', 'brightness_percent': 40})['scene'], 'ember')

    def test_what_was_saved_for_a_light_of_another_part_stays_in_the_file_and_loads(self):
        """A PC that had more parts once: its settings load, the API is told nothing of
        the lights it has no more, and the file keeps their settings for the day it has
        them again."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'settings.json'
            whole = State(path)
            whole.lighting({'mouse': {'mode': 'solid', 'color': [9, 8, 7]}, 'ram-0': {'mode': 'off'},
                            'keyboard': {'mode': 'solid', 'color': [1, 1, 1]}})
            whole.fan('fan-13', {'percent': 45})
            kept = json.loads(path.read_text())

            fewer = State(path, ['keyboard'])
            self.assertEqual(json.loads(path.read_text()), kept)            # loading rewrote it as it was
            self.assertEqual(set(fewer.snapshot()['lighting']), {'keyboard'})
            self.assertEqual(fewer.snapshot()['fans'], {})
            told = fewer.lighting({'keyboard': {'mode': 'off'}})
            self.assertEqual(set(told['lighting']), {'keyboard'})
            self.assertEqual(set(fewer.controls({'brightness_percent': 30})['lighting']), {'keyboard'})
            self.assertEqual(set(fewer.dial(way='sync')['lighting']), {'keyboard'})
            # a command for all of this PC's fans, which has none, moves its number and
            # leaves what is kept for the fans of the part it has not
            self.assertEqual(fewer.controls({'fan_percent': 60})['fans'], {})
            self.assertEqual(fewer.dial(number=35)['fans'], {})
            self.assertEqual(fewer.fan(None, {'percent': 70})['fans'], {})
            self.assertEqual(fewer.fan(None, {'profile': 'Quiet'})['fans'], {})
            self.assertEqual(fewer.snapshot()['fan_percent'], 70)
            after = json.loads(path.read_text())
            self.assertEqual(after['lighting']['mouse'], kept['lighting']['mouse'])
            self.assertEqual(after['lighting']['ram-0'], kept['lighting']['ram-0'])
            self.assertEqual(after['fans'], kept['fans'])
            self.assertEqual(after['lighting']['keyboard']['mode'], 'off')

            self.assertEqual(State(path, ()).snapshot()['lighting'], {})    # a PC with none still loads them
            whole = State(path)                                             # the parts are back: so are their settings
            again = whole.snapshot()
            self.assertEqual(again['lighting']['mouse'], {'mode': 'solid', 'color': [9, 8, 7], 'brightness_percent': 100})
            self.assertEqual(again['fans'], {'fan-13': {'percent': 45}})
            self.assertEqual(whole.controls({'fan_percent': 50})['fans'], {})       # and there one command for all is for all, as ever
            self.assertEqual(json.loads(path.read_text())['fans'], {})


class ApiTests(unittest.TestCase):
    def api(self, names):
        state = State(None, names)
        return AppAPI(state, Telemetry(state.parts), hardware=False)

    def test_the_api_lists_this_pcs_lights_and_no_other(self):
        api = self.api(['keyboard', 'deck'])
        self.assertEqual(list(api.dispatch('GET', '/v1/lighting')[1]), ['keyboard', *DECK_LIGHTS])
        self.assertEqual([d['id'] for d in api.dispatch('GET', '/v1/devices')[1]['devices']], ['keyboard', *DECK_LIGHTS])
        self.assertEqual(api.dispatch('GET', '/v1/lighting/keyboard')[1]['led_count'], 146)
        self.assertEqual(api.dispatch('GET', '/v1/state')[1]['parts'], ['keyboard', 'deck'])
        for light in ('mouse', 'fan-1', 'a-toaster'):
            with self.subTest(light=light):
                with self.assertRaises(KeyError):
                    api.dispatch('GET', f'/v1/lighting/{light}')
                with self.assertRaises(KeyError):
                    api.dispatch('PUT', f'/v1/lighting/{light}', {'mode': 'off'})
                with self.assertRaises(KeyError):
                    api.dispatch('GET', f'/v1/devices/{light}')
        with self.assertRaises(KeyError):
            api.dispatch('PUT', '/v1/fans/fan-1', {'percent': 40})

    def test_with_no_parts_the_api_answers_and_lists_nothing(self):
        api = self.api(())
        self.assertEqual(api.dispatch('GET', '/v1/lighting'), (200, {}))
        self.assertEqual(api.dispatch('GET', '/v1/devices'), (200, {'devices': []}))
        self.assertEqual(api.dispatch('GET', '/v1/fans'), (200, {'devices': []}))
        self.assertEqual(api.dispatch('GET', '/v1/state')[1]['parts'], [])
        self.assertEqual(api.dispatch('GET', '/health')[0], 200)
        self.assertEqual(api.dispatch('PUT', '/v1/controls', {'scene': 'ember'})[0], 202)

    def test_the_power_supply_is_a_device_only_where_the_pc_has_one(self):
        ids = lambda names: [d['id'] for d in self.api(names).dispatch('GET', '/v1/devices')[1]['devices']]
        self.assertEqual(ids(['keyboard', 'power-supply']), ['keyboard', 'psu'])
        self.assertEqual(ids(['twelve-fans']), FAN_LIGHTS)
        self.assertIn('psu', [d['id'] for d in Telemetry().devices(State(None).snapshot())])     # not told: every part

    def test_a_fan_profile_is_refused_on_every_pc_and_none_is_listed(self):
        """A profile is a fan curve a hub service keeps. The app sets the fans' speeds on their hub itself
        and keeps no curves: no program is asked for one, there is none to name, and none is listed."""
        for names in (['keyboard'], ['twelve-fans']):
            state = State(None, names)
            api = AppAPI(state, Telemetry(state.parts), hardware=True)
            with patch('urllib.request.urlopen', side_effect=AssertionError('something was asked over the network')):
                with self.assertRaises(ValueError):
                    api.dispatch('PUT', '/v1/fans', {'profile': 'Quiet'})
                self.assertEqual(api.dispatch('GET', '/v1/fan-profiles'), (200, {'profiles': []}))
            self.assertEqual(state.snapshot()['fans'], {})

    def test_the_api_document_names_this_pcs_lights(self):
        whole = schema.document()
        self.assertEqual(whole, schema.document(LIGHTS))
        self.assertEqual(whole['paths']['/v1/lighting/{id}']['get']['parameters'][0]['schema']['enum'], list(LIGHTS))
        mine = self.api(['twelve-fans', 'mouse']).dispatch('GET', '/openapi.json')[1]
        self.assertEqual(mine['paths']['/v1/lighting/{id}']['get']['parameters'][0]['schema']['enum'], [*FAN_LIGHTS, 'mouse'])
        self.assertEqual(mine['paths']['/v1/fans/{id}']['put']['parameters'][0]['schema']['enum'], FAN_LIGHTS)
        self.assertEqual(list(mine['paths']), list(whole['paths']))


class Device:
    """What engine.run makes for a device it looks for, standing in for engine.Hub and
    engine.Peripheral: never there, and written down when made."""
    made = []

    def __init__(self, name, opener=None):
        self.name, self.opening, self.reason, self.client, self.connections = name, None, None, None, 0
        Device.made.append(name)

    def poll(self, now, wanted=True):
        return False

    def healthy(self):
        return False

    def close(self, restore):
        pass


def engine_frames(state, frames=60, fps=None, took=None):
    """engine.run for `frames` frames of made-up time over recorders: (the devices it looked
    for, the lights it reported, what else it started, its telemetry). `fps`: a rate asked
    for, as --fps asks. `took`, a list: the made-up seconds the frames took are added to it."""
    clock, started, telemetry = [1000.0], [], Telemetry(state.parts)
    Device.made = []

    class Stop:
        waits = 0

        def is_set(self):
            return self.waits >= frames

        def wait(self, delay):
            clock[0] += delay
            self.waits += 1
            return False

    class Rest:                                 # no part's: it watches the screen saver on any PC (monitor.ScreenRest)
        def __init__(self, *args):
            pass

        def start(self):
            pass

    def bank():
        started.append('the deck\'s pictures')
        return 'bank'
    ticking = types.SimpleNamespace(monotonic=lambda: clock[0], perf_counter=lambda: clock[0], time=lambda: clock[0],
                                    sleep=lambda seconds: None)
    with patch.object(engine, 'time', ticking), patch.object(engine, 'Peripheral', Device), \
            patch.object(engine, 'Hub', lambda: Device('fans')), patch.object(engine.deck_icons, 'IconBank', bank), \
            patch.object(engine.timewarp, 'Link'), patch.object(engine.monitormod, 'ScreenRest', Rest), \
            contextlib.redirect_stdout(io.StringIO()):
        engine.run(state, telemetry, Stop(), fps)
    if took is not None:
        took.append(clock[0] - 1000.0)
    return Device.made, list(telemetry.data['outputs']), started, telemetry


class EngineTests(unittest.TestCase):
    """engine.run looks for, and reports, the devices of this PC's parts and no other."""

    def test_with_no_parts_the_engine_runs_and_looks_for_no_device(self):
        devices, lit, started, telemetry = engine_frames(State(None, ()))
        self.assertEqual((devices, lit, started), ([], [], []))
        self.assertGreater(telemetry.data['engine']['frames'], 0)       # the show goes on: the beat reads what plays
        self.assertEqual(telemetry.playing[0], 'beads')

    def test_with_none_of_its_own_lights_the_loop_goes_round_a_few_times_a_second_and_still_says_what_plays(self):
        """Nothing it draws is sent anywhere on such a PC; what it says is played is read
        at a beat's pace (the beat to the slaves, a keeper of the PC's own hubs)."""
        self.assertEqual(engine.IDLE_FPS, 4)
        for names in ((), ['ram'], ['case-strip', 'board'], ['power-supply', 'card-fans'], ['ram', 'case-strip', 'board']):
            with self.subTest(parts=names):
                took = []
                devices, lit, _, telemetry = engine_frames(State(None, names), frames=40, took=took)
                self.assertEqual((devices, lit), ([], []))
                self.assertEqual(telemetry.data['engine']['target_fps'], engine.IDLE_FPS)
                self.assertAlmostEqual(took[0], 40 / engine.IDLE_FPS, places=6)     # forty frames in ten seconds
                self.assertEqual(telemetry.playing[0], 'beads')                     # what is played is said all the same
                self.assertEqual(telemetry.playing[1], 1000.0)                      # and when it was chosen: at the first frame

    def test_with_any_light_of_its_own_the_loop_is_as_fast_as_ever(self):
        for names in (['keyboard'], ['mouse'], ['headset-stand'], ['mousepad'], ['deck'], ['twelve-fans'], ['ram', 'mousepad'], None):
            with self.subTest(parts=names):
                took = []
                _, _, _, telemetry = engine_frames(State(None, names), frames=72, took=took)
                # the twelve fans' hub takes a frame every 10 ms; a PC without them has the rate it always had
                rate = engine.PACED_FPS if names is None or 'twelve-fans' in names else engine.FPS
                self.assertEqual(telemetry.data['engine']['target_fps'], rate)
                self.assertAlmostEqual(took[0], 72 / rate, places=6)

    def test_a_rate_that_was_asked_for_is_kept_on_any_pc(self):
        for names in ((), ['keyboard']):
            took = []
            _, _, _, telemetry = engine_frames(State(None, names), frames=40, fps=20, took=took)
            self.assertEqual(telemetry.data['engine']['target_fps'], 20)
            self.assertAlmostEqual(took[0], 2.0, places=6)

    def test_one_part_is_one_device(self):
        for name, device, lights in (('keyboard', 'keyboard', ['keyboard']), ('mouse', 'mouse', ['mouse']),
                                     ('headset-stand', 'headset-stand', ['headset-stand']),
                                     ('mousepad', 'mousepad', ['mousepad']), ('twelve-fans', 'fans', FAN_LIGHTS)):
            with self.subTest(part=name):
                devices, lit, started, _ = engine_frames(State(None, [name]))
                self.assertEqual((devices, lit, started), ([device], lights, []))

    def test_the_deck_brings_its_pictures(self):
        devices, lit, started, _ = engine_frames(State(None, ['deck']))
        self.assertEqual((devices, lit, started), (['deck'], DECK_LIGHTS, ["the deck's pictures"]))

    def test_two_parts_are_two_devices_and_what_the_engine_does_not_drive_is_not_its_to_report(self):
        devices, lit, _, _ = engine_frames(State(None, ['twelve-fans', 'deck', 'ram', 'case-strip', 'board', 'power-supply']))
        self.assertEqual((devices, lit), (['fans', 'deck'], [*FAN_LIGHTS, *DECK_LIGHTS]))

    def test_every_part_is_every_device_as_ever(self):
        devices, lit, started, _ = engine_frames(State(None))
        self.assertEqual(devices, ENGINE_DEVICES)
        self.assertEqual(lit, [light for light, _ in AS_EVER if light not in ('case-strip', 'ram-0', 'ram-1', 'board')])
        self.assertEqual(started, ["the deck's pictures"])

    def test_the_monitors_rest_is_no_parts_and_watches_on_every_pc(self):
        """It opens no device: it reads the screen saver's lock, and sleeps the monitor
        once that has shown for half an hour (AGENTS.md, "The screen saver")."""
        for names in ((), ['keyboard'], None):
            watches = []

            class Rest:
                def __init__(self, screensaver, monitor, stop):
                    watches.append((screensaver, monitor))

                def start(self):
                    watches.append('started')

            class Stop:
                def is_set(self):
                    return True

                def wait(self, delay):
                    return True
            with patch.object(engine, 'Peripheral', Device), patch.object(engine, 'Hub', lambda: Device('fans')), \
                    patch.object(engine.deck_icons, 'IconBank', lambda: 'bank'), patch.object(engine.timewarp, 'Link'), \
                    patch.object(engine.monitormod, 'ScreenRest', Rest), contextlib.redirect_stdout(io.StringIO()):
                engine.run(State(None, names), Telemetry(), Stop())
            self.assertEqual((len(watches), watches[-1]), (2, 'started'), names)

    def test_a_device_that_is_not_here_is_never_opened_and_takes_nothing(self):
        gone = engine.NotHere()
        self.assertFalse(gone.poll(0.0) or gone.poll(99.0, wanted=False) or gone.healthy())
        self.assertEqual((gone.opening, gone.client, gone.reason, gone.connections), (None, None, None, 0))
        gone.close(restore=True)
        self.assertFalse(hasattr(gone, 'submit') or hasattr(gone, 'send'))


class StripTests(unittest.TestCase):
    """The board chip's worker writes the share of the chip that is this PC's."""

    def run_worker(self, names, seconds=70.0):
        clock, chips = Clock(), []
        state, telemetry = State(None, names), Telemetry()

        def chip(*_, **__):
            chips.append(PacedChip(clock))
            return chips[-1]
        with patch.object(case_strip, 'IT8297', chip), patch.object(case_strip, 'time', clock), \
                patch.object(board, 'time', clock), patch.object(case_strip, 'night_now', return_value=False), \
                patch('builtins.print') as said:
            case_strip.run(Until(clock, clock.now + seconds), state, telemetry)
        calls = [call for chip in chips for call in chip.calls]
        return calls, telemetry.outputs(), [line.args[0] for line in said.call_args_list]

    @staticmethod
    def strip_writes(calls):
        return [name for name, args, _ in calls
                if name in ('strip_data', 'builtin_mask', 'set_led_counts')
                or (name in ('effect', 'colorcycle') and args[0] == it8297.HDR_STRIP)
                or (name == 'apply' and args and args[0] == 1 << it8297.HDR_STRIP)]

    @staticmethod
    def board_writes(calls):
        return [name for name, args, _ in calls
                if name in ('clear_slots', 'beat')
                or (name in ('effect', 'colorcycle') and args[0] in it8297.BOARD_SLOTS)
                or (name == 'apply' and (not args or args[0] != 1 << it8297.HDR_STRIP))]

    def test_both_parts_are_both_shares_as_ever(self):
        calls, outputs, said = self.run_worker(['case-strip', 'board'])
        self.assertTrue(self.strip_writes(calls) and self.board_writes(calls))
        self.assertEqual({light: outputs[light]['status'] for light in outputs}, {'case-strip': 'ok', 'board': 'ok'})
        self.assertEqual(said[0], 'strip claimed — the register is computing (board lights claimed)')
        self.assertEqual(said[-1], "stopped — strip and board lights back on the chip's own cycle")

    def test_a_pc_with_the_strip_alone_never_writes_the_boards_sections(self):
        calls, outputs, said = self.run_worker(['case-strip'])
        self.assertTrue(self.strip_writes(calls))
        self.assertEqual(self.board_writes(calls), [])
        self.assertEqual(list(outputs), ['case-strip'])
        self.assertIn("not this PC's", said[0])

    def test_a_pc_with_the_boards_lights_alone_never_writes_the_strip(self):
        calls, outputs, said = self.run_worker(['board'])
        self.assertEqual(self.strip_writes(calls), [])
        self.assertTrue(self.board_writes(calls))
        self.assertEqual(list(outputs), ['board'])
        self.assertEqual(outputs['board']['status'], 'ok')
        self.assertIn('no strip', said[0])
        # the sections are still sent again once a minute, the strip's minute or not (board.Board.forget)
        effects = [args[0] for name, args, _ in calls if name == 'effect' and args[0] in it8297.BOARD_SLOTS]
        self.assertGreaterEqual(len(effects), 2 * len(it8297.BOARD_SLOTS))


class ListenerTests(unittest.TestCase):
    def test_what_the_hub_said_is_told_with_no_file_where_no_power_supply_is_this_pcs(self):
        """psu.run with no file to keep: the fans' sensors and the frames are still told,
        nothing is written and nothing is said of a power supply."""
        told = {'sensors': [], 'frames': []}
        clock = [50.0]

        class Stop:
            def is_set(self):
                return len(told['frames']) >= 3

            def wait(self, seconds):
                clock[0] += seconds
                return False
        heard = psu.Heard(clock=lambda: clock[0])
        fan = types.SimpleNamespace(supply=False)
        heard.taken('7A00...0041', [fan] * 12)
        heard.read({linkhub.SPEEDS: {1: 900, 2: None}}, 50.0)
        frames = iter((0, 93, 95))
        with patch.object(psu, 'atomic_json') as kept, patch('builtins.print') as said:
            psu.run(Stop(), heard, None, told['sensors'].append, told['frames'].append, None, lambda: next(frames))
        self.assertEqual(told['frames'], [None, 93.0, 95.0])             # frames a second, from the count since it last asked
        self.assertEqual(told['sensors'][0]['1']['rpm']['value'], 900)
        self.assertEqual(told['sensors'][0]['2']['rpm']['status'], 'unavailable')
        kept.assert_not_called()
        said.assert_not_called()

    def test_the_power_supplys_file_is_kept_whatever_holds_the_hub_and_says_why_there_are_no_watts(self):
        clock, kept_at = [50.0], Path(self.enterContext(tempfile.TemporaryDirectory())) / 'psu' / 'telemetry.json'

        class Stop:
            def __init__(self):
                self.looks = 0

            def is_set(self):
                self.looks += 1
                return self.looks > 2

            def wait(self, seconds):
                clock[0] += seconds
        told = []
        with patch('builtins.print') as said:
            psu.run(Stop(), psu.Heard(clock=lambda: clock[0]), told.append, None, None, kept_at)
        kept = json.loads(kept_at.read_text())
        self.assertEqual((kept['status'], kept['output_watts'], kept['hub_serial']), ('unavailable', None, None))
        self.assertIn("The app does not hold the fans' hub", kept['reason'])
        self.assertEqual(kept_at.stat().st_mode & 0o777, 0o644)
        self.assertEqual(len(told), 2)
        self.assertEqual(said.call_count, 1)                            # said once, and again only when it changes


class ViewerTests(unittest.TestCase):
    """The viewer's Python on a PC with fewer parts: what belongs to a part the PC has not is
    not there. Its server is made here and never serves; the engine is an answer made up here."""

    def server(self, **more):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        made = fan_map.Server(('127.0.0.1', 0), 'http://127.0.0.1:27600', layout_path=folder / 'layout.json',
                              display_path=folder / 'displays.json', sizes_path=folder / 'sizes.json', **more)
        self.addCleanup(made.server_close)
        return made

    @staticmethod
    def engine_says(answer):
        return patch('ledlab.fan_map.urlopen', lambda request, **_: io.BytesIO(json.dumps(answer).encode()))

    def test_until_the_engine_has_answered_the_layout_holds_the_lights_the_viewer_was_handed(self):
        with patch('ledlab.fan_map.urlopen', side_effect=OSError('offline')):
            self.assertEqual(self.server().read_lighting()[1], lighting_layout(tuple(LIGHTS.items())))     # handed none: every light
            few = self.server(lights=tuple(parts.lights(['keyboard', 'mouse']).items()))
            lighting, layout = few.read_lighting()
            self.assertEqual((lighting, [device['id'] for device in layout['devices']]), ({}, ['keyboard', 'mouse']))

    def test_a_pc_with_no_lit_part_has_a_layout_of_no_light_and_a_frame_of_none(self):
        none = self.server(lights=())
        with self.engine_says({}):                          # what the engine answers for GET /v1/lighting there
            lighting, layout = none.read_lighting()
        self.assertEqual((lighting, layout['devices'], layout['led_total']), ({}, [], 0))
        self.assertEqual(lighting_state(layout, lighting)['devices'], {})
        frame = base64.b64decode(lighting_frame(layout, lighting), validate=True)
        self.assertEqual(frame, bytes([1]) + bytes.fromhex(layout['revision']))     # the version, the revision, no light

    def test_the_engines_own_word_on_its_lights_takes_the_place_of_what_was_handed(self):
        viewer = self.server(lights=())
        said = {'keyboard': {'id': 'keyboard', 'led_count': 146, 'desired': {'mode': 'scene'},
                             'observed': {'status': 'unavailable', 'rendered_colors': None}}}
        with self.engine_says(said):
            _, layout = viewer.read_lighting()
        self.assertEqual([(device['id'], device['led_count']) for device in layout['devices']], [('keyboard', 146)])

    def test_the_fans_and_the_power_supply_turn_only_where_the_engine_says_the_pc_has_them(self):
        ids = lambda state: [fan['id'] for fan in fan_map.motion_snapshot(state)['fans']]
        whole = [*(f'fan-{ch}' for ch in fan_map.STRAND_ORDER), 'psu']
        self.assertEqual(ids({}), whole)                                        # an engine that does not say: both, as ever
        self.assertEqual(ids({'parts': 'twelve-fans'}), whole)                  # nor one that says it wrongly
        self.assertEqual(ids({'parts': list(parts.NAMES)}), whole)
        self.assertEqual(ids({'parts': []}), [])
        self.assertEqual(ids({'parts': ['keyboard', 'deck']}), [])
        self.assertEqual(ids({'parts': ['twelve-fans']}), whole[:-1])
        self.assertEqual(ids({'parts': ['power-supply']}), ['psu'])

    def test_the_viewer_starts_from_the_lights_of_the_parts_this_pcs_config_names(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.addCleanup(config.use, None)
        config.use(folder)
        (folder / 'config.json').write_text(json.dumps({'parts': ['mouse', 'keyboard', 'power-supply']}))
        handed = {}

        class Stand:
            server_port = 0

            def __init__(self, *args, **more):
                handed.update(more)

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def serve_forever(self):
                pass
        with patch.object(fan_map, 'Server', Stand), patch.object(sys, 'argv', ['fan_map', '--port', '0']), \
                contextlib.redirect_stdout(io.StringIO()):
            fan_map.main()
        self.assertEqual(handed['lights'], (('keyboard', 146), ('mouse', 4)))


class ElsewhereTests(unittest.TestCase):
    """What is no part and reaches for this desktop, on a PC that has no such thing: it does
    nothing there but say so. (The cards' helper and the number pad's typist without their
    door, and Time Warp's door without a hub, are held by tests/test_cardfans.py,
    tests/test_numpad.py and tests/test_timewarp.py.)"""

    def test_the_monitors_key_on_a_desktop_that_has_no_such_switch_does_nothing_but_say_so(self):
        from ledlab.monitor import MonitorSwitch
        refused = types.SimpleNamespace(returncode=1, stdout=b'', stderr=b'no such name on the bus')

        def no_program(command, **how):
            raise FileNotFoundError(2, 'No such file or directory', command[0])
        for run in (no_program, lambda command, **how: refused):
            asked = []

            def recorded(command, run=run, **how):
                asked.append(command)
                return run(command, **how)
            switch = MonitorSwitch(run=recorded, is_connected=lambda: True)
            with patch('builtins.print') as said:
                self.assertFalse(switch._toggle())
                self.assertFalse(switch.sleep())
            self.assertTrue(asked and all(command[0] == 'gdbus' for command in asked))       # the desktop's own door, nothing else
            self.assertTrue(all('failed' in line.args[0] for line in said.call_args_list) and said.call_args_list)
            self.assertTrue(switch.on)                                  # and the key goes on showing a lit monitor

    def test_the_screen_savers_key_where_nothing_can_start_it_does_nothing_but_say_so(self):
        from ledlab.screensaver.control import Switch

        def no_program(command, **how):
            raise FileNotFoundError(2, 'No such file or directory', command[0])
        switch = Switch(run=no_program, is_running=lambda: False)
        with patch('builtins.print') as said:
            switch._toggle(stop=False)
            switch._toggle(stop=True)
        self.assertEqual(len(said.call_args_list), 2)
        self.assertTrue(all('failed' in line.args[0] for line in said.call_args_list))
        self.assertFalse(switch.on)


class Flat:
    """A made-up look that stands still, so that a frame says which look drew it whatever
    the moment it was drawn at: red is the theme's own, green is where the map puts the light
    (its height in the case; 3 for a light nobody placed)."""
    RED = 0.0

    def __init__(self, lights):
        self.lights = lights

    def frame(self, t, devices=None, chosen=None):
        return [(self.RED, (light.at[1] if light.at else 3.0) % 256.0, 0.0)
                for light in self.lights if devices is None or light.device in devices]


FLAT = {theme: type(f'Flat{theme.title()}', (Flat,), {'RED': red}) for theme, red in (('ember', 250.0), ('beads', 60.0), ('firefly', 150.0))}
# where a person put the made-up hub's devices (HUB_A: four fans, the cooler and its cap), as the map file has it
HUB_MAP = {'case': '7000d', 'devices': {name: dict(zip(('place', 'facing', 'turn', 'layer'), entry)) for name, entry in {
    '7A00-1': ('front-1', 'out', 0, 'outer'), '7A00-2': ('front-2', 'out', 90, 'outer'), '7A00-3': ('front-3', 'in', 180, 'outer'),
    '7A00-4': ('top-1', 'out', 270, 'outer'), '7A00-13': ('cpu', 'out', 0, 'outer'), '7A00-14': ('cpu-cap', 'out', 0, 'outer')}.items()}}


class QuietHub(MadeUpHub):
    """The made-up hub in real time, lit by a thread of the app's that goes as fast as its hub
    lets it. So it takes as long over a colour packet as a real hub (4 ms: a frame of two
    packets in 8, some 120 frames a second), and a quiet one is waited for a moment, as a
    door waits. And it keeps only the newest of what it was sent, so that a run that never
    ended could not grow: KEEPS frames (most of a minute's) and as many of the packets'
    words, with the first frame (`first`) and the count of all frames (`count`) beside."""
    KEEPS = 6000

    def __init__(self, *args):
        super().__init__(*args)
        self.slow = 0.004
        self.frames, self.log = collections.deque(maxlen=self.KEEPS), collections.deque(maxlen=self.KEEPS)
        self.first, self.count = None, 0

    def _whole_frame(self):
        if len(self._frame[1]) >= self._frame[0]:
            self.count += 1
            if self.first is None:
                self.first = self._frame[1]
        super()._whole_frame()

    def receive(self, seconds):
        reply = super().receive(seconds)
        if reply is None:
            time.sleep(min(max(seconds, 0.0), 0.005))
        return reply


class Stops(app.StopEvent):
    """The app's stop, kept where the test can set it."""
    made = []

    def __init__(self):
        super().__init__()
        Stops.made.append(self)


class Served(app.Server):
    made = []

    def __init__(self, address, api, token=None):
        super().__init__(address, api, token)
        Served.made.append(self)


class AppTests(unittest.TestCase):
    """app.main with a config of its own: which workers it starts, and what it hands them."""

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.addCleanup(config.use, None)

    def write(self, names):
        (self.folder / 'config.json').write_text(json.dumps({'parts': names}))

    def run_app(self, during, **replaced):
        """app.main on a port of its own, in this thread; `during(server)` runs beside it once
        the API is up, and then the app is stopped. Returns (what main returned, its log)."""
        failed = []
        Stops.made, Served.made = [], []                # this run's own

        def beside():
            try:
                during(Served.made[-1])
            except BaseException as error:              # said in the test's own thread, below
                failed.append(error)
            finally:
                for stop in Stops.made:
                    stop.set()
        serving = threading.Event()
        real_start = Served.serve_forever

        def serve(server, *args):
            serving.set()
            return real_start(server, *args)
        patches = {'StopEvent': Stops, 'Server': Served, 'lock_instance': lambda stack, name: None, **replaced}
        with contextlib.ExitStack() as stack:
            for name, value in patches.items():
                stack.enter_context(patch.object(app, name, value))
            stack.enter_context(patch.object(Served, 'serve_forever', serve))
            stack.enter_context(patch.object(app.signal, 'signal'))
            stack.enter_context(patch.object(app.logging, 'basicConfig'))
            stack.enter_context(patch.object(sys, 'argv', ['ledlab', '--port', '0', '--state-dir', str(self.folder)]))
            log = stack.enter_context(self.assertLogs('ledlab.app', level='INFO'))

            def when_serving():
                if not serving.wait(60):
                    failed.append(AssertionError('the API never served'))
                    for stop in Stops.made:
                        stop.set()
                    return
                beside()
            helper = threading.Thread(target=when_serving, daemon=True)
            helper.start()
            code = app.main()
            helper.join(60)
        if failed:
            raise failed[0]
        return code, [record.getMessage() for record in log.records]

    def workers(self, names):
        """The workers app.main starts for a PC whose config names `names` (None: no file),
        each a stand-in that waits for the stop: ({worker: what it was handed}, the log).
        What each was handed by name is kept in `self.by_name`, and the API in `self.api`."""
        if names is not None:
            self.write(names)
        handed, self.by_name = {}, {}

        def stand_in(name):
            def worker(*args, **kwargs):
                handed[name], self.by_name[name] = args, kwargs
                next(arg for arg in args if isinstance(arg, app.StopEvent)).wait()
            return worker
        with patch.object(app, 'poll_hub', stand_in('hub-control')), patch.object(app, 'poll_hwmon', stand_in('hwmon')), \
                patch.object(app.psu, 'run', stand_in('psu-listener')), patch.object(app.case_strip, 'run', stand_in('case-strip')), \
                patch.object(app.ram, 'run', stand_in('ram')), patch.object(app.cardfans, 'run', stand_in('card-fans')), \
                patch.object(app.engine, 'run', stand_in('lighting')), patch.object(app.leading, 'run', stand_in('beat')), \
                patch.object(app.ownshow, 'run', stand_in('hubs')):
            code, log = self.run_app(lambda server: setattr(self, 'api', server.api))
        self.assertEqual(code, 0)
        return handed, log

    def test_no_file_is_no_parts_and_only_what_touches_nothing_is_started(self):
        for names in (None, []):
            with self.subTest(names=names):
                handed, log = self.workers(names)
                self.assertEqual(sorted(handed), ['beat', 'hwmon', 'lighting'])
                state = handed['lighting'][0]
                self.assertEqual((state.parts, state.lights), ((), {}))
                self.assertIsInstance(handed['lighting'][-2].__self__, cardfans.NoCards)    # the cards' fans: no helper is asked
                self.assertIsNone(handed['lighting'][-1])                                   # and no hub of twelve fans to paint
                said = [line for line in log if 'no parts' in line]
                self.assertEqual(len(said), 1, log)
                self.assertIn('nothing is lit, opened or written to', said[0])
                self.assertIn('ledlab.found', said[0])

    def test_the_log_names_a_pcs_own_build_and_says_why_a_wrong_one_is_not_used(self):
        """What the app holds of this PC's build (ledlab/build.py) when it starts, each as build.held() would give it."""
        from ledlab import build
        path = self.folder / 'build.json'
        cases = (('no file', build.Read(build.sample(), (), path, False), []),
                 ('its own', build.Read(build.sample(), (), path, True), [f"this PC's build: {path}"]),
                 ('wrong', build.Read(build.sample(), ('places: "sofa" is none of stand, mouse', 'and 3 more'), path, False),
                  [f'this PC\'s build is wrong, so the sample build is used and nothing of {path}: places: "sofa" is none of stand, mouse',
                   f"this PC's build is wrong, so the sample build is used and nothing of {path}: and 3 more"]))
        for name, held, lines in cases:
            with self.subTest(build=name), patch.object(app.build, 'held', lambda: held):
                _, log = self.workers([])
                self.assertEqual([line for line in log if "this PC's build" in line], lines)

    def test_one_part_starts_its_own_worker_and_no_other(self):
        for names, more in ((['keyboard'], []), (['ram'], ['ram']), (['case-strip'], ['case-strip']), (['board'], ['case-strip']),
                            (['card-fans'], ['card-fans']), (['twelve-fans'], ['hub-control', 'psu-listener', 'hubs']),
                            (['power-supply'], ['psu-listener']), (['mouse', 'mousepad', 'deck', 'headset-stand'], [])):
            with self.subTest(names=names):
                handed, log = self.workers(names)
                self.assertEqual(sorted(handed), sorted(['beat', 'hwmon', 'lighting', *more]))
                self.assertEqual(handed['lighting'][0].parts, parts.named(names))
                self.assertTrue(any(line == "this PC's parts: " + ', '.join(parts.named(names)) for line in log), log)
                self.assertIsNone(self.api.own)                                 # no hubs of its own for the API to tell of

    def test_hubs_starts_the_keeper_beside_the_engine_handed_what_the_engine_plays_and_the_shows_one_clock(self):
        for names, more in ((['hubs'], []), (['keyboard', 'hubs'], []), (['hubs', 'power-supply', 'ram'], ['psu-listener', 'ram'])):
            with self.subTest(names=names):
                handed, log = self.workers(names)
                self.assertEqual(sorted(handed), sorted(['beat', 'hwmon', 'lighting', 'hubs', *more]))     # the engine runs as ever
                stop, folder, playing, show, shown, fans = handed['hubs']
                state = handed['lighting'][0]
                self.assertEqual(fans(), state.snapshot()['fan_percent'])       # this PC's own fan number, as the state has it for its fans
                if names == ['hubs']:
                    self.assertEqual(fans(), 50)                                # on a fresh PC (this folder's first start)
                state.controls({'fan_percent': 80})
                self.assertEqual(fans(), 80)
                state.dial(number=35)                                           # a deck's dial, where the PC has a deck: the same number
                self.assertEqual((fans(), state.snapshot()['fan_percent']), (35, 35))
                state.blow(True)                                                # Tornado Mode, which only a deck can start
                self.assertEqual(fans(), 100)
                state.blow(False)
                self.assertEqual(fans(), 35)
                for blowing in (True, False):                                   # the one rule the hub service's fans go by
                    state.blow(blowing)
                    self.assertEqual(fans(), state.fans_wanted()['fan_percent'])
                self.assertIsInstance(shown, app.ownshow.Shown)                 # what the API asks of those hubs ...
                self.assertIs(shown, self.api.own)                              # ... is what the worker hands its keeper to
                self.assertIs(stop, handed['lighting'][2])                      # the app's own stop
                self.assertEqual(folder, self.folder)                           # the one folder the app was started with
                self.assertIs(show, handed['lighting'][6])                      # the clock the engine has ...
                self.assertIs(show, self.by_name['beat']['show'])               # ... and the beat to the slaves
                self.assertIsInstance(show, app.beat.ShowClock)
                telemetry = handed['lighting'][1]
                self.assertIsNone(playing())                                    # what the engine says it plays, as it stands when asked
                telemetry.playing = ('ember', 12.5, 0.5, None, 0, None)
                self.assertEqual(playing(), ('ember', 12.5, 0.5, None, 0, None))
                self.assertEqual(len([line for line in log if "this PC's own hubs are the app's own to take" in line
                                      and str(self.folder / 'keeper.log') in line]), 1, log)

    def test_a_config_that_names_hubs_beside_the_fans_keeps_the_twelve_fans_and_plays_no_map_on_them(self):
        handed, log = self.workers([*sample.PARTS, 'hubs'])
        self.assertIsNone(self.api.own)                                 # no hubs of its own for the API to tell of
        self.assertIn('hub-control', handed)
        self.assertEqual(handed['lighting'][0].parts, tuple(sample.PARTS))
        self.assertFalse([line for line in log if 'own hubs' in line], log)
        self.assertIsNone(handed['hubs'][4])                            # the keeper is the twelve fans': no map of this PC's is shown
        self.assertIs(self.by_name['hubs']['stage'], handed['lighting'][-1])

    def test_the_twelve_fans_hub_is_one_stage_handed_to_the_engine_the_keeper_and_whoever_tells_of_it(self):
        """twelve-fans: the app takes the fans' hub itself. One stage is made, and the engine that paints it, the
        keeper that holds the hub and the worker that tells the API of it are each handed that one; the keeper is
        handed this PC's fan numbers, fan by fan, as the state has them."""
        handed, log = self.workers(['twelve-fans', 'keyboard'])
        stage = handed['lighting'][-1]
        self.assertIsInstance(stage, app.engine.Hub)
        self.assertIs(handed['hub-control'][3], stage)
        stop, folder, playing, show, shown, fans = handed['hubs']
        self.assertIs(self.by_name['hubs']['stage'], stage)
        self.assertIsNone(shown)
        self.assertEqual((folder, stop), (self.folder, handed['lighting'][2]))
        self.assertIs(show, handed['lighting'][6])                      # the show's one clock
        state, each = handed['lighting'][0], self.by_name['hubs']['own_each']
        self.assertEqual((fans(), each()), (50, dict.fromkeys(FANS, 50)))
        state.fan('fan-13', {'percent': 85})
        state.controls({'scene': 'ember'})
        self.assertEqual(each(), {**dict.fromkeys(FANS, 50), 13: 85})
        state.blow(True)                                                # Tornado Mode: every fan at its most
        self.assertEqual((fans(), each()), (100, dict.fromkeys(FANS, 100)))
        state.blow(False)
        self.assertFalse(stage.watts)                                   # no power supply among its parts: none is asked
        self.assertEqual(stage.timed.__self__, handed['lighting'][1].hub_latency)
        self.assertEqual(len([line for line in log if "the twelve fans' hub is the app's own to take" in line
                              and str(self.folder / 'keeper.log') in line]), 1, log)
        handed, _ = self.workers(['twelve-fans', 'power-supply'])
        self.assertTrue(handed['lighting'][-1].watts)

    def test_what_the_hub_said_is_told_and_the_power_supplys_file_kept_only_where_the_pc_has_one(self):
        handed, _ = self.workers(['twelve-fans'])
        _, heard, power, sensors, frames, kept, count = handed['psu-listener']
        self.assertEqual((power, kept), (None, None))
        self.assertTrue(callable(sensors) and callable(frames))
        self.assertIs(heard, handed['lighting'][-1].heard)              # what the keeper's readings are kept in
        self.assertEqual(count, handed['lighting'][-1].frames)          # and the stage's own count of the frames the hub took
        handed, _ = self.workers(['twelve-fans', 'power-supply'])
        _, _, power, _, _, kept, _ = handed['psu-listener']
        self.assertTrue(callable(power))
        self.assertEqual(kept, psu.DEFAULT_OUTPUT)
        handed, _ = self.workers(['power-supply'])                      # a power supply and no fans: nothing holds a hub to ask
        _, heard, power, _, _, kept, count = handed['psu-listener']
        self.assertEqual((kept, count), (psu.DEFAULT_OUTPUT, None))
        self.assertIn("The app does not hold the fans' hub", heard.told(0.0)[0]['reason'])

    def test_the_sample_pcs_parts_start_every_worker_as_ever(self):
        handed, _ = self.workers(sample.PARTS)
        self.assertEqual(sorted(handed), sorted(['hub-control', 'hwmon', 'psu-listener', 'case-strip', 'ram', 'card-fans',
                                                 'lighting', 'beat', 'hubs']))
        self.assertEqual(handed['lighting'][0].lights, LIGHTS)
        self.assertIsInstance(handed['lighting'][-2].__self__, cardfans.Cards)
        self.assertIs(handed['card-fans'][2], handed['lighting'][-2].__self__)

    def whole_app(self, during, **replaced):
        """The whole app, its engine too: only the beat's worker and the kernel's sensors are
        stand-ins (neither is a part's), and every device the engine or another worker could
        make is one that writes down that it was made (Device.made). `during(server)` runs
        beside it once the engine has drawn a frame."""
        Device.made = []
        framed = threading.Event()

        class Watched(Telemetry):
            def engine(self, frames, *more):
                super().engine(frames, *more)
                if frames:
                    framed.set()

        def waits(*args, **kwargs):
            next(arg for arg in args if isinstance(arg, app.StopEvent)).wait()

        def once_framed(server):
            self.assertTrue(framed.wait(60), 'the engine drew no frame')
            during(server)
        with patch.object(engine, 'Peripheral', Device), patch.object(engine, 'Hub', lambda: Device('fans')), \
                patch.object(engine.deck_icons, 'IconBank', lambda: Device('the deck\'s pictures')), \
                patch.object(engine.monitormod, 'ScreenRest', lambda *args: Mock()), \
                patch.object(app.leading, 'run', waits), patch.object(app, 'poll_hwmon', waits), \
                patch.object(app.case_strip, 'IT8297', lambda *args, **kwargs: Device('the board\'s chip')), \
                patch.object(app.ram, 'ENEDirect', lambda *args, **kwargs: Device('the memory bus')), \
                patch.object(app, 'poll_hub', lambda *args: Device("what the API is told of the fans' hub")), \
                patch.object(app.psu, 'run', lambda *args: Device('what the hub said')), \
                patch.object(app.cardfans, 'Cards', lambda *args: Device('the cards\' helper')), \
                contextlib.redirect_stdout(io.StringIO()):
            return self.run_app(once_framed, Telemetry=Watched, **replaced)

    @staticmethod
    def ask(server, method, path, body=None):
        connection = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=10)
        try:
            connection.request(method, path, None if body is None else json.dumps(body),
                               {} if body is None else {'Content-Type': 'application/json'})
            reply = connection.getresponse()
            return reply.status, json.loads(reply.read())
        finally:
            connection.close()

    def test_a_pc_with_no_parts_starts_serves_its_api_lists_no_light_and_opens_nothing(self):
        """The whole app, its engine too, with no config."""
        answers = {}

        def during(server):
            for path in ('/health', '/v1/lighting', '/v1/devices', '/v1/state', '/v1/lighting/keyboard', '/v1/own'):
                answers[path] = self.ask(server, 'GET', path)
        code, log = self.whole_app(during)
        self.assertEqual(code, 0, log)
        self.assertEqual(Device.made, [])
        self.assertEqual(answers['/v1/lighting'], (200, {}))
        self.assertEqual(answers['/v1/devices'], (200, {'devices': []}))
        self.assertEqual(answers['/v1/lighting/keyboard'][0], 404)
        self.assertEqual(answers['/v1/own'], (200, {'own': None}))
        self.assertEqual(answers['/v1/state'][1]['parts'], [])
        self.assertEqual(answers['/v1/state'][1]['observed']['outputs'], {})
        self.assertEqual(answers['/health'][1]['hardware_enabled'], True)
        self.assertGreater(answers['/health'][1]['engine']['frames'], 0)
        self.assertEqual(sorted(path.name for path in self.folder.iterdir()), ['fan-dial.json', 'settings.json'])
        self.assertEqual(len([line for line in log if 'no parts' in line]), 1)
        self.assertFalse([line for line in log if 'failed' in line or 'did not stop' in line], log)

    def test_a_pc_with_hubs_alone_lights_its_hub_from_what_the_api_sets_and_hands_it_back_when_the_app_stops(self):
        """The whole app, its engine and its keeper, on a PC whose config names `hubs` and
        nothing else, in real time. A made-up hub stands behind the hub file's way to one, the
        PC's map places what is on it, and every theme has a made-up look that stands still
        (Flat). What the hub is sent once a change has settled is then, byte for byte, the look
        of the theme the API was told, on this PC's map, at the brightness it was told: worked
        out here by follow.py from the settings the keeper took and the show time it took them
        at, and again from what GET /v1/own and the frame stream's `own` event say alone. The
        hub's fans and pump are set by the keeper's curves, the API lists no light, the engine
        opens no device, and the app's stop hands the hub back."""
        hub = QuietHub(HUB_A, A_SPEEDS, degrees(33.0))      # a coolant at which the keeper's curve is above the least a fan is set
        self.write(['hubs'])
        machine.write(HUB_MAP, self.folder)
        # every set of settings the app's keeper took, with the show time it took them at: a handful in such a run
        # (kept to the newest hundred, so that nothing here could grow whatever went wrong)
        took, clocks, seen = collections.deque(maxlen=100), [], {}
        real_take = follow.Following.take

        def take(following, settings, show):
            took.append((dict(settings), show))
            return real_take(following, settings, show)

        class Shows(app.beat.ShowClock):
            def __init__(self, *args):
                super().__init__(*args)
                clocks.append(self)

        def row_of():
            found = json.loads((self.folder / 'found.json').read_text(encoding='utf-8'))['hubs']
            row = [(device['name'], device['kind'], device['lights']) for device in found[0]['devices'] if device['lights']]
            looks = rig.Machine(rig.lights_of(row, machine.read(self.folder)), FLAT)
            return rig.row_of(looks, [name for name, _, _ in row]), sum(lights for _, _, lights in row)

        def settled(theme, brightness, within=30.0):
            """Wait until the keeper has taken `theme` at `brightness` and the hub's newest frame
            is the picture of those settings long after they were taken; that picture."""
            end = time.monotonic() + within
            while time.monotonic() < end:
                if took and (took[-1][0]['theme'], took[-1][0]['brightness']) == (theme, brightness):
                    mirror = follow.Following()
                    for settings, show in list(took):
                        real_take(mirror, settings, show)       # the real one: what is replayed here is not taken down again
                    row, count = row_of()
                    picture = mirror.frame(took[-1][1] + 600.0, count, row)
                    if hub.frames and hub.frames[-1] == picture:
                        return picture
                time.sleep(0.05)
            self.fail(f'the hub never showed {theme} at {brightness}: the keeper took {list(took)[-1:]}')

        def told(standing):
            """The hub's row long after the settings the API said were taken, drawn from them alone."""
            row, count = row_of()
            mirror = follow.Following((standing['settings'], standing['before'], standing['came_from'], standing['since']))
            return mirror.frame(standing['since'] + 600.0, count, row)

        class Stream:
            """The app's frame stream, read until an `own` event says a theme."""

            def __init__(self, server):
                self.connection = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=30)
                self.connection.request('GET', '/v1/lighting/frames?every=1')
                self.reply, self.events, self.said = self.connection.getresponse(), [], []

            def until(self, theme, within=30.0):
                end, event = time.monotonic() + within, None
                while time.monotonic() < end:
                    line = self.reply.readline()
                    if not line:
                        raise AssertionError(f'the stream ended before it said {theme}: {self.said}')
                    line = line.rstrip(b'\n')
                    if line.startswith(b'event: '):
                        event = line[7:].decode()
                        self.events.append(event)
                    elif line.startswith(b'data: ') and event == 'own':
                        self.said.append(json.loads(line[6:]))
                        if self.said[-1] and self.said[-1]['settings']['theme'] == theme:
                            return self.said[-1]
                raise AssertionError(f'the stream never said {theme}: {self.said}')

        def during(server):
            self.assertEqual(self.ask(server, 'GET', '/v1/controls')[1]['scene'], 'beads')
            seen['beads'] = settled('beads', 1.0)
            before = clocks[0].now()
            self.assertEqual(self.ask(server, 'PUT', '/v1/controls', {'scene': 'ember'})[0], 202)
            seen['ember'] = settled('ember', 1.0)
            seen['changed'] = (before, took[-1][0]['theme_at'], took[-1][1], clocks[0].now())
            seen['own'] = self.ask(server, 'GET', '/v1/own')
            seen['ahead'] = (clocks[0].now(), time.monotonic() + seen['own'][1]['own']['standing']['ahead'], clocks[0].now())
            seen['told'] = told(seen['own'][1]['own']['standing'])
            stream = Stream(server)
            self.addCleanup(stream.connection.close)
            seen['streamed'] = stream.until('ember')
            self.assertEqual(self.ask(server, 'PUT', '/v1/controls', {'brightness_percent': 40})[0], 202)
            seen['dim'] = settled('ember', 0.4)
            self.assertEqual(self.ask(server, 'PUT', '/v1/controls', {'scene': 'firefly', 'brightness_percent': 100})[0], 202)
            seen['firefly'] = settled('firefly', 1.0)
            seen['streamed later'] = stream.until('firefly')           # on the stream that was open: told again when it changed
            seen['told later'] = told(seen['streamed later'])
            seen['events'] = list(stream.events)
            counted, end = hub.count, time.monotonic() + 30.0
            while hub.count < counted + 10 and time.monotonic() < end:      # ten more frames, whenever they come
                time.sleep(0.02)
            seen['after'] = list(hub.frames)[-min(10, hub.count - counted):] if hub.count > counted else []
            # this PC's fan number, changed: this hub has the cooler, and no fan of it is to hear of that
            self.assertEqual(self.ask(server, 'PUT', '/v1/controls', {'fan_percent': 80})[0], 202)
            counted, end = hub.count, time.monotonic() + 30.0
            while hub.count < counted + 300 and time.monotonic() < end:     # three hundred frames on: more than two seconds of them
                time.sleep(0.02)
            seen['frames after the number'] = hub.count - counted
            for path in ('/v1/lighting', '/v1/state', '/v1/devices', '/v1/own'):
                seen[path] = self.ask(server, 'GET', path)
            seen['mode'] = hub.mode
        with patch.object(linkhub, 'hubs', lambda: {SERIAL_A: 'a made-up hub'}), \
                patch.object(linkhub, 'door', lambda serial, write=True: hub), \
                patch.object(rig, '_class', FLAT.get), patch.object(follow.Following, 'take', take), \
                patch.object(app.beat, 'ShowClock', Shows):
            code, log = self.whole_app(during)
        self.assertEqual(code, 0, log)
        self.assertFalse([line for line in log if 'failed' in line or 'did not stop' in line], log)
        self.assertEqual(Device.made, [])                                       # the engine ran, and opened nothing
        # the hub: taken while the app ran, its pump and then its fans set by the keeper's curves, handed back by the stop
        self.assertEqual(seen['mode'], 'software')
        self.assertEqual((hub.log[-1], hub.mode), ('hand back', 'hardware'))
        self.assertEqual(hub.speed_writes[:2], [{13: 70}, {1: 35, 2: 35, 3: 35, 4: 35, 13: 70}])
        self.assertTrue(all(set(write.values()) <= {35, 70} for write in hub.speed_writes), hub.speed_writes)
        # ... by the coolant, whatever this PC's fan number says: 80 was set, hundreds of frames went by, and no fan heard of it
        self.assertGreaterEqual(seen['frames after the number'], 300)
        self.assertEqual((seen['/v1/state'][1]['desired']['fan_percent'], seen['/v1/own'][1]['own']['fans']), (80, {'by': 'coolant'}))
        self.assertEqual(keeper.at(keeper.COOLER_CURVE, 33.0), 35)
        self.assertGreater(35, linkhub.FAN_FLOOR)
        # its lights: the still colour first, then each theme's look on this PC's map, each another picture
        lights = len(seen['beads']) // 3
        self.assertEqual(hub.first, bytes(keeper.SOFT_WHITE) * lights)
        self.assertEqual(len({seen[name] for name in ('beads', 'ember', 'dim', 'firefly')}), 4)
        for name, red in (('beads', 60), ('ember', 250), ('dim', 100), ('firefly', 150)):
            self.assertEqual(set(seen[name][0::3]), {red}, name)                # the theme's own red, at the brightness set
            self.assertGreater(len(set(seen[name][1::3])), 3, name)             # and green from where the map puts each light
        self.assertEqual((len(seen['after']), set(seen['after'])), (10, {seen['firefly']}))    # and it goes on being sent
        self.assertLess(len(took), 40, 'the keeper took settings far more often than they changed')
        # the one show clock: the theme's time and the moment it was taken are that clock's, between the two readings here
        self.assertEqual(len(clocks), 1)
        before, chosen, taken, after = seen['changed']
        self.assertTrue(before < chosen <= taken < after, seen['changed'])
        # what the API says of the hub: held, lit by this PC's own settings, its devices where the map file puts them ...
        status, said = seen['own']
        self.assertEqual((status, list(said), list(said['own'])), (200, ['own'], ['live', 'follows', 'map', 'standing', 'fans']))
        self.assertEqual((said['own']['live'], said['own']['follows'], said['own']['map']['case']), (True, 'own', '7000d'))
        self.assertEqual({device['name']: (device['place'], device['facing'], device['turn'], device['layer'])
                          for device in said['own']['map']['devices'] if device['place']},
                         {name: tuple(entry.values()) for name, entry in HUB_MAP['devices'].items()})
        self.assertEqual([device['name'] for device in said['own']['map']['devices'] if not device['place']], ['7A00-25'])
        # ... and what its lights stand on: drawn from that alone, the hub's row is the row the hub was sent,
        # and its show time is the app's one clock's
        self.assertEqual(seen['told'], seen['ember'])
        self.assertEqual(seen['streamed'], said['own']['standing'])
        self.assertEqual(seen['told later'], seen['firefly'])
        self.assertEqual((seen['streamed later']['settings']['theme'], seen['streamed later']['before']['theme']), ('firefly', 'ember'))
        self.assertEqual(seen['events'][0], 'lights')
        self.assertGreaterEqual(seen['events'].count('own'), 2)                 # at its start, and when the theme changed
        self.assertLessEqual(set(seen['events']), {'lights', 'deck', 'beat', 'own', 'frame'})
        earlier, by_the_api, later = seen['ahead']                              # (a millionth for the sums' last bit)
        self.assertTrue(earlier - 1e-6 <= by_the_api <= later + 1e-6, seen['ahead'])
        # the API: no light of the shelf, no device
        self.assertEqual(seen['/v1/lighting'], (200, {}))
        self.assertEqual(seen['/v1/devices'], (200, {'devices': []}))
        self.assertEqual(seen['/v1/state'][1]['parts'], ['hubs'])
        self.assertEqual(sorted(path.name for path in self.folder.iterdir()),
                         ['config.json', 'devices.json', 'fan-dial.json', 'found.json', 'keeper.log', 'settings.json'])
        said = (self.folder / 'keeper.log').read_text(encoding='utf-8')
        for words in (' with 4 fans and the pump on channel 13 at 70 %', "playing this PC's own settings: ",
                      'the keeper has stopped; every hub it held was handed back'):
            self.assertIn(words, said)
        self.assertNotIn('because a reading is missing', said)
        self.assertEqual(len([line for line in log if "this PC's own hubs are the app's own to take" in line]), 1, log)

    def test_a_pc_whose_hub_has_fans_alone_turns_them_at_its_own_fan_number_and_never_makes_them_loud(self):
        """The whole app in real time on most people's PC: a hub and some fans, no liquid
        cooler (the hub file's made-up hub of eleven fans). There is no coolant to read:
        the fans turn at the settings' fan_percent, 50 on a fresh PC, a change through the
        API reaches the hub, a number under the least a fan is set to puts them at that
        least, and 70, the keeper's percent for a reading that is missing, is never sent.
        The lights play all the while, and the app's stop hands the hub back."""
        hub = QuietHub(HUB_B, B_SPEEDS, B_TEMPERATURES)
        fans = sorted(channel for channel in HUB_B)
        self.write(['hubs'])
        seen = {}

        def sent(percent, within=30.0):
            """Wait until every fan of the hub was last told `percent`; what GET /v1/own says of the fans then."""
            end = time.monotonic() + within
            while time.monotonic() < end:
                if hub.speed_writes and hub.speed_writes[-1] == dict.fromkeys(fans, percent):
                    return self.ask(server_of['it'], 'GET', '/v1/own')[1]['own']['fans']
                time.sleep(0.02)
            self.fail(f'the fans were never told {percent} %: {hub.speed_writes[-3:]}')
        server_of = {}

        def during(server):
            server_of['it'] = server
            self.assertEqual(self.ask(server, 'GET', '/v1/controls')[1]['fan_percent'], 50)
            seen[50] = sent(50)
            self.assertEqual(self.ask(server, 'PUT', '/v1/controls', {'fan_percent': 80})[0], 202)
            seen[80] = sent(80)
            self.assertEqual(self.ask(server, 'PUT', '/v1/controls', {'fan_percent': 10})[0], 202)
            seen[20] = sent(20)
            self.assertEqual(self.ask(server, 'PUT', '/v1/fans', {'percent': 64})[0], 202)      # the API's other way to the same number
            seen[64] = sent(64)
            counted, end = hub.count, time.monotonic() + 30.0
            while hub.count < counted + 100 and time.monotonic() < end:     # a hundred frames more, whenever they come
                time.sleep(0.02)
            seen['more'], seen['lit'] = hub.count - counted, hub.frames[-1] != hub.first
            seen['own'] = self.ask(server, 'GET', '/v1/own')[1]['own']
        with patch.object(linkhub, 'hubs', lambda: {SERIAL_B: 'a made-up hub'}), \
                patch.object(linkhub, 'door', lambda serial, write=True: hub):
            code, log = self.whole_app(during)
        self.assertEqual(code, 0, log)
        self.assertFalse([line for line in log if 'failed' in line or 'did not stop' in line], log)
        every = lambda percent: dict.fromkeys(fans, percent)
        self.assertEqual(hub.speed_writes, [every(50), every(80), every(20), every(64)])     # each number once, and nothing between
        self.assertNotIn(keeper.LOUD, {percent for write in hub.speed_writes for percent in write.values()})
        self.assertEqual({percent: seen[percent] for percent in (50, 80, 20, 64)},
                         {percent: {'by': 'number', 'percent': percent} for percent in (50, 80, 20, 64)})
        self.assertEqual((seen['own']['live'], seen['own']['follows'], seen['own']['fans']), (True, 'own', {'by': 'number', 'percent': 64}))
        self.assertTrue(seen['lit'] and seen['more'] >= 100, seen)              # the lights went on playing the theme
        self.assertEqual((hub.log[-1], hub.mode), ('hand back', 'hardware'))
        said = (self.folder / 'keeper.log').read_text(encoding='utf-8')
        self.assertIn(' with 11 fans', said)
        self.assertIn("fans to 50 % by this PC's own fan number: no hub has a cooler, so there is no coolant to go by", said)
        self.assertNotIn('because a reading is missing', said)
        self.assertNotIn('the pump', said.split('found:')[0])                   # no pump was set: there is none


if __name__ == '__main__':
    unittest.main()
