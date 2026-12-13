#!/usr/bin/env python3
"""The running app, checked after a change goes live: the last step of verifying here.

    python3 tools/verify/live.py                       look, and say what was found
    python3 tools/verify/live.py --json                the same, as one JSON report
    python3 tools/verify/live.py --restart [--force]   restart rgb-app and rgb-viewer, then look
    python3 tools/verify/live.py --forget ID           ID was taken away on purpose: stop expecting it
    python3 tools/verify/live.py --seconds 10          watch the engine and the stream for longer

Exit 0 when all is well, 1 when not (a refused restart too).

What it looks at, reading only: systemd's view of the two services (running, since
when, restarted after failing or not); the app's /health and /v1/state for a few
seconds (frames a second against the engine's aim, stalls, how many frames the hub
took and how late they reached it, fan control); every device of /v1/devices; each
service's journal since it last started; the viewer's /case and a few seconds of
its stream (/api/stream: events arrive, and every rgb8-lights-v1 frame carries every
light); that no OpenRGB runs (a stray start of it makes the lights strobe). It
says, and never fails for, the scene and brightness, whether the screen
saver shows and whether Time Warp is on.

Which devices it expects: those that were present and well at the last good run,
kept in ${XDG_STATE_HOME:-~/.local/state}/rgb/verify-live.json, which only this tool
writes and only after a run that passed. The app's own list cannot be the judge: it
names every light whether or not it is plugged in, and a change that loses a device
from the code loses it from that list too, so the change would grade itself. The
record is what this PC really showed before the change: each device, its count of
lights, and which of its parts worked (its lights, its speed, temperature and power
readings). With no record yet, every light the app lists must work, and a run that
passes becomes the record. A device taken away on purpose is let go with --forget ID
(the next good run is written without it).

--restart looks first and refuses, saying why: while the screen saver shows; while a
dictation is going from the deck (a restart closes its connection, which stops it in
the middle of what is being said; no --force restarts through one); while
Time Warp is on (it lives only in memory, so a restart turns it off; --force
restarts anyway); and while an uncommitted .py under ledlab/ does not compile or does
not load in a fresh Python (the restart would load another session's half-done
edit). Then it restarts both services, waits for the app to answer, its
devices to come up and the fans' rate to settle, checks the new start and writes a
live stamp (tools/verify/stamp.py) of the content the services loaded: the checkout's
ledlab/ folder, and nothing else. The commit's line names it (`live passed 15:38
(ledlab/: ...)`) and is matched on the commit's ledlab/ files alone: a doc or a test
beside them is not seen running, and is the other checks' to judge. A run that only
looks writes no stamp: only a restart tells what content is running.
"""
import argparse
import base64
from bisect import bisect_right
from collections import Counter
import json
import os
from pathlib import Path
import re
import socket
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import stamp
except ImportError:          # the stamps are not there: the run says so
    stamp = None
import layout as app_files    # where a file of the app is, in a tree laid out either way

APP = 'http://127.0.0.1:27600'
VIEWER = ('127.0.0.1', 27602)
UNITS = ('rgb-app', 'rgb-viewer')
SAVER_UNIT = 'rgb-screensaver'
CHECKOUT = Path(__file__).resolve().parents[2]      # this checkout: where the services run from, when systemd does not say
SHOW = ('Id', 'ActiveState', 'SubState', 'ActiveEnterTimestamp', 'MainPID', 'NRestarts',
        'InvocationID', 'WorkingDirectory', 'ExecStart')
ENTRY = ('app', 'fan_map')     # what the two services load first, by their names before the app's code had folders


def entry_modules(checkout):
    """The dotted names of the two services' first modules in the checkout (app_files.module)."""
    return tuple(app_files.module(checkout, name) or f'{app_files.package(checkout) or "ledlab"}.{name}' for name in ENTRY)


def loaded_part(checkout):
    """What the two services load from the checkout, and all the live stamp vouches for (its scope):
    the app's folder."""
    return (f'{app_files.package(checkout) or "ledlab"}/',)

SAMPLE_S = 4.0          # how long the engine and the viewer's stream are watched
PACED_FPS = 95          # the fans' rate (docs/HARDWARE.md, "Ownership and timing");
                        # 36 means the engine fell back because the hub took too few frames
FPS_SHARE = 0.95        # frames made a second must be at least this share of the aim: every run in a
                        # month of one PC's journal made 95.0, the worst 94.0 (a run that
                        # dropped the deck every 5 s)
HUB_SHARE = 0.75        # the hub must take at least this share of them: the app's own rule for keeping
                        # 95 (engine.settle_fps); one PC's hub took 83 to 89 of 95
LATE_MS = {'p50': 15.0, 'p90': 30.0}    # a frame from made to the hub's last answer, usually and for 90
                        # in 100: 8.4 and 13 ms, and 7.5 to 9.1 and
                        # 12.3 to 13.1 ms, on one PC; the slowest of the 1024 kept (15 to 23 ms) is
                        # said and never judged alone
STALL_CLIMB = 3         # new stalls in the watch that count as climbing: a run gathers 4 to 15 in its
                        # first seconds, then about one an hour (a month of one PC's journal)
MANY_STALLS = 30        # since the start, more than this is said (a run that dropped the deck every 5 s gathered 235)
LOOPS = ((60, 4), (600, 6))     # drops of one device within that many seconds that make a loop. The
                        # journal's most, the loop of a run that dropped the deck every 5 s aside: 3 in
                        # a minute and 5 in ten minutes (a device re-plugged by hand); that loop: 12
                        # and 120
WAIT_ANSWER_S = 30      # after a restart: the app answered 0.2 s after its start on one PC,
WAIT_DEVICES_S = 30     # its devices were open within 1 s,
WAIT_SETTLE_S = 60      # and the fans' rate was settled 3.4 s after it; a stall-free 3 s is asked too
QUIET_S = 3.0

# -- what the journals say -------------------------------------------------------------------
# Learned from a month of both services' journal on one PC (11,047 lines of
# rgb-app's, 354 of rgb-viewer's). Lines like these are counted and never fail the check.
USUAL = tuple(re.compile(p) for p in (
    r'deck: theme -> ',                     # a theme key, or a press on the drawn deck: "(remote)"
    r'theme change — retinting',
    r'deck: Galleon Stream Deck on ', r'keyboard: GALLEON ', r'headset stand: ', r'mouse: NIGHTSWORD ',
    r'mousepad: MM700 ', r'light towers: LT100 ', r'streaming to controller \d+: ',       # a device opened
    r'strip claimed — ', r'stopped — ', r'standing colors on — ', r'remapped parked ENE ',
    r'pacing: the hub acknowledged ', r'hub: waiting \(', r'lighting stopped after ',
    r'deck: (starting|stopping) the screen saver$', r'deck: monitor ', r'deck: time warp',
    r'deck: number pad (on|off)$', r"deck: the fans' dial -> ", r'deck: opened ',
    r'time warp: the hub takes it again', r'Fan LED map: http',
    r'Exception in thread ', r'Exception occurred during processing of request', r'-{20,}$',
    r'During handling of the above exception', r'The above exception was the direct cause', r'$',
))
# Said in a note, never failing: known and harmless, or the hardware's own fault.
SAID = tuple((re.compile(p), words) for p, words in (
    (r'deck: stopping the screen saver failed: ', "the deck's screen saver key could not stop it "
                                                  "(as when the screen saver's unit is not loaded)"),
    (r'hub restore failed: ', 'the hub could not be handed its own lighting back'),
    (r'time warp: not (sent|set) \(', 'a Time Warp setting did not reach the hub, and is asked again'),
))
LOG_LINE = re.compile(r'\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d+ (DEBUG|INFO|WARNING|ERROR|CRITICAL) (\S+): (.*)', re.S)
DROP = re.compile(r'([\w-]+) dropped: (.*?)(?: — will (?:retry|reconnect))?$', re.S)
ABSENT = re.compile(r'(\w[\w -]*?): absent \((.*)\) — retrying every')
WARP = re.compile(r'deck: time warp -> (.+?)(?: \(remote\))?$')
TALK = re.compile(r'deck: dictation (on|off)\b')
PACING = re.compile(r'pacing: the hub acknowledged (.+?) of (\d+) frames a second — running the fans at ([\d.]+) fps')
# An app that takes the fans' hub itself tries no rate: its fans' rate is settled once its keeper holds the hub,
# which its log says in a line of its own (ledlab/stage.py).
HUB_HELD = re.compile(r".*\bthe twelve fans' hub \S+ is held by the app")
SYSTEMD_FAILED = re.compile(r'Main process exited, code=(?!exited, status=0/)|Failed with result|Scheduled restart job')
# A device's own trouble, as a drop says it: the system's error for the device ("[Errno 110]
# Connection timed out", the deck's known 5-second USB timeout; 19 no such device, 71 protocol
# error, 32 broken pipe, 104 connection reset, 5 input/output error), or the devices' own words
# (the mouse's and the mousepad's drivers say a failed write as "writing to the ... failed (No such
# device)", with the system's words and not its number).
# Any other reason is a fault in the code: a library update once made the deck drop
# every 5 s with "<method 'resize' of 'ImagingCore' objects> returned NULL ...".
DEVICE_FAULT = re.compile(r'\[Errno \d+\]|unplugged$|not plugged in|not found|disconnected$|is another device now'
                          r'|did not acknowledge|^timed out$|writing to the .+ failed \(')
DECK_TIMEOUT = re.compile(r'\[Errno 110\]')
PSU_OFFLINE = "The PSU's own sensors stopped answering its built-in hub"    # psu.py: the known dropout
PSU_WAITING = 'Waiting for validated PSU sensor replies'                     # every start
FACET_WORDS = {'light': 'lights', 'rpm': 'speed reading', 'temperature': 'temperature reading',
               'power': 'power reading'}


class Report:
    """What a run found: each finding ('ok', 'fail' or 'note', which check, in plain words), and numbers."""

    def __init__(self, restart=False):
        self.findings, self.numbers, self.restart = [], {}, restart
        self.when = time.time()
        self.record = {'path': None, 'written': False}

    def add(self, level, check, says):
        self.findings.append({'level': level, 'check': check, 'says': says})

    def extend(self, findings):
        for finding in findings:
            self.add(*finding)

    @property
    def ok(self):
        return not any(f['level'] == 'fail' for f in self.findings)

    def as_json(self):
        return {'ok': self.ok, 'when': self.when, 'restart': self.restart, 'findings': self.findings,
                'numbers': self.numbers, 'record': self.record}


class PC:
    """Everything the checks read from this PC, and the one change --restart makes. Tests hand
    in one of their own, so that no test reaches the services."""

    def __init__(self, app=APP, viewer=VIEWER):
        self.app, self.viewer = app, viewer
        self.web = urllib.request.build_opener(urllib.request.ProxyHandler({}))     # never through a proxy

    def run(self, *command, timeout=60, cwd=None):
        try:
            done = subprocess.run(command, capture_output=True, text=True, errors='replace', timeout=timeout, cwd=cwd)
        except subprocess.TimeoutExpired:
            return -1, '', f'{command[0]} did not finish in {timeout} s'
        except OSError as error:
            return -1, '', str(error)
        return done.returncode, done.stdout, done.stderr

    def show(self, units):
        return self.run('systemctl', '--user', 'show', '--timestamp=unix', '-p', ','.join(SHOW), *units)[1]

    def fetch(self, path, timeout=5):
        """(HTTP status, content type, body) of a GET to the app; status 0 when nothing answered."""
        try:
            with self.web.open(self.app + path, timeout=timeout) as answer:
                return answer.status, answer.headers.get('Content-Type', ''), answer.read()
        except urllib.error.HTTPError as error:
            return error.code, error.headers.get('Content-Type', ''), error.read()
        except (OSError, ValueError) as error:
            return 0, '', str(getattr(error, 'reason', error)).encode()

    def viewer_get(self, path, seconds=None, timeout=5):
        """(HTTP status, headers, body text) of a GET to the viewer. With seconds, the answer is read
        for that long and then the line is closed: the stream never ends by itself."""
        try:
            line = socket.create_connection(self.viewer, timeout=timeout)
        except OSError as error:
            return 0, '', str(error)
        host = f'{self.viewer[0]}:{self.viewer[1]}'
        chunks, end = [], time.monotonic() + (seconds if seconds is not None else timeout)
        try:
            line.sendall(f'GET {path} HTTP/1.0\r\nHost: {host}\r\nAccept: */*\r\n\r\n'.encode())
            while time.monotonic() < end:
                line.settimeout(max(0.05, end - time.monotonic()))
                try:
                    chunk = line.recv(65536)
                except socket.timeout:
                    break
                if not chunk:
                    break
                chunks.append(chunk)
        except OSError as error:
            if not chunks:
                return 0, '', str(error)
        finally:
            line.close()
        head, _, body = b''.join(chunks).partition(b'\r\n\r\n')
        status = head.split(b' ', 2)[1] if head.startswith(b'HTTP/') and len(head.split(b' ')) > 1 else b'0'
        return int(status) if status.isdigit() else 0, head.decode('latin-1'), body.decode('utf-8', 'replace')

    def journal(self, unit, since):
        """The unit's journal from `since` (seconds) as journalctl's JSON entries."""
        _, out, _ = self.run('journalctl', '--user', '-u', unit, '--since', f'@{int(since)}', '-o', 'json', '--no-pager')
        entries = []
        for line in out.splitlines():
            try:
                entries.append(json.loads(line))
            except ValueError:
                continue
        return entries

    def processes(self):
        """`pgrep -a -i openrgb`: one line a process whose name holds openrgb (OpenLinkHub does not)."""
        return self.run('pgrep', '-a', '-i', 'openrgb')[1]

    def saver(self):
        """(the screen saver's unit is active, a screen saver holds its lock). The lock is read from
        /proc/locks, so nothing here takes it, not even for a moment."""
        active = self.run('systemctl', '--user', 'is-active', SAVER_UNIT)[1].strip() == 'active'
        path = Path(os.environ.get('XDG_RUNTIME_DIR') or '/tmp') / (SAVER_UNIT + '.lock')
        try:
            info = path.stat()
            held = lock_held(Path('/proc/locks').read_text(), info.st_dev, info.st_ino)
        except OSError:
            held = False
        return active, held

    def git_status(self, checkout):
        return self.run('git', '-C', str(checkout), 'status', '--porcelain=v1', '-z', '--untracked-files=all',
                        '--no-renames')[1]

    def load(self, checkout, python, module):
        """Load one module in a fresh Python, in the checkout, as the service would: (loaded, what it said).
        -B: no compiled file is written into the checkout."""
        code = f'import importlib, sys\nsys.path.insert(0, {str(checkout)!r})\nimportlib.import_module({module!r})\n'
        code_ok, out, err = self.run(python, '-B', '-c', code, cwd=str(checkout), timeout=60)
        return code_ok == 0, (out + err).strip()

    def restart(self, units):
        code, out, err = self.run('systemctl', '--user', 'restart', *units, timeout=90)
        return code, (out + err).strip()

    def now(self):
        return time.time()

    def wait(self, seconds):
        time.sleep(seconds)


# -- small readings ---------------------------------------------------------------------------

def read(pc, path):
    """The app's JSON answer at path, and None; or None and why there is none."""
    status, _, body = pc.fetch(path)
    if status != 200:
        return None, (f'it answered {status}' if status else body.decode('utf-8', 'replace') or 'no answer')
    try:
        return json.loads(body), None
    except ValueError:
        return None, 'its answer is not JSON'


def parse_show(text):
    """systemctl show's answer for several units: {Id: {property: value}}, a block a unit."""
    units, block = {}, {}
    for line in text.splitlines() + ['']:
        if not line.strip():
            if block.get('Id'):
                units[block['Id']] = block
            block = {}
            continue
        key, _, value = line.partition('=')
        block[key] = value
    return units


def unix_time(value):
    """systemctl's --timestamp=unix value ('@1794882164') in seconds, or None."""
    try:
        return float(value[1:]) if value.startswith('@') else None
    except ValueError:
        return None


def exec_path(value):
    """The program of systemctl's ExecStart ('{ path=/usr/bin/python3 ; argv[]=... }'), or None."""
    found = re.search(r'path=([^ ;]+)', value or '')
    return found.group(1) if found else None


def clock(when, now=None):
    """A time as the owner reads it: 21:22:44 today, else with its day."""
    if when is None:
        return 'an unknown time'
    day = time.strftime('%Y-%m-%d', time.localtime(when))
    today = time.strftime('%Y-%m-%d', time.localtime(now if now is not None else time.time()))
    return time.strftime('%H:%M:%S' if day == today else '%Y-%m-%d %H:%M', time.localtime(when))


def ago(seconds):
    seconds = max(0, int(seconds))
    if seconds < 120:
        return f'{seconds} s'
    minutes = seconds // 60
    if minutes < 120:
        return f'{minutes} min'
    hours, minutes = divmod(minutes, 60)
    if hours < 48:
        return f'{hours} h {minutes} min'
    days, hours = divmod(hours, 24)
    return f'{days} d {hours} h'


def lock_held(locks, dev, inode):
    """Whether /proc/locks (its text) shows a lock held on the file of that device and inode.
    A line reads '1: FLOCK  ADVISORY  WRITE 1935156 00:3c:87 0 EOF'; one waiting has '->'."""
    want = f'{os.major(dev):02x}:{os.minor(dev):02x}:{inode}'
    for line in locks.splitlines():
        parts = line.split()
        if len(parts) >= 6 and parts[1] != '->' and parts[5] == want:
            return True
    return False


def parse_status(text):
    """git status --porcelain=v1 -z: [(two-letter status, path)]."""
    return [(entry[:2], entry[3:]) for entry in text.split('\0') if len(entry) > 3]


def module_name(path):
    parts = list(Path(path).with_suffix('').parts)
    if parts[-1] == '__init__':
        parts.pop()
    return '.'.join(parts)


def last_line(text):
    lines = [line for line in text.strip().splitlines() if line.strip()]
    return lines[-1].strip() if lines else 'it said nothing'


# -- judging: plain data in, (level, check, words) out ------------------------------------------

def judge_service(unit, props, now):
    state = (props.get('ActiveState'), props.get('SubState'))
    if state != ('active', 'running'):
        return 'fail', unit, f'{unit} is not running ({props.get("ActiveState") or "unknown"}/{props.get("SubState") or "unknown"})'
    since = unix_time(props.get('ActiveEnterTimestamp', ''))
    restarts = int(props.get('NRestarts') or 0)
    says = f'{unit} is running, since {clock(since, now)} ({ago(now - since) if since else "?"} ago), pid {props.get("MainPID")}'
    if restarts:
        return 'fail', unit, says + f'; systemd restarted it {restarts} time{"s" if restarts != 1 else ""} after it failed'
    return 'ok', unit, says + '; systemd has not had to restart it'


def judge_engine(samples, aim=PACED_FPS):
    """The engine watched for a few seconds: (findings, numbers). samples: [(health, state)], oldest
    first: /health and /v1/state, each None when it did not answer."""
    findings, numbers = [], {}
    reports = [(h['engine'], s) for h, s in samples
               if isinstance(h, dict) and isinstance(h.get('engine'), dict) and 'frames' in h['engine']]
    if len(reports) < 2:
        last = next((h for h, _ in reversed(samples) if isinstance(h, dict)), None)
        why = 'the app does not answer' if last is None else ((last.get('engine') or {}).get('reason') or 'it says nothing')
        return [('fail', 'engine', f'the engine could not be watched: {why}')], numbers
    first, last = reports[0][0], reports[-1][0]
    span = last['updated_unix'] - first['updated_unix']
    target = last.get('target_fps')
    new = last['stalls'] - first['stalls']
    fps = (last['frames'] - first['frames']) / span if span > 0 else 0.0
    numbers.update(fps=round(fps, 1), target_fps=target, stalls=last['stalls'], new_stalls=new,
                   watched_s=round(span, 1), scene=last.get('scene'))
    if span <= 0 or fps <= 0:
        findings.append(('fail', 'engine', f'the engine made no frame in the {SAMPLE_S:g} s watched'))
    elif target != aim:
        findings.append(('fail', 'engine', f'the fans run at {target} frames a second, not {aim}: a rate was asked for '
                         f'by hand'))
    elif fps < FPS_SHARE * target:
        findings.append(('fail', 'engine', f'the engine made {fps:.1f} frames a second, under its aim of {target}'))
    elif new >= STALL_CLIMB:
        findings.append(('fail', 'engine', f'stalls are climbing: {new} new in the {span:.1f} s watched '
                         f'({last["stalls"]} since its start)'))
    else:
        findings.append(('ok', 'engine', f'the engine makes {fps:.1f} frames a second (its aim: {target}); '
                         f'{"no" if not new else new} new stall{"s" if new > 1 else ""} in the {span:.1f} s watched '
                         f'({last["stalls"]} since its start)'))
    if last['stalls'] > MANY_STALLS:
        findings.append(('note', 'engine', f'{last["stalls"]} stalls since its start: a run usually gathers 4 to 15, '
                         'nearly all in its first seconds'))
    # the hub: how many of those frames it took, and how late
    took = [s['observed']['hub_frames'].get('per_s') for _, s in reports
            if isinstance(s, dict) and isinstance(s.get('observed', {}).get('hub_frames'), dict)]
    took = [value for value in took if isinstance(value, (int, float))]
    late = last.get('hub_latency_ms')
    per_s = statistics.median(took) if took else None
    numbers.update(hub_frames_per_s=None if per_s is None else round(per_s, 1), hub_latency_ms=late)
    if per_s is None:
        findings.append(('fail', 'hub', "the frames the hub took are not counted: the app's listener to the hub is silent"))
    elif target and per_s < HUB_SHARE * target:
        findings.append(('fail', 'hub', f'the hub took only {per_s:.0f} of the {target} frames a second'))
    elif not isinstance(late, dict) or late.get('p50') is None:
        findings.append(('fail', 'hub', 'no frame was timed from the engine to the hub (hub_latency_ms is empty)'))
    elif late['p50'] > LATE_MS['p50'] or late['p90'] > LATE_MS['p90']:
        findings.append(('fail', 'hub', f'frames reach the fans late: {late["p50"]} ms usually and {late["p90"]} ms '
                         f'for 90 in 100 (here 8 and 13 ms are usual)'))
    else:
        findings.append(('ok', 'hub', f'the hub took {per_s:.0f} of those frames a second; a frame reached the fans in '
                         f'{late["p50"]} ms usually, {late["p90"]} ms for 90 in 100 and {late["max"]} ms at the '
                         f'slowest (the last {late.get("n")})'))
    # fan control, as /health says it
    said = [h.get('fan_control') for h, _ in samples if isinstance(h, dict)]
    if said and said[-1] == 'ok':
        findings.append(('ok', 'fans', 'fan control: ok'))
    elif said and all(value == 'pending' for value in said):
        findings.append(('fail', 'fans', f'a fan setting has waited the whole {span:.0f} s for the hub to take it'))
    elif said and said[-1] == 'pending':
        findings.append(('note', 'fans', 'a fan setting was being taken as the check ended'))
    else:
        reason = ''
        state = reports[-1][1]
        if isinstance(state, dict):
            reason = (state.get('observed', {}).get('fan_control') or {}).get('reason') or ''
        findings.append(('fail', 'fans', f'fan control: {said[-1] if said else "unknown"}' + (f' ({reason})' if reason else '')))
    return findings, numbers


def onboard(device):
    return (device.get('lighting') or {}).get('mode') == 'onboard'


def facets(device):
    """What of a device works now: {part: None when it works, else why not}. Its lights, and the
    speed, temperature and power readings its capabilities promise."""
    caps = device.get('capabilities') or []
    out = {}
    if 'lighting' in caps:
        output = device.get('output') or {}
        out['light'] = None if output.get('status') == 'ok' else (output.get('reason') or output.get('status') or 'no report')
    if 'rpm' in caps:
        out['rpm'] = None if device.get('rpm') is not None else 'none'
    if 'temperature' in caps:
        out['temperature'] = None if device.get('temperature_c') is not None else 'none'
    if 'power' in caps:
        if 'telemetry' in device:
            telemetry = device.get('telemetry') or {}
            out['power'] = None if telemetry.get('output_watts') is not None else (telemetry.get('reason') or 'none')
        else:
            watts = [s for s in device.get('sensors') or [] if s.get('unit') == 'W' and s.get('value') is not None]
            out['power'] = None if watts else 'none'
    return out


def judge_devices(devices, record, forget=()):
    """(findings, the record to keep if the run passes). devices: /v1/devices' list; record: the
    last good run's (read_record), or None."""
    findings = []
    here = {d['id']: d for d in devices if isinstance(d, dict) and 'id' in d}
    works = {i: facets(d) for i, d in here.items()}
    known = (record or {}).get('devices', {})

    def who(i):
        name = (here.get(i) or {}).get('name') or (known.get(i) or {}).get('name')
        return f'{i} ({name})' if name and name != i else i

    problems, said = [], []
    if record:
        expected = {i: e for i, e in known.items() if i not in forget}
        for i, entry in sorted(expected.items()):
            if i not in here:
                problems.append(f'{who(i)} is gone')
                continue
            count = entry.get('led_count')
            if count is not None and here[i].get('led_count') != count:
                problems.append(f'{who(i)} has {here[i].get("led_count")} lights, not {count}')
            for part in entry.get('facets', []):
                why = works[i].get(part, 'not reported')
                if why is None:
                    continue
                if part == 'light' and onboard(here[i]):
                    said.append(f'{who(i)} shows its own onboard lighting, as it is set to')
                elif i == 'psu' and part == 'power' and PSU_OFFLINE in why:
                    said.append("the PSU's power reading is gone: its own sensors stopped answering its hub, the known "
                                'fault that a full power-off clears (no software brings it back)')
                else:
                    problems.append(f'{who(i)}: no {FACET_WORDS[part]} ({why})')
        new = sorted(set(here) - set(expected) - set(forget))
        if new:
            said.append('new since the last good run: ' + ', '.join(who(i) for i in new))
        whole = f'all {len(expected)} devices of the last good run ({clock(record.get("when"))})'
    else:
        for i, parts in sorted(works.items()):
            if parts.get('light') is not None and not onboard(here[i]) and i not in forget:
                problems.append(f'{who(i)}: no {FACET_WORDS["light"]} ({parts["light"]})')
        said.append('no earlier good run is on record, so every light the app lists must work; '
                    'this run becomes the record if it passes')
        whole = f'all {sum(1 for p in works.values() if "light" in p)} lights the app lists'
    gone = sorted(set(forget) & set(known))
    if gone:
        said.append('not expected this time, as asked: ' + ', '.join(gone))
    lights = sum(1 for p in works.values() if p.get('light', 'no') is None)
    gpus = sum(1 for i in here if i.startswith('gpu-'))
    kinds = (f'{lights} lights' + (', the PSU' if 'psu' in here else '')
             + (f' and {gpus} graphics card{"s" if gpus > 1 else ""}' if gpus else ''))
    if problems:
        findings.append(('fail', 'devices', 'devices: ' + '; '.join(problems)))
    else:
        findings.append(('ok', 'devices', f'devices: {whole} are here and well ({kinds} working now)'))
    findings.extend(('note', 'devices', line) for line in said)
    keep = {i: {'name': d.get('name'), 'led_count': d.get('led_count'),
                'facets': sorted(part for part, why in works[i].items() if why is None)} for i, d in here.items()}
    return findings, keep


def run_lines(entries, run, since):
    """One run's journal: [(time, message, from systemd)]. systemd marks the service's own lines
    with _SYSTEMD_INVOCATION_ID and its own lines about the unit with USER_INVOCATION_ID, so the
    run's are exactly those that carry its InvocationID; by time when none does."""
    marked = any(run and run in (e.get('_SYSTEMD_INVOCATION_ID'), e.get('USER_INVOCATION_ID')) for e in entries)
    out = []
    for entry in entries:
        when = int(entry.get('__REALTIME_TIMESTAMP') or 0) / 1e6
        if marked:
            keep = run in (entry.get('_SYSTEMD_INVOCATION_ID'), entry.get('USER_INVOCATION_ID'))
        else:
            keep = since is not None and when >= since
        if keep:
            systemd = 'USER_INVOCATION_ID' in entry or entry.get('SYSLOG_IDENTIFIER') == 'systemd'
            out.append((when, message(entry), systemd))
    return out


def message(entry):
    text = entry.get('MESSAGE')
    if isinstance(text, list):          # the journal gives a line that is not UTF-8 as its bytes
        text = bytes(value & 0xFF for value in text).decode('utf-8', 'replace')
    return text if isinstance(text, str) else ''


def loops(drops):
    """The devices that dropped again and again: {device: (drops, within seconds, from when)}."""
    out = {}
    for device, items in drops.items():
        times = sorted(when for when, _ in items)
        for window, limit in LOOPS:
            for k, start in enumerate(times):
                count = bisect_right(times, start + window) - k
                if count >= limit:
                    out[device] = (count, window, start)
                    break
            if device in out:
                break
    return out


def judge_journal(unit, lines, now=None):
    """A service's journal of its run now going: (findings, numbers). lines: run_lines()."""
    errors, warnings, unknown = [], [], []
    absent, said, psu = Counter(), Counter(), Counter()
    drops = {}
    k = 0
    while k < len(lines):
        when, text, systemd = lines[k]
        k += 1
        if systemd:
            if SYSTEMD_FAILED.search(text):
                errors.append((when, 'systemd: ' + text))
            continue
        if text.startswith('Traceback (most recent call last):'):
            place, last = None, text
            while k < len(lines) and not lines[k][2]:
                line = lines[k][1]
                k += 1
                if line.startswith((' ', '\t')):
                    found = re.match(r'\s*File "(.*?/((?:ledlab|orchestratorgb)/[^"]+))", line (\d+)', line)
                    if found:
                        place = f'{found.group(2)}, line {found.group(3)}'
                    continue
                last = line
                break
            errors.append((when, f'a Python error: {last.strip()}' + (f' ({place})' if place else '')))
            continue
        logged = LOG_LINE.match(text)
        if logged:
            level, name, words = logged.groups()
            if level in ('ERROR', 'CRITICAL'):
                errors.append((when, f'{name}: {words}'))
            elif level == 'WARNING':
                warnings.append((when, f'{name}: {words}'))
            continue
        dropped = DROP.match(text)
        if dropped:
            drops.setdefault(dropped.group(1), []).append((when, dropped.group(2)))
            continue
        missing = ABSENT.match(text)
        if missing:
            absent[missing.group(1)] += 1
            continue
        if text.startswith('{"status": '):           # the PSU's readings, printed as they change
            try:
                reading = json.loads(text)
            except ValueError:
                reading = {}
            reason = reading.get('reason')
            if reading.get('status') != 'ok' and reason and reason != PSU_WAITING:
                psu[reason] += 1
            continue
        if any(pattern.match(text) for pattern in USUAL):
            continue
        words = next((words for pattern, words in SAID if pattern.match(text)), None)
        if words:
            said[words] += 1
            continue
        unknown.append((when, text))
    timeouts = sum(1 for _, why in drops.get('deck', []) if DECK_TIMEOUT.search(why))
    strange = {}                    # (device, reason) -> [times]: drops whose reason is no device error
    for device, items in drops.items():
        for when, why in items:
            if not DEVICE_FAULT.search(why):
                strange.setdefault((device, why), []).append(when)
    looping = loops(drops)
    numbers = {'lines': len(lines), 'deck_timeouts': timeouts, 'errors': len(errors),
               'drops': {device: len(items) for device, items in drops.items()}}
    findings = []
    problems = [f'{e} at {clock(when, now)}' for when, e in errors[:3]]
    if len(errors) > 3:
        problems.append(f'and {len(errors) - 3} more')
    for device, (count, window, start) in sorted(looping.items()):
        problems.append(f'the {device} dropped {count} times within {window // 60} minute{"s" if window > 60 else ""} '
                        f'(from {clock(start, now)}): a loop, as when a library update once had the deck '
                        'drop every 5 s')
    for (device, why), times in sorted(strange.items(), key=lambda item: item[1][0])[:3]:
        problems.append(f'the {device} dropped {len(times)} time{"s" if len(times) > 1 else ""} (first at '
                        f'{clock(times[0], now)}) for a reason that is no device error: "{why[:160]}" (a fault in the '
                        'code, as when a library update once broke it)')
    head = f"{unit}'s journal since its start: {len(lines)} lines"
    deck = f'; deck USB timeouts: {timeouts} (a known open issue; one or two are no fault)' if unit == 'rgb-app' else ''
    if problems:
        findings.append(('fail', 'journal', head + '; ' + '; '.join(problems)))
    else:
        findings.append(('ok', 'journal', head + '; no Python error, no failed worker, no device dropping again and again' + deck))
    failed = set(looping) | {device for device, _ in strange}
    others = {device: len(items) - (timeouts if device == 'deck' else 0) for device, items in drops.items()
              if device not in failed}
    others = {device: count for device, count in others.items() if count}
    if others:
        findings.append(('note', 'journal', f'{unit}: devices that dropped with a device error (the app opens them '
                         'again by itself): ' + ', '.join(f'{device} {count}' for device, count in sorted(others.items()))))
    if absent:
        findings.append(('note', 'journal', f'{unit}: not found when first looked for, and looked for again every few '
                         'seconds: ' + ', '.join(sorted(absent))))
    for reason, count in psu.items():
        findings.append(('note', 'journal', f"{unit}: the PSU's readings were unavailable {count} time"
                         f'{"s" if count > 1 else ""}: {reason}'))
    for words, count in said.items():
        findings.append(('note', 'journal', f'{unit}: {words} ({count})'))
    if warnings:
        findings.append(('note', 'journal', f'{unit}: {len(warnings)} warning{"s" if len(warnings) > 1 else ""}, the last '
                         f'at {clock(warnings[-1][0], now)}: {warnings[-1][1]}'))
    if unknown:
        shown = '; '.join(f'"{text[:120]}"' for _, text in unknown[:3])
        findings.append(('note', 'journal', f'{unit}: {len(unknown)} line{"s" if len(unknown) > 1 else ""} this check has '
                         f'not seen in the journal before: {shown}'))
    return findings, numbers


def parse_sse(text):
    """Server-sent events as [(name, id, data)]; an event cut off at the end is left out."""
    events, name, ident, data = [], None, None, []
    for line in text.split('\n'):
        line = line.rstrip('\r')
        if not line:
            if name is not None or data:
                events.append((name or 'message', ident, '\n'.join(data)))
            name, ident, data = None, None, []
        elif line.startswith('event:'):
            name = line[6:].strip()
        elif line.startswith('id:'):
            ident = line[3:].strip()
        elif line.startswith('data:'):
            data.append(line[5:].lstrip(' '))
    return events


def decode_frame(data, layouts):
    """(layout, a bit a light: carried or not) of one rgb8-lights-v1 frame, or (None, why it is wrong)."""
    try:
        raw = base64.b64decode(data, validate=True)
    except ValueError:
        return None, 'not base64'
    if len(raw) < 5 or raw[0] != 1:
        return None, 'not version 1'
    layout = layouts.get(raw[1:5].hex())
    if layout is None:
        return None, 'its layout never came'
    devices = layout['devices']
    bits = (len(devices) + 7) // 8
    size = 5 + bits + 3 * layout['led_total']
    if len(raw) != size:
        return None, f'{len(raw)} bytes where its layout makes {size}'
    mask = raw[5:5 + bits]
    return layout, [bool(mask[i // 8] >> (i % 8) & 1) for i in range(len(devices))]


def judge_stream(status, events, lights, target_fps, hz, seconds):
    """A few seconds of the viewer's stream: (findings, numbers). lights: {id: (led count, coloured)}
    of every light the app lists, coloured when the app has colours for it now, so that every frame
    must carry it; hz: the pushed rate the viewer was started with (its /api/viewer)."""
    numbers = {}
    if status != 200:
        return [('fail', 'stream', f"the viewer's stream did not open (it answered {status or 'nothing'})")], numbers
    names = Counter(name for name, _, _ in events)
    numbers['events'] = dict(names)
    if not events:
        return [('fail', 'stream', f"the viewer's stream sent nothing in {seconds:g} s")], numbers
    layouts, problems, frames, bad, shown = {}, [], [], Counter(), Counter()
    for name, ident, data in events:
        if name == 'lighting-layout':
            try:
                layout = json.loads(data)
                assert layout.get('format') == 'rgb8-lights-v1'
                assert sum(d['led_count'] for d in layout['devices']) == layout['led_total']
                layouts[layout['revision']] = layout
            except (ValueError, AssertionError, KeyError, TypeError, AttributeError):
                problems.append('a lighting layout that is not rgb8-lights-v1 or whose counts do not add up')
        elif name == 'lighting':
            layout, bits = decode_frame(data, layouts)
            if layout is None:
                bad[bits] += 1
                continue
            frames.append(int(ident) if ident and ident.isdigit() else None)
            for device, carried in zip(layout['devices'], bits):
                shown[device['id']] += carried
    if not layouts:
        problems.append('no lighting layout came')
    if bad:
        problems.append('light frames that cannot be read: ' + ', '.join(f'{n} {why}' for why, n in bad.items()))
    every = max(1, round((target_fps or PACED_FPS) / (hz or 30)))
    expected = (target_fps or PACED_FPS) / every
    stamps = [ident for ident in frames if ident is not None]
    rate = (len(stamps) - 1) * 1000 / (stamps[-1] - stamps[0]) if len(stamps) > 2 and stamps[-1] > stamps[0] else None
    numbers.update(frames=len(frames), frames_per_s=None if rate is None else round(rate, 1), expected_per_s=round(expected, 1))
    if layouts:
        layout = list(layouts.values())[-1]
        named = {d['id']: d['led_count'] for d in layout['devices']}
        numbers['lights'] = len(named)
        missing = sorted(set(lights) - set(named))
        if missing:
            problems.append("the stream's layout leaves out " + ', '.join(missing))
        wrong = sorted(i for i in set(lights) & set(named) if named[i] != lights[i][0])
        if wrong:
            problems.append('lights counted otherwise than the app counts them: '
                            + ', '.join(f'{i} {named[i]} (the app: {lights[i][0]})' for i in wrong))
        dark = sorted(i for i, (_, coloured) in lights.items() if coloured and i in named and frames and not shown[i])
        if dark:
            problems.append('frames carry no colours for lights the app drives: ' + ', '.join(dark))
        extra = sorted(set(named) - set(lights))
    else:
        extra = []
    if not frames:
        problems.append('no light frame came')
    elif rate is not None and rate < expected / 2:
        problems.append(f'light frames come {rate:.0f} a second, where every {every}{"rd" if every == 3 else "th"} '
                        f'of the engine\'s makes about {expected:.0f}')
    findings = []
    if problems:
        findings.append(('fail', 'stream', "the viewer's stream: " + '; '.join(problems)))
    else:
        findings.append(('ok', 'stream', f"the viewer's stream sent {len(frames)} light frames in {seconds:g} s "
                         f'({rate:.0f} a second; about {expected:.0f} expected), each with all {len(named)} lights'
                         if rate is not None else f"the viewer's stream sent {len(frames)} light frames, each with "
                         f'all {len(named)} lights'))
    if extra:
        findings.append(('note', 'stream', "the stream's layout names lights the app does not list: " + ', '.join(extra)))
    if not names.get('heartbeat') and seconds >= 2:
        findings.append(('note', 'stream', f'no heartbeat came in {seconds:g} s (one comes about every second)'))
    for name, _, data in events:
        if name == 'screen':
            try:
                numbers['saver'] = json.loads(data).get('saver')
            except (ValueError, AttributeError):
                pass
    return findings, numbers


def judge_case(status, head, body):
    if status == 200 and 'text/html' in head.lower() and '<html' in body[:2000].lower():
        return 'ok', 'case', f'the 3D page answers (/case, {len(body.encode()) // 1024} KB of page)'
    return 'fail', 'case', f'the 3D page does not answer as a page (/case: {status or "no answer"})'


def judge_openrgb(lines):
    found = [line.strip() for line in lines.splitlines() if line.strip()]
    if not found:
        return 'ok', 'openrgb', 'no OpenRGB running'
    return 'fail', 'openrgb', ('OpenRGB is running (' + '; '.join(found[:3]) + '): a stray start of it once '
                               'made the lights strobe; stop it, and keep its unit (openrgb.service) disabled')


def warp_state(messages, deck):
    """(on, in words) of Time Warp. It lives in the app's memory only and starts off with every start;
    each change is written to the journal ('deck: time warp -> red'), and while it is on the
    deck's left dial turns the held fans' blades (/v1/deck's dials)."""
    choice = None
    for text in messages:
        found = WARP.match(text)
        if found:
            choice = found.group(1)
    by_journal = choice not in (None, 'off')
    by_deck = None
    if isinstance(deck, dict) and deck.get('present'):
        by_deck = ((deck.get('dials') or {}).get('left') or {}).get('sets') == 'blades'
    on = by_journal or bool(by_deck)
    words = (f'on ({choice})' if by_journal else "on (the deck's left dial turns the blades)") if on else 'off'
    if by_deck is not None and by_deck != by_journal:
        words += ' (the journal and the deck disagree)'
    return on, words


def dictating(messages):
    """Whether a dictation is going from the deck. It lives in the app's memory only, and the app tells
    nobody but its journal: 'deck: dictation on' as one begins and 'deck: dictation off' as it ends,
    however it ends (the deck's dictation page). The last of those two is what stands."""
    going = False
    for text in messages:
        found = TALK.match(text)
        if found:
            going = found.group(1) == 'on'
    return going


def refusals(saver, warp_on, warp_words, problems, force, talking=False):
    """Why a restart must not go ahead now, in plain words; empty when it may."""
    reasons = []
    if saver:
        reasons.append('the screen saver is showing: restart once it has ended')
    if talking:
        reasons.append('a dictation is going from the deck: a restart would stop it in the middle of what is being '
                       'said; restart once it is off')
    if warp_on and not force:
        reasons.append(f'Time Warp is {warp_words}: it lives only in memory, so a restart turns it off and the fans '
                       'go back to the theme (--force restarts anyway)')
    return reasons + list(problems)


def look_at_code(pc, checkout, python, changed):
    """What the restart would load that is not committed: (problems, what to say). Every uncommitted
    .py under ledlab/ must compile, and load in a fresh Python but for a __main__.py (loading one
    runs it). With any of them changed the services' first modules must load too: a half-done
    edit breaks the files that import it as well as itself."""
    problems, said = [], []

    def listed(paths):
        return ', '.join(paths[:6]) + (f' and {len(paths) - 6} more' if len(paths) > 6 else '')
    part = loaded_part(checkout)
    loaded = [path for _, path in changed if path.startswith(part)]
    others = [path for _, path in changed if not path.startswith(part)]
    if loaded:
        said.append(f'uncommitted in {checkout}/{app_files.package(checkout) or "ledlab"}, which the restart loads: {listed(loaded)}')
    if others:
        said.append(f'uncommitted elsewhere in {checkout}, which the services do not load: {listed(others)}')
    code = [(status, path) for status, path in changed if path.startswith(part) and path.endswith('.py')]
    modules, compiled = [], 0
    for status, path in code:
        if 'D' in status:               # gone: what imported it is loaded below
            continue
        try:
            compile((Path(checkout) / path).read_bytes(), path, 'exec', dont_inherit=True)
        except (SyntaxError, ValueError) as error:
            problems.append(f'{path} does not compile: {error}')
            continue
        except OSError as error:
            problems.append(f'{path} cannot be read: {error}')
            continue
        compiled += 1
        if not path.endswith('__main__.py'):
            modules.append(module_name(path))
    if code:
        modules += [name for name in entry_modules(checkout) if name not in modules]
    for name in modules:
        loaded, out = pc.load(checkout, python, name)
        if not loaded:
            problems.append(f'{name} does not load in a fresh Python: {last_line(out)}')
    if code and not problems:
        said.append(f'{compiled} uncommitted .py under {app_files.package(checkout) or "ledlab"}/ compile{"s" if compiled == 1 else ""}, and '
                    f'{len(modules)} modules load in a fresh Python')
    return problems, said


# -- the record of the last good run -----------------------------------------------------------

def record_file():
    return Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local/state') / 'rgb' / 'verify-live.json'


def read_record(path):
    """The last good run's record, or None (none yet, or not one this tool wrote)."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get('version') != 1 or not isinstance(data.get('devices'), dict):
        return None
    return data


def keep_record(path, devices, when):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps({'version': 1, 'when': when, 'devices': devices}, indent=1, sort_keys=True) + '\n')
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)


# -- the runs ------------------------------------------------------------------------------------

def this_run(pc, unit, props):
    """The journal of the service's run now going, or None when it does not run."""
    since = unix_time(props.get('ActiveEnterTimestamp', ''))
    run = props.get('InvocationID')
    if since is None or not run:
        return None
    return run_lines(pc.journal(unit, since - 1), run, since)


def watch(pc, seconds):
    """/health and /v1/state about once a second for that long: [(health, state)], oldest first."""
    count = max(2, round(seconds) + 1)
    samples = []
    for k in range(count):
        samples.append((read(pc, '/health')[0], read(pc, '/v1/state')[0]))
        if k < count - 1:
            pc.wait(seconds / (count - 1))
    return samples


def check(pc, record_path, forget=(), seconds=SAMPLE_S, report=None):
    """Every read-only check, into one Report; the record is written when the run passes."""
    report = report or Report()
    now = pc.now()
    units = parse_show(pc.show(UNITS))
    for unit in UNITS:
        report.add(*judge_service(unit, units.get(unit + '.service', {}), now))
    # the engine is watched over the same seconds as the viewer's stream is read
    box = {}
    reader = threading.Thread(target=lambda: box.update(stream=pc.viewer_get('/api/stream', seconds=seconds)), daemon=True)
    reader.start()
    samples = watch(pc, seconds)
    reader.join(seconds + 15)
    found, numbers = judge_engine(samples)
    report.extend(found)
    report.numbers.update(numbers)
    # every device
    devices, why = read(pc, '/v1/devices')
    record = read_record(record_path)
    keep = None
    if devices is None:
        report.add('fail', 'devices', f"the app's devices could not be read: {why}")
    else:
        found, keep = judge_devices(devices.get('devices', []), record, forget)
        report.extend(found)
        report.numbers['devices'] = len(keep)
        report.numbers['lights'] = sum(1 for d in keep.values() if 'light' in d['facets'])
    if record is None and Path(record_path).exists():
        report.add('note', 'devices', f'the record {record_path} could not be read, so it was not used')
    # the journals of the runs now going
    run_messages = []
    report.numbers['journal'] = {}
    for unit in UNITS:
        lines = this_run(pc, unit, units.get(unit + '.service', {}))
        if lines is None:
            report.add('fail', 'journal', f'{unit} has no run going, so there is no journal of one to read')
            continue
        found, numbers = judge_journal(unit, lines, now)
        report.extend(found)
        report.numbers['journal'][unit] = numbers
        if unit == 'rgb-app':
            run_messages = [text for _, text, _ in lines]
    # the 3D page and its stream
    report.add(*judge_case(*pc.viewer_get('/case')))
    status, _, text = box.get('stream', (0, '', 'the stream was not read'))
    lights = {}
    for device in (devices or {}).get('devices', []):
        if 'lighting' in (device.get('capabilities') or []):
            output = device.get('output') or {}
            lights[device['id']] = (device.get('led_count'),
                                    output.get('status') == 'ok' and isinstance(output.get('rendered_colors'), list))
    _, _, about = pc.viewer_get('/api/viewer')
    try:
        hz = json.loads(about)['stream']['lighting_hz_max']
    except (ValueError, KeyError, TypeError):
        hz = 30
    found, numbers = judge_stream(status, parse_sse(text), lights, report.numbers.get('target_fps'), hz, seconds)
    report.extend(found)
    report.numbers['stream'] = numbers
    report.add(*judge_openrgb(pc.processes()))
    # said, never failing
    state = next((s for _, s in reversed(samples) if isinstance(s, dict)), None)
    if state:
        desired = state.get('desired', {})
        level = desired.get('brightness_percent')
        report.add('note', 'scene', f'the scene is {desired.get("scene")} at {level} % brightness'
                   + (" (the owner's setting: dark lights are no fault)" if level == 0 else ''))
    active, held = pc.saver()
    saver = active or held
    report.numbers['saver'] = saver
    report.add('note', 'saver', 'the screen saver is showing' if saver else 'the screen saver is not showing')
    deck, _ = read(pc, '/v1/deck')
    warp_on, warp_words = warp_state(run_messages, deck)
    report.numbers['time_warp'] = warp_words
    report.add('note', 'warp', f'Time Warp is {warp_words}')
    # the record: written only after a run that passed
    report.record['path'] = str(record_path)
    if report.ok and keep is not None:
        keep_record(record_path, {i: d for i, d in keep.items() if i not in forget}, pc.now())
        report.record['written'] = True
        report.add('note', 'record', f'this run is now the last good run on record ({record_path})')
    return report


def settle(pc, report, record, forget):
    """After a restart: wait until the app and the viewer answer, the devices are up, and the fans'
    rate is settled with no stall for a few seconds. Says how long each took, or that it did not."""
    def answers():
        return read(pc, '/health')[0] is not None and pc.viewer_get('/health')[0] == 200
    took = wait_until(pc, answers, WAIT_ANSWER_S)
    if took is None:
        report.add('fail', 'restart', f'the app or the viewer did not answer within {WAIT_ANSWER_S} s of the restart')
        return
    report.add('ok', 'restart', f'the app and the viewer answered {took:.1f} s after the restart')
    expected = None if record is None else {i: set(e.get('facets', [])) for i, e in record['devices'].items()
                                            if i not in forget}

    def devices_up():
        devices, _ = read(pc, '/v1/devices')
        if devices is None:
            return False
        works = {d['id']: facets(d) for d in devices.get('devices', []) if 'id' in d}
        if expected is None:
            return all(p.get('light', None) is None for p in works.values())
        return all(i in works and all(works[i].get(part, 'no') is None for part in parts) for i, parts in expected.items())
    took = wait_until(pc, devices_up, WAIT_DEVICES_S)
    report.add('note', 'restart', 'the devices were up after ' + (f'{took:.1f} s' if took is not None else
                                                                   f'more than {WAIT_DEVICES_S} s (see below)'))
    units = parse_show(pc.show(('rgb-app',)))
    props = units.get('rgb-app.service', {})
    seen = {'stalls': None, 'since': None}

    def settled():
        health, _ = read(pc, '/health')
        engine = (health or {}).get('engine') or {}
        if 'stalls' not in engine:
            return False
        if engine['stalls'] != seen['stalls']:
            seen.update(stalls=engine['stalls'], since=pc.now())
            return False
        if pc.now() - seen['since'] < QUIET_S:
            return False
        lines = this_run(pc, 'rgb-app', props) or []
        return any(PACING.match(text) or HUB_HELD.match(text) for _, text, _ in lines)
    took = wait_until(pc, settled, WAIT_SETTLE_S, step=0.5)
    report.add('note', 'restart', "the fans' rate was settled and the stalls still after "
               + (f'{took:.1f} s' if took is not None else f'more than {WAIT_SETTLE_S} s (see below)'))


def wait_until(pc, test, timeout, step=0.25):
    """Seconds until test() held, or None when it had not by timeout."""
    start = pc.now()
    while True:
        if test():
            return pc.now() - start
        if pc.now() - start >= timeout:
            return None
        pc.wait(step)


def summary(report):
    """The stamp's one plain line."""
    n = report.numbers
    head = 'rgb-app and rgb-viewer restarted' if n.get('restarted') else 'rgb-app and rgb-viewer did not restart'
    if report.ok:
        return f'{head}, {n.get("fps", 0):.0f} fps, {n.get("lights", 0)} lights, journal clean'
    failed = next(f['says'] for f in report.findings if f['level'] == 'fail')
    return f'{head}; failed: {failed[:160]}'


def restart(pc, record_path, force=False, forget=(), seconds=SAMPLE_S):
    """--restart: look first, refuse with the reason when it should not go ahead, else restart both
    services, check the new start and stamp what they loaded."""
    report = Report(restart=True)
    units = parse_show(pc.show(UNITS))
    app = units.get('rgb-app.service', {})
    checkout = Path(app.get('WorkingDirectory') or CHECKOUT)
    python = exec_path(app.get('ExecStart')) or sys.executable
    active, held = pc.saver()
    lines = this_run(pc, 'rgb-app', app) or []
    deck, _ = read(pc, '/v1/deck')
    warp_on, warp_words = warp_state([text for _, text, _ in lines], deck)
    problems, said = look_at_code(pc, checkout, python, parse_status(pc.git_status(checkout)))
    report.extend(('note', 'checkout', line) for line in said)
    reasons = refusals(active or held, warp_on, warp_words, problems, force,
                       dictating([text for _, text, _ in lines]))
    if reasons:
        report.extend(('fail', 'restart', 'not restarted: ' + reason) for reason in reasons)
        report.numbers.update(restarted=False, refused=True)
        return report
    if warp_on:
        report.add('note', 'restart', f'Time Warp was {warp_words}; restarted anyway, as --force asked, so it is off now')
    view, unstamped = None, 'tools/verify/stamp.py is not there'
    if stamp is not None:
        try:
            view = stamp.begin(checkout)            # the content the services are about to load
        except Exception as error:                  # a stamp never stands in the restart's way
            unstamped = f'what the restart loads could not be written down ({error})'
    code, out = pc.restart(UNITS)
    report.numbers.update(restarted=code == 0, refused=False)
    if code != 0:
        report.add('fail', 'restart', f'systemctl --user restart {" ".join(UNITS)} failed: {out or code}')
    else:
        settle(pc, report, read_record(record_path), forget)
    check(pc, record_path, forget, seconds, report)
    if view is not None:
        try:
            # It vouches for what the services load and nothing else (else a commit of one
            # doc and one test would read "live passed"): matched on
            # the commit's ledlab/ files, and named so on its line.
            path = stamp.record(checkout, 'live', report.ok, summary(report), view=view, scope=(', '.join(loaded_part(checkout)), list(loaded_part(checkout))))
            report.add('note', 'stamp', f'live stamp written: {path}')
        except Exception as error:
            report.add('note', 'stamp', f'no stamp written: {error}')
    else:
        report.add('note', 'stamp', f'no stamp written: {unstamped}')
    return report


def words(report):
    label = {'ok': 'ok', 'fail': 'FAIL', 'note': 'note'}
    if report.restart and report.numbers.get('refused'):
        title = f'The running app, {clock(report.when)}: a restart was asked for and not made'
    elif report.restart and not report.numbers.get('restarted'):
        title = f'The running app, {clock(report.when)}: a restart was tried and failed, then looked at'
    elif report.restart:
        title = f'The running app, restarted and looked at {clock(report.when)}'
    else:
        title = (f'The running app, looked at {clock(report.when)}: read only (nothing restarted, so no stamp is '
                 'written; only --restart writes one)')
    lines = [title] + [f'  {label[f["level"]]:4}  {f["says"]}' for f in report.findings]
    failed = sum(1 for f in report.findings if f['level'] == 'fail')
    lines.append('All is well.' if not failed else f'Not well: {failed} check{"s" if failed > 1 else ""} failed.')
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--json', action='store_true', help='one JSON report instead of words')
    parser.add_argument('--restart', action='store_true', help='restart rgb-app and rgb-viewer, then look')
    parser.add_argument('--force', action='store_true', help='with --restart: restart though Time Warp is on')
    parser.add_argument('--forget', action='append', default=[], metavar='ID',
                        help='a device taken away on purpose: not expected this run, and not in the next record')
    parser.add_argument('--seconds', type=float, default=SAMPLE_S, help='how long to watch the engine and the stream')
    args = parser.parse_args(argv)
    if args.force and not args.restart:
        parser.error('--force goes with --restart')
    if args.seconds < 2:
        parser.error('--seconds must be at least 2')
    pc = PC()
    if args.restart:
        report = restart(pc, record_file(), args.force, args.forget, args.seconds)
    else:
        report = check(pc, record_file(), args.forget, args.seconds)
    print(json.dumps(report.as_json(), indent=1) if args.json else words(report))
    return 0 if report.ok else 1


if __name__ == '__main__':
    sys.exit(main())
