"""The stand-ins a walk puts first on PATH: systemctl --user, journalctl, sudo, udevadm, and
ps, pgrep, pidof and kill.

tools/walk/bin has one small file for each name; what each does is here. They only ever
run inside a walk's made-up PC (WALK_PC names its folder) and refuse anywhere else.

    systemctl --user ...    starts, stops, switches on and off what a unit file in
                            ~/.config/systemd/user names, as a program of the made-up PC
                            that goes on running when the command has ended, and says
                            whether it runs. What it keeps is in the PC's systemd folder.
                            Without --user it is the system's own and so the person's.
    journalctl --user -u    the last lines such a program wrote.
    sudo, udevadm           run nothing. Each writes down what it was asked, in
                            asked-of-root.log in the PC's folder, and says that the line is
                            the person's to run in a terminal of their own.
    ps, pgrep, pidof        list the programs that run in this made-up PC and no others: a
                            walk's /proc is the real PC's, and the real ones would list the
                            real PC's programs as if they ran here. Each prints a number and
                            a command line; ps takes any words and prints the same list.
    kill                    signals a program of this made-up PC, and refuses any other
                            number: a program of the real PC is never reached through it.

Not systemd: a unit's WorkingDirectory, ExecStart and Environment lines are all that is
read (%h is the home folder), a program that ends is not started again, and nothing
starts at a sign-in, because nobody signs in to a PC that does not exist.
"""
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess
import sys
import time

STOP_WAITS = 25.0           # seconds a program is given to end when it is stopped (the unit's own TimeoutStopSec is 20)


def folder():
    """The made-up PC's folder, or None when this is no walk."""
    named = os.environ.get('WALK_PC')
    return Path(named) if named and (Path(named) / 'pc.json').is_file() else None


def _no_walk(name):
    print(f'{name}: this is the stand-in of tools/walk, and no made-up PC is named here (WALK_PC); nothing was done', file=sys.stderr)
    return 1


def _note(pc, name, argv):
    with open(pc / 'asked-of-root.log', 'a', encoding='utf-8') as log:
        log.write(f"{time.strftime('%H:%M:%S')}  in {os.getcwd()}:  {name} {shlex.join(argv)}\n")


def sudo(argv, name='sudo'):
    pc = folder()
    if pc is None:
        return _no_walk(name)
    _note(pc, name, argv)
    print(f"{name}: this line is the person's to run, in a terminal of their own. Nothing was run. "
          f'(It is written down for them: {name} {shlex.join(argv)})', file=sys.stderr)
    return 1


def udevadm(argv):
    return sudo(argv, 'udevadm')


# systemctl --user -----------------------------------------------------------------------------

def _units():
    return Path(os.environ['HOME']) / '.config' / 'systemd' / 'user'


def _pid(kept, name):
    """The program a unit runs now, or None."""
    try:
        pid = int((kept / f'{name}.pid').read_text())
        with open(f'/proc/{pid}/stat') as file:
            return None if file.read().rsplit(')', 1)[1].split()[0] == 'Z' else pid
    except (OSError, ValueError, IndexError):
        return None


def _start(kept, name):
    if _pid(kept, name):
        return 0
    try:
        unit = (_units() / f'{name}.service').read_text()
    except OSError:
        print(f'Failed to start {name}.service: Unit {name}.service not found.', file=sys.stderr)
        return 5
    home = os.environ['HOME']
    sub = lambda text: text.replace('%h', home).replace('%%', '%')
    where, run = re.search(r'^WorkingDirectory=(.*)$', unit, re.M), re.search(r'^ExecStart=(.*)$', unit, re.M)
    if run is None:
        print(f'Failed to start {name}.service: Unit {name}.service has no ExecStart.', file=sys.stderr)
        return 1
    env = dict(os.environ)
    for line in re.findall(r'^Environment=(.*)$', unit, re.M):
        key, _, value = sub(line).partition('=')
        env[key] = value
    with open(kept / f'{name}.log', 'ab') as out:
        out.write(f"-- {time.strftime('%Y-%m-%d %H:%M:%S')} started {name}.service --\n".encode())
        out.flush()
        child = subprocess.Popen(shlex.split(sub(run[1])), cwd=sub(where[1]) if where else None, env=env,
                                 stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True)
    (kept / f'{name}.pid').write_text(str(child.pid))
    return 0


def _stop(kept, name):
    pid = _pid(kept, name)
    if pid:
        os.kill(pid, signal.SIGTERM)
        end = time.monotonic() + STOP_WAITS
        while _pid(kept, name) and time.monotonic() < end:
            time.sleep(0.1)
        if _pid(kept, name):
            os.kill(pid, signal.SIGKILL)
    try:
        (kept / f'{name}.pid').unlink()
    except OSError:
        pass
    return 0


def systemctl(argv):
    pc = folder()
    if pc is None:
        return _no_walk('systemctl')
    if '--version' in argv:
        print("systemd 0 (tools/walk: the made-up PC's stand-in for systemctl --user)")
        return 0
    if '--user' not in argv:
        return sudo(argv, 'systemctl')
    kept = pc / 'systemd'
    kept.mkdir(exist_ok=True)
    now = '--now' in argv
    words = [word for word in argv if not word.startswith('-')]
    if not words:
        print('systemctl: the stand-in knows: start stop restart enable disable is-active is-enabled status daemon-reload', file=sys.stderr)
        return 1
    verb, names = words[0], [word.removesuffix('.service') for word in words[1:]]
    there = lambda name: (_units() / f'{name}.service').is_file()
    on = lambda name: (kept / f'{name}.enabled').exists()
    if verb == 'daemon-reload':
        return 0
    if verb == 'is-active':
        alive = [bool(_pid(kept, name)) for name in names]
        print('\n'.join('active' if each else 'inactive' for each in alive))
        return 0 if alive and all(alive) else 3
    if verb == 'is-enabled':
        print('\n'.join('enabled' if on(name) else 'disabled' if there(name) else 'not-found' for name in names))
        return 0 if names and all(on(name) for name in names) else 1
    if verb == 'status':
        for name in names:
            pid = _pid(kept, name)
            print(f'{name}.service\n     Loaded: ' + (f"loaded ({_units() / (name + '.service')}; {'enabled' if on(name) else 'disabled'})"
                                                      if there(name) else 'not-found')
                  + '\n     Active: ' + (f'active (running), process {pid}' if pid else 'inactive (dead)'))
        return 0 if names and all(_pid(kept, name) for name in names) else 3
    if verb in ('enable', 'disable', 'start', 'stop', 'restart'):
        code = 0
        for name in names:
            if verb == 'enable':
                if not there(name):
                    print(f'Failed to enable unit: Unit {name}.service does not exist', file=sys.stderr)
                    return 1
                (kept / f'{name}.enabled').touch()
            elif verb == 'disable':
                try:
                    (kept / f'{name}.enabled').unlink()
                except OSError:
                    pass
            if verb in ('stop', 'restart') or (verb == 'disable' and now):
                _stop(kept, name)
            if verb in ('start', 'restart') or (verb == 'enable' and now):
                code = _start(kept, name) or code
        return code
    print(f'systemctl: the stand-in does not know {verb}', file=sys.stderr)
    return 1


def journalctl(argv):
    pc = folder()
    if pc is None:
        return _no_walk('journalctl')
    unit, lines, at = None, 10 if '-f' in argv else None, 0
    while at < len(argv):
        word = argv[at]
        if word in ('-u', '--unit', '-n', '--lines') and at + 1 < len(argv):
            if word in ('-u', '--unit'):
                unit = argv[at + 1]
            else:
                lines = int(argv[at + 1]) if argv[at + 1].isdigit() else lines
            at += 1
        elif word.startswith('--unit='):
            unit = word.split('=', 1)[1]
        elif word.startswith('-u') and len(word) > 2:
            unit = word[2:]
        elif word.startswith('-n') and word[2:].isdigit():
            lines = int(word[2:])
        at += 1
    if '--user' not in argv or unit is None:
        print("journalctl: the stand-in reads what a unit of this user's wrote: journalctl --user -u NAME [-n LINES]", file=sys.stderr)
        return 1
    try:
        text = (pc / 'systemd' / f"{unit.removesuffix('.service')}.log").read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        text = []
    print('\n'.join(text[-lines:] if lines else text) if text else '-- No entries --')
    return 0


# ps, pgrep, pidof, kill: this PC's own programs and no others -----------------------------------

def programs():
    """[(number, name, [the words it was started with])] of the programs that run in this
    made-up PC, in the order of their numbers: those in its own network, but for the one
    that asks. A program of the real PC is in another network, and is not listed."""
    try:
        here = os.readlink('/proc/self/ns/net')
    except OSError:
        return []
    found = []
    for entry in os.listdir('/proc'):
        if not entry.isdigit() or int(entry) == os.getpid():
            continue
        try:
            if os.readlink(f'/proc/{entry}/ns/net') != here:
                continue
            with open(f'/proc/{entry}/cmdline', 'rb') as file:
                words = [word.decode(errors='replace') for word in file.read().split(b'\0') if word]
            with open(f'/proc/{entry}/comm') as file:
                name = file.read().strip()
        except OSError:
            continue
        if words:                                   # (one with no words is the kernel's own, or has just gone)
            found.append((int(entry), name, words))
    return sorted(found)


def ps(argv):
    if folder() is None:
        return _no_walk('ps')
    wanted = {int(word) for at, word in enumerate(argv) if word.isdigit() and at and argv[at - 1] in ('-p', '--pid')}
    rows = [row for row in programs() if not wanted or row[0] in wanted]
    print('    PID COMMAND')
    for number, _, words in rows:
        print(f'{number:7} {shlex.join(words)}')
    return 0 if rows or not wanted else 1


def pgrep(argv):
    if folder() is None:
        return _no_walk('pgrep')
    flags = ''.join(word[1:] for word in argv if word.startswith('-') and not word.startswith('--'))
    words = [word for at, word in enumerate(argv) if not word.startswith('-') and not (at and argv[at - 1] in ('-u', '-U', '-G', '-P', '-t'))]
    if len(words) != 1:
        print('pgrep: the stand-in takes one pattern, and of the flags -f (the whole command line), -a and -l (print it), -x (the '
              'whole of it must match)', file=sys.stderr)
        return 2
    try:
        pattern = re.compile(words[0])
    except re.error as error:
        print(f'pgrep: {words[0]!r} is no pattern ({error})', file=sys.stderr)
        return 2
    hits = []
    for number, name, started in programs():
        text = ' '.join(started) if 'f' in flags else name
        if pattern.fullmatch(text) if 'x' in flags else pattern.search(text):
            hits.append(f"{number} {' '.join(started)}" if 'a' in flags else f'{number} {name}' if 'l' in flags else str(number))
    if hits:
        print('\n'.join(hits))
    return 0 if hits else 1


def pidof(argv):
    if folder() is None:
        return _no_walk('pidof')
    names = {word for word in argv if not word.startswith('-')}
    hits = [str(number) for number, name, words in programs() if name in names or os.path.basename(words[0]) in names]
    if hits:
        print(' '.join(hits))
    return 0 if hits else 1


def kill(argv):
    if folder() is None:
        return _no_walk('kill')
    sent, numbers, at = signal.SIGTERM, [], 0
    try:
        while at < len(argv):
            word = argv[at]
            if word in ('-l', '-L'):
                print(' '.join(each.name[3:] for each in signal.Signals))
                return 0
            if word in ('-s', '--signal') and at + 1 < len(argv):
                at += 1
                word = '-' + argv[at]
            if word.startswith('-') and not numbers and word != '--':
                given = word[1:].upper()
                sent = signal.Signals(int(given)) if given.isdigit() else signal.Signals[given if given.startswith('SIG') else 'SIG' + given]
            elif word != '--':
                numbers.append(int(word))
            at += 1
    except (KeyError, ValueError):
        print(f'kill: {argv[at]!r} is neither a signal nor a number of a program', file=sys.stderr)
        return 2
    if not numbers:
        print('kill: which program? kill [-INT | -TERM | -KILL] NUMBER ... (ps and pgrep list the numbers)', file=sys.stderr)
        return 2
    mine, code = {number for number, _, _ in programs()}, 0
    for number in numbers:
        if number not in mine:
            print(f'kill: {number} is no program of this made-up PC; nothing was sent to it (ps lists the ones that run here)', file=sys.stderr)
            code = 1
            continue
        try:
            os.kill(number, sent)
        except OSError as error:
            print(f'kill: {number}: {error.strerror}', file=sys.stderr)
            code = 1
    return code
