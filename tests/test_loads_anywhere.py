"""Every file of the app, and every test file, loads on a machine that is not
this PC (docs/MULTI_MACHINE.md, "The app loads on any machine": devices load only where they are).

Another machine may run Windows, whose Python has none of what is taken away
here: fcntl and termios, the names below, and Linux's own libraries
(libEGL.so.1, libgbm.so.1). Each module is loaded in a Python of its own,
started fresh, with those gone before anything is imported, so no module
leans on another having been loaded first.

A device's file must load anywhere; only opening the device may need the
device and its system. So what only Linux has is imported where it is used
once, as a lock is taken (app.py, screensaver/tools.py); at the top inside a
guard where it is used again and again (every write of deck.py, it8297.py and
ram.py, the screen saver's lock in screensaver/control.py); and a flag or a
library is looked for once, taking what the system has (sysfs.py,
screensaver/control.py, screensaver/gl.py).

This is this PC with those parts taken away, not Windows: it catches a file
that needs them to load. What a file does when it runs is the other tests'
business."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]

# What Python on Windows lacks and this code reaches for when it runs.
GONE_MODULES = ('fcntl', 'termios')
GONE_NAMES = {
    'os': ('O_CLOEXEC', 'O_NONBLOCK', 'getuid'),
    'select': ('poll', 'POLLIN'),
    'socket': ('AF_UNIX', 'SOCK_CLOEXEC', 'SOCK_NONBLOCK'),
    'time': ('CLOCK_BOOTTIME', 'clock_gettime_ns'),
    'mmap': ('MAP_PRIVATE', 'PROT_READ'),
}

# The files not loaded here, each with the reason.
NOT_LOADED = {
    'orchestratorgb.__main__': ('it is `python3 -m orchestratorgb` itself: loading it starts the app. '
                        'The one file it loads, orchestratorgb.engine.app, is loaded here.'),
}

# Run first in every child: takes away what is above, then puts the folders on the path.
STAND_IN = r'''
import ctypes, importlib, os, sys
for gone in {modules!r}:
    sys.modules[gone] = None                       # its import fails, as where it does not exist
for module, names in {names!r}.items():
    module = importlib.import_module(module)
    for gone in names:
        if hasattr(module, gone):
            delattr(module, gone)
_open = ctypes.CDLL.__init__


def _refuse(self, name, *args, **kwargs):
    """No library of Linux's own opens (libEGL.so.1, libc.so.6, ...)."""
    base = os.path.basename(os.fspath(name)) if isinstance(name, (str, os.PathLike)) else ''
    if base.endswith('.so') or '.so.' in base:
        raise OSError(base + ': no such library on this machine')
    _open(self, name, *args, **kwargs)


ctypes.CDLL.__init__ = _refuse
sys.path[:0] = {paths!r}
'''

CHECK = r'''
import ctypes, os, select, socket, time
for gone in ('fcntl', 'termios'):
    try:
        __import__(gone)
    except ImportError:
        pass
    else:
        raise SystemExit(gone + ' still imports')
for module, names in {names!r}.items():
    for gone in names:
        if hasattr(sys.modules[module], gone):
            raise SystemExit(module + '.' + gone + ' is still there')
try:
    ctypes.CDLL('libc.so.6')
except OSError:
    pass
else:
    raise SystemExit('a Linux library still opens')
print('taken away')
'''


def stand_in(paths):
    return STAND_IN.format(modules=GONE_MODULES, names=GONE_NAMES, paths=[str(p) for p in paths])


def load(name, paths):
    """Import one module in a fresh Python with the parts above taken away:
    (exit code, what it said)."""
    code = stand_in(paths) + f'importlib.import_module({name!r})\n'
    done = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True,
                          errors='replace', timeout=180)
    return done.returncode, (done.stdout + done.stderr).strip()


def app_modules():
    """Every module under orchestratorgb/, by its dotted name."""
    names = []
    for path in sorted((ROOT / 'orchestratorgb').rglob('*.py')):
        parts = list(path.relative_to(ROOT).with_suffix('').parts)
        if parts[-1] == '__init__':
            parts.pop()
        names.append('.'.join(parts))
    return names


def the_tests():
    """Every tests/test_*.py, by the name unittest loads it under."""
    return [path.stem for path in sorted((ROOT / 'tests').glob('test_*.py'))]


def load_all(names, paths):
    """{name: (exit code, what it said)}, a few at a time."""
    with ThreadPoolExecutor(max_workers=max(1, min(8, os.cpu_count() or 1))) as pool:
        return dict(zip(names, pool.map(lambda name: load(name, paths), names)))


class LoadsAnywhereTests(unittest.TestCase):
    def test_the_stand_in_takes_them_away(self):
        code = stand_in([ROOT]) + CHECK.format(names=GONE_NAMES)
        done = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True,
                              errors='replace', timeout=60)
        self.assertEqual((done.returncode, done.stdout.strip()), (0, 'taken away'), done.stderr)

    def test_every_file_of_the_app_loads(self):
        names = [name for name in app_modules() if name not in NOT_LOADED]
        for wanted in ('orchestratorgb', 'orchestratorgb.engine.app', 'orchestratorgb.engine.engine', 'orchestratorgb.screensaver'):     # the search found the files
            self.assertIn(wanted, names)
        for name, (code, said) in load_all(names, [ROOT]).items():
            with self.subTest(module=name):
                self.assertEqual(code, 0, f'{name} does not load without what only Linux has:\n{said}')

    def test_every_test_file_loads(self):
        names = the_tests()
        self.assertIn('test_loads_anywhere', names)
        for name, (code, said) in load_all(names, [ROOT / 'tests', ROOT]).items():
            with self.subTest(module=name):
                self.assertEqual(code, 0, f'tests/{name}.py does not load without what only Linux has:\n{said}')

    def test_each_file_not_loaded_is_there_and_says_why(self):
        names = app_modules()
        for name, why in NOT_LOADED.items():
            with self.subTest(module=name):
                self.assertIn(name, names)
                self.assertGreater(len(why), 20)


if __name__ == '__main__':
    unittest.main()
