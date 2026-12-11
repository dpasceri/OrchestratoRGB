"""The picture tools' two programs, in a folder of the project's own.

tools/twin.py and tools/verify/page.py draw the 3D page in Chromium, driven by playwright-core
under node, and take both from `pictures` in the PC's own folder (beside config.json, so it
follows XDG_STATE_HOME and --state-dir) and nowhere else: `node_modules/playwright-core`, the
library at VERSION, and `browsers`, where it keeps its Chromium. Where one is missing they say
so and draw nothing; nothing fills the folder by itself. `python3 -m orchestratorgb.pc.pictures` says
whether both are there; `python3 -m orchestratorgb.pc.pictures install` puts them there (it downloads two
programs; the setup runs it at its step 1, without a question). It fetches playwright-core from npm's registry over https, checks
the registry's own sha512 for it (INTEGRITY) before anything is unpacked, unpacks plain files
and folders only, nothing outside, into a new folder moved into place once whole (it needs no
other package), then runs playwright-core's own installer under node for its Chromium. What is
there and right is left alone. The tools draw on Linux, so only Linux's Chromium is looked for.
"""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request

from . import config

VERSION = '1.62.1'
TARBALL = f'https://registry.npmjs.org/playwright-core/-/playwright-core-{VERSION}.tgz'
# The registry's own sha512 of that tarball (`dist.integrity` of registry.npmjs.org/playwright-core/1.62.1).
INTEGRITY = 'sha512-wPYSwEBJY9GHraISXqyqtx0na0LpO3XEX7jNDhntbex7tzUS7kLnZsOlFruFJB4Hi/rhDMjXGqHewDZ68nYZVw=='
MOST = 32 * 1024 * 1024         # bytes: the tarball is a few; more than this is not it
PROGRAMS = {'x86_64': ('chrome-linux64', 'chrome'), 'aarch64': ('chrome-linux', 'chrome')}     # Chromium in its build's folder
COMMAND = 'python3 -m orchestratorgb.pc.pictures install'
NO_NODE = "node is not on the PATH, and the tools run under it: install Node.js 20 or newer (nodejs.org, or the system's own packages)."


class Refused(ValueError):
    """What install would not do; str() says why."""


def spot(folder=None):
    """The folder the two programs are kept in: `pictures` in the PC's own folder (`folder`
    where another is named)."""
    return config.config_file(folder).parent / 'pictures'


def package(folder):
    """(name, version) of the package in `folder`, from its package.json; (None, None) for none."""
    try:
        said = json.loads((Path(folder) / 'package.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None, None
    return (said.get('name'), said.get('version')) if type(said) is dict else (None, None)


class Spot:
    """What the folder holds: `playwright` (the library's folder) and `chromium` (the program)
    as paths, None for one that is not there whole; `node` the node on the PATH, or None."""

    def __init__(self, folder, node, playwright, chromium):
        self.folder, self.node, self.playwright, self.chromium = folder, node, playwright, chromium

    @property
    def whole(self):
        return bool(self.node and self.playwright and self.chromium)

    def words(self):
        if self.whole:
            return f'The picture tools draw with playwright-core {VERSION} and its Chromium, both in {self.folder}.'
        lines = [f'The picture tools keep their two programs in {self.folder}.',
                 *([] if self.playwright else [f'playwright-core {VERSION} is not there.']),
                 *([] if self.chromium else ['Its Chromium is not there.']), *([] if self.node else [NO_NODE])]
        if not (self.playwright and self.chromium):
            lines.append(f'{COMMAND} puts them there. It downloads two programs, playwright-core from npm\'s registry '
                         "and Chromium from Playwright's own servers, about 420 MB once unpacked: the setup runs it at its step 1.")
        return '\n'.join(lines)


def look(folder=None):
    """What the folder holds now (a Spot). Only read."""
    where = spot(folder)
    library = where / 'node_modules' / 'playwright-core'
    playwright = str(library) if package(library) == ('playwright-core', VERSION) else None
    chromium = None
    try:
        build = next(one['revision'] for one in json.loads((library / 'browsers.json').read_text(encoding='utf-8'))['browsers']
                     if one.get('name') == 'chromium')
        home = where / 'browsers' / f'chromium-{build}'
        program = home.joinpath(*PROGRAMS[platform.machine()])
        if playwright and (home / 'INSTALLATION_COMPLETE').is_file() and program.is_file() and os.access(program, os.X_OK):
            chromium = str(program)
    except (OSError, ValueError, KeyError, TypeError, StopIteration):
        pass
    return Spot(where, shutil.which('node'), playwright, chromium)


def fetch(url):
    """The bytes at `url`, over https, at most MOST of them."""
    if not url.startswith('https://'):
        raise Refused(f'{url} is not fetched: only https is')
    with urllib.request.urlopen(url, timeout=120) as answer:
        data = answer.read(MOST + 1)
    if len(data) > MOST:
        raise Refused(f'{url} is larger than {MOST} bytes, which playwright-core is not: nothing was unpacked')
    return data


def unpack(data, into):
    """npm's tarball `data` into the empty folder `into`, its `package/` taken off. Every entry is
    looked at first: one that is not a plain file or folder (a link, a device), or whose name is
    absolute, has a `..` in it or is not under `package/`, refuses the whole tarball."""
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as tar:
        entries = tar.getmembers()
        for entry in entries:
            parts = PurePosixPath(entry.name).parts
            if not (entry.isfile() or entry.isdir()) or entry.name.startswith('/') or '..' in parts or parts[:1] != ('package',):
                raise Refused(f'the tarball holds {entry.name!r}, which is no plain file or folder of the package: nothing was unpacked')
        kept = [entry for entry in entries if len(PurePosixPath(entry.name).parts) > 1]     # all but `package` itself
        for entry in kept:
            entry.name = str(PurePosixPath(*PurePosixPath(entry.name).parts[1:]))
        # tarfile's own filter as well, on a Python that has it (3.11.4 and newer): every entry was looked at above
        tar.extractall(into, members=kept, **({'filter': 'data'} if hasattr(tarfile, 'data_filter') else {}))


def install(folder=None, fetch=fetch, run=subprocess.run, say=print):
    """Put playwright-core VERSION and its Chromium in the folder (see the top of this file).
    0 when both are there at the end."""
    where = spot(folder)
    node = shutil.which('node')
    if node is None:
        say(NO_NODE + ' Nothing was fetched.')
        return 1
    say(f"This puts the picture tools' two programs in {where}:\n  playwright-core {VERSION}, from {TARBALL} (about 3 MB, "
        f"13 MB once unpacked), checked against the registry's sha512 for it\n  the Chromium build it was made for, with ffmpeg, "
        f"from Playwright's own servers by playwright-core's own installer (about 410 MB once unpacked)")
    library = where / 'node_modules' / 'playwright-core'
    if package(library) == ('playwright-core', VERSION):
        say(f'playwright-core {VERSION} is there already.')
    else:
        data = fetch(TARBALL)
        if 'sha512-' + base64.b64encode(hashlib.sha512(data).digest()).decode('ascii') != INTEGRITY:
            raise Refused(f'what {TARBALL} gave is not the playwright-core {VERSION} the registry vouches for (its sha512 differs): '
                          'nothing was unpacked')
        library.parent.mkdir(parents=True, exist_ok=True)
        new = Path(tempfile.mkdtemp(prefix='.playwright-core-', dir=library.parent))
        try:
            unpack(data, new)
            if package(new) != ('playwright-core', VERSION):
                raise Refused(f'the tarball is not playwright-core {VERSION}: nothing was put in place')
            if library.exists():
                shutil.rmtree(library)          # another version: the new one is whole and checked by now
            os.replace(new, library)
        finally:
            shutil.rmtree(new, ignore_errors=True)
        say(f'playwright-core {VERSION}: fetched, its sha512 right, unpacked into {library}.')
    if look(folder).chromium:
        say('Its Chromium is there already.')
    else:
        done = run([node, str(library / 'cli.js'), 'install', '--no-shell', 'chromium'],
                   env=dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(where / 'browsers')))
        if done.returncode:
            say(f"playwright-core's installer ended with {done.returncode}.")
    found = look(folder)
    say(found.words())
    return 0 if found.whole else 1


def main(argv=None, say=print):
    parser = argparse.ArgumentParser(prog='python3 -m orchestratorgb.pc.pictures', description=__doc__.split('\n')[0])
    parser.add_argument('what', nargs='?', choices=('install',), help='install: put the two programs in their folder')
    parser.add_argument('--json', action='store_true', help='the two paths as JSON, as the tools read them')
    parser.add_argument('--state-dir', type=Path, help="another folder than this PC's own")
    args = parser.parse_args(argv)
    if args.what == 'install':
        try:
            return install(args.state_dir, say=say)
        except (Refused, OSError, tarfile.TarError) as error:
            say(f'not installed: {error}')
            return 1
    found = look(args.state_dir)
    say(json.dumps({'whole': found.whole, 'playwright': found.playwright, 'chromium': found.chromium, 'words': found.words()})
        if args.json else found.words())
    return 0 if found.whole else 1


if __name__ == '__main__':
    raise SystemExit(main())
