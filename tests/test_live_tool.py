"""tools/verify/live.py, the running app checked after a change goes live: what it may touch.
Every command it runs but the restart only reads, and it never restarts the services while
the screen saver shows or with a half-done edit in what they load. A made-up PC stands in for
this one, so no test reaches a service, a port or systemctl (a guard fails any test that
tries), and nothing waits on a clock."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools' / 'verify'))
import live      # noqa: E402


START = 1_794_882_164.0         # the made-up run began 2026-11-16 21:22:44, in the zone its own lines name
LIGHTS = [('fan-1', 34), ('fan-3', 18), ('keyboard', 146), ('deck-lcd', 1), ('mouse', 4)]
LATE = {'n': 1024, 'p50': 8.37, 'p90': 12.91, 'max': 16.45}     # /health's hub_latency_ms, as a real run said it
EXEC = ('{ path=/usr/bin/python3 ; argv[]=/usr/bin/python3 -m orchestratorgb ; ignore_errors=no ; start_time=[Mon '
        '2026-11-16 21:22:44 EST] ; stop_time=[n/a] ; pid=1935156 ; code=(null) ; status=0/0 }')

# The start of rgb-app's run at START as its journal has it: (seconds in, line, from systemd).
START_LINES = [
    (0.0, 'Started rgb-app.service - RGB hardware API and engine.', True),
    (0.16, '2026-11-16 21:22:44,196 INFO orchestratorgb.engine.app: RGB API listening on http://127.0.0.1:27600 (hardware=True)', False),
    (0.37, 'headset stand: ST100 RGB on /dev/hidraw11 (9 LEDs)', False),
    (0.37, "streaming to controller 0: 'iCUE LINK System Hub' (328 LEDs) — its lights handed over, the hub "
           "service's own renderer paused", False),
    (0.37, 'mouse: NIGHTSWORD RGB through the hub service (controller 2, 4 LEDs)', False),
    (0.38, 'standing colors on — passes begin', False),
    (0.38, 'mousepad: MM700 RGB through the hub service (controller 1, 3 LEDs)', False),
    (0.38, '{"status": "unavailable", "output_watts": null, "input_watts": null, "reason": "Waiting for '
           'validated PSU sensor replies"}', False),
    (0.39, 'deck: Galleon Stream Deck on /dev/hidraw4 (fw 3.06.002, 12 keys + 2 rings + LCD)', False),
    (0.90, 'keyboard: GALLEON 100 SD on /dev/hidraw1 (fw 2.3.88, 146 LEDs)', False),
    (1.39, '{"status": "ok", "output_watts": 210.7}', False),
    (3.39, 'pacing: the hub acknowledged 87 of 95 frames a second — running the fans at 95 fps', False),
    (3.75, 'strip claimed — the register is computing (board lights claimed)', False),
    (40.0, 'deck: theme -> ember', False),
    (40.1, 'theme change — retinting', False),
    (90.0, 'deck: theme -> beads (remote)', False),
]


def entry(when, text, run, systemd=False):
    """One journal entry as journalctl -o json gives it: the service's own lines carry
    _SYSTEMD_INVOCATION_ID, systemd's lines about the unit USER_INVOCATION_ID."""
    out = {'MESSAGE': text, '__REALTIME_TIMESTAMP': str(int(when * 1e6))}
    if systemd:
        out.update(USER_INVOCATION_ID=run, SYSLOG_IDENTIFIER='systemd')
    else:
        out.update(_SYSTEMD_INVOCATION_ID=run, SYSLOG_IDENTIFIER='python3')
    return out


def layout(lights=LIGHTS, revision='0d3b95f5'):
    devices, first = [], 0
    for name, count in lights:
        devices.append({'id': name, 'kind': 'fan', 'name': name, 'led_count': count, 'first_led': first})
        first += count
    return {'format': 'rgb8-lights-v1', 'revision': revision, 'led_total': first, 'devices': devices}


def frame(laid, carried):
    """One rgb8-lights-v1 frame of that layout, in base64, with the bits of `carried` set."""
    devices = laid['devices']
    mask = bytearray((len(devices) + 7) // 8)
    for k, device in enumerate(devices):
        if device['id'] in carried:
            mask[k // 8] |= 1 << (k % 8)
    raw = bytes([1]) + bytes.fromhex(laid['revision']) + bytes(mask) + bytes(3 * laid['led_total'])
    return base64.b64encode(raw).decode()


def sse(events, tail=''):
    return 'retry: 1500\n\n' + ''.join(f'event: {name}\nid: {ident}\ndata: {data}\n\n' for name, ident, data in events) + tail


def stream_text(laid=None, carried=None, count=126, per_s=95 / 3):
    """Four seconds of the viewer's stream: its layout, light frames every third engine frame, a
    heartbeat, the screen, and an event cut off where the reading stopped."""
    laid = laid or layout()
    carried = {name for name, _ in LIGHTS if name != 'deck-lcd'} if carried is None else carried
    events = [('lighting-layout', 1000, json.dumps(laid)), ('screen', 1000, '{"saver":false,"scene":"firefly","lit":false}')]
    events += [('lighting', 1000 + round(k * 1000 / per_s), frame(laid, carried)) for k in range(count)]
    events.append(('heartbeat', 2000, '{"colors_age_ms":8}'))
    return sse(events, tail='event: lighting\nid: 9999\ndata: AQ2N')


def light(name, count, status='ok', reason=None, mode='scene', colours=True):
    device = {'id': name, 'name': name, 'led_count': count, 'capabilities': ['lighting'],
              'output': {'status': status, 'reason': reason,
                         'rendered_colors': [[0, 0, 0]] * count if colours and status == 'ok' else None},
              'lighting': {'mode': mode, 'brightness_percent': 100}}
    if name.startswith('fan-'):
        device.update(capabilities=['lighting', 'fan_speed', 'rpm', 'temperature'], rpm=1004,
                      temperature_c=23.4 if count == 34 else None)      # an LX fan has no temperature
    return device


def devices():
    out = [light(name, count, colours=name != 'deck-lcd') for name, count in LIGHTS]
    out.append({'id': 'psu', 'name': 'A made-up supply', 'capabilities': ['power', 'rpm', 'temperature'],
                'telemetry': {'status': 'ok', 'output_watts': 163.3}, 'rpm': 0, 'temperature_c': 37.5})
    out.append({'id': 'gpu-0000:0c:00.0', 'name': 'AMD GPU 0000:0c:00.0', 'capabilities': ['rpm', 'temperature', 'power'],
                'rpm': 1006.0, 'temperature_c': 43.0, 'sensors': [{'unit': 'W', 'name': 'PPT', 'value': 30.0, 'status': 'ok'}]})
    return out


class FakePC:
    """This PC as the checks see it, made up: systemd, the app, the viewer, the journal and git
    answer from what is set here; the clock moves only when the checks wait."""

    def __init__(self, checkout='/made/up/RGB'):
        self.clock = START + 7000.0
        self.started, self.run = START, 'run-1'
        self.checkout = checkout
        self.app_lines = list(START_LINES)
        self.fps, self.target, self.latency, self.per_s = 95.0, 95, dict(LATE), 85.0
        self.stalls = lambda up: 9
        self.fan_control, self.restarts_by_systemd = 'ok', 0
        self.devices = devices()
        self.deck = {'present': True, 'page': 'main', 'dials': {'left': {'sets': 'brightness', 'value': '0 %'},
                                                                'right': {'sets': 'fans', 'value': '50 %'}}}
        self.stream = stream_text()
        self.saver_on, self.openrgb, self.status = (False, False), '', ''
        self.load_answer = lambda module: (True, '')
        self.restart_answer = (0, '')
        self.restarts, self.loads = [], []

    def now(self):
        return self.clock

    def wait(self, seconds):
        self.clock += seconds

    def show(self, units):
        blocks = []
        for unit in units:
            app = unit == 'rgb-app'
            blocks.append('\n'.join([
                f'Id={unit}.service', 'ActiveState=active', 'SubState=running',
                f'ActiveEnterTimestamp=@{int(self.started if app else START - 1900)}',
                f'MainPID={1935156 if app else 1866934}', f'NRestarts={self.restarts_by_systemd if app else 0}',
                f'InvocationID={self.run if app else "viewer-run"}', f'WorkingDirectory={self.checkout}', f'ExecStart={EXEC}']))
        return '\n\n'.join(blocks) + '\n'

    def health(self):
        up = self.clock - self.started
        return {'status': 'ok', 'uptime_seconds': up, 'fan_control': self.fan_control,
                'engine': {'frames': int(self.fps * up), 'stalls': self.stalls(up), 'target_fps': self.target,
                           'scene': 'firefly', 'hub_latency_ms': self.latency, 'updated_unix': self.clock}}

    def fetch(self, path, timeout=5):
        answers = {'/health': self.health,
                   '/v1/state': lambda: {'desired': {'scene': 'firefly', 'brightness_percent': 0},
                                         'observed': {'hub_frames': {'per_s': self.per_s, 'updated_unix': self.clock},
                                                      'fan_control': {'status': self.fan_control}}},
                   '/v1/devices': lambda: {'devices': self.devices},
                   '/v1/deck': lambda: self.deck}
        return 200, 'application/json', json.dumps(answers[path]()).encode()

    def viewer_get(self, path, seconds=None, timeout=5):
        if path == '/api/stream':
            return 200, 'HTTP/1.0 200 OK\r\nContent-Type: text/event-stream', self.stream
        if path == '/case':
            return 200, 'HTTP/1.0 200 OK\r\nContent-Type: text/html; charset=utf-8', \
                '<!doctype html>\n<html lang="en"><head><title>Live fans</title></head></html>'
        if path == '/api/viewer':
            return 200, 'HTTP/1.0 200 OK', json.dumps({'stream': {'lighting_hz_max': 30}})
        return 200, 'HTTP/1.0 200 OK', '{"status":"ok","service":"rgb-viewer","api_version":1}'

    def journal(self, unit, since):
        if unit == 'rgb-viewer':
            return [entry(START - 1900, 'Started rgb-viewer.service - RGB PC viewer for Home Assistant.', 'viewer-run', True),
                    entry(START - 1899.9, 'Fan LED map: http://127.0.0.1:27602', 'viewer-run')]
        # the run before ends in the same second the run now going starts: its lines must not count
        out = [entry(self.started - 0.3, 'lighting stopped after 77080 frames; 12 stalls', 'run-0')]
        out += [entry(self.started + at, text, self.run, systemd) for at, text, systemd in self.app_lines
                if self.started + at <= self.clock]
        return out

    def processes(self):
        return self.openrgb

    def saver(self):
        return self.saver_on

    def git_status(self, checkout):
        return self.status

    def load(self, checkout, python, module):
        self.loads.append(module)
        return self.load_answer(module)

    def restart(self, units):
        self.restarts.append(tuple(units))
        code, said = self.restart_answer
        if code == 0:               # a new run: its own id, its own journal and frames, Time Warp off
            self.started, self.run, self.app_lines = self.clock + 0.03, f'run-{len(self.restarts) + 1}', list(START_LINES)
            self.deck['dials']['left'] = {'sets': 'brightness', 'value': '0 %'}
        return code, said


class FakeStamp:
    """tools/verify/stamp.py as the restart uses it: what it was asked, and when."""

    def __init__(self, pc):
        self.pc, self.calls = pc, []

    def begin(self, root):
        self.calls.append(('begin', str(root), len(self.pc.restarts)))      # how many restarts had happened then
        return {'base': 'abc123', 'changed': {}}

    def record(self, root, stage, ok, summary, view=None, judge='tree', scope=None):
        self.calls.append(('record', stage, ok, summary, view, scope))
        return Path('/made/up/.git/verify/stamps/1-live.json')


def failures(report):
    return [f['says'] for f in report.findings if f['level'] == 'fail']


def said(report, check):
    return ' | '.join(f['says'] for f in report.findings if f['check'] == check)


class Guarded(unittest.TestCase):
    """No test here may reach this PC: a program run or a line opened fails the test at once."""

    def setUp(self):
        def refuse(*args, **kwargs):
            raise AssertionError(f'a test reached the PC: {args[:2]}')
        for target in ('subprocess.run', 'socket.create_connection', 'urllib.request.OpenerDirector.open'):
            patcher = mock.patch(target, side_effect=refuse)
            patcher.start()
            self.addCleanup(patcher.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.record = self.folder / 'state' / 'rgb' / 'verify-live.json'
        patcher = mock.patch.dict(live.os.environ, {'XDG_RUNTIME_DIR': str(self.folder)})    # no screen saver's lock here
        patcher.start()
        self.addCleanup(patcher.stop)


class ReadingTests(Guarded):
    def test_every_command_it_runs_but_the_restart_only_reads(self):
        pc = live.PC()
        ran = []
        with mock.patch.object(live.PC, 'run', side_effect=lambda *c, **k: ran.append(c) or (0, '', '')):
            pc.show(live.UNITS)
            pc.journal('rgb-app', START)
            pc.processes()
            pc.saver()
            pc.git_status(Path('/made/up/RGB'))
            pc.restart(live.UNITS)
        self.assertEqual(ran[0], ('systemctl', '--user', 'show', '--timestamp=unix', '-p', ','.join(live.SHOW),
                                  'rgb-app', 'rgb-viewer'))
        self.assertEqual(ran[1], ('journalctl', '--user', '-u', 'rgb-app', '--since', f'@{int(START)}', '-o', 'json',
                                  '--no-pager'))
        self.assertEqual(ran[2], ('pgrep', '-a', '-i', 'openrgb'))
        self.assertEqual(ran[3], ('systemctl', '--user', 'is-active', 'rgb-screensaver'))
        self.assertEqual(ran[4][:4], ('git', '-C', '/made/up/RGB', 'status'))
        self.assertEqual(ran[5], ('systemctl', '--user', 'restart', 'rgb-app', 'rgb-viewer'))     # the one change


class RestartTests(Guarded):
    def setUp(self):
        super().setUp()
        self.pc = FakePC()
        self.stamp = FakeStamp(self.pc)
        patcher = mock.patch.object(live, 'stamp', self.stamp)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_it_will_not_restart_while_the_screen_saver_shows(self):
        self.pc.saver_on = (True, True)
        report = live.restart(self.pc, self.record, force=True)
        self.assertFalse(report.ok)
        self.assertEqual(failures(report), ['not restarted: the screen saver is showing: restart once it has ended'])
        self.assertEqual((self.pc.restarts, self.stamp.calls), ([], []))
        self.assertIn('a restart was asked for and not made', live.words(report))

    def test_it_will_not_restart_through_a_dictation_force_or_not(self):
        self.pc.app_lines += [(40.0, 'deck: dictation on', False), (55.0, 'deck: dictation off', False),
                              (90.0, 'deck: dictation on', False)]
        report = live.restart(self.pc, self.record, force=True)
        self.assertFalse(report.ok)
        self.assertEqual(failures(report), ['not restarted: a dictation is going from the deck: a restart would stop it '
                                            'in the middle of what is being said; restart once it is off'])
        self.assertEqual((self.pc.restarts, self.stamp.calls), ([], []))
        self.pc.app_lines.append((120.0, 'deck: dictation off (the service ended it)', False))
        self.assertNotIn('dictation', ' '.join(failures(live.restart(self.pc, self.record, force=True))))
        self.assertEqual(len(self.pc.restarts), 1)                      # it is off: the restart goes ahead

    def test_what_the_journal_says_last_of_a_dictation_is_what_stands(self):
        self.assertFalse(live.dictating([]))
        self.assertFalse(live.dictating(['deck: theme -> ember', 'deck: number pad on']))
        self.assertTrue(live.dictating(['deck: dictation on']))
        self.assertFalse(live.dictating(['deck: dictation on', 'deck: dictation off (its page could not be shown)']))
        self.assertTrue(live.dictating(['deck: dictation on', 'deck: dictation off', 'deck: time warp -> red', 'deck: dictation on']))
        self.assertFalse(live.dictating(['a line that says deck: dictation on in its middle']))

    def test_a_half_done_edit_is_never_loaded_force_or_not(self):
        root = self.folder / 'RGB'
        (root / 'orchestratorgb').mkdir(parents=True)
        (root / 'orchestratorgb' / '__init__.py').write_text('')                  # a checkout's app folder, known by it
        (root / 'orchestratorgb' / 'thing.py').write_text('X = hashf(1)\n')          # another session's edit, half done
        self.pc.checkout, self.pc.status = str(root), ' M orchestratorgb/thing.py\0'
        self.pc.load_answer = lambda module: (False, "Traceback ...\nNameError: name 'hashf' is not defined")
        report = live.restart(self.pc, self.record, force=True)
        self.assertEqual((self.pc.restarts, self.stamp.calls), ([], []))
        self.assertEqual(self.pc.loads, ['orchestratorgb.thing', *live.entry_modules(root)])     # the edit, then the services' first files
        self.assertIn("not restarted: orchestratorgb.thing does not load in a fresh Python: NameError: name 'hashf' is not defined",
                      failures(report))
        self.assertIn(f'uncommitted in {root}/orchestratorgb, which the restart loads: orchestratorgb/thing.py', said(report, 'checkout'))


if __name__ == '__main__':
    unittest.main()
