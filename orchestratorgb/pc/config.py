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

    {"night": {"from": "22:30", "to": "09:00"},
     "launchers": [{"picture": "claude", "run": ["gtk-launch", "com.anthropic.Claude"]}, null,
                   {"picture": "terminal", "run": ["ptyxis", "--new-window"]}],
     "ram": {"kind": "trident-z-rgb-ddr4", "board": "the board's own name", "addresses": ["0x73", "0x74"]},
     "parts": ["keyboard", "deck"]}

    night      when the case strip and the RAM dim, by this PC's own clock: from one time of
               day to another, which may be past midnight. false: never.
    launchers  what the three keys of the deck's second row open, left to right; null, or
               left out, is an empty key, and with no launchers all three are empty.
               picture: one the project draws for such a key (key_icons.NAMES). run: the
               program and its words, as a list; no shell reads it, and it is started as
               the deck's own key starts things (shortcuts.py), never by a press on a drawn
               deck. Read when the app starts. Taken only from a file that is this user's
               own, in a folder that is, and that nobody else may write (a group that is
               this user's alone may): a program is named there. Not on Windows yet.
    ram        a person's word that this PC's two lit memory sticks are a kind the app speaks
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
    parts      which parts of the project's shelf this PC has, by name (parts.py; `python3 -m
               orchestratorgb.pc.found` prints the line for what it can see here). The app starts,
               opens, lights and lists those and nothing else; with none named it lights
               nothing and opens nothing. A name the shelf has not is said and left out, and
               the others stand. Read when the app starts.
    drawn      which things the app lights nothing of this PC's 3D page draws, by name, from
               the shelf of drawings (drawings.py; `python3 -m orchestratorgb.pc.found` prints the line
               for what it can see here), as "drawn": ["monitor", "palm-rest"]: the board
               itself, a graphics card, the monitor. A part named in `parts` brings its own
               drawing and is not named here. A name the shelf has not is said and left
               out, as is a drawing that stands in a thing this config does not name (a
               graphics card with no board). Nothing is lit, opened or sent for it, and a
               wrong one never stops the lights. The viewer reads it when a page asks what
               to draw (fan_map.py), so a change shows at the page's next load.

The file is written by a person's agent as often as by a person, so nothing in it is
taken on trust: check() goes through every part, and what is wrong is said in words and
left out, with the usual value in its place. A wrong `night` or `launchers` never stops
the lights. A wrong `parts` leaves lights out, and that is meant: a name that is no part's
is left out, and a `parts` that is no list, or a file that cannot be read at all, names
none, as no file does, so an app that starts on it lights what is left and says what it
left out (`check` before a restart).
The running app reads the file when it is first asked and again when the file has changed,
looking no more than once a second, so a change to the night needs no restart.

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
from ..devices import parts
from ..link import pair
from ..map import kinds

USUAL = {'night': {'from': '22:30', 'to': '09:00'}, 'launchers': [], 'ram': None, 'parts': []}
LAUNCHERS = 3               # the deck's second row has three keys (shortcuts.KEYS)
WORDS, WORD = 16, 256       # the most words a launcher's program is started with, and the longest word
LOOK_EVERY = 1.0            # seconds between two looks at the file's time and size
_CLOCK = re.compile(r'([01]?\d|2[0-3]):([0-5]\d)')
_CONTROL = re.compile(r'[\x00-\x1f\x7f]')
_FOLDER = None              # the folder the app was started with (use), or None for this PC's own


def use(folder):
    """Read the running app's config from `folder` (app.py: the folder its settings are in)."""
    global _FOLDER
    _FOLDER = Path(folder) if folder is not None else None
    _HELD.forget()


def config_file(folder=None):
    return Path(folder or _FOLDER or pair.state_dir()) / 'config.json'


def _time_of_day(words):
    """(hour, minute) of 'HH:MM', or None."""
    found = _CLOCK.fullmatch(words) if isinstance(words, str) else None
    return (int(found[1]), int(found[2])) if found else None


def _night(value, faults):
    if value is False or value is None:
        return None
    if not isinstance(value, dict) or set(value) != {'from', 'to'}:
        faults.append('night: say {"from": "22:30", "to": "09:00"}, or false for never')
        return check_night(USUAL['night'])
    return check_night(value, faults)


def check_night(value, faults=None):
    """((hour, minute) it starts, (hour, minute) it ends), from two times of day in words."""
    start, end = _time_of_day(value['from']), _time_of_day(value['to'])
    if start is None or end is None or start == end:
        if faults is None:
            raise ValueError('the usual night is wrong')
        faults.append('night: "from" and "to" are two different times of day, as "22:30"')
        return check_night(USUAL['night'])
    return start, end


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


def _parts(value, faults):
    """The names of the shelf's parts this PC has, each once, in the shelf's order: check()'s
    'parts'. `hubs` and `twelve-fans` are two ways to light one hub, by this PC's own map
    and on the stage the kept themes were written for: named together, the twelve fans
    stay and `hubs` is left out, so that no config can take a PC's fans away from the way
    it has."""
    if not isinstance(value, list):
        faults.append('parts: a list of names, as python3 -m orchestratorgb.pc.found prints it; none is taken')
        return ()
    for at, name in enumerate(value):
        if not isinstance(name, str) or name not in parts.NAMES:
            faults.append(f'parts: {json.dumps(name, default=str)[:40]} is none of {", ".join(parts.NAMES)}; it is left out')
        elif name in value[:at]:
            faults.append(f'parts: {name} is named twice; it is taken once')
    named = parts.named([name for name in value if isinstance(name, str)])
    if 'hubs' in named and 'twelve-fans' in named:
        faults.append("parts: hubs and twelve-fans are both named, and one hub cannot be driven two ways: by this PC's own "
                      'map (hubs) and in the layout the kept themes were written for (twelve-fans). hubs is left out; name '
                      'only the one this PC has')
        named = tuple(name for name in named if name != 'hubs')
    return named


USUAL['drawn'] = []         # the `drawn` part's usual value: none named (its checker is next; it alone reads the shelf of drawings)


def _drawn(value, has, faults):
    """The names of the shelf's drawings this PC's page draws, each once, in the shelf's order:
    check()'s 'drawn'. `has` is the PC's parts (check()'s 'parts'): a drawing that stands in a
    thing they and the list do not bring is said and left out."""
    from ..page import drawings
    if not isinstance(value, list):
        faults.append('drawn: a list of names, as python3 -m orchestratorgb.pc.found prints it; none is taken')
        return ()
    for at, name in enumerate(value):
        if not isinstance(name, str) or name not in drawings.NAMES:
            faults.append(f'drawn: {json.dumps(name, default=str)[:40]} is none of {", ".join(drawings.NAMES)}; it is left out')
        elif name in value[:at]:
            faults.append(f'drawn: {name} is named twice; it is taken once')
    named = drawings.named([name for name in value if isinstance(name, str)])
    lacking = dict(drawings.lacks(has, named))
    for name, need in lacking.items():
        faults.append(f'drawn: {name} is drawn only with {drawings.how(need)}; this config has not that, so it is left out')
    return tuple(name for name in named if name not in lacking)


def check(value):
    """What a config says, part by part: ({'night': (start, end) or None, 'launchers': one for
    each key of the deck's second row, (picture, program and words) or None, 'ram': a person's
    word for the memory sticks (_ram) or None, 'parts': the names of the shelf's parts this PC
    has, 'drawn': the names of the shelf's drawings its page draws (_drawn)}, [what is wrong, in
    words]). A part that is wrong, or missing, has its usual value."""
    faults = []
    if not isinstance(value, dict):
        faults.append('the file holds one object: { ... }')
        value = {}
    for name in sorted(set(value) - set(USUAL)):
        faults.append(f'{name}: no such part (the parts: {", ".join(sorted(USUAL))})')
    said = {'night': _night(value.get('night', USUAL['night']), faults),
            'launchers': _launchers(value.get('launchers', USUAL['launchers']), faults),
            'ram': _ram(value.get('ram', USUAL['ram']), faults),
            'parts': _parts(value.get('parts', USUAL['parts']), faults)}
    said['drawn'] = _drawn(value.get('drawn', USUAL['drawn']), said['parts'], faults)       # after the parts: a drawing may stand in one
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


def night_at(hour, minute, night='held'):
    """Whether (hour, minute) of the day is in the night: this PC's own, or `night` as check()
    gives one."""
    if night == 'held':
        night = get()['night']
    if night is None:
        return False
    start, end = night
    at = (hour, minute)
    return start <= at < end if start < end else at >= start or at < end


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
    night = config['night']
    say('night: ' + ('never' if night is None else '{:02d}:{:02d} to {:02d}:{:02d}'.format(*night[0], *night[1])))
    for at, launcher in enumerate(config['launchers']):
        say(f'launcher {at + 1}: ' + ('empty' if launcher is None else f'{launcher[0]}, runs {" ".join(launcher[1])}'))
    ram = config['ram']
    say('ram: ' + ('no word: nothing is written to the memory bus' if ram is None else
                   f"{kinds.STICKS[ram['kind']].name}, in the board {ram['board']}, at "
                   + ' and '.join(f'{place:#04x}' for place in ram['addresses'])))
    say('parts: ' + (', '.join(config['parts']) or 'none (python3 -m orchestratorgb.pc.found says which are on this PC)'))
    say('drawn: ' + (', '.join(config['drawn']) or 'none besides what the parts bring (python3 -m orchestratorgb.pc.found says which can be)'))
    for fault in faults:
        say(f'wrong: {fault}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
