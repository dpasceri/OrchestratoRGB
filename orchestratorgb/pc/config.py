"""This PC's own settings: what is true of this machine and of nobody else's.

docs/MULTI_MACHINE.md, "For anyone's PC": the capability and the instructions are the
app, and the config is the thing that is one PC's own. What every PC shares
is in git. What is one PC's own is in that PC's own folder (pair.state_dir(), where its
role, its map and its settings already are), never in git, and this file reads the part
of it a person or their agent writes by hand: `config.json`.

    python3 -m orchestratorgb.pc.config            what this PC's config says, and where its file is
    python3 -m orchestratorgb.pc.config check      whether the file is right; nothing is run or changed

What the file may say (every part may be left out, and a PC with no file at
all runs on the usual values):

    {"launchers": [{"picture": "claude", "run": ["gtk-launch", "com.anthropic.Claude"]}, null,
                   {"picture": "terminal", "run": ["ptyxis", "--new-window"]}],
     "ram": {"kind": "trident-z-rgb-ddr4", "board": "the board's own name", "addresses": ["0x73", "0x74"]},
     "chain": [{"lights": 24, "size": 120}, {"lights": 24, "size": 120}, {"lights": 12, "size": 140}],
     "dictation": {"socket": "the service's socket"},
     "parts": ["galleon-100-sd", "galleon-100-sd-deck"]}

    launchers  what the three keys of the deck's second row open, left to right; null, or
               left out, is an empty key, and with no launchers all three are empty.
               picture: one the project draws for such a key (key_icons.NAMES). run: the
               program and its words, as a list; no shell reads it, and it is started as
               the deck's own key starts things (shortcuts.py), never by a press on a drawn
               deck. Read when the app starts. Taken only from a file that is this user's
               own, in a folder that is, and that nobody else may write (a group that is
               this user's alone may): a program is named there. Not on Windows yet.
    ram        the word that this PC's two lit memory sticks are a kind the app speaks
               to. Without it the app opens no memory bus and writes nothing to one: what
               sits on one PC's bus where such sticks sit on another's may be
               anything (ram.py, which says what is written and why). kind: the kind of
               stick, one on the shelf (kinds.STICKS). board: the board they are in, by the
               name the PC gives it, so that the word does not go to another PC with the
               file (`python3 -m orchestratorgb.devices.ram` says that name, and what else the PC says for
               sure). addresses: the two places on the memory bus the sticks stand at, the
               near stick's first, each as "0x73": the app writes to those two, and to the
               one every such stick wakes at, to move them there after a cold start. A part
               that is wrong is no word. Read when the app starts. Taken only from a file
               that is this user's own, as the launchers are. Not on Windows.
    chain      the fans chained on the second D_LED plug of the board's light chip (the
               part it8297-fans), in the order the chain runs from the plug: for each,
               how many lights it has (one ring of them; plug_fans.py) and how big it is,
               120, 140 or 200 mm. A plug cannot say what is on it, so this is the
               person's word, as what is on a hub is the hub's. Each fan goes on this
               PC's own map by the plug's letters and its number along the chain
               (8297-1 is the one nearest the plug). A chain that is wrong anywhere is no
               word, and the part is then left out: nothing is sent to that plug.
               Read when the app starts.
    dictation  this PC's dictation service, a program of its own outside the app that
               listens to the microphone and types what it hears. With it the deck has a
               key that starts a dictation and a page that shows the microphone is on
               (dictation.py, which says what the app says to such a service and what it
               is told); without it the deck has no such key and the app has no way to
               one. socket: the name of the service's socket in this user's own runtime
               folder ($XDG_RUNTIME_DIR), a name and never a path, so it is a socket only
               this user can have made. Read when the app starts. Taken only from a
               file that is this user's own, as the launchers are: what it names turns a
               microphone on. Not on Windows.
    parts      which parts of the project's shelf this PC has, by name: each part by its
               product (parts.py; `python3 -m orchestratorgb.pc.found` prints the line for what it
               can see here). The app starts, opens, lights and lists those and nothing
               else; with none named it lights nothing and opens nothing. A name the shelf
               has not is said and left out, and the others stand. Read when the app starts.
               A part brings its own drawing to this PC's 3D page; the things the page draws
               that the app lights nothing of are the build's to name (build.py, `drawn`).

The file is written by a person's agent as often as by a person, so nothing in it is
taken on trust: check() goes through every part, and what is wrong is said in words and
left out, with the usual value in its place. A wrong `launchers` never stops
the lights. A wrong `parts` leaves lights out, and that is meant: a name that is no part's
is left out, and a `parts` that is no list, or a file that cannot be read at all, names
none, as no file does, so an app that starts on it lights what is left and says what it
left out (`check` before a restart).
The running app reads the file when it is first asked and again when the file has changed,
looking no more than once a second.

The folder is this PC's own (pair.state_dir()), or the one the app was started with
(use(), from app.py's --state-dir).

Stdlib only. No device and no network; the one file it reads is in this PC's own folder.
"""
import json
import os
from pathlib import Path
import re
import sys
import threading
import time

from ..devices.deck import key_icons
from ..devices import parts, plug_fans
from ..link import pair
from ..map import kinds

USUAL = {'launchers': [], 'ram': None, 'chain': None, 'dictation': None, 'parts': []}
LAUNCHERS = 3               # the deck's second row has three keys (shortcuts.KEYS)
WORDS, WORD = 16, 256       # the most words a launcher's program is started with, and the longest word
LOOK_EVERY = 1.0            # seconds between two looks at the file's time and size
_CONTROL = re.compile(r'[\x00-\x1f\x7f]')
_FOLDER = None              # the folder the app was started with (use), or None for this PC's own


def use(folder):
    """Read the running app's config from `folder` (app.py: the folder its settings are in)."""
    global _FOLDER
    _FOLDER = Path(folder) if folder is not None else None
    _HELD.forget()


def config_file(folder=None):
    return Path(folder or _FOLDER or pair.state_dir()) / 'config.json'


def _launcher(entry, at, faults):
    """(picture, (the program, its words...)) of one key's entry, or None for an empty key."""
    if entry is None:
        return None
    right = (isinstance(entry, dict) and set(entry) == {'picture', 'run'}
             and isinstance(entry['picture'], str) and entry['picture'] in key_icons.NAMES
             and isinstance(entry['run'], list) and 1 <= len(entry['run']) <= WORDS
             and all(isinstance(word, str) and 0 < len(word) <= WORD and not _CONTROL.search(word)
                     for word in entry['run'])
             and not entry['run'][0].startswith('-'))
    if not right:
        faults.append(f'launchers: key {at + 1} is null or {{"picture": one of {", ".join(key_icons.NAMES)}, '
                      '"run": [the program, then its words]}; that key is left empty')
        return None
    return entry['picture'], tuple(entry['run'])


def _launchers(value, faults):
    """One for each key of the row, left to right: check()'s 'launchers'."""
    if not isinstance(value, list) or len(value) > LAUNCHERS:
        faults.append(f'launchers: a list of up to {LAUNCHERS} keys, left to right; all are left empty')
        return (None,) * LAUNCHERS
    if os.name == 'nt' and any(entry is not None for entry in value):
        faults.append('launchers: not on Windows yet; all are left empty')
        return (None,) * LAUNCHERS
    keys = [_launcher(entry, at, faults) for at, entry in enumerate(value)]
    return tuple(keys + [None] * (LAUNCHERS - len(keys)))


RAM_STICKS = 2              # the app lights two sticks: ram-0, the near one, and ram-1 (ram.py trades between them)
_PLACE = re.compile(r'0x[0-9a-fA-F]{2}')


def _ram(value, faults):
    """A `ram` part that is right, as {'kind', 'board', 'addresses': (the near stick's place,
    the far one's)}. None for no part and for a wrong one: no word, and nothing is written
    to a memory bus (ram.py)."""
    if value is None or value is False:
        return None
    nothing = '; nothing is written to the memory bus'
    if os.name == 'nt':
        faults.append('ram: not on Windows' + nothing)
        return None
    if not isinstance(value, dict) or set(value) != {'kind', 'board', 'addresses'}:
        faults.append('ram: say {"kind": ..., "board": ..., "addresses": [..., ...]}, or leave the part out' + nothing)
        return None
    kind, board, places = value['kind'], value['board'], value['addresses']
    if not isinstance(kind, str) or kind not in kinds.STICKS:
        faults.append(f'ram: "kind" is one of: {", ".join(sorted(kinds.STICKS))}' + nothing)
        return None
    if not isinstance(board, str) or not 0 < len(board) <= WORD or board != board.strip() or _CONTROL.search(board):
        faults.append('ram: "board" is the name this PC gives its board (python3 -m orchestratorgb.devices.ram says it)' + nothing)
        return None
    may = kinds.STICKS[kind].places
    if not (isinstance(places, list) and len(places) == RAM_STICKS
            and all(isinstance(place, str) and _PLACE.fullmatch(place) and int(place, 16) in may for place in places)
            and len({int(place, 16) for place in places}) == RAM_STICKS):
        faults.append(f'ram: "addresses" are the {RAM_STICKS} places the sticks stand at, the near stick\'s first, as '
                      f'["0x73", "0x74"]: different ones, each one of {", ".join(f"{place:#04x}" for place in may)}' + nothing)
        return None
    return {'kind': kind, 'board': board, 'addresses': tuple(int(place, 16) for place in places)}


def _chain(value, faults):
    """The fans chained on the second D_LED plug of the board's light chip, as (how many
    lights, its size in mm) for each, in the chain's order from the plug: check()'s 'chain'.
    None for no chain and for a wrong one: no word, and nothing is sent to that plug."""
    if value is None:
        return None
    nothing = '; nothing is sent to that plug'
    if not isinstance(value, list) or not 1 <= len(value) <= plug_fans.FANS_MOST:
        faults.append(f'chain: a list of the fans chained on the plug, nearest first, 1 to {plug_fans.FANS_MOST} of them, each '
                      '{"lights": how many, "size": 120, 140 or 200}' + nothing)
        return None
    fans = []
    for at, fan in enumerate(value):
        if not (isinstance(fan, dict) and set(fan) == {'lights', 'size'} and type(fan['lights']) is int
                and 1 <= fan['lights'] <= plug_fans.LIGHTS_MOST and type(fan['size']) is int and fan['size'] in plug_fans.SIZES):
            faults.append(f'chain: fan {at + 1} is {{"lights": 1 to {plug_fans.LIGHTS_MOST}, "size": '
                          f'{", ".join(map(str, plug_fans.SIZES[:-1]))} or {plug_fans.SIZES[-1]}}}' + nothing)
            return None
        fans.append((fan['lights'], fan['size']))
    if sum(lights for lights, _ in fans) > plug_fans.CHAIN_MOST:
        faults.append(f'chain: {sum(lights for lights, _ in fans)} lights in all, and the plug takes {plug_fans.CHAIN_MOST} at most' + nothing)
        return None
    return tuple(fans)


_SOCKET = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]*')
SOCKET_MOST = 64            # the longest name a dictation service's socket may have (dictation.NAME_MOST)


def _dictation(value, faults):
    """A `dictation` part that is right, as {'socket': the name}. None for no part and for a
    wrong one: the deck then has no dictation key."""
    if value is None or value is False:
        return None
    nothing = '; the deck has no dictation key'
    if os.name == 'nt':
        faults.append('dictation: not on Windows' + nothing)
        return None
    if not isinstance(value, dict) or set(value) != {'socket'}:
        faults.append('dictation: say {"socket": the name of the service\'s socket}, or leave the part out' + nothing)
        return None
    name = value['socket']
    if not isinstance(name, str) or not _SOCKET.fullmatch(name) or len(name) > SOCKET_MOST:
        faults.append('dictation: "socket" is the name of a socket in this user\'s runtime folder: letters, digits, '
                      f'".", "_" and "-", {SOCKET_MOST} at most, and no path' + nothing)
        return None
    return {'socket': name}


def _parts(value, faults):
    """The names of the shelf's parts this PC has, each once, in the shelf's order: check()'s
    'parts'. `twelve-fans` and the parts that bring devices onto this PC's own map
    (parts.MAPPED) are two ways to light a PC: on the stage the kept themes were written for,
    and by this PC's own map. Named together, the twelve fans stay and the others are left
    out, so that no config can take a PC's fans away from the way it has. (`icue-link-hub`
    and `twelve-fans` are, besides, two ways to drive one hub.)"""
    if not isinstance(value, list):
        faults.append('parts: a list of names, as python3 -m orchestratorgb.pc.found prints it; none is taken')
        return ()
    for at, name in enumerate(value):
        if not isinstance(name, str) or name not in parts.NAMES:
            faults.append(f'parts: {json.dumps(name, default=str)[:40]} is none of {", ".join(parts.NAMES)}; it is left out')
        elif name in value[:at]:
            faults.append(f'parts: {name} is named twice; it is taken once')
    named = parts.named([name for name in value if isinstance(name, str)])
    if 'icue-link-hub' in named and 'twelve-fans' in named:
        faults.append("parts: icue-link-hub and twelve-fans are both named, and one hub cannot be driven two ways: by this "
                      "PC's own map (icue-link-hub) and in the layout the kept themes were written for (twelve-fans). "
                      'icue-link-hub is left out; name only the one this PC has')
        named = tuple(name for name in named if name != 'icue-link-hub')
    mapped = [name for name in named if name in parts.MAPPED]
    if mapped and 'twelve-fans' in named:
        said = ' and '.join(mapped)
        faults.append(f'parts: {said} and twelve-fans are both named, and a PC is lit by its own map ({said}) or in the '
                      f'layout the kept themes were written for (twelve-fans), not both. {said} {"is" if len(mapped) == 1 else "are"} '
                      'left out; name only the one this PC has')
        named = tuple(name for name in named if name not in parts.MAPPED)
    return named


def check(value):
    """What a config says, part by part: ({'launchers': one for each key of the deck's second
    row, (picture, program and words) or None, 'ram': the word for the memory sticks
    (_ram) or None, 'chain': the fans on the board light chip's second plug (_chain) or
    None, 'dictation': this PC's dictation service (_dictation) or None, 'parts': the names
    of the shelf's parts this PC has}, [what is wrong, in words]).
    A part that is wrong, or missing, has its usual value; `it8297-fans` without a chain
    that is right is left out of the parts."""
    faults = []
    if not isinstance(value, dict):
        faults.append('the file holds one object: { ... }')
        value = {}
    for name in sorted(set(value) - set(USUAL)):
        faults.append(f'{name}: no such part (the parts: {", ".join(sorted(USUAL))})')
    said = {'launchers': _launchers(value.get('launchers', USUAL['launchers']), faults),
            'ram': _ram(value.get('ram', USUAL['ram']), faults),
            'chain': _chain(value.get('chain', USUAL['chain']), faults),
            'dictation': _dictation(value.get('dictation', USUAL['dictation']), faults),
            'parts': _parts(value.get('parts', USUAL['parts']), faults)}
    if 'it8297-fans' in said['parts'] and said['chain'] is None:
        faults.append('parts: it8297-fans is named, and the config has no chain that says which fans are on that plug; '
                      'it8297-fans is left out')
        said['parts'] = tuple(name for name in said['parts'] if name != 'it8297-fans')
    return said, faults


def _alone(found):
    """Whether what `found` (an os.stat) tells of is this user's and nobody else may write it.
    Its group may, where that group is this user's alone: the group many systems make for
    each user, with a umask that lets it write."""
    if found.st_uid != os.getuid() or found.st_mode & 0o002:
        return False
    if not found.st_mode & 0o020:
        return True
    import grp                  # where there are such groups: this file loads without them
    import pwd
    try:
        members = set(grp.getgrgid(found.st_gid).gr_mem)
        members.update(entry.pw_name for entry in pwd.getpwall() if entry.pw_gid == found.st_gid)
        return members <= {pwd.getpwuid(os.getuid()).pw_name}
    except (KeyError, OSError):
        return False


def own(path):
    """Whether the file is this user's own, in a folder that is, and nobody else may write
    either: what a file must be before a program named in it is started."""
    if os.name == 'nt':
        return False
    try:
        return _alone(os.stat(path)) and _alone(os.stat(Path(path).parent))
    except OSError:
        return False


def read(folder=None):
    """This PC's config as check() gives it. No file: the usual values and nothing wrong."""
    path = config_file(folder)
    try:
        text = path.read_text(encoding='utf-8-sig')      # with or without the mark Windows' tools put first
    except FileNotFoundError:
        return check({})
    except (OSError, UnicodeError) as error:
        return check({})[0], [f'the file could not be read: {error}']
    try:
        config, faults = check(json.loads(text))
    except (ValueError, RecursionError) as error:        # RecursionError: lists nested too deep to read
        return check({})[0], [f'the file is not JSON: {error}']
    if any(config['launchers']) and not own(path):
        config['launchers'] = (None,) * LAUNCHERS
        faults.append('launchers: all are left empty, because the file or its folder is another user\'s, or '
                      'others may write it (chmod 600 the file, chmod 700 its folder)')
    if config['ram'] is not None and not own(path):
        config['ram'] = None
        faults.append('ram: nothing is written to the memory bus, because the file or its folder is another user\'s, '
                      'or others may write it (chmod 600 the file, chmod 700 its folder)')
    if config['dictation'] is not None and not own(path):
        config['dictation'] = None
        faults.append('dictation: the deck has no dictation key, because the file or its folder is another user\'s, '
                      'or others may write it (chmod 600 the file, chmod 700 its folder)')
    return config, faults


class _Held:
    """The running app's config: read when first asked, and again when the file's time or
    size has changed, looked at no more than once in LOOK_EVERY seconds. What is wrong with
    a file is said once for each state of the file."""

    def __init__(self):
        self.lock = threading.Lock()
        self.config, self.seen, self.next_look = None, None, 0.0

    def forget(self):
        with self.lock:
            self.config, self.seen, self.next_look = None, None, 0.0

    def _state(self):
        try:
            found = os.stat(config_file())
            return found.st_mtime_ns, found.st_size, found.st_mode, found.st_uid
        except OSError:
            return None

    def get(self):
        now = time.monotonic()
        if self.config is not None and now < self.next_look:
            return self.config
        with self.lock:
            state = self._state()
            if self.config is None or state != self.seen:
                self.config, faults = read()
                self.seen = state
                for fault in faults:
                    print(f'config: {fault} (the usual value is used)', flush=True)
            self.next_look = now + LOOK_EVERY
            return self.config


_HELD = _Held()


def get():
    """The running app's config (check()'s first value)."""
    return _HELD.get()


def main(argv=None, say=print):
    argv = sys.argv[1:] if argv is None else argv
    if argv not in ([], ['check']):
        say(__doc__.strip())
        return 2
    path = config_file()
    config, faults = read()
    if argv == ['check']:
        for fault in faults:
            say(fault)
        if not config['parts']:         # right, and still worth saying before a restart
            say('parts: none are named, so an app started on this lights nothing (python3 -m orchestratorgb.pc.found prints the line)')
        say(f'{path}: ' + (f'{len(faults)} wrong' if faults else 'right' if path.is_file() else 'no file, which is fine'))
        return 1 if faults else 0
    say(f'{path}' + ('' if path.is_file() else ' (no file: the usual values)'))
    for at, launcher in enumerate(config['launchers']):
        say(f'launcher {at + 1}: ' + ('empty' if launcher is None else f'{launcher[0]}, runs {" ".join(launcher[1])}'))
    ram = config['ram']
    say('ram: ' + ('no word: nothing is written to the memory bus' if ram is None else
                   f"{kinds.STICKS[ram['kind']].name}, in the board {ram['board']}, at "
                   + ' and '.join(f'{place:#04x}' for place in ram['addresses'])))
    chain = config['chain']
    say('chain: ' + ('no word: nothing is sent to the second plug of the board\'s light chip' if chain is None else
                     ', '.join(f'{name} {lights} lights, {size} mm' for name, (lights, size) in zip(plug_fans.names(len(chain)), chain))))
    talk = config['dictation']
    say('dictation: ' + ('no word: the deck has no dictation key' if talk is None else
                         f"the service whose socket is {talk['socket']}, in this user's runtime folder"))
    say('parts: ' + (', '.join(config['parts']) or 'none (python3 -m orchestratorgb.pc.found says which are on this PC)'))
    for fault in faults:
        say(f'wrong: {fault}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
