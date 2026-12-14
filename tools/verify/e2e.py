#!/usr/bin/env python3
"""The end-to-end check: the whole app on fake devices, driven the way the owner
uses it, checked by what the owner would see.

    python3 tools/verify/e2e.py [--tree PATH] [--features a,b] [--map FILE] [--out DIR] [--json] [--list]
                                [--guard mine|sandbox] [--icons-cache DIR] [--keep]

It stands up the app (ledlab/app.py's main, from the checkout or from --tree)
with every device faked (tools/verify/fakes.py), and the case viewer pointed at
it, in a folder of their own; then runs each feature of the map
(tools/verify/features.toml), each from the same known state: a press or a
dial turn on the fake deck, a tap on the drawn deck through the viewer, a call
to the API; and checks what comes out: the state the API reads back, what each
fake device received, the deck's pictures, the stream's lights, the page.

The map's features are the made-up PC `first`'s unless a feature names another made-up PC
(`pc`: one of fakes.py's PCS). Each PC named is stood up in a sandbox of its own,
one after another on the same ports, `first` first, and stopped before the
next: a PC whose own iCUE LINK hub the app drives itself (`hubs`, whose config names
the part `icue-link-hub`), that one with a keyboard too (`hubs-keyboard`), that
one with a hub of fans alone, no liquid cooler (`hubs-fans`), and a PC with no hub
whose fans are chained on the second plug of the board's light chip (`plug`, whose
config names the part `it8297-fans`). A PC that needs a part
the tree's shelf has not (ledlab/parts.py) is not stood up, and a feature that needs a
path the tree's API does not serve (`needs`), or a field that path's answer has not
(`needs_field`), is not run: each is said as skipped, so that a tree from
before the part, the path or the field can still be judged.

Three checks belong to the whole run, not to the map. Before the features, that
every light looks its own way in each theme (themes-differ, read from the
calibration). After them, once the app has been stopped as its service is
stopped: that the stop itself handed every device back (hand-back; only what the
fakes saw after the stop began counts, never a hand-back a feature made earlier),
and that every frame the keyboard was sent, all run long, was a colour frame as
the keyboard takes one, of its whole 440 bytes (keyboard-frames). Each other PC
has the same three for the devices it has, named with the PC (hand-back-hubs).
Where the PC has a mouse pad (ledlab/mm700.py) there is a fourth: that every
report the pad's made-up node was written, all run long, was one of the pad's
five, and that its other interface was written nothing (mousepad-reports).
Where it has a mouse (ledlab/nightsword.py) there
is the same of the mouse: every report its made-up node was written was one of
the mouse's three, and its first interface, the one the PC takes its movement
and buttons from, was written nothing (mouse-reports).

A feature that fails gets a folder in --out: trace.txt and trace.json (each
step: what it did, what was expected, what was seen), deck.png (the fake deck's
screen and keys at that moment), and one plain sentence of what broke; the first
failure of a run also gets one picture of the page (one tab, under a short limit)
when tools/verify/page.py is there to take one and the screen saver does not
show. The summary goes to stdout (--json: one JSON report); the exit code is 0
when every feature passed and nothing else went wrong, else 1: a guard that
stopped something, a process or a port of the run left behind, a stop that
overstayed SIGTERM, or a start or a calibration that failed each fail a run on
their own, whatever the features did. A run of the whole map, the tree's own
tools/verify/features.toml, is stamped (tools/verify/stamp.py) on the tree it ran
from when that is a git working tree; a run of part of it (--features, --map) is not.

Everything it starts it stops: no process and no listening port of its own is
left when it ends (it looks, with ss and /proc, and fails if there is). Its
children are tied to it: if it is killed, even with SIGKILL, they get SIGTERM and
stop; SIGTERM and SIGHUP end it as Ctrl-C does, and nothing cuts the cleanup
short. One run at a time: a run holds a lock for its whole length, and another
started beside it says so and starts nothing. The sandbox's folder goes in the
temp folder, or in /dev/shm when the temp folder has no room: /tmp can be one
quota for every session of the user, and a run fails half way when the other
sessions have filled it. Nothing starts without room, and a run that ran out of
it says so.

Its ports are 27650-27659 only: the app 27650, the viewer 27651 and the fakes'
control door 27652. Nothing here talks to the live services. A tree from before
the app drove the fans' hub, the mouse pad and the mouse itself (the last of the
three from e21b7ea on) handed them to a second program, which nothing
here stands up: its app is refused by the fakes, in words, and the run fails."""
import argparse
import ast
from contextlib import suppress
import http.client
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.error
import urllib.request

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[1]
PORTS = {'api': 27650, 'viewer': 27651, 'control': 27652}
RANGE = range(27650, 27660)
BOOT_S = 150                    # the app ready (devices open, the deck's pictures drawn) by then
STOP_S = {'viewer': 10, 'app': 40}     # each stopped by then after its SIGTERM (the app hands its devices back)
LOCK = b'\0rgb-verify-e2e-27650'    # an abstract socket's name: one run at a time holds it (and 27650-27659);
                                    # one per machine, whatever TMPDIR says, freed by the kernel however a run ends
MARK = '.rgb-e2e-sandbox'       # in each sandbox folder: the pid of the run that made it (clear_stale)
EVIDENCE_PAGE_S = 90            # the one page picture a run takes for a failure: one tab, at most this long
NAMES = {'fans': 'the fans', 'keyboard': 'the keyboard', 'mouse': 'the mouse', 'mousepad': 'the mouse pad',
         'headset-stand': 'the headset stand', 'deck-keys': "the deck's key colours",
         'deck-free-keys': "the deck's keys with no picture (the middle of the top row, and the bottom row)",
         'deck-rings': "the deck's knob rings", 'deck-lcd': "the deck's screen", 'case-strip': "the case's light strip",
         'ram-0': 'the near RAM stick', 'ram-1': 'the far RAM stick', 'board': "the board's three lights",
         'own-hub': "the lights on the PC's own hub", 'plug-fans': "the fans on the board's plug",
         'light-towers': 'the light towers'}
# The made-up PCs a feature can name (`pc`; fakes.py's PCS has each one's config), in the order they are stood
# up, each with the parts the tree's shelf must have for it. A feature that names none is `first`'s.
PCS = {'first': (), 'hubs': ('icue-link-hub',), 'hubs-keyboard': ('icue-link-hub', 'galleon-100-sd'),
       'hubs-fans': ('icue-link-hub',), 'plug': ('it8297-fans',)}
FAN_NAMES = {1: 'rear exhaust', 2: 'cold intake front', 3: 'floor intake by the PSU', 4: 'cold intake middle',
             5: 'floor intake front', 6: 'cold intake rear', 13: 'side bottom', 14: 'front top', 15: 'side top',
             16: 'front middle', 17: 'front bottom', 18: 'side middle'}


def light_words(light):
    if light.startswith('fan-') and light[4:].isdigit():
        return f"the {FAN_NAMES.get(int(light[4:]), light)} fan"
    return NAMES.get(light, light)


# -- talking to the sandbox ------------------------------------------------------

def request(method, url, body=None, timeout=30, raw=None, headers=None):
    """(status, value): value is the JSON answer, or the text when it is not JSON."""
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    sent = dict(headers or {})
    if data is not None:
        sent.setdefault('Content-Type', 'application/json')
    req = urllib.request.Request(url, data, sent, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as reply:
            status, text, kind = reply.status, reply.read(), reply.headers.get('Content-Type', '')
    except urllib.error.HTTPError as error:
        status, text, kind = error.code, error.read(), error.headers.get('Content-Type', '')
    if 'json' in kind:
        try:
            return status, json.loads(text)
        except ValueError:
            pass
    return status, text if kind.startswith('image/') else text.decode('utf-8', 'replace')


# -- one run at a time, and nothing of it left behind ------------------------------------

def hold_the_ports():
    """The socket that says this run has 27650-27659, held for the whole run (from
    before the ports are looked at to after the stamp), or None while another run
    holds it. An abstract socket: no file, and the kernel lets it go however the
    holder ends. The children do not inherit it (Popen closes what it is not given)."""
    holder = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        holder.bind(LOCK)
    except OSError:
        holder.close()
        return None
    return holder


def tie_to(runner):
    """Popen's preexec_fn for the runner's children: each gets SIGTERM the moment the
    runner ends, however it ends (SIGKILL included: the kernel sends it), and never
    starts once the runner has already gone. The app takes SIGTERM as the service's
    stop: it hands its devices back and ends."""
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)        # found before the fork; the child only calls it

    def tie():
        libc.prctl(1, signal.SIGTERM, 0, 0, 0)      # PR_SET_PDEATHSIG
        if os.getppid() != runner:
            os._exit(1)
    return tie


def stop_group(proc, grace=10):
    """A child started in a session of its own stopped with everything it started:
    SIGTERM to its group, SIGKILL to what is left after `grace` seconds."""
    for number, wait in ((signal.SIGTERM, grace), (signal.SIGKILL, grace)):
        with suppress(ProcessLookupError, PermissionError):
            os.killpg(proc.pid, number)
        try:
            proc.communicate(timeout=wait)
            break
        except subprocess.TimeoutExpired:
            continue
    with suppress(ProcessLookupError, PermissionError):
        os.killpg(proc.pid, signal.SIGKILL)         # anything of its group still there


def stop_on_signals():
    """SIGTERM and SIGHUP (a closed terminal, a time limit, a stopped job) end a run as
    Ctrl-C does: the cleanup in main() runs. Once one has come, more are ignored, so
    they cannot cut the cleanup short."""
    def handler(number, _frame):
        for name in ('SIGTERM', 'SIGHUP'):
            signal.signal(getattr(signal, name), signal.SIG_IGN)
        raise SystemExit(128 + number)
    for name in ('SIGTERM', 'SIGHUP'):
        signal.signal(getattr(signal, name), handler)


def clear_stale(roots):
    """Sandbox folders that runs killed outright (nothing of them could clean up) left
    behind, known by MARK, whose run is gone: [the folders removed]. Called with the
    lock held, so no folder of a live run is touched."""
    gone = []
    for root in roots:
        for folder in Path(root).glob('rgb-e2e-*'):
            with suppress(OSError, ValueError):
                if not folder.is_dir() or folder.is_symlink():
                    continue
                pid = int((folder / MARK).read_text().split()[0])
                if pid != os.getpid() and not Path(f'/proc/{pid}').exists():
                    shutil.rmtree(folder, ignore_errors=True)
                    gone.append(str(folder))
    return gone


def saver_showing():
    """Whether the owner's screen saver shows now: nothing is drawn beside it (docs/SCREENSAVER.md)."""
    with suppress(OSError, subprocess.SubprocessError):
        return subprocess.run(['systemctl', '--user', 'is-active', '--quiet', 'rgb-screensaver'],
                              capture_output=True, timeout=10).returncode == 0
    return False


def suite_guard(judge):
    """The folder of the suite's guard (a sitecustomize.py) in the judge's own folder,
    never the tree under test's, or None."""
    for folder in (judge / 'sandbox' / 'python', judge / 'sandbox'):
        if (folder / 'sitecustomize.py').exists():
            return folder
    return None


def suite_contract(judge, sandbox_dir, tree):
    """The environment that arms the suite's guard (tools/verify/sandbox, the judge's
    own) in a sandbox process, as its own runs arm it (sandbox.Run.environment): the
    sandbox folder its own, the tree read and never written, the owner's home and
    runtime folders and the live services' ports out of reach, its programs refused.
    The network is the PC's (its private one would hide the sandbox's ports from the
    runner)."""
    if suite_guard(judge) is None:
        raise FileNotFoundError(f"no sitecustomize.py in {judge / 'sandbox'}")
    sys.path.insert(0, str(judge))
    try:
        import sandbox as suite
    finally:
        sys.path.remove(str(judge))
    return {'PYTHONPATH': str(suite_guard(judge)), 'PYTHONNOUSERSITE': '1', 'RGB_SANDBOX': '1',
            'RGB_SANDBOX_NAME': 'the e2e sandbox', 'RGB_SANDBOX_LOG': str(sandbox_dir / 'suite-guard.log'),
            'RGB_SANDBOX_OWN': json.dumps([str(sandbox_dir)]), 'RGB_SANDBOX_TREE': str(tree),
            'RGB_SANDBOX_HOME': str(Path.home()),
            'RGB_SANDBOX_RUNTIME': os.environ.get('XDG_RUNTIME_DIR') or f'/run/user/{os.getuid()}',
            'RGB_SANDBOX_NET': 'shared', 'RGB_SANDBOX_CARDS': '[]',
            'RGB_SANDBOX_PORTS': json.dumps({str(k): v for k, v in suite.LIVE_PORTS.items()}),
            'RGB_SANDBOX_PROGRAMS': json.dumps(suite.PROGRAMS)}


def beside(name):
    """A file of the checks beside this one, loaded by its path under a name of its own: the
    judge's copy, as this file is, never the one of the tree under test."""
    spec = importlib.util.spec_from_file_location(f'verify_{name}', HERE / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


app_files = beside('layout')   # where a file of the app is, in a tree laid out either way


# The made-up PC's twelve fans as the 3D page's saved fan map stands them (the state folder's
# fan-layout.json, version 2, in the page's units). Without one the page draws nothing ("The
# saved fan map is incomplete"), and the looks stand the fans by their own copy instead of the
# file. It is the table tools/verify/regress.py stands its made-up PC's fans by, taken from
# that file, so that the checks have one sample layout and not two to keep alike. It is what a
# made-up PC is given: nothing a check expects to see is taken from another tool.
regress = beside('regress')
FAN_LAYOUT = regress.FAN_LAYOUT
# Each made-up PC's build.json, where it has one (fakes.py's BUILDS; the PCs' configs are fakes.py's to write).
# It is written here, before the app and the viewer are started: a program reads its build once, as the first
# file that needs it is loaded (ledlab/build.py), and the viewer reads which drawings stand from it.
BUILDS = beside('fakes').BUILDS


class Sandbox:
    """The app and the viewer on fake devices, in a folder of their own."""

    def __init__(self, tree, judge, guard, icons, keep, log, pc='first'):
        self.tree, self.judge, self.keep, self.say = tree, judge, keep, log
        self.pc = pc                    # which PC is made up (PCS)
        self.guard = guard
        self.icons = icons
        self.dir = None
        self.app = self.viewer = None
        self.final = None
        self.stop_mark = None           # the fakes' count of what they were sent when the app's stop began (stop)

    # -- the folder ---------------------------------------------------------------
    def prepare(self, root):
        """The sandbox's folder, made in `root` (sandbox_root)."""
        self.dir = Path(tempfile.mkdtemp(prefix='rgb-e2e-', dir=root))
        (self.dir / MARK).write_text(f'{os.getpid()}\n')        # whose it is, for clear_stale
        for part in ('state/rgb', 'run', 'home', 'cache/rgb/deck-icons', 'config', 'tmp'):
            (self.dir / part).mkdir(parents=True, exist_ok=True)
        (self.dir / 'run').chmod(0o700)
        # every theme in its new look (rig.py's trial file)
        (self.dir / 'state/rgb/looks.json').write_text(json.dumps({'new': ['ember', 'beads', 'firefly'], 'failed': {}}))
        (self.dir / 'state/rgb/fan-layout.json').write_text(json.dumps(FAN_LAYOUT, indent=1) + '\n')
        if self.pc in BUILDS:
            (self.dir / 'state/rgb/build.json').write_text(json.dumps(regress.build_for(self.tree, BUILDS[self.pc]), indent=1) + '\n')
        # The deck's icon loops are drawn afresh (about 20 s of a core) unless --icons-cache
        # gives loops an earlier run drew: their names say what drew them, the tree's path
        # included, so they serve only the same tree. The live app's own cache is never read.
        if self.icons and self.icons.is_dir():
            for path in self.icons.glob('*.frames'):
                with suppress(OSError):
                    shutil.copyfile(path, self.dir / 'cache/rgb/deck-icons' / path.name)
        return self.dir

    def env(self):
        d = self.dir
        env = {'PATH': '/usr/bin:/bin', 'HOME': str(d / 'home'), 'XDG_STATE_HOME': str(d / 'state'),
               'XDG_RUNTIME_DIR': str(d / 'run'), 'XDG_CACHE_HOME': str(d / 'cache'),
               'XDG_CONFIG_HOME': str(d / 'config'), 'TMPDIR': str(d / 'tmp'), 'LANG': 'C.UTF-8',
               'PYTHONUNBUFFERED': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
        if self.guard == 'sandbox':          # the suite's guard, armed, on top of fakes.py's, from the judge's folder
            env.update(suite_contract(self.judge, d, self.tree))
        return env

    # -- the processes ----------------------------------------------------------------
    def start(self):
        """Both children in sessions of their own (a signal to the runner's group does
        not reach them), each tied to the runner (tie_to)."""
        fakes = self.judge / 'fakes.py'
        ports = ','.join(f'{k}={v}' for k, v in PORTS.items() if k != 'viewer')
        tie = tie_to(os.getpid())
        self.app = subprocess.Popen(
            [sys.executable, str(fakes), 'app', '--dir', str(self.dir), '--tree', str(self.tree), '--ports', ports,
             '--guard', self.guard] + ([] if self.pc == 'first' else ['--pc', self.pc]),
            cwd=self.dir, env=self.env(), stdin=subprocess.DEVNULL,
            stdout=open(self.dir / 'app.log', 'wb'), stderr=subprocess.STDOUT, start_new_session=True, preexec_fn=tie)
        self.viewer = subprocess.Popen(
            [sys.executable, str(fakes), 'viewer', '--dir', str(self.dir), '--tree', str(self.tree),
             '--port', str(PORTS['viewer']), '--api-url', f'http://127.0.0.1:{PORTS["api"]}', '--guard', self.guard],
            cwd=self.dir, env=self.env(), stdin=subprocess.DEVNULL,
            stdout=open(self.dir / 'viewer.log', 'wb'), stderr=subprocess.STDOUT, start_new_session=True, preexec_fn=tie)

    def died(self):
        """Why a process of the sandbox has ended, or None while both run."""
        for name, proc in (('the sandbox app', self.app), ('the sandbox viewer', self.viewer)):
            if proc is not None and proc.poll() is not None:
                why = self.guard_said()
                if proc.returncode == 3 and not why:        # fakes.py's main: a guard asked for is not there
                    return f"{name} would not run (exit 3): the suite's guard was asked for and is not armed"
                return f'{name} stopped (exit {proc.returncode})' + (f': the guard caught {why}' if why else '')
        return None

    def guard_said(self):
        with suppress(OSError, ValueError, IndexError):
            return json.loads((self.dir / 'guard.log').read_text().splitlines()[-1])['what']
        with suppress(OSError, ValueError, IndexError):       # the suite's guard: kind, what, who
            return "the suite's guard: " + (self.dir / 'suite-guard.log').read_text().splitlines()[-1].split('\t')[1]
        return None

    def boot(self):
        """Wait for both to answer and for the app to be ready (every device open,
        the fans at their paced rate, the deck's pictures drawn)."""
        deadline = time.monotonic() + BOOT_S
        last = None
        while time.monotonic() < deadline:
            dead = self.died()
            if dead:
                return False, dead
            with suppress(OSError, ValueError):
                _, ready = self.control('GET', '/ready', timeout=5)
                if isinstance(ready, dict):
                    last = ready
                    if ready.get('ready'):
                        status, _ = request('GET', f'http://127.0.0.1:{PORTS["viewer"]}/health', timeout=5)
                        if status == 200:
                            viewer = (self.dir / 'viewer.log').read_text(errors='replace')
                            if not ready.get('guard') or 'fakes: the guard: None' in viewer or \
                                    'fakes: the guard: ' not in viewer:
                                return False, 'a sandbox process runs without a guard'
                            self.guards = (ready['guard'], viewer.split('fakes: the guard: ', 1)[1].split('\n', 1)[0])
                            return True, 'ready'
            time.sleep(0.25)
        return False, f'not ready after {BOOT_S} s: still waiting for {", ".join((last or {}).get("missing", ["the control door"]))}'

    def control(self, method, path, body=None, timeout=60):
        return request(method, f'http://127.0.0.1:{PORTS["control"]}{path}', body, timeout)

    def count_now(self):
        """The fakes' count of what they have been sent so far (a mark's `seq`), or
        None when the control door does not answer."""
        with suppress(OSError, ValueError, TypeError, KeyError, http.client.HTTPException):
            _, mark = self.control('GET', '/mark', timeout=10)
            return int(mark['seq'])
        return None

    def stop(self):
        """Stop both (the app as the service is stopped: SIGTERM, then its devices
        are handed back), and read what the fakes saw last. Just before the app is
        sent SIGTERM, the moment is marked (stop_mark): what the fakes saw after it
        is the stop's own, and a hand-back a feature made before it is not. Reading
        the last 200 events of the whole run instead is not enough: api-onboard hands
        the keyboard back five features before the end, and a stop that never handed
        it back would pass."""
        said = []
        for name, proc, wait in (('viewer', self.viewer, STOP_S['viewer']), ('app', self.app, STOP_S['app'])):
            if proc is None or proc.poll() is not None:
                continue
            if name == 'app':
                self.stop_mark = self.count_now()
            with suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(wait)
            except subprocess.TimeoutExpired:
                said.append(f'the sandbox {name} did not stop within {wait} s of SIGTERM')
                with suppress(ProcessLookupError):
                    os.killpg(proc.pid, signal.SIGKILL)
                proc.wait(10)
        for proc in (self.viewer, self.app):
            if proc is not None:
                with suppress(ProcessLookupError, PermissionError):
                    os.killpg(proc.pid, signal.SIGKILL)       # anything its group left behind
        with suppress(OSError, ValueError):
            self.final = json.loads((self.dir / 'final.json').read_text())
        return said

    def leftovers(self):
        """[what is left] of this run: a process naming its folder, and a socket on
        27650-27659 held by such a process or by the runner itself. Another
        program's socket there is not this run's; one in TIME-WAIT belongs to no
        one (the kernel closes those itself)."""
        left, ours = [], {os.getpid()}
        marker = str(self.dir).encode()
        for entry in os.listdir('/proc'):
            if entry.isdigit() and int(entry) != os.getpid():
                with suppress(OSError):
                    if marker in Path(f'/proc/{entry}/cmdline').read_bytes():
                        left.append(f'process {entry} still runs')
                        ours.add(int(entry))
        with suppress(OSError, subprocess.SubprocessError):
            listed = subprocess.run(['ss', '-Htanp'], capture_output=True, text=True, timeout=10).stdout
            for row in listed.splitlines():
                parts = row.split()
                if len(parts) < 5 or parts[0] == 'TIME-WAIT':
                    continue
                ports = [end.rsplit(':', 1)[-1] for end in parts[3:5]]
                if any(port.isdigit() and int(port) in RANGE for port in ports) and \
                        {int(pid) for pid in re.findall(r'pid=(\d+)', row)} & ours:
                    left.append(f'socket {parts[0]} {parts[3]} -> {parts[4]}')
        return left

    def keep_icons(self):
        """Loops the sandbox drew go to the icon cache given (never the live app's)."""
        if not self.icons or self.dir is None:
            return
        with suppress(OSError):
            self.icons.mkdir(parents=True, exist_ok=True)
            for path in (self.dir / 'cache/rgb/deck-icons').glob('*.frames'):
                if not (self.icons / path.name).exists():
                    shutil.copyfile(path, self.icons / path.name)

    def remove(self):
        if self.dir is not None and not self.keep and self.dir.name.startswith('rgb-e2e-'):
            shutil.rmtree(self.dir, ignore_errors=True)


ROOM = 80_000_000       # bytes a run writes at most while it runs: the icon loops drawn, logs, state
REPORT_ROOM = 10_000_000    # and what a failing run leaves in --out


def room_short(folder, size=ROOM):
    """None when `folder` can take `size` bytes, else why not. A /tmp can be
    shared under one quota by every session of the user (a run then fails half way
    with "Disk quota exceeded"), so it is tried, not read off df."""
    probe = Path(folder) / f'.rgb-e2e-room-{os.getpid()}'
    try:
        with open(probe, 'wb') as stream:
            for _ in range(max(1, size // 10_000_000)):
                stream.write(bytes(10_000_000))
        return None
    except OSError as error:
        return f'{folder} has no room for a run ({error.strerror})'
    finally:
        with suppress(OSError):
            probe.unlink()


def sandbox_root():
    """(where the sandbox goes, None) or (None, why there is no such place): the temp
    folder, or /dev/shm beside it when the temp folder has no room (a tmpfs of its
    own, under its own quota). Either must be short: the number pad's
    typist is a socket in the sandbox, and a socket's name is 107 bytes at most."""
    said = []
    for root in [tempfile.gettempdir()] + (['/dev/shm'] if os.path.isdir('/dev/shm') else []):
        if len(root) > 60:
            said.append(f'{root} is too long a path for a socket in it')
            continue
        short = room_short(root)
        if short is None:
            return root, None
        said.append(short)
    return None, '; '.join(said)


def out_of_room(folder):
    """A line of the sandbox's logs saying the disk or the quota was full, or None."""
    for name in ('app.log', 'viewer.log'):
        with suppress(OSError):
            for line in (Path(folder) / name).read_text(errors='replace').splitlines():
                if 'Disk quota exceeded' in line or 'No space left on device' in line:
                    return line.strip()[:200]
    return None


def ports_taken():
    """[(port, who)] of 27650-27659 already listening: another run, most likely."""
    taken = []
    with suppress(OSError, subprocess.SubprocessError):
        listed = subprocess.run(['ss', '-Hltn'], capture_output=True, text=True, timeout=10).stdout
        for row in listed.splitlines():
            parts = row.split()
            if len(parts) >= 4:
                port = parts[3].rsplit(':', 1)[-1]
                if port.isdigit() and int(port) in RANGE:
                    taken.append(int(port))
    return sorted(set(taken))


# -- the feature map --------------------------------------------------------------

def load_map(path):
    with open(path, 'rb') as stream:
        data = tomllib.load(stream)
    features = data.get('feature', [])
    seen = set()
    for feature in features:
        for field in ('id', 'name', 'how', 'steps'):
            if field not in feature:
                raise ValueError(f"a feature without {field!r}: {feature.get('id', feature)}")
        if feature['id'] in seen:
            raise ValueError(f"feature {feature['id']} twice")
        seen.add(feature['id'])
        if feature.get('pc', 'first') not in PCS:
            raise ValueError(f"{feature['id']}: no such made-up PC: {feature['pc']}")
        if feature.get('needs_field') and not feature.get('needs'):
            raise ValueError(f"{feature['id']}: needs_field says a field of the answer of `needs`, which is not said")
        for step in feature['steps']:
            if ('do' in step) == ('expect' in step):
                raise ValueError(f"{feature['id']}: a step is one `do` or one `expect`: {step}")
    return data, features


def expand(step, lists):
    """One check per light when a step names several (`lights`: a list, or the
    name of one of the map's [lists])."""
    if 'lights' not in step:
        return [step]
    lights = lists[step['lights']] if isinstance(step['lights'], str) else step['lights']
    return [{**{k: v for k, v in step.items() if k != 'lights'}, 'light': light} for light in lights]


SANDBOX_KINDS = {'state', 'solid', 'still', 'made-up', 'moving', 'frames', 'theme', 'door', 'events', 'launched',
                 'saver', 'monitor', 'duty', 'deck', 'pictures', 'journal', 'open', 'integrated', 'quiet-network',
                 'level', 'own-hub', 'pad', 'mouse', 'towers'}


def described(step):
    """What a check expects, in words, when the map gives none (`says`)."""
    if 'says' in step:
        return step['says']
    kind = step['expect']
    light = light_words(step['light']) if 'light' in step else ''
    if kind == 'state':
        return f"the state's {step['path']} is {json.dumps(step['equals'])}"
    if kind == 'theme':
        return f"{light} show {step['theme']}'s colours" + (f", not {step['from']}'s" if step.get('from') else '')
    if kind == 'solid':
        return f"{light} {'no longer ' if step.get('not') else ''}show {step['color']}"
    if kind == 'still':
        return (f"{light} stand still, byte for byte, in every frame from the moment the freeze settled to the end of "
                f"{step.get('within_s', 3)} s (at least {step.get('frames', 30)} frames)")
    if kind == 'made-up':
        return "every fan held in Time Warp is lit up to about five times the frame before the freeze (its make-up)"
    if kind == 'moving':
        return f"{light} move again"
    if kind == 'door':
        modes = {0: 'not in Time Warp', 1: 'frozen', 2: 'turning clockwise', 3: 'turning counterclockwise'}
        speeds = {0: 'slow', 1: 'medium', 2: 'fast'}
        return f"the Time Warp door holds every fan {modes.get(step['mode'], step['mode'])}" + (
            f", {speeds.get(step['speed'], step['speed'])}" if 'speed' in step and step['mode'] else '') + (
            (', with double blades' if step.get('double') else ', with single blades') if step['mode'] else '')
    if kind == 'frames':
        return f"{light} are sent at least {step.get('count', 1)} new frames"
    if kind == 'level':
        return f"{light} are " + ' and '.join(
            [f"no brighter than {step['most']} % of full" for _ in range('most' in step)] +
            [f"at least {step['least']} % of full at their brightest" for _ in range('least' in step)])
    if kind == 'own-hub':
        who = {'the app': 'is driven by the app', 'its own': 'drives itself'}.get(step.get('mode'), '')
        return "the PC's own hub " + ', '.join(
            [who] * bool(who) + ['taken over once' if step['taken'] == 1 else f"taken over {step['taken']} times"
                                 for _ in range('taken' in step)] +
            [f"every fan of it at {step['fans']} %" for _ in range('fans' in step)] +
            [f"its pump at {step['pump']} %" for _ in range('pump' in step)] +
            [f"no fan of it ever sent {step['never']} %" for _ in range('never' in step)])
    if kind == 'events':
        source = {'typist': "the number pad's typist", 'hub': "the fans' hub", 'launcher': 'the launcher',
                  'screensaver': 'the screen saver', 'keyboard': 'the keyboard'}.get(step['source'], step['source'])
        if 'equals' in step:
            return f"{source} is handed exactly {step['equals']}"
        if 'has' in step:
            return f"{source} is handed {step['has']!r}"
        if 'count' in step:
            return f"{source} is handed {step['count']} thing(s)"
        return f"{source} is handed nothing"
    if kind == 'launched':
        return f"the launcher is handed {' '.join(step['command'])}" if 'command' in step else 'nothing is launched'
    if kind == 'saver':
        return (f"the screen saver is {'showing' if step['running'] else 'not showing'}" +
                (f", after {step['calls']} call(s)" if 'calls' in step else ''))
    if kind == 'monitor':
        return {3: 'the desktop is told to put the monitor to sleep', 0: 'the desktop is asked for the monitor back',
                None: 'the desktop is told nothing'}.get(step.get('set'), f"monitor {step.get('set')}")
    if kind == 'duty':
        return f"this PC's fans are all set to {step['percent']} % (never under 20 where the app takes their hub itself)"
    if kind == 'deck':
        parts = []
        if 'page' in step:
            parts.append(f"shows the {step['page']} page")
        if 'stills' in step:
            parts.append(f"has pictures on keys {step['stills']}")
        if 'names' in step:
            parts.append('names its keys ' + ', '.join(n or '-' for n in step['names']))
        if 'dials' in step:
            parts.append(', '.join(f"its {d} knob says {v}" for d, v in step['dials'].items()))
        if 'theme' in step:
            parts.append(f"shows {step['theme']}'s pictures")
        if step.get('same_as_mark'):
            parts.append('shows the same pictures as before')
        if step.get('differs_from_mark'):
            parts.append('shows other pictures than before')
        return 'the drawn deck ' + '; '.join(parts)
    if kind == 'pictures':
        words = []
        if step.get('keys'):
            words.append(f"the deck's keys {step['keys']} are sent pictures")
        if step.get('quiet'):
            words.append(f"keys {step['quiet']} are sent at most {step.get('most', 0)}")
        return ' and '.join(words) + (' (since the start)' if step.get('ever') else '')
    if kind == 'journal':
        return f"the journal says {step['has']!r}" if 'has' in step else f"the journal never says {step['lacks']!r}"
    if kind == 'open':
        return ' and '.join(f"{', '.join(step[w])} {w}" for w in ('open', 'closed') if step.get(w))
    if kind == 'integrated':
        return ' and '.join(f"the app {'drives' if w == 'held' else 'has handed back'} the hub of the "
                            f"{', '.join(step[w])}" for w in ('held', 'back') if step.get(w))
    if kind == 'pad':
        return {'handed back': 'the mouse pad is handed back to its own lighting',
                'taken': 'the mouse pad is taken again'}.get(step.get('is'), f"the mouse pad is {step.get('is')}")
    if kind == 'mouse':
        return {'handed back': 'the mouse is handed back to its own lighting',
                'taken': 'the mouse is taken again'}.get(step.get('is'), f"the mouse is {step.get('is')}")
    if kind == 'towers':
        return {'handed back': 'the light towers are handed back to their own lighting',
                'taken': 'the light towers are taken again'}.get(step.get('is'), f"the light towers are {step.get('is')}")
    if kind == 'quiet-network':
        return 'the beat calls nobody and the API lists no slave'
    if kind == 'api':
        return f"GET {step['path']}" + (f": {step['field']}" if 'field' in step else '') + (
            '' if 'equals' not in step else ' is empty' if step['equals'] == {} else f" is {json.dumps(step['equals'])}") + (
            f", every one {step['all']}" if 'all' in step else '')
    if kind == 'viewer':
        return f"the viewer's {step['path']} answers with {', '.join(step.get('has', ())) or 'anything'}"
    if kind == 'stream':
        what = f"{step['light']} at {step['color']}" if 'light' in step else (
            f"{'an' if step['event'][:1] in 'aeiou' else 'a'} {step['event']} event") + (
            f" saying {step['data']}" if 'data' in step else f" that has {step['has']}" if 'has' in step else '')
        return f"the {'app' if step.get('source', 'app') == 'app' else 'viewer'}'s stream carries {what}"
    if kind == 'page':
        return 'page.py draws the page'
    return f"{kind} {json.dumps({k: v for k, v in step.items() if k not in ('expect', 'fail')})}"


class Runner:
    def __init__(self, sandbox, data, out, page_tool):
        self.box, self.data, self.out, self.page_tool = sandbox, data, out, page_tool
        self.calibration = None
        self.pictured = None            # the failed feature whose evidence has the run's one page picture

    # -- one feature -------------------------------------------------------------------
    def run(self, feature):
        """One feature from the known state: its result, a failure said in one
        sentence. A sandbox that stops answering is a failure too, never a crash."""
        started = time.monotonic()
        try:
            return self._run(feature, started)
        except (OSError, http.client.HTTPException, ValueError) as error:
            result = {'id': feature['id'], 'name': feature['name'], 'how': feature['how'], 'ok': False,
                      'steps': [], 'seconds': round(time.monotonic() - started, 1)}
            result['sentence'] = (f"{feature['name']}: the sandbox stopped answering ({error!r})" +
                                  (f': {self.box.died()}' if self.box.died() else ''))
            return result

    def _run(self, feature, started):
        trace = []
        result = {'id': feature['id'], 'name': feature['name'], 'how': feature['how'], 'ok': True,
                  'sentence': None, 'steps': trace, 'notes': feature.get('notes', [])}
        status, reset = self.box.control('POST', '/reset', {})
        if status != 200 or not reset.get('reset'):
            return self._fail(result, trace, 'the sandbox could not be put back into its known state first', reset, started)
        result['reset'] = reset                 # how long the known state took, and what it waited for
        marks = {'feature': self._mark()}
        mark = marks['feature']
        for n, step in enumerate(feature['steps'], 1):
            if 'do' in step:
                mark = self._mark()
                if 'name' in step and step['do'] == 'mark':
                    marks[step['name']] = mark
                    trace.append({'n': n, 'did': step.get('says', f"a mark, {step['name']}"), 'ok': True})
                    continue
                ok, saw = self.act(step)
                trace.append({'n': n, 'did': step.get('says') or self._said(step), 'saw': saw, 'ok': ok})
                if not ok:
                    return self._fail(result, trace, step.get('fail') or f"{self._said(step)} did not go through: {saw}",
                                      saw, started)
                continue
            for one in expand(step, self.data.get('lists', {})):
                use = marks.get(one.get('since'), mark)
                ok, saw, after = self.check(one, use)
                entry = {'n': n, 'expected': described(one), 'saw': saw, 'ok': ok}
                if after is not None:
                    entry['after_s'] = after
                trace.append(entry)
                if isinstance(saw, dict) and saw.get('skipped'):    # a check that could not be made here (the page)
                    result['skipped'] = saw['skipped']
                if not ok:
                    if one.get('fail'):
                        sentence = one['fail'].format(saw=saw, light=light_words(one.get('light', '')),
                                                      theme=one.get('theme', ''))
                    else:
                        sentence = f"{described(one)}: not so (saw {json.dumps(saw, default=str)[:300]})"
                    return self._fail(result, trace, sentence, saw, started)
        result['seconds'] = round(time.monotonic() - started, 1)
        return result

    def _mark(self):
        _, mark = self.box.control('GET', '/mark')
        return mark

    def _said(self, step):
        do = step['do']
        if do == 'press':
            return f"press the deck's key {step['key']}" + (f" {step['times']} times" if step.get('times', 1) > 1 else '')
        if do in ('turn', 'push', 'double'):
            return f"{do} the {step['dial']} knob" + (f" by {step['by']}" if do == 'turn' else '')
        if do == 'tap':
            return f"tap {step['name']} on the drawn deck"
        if do == 'api':
            return f"{step['method']} {step['path']}"
        return do

    def _fail(self, result, trace, sentence, saw, started):
        result['ok'] = False
        result['sentence'] = f"{result['name']}: {sentence}"
        result['seconds'] = round(time.monotonic() - started, 1)
        self.evidence(result)
        result['seconds'] = round(time.monotonic() - started, 1)        # the evidence's time too
        return result

    # -- doing --------------------------------------------------------------------------
    def act(self, step):
        do = step['do']
        dials = {'left': 0, 'right': 1}
        if do == 'press':                       # several times: queued together, as a quick finger does
            self.box.control('POST', '/key', {'key': step['key'], 'times': int(step.get('times', 1))})
            return True, f"key {step['key']} pressed" + (f" {step['times']} times" if step.get('times', 1) > 1 else '')
        if do == 'presses':                     # several keys, one after another as fast as fingers go
            for key in step['keys']:
                self.box.control('POST', '/key', {'key': key})
            return True, f"keys {step['keys']} pressed"
        if do == 'turn':
            _, saw = self.box.control('POST', '/dial', {'dial': dials[step['dial']], 'turn': step['by']})
            return True, saw
        if do in ('push', 'double'):
            _, saw = self.box.control('POST', '/dial', {'dial': dials[step['dial']], 'press': True,
                                                        'double': do == 'double'})
            return True, saw
        if do == 'second':
            _, saw = self.box.control('POST', '/second', {'on': step['on']})
            return True, saw
        if do == 'pause':
            time.sleep(float(step['s']))
            return True, f"waited {step['s']} s ({step.get('why', '')})".rstrip(' ()')
        if do in ('tap', 'tap-dial', 'tap-raw'):
            if do == 'tap':
                body = json.dumps({'key': step['name']}).encode()
            elif do == 'tap-dial':
                body = json.dumps({k: step[k] for k in ('dial', 'turn', 'press') if k in step}).encode()
            else:
                body = step['body'].encode()
            status, value = request('POST', f'http://127.0.0.1:{PORTS["viewer"]}/api/press', raw=body, timeout=15,
                                    headers={'Content-Type': 'application/json'})
            want = step.get('status', 200)
            return status == want, f'the viewer answered {status} {value}' + ('' if status == want else f' (expected {want})')
        if do == 'api':
            status, value = request(step['method'], f'http://127.0.0.1:{PORTS["api"]}{step["path"]}',
                                    step.get('body'), timeout=15)
            want = step.get('status', 202 if step['method'] == 'PUT' else 200)
            short = value if not isinstance(value, dict) or len(json.dumps(value)) < 300 else {
                k: value[k] for k in list(value)[:4]}
            return status == want, f'the app answered {status} {short}' + ('' if status == want else f' (expected {want})')
        raise ValueError(f'no such action: {do}')

    # -- checking -----------------------------------------------------------------------
    def check(self, step, mark):
        """(ok, saw, after_s)."""
        kind = step['expect']
        if kind in SANDBOX_KINDS:
            spec = dict(step, kind=kind, mark=mark)
            spec.pop('expect', None)
            status, answer = self.box.control('POST', '/expect', spec, timeout=float(step.get('within_s', 3)) + 60)
            if status != 200:
                dead = self.box.died()
                return False, dead or f'the control door answered {status}: {answer}', None
            ok, saw = answer['ok'], answer['saw']
            if ok and kind == 'state':        # and the API reads the same back
                _, controls = request('GET', f'http://127.0.0.1:{PORTS["api"]}/v1/controls', timeout=10)
                value = controls
                for part in step['path'].split('.'):
                    value = value.get(part) if isinstance(value, dict) else None
                if value != step['equals']:      # the API's word first: it is what the owner's side reads
                    return False, f'{value} (GET /v1/controls; the sandbox held {saw} a moment before)', answer['after_s']
            if ok and kind == 'deck' and 'page' in step:
                _, deck = request('GET', f'http://127.0.0.1:{PORTS["api"]}/v1/deck', timeout=10)
                if deck.get('page') != step['page'] or deck.get('revision') != saw.get('revision'):
                    return False, f"GET /v1/deck says page {deck.get('page')}, revision {deck.get('revision')}", answer['after_s']
            return ok, saw, answer['after_s']
        if kind in ('api', 'viewer'):
            # the app records what it sent four times a second, and the viewer reads
            # it from there: read again until it holds or within_s runs out
            started = time.monotonic()
            deadline = started + float(step.get('within_s', 2))
            while True:
                ok, saw = (self.api_holds if kind == 'api' else self.viewer_holds)(step)
                if ok or time.monotonic() >= deadline:
                    return ok, saw, round(time.monotonic() - started, 3)
                time.sleep(0.1)
        if kind == 'stream':
            return self.stream(step) + (None,)
        if kind == 'page':
            return self.page(step) + (None,)
        raise ValueError(f'no such check: {kind}')

    @staticmethod
    def api_holds(step):
        status, value = request('GET', f'http://127.0.0.1:{PORTS["api"]}{step["path"]}', timeout=10)
        got = dig(value, step.get('field'))
        ok = status == step.get('status', 200) and ('equals' not in step or got == step['equals'])
        if 'all' in step:
            ok &= isinstance(got, list) and bool(got) and all(x == step['all'] for x in got)
        return ok, {'status': status, 'value': got if len(json.dumps(got, default=str)) < 600 else str(got)[:600]}

    @staticmethod
    def viewer_holds(step):
        status, value = request('GET', f'http://127.0.0.1:{PORTS["viewer"]}{step["path"]}', timeout=10)
        text = value if isinstance(value, str) else json.dumps(value, separators=(',', ':'))
        ok = status == step.get('status', 200) and all(part in text for part in step.get('has', ()))
        missing = [part for part in step.get('has', ()) if part not in text]
        return ok, {'status': status, 'missing': missing, 'starts': text[:120]}

    def stream(self, step):
        """Read an SSE stream (the app's frames or the viewer's) until an event
        that satisfies the step comes, or `within_s` runs out."""
        source = step.get('source', 'app')
        port, path = ((PORTS['api'], f"/v1/lighting/frames?every={step.get('every', 5)}") if source == 'app'
                      else (PORTS['viewer'], '/api/stream'))
        deadline = time.monotonic() + float(step.get('within_s', 5))
        seen = []
        lights = None
        conn = http.client.HTTPConnection('127.0.0.1', port, timeout=max(1.0, deadline - time.monotonic()))
        try:
            conn.request('GET', path)
            reply = conn.getresponse()
            if reply.status != 200:
                return False, f'{source} stream answered {reply.status}'
            event = None
            while time.monotonic() < deadline:
                line = reply.readline()
                if not line:
                    break
                line = line.rstrip(b'\n')
                if line.startswith(b'event: '):
                    event = line[7:].decode()
                    if event not in seen:
                        seen.append(event)
                    continue
                if not line.startswith(b'data: '):
                    continue
                data = line[6:]
                if event == 'lights':
                    lights = json.loads(data)
                if event == step.get('event') and 'data' in step and data.decode() == step['data']:
                    return True, f"{event}: {data.decode()[:80]}"
                if event == step.get('event') and 'has' in step and step['has'] in data.decode():
                    return True, f"{event}: {data.decode()[:80]}"
                if event == step.get('event') and 'data' not in step and 'has' not in step and 'light' not in step:
                    return True, f"{event} came ({len(data)} bytes)"
                if event == 'frame' and 'light' in step and lights:
                    import base64
                    raw = base64.b64decode(data.split(b' ', 2)[2])
                    mask_len = (len(lights) + 7) // 8
                    at = mask_len
                    for i, (light, count) in enumerate(lights):
                        if light == step['light']:
                            rgb = raw[at:at + 3 * count]
                            live = raw[i // 8] >> (i % 8) & 1
                            got = [list(rgb[j:j + 3]) for j in range(0, len(rgb), 3)]
                            if live and all(all(abs(a - b) <= 1 for a, b in zip(c, step['color'])) for c in got):
                                return True, f"{step['light']} is {step['color']} on the stream"
                            last = got[:3]
                        at += 3 * count
        except (OSError, http.client.HTTPException) as error:
            seen.append(f'({error!r})')
        finally:
            conn.close()
        return False, f'events seen: {seen}' + (f", {step['light']} last {last}" if 'light' in step and 'last' in locals() else '')

    def page(self, step):
        """(ok, saw): tools/verify/page.py shoot against the sandbox viewer, for its
        verdict on the page. No shoot, and a skip that says why ({'skipped': why}),
        while page.py is not there, while the owner's screen saver shows (nothing is
        drawn beside it, docs/SCREENSAVER.md; page.py would wait up to 15 minutes for it), or
        when page.py could not run at all (its exit 2: no verdict, by its own rule).
        page.py runs in a session of its own, tied to the runner, and is stopped
        with all it started (node, Chromium) when it runs out of time."""
        if self.page_tool is None:
            return True, {'skipped': 'tools/verify/page.py is not in the tree yet: the page is not drawn'}
        if saver_showing():
            return True, {'skipped': 'the screen saver shows: nothing is drawn beside it'}
        out = self.out / 'pages' / step.get('name', 'page')
        out.mkdir(parents=True, exist_ok=True)
        command = [sys.executable, str(self.page_tool), 'shoot', '--url', f'http://127.0.0.1:{PORTS["viewer"]}/case',
                   '--out', str(out)] + (['--views', step['views']] if step.get('views') else []) + (
                   ['--phone'] if step.get('phone') else [])
        limit = float(step.get('within_s', 240))
        shooter = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, start_new_session=True, preexec_fn=tie_to(os.getpid()))
        try:
            said, notes = shooter.communicate(timeout=limit)
        except subprocess.TimeoutExpired:
            stop_group(shooter)
            return False, f'page.py shoot did not finish in {limit:.0f} s (stopped, with all it started)'
        except BaseException:
            stop_group(shooter)
            raise
        try:
            report = json.loads(said.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return False, f'page.py said nothing readable (exit {shooter.returncode}): {notes[-300:]}'
        if shooter.returncode == 2 or report.get('could_not_run'):
            return True, {'skipped': f"page.py could not run, so it gave no verdict: {report.get('error') or notes[-200:]}"}
        ok = shooter.returncode == 0 and report.get('ok') is True
        return ok, {'summary': report.get('summary'), 'problems': report.get('problems'),
                    'views': [{k: view.get(k) for k in ('view', 'ok', 'problems', 'lit', 'picture')}
                              for view in report.get('views', [])]}

    # -- what a failure leaves --------------------------------------------------------------
    def evidence(self, result):
        """What a failure leaves in --out; a disk that is full costs the evidence,
        never the run, its summary or its teardown."""
        try:
            self._evidence(result)
        except OSError as error:
            result['evidence'] = f'not all written: {error.strerror or error}'

    def _evidence(self, result):
        folder = self.out / result['id']
        folder.mkdir(parents=True, exist_ok=True)
        with suppress(OSError, ValueError):
            status, png = self.box.control('GET', '/deck.png')
            if status == 200 and isinstance(png, bytes):
                (folder / 'deck.png').write_bytes(png)
                result['deck_picture'] = str(folder / 'deck.png')
        with suppress(OSError, ValueError):
            _, snapshot = self.box.control('GET', '/snapshot')
            (folder / 'snapshot.json').write_text(json.dumps(snapshot, indent=1, default=str))
            result['snapshot'] = str(folder / 'snapshot.json')
        # One picture of the page a run, of one tab, under a short limit: the first
        # failure's. Every failure taking every tab under page()'s own limit makes a
        # run that breaks most features last an hour or more.
        if self.page_tool is not None and self.pictured is None and saver_showing():
            result['page_picture'] = 'none: the screen saver shows, and nothing is drawn beside it'
        elif self.page_tool is not None and self.pictured is None:
            self.pictured = result['id']
            _, result['page_picture'] = self.page({'name': result['id'], 'views': 'pc', 'within_s': EVIDENCE_PAGE_S})
        elif self.page_tool is not None:
            result['page_picture'] = f"none: a run takes one, and {self.pictured}'s failure has it"
        (folder / 'trace.json').write_text(json.dumps(result, indent=1, default=str))
        lines = [result['sentence'], '', f"How: {result['how']}", '']
        for entry in result['steps']:
            mark = 'ok  ' if entry.get('ok') else 'FAIL'
            if 'did' in entry:
                lines.append(f"{mark} {entry['n']:>2}. did: {entry['did']}")
            else:
                lines.append(f"{mark} {entry['n']:>2}. expected: {entry['expected']}")
            if 'saw' in entry:
                lines.append(f"          saw: {json.dumps(entry['saw'], default=str)[:400]}")
        (folder / 'trace.txt').write_text('\n'.join(lines) + '\n')
        result['trace'] = str(folder / 'trace.txt')


# -- the calibration, read as a check ----------------------------------------------------

APART = 0.5     # ember against either other theme, on every light: measured 0.84 or more
# Beads against firefly, light by light. The two share blues on some fans, so each light
# has a bar of its own, under the least that light measured on a healthy tree in the
# calibrations (fakes.distance; the least is in the comment). With firefly's
# palette taken away (beads' is what every look falls back to) the board read 0.41 and the
# deck's screen 0.34 to 0.35, both far under theirs. The case strip is not judged on this
# pair (None): firefly's palette begins in a deep blue that beads has too, and the strip
# crawls along it, so over a few seconds a healthy strip measured anything from 0.17 to 0.99
# (and the palette's loss 0.13 to 0.58). A light not named has APART.
# The lights of a made-up PC's own map (fakes.OWN_LIGHTS) are calibrated over a window of their
# own (fakes.OWN_WINDOW_S), and their bars come from the app's own looks worked out at every
# moment of an hour at three or four points of the year, not from a few runs: each one's comment gives a
# healthy tree's least and the most it read with the light left in beads' look through both
# windows. Set from two runs as 0.3, the plug's bar failed one healthy run in eight.
BEADS_FIREFLY = {
    'fans': 0.45,           # 0.65
    'fan-1': 0.3,           # 0.47
    'fan-14': 0.2,          # 0.38 (firefly written on the room, 2026-12-14: 0.38 to 0.59 in ten runs; 0.67 before)
    'fan-15': 0.2,          # 0.38 (the same ten runs: 0.38 to 0.51; 0.67 before)
    'fan-16': 0.15,         # 0.32
    'fan-18': 0.25,         # 0.42
    'keyboard': 0.3,        # 0.43 (0.43 to 0.49 in five runs on three trees; it read 0.68 when the bar was first set)
    'deck-lcd': 0.43,       # 0.505, and never more than 0.52: it takes firefly's palette, steadily
    'case-strip': None,     # 0.17 to 0.99: not a light that tells the two apart
    'board': 0.8,           # 0.96
    'own-hub': 0.24,        # 0.34, left in beads 0.13: a made-up hub the app drives itself, the themes' looks on its PC's map
    'plug-fans': 0.22,      # 0.27, left in beads 0.18: fans on the board's plug, the themes' looks on its PC's map
    'mouse': 0.3,           # 0.46 (firefly written on the room: 0.46 to 0.65 in ten runs; under APART before it)
    'mousepad': 0.25,       # 0.43 (the same ten runs: 0.43 to 0.70)
}


def themes_differ(separation, dark=None):
    """Every light looked different in each theme than in the other two when the
    sandbox was calibrated (the three set as the API sets them), and none showed
    nothing at all. A light that does not follow the theme looks the same in two of
    them, which also leaves its theme checks nothing to tell apart; so it is said
    here, plainly, first."""
    alike = [f"{light_words(light)} showed nothing at all in {theme}" for theme, lights in sorted((dark or {}).items())
             for light in lights]
    for light, row in sorted(separation.items()):
        for pair in ('beads-ember', 'ember-firefly'):
            if row.get(pair, 1.0) < APART:
                other = pair.replace('ember', '').strip('-')
                alike.append(f"{light_words(light)} looked alike in ember and {other} ({row[pair]:.2f} apart)")
        bar = BEADS_FIREFLY.get(light, APART)
        if bar is not None and row.get('beads-firefly', 1.0) < bar:
            alike.append(f"{light_words(light)} looked alike in beads and firefly ({row['beads-firefly']:.2f} apart, "
                         f"under the {bar:.2f} a healthy tree keeps)")
    return {'id': 'themes-differ', 'name': 'Every light looks its own way in each theme',
            'how': 'each theme set through the API, every light recorded (the calibration)',
            'ok': not alike, 'steps': [],
            'sentence': None if not alike else 'Every light looks its own way in each theme: ' + '; '.join(alike) +
                        ': it does not follow the theme'}


# -- the end ---------------------------------------------------------------------------

def freeze_before_stop(box):
    """Every fan frozen in Time Warp (its key, then the page's red key) just before
    the stop, so that the stop has to let them go (timewarp.Link.close): every
    feature begins with Time Warp off, so without this the app always stopped with
    nothing to let go. None when they froze, else why not."""
    try:
        status, reset = box.control('POST', '/reset', {})
        if status != 200 or not reset.get('reset'):
            return 'the sandbox could not be put back into its known state'
        for key, want in ((8, {'kind': 'deck', 'page': 'time-warp'}), (0, {'kind': 'door', 'mode': 1, 'double': None})):
            _, mark = box.control('GET', '/mark')
            box.control('POST', '/key', {'key': key})
            status, seen = box.control('POST', '/expect', dict(want, within_s=3, mark=mark), timeout=70)
            if status != 200 or not seen.get('ok'):
                return f"{'the Time Warp page did not open' if key == 8 else 'red did not freeze them'}: {seen}"
        return None
    except (OSError, http.client.HTTPException, ValueError) as error:
        return f'the sandbox stopped answering ({error!r})'


def handed_back(final, froze=None, since=None, parts=None):
    """The app's last act on stopping, as the fakes saw it: [what was not handed back].
    parts: the parts of the PC that was made up, when it is not `first` (None): only
    the devices of those are looked for, and a hub the app drove itself must drive
    itself again.
    since: the fakes' count when the stop began (Sandbox.stop's mark). Only the events
    after it are the stop's own: a device a feature handed back earlier (api-onboard's
    keyboard) is not one the stop handed back. None: the start was not marked, and
    what the stop handed back cannot be told, so it is not taken as done.
    froze: why the fans could not be frozen before the stop (freeze_before_stop),
    None when they were; then a fan the app did not let go is said."""
    if not final:
        return ['the sandbox app wrote no final record (it did not stop cleanly)']
    wrong = []
    if final.get('code') != 0:
        wrong.append(f"the app's main ended with {final.get('code')}")
    if since is None:
        wrong.append('the moment the stop began was not marked (the control door did not answer), so what the stop '
                     'handed back cannot be told from what the features did before it')
    else:
        events = [(source, what) for seq, source, what in final['events'] if seq > since]
        for part, source, what in (('galleon-100-sd', 'keyboard', 'handed back to its own lighting'),
                                   ('st100-rgb', 'headset-stand', 'handed back to its own lighting'),
                                   ('mm700-rgb', 'mousepad', 'handed back to its own lighting'),
                                   ('nightsword-rgb', 'mouse', 'handed back to its own lighting'),
                                   ('galleon-100-sd-deck', 'deck', 'reset to its logo'), ('icue-link-hub', 'own-hub', 'handed back'),
                                   ('lt100-starter-kit', 'light-towers', 'handed back to their own lighting')):
            if part == 'lt100-starter-kit' and final.get('towers') is None:
                continue                # a tree from before the towers' driver: the fakes stood no towers for it
            if (part != 'icue-link-hub' if parts is None else part in parts) and (source, what) not in events:
                wrong.append(f'{source} not {what}')
    if parts is not None and 'icue-link-hub' in parts and (final.get('own') or {}).get('mode') != 'its own':
        wrong.append("the PC's own hub was left taken: it does not drive itself again")
    if parts is not None and 'it8297-fans' in parts and since is not None and \
            ('board-chip', "the plug's own engine on again") not in [(source, what) for seq, source, what in final['events'] if seq > since]:
        wrong.append("the fans on the board's plug were not handed back to the chip's own engine")
    for name, held in (final.get('integrated') or {}).items():
        if held:
            wrong.append(f'the hub of the {name} was left taken: the app still drives it')
    if any(setting[0] for setting in (final.get('door') or {}).values()):
        wrong.append('a fan was left in Time Warp')
    elif froze:
        wrong.append(f'the fans could not be frozen before the stop, so their let-go was not tried ({froze})')
    modes = set((final.get('board_mode') or {}).values())
    if modes != {"the chip's own cycle"} and (parts is None or 'x570-aorus-xtreme' in parts or 'it8297-strip' in parts):
        wrong.append(f"the board's lights left as {sorted(map(str, modes))}")
    return wrong


def pad_reports(final):
    """[what was wrong] with what the mousepad's made-up node was written all run long, on
    a tree that lights the pad itself (fakes.MadeUpPad): every report must be one of the
    pad's five (taken, its lights opened, a frame, the keep-alive, the hand-back), and
    nothing may be written to its first interface, the one that is not for lighting. The
    fake counts what it took all run long."""
    counted = final.get('pad')
    if not counted:
        return ["the fakes did not count the mouse pad's reports"]
    if not counted.get('taken') or not counted.get('frames'):
        return [f"the mouse pad was taken {counted.get('taken', 0)} times and sent {counted.get('frames', 0)} frames"]
    if counted.get('strange'):
        return [f"{counted['strange']} were not, the first: {str(counted.get('first'))[:160]}"]
    return []


def towers_reports(final):
    """[what was wrong] with what the light towers' made-up node was written all run long, on
    a tree with their driver (fakes.MadeUpTowers): every report must be one of theirs (taken,
    a colour report, shown, handed back), and the towers must have been taken and shown
    frames with a light that is not dark. The fake counts what it took all run long."""
    counted = final.get('towers')
    if not counted.get('taken') or not counted.get('lit'):
        return [f"the light towers were taken {counted.get('taken', 0)} times and shown {counted.get('frames', 0)} frames, "
                f"{counted.get('lit', 0)} of them with a light that was not dark"]
    if counted.get('strange'):
        return [f"{counted['strange']} were not, the first: {str(counted.get('first'))[:160]}"]
    return []


def mouse_reports(final):
    """[what was wrong] with what the mouse's made-up nodes were written all run long, on a
    tree that lights the mouse itself (fakes.MadeUpMouse): every report must be one of the
    mouse's three (taken, a frame of its four lights by their own numbers, the hand-back),
    and nothing may be written to its first interface, the one the PC takes the mouse's
    movement and buttons from. The fake counts what it took all run long."""
    counted = final.get('mouse')
    if not counted:
        return ["the fakes did not count the mouse's reports"]
    if not counted.get('taken') or not counted.get('frames'):
        return [f"the mouse was taken {counted.get('taken', 0)} times and sent {counted.get('frames', 0)} frames"]
    if counted.get('strange'):
        return [f"{counted['strange']} were not, the first: {str(counted.get('first'))[:160]}"]
    return []


KEYBOARD_FRAME = 440    # the keyboard takes its whole 440 bytes, nothing shorter (seen by eye on a real one)


def whole_frames(final):
    """[what was wrong] with the colour frames the keyboard was sent all run long, as
    the fake keyboard took them off its packets (fakes.KeyboardFrames): each one must
    be a colour frame as the keyboard takes one, and its whole 440 bytes. With 438,
    the 146 slots and no more, the right end of the top bar stays on its stored
    lighting (seen by eye on a real one). The colours are the same either way, so no
    check of a feature tells: a planted 438-byte frame passes every one of them, and
    so do frames with 13 00 where a colour frame has 12 00. The fake counts a frame by
    its size, as 'cut short', or, when the bytes after its length are not a colour
    frame's, by what they were."""
    sizes = final.get('keyboard_frames')
    if sizes is None:
        return ["the fakes did not count the keyboard's frames"]
    total = sum(sizes.values())
    if not total:
        return ['the keyboard was sent no colour frame at all']
    wrong = sorted((size, count) for size, count in sizes.items() if size != str(KEYBOARD_FRAME))
    if not wrong:
        return []
    kinds = ', '.join(f'{count} of {size} bytes' if size.isdigit() else f'{count} {size}' for size, count in wrong)
    return [f'{sum(count for _, count in wrong)} of {total} were not ({kinds})']


def shelf(tree):
    """The names on the tree's shelf of parts (ledlab/parts.py's SHELF), read from its text
    and never loaded; none for a tree from before the shelf."""
    with suppress(OSError, SyntaxError, ValueError, TypeError):
        for node in ast.parse((tree / app_files.path(tree, 'ledlab/parts.py')).read_text(encoding='utf-8')).body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict) and \
                    any(getattr(target, 'id', None) == 'SHELF' for target in node.targets):
                return tuple(key.value for key in node.value.keys if isinstance(key, ast.Constant))
    return ()


def dig(value, field):
    """The part of an answer a field names ('own.map.devices.0.name': a name of an object, a
    place in a list, one after another); the whole answer for no field; None where nothing
    is there."""
    for part in field.split('.') if field else ():
        try:
            value = value[int(part)] if isinstance(value, list) else (value.get(part) if isinstance(value, dict) else None)
        except (IndexError, ValueError):            # a list too short, or a name where a list is: nothing is there
            value = None
    return value


def answers(path, field):
    """Whether what a GET of `path` at the sandbox app's API answers has a place for `field`.
    True where the name is there, whatever stands at it (nothing, too). False only where the
    answer is whole (200) and the thing the field would be in is there and has no such name:
    a tree from before the field. None for anything else, which is no word either way: it
    could not be asked, it answered an error, the thing the field would be in is not there.
    A feature is skipped on False alone, so a tree that has the field and fails to answer
    is judged, not skipped."""
    with suppress(OSError, ValueError, KeyError, TypeError, AttributeError, http.client.HTTPException):
        status, value = request('GET', f'http://127.0.0.1:{PORTS["api"]}{path}', timeout=10)
        if status != 200:
            return None
        *before, last = field.split('.')
        inside = dig(value, '.'.join(before))
        if isinstance(inside, dict):
            return last in inside
        if isinstance(inside, list) and last.isdigit():
            return int(last) < len(inside)
    return None


def served_paths():
    """The paths the sandbox app's API serves, as its /openapi.json names them; None when it
    could not be asked."""
    with suppress(OSError, ValueError, KeyError, TypeError, AttributeError, http.client.HTTPException):
        return set(request('GET', f'http://127.0.0.1:{PORTS["api"]}/openapi.json', timeout=10)[1]['paths'])
    return None


def not_run(feature, why):
    """A feature that was not run, and why: it counts for nothing either way."""
    return {'id': feature['id'], 'name': feature['name'], 'how': feature['how'], 'ok': True, 'sentence': None,
            'steps': [], 'seconds': 0.0, 'skipped': why}


def stamp_module(judge):
    path = judge / 'stamp.py'
    if not path.exists():
        return None
    sys.path.insert(0, str(judge))
    try:
        import stamp
        return stamp
    except Exception:
        return None
    finally:
        sys.path.remove(str(judge))


def git_tree(root):
    with suppress(OSError, subprocess.SubprocessError):
        top = subprocess.run(['git', '-C', str(root), 'rev-parse', '--show-toplevel'], capture_output=True, text=True,
                             timeout=10)
        return top.returncode == 0 and Path(top.stdout.strip()).resolve() == root.resolve()
    return False




def unstamped(features, chosen_map, tree, map_path):
    """Why a run is not stamped for the map it ran, or None for a run of the whole
    of the tree's own map (its tools/verify/features.toml): a stamp says that every
    feature of the tree passed, so part of the map, or another map, earns none."""
    if features or chosen_map is not None:
        return 'not stamped: only part of the map ran'
    own = tree / 'tools/verify/features.toml'
    if not own.is_file() or own.read_bytes() != Path(map_path).read_bytes():
        return f"not stamped: the map that ran ({map_path}) is not the tree's own tools/verify/features.toml"
    return None


def say(text, stream=None):
    """A line for the person running it; a terminal that has gone (a hang-up, a
    closed pipe) costs the line, never the cleanup after it. Once one is gone the
    rest goes to /dev/null, so the run still ends with its own exit code."""
    stream = stream or sys.stdout
    try:
        print(text, file=stream, flush=True)
    except (OSError, ValueError):
        with suppress(OSError, ValueError):
            os.dup2(os.open(os.devnull, os.O_WRONLY), stream.fileno())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--tree', type=Path, default=CHECKOUT, help='the app to run (default: this checkout)')
    parser.add_argument('--features', help='only these feature ids, comma separated (such a run is not stamped)')
    parser.add_argument('--out', type=Path, help='where a failure leaves its trace (default: a folder under the temp folder)')
    parser.add_argument('--json', action='store_true', help='one JSON report on stdout instead of the summary')
    parser.add_argument('--list', action='store_true', help='list the features and stop')
    parser.add_argument('--map', type=Path, help="another feature map (such a run is not stamped); features.toml beside this file when not given")
    parser.add_argument('--guard', choices=('mine', 'sandbox'), default='mine',
                        help="fakes.py's own guard, always; sandbox: the suite's guard (tools/verify/sandbox beside this file) on top of it")
    parser.add_argument('--icons-cache', type=Path, help='a folder of the deck\'s drawn icon loops, kept between runs')
    parser.add_argument('--keep', action='store_true', help='leave the sandbox folder for a look')
    args = parser.parse_args(argv)
    tree = args.tree.resolve()
    map_path = (args.map or HERE / 'features.toml').resolve()
    data, features = load_map(map_path)
    if args.list:
        for feature in features:
            print(f"{feature['id']:24s} {feature['name']}")
        return 0
    if args.features:
        wanted = [f.strip() for f in args.features.split(',') if f.strip()]
        unknown = [f for f in wanted if f not in {x['id'] for x in features}]
        if unknown:
            parser.error(f'no such feature: {", ".join(unknown)}')
        features = [f for f in features if f['id'] in wanted]
    if args.guard == 'sandbox':
        try:                                # its contract read before anything starts: it arms the guard, or nothing runs
            suite_contract(HERE, HERE, tree)
        except Exception as error:
            say(f"e2e: --guard sandbox: the suite's guard in {HERE / 'sandbox'} cannot be armed ({error!r}); nothing started",
                sys.stderr)
            return 1
    handlers = {name: signal.getsignal(getattr(signal, name)) for name in ('SIGINT', 'SIGTERM', 'SIGHUP')}
    stop_on_signals()
    try:
        holder = hold_the_ports()       # one run at a time, from before the ports are looked at to after the stamp
        if holder is None:
            say('e2e: another e2e run holds ports 27650-27659; nothing started', sys.stderr)
            return 1
        try:
            return run(args, tree, map_path, data, features)
        finally:
            holder.close()
    finally:
        for name, handler in handlers.items():
            signal.signal(getattr(signal, name), handler)


def one_pc(args, tree, root, out, data, features, pc, log, page_tool, notes, results, problems, more=False):
    """One made-up PC, from its sandbox's start to its stop: its features run, with the run's
    own three checks before and after them, added to `results`, and what went wrong
    beside them to `problems`. Gives its calibration back. `pc`: which PC (PCS). `more`:
    another PC follows, so Ctrl-C and the signals end the run again once this one is stopped."""
    first = pc == 'first'
    named = '' if first else f'-{pc}'       # the run's own checks of another PC are named with it
    began = time.monotonic()
    box = Sandbox(tree, HERE, args.guard, args.icons_cache.resolve() if args.icons_cache else None, args.keep, log, pc)
    calibration = None
    froze = 'the run did not get that far' if first else None
    parts = None
    try:
        box.prepare(root)
        log(f'e2e: the app from {tree}, sandbox {box.dir}' + ('' if first else f', the made-up PC {pc}'))
        box.start()
        ok, why = box.boot()
        if not ok:
            problems.append(f'the sandbox did not come up: {why}')
        else:
            under = f'the sandbox app runs under {box.guards[0]}; the viewer under {box.guards[1]}'
            if under not in notes:          # said once, however many PCs were made up
                notes.append(under)
            log(f'e2e: ready after {time.monotonic() - began:.0f} s; calibrating the three themes')
            try:
                status, calibration = box.control('POST', '/calibrate', {'window_s': data.get('calibrate_s', 2.0)}, timeout=120)
            except (OSError, http.client.HTTPException) as error:
                status, calibration = None, f'the sandbox stopped answering ({error!r})'
            if status != 200:
                problems.append(f'calibration failed: {calibration}')
            else:
                results.append(dict(themes_differ(calibration['separation'], calibration.get('dark')), id='themes-differ' + named))
                log(f"  {'ok  ' if results[-1]['ok'] else 'FAIL'}  {results[-1]['id']:24s}        "
                    f"{results[-1]['sentence'] or results[-1]['name']}")
                served = None               # the paths the tree's API serves, asked once, for a feature that needs one
                runner = Runner(box, data, out, page_tool)
                for feature in features:
                    if feature.get('needs'):
                        served = served_paths() if served is None else served
                        if served is not None and feature['needs'] not in served:
                            results.append(not_run(feature, f"this tree's API has no {feature['needs']}"))
                            log(f"  skip  {feature['id']:24s}   0.0 s  {feature['name']}  [{results[-1]['skipped']}]")
                            continue
                        if feature.get('needs_field') and answers(feature['needs'], feature['needs_field']) is False:
                            results.append(not_run(feature, f"this tree's {feature['needs']} has no {feature['needs_field']}"))
                            log(f"  skip  {feature['id']:24s}   0.0 s  {feature['name']}  [{results[-1]['skipped']}]")
                            continue
                    result = runner.run(feature)
                    results.append(result)
                    mark = 'FAIL' if not result['ok'] else 'skip' if result.get('skipped') else 'ok  '
                    log(f"  {mark}  {result['id']:24s} {result['seconds']:5.1f} s  "
                        f"{result['sentence'] or result['name']}" + (f"  [{result['skipped']}]" if result.get('skipped') else ''))
                    if not result['ok'] and box.died():
                        problems.append(box.died())
                        break
            # every fan frozen before the stop, where the PC has the deck that freezes them: `first`
            froze = (box.died() or freeze_before_stop(box)) if first else None
    except (KeyboardInterrupt, SystemExit):     # Ctrl-C, SIGTERM, SIGHUP: said, and the cleanup below runs whole
        problems.append('the run was stopped from outside (Ctrl-C or a signal) before it ended')
        raise
    finally:
        # Nothing cuts the teardown short: it is bounded (stop's waits, ss's limit), and
        # a second Ctrl-C or a SIGTERM in it would leave the sandbox's folder.
        handlers = {name: signal.signal(getattr(signal, name), signal.SIG_IGN) for name in ('SIGINT', 'SIGTERM', 'SIGHUP')}
        say('e2e: stopping the sandbox (a few seconds; Ctrl-C waits for it)', sys.stderr)
        problems += box.stop()
        if box.final is not None and not first:
            parts = list(box.final.get('parts') or PCS[pc])
        elif not first:
            parts = list(PCS[pc])
        if box.final is not None or box.app is not None:
            back = handed_back(box.final, froze, box.stop_mark, parts)
            how = ('freeze every fan in Time Warp, then stop the app as its service is stopped (SIGTERM); '
                   'only what came after the stop began counts') if first else \
                  'stop the app as its service is stopped (SIGTERM); only what came after the stop began counts'
            results.append({'id': 'hand-back' + named, 'name': 'When the app stops, every device is handed back',
                            'how': how, 'ok': not back,
                            'sentence': None if not back else 'When the app stops: ' + '; '.join(back), 'steps': []})
            log(f"  {'ok  ' if not back else 'FAIL'}  {results[-1]['id']:24s}        "
                f"{results[-1]['sentence'] or results[-1]['name']}")
        if box.final is not None and (first or 'galleon-100-sd' in parts):    # without it the hand-back has failed already, saying why
            short = whole_frames(box.final)
            title = f'Every frame the keyboard is sent is a colour frame of its whole {KEYBOARD_FRAME} bytes'
            results.append({'id': 'keyboard-frames' + named, 'name': title,
                            'how': 'every frame of the run, as the fake keyboard took it off its packets: '
                                   'the bytes that say it is colours, and its size',
                            'ok': not short, 'sentence': None if not short else f'{title}: ' + '; '.join(short),
                            'steps': []})
            log(f"  {'ok  ' if not short else 'FAIL'}  {results[-1]['id']:24s}        "
                f"{results[-1]['sentence'] or results[-1]['name']}")
        if box.final is not None and (first or 'mm700-rgb' in parts):
            odd = pad_reports(box.final)
            title = 'Every report the mouse pad is written is one of its five, on its lighting interface'
            results.append({'id': 'mousepad-reports' + named, 'name': title,
                            'how': "every report of the run, as the made-up pad's two nodes took them",
                            'ok': not odd, 'sentence': None if not odd else f'{title}: ' + '; '.join(odd), 'steps': []})
            log(f"  {'ok  ' if not odd else 'FAIL'}  {results[-1]['id']:24s}        "
                f"{results[-1]['sentence'] or results[-1]['name']}")
        if box.final is not None and (first or 'nightsword-rgb' in parts):
            odd = mouse_reports(box.final)
            title = 'Every report the mouse is written is one of its three, on its lighting interface'
            results.append({'id': 'mouse-reports' + named, 'name': title,
                            'how': "every report of the run, as the made-up mouse's two nodes took them",
                            'ok': not odd, 'sentence': None if not odd else f'{title}: ' + '; '.join(odd), 'steps': []})
            log(f"  {'ok  ' if not odd else 'FAIL'}  {results[-1]['id']:24s}        "
                f"{results[-1]['sentence'] or results[-1]['name']}")
        if box.final is not None and box.final.get('towers') is not None:     # a tree with the towers' driver
            odd = towers_reports(box.final)
            title = 'Every report the light towers are written is one of theirs, and they were lit'
            results.append({'id': 'towers-reports' + named, 'name': title,
                            'how': "every report of the run, as the made-up towers' node took them",
                            'ok': not odd, 'sentence': None if not odd else f'{title}: ' + '; '.join(odd), 'steps': []})
            log(f"  {'ok  ' if not odd else 'FAIL'}  {results[-1]['id']:24s}        "
                f"{results[-1]['sentence'] or results[-1]['name']}")
        left = box.leftovers()
        if left:
            problems.append('left behind: ' + '; '.join(left))
        for name, who in (('guard.log', "fakes.py's guard"), ('suite-guard.log', "the suite's guard")):
            with suppress(OSError, TypeError):  # a stop is a failure even when something in the app caught it
                stops = (box.dir / name).read_text(errors='replace').splitlines()
                if stops:
                    first_stop = stops[0]
                    with suppress(ValueError, KeyError, TypeError, IndexError):
                        first_stop = json.loads(first_stop)['what'] if name == 'guard.log' else first_stop.split('\t')[1]
                    problems.append(f'{who} stopped {len(stops)} attempt(s) to reach the real PC, the first: {first_stop[:240]}')
        box.keep_icons()
        if problems or any(not r['ok'] for r in results):
            full = out_of_room(box.dir) if box.dir is not None else None
            if full:
                problems.insert(0, f'the temp folder ran out of room during the run, so its results say little: {full}')
            with suppress(OSError):
                for name in ('app.log', 'viewer.log', 'guard.log'):
                    if box.dir is not None and (box.dir / name).exists():
                        shutil.copyfile(box.dir / name, out / (name if first else f'{pc}-{name}'))
        box.remove()
        if more and sys.exc_info()[0] is None:  # the run goes on to the next PC: Ctrl-C and the signals end it again
            for name, handler in handlers.items():
                signal.signal(getattr(signal, name), handler)
    return calibration


def run(args, tree, map_path, data, features):
    """The run itself, with the ports held (main)."""
    log = (lambda text: None) if args.json else say
    part = unstamped(args.features, args.map, tree, map_path)
    cleared = clear_stale([tempfile.gettempdir()] + (['/dev/shm'] if os.path.isdir('/dev/shm') else []))
    root, why = sandbox_root()
    if root is None:
        say(f'e2e: no room for a run ({why}); nothing started', sys.stderr)
        return 1
    out = (args.out or Path(tempfile.mkdtemp(prefix='rgb-e2e-out-', dir=root))).resolve()
    out.mkdir(parents=True, exist_ok=True)
    short = room_short(out, REPORT_ROOM)
    if short:
        say(f'e2e: {short}; nothing started', sys.stderr)
        return 1
    notes = [] if root == tempfile.gettempdir() else [f'the sandbox went to {root}: the temp folder had no room']
    if cleared:
        notes.append(f'removed {len(cleared)} sandbox folder(s) left by runs that were killed outright: {", ".join(cleared)}')
    stamp, view = stamp_module(HERE), None
    if part:
        notes.append(part)
    elif stamp is None:
        notes.append('not stamped: tools/verify/stamp.py is not here')
    elif not git_tree(tree):
        notes.append(f'not stamped: {tree} is not a git working tree')
    else:
        view = stamp.begin(tree)
    notes.append("guard: fakes.py's own" + (f", with the suite's on top ({suite_guard(HERE)})" if args.guard == 'sandbox' else ''))
    page_tool = next((p for p in (HERE / 'page.py', tree / 'tools/verify/page.py') if p.exists()), None)
    if page_tool is None:
        notes.append('the page is not drawn: tools/verify/page.py is not in the tree yet')
    taken = ports_taken()
    if taken:
        say(f'e2e: ports {taken} are taken, and not by an e2e run (none holds its lock); nothing started', sys.stderr)
        return 1
    started = time.monotonic()
    results, problems, calibration, others = [], [], None, {}
    have, todo, left_out = shelf(tree), [], []
    for pc, needs in PCS.items():           # `first`, then each other one a feature names, in a sandbox of its own
        mine = [feature for feature in features if feature.get('pc', 'first') == pc]
        for feature in [feature for feature in mine if 'part' in feature and feature['part'] not in have]:
            left_out.append(not_run(feature, f"this tree's shelf has no part named {feature['part']}"))
            mine.remove(feature)
        lacking = [name for name in needs if name not in have]
        if lacking:                         # a tree from before the part: its PC cannot be made up, and that is said
            left_out += [not_run(feature, f"this tree's shelf has no part named {lacking[0]}") for feature in mine]
        elif mine or (pc == 'first' and not features):
            todo.append((pc, mine))
    for at, (pc, mine) in enumerate(todo):
        told = one_pc(args, tree, root, out, data, mine, pc, log, page_tool, notes, results, problems,
                      more=at + 1 < len(todo))
        calibration = told if pc == 'first' else calibration
        others.update({} if pc == 'first' else {pc: told})
        if problems:                        # a sandbox that did not come up, or left something: the next would only fail on it
            break
    for result in left_out:
        results.append(result)
        log(f"  skip  {result['id']:24s}   0.0 s  {result['name']}  [{result['skipped']}]")
    passed = [r for r in results if r['ok'] and not r.get('skipped')]
    skipped = [r for r in results if r['ok'] and r.get('skipped')]
    ok = not problems and all(r['ok'] for r in results) and bool(results)
    seconds = round(time.monotonic() - started)
    aside = f", {len(skipped)} skipped ({', '.join(r['id'] for r in skipped)})" if skipped else ''
    summary = (f'{len(passed)} features passed{aside}' if ok else
               f'{len(passed)} of {len(results) - len(skipped)} features passed{aside}' +
               (f'; {problems[0]}' if problems else ''))
    report = {'ok': ok, 'summary': summary, 'seconds': seconds, 'tree': str(tree), 'out': str(out),
              'features': results, 'problems': problems, 'notes': notes + list(data.get('out_of_reach', [])),
              'calibration': calibration, 'calibrations': others}
    if view is not None:
        try:
            report['stamp'] = str(stamp.record(tree, 'e2e', ok, summary, view=view))
        except Exception as error:
            report['notes'].append(f'not stamped: {error!r}')
    try:
        (out / 'report.json').write_text(json.dumps(report, indent=1, default=str))
    except OSError as error:
        report['notes'].append(f'report.json not written: {error.strerror or error}')
    if args.json:
        say(json.dumps(report, default=str))
    else:
        say(f"e2e: {'passed' if ok else 'FAILED'}: {summary} ({seconds} s); report {out / 'report.json'}")
        for problem in problems:
            say(f'  problem: {problem}')
        for result in results:
            if not result['ok']:
                say(f"  failed: {result['sentence']}" + (f"\n          trace: {result.get('trace')}" if result.get('trace') else ''))
        for note in report['notes']:
            say(f'  note: {note}')
    return 0 if ok else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:           # the cleanup has run (main): no traceback for a Ctrl-C
        say('e2e: stopped by Ctrl-C; the sandbox has been stopped', sys.stderr)
        sys.exit(130)
