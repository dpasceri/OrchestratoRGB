#!/usr/bin/env python3
"""A made-up PC to walk SETUP.md on, end to end: one prefix in front of every command.

    python3 tools/walk/pc.py PCFOLDER --make [--cooler] [--unknown] [--keyboard] [--service] [--rule] [--plug]
    python3 tools/walk/pc.py PCFOLDER -- COMMAND ...

    python3 tools/walk/pc.py PCFOLDER --person [FACT]     what only the person does: done (no FACT: the list)
    python3 tools/walk/pc.py PCFOLDER --seen              what the hub was last sent, in plain words
    python3 tools/walk/pc.py PCFOLDER --asked             what sudo and the like were asked on this PC
    python3 tools/walk/pc.py PCFOLDER --off               stop everything that still runs in this PC

`--make` makes the PC once, in a folder of its own outside the home folder and the
checkout: an iCUE LINK hub with four fans and no liquid cooler, no hub service, and a user
who may not open the hub yet. `--cooler` adds a liquid cooler, `--unknown` a thing of a
kind no table has, `--keyboard` a GALLEON keyboard (by its ids; nothing is behind them),
`--service` a hub service that runs and starts with the PC, and with `--rule` the app's
one rule (deploy/install-hardware.sh's) is in place from the start, so the user may open
the hub. `--plug` makes a PC with no hub at all: its fans are chained on the second plug
of the board's light chip (the IT8297, by its USB ids), three of them, which nothing on the
PC can see; `--seen` says what they show.

Every COMMAND then sees that PC and no other (docs/WALK.md says how far that
goes, and what is not faithful):

- it runs in the test sandbox's PC of its own (tools/verify/sandbox/private.py): a
  network with nothing in it but its own loopback, a /dev with no device, the owner's
  folders covered, the home folder and the checkout read-only. Where the machine allows
  less than all of that, nothing is run;
- its home is PCFOLDER/home and stays between commands; /sys is the made-up PC's, and
  where the real PC would give its own lighting programs away (its udev rules, its
  units, /opt, its users and packages) the made-up PC's own stands (tools/walk/inside.py);
- a command started while another still runs joins the same PC: the app in one
  terminal answers curl in the next, as on a real PC. When nothing of it runs any more
  the PC is off, and the next command switches it on again, its folders as they were;
- every Python in it is pointed at the made-up hub (tools/walk/site/walk_inside.py);
- systemctl --user, journalctl, sudo and udevadm are stand-ins (tools/walk/bin): the
  first two start, stop and read what a unit file names, as programs of this PC; the
  other two run nothing, write down what they were asked and say it is the person's.
  ps, pgrep and pidof list this PC's own programs, and kill reaches no other;
- it runs under a memory cap of its own (3G, by systemd-run), where there is one.

It proves the page's words and their order. It never proves a real hub.
"""
import json
import os
from pathlib import Path
import shlex
import shutil
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIVATE = ROOT / 'tools' / 'verify' / 'sandbox' / 'private.py'
INSIDE, BIN, SITE = HERE / 'inside.py', HERE / 'bin', HERE / 'site'
STANDINS = ('systemctl', 'journalctl', 'sudo', 'udevadm', 'ps', 'pgrep', 'pidof', 'kill')
MAKES = ('--cooler', '--unknown', '--keyboard', '--service', '--rule', '--plug')
KEEP = ('LANG', 'LANGUAGE', 'TZ', 'USER', 'LOGNAME', 'SHELL', 'TERM')
# A walk's /proc is the real PC's (all but the processor's name), so these would list the
# real PC's programs as if they ran on the made-up one. They say no, with the way that works.
REAL_PROC = dict.fromkeys(('top', 'htop'), "it would list the real PC's programs: ps and pgrep list the ones that run here")
CAP = '3G'
NS_GET_USERNS = 0xb701      # ioctl: the user namespace that owns a namespace
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / 'tools' / 'verify')]
import madeup  # noqa: E402


class Refused(Exception):
    """Why nothing was run, in words."""


def _like(folder):
    """The test sandbox's own account of this machine (which of the owner's folders are
    covered, which are read-only), for the folder of a walk in place of a check's."""
    import sandbox

    class Like(sandbox.Run):
        def __init__(self, folder):
            self.root, self.outside = ROOT, dict(os.environ)
            self.real = sandbox.real_places(self.outside)
            self.folder, self.caches, self.cards, self.mode = Path(folder), Path(folder) / 'cache', [], 'full'
            self.mirror = None                  # no PC's own tests run in a walk (sandbox.Run.mirror_of)

    return Like(folder), sandbox


def _place(folder):
    """A PC's folder must lie where a command in the PC can still write: outside the home
    folder and the checkout, which are read-only there, and outside what is covered."""
    folder = Path(folder).resolve()
    for root, why in ((Path.home().resolve(), 'your home folder, which is read-only inside the PC'),
                      (ROOT, 'the checkout, which is read-only inside the PC'),
                      *((Path(each), 'no place for it') for each in ('/run', '/sys', '/proc', '/dev'))):
        if folder == root or root in folder.parents:
            raise Refused(f'{folder} lies in {why}: give a folder of its own, say under /tmp')
    return folder


def make(folder, flags=(), start=True):
    """Make the PC, write the stand-ins that say no, and see that a command starts in it."""
    folder = _place(folder)
    unknown = [flag for flag in flags if flag not in MAKES]
    if unknown:
        raise Refused(f'{unknown[0]} is none of: ' + ' '.join(MAKES))
    pc = madeup.make(folder, **{flag[2:]: flag in flags for flag in MAKES})
    like, sandbox = _like(folder)
    for program, why in {**sandbox.PROGRAMS, **REAL_PROC}.items():
        if program not in STANDINS and not madeup.lighting(program):     # (a lighting program is not on a made-up PC at all)
            shim = folder / 'shims' / program
            said = shlex.quote(f'{program}: not on the made-up PC ({why})')
            shim.write_text(f"#!/bin/sh\nprintf '%s\\n' {said} >&2\nexit 127\n")
            shim.chmod(0o755)
    (folder / 'real-pc.json').write_text(json.dumps(_real()) + '\n')
    if start:
        allowed = like.probe()
        done = subprocess.run([sys.executable, str(HERE / 'pc.py'), str(folder), '--', 'true'], timeout=120) if allowed == 'full' else None
        if done is None or done.returncode != 0:
            shutil.rmtree(folder, ignore_errors=True)
            like.mode = allowed
            raise Refused(f'this machine allows only: {like.describe()}. A walk needs a PC of its own, whole; nothing was made'
                          if allowed != 'full' else 'no command could be started in the made-up PC (see above); nothing was made')
    return pc


def environment(folder):
    """What a command of the walk is handed: nothing of the desktop's session, a home and
    folders of the PC's own, the stand-ins first on PATH, and the walk's own
    sitecustomize for every Python."""
    env = {name: value for name, value in os.environ.items() if name in KEEP or name.startswith('LC_')}
    env.update({'HOME': str(folder / 'home'), 'XDG_RUNTIME_DIR': str(folder / 'runtime'), 'TMPDIR': str(folder / 'tmp'),
                'PATH': os.pathsep.join([str(BIN), str(folder / 'shims'), os.environ.get('PATH', os.defpath)]),
                'PYTHONPATH': str(SITE), 'PYTHONPYCACHEPREFIX': str(folder / 'cache' / 'pycache'), 'PYTHONNOUSERSITE': '1',
                'WALK_PC': str(folder)})
    return env


def members(pc):
    """The programs that run in this PC now: those whose /sys is this PC's own made-up one."""
    here, found = os.readlink('/proc/self/ns/net'), []
    for entry in os.listdir('/proc'):
        if not entry.isdigit() or int(entry) == os.getpid():
            continue
        try:
            if os.readlink(f'/proc/{entry}/ns/net') == here:
                continue
            with open(f'/proc/{entry}/root/sys/.walk-pc', encoding='ascii') as file:
                token = file.read().strip()
        except (OSError, ValueError):
            continue
        if token == pc['token']:
            found.append(int(entry))
    return found


def join(pid):
    """Enter the PC that program `pid` is in: its network, its view of the folders, and
    the plain user it runs as there. The namespace that owns the PC's network is entered
    first; from it the others may be."""
    import fcntl                # Linux's own, as all of this is: the file still loads without it
    user, net, mnt = (os.open(f'/proc/{pid}/ns/{each}', os.O_RDONLY) for each in ('user', 'net', 'mnt'))
    owner = fcntl.ioctl(net, NS_GET_USERNS)
    os.setns(owner, os.CLONE_NEWUSER)
    os.setns(net, os.CLONE_NEWNET)
    os.setns(mnt, os.CLONE_NEWNS)
    os.setns(user, os.CLONE_NEWUSER)
    for fd in (user, net, mnt, owner):
        os.close(fd)


def own_home(folder, command, here, say=lambda words: print(words, file=sys.stderr)):
    """COMMAND with the PC's own home in place of the real one. The shell that typed the
    command has already made `~/.local/state/rgb` into a path of the real home, which the
    PC covers; what was meant is the home of the PC the command runs on. Only a word that
    is the real home or begins with one of its dotted folders is changed, never one in the
    checkout or in the folder the command was typed in, and it is said when one was."""
    real, mine = str(Path.home()), str(Path(folder) / 'home')
    kept = [str(ROOT), here]
    changed = [mine + word[len(real):] if (word == real or word.startswith(real + '/.'))
               and not any(word == each or word.startswith(each + '/') for each in kept) else word for word in command]
    for was, now in zip(command, changed):
        if was != now:
            say(f'walk: {was} is the real home; on this PC it is {now}')
    return changed


# What a walk must never change: the real PC's own files of the kind a setup writes. Only
# whether each is there, its size and its time are ever asked, never what is in it.
WATCHED = ('.local/state/rgb/config.json', '.local/state/rgb/build.json', '.local/state/rgb/devices.json',
           '.local/state/rgb/role.json', '.config/systemd/user/rgb-app.service', '.config/systemd/user/rgb-viewer.service')


def _real(home=None):
    seen_now = {}
    for each in WATCHED:
        try:
            found = os.stat(Path(home or Path.home()) / each)
            seen_now[each] = [found.st_mtime_ns, found.st_size]
        except OSError:
            seen_now[each] = None
    return seen_now


def watch(folder, say=print):
    """Say so when a file of the real PC's own setup is not as it was when this PC was made:
    something of the walk was typed without the prefix, or written by a tool that is not in
    the PC. (Or the owner changed it meanwhile: it is theirs.)"""
    try:
        was = json.loads((Path(folder) / 'real-pc.json').read_text())
    except (OSError, ValueError):
        return
    for each, now in _real().items():
        if each in was and was[each] != now:
            say(f'!! ~/{each} on the REAL PC is not as it was when this PC was made. A walk writes nothing there: '
                'was something typed without the prefix, or written by a tool outside the PC?')


def run(folder, command):
    """Become COMMAND in the made-up PC. Comes back only when it could not be started."""
    folder = Path(folder).resolve()
    pc = madeup.read(folder)
    if not command:
        raise Refused('no command: python3 tools/walk/pc.py PCFOLDER -- COMMAND ...')
    if os.environ.get('WALK_CAP') != 'off' and not os.environ.get('WALK_CAPPED') and shutil.which('systemd-run'):
        os.execvpe('systemd-run', ['systemd-run', '--user', '--scope', '-q', '-p', f'MemoryMax={CAP}', '-p', 'MemorySwapMax=0', '--',
                                   sys.executable, str(HERE / 'pc.py'), str(folder), '--', *command], dict(os.environ, WALK_CAPPED='1'))
    env, here = environment(folder), os.getcwd()
    command = own_home(folder, command, here)
    # One command at a time looks whether the PC is on and, when it is not, switches it on:
    # two started in the same moment would else each make a PC of their own, and the app in
    # the one would never answer curl in the other. The lock is let go by whoever switches
    # the PC on, once it can be found (inside.py), or here, as soon as it was found.
    import fcntl
    lock = os.open(folder / 'pc.lock', os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(lock, fcntl.LOCK_EX)
    running = members(pc)
    if running:
        os.close(lock)
        try:
            join(running[0])
            os.chdir(here)
        except OSError as error:
            raise Refused(f'the PC that already runs could not be joined ({error.strerror or error}); nothing was run') from None
        try:
            os.execvpe(command[0], command, env)
        except OSError as error:
            print(f'walk: could not start {command[0]}: {error.strerror or error}', file=sys.stderr)
            return 127
    madeup.lay(folder, pc)                          # the folders as the facts have them, before the PC is switched on
    like, _ = _like(folder)
    spec = dict(like.spec(folder), lock=None, cards=[], cwd=here)
    os.set_inheritable(lock, True)
    os.execvpe(sys.executable, [sys.executable, '-I', str(PRIVATE), json.dumps(spec), '--',
                                sys.executable, '-I', str(INSIDE), str(folder / 'pc'), str(lock), '--', *command], env)


def _alive(pid):
    try:
        with open(f'/proc/{pid}/stat') as file:
            return file.read().rsplit(')', 1)[1].split()[0] != 'Z'
    except (OSError, IndexError):
        return False


def off(folder, say=print, patience=25.0):
    """Stop everything that still runs in this PC: asked to end first, so that the app
    hands its hub back, and ended outright after `patience` seconds."""
    running = members(madeup.read(folder))
    for pid in running:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    end = time.monotonic() + patience
    while any(_alive(pid) for pid in running) and time.monotonic() < end:
        time.sleep(0.2)
    stubborn = [pid for pid in running if _alive(pid)]
    for pid in stubborn:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    say(f'{len(running)} program{"" if len(running) == 1 else "s"} ran in this PC and '
        + ('none does now' if running else 'the PC was off already')
        + (f' ({len(stubborn)} had to be ended outright)' if stubborn else ''))
    return 0


def seen(folder, say=print):
    from orchestratorgb.map import kinds, machine
    from orchestratorgb.devices import linkhub
    for line in madeup.seen(folder, link=linkhub, kinds=kinds, machine=machine):
        say(line)
    for log, whose in (('hub.log', "The hub's log"), ('chip.log', "The light chip's log")):
        try:
            last = (Path(folder) / log).read_text(encoding='utf-8').splitlines()[-6:]
        except OSError:
            last = []
        if last:
            say('')
            say(f"{whose}, its last lines ({log} in the PC's folder has them all):")
            for line in last:
                say('  ' + line)
    watch(folder, say)
    return 0


def asked(folder, say=print):
    try:
        text = (Path(folder) / 'asked-of-root.log').read_text(encoding='utf-8')
    except OSError:
        text = ''
    say(text.rstrip() or 'Nothing was asked of sudo or udevadm on this PC.')
    watch(folder, say)
    return 0


def person(folder, fact, say=print):
    if fact is None:
        pc = madeup.read(folder)
        say('What only the person does on this PC, and says done with --person FACT:')
        for name, what in madeup.FACTS.items():
            say(f'  {name:<24} {what}')
        say(f"As it stands: the user {'may' if madeup.may_open(pc) else 'may not'} open the hub; "
            f"a hub service {'runs' if pc['service'] else 'does not run'}; the rule for the other devices is "
            f"{'in place' if pc['hardware_rule'] else 'not in place'}.")
        return asked(folder, say)
    say(madeup.person(folder, fact))
    watch(folder, say)
    return 0


def main(argv):
    if len(argv) < 2 or argv[0].startswith('-'):
        print(__doc__.strip())
        return 2
    folder, what, rest = argv[0], argv[1], argv[2:]
    try:
        if what == '--':
            return run(folder, rest)
        if what == '--make':
            pc = make(folder, rest)
            on = ', '.join(f'channel {channel}: kind {kind[0]}' for channel, kind in pc['hub'].items())
            chained = ', '.join(f'{madeup.plug_name(number)}: {lights} lights, {size} mm' for number, (lights, size) in enumerate(pc['chain'], 1))
            print(f"Made: a PC in {Path(folder).resolve()}. "
                  + (f'On its hub: {on}. ' if pc['hub'] else f"No hub; on the second plug of the board's light chip: {chained}. ")
                  + f"The user {'may' if madeup.may_open(pc) else 'may not yet'} open the {'hub' if pc['hub'] else 'chip'}; "
                  f"a hub service {'runs' if pc['service'] else 'does not run'}.")
            print(f'Every command of the walk: python3 {HERE / "pc.py"} {Path(folder).resolve()} -- COMMAND ...')
            return 0
        if what == '--person' and len(rest) <= 1:
            return person(folder, rest[0] if rest else None)
        if what == '--seen' and not rest:
            return seen(folder)
        if what == '--asked' and not rest:
            return asked(folder)
        if what == '--off' and not rest:
            return off(folder)
    except (Refused, madeup.Wrong) as error:
        print(f'walk: {error}', file=sys.stderr)
        return 2
    print(__doc__.strip())
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
