"""Start a command in a PC of its own: its own network and its own view of the folders.

    python3 -I tools/verify/sandbox/private.py SPEC -- COMMAND ...
    python3 -I tools/verify/sandbox/private.py --probe SPEC

SPEC is a JSON object (sandbox.spec() makes it) of what to hide and what to let
through. On Linux, with user namespaces, the command then runs:

- in a network of its own, with nothing in it but its own loopback: nothing it
  does, in Python, in node, in a library's C code or in a program it starts,
  reaches the live services on this PC or any other machine. A server a test
  starts on 127.0.0.1 is reached by that test alone;
- with a /dev of its own that holds only null, zero, full, random, urandom, a
  fresh /dev/shm and the display card's render node: no device of the PC is
  there to open, and drawing can only go on the display card. The run's own
  folders that lie under /dev (a checkout or a TMPDIR in /dev/shm) are bound back
  where they were; /dev or /dev/shm itself as one of them is refused;
- with the owner's folders covered by empty read-only ones (/run with every
  socket of the system and the desktop in it, ~/.local/state with the settings
  and the beat's key and PIN, ~/.config, ~/.ssh, ~/.gnupg, ~/.cache/rgb);
- with the owner's home, the checkout and the sandbox's own folder (these files
  and the guards) read-only, wherever they lie, with all they hold, a disk or any
  other filesystem mounted inside them too (the covers above stay): nothing the
  command does, in any language, changes the owner's files, the code under test
  or what judges it. The folders the command writes (its own, the run's caches)
  lie outside them. Only writing is taken away: a script there still runs. The
  command starts in its working folder as this view has it, found again by its
  name: the folder it was handed lies beneath the read-only one;
- as this user, with no extra powers: what it can open is what this user can.

The one window left onto the owner's own folders is the screen saver's lock,
read-only, where the command's XDG_RUNTIME_DIR expects it: the drawing tests skip
while the screen saver shows instead of drawing beside it (docs/SCREENSAVER.md, the screen
saver). The rest of the file system is as this user has it: /sys and /proc to
read, and /tmp (where the display card's turn lock lives) and /var/tmp to write.

This file runs with python -I and before any guard: it imports nothing of the
project and nothing that is not in the standard library. --probe makes the same
namespaces and prints how much of it this machine allows: 'full', 'net' or
'none'. A launch that cannot make what the probe made exits 125 and says why,
so no test ever runs with less than check.py said it would."""
import ctypes
import json
import os
import socket
import struct
import sys

MS_RDONLY, MS_NOSUID, MS_NODEV, MS_NOEXEC = 1, 2, 4, 8
MS_REMOUNT, MS_BIND, MS_REC, MS_PRIVATE = 32, 4096, 16384, 1 << 18
# mount_setattr(2), Linux 5.12 and later: the same number on every architecture
SYS_MOUNT_SETATTR, AT_FDCWD, AT_RECURSIVE, MOUNT_ATTR_RDONLY = 442, -100, 0x8000, 0x1
SIOCGIFFLAGS, SIOCSIFFLAGS, IFF_UP = 0x8913, 0x8914, 0x1
DEVICES = ('null', 'zero', 'full', 'random', 'urandom')
FAILED = 125


class Refused(Exception):
    pass


def _write(path, text):
    fd = os.open(path, os.O_WRONLY)
    try:
        os.write(fd, text.encode())
    finally:
        os.close(fd)


_libc = None


class _MountAttr(ctypes.Structure):
    _fields_ = [('attr_set', ctypes.c_uint64), ('attr_clr', ctypes.c_uint64), ('propagation', ctypes.c_uint64),
                ('userns_fd', ctypes.c_uint64)]


def _lib():
    global _libc
    if _libc is None:
        _libc = ctypes.CDLL(None, use_errno=True)
        _libc.mount.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_ulong, ctypes.c_char_p]
        _libc.syscall.argtypes = [ctypes.c_long, ctypes.c_long, ctypes.c_char_p, ctypes.c_long, ctypes.c_void_p,
                                  ctypes.c_long]
        _libc.syscall.restype = ctypes.c_long
    return _libc


def _mount(source, target, fstype, flags, data=None):
    enc = lambda value: None if value is None else os.fsencode(value)
    if _lib().mount(enc(source), enc(target), enc(fstype), flags, enc(data)) != 0:
        err = ctypes.get_errno()
        raise Refused(f'mount {fstype or source} on {target}: {os.strerror(err)}')


def _read_only_tree(path):
    """Every mount at `path` and beneath it made read-only in one step (mount_setattr with
    AT_RECURSIVE): only writing is taken away, each mount keeps its other flags as they
    are (its nosuid, nodev, noexec and atime flags, which a namespace of this user's may
    not take away). A machine without it is refused here, so --probe finds less than a PC
    of its own there and check.py says so."""
    attr = _MountAttr(MOUNT_ATTR_RDONLY, 0, 0, 0)
    if _lib().syscall(SYS_MOUNT_SETATTR, AT_FDCWD, os.fsencode(path), AT_RECURSIVE, ctypes.byref(attr),
                      ctypes.sizeof(attr)) != 0:
        raise Refused(f'read-only {path}, with all that is mounted inside it: {os.strerror(ctypes.get_errno())}')


def _map(uid, gid, inside, outside):
    _write('/proc/self/uid_map', f'{inside} {outside[0]} 1\n')
    _write('/proc/self/gid_map', f'{inside if inside == 0 else gid} {outside[1]} 1\n')


def _loopback_up():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        request = struct.pack('16sh14x', b'lo', 0)
        flags = struct.unpack('16sh14x', __import__('fcntl').ioctl(sock, SIOCGIFFLAGS, request))[1]
        __import__('fcntl').ioctl(sock, SIOCSIFFLAGS, struct.pack('16sh14x', b'lo', flags | IFF_UP))
    finally:
        sock.close()


def kept_under_dev(keep):
    """Of the run's own folders (keep), those a fresh /dev would hide, outermost first.
    Refused when one of them is /dev or /dev/shm itself, which cannot be shown again
    without showing the PC's own."""
    out = []
    for path in sorted({os.path.normpath(p) for p in keep}):
        if path in ('/dev', '/dev/shm'):
            raise Refused(f'{path} itself is one of the folders the run needs (its checkout, its own '
                          f'folder, its caches or TMPDIR): use a folder inside it')
        if path.startswith('/dev/') and not any(path.startswith(o + '/') for o in out):
            out.append(path)
    return out


def _own_dev(cards, keep=()):
    """A /dev of its own: the harmless nodes and the display card, bound from the
    real ones by O_PATH handles (which never open the device itself), and the run's own
    folders that lie under /dev (a checkout or a TMPDIR in /dev/shm) bound back where
    they were, all of them and nothing else of the PC's /dev/shm."""
    held = {}
    for name in DEVICES:
        held['/dev/' + name] = os.open('/dev/' + name, os.O_PATH | os.O_CLOEXEC)
    for node in cards:
        try:
            held[node] = os.open(node, os.O_PATH | os.O_CLOEXEC)
        except OSError:
            pass                                    # the card is gone: the drawing tests say so
    kept = [(path, os.open(path, os.O_PATH | os.O_DIRECTORY | os.O_CLOEXEC)) for path in kept_under_dev(keep)]
    _mount('tmpfs', '/dev', 'tmpfs', MS_NOSUID | MS_NOEXEC, 'mode=0755,size=1m')
    for path, fd in held.items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        os.close(os.open(path, os.O_WRONLY | os.O_CREAT, 0o600))
        _mount(f'/proc/self/fd/{fd}', path, None, MS_BIND)
        os.close(fd)
    os.mkdir('/dev/shm')
    _mount('tmpfs', '/dev/shm', 'tmpfs', MS_NOSUID | MS_NODEV, 'mode=1777')
    for path, fd in kept:
        os.makedirs(path, exist_ok=True)
        _mount(f'/proc/self/fd/{fd}', path, None, MS_BIND | MS_REC)
        os.close(fd)
    for name, target in (('fd', '/proc/self/fd'), ('stdin', '/proc/self/fd/0'),
                         ('stdout', '/proc/self/fd/1'), ('stderr', '/proc/self/fd/2')):
        os.symlink(target, '/dev/' + name)
    _mount(None, '/dev', None, MS_REMOUNT | MS_RDONLY | MS_NOSUID | MS_NOEXEC)


def _read_only(path, at):
    """`path` (a file) seen read-only at `at` (an empty file is made there for it)."""
    os.close(os.open(at, os.O_WRONLY | os.O_CREAT, 0o600))
    _mount(path, at, None, MS_BIND)
    _mount(None, at, None, MS_BIND | MS_REMOUNT | MS_RDONLY | MS_NOSUID | MS_NODEV | MS_NOEXEC)


def _read_only_folder(path):
    """`path` (a folder) seen read-only where it is, with all it holds: the mounts inside
    it come along (the covers of the owner's private folders, a read-only folder made
    before it, a disk mounted in the home) and are made read-only with it, so what is
    mounted inside the home is kept as the home is (with only the top mount made
    read-only, a filesystem mounted at the home's mnt/ stays writable to everything a
    test runs). What ran there still runs."""
    _mount(path, path, None, MS_BIND | MS_REC)
    _read_only_tree(path)


def _hide(path):
    _mount('tmpfs', path, 'tmpfs', MS_RDONLY | MS_NOSUID | MS_NODEV | MS_NOEXEC, 'mode=0555,size=4k')


def enter(spec, want):
    """Make the namespaces; returns what was made ('full', 'net' or 'none')."""
    if want == 'none':
        return 'none'
    uid, gid = os.getuid(), os.getgid()
    flags = os.CLONE_NEWUSER | os.CLONE_NEWNET | (os.CLONE_NEWNS if want == 'full' else 0)
    try:
        os.unshare(flags)
        _write('/proc/self/setgroups', 'deny')
        _map(uid, gid, 0, (uid, gid))
        _loopback_up()
        if want == 'full':
            _mount(None, '/', None, MS_REC | MS_PRIVATE)
            lock = spec.get('lock')
            if lock and os.path.isfile(lock[0]):
                _read_only(lock[0], lock[1])
            _own_dev(spec.get('cards', []), spec.get('keep', []))
            for path in spec.get('hide', []):
                if os.path.isdir(path):
                    _hide(path)
            for path in spec.get('read_only', []):
                if os.path.isdir(path):             # (a folder under /dev/shm is not there for --probe)
                    _read_only_folder(path)
        os.unshare(os.CLONE_NEWUSER)
        _map(uid, gid, uid, (0, 0))
    except (OSError, AttributeError, Refused) as error:
        raise Refused(f'{want}: {error}') from None
    return want


def probe(spec):
    """How much this machine allows: each level is tried in a child of its own."""
    for want in ('full', 'net'):
        pid = os.fork()
        if pid == 0:
            try:
                enter(spec, want)
                os._exit(0)
            except BaseException:
                os._exit(1)
        _, status = os.waitpid(pid, 0)
        if os.waitstatus_to_exitcode(status) == 0:
            return want
    return 'none'


def main(argv):
    if argv[:1] == ['--probe']:
        print(probe(json.loads(argv[1])) if hasattr(os, 'unshare') else 'none')
        return 0
    spec = json.loads(argv[0])
    if argv[1:2] != ['--'] or len(argv) < 3:
        print('usage: private.py SPEC -- COMMAND ...', file=sys.stderr)
        return 2
    command = argv[2:]
    try:
        here = os.getcwd()
    except OSError:                             # its folder is gone: nothing is found by a name from it
        here = None
    try:
        enter(spec, spec.get('mode', 'none'))
    except Refused as error:
        print(f'sandbox: could not make the PC of its own ({error}); nothing was run', file=sys.stderr)
        return FAILED
    where = spec.get('cwd') or here
    if where:
        try:
            os.chdir(where)                     # by its name: the folder as the new view has it, read-only or covered
        except OSError as error:
            print(f'sandbox: its working folder {where} is not there in the PC of its own ({error}); '
                  'nothing was run', file=sys.stderr)
            return FAILED
    try:
        os.execvp(command[0], command)
    except OSError as error:
        print(f'sandbox: could not start {command[0]}: {error}', file=sys.stderr)
        return FAILED


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
