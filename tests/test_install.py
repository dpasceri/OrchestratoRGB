"""deploy/install.py: the user services' install, on a made-up PC.

Nothing of a PC is touched: `systemctl --user` is a stand-in that keeps what it was asked
and which service runs, the app's address is answered here, and the unit files, the
desktop entry and the state folder are in a temporary folder.

Held: on a PC whose rgb-app service runs, the install asks and does exactly what it
always did; on a fresh PC it installs; and where the service is not active while
something still answers at the app's address, an app started by hand, it says so and
writes nothing (the wait for the new app would take the old app's answer for it).
"""
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock
import urllib.error

ROOT = Path(__file__).resolve().parents[1]


def load(path=ROOT / 'deploy' / 'install.py', name='deploy_install'):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    path_before = list(sys.path)
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = path_before               # the file puts the checkout on the path for itself
    return module


class MadeUpPC:
    """A PC for the install: which services run and are switched on, whether an app that
    was started by hand runs, and what `systemctl --user` was asked, in order."""

    def __init__(self, install, folder, active=(), enabled=(), by_hand=False, comes_up=True):
        self.install, self.folder = install, Path(folder)
        self.active, self.enabled, self.by_hand, self.comes_up = set(active), set(enabled), by_hand, comes_up
        self.asked, self.health_asked = [], 0

    def systemctl(self, *args, check=True):
        self.asked.append(' '.join(args))
        verb, names = args[0], [arg for arg in args[1:] if not arg.startswith('-')]
        out, code = '', 0
        if verb == 'is-active':
            out, code = ('active', 0) if names[0] in self.active else ('inactive', 3)
        elif verb == 'is-enabled':
            out, code = ('enabled', 0) if names[0] in self.enabled else ('disabled', 1)
        elif verb == 'stop':
            self.active -= set(names)
        elif verb == 'start':
            self.active |= set(names)
        elif verb in ('enable', 'disable'):
            (self.enabled.update if verb == 'enable' else self.enabled.difference_update)(names)
            if '--now' in args:
                (self.active.update if verb == 'enable' else self.active.difference_update)(names)
        if check and code:
            raise self.install.subprocess.CalledProcessError(code, ['systemctl', '--user', *args])
        return types.SimpleNamespace(stdout=out + '\n', returncode=code)

    def urlopen(self, url, timeout=None):
        self.health_asked += 1
        if self.by_hand or ('rgb-app' in self.active and self.comes_up):
            return io.BytesIO(json.dumps({'status': 'ok', 'hardware_enabled': True, 'engine': {'frames': 7}}).encode())
        raise urllib.error.URLError(ConnectionRefusedError(111, 'Connection refused'))

    def run(self):
        """main() on this PC: what it printed, or the exception that ended it."""
        install, home = self.install, self.folder / 'home'
        said = io.StringIO()
        with mock.patch.object(install, 'systemctl', self.systemctl), \
                mock.patch.object(install.urllib.request, 'urlopen', self.urlopen), \
                mock.patch.object(install.time, 'sleep', lambda seconds: None), \
                mock.patch.object(install, 'UNITS', home / '.config/systemd/user'), \
                mock.patch.object(install, 'APPLICATIONS', home / '.local/share/applications'), \
                mock.patch.object(install, 'STATE_DIR', self.folder / 'state'), \
                mock.patch.object(install.Path, 'home', classmethod(lambda cls: home)), \
                mock.patch('sys.stdout', said):
            try:
                install.main()
            except BaseException as error:
                return error
        return said.getvalue()

    def files(self):
        """Every file the install left, by its place in the folder, backups by their kind."""
        found = []
        for path in sorted(self.folder.rglob('*')):
            if path.is_file():
                parts = ['services-*' if part.startswith('services-') else part for part in path.relative_to(self.folder).parts]
                found.append('/'.join(parts))
        return found


QUERIES = ['is-active rgb-app', 'is-enabled rgb-app', 'is-active rgb-viewer', 'is-enabled rgb-viewer']
INSTALLS = ['daemon-reload', 'enable --now rgb-app', 'is-active rgb-app', 'enable --now rgb-viewer']
UNITS = ['home/.config/systemd/user/rgb-app.service', 'home/.config/systemd/user/rgb-viewer.service']
ENTRY = 'home/.local/share/applications/rgb-screensaver.desktop'
SETTINGS = ['state/fan-dial.json', 'state/settings.json']       # made by the look at the saved settings, where there were none


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.install = load()
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def pc(self, **how):
        return MadeUpPC(self.install, self.folder, **how)

    def old_units(self):
        units = self.folder / 'home' / '.config/systemd/user'
        units.mkdir(parents=True)
        for name in self.install.SERVICES:
            (units / f'{name}.service').write_text(f'# the {name} unit that stood before\n')

    def test_where_the_service_runs_it_asks_and_does_what_it_always_did(self):
        # A PC the install has been run on before: the service is active, and what answers is its own app.
        self.old_units()
        pc = self.pc(active={'rgb-app', 'rgb-viewer'}, enabled={'rgb-app', 'rgb-viewer'})
        said = pc.run()
        self.assertIsInstance(said, str, said)
        self.assertIn('RGB app active.', said)
        self.assertEqual(pc.asked, QUERIES + ['stop rgb-viewer', 'stop rgb-app'] + INSTALLS)
        self.assertEqual(pc.health_asked, 1, 'the one question is the wait for the new app: nothing was asked before the stop')
        self.assertEqual(pc.files(), [*UNITS, ENTRY, 'state/backups/services-*/rgb-app.service',
                                      'state/backups/services-*/rgb-viewer.service', 'state/backups/services-*/states.json', *SETTINGS])
        unit = (self.folder / UNITS[0]).read_text()
        self.assertIn(f'WorkingDirectory={ROOT}', unit)
        self.assertNotIn('@PROJECT_ROOT@', unit)
        (kept,) = (self.folder / 'state' / 'backups').iterdir()
        self.assertEqual((kept / 'rgb-app.service').read_text(), '# the rgb-app unit that stood before\n')
        self.assertEqual(json.loads((kept / 'states.json').read_text()),
                         {name: {'active': True, 'enabled': True} for name in self.install.SERVICES})

    def test_on_a_fresh_pc_it_installs_and_waits_for_the_app_it_started(self):
        pc = self.pc()
        said = pc.run()
        self.assertIsInstance(said, str, said)
        self.assertEqual(pc.asked, QUERIES + INSTALLS)
        self.assertEqual(pc.health_asked, 2, 'once before anything, when nothing answered; once for the app it started')
        self.assertEqual(pc.files(), [*UNITS, ENTRY, 'state/backups/services-*/states.json', *SETTINGS])
        self.assertEqual(pc.active, {'rgb-app', 'rgb-viewer'})

    def test_an_app_started_by_hand_that_still_runs_stops_it_before_anything_is_written(self):
        self.old_units()
        pc = self.pc(by_hand=True, enabled={'rgb-app'})
        ended = pc.run()
        self.assertIsInstance(ended, SystemExit)
        self.assertEqual(str(ended), self.install.BY_HAND)
        for words in ('started by hand still runs', 'rgb-app service is not active', 'Stop that app first', 'Nothing was installed'):
            self.assertIn(words, str(ended))
        self.assertEqual(pc.asked, QUERIES, 'it only asked: nothing was stopped, written, reloaded or started')
        self.assertEqual(pc.files(), UNITS, 'the units that stood before, and nothing else: no backup, no desktop entry')
        self.assertEqual((self.folder / UNITS[0]).read_text(), '# the rgb-app unit that stood before\n')
        self.assertEqual((pc.active, pc.enabled), (set(), {'rgb-app'}))

    def test_once_that_app_has_stopped_the_same_install_goes_through(self):
        pc = self.pc(by_hand=True)
        self.assertIsInstance(pc.run(), SystemExit)
        pc.by_hand, pc.asked = False, []
        self.assertIn('RGB app active.', pc.run())
        self.assertEqual(pc.asked, QUERIES + INSTALLS)

    def test_an_app_that_does_not_come_up_is_still_put_back_as_before(self):
        self.old_units()
        pc = self.pc(active={'rgb-app'}, enabled={'rgb-app'}, comes_up=False)
        ended = pc.run()
        self.assertIsInstance(ended, RuntimeError)
        self.assertIn('did not become healthy', str(ended))
        self.assertEqual((self.folder / UNITS[0]).read_text(), '# the rgb-app unit that stood before\n')
        self.assertIn('start rgb-app', pc.asked)
        self.assertEqual(pc.active, {'rgb-app'})

    def test_something_that_answers_with_an_error_answers_and_a_closed_door_does_not(self):
        install = self.install
        refuses = urllib.error.HTTPError(install.HEALTH, 401, 'Unauthorized', {}, io.BytesIO(b''))
        for raised, answered in ((refuses, True), (urllib.error.URLError(ConnectionRefusedError(111, 'refused')), False),
                                 (TimeoutError('timed out'), False)):
            with mock.patch.object(install.urllib.request, 'urlopen', side_effect=raised):
                self.assertIs(install.answers(), answered, raised)
        with mock.patch.object(install.urllib.request, 'urlopen', return_value=io.BytesIO(b'{}')):
            self.assertTrue(install.answers())


if __name__ == '__main__':
    unittest.main()
