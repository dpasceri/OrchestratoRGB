"""The walk's own layer inside the sandbox's PC of its own: the made-up PC's /sys, and its
processor's name, for every program and not only for Python.

    python3 -I tools/walk/inside.py MADE LOCK -- COMMAND ...

(LOCK: the number of the open file pc.py holds its lock on while the PC is switched on;
it is let go here, as soon as the PC can be found by the next command.)

Started by tools/walk/pc.py as the first thing inside the PC that
tools/verify/sandbox/private.py makes (its own network, a /dev with no device, the
owner's folders covered, the home and the checkout read-only). That PC still has the real
/sys and the real /proc/cpuinfo to read, and the real PC's own lists of what is installed
on it. Here they are covered, in one more namespace of this user's own: every pair in
MADE/covers.json (tools/walk/madeup.py writes it, `covers`) is bound, a folder or a file
of the made-up PC over the real one. Then this becomes COMMAND as the plain user, with no
power over what was made.

So nothing a walk runs can read which devices the real PC has, or which lighting
programs: a program that looks in /sys finds the made-up PC, whose /sys has no memory
bus, no graphics card and no sensor in it; /etc/udev/rules.d holds the made-up PC's own
rules and no others; the hub service's unit, folder, user and package are there only on
a made-up PC that has a hub service.

It imports nothing of the project and nothing outside the standard library, and runs
with python -I. When what it needs cannot be made it says why and runs nothing (exit 125).
"""
import ctypes
import json
import os
import sys

MS_BIND, MS_REC = 4096, 16384
FAILED = 125


def _mount(source, target, flags):
    libc = ctypes.CDLL(None, use_errno=True)
    libc.mount.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_ulong, ctypes.c_char_p]
    if libc.mount(os.fsencode(source), os.fsencode(target), None, flags, None) != 0:
        raise OSError(f'{source} over {target}: {os.strerror(ctypes.get_errno())}')


def _write(path, text):
    fd = os.open(path, os.O_WRONLY)
    try:
        os.write(fd, text.encode())
    finally:
        os.close(fd)


def cover(made):
    uid, gid = os.getuid(), os.getgid()
    os.unshare(os.CLONE_NEWUSER | os.CLONE_NEWNS)
    _write('/proc/self/setgroups', 'deny')
    _write('/proc/self/uid_map', f'0 {uid} 1\n')
    _write('/proc/self/gid_map', f'0 {gid} 1\n')
    with open(os.path.join(made, 'covers.json'), encoding='utf-8') as file:
        covers = json.load(file)
    for source, target in covers:
        source = os.path.join(made, source)
        if os.path.isdir(source) and os.path.isdir(target):
            _mount(source, target, MS_BIND | MS_REC)
        elif os.path.isfile(source) and os.path.isfile(target):
            _mount(source, target, MS_BIND)
    os.unshare(os.CLONE_NEWUSER)                    # the plain user again: nothing made above can be undone from here on
    _write('/proc/self/uid_map', f'{uid} 0 1\n')
    _write('/proc/self/gid_map', f'{gid} 0 1\n')


def main(argv):
    if len(argv) < 4 or argv[2] != '--' or not argv[1].isdigit():
        print('usage: inside.py MADE LOCK -- COMMAND ...', file=sys.stderr)
        return 2
    made, lock, command = argv[0], int(argv[1]), argv[3:]
    try:
        cover(made)
        if not os.path.isfile('/sys/.walk-pc'):
            raise OSError('/sys is not the made-up one')
    except (OSError, AttributeError) as error:
        print(f"walk: the made-up PC's /sys could not be put in place ({error}); nothing was run", file=sys.stderr)
        return FAILED
    try:
        os.close(lock)                              # the PC can be found now: the next command may look for it
    except OSError:
        pass
    try:
        os.execvp(command[0], command)
    except OSError as error:
        print(f'walk: could not start {command[0]}: {error.strerror or error}', file=sys.stderr)
        return 127


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
