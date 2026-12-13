#!/usr/bin/env python3
"""The project's rules that a machine can check on the lines a change adds.

Each rule says why it is a rule. A rule's level is `stop` (check.py fails: the
change breaks a rule outright) or `ask` (printed as a question: a person or the
reviewer decides). Only rules that almost never misfire are `stop`; a rule that
cries wolf is worse than none, so a rule that misfires is narrowed or made `ask`.

    python3 tools/verify/rules.py            the working tree's changes against HEAD
    python3 tools/verify/rules.py --whole    every line of every file, as if all of it were added

A file git keeps out of a release (marked export-ignore: released.py) is held to the rules
about git itself: a name like a key's or the PIN's, a private key block, a file too big
for git. The address rule is about what a release holds, and passes it over.
"""
import ipaddress
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checklist  # noqa: E402
import layout as app_files  # noqa: E402

CODE = (*(f'{name}/' for name in app_files.PACKAGES), 'tools/', 'deploy/')
TESTS = ('tests/',)
# The door between PCs, by the names its files had before the app's code had folders: a file is
# one of them under any name it has had or came to have (app_files.names), so the rule never goes
# quiet when one moves.
DOOR = ('ledlab/beat.py', 'ledlab/beatlink.py', 'ledlab/pair.py', 'ledlab/role.py', 'ledlab/leading.py',
        'ledlab/private.py', 'ledlab/keeper.py')
# four numbers with dots between, not inside a longer run of them (a version's 1.2.3.4.5); a
# full stop after the last ends a sentence, so "on 192.0.2.20." is an address too
IPV4 = re.compile(r'(?<![\w.])(\d{1,3}(?:\.\d{1,3}){3})(?!\w|\.\d)')
DOCUMENTATION = [ipaddress.ip_network(n) for n in ('192.0.2.0/24', '198.51.100.0/24', '203.0.113.0/24')]
SECRET_NAMES = checklist.SECRET_NAMES       # the files a key or the PIN is kept in: never opened here either
TALKS = re.compile(r'\b(print|LOG\.\w+|log\.\w+|logging\.\w+|say|sys\.std(out|err)\.write)\s*\(')
SECRETISH = re.compile(r'(?i)\b(key|pin|secret|seal)\b')
BIG = 1_000_000
# The rules' own text, which names what they look for: passed over here, so tests/test_rules.py
# holds these files to the address rule instead.
OWN = (checklist.HERE, 'tools/verify/rules.py')


def door(path):
    """Whether `path` is one of the door's files, under any of its names."""
    return any(name in DOOR for name in app_files.names(path))


def _address(text):
    """An address of a real machine, if the text names one."""
    for match in IPV4.finditer(text):
        try:
            address = ipaddress.IPv4Address(match.group(1))
        except ValueError:
            continue
        if address.is_loopback or address.is_unspecified or str(address) == '255.255.255.255':
            continue
        if any(address in net for net in DOCUMENTATION):
            continue
        return str(address)
    return None


def check(root, changed=None, base='HEAD'):
    """Findings on what the working tree changes against `base`, HEAD unless given
    (`changed`, if given, narrows it to those paths). Each: rule, level, path, line,
    message, why."""
    root = Path(root)
    change = checklist.changes(root, base)
    if changed is not None:
        change = {p: c for p, c in change.items() if p in set(changed)}
    passed = checklist.kept_out(root, change)       # no release holds these: no address is looked for in them
    found = []

    def say(rule, level, path, line, message, why):
        found.append({'rule': rule, 'level': level, 'path': path, 'line': line, 'message': message, 'why': why})

    for path, lines in sorted(change.items()):
        if SECRET_NAMES.search(path):           # wherever it is: a key in three.js's folder is a key too
            say('no-keys-in-git', 'stop', path, None, 'a file named like the beat\'s key, PIN or pairing is in the change',
                "no key or PIN is ever put in a commit (AGENTS.md, 'What holds for every change')")
        if app_files.vendor(path) or path in OWN:
            continue
        added = list(zip(lines.get('at') or [None] * len(lines['added']), lines['added']))
        file = root / path
        if file.is_file() and file.stat().st_size > BIG and lines['added']:
            say('big-file', 'ask', path, None, f'{file.stat().st_size // 1000} kB added',
                'the source is well under a few MB; captures, logs and pictures made by tools stay out of git')
        for number, text in added:
            if '-----BEGIN' in text and 'PRIVATE KEY' in text:
                say('no-keys-in-git', 'stop', path, number, 'a private key block', 'no key is ever put in a commit')
            if path in passed:
                continue
            address = None if path.startswith(TESTS) else _address(text)
            if address:
                level = 'stop' if path.startswith(CODE) else 'ask'
                say('no-addresses', level, path, number, f'the address {address}',
                    "no address is written into the repository (AGENTS.md, 'What holds for every change'); "
                    'examples use 192.0.2.x, 198.51.100.x or 203.0.113.x')
            if door(path) and TALKS.search(text) and SECRETISH.search(text):
                say('keys-never-said', 'ask', path, number, text.strip()[:120],
                    'no key is ever printed, logged or put in a message (AGENTS.md)')
    return found


def whole(root):
    """Findings on every line of every file git tracks in the tree, and of each new one it
    does not ignore: the tree is held against the empty tree, so every line counts as
    added. It needs no commit to be there, so a repository begun anew from these files is
    held to the rules before its first one (tools/clean_start.py)."""
    empty = subprocess.run(['git', '-C', str(root), 'hash-object', '-t', 'tree', '--stdin'], input=b'',
                           capture_output=True, check=True).stdout.decode().strip()
    return check(root, base=empty)


def main():
    root = Path(checklist._git(Path.cwd(), 'rev-parse', '--show-toplevel').decode().strip())
    found = whole(root) if '--whole' in sys.argv[1:] else check(root)
    for f in found:
        where = f"{f['path']}:{f['line']}" if f['line'] else f['path']
        print(f"{f['level'].upper():4s} {f['rule']}: {where}: {f['message']}\n     why: {f['why']}")
    print(f'{len(found)} finding(s)')
    return 1 if any(f['level'] == 'stop' for f in found) else 0


if __name__ == '__main__':
    sys.exit(main())
