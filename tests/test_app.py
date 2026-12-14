"""The app as a whole, with the hardware off: what it keeps (the power supply's channel never
written, settings kept apart and private), one folder for a PC, readings never made up, the
fans' floor as the API says it, one engine owning the hardware, the keyboard given its whole
frame and only its command interface opened, devices handed back, the stand's reports, and
the API's access rules (the token, the origin and the host, and nothing claimed that the
hardware did not do)."""
import concurrent.futures
from contextlib import ExitStack
import http.client
import io
import json
import os
from pathlib import Path, PurePosixPath
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch, Mock

from orchestratorgb.engine.api import AppAPI, Server
from orchestratorgb.engine.app import StopEvent, lock_instance
from orchestratorgb.engine.engine import Hub, Peripheral
from orchestratorgb.devices import galleon, st100
from orchestratorgb.devices.galleon import Galleon, MAX_DATA
from orchestratorgb.map.linkmap import STRAND_ORDER
from orchestratorgb.devices import linkhub
from orchestratorgb.engine import stage as stagemod
from orchestratorgb.devices.psu import SensorSamples
from orchestratorgb.engine.state import State, LIGHTS, atomic_json
from orchestratorgb.engine.telemetry import Telemetry, poll_hub


class StateTests(unittest.TestCase):
    def setUp(self):
        self.state = State(None)

    def test_onboard_mode_is_keyboard_mouse_stand_and_pad_only(self):
        self.state.lighting({'keyboard': {'mode': 'onboard'}, 'mouse': {'mode': 'onboard'},
                             'headset-stand': {'mode': 'onboard'}, 'mousepad': {'mode': 'onboard'}})
        for device in ('keyboard', 'mouse', 'headset-stand', 'mousepad'):
            self.assertEqual(self.state.snapshot()['lighting'][device]['mode'], 'onboard')
        for device in ('fan-1', 'deck-lcd', 'ram-0'):
            with self.subTest(device=device), self.assertRaises(ValueError):
                self.state.lighting({device: {'mode': 'onboard'}})
        with self.assertRaises(ValueError):
            self.state.lighting({'keyboard': {'mode': 'onboard', 'color': [1, 2, 3]}})

    def test_telemetry_remains_readable_while_settings_are_private(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Path(directory) / 'settings.json'
            telemetry = Path(directory) / 'telemetry.json'
            State(settings)
            atomic_json(telemetry, {'status': 'ok'}, mode=0o644)
            self.assertEqual(settings.stat().st_mode & 0o777, 0o600)
            self.assertEqual(telemetry.stat().st_mode & 0o777, 0o644)

    def test_zero_brightness_and_individual_control_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'settings.json'
            state = State(path)
            state.controls({'brightness_percent': 0})
            state.fan('fan-13', {'percent': 45})
            state.lighting({'keyboard': {'mode': 'solid', 'color': [4, 5, 6]}})
            restored = State(path)
            self.assertEqual(restored.snapshot(), state.snapshot())
            self.assertEqual(restored.snapshot()['brightness_percent'], 0)
            restored.controls({'fan_percent': 10})
            self.assertEqual(restored.snapshot()['fans'], {})

    def test_concurrent_commands_preserve_unrelated_devices(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda device: self.state.lighting({device: {'mode': 'off'}}), LIGHTS))
        self.assertEqual(set(self.state.snapshot()['lighting']), set(LIGHTS))

    def test_rendered_values_cannot_mutate_persisted_pixels(self):
        pixels = [[1, 2, 3]] * 5
        self.state.lighting({'ram-0': {'mode': 'pixels', 'pixels': pixels}})
        output = self.state.colors('ram-0', [])
        output[:] = [(0, 0, 0)] * 5
        self.assertEqual(self.state.snapshot()['lighting']['ram-0']['pixels'], pixels)

    def test_psu_channel_cannot_be_written(self):
        with self.assertRaises(KeyError):
            self.state.fan('fan-25', {'percent': 50})


def table(kind, entries, protocol=0, status=0):
    return bytes([0, protocol, 8, status]) + struct.pack('<HB', kind, len(entries)) + b''.join(
        struct.pack('<Bh', *row) for row in entries)


class FolderTests(unittest.TestCase):
    """One PC has one folder. The app's own (state.state_dir, when it is started with no
    --state-dir) is the one its role, its pairing and its map are in (pair.state_dir), by
    the same rule on every system; state.py writes the rule out so that it loads nothing
    of the line between the PCs, and this holds the two alike."""

    class Folder(PurePosixPath):
        """A path that can be made whatever system the test says this is (a Path cannot),
        with a made-up home."""

        @classmethod
        def home(cls):
            return cls('made-up-home')

    def folders(self, system, **said):
        """(the app's folder, the pairing's, the keeper's own) on `system` ('posix' or 'nt')
        with only `said` of the two names set, each as words."""
        from orchestratorgb.engine import keeper, state
        from orchestratorgb.link import pair
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ))
            for module in (state, pair, keeper):
                stack.enter_context(patch.object(module, 'Path', self.Folder))
            for name in ('XDG_STATE_HOME', 'LOCALAPPDATA'):
                os.environ.pop(name, None)
            os.environ.update(said)
            stack.enter_context(patch.object(os, 'name', system))
            return str(state.state_dir()), str(pair.state_dir()), str(keeper.folder())

    def test_on_linux_it_is_the_state_folder_the_system_names_or_the_usual_one(self):
        own, paired, _ = self.folders('posix', XDG_STATE_HOME='made-up-state')
        self.assertEqual((own, paired), ('made-up-state/rgb', 'made-up-state/rgb'))
        for said in ({}, {'XDG_STATE_HOME': ''}, {'LOCALAPPDATA': 'made-up-data'}):       # not set, set to nothing, another system's name
            own, paired, _ = self.folders('posix', **said)
            self.assertEqual((own, paired), ('made-up-home/.local/state/rgb',) * 2, said)

    def test_on_windows_it_is_the_folder_the_pairing_the_map_and_the_keeper_already_use(self):
        own, paired, kept = self.folders('nt', LOCALAPPDATA='made-up-data')
        self.assertEqual((own, paired, kept), ('made-up-data/rgb-hardware',) * 3)
        own, paired, _ = self.folders('nt', XDG_STATE_HOME='made-up-state')             # Windows' own name not set
        self.assertEqual((own, paired), ('made-up-home/rgb-hardware',) * 2)

    def test_the_app_started_with_no_folder_is_in_that_one(self):
        from orchestratorgb.engine import app, state
        self.assertEqual(state.STATE_DIR, state.state_dir())           # as this Python was started
        self.assertIs(app.STATE_DIR, state.STATE_DIR)
        self.assertEqual(State.__init__.__defaults__[0], state.STATE_DIR / 'settings.json')


class SensorTests(unittest.TestCase):
    @staticmethod
    def take(samples, kind, packet, now):
        """A table as the hub's keeper hands a reading on (linkhub.Reading, psu.Heard.read): read by the hub
        file, and an empty one where the hub gave none."""
        read = linkhub.table(packet)
        samples.take(kind, read[1] if read and read[0] == kind else {}, now)

    def test_zero_rpm_is_real_and_errors_clear_previous_values(self):
        samples = SensorSamples()
        self.take(samples, 'rpm', table(0x25, [(1, 0), (0, 400), (0, 0)]), 100)
        data = samples.snapshot(101)
        self.assertEqual(data['1']['rpm']['value'], 400)
        self.assertEqual(data['2']['rpm']['value'], 0)
        self.assertIsNone(data['0']['rpm']['value'])
        self.take(samples, 'rpm', table(0x25, [(1, 0), (1, 0), (0, 0)]), 102)
        self.assertIsNone(samples.snapshot(102)['1']['rpm']['value'])
        self.take(samples, 'rpm', table(0x25, [(0, 800)], protocol=1), 103)
        self.assertEqual(samples.snapshot(103), {})

    def test_temperature_table_has_52_channels_and_bad_tables_invalidate(self):
        samples = SensorSamples()
        packet = table(0x10, [(0, 254)] * 52)
        self.take(samples, 'temperature_c', packet, 100)
        self.assertEqual(samples.snapshot(100)['25']['temperature_c']['value'], 25.4)
        self.assertEqual(samples.snapshot(106), {})
        self.take(samples, 'temperature_c', packet[:-1], 101)
        self.assertEqual(samples.snapshot(101), {})

    def test_a_reading_no_fan_or_sensor_could_give_is_not_believed(self):
        samples = SensorSamples()
        self.take(samples, 'rpm', table(0x25, [(0, 30000), (0, 30001), (0, -1)]), 100)
        self.take(samples, 'temperature_c', table(0x10, [(0, 1500), (0, 1501), (0, -401)]), 100)
        data = samples.snapshot(100)
        self.assertEqual([data[ch]['rpm']['value'] for ch in '012'], [30000, None, None])
        self.assertEqual([data[ch]['temperature_c']['value'] for ch in '012'], [150.0, None, None])
        self.assertEqual(data['1']['rpm']['status'], 'unavailable')

    def test_publication_does_not_extend_sensor_lifetime(self):
        telemetry = Telemetry()
        with patch('orchestratorgb.engine.telemetry.time.time', return_value=104):
            telemetry.put('link_sensors', {'updated_unix': 100, 'channels': {
                '1': {'rpm': {'value': 400, 'status': 'ok', 'sample_age_seconds': 2}}}})
            telemetry.put('psu', {'status': 'ok', 'updated_unix': 100, 'output_watts': 200,
                                  'oldest_sample_age_seconds': 2})
            data = telemetry.snapshot()
        self.assertIsNone(data['link_sensors']['channels']['1']['rpm']['value'])
        self.assertIsNone(data['psu']['output_watts'])

    def test_stale_output_hides_old_color(self):
        telemetry = Telemetry()
        with patch('orchestratorgb.engine.telemetry.time.time', return_value=100):
            telemetry.output('keyboard', True, [(4, 5, 6)])
        with patch('orchestratorgb.engine.telemetry.time.time', return_value=106):
            output = telemetry.snapshot()['outputs']['keyboard']
        self.assertEqual(output['status'], 'unavailable')
        self.assertIsNone(output['rendered_colors'])


SERIAL, OTHER = '7A00MADEUPSERIALOFHUBA0000000041', 'B400MADEUPSERIALOFHUBB00000000D6'     # no real hub's


class FanTests(unittest.TestCase):
    """telemetry.poll_hub: what the API says of the twelve fans' hub and of their speeds. The keeper sets the
    speeds (tests/test_stage.py); this worker only tells, from the settings and from what the stage says the
    hub took."""

    def setUp(self):
        self.state, self.telemetry, self.stage = State(None), Telemetry(), stagemod.Stage()
        self.enterContext(patch.object(stagemod, 'LOG'))

    def told(self, *then):
        """What poll_hub tells after a look, and after one more for each of `then`, done between two looks:
        (what the API says after each look, how long it waited after each)."""
        looks, said, todo = [], [], list(then)

        class Changed:
            def clear(inner):
                pass

            def set(inner):
                pass

            def wait(inner, seconds):
                looks.append(seconds)
                said.append(AppAPI(self.state, self.telemetry).snapshot()['observed'])
                if todo:
                    todo.pop(0)()
                else:
                    stop.set()
        stop, kept = StopEvent(), self.state.changed
        self.state.changed = Changed()
        try:
            poll_hub(self.state, self.telemetry, stop, self.stage)
        finally:
            self.state.changed = kept
        return (said[0], looks) if not then else (said, looks)

    def test_a_number_under_the_floor_is_acknowledged_at_the_floor(self):
        self.state.controls({'fan_percent': 10})
        self.stage.taken(SERIAL, [])
        self.stage.fans(dict.fromkeys(STRAND_ORDER, linkhub.FAN_FLOOR))
        observed, _ = self.told()
        self.assertEqual((observed['fan_control']['status'], observed['fan_control']['acknowledged']['fan_percent']), ('ok', 10))



class SavedThemeTests(unittest.TestCase):
    """The settings file names the theme the lights were on. A theme can go: one of a PC's own
    taken out of its folder or made not live, or one a newer version of the project has not."""

    def test_a_saved_theme_this_pc_no_longer_has_is_the_standing_theme_and_the_app_still_starts(self):
        from orchestratorgb.engine.state import State
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'settings.json'
            State(path).controls({'scene': 'ember', 'brightness_percent': 40})
            held = json.loads(path.read_text())
            self.assertEqual(held['scene'], 'ember')
            path.write_text(json.dumps({**held, 'scene': 'gonetheme'}))
            said = io.StringIO()
            with patch('sys.stdout', said):
                state = State(path)
            self.assertEqual((state.data['scene'], state.data['brightness_percent']), ('beads', 40))
            self.assertIn('gonetheme', said.getvalue())
            self.assertEqual(json.loads(path.read_text())['scene'], 'beads')          # and it is what the file holds from then on
            path.write_text(json.dumps({**held, 'scene': 7}))                        # what is not a theme's name at all is still refused
            with self.assertRaises(ValueError):
                State(path)


class OwnershipTests(unittest.TestCase):

    def test_second_owner_is_rejected_and_lock_is_released(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {'XDG_RUNTIME_DIR': directory}):
            with ExitStack() as first, ExitStack() as second:
                lock_instance(first, 'rgb-app')
                with self.assertRaises(RuntimeError):
                    lock_instance(second, 'rgb-app')
            with ExitStack() as third:
                lock_instance(third, 'rgb-app')

    def test_a_second_program_is_rejected_too_and_let_in_once_the_first_has_gone(self):
        # the same on Linux (flock) and on Windows (msvcrt.locking): another process, not only another handle
        asks = ('import sys; from contextlib import ExitStack; from orchestratorgb.engine.app import lock_instance\n'
                'with ExitStack() as stack:\n'
                '    try:\n'
                '        lock_instance(stack, "rgb-app")\n'
                '    except RuntimeError as error:\n'
                '        print("refused:", error)\n'
                '    else:\n'
                '        print("let in")\n')
        root = str(Path(__file__).resolve().parents[1])
        with tempfile.TemporaryDirectory() as directory:
            env = dict(os.environ, XDG_RUNTIME_DIR=directory, PYTHONPATH=root)

            def other():
                return subprocess.run([sys.executable, '-c', asks], env=env, capture_output=True, text=True, timeout=60).stdout.strip()
            with patch.dict('os.environ', {'XDG_RUNTIME_DIR': directory}):
                with ExitStack() as first:
                    lock_instance(first, 'rgb-app')
                    self.assertEqual(other(), 'refused: rgb-app already owns the hardware')
                self.assertEqual(other(), 'let in')

    @unittest.skipUnless(os.name == 'nt', "Windows' own place for the lock")
    def test_on_windows_the_lock_is_in_this_users_own_folder_when_no_other_is_named(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {'LOCALAPPDATA': directory}):
            os.environ.pop('XDG_RUNTIME_DIR', None)
            with ExitStack() as stack:
                lock_instance(stack, 'rgb-app')
                self.assertTrue((Path(directory) / 'rgb-hardware' / 'rgb-app.lock').exists())

    def test_keyboard_hard_limit_precedes_any_transport(self):
        keyboard = Galleon.__new__(Galleon)
        keyboard.transfer = Mock()
        with self.assertRaises(ValueError):
            keyboard.write_raw(bytes(MAX_DATA + 3))
        keyboard.transfer.assert_not_called()

    def test_keyboard_colours_fit_the_packets(self):
        keyboard = Galleon.__new__(Galleon)
        keyboard.transfer = Mock()
        keyboard.last_ka = keyboard.last_sw = time.monotonic()
        colours = bytes(i % 251 for i in range(MAX_DATA))
        keyboard.write_raw(colours)
        calls = [call.args for call in keyboard.transfer.call_args_list]
        self.assertEqual([command for command, _ in calls],
                         [galleon.CMD_WRITE_COLOR] + [galleon.CMD_SUB_COLOR] * (len(calls) - 1))
        for command, chunk in calls:
            self.assertLessEqual(len(galleon.HEADER) + len(command) + len(chunk), galleon.PKT)
        self.assertEqual(b''.join(chunk for _, chunk in calls),
                         struct.pack('<H', MAX_DATA) + bytes(2) + galleon.DATA_SET_COLOR + colours)

    def test_keyboard_always_gets_the_whole_frame(self):
        # 146 slots are 438 bytes; the keyboard is sent 440, the size the whole bar was seen to take
        keyboard = Galleon.__new__(Galleon)
        keyboard.transfer = Mock()
        keyboard.last_ka = keyboard.last_sw = time.monotonic()
        colours = bytes([9]) * (galleon.LED_COUNT * 3)
        keyboard.write_raw(colours)
        sent = b''.join(call.args[1] for call in keyboard.transfer.call_args_list)
        self.assertEqual(sent, struct.pack('<H', MAX_DATA) + bytes(2) + galleon.DATA_SET_COLOR
                         + colours + bytes(MAX_DATA - len(colours)))

    def test_keyboard_opens_only_its_command_interface(self):
        # Interface 0 is the one the PC types through: a node that describes itself as a
        # keyboard must be refused even if the numbering says it is interface 1.
        typing = bytes.fromhex('05010906a101850805089503')
        with tempfile.TemporaryDirectory() as directory:
            node = Path(directory, 'device')
            node.mkdir()
            (node / 'uevent').write_text('HID_ID=0003:00001B1C:00002B0C\nHID_PHYS=usb-0000:2b:00.3-2/input1\n')
            (node / 'report_descriptor').write_bytes(typing)
            with patch('orchestratorgb.devices.galleon.glob.glob', return_value=[str(node / 'uevent')]):
                with self.assertRaisesRegex(OSError, 'not its command interface'):
                    galleon.find_node()
            (node / 'report_descriptor').write_bytes(galleon.COMMAND_DOOR + bytes(20))
            with patch('orchestratorgb.devices.galleon.glob.glob', return_value=[str(node / 'uevent')]):
                self.assertTrue(galleon.find_node().startswith('/dev/'))

    def test_the_engines_hub_is_the_stage_the_keeper_holds(self):
        self.assertIs(Hub, stagemod.Stage)
        hub = Hub()
        self.assertFalse(hub.poll(0.0))                 # nobody holds it: no frame is worth packing
        self.assertEqual((hub.client, hub.connections, hub.opening), (None, 0, None))
        self.assertIn('not taken', hub.reason)

    @staticmethod
    def settle(peripheral):
        thread = peripheral.opening
        if thread is not None:
            thread.join(2)

    def test_onboard_peripheral_is_never_opened(self):
        opener = Mock()
        peripheral = Peripheral('keyboard', opener)
        self.assertFalse(peripheral.poll(0, wanted=False))
        self.assertIsNone(peripheral.opening)
        opener.assert_not_called()
        self.assertIn('onboard', peripheral.reason)

    def test_onboard_hands_an_open_peripheral_back(self):
        device = Mock()
        peripheral = Peripheral('keyboard', Mock(return_value=device))
        peripheral.poll(0)
        self.settle(peripheral)
        self.assertIs(peripheral.dev, device)
        self.assertIsNone(peripheral.reason)
        self.assertFalse(peripheral.poll(1, wanted=False))
        device.close.assert_called_once_with(True)
        self.assertIsNone(peripheral.dev)

    def stand(self):
        os = Mock()
        os.open.return_value = 7
        patcher = patch.object(st100, 'os', os)
        patcher.start()
        self.addCleanup(patcher.stop)
        with patch('builtins.print'):
            return st100.Stand('/dev/hidraw99'), os

    def test_stand_takes_software_mode_then_nine_colors_per_packet(self):
        stand, os = self.stand()
        os.open.assert_called_once_with('/dev/hidraw99', os.O_RDWR)
        self.assertEqual(os.write.call_args_list[0].args, (7, bytes((0, 7, 4, 2)) + bytes(61)))
        payload = bytes(range(1, 28))
        stand.send(payload)
        sent = os.write.call_args_list[-1].args[1]
        self.assertEqual(len(sent), 65)        # report id 0 + the 64-byte report
        self.assertEqual(sent[:5], bytes((0, 7, 0x22, 0x14, 0)))
        self.assertEqual(sent[5:32], payload)
        self.assertEqual(sent[32:], bytes(33))

    def test_stand_reasserts_software_mode_and_hands_back_on_close(self):
        stand, os = self.stand()
        with patch('orchestratorgb.devices.st100.time.monotonic', return_value=stand.last_sw + st100.REASSERT_S + 1):
            stand.send(bytes(27))
        self.assertEqual([c.args[1][:4] for c in os.write.call_args_list[1:]],
                         [bytes((0, 7, 4, 2)), bytes((0, 7, 0x22, 0x14))])
        stand.close(restore=True)
        self.assertEqual(os.write.call_args_list[-1].args[1][:4], bytes((0, 7, 4, 1)))   # its own lighting
        os.close.assert_called_once_with(7)
        stand, os = self.stand()
        stand.close(restore=False)
        self.assertEqual(os.write.call_count, 1)
        os.close.assert_called_once_with(7)


class HTTPTests(unittest.TestCase):
    def setUp(self):
        self.state, self.telemetry = State(None), Telemetry()
        self.api = AppAPI(self.state, self.telemetry, hardware=False)
        self.server = Server(('127.0.0.1', 0), self.api)
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def request(self, method, path, body=None, headers=None):
        headers = headers or {}
        if isinstance(body, dict):
            body = json.dumps(body)
            headers.setdefault('Content-Type', 'application/json')
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        connection.request(method, path, body, headers)
        response = connection.getresponse()
        status, value = response.status, json.loads(response.read())
        connection.close()
        return status, value

    def test_acceptance_does_not_claim_hardware_success(self):
        status, value = self.request('PUT', '/v1/controls', {'fan_percent': 55})
        self.assertEqual(status, 202)
        self.assertEqual(value['desired']['fan_percent'], 55)
        status, value = self.request('GET', '/v1/state')
        self.assertEqual(value['observed']['fan_control']['status'], 'unavailable')
        self.assertIsNone(value['observed']['psu']['output_watts'])

    def test_gpu_and_psu_fans_are_discoverable_but_not_writable(self):
        self.telemetry.put('sensors', [{'id': 'sensor-1', 'chip': 'amdgpu', 'device_path': '/sys/devices/0000:2a:00.0',
                                       'name': 'fan1', 'unit': 'rpm', 'value': 991, 'status': 'ok', 'updated_unix': time.time()}])
        status, result = self.request('GET', '/v1/fans')
        by_id = {d['id']: d for d in result['devices']}
        self.assertIn('psu', by_id)
        gpu = by_id['gpu-0000:2a:00.0']
        self.assertEqual(gpu['rpm'], 991)
        self.assertNotIn('fan_speed', gpu['capabilities'])
        self.assertEqual(self.request('GET', '/v1/devices/gpu-0000:2a:00.0')[1]['rpm'], 991)
        self.assertEqual(self.request('PUT', '/v1/fans/gpu-0000:2a:00.0', {'percent': 50})[0], 404)

    def test_remote_bind_requires_token(self):
        with self.assertRaises(ValueError):
            Server(('0.0.0.0', 0), self.api)

    def test_origin_host_and_token_checks(self):
        self.assertEqual(self.request('PUT', '/v1/controls', {'fan_percent': 80},
                                      {'Origin': 'https://example.com'})[0], 403)
        self.assertEqual(self.request('GET', '/v1/state', headers={'Host': 'evil.example'})[0], 403)
        self.server.token = 'x' * 32
        self.assertEqual(self.request('GET', '/v1/state')[0], 401)
        self.assertEqual(self.request('GET', '/v1/state', headers={'Authorization': 'Bearer ' + 'x' * 32})[0], 200)

    def test_all_declared_get_endpoints_respond(self):
        status, document = self.request('GET', '/openapi.json')
        self.assertEqual(status, 200)
        for path, methods in document['paths'].items():
            if 'get' in methods and '{' not in path:
                with self.subTest(path=path):
                    self.assertEqual(self.request('GET', path)[0], 200)

    def test_the_show_clock_is_said_as_the_show_time_at_a_reading_of_the_stopwatch(self):
        self.assertEqual(self.request('GET', '/v1/show'), (200, {'show': None}))     # an app with no show clock says so
        from orchestratorgb.link import beat
        ticks = iter([50.0])
        self.api.show = beat.ShowClock(lambda: beat.EPOCH + 31_536_000.25, lambda: next(ticks))    # began at 50 on the stopwatch
        with patch.object(time, 'monotonic', return_value=62.5):
            status, said = self.api.dispatch('GET', '/v1/show')
        self.assertEqual((status, said), (200, {'show': 31_536_012.75, 'stopwatch': 62.5}))
        self.assertEqual(said['show'] - said['stopwatch'], 31_536_000.25 - 50.0)        # how far the show is ahead: what a reader keeps
        status, said = self.request('GET', '/v1/show')                                 # ... and through the door, as JSON keeps it
        self.assertEqual((status, sorted(said)), (200, ['show', 'stopwatch']))
        self.assertAlmostEqual(said['show'] - said['stopwatch'], 31_536_000.25 - 50.0, places=5)
        self.assertEqual(self.request('PUT', '/v1/show', {'show': 1})[0], 404)          # read only

    def test_batch_and_per_device_roundtrip(self):
        body = {'fan-1': {'mode': 'solid', 'color': [12, 34, 56]}, 'ram-1': {'mode': 'off'}}
        self.assertEqual(self.request('PUT', '/v1/lighting', body)[0], 202)
        status, result = self.request('GET', '/v1/lighting/fan-1')
        self.assertEqual(result['desired']['color'], [12, 34, 56])
        self.assertEqual(result['led_count'], 34)

    def test_the_deck_reads_say_no_deck_without_hardware_and_take_no_writes(self):
        status, deck = self.request('GET', '/v1/deck')
        self.assertEqual((status, deck['present'], deck['page'], deck['level'], deck['keys']), (200, False, None, None, [None] * 12))
        status, screen = self.request('GET', '/v1/deck/screen')
        self.assertEqual((status, screen['jpeg'], screen['width'], screen['height']), (200, None, None, None))
        self.assertEqual(self.request('GET', '/v1/state')[1]['observed']['deck'], {'revision': deck['revision'], 'page': None})
        self.assertEqual(self.request('PUT', '/v1/deck', {'keys': [None] * 12})[0], 404)
        self.assertEqual(self.request('PUT', '/v1/deck/screen', {'jpeg': None})[0], 404)
        self.assertEqual(self.request('POST', '/v1/deck', {})[0], 405)
        self.assertEqual(self.request('GET', '/v1/deck', headers={'Origin': 'https://example.com'})[0], 403)
        self.assertEqual(self.request('GET', '/v1/deck/screen', headers={'Host': 'evil.example'})[0], 403)
        self.server.token = 'x' * 32
        self.assertEqual(self.request('GET', '/v1/deck')[0], 401)
        self.assertEqual(self.request('GET', '/v1/deck', headers={'Authorization': 'Bearer ' + 'x' * 32})[0], 200)

    def test_the_deck_reads_carry_the_apps_own_pictures_and_state_names_their_revision(self):
        import base64
        import types
        from PIL import Image
        from orchestratorgb.devices.deck import deck_view
        ember = types.SimpleNamespace(steady={9: ('icon', 'ember', False)}, still=lambda identity: Image.new('RGB', (160, 160), (230, 90, 10)))
        owners = (None,) * 9 + (ember, None, None)
        view = self.telemetry.deck
        view.opened()
        for now in (0.0, deck_view.STAND_S):
            view.note(now, deck_view.shown(owners, {9}), owners, 0.75, 'main')
        view.lcd = Image.new('RGB', (720, 384), (10, 20, 200))
        status, deck = self.request('GET', '/v1/deck')
        self.assertEqual((status, set(deck)), (200, {'revision', 'present', 'page', 'level', 'keys', 'names', 'dials'}))
        self.assertEqual((deck['present'], deck['page'], deck['level']), (True, 'main', 0.75))
        self.assertEqual([k for k, still in enumerate(deck['keys']) if still], [9])
        still = Image.open(io.BytesIO(base64.b64decode(deck['keys'][9])))
        self.assertEqual((still.format, still.size), ('JPEG', (80, 80)))
        self.assertLessEqual(max(abs(a - b) for a, b in zip(still.getpixel((40, 40)), (230, 90, 10))), 3)
        self.assertEqual(self.request('GET', '/v1/state')[1]['observed']['deck'], {'revision': deck['revision'], 'page': 'main'})
        status, screen = self.request('GET', '/v1/deck/screen')
        picture = Image.open(io.BytesIO(base64.b64decode(screen['jpeg'])))
        self.assertEqual((status, picture.format, picture.size, screen['width'], screen['height']), (200, 'JPEG', (240, 128), 240, 128))
        self.assertEqual(self.request('GET', '/v1/deck/screen')[1], screen)     # within its second: the same still
        view.closed()
        self.assertFalse(self.request('GET', '/v1/deck')[1]['present'])
        self.assertIsNone(self.request('GET', '/v1/deck/screen')[1]['jpeg'])


if __name__ == '__main__':
    unittest.main()
