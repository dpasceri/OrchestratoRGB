#!/usr/bin/env python3
r"""Every concrete thing a doc names, checked against the tree, so that no line of a doc
is followed on trust.

    python3 tools/verify/docclaims.py [DOC ...] [--json] [--skipped] [--history DIR]

Without DOC, every Markdown file in the repository is read. Each finding is printed as
`doc:line: claim: problem`; the last line says how many claims were checked and how many
each rule skipped. Exit 0 when nothing is stale, 1 when something is. `--json` prints the
same as one JSON object; `--skipped` also lists every claim a rule skipped, and why, so
what is not checked can be read too. `--history DIR` looks commits, branches and what the
code once named up in the git repository at DIR (for a copy of the tree that has no
history of its own). From Python: check(root, docs) gives the findings, scan(root, docs)
the whole report.

The tree is what a release holds. A file git keeps out of a release (marked export-ignore,
released.py beside this file) is not in it: a doc that names such a file names what the
tree lacks, and is judged as for any other name it lacks; its words are no words of the
code; and when it is a doc itself it is not read, named or not. git is asked which files
those are, so a tree walked without git is taken whole (Tree._listing).

What is checked, and against what:

- link: a Markdown link to a file must resolve from the doc's own folder, and a
  `#anchor` must be a heading of the doc it points into.
- section: a doc named and then a quoted title (`docs/HARDWARE.md, "Ownership and
  timing"`) must have that heading, or a paragraph or list item that starts with it;
  a title written before its doc ("Our pictures, tried" in screen.md) may also be words
  that doc has.
- path: a path in backticks or in prose must be in the tree, read from the repository's
  root, from the doc's folder, or as the end of a path in the tree; one written the
  Windows way (`tools\windows\x.ps1`, `.\tools\windows\x.ps1`) is read the same. A file
  name alone (`kinds.py`) is found by its name anywhere in the tree, or must be named by
  the code (a file the app writes when it runs), whole: `board.js` is not
  `case-board.js`. `<name>` and `*` are wildcards, and something must match them; only a
  folder whose last part is a placeholder (`scenes/<name>_next/`), or a scene's reworked
  copy beside a theme's (`themes/<name>/screensaver_next/`), there only while a scene is
  reworked, may rest on the folder before it.
- command: `python3 -m ledlab.x`, `python3 tools/x.py`, `python3 -m unittest ...`,
  `node --test ...`, `bash deploy/x.sh`, `curl` to the app or the viewer, `systemctl`,
  `journalctl`, `systemd-analyze`, `powershell -File`, and a script itself followed by
  its arguments (`card_numbers.py --names i2c`, `allow-beat.ps1 -Leader <address>`),
  in backticks, a fenced block or an indented one: the module or the file must be there,
  every subcommand and flag one its argparse defines (a flag that one subcommand owns is
  wrong with another), and a PowerShell parameter one its script's param(...) block
  declares; a tool that reads its own sys.argv must at least spell the flag.
- flag: written without its command, `--seconds 60 --keep-every 5` must be flags the
  code spells; `show --hold` must be given to that subcommand by a command that has it
  (the doc's own folder's first); `-Show` must be a parameter of one of the project's
  PowerShell scripts.
- name: `module.name` (`machine.split_colour`), `Class.name`, `name` in `file` and
  `file`'s `name` must be defined there (or be a word of that file, for a file that is
  not Python). A name written like code (`ALL_CAPS`, `camelCase`, `snake_case`,
  `kebab-case-id`, `0x80000204`) must be named by the code somewhere.
- route: `/v1/...` must be routed in ledlab/api.py and the viewer's `/api/...`, `/case`
  and `assets/...` in ledlab/fan_map.py, with the method when the doc gives one. A port
  of the hub service's (27003, 6743, 27004) is another program's, and skipped.
- unit: a unit must be a unit file in the tree, or one the code names as a unit
  (`OpenLinkHub.service`, systemd-run's --unit, a UNIT name, the unit after systemctl's
  verb): a word of the code alone is not one (`case-strip` is a light's name).
- commit and branch: a hash (7 to 40 hex digits with a letter and a digit) must be a
  commit main or a remote branch reaches (not one only an agent's own branch holds, nor
  one --amend or a rebase replaced); a name like `origin/main` must be a branch. A
  revision or a file of the hub service's own source (`src/...`, `lsh.go`) is another
  program's, in no folder of this repository, and skipped.

The project's past is what main and the remote branches reach. A name the code does not
have now is stale when some commit of that past had it on a line that was not a comment
(a word, a flag or a file name), and another program's when none did
(`CorsairCpuIdService`, a Windows service). When git did not finish reading that past,
nothing of the reading is kept and such a name is skipped (no-history). A true line about
this repository's own past (a folder a rework had, a retired unit) is kept in HISTORY
below, with its reason; its entry must name something git once had. What is not checked
is skipped by a rule, each counted: RULES below. Everything else a doc puts in backticks
is not a name a machine can check (a word, a number, a value) and is only counted.

Speed: only what a claim asks about is read. What is worked out from the code (its words,
classes, imports, units) is kept in a cache under the hash of the code, and what is worked
out from git's past under the commits it covers; both keys hold this file's own text, so a
changed rule never reads an old rule's reading (DOCCLAIMS_CACHE names the folder, 'off'
for none; else ~/.cache/rgb-docclaims). With a warm cache a doc checks in well under a
second; the first run after this file or the history changes reads the past again (a
second or two, once).
"""
import argparse
import ast
import fnmatch
import hashlib
import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
import time
from collections import Counter
from functools import cached_property
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
# Where a file of the app is in a tree laid out either way (layout.py beside this file): a name
# this file holds as it was before the app's code had folders is looked up there.
_SPEC = importlib.util.spec_from_file_location('verify_layout', Path(__file__).resolve().with_name('layout.py'))
app_files = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(app_files)
# Which files git keeps out of a release (released.py beside this file): they are not the tree's.
_SPEC = importlib.util.spec_from_file_location('verify_released', Path(__file__).resolve().with_name('released.py'))
released = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(released)
APP = tuple(f'{name}/' for name in app_files.PACKAGES)        # the app's folder, by either of its names

# What a doc names that is not this repository's, each with the reason. A claim is matched
# by its exact text, only in the docs named (fnmatch patterns). Keep it short: a rule the
# reader can see beats an entry, and an entry is never a way to keep a stale line.
NOT_OURS = [
    {'claim': '/api/setSupportedDevices', 'docs': ['docs/HARDWARE.md'],
     'why': "the hub service's own REST route (port 27003); the app never calls it"},
    {'claim': 'docs/psu-telemetry/reference/', 'docs': ['docs/TIMEWARP.md'],
     'why': 'a folder inside an old backup of the project, from before its API, not in the tree'},
    {'claim': 'beat.key.peer', 'docs': ['docs/windows/setup.md'],
     'why': "a file on a Windows PC: a key file's name with .peer added (ledlab/pair.py)"},
    {'claim': 'jurkovic-nikola/OpenLinkHub', 'docs': ['docs/windows/screen.md'],
     'why': "the hub service's repository on GitHub (THANKS.md)"},
    {'claim': '--enable-unsafe-swiftshader', 'docs': ['AGENTS.md'],
     'why': "headless Chromium's own flag, for drawing without a graphics card; no command of this project's"},
]

# A true line about this repository's own past names something that is gone. Such a claim is
# kept here, each with its reason and the commits that made and took away what it names. An
# entry holds only on its own line: the paragraph must have the entry's `near` words, and a
# command never counts as history, so any other use of the name is checked as ever. An
# entry must name something git once had (that is checked), so this list cannot keep a line
# that was never true; NOT_OURS above is for what was never this repository's.
HISTORY = [
    {'claim': 'scenes/firefly_next', 'docs': ['AGENTS.md'], 'near': 'waited there for a flip',
     'why': "the redesigned moon's folder beside firefly: made in 02824aa, folded into scenes/firefly by 43e9727"},
    {'claim': 'rgb-psu-telemetry.service', 'docs': ['docs/psu-telemetry/INTEGRATION.md'], 'near': 'ran as its own unit',
     'why': "the power supply's own unit, retired: its file left the project folder before git began (a6a429a), "
            'and its name left the code in 1ee2ae1'},
]

RULES = {
    'web': 'an address on the web',
    'outside': 'a path outside the repository (checked only when it lies under it)',
    'windows': 'a path on a Windows PC (one starting with a folder of the repository is checked)',
    'data': 'a fenced block of data or output (JSON, a log): its strings are not claims',
    'foreign': 'a file of a kind the tree has none of (.exe, .dll)',
    'library': "a dotted name of Python's own library or of a library the code imports",
    'never-ours': "a name no commit of this repository's code ever had: another program's",
    'no-history': 'a commit, a branch or a name the code lacks, and no history to look in (or git did not finish it)',
    'unbuilt': "the hub service's own source (OpenLinkHub's, THANKS.md): another program's, and no folder of this repository has it",
    'hub-service': "the hub service's own port (27003 REST, 6743 light socket, 27004 the Time Warp door of the build this "
                   "project once installed)",
    'unresolved': 'a section of a doc that is not found (reported once, as the doc)',
    'listed': 'an entry of NOT_OURS, with its reason',
    'program': "an option of a program the docs run (powershell.exe's own -ExecutionPolicy), not of the project's",
    'history': "a true mention of this repository's own past (HISTORY, with its reason; git had it once)",
}

# Files whose words count as "named by the code": every code file but the copy of three.js
# (not this project's code), this checker and its tests (whose made-up stale names must not
# pass for real ones), and the two lists of past incidents, which describe states the code
# has left (tools/verify/checklist.toml, tools/verify/review_eval/cases.toml). The docs are
# not code. The same files' removed lines, over the history, say what the code named once.
CODE_EXTENSIONS = {'.py', '.js', '.mjs', '.html', '.go', '.sh', '.ps1', '.service', '.socket', '.rules',
                   '.conf', '.toml', '.json', '.frag', '.vert', '.comp', '.glsl', '.desktop', '.txt'}
NOT_CODE = ('ledlab/vendor/', 'ledlab/page/vendor/', 'orchestratorgb/page/vendor/', 'docs/', 'tools/verify/docclaims.py',
            'tools/verify/checklist.toml', 'tools/verify/review_eval/cases.toml')
# Folders that are never the tree, whether it is listed by git or walked on the disk: these
# names anywhere, and the agents' worktrees (whole copies of the repository).
PRUNE = {'.git', '__pycache__', 'node_modules', 'build', 'dist', '.venv', '.pytest_cache'}
PRUNE_PATHS = ('.claude/worktrees',)
HTTP_METHODS = ('GET', 'PUT', 'POST', 'DELETE', 'PATCH', 'HEAD', 'OPTIONS')
UNIT_SUFFIXES = ('.service', '.socket', '.timer', '.target', '.path', '.mount')
LOCAL_HOSTS = ('127.0.0.1', 'localhost', '[::1]')
# The ports of this PC's servers whose routes are this repository's, and of the hub service.
PORTS = {'27600': 'api', '27601': 'api', '27602': 'viewer'}
# Where each server's port is set: a doc's port must be one its server's source names
# (27601 is the docs' own port for a development run, given with --port).
PORT_SOURCES = {'27600': 'ledlab/app.py', '27602': 'ledlab/fan_map.py'}
# The hub service's own ports: another program's (OpenLinkHub, which a person's PC may have and
# which this project's code is not built or installed from), so no route on one is checked.
HUB_PORTS = {'27003', '6743', '27004'}
PYTHONS = {'python', 'python3', 'pythonw', 'py', 'python.exe', 'pythonw.exe', 'python3.exe'}
PLACEHOLDER = 'PLACEHOLDER'
# powershell.exe's own parameters (before -File): its, not a script's of the project
POWERSHELL_SWITCHES = {'-noprofile', '-noninteractive', '-nologo', '-noexit', '-sta', '-mta'}
POWERSHELL_OWN = POWERSHELL_SWITCHES | {'-executionpolicy', '-command', '-windowstyle', '-encodedcommand',
                                        '-inputformat', '-outputformat', '-version', '-configurationname'}
# Subcommands of programs the docs run that the project's commands have too (git show, git
# log, systemctl status, pip install): `show --stat` may be theirs. Such a span is the
# project's only when its flag is one the project's code ever spelled.
SHARED_SUBCOMMANDS = {'show', 'log', 'diff', 'status', 'add', 'commit', 'push', 'pull', 'fetch', 'merge', 'reset',
                      'checkout', 'branch', 'tag', 'stash', 'init', 'clone', 'config', 'remote', 'grep', 'apply',
                      'list', 'install', 'run', 'test', 'start', 'stop', 'restart', 'enable', 'disable', 'cat',
                      'help', 'version'}
# A path that starts with one of these is this PC's, outside the repository; any other
# written from the root (/case, /health) is a route of the app or the viewer.
SYSTEM_FOLDERS = {'dev', 'sys', 'proc', 'opt', 'usr', 'etc', 'run', 'home', 'tmp', 'var', 'boot', 'mnt',
                  'media', 'srv', 'lib', 'lib64', 'bin', 'sbin', 'root', 'snap', 'nix'}
# A file name of these kinds is this repository's own source or doc, never another
# machine's: one the tree never had is a finding, not another program's file.
OWN_SOURCES = {'.py', '.js', '.mjs', '.md', '.go', '.sh'}
# The hub service's own revisions the docs name: another program's, in no clone this repository
# has, and skipped as such. Any other hash is this repository's.
HUB_REVISIONS = {'42ef9ca': 'OpenLinkHub 0.9.0, the version ledlab/known.py was read from'}
# The hub service's own source is in no folder of this repository (an older tree's build
# script fetched it into one, and a doc's path was looked up there): its paths start with
# src/ or database/, which the tree has neither of.
HUB_SOURCE_TOPS = ('src', 'database')
HUB_FETCHED = ('deploy/hub/build', 'deploy/hub/build.sh')      # that folder, and the script a tree had it from

FENCE = re.compile(r'^[ \t]*(`{3,}|~{3,})[ \t]*([^\s`]*)')
HEADING = re.compile(r'^(#{1,6})[ \t]+(.*?)[ \t]*#*[ \t]*$')
LINK = re.compile(r'!?\[((?:[^\[\]]|\[[^\[\]]*\])*)\]\(\s*<?([^)\s>]*)>?(?:\s+(?:"[^"]*"|\'[^\']*\'))?\s*\)')
REFDEF = re.compile(r'^[ \t]{0,3}\[([^\]]+)\]:[ \t]*<?(\S+?)>?(?:[ \t]+.*)?$', re.M)
URL = re.compile(r'(?:https?|ftp|file)://[^\s)<>\]"\'`]+')
SECTION = re.compile(r'\)?,?[ \t\n]*(?:\(|its section |the section |section |under )?["“]([^"”\n]{2,100}?)["”]')
TITLE_IN = re.compile(r'[ \t\n]+in[ \t\n]+(?=\[|`|[\w./-]+\.md\b)')
MORE_SECTION = re.compile(r'[ \t\n]+and[ \t\n]+["“]([^"”\n]{2,100}?)["”]')
PROSE_HASH = re.compile(r'(?<![\w./:#@%=+-])([0-9a-f]{7,40})(?![\w%=+-])')
PROSE_UNIT = re.compile(r'(?<![\w.@-])([A-Za-z0-9@_-]+(?:\.service|\.socket|\.timer))(?![\w-])')
PROSE_ROUTE = re.compile(r'(?<![\w/.:-])((?:(?:GET|PUT|POST|DELETE|PATCH) )?/v1(?:/[\w{}<>.-]+)*/?)(?![\w/-])')
IDENT = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
DOTTED = re.compile(r'([A-Za-z_][\w]*(?:\.[A-Za-z_][\w]*)+)(\(\))?')
CODE_WORD = re.compile(r'(?:[A-Z][A-Z0-9]*_[A-Z0-9_]*[A-Z0-9]|[A-Z]{2,}[A-Z0-9]+|'
                       r'[a-z][a-z0-9]*[A-Z][A-Za-z0-9]*|[a-z][a-z0-9]*(?:_[a-z0-9]+)+_?|'
                       r'_[A-Za-z][A-Za-z0-9_]*|[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]*)+)(?:\(\))?')
FLAG = re.compile(r'(--?[A-Za-z][\w-]*)(?:[ =]\S+)?')
FLAG_WORD = re.compile(r'--[A-Za-z][\w-]*\w')


def _flags(text):
    """The --flags a text spells (not the middle of a longer word: x--y is none)."""
    return {m.group(0) for m in FLAG_WORD.finditer(text)
            if m.start() == 0 or not (text[m.start() - 1].isalnum() or text[m.start() - 1] in '_-')}
KEBAB = re.compile(r'[a-z][a-z0-9]*(?:-[a-z0-9]+)+')
HEX_WORD = re.compile(r'(?=[0-9a-f]*[a-f])(?=[0-9a-f]*[0-9])[0-9a-f]{7,40}')


_KEEP = frozenset(b'0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$-')
_TABLE = bytes(b if b in _KEEP else 32 for b in range(256))


def _words(data):
    """The words of some text (letters, digits, _ and $), a hyphenated word whole and every
    run of its parts."""
    words = set()
    for token in set(data.translate(_TABLE).split()):
        token = token.strip(b'-')
        if not token:
            continue
        words.add(token)
        if b'-' in token:
            parts = [p for p in token.split(b'-') if p]
            for i in range(len(parts)):
                for j in range(i + 1, len(parts) + 1):
                    words.add(b'-'.join(parts[i:j]))
    return {w.decode('ascii', 'replace') for w in words}


# What is cached is worked out by this file's rules, so another version of this file is
# another cache: its own text is part of every key.
CHECKER = hashlib.sha1(Path(__file__).read_bytes()).hexdigest()
COPY_COMMITS = 10           # a git of fewer commits than this is a copy of the tree, not its history
LANDED = ['refs/heads/main', 'refs/remotes']   # the refs whose commits are the project's past
FILE_WORD = re.compile(r'(?<![\w.-])[\w-]+(?:\.[\w-]+)*\.[A-Za-z][A-Za-z0-9]{0,9}(?![\w.-])')
SLASH_COMMENTS = {b'js', b'mjs', b'go', b'frag', b'vert', b'comp', b'glsl'}


def _cache_file(key, name):
    """A file in the cache folder for what is worked out once (from a repository's history,
    or from one version of the code): DOCCLAIMS_CACHE names the folder ('off': none), else
    ~/.cache/rgb-docclaims. What is kept there is only ever a function of its key, and the
    key holds this file's own text, so a changed rule never reads an old rule's reading."""
    where = os.environ.get('DOCCLAIMS_CACHE')
    if where == 'off':
        return None
    folder = Path(where) if where else Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache') / 'rgb-docclaims'
    digest = hashlib.sha1(repr((key, CHECKER)).encode()).hexdigest()[:16]
    return folder / f'{name}-{digest}.json'


def _read_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def _write_json(path, data, keep=None):
    """Writes whole or not at all, so two runs at once never read half a file; with keep,
    only that many of the newest files of the same kind stay."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f'{path.name}.{os.getpid()}.tmp')
        temporary.write_text(json.dumps(data))
        os.replace(temporary, path)
        if keep:
            kind = path.name.rsplit('-', 1)[0]
            older = sorted(path.parent.glob(f'{kind}-*.json'), key=lambda p: p.stat().st_mtime, reverse=True)
            for old in older[keep:]:
                old.unlink(missing_ok=True)
    except OSError:
        pass


def _units_in(code):
    """The unit names a text writes as units. Each pattern starts at a word of its own (so the
    scan over the whole code stays quick): `name.service`, a hyphenated `name.socket` or
    `name.timer` (not a property such as `this.timer`), systemd-run's --unit, a UNIT name,
    and the unit after systemctl's verb or journalctl's -u."""
    names = set()
    for m in re.finditer(r'\.(service|socket|timer)\b', code):
        at = begin = m.start()
        while begin > 0 and (code[begin - 1].isalnum() or code[begin - 1] in '_@-'):
            begin -= 1
        name = code[begin:at]
        if name and name[0] not in '-' and (begin == 0 or code[begin - 1] != '.') and \
                (m.group(1) == 'service' or '-' in name):
            names.add(name)
    names.update(re.findall(r'--unit[= ][\'"]?([\w@][\w@-]*)', code))
    for m in re.finditer(r'UNIT\w*[ \t]*=[ \t]*[\'"]([\w@][\w@-]*)[\'"]', code):
        before = code[m.start() - 1] if m.start() else ' '
        if not before.isalnum() or before == '_':           # UNIT, SOME_UNIT; not a longer word
            names.add(m.group(1))
    names.update(re.findall(r'systemctl(?:[ \t]+--?[\w-]+)*[ \t]+(?:start|stop|restart|reload|enable|disable|status|'
                            r'is-active|is-enabled|try-restart|kill|cat|show)(?:[ \t]+--?[\w-]+)*[ \t]+([\w@][\w@-]*)', code))
    names.update(re.findall(r'journalctl[^\n]*?[ \t](?:-u|--unit|--user-unit)[ =]([\w@][\w@-]*)', code))
    # a unit file's own keys name units by their full names: WantedBy=default.target
    for listed in re.findall(r'(?m)^(?:WantedBy|RequiredBy|Wants|Requires|After|Before|PartOf|BindsTo|Conflicts|'
                             r'Also|UpheldBy|Upholds)=(.*)$', code):
        for unit in listed.split():
            if unit.endswith(UNIT_SUFFIXES):
                names.add(unit.rsplit('.', 1)[0])
    return sorted(names)


def _home():
    """The home folder, as this machine writes it (C:\\Users\\owner on Windows)."""
    return os.path.expanduser('~')


def _is_hash(text):
    return bool(HEX_WORD.fullmatch(text))


def slug(text):
    """A heading's anchor, the way the repository's host makes it."""
    text = re.sub(r'`([^`]*)`', r'\1', text)
    text = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'<[^>]+>', '', text).strip().lower()
    text = re.sub(r'[^\w\- ]', '', text)
    return text.replace(' ', '-')


def _plain(text):
    """A heading or a quoted title as words only, to compare one with the other."""
    text = re.sub(r'[`*_]', '', text).replace('’', "'").replace('‘', "'")
    return ' '.join(text.lower().split()).strip(' .,:;')


# ---------------------------------------------------------------------------
# Reading Markdown

def code_spans(text):
    """(start, end, content) of every inline code span: a run of n backticks opens, the
    next run of exactly n closes it, and an opener with no closer is plain text."""
    runs = [(m.start(), m.end()) for m in re.finditer(r'`+', text)]
    out, k = [], 0
    while k < len(runs):
        start, end = runs[k]
        width = end - start
        for j in range(k + 1, len(runs)):
            if runs[j][1] - runs[j][0] == width:
                content = text[end:runs[j][0]].replace('\n', ' ')
                if len(content) > 2 and content[0] == ' ' and content[-1] == ' ' and content.strip():
                    content = content[1:-1]
                out.append((start, runs[j][1], content))
                k = j + 1
                break
        else:
            k += 1
    return out


def blocks(text):
    """('prose', first line, text) for each run of lines between blank lines and fences,
    and ('fence', first line, info, [(line, text), ...]) for each fenced block."""
    lines = text.split('\n')
    i, para, first = 0, [], 0
    out = []

    def flush():
        if para:
            out.append(('prose', first, '\n'.join(para)))
            para.clear()
    while i < len(lines):
        m = FENCE.match(lines[i])
        if m:
            flush()
            fence, info = m.group(1), m.group(2).lower()
            close = re.compile(r'^[ \t]*' + re.escape(fence[0]) + '{%d,}[ \t]*$' % len(fence))
            body, j = [], i + 1
            while j < len(lines) and not close.match(lines[j]):
                body.append((j + 1, lines[j]))
                j += 1
            out.append(('fence', i + 1, info, body))
            i = j + 1
            continue
        if not lines[i].strip() or HEADING.match(lines[i]):
            flush()
            if lines[i].strip():
                out.append(('prose', i + 1, lines[i]))
            i += 1
            continue
        if not para:
            first = i + 1
        para.append(lines[i])
        i += 1
    flush()
    return out


LIST_ITEM = re.compile(r'^[ \t]{0,3}(?:[-*+]|\d+[.)])[ \t]')
BOLD_LEAD = re.compile(r'^[ \t]*(?:[-*+][ \t]+|\d+\.[ \t]+)?\*\*([^*\n]+?)\*\*')
LIST_LEAD = re.compile(r'^[ \t]*[-*+][ \t]+([^:`*\n]{3,80}):')


def headings(text):
    """(anchors, plain titles) of a Markdown text: the anchors of its headings, and as
    titles its headings and the leads a section of a list or a paragraph starts with
    (**A QX's two faces.**, "- The board's light chip: ..."), fenced blocks left out."""
    anchors, titles, seen = set(), [], Counter()
    for block in blocks(text):
        if block[0] != 'prose':
            continue
        for k, line in enumerate(block[2].split('\n')):
            m = HEADING.match(line)
            if m:
                base = slug(m.group(2))
                anchors.add(base if not seen[base] else f'{base}-{seen[base]}')
                seen[base] += 1
                titles.append(_plain(m.group(2)))
                continue
            lead = BOLD_LEAD.match(line) if (k == 0 or re.match(r'^[ \t]*(?:[-*+]|\d+\.)[ \t]', line)) else None
            lead = lead or LIST_LEAD.match(line)
            if lead:
                titles.append(_plain(lead.group(1)))
    return anchors, titles


# ---------------------------------------------------------------------------
# What the tree holds

class PyInfo:
    """What one Python file defines, and its command line as its argparse calls spell it."""

    def __init__(self, source):
        self.source = source
        self.manual_argv = 'sys.argv' in source

    @cached_property
    def tree(self):
        try:
            return ast.parse(self.source)
        except SyntaxError:
            return ast.Module(body=[], type_ignores=[])

    @cached_property
    def quick_top(self):
        """The names bound at the left margin (def, class, NAME =, imports), read without
        parsing: most lookups end here."""
        names = set(re.findall(r'^(?:async[ \t]+def|def|class)[ \t]+([A-Za-z_]\w*)', self.source, re.M))
        names.update(re.findall(r'^([A-Za-z_]\w*)[ \t]*(?::[^=\n]*)?=(?!=)', self.source, re.M))
        names.update(re.findall(r'^[ \t]*global[ \t]+(\w+)', self.source, re.M))
        return names

    @cached_property
    def top(self):
        """The names the module binds at its own level."""
        names = self._bound(self.tree.body)
        names.update(re.findall(r'^[ \t]*global[ \t]+(\w+)', self.source, re.M))
        return names

    def defines(self, name):
        return name in self.quick_top or name in self.top

    @cached_property
    def class_nodes(self):
        """class name -> its ClassDef nodes (or the namedtuple call that makes it), at the
        module's level first; the whole file is walked only when that finds none."""
        out = {}

        def add(nodes):
            for node in nodes:
                if isinstance(node, ast.ClassDef):
                    out.setdefault(node.name, []).append(node)
                elif isinstance(node, ast.Assign) and len(node.targets) == 1 and \
                        isinstance(node.targets[0], ast.Name) and self._namedtuple_fields(node.value) is not None:
                    out.setdefault(node.targets[0].id, []).append(node.value)
        add(self.tree.body)
        for node in self.tree.body:
            if isinstance(node, (ast.If, ast.Try)):
                add(node.body)
        return out

    @cached_property
    def all_class_nodes(self):
        out = {}
        for node in ast.walk(self.tree):
            if isinstance(node, ast.ClassDef):
                out.setdefault(node.name, []).append(node)
            elif isinstance(node, ast.Assign) and len(node.targets) == 1 and \
                    isinstance(node.targets[0], ast.Name) and self._namedtuple_fields(node.value) is not None:
                out.setdefault(node.targets[0].id, []).append(node.value)
        return out

    def _members(self, node):
        if isinstance(node, ast.Call):          # namedtuple('Name', 'a b c')
            return self._namedtuple_fields(node) or set()
        members = self._bound(node.body)
        for inner in ast.walk(node):
            if isinstance(inner, ast.Attribute) and isinstance(inner.ctx, ast.Store) and \
                    isinstance(inner.value, ast.Name) and inner.value.id in ('self', 'cls'):
                members.add(inner.attr)
        for base in node.bases:
            members |= self._namedtuple_fields(base) or set()
        return members

    def has_class(self, cls):
        return cls in self.class_nodes or cls in self.all_class_nodes

    def member(self, cls, name):
        nodes = self.class_nodes.get(cls) or self.all_class_nodes.get(cls, [])
        return any(name in self._members(node) for node in nodes)

    def any_member(self, name):
        """True when some class of the file has the name (an instance named after its module)."""
        return any(name in self._members(node) for nodes in self.all_class_nodes.values() for node in nodes)

    @staticmethod
    def _namedtuple_fields(value):
        if not (isinstance(value, ast.Call) and len(value.args) >= 2 and
                ((isinstance(value.func, ast.Name) and value.func.id == 'namedtuple') or
                 (isinstance(value.func, ast.Attribute) and value.func.attr == 'namedtuple'))):
            return None
        spec = value.args[1]
        if isinstance(spec, ast.Constant) and isinstance(spec.value, str):
            return set(spec.value.replace(',', ' ').split())
        if isinstance(spec, (ast.List, ast.Tuple)):
            return {e.value for e in spec.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)}
        return set()

    @cached_property
    def everywhere(self):
        """Every name the file defines or assigns, at any depth."""
        out = set()
        for node in ast.walk(self.tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                out.add(node.name)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                out.add(node.id)
            elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
                out.add(node.attr)
        return out

    @cached_property
    def strings_used(self):
        return {node.value for node in ast.walk(self.tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)}

    @cached_property
    def relative_imports(self):
        """(level, module) of each `from .module import ...`, read from the text."""
        return [(len(dots), module) for dots, module in
                re.findall(r'^[ \t]*from[ \t]+(\.+)([A-Za-z_][\w.]*)[ \t]+import\b', self.source, re.M)]

    def _parsed_arguments(self):
        if '_subcommands' not in self.__dict__:
            self._subcommands, self._flags, self._takes_value = set(), {}, {}
            if 'add_argument' in self.source or 'add_parser' in self.source:
                self._argparse(self.tree)

    @property
    def subcommands(self):
        self._parsed_arguments()
        return self._subcommands

    @property
    def flags(self):
        self._parsed_arguments()
        return self._flags

    @property
    def takes_value(self):
        self._parsed_arguments()
        return self._takes_value

    @property
    def parses(self):
        return bool(self.flags or self.subcommands)

    @staticmethod
    def _targets(node):
        if isinstance(node, ast.Name):
            yield node.id
        elif isinstance(node, (ast.Tuple, ast.List)):
            for element in node.elts:
                yield from PyInfo._targets(element)
        elif isinstance(node, ast.Starred):
            yield from PyInfo._targets(node.value)

    def _bound(self, statements):
        """The names a run of statements binds at its own level (through if, for, with and
        try, not into functions or classes)."""
        names = set()
        for node in statements:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.add(node.name)
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    names.update(self._targets(target))
            elif isinstance(node, (ast.AnnAssign, ast.AugAssign)):
                names.update(self._targets(node.target))
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                for alias in node.names:
                    names.add((alias.asname or alias.name).split('.')[0])
            elif isinstance(node, (ast.For, ast.AsyncFor)):
                names.update(self._targets(node.target))
                names |= self._bound(node.body) | self._bound(node.orelse)
            elif isinstance(node, (ast.With, ast.AsyncWith)):
                for item in node.items:
                    if item.optional_vars is not None:
                        names.update(self._targets(item.optional_vars))
                names |= self._bound(node.body)
            elif isinstance(node, (ast.If, ast.While)):
                names |= self._bound(node.body) | self._bound(node.orelse)
            elif isinstance(node, ast.Try) or type(node).__name__ == 'TryStar':
                names |= self._bound(node.body) | self._bound(node.orelse) | self._bound(node.finalbody)
                for handler in node.handlers:
                    names |= self._bound(handler.body)
            elif isinstance(node, ast.Global):
                names.update(node.names)
        return names

    # argparse: subcommand names, flags, and which subcommand owns a flag when that can be
    # read from a direct binding (x = sub.add_parser('name'); x.add_argument('--flag')).
    def _argparse(self, tree):
        # only the scopes (functions, or the module) whose own statements build a parser,
        # found from the lines that call add_argument or add_parser
        wanted = [i + 1 for i, line in enumerate(self.source.split('\n')) if 'add_argument' in line or 'add_parser' in line]
        owners = []

        def holds(node):
            end = getattr(node, 'end_lineno', None) or node.lineno
            return any(node.lineno <= n <= end for n in wanted)

        def find(statements, owner):
            mine = False
            for node in statements:
                if not holds(node):
                    continue
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    find(node.body, node)
                elif isinstance(node, ast.ClassDef):
                    find(node.body, None)
                else:
                    mine = True
                    inner = [c for f in ('body', 'orelse', 'finalbody') for c in getattr(node, f, None) or []]
                    inner += [c for h in getattr(node, 'handlers', None) or [] for c in h.body]
                    for child in inner:
                        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and holds(child):
                            find(child.body, child)
            if mine and owner is not None:
                owners.append(owner)
        find(tree.body, tree)
        helpers = {}        # function name -> index of the parameter it names a subparser by
        for owner in owners:
            if isinstance(owner, (ast.FunctionDef, ast.AsyncFunctionDef)):
                params = [a.arg for a in owner.args.args]
                for call in ast.walk(owner):
                    if self._is_call(call, 'add_parser') and call.args and isinstance(call.args[0], ast.Name) and \
                            call.args[0].id in params:
                        helpers[owner.name] = params.index(call.args[0].id)
        self._helpers = helpers
        for owner in owners:
            self._scope(owner.body, {}, {})

    @staticmethod
    def _is_call(node, name):
        return isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == name

    def _names_of(self, call, loops):
        """The subcommand name(s) an add_parser call or a helper call gives, or None."""
        if self._is_call(call, 'add_parser') and call.args:
            arg = call.args[0]
        elif isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id in self._helpers:
            index = self._helpers[call.func.id]
            arg = call.args[index] if len(call.args) > index else None
        else:
            return None
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            return (arg.value,)
        if isinstance(arg, ast.Name) and arg.id in loops:
            return loops[arg.id]
        return None

    def _scope(self, statements, binding, loops):
        """Walks one scope's statements in order, so that a name bound to a subparser
        (x = sub.add_parser('name')) gives its add_argument calls an owner."""
        for node in statements:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue        # a scope of its own, walked when it builds a parser
            if isinstance(node, ast.ClassDef):
                self._scope(node.body, {}, {})
            elif isinstance(node, (ast.For, ast.AsyncFor)):
                inner = dict(loops)
                try:
                    values = ast.literal_eval(node.iter)
                except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
                    values = None
                if isinstance(values, (tuple, list)):
                    if isinstance(node.target, ast.Name) and all(isinstance(v, str) for v in values):
                        inner[node.target.id] = tuple(values)
                    elif isinstance(node.target, ast.Tuple):
                        for index, element in enumerate(node.target.elts):
                            column = [v[index] for v in values if isinstance(v, (tuple, list)) and len(v) > index]
                            if isinstance(element, ast.Name) and column and all(isinstance(v, str) for v in column):
                                inner[element.id] = tuple(column)
                elif isinstance(node.iter, (ast.Tuple, ast.List)) and isinstance(node.target, ast.Name):
                    # for kind in (ask, colour): kind.add_argument(...) is each of theirs
                    owners = set()
                    for element in node.iter.elts:
                        if isinstance(element, ast.Name) and isinstance(binding.get(element.id), tuple):
                            owners.update(binding[element.id])
                    binding = dict(binding)
                    if owners:
                        binding[node.target.id] = tuple(sorted(owners))
                    else:
                        binding.pop(node.target.id, None)
                self._scope(node.body, binding, inner)
                self._scope(node.orelse, binding, loops)
            elif isinstance(node, (ast.If, ast.While)):
                for call in ast.walk(node.test):
                    self._call(call, binding, loops)
                self._scope(node.body, binding, loops)
                self._scope(node.orelse, binding, loops)
            elif isinstance(node, (ast.With, ast.AsyncWith)):
                for item in node.items:
                    for call in ast.walk(item.context_expr):
                        self._call(call, binding, loops)
                self._scope(node.body, binding, loops)
            elif isinstance(node, ast.Try) or type(node).__name__ == 'TryStar':
                for part in (node.body, node.orelse, node.finalbody, *[h.body for h in node.handlers]):
                    self._scope(part, binding, loops)
            else:
                if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                    names = self._names_of(node.value, loops)
                    if names:
                        binding[node.targets[0].id] = names
                    else:
                        binding.pop(node.targets[0].id, None)
                for call in ast.walk(node):
                    self._call(call, binding, loops)

    def _call(self, call, binding, loops):
        names = self._names_of(call, loops)
        if names:
            self._subcommands.update(names)
        if not self._is_call(call, 'add_argument'):
            return
        receiver = call.func.value
        owners = None
        if isinstance(receiver, ast.Name):
            owners = binding.get(receiver.id)
        elif isinstance(receiver, ast.Call):
            owners = self._names_of(receiver, loops)
        options = [a.value for a in call.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
        keywords = {k.arg: k.value for k in call.keywords if k.arg}
        flags = [o for o in options if o.startswith('-')]
        if not flags:
            choices = keywords.get('choices')
            if owners is None and options and isinstance(choices, (ast.Tuple, ast.List)) and \
                    all(isinstance(c, ast.Constant) and isinstance(c.value, str) for c in choices.elts) and \
                    not self._subcommands:
                self._subcommands.update(c.value for c in choices.elts)
            return
        action = keywords.get('action')
        valueless = isinstance(action, ast.Constant) and action.value in (
            'store_true', 'store_false', 'store_const', 'count', 'help', 'version', 'append_const')
        nargs = keywords.get('nargs')
        if isinstance(nargs, ast.Constant) and nargs.value in (0, '?'):
            valueless = valueless or nargs.value == 0
        for flag in flags:
            self._flags.setdefault(flag, set()).update(owners or ('*',))
            self._takes_value[flag] = not valueless


class Tree:
    """The repository as files on disk, read lazily: only what a claim asks about is read."""

    def __init__(self, root, history=None):
        self.root = Path(root).resolve()
        self.history = Path(history).resolve() if history else self.root
        self.history_named = bool(history)
        if history and not (self.history / '.git').exists():
            # a mistyped --history must not quietly leave every commit unchecked
            raise ValueError(f'{history} is not a git repository, so it has no history to look in')
        self._text, self._py, self._headings, self._routes, self._words = {}, {}, {}, {}, {}

    def _git(self, *args, where=None):
        try:
            done = subprocess.run(['git', '-C', str(where or self.root), *args], capture_output=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return done.stdout.decode('utf-8', 'replace') if done.returncode == 0 else None

    @staticmethod
    def _pruned(path):
        parts = path.split('/')[:-1]
        return bool(PRUNE.intersection(parts)) or any(p.endswith('.egg-info') for p in parts) or \
            path.startswith(tuple(p + '/' for p in PRUNE_PATHS))

    def kept_out(self, paths):
        """Those of `paths` git keeps out of a release (released.py); none where git cannot
        be asked, so that such a tree is judged with all it holds."""
        if not (self.root / '.git').exists():
            return set()
        try:
            return released.kept_out(self.root, paths)
        except (OSError, subprocess.CalledProcessError):
            return set()

    @cached_property
    def _listing(self):
        """(every file on the disk that is the tree's, the files git tracks or None when
        the tree is walked without git). Both ways leave out the same folders. A file git
        keeps out of a release is not the tree's, where git lists it. A tree walked without
        git cannot ask it and is taken whole: a copy made as a release is made (git archive)
        holds no such file, and any other copy is judged with all it holds, which finds too
        much sooner than too little."""
        listed = None
        if (self.root / '.git').exists():
            # H: in git, ?: new, R: in git but deleted from the disk
            listed = self._git('ls-files', '-z', '-t', '--cached', '--others', '--deleted', '--exclude-standard')
        if listed is not None:
            entries = [e for e in listed.split('\0') if len(e) > 2 and not e.endswith('/')]
            gone = {e[2:] for e in entries if e[0] == 'R'}
            tracked = {e[2:] for e in entries if e[0] not in '?R' and e[2:] not in gone}
            others = {e[2:] for e in entries if e[0] == '?' and not self._pruned(e[2:])}
            passed = self.kept_out(tracked | others)
            return (tracked | others) - passed, tracked - passed
        found = set()
        for folder, dirs, names in os.walk(self.root):
            rel = os.path.relpath(folder, self.root).replace(os.sep, '/')
            dirs[:] = [d for d in dirs if d not in PRUNE and not d.endswith('.egg-info') and
                       (d if rel == '.' else f'{rel}/{d}') not in PRUNE_PATHS]
            for name in names:
                found.add(name if rel == '.' else f'{rel}/{name}')
        return found, None

    @cached_property
    def files(self):
        return self._listing[0]

    @cached_property
    def dirs(self):
        out = set()
        for path in self.files:
            parts = path.split('/')[:-1]
            for i in range(1, len(parts) + 1):
                out.add('/'.join(parts[:i]))
        return out

    @cached_property
    def by_name(self):
        out = {}
        for path in self.files | self.dirs:
            out.setdefault(path.rsplit('/', 1)[-1], []).append(path)
        return out

    @cached_property
    def extensions(self):
        return {PurePosixPath(p).suffix.lower() for p in self.files if PurePosixPath(p).suffix}

    @cached_property
    def top_folders(self):
        return {d for d in self.dirs if '/' not in d}

    @cached_property
    def docs(self):
        """The repository's docs: the Markdown files git tracks (every one on the disk when
        the tree has no git), so a checkout and a copy of it read the same ones. An
        untracked doc is read only when it is named."""
        tracked = self._listing[1]
        pool = self.files if tracked is None else tracked
        return sorted(p for p in pool if p.endswith('.md') and not app_files.vendor(p))

    def exists(self, rel, folder=None):
        rel = rel.strip('/')
        if folder is True:
            return rel in self.dirs
        if folder is False:
            return rel in self.files
        return rel in self.files or rel in self.dirs or rel == ''

    def glob(self, pattern, folder=None):
        pool = self.dirs if folder else (self.files | self.dirs)
        return [p for p in pool if fnmatch.fnmatchcase(p, pattern)]

    def text(self, rel):
        if rel not in self._text:
            try:
                self._text[rel] = (self.root / rel).read_text(encoding='utf-8', errors='replace')
            except OSError:
                self._text[rel] = ''
        return self._text[rel]

    def py(self, rel):
        if rel not in self._py:
            self._py[rel] = PyInfo(self.text(rel))
        return self._py[rel]

    def headings(self, rel):
        if rel not in self._headings:
            self._headings[rel] = headings(self.text(rel))
        return self._headings[rel]

    @cached_property
    def code_files(self):
        return [p for p in sorted(self.files)
                if PurePosixPath(p).suffix.lower() in CODE_EXTENSIONS and not p.startswith(NOT_CODE)]

    @cached_property
    def code(self):
        """Every code file's text, as one: what "named by the code" looks in."""
        return '\n'.join(self.text(path) for path in self.code_files)

    @cached_property
    def code_index(self):
        """What the code names, worked out once for each version of it (kept in the cache
        by a hash of every code file's path and text): its words, the classes and
        namedtuples of its Python files, the names it imports from outside the project,
        and the names its JavaScript defines."""
        digest = hashlib.sha1()
        for path in self.code_files:
            digest.update(path.encode() + b'\0' + self.text(path).encode('utf-8', 'replace') + b'\0')
        cache = _cache_file(digest.hexdigest(), 'code')
        held = _read_json(cache) if cache else None
        if isinstance(held, dict) and {'words', 'classes', 'imports', 'js', 'flags', 'units'} <= set(held):
            held['words'] = set(held['words'])
            return held
        own = set(self.py_modules) | {*app_files.PACKAGES, 'tests', 'tools'}
        classes, imports, js = {}, set(), {}
        importing = re.compile(r'^[ \t]*(?:from[ \t]+([\w.]+)[ \t]+import[ \t]+([^\n#]+)|import[ \t]+([^\n#]+))', re.M)
        for path in self.code_files:
            text = self.text(path)
            if path.endswith('.py'):
                names = re.findall(r'^[ \t]*class[ \t]+([A-Za-z_]\w*)', text, re.M)
                if 'namedtuple' in text:
                    names += re.findall(r'^[ \t]*([A-Za-z_]\w*)[ \t]*=[ \t]*(?:collections\.)?namedtuple\(', text, re.M)
                for name in names:
                    classes.setdefault(name, []).append(path)
                for frm, what, plain in importing.findall(text):
                    if frm and not frm.startswith('.') and frm.split('.')[0] not in own:
                        imports.update(n for n in re.split(r'[,()\s]+', what) if n and n != 'as' and IDENT.fullmatch(n))
                    elif plain:
                        for part in plain.split(','):
                            bits = part.split()
                            if bits and bits[0].split('.')[0] not in own:
                                imports.add(bits[-1] if len(bits) == 3 else bits[0].split('.')[0])
            elif path.endswith(('.js', '.mjs')):
                names = set(re.findall(r'(?:function\*?|const|let|var|class)[ \t]+([A-Za-z_$][\w$]*)', text))
                for group in re.findall(r'export[ \t]*\{([^}]*)\}', text):
                    names.update(re.findall(r'(?:\bas[ \t]+)?([A-Za-z_$][\w$]*)', group))
                for name in names:
                    js.setdefault(name, []).append(path)
        index = {'words': _words(self.code.encode('utf-8', 'replace')), 'classes': classes,
                 'imports': sorted(imports), 'js': js, 'flags': sorted(_flags(self.code)), 'units': _units_in(self.code)}
        if cache:
            _write_json(cache, {**index, 'words': sorted(index['words'])}, keep=4)
        return index

    @property
    def code_words(self):
        """Every word of the code, and every run of a hyphenated word's parts (the code's
        `rgb-screensaver-bench` gives `rgb-screensaver` too)."""
        return self.code_index['words']

    def named_in_code(self, word):
        """True when the code has the word: a name as a whole word, and other text (a file
        name, a flag) with nothing of a longer name right before it, so `board.js` is not
        `case-board.js`. A text the doc writes as a tail (`-beads.js`) is looked for as one."""
        if re.fullmatch(r'[A-Za-z0-9_$]+(?:-[A-Za-z0-9_$]+)*', word):
            return word in self.code_words
        code = self.code
        if word.startswith('-') and not word.startswith('--'):
            return word in code
        at = code.find(word)
        while at >= 0:
            if at == 0 or not (code[at - 1].isalnum() or code[at - 1] in '_$.-'):
                return True
            at = code.find(word, at + 1)
        return False

    @cached_property
    def py_modules(self):
        """A Python module's plain name -> the files that have it (ledlab/kinds.py is `kinds`).
        An empty __init__.py only makes its folder a package and names nothing: a page's
        `map.devices` is a field of an answer, not something in ledlab/map/."""
        out = {}
        for path in self.files:
            if path.endswith('.py') and not app_files.vendor(path):
                p = PurePosixPath(path)
                if p.name == '__init__.py' and not self.text(path).strip():
                    continue
                name = p.parent.name if p.name == '__init__.py' else p.stem
                out.setdefault(name, []).append(path)
        return out

    @property
    def classes(self):
        """A class name -> the Python files that define it (found by text, so only those
        files are parsed)."""
        return self.code_index['classes']

    @property
    def code_flags(self):
        """Every --flag the code spells."""
        return set(self.code_index['flags'])

    @cached_property
    def library_names(self):
        """Names the code imports from outside the project, and Python's own modules: a
        dotted name starting with one is a library's, not this project's."""
        return set(sys.stdlib_module_names) | set(self.code_index['imports'])

    @property
    def js_names(self):
        """A name the page's JavaScript defines at any level -> the files that do."""
        return self.code_index['js']

    def js_defines(self, rel, name):
        text = self.text(rel)
        word = re.escape(name)
        return re.search(r'(?:function\*?|const|let|var|class)[ \t]+' + word + r'\b|\b' + word +
                         r'[ \t]*(?:=(?!=)|:)|^[ \t]*(?:async[ \t]+)?' + word + r'[ \t]*\(|export[ \t]*\{[^}]*\b' +
                         word + r'\b', text, re.M) is not None

    def word_in(self, rel, name):
        if rel not in self._words:
            self._words[rel] = set(re.findall(r'[A-Za-z0-9_$]+', self.text(rel)))
        if re.fullmatch(r'[A-Za-z0-9_$]+', name):
            return name in self._words[rel]
        return re.search(r'(?<![\w$])' + re.escape(name) + r'(?![\w$])', self.text(rel)) is not None

    def routes(self, rel):
        """(method or None, route) for every path a server file compares a request's path
        with; a route ending in '/{}' takes one more part."""
        if rel in self._routes:
            return self._routes[rel]
        out = set()
        try:
            tree = ast.parse(self.text(rel))
        except SyntaxError:
            tree = ast.Module(body=[], type_ignores=[])

        def method_of(test):
            for node in ast.walk(test):
                if isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.Eq):
                    left = node.left
                    if (isinstance(left, ast.Name) and left.id == 'method') or \
                            (isinstance(left, ast.Attribute) and left.attr == 'command'):
                        right = node.comparators[0]
                        if isinstance(right, ast.Constant) and right.value in HTTP_METHODS:
                            return right.value
            return None

        def strings(node):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                return [node.value]
            if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
                return [e.value for e in node.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            return []

        def compares(node, method):
            for inner in ast.walk(node):
                if not isinstance(inner, ast.Compare):
                    continue
                for op, right in zip(inner.ops, inner.comparators):
                    values = strings(right)
                    if values and all(v.startswith('/') for v in values):
                        for value in values:
                            out.add((method, value))
                    elif values and isinstance(inner.left, ast.Subscript) and isinstance(op, ast.Eq) and \
                            isinstance(right, (ast.List, ast.Tuple)):
                        out.add((method, '/' + '/'.join(values) + '/{}'))

        def visit(node, method):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith('do_') and \
                    node.name[3:] in HTTP_METHODS:
                method = node.name[3:]
            if isinstance(node, (ast.If, ast.While)):
                here = method_of(node.test) or method
                compares(node.test, here)
                for child in node.body:
                    visit(child, here)
                for child in node.orelse:
                    visit(child, method)
                return
            if isinstance(node, (ast.Expr, ast.Return, ast.Assign)):
                compares(node, method)
            for child in ast.iter_child_nodes(node):
                if isinstance(child, ast.stmt) or isinstance(child, (ast.FunctionDef, ast.ClassDef)):
                    visit(child, method)
        visit(tree, None)
        # a module-level table of paths (ASSETS = {'/assets/case-view.js': ..., **{f'/assets/three/{name}': ...}})
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
                keys = list(node.value.keys)
                for value in node.value.values:
                    if isinstance(value, ast.DictComp):
                        keys.append(value.key)
                for key in keys:
                    if isinstance(key, ast.Constant) and isinstance(key.value, str) and key.value.startswith('/'):
                        out.add((None, key.value))
                    elif isinstance(key, ast.JoinedStr):
                        text = ''.join(v.value if isinstance(v, ast.Constant) else '{}' for v in key.values)
                        if text.startswith('/'):
                            out.add((None, text))
        self._routes[rel] = out
        return out

    @cached_property
    def has_history(self):
        """Whether git here holds the project's history. A repository named with --history
        is taken at its word; the tree's own git counts only with COPY_COMMITS commits or
        more, since a copy of the tree (git archive, git init, a commit or a few of an
        agent's own) knows none of the commits a doc names."""
        if not (self.history / '.git').exists():
            return False
        return len(self.landed) >= (1 if self.history_named else COPY_COMMITS)

    @cached_property
    def landed_tips(self):
        """Where main and the remote branches stand now."""
        listed = self._git('for-each-ref', '--format=%(objectname)', *LANDED, where=self.history) or ''
        return sorted(set(listed.split()))

    @cached_property
    def landed(self):
        """The commits main and the remote branches reach: the project's past. A commit only
        an agent's own branch holds, one that --amend or a rebase replaced, a dropped stash,
        is in git's store but not in this."""
        if not self.landed_tips:
            return []
        return (self._git('rev-list', *self.landed_tips, where=self.history) or '').split()

    @cached_property
    def _landed_prefixes(self):
        out = {}
        for commit in self.landed:
            out.setdefault(commit[:7], []).append(commit)
        return out

    def has_landed(self, value):
        """True when the hash (7 to 40 hex digits) names a commit main or a remote branch has."""
        return any(c.startswith(value) for c in self._landed_prefixes.get(value[:7], ()))

    def in_store(self, value):
        """True when git's store has the hash as a commit at all (for the message only)."""
        return self._git('cat-file', '-e', value + '^{commit}', where=self.history) is not None

    @cached_property
    def history_words(self):
        """Every word the code's removed lines held, in the commits main and the remote
        branches reach: a word the code no longer names but once did. (A word the code
        names now is in the code.) Kept in a cache by the commits it covers, so a run reads
        only the commits made since; a reading git did not finish is never kept, and
        history_failed then says that what was not found cannot be told."""
        commits = self.landed
        cache = _cache_file(str(self.history.resolve()), 'history')
        held = _read_json(cache) if cache else None
        words, flags, files, paths, covered = set(), set(), set(), set(), set()
        if isinstance(held, dict) and set(held.get('commits', ())) <= set(commits):
            words, flags, files = set(held.get('words', ())), set(held.get('flags', ())), set(held.get('files', ()))
            paths, covered = set(held.get('paths', ())), set(held.get('commits', ()))
        todo = [c for c in commits if c not in covered]
        self._history_failed = False
        if todo:
            read = self._removed_words(todo if covered else None)
            listed = self._paths_of(todo if covered else None)
            if read is None or listed is None:
                self._history_failed = True         # nothing of this reading is kept
            else:
                words |= read[0]
                flags |= read[1]
                files |= read[2]
                paths |= listed
                if cache:
                    _write_json(cache, {'commits': commits, 'words': sorted(words), 'flags': sorted(flags),
                                        'files': sorted(files), 'paths': sorted(paths)}, keep=4)
        self._history_paths, self._history_flags, self._history_files = paths, flags, files
        return words

    @property
    def history_failed(self):
        """True when git could not read the history this run (a failure or a timeout)."""
        if not self.has_history:
            return False
        self.history_words
        return self._history_failed

    def _log(self, options, commits, paths=()):
        """git log's output over these commits (None: all that landed), or None when git did
        not finish it: then nothing of it may be taken for the whole history."""
        if not commits and not self.landed_tips:
            return b''
        args = ['git', '-C', str(self.history), 'log', *options,
                *(['--stdin', '--no-walk=unsorted'] if commits else self.landed_tips), '--', *paths]
        try:
            done = subprocess.run(args, input='\n'.join(commits or []).encode(), capture_output=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return done.stdout if done.returncode == 0 else None

    def _paths_of(self, commits):
        listed = self._log(['--format=', '--name-only', '--no-renames'], commits)
        if listed is None:
            return None
        out = set()
        for path in set(listed.decode('utf-8', 'replace').split('\n')):
            if path:
                parts = path.split('/')
                for i in range(1, len(parts) + 1):
                    out.add('/'.join(parts[:i]))
        return out

    def _removed_words(self, commits):
        """The words, flags and file names of every line the code had in these commits
        (None: in all that landed); None when git did not finish. Each line a commit ever
        had was added by one (the first commit's too), so the added lines are all of them:
        a name HEAD has and the working tree has just renamed counts as once named."""
        patch = self._log(['--format=', '-p', '-U0', '--no-color', '--no-ext-diff', '--no-renames', '--diff-filter=AM'],
                          commits, [*('*' + e for e in sorted(CODE_EXTENSIONS)), *(f':(exclude){p}' for p in NOT_CODE)])
        if patch is None:
            return None
        # the lines, without their comments: a name a comment once mentioned (another
        # program's, often) was never the code's own
        had, mark = [], b'#'
        for line in patch.split(b'\n'):
            if line.startswith(b'diff --git '):
                mark = b'//' if line.rsplit(b'.', 1)[-1] in SLASH_COMMENTS else b'#'
            elif line.startswith(b'+') and not line.startswith(b'+++'):
                code = line[1:]
                cut = code.find(mark)
                had.append(code if cut < 0 else code[:cut])
        had = b'\n'.join(had)
        text = had.decode('utf-8', 'replace')
        return _words(had), _flags(text), set(FILE_WORD.findall(text))

    @property
    def history_paths(self):
        """Every path any commit had, and its folders."""
        self.history_words
        return self._history_paths

    @property
    def history_flags(self):
        """Every --flag the code's removed lines spelled, in any commit."""
        self.history_words
        return self._history_flags

    @property
    def history_files(self):
        """Every file name the code's removed lines spelled (case.json), in any commit."""
        self.history_words
        return self._history_files

    @cached_property
    def history_names(self):
        return {p.rsplit('/', 1)[-1] for p in self.history_paths}

    @cached_property
    def refs(self):
        listed = self._git('for-each-ref', '--format=%(refname)', where=self.history) or ''
        out = set()
        for ref in listed.split():
            for prefix in ('refs/heads/', 'refs/remotes/', 'refs/tags/'):
                if ref.startswith(prefix):
                    name = ref[len(prefix):]
                    out.add(name)
                    if prefix == 'refs/remotes/' and '/' in name:
                        out.add(name.split('/', 1)[1])
        return out

    def ps1_params(self, rel):
        """The parameters a PowerShell script's param(...) block declares, in lower case."""
        text = self.text(rel)
        m = re.search(r'(?im)^[ \t]*param[ \t]*\(', text)
        if not m:
            return set()
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {'(': 1, ')': -1}.get(text[i], 0)
            i += 1
        block = re.sub(r'\[[^\]]*\]', ' ', text[m.end():i - 1])      # [Parameter(...)], [string], [switch]
        block = re.sub(r'=[^,\n]*', '', block)                          # default values
        return {name.lower() for name in re.findall(r'\$(\w+)', block)}

    @cached_property
    def ps1_scripts(self):
        return sorted(p for p in self.files if p.endswith('.ps1'))

    @cached_property
    def subcommand_files(self):
        """A subcommand's name -> the project's command-line files (ledlab/, tools/) that
        have it."""
        out = {}
        for path in sorted(self.files):
            if path.endswith('.py') and path.startswith((*APP, 'tools/')) and not path.startswith(NOT_CODE) and \
                    ('add_parser' in self.text(path) or 'choices=' in self.text(path)):
                for sub in self.py(path).subcommands:
                    out.setdefault(sub, []).append(path)
        return out

    @property
    def code_units(self):
        """The units the code names as units: with their ending (`OpenLinkHub.service`),
        after systemd-run's --unit, in a UNIT name, or after systemctl's verb or
        journalctl's -u. A word alone is not one: `case-strip` is a light's name, and was
        once a unit too."""
        return set(self.code_index['units'])

    @cached_property
    def units(self):
        """This project's systemd units: unit files in the tree (name and plain name)."""
        out = set()
        for path in self.files:
            name = path.rsplit('/', 1)[-1]
            if name.endswith(UNIT_SUFFIXES):
                out.add(name)
                out.add(name.rsplit('.', 1)[0])
        return out


# ---------------------------------------------------------------------------
# Checking

class Skip(Exception):
    def __init__(self, rule, why=''):
        super().__init__(rule)
        self.rule, self.why = rule, why


class Report:
    def __init__(self):
        self.findings, self.skipped_claims = [], []
        self.checked, self.skipped = Counter(), Counter()
        self.unchecked = 0
        self.docs = 0


class Checker:
    def __init__(self, tree):
        self.tree = tree
        self.report = Report()
        self.context = ''           # the words of the paragraph (or the block line) being read
        self.in_command = False     # a claim inside a command: an instruction, never history

    # -- recording

    @staticmethod
    def _listed(doc, text, entries):
        for entry in entries:
            if entry['claim'] == text and (not entry.get('docs') or
                                            any(fnmatch.fnmatchcase(doc, d) for d in entry['docs'])):
                return entry
        return None

    def claim(self, kind, doc, line, text, check, *args):
        """Runs one check: it returns None (true), a problem, or raises Skip."""
        entry = self._listed(doc, text, NOT_OURS)
        if entry:
            self._skip(doc, line, text, 'listed', entry['why'])
            return
        entry = self._listed(doc, text, HISTORY)
        if entry and (self.in_command or entry.get('near', '') not in self.context):
            entry = None            # the same name elsewhere in the doc is checked as ever
        if entry:
            if self.tree.has_history and not self.tree.history_failed and not self._once_in_git(text):
                self.report.checked[kind] += 1
                self.report.findings.append({'doc': doc, 'line': line, 'claim': text,
                                             'problem': 'kept as history, but git never had it'})
            else:
                self._skip(doc, line, text, 'history', entry['why'])
            return
        try:
            problem = check(*args)
        except Skip as skip:
            self._skip(doc, line, text, skip.rule, skip.why)
            return
        self.report.checked[kind] += 1
        if problem:
            self.report.findings.append({'doc': doc, 'line': line, 'claim': text, 'problem': problem})

    def _once_in_git(self, text):
        """True when some commit had the path, or the code's lines once held the name."""
        name = text.strip().rstrip('/')
        plain = name.rsplit('.', 1)[0] if name.endswith(UNIT_SUFFIXES) else name
        return (name in self.tree.history_paths or any(p.endswith('/' + name) for p in self.tree.history_paths)
                or plain in self.tree.history_words or name in self.tree.history_files)

    def _skip(self, doc, line, text, rule, why):
        self.report.skipped[rule] += 1
        self.report.skipped_claims.append({'doc': doc, 'line': line, 'claim': text, 'rule': rule, 'why': why})

    # -- paths

    def resolve(self, raw, doc, folder=None):
        """The tree paths a written path names: [] when it names none. Raises Skip for a
        path that is not this repository's."""
        path = raw.strip()
        path = re.sub(r':\d+(?:-\d+)?$', '', path)
        path = re.sub(r'^\.\\(?=[^\\])', '', path)       # .\tools\windows\x.ps1 is tools\windows\x.ps1
        if path.startswith(('http://', 'https://', 'ftp://', 'mailto:')):
            raise Skip('web')
        if re.match(r'^[A-Za-z]:\\|^%\w+%|^\\\\', path) or ('\\' in path and '/' not in path and
                                                            path.split('\\')[0] not in self.tree.top_folders):
            raise Skip('windows')
        path = path.replace('\\', '/')
        home = _home().replace('\\', '/')
        root = str(self.tree.root).replace('\\', '/')
        if path.startswith('~'):
            path = home + path[1:]
        for base in (root,):
            if path == base or path.startswith(base + '/'):
                path = path[len(base):].lstrip('/') or '.'
                break
        else:
            # from the top of a disk: /dev, ~ on this PC, or C:/Users/... on Windows
            if path.startswith('/') or re.match(r'^[A-Za-z]:/', path):
                raise Skip('outside')
        wants_folder = True if path.endswith('/') else folder
        path = path.rstrip('/')
        if path in ('', '.'):
            return ['.']
        pattern = re.sub(r'<[^>]*>|\{[^}]*\}|…|\.\.\.(?=/|$)', '*', path)
        docdir = str(PurePosixPath(doc).parent)
        candidates = [os.path.normpath(pattern).replace(os.sep, '/')]
        if docdir != '.':
            candidates.append(os.path.normpath(f'{docdir}/{pattern}').replace(os.sep, '/'))
        for candidate in candidates:
            if candidate.startswith('..'):
                continue
            if '*' in candidate or '?' in candidate:
                found = self.tree.glob(candidate, wants_folder)
                if found:
                    return found
            elif self.tree.exists(candidate, wants_folder):
                return [candidate]
        # the end of a path in the tree (screensaver/engine.py), or a name alone (kinds.py)
        clean = pattern.lstrip('./')
        if clean.startswith('..'):
            return []
        pool = self.tree.dirs if wants_folder else (self.tree.files | self.tree.dirs)
        if '/' not in clean and '*' not in clean:
            return [p for p in self.tree.by_name.get(clean, []) if p in pool]
        return [p for p in pool if fnmatch.fnmatchcase(p, clean) or fnmatch.fnmatchcase(p, '*/' + clean)]

    def check_path(self, raw, doc, folder=None):
        found = self.resolve(raw, doc, folder)
        if found:
            return None
        path = re.sub(r'^\.\\(?=[^\\])', '', raw.strip()).replace('\\', '/')
        path = re.sub(r':\d+(?:-\d+)?$', '', path).rstrip('/')
        name = path.rsplit('/', 1)[-1]
        suffix = PurePosixPath(name).suffix.lower()
        applies, problem = self._hub_source(path)
        if applies:
            return problem
        if '<' in path or '*' in path or '{' in path:
            # a pattern must match something. Only a folder whose last part is a placeholder
            # (`scenes/<name>_next/`), or a scene's reworked copy beside it
            # (`themes/<name>/screensaver_next/`), there only while a scene is reworked, may rest
            # on the folder before it.
            parts = path.split('/')
            first = next(i for i, part in enumerate(parts) if re.search(r'[<*{]', part))
            rework = first < len(parts) - 1 and parts[-1].endswith('_next')
            if '*' not in path and (first == len(parts) - 1 or rework) and (raw.strip().endswith(('/', '\\')) or folder is True):
                head = '/'.join(parts[:-1])
                if head and self.resolve(head + '/', doc, True):
                    return None
                return 'nothing matches it, and its folder is not in the tree'
            return 'nothing matches it'
        if '/' not in path:
            # a file name alone: the tree's or the code's now; else stale if git or the code
            # had it once (whatever its kind); else another machine's or program's
            if self.tree.named_in_code(name):
                return None
            if self.tree.has_history and name in self.tree.history_names:
                return 'no file of that name in the tree (git had one once)'
            if self._was_named(name):
                return 'no file of that name in the tree, and the code no longer names it (it once did)'
            if suffix and suffix not in self.tree.extensions:
                raise Skip('foreign', f'the tree has no {suffix} file')
            if suffix not in OWN_SOURCES:
                if not self.tree.has_history or self.tree.history_failed:
                    raise Skip('no-history', 'whether the tree ever had it cannot be told')
                raise Skip('never-ours', 'no commit of this repository had a file of that name')
            return 'no file of that name in the tree, and the code does not name it'
        if self.tree.has_history and path in self.tree.refs:
            return None
        if not self.tree.has_history and re.fullmatch(r'[\w.-]+/[\w.-]+', path) and \
                path.split('/')[0] not in self.tree.top_folders:
            raise Skip('no-history', 'it may be a branch')
        if self.tree.has_history and (path in self.tree.history_paths or
                                      any(p.endswith('/' + path) for p in self.tree.history_paths)):
            return 'not in the tree (git had it once)'
        return 'not in the tree'

    def _hub_source(self, path):
        """(False, None) when the path is not the hub service's own source; one that is, is
        skipped: its paths start with src/ or database/ (the tree has neither), and that
        source is another program's, in no folder of this repository."""
        if path.split('/')[0] in HUB_SOURCE_TOPS and path.split('/')[0] not in self.tree.top_folders:
            raise Skip('unbuilt')
        # An older tree has the script that fetched that source into a folder git ignores:
        # there the folder is the script's to make, and a doc may name it. On any other tree it is a path like any.
        if (path + '/').startswith(HUB_FETCHED[0] + '/') and HUB_FETCHED[1] in self.tree.files:
            raise Skip('unbuilt')
        return False, None

    def check_link(self, target, doc):
        target = target.strip()
        if not target or target.startswith(('http://', 'https://', 'mailto:', 'ftp://')):
            raise Skip('web')
        path, _, anchor = target.partition('#')
        if path:
            path = re.sub(r'%20', ' ', path)
            if path.startswith('/'):
                raise Skip('outside')
            docdir = PurePosixPath(doc).parent
            rel = os.path.normpath(str(docdir / path)).replace(os.sep, '/')
            if rel.startswith('..'):
                return 'points outside the repository'
            if not self.tree.exists(rel):
                if self.resolve(path, '.', None):
                    return 'not found from the doc\'s folder (it is from the repository\'s root)'
                return 'no such file'
        else:
            rel = doc
        if anchor:
            if not rel.endswith('.md'):
                return None
            anchors, _ = self.tree.headings(rel)
            if anchor.lower() not in anchors:
                return f'{rel} has no heading with the anchor #{anchor}'
        return None

    def check_section(self, target, title, doc, quote=False):
        rel = self._doc_path(target, doc)
        if rel is None:
            raise Skip('unresolved', 'the doc it names is not found, which is a finding of its own')
        _, titles = self.tree.headings(rel)
        wanted = _plain(title)
        for heading in titles:
            if heading == wanted or (heading.startswith(wanted) and not heading[len(wanted):len(wanted) + 1].isalnum()):
                return None
        if quote:
            # "the words" in a doc: a heading of it, or words it has
            if ' '.join(title.split()) in ' '.join(self.tree.text(rel).split()):
                return None
            return f'{rel} has no heading "{title}" and not those words'
        return f'{rel} has no heading "{title}" (nor a paragraph or list item that starts with it)'

    def _doc_path(self, target, doc):
        target = target.split('#')[0].strip('`')
        if not target:
            return doc
        try:
            found = self.resolve(target, doc, False)
        except Skip:
            return None
        docdir = str(PurePosixPath(doc).parent)
        for preferred in (os.path.normpath(f'{docdir}/{target}'), os.path.normpath(target)):
            if preferred in found:
                return preferred
        found = sorted(f for f in found if f.endswith('.md'))
        return found[0] if found else None

    # -- names

    def _modules(self, name, doc):
        """The Python files a module's dotted name may be, and the rest of the name: a
        package path first (ledlab.machine, tests.test_rig), then a module's plain name
        anywhere in the tree (kinds is ledlab/kinds.py; tools is ledlab/screensaver/tools.py
        when tools/ has no such module)."""
        parts = name.split('.')
        if parts[0] in (*app_files.PACKAGES, 'tests', 'tools'):
            for n in range(len(parts), 0, -1):
                base = '/'.join(parts[:n])
                for candidate in (base + '.py', base + '/__init__.py'):
                    if self.tree.exists(candidate, False):
                        return [candidate], parts[n:]
        files = self.tree.py_modules.get(parts[0], [])
        docdir = str(PurePosixPath(doc).parent)
        near = [f for f in files if f.startswith(docdir + '/')] if docdir != '.' else []
        return (near or sorted(files)), parts[1:]

    def check_dotted(self, text, doc):
        name = text[:-2] if text.endswith('()') else text
        parts = name.split('.')
        first = parts[0]
        files, rest = self._modules(name, doc)
        if files:
            if not rest or any(self._defined(path, rest) for path in files):
                return None
            # the page's object of the same name (board.sockets: case-board.js's board)
            for js in (app_files.path(self.tree.root, f'ledlab/case-{first}.js') or f'ledlab/case-{first}.js',
                       app_files.path(self.tree.root, f'ledlab/{first}.js') or f'ledlab/{first}.js'):
                if self.tree.exists(js, False) and self.tree.word_in(js, rest[-1]):
                    return None
            if self._was_named(rest[-1]) is False and first in self.tree.library_names:
                raise Skip('library', first)
            return f'{" or ".join(files)} defines no {".".join(rest)}{self._once(rest[-1])}'
        if first in self.tree.classes:
            if len(parts) == 1:
                return None
            for path in self.tree.classes[first]:
                if self.tree.py(path).member(first, parts[1]):
                    return None
            if first in self.tree.library_names:
                raise Skip('library', f'{first} is also a library name the code imports')
            return f'{first} ({", ".join(sorted(self.tree.classes[first]))}) has no {parts[1]}'
        js = self.tree.js_names.get(first, [])
        if js and first[0].isupper():
            if any(self.tree.word_in(p, parts[1]) for p in js):
                return None
            return f'{first} ({", ".join(sorted(js))}) has no {parts[1]}'
        if first in self.tree.library_names:
            raise Skip('library', first)
        if self.tree.named_in_code(name):
            return None
        # an attribute of a variable, or another program's name (org.gnome.Mutter...)
        attribute = parts[-1]
        if self.tree.named_in_code(attribute):
            return None
        self._history_says(attribute)
        return f'the code does not know {attribute} (it once did)'

    def _history_says(self, word):
        """For a name the code does not have now: returns when some commit of the code had
        it (so the doc is stale), else raises Skip, since a name the code never had is
        another program's (and without history that cannot be told)."""
        was = self._was_named(word)
        if was is None:
            raise Skip('no-history', 'whether the code ever named it cannot be told')
        if not was:
            raise Skip('never-ours', 'no commit of the code ever named it')

    def _was_named(self, word):
        """True when some commit of the code named the word, False when none did, and
        None without history to look in (or when git could not read it this time)."""
        if not self.tree.has_history:
            return None
        if word in self.tree.history_words or word in self.tree.history_files:
            return True
        return None if self.tree.history_failed else False

    def _once(self, word):
        return ' (the code named it once)' if self._was_named(word) else ''

    def _defined(self, path, rest):
        if path.endswith('.py'):
            info = self.tree.py(path)
            head = rest[0]
            if info.defines(head):
                if len(rest) == 1:
                    return True
                if info.has_class(head):
                    return info.member(head, rest[1])
                return self.tree.word_in(path, rest[1])
            # an instance named after its module (telemetry.playing: Telemetry's self.playing)
            if len(rest) == 1 and info.any_member(head):
                return True
            # a submodule of a package (screensaver.show)
            folder = path[:-len('/__init__.py')] if path.endswith('/__init__.py') else None
            if folder:
                for candidate in (f'{folder}/{head}.py', f'{folder}/{head}/__init__.py'):
                    if self.tree.exists(candidate, False):
                        return len(rest) == 1 or self._defined(candidate, rest[1:])
            return False
        return self.tree.word_in(path, rest[-1])

    def check_in_file(self, name, raw_file, doc):
        """`name` in `file`: the file must define it (or, for a file that is not Python or
        JavaScript, have it as a word)."""
        name = name[:-2] if name.endswith('()') else name
        try:
            files = self.resolve(raw_file, doc, False)
        except Skip as skip:
            raise skip
        files = [f for f in files if f in self.tree.files]
        if not files and raw_file.endswith('.go') and '/' not in raw_file and not any(f.endswith('.go') for f in self.tree.files):
            raise Skip('unbuilt')           # a file of the hub service's own source, by its bare name: the tree has no Go
        if not files:
            raise Skip('outside', 'its file is not in the tree (that is a finding of its own)')
        parts = name.split('.')
        for path in files:
            if path.endswith('.py'):
                info = self.tree.py(path)
                if self.tree.word_in(path, parts[0]) or parts[0] in info.everywhere:
                    if len(parts) == 1 or info.member(parts[0], parts[1]) or self.tree.word_in(path, parts[-1]):
                        return None
            elif path.endswith(('.js', '.mjs')):
                if self.tree.js_defines(path, parts[0]) or self.tree.word_in(path, parts[0]):
                    if len(parts) == 1 or self.tree.word_in(path, parts[-1]):
                        return None
            elif self.tree.word_in(path, parts[-1]):
                return None
        return f'{" or ".join(files)} has no {name}'

    def check_sub_flag(self, sub, flag, doc):
        """`show --hold`: some command of the project that has the subcommand (the doc's own
        folder's first) gives the flag to it, or to all of its subcommands."""
        files = self.tree.subcommand_files.get(sub, [])
        docdir = str(PurePosixPath(doc).parent)
        near = [f for f in files if docdir != '.' and f.startswith(docdir + '/')]
        for path in near or files:
            owners = self.tree.py(path).flags.get(flag)
            if owners and ('*' in owners or sub in owners):
                return None
        if sub in SHARED_SUBCOMMANDS and flag not in self.tree.code_flags:
            once = self.tree.has_history and not self.tree.history_failed and flag in self.tree.history_flags
            if not once:
                if not self.tree.has_history or self.tree.history_failed:
                    raise Skip('no-history', f'{sub} is another program\'s word too; whether {flag} was ever ours cannot be told')
                raise Skip('never-ours', f'{sub} is another program\'s word too (git {sub}), and no command of the '
                                         f'project ever took {flag}')
        return f'no command with the subcommand {sub} takes {flag} there ({", ".join(near or files)})'

    def check_flag(self, flag):
        if flag in self.tree.code_flags:
            return None
        if self.tree.has_history and flag in self.tree.history_flags:
            return 'no command of the project takes it any more (one once did)'
        return 'no command of the project takes it'

    def check_word(self, word):
        word = word[:-2] if word.endswith('()') else word
        if self.tree.named_in_code(word) or word in self.tree.py_modules:
            return None
        self._history_says(word)
        return 'the code no longer names it (it once did)'

    # -- routes

    def check_route(self, method, route, server, port=None):
        source = PORT_SOURCES.get(port)
        source = (app_files.path(self.tree.root, source) or source) if source else None
        if source and self.tree.exists(source, False) and not self.tree.word_in(source, port):
            return f'{source} names no port {port}: the server is not there'
        route = route.split('?')[0].split('#')[0]
        if route != '/':
            route = route.rstrip('/')
        route = re.sub(r'\{[^}]*\}|<[^>]*>', '{}', route)
        if server is None:
            server = 'api' if route.startswith('/v1') else 'viewer' if route.startswith('/api') else 'either'
        files = {'api': ['ledlab/api.py'], 'viewer': ['ledlab/fan_map.py'],
                 'either': ['ledlab/api.py', 'ledlab/fan_map.py']}[server]
        files = [app_files.path(self.tree.root, f) or f for f in files]
        files = [f for f in files if self.tree.exists(f, False)]
        if not files:
            raise Skip('outside', 'the server file is not in this tree')
        methods = set()
        wild = route.endswith('/...') or route.endswith('/\u2026')
        pattern = route.replace('{}', '*') if '{}' in route else None
        for path in files:
            for m, known in self.tree.routes(path):
                if known == route or (known.endswith('/{}') and route.startswith(known[:-2]) and
                                      route.count('/') == known.count('/')) or \
                        (pattern and fnmatch.fnmatchcase(known, pattern)) or \
                        (wild and known.startswith(route.rsplit('/', 1)[0] + '/')):
                    methods.add(m)
        where = ' or '.join(files)
        if not methods:
            return f'{where} routes no {route}'
        if method and method not in ('HEAD', 'OPTIONS') and None not in methods and method not in methods:
            return f'{where} routes {route} for {", ".join(sorted(methods))}, not {method}'
        return None

    def check_url(self, url):
        m = re.match(r'^(?:https?://)?([\w.-]+|\[::1\]):(\d+)(/[^\s]*)?$', url)
        if not m:
            raise Skip('web')
        host, port, route = m.group(1), m.group(2), m.group(3) or '/'
        if host not in LOCAL_HOSTS:
            raise Skip('web')
        if port in HUB_PORTS:
            raise Skip('hub-service', f'port {port}')
        server = PORTS.get(port)
        if server is None:
            raise Skip('outside', f'port {port} is not a server of this repository')
        return self.check_route(None, route, server, port)

    # -- units and commits

    def check_unit(self, name):
        plain = name.rsplit('.', 1)[0] if name.endswith(UNIT_SUFFIXES) else name
        if name in self.tree.units or plain in self.tree.units or plain in self.tree.code_units:
            return None
        if plain.startswith('rgb-'):
            return 'no unit file of that name in the tree, and the code starts none by it'
        return 'not a unit of this repository, and its code never names it as one'

    def check_commit(self, value):
        if not self.tree.has_history:
            raise Skip('no-history')
        if self.tree.has_landed(value):
            return None
        # the hub service's own revision: another program's, in no clone this repository has
        hub = next((why for start, why in HUB_REVISIONS.items() if value.startswith(start) or start.startswith(value)), None)
        if hub:
            raise Skip('unbuilt', hub)
        if self.tree.in_store(value):
            return "in git, but on neither main nor a remote branch (an agent's own, or a commit replaced since)"
        return 'no such commit in git'

    def check_branch(self, value):
        if not self.tree.has_history:
            raise Skip('no-history')
        return None if value in self.tree.refs else 'no such branch in git'

    # -- commands

    def check_command(self, doc, line, text, windows=False):
        """Checks one command line: its program's own claims are recorded one by one."""
        self.in_command = True
        try:
            return self._command(doc, line, text)
        finally:
            self.in_command = False

    def _command(self, doc, line, text):
        words = self._words(text)
        while words and (re.fullmatch(r'[A-Z_][A-Z0-9_]*=\S*', words[0]) or words[0] in ('sudo', 'time', 'nice', 'exec', 'env', '$', '>')):
            words.pop(0)
        if not words:
            return False
        program = words[0].replace('\\', '/').rsplit('/', 1)[-1].lower()
        rest = words[1:]
        if program in PYTHONS or re.fullmatch(r'python3\.\d+', program):
            self._python(doc, line, rest)
        elif program == 'node':
            for word in rest:
                if not word.startswith('-') and word != PLACEHOLDER:
                    self.claim('path', doc, line, word, self.check_path, word, doc, False)
        elif program in ('bash', 'sh', 'source', '.') and rest:
            script = next((w for w in rest if not w.startswith('-')), None)
            if script:
                self.claim('path', doc, line, script, self.check_path, script, doc, False)
        elif program == 'curl':
            self._curl(doc, line, rest)
        elif program == 'systemd-analyze':
            names = [w for w in rest[1:] if not w.startswith('-')] if rest and rest[0] in ('security', 'verify') else []
            for name in names:
                self.claim('unit', doc, line, name, self.check_unit, name)
            if not names:
                return False
        elif program in ('systemctl', 'journalctl'):
            self._units(doc, line, program, rest)
        elif program in ('powershell', 'powershell.exe', 'pwsh'):
            self._powershell(doc, line, rest)
        elif program == 'git':
            for word in rest:
                if _is_hash(word):
                    self.claim('commit', doc, line, word, self.check_commit, word)
        elif program.endswith('.py'):           # card_numbers.py --names i2c
            self._python(doc, line, words)
        elif program.endswith('.ps1'):          # tools\windows\allow-beat.ps1 -Leader <address>
            self._powershell(doc, line, ['-File'] + words)
        elif program.endswith('.sh'):           # sudo deploy/hub/start.sh
            self.claim('path', doc, line, words[0], self.check_path, words[0], doc, False)
        else:
            return False
        return True

    @staticmethod
    def _words(text):
        text = re.sub(r'<[^>]*>', PLACEHOLDER, text)
        text = re.sub(r'(?<!\S)#.*$', '', text)
        text = text.replace('…', ' ').replace('...', ' ')
        try:
            return shlex.split(text.replace('\\', '\\\\'), posix=True)
        except ValueError:
            return text.split()

    def _python(self, doc, line, words):
        module = script = None
        i = 0
        while i < len(words):
            word = words[i]
            if word == '-m' and i + 1 < len(words):
                module, i = words[i + 1], i + 2
                break
            if word in ('-X', '-W') and i + 1 < len(words):
                i += 2
                continue
            if word == '-c':
                return
            if word.startswith('-'):
                i += 1
                continue
            script, i = word, i + 1
            break
        args = words[i:]
        if module:
            if module == 'unittest':
                self._unittest(doc, line, args)
                return
            if module.split('.')[0] not in (*app_files.PACKAGES, 'tools', 'tests'):
                self._skip(doc, line, f'-m {module}', 'library', 'not a module of this repository')
                return
            path = self._module_file(module)
            shown = f'python3 -m {module}'
            if not path:
                self.claim('command', doc, line, shown, lambda: 'no such module (no file, no __main__.py)')
                return
            self.claim('command', doc, line, shown, lambda: None)
            self._arguments(doc, line, shown, path, args)
        elif script:
            if script == PLACEHOLDER:
                return
            self.claim('path', doc, line, script, self.check_path, script, doc, False)
            try:
                found = [f for f in self.resolve(script, doc, False) if f.endswith('.py')]
            except Skip:
                return
            if found:
                self._arguments(doc, line, f'python3 {found[0]}', found[0], args)

    def _module_file(self, module):
        base = module.replace('.', '/')
        for candidate in (base + '/__main__.py', base + '.py'):
            if self.tree.exists(candidate, False):
                return candidate
        return None

    def _arguments(self, doc, line, shown, path, args):
        if not args:
            return              # a script named alone: nothing of its command line is claimed
        info = self.tree.py(path)
        if not info.parses and not info.manual_argv:
            # a __main__ that hands over to another module's main (ledlab/__main__.py)
            for level, module in info.relative_imports:
                folder = PurePosixPath(path).parent
                for _ in range(level - 1):
                    folder = folder.parent
                candidate = f'{folder}/{module.replace(".", "/")}.py'
                if self.tree.exists(candidate, False) and (self.tree.py(candidate).parses or self.tree.py(candidate).manual_argv):
                    path, info = candidate, self.tree.py(candidate)
                    break
        sub = None
        i = 0
        while i < len(args):
            word = args[i]
            if word == '--':
                break
            if word.startswith('-') and len(word) > 1 and not re.match(r'^-[\d.]', word):
                flag = word.split('=', 1)[0]
                if flag in ('-h', '--help'):
                    i += 1
                    continue
                if info.parses:
                    owners = info.flags.get(flag)
                    text = f'{shown} {sub + " " if sub else ""}{flag}'
                    if owners is None:
                        self.claim('flag', doc, line, text, lambda f=flag: f'{path} takes no {f}')
                    elif sub and '*' not in owners and sub not in owners:
                        self.claim('flag', doc, line, text, lambda f=flag, o=owners, s=sub:
                                   f'{path}: {f} is for {", ".join(sorted(o))}, not {s}')
                    else:
                        self.claim('flag', doc, line, text, lambda: None)
                    if '=' not in word and info.takes_value.get(flag, False):
                        i += 1
                elif info.manual_argv:
                    self.claim('flag', doc, line, f'{shown} {flag}', lambda f=flag:
                               None if f in info.source else f'{path} never reads {f}')
                else:
                    self.claim('flag', doc, line, f'{shown} {flag}', lambda: f'{path} takes no arguments')
            elif sub is None and info.parses and info.subcommands:
                if word != PLACEHOLDER and not re.fullmatch(r'[A-Z][A-Z0-9_]*', word):
                    for choice in word.strip('[]').split('|'):
                        if choice:
                            self.claim('command', doc, line, f'{shown} {choice}', lambda c=choice:
                                       None if c in info.subcommands else
                                       f'{path} has no subcommand {c} (it has {", ".join(sorted(info.subcommands))})')
                sub = word
            i += 1

    def _unittest(self, doc, line, args):
        i = 0
        while i < len(args):
            word = args[i]
            if word in ('-s', '--start-directory', '-t', '--top-level-directory') and i + 1 < len(args):
                self.claim('path', doc, line, args[i + 1], self.check_path, args[i + 1], doc, True)
                i += 2
                continue
            if word in ('-p', '--pattern', '-k') and i + 1 < len(args):
                i += 2
                continue
            if not word.startswith('-') and word not in ('discover', PLACEHOLDER):
                self.claim('test', doc, line, word, self.check_test, word)
            i += 1

    def check_test(self, name):
        """tests.test_x[.Class[.method]] or tests/test_x.py."""
        if '/' in name or name.endswith('.py'):
            return None if self.tree.exists(name, False) else 'no such test file'
        parts = name.split('.')
        for n in range(len(parts), 0, -1):
            path = '/'.join(parts[:n]) + '.py'
            if self.tree.exists(path, False):
                rest = parts[n:]
                if not rest:
                    return None
                info = self.tree.py(path)
                if not info.has_class(rest[0]):
                    return f'{path} has no class {rest[0]}'
                if len(rest) > 1 and not info.member(rest[0], rest[1]):
                    return f'{path}: {rest[0]} has no {rest[1]}'
                return None
        return 'no such test module'

    def _curl(self, doc, line, words):
        method, url = None, None
        i = 0
        while i < len(words):
            word = words[i]
            if word in ('-X', '--request') and i + 1 < len(words):
                method, i = words[i + 1].upper(), i + 2
                continue
            if word in ('-d', '--data', '--data-binary', '--data-raw', '--json', '-F', '--form'):
                method = method or 'POST'
                i += 2
                continue
            if word in ('-H', '--header', '-o', '--output', '-u', '--user', '-m', '--max-time', '-w'):
                i += 2
                continue
            if not word.startswith('-') and url is None:
                url = word
            i += 1
        if not url:
            return
        m = re.match(r'^(?:https?://)?([\w.-]+|\[::1\]):(\d+)(/[^\s]*)?$', url)
        if not m:
            self._skip(doc, line, url, 'web', '')
            return
        route = m.group(3) or '/'
        text = f'{method or "GET"} {url}'
        if m.group(1) not in LOCAL_HOSTS:
            self._skip(doc, line, text, 'web', '')
        elif m.group(2) in HUB_PORTS:
            self._skip(doc, line, text, 'hub-service', f'port {m.group(2)}')
        elif m.group(2) not in PORTS:
            self._skip(doc, line, text, 'outside', f'port {m.group(2)} is not a server of this repository')
        else:
            self.claim('route', doc, line, text, self.check_route, method or 'GET', route, PORTS[m.group(2)], m.group(2))

    def _units(self, doc, line, program, words):
        verbs = {'status', 'start', 'stop', 'restart', 'reload', 'enable', 'disable', 'is-active', 'is-enabled',
                 'is-failed', 'cat', 'show', 'mask', 'unmask', 'kill', 'try-restart', 'reload-or-restart', 'edit'}
        names = []
        if program == 'journalctl':
            for i, word in enumerate(words):
                if word in ('-u', '--unit', '--user-unit') and i + 1 < len(words):
                    names.append(words[i + 1])
                elif word.startswith('--unit='):
                    names.append(word.split('=', 1)[1])
        else:
            verb = None
            for word in words:
                if word.startswith('-'):
                    continue
                if verb is None:
                    verb = word
                    continue
                if verb in verbs:
                    names.append(word)
        for name in names:
            if name != PLACEHOLDER and '*' not in name:
                self.claim('unit', doc, line, name, self.check_unit, name)

    def _powershell(self, doc, line, words):
        script = None
        params = []
        i = 0
        while i < len(words):
            word = words[i]
            if word.lower() == '-file' and i + 1 < len(words):
                script, i = words[i + 1], i + 2
                continue
            if word.lower() in POWERSHELL_OWN and script is None:
                i += 1 if word.lower() in POWERSHELL_SWITCHES else 2
                continue
            if script and word.startswith('-'):
                params.append(word)
            i += 1
        if not script:
            return
        self.claim('path', doc, line, script, self.check_path, script, doc, False)
        try:
            found = [f for f in self.resolve(script, doc, False) if f.endswith('.ps1')]
        except Skip:
            return
        if found:
            for param in params:
                self.claim('flag', doc, line, f'{found[0]} {param}', self.check_ps1_param, found[0], param)

    def check_ps1_param(self, path, param):
        """-Name must be a parameter the script's param(...) block declares (or the start of
        just one of them, as PowerShell takes it)."""
        declared = self.tree.ps1_params(path)
        wanted = param.lstrip('-').lower()
        if wanted in declared or len([d for d in declared if d.startswith(wanted)]) == 1:
            return None
        return f'{path} has no parameter {param}' + (f' (it has -{", -".join(sorted(declared))})' if declared else
                                                     ' (it takes none)')


# ---------------------------------------------------------------------------
# A doc's claims

def _mask(text, spans):
    chars = list(text)
    for start, end in spans:
        for k in range(start, min(end, len(chars))):
            if chars[k] != '\n':
                chars[k] = ' '
    return ''.join(chars)


COMMAND_START = re.compile(r'^(?:sudo |[A-Z_][A-Z0-9_]*=\S+ )*(?:\$ )?(?:python3?(?:\.\d+)?|pythonw?|py|node|bash|sh|curl|'
                           r'systemctl|journalctl|systemd-analyze|powershell|pwsh|git|\.venv[\\/]\S+python\w*(?:\.exe)?|\S*python\w*\.exe|'
                           # a script itself, its arguments after it (no <name> in it: that is a pattern)
                           r'[\w\\/.-]*\w\.(?:py|ps1|sh))\b(?:\s|$)')


class DocReader:
    def __init__(self, checker, doc):
        self.checker, self.doc = checker, doc
        self.tree = checker.tree

    def run(self):
        text = self.tree.text(self.doc)
        in_list = False             # a list item's later paragraphs are indented, and are prose
        for block in blocks(text):
            if block[0] == 'prose':
                first_line = block[2].split('\n')[0]
                indented = re.match(r'(?: {4}|\t)', first_line) is not None
                if LIST_ITEM.match(first_line):
                    in_list = True
                elif not indented:
                    in_list = False
                self.prose(block[1], block[2], code=indented and not in_list)
            else:
                in_list = False
                self.fence(block[1], block[2], block[3])

    def fence(self, first, info, body):
        c = self.checker
        if info in ('json', 'text', 'txt', 'output', 'log', 'console', 'yaml', 'toml', 'ini', 'csv', 'diff',
                    'html', 'xml', 'glsl', 'go', 'js', 'javascript', 'powershell-output'):
            c._skip(self.doc, first, f'```{info} block', 'data', f'{len(body)} lines')
            return
        if info == 'python' or info == 'py':
            self.python_block(body)
            return
        joined = []
        for line, text in body:
            if joined and joined[-1][1].rstrip().endswith('\\') and not re.match(r'^\s*[A-Za-z]:\\', text):
                joined[-1] = (joined[-1][0], joined[-1][1].rstrip()[:-1] + ' ' + text.strip())
            else:
                joined.append((line, text))
        data = 0
        for line, text in joined:
            stripped = text.strip()
            if not stripped or stripped.startswith('#'):
                continue
            c.context = stripped
            if COMMAND_START.match(stripped) and self._looks_run(stripped) and c.check_command(self.doc, line, stripped):
                continue
            data += 1
        if data:
            c._skip(self.doc, first, f'```{info} block, {data} lines not commands', 'data', f'{data} lines')

    def python_block(self, body):
        c = self.checker
        for line, text in body:
            code = re.sub(r'#.*$', '', text)
            code = re.sub(r'(["\']).*?\1', '', code)
            m = re.match(r'^\s*from\s+((?:ledlab|orchestratorgb)[\w.]*)\s+import\s+([\w, ]+)', code)
            if m:
                for name in m.group(2).split(','):
                    name = name.strip().split(' ')[0]
                    if name:
                        dotted = f'{m.group(1)}.{name}'
                        c.claim('name', self.doc, line, dotted, c.check_dotted, dotted, self.doc)
                continue
            for m in re.finditer(r'(?<![\w.])([a-z_][a-z0-9_]*)\.([A-Za-z_]\w*)', code):
                if m.group(1) in self.tree.py_modules and m.group(1) not in self.tree.library_names:
                    dotted = f'{m.group(1)}.{m.group(2)}'
                    c.claim('name', self.doc, line, dotted, c.check_dotted, dotted, self.doc)

    def _looks_run(self, line):
        """A block's line that starts with a script is a command only when what follows is
        what one gives a script (a flag, a subcommand of it, or nothing): a listing line
        `tools/twin.py        the designer's canvas` is not one."""
        words = line.split()
        while words and (words[0] in ('sudo', '$') or re.fullmatch(r'[A-Z_][A-Z0-9_]*=\S*', words[0])):
            words.pop(0)
        if not words or not re.fullmatch(r'[\w\\/.-]*\w\.(?:py|ps1|sh)', words[0]) or len(words) == 1:
            return True
        after = words[1]
        if after.startswith(('-', '<')) or after.isupper():
            return True
        try:
            found = [f for f in self.checker.resolve(words[0], self.doc, False) if f.endswith('.py')]
        except Skip:
            return False
        return bool(found) and after in self.tree.py(found[0]).subcommands

    def prose(self, first, text, code=False):
        c = self.checker
        lines = text.split('\n')
        c.context = ' '.join(text.split())
        if code and all(re.match(r'(?: {4}|\t)', l) for l in lines) and not HEADING.match(lines[0]):
            # an indented code block: its command lines are commands as in a fence
            for k, raw in enumerate(lines):
                stripped = raw.strip()
                if COMMAND_START.match(stripped) and self._looks_run(stripped):
                    c.check_command(self.doc, first + k, stripped)
        lineof = lambda offset: first + text.count('\n', 0, offset)      # noqa: E731
        spans = code_spans(text)
        links = []
        for m in LINK.finditer(_mask(text, [(s, e) for s, e, _ in spans])):
            links.append((m.start(), m.end(), m.group(2)))
        for m in REFDEF.finditer(text):
            links.append((m.start(), m.end(), m.group(2)))
        in_link_text = lambda s, e: any(ls < s and e < le for ls, le, _ in links)     # noqa: E731
        # links
        for start, end, target in links:
            c.claim('link', self.doc, lineof(start), target, c.check_link, target, self.doc)
            if target and not target.startswith(('http', '#', 'mailto')) and target.split('#')[0].endswith('.md'):
                self.sections(text, end, target.split('#')[0], lineof(start))
        # code spans, one by one, and the pairs that tie a name to its file
        tied = set()
        for k, (start, end, content) in enumerate(spans):
            if in_link_text(start, end):
                target = next(t for ls, le, t in links if ls < start and end < le)
                if content.strip('`').strip() == target.split('#')[0]:
                    continue
            nxt = spans[k + 1] if k + 1 < len(spans) else None
            if nxt and k not in tied:
                between = text[end:nxt[0]]
                if re.fullmatch(r'\s+(?:in|of|from)\s+', between) and self._codefile(nxt[2]) and \
                        self._codename(content):
                    tied.add(k)
                    c.claim('name', self.doc, lineof(start), f'{content} in {nxt[2]}', c.check_in_file,
                            content, nxt[2], self.doc)
                elif re.fullmatch(r"'s\s+", between) and self._codefile(content) and self._codename(nxt[2]):
                    tied.add(k + 1)
                    c.claim('name', self.doc, lineof(start), f"{content}'s {nxt[2]}", c.check_in_file,
                            nxt[2], content, self.doc)
            if k in tied:
                continue
            self.span(content, lineof(start), text, end)
        self.titles_before(text, lineof)
        # what prose names without backticks
        masked = _mask(text, [(s, e) for s, e, _ in spans] + [(s, e) for s, e, _ in links])
        for m in URL.finditer(masked):
            url = m.group(0).rstrip('.,;:')
            self._url(url, lineof(m.start()))
        masked = URL.sub(lambda m: ' ' * len(m.group(0)), masked)
        tops = '|'.join(sorted(re.escape(t) for t in self.tree.top_folders if not t.startswith('.')))
        seen = set()
        if tops:
            for m in re.finditer(r'(?<![\w/.~\\-])((?:%s)/[\w.<>*/-]*[\w>*/])' % tops, masked):
                seen.add(m.start(1))
                self._prose_path(m.group(1), lineof(m.start()), text, m.end(1))
        # a doc named in prose (THANKS.md); other file names in prose are words (Node.js)
        for m in re.finditer(r'(?<![\w/.~\\-])([\w-]+(?:/[\w-]+)*\.md)(?![\w/-])', masked):
            if m.start(1) not in seen:
                self._prose_path(m.group(1), lineof(m.start()), text, m.end(1))
        for m in PROSE_HASH.finditer(masked):
            if _is_hash(m.group(1)):
                c.claim('commit', self.doc, lineof(m.start()), m.group(1), c.check_commit, m.group(1))
        for m in PROSE_UNIT.finditer(masked):
            c.claim('unit', self.doc, lineof(m.start()), m.group(1), c.check_unit, m.group(1))
        for m in PROSE_ROUTE.finditer(masked):
            self._route(m.group(1), lineof(m.start()))

    def _prose_path(self, path, line, text, end):
        c = self.checker
        c.claim('path', self.doc, line, path, c.check_path, path, self.doc)
        if path.endswith('.md'):
            self.sections(text, end, path, line)

    def sections(self, text, end, target, line):
        """The quoted titles right after a doc is named (`doc, "Title"`); a title followed
        by " in" and a doc is that doc's ("A" in a.md, "B" in b.md), read by titles_before."""
        c = self.checker
        m = SECTION.match(text, end)
        while m:
            title = m.group(1)
            if not TITLE_IN.match(text, m.end(1) + 1):
                c.claim('section', self.doc, line, f'{target}, "{title}"', c.check_section, target, title, self.doc)
            m = MORE_SECTION.match(text, m.end())

    def titles_before(self, text, lineof):
        """"Title" in doc: the doc named right after the title."""
        c = self.checker
        for m in re.finditer(r'["\u201c]([^"\u201d\n]{2,100}?)["\u201d]', text):
            after = TITLE_IN.match(text, m.end())
            if not after:
                continue
            at = after.end()
            link = LINK.match(text, at)
            if link:
                target = link.group(2)
            elif text.startswith('`', at):
                close = text.find('`', at + 1)
                target = text[at + 1:close] if close > 0 else ''
            else:
                plain = re.match(r'[\w./-]+\.md\b', text[at:])
                target = plain.group(0) if plain else ''
            target = target.split('#')[0]
            if target.endswith('.md') and not target.startswith(('http://', 'https://')):
                c.claim('section', self.doc, lineof(m.start()), f'"{m.group(1)}" in {target}', c.check_section,
                        target, m.group(1), self.doc, True)

    @staticmethod
    def _codefile(text):
        return bool(re.fullmatch(r'[\w./<>-]+\.(?:py|js|mjs|go|sh|ps1|html)', text.strip()))

    @staticmethod
    def _codename(text):
        return bool(re.fullmatch(r'[A-Za-z_][\w.]*(?:\(\))?', text.strip()))

    def _url(self, url, line):
        c = self.checker
        m = re.match(r'^https?://([\w.-]+|\[::1\])(?::(\d+))?', url)
        if not m or m.group(1) not in LOCAL_HOSTS or not m.group(2):
            c._skip(self.doc, line, url, 'web', '')
            return
        c.claim('route', self.doc, line, url, c.check_url, url)

    def _route(self, text, line):
        c = self.checker
        method, _, route = text.partition(' ') if text.split(' ')[0] in HTTP_METHODS else (None, '', text)
        c.claim('route', self.doc, line, text, c.check_route, method, route, None)

    def span(self, content, line, text, end):
        """One inline code span: what kind of claim it is, if any."""
        c = self.checker
        s = ' '.join(content.split())
        if not s:
            return
        # a command; a script named alone (`ledlab/gone.py`) is a path, not an instruction
        if COMMAND_START.match(s) and not re.fullmatch(r'[\w\\/.-]*\w\.(?:py|ps1|sh)', s):
            if c.check_command(self.doc, line, s):
                return
        m = re.fullmatch(r'(GET|PUT|POST|DELETE|PATCH|HEAD) (/\S*)', s)
        if m:
            server = 'api' if m.group(2).startswith('/v1') else 'viewer' if m.group(2).startswith('/api') else None
            c.claim('route', self.doc, line, s, c.check_route, m.group(1), m.group(2), server)
            return
        if re.fullmatch(r'/(?:v1|api)(?:/\S*)?', s) or (re.fullmatch(r'/(?:[\w.-]+(?:/[\w.{}<>-]*)*)?(?:\?\S*)?', s) and
                                                     s.split('/')[1].split('?')[0] not in SYSTEM_FOLDERS):
            c.claim('route', self.doc, line, s, c.check_route, None, s, None)
            return
        if URL.fullmatch(s) or re.fullmatch(r'(?:https?://)?(?:127\.0\.0\.1|localhost):\d+\S*', s):
            if s.startswith(('http://', 'https://')):
                self._url(s, line)
            else:
                c.claim('route', self.doc, line, s, c.check_url, s)
            return
        if _is_hash(s):
            c.claim('commit', self.doc, line, s, c.check_commit, s)
            return
        if s.endswith(UNIT_SUFFIXES) and re.fullmatch(r'[\w@.-]+', s):
            c.claim('unit', self.doc, line, s, c.check_unit, s)
            return
        if re.fullmatch(r'rgb-[a-z0-9-]+', s) and s in self.tree.units:
            c.claim('unit', self.doc, line, s, c.check_unit, s)
            return
        if re.match(r'^(?:[A-Za-z]:\\|%\w+%)', s):
            c._skip(self.doc, line, s, 'windows', '')
            return
        if '\\' in s and ' ' not in s:
            # a path written the Windows way: this repository's when it starts with one of its
            # folders (tools\windows\x.ps1, .\tools\windows\x.ps1), else a Windows machine's
            bare = re.sub(r'^\.\\', '', s)
            if bare.split('\\')[0] in self.tree.top_folders:
                c.claim('path', self.doc, line, s, c.check_path, s, self.doc)
            else:
                c._skip(self.doc, line, s, 'windows', '')
            return
        if '/' in s and re.fullmatch(r'[\w.-]+(?:/[\w.-]+)+', s) and not self.tree.exists(s) and \
                self.tree.has_history and s in self.tree.refs:
            c.claim('branch', self.doc, line, s, c.check_branch, s)
            return
        if self._alternatives(s):
            # smin/smax: names joined by slashes, not a path; the first must be the code's
            first = s.split('/')[0]
            c.claim('word', self.doc, line, s, c.check_word, first)
            return
        if re.fullmatch(r'/?assets/\S+', s) and not self.tree.exists(s.lstrip('/')):
            # the viewer's route for its modules (fan_map.py's ASSETS), not a folder
            c.claim('route', self.doc, line, s, c.check_route, 'GET', '/' + s.lstrip('/'), 'viewer')
            return
        if self._pathlike(s):
            c.claim('path', self.doc, line, s, c.check_path, s, self.doc)
            if s.endswith('.md'):
                self.sections(text, end, s, line)
            return
        m = re.fullmatch(r'([A-Za-z_][\w.]*)\((?:[^()]|\([^()]*\))*\)|([A-Za-z_][\w.]*)[ \t]*=[ \t]*[^=].*', s)
        if m and (DOTTED.fullmatch(m.group(1) or m.group(2) or '') or CODE_WORD.fullmatch(m.group(1) or m.group(2) or '')):
            # a call with its arguments, or an assignment: the name is the claim
            s = m.group(1) or m.group(2)
        m = re.fullmatch(r'([a-z_][a-z0-9_]*) ([a-z][\w-]*)(?: .*)?', s)
        if m and m.group(1) in self.tree.py_modules:
            files = [f for f in self.tree.py_modules[m.group(1)] if f.startswith(APP)]
            # a package's command line is in its __main__.py (screensaver show --hold)
            files = [f[:-len('__init__.py')] + '__main__.py' if f.endswith('/__init__.py') and
                     self.tree.exists(f[:-len('__init__.py')] + '__main__.py', False) else f for f in files]
            if len(files) == 1 and self.tree.py(files[0]).subcommands:
                # machine set --folder X: a module's subcommand and its flags, the module named alone
                c._arguments(self.doc, line, m.group(1), files[0], c._words(s)[1:])
                return
        m = DOTTED.fullmatch(s)
        if m:
            if s.startswith(('tests.', *(f'{name}.' for name in app_files.PACKAGES), 'tools.')) and s.split('.')[0] == 'tests':
                c.claim('test', self.doc, line, s, c.check_test, s)
            else:
                c.claim('name', self.doc, line, s, c.check_dotted, s, self.doc)
            return
        if CODE_WORD.fullmatch(s) or KEBAB.fullmatch(s) or re.fullmatch(r'0x[0-9A-Fa-f]{4,}', s):
            c.claim('word', self.doc, line, s, c.check_word, s)
            return
        if self.flags(s, line):
            return
        c.report.unchecked += 1

    def flags(self, s, line):
        """Flags written without their command: `--seconds 60 --keep-every 5` (some command
        of the project must take each), `show --hold` (a command whose subcommand that is
        must give it to that subcommand), `-Show` (a parameter of one of the project's
        PowerShell scripts). True when the span was such a one."""
        c = self.checker
        words = s.split()
        found = sorted(_flags(s), key=s.find)
        if re.match(r'--[A-Za-z]', s) and found:
            for flag in found:
                c.claim('flag', self.doc, line, flag, c.check_flag, flag)
            return True
        if found and re.fullmatch(r'[a-z][\w-]*', words[0]) and words[0] in self.tree.subcommand_files:
            for flag in found:
                c.claim('flag', self.doc, line, f'{words[0]} {flag}', c.check_sub_flag, words[0], flag, self.doc)
            return True
        plain = re.sub(r'<[^>]*>', 'X', s)
        if re.fullmatch(r'-[A-Z][A-Za-z]*(?: (?!-)\S+)?(?: -[A-Z][A-Za-z]*(?: (?!-)\S+)?)*', plain) and self.tree.ps1_scripts:
            # -Match python -Line keeper: each a parameter of one of the project's scripts
            for param in re.findall(r'(?:^| )(-[A-Z][A-Za-z]*)', plain):
                if param.lower() in POWERSHELL_OWN:
                    c._skip(self.doc, line, param, 'program', "powershell.exe's own parameter")
                    continue
                c.claim('flag', self.doc, line, param, lambda p=param: None if any(
                    c.check_ps1_param(script, p) is None for script in self.tree.ps1_scripts) else
                    'no PowerShell script of the project takes it')
            return True
        return False

    def _alternatives(self, s):
        """True for names joined by slashes (smin/smax, hash1u/2u/3u): no part has a dot or
        a wildcard, and the first part is no file or folder of the tree."""
        parts = s.split('/')
        return len(parts) > 1 and re.fullmatch(r'[A-Za-z_]\w*', parts[0]) is not None and \
            all(re.fullmatch(r'\w+', p) for p in parts[1:]) and parts[0] not in self.tree.by_name and \
            parts[0] not in self.tree.top_folders

    def _pathlike(self, s):
        if re.search(r'\s', s) or any(ch in s for ch in '"\'=;,|()[]'):
            return False
        if '/' in s:
            return bool(re.fullmatch(r'[~.\w<>*{}\u2026@+-]*(?:/[\w.<>*{}\u2026@+-]*)+(?::\d+)?', s))
        return self._known_file(s)

    def _known_file(self, s):
        """`kinds.py` looks like a dotted name too: a file name ends in an extension the
        tree has, or one it plainly is (.exe, .dll)."""
        name = s.split(':')[0]
        if not re.fullmatch(r'[\w.<>*-]+\.[A-Za-z][A-Za-z0-9]{0,9}', name):
            return False
        suffix = PurePosixPath(name).suffix.lower()
        return bool(suffix) and (suffix in self.tree.extensions or suffix in (
            '.exe', '.dll', '.sys', '.inf', '.h', '.c', '.cpp', '.gif', '.png', '.jpg', '.csv', '.log', '.yaml',
            '.yml', '.cfg', '.cuecfg', '.ini', '.xml', '.zip', '.tar', '.gz', '.deb', '.so', '.lock', '.key',
            '.pem', '.bin', '.img', '.iso', '.svg', '.webp', '.mp4', '.wav', '.ttf', '.otf', '.woff2'))


# ---------------------------------------------------------------------------

def scan(root=ROOT, docs=None, history=None):
    """The whole report: findings, and how many claims each kind checked and each rule
    skipped."""
    tree = Tree(root, history)
    checker = Checker(tree)
    if docs is None:
        docs = tree.docs
    else:
        docs = [os.path.relpath(Path(root, d).resolve(), tree.root).replace(os.sep, '/') for d in docs]
        passed = tree.kept_out(docs)
        docs = [doc for doc in docs if doc not in passed]        # no release holds it: not read, though named
    for doc in docs:
        if not (tree.root / doc).is_file():
            checker.report.findings.append({'doc': doc, 'line': 0, 'claim': doc, 'problem': 'no such doc'})
            continue
        checker.report.docs += 1
        DocReader(checker, doc).run()
    checker.report.findings.sort(key=lambda f: (f['doc'], f['line'], f['claim']))
    return checker.report


def check(root=ROOT, docs=None, history=None):
    """[{doc, line, claim, problem}] for every claim of the docs (every Markdown file when
    docs is None) that the tree does not hold."""
    return scan(Path(root), docs, history).findings


def main(argv=None):
    parser = argparse.ArgumentParser(prog='python3 tools/verify/docclaims.py',
                                     description=__doc__.split('\n')[0])
    parser.add_argument('docs', nargs='*', help='the docs to read (default: every Markdown file)')
    parser.add_argument('--root', default=str(ROOT), help='the repository (default: the one this file is in)')
    parser.add_argument('--history', help='the git repository to look commits and branches up in')
    parser.add_argument('--json', action='store_true', help='one JSON object instead of lines')
    parser.add_argument('--skipped', action='store_true', help='also list every claim a rule skipped')
    args = parser.parse_args(argv)
    started = time.perf_counter()
    try:
        report = scan(Path(args.root), args.docs or None, args.history)
    except ValueError as error:
        print(f'docclaims: {error}', file=sys.stderr)
        return 2
    seconds = time.perf_counter() - started
    if args.json:
        out = {'findings': report.findings, 'docs': report.docs, 'checked': dict(report.checked),
               'skipped': dict(report.skipped), 'rules': {r: RULES.get(r, '') for r in report.skipped},
               'unchecked': report.unchecked, 'seconds': round(seconds, 3)}
        if args.skipped:
            out['skipped_claims'] = report.skipped_claims
        print(json.dumps(out, indent=1))
        return 1 if report.findings else 0
    for f in report.findings:
        print(f"{f['doc']}:{f['line']}: {f['claim']}: {f['problem']}")
    if args.skipped:
        for rule in sorted(report.skipped):
            print(f'rule {rule}: {RULES.get(rule, "")}')
        for s in report.skipped_claims:
            print(f"skipped {s['doc']}:{s['line']}: {s['claim']} [{s['rule']}{': ' + s['why'] if s['why'] else ''}]")
    checked = sum(report.checked.values())
    kinds = ', '.join(f'{k} {n}' for k, n in sorted(report.checked.items()))
    skipped = ', '.join(f'{r} {n}' for r, n in sorted(report.skipped.items()))
    print(f'{len(report.findings)} stale of {checked} claims checked in {report.docs} docs ({kinds}); '
          f'skipped {sum(report.skipped.values())} ({skipped or "none"}); '
          f'{report.unchecked} backticked words are not names to check; {seconds:.2f} s')
    return 1 if report.findings else 0


if __name__ == '__main__':
    sys.exit(main())
