"""tools/verify/live.py, the running app checked after a change goes live: each piece tried on
canned answers (systemd's, the app's, the viewer's, and journal lines as they were written on
the days its rules come from). A made-up PC stands in for this one, so no test reaches a
service, a port or systemctl (a guard fails any test that tries), and nothing waits on a clock.
Two run a program: a fresh Python, and git in a made-up repository for the live stamp."""
import base64
from contextlib import redirect_stdout
import io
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

REAL_RUN = subprocess.run       # for git alone, in the stamp's own test (the guard refuses every other program)
GIT_ENV = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't',
           'GIT_COMMITTER_EMAIL': 't@t', 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}

START = 1_794_882_164.0         # the made-up run began 2026-11-16 21:22:44, in the zone its own lines name
LIGHTS = [('fan-1', 34), ('fan-3', 18), ('keyboard', 146), ('deck-lcd', 1), ('mouse', 4)]
LATE = {'n': 1024, 'p50': 8.37, 'p90': 12.91, 'max': 16.45}     # /health's hub_latency_ms, as a real run said it
EXEC = ('{ path=/usr/bin/python3 ; argv[]=/usr/bin/python3 -m ledlab ; ignore_errors=no ; start_time=[Mon '
        '2026-11-16 21:22:44 EST] ; stop_time=[n/a] ; pid=1935156 ; code=(null) ; status=0/0 }')

# The start of rgb-app's run at START as its journal has it: (seconds in, line, from systemd).
START_LINES = [
    (0.0, 'Started rgb-app.service - RGB hardware API and engine.', True),
    (0.16, '2026-11-16 21:22:44,196 INFO ledlab.app: RGB API listening on http://127.0.0.1:27600 (hardware=True)', False),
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
    (40.1, 'day/night or theme change — retinting', False),
    (90.0, 'deck: theme -> beads (remote)', False),
]
# A crash, ten times over: a saved scene the code does not know.
CRASH = ['Traceback (most recent call last):',
         '  File "<frozen runpy>", line 198, in _run_module_as_main',
         '  File "/home/owner/RGB/ledlab/__main__.py", line 3, in <module>',
         '    raise SystemExit(main())',
         '                     ~~~~^^',
         '  File "/home/owner/RGB/ledlab/app.py", line 56, in main',
         "    state = State(state_dir / 'settings.json')",
         '  File "/home/owner/RGB/ledlab/state.py", line 117, in validate_controls',
         "    raise ValueError('Unknown scene')",
         'ValueError: Unknown scene']
# The deck dropping every 5 s with a Python error, as a Pillow update once made it.
NULL_DROP = ("deck dropped: <method 'resize' of 'ImagingCore' objects> returned NULL without setting an "
             'exception — will retry')
OPENED = 'deck: Galleon Stream Deck on /dev/hidraw4 (fw 3.06.002, 12 keys + 2 rings + LCD)'
TIMEOUT = ("deck dropped: [Errno 110] Connection timed out: ring pixel 3 from deck-rings blocked 5 s; 12 ms "
           'after ring pixel 2 from deck-rings — will retry')


def entry(when, text, run, systemd=False):
    """One journal entry as journalctl -o json gives it: the service's own lines carry
    _SYSTEMD_INVOCATION_ID, systemd's lines about the unit USER_INVOCATION_ID."""
    out = {'MESSAGE': text, '__REALTIME_TIMESTAMP': str(int(when * 1e6))}
    if systemd:
        out.update(USER_INVOCATION_ID=run, SYSLOG_IDENTIFIER='systemd')
    else:
        out.update(_SYSTEMD_INVOCATION_ID=run, SYSLOG_IDENTIFIER='python3')
    return out


def lines(*texts, start=START, every=5.0):
    """Lines for judge_journal: (time, text, from systemd), `every` seconds apart."""
    return [(start + k * every, text, False) for k, text in enumerate(texts)]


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
    out.append({'id': 'psu', 'name': 'HX1500i SHIFT', 'capabilities': ['power', 'rpm', 'temperature'],
                'telemetry': {'status': 'ok', 'output_watts': 163.3}, 'rpm': 0, 'temperature_c': 37.5})
    out.append({'id': 'gpu-0000:06:00.0', 'name': 'AMD GPU 0000:06:00.0', 'capabilities': ['rpm', 'temperature', 'power'],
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
                '<!doctype html>\n<html lang="en"><head><title>FRAME 5000D · Live fans</title></head></html>'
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
    def test_systemctl_show_is_read_by_unit_whatever_the_order(self):
        units = live.parse_show(FakePC().show(('rgb-viewer', 'rgb-app')))
        self.assertEqual(sorted(units), ['rgb-app.service', 'rgb-viewer.service'])
        app = units['rgb-app.service']
        self.assertEqual(live.unix_time(app['ActiveEnterTimestamp']), START)
        self.assertEqual(live.exec_path(app['ExecStart']), '/usr/bin/python3')
        self.assertIsNone(live.unix_time(''))           # a unit that never started has no time

    def test_a_service_is_well_only_running_and_never_restarted_by_systemd(self):
        props = live.parse_show(FakePC().show(('rgb-app',)))['rgb-app.service']
        level, _, says = live.judge_service('rgb-app', props, START + 7000)
        self.assertEqual(level, 'ok')
        self.assertIn(f'since {live.clock(START, START + 7000)} (116 min ago), pid 1935156', says)      # in this PC's own time zone
        self.assertEqual(live.judge_service('rgb-app', dict(props, NRestarts='9'), START)[0], 'fail')    # as after the crash above
        level, _, says = live.judge_service('rgb-app', dict(props, ActiveState='failed', SubState='failed'), START)
        self.assertEqual((level, says), ('fail', 'rgb-app is not running (failed/failed)'))

    def test_the_screen_savers_lock_is_read_from_proc_locks_and_never_taken(self):
        dev = live.os.makedev(0, 0x3c)
        locks = ('1: FLOCK  ADVISORY  WRITE 1935156 00:3c:87 0 EOF\n'
                 '2: FLOCK  ADVISORY  WRITE 2966 00:3c:327 0 EOF\n'
                 '2: -> FLOCK  ADVISORY  WRITE 4444 00:3c:500 0 EOF\n')
        self.assertTrue(live.lock_held(locks, dev, 327))
        self.assertFalse(live.lock_held(locks, dev, 500))        # one waiting for it does not hold it
        self.assertFalse(live.lock_held(locks, dev, 328))
        self.assertFalse(live.lock_held(locks, live.os.makedev(0, 0x3d), 327))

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


class EngineTests(Guarded):
    def samples(self, pc, seconds=4):
        out = []
        for k in range(seconds + 1):
            out.append((json.loads(pc.fetch('/health')[2]), json.loads(pc.fetch('/v1/state')[2])))
            pc.wait(1)
        return out

    def test_a_healthy_engine_says_its_numbers(self):
        found, numbers = live.judge_engine(self.samples(FakePC()))
        self.assertEqual([level for level, _, _ in found], ['ok', 'ok', 'ok'])
        self.assertEqual((numbers['fps'], numbers['target_fps'], numbers['new_stalls'], numbers['hub_frames_per_s']),
                         (95.0, 95, 0, 85.0))
        self.assertIn('8.37 ms usually, 12.91 ms for 90 in 100 and 16.45 ms at the slowest (the last 1024)', found[1][2])

    def test_fans_fallen_back_to_36_fail(self):
        pc = FakePC()
        pc.fps, pc.target, pc.per_s = 36.0, 36, 36.0
        found, _ = live.judge_engine(self.samples(pc))
        self.assertEqual(found[0][0], 'fail')
        self.assertIn('the fans run at 36 frames a second, not 95', found[0][2])

    def test_a_slow_engine_fails(self):
        pc = FakePC()
        pc.fps = 80.0
        found, _ = live.judge_engine(self.samples(pc))
        self.assertIn('made 80.0 frames a second, under its aim of 95', found[0][2])

    def test_stalls_that_keep_coming_fail_and_one_does_not(self):
        pc = FakePC()
        pc.stalls = lambda up: 9 + int(up - 7000)             # one more every second
        found, _ = live.judge_engine(self.samples(pc))
        self.assertEqual(found[0][0], 'fail')
        self.assertIn('stalls are climbing: 4 new', found[0][2])
        pc = FakePC()
        pc.stalls = lambda up: 9 if up < 7002 else 10
        found, _ = live.judge_engine(self.samples(pc))
        self.assertEqual(found[0][0], 'ok')
        self.assertIn('1 new stall in', found[0][2])

    def test_a_run_with_many_stalls_is_said(self):
        pc = FakePC()
        pc.stalls = lambda up: 235                          # as many as one real run had
        found, _ = live.judge_engine(self.samples(pc))
        self.assertIn(('note', 'engine'), [(level, check) for level, check, _ in found])

    def test_a_hub_taking_few_frames_or_answering_late_fails(self):
        pc = FakePC()
        pc.per_s = 40.0
        found, _ = live.judge_engine(self.samples(pc))
        self.assertEqual(found[1], ('fail', 'hub', 'the hub took only 40 of the 95 frames a second'))
        pc = FakePC()
        pc.latency = {'n': 1024, 'p50': 21.0, 'p90': 40.0, 'max': 80.0}
        found, _ = live.judge_engine(self.samples(pc))
        self.assertEqual(found[1][0], 'fail')
        pc = FakePC()
        pc.latency = None
        self.assertIn('no frame was timed', live.judge_engine(self.samples(pc))[0][1][2])

    def test_an_engine_that_cannot_be_watched_says_why(self):
        stale = {'status': 'ok', 'engine': {'status': 'unavailable', 'reason': 'engine observations are stale'}}
        found, _ = live.judge_engine([(stale, None), (stale, None)])
        self.assertEqual(found, [('fail', 'engine', 'the engine could not be watched: engine observations are stale')])
        found, _ = live.judge_engine([(None, None), (None, None)])
        self.assertEqual(found[0][2], 'the engine could not be watched: the app does not answer')

    def test_a_fan_setting_never_taken_fails(self):
        pc = FakePC()
        pc.fan_control = 'pending'
        self.assertEqual(live.judge_engine(self.samples(pc))[0][2][0], 'fail')


class DeviceTests(Guarded):
    def test_with_no_record_every_light_must_work(self):
        found, keep = live.judge_devices(devices(), None)
        self.assertEqual(found[0][0], 'ok')
        self.assertIn('no earlier good run is on record', found[1][2])
        self.assertEqual(keep['fan-1']['facets'], ['light', 'rpm', 'temperature'])
        self.assertEqual(keep['fan-3']['facets'], ['light', 'rpm'])          # an LX fan has no temperature to lose
        self.assertEqual(keep['psu']['facets'], ['power', 'rpm', 'temperature'])
        broken = devices()
        broken[2] = light('keyboard', 146, status='unavailable', reason='dropped: [Errno 19] No such device')
        found, _ = live.judge_devices(broken, None)
        self.assertEqual(found[0], ('fail', 'devices', 'devices: keyboard: no lights (dropped: [Errno 19] No such device)'))

    def test_a_light_on_its_own_onboard_lighting_is_as_set(self):
        chosen = devices()
        chosen[2] = light('keyboard', 146, status='unavailable', reason='onboard lighting selected; the app leaves it alone',
                          mode='onboard')
        _, keep = live.judge_devices(devices(), None)
        found, _ = live.judge_devices(chosen, {'when': START, 'devices': keep})
        self.assertEqual(found[0][0], 'ok')
        self.assertIn('keyboard shows its own onboard lighting, as it is set to', said_of(found))

    def test_against_the_record_a_device_gone_or_a_reading_lost_fails(self):
        _, keep = live.judge_devices(devices(), None)
        record = {'when': START, 'devices': keep}
        changed = [d for d in devices() if d['id'] != 'mouse']           # a change that lost it from the code
        changed[0]['rpm'] = None                                          # and fan-1's speed reading
        changed[2]['led_count'] = 140
        found, _ = live.judge_devices(changed, record)
        self.assertEqual(found[0][0], 'fail')
        self.assertIn('mouse is gone', found[0][2])
        self.assertIn('fan-1: no speed reading (none)', found[0][2])
        self.assertIn('keyboard has 140 lights, not 146', found[0][2])

    def test_forget_lets_a_device_go_and_a_new_one_is_said(self):
        _, keep = live.judge_devices(devices(), None)
        record = {'when': START, 'devices': keep}
        changed = [d for d in devices() if d['id'] != 'mouse'] + [light('ram-0', 5)]
        found, _ = live.judge_devices(changed, record, forget=['mouse'])
        self.assertEqual(found[0][0], 'ok')
        self.assertIn('new since the last good run: ram-0', said_of(found))
        self.assertIn('not expected this time, as asked: mouse', said_of(found))

    def test_the_psus_known_dropout_is_said_not_failed(self):
        _, keep = live.judge_devices(devices(), None)
        dropped = devices()
        dropped[5]['telemetry'] = {'status': 'unavailable', 'output_watts': None, 'reason': live.PSU_OFFLINE +
                                   '; a full shutdown has cleared this before'}
        found, keep = live.judge_devices(dropped, {'when': START, 'devices': keep})
        self.assertEqual(found[0][0], 'ok')
        self.assertIn('a full power-off clears', said_of(found))
        self.assertEqual(keep['psu']['facets'], ['rpm', 'temperature'])     # not expected again until it is back


def said_of(found):
    return ' | '.join(says for _, _, says in found)


class JournalTests(Guarded):
    def judge(self, texts, **kwargs):
        return live.judge_journal('rgb-app', lines(*texts, **kwargs))

    def test_a_usual_start_is_clean(self):
        run = [(START + at, text, systemd) for at, text, systemd in START_LINES]
        found, numbers = live.judge_journal('rgb-app', run)
        self.assertEqual(found, [('ok', 'journal', "rgb-app's journal since its start: 16 lines; no Python error, no "
                                  'failed worker, no device dropping again and again; deck USB timeouts: 0 (a known open '
                                  'issue; one or two are no fault)')])
        self.assertEqual(numbers['deck_timeouts'], 0)

    def test_only_the_run_now_going_is_read(self):
        entries = FakePC().journal('rgb-app', START - 1)
        run = live.run_lines(entries, 'run-1', START)
        self.assertEqual(len(run), len(START_LINES))
        self.assertTrue(run[0][2])                                   # systemd's "Started", by its own field
        self.assertNotIn('lighting stopped after 77080 frames; 12 stalls', [text for _, text, _ in run])
        # without the fields, by time
        bare = [{k: v for k, v in e.items() if 'INVOCATION' not in k} for e in entries]
        self.assertEqual(len(live.run_lines(bare, 'run-1', START)), len(START_LINES))

    def test_the_deck_timeouts_are_counted_and_one_or_two_are_no_fault(self):
        found, numbers = self.judge([OPENED, TIMEOUT, OPENED, TIMEOUT, OPENED], every=3600)
        self.assertEqual(found[0][0], 'ok')
        self.assertEqual(numbers['deck_timeouts'], 2)
        self.assertIn('deck USB timeouts: 2', found[0][2])

    def test_a_loop_of_drops_fails(self):
        found, _ = self.judge([OPENED, TIMEOUT] * 5, every=5)
        self.assertEqual(found[0][0], 'fail')
        self.assertIn('the deck dropped 5 times within 1 minute', found[0][2])
        found, _ = self.judge([OPENED, TIMEOUT] * 6, every=50)          # six in ten minutes, never four in one
        self.assertIn('the deck dropped 6 times within 10 minutes', found[0][2])

    def test_the_owner_replugging_a_device_is_no_loop(self):
        # a journal's busiest minute: three drops and their re-opens
        found, _ = live.judge_journal('rgb-app', [
            (START, 'deck dropped: [Errno 19] No such device — will retry', False), (START + 5, OPENED, False),
            (START + 46, 'deck dropped: [Errno 71] Protocol error — will retry', False), (START + 51, OPENED, False),
            (START + 54, 'deck dropped: [Errno 71] Protocol error — will retry', False), (START + 111, OPENED, False)])
        self.assertEqual(found[0][0], 'ok')
        self.assertIn('devices that dropped with a device error (the app opens them again by itself): deck 3', found[1][2])

    def test_a_mouse_or_a_pad_pulled_in_the_middle_of_a_frame_is_a_device_error_in_their_drivers_own_words(self):
        # the mousepad's cable pulled, which the mouse is plugged through
        found, _ = live.judge_journal('rgb-app', [
            (START, 'mouse dropped: writing to the NIGHTSWORD RGB failed (Protocol error) — will retry', False),
            (START + 5, 'mouse: NIGHTSWORD RGB on /dev/hidraw15 (4 LEDs; its DPI and sniper buttons rest while the app lights it)', False),
            (START + 60, 'mousepad dropped: writing to the MM700 RGB failed (No such device) — will retry', False),
            (START + 65, 'mousepad: MM700 RGB on /dev/hidraw13 (3 LEDs)', False)])
        self.assertEqual(found[0][0], 'ok')
        self.assertNotIn('no device error', ' '.join(text for _, _, text in found))

    def test_the_day_the_deck_dropped_every_five_seconds_fails_at_its_first_drop(self):
        found, _ = self.judge([OPENED, NULL_DROP])
        self.assertEqual(found[0][0], 'fail')
        self.assertIn('for a reason that is no device error', found[0][2])
        found, _ = self.judge([OPENED, NULL_DROP] * 12, every=2.5)
        self.assertIn('dropped 12 times within 1 minute', found[0][2])
        self.assertIn('the deck dropped 12 times (first at', found[0][2])
        self.assertEqual(len(found), 1)                     # and it is not said again as a drop that came back

    def test_a_python_error_fails_with_its_place(self):
        found, numbers = self.judge(CRASH, every=0)
        self.assertEqual(found[0][0], 'fail')
        self.assertIn('a Python error: ValueError: Unknown scene (ledlab/state.py, line 117)', found[0][2])
        self.assertEqual(numbers['errors'], 1)

    def test_a_failed_worker_and_systemds_word_that_it_failed_fail(self):
        found, _ = self.judge(['2026-11-16 21:30:02,118 ERROR ledlab.app: lighting failed'])
        self.assertIn('ledlab.app: lighting failed', found[0][2])
        found, _ = live.judge_journal('rgb-app', [(START, 'rgb-app.service: Main process exited, code=exited, '
                                                          'status=1/FAILURE', True)])
        self.assertEqual(found[0][0], 'fail')

    def test_warnings_and_lines_it_has_not_seen_are_said_not_failed(self):
        found, _ = self.judge(['2026-11-16 21:40:00,000 WARNING ledlab.leading: the slave ended the line',
                               'something new the app prints'])
        self.assertEqual([level for level, _, _ in found], ['ok', 'note', 'note'])
        self.assertIn('1 warning', found[1][2])
        self.assertIn('"something new the app prints"', found[2][2])

    def test_the_psus_known_dropout_in_the_journal_is_said(self):
        found, _ = self.judge(['{"status": "unavailable", "output_watts": null, "reason": "' + live.PSU_OFFLINE + '"}'])
        self.assertEqual([level for level, _, _ in found], ['ok', 'note'])

    def test_the_viewers_quiet_journal_is_clean(self):
        run = live.run_lines(FakePC().journal('rgb-viewer', 0), 'viewer-run', None)
        found, _ = live.judge_journal('rgb-viewer', run)
        self.assertEqual(found, [('ok', 'journal', "rgb-viewer's journal since its start: 2 lines; no Python error, no "
                                  'failed worker, no device dropping again and again')])


class StreamTests(Guarded):
    def judge(self, text, lights=None, target=95, hz=30):
        lights = lights or {name: (count, name != 'deck-lcd') for name, count in LIGHTS}
        return live.judge_stream(200, live.parse_sse(text), lights, target, hz, 4)

    def test_events_are_read_and_one_cut_off_at_the_end_is_left_out(self):
        events = live.parse_sse(stream_text(count=3))
        self.assertEqual([name for name, _, _ in events], ['lighting-layout', 'screen', 'lighting', 'lighting', 'lighting',
                                                            'heartbeat'])

    def test_a_good_stream_carries_every_light_at_every_third_frame(self):
        found, numbers = self.judge(stream_text())
        self.assertEqual(found[0][0], 'ok')
        self.assertEqual((numbers['frames'], numbers['frames_per_s'], numbers['expected_per_s']), (126, 31.7, 31.7))
        self.assertIn('each with all 5 lights', found[0][2])
        self.assertFalse(numbers['saver'])

    def test_a_frame_that_does_not_fit_its_layout_fails(self):
        laid = layout()
        text = sse([('lighting-layout', 1, json.dumps(laid)), ('lighting', 2, frame(layout(LIGHTS[:-1]), {'fan-1'})),
                    ('lighting', 3, frame(layout(revision='00000000'), {'fan-1'}))])
        found, _ = self.judge(text)
        self.assertIn('1 its layout never came', found[0][2])
        text = sse([('lighting-layout', 1, json.dumps(laid)),
                    ('lighting', 2, base64.b64encode(base64.b64decode(frame(laid, {'fan-1'}))[:-3]).decode())])
        self.assertIn('bytes where its layout makes', self.judge(text)[0][0][2])

    def test_a_light_the_app_drives_must_be_named_and_carried(self):
        found, _ = self.judge(stream_text(laid=layout(LIGHTS[:-1])))
        self.assertIn("the stream's layout leaves out mouse", found[0][2])
        found, _ = self.judge(stream_text(carried={'fan-1', 'fan-3', 'keyboard'}))
        self.assertIn('frames carry no colours for lights the app drives: mouse', found[0][2])

    def test_frames_too_few_or_none_fail(self):
        found, _ = self.judge(stream_text(per_s=8))          # the sampled frames a viewer without the push gets
        self.assertIn('light frames come 8 a second', found[0][2])
        found, _ = self.judge(stream_text(count=0))
        self.assertIn('no light frame came', found[0][2])
        self.assertEqual(live.judge_stream(0, [], {}, 95, 30, 4)[0][0][0], 'fail')

    def test_at_36_frames_a_second_every_frame_is_pushed(self):
        found, numbers = self.judge(stream_text(per_s=36, count=144), target=36)
        self.assertEqual((found[0][0], numbers['expected_per_s']), ('ok', 36.0))


class TimeWarpTests(Guarded):
    def test_time_warp_is_read_from_this_runs_journal_and_the_deck(self):
        off = {'present': True, 'dials': {'left': {'sets': 'brightness', 'value': '0 %'}}}
        on = {'present': True, 'dials': {'left': {'sets': 'blades', 'value': 'standing still'}}}
        self.assertEqual(live.warp_state(['deck: theme -> ember'], off), (False, 'off'))
        self.assertEqual(live.warp_state(['deck: time warp -> red', 'deck: time warp blades -> clockwise, slow'], on),
                         (True, 'on (red)'))
        self.assertEqual(live.warp_state(['deck: time warp -> red (remote)', 'deck: time warp -> off'], off), (False, 'off'))
        self.assertEqual(live.warp_state([], on), (True, "on (the deck's left dial turns the blades) (the journal and the "
                                                         'deck disagree)'))
        self.assertEqual(live.warp_state(["deck: time warp -> the theme's picture"], {'present': False}),
                         (True, "on (the theme's picture)"))


class CodeTests(Guarded):
    def checkout(self):
        root = self.folder / 'RGB'
        for path, text in {'ledlab/__init__.py': '', 'ledlab/screensaver/__init__.py': '',
                           'ledlab/screensaver/show.py': 'A = 1\n', 'ledlab/screensaver/__main__.py': 'B = 2\n',
                           'ledlab/half.py': 'def half(:\n', 'deploy/rgb-screensaver.desktop': '[Desktop Entry]\n'}.items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(text)
        return root

    def test_every_uncommitted_py_is_compiled_and_loaded_but_a_main(self):
        pc = FakePC()
        changed = live.parse_status(' M ledlab/screensaver/show.py\0 M ledlab/screensaver/__main__.py\0'
                                    '?? deploy/rgb-screensaver.desktop\0 D ledlab/old.py\0')
        root = self.checkout()
        problems, words = live.look_at_code(pc, root, '/usr/bin/python3', changed)
        self.assertEqual(problems, [])
        self.assertEqual(pc.loads, ['ledlab.screensaver.show', 'ledlab.app', 'ledlab.fan_map'])
        self.assertEqual(words, [f'uncommitted in {root}/ledlab, which the restart loads: ledlab/screensaver/show.py, '
                                 'ledlab/screensaver/__main__.py, ledlab/old.py',
                                 f'uncommitted elsewhere in {root}, which the services do not load: '
                                 'deploy/rgb-screensaver.desktop',
                                 '2 uncommitted .py under ledlab/ compile, and 3 modules load in a fresh Python'])

    def test_a_half_done_edit_is_found(self):
        pc = FakePC()
        pc.load_answer = lambda module: (module != 'ledlab.app', "ImportError: cannot import name 'GONE' from 'ledlab.looks'")
        problems, _ = live.look_at_code(pc, self.checkout(), '/usr/bin/python3', [('??', 'ledlab/half.py'),
                                                                                  (' M', 'ledlab/screensaver/show.py')])
        self.assertTrue(problems[0].startswith('ledlab/half.py does not compile: '))
        self.assertEqual(problems[1], "ledlab.app does not load in a fresh Python: ImportError: cannot import name 'GONE' "
                                      "from 'ledlab.looks'")

    def test_nothing_uncommitted_needs_nothing_loaded(self):
        pc = FakePC()
        self.assertEqual(live.look_at_code(pc, self.checkout(), '/usr/bin/python3', []), ([], []))
        self.assertEqual(pc.loads, [])


class FreshPythonTests(unittest.TestCase):
    """A fresh Python of this one, in a folder of its own."""

    def test_a_module_loads_in_a_fresh_python_and_a_broken_one_says_why(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'ledlab').mkdir()
            (root / 'ledlab' / '__init__.py').write_text('')
            (root / 'ledlab' / 'fine.py').write_text('VALUE = 1\n')
            (root / 'ledlab' / 'broken.py').write_text('from .fine import GONE\n')
            pc = live.PC()
            self.assertEqual(pc.load(root, sys.executable, 'ledlab.fine'), (True, ''))
            loaded, words = pc.load(root, sys.executable, 'ledlab.broken')
            self.assertFalse(loaded)
            self.assertIn("cannot import name 'GONE'", live.last_line(words))
            self.assertEqual(list(root.rglob('__pycache__')), [])         # -B: nothing written into the checkout


class CheckTests(Guarded):
    def test_a_healthy_pc_passes_and_becomes_the_record(self):
        pc = FakePC()
        report = live.check(pc, self.record)
        self.assertTrue(report.ok, failures(report))
        self.assertEqual(report.numbers['fps'], 95.0)
        self.assertTrue(report.record['written'])
        self.assertEqual(sorted(json.loads(self.record.read_text())['devices']),
                         ['deck-lcd', 'fan-1', 'fan-3', 'gpu-0000:06:00.0', 'keyboard', 'mouse', 'psu'])
        self.assertEqual(self.record.stat().st_mode & 0o777, 0o600)
        self.assertIn('the scene is firefly at 0 % brightness', said(report, 'scene'))
        self.assertEqual(said(report, 'warp'), 'Time Warp is off')
        self.assertEqual(pc.restarts, [])
        self.assertIn('read only (nothing restarted, so no stamp is written', live.words(report))

    def test_a_failing_run_never_writes_the_record(self):
        live.check(FakePC(), self.record)
        kept = self.record.read_text()
        pc = FakePC()
        pc.devices = [d for d in pc.devices if d['id'] != 'mouse']
        pc.openrgb = '3248 /usr/bin/openrgb --server'
        report = live.check(pc, self.record)
        self.assertFalse(report.ok)
        self.assertIn('devices: mouse is gone', failures(report))
        self.assertIn('OpenRGB is running (3248 /usr/bin/openrgb --server)', ' '.join(failures(report)))
        self.assertEqual(self.record.read_text(), kept)
        report = live.check(pc, self.record, forget=['mouse'])
        self.assertEqual(len(failures(report)), 1)                       # OpenRGB still runs

    def test_the_command_prints_words_or_one_json_report_and_exits_0_or_1(self):
        with mock.patch.object(live, 'PC', FakePC), mock.patch.object(live, 'record_file', lambda: self.record):
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(live.main(['--json']), 0)
            report = json.loads(out.getvalue())
            self.assertTrue(report['ok'])
            self.assertEqual(report['numbers']['journal']['rgb-app']['lines'], len(START_LINES))
            with redirect_stdout(io.StringIO()) as out:
                live.main([])
            self.assertTrue(out.getvalue().rstrip().endswith('All is well.'))
        with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()), mock.patch('sys.stderr', io.StringIO()):
            live.main(['--force'])                                       # --force goes only with --restart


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

    def test_time_warp_on_needs_force(self):
        self.pc.app_lines.append((100.0, 'deck: time warp -> red', False))
        self.pc.deck['dials']['left'] = {'sets': 'blades', 'value': 'standing still'}
        report = live.restart(self.pc, self.record)
        self.assertEqual(failures(report), ['not restarted: Time Warp is on (red): it lives only in memory, so a restart '
                                            'turns it off and the fans go back to the theme (--force restarts anyway)'])
        self.assertEqual(self.pc.restarts, [])
        report = live.restart(self.pc, self.record, force=True)
        self.assertTrue(report.ok, failures(report))
        self.assertEqual(self.pc.restarts, [('rgb-app', 'rgb-viewer')])
        self.assertIn('restarted anyway, as --force asked', said(report, 'restart'))

    def test_a_half_done_edit_is_never_loaded_force_or_not(self):
        root = self.folder / 'RGB'
        (root / 'ledlab').mkdir(parents=True)
        (root / 'ledlab' / 'looks.py').write_text('X = hashf(1)\n')          # another session's edit, half done
        self.pc.checkout, self.pc.status = str(root), ' M ledlab/looks.py\0'
        self.pc.load_answer = lambda module: (False, "Traceback ...\nNameError: name 'hashf' is not defined")
        report = live.restart(self.pc, self.record, force=True)
        self.assertEqual((self.pc.restarts, self.stamp.calls), ([], []))
        self.assertEqual(self.pc.loads, ['ledlab.looks', 'ledlab.app', 'ledlab.fan_map'])
        self.assertIn("not restarted: ledlab.looks does not load in a fresh Python: NameError: name 'hashf' is not defined",
                      failures(report))
        self.assertIn(f'uncommitted in {root}/ledlab, which the restart loads: ledlab/looks.py', said(report, 'checkout'))

    def test_a_clean_restart_waits_checks_and_stamps_what_it_loaded(self):
        live.check(FakePC(), self.record)                                # a good run on record before the change
        report = live.restart(self.pc, self.record)
        self.assertTrue(report.ok, failures(report))
        self.assertEqual(self.pc.restarts, [('rgb-app', 'rgb-viewer')])
        begin, record = self.stamp.calls
        self.assertEqual(begin, ('begin', '/made/up/RGB', 0))           # the content written down before the restart
        self.assertEqual(record, ('record', 'live', True, 'rgb-app and rgb-viewer restarted, 95 fps, 5 lights, journal clean',
                                  {'base': 'abc123', 'changed': {}}, ('ledlab/', ['ledlab/'])))     # what the services load, and no more
        self.assertIn('rgb-app is running, since', said(report, 'rgb-app'))
        self.assertGreaterEqual(self.pc.clock - self.pc.started, live.QUIET_S)    # it let the start settle first
        self.assertIn('live stamp written', said(report, 'stamp'))
        self.assertIn('restarted and looked at', live.words(report))

    def test_a_restart_that_fails_is_stamped_as_failed(self):
        self.pc.restart_answer = (1, 'Job for rgb-app.service failed.')
        report = live.restart(self.pc, self.record)
        self.assertFalse(report.ok)
        self.assertIn('systemctl --user restart rgb-app rgb-viewer failed: Job for rgb-app.service failed.', failures(report))
        self.assertEqual(self.stamp.calls[1][:3], ('record', 'live', False))
        self.assertTrue(self.stamp.calls[1][3].startswith('rgb-app and rgb-viewer did not restart; failed: systemctl'))
        self.assertIn('a restart was tried and failed', live.words(report))

    def test_without_the_stamps_it_says_so(self):
        with mock.patch.object(live, 'stamp', None):
            report = live.restart(self.pc, self.record)
        self.assertIn('no stamp written: tools/verify/stamp.py is not there', said(report, 'stamp'))

    def test_a_stamp_that_cannot_begin_never_stands_in_the_restarts_way(self):
        with mock.patch.object(self.stamp, 'begin', side_effect=OSError('git is not there')):
            report = live.restart(self.pc, self.record)
        self.assertTrue(report.ok, failures(report))
        self.assertEqual(self.pc.restarts, [('rgb-app', 'rgb-viewer')])
        self.assertEqual(self.stamp.calls, [])                   # no stamp claims content nobody wrote down
        self.assertIn('could not be written down (git is not there)', said(report, 'stamp'))


class LiveStampTests(Guarded):
    """The live stamp as tools/verify/stamp.py itself writes it, into a made-up git repository
    that stands for the checkout: git runs (the stamp's own), and nothing else does."""

    def setUp(self):
        super().setUp()

        def git_only(command, *args, **kwargs):
            if command[0] != 'git':
                raise AssertionError(f'a test reached the PC: {command[:2]}')
            return REAL_RUN(command, *args, **kwargs)
        patcher = mock.patch('subprocess.run', side_effect=git_only)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.root = self.folder / 'RGB'
        for path, text in (('ledlab/a.py', 'A = 1\n'), ('docs/n.md', 'note\n'), ('tests/test_a.py', 'B = 1\n')):
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            (self.root / path).write_text(text)
        self.git('init', '-q', '-b', 'main')
        self.git('add', '-A')
        self.git('commit', '-qm', 'base')
        self.pc = FakePC(checkout=str(self.root))

    def git(self, *args):
        return REAL_RUN(['git', '-C', str(self.root), *args], capture_output=True, text=True, check=True, env=GIT_ENV).stdout

    def verified(self, *paths):
        """What a commit of `paths` would say now."""
        self.git('add', '--', *paths)
        try:
            return live.stamp.line(self.root)[0]
        finally:
            self.git('reset', '-q')

    def test_the_live_stamp_vouches_only_for_what_the_services_load(self):
        # A commit of one doc and one test file must not read "Verified: live passed (rgb-app
        # and rgb-viewer restarted, 95 fps ...)", and a commit of ledlab/ files with their test
        # beside them, as nearly every commit is, must not lose its line: the stamp vouches for
        # ledlab/, is matched on the commit's ledlab/ files and says so.
        for path, text in (('ledlab/a.py', 'A = 2\n'), ('docs/n.md', 'note 2\n'), ('tests/test_a.py', 'B = 2\n')):
            (self.root / path).write_text(text)
        self.pc.status = self.git('status', '--porcelain=v1', '-z', '--untracked-files=all', '--no-renames')
        report = live.restart(self.pc, self.record)
        self.assertTrue(report.ok, failures(report))
        self.assertIn('live stamp written', said(report, 'stamp'))
        self.assertEqual(self.verified('docs/n.md', 'tests/test_a.py'), 'none')        # nothing the services load
        line = r'live passed \d\d:\d\d \(ledlab/: rgb-app and rgb-viewer restarted, 95 fps, 5 lights, journal clean\)'
        # the doc and the test beside it are not its part, and the line says no check saw them
        self.assertRegex(self.verified('ledlab/a.py', 'tests/test_a.py', 'docs/n.md'), f'^{line}; not seen: docs/n.md, tests/test_a.py$')
        self.assertRegex(self.verified('ledlab/a.py'), f'^{line}$')
        (self.root / 'ledlab/a.py').write_text('A = 3\n')                # not what was running
        self.assertEqual(self.verified('ledlab/a.py', 'tests/test_a.py'), 'none')


class OwnHubTests(unittest.TestCase):
    """An app that takes the twelve fans' hub itself tries no rate and has no Time Warp door: the lines its
    journal has in their place are known."""

    def test_the_fans_rate_is_settled_once_the_log_says_the_hub_is_held(self):
        held = "2026-12-06 03:00:02,640 INFO ledlab.stage: the twelve fans' hub 7A00...0041 is held by the app: 328 lights, lit by the engine"
        self.assertTrue(live.HUB_HELD.match(held))
        self.assertTrue(live.LOG_LINE.match(held))                      # an INFO line of the app's own log: never a finding
        dark = ("2026-12-06 03:00:00,120 WARNING ledlab.stage: the twelve fans are not lit: hub 7A00...0041 is another "
                "program's on this PC, and nothing of it was opened: the hub service runs here (OpenLinkHub, process 1963)")
        self.assertFalse(live.HUB_HELD.match(dark))
        self.assertEqual(live.LOG_LINE.match(dark).group(1), 'WARNING')     # and fans that are not lit are said as a warning

    def test_a_time_warp_setting_the_hub_refused_is_said_whichever_way_the_app_words_it(self):
        for line in ('time warp: not sent (the hub refused it) - asking again every 5 s',
                     'time warp: not set (the hub refused it) - asking again every 5 s'):
            self.assertTrue(any(pattern.match(line) for pattern, _ in live.SAID), line)


if __name__ == '__main__':
    unittest.main()
