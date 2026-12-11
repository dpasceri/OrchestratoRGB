"""The picture tools' own folder for their two programs (orchestratorgb/pc/pictures.py), where a slip
would hurt or mislead: what an empty folder says, what a whole one gives, a tarball the
registry does not vouch for refused before anything is unpacked, one with a link, an absolute
name or a way out refused whole, and a whole one landing in the folder with Chromium asked of
playwright-core's own installer. The tarball, the fetch, node and that installer are made up:
nothing is fetched or started."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

from orchestratorgb.pc import pictures

LINUX = sys.platform.startswith('linux') and platform.machine() in pictures.PROGRAMS
PACKAGE = [('package', 'dir', b''),
           ('package/package.json', 'file', json.dumps({'name': 'playwright-core', 'version': pictures.VERSION}).encode()),
           ('package/browsers.json', 'file', json.dumps({'browsers': [{'name': 'chromium', 'revision': '1200'}]}).encode()),
           ('package/cli.js', 'file', b'// made up\n')]


def tarball(entries):
    """npm's kind of tarball, gzipped, of (name, kind, what) entries: a file's bytes, a link's target."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode='w:gz') as tar:
        for name, kind, what in entries:
            entry = tarfile.TarInfo(name)
            entry.type = {'file': tarfile.REGTYPE, 'dir': tarfile.DIRTYPE, 'link': tarfile.SYMTYPE}[kind]
            entry.mode, entry.size, entry.linkname = 0o755 if kind == 'dir' else 0o644, len(what) if kind == 'file' else 0, what if kind == 'link' else ''
            tar.addfile(entry, io.BytesIO(what) if kind == 'file' else None)
    return out.getvalue()


def vouched(data):
    """The registry's way of saying a tarball's sha512."""
    return 'sha512-' + base64.b64encode(hashlib.sha512(data).digest()).decode('ascii')


@unittest.skipUnless(LINUX, "only Linux's Chromium is looked for: the tools draw on Linux")
class PicturesTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.folder = self.root / 'state'
        self.spot = self.folder / 'pictures'
        node = self.root / 'bin' / 'node'
        node.parent.mkdir()
        node.write_text('#!/bin/sh\nexit 0\n')
        node.chmod(0o755)
        self.enterContext(mock.patch.dict(os.environ, {'PATH': str(node.parent)}))
        self.asked = []

    def chromium(self, marked=True):
        """Chromium build 1200 in the folder, as playwright-core's installer leaves it."""
        home = self.spot / 'browsers' / 'chromium-1200'
        program = home.joinpath(*pictures.PROGRAMS[platform.machine()])
        program.parent.mkdir(parents=True)
        program.write_text('#!/bin/sh\n')
        program.chmod(0o755)
        if marked:
            (home / 'INSTALLATION_COMPLETE').write_text('')
        return program

    def installer(self, command, env=None, **_):
        """playwright-core's installer, made up: it is asked, and leaves Chromium in place."""
        self.asked.append((command, env['PLAYWRIGHT_BROWSERS_PATH']))
        self.chromium()
        return subprocess.CompletedProcess(command, 0)

    def install(self, data):
        said = []
        code = pictures.install(self.folder, fetch=lambda url: self.asked.append(url) or data, run=self.installer, say=said.append)
        return code, '\n'.join(said)

    def test_an_empty_folder_says_where_it_is_and_the_one_command_and_nothing_comes_without_node(self):
        found = pictures.look(self.folder)
        self.assertEqual((found.whole, found.playwright, found.chromium), (False, None, None))
        for words in (str(self.spot), f'playwright-core {pictures.VERSION} is not there', 'python3 -m orchestratorgb.pc.pictures install puts them there',
                      "the setup runs it at its step 1"):
            self.assertIn(words, found.words())
        said = []
        self.assertEqual(pictures.main(['--json', '--state-dir', str(self.folder)], say=said.append), 1)
        self.assertEqual(json.loads(said[0]), {'whole': False, 'playwright': None, 'chromium': None, 'words': found.words()})
        with mock.patch.dict(os.environ, {'PATH': str(self.root / 'nowhere')}):
            self.assertIn('node is not on the PATH', pictures.look(self.folder).words())
            self.assertEqual(self.install(tarball(PACKAGE))[0], 1)
        self.assertEqual(self.asked, [])                                          # nothing fetched, nothing run
        self.assertFalse(self.folder.exists())

    def test_a_whole_folder_gives_its_two_paths_and_a_chromium_half_there_is_none(self):
        library = self.spot / 'node_modules' / 'playwright-core'
        library.mkdir(parents=True)
        for name, kind, what in PACKAGE[1:3]:
            (library / name.split('/')[1]).write_bytes(what)
        program = self.chromium(marked=False)                                    # its download not finished
        self.assertIsNone(pictures.look(self.folder).chromium)
        (program.parents[1] / 'INSTALLATION_COMPLETE').write_text('')
        found = pictures.look(self.folder)
        self.assertEqual((found.whole, found.playwright, found.chromium), (True, str(library), str(program)))
        self.assertEqual(found.words(), f'The picture tools draw with playwright-core {pictures.VERSION} and its Chromium, both in {self.spot}.')

    def test_a_tarball_the_registry_does_not_vouch_for_is_refused_before_anything_is_unpacked(self):
        with mock.patch.object(pictures, 'unpack', side_effect=AssertionError('unpacked')), self.assertRaises(pictures.Refused) as refused:
            self.install(tarball(PACKAGE))                                       # the real pinned sha512 is not a made-up tarball's
        self.assertIn('its sha512 differs', str(refused.exception))
        self.assertEqual(self.asked, [pictures.TARBALL])                          # fetched, and then nothing
        self.assertFalse((self.spot / 'node_modules' / 'playwright-core').exists())

    def test_a_tarball_with_a_link_an_absolute_name_or_a_way_out_is_refused_whole(self):
        for bad in (('package/lib', 'link', '/etc'), ('/x', 'file', b'x'), ('package/../../x', 'file', b'x'), ('elsewhere/x', 'file', b'x')):
            data = tarball(PACKAGE + [bad])
            with self.subTest(bad=bad[0]), mock.patch.object(pictures, 'INTEGRITY', vouched(data)), self.assertRaises(pictures.Refused) as refused:
                self.install(data)
            self.assertIn('nothing was unpacked', str(refused.exception))
            self.assertEqual(sorted(path.name for path in self.root.rglob('*') if path.is_file()), ['node'])     # nothing landed anywhere
        self.assertEqual([one for one in self.asked if type(one) is tuple], [])  # and Chromium was never asked for

    def test_a_whole_tarball_lands_and_chromium_comes_from_playwrights_own_installer_once(self):
        data = tarball(PACKAGE)
        with mock.patch.object(pictures, 'INTEGRITY', vouched(data)):
            code, said = self.install(data)
            self.assertEqual(code, 0, said)
            library = self.spot / 'node_modules' / 'playwright-core'
            self.assertEqual(pictures.package(library), ('playwright-core', pictures.VERSION))
            self.assertEqual(sorted(path.name for path in self.spot.joinpath('node_modules').iterdir()), ['playwright-core'])
            self.assertEqual(self.asked, [pictures.TARBALL, ([str(self.root / 'bin' / 'node'), str(library / 'cli.js'), 'install', '--no-shell',
                                                              'chromium'], str(self.spot / 'browsers'))])
            self.assertTrue(pictures.look(self.folder).whole)
            self.assertIn('fetched, its sha512 right', said)
            self.asked.clear()
            code, said = self.install(data)                                      # again: what is there and right is left alone
        self.assertEqual((code, self.asked), (0, []))
        self.assertIn(f'playwright-core {pictures.VERSION} is there already', said)


if __name__ == '__main__':
    unittest.main()
