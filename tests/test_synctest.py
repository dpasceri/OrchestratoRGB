"""The device-sync timing harness (tools/synctest/harness.py) runs the real engine
beside the live app, so it opens nothing of this PC's: no device, none of the app's
or the hub service's ports, no launcher: a harness that opens a real device takes it
from the live app, and one that opened the real headset stand and mouse pad once took
the pad from the live app on its exit, until that app was restarted (AGENTS.md).

The harness is run here as it is run by hand, in a Python of its own with a guard
put in first: whatever would reach a device, a port or a launcher is refused and
said instead. The stand's and the pad's own drivers are refused at their first
step, before they look for their device, so what is plugged in does not matter.
The deck stays out (--no-deck): with it the harness first waits for the deck's key
pictures and screens to be drawn, tens of seconds with nothing kept from before."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / 'tools' / 'synctest' / 'harness.py'

# Run first in the harness's own process, then the harness itself, as `python3 harness.py ...`.
GUARD = r'''
import builtins, fnmatch, io, os, runpy, socket, subprocess, sys

NODES = ('/dev/hidraw*', '/dev/i2c-*', '/dev/bus/usb/*')
PORTS = {27600, 27602, 27003, 6743, 27004}     # the app, the viewer, the hub service's REST, light socket, Time Warp door
LAUNCHERS = {'systemd-run', 'systemctl', 'gdbus'}     # the deck's launchers, the screen saver's, the monitor's switch


def refuse(what, error=PermissionError):
    sys.stderr.write(f'refused: {what}\n')
    sys.stderr.flush()
    raise error(f'refused by the test: {what}')


def device(path):
    if not isinstance(path, int):
        path = os.path.abspath(os.fsdecode(path))
        if path.startswith('/dev/'):
            for name in (path, os.path.realpath(path)):
                if any(fnmatch.fnmatch(name, node) for node in NODES):
                    refuse(f'open {name}')


def opening(real):
    def guarded(path, *args, **kwargs):
        device(path)
        return real(path, *args, **kwargs)
    return guarded


os.open = opening(os.open)
builtins.open = io.open = opening(io.open)

for name in ('connect', 'connect_ex'):
    def guarded(self, address, real=getattr(socket.socket, name)):
        if self.family in (socket.AF_INET, socket.AF_INET6) and address[1] in PORTS:
            refuse(f'connect {address[0]}:{address[1]}', ConnectionRefusedError)
        return real(self, address)
    setattr(socket.socket, name, guarded)

starting = subprocess.Popen.__init__


def popen(self, args, *more, **kwargs):
    words = os.fsdecode(args).split() if isinstance(args, (str, bytes, os.PathLike)) else list(args)
    for program in (kwargs.get('executable'), words[0] if words else None):
        if program is not None and os.path.basename(os.fsdecode(program)) in LAUNCHERS:
            refuse(f'run {program}')
    starting(self, args, *more, **kwargs)


subprocess.Popen.__init__ = popen

from orchestratorgb.devices import lt100, mm700, nightsword, st100


def stand():
    refuse("the headset stand's own driver (st100.find_node)")


def pad(cls):
    refuse("the mousepad's own driver (mm700.MM700.find)")


def mouse(cls):
    refuse("the mouse's own driver (nightsword.Nightsword.find)")


def towers(cls):
    refuse("the light towers' own driver (lt100.LT100.find)")


st100.find_node, mm700.MM700.find, nightsword.Nightsword.find = stand, classmethod(pad), classmethod(mouse)
lt100.LT100.find = classmethod(towers)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name='__main__')
'''


@unittest.skipUnless(sys.platform.startswith('linux'),
                     'the harness reads /proc and the clock ticks only Linux has; it is run on this PC')
class OpensNothingTests(unittest.TestCase):
    def test_a_run_reaches_no_device_port_or_launcher_and_still_has_the_stand_pad_and_door(self):
        with tempfile.TemporaryDirectory() as folder:
            places = {name: Path(folder) / name for name in ('tmp', 'state', 'run', 'cache')}
            for place in places.values():
                place.mkdir(mode=0o700)
            env = dict(os.environ, TMPDIR=str(places['tmp']), XDG_STATE_HOME=str(places['state']),
                       XDG_RUNTIME_DIR=str(places['run']), XDG_CACHE_HOME=str(places['cache']))
            done = subprocess.run([sys.executable, '-c', GUARD, str(HARNESS), '--seconds', '0.5', '--no-deck'],
                                  cwd=ROOT, env=env, capture_output=True, text=True, errors='replace', timeout=300)
        refused = sorted({line[len('refused: '):] for line in done.stderr.splitlines() if line.startswith('refused: ')})
        self.assertEqual(refused, [], 'the harness reached this PC\'s own devices or services')
        self.assertEqual(done.returncode, 0, done.stderr[-3000:])
        self.assertNotIn('Exception in thread', done.stderr)        # no thread of it died on the way
        # the engine had all three, faked: none of them missing or dropped
        for missing in ('headset-stand: absent', 'headset-stand dropped', 'mousepad: absent', 'mousepad dropped',
                        'light-towers: absent', 'light-towers dropped', 'time warp: not sent'):
            self.assertNotIn(missing, done.stdout)
        self.assertIn('fan_fps', done.stdout)       # and it said what it measured


if __name__ == '__main__':
    unittest.main()
