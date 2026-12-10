"""The sandbox's guard for every Python a test starts (tools/verify/sandbox).

Python loads this file as it starts, for its folder is first on a test's
PYTHONPATH, and it does nothing unless RGB_SANDBOX is 1 (sandbox.Run makes that
environment). It adds an audit hook: Python calls it before it opens a file,
connects, sends or binds a socket, looks up a name, starts a program, signals a
process or opens a browser, and the hook stops what would touch the real PC by
raising SandboxError then, before it happens.

SandboxError is not an Exception: an `except Exception:` or `except OSError:`
in the code under test does not swallow it, so the test fails at once with a
message that names what it tried and which test tried it. Each stop is also
written to the test's log (RGB_SANDBOX_LOG), which check.py reads, so a stop
that something did catch (in a thread, say) still fails the test file.

Everything the hook needs is read once, as it is installed: a test may take
names away from os and socket afterwards (tests/test_loads_anywhere.py plays
another system that way), and this file imports nothing they would miss.
"""
import os
import sys


class SandboxError(BaseException):
    """A test tried to touch the real PC (tools/verify/sandbox)."""


INSTALLED = False


def _list(name):
    import json
    try:
        return json.loads(os.environ.get(name) or 'null')
    except ValueError:
        return None


class Policy:
    """What a test may do, as plain checks: each returns None (allowed) or the
    words for what it tried. tests/test_sandbox.py tries them one by one."""

    DEVICES = frozenset(('/dev/null', '/dev/zero', '/dev/full', '/dev/random', '/dev/urandom',
                         '/dev/stdin', '/dev/stdout', '/dev/stderr'))
    DEVICE_FOLDERS = ('/dev/fd/',)
    SHARED = '/dev/shm'                         # memory as files: no device, so judged as any folder is
    WRAPPERS = frozenset(('env', 'nohup', 'setsid', 'timeout', 'nice', 'ionice', 'stdbuf', 'xargs', 'flock',
                          'chrt', 'taskset', 'script', 'strace', 'ltrace', 'time', 'exec', 'command', 'unshare',
                          'sudo', 'doas', 'pkexec', 'runuser', 'su', 'systemd-run'))
    SHELLS = frozenset(('sh', 'bash', 'dash', 'zsh', 'ksh', 'fish'))
    TYPIST = '/run/rgb-numpad.sock'

    def __init__(self, own=(), tree=None, home=None, runtime=None, ports=None, programs=None, cards=(),
                 own_net=False, nodename='', here=None, mirror=None):
        clean = lambda p: os.path.normpath(str(p)).rstrip('/') if p else None
        self.own = tuple(clean(p) + '/' for p in own if p)
        self.tree = clean(tree)
        # The checkout a PC's own tests run in (sandbox.Run.mirror_of): links into the checkout
        # beside a copy of those tests, so a write there would land in the checkout. Read as it
        # is, written never, as the checkout is.
        self.mirror = clean(mirror)
        self.home = clean(home)
        self.runtime = clean(runtime)
        # The sandbox's own folder (unit.py, the guards, the reporter): where this file lies, one up.
        # A test reads it wherever it lies, as it must, for every test file is run through it: in
        # the owner's home outside the tree (a checkout there, whose own tests run trees of their
        # own), or wherever HEAD's judge was unpacked. It is not written: byte code alone passes
        # here, as in the checkout, and in a PC of its own the folder is read-only (private.py).
        self.here = clean(here) or os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
        self.ports = {int(k): v for k, v in (ports or {}).items()}
        self.programs = dict(programs or {})
        self.cards = frozenset(cards or ())
        self.own_net = own_net
        self.nodename = nodename
        self.locks = tuple(p + 'runtime/rgb-screensaver.lock' for p in self.own)
        starts = {sys.prefix, sys.base_prefix, sys.exec_prefix}
        self.library = tuple(sorted({clean(p) + '/' for p in starts if p}))
        self.WRITES = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
        self._groups = {}                       # a group this test signalled: its members seen to be the test's own (kill)

    @classmethod
    def from_environment(cls):
        return cls(own=_list('RGB_SANDBOX_OWN') or (), tree=os.environ.get('RGB_SANDBOX_TREE'),
                   mirror=os.environ.get('RGB_SANDBOX_MIRROR'),
                   home=os.environ.get('RGB_SANDBOX_HOME'), runtime=os.environ.get('RGB_SANDBOX_RUNTIME'),
                   ports=_list('RGB_SANDBOX_PORTS') or {}, programs=_list('RGB_SANDBOX_PROGRAMS') or {},
                   cards=_list('RGB_SANDBOX_CARDS') or (), own_net=os.environ.get('RGB_SANDBOX_NET') == 'own',
                   nodename=os.uname().nodename if hasattr(os, 'uname') else '')

    @staticmethod
    def _path(path):
        if not isinstance(path, str):
            path = os.fsdecode(os.fspath(path))
        if not path.startswith('/'):
            try:
                path = os.path.join(os.getcwd(), path)
            except OSError:                     # its folder is gone: the name is taken as it stands
                path = '/' + path
        return os.path.normpath(path)

    def _mine(self, path):
        return (path + '/').startswith(self.own)

    # -- files ------------------------------------------------------------------

    def open(self, path, flags=0):
        if isinstance(path, int):
            return None                         # a handle it already has
        try:
            path = self._path(path)
        except (TypeError, ValueError):
            return None
        writes = bool(flags & self.WRITES) if isinstance(flags, int) and flags > 0 else False
        shared = path == self.SHARED or path.startswith(self.SHARED + '/')
        if (path == '/dev' or path.startswith('/dev/')) and not shared:
            if path in self.DEVICES or path.startswith(self.DEVICE_FOLDERS) or path in self.cards:
                return None
            if path.startswith('/dev/dri/'):
                return f"open {path}, a graphics card that is not the display card (the others may be doing work of their own)"
            return f'open the device {path}, a device of the real PC'
        if path == self.here or path.startswith(self.here + '/'):
            if writes and '/__pycache__/' not in path:
                return (f"write {path}, one of the sandbox's own files (what the checks are made of: "
                        "a test reads them and never changes them)")
            return None
        if path.startswith(self.library):
            return None
        if self._mine(path):
            if writes and path in self.locks:
                return "take the screen saver's lock, which the real screen saver holds while it shows"
            return None
        if self.mirror and (path == self.mirror or path.startswith(self.mirror + '/')):
            if writes and '/__pycache__/' not in path:
                return (f"write {os.path.relpath(path, self.mirror)} into the checkout a PC's own tests run in "
                        '(a test writes in its own folders)')
            return None
        if self.tree and (path == self.tree or path.startswith(self.tree + '/')):
            if writes and '/__pycache__/' not in path:
                return f'write {os.path.relpath(path, self.tree)} into the checkout (a test writes in its own folders)'
            return None
        if self.home and (path == self.home or path.startswith(self.home + '/')):
            return (f'{"write" if writes else "read"} {path}, in the owner\'s home folder '
                    '(their settings, the fan layout, the beat\'s key and PIN live there)')
        if self.runtime and (path == self.runtime or path.startswith(self.runtime + '/')):
            return f'{"write" if writes else "read"} {path}, in the desktop session\'s own folder'
        if writes and (path.startswith('/sys/') or path.startswith('/proc/')) \
                and not path.startswith(('/proc/self/', '/proc/thread-self/', f'/proc/{os.getpid()}/')):
            return f'write {path}, a setting of the real PC'
        return None

    # -- sockets ----------------------------------------------------------------

    @staticmethod
    def _loopback(host):
        host = host.lower().strip('[]')
        return (host in ('localhost', 'ip6-localhost', '::1', '0:0:0:0:0:0:0:1', '0.0.0.0', '::', '')
                or host.startswith(('127.', '::ffff:127.')))

    @staticmethod
    def _numeric(host):
        parts = host.split('.')
        return ':' in host or (len(parts) == 4 and all(p.isdigit() for p in parts))

    def address(self, address, verb='connect to'):
        if isinstance(address, (str, bytes)):
            name = address if isinstance(address, str) else os.fsdecode(address)
            if not name or name[0] == '\0':
                if self.own_net:
                    return None                 # an abstract socket lives in the test's own network
                return f'{verb} the abstract socket {name[1:]!r}, which the desktop may own'
            path = self._path(name)
            if path == self.TYPIST:
                return f"{verb} {path}, the number pad's typist (it types into the owner's desktop)"
            if self._mine(path):
                return None
            return f"{verb} the socket {path}, outside the test's own folders"
        if isinstance(address, tuple) and len(address) >= 2 and isinstance(address[0], (str, bytes)):
            host = address[0] if isinstance(address[0], str) else address[0].decode('ascii', 'replace')
            port = address[1]
            if self._loopback(host):
                if port in self.ports:
                    return f'{verb} {host}:{port}, {self.ports[port]}'
                return None
            return f'{verb} {host}:{port}, off this machine'
        return None

    def bind(self, address):
        if isinstance(address, (str, bytes)):
            name = address if isinstance(address, str) else os.fsdecode(address)
            if not name or name[0] == '\0':
                return None if self.own_net else f'make the abstract socket {name[1:]!r}, which the desktop may own'
            path = self._path(name)
            if self._mine(path):
                return None
            return f"make the socket {path}, outside the test's own folders"
        if isinstance(address, tuple) and len(address) >= 2 and not self.own_net and address[1] in self.ports:
            return f'listen on port {address[1]}, where {self.ports[address[1]]} listens'
        return None

    def lookup(self, host):
        if host is None:
            return None
        if isinstance(host, bytes):
            host = host.decode('ascii', 'replace')
        if not isinstance(host, str) or self._loopback(host) or self._numeric(host) or host == self.nodename:
            return None
        return f'look up {host}, a name off this machine'

    def reverse(self, host):
        if isinstance(host, bytes):
            host = host.decode('ascii', 'replace')
        if not isinstance(host, str) or self._loopback(host) or host == self.nodename:
            return None
        return f'look up who {host} is, off this machine'

    # -- programs -----------------------------------------------------------------

    def _word(self, word):
        if isinstance(word, bytes):
            word = os.fsdecode(word)
        if not isinstance(word, str):
            word = os.fspath(word) if hasattr(word, '__fspath__') else str(word)
        return word

    def program(self, executable, argv, depth=0):
        if isinstance(argv, (str, bytes)) or hasattr(argv, '__fspath__'):
            argv = [argv]
        words = [self._word(w) for w in (argv or [])]
        first = self._word(executable) if executable is not None else (words[0] if words else '')
        name = os.path.basename(first)
        if name in self.programs:
            shown = ' '.join(words)[:200] or name
            return f'start {name} (`{shown}`): {self.programs[name]}'
        rest = words[1:]
        if name in self.SHELLS and '-c' in rest:
            index = rest.index('-c')
            if index + 1 < len(rest):
                return self.shell(rest[index + 1])
        if name in self.WRAPPERS:               # timeout 5 systemctl ..., env A=1 ptyxis, unshare -r sh -c ...
            for k, word in enumerate(rest):
                if os.path.basename(word) in self.programs:
                    return self.program(None, rest[k:], depth + 1)
                if os.path.basename(word) in self.SHELLS and depth < 4:
                    found = self.program(None, rest[k:], depth + 1)
                    if found:
                        return found
        elif name.startswith('python') or name in ('node', 'nodejs'):
            for word in rest:                   # the script it runs, if it names one
                if word in ('-c', '-m', '-e', '--eval', '-p', '--print'):
                    break
                if not word.startswith('-'):
                    if os.path.basename(word) in self.programs:
                        return self.program(None, [word], depth + 1)
                    break
        return None

    def shell(self, command):
        if isinstance(command, bytes):
            command = os.fsdecode(command)
        import shlex
        try:
            words = shlex.split(command, comments=True)
        except ValueError:
            words = command.split()
        for word in words:
            for part in word.replace(';', ' ').replace('|', ' ').replace('&', ' ').replace('(', ' ').replace(')', ' ').split():
                if os.path.basename(part) in self.programs:
                    return f'start {os.path.basename(part)} (`{command[:200]}`): {self.programs[os.path.basename(part)]}'
        return None

    # -- signals ------------------------------------------------------------------

    @staticmethod
    def _descends(pid, me):
        for _ in range(64):
            if pid == me:
                return True
            if pid <= 1:
                return False
            try:
                with open(f'/proc/{pid}/stat', 'rb') as stat:
                    fields = stat.read().rsplit(b')', 1)[1].split()
                pid = int(fields[1])
            except (OSError, IndexError, ValueError):
                return False
        return False

    def _made_here(self, pid, me):
        """True when the process was started from this test: one it descends from, or one
        whose sandbox log lies in this test's own folders (it was started inside a sandbox
        this test made, as check.py's own tests do, and may since have lost its parent)."""
        if self._descends(pid, me):
            return True
        try:
            with open(f'/proc/{pid}/environ', 'rb') as listed:
                held = listed.read().split(b'\0')
        except OSError:
            return False
        for item in held:
            if item.startswith(b'RGB_SANDBOX_LOG='):
                return self._mine(os.path.normpath(os.fsdecode(item[16:])))
        return False

    @staticmethod
    def _members(group):
        out = []
        for name in os.listdir('/proc'):
            if name.isdigit():
                try:
                    with open(f'/proc/{name}/stat', 'rb') as stat:
                        fields = stat.read().rsplit(b')', 1)[1].split()
                    if int(fields[2]) == group:
                        out.append(int(name))
                except (OSError, IndexError, ValueError):
                    pass
        return out

    def kill(self, pid, sig):
        me = os.getpid()
        if sig == 0 or pid == me or pid == 0:
            return None
        if pid > 0 and self._made_here(pid, me):
            return None
        if pid < 0:
            if hasattr(os, 'getpgrp') and -pid == os.getpgrp():
                return None
            # A member seen to be this test's own at an earlier signal to the group stays so while
            # it is that same process in that group: one that is being killed is handed to init
            # and loses its environment before it is gone, so a second signal to the group (run.py
            # sends one from its handler and one more as it leaves) would find it a stranger. The
            # same process is the same number born at the same moment: a number is given again
            # only to a process born later.
            known = self._groups.get(-pid, frozenset())
            seen = {(member, self._born(member)) for member in self._members(-pid)}
            seen = {each for each in seen if each[1] is not None}       # one gone since it was listed: nothing to signal
            others = [member for member, born in sorted(seen)
                      if (member, born) not in known and not self._made_here(member, me) and self._born(member) is not None]
            if not others:
                if seen:
                    self._groups[-pid] = known | {each for each in seen if each[1] >= 0}      # only one whose birth was read
                else:
                    self._groups.pop(-pid, None)
                return None                     # a group of its own making (or one already gone)
            return (f'signal the process {pid}, which this test did not start '
                    f'(in that group: {"; ".join(self._said(member) for member in others)})')
        return f'signal the process {pid}, which this test did not start'

    @staticmethod
    def _born(pid):
        """When the process began, in the kernel's own count: with its number, which process it
        is. None for one that is gone, -1 where it cannot be read."""
        try:
            with open(f'/proc/{pid}/stat', 'rb') as stat:
                return int(stat.read().rsplit(b')', 1)[1].split()[19])
        except (FileNotFoundError, ProcessLookupError):
            return None
        except (OSError, IndexError, ValueError):
            return -1

    @staticmethod
    def _said(pid):
        """A process in a few words, for a refusal: its number, its name, its parent and its state."""
        try:
            with open(f'/proc/{pid}/stat', 'rb') as stat:
                name, rest = stat.read().split(b' ', 1)[1].rsplit(b')', 1)
            fields = rest.split()
            return f'{pid} {os.fsdecode(name[1:])!r}, child of {int(fields[1])}, state {os.fsdecode(fields[0])}'
        except (OSError, IndexError, ValueError):
            return f'{pid}, gone since'


def _install():
    global INSTALLED
    import _thread
    policy = Policy.from_environment()
    log = os.environ.get('RGB_SANDBOX_LOG')
    own_open = os.open
    own_write = os.write
    own_close = os.close
    append = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, 'O_CLOEXEC', 0)
    ident = _thread.get_ident
    inside = set()

    def where():
        case = sys.modules.get('unittest.case')
        frame = sys._getframe(2)
        while frame is not None:
            me = frame.f_locals.get('self') if case is not None else None
            if case is not None and isinstance(me, case.TestCase):
                try:
                    return me.id()
                except Exception:
                    return type(me).__name__
            frame = frame.f_back
        thread = sys.modules.get('threading')
        name = thread.current_thread().name if thread is not None else 'main'
        return f"{os.environ.get('RGB_SANDBOX_NAME', 'a test')} (thread {name})"

    def stop(kind, problem):
        who = where()
        note('\t'.join(part.replace('\t', ' ').replace('\n', ' ') for part in (kind, problem, who)) + '\n')
        raise SandboxError(f'sandbox: {who} tried to {problem}. A test may not touch the real PC: '
                           'it uses a fake, its own temporary folder or a server of its own on port 0 '
                           '(tools/verify/sandbox).')

    checks = {
        'open': lambda a: ('file', policy.open(a[0], a[2] if len(a) > 2 else 0)),
        'socket.connect': lambda a: ('network', policy.address(a[1], 'connect to')),
        'socket.sendto': lambda a: ('network', policy.address(a[1], 'send to')),
        'socket.sendmsg': lambda a: ('network', policy.address(a[1], 'send to') if a[1] is not None else None),
        'socket.bind': lambda a: ('network', policy.bind(a[1])),
        'socket.getaddrinfo': lambda a: ('network', policy.lookup(a[0])),
        'socket.gethostbyname': lambda a: ('network', policy.lookup(a[0])),
        'socket.gethostbyname_ex': lambda a: ('network', policy.lookup(a[0])),
        'socket.gethostbyaddr': lambda a: ('network', policy.reverse(a[0])),
        'socket.getnameinfo': lambda a: ('network', policy.reverse(a[0][0] if isinstance(a[0], tuple) else a[0])),
        'subprocess.Popen': lambda a: ('program', policy.program(a[0], a[1])),
        'os.exec': lambda a: ('program', policy.program(a[0], a[1])),
        'os.posix_spawn': lambda a: ('program', policy.program(a[0], a[1])),
        'os.spawn': lambda a: ('program', policy.program(a[1], a[2])),
        'os.system': lambda a: ('program', policy.shell(a[0])),
        'os.startfile': lambda a: ('program', f'open {a[0]} with the desktop'),
        'webbrowser.open': lambda a: ('program', f'open a browser at {a[0]} on the desktop'),
        'os.kill': lambda a: ('signal', policy.kill(a[0], a[1])),
        'os.killpg': lambda a: ('signal', policy.kill(-a[0], a[1]) if a[0] > 0 else None),
    }
    get = checks.get

    def note(row):
        if log:
            try:
                fd = own_open(log, append, 0o600)
                try:
                    own_write(fd, row.encode('utf-8', 'replace'))
                finally:
                    own_close(fd)
            except OSError:
                pass

    def hook(event, args):
        check = get(event)
        if check is None:
            return
        me = ident()
        if me in inside:
            return                              # the guard's own reads (/proc, the log) are not judged
        inside.add(me)
        try:
            try:
                kind, problem = check(args)
            except Exception as error:          # the operation goes on; check.py fails the test file
                note(f'guard\tthe guard could not judge {event} {str(args)[:160]}: {error!r}\t{where()}\n')
                return
            if problem:
                stop(kind, problem)
        finally:
            inside.discard(me)

    sys.addaudithook(hook)
    INSTALLED = True


if __name__ == 'sitecustomize' and os.environ.get('RGB_SANDBOX') == '1' and not INSTALLED:
    _install()
