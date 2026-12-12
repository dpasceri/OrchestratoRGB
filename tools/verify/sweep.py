#!/usr/bin/env python3
"""What a sweep for the personal looks for, where a machine can tell, on a whole tree.

rules.py holds the lines a change adds to the project's rules. This reads every file git
tracks in a tree (and each new one it does not ignore), before that tree is ever made
public (docs/MULTI_MACHINE.md, "The repository, and going public"), for what the rules
do not hold. A file git keeps out of a release (marked export-ignore: released.py) is in
no archive of the tree, and is read only for what must never be in git at all, a token;
the last line says how many such files there are. A push or a clone still carries such a
file: it belongs only in a repository that is itself private. What is looked for:

- a network address anywhere, the tests too, that could be a real machine's: every one
  is this machine's own (loopback), no machine's (0.0.0.0, the broadcast address, a
  multicast one), or from a range kept for examples (192.0.2.x, 198.51.100.x,
  203.0.113.x; 2001:db8::) or for testing between made-up networks (198.18.x.x and
  198.19.x.x);
- a network card's hardware address, an e-mail address that is not an example's, a
  home folder with a user's name in it (the made-up one is /home/owner), a token of
  the kinds web services hand out;
- a picture that carries notes of its own beside the picture (a camera's, a place, a
  program's, a comment): a JPEG holds its JFIF header and nothing else, a PNG no text,
  no EXIF and no time;
- asked and not stopped, for a person to judge: a file this cannot read, an id (a
  UUID), an address in a doc that may be a version number, and, with --this-pc, the
  names the PC it runs on goes by (its user, its host name), wherever a file holds one
  as a word. That PC's home folder, written out, stops.

    python3 tools/verify/sweep.py [--this-pc] [FOLDER]      the checkout this file is in, unless given

What no machine can tell stays a person's to read: a serial number, a name, a place, a
quote that says where somebody is, what a picture shows. A finding is `stop` (exit 1)
or `ask`, each with the rule's reason, as rules.py's are. ledlab/vendor is not this
project's text and is passed over, and a file named like one that holds a key or the
PIN is never opened here (rules.py stops a tree that has one, by its name).
"""
import getpass
import ipaddress
import os
from pathlib import Path
import re
import socket
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checklist  # noqa: E402
import rules  # noqa: E402

DOCS = ('docs/',)                       # and every .md and .txt: where a version number may read as an address
# RFC 2544's range for testing gear between made-up networks, 198.18.x.x and 198.19.x.x. As a
# number: rules.py lets only the three example ranges through in code, and this file is code.
BENCHMARK = ipaddress.ip_network((0xc6120000, 15))
EXAMPLES_6 = ipaddress.ip_network('2001:db8::/32')      # RFC 3849
# a first group, then groups with one '::' among them or eight groups in all; ipaddress has the last word
IPV6 = re.compile(r'(?<![\w:.])([0-9A-Fa-f]{1,4}(?::[0-9A-Fa-f]{0,4}){2,7})(?![\w:.])')
# six pairs with the same sign between them, not inside a longer run
HARDWARE = re.compile(r'(?<![0-9A-Fa-f:-])([0-9A-Fa-f]{2}([:-])[0-9A-Fa-f]{2}(?:\2[0-9A-Fa-f]{2}){4})(?![0-9A-Fa-f:-])')
HARDWARE_EXAMPLES = '00:00:5e:00:53'                    # RFC 7042: the hardware addresses kept for examples
MAIL = re.compile(r'(?<![\w.+\\-])[A-Za-z0-9][\w.+-]*@((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,})(?![\w-])')
MAIL_EXAMPLES = ('example.com', 'example.net', 'example.org', 'example', 'invalid', 'test', 'localhost')
HOME = re.compile(r'''(?:(?<![\w./\\~-])/(?:home|Users)/|[A-Za-z]:[\\/]{1,2}Users[\\/]{1,2})([^\\/\s'"`)<>,;:]+)''')
HOME_NAMES = ('owner',)                 # the made-up user: /home/owner, C:\Users\owner
TOKEN = re.compile(r'(?<![A-Za-z0-9_-])(gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-[A-Za-z0-9_-]{30,}'
                   r'|xox[abprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}'
                   r'|eyJ[A-Za-z0-9_-]{15,}\.eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,})')
UUID = re.compile(r'(?<![0-9A-Fa-f-])[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}(?![0-9A-Fa-f-])')
PNG_NOTES = (b'tEXt', b'zTXt', b'iTXt', b'eXIf', b'tIME')
PUBLIC = "nothing personal goes public (docs/MULTI_MACHINE.md, 'The repository, and going public')"


def _docs(path):
    return path.startswith(DOCS) or path.endswith(('.md', '.txt'))


def _address(text):
    """(address, whose) for each IPv4 address in the text that could be a real machine's:
    whose is 'a home or office network's' or 'a public one'."""
    for match in rules.IPV4.finditer(text):
        try:
            address = ipaddress.IPv4Address(match.group(1))
        except ValueError:
            continue
        if (address.is_loopback or address.is_unspecified or address.is_multicast or str(address) == '255.255.255.255'
                or address in BENCHMARK or any(address in net for net in rules.DOCUMENTATION)):
            continue
        yield str(address), 'a public one' if address.is_global else "a home or office network's"


def _address_6(text):
    """Each IPv6 address in the text that could be a real machine's, told by its first two
    bytes: one handed out on the internet (20 to 3f), one kept for a network of one's own
    (fc, fd) or one a network card gives itself (fe80 to febf). A slice like [10::2] reads
    as an address and is none of those."""
    for match in IPV6.finditer(text):
        try:
            address = ipaddress.IPv6Address(match.group(1))
        except ValueError:
            continue
        first, second = address.packed[0], address.packed[1]
        if address in EXAMPLES_6:
            continue
        if 0x20 <= first <= 0x3f or first in (0xfc, 0xfd) or (first == 0xfe and 0x80 <= second <= 0xbf):
            yield str(address)


def _hardware(text):
    for match in HARDWARE.finditer(text):
        address = match.group(1).lower().replace('-', ':')
        if address.startswith(HARDWARE_EXAMPLES) or len(set(address.split(':'))) == 1:
            continue                    # an example's, or one pair six times over (all zeros, the broadcast)
        yield match.group(1)


def _mail(text):
    for match in MAIL.finditer(text):
        domain = match.group(1).lower()
        if not any(domain == kept or domain.endswith('.' + kept) for kept in MAIL_EXAMPLES):
            yield match.group(0)


def _home(text):
    for match in HOME.finditer(text):
        name = match.group(1)
        if name in HOME_NAMES or not re.search(r'[A-Za-z0-9]', name) or name[0] in '$%{*':
            continue                    # the made-up user, or a place for a name ('...', $USER)
        yield match.group(0)


def this_pc():
    """The names the PC this runs on goes by: {'user', 'home', 'host'}, each '' when it has none."""
    try:
        user = getpass.getuser()
    except (OSError, KeyError):
        user = ''
    home = os.path.expanduser('~')
    return {'user': user, 'home': home if home not in ('~', '/', '') else '', 'host': socket.gethostname()}


def _word(name):
    return re.compile(r'(?<![A-Za-z0-9])' + re.escape(name) + r'(?![A-Za-z0-9])', re.I)


def picture(data):
    """What a JPEG or a PNG carries beside its picture, as words; [] when nothing, None when
    it is neither or cannot be followed to its end."""
    notes = []
    if data[:2] == b'\xff\xd8':
        at = 2
        while at + 4 <= len(data):
            if data[at] != 0xff:
                return None
            marker = data[at + 1]
            if marker == 0xda:                              # the picture itself, to the end mark
                end = data.rfind(b'\xff\xd9')
                if end < 0:
                    return None
                if len(data) - end - 2:
                    notes.append(f'{len(data) - end - 2} bytes after the end of the picture')
                return notes
            if marker == 0xff:                              # padding before a marker
                at += 1
                continue
            if 0xd0 <= marker <= 0xd7 or marker == 0x01:
                at += 2
                continue
            length = struct.unpack('>H', data[at + 2:at + 4])[0]
            body = data[at + 4:at + 2 + length]
            if 0xe0 <= marker <= 0xef and not (marker == 0xe0 and body[:5] in (b'JFIF\0', b'JFXX\0')):
                name = body[:16].split(b'\0')[0].decode('ascii', 'replace')[:16]
                notes.append(f"a block of notes (APP{marker - 0xe0} '{name}', {len(body)} bytes)")
            elif marker == 0xfe:
                notes.append(f'a comment ({len(body)} bytes)')
            at += 2 + length
        return None
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        at = 8
        while at + 8 <= len(data):
            length, kind = struct.unpack('>I4s', data[at:at + 8])
            if kind in PNG_NOTES:
                notes.append(f"a block of notes ('{kind.decode()}', {length} bytes)")
            if kind == b'IEND':
                if len(data) - at - 12:
                    notes.append(f'{len(data) - at - 12} bytes after the end of the picture')
                return notes
            at += 12 + length
        return None
    return None


def files(root):
    """Every file git tracks in the tree and each new one it does not ignore, by name."""
    return sorted(set(checklist._names(checklist._git(root, 'ls-files', '-z', '--cached', '--others',
                                                      '--exclude-standard'))))


def kept_out(root, names):
    """Those of `names` git keeps out of a release (released.py)."""
    return checklist.kept_out(root, names)


def check(root, names=None):
    """Findings on every file of the tree: rule, level, path, line, message, why. `names`
    (this_pc()'s) adds the PC's own names to what is looked for."""
    root = Path(root)
    found = []

    def say(rule, level, path, line, message, why=PUBLIC):
        found.append({'rule': rule, 'level': level, 'path': path, 'line': line, 'message': message, 'why': why})

    names = names or {}
    words = {key: _word(names[key]) for key in ('user', 'host') if len(names.get(key) or '') >= 3}
    listed = files(root)
    passed = kept_out(root, listed)
    for path in listed:
        if checklist.app_files.vendor(path) or checklist.secret(path):
            continue
        if path in passed:                                  # no release holds it: a token alone is looked for
            if (root / path).is_symlink():
                continue                                    # a link is never read through
            try:
                data = (root / path).read_bytes()
            except OSError:
                continue
            if picture(data) is not None:
                continue                                    # a picture: its notes go nowhere public
            try:
                text = data.decode('utf-8')
            except UnicodeDecodeError:
                say('not-read', 'ask', path, None, 'not text, and not a JPEG or a PNG this can follow: nothing in it was read',
                    'what no check read, a person looks at before it is in git')
                continue
            for number, line in enumerate(text.splitlines(), 1):
                if TOKEN.search(line):
                    say('token', 'stop', path, number, 'a token of the kind a web service hands out', 'no key is ever put in a commit')
            continue
        file = root / path
        try:
            data = os.readlink(file).encode() if file.is_symlink() else file.read_bytes()
        except OSError:
            continue                                        # taken away in the working tree
        notes = picture(data)
        if notes is not None:
            for note in notes:
                say('picture-notes', 'stop', path, None, f'the picture carries {note}',
                    'a picture is published with its notes: where and with what it was made, and by whom')
            continue
        try:
            text = data.decode('utf-8')
        except UnicodeDecodeError:
            say('not-read', 'ask', path, None, 'not text, and not a JPEG or a PNG this can follow: nothing in it was read',
                'what no check read, a person looks at before it is public')
            continue
        docs = _docs(path)
        for number, line in enumerate(text.splitlines(), 1):
            for address, whose in _address(line):
                level = 'ask' if docs and whose == 'a public one' else 'stop'
                say('real-address', level, path, number, f'the address {address}, {whose} by its range',
                    'whether an address is somebody\'s own cannot be told from the file: examples use 192.0.2.x, '
                    '198.51.100.x or 203.0.113.x, and 198.18.x.x where one of those will not do')
            for address in _address_6(line):
                say('real-address', 'stop', path, number, f'the address {address}', 'examples use 2001:db8::')
            for address in _hardware(line):
                say('hardware-address', 'stop', path, number, f'the hardware address {address}',
                    'a network card\'s address names one machine for good: examples use 00:00:5E:00:53:xx')
            for address in _mail(line):
                say('mail-address', 'stop', path, number, f'the e-mail address {address}',
                    'examples use example.com, example.org or a name ending in .invalid')
            for folder in _home(line):
                say('home-folder', 'stop', path, number, f'the home folder {folder}',
                    'a home folder carries its user\'s name: the made-up one is /home/owner')
            if TOKEN.search(line):
                say('token', 'stop', path, number, 'a token of the kind a web service hands out', 'no key is ever put in a commit')
            for match in UUID.finditer(line):
                say('an-id', 'ask', path, number, f'the id {match.group(0)}',
                    'an id may name one machine, one disk or one install: a person says what this one is')
            if names.get('home') and names['home'] in line:
                say('this-pc', 'stop', path, number, "this PC's home folder, written out")
            for key, word in words.items():
                if word.search(line):
                    say('this-pc', 'ask', path, number, f"the word this PC has as its {key} name",
                        'it may be a plain word here and not the PC: a person says')
    return found


def tell(found, out=print, most=6):
    """The findings in plain lines: each stop, and the asks by what they ask, with the first places."""
    for f in found:
        if f['level'] == 'stop':
            where = f"{f['path']}:{f['line']}" if f['line'] else f['path']
            out(f"STOP {f['rule']}: {where}: {f['message']}\n     why: {f['why']}")
    asked = {}
    for f in found:
        if f['level'] != 'stop':
            asked.setdefault((f['rule'], f['why']), []).append(f)
    for (rule, why), rows in asked.items():
        places = [f"{f['path']}:{f['line']}" if f['line'] else f['path'] for f in rows]
        out(f"ASK  {rule}: {len(rows)} place(s) in {len({f['path'] for f in rows})} file(s): {rows[0]['message']}"
            + (' (and the like)' if len({f['message'] for f in rows}) > 1 else '')
            + f"\n     why: {why}\n     where: {', '.join(places[:most])}" + (' ...' if len(places) > most else ''))
    stops = sum(1 for f in found if f['level'] == 'stop')
    out(f'{stops} to fix, {len(found) - stops} to answer')
    return stops


def main(argv):
    rest = [a for a in argv if a != '--this-pc']
    root = Path(rest[0]).resolve() if rest else Path(__file__).resolve().parents[2]
    stops = tell(check(root, this_pc() if '--this-pc' in argv else None))
    passed = len(kept_out(root, files(root)))
    if passed:
        print(f'{passed} file(s) are kept out of a release by git (export-ignore): a token alone was looked for in them')
    return 1 if stops else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
