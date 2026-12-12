"""What every Python program of a walk loads first: it points the hub file and the light chip's file at the made-up PC.

tools/walk/pc.py puts this folder on PYTHONPATH for every command it runs, so its
sitecustomize.py installs this in each Python of the walk, the app's and the stand-ins'
alike. The same made-up PC is then what each of them sees, from one command to the next.

Why it is safe. It does one kind of thing: it turns the code away from the PC and toward
a folder. It never gives the code a way to a real node, a real service or a real file of
the owner's, and nothing here opens one:

- the Linux door (orchestratorgb/devices/linkhub.py, LinuxDoor) is told that what a PC says of itself,
  what runs on it, its nodes and its units are the made-up PC's folders, and its one call
  that opens a node gives a made-up hub (tools/walk/madeup.py) or refuses. A path that is
  not the made-up hub's own node is "no such file". There is no branch that opens a node
  of /dev;
- a lock the door takes on its node is taken on the made-up node's own file, so that two
  programs of a walk never hold one hub, as two programs never hold a real one;
- the board light chip's file (orchestratorgb/devices/it8297.py) finds its chip by the made-up
  /sys as it finds a real one, and its one opening of a node of /dev gives the made-up chip
  (tools/walk/madeup.py, Chip) where that is the made-up chip's node, or refuses; its feature
  reports go to that chip, and a GET of one stalls, as on the real chip. Every other file it
  opens (the /sys it looks in) is opened as ever.

It does this where the file is loaded, not where it is imported: `python3 -m
orchestratorgb.devices.linkhub` runs that file as the program itself, under another name than the one an
import gives it, and both must see the same PC. So the file is compiled here with
one call added in front of its `if __name__ == '__main__'` line, which hands this
module what the file defined. No file under orchestratorgb/ is changed, on disk or in git.

What it leaves alone is everything else: /sys and the processor's name are the made-up
PC's because tools/walk/inside.py binds them there, for every program and not only for
Python, and a walk's /dev has no node of the PC at all (tools/verify/sandbox/private.py).
"""
import ast
import importlib.abc
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import shutil
import sys
import types

HERE = Path(__file__).resolve().parent
WATCHED = {'orchestratorgb.devices.linkhub': '_door', 'orchestratorgb.devices.it8297': '_chip'}
FOLDER = None               # the made-up PC's folder, once install() was told it
_LOCKS = {}                 # a door's own end -> (the node's file held for its lock, who opened it)
_flock = None               # fcntl.flock as it was before install(): Linux's own, loaded there
_MADEUP = None


def madeup():
    """tools/walk/madeup.py, loaded by its place and not by a name on the path."""
    global _MADEUP
    if _MADEUP is None:
        spec = importlib.util.spec_from_file_location('walk_madeup', HERE.parent / 'madeup.py')
        _MADEUP = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_MADEUP)
    return _MADEUP


def _main_guard(node):
    return (isinstance(node, ast.If) and isinstance(node.test, ast.Compare) and isinstance(node.test.left, ast.Name)
            and node.test.left.id == '__name__' and len(node.test.comparators) == 1
            and isinstance(node.test.comparators[0], ast.Constant) and node.test.comparators[0].value == '__main__')


class _Loader(importlib.machinery.SourceFileLoader):
    """A watched file's own loader, with one line more: after() is called with what the
    file defined, before its `if __name__ == '__main__'` (or at its end)."""

    def get_code(self, fullname):
        path = self.get_filename(fullname)
        tree = ast.parse(self.get_data(path), path)
        call = ast.parse("__import__('walk_inside').after(globals())").body[0]
        at = next((index for index, node in enumerate(tree.body) if _main_guard(node)), len(tree.body))
        tree.body.insert(at, call)
        return compile(ast.fix_missing_locations(tree), path, 'exec', dont_inherit=True)


class _Finder(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path, target=None):
        if FOLDER is None or name not in WATCHED:
            return None
        spec = importlib.machinery.PathFinder.find_spec(name, path, target)
        if spec is not None and type(spec.loader) is importlib.machinery.SourceFileLoader:
            spec.loader = _Loader(spec.loader.name, spec.loader.path)
        return spec


def install(folder):
    """From here on this program sees the made-up PC in `folder`."""
    global FOLDER, _flock
    import fcntl                # Linux's own, as all of this is: the file still loads without it
    FOLDER = Path(folder)
    if not any(isinstance(finder, _Finder) for finder in sys.meta_path):
        sys.meta_path.insert(0, _Finder())
    if _flock is None:
        _flock = fcntl.flock
    fcntl.flock = _lock
    _sweep()


def uninstall():
    """For a test: this program sees the PC it runs on again. A file that was already
    loaded keeps what it was told."""
    global FOLDER
    FOLDER = None
    sys.meta_path[:] = [finder for finder in sys.meta_path if not isinstance(finder, _Finder)]
    if _flock is not None:
        import fcntl
        fcntl.flock = _flock
    for fd in list(_LOCKS):
        _released(fd)


def after(space):
    """A watched file has defined all it has: `space` is its globals."""
    if FOLDER is None:
        return
    spec = space.get('__spec__')
    patch = WATCHED.get(getattr(spec, 'name', None) or space.get('__name__'))
    if patch:
        globals()[patch](space)


# The door -----------------------------------------------------------------------------------

def _lock(fd, operation):
    """fcntl.flock, with one difference: a lock on a made-up hub's end is taken on the
    node's own file, which every program of the walk shares."""
    held = _LOCKS.get(fd if isinstance(fd, int) else fd.fileno())
    return _flock(held[0] if held else fd, operation)


def _mine():
    return FOLDER / 'pc' / 'proc' / str(os.getpid())


def _holds(fd, node, flags):
    """Say in the made-up PC's own /proc that this program has the node open, as a real PC
    says it of any program: the door asks there who else holds a hub."""
    mine = _mine()
    (mine / 'fd').mkdir(parents=True, exist_ok=True)
    (mine / 'fdinfo').mkdir(exist_ok=True)
    (mine / 'walk').touch()
    for name in ('comm', 'cmdline'):
        try:
            (mine / name).write_bytes(Path(f'/proc/self/{name}').read_bytes())
        except OSError:
            (mine / name).write_bytes(b'python3\n' if name == 'comm' else b'python3\0')
    link = mine / 'fd' / str(fd)
    if link.is_symlink():
        link.unlink()
    os.symlink(node, link)
    (mine / 'fdinfo' / str(fd)).write_text(f'pos:\t0\nflags:\t0{flags | 0o100000:o}\nmnt_id:\t26\nino:\t614\n')


def _released(fd, owner=None):
    """The program has closed its end `fd`: its lock goes, and its line in the made-up
    /proc. `owner`: asked by the thread behind an end, which lets go only what is its own."""
    held = _LOCKS.get(fd)
    if held is None or (owner is not None and held[1] is not owner):
        return
    del _LOCKS[fd]
    try:
        os.close(held[0])
    except OSError:
        pass
    mine = _mine()
    for each in (mine / 'fd' / str(fd), mine / 'fdinfo' / str(fd)):
        try:
            each.unlink()
        except OSError:
            pass
    try:
        if not any((mine / 'fd').iterdir()):
            shutil.rmtree(mine, ignore_errors=True)
    except OSError:
        pass


def _sweep():
    """Take away what programs that are gone left in the made-up /proc: one that was killed
    could not say that it let the hub go."""
    try:
        entries = list((FOLDER / 'pc' / 'proc').iterdir())
    except OSError:
        return
    for entry in entries:
        if entry.name.isdigit() and (entry / 'walk').exists():
            try:
                os.kill(int(entry.name), 0)
                gone = int(entry.name) == os.getpid()      # this program has only just begun: the folder is an older one's
            except ProcessLookupError:
                gone = True
            except OSError:
                gone = False
            if gone:
                shutil.rmtree(entry, ignore_errors=True)


def _door(space):
    """Point a hub file's Linux door at the made-up PC."""
    made, door = FOLDER / 'pc', space['LinuxDoor']
    door.SYS, door.PROC, door.DEV, door.UNITS = str(made / 'sys'), str(made / 'proc'), str(made / 'dev'), (str(made / 'units'),)
    link = types.SimpleNamespace(**{name: value for name, value in space.items() if not name.startswith('__')})

    def open_node(path, flags):
        node = str(madeup().node_of(FOLDER))
        if os.fspath(path) != node:
            raise FileNotFoundError(2, os.strerror(2), os.fspath(path))
        if not madeup().may_open(madeup().read(FOLDER)):     # asked each time: the person may have put a rule in place since
            raise PermissionError(13, os.strerror(13), node)
        listen = flags & os.O_ACCMODE == os.O_RDONLY
        opened = madeup().Node(madeup().Hub(FOLDER, link), gone=lambda fd: _released(fd, opened))
        fd = opened.open(listen)
        if not listen:
            _LOCKS[fd] = (os.open(node, os.O_RDWR), opened)
            _holds(fd, node, flags)
        return fd

    close = door.close

    def closed(self):
        fd = self._fd
        close(self)
        if fd is not None:
            _released(fd)

    door._open, door.close = staticmethod(open_node), closed


# The board's light chip ---------------------------------------------------------------------

def _chip(space):
    """Point the light chip's file at the made-up PC's chip: its `open` and its `fcntl`, both the
    file's own names, so that what it does is what it does on a real PC."""
    import builtins
    node = '/dev/' + madeup().chip_node(FOLDER).name
    real = builtins.open

    class Opened:
        """The chip's node as the file holds it: what it writes goes to the made-up chip."""

        def __init__(self):
            self.chip = madeup().Chip(FOLDER)

        def close(self):
            self.chip = None

    def opening(path, *args, **kwargs):
        path = os.fspath(path)
        if path == node and madeup().read(FOLDER).get('chain'):
            if not madeup().may_open(madeup().read(FOLDER)):     # asked each time: the person may have put a rule in place since
                raise PermissionError(13, os.strerror(13), path)
            return Opened()
        if path.startswith('/dev/'):
            raise FileNotFoundError(2, os.strerror(2), path)
        return real(path, *args, **kwargs)

    class Ioctl:
        """fcntl.ioctl for the chip's node alone: a SET is handed to the chip, a GET stalls."""

        @staticmethod
        def ioctl(fd, request, buffer, mutate=True):
            if not isinstance(fd, Opened) or fd.chip is None:
                raise OSError(9, os.strerror(9))
            if request == space['HIDIOCSFEATURE']:
                fd.chip.feature(bytes(buffer))
                return 0
            raise OSError(32, os.strerror(32))
    space['open'], space['fcntl'] = opening, Ioctl
