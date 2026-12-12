"""Where a file of the app is, in a tree laid out either way.

The app's code was given a folder for each kind of thing, a step at a time (moves.toml beside
this file says what went where), and its folder may come to carry the project's name. The
checks compare an older tree with a newer one, so they read the app in both: they name a file
or a module as it was before the moves, and ask here where it is in the tree in hand.

    package(root)            the app's folder in the tree at root: 'ledlab' or 'orchestratorgb'
    path(root, 'ledlab/engine.py')
                             where that file (or folder) is in that tree now, from its root,
                             or None where the tree has none
    module(root, 'engine')   the dotted name a Python with root on its path imports it by
                             ('ledlab.engine' before the moves, 'ledlab.engine.engine' after)
    names('ledlab/ram.py')   every path that file has had, before and after: for matching a
                             change's paths against rules written in either
    vendor(path)             whether a path is in a folder of code not written for this project

Nothing here imports the app or opens a file of it: a file is found by whether it is there.
"""
import functools
from pathlib import Path
import tomllib

HERE = Path(__file__).resolve().parent
PACKAGES = ('ledlab', 'orchestratorgb')     # the app's folder: the name it had first, then the project's
FIRST = PACKAGES[0] + '/'


@functools.cache
def moves():
    """Each move as (from, to), in the order they were made, both under the app's first name."""
    data = tomllib.loads((HERE / 'moves.toml').read_text(encoding='utf-8'))
    return tuple((move['from'], move['to']) for move in data.get('moved', ()))


def _first(path):
    """`path` with the app's folder under its first name, so that it can be read against moves.toml."""
    for name in PACKAGES[1:]:
        if path == name or path.startswith(name + '/'):
            return PACKAGES[0] + path[len(name):]
    return path


def _step(path, pairs):
    """Where one move takes `path`, or None: a file named outright, or a file or folder under a
    folder that moved whole."""
    for old, new in pairs:
        if path == old:
            return new
        if old.endswith('/') and path.startswith(old):
            return new + path[len(old):]
    return None


def later(path):
    """The names `path` came to have after it, oldest first."""
    seen, out, at = {path}, [], _first(path)
    while True:
        at = _step(at, moves())
        if at is None or at in seen:
            return out
        seen.add(at)
        out.append(at)


def earlier(path):
    """The names `path` had before it, newest first."""
    back = tuple((new, old) for old, new in reversed(moves()))
    seen, out, at = {path}, [], _first(path)
    while True:
        at = _step(at, back)
        if at is None or at in seen:
            return out
        seen.add(at)
        out.append(at)


def names(path):
    """Every path the file at `path` has had or came to have, `path` itself first, each also
    under the project's name for the app's folder."""
    out = []
    for each in (path, _first(path), *earlier(path), *later(path)):
        for name in (each, *(other + each[len(PACKAGES[0]):] for other in PACKAGES[1:] if each.startswith(FIRST))):
            if name not in out:
                out.append(name)
    return out


def package(root):
    """The app's folder in the tree at `root`, or None for a tree that has none (a folder of the
    app's modules laid out flat, as tools/regress.py takes them)."""
    for name in reversed(PACKAGES):
        if (Path(root) / name / '__init__.py').is_file():
            return name
    return None


def _in(root, path):
    """`path` (under the app's first name) as the tree at `root` names it."""
    name = package(root)
    if name and path.startswith(FIRST):
        return name + path[len(PACKAGES[0]):]
    return path


def path(root, old):
    """Where the file or folder that was `old` is in the tree at `root`, from that root: the
    newest of its names the tree has. None when the tree has none of them."""
    for each in (*reversed(later(old)), _first(old), *earlier(old)):
        here = _in(root, each)
        if (Path(root) / here.rstrip('/')).exists():
            return here
    return None


def module(root, name):
    """The dotted name of the app's module `name` (as it was named before the moves: 'engine',
    'rig_ember', 'pad_keys.ember', 'screensaver.scenes.firefly') in the tree at `root`, or None
    when the tree has no such module. A module is a file, or a folder with __init__.py. A
    module written after the moves has no name from before them: it is the one file of its
    name in a folder of the app's folder (`lt100` is orchestratorgb/devices/lt100.py)."""
    base = PACKAGES[0] + '/' + name.replace('.', '/')
    for file in (base + '.py', base + '/__init__.py'):
        found = path(root, file)
        if found is not None and found.endswith('.py'):
            dotted = found[:-len('.py')].replace('/', '.')
            return dotted[:-len('.__init__')] if dotted.endswith('.__init__') else dotted
    folder = package(root)
    if folder is not None and '.' not in name:
        found = sorted(Path(root, folder).glob(f'*/{name}.py'))
        if len(found) == 1:
            return f'{folder}.{found[0].parent.name}.{name}'
    return None


VENDOR = ('ledlab/vendor/', 'ledlab/page/vendor/', 'orchestratorgb/page/vendor/')


def vendor(path):
    """Whether `path` is in the folder of code that was not written for this project (three.js):
    ledlab/vendor/ before the app's code had folders, the page's vendor/ after. Only those: a
    key file in another folder named vendor is the project's to stop."""
    return path.startswith(VENDOR)
