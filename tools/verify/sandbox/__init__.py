"""The sandbox every test process runs in: a test may compute, draw off-screen on
the display card and talk to servers it starts itself; it may not touch the real PC.

tools/verify/check.py starts each test file through it, and

    python3 tools/verify/sandbox/run.py tests/test_x.py [tests/test_y.mjs ...]
    python3 tools/verify/sandbox/run.py -- COMMAND ...

runs files (or any command) the same way by hand. A test process gets:

1. A PC of its own (private.py, on Linux): a network with only its own loopback
   in it, a /dev with no device of the PC in it (the display card's render node
   aside, and the run's own folders where they lie under /dev/shm), the
   owner's folders (/run, ~/.local/state, ~/.config, ~/.ssh, ~/.gnupg,
   ~/.cache/rgb) covered by empty read-only ones, and the owner's home, the
   checkout and this folder (HERE: the guards, unit.py, report.mjs) read-only,
   wherever they lie, with any disk mounted inside them. This holds for
   everything the test runs: Python, node, a library's C code, a shell script.
2. The guards, which stop the attempt at once with a plain message naming what
   was tried: python/sitecustomize.py for every Python (an audit hook) and
   guard.mjs for every node (NODE_OPTIONS). Both stop starting a program in
   PROGRAMS, connecting to a live service's port (LIVE_PORTS), to an address off
   this machine or to a socket outside the test's own folders, and signalling a
   process the test did not start. Python's also stops opening a device node,
   looking up a name off this machine, opening a file in the owner's home folder
   (the checkout and this folder aside), and opening one in the checkout, in
   this folder or in /sys and /proc to write it. This folder is read wherever it
   lies, in the owner's home too: every test file is run through it. Each stop
   is also written to the test's log, so a test that catches the error still
   fails in check.py.
3. Folders of its own: HOME, XDG_STATE_HOME, XDG_RUNTIME_DIR, XDG_CACHE_HOME,
   XDG_CONFIG_HOME, XDG_DATA_HOME and TMPDIR are fresh empty folders for each
   test process, made before it starts and removed after it, each short enough
   for a socket a test makes in it (FOLDER_MOST). Every program in PROGRAMS is,
   first on PATH, a stand-in that says no.

The environment is built from scratch (KEEP is all that is taken from outside),
so no test leans on the desktop session's variables either.

What holds where. Of the files, the guards watch Python's open() alone. In a PC
of its own (check.py says "a PC of its own") every program is kept off the real
PC's files by the PC itself: the owner's home, the checkout and this folder
cannot be written (no file made, changed, renamed or removed, by any program,
in them or in a filesystem mounted inside them),
the six folders above are seen empty, and the rest of the home can still be
read by any program but Python's open(), which the guard stops. What a test
writes goes into its own folders and the run's caches, which lie outside the
home and the checkout (made_in(), own_caches()): each test's HOME and XDG
folders are its own, and the compiled Python and the shaders go to the run's
caches (PYTHONPYCACHEPREFIX, MESA_SHADER_CACHE_DIR), not ~/.cache. So nothing in
the home is left writable: a whole run with the home laid under an overlay that
kept every write found not one file written there, and the read-only home failed
no test. Where this
machine allows less ("a network of its own", "the guards alone"), the guards
are all there is: node, a shell, any program a test starts and Python by
another way than open() (os.mkdir, os.rename, os.remove, os.listdir) can read
and write the owner's home and the checkout.

What is left open, on purpose: reading /sys and /proc (the display card's tests
find their card there), the display card's render node (the screen saver's
scene tests compile and draw their shaders on it, each taking the card's turn
lock in /tmp as the off-screen tools do), the screen saver's lock, read-only,
so those tests skip while it shows instead of drawing beside it, and writing
where this user may write outside the home, the checkout and this folder: /tmp
(where that turn lock lives, and other sessions' files with it) and /var/tmp.
A test writes in its own folders all the same; in a PC of its own /dev/shm is a
fresh one, empty but for the run's own folders.

A PC's own tests (what is true of one PC is tested on that PC and never kept in the
repository: AGENTS.md, "What goes in the repository, and what stays on the PC") lie in `tests` in the PC's own folder (own_tests()),
which a test never sees: hidden() covers it. A run that is given them makes them a
checkout of their own in its folder (Run.mirror_of): a copy of them as its tests/, and a
link to everything else of the checkout. They run there as the checkout's tests do, in the
same PC of its own, and that copy is read-only to them as the checkout is."""
import json
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time

from .private import Refused, kept_under_dev      # private.py also runs on its own, with python -I

HERE = Path(__file__).resolve().parent
SITE = HERE / 'python'                  # first on PYTHONPATH: its sitecustomize.py is the Python guard
GUARD_JS = HERE / 'guard.mjs'           # node's guard, loaded by every node through NODE_OPTIONS
PRIVATE = HERE / 'private.py'           # the PC of its own
PRIVATE_FAILED = 125                    # private.py's exit code when it could not make it: nothing ran

# The live services (AGENTS.md, the hub service; docs/API.md), and the beat line, where a
# player listens for its leader (docs/MULTI_MACHINE.md)
LIVE_PORTS = {
    27600: 'the live app (rgb-app)',
    27602: 'the live 3D view (rgb-viewer)',
    27003: "the hub service's REST",
    6743: "the hub service's light socket",
    27004: "the hub service's Time Warp door",
    27610: 'the beat line (the door between the PCs)',
}

_DESKTOP = 'it reaches the desktop'
_SYSTEM = 'it reaches the system or its services'
_DEVICES = "it reaches the PC's devices"
# Programs a test never starts, and what each would reach. A test fakes them
# (control.Switch takes its own `run`, as the screen saver's tests do).
PROGRAMS = {
    **dict.fromkeys(('ptyxis', 'gnome-terminal', 'kgx', 'xterm', 'konsole', 'x-terminal-emulator',
                     'xdg-open', 'gio', 'gtk-launch', 'notify-send', 'wl-copy', 'wl-paste', 'xdotool',
                     'ydotool', 'wtype', 'gsettings', 'dconf', 'chromium', 'chromium-browser', 'google-chrome',
                     'google-chrome-stable', 'firefox', 'claude'), _DESKTOP),
    **dict.fromkeys(('systemd-run', 'systemctl', 'loginctl', 'busctl', 'gdbus', 'dbus-send', 'journalctl',
                     'udevadm', 'sudo', 'pkexec', 'su', 'doas', 'runuser', 'nsenter', 'shutdown', 'reboot',
                     'poweroff', 'halt', 'modprobe', 'insmod', 'rmmod', 'kill', 'pkill', 'killall',
                     'docker', 'podman', 'sensors', 'powerprofilesctl', 'cpupower', 'brightnessctl',
                     'pactl', 'wpctl', 'pw-cli', 'playerctl', 'nmcli', 'rocm-smi', 'amd-smi'), _SYSTEM),
    **dict.fromkeys(('ddcutil', 'i2cset', 'i2cget', 'i2cdetect', 'i2cdump', 'i2ctransfer', 'OpenLinkHub',
                     'openrgb', 'lsusb', 'usbreset', 'evtest', 'setpci', 'hidapitester'), _DEVICES),
    'rgb_numpad.py': "it is the number pad's typist, which types into the owner's desktop",
    'rgb-numpad': "it is the number pad's typist, which types into the owner's desktop",
}

# taken from outside into a test's environment; everything else is made here
KEEP = ('PATH', 'LANG', 'LANGUAGE', 'TZ', 'USER', 'LOGNAME', 'SHELL', 'PROPS_SEED', 'PROPS_RUNS')
KEEP_PREFIXES = ('LC_',)
FOLDERS = ('home', 'state', 'runtime', 'cache', 'config', 'data', 'tmp')
ROOM_MB = 32                            # what a run needs in the temporary folder, about (its caches, its tests' folders)
ELSEWHERE = '/tmp'                      # where a run is made when the place it was given will not do (made_in)
# A socket's path has 107 bytes at most, and a test makes its sockets in its own folders:
# in XDG_RUNTIME_DIR, or in a folder tempfile makes for it in TMPDIR. A test's folder is
# kept to FOLDER_MOST bytes, which leaves a socket's name 30 of them in such a folder. With
# a TMPDIR some 100 bytes long, tests fail with "AF_UNIX path too long".
FOLDER_MOST = 60
NAME_LEAST = 8                          # bytes of a test's name its folder keeps at the least

# How a test file can fail but for its tests, said alike by check.py and run.py
NO_TESTS = ('no test ran in it: nothing in it is a test (a test_ method of a unittest.TestCase; in node, '
            'a test(), or the file itself run as a script when it has no test() and no describe())')
LEFT_RUNNING = 'it left processes running when it ended: they were stopped (a test stops what it starts)'
# What a PC's own test file is called: any name of the checkout's tests/ is refused for it
# (Run.mirror_of), and this ending keeps one from ever meeting a name the checkout takes later.
OWN_ENDING = '_here'


def own_tests(env=None):
    """The folder a PC's own tests are kept in: `tests` in the folder that holds everything
    that is the PC's own and never in git, by the rule of ledlab/state.state_dir() (on Linux
    $XDG_STATE_HOME/rgb, or ~/.local/state/rgb where that is not set; on Windows
    %LOCALAPPDATA%\\rgb-hardware), written out here so that the checks load nothing of the code
    they judge (tests/test_sandbox.py holds the two alike)."""
    env = os.environ if env is None else env
    home = Path(env['HOME']) if env.get('HOME') else Path.home()
    if os.name == 'nt':
        return Path(env.get('LOCALAPPDATA') or home) / 'rgb-hardware' / 'tests'
    return Path(env.get('XDG_STATE_HOME') or home / '.local' / 'state') / 'rgb' / 'tests'


def real_places(env=None):
    """The owner's own folders, as the environment outside the sandbox names them."""
    env = os.environ if env is None else env
    home = Path(env.get('HOME') or os.path.expanduser('~'))
    uid = os.getuid() if hasattr(os, 'getuid') else 0
    runtime = Path(env.get('XDG_RUNTIME_DIR') or f'/run/user/{uid}')
    return {'home': home, 'runtime': runtime}


def display_cards(drm='/sys/class/drm'):
    """The render nodes of the cards that drive a screen: the card the PC booted its
    picture on, and any with a connected socket (as ledlab/screensaver/gl.py reads
    them). The other cards may be doing work of their own (docs/SCREENSAVER.md: off-screen drawing goes
    on the monitor's own card)."""
    found = []
    try:
        names = sorted(os.listdir(drm))
    except OSError:
        return found
    for name in names:
        if not name.startswith('renderD'):
            continue
        device = os.path.realpath(os.path.join(drm, name, 'device'))
        screen = False
        try:
            with open(os.path.join(device, 'boot_vga')) as text:
                screen = text.read().strip() == '1'
        except OSError:
            pass
        try:
            for card in os.listdir(os.path.join(device, 'drm')):
                for socket_ in os.listdir(os.path.join(device, 'drm', card)):
                    status = os.path.join(device, 'drm', card, socket_, 'status')
                    if socket_.startswith(card + '-') and os.path.isfile(status):
                        with open(status) as text:
                            screen |= text.read().strip() == 'connected'
        except OSError:
            pass
        if screen:
            found.append('/dev/dri/' + name)
    return found


def own_caches(fallback, avoid=()):
    """The folder of caches that change no result (compiled Python, compiled shaders, the
    last runs' times), kept between runs in the temporary folder to save the work. Only a
    folder this user alone owns and may write is taken: what is compiled there is run by
    every test. Else one inside `fallback`, made for this run, as when the temporary folder
    lies in one of `avoid` (the checkout and the owner's home, which a test sees read-only)."""
    uid = os.getuid() if hasattr(os, 'getuid') else None
    folder = Path(tempfile.gettempdir()) / f'rgb-verify-cache-{uid if uid is not None else 0}'
    if _under(folder, avoid):
        return Path(fallback) / 'caches'
    try:
        folder.mkdir(mode=0o700, exist_ok=True)
        held = os.lstat(folder)
        if stat.S_ISDIR(held.st_mode) and (uid is None or held.st_uid == uid) and not held.st_mode & 0o022:
            return folder
    except OSError:
        pass
    return Path(fallback) / 'caches'


def _under(path, folders):
    path = os.path.abspath(path)
    return any(path == f or path.startswith(f.rstrip('/') + '/') for f in map(str, folders))


def _too_long(folder):
    """True when a test's folder in `folder` cannot keep to FOLDER_MOST, even with
    only NAME_LEAST of the test's name in it."""
    return len(str(folder)) + len('/') + NAME_LEAST + len('-xxxxxxxx') > FOLDER_MOST


def room_mb(path):
    """The megabytes this user may still write in the filesystem that holds `path`, as
    its count says (statvfs), or 0 when it cannot be read."""
    try:
        held = os.statvfs(path)
    except OSError:
        return 0
    return held.f_bavail * held.f_frsize // (1 << 20)


def roomy(folder):
    """OSError unless ROOM_MB can be written in `folder` (what a run needs in its temporary
    folder: its caches, its tests' folders). It is written, not counted: a user's share of
    a folder used up shows in no count (a /tmp can keep one for each user)."""
    probe = Path(folder) / 'room'
    try:
        with open(probe, 'wb') as out:
            for _ in range(ROOM_MB):
                out.write(bytes(1 << 20))
            out.flush()
            os.fsync(out.fileno())
    finally:
        probe.unlink(missing_ok=True)


# -- how a test file ended (check.py and run.py) ---------------------------------------

def node_rows(report_file):
    """The tests of a node file, from report.mjs's lines, or None when there are none to
    read: [{'id', 'outcome', 'seconds', 'details', 'line', 'nesting', 'reason'}]. A file
    with no test() and no describe() in it is a script: its assertions stand at its top
    level, and node:test runs it top to bottom as one test of its own, named by the file's
    path, which fails when the script throws (tests/test_case_live.mjs and
    tests/test_case_parent.mjs are such files). That one test is kept like any other. A
    group (describe) is counted only when it failed by itself or was skipped whole, so a
    file whose groups hold no test shows none."""
    rows = []
    try:
        lines = Path(report_file).read_text(errors='replace').splitlines()
    except OSError:
        return None
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get('skip'):
            outcome = 'skip'
        elif event.get('todo'):
            outcome = 'todo'
        else:
            outcome = 'ok' if event.get('passed') else 'fail'
        if event.get('suite') and outcome == 'ok':
            continue                        # a group counts when it failed by itself (a hook threw) or was
                                            # skipped whole (node then says nothing of the tests in it)
        error = event.get('error') or {}
        details = []
        if outcome == 'fail':
            text = (error.get('message') or '').rstrip()
            if error.get('stack'):
                text += '\n' + error['stack']
            details.append({'label': None, 'text': text, 'kind': error.get('kind'), 'failure': error.get('failure')})
        rows.append({'id': event.get('name'), 'outcome': outcome, 'seconds': round((event.get('ms') or 0) / 1000.0, 3),
                     'details': details, 'line': event.get('line'), 'nesting': event.get('nesting'),
                     'reason': event.get('reason') or ''})
    return rows


def _alive(group):
    try:
        os.killpg(group, 0)
    except (ProcessLookupError, PermissionError):
        return False
    return True


def stop_group(process):
    """Stop the process and every process of its group (it was started in a session of its own)."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, AttributeError):
        process.kill()


def left_running(process):
    """True when a test process (started in a session of its own, and ended) left others of
    its group running, which are then stopped. A group whose last members are ending (not
    yet reaped) still answers for a moment, so it is looked at again a little while before
    it counts as left running."""
    if not hasattr(os, 'killpg'):
        return False
    for _ in range(25):
        if not _alive(process.pid):
            return False
        time.sleep(0.02)
    stop_group(process)
    for _ in range(100):
        if not _alive(process.pid):
            break
        time.sleep(0.02)
    return True


class Run:
    """One run of the sandbox (check.py makes one per check): its folder, with the
    stand-ins and the caches shared by its test processes, and how much of a PC
    of its own this machine allows."""

    def __init__(self, root, folder=None, mode=None, env=None):
        self.root = Path(root).resolve()
        self.outside = dict(os.environ if env is None else env)
        self.real = real_places(self.outside)
        self.folder = self.made_in(Path(folder) if folder else None)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.room()
        self.shims = self.folder / 'shims'
        self.make_shims()
        self.caches = own_caches(self.folder, avoid=[self.root, self.real['home']])
        for name in ('pycache', 'mesa'):
            (self.caches / name).mkdir(parents=True, exist_ok=True)
        self.cards = display_cards()
        self.mirror = None                      # where a PC's own tests run, once mirror_of() has made it
        self.mode = mode or self.probe()
        if self.mode == 'full':
            try:                                    # a folder of the run that a fresh /dev would hide for good
                kept_under_dev(self.keep())
            except Refused as why:
                shutil.rmtree(self.folder, ignore_errors=True)
                raise OSError(f'the sandbox cannot give a test a /dev of its own: {why}') from None

    def made_in(self, given):
        """The run's folder: `given`, or one made for it in the temporary folder. It is made
        in ELSEWHERE (/tmp) instead when it would lie among the owner's folders (which would
        then stay uncovered, hidden() keeping what the run needs) or in the checkout (both
        of which a test sees read-only), and when it is too long for a test's sockets
        (FOLDER_MOST) and ELSEWHERE has the room a run needs: by its count first (statvfs),
        then by writing it (roomy()): else a long TMPDIR with room to spare is left for a
        full /tmp, and nothing runs. A run made inside a test (check.py's own
        tests make such runs) is not moved for its length: it stays in that test's own
        folders, where the test's guard knows what it starts. With nowhere shorter to go, a
        long one stays where it is."""
        base = given or Path(tempfile.mkdtemp(prefix='rgb-verify-'))
        elsewhere = ELSEWHERE if os.path.isdir(ELSEWHERE) else None
        if _under(base, [self.real['home'], self.real['runtime'], '/run', self.root]):
            try:
                moved = Path(tempfile.mkdtemp(prefix='rgb-verify-', dir=elsewhere))
            except OSError:
                if given is None:
                    base.rmdir()
                raise
        elif (_too_long(base) and self.outside.get('RGB_SANDBOX') != '1' and elsewhere is not None
                and room_mb(elsewhere) >= ROOM_MB):
            try:
                moved = Path(tempfile.mkdtemp(prefix='rgb-verify-', dir=elsewhere))
            except OSError:
                return base                             # nowhere shorter to go
            try:
                roomy(moved)
            except OSError:                             # room by its count, none for this user: it stays
                shutil.rmtree(moved, ignore_errors=True)
                return base
        else:
            return base
        if given is None:
            base.rmdir()                                # made just now, and empty
        return moved

    def room(self):
        """OSError at once when the run's folder has not ROOM_MB to spare (a full one breaks
        test files one by one, as when the user's share of /tmp is used up)."""
        try:
            roomy(self.folder)
        except OSError:
            shutil.rmtree(self.folder, ignore_errors=True)
            raise

    # -- the PC of its own --------------------------------------------------------

    def keep(self):
        """The run's own folders, which a test must still see in its PC of its own: the
        checkout, these checks, the run's folder, its caches and the temporary folder."""
        return [str(p) for p in (self.root, HERE, self.folder, self.caches, Path(tempfile.gettempdir()).resolve())]

    def hidden(self):
        """The owner's folders covered in a test's view, all but those the run needs."""
        home, runtime = self.real['home'], self.real['runtime']
        wanted = ['/run', str(runtime), str(home / '.local' / 'state'), str(home / '.config'),
                  str(home / '.ssh'), str(home / '.gnupg'), str(home / '.cache' / 'rgb'), '/tmp/.X11-unix']
        needed = [self.root, self.folder, self.caches, HERE]
        return [h for h in wanted if not any(_under(n, [h]) for n in needed)]

    def read_only(self):
        """The folders a test sees read-only in its PC of its own, all they hold with them:
        the checkout, these checks, the checkout a PC's own tests run in (mirror_of) and the
        owner's home (whose private folders hidden() covers as well). What a test writes, the
        run's folder and its caches, lies outside them all (made_in(), and the caches in
        __init__); a home that holds one even so (a home of /) is left writable, or the run
        could not go on."""
        home = self.real['home']
        mine = [self.folder, self.caches]
        mirror = [str(self.mirror)] if self.mirror else []
        return [str(self.root), str(HERE)] + mirror + ([str(home)] if not any(_under(p, [home]) for p in mine) else [])

    def mirror_of(self, folder):
        """A checkout for a PC's own tests to run in, made once in the run's folder: its tests/
        is a copy of `folder` (the PC's own tests, where a test never sees them: hidden()
        covers the owner's state), beside a link to every other name of the checkout's tests/
        (what the tests use: sample.py, props.py, the made-up hubs), and every other name in it
        is a link to the checkout's own. So a test of the PC's own finds the code and what the
        tests use by the names a test of the checkout does, an import and a '../ledlab/' alike.
        It is read-only to every test as the checkout is (read_only(), and Python's guard by
        RGB_SANDBOX_MIRROR); links are copied as links, so one into the owner's folders leads
        where a test finds them covered. A name the checkout's tests/ has too is refused, for
        one of the two would hide the other. OSError, saying why, when it cannot be made."""
        folder = Path(folder)
        theirs = self.root / 'tests'
        names = {p.name for p in theirs.iterdir()} - {'__pycache__'} if theirs.is_dir() else set()
        clashes = sorted(p.name for p in folder.iterdir() if p.name in names)
        if clashes:
            raise OSError(f"the PC's own tests in {folder} hold {', '.join(clashes)}, which the checkout's tests/ "
                          f"holds too, and one would hide the other: rename the PC's own (test_<what>{OWN_ENDING}.py "
                          "is the custom)")
        mirror = self.folder / 'pc'
        shutil.copytree(folder, mirror / 'tests', symlinks=True, ignore=shutil.ignore_patterns('__pycache__'))
        for name in sorted(names):
            (mirror / 'tests' / name).symlink_to(theirs / name)
        for entry in sorted(self.root.iterdir()):
            if entry.name not in ('tests', '.git'):
                (mirror / entry.name).symlink_to(entry)
        self.mirror = mirror
        return mirror

    def spec(self, folder, mode=None):
        lock = None
        real_lock = self.real['runtime'] / 'rgb-screensaver.lock'
        if real_lock.is_file():
            lock = [str(real_lock), str(Path(folder) / 'runtime' / 'rgb-screensaver.lock')]
        return {'mode': mode or self.mode, 'hide': self.hidden(), 'cards': self.cards, 'lock': lock,
                'keep': self.keep(), 'read_only': self.read_only()}

    def probe(self):
        if not sys.platform.startswith('linux'):
            return 'none'
        probe_dir = Path(tempfile.mkdtemp(prefix='probe-', dir=self.folder))
        for name in FOLDERS:
            (probe_dir / name).mkdir()
        spec = dict(self.spec(probe_dir, 'full'), keep=[])     # what the machine allows; the run's folders are judged after
        try:
            done = subprocess.run([sys.executable, '-I', str(PRIVATE), '--probe', json.dumps(spec)],
                                  capture_output=True, text=True, timeout=60)
            mode = done.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            mode = 'none'
        finally:
            shutil.rmtree(probe_dir, ignore_errors=True)
        return mode if mode in ('full', 'net', 'none') else 'none'

    def describe(self):
        return {'full': 'a PC of its own (network, /dev, the owner\'s folders covered, the home read-only)',
                'net': 'a network of its own (this machine allows no private /dev or folders: the owner\'s home '
                       'and the checkout are kept from Python\'s open() alone)',
                'none': 'the guards alone (this machine allows no network of its own: the live services are kept '
                        'from Python and node by the guards alone, the owner\'s home and the checkout from '
                        'Python\'s open() alone)'}[self.mode]

    # -- one test process -----------------------------------------------------------

    def make_shims(self):
        self.shims.mkdir(exist_ok=True)
        for name, why in PROGRAMS.items():
            path = self.shims / name
            path.write_text(
                '#!/bin/sh\n'
                '# tools/verify/sandbox: a stand-in for a program a test never starts\n'
                f'echo "sandbox: a test tried to start {name} ($*): {why}. A test fakes it instead." >&2\n'
                f'[ -n "$RGB_SANDBOX_LOG" ] && printf \'%s\\t%s\\n\' program "{name} $(echo "$*" | tr \'\\t\\n\' \'  \')" '
                '>> "$RGB_SANDBOX_LOG"\n'
                'exit 126\n')
            path.chmod(stat.S_IRWXU | stat.S_IRGRP | stat.S_IXGRP | stat.S_IROTH | stat.S_IXOTH)

    def folders(self, name):
        """A fresh set of folders for one test process (its home, its XDG folders, its
        temp folder, its log); removed with done(). The folder is named after the test,
        as much of its name as keeps it to FOLDER_MOST."""
        room = FOLDER_MOST - len(str(self.folder)) - len('/-xxxxxxxx')
        safe = ''.join(c if c.isalnum() or c in '-_.' else '_' for c in name)[:max(room, NAME_LEAST)]
        folder = Path(tempfile.mkdtemp(prefix=safe + '-', dir=self.folder))
        for part in FOLDERS:
            (folder / part).mkdir()
        (folder / 'runtime').chmod(0o700)
        lock = self.real['runtime'] / 'rgb-screensaver.lock'
        if lock.is_file():
            # whether the screen saver shows, where a test's own XDG_RUNTIME_DIR has it: in a PC
            # of its own private.py shows the real lock here read-only; else a link to it, which
            # the guard lets no test open for writing
            if self.mode == 'full':
                (folder / 'runtime' / 'rgb-screensaver.lock').touch()
            else:
                (folder / 'runtime' / 'rgb-screensaver.lock').symlink_to(lock)
        (folder / 'sandbox.log').touch()
        return folder

    def environment(self, folder, extra=None):
        folder = Path(folder)
        env = {k: v for k, v in self.outside.items() if k in KEEP or k.startswith(KEEP_PREFIXES)}
        env['PATH'] = os.pathsep.join([str(self.shims), self.outside.get('PATH', os.defpath)])
        env.update({
            'HOME': str(folder / 'home'),
            'XDG_STATE_HOME': str(folder / 'state'),
            'XDG_RUNTIME_DIR': str(folder / 'runtime'),
            'XDG_CACHE_HOME': str(folder / 'cache'),
            'XDG_CONFIG_HOME': str(folder / 'config'),
            'XDG_DATA_HOME': str(folder / 'data'),
            'TMPDIR': str(folder / 'tmp'),
            'PYTHONPATH': str(SITE),
            'PYTHONNOUSERSITE': '1',
            'PYTHONPYCACHEPREFIX': str(self.caches / 'pycache'),
            'MESA_SHADER_CACHE_DIR': str(self.caches / 'mesa'),
            'NODE_OPTIONS': f'--import={GUARD_JS.as_uri()}',
            'RGB_SANDBOX': '1',
            'RGB_SANDBOX_LOG': str(folder / 'sandbox.log'),
            'RGB_SANDBOX_OWN': json.dumps([str(folder), str(self.caches)]),
            'RGB_SANDBOX_TREE': str(self.root),
            'RGB_SANDBOX_HOME': str(self.real['home']),
            'RGB_SANDBOX_RUNTIME': str(self.real['runtime']),
            'RGB_SANDBOX_NET': 'own' if self.mode in ('full', 'net') else 'shared',
            'RGB_SANDBOX_CARDS': json.dumps(self.cards),
            'RGB_SANDBOX_PORTS': json.dumps({str(k): v for k, v in LIVE_PORTS.items()}),
            'RGB_SANDBOX_PROGRAMS': json.dumps(PROGRAMS),
        })
        if self.mirror:
            env['RGB_SANDBOX_MIRROR'] = str(self.mirror)
        env.update(extra or {})
        return env

    def command(self, argv, folder):
        """argv, started through private.py in this run's PC of its own."""
        if self.mode == 'none':
            return list(argv)
        return [sys.executable, '-I', str(PRIVATE), json.dumps(self.spec(folder)), '--', *argv]

    @staticmethod
    def stops(folder):
        """What the guards stopped in that test process: [(kind, what, where)]."""
        try:
            text = (Path(folder) / 'sandbox.log').read_text(errors='replace')
        except OSError:
            return []
        out = []
        for row in text.splitlines():
            kind, what, where = (row.split('\t', 2) + ['', ''])[:3]
            if kind:
                out.append((kind, what, where))
        return out

    @staticmethod
    def done(folder):
        shutil.rmtree(folder, ignore_errors=True)

    def close(self):
        shutil.rmtree(self.folder, ignore_errors=True)
