"""The docs' claims checked against the tree (tools/verify/docclaims.py): each kind of
claim found in a small made-up doc and held to a small made-up repository, with a git
history of its own, in a temporary folder. Nothing of the real checkout is read."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools' / 'verify'))
import docclaims      # noqa: E402

# The made-up repository: a little of everything a doc names.
FILES = {
    '.gitignore': '__pycache__/\n',
    'ledlab/__init__.py': '',
    'ledlab/__main__.py': 'from .app import main\n\nraise SystemExit(main())\n',
    'ledlab/app.py': textwrap.dedent('''\
        import argparse


        def main(argv=None):
            parser = argparse.ArgumentParser()
            parser.add_argument('--port', type=int, default=27600)
            parser.add_argument('--no-hardware', action='store_true')
            return parser.parse_args(argv)
        '''),
    'ledlab/api.py': textwrap.dedent('''\
        def dispatch(self, method, path, body=None):
            parts = path.strip('/').split('/')
            if method == 'GET':
                if path == '/health':
                    return 200, {}
                if path == '/v1/state':
                    return 200, {}
            elif method == 'PUT':
                if len(parts) == 3 and parts[:2] == ['v1', 'fans']:
                    return 202, {}
            elif method == 'POST' and path == '/v1/deck/press':
                return 200, {}
        '''),
    'ledlab/fan_map.py': textwrap.dedent('''\
        PORT = 27602
        ASSETS = {'/assets/case-view.js': 'case-view.js', '/assets/case-board.js': 'case-board.js',
                  **{f'/assets/three/{name}': name for name in ('three.js',)}}


        class Handler:
            def do_GET(self):
                if self.path == '/case':
                    pass
                elif self.path == '/api/layout':
                    pass
                elif self.path in ASSETS:
                    pass

            def do_POST(self):
                if self.path not in ('/api/press',):
                    pass
        '''),
    'ledlab/kinds.py': textwrap.dedent('''\
        from collections import namedtuple

        Kind = namedtuple('Kind', 'name mark')


        def split_colour(x):
            return x


        def old_split():
            return None


        class Mapper:
            LIMIT = 3

            def __init__(self):
                self.playing = None

            def order(self):
                return self.LIMIT
        '''),
    'ledlab/board.py': "SAVED = 'case-old.json'\n\n\ndef claim():\n    return None\n",
    'ledlab/machine.py': textwrap.dedent('''\
        import argparse


        def main(argv=None):
            parser = argparse.ArgumentParser()
            parser.add_argument('--folder')
            kind = parser.add_subparsers(dest='what', required=True)
            kind.add_parser('show')
            setting = kind.add_parser('set')
            setting.add_argument('device')
            test = kind.add_parser('test')
            test.add_argument('--minutes', type=float)
            return parser.parse_args(argv)
        '''),
    'ledlab/gone.py': 'GONE = 1\n',
    'ledlab/screensaver/__init__.py': '',
    'ledlab/screensaver/control.py': "UNIT = 'rgb-screensaver'\n",
    'ledlab/screensaver/__main__.py': textwrap.dedent('''\
        import argparse


        def main(argv=None):
            parser = argparse.ArgumentParser()
            commands = parser.add_subparsers(dest='command')

            def offscreen(name):
                sub = commands.add_parser(name)
                sub.add_argument('scene')
                sub.add_argument('--out')
                return sub
            shots = offscreen('shots')
            shots.add_argument('--at')
            strip = offscreen('strip')
            strip.add_argument('--frames', type=int)
            return parser.parse_args(argv)
        '''),
    'ledlab/case-views.js': 'export const APART = 60;\nexport function viewFor(name) { return name; }\n'
                            'const THINGS = {keyboard: 1};\n',
    'ledlab/case-board.js': 'export function buildBoard() { const sockets = {}; return {sockets}; }\n',
    'ledlab/galleon-keymap.json': '{}\n',
    'tools/twin.py': textwrap.dedent('''\
        import argparse


        def main(argv=None):
            parser = argparse.ArgumentParser()
            commands = parser.add_subparsers(dest='command', required=True)
            commands.add_parser('map')
            looking = commands.add_parser('look')
            looking.add_argument('painting')
            looking.add_argument('--out', required=True)
            return parser.parse_args(argv)
        '''),
    'tools/rig.py': "import sys\n\nJSON = '--json' in sys.argv\n",
    'tests/test_thing.py': 'import unittest\n\n\nclass ThingTests(unittest.TestCase):\n'
                           '    def test_one(self):\n        pass\n',
    'tests/test_page.mjs': "import test from 'node:test';\n",
    'deploy/rgb-app.service': '[Service]\nExecStart=python3 -m ledlab\n\n[Install]\nWantedBy=default.target\n',
    'deploy/install.sh': '#!/bin/sh\n',
    'ledlab/linkhub.py': "# a hub service on this PC, or one set to start: the app takes no hub while it stands\n"
                         "SERVICE = 'OpenLinkHub.service'\n",
    'ledlab/state.py': "LIGHTS = ('case-strip', 'keyboard')\nSCHEMA = 'rgb-fan-map-layout-v1'\n",
    'tools/windows/program-load.ps1': "param(\n    [int]$Seconds = 300,\n    [string]$Match = 'corsair',\n"
                                      "    [string]$Line = ''\n)\n",
    'tools/windows/allow-beat.ps1': 'param(\n    [Parameter(Mandatory = $true)][string]$Leader,\n    [switch]$Show\n)\n'
                                    '$address = $null\n',
    'tools/windows/card_numbers.py': textwrap.dedent('''\
        import argparse


        def main(argv=None):
            parser = argparse.ArgumentParser()
            parser.add_argument('--names')
            return parser.parse_args(argv)
        '''),
    # the judge's own files are not the code: names only they have pass for nothing
    'tests/test_docclaims.py': "FIXTURE = 'OnlyInTheJudgesTests'\n",
    'tools/verify/checklist.toml': "why = 'only_in_checklist'\n",
    'tools/verify/live.py': "def only_in_live():\n    return None\n",
    'docs/OTHER.md': '# Other\n\n## The map over the line\n\nText.\n\n**A bold lead.** More.\n\n'
                     '- The list lead: words.\n',
}


# git's settings kept away from the person's own, and fixed dates: a commit's name is then the
# same on every run (a made-up repository whose hashes changed from run to run made a test
# fail now and then, when a hash's first seven digits held no letter)
ENV = {'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1',
       'GIT_AUTHOR_DATE': '2026-11-16T12:00:00+00:00', 'GIT_COMMITTER_DATE': '2026-11-16T12:00:00+00:00'}


def git(root, *args):
    return subprocess.run(['git', '-C', str(root), '-c', 'user.name=t', '-c', 'user.email=t@example.invalid',
                           '-c', 'commit.gpgsign=false', *args], check=True, capture_output=True, text=True).stdout


def short(full, least=7):
    """The shortest start of a commit's name, of `least` hex digits or more, that a doc may give."""
    return next(full[:n] for n in range(least, 41) if docclaims._is_hash(full[:n]))


def make_repository(root, history=True):
    for path, text in FILES.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)
    git(root, 'init', '-q', '-b', 'main')
    git(root, 'add', '-A')
    git(root, 'commit', '-qm', 'one')
    first = git(root, 'rev-parse', 'HEAD').strip()
    if history:
        # the second commit drops a function and a file, as the code moves on
        kinds = root / 'ledlab/kinds.py'
        kinds.write_text(kinds.read_text().replace('def old_split():\n    return None\n\n\n', ''))
        board = root / 'ledlab/board.py'
        board.write_text(board.read_text().replace('case-old.json', 'case-new.json'))
        (root / 'ledlab/gone.py').unlink()
        git(root, 'branch', 'feature/x')
        git(root, 'add', '-A')
        git(root, 'commit', '-qm', 'two')
    return first


class Repository(unittest.TestCase):
    """A made-up repository for the whole class, with its git's and the cache's
    settings kept away from the person's own."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.root = Path(cls.folder.name) / 'repo'
        cls.root.mkdir()
        cls.environ = mock.patch.dict(os.environ, {'DOCCLAIMS_CACHE': str(Path(cls.folder.name) / 'cache'), **ENV})
        cls.environ.start()
        cls.first = make_repository(cls.root)
        # a history long enough to be the project's own, not a copy's few commits
        for n in range(docclaims.COPY_COMMITS):
            git(cls.root, 'commit', '-q', '--allow-empty', '-m', f'more {n}')

    @classmethod
    def tearDownClass(cls):
        cls.environ.stop()
        cls.folder.cleanup()

    def scan(self, text, name='docs/t.md'):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text))
        self.addCleanup(path.unlink)
        return docclaims.scan(self.root, [name])

    def stale(self, report):
        return {f['claim']: f['problem'] for f in report.findings}

    def skipped(self, report):
        return {s['claim']: s['rule'] for s in report.skipped_claims}


class LinksAndSections(Repository):
    def test_a_link_resolves_from_the_docs_own_folder_and_an_anchor_names_a_heading(self):
        report = self.scan('''\
            # Here

            [a](../ledlab/api.py), [b](ledlab/api.py), [c](OTHER.md#the-map-over-the-line),
            [d](OTHER.md#nowhere), [e](#here), [f](missing.md), [g](https://example.org/x).
            ''')
        stale = self.stale(report)
        self.assertEqual(set(stale), {'ledlab/api.py', 'OTHER.md#nowhere', 'missing.md'})
        self.assertIn("from the repository's root", stale['ledlab/api.py'])
        self.assertEqual(self.skipped(report)['https://example.org/x'], 'web')
        self.assertEqual(report.checked['link'], 6)

    def test_a_quoted_section_is_a_heading_or_a_lead_of_the_doc_named(self):
        report = self.scan('''\
            See [OTHER.md](OTHER.md), "The map over the line"; docs/OTHER.md, "A bold lead";
            `docs/OTHER.md`, "The list lead"; and OTHER.md, "Gone heading".
            ''')
        self.assertEqual(set(self.stale(report)), {'OTHER.md, "Gone heading"'})
        self.assertEqual(report.checked['section'], 4)


class Paths(Repository):
    def test_a_path_is_found_from_the_root_the_docs_folder_or_by_its_name(self):
        report = self.scan('''\
            `ledlab/api.py`, `ledlab/api.py:3`, `kinds.py`, `../ledlab/kinds.py`, `tests/test_*.py`,
            `ledlab/<name>.py`, `deploy/`, and in prose ledlab/fan_map.py and THANKS.md.
            Gone: `ledlab/gone.py`, `ledlab/nowhere.py`, `nothing.py`, `nope/<x>/`.
            ''')
        stale = self.stale(report)
        self.assertEqual(set(stale), {'ledlab/gone.py', 'ledlab/nowhere.py', 'nothing.py', 'nope/<x>/', 'THANKS.md'})
        self.assertIn('git had it once', stale['ledlab/gone.py'])
        self.assertNotIn('git had it once', stale['ledlab/nowhere.py'])

    def test_a_pattern_needs_only_its_folder_and_a_file_the_app_writes_is_named_by_the_code(self):
        report = self.scan('A rework goes in `ledlab/<name>_next/`; `rgb-screensaver` names its unit.\n')
        self.assertEqual(self.stale(report), {})
        self.assertEqual(report.checked['path'], 1)


class Commands(Repository):
    def test_a_module_takes_its_own_subcommands_and_flags(self):
        report = self.scan('''\
            `python3 -m ledlab.machine show`, `python3 -m ledlab.machine shwo`,
            `python3 -m ledlab.machine --folder X set A1`, `python3 -m ledlab.machine set --nope`,
            `python3 -m ledlab --no-hardware --port 27601`, `python3 -m ledlab.gone` and `machine set`.
            ''')
        self.assertEqual(set(self.stale(report)), {'python3 -m ledlab.machine shwo',
                                                   'python3 -m ledlab.machine set --nope',
                                                   'python3 -m ledlab.gone'})

    def test_a_flag_one_subcommand_owns_is_wrong_with_another(self):
        report = self.scan('''\
            ```bash
            python3 -m ledlab.screensaver shots ember --at 2 --out DIR     # stills
            python3 -m ledlab.screensaver shots ember --frames 6
            python3 -m ledlab.screensaver strip ember --frames 6 --out DIR
            ```
            ''')
        stale = self.stale(report)
        self.assertEqual(set(stale), {'python3 -m ledlab.screensaver shots --frames'})
        self.assertIn('--frames is for strip, not shots', stale['python3 -m ledlab.screensaver shots --frames'])

    def test_tools_tests_node_and_scripts(self):
        report = self.scan('''\
            `python3 tools/twin.py look PAINT.json --out DIR`, `python3 tools/twin.py lok`,
            `python3 tools/rig.py --json`, `python3 tools/rig.py --xml`, `python3 tools/missing.py`,
            `python3 -m unittest tests.test_thing.ThingTests.test_one`, `tests.test_thing.Missing`,
            `python3 -m unittest discover -s tests`, `node --test tests/*.mjs`,
            `node --test tests/test_gone.mjs`, `bash deploy/install.sh` and `bash deploy/gone.sh`.
            ''')
        self.assertEqual(set(self.stale(report)), {
            'python3 tools/twin.py lok', 'python3 tools/rig.py --xml', 'tools/missing.py',
            'tests.test_thing.Missing', 'tests/test_gone.mjs', 'deploy/gone.sh'})

    def test_a_flag_alone_must_be_one_some_command_takes(self):
        report = self.scan('Use `--no-hardware`, `--port 27601` or `--colour red`.\n')
        self.assertEqual(set(self.stale(report)), {'--colour'})


class Names(Repository):
    def test_a_name_with_its_module_class_or_file(self):
        report = self.scan('''\
            `kinds.split_colour`, `kinds.split_color`, `kinds.Mapper.order`, `kinds.Mapper.nope`,
            `Kind.mark`, `Mapper.LIMIT`, `kinds.playing`, `ledlab.kinds.split_colour()`,
            `board.sockets` (the page's), `board.nothing`, `THINGS.keyboard`,
            `APART` in `case-views.js`, `NOPE` in `case-views.js`, `case-views.js`'s `viewFor`.
            ''')
        self.assertEqual(set(self.stale(report)), {'kinds.split_color', 'kinds.Mapper.nope', 'board.nothing',
                                                   'NOPE in case-views.js'})

    def test_a_library_name_is_skipped(self):
        report = self.scan('`os.O_CLOEXEC` and `socket.AF_UNIX`.\n')
        self.assertEqual(self.stale(report), {})
        self.assertEqual(set(self.skipped(report).values()), {'library'})

    def test_a_word_of_the_code_one_it_lost_and_one_it_never_had(self):
        report = self.scan('`split_colour`, `APART`, `test_one`, `test_thing`, `old_split` and `NeverOurs`.\n')
        stale = self.stale(report)
        self.assertEqual(set(stale), {'old_split'})
        self.assertIn('it once did', stale['old_split'])
        self.assertEqual(self.skipped(report), {'NeverOurs': 'never-ours'})


class Routes(Repository):
    def test_a_route_and_its_method(self):
        report = self.scan('''\
            `GET /v1/state`, `GET /v1/gone`, `PUT /v1/fans/fan-1`, `GET /v1/fans/fan-1`, `/api/layout`,
            `POST /api/press`, `/case`, `assets/three/<Name>.js`, `/api/nope`,
            http://127.0.0.1:27602/case, `127.0.0.1:27003` and `127.0.0.1:27004/strobing`.
            ''')
        stale = self.stale(report)
        self.assertEqual(set(stale), {'GET /v1/gone', 'GET /v1/fans/fan-1', '/api/nope'})
        self.assertIn('for PUT, not GET', stale['GET /v1/fans/fan-1'])
        # a port of the hub service's is another program's: no route on one is this repository's to hold
        self.assertEqual(self.skipped(report)['127.0.0.1:27003'], 'hub-service')
        self.assertEqual(self.skipped(report)['127.0.0.1:27004/strobing'], 'hub-service')
        self.assertEqual(docclaims.HUB_PORTS, {'27003', '6743', '27004'})
        self.assertFalse(set(docclaims.HUB_PORTS) & set(docclaims.PORTS))

    def test_curl_lines_in_a_bash_block(self):
        report = self.scan('''\
            ```bash
            curl -s http://127.0.0.1:27600/v1/state
            curl -s -X PUT http://127.0.0.1:27600/v1/state -d '{}'
            ```
            ''')
        self.assertEqual(set(self.stale(report)), {'PUT http://127.0.0.1:27600/v1/state'})


class UnitsCommitsAndBranches(Repository):
    def test_this_projects_units(self):
        report = self.scan('''\
            `rgb-app.service`, `rgb-screensaver.service`, `rgb-gone.service`,
            `systemctl --user status rgb-app` and `journalctl --user -u rgb-gone`.
            ''')
        self.assertEqual(set(self.stale(report)), {'rgb-gone.service', 'rgb-gone'})

    def test_commits_and_branches_are_looked_up_in_git(self):
        report = self.scan(f'Since `{short(self.first)}` (in prose {short(self.first, 12)}), not `abcdef1`, on `feature/x`.\n')
        self.assertEqual(set(self.stale(report)), {'abcdef1'})
        self.assertEqual(report.checked['commit'], 3)
        self.assertEqual(report.checked['branch'], 1)


class FreshCopy(unittest.TestCase):
    def test_a_copy_without_history_skips_commits_rather_than_calling_them_stale(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ, {'DOCCLAIMS_CACHE': 'off', **ENV}):
            root, history = Path(folder) / 'copy', Path(folder) / 'history'
            root.mkdir()
            history.mkdir()
            make_repository(root, history=False)
            first = make_repository(history)
            (root / 'docs/t.md').write_text(f'Since `abcdef1` and `{short(first)}`; `kinds.split_colour`.\n')
            report = docclaims.scan(root, ['docs/t.md'])
            self.assertEqual(report.findings, [])
            self.assertEqual(report.skipped['no-history'], 2)
            self.assertEqual(report.checked['name'], 1)
            # named, the repository that has the history is looked in
            report = docclaims.scan(root, ['docs/t.md'], history=history)
            self.assertEqual([f['claim'] for f in report.findings], ['abcdef1'])


class Skips(Repository):
    def test_what_is_not_this_repositorys_is_skipped_by_a_named_rule(self):
        report = self.scan('''\
            `~/.local/state/rgb/x.json`, `/opt/OpenLinkHub`, `%LOCALAPPDATA%\\rgb-hardware`, `iCUE.exe`.

            ```json
            {"path": "ledlab/nowhere.py"}
            ```
            ''')
        self.assertEqual(self.stale(report), {})
        self.assertEqual(sorted(self.skipped(report).values()), ['data', 'foreign', 'outside', 'outside', 'windows'])

    def test_a_listed_claim_is_skipped_only_in_the_docs_its_entry_names(self):
        entry = {'claim': 'abcdef1', 'docs': ['docs/listed.md'], 'why': 'a commit of another project'}
        with mock.patch.object(docclaims, 'NOT_OURS', [entry]):
            listed = self.scan('Another project at `abcdef1`.\n', 'docs/listed.md')
            other = self.scan('Another project at `abcdef1`.\n', 'docs/other.md')
        self.assertEqual(self.skipped(listed), {'abcdef1': 'listed'})
        self.assertEqual(set(self.stale(other)), {'abcdef1'})


class HubSource(Repository):
    def test_the_hub_services_own_source_is_another_programs_and_is_skipped_saying_so(self):
        doc = 'The routes are in `src/server/server.go`; `src/server/gone.go`; `setTimeWarp` in `lsh.go`.\n'
        report = self.scan(doc, 'docs/hub1.md')
        self.assertEqual(report.findings, [])
        self.assertEqual(report.skipped['unbuilt'], 3)
        self.assertIn("another program's", docclaims.RULES['unbuilt'])
        # a folder a build fetches a source into is a path like any other: this tree has no script that makes it
        gone = self.scan('It was fetched into `deploy/hub/build/src`.\n', 'docs/hub2.md')
        self.assertEqual(set(self.stale(gone)), {'deploy/hub/build/src'})



class WindowsWay(Repository):
    def test_a_path_of_this_repository_written_the_windows_way_is_checked(self):
        report = self.scan(r"""
            `tools\windows\allow-beat.ps1`, `.\tools\windows\allow-beat.ps1`, `tools\windows\gone.ps1`,
            `.\tools\windows\gone.ps1` and a Windows PC's own `%LOCALAPPDATA%\rgb-hardware`.
            """)
        self.assertEqual(set(self.stale(report)), {r'tools\windows\gone.ps1', r'.\tools\windows\gone.ps1'})
        self.assertEqual(self.skipped(report), {r'%LOCALAPPDATA%\rgb-hardware': 'windows'})


class ScriptsFirst(Repository):
    def test_a_script_followed_by_its_arguments_is_a_command(self):
        report = self.scan(r"""
            `tools/windows/allow-beat.ps1 -Leader <address> -Show`, `tools\windows\allow-beat.ps1 -Address <x>`,
            `tools/windows/card_numbers.py --names i2c`, `card_numbers.py --namez`,
            `sudo deploy/gone/start.sh` and `./tools/gone_tool.py --check`.
            """)
        stale = self.stale(report)
        self.assertEqual(set(stale), {'tools/windows/allow-beat.ps1 -Address', 'python3 tools/windows/card_numbers.py --namez',
                                      'deploy/gone/start.sh', './tools/gone_tool.py'})
        # a parameter is one the script's param(...) block declares: $address is only a variable
        self.assertIn('(it has -leader, -show)', stale['tools/windows/allow-beat.ps1 -Address'])


class FlagsAlone(Repository):
    def test_flags_written_without_their_command(self):
        report = self.scan("""
            `--port 1 --gone 2`, `--no-hardware`, `--port <a spaced value>`, `--colour <a value>`,
            `shots --at 2`, `shots --frames 6`, `shots --gone`, `machine set --nope`, `machine test --minutes 5`,
            `-Show` and `-Gone`.
            """)
        self.assertEqual(set(self.stale(report)), {'--gone', '--colour', 'shots --frames', 'shots --gone',
                                                   'machine set --nope', '-Gone'})

    def test_the_commands_of_an_indented_code_block(self):
        report = self.scan('Run:\n\n    python3 -m ledlab.machine shwo\n    python3 -m ledlab.machine show\n\nDone.\n')
        self.assertEqual(set(self.stale(report)), {'python3 -m ledlab.machine shwo'})
        self.assertEqual(self.stale(report)['python3 -m ledlab.machine shwo'][:31], 'ledlab/machine.py has no subcom')


class Patterns(Repository):
    def test_a_glob_or_a_placeholder_with_more_after_it_must_match_something(self):
        report = self.scan("""
            Gone: `ledlab/gone_*.py`, `node --test tests/gone_*.mjs`, `ledlab/<name>/gone.py`, `ledlab/rig_<theme>.py`.
            There: `ledlab/<name>_next/` (a folder there only while a scene is reworked), `ledlab/*.py`, `tests/*.mjs`,
            `ledlab/<name>/control.py`.
            """)
        self.assertEqual(set(self.stale(report)), {'ledlab/gone_*.py', 'tests/gone_*.mjs', 'ledlab/<name>/gone.py',
                                                   'ledlab/rig_<theme>.py'})


class Units(Repository):
    def test_a_unit_is_one_the_code_names_as_a_unit_not_any_word_of_it(self):
        report = self.scan("""
            `case-strip.service`, `systemctl --user restart case-strip`, `rgb-fan.service`;
            `OpenLinkHub.service`, `rgb-app.service`, `rgb-screensaver.service`.
            """)
        # case-strip is a light's name in the code, and rgb-fan only a part of rgb-fan-map-layout-v1
        self.assertEqual(set(self.stale(report)), {'case-strip.service', 'case-strip', 'rgb-fan.service'})


class FileNames(Repository):
    def test_a_file_name_is_not_the_tail_of_a_longer_one(self):
        report = self.scan('`board.js` and `views.js`, though the code has `case-board.js`; the tail `-board.js`.\n')
        self.assertEqual(set(self.stale(report)), {'board.js', 'views.js'})


class Landed(Repository):
    def test_a_commit_counts_only_on_main_or_a_remote_branch(self):
        root = self.root
        git(root, 'checkout', '-q', '-b', 'shared')
        git(root, 'commit', '-q', '--allow-empty', '-m', 'on a remote branch')
        pushed = git(root, 'rev-parse', 'HEAD').strip()
        git(root, 'update-ref', 'refs/remotes/origin/shared', pushed)
        git(root, 'checkout', '-q', '-b', 'agent/x')
        git(root, 'commit', '-q', '--allow-empty', '-m', "an agent's own")
        own = git(root, 'rev-parse', 'HEAD').strip()
        git(root, 'commit', '-q', '--allow-empty', '-m', 'replaced next')
        replaced = git(root, 'rev-parse', 'HEAD').strip()
        git(root, 'commit', '-q', '--amend', '--allow-empty', '-m', 'the amended one')
        git(root, 'checkout', '-q', 'main')
        on_main = git(root, 'rev-parse', 'main').strip()
        report = self.scan(f'`{short(on_main)}`, `{short(pushed)}`, `{short(own)}` and `{short(replaced)}`.\n')
        self.assertEqual(set(self.stale(report)), {short(own), short(replaced)})
        self.assertIn('neither main nor a remote branch', self.stale(report)[short(own)])


class TheJudgeIsNotTheCode(Repository):
    def test_the_judges_own_files_are_not_the_code_but_the_other_verify_tools_are(self):
        report = self.scan('`only_in_live`, `OnlyInTheJudgesTests` and `only_in_checklist`.\n')
        self.assertEqual(self.stale(report), {})
        self.assertEqual(self.skipped(report), {'OnlyInTheJudgesTests': 'never-ours', 'only_in_checklist': 'never-ours'})
        self.assertEqual(report.checked['word'], 1)


class RenamedFiles(Repository):
    def test_a_file_name_the_code_wrote_once_and_renamed_since_is_stale(self):
        report = self.scan('`case-new.json` (renamed from `case-old.json`), and some other program\'s `notes.json`.\n')
        stale = self.stale(report)
        self.assertEqual(set(stale), {'case-old.json'})
        self.assertIn('no longer names it', stale['case-old.json'])
        self.assertEqual(self.skipped(report), {'notes.json': 'never-ours'})


class Cache(Repository):
    def test_another_version_of_the_checker_has_a_cache_of_its_own(self):
        here = docclaims._cache_file('the same key', 'history')
        with mock.patch.object(docclaims, 'CHECKER', 'another version of the file'):
            other = docclaims._cache_file('the same key', 'history')
        self.assertNotEqual(here, other)
        self.assertEqual(here, docclaims._cache_file('the same key', 'history'))

    def test_a_history_git_did_not_finish_is_never_kept(self):
        real = shutil.which('git')
        with tempfile.TemporaryDirectory() as folder:
            shim, cache = Path(folder) / 'bin', Path(folder) / 'cache'
            shim.mkdir()
            (shim / 'git').write_text('#!/bin/sh\nfor a in "$@"; do [ "$a" = log ] && exit 128; done\n'
                                      f'exec {real} "$@"\n')
            (shim / 'git').chmod(0o755)
            with mock.patch.dict(os.environ, {'DOCCLAIMS_CACHE': str(cache),
                                              'PATH': f"{shim}:{os.environ.get('PATH', '')}"}):
                failed = self.scan('`old_split`, which the code lost in the second commit.\n', 'docs/fail.md')
            self.assertEqual(failed.findings, [])
            self.assertEqual(self.skipped(failed), {'old_split': 'no-history'})
            self.assertEqual(list(cache.glob('history-*')), [])
            with mock.patch.dict(os.environ, {'DOCCLAIMS_CACHE': str(cache)}):
                again = docclaims.scan(self.root, ['docs/fail.md'])
            self.assertEqual(set(self.stale(again)), {'old_split'})


class History(Repository):
    def test_a_line_about_this_repositorys_past_is_kept_only_for_what_git_once_had(self):
        entries = [{'claim': 'ledlab/gone.py', 'docs': ['docs/past.md'], 'why': 'dropped by the second commit'},
                   {'claim': 'ledlab/never.py', 'docs': ['docs/past.md'], 'why': 'never there'}]
        with mock.patch.object(docclaims, 'HISTORY', entries):
            report = self.scan('`ledlab/gone.py` was dropped; `ledlab/never.py` never was.\n', 'docs/past.md')
            elsewhere = self.scan('`ledlab/gone.py` is there.\n', 'docs/now.md')
        self.assertEqual(self.stale(report), {'ledlab/never.py': 'kept as history, but git never had it'})
        self.assertEqual(self.skipped(report), {'ledlab/gone.py': 'history'})
        self.assertEqual(set(self.stale(elsewhere)), {'ledlab/gone.py'})


class PowerShellRuns(Repository):
    def test_a_run_of_parameters_each_checked_and_powershells_own_skipped(self):
        report = self.scan("""
            `-Match python -Line keeper`, `-Match python -Lines keeper`, `-Z` and `-ExecutionPolicy Bypass`.
            """)
        self.assertEqual(set(self.stale(report)), {'-Lines', '-Z'})
        self.assertEqual(self.skipped(report), {'-ExecutionPolicy': 'program'})


class PackageCommands(Repository):
    def test_a_packages_subcommands_are_in_its_main(self):
        report = self.scan('`screensaver shots --at 2` and `screensaver shots --gone`.\n')
        self.assertEqual(set(self.stale(report)), {'screensaver shots --gone'})


class UnitFileKeys(Repository):
    def test_a_unit_a_unit_file_names_after_its_keys(self):
        report = self.scan('The app is wanted by `default.target`; `gone.target` is not one.\n')
        self.assertEqual(set(self.stale(report)), {'gone.target'})


class HubRevisions(Repository):
    def test_the_hub_services_revision_is_another_programs_and_is_skipped(self):
        with mock.patch.object(docclaims, 'HUB_REVISIONS', {'abc1234': 'a made-up hub revision'}):
            report = self.scan('The hub at `abc1234`, and this repository at `abcdef1`.\n', 'docs/hub1.md')
        self.assertEqual(set(self.stale(report)), {'abcdef1'})
        self.assertEqual(self.skipped(report), {'abc1234': 'unbuilt'})



class UncommittedRename(Repository):
    def test_a_name_renamed_in_the_working_tree_only_is_stale_before_the_commit(self):
        kinds = self.root / 'ledlab/kinds.py'
        before = kinds.read_text()
        self.addCleanup(kinds.write_text, before)
        kinds.write_text(before.replace('split_colour', 'split_paint'))
        report = self.scan('`split_colour` and `split_paint`.\n')
        self.assertEqual(set(self.stale(report)), {'split_colour'})
        self.assertIn('it once did', self.stale(report)['split_colour'])


class WhichDocs(Repository):
    def test_an_untracked_doc_is_read_only_when_named(self):
        path = self.root / 'docs/untracked.md'
        path.write_text('`ledlab/nowhere.py`\n')
        self.addCleanup(path.unlink)
        self.assertNotIn('docs/untracked.md', docclaims.Tree(self.root).docs)
        self.assertEqual(docclaims.scan(self.root).findings, [])
        self.assertEqual(len(docclaims.scan(self.root, ['docs/untracked.md']).findings), 1)
        git(self.root, 'add', 'docs/untracked.md')
        self.addCleanup(git, self.root, 'rm', '-q', '--cached', 'docs/untracked.md')
        self.assertIn('docs/untracked.md', docclaims.Tree(self.root).docs)

    def test_a_tree_without_git_reads_the_same_docs_and_never_an_agents_worktree(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for path in ('README.md', '.claude/skills/verify/SKILL.md', '.claude/worktrees/agent-1/README.md'):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text('# A doc\n')
            self.assertEqual(docclaims.Tree(root).docs, ['.claude/skills/verify/SKILL.md', 'README.md'])


class WindowsHome(Repository):
    def test_a_home_path_on_windows_is_outside_the_repository(self):
        with mock.patch.object(docclaims, '_home', lambda: 'C:\\Users\\owner'):
            report = self.scan('`~/.local/state/rgb/settings.json` and `~/Desktop/notes.txt`.\n')
        self.assertEqual(report.findings, [])
        self.assertEqual(set(self.skipped(report).values()), {'outside'})


class BlockLines(Repository):
    def test_a_listing_line_and_a_list_items_paragraph_are_not_commands(self):
        report = self.scan("""
            ```
            tools/twin.py        the designer's canvas
            ledlab/machine.py    the map of a slave
            ```

            - An item about the mapper.

                python3 -m ledlab.machine is the tool that maps a slave.
            """)
        self.assertEqual(report.findings, [])

    def test_another_programs_subcommand_word_with_a_flag_the_project_never_had(self):
        report = self.scan('`show --stat`, which is git\'s, and `show --folder` (machine\'s, given to all).\n')
        self.assertEqual(report.findings, [])
        self.assertEqual(self.skipped(report), {'show --stat': 'never-ours'})


class Ports(Repository):
    def test_a_port_must_be_one_its_servers_source_names(self):
        with mock.patch.dict(docclaims.PORTS, {'27612': 'viewer'}), \
                mock.patch.dict(docclaims.PORT_SOURCES, {'27612': 'ledlab/fan_map.py'}):
            report = self.scan('http://127.0.0.1:27602/case and http://127.0.0.1:27612/case\n')
        self.assertEqual(set(self.stale(report)), {'http://127.0.0.1:27612/case'})
        self.assertIn('names no port 27612', self.stale(report)['http://127.0.0.1:27612/case'])


class HistoryLines(Repository):
    def test_a_history_entry_holds_on_its_own_line_and_never_in_a_command(self):
        entries = [{'claim': 'ledlab/gone.py', 'docs': ['docs/past.md'], 'near': 'was dropped', 'why': 'the second commit'}]
        with mock.patch.object(docclaims, 'HISTORY', entries):
            report = self.scan('`ledlab/gone.py` was dropped.\n\nRun `python3 ledlab/gone.py --now`.\n\n'
                               '`ledlab/gone.py` runs daily.\n', 'docs/past.md')
        self.assertEqual(self.skipped(report), {'ledlab/gone.py': 'history'})
        self.assertEqual([f['line'] for f in report.findings], [3, 5])


class HistoryFolder(Repository):
    def test_a_history_folder_that_is_no_git_repository_is_refused(self):
        with self.assertRaises(ValueError):
            docclaims.scan(self.root, ['docs/OTHER.md'], history=self.root / 'docs')
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = docclaims.main(['--root', str(self.root), '--history', str(self.root / 'docs'), 'docs/OTHER.md'])
        self.assertEqual(code, 2)
        self.assertIn('is not a git repository', err.getvalue())


class Reading(Repository):
    def test_a_code_span_runs_over_a_line_end_and_its_first_line_is_the_claims(self):
        report = self.scan('One\n\nTwo `python3 -m ledlab.machine\nshwo` and `ledlab/nowhere.py`.\n')
        lines = {f['claim']: f['line'] for f in report.findings}
        self.assertEqual(lines, {'python3 -m ledlab.machine shwo': 3, 'ledlab/nowhere.py': 4})

    def test_a_doc_of_links_reads_no_code_and_no_history(self):
        # counting the work instead of timing it: what is not needed is never built
        path = self.root / 'docs/links.md'
        path.write_text('[a](OTHER.md) and [b](../ledlab/api.py).\n')
        self.addCleanup(path.unlink)
        tree = docclaims.Tree(self.root)
        checker = docclaims.Checker(tree)
        docclaims.DocReader(checker, 'docs/links.md').run()
        self.assertEqual(checker.report.findings, [])
        self.assertFalse({'code_index', 'history_words', 'landed', 'landed_tips'} & set(tree.__dict__))

    def test_the_command_says_each_finding_and_exits_1(self):
        path = self.root / 'docs/cli.md'
        path.write_text('`ledlab/nowhere.py` and `ledlab/api.py`.\n')
        self.addCleanup(path.unlink)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = docclaims.main(['--root', str(self.root), 'docs/cli.md'])
        self.assertEqual(code, 1)
        self.assertIn('docs/cli.md:1: ledlab/nowhere.py: not in the tree', out.getvalue())
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = docclaims.main(['--root', str(self.root), '--json', 'docs/OTHER.md'])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())['findings'], [])


if __name__ == '__main__':
    unittest.main()
