"""This PC's build: how one PC is put together, as data in the PC's own folder.

The repository holds what every PC shares: the modules (a driver, a drawing, a theme, the
twelve fans' stage). How one PC is put together of them is that PC's own and is kept on it,
never in git: `build.json` in the PC's own folder, beside `config.json`. The config says
which parts a PC has (config.py); the build says what its 3D page draws besides them, where
they all are and what they are called. Where a PC has no `build.json` the sample build
stands: `orchestratorgb/pc/sample-build.json`, which comes with the project.

    python3 -m orchestratorgb.pc.build            which file was read, whether it is whole, what the build says
    python3 -m orchestratorgb.pc.build check      the same (both end 1 where the PC's file is wrong)
    python3 -m orchestratorgb.pc.build sample     the sample build as JSON, to start a PC's own file from

What the file may say. Every part may be left out, and every name in a part: the sample's
value then stands for it.

    {"fans":      {"1": [-261.0, 392.0, 45.0], "2": [131.0, 117.0, 100.0]},
     "places":    {"mouse": [-611.0, 20.0, 312.0]},
     "names":     {"icue-link-psu": "HX1500i SHIFT", "it8297-strip": "Light strip"},
     "about":     {"antenna": "The radio the home's Z-Wave devices are reached through."},
     "poses":     {"pad": [-825.0, 805.0, 85.0]},
     "distances": {"keyboard": 94.0},
     "cards":     {"card-top": "powercolor"},
     "second-pc": {"memory": "none", "head": "front"},
     "drawn":     ["board", "monitor", "palm-rest"]}

    fans      where the middle of each fan of the twelve fans' stage is (linkmap.py), by the
              fan's channel on its hub: [x, y, z] in the case's millimetres, from the middle
              of the case's floor, x toward the case's front, y up, z toward the glass. No
              number is past FAN_REACH either way. The themes time what crosses the case by
              these (looks.FAN_MM).
    places    where the things on the desk are, in the same millimetres, no number past
              DESK_REACH either way. The themes time what crosses the desk by these
              (looks.PLACES):
                stand        the headset stand: the band round its foot
                stand-logo   its logo up the post
                mouse        the mouse, on its pad
                pad-right    the mouse pad's front-right corner, the one nearest the case
                pad-logo     the logo on the pad's hub box
                pad-edge     the middle of the pad's left end, the far end of its long run
                keys         the deck's keys
                rings        the deck's two dial rings
    names     what this PC's own things are called where the app and the 3D page name them: a
              label of at most LABEL characters, a part by the part's name (parts.py). A label
              is shown as text and nothing else: never run, never looked up, never made part
              of a path or of a page's markup.
                icue-link-psu  the power supply (the app's GET /v1/devices)
                it8297-strip   the strip of lights on the board's header (the lights' layout)
                page           the 3D page, as the browser's tab names it, where the page draws the
                               case of the twelve fans' stage
                this-pc        the 3D page's group of tabs that look at this PC, as a screen reader
                               says it
                other-pc       its group of tabs that look at the other PC on the desk, the one this
                               PC leads
                tower-1        the first LT100 tower on the wire, drawn with the button
                tower-2        the second LT100 tower on the wire
    about     what the 3D page's card says of one of this PC's own things, where what it says is
              that PC's own to say: a line of at most LINE characters, checked as a label is and
              shown as one.
                antenna        the antenna on the desk
                second-pc      the other PC on the desk, the one this PC leads, where the page
                               draws it in the 7000D
    poses     where the things stand that the 3D page places on the desk by themselves:
              [x, z, turn]. x and z are the thing's middle on the desk in the case's millimetres,
              neither past DESK_REACH either way; turn is how far it is turned about the upright,
              in degrees, anticlockwise seen from above, from -TURN to TURN. What lies on the
              mouse pad or stands beside it is placed from the pad's pose and from `distances`,
              never typed in.
                stand          the headset stand's base: with no turn its logo faces the glass side
                antenna        the antenna's base: with no turn the bay for its cable faces the case
                pad            the mouse pad: with no turn the edge its owner sits at faces the
                               glass side
                mouse          the mouse, on the pad: with no turn its nose points to the case's
                               front
                tower-1        the centre of the controller foot. With no turn the sails face
                               the glass side and the sockets face away.
                tower-2        the centre of the second foot, turned in the same way
    tower-posts  which way the strip of each reversible LT100 post faces in its foot, by the
                 same two names. front faces the sails, rear the sockets.
    distances lengths the 3D page works places out from, in millimetres, each from 0 to DESK_REACH:
                keyboard       from the pad's front edge in to the keyboard's front edge (the
                               keyboard lies on the pad's centre line, square to it)
                eyes           from the middle of the monitor's glass out to the eyes of whoever
                               sits at it: the other PC's glass is turned to them
                second-pc      from the pad's far-left corner, as seen from the chair, out to the
                               other PC's front corner, along that corner's diagonal
    cards     which graphics card the 3D page draws in each slot of the board, by the drawing's
              name (drawings.py; which of the three a PC has is `drawn`'s to say): the name of a
              card the page has a model of, one of CARD_MODELS.
                card-top       the board's top slot
                card-middle    its middle slot
                card-bottom    its bottom slot
    second-pc what stands in the other PC on the desk, the one this PC leads, where the 3D page
              draws it in the 7000D: for each place one of the names SECOND_PC has for it. Which
              case that PC is in and where its fans are is its own map's to say, never this
              file's. Its memory, cooler and card stand on its board or are plugged into it,
              and are drawn only where the board is named too.
                supply         the power supply in the case's bay: hx1200i, or none
                cable-cover    the case's cable cover beside the board: on, or off
                board          its board: b550-tomahawk, or none
                memory         a stick in each of that board's four slots: ripjaws-v, or none
                cooler         its liquid cooler, the radiator in the case's top: titan-360, or none
                head           which way the tubes leave the cooler's head: front or rear, toward
                               the case's front or its back
                tubes          the end of the radiator its tubes leave at: front or rear
                card           its graphics card, upright on the case's own bracket: aorus-9070xt,
                               or none
    drawn     which things the app lights nothing of this PC's 3D page draws (the board itself, a
              graphics card, the monitor), by name: a list of names of DRAWINGS, each once
              (drawings.py says what each is; `python3 -m orchestratorgb.pc.found` prints the line
              for what it can see here). A part of the config's `parts` brings its own drawing
              and is not named here. A drawing that stands in another is drawn only where that
              other stands, which a part of the config may bring: a graphics card where the
              board is drawn, the board where the twelve fans' case is, the palm rest where the
              keyboard is. That is worked out with the config as it is when a page asks what to
              draw (drawings.stands, fan_map.desk_of), so a name here never makes a build
              wrong for the parts a config names; it is not drawn while what it stands in is
              not. The sample names none. Nothing is lit, opened or sent for a drawing.

Data only: that is the rule of this file. A build holds numbers, names this project
already has, short labels and a line of words for a card. It never holds a program, a path,
a place on a bus, a USB id, a speed or a network address (what of those is one PC's own is
config.py's, behind checks of its own), and no code is ever loaded from the PC's folder.
Nothing in a build sizes or addresses what is written to a device: how many lights a chip or
a hub is sent, and which channel a device is asked on, stay in the code, and what a hub says
of itself stays the truth (case_strip.STRIP_LEN and CLOCKED_LEN, linkhub.SUPPLY). The 3D
page is handed the whole build (fan_map.build_module), and a page's files may be read by
whoever can reach the page: so nothing goes in a build that could not stand in the page's
own files. What a build names of the project's own (a card, a drawing, a thing in the other
PC) is checked against the names kept here, CARD_MODELS, DRAWINGS and SECOND_PC, which the
page's own files have too; a name that is none of them is wrong, never looked up anywhere.
Whoever gives a build a new part keeps to all of that, writes its checker here and its
value into the sample, and says in the list above what it is.

Nothing in the file is taken on trust: a person's agent writes it as often as a person.
Every value is checked for its kind and its range before anything uses it. A file that is
wrong anywhere (not JSON, a name said twice, a part or a name this project has not, a
number of the wrong kind or out of range, a label or a line too long or with a character
that does not print, a `drawn` that is no list of names, a file too large or not a plain
file) is not used at all: the whole sample stands in its place, never a mix of the two.
problems() says why, in words; the app says it in its log and
`python3 -m orchestratorgb.pc.build` on a terminal.

A program reads the file once: when the first file that needs the build is loaded
(looks.py), from this PC's own folder, or from the one use() named before that (app.py
names the folder of its --state-dir, before it loads anything else). So a change shows
when the app and the viewer are next started.

Stdlib only, and nothing of the app: the files everything else loads load this one. No
device and no network. It reads two files, the PC's `build.json` and the sample, and writes
none.
"""
from collections import namedtuple
import json
import os
from pathlib import Path
import stat
import sys
import unicodedata

FILE = 'build.json'                                         # in the PC's own folder
SAMPLE = Path(__file__).with_name('sample-build.json')      # where a PC's folder says nothing
PARTS = ('fans', 'places', 'names', 'about', 'poses', 'tower-posts', 'distances', 'cards', 'second-pc', 'drawn')     # what a build says, in the order it is said
FAN_REACH = 1000.0          # mm: no fan's middle is further than this from the middle of the case's floor, along any axis
DESK_REACH = 5000.0         # mm: and nothing on the desk further than this
REACH = {'fans': FAN_REACH, 'places': DESK_REACH}
TURN = 360.0                # degrees: nothing on the desk is turned further than this, either way
LABEL = 64                  # the most characters a name has
LINE = 200                  # and the most a card's line has
LIMIT = 65536               # bytes: a whole build is under two thousand, and a file past this is not read
MOST = 8                    # the most faults of one file that are said one by one
# The graphics cards the 3D page has a model of, by the page's own names for them (case-gpus.js,
# GPU_MODELS; drawings.py says what each is).
CARD_MODELS = ('turbo', 'powercolor')
# What the 3D page can stand in the other PC's 7000D, and what it can be told of how that stands,
# by the place: the names a build may say there (case-second-pc.js, SECOND_PC_FITS, has the same).
SECOND_PC = {'supply': ('hx1200i', 'none'), 'cable-cover': ('on', 'off'), 'board': ('b550-tomahawk', 'none'),
             'memory': ('ripjaws-v', 'none'), 'cooler': ('titan-360', 'none'), 'head': ('front', 'rear'),
             'tubes': ('front', 'rear'), 'card': ('aorus-9070xt', 'none')}
# The things the 3D page can draw that the app lights nothing of, by the page's own names for them, in the
# order a build holds them: the names `drawn` may say (drawings.py, SHELF, has the same, with what each is
# and what it stands in; case-desk.js, DRAWS, has them too).
DRAWINGS = ('board', 'memory', 'processor', 'card-top', 'card-middle', 'card-bottom', 'power-supply', 'monitor', 'palm-rest',
            'antenna', 'light-towers')
HOW = {'fans': f'[x, y, z] in millimetres: three numbers, none past {FAN_REACH:g} either way',
       'places': f'[x, y, z] in millimetres: three numbers, none past {DESK_REACH:g} either way',
       'names': f'a label: 1 to {LABEL} characters that all print, with no space at either end',
       'about': f'a line: 1 to {LINE} characters that all print, with no space at either end',
       'poses': f'[x, z, turn]: two numbers in millimetres, neither past {DESK_REACH:g} either way, and a turn in degrees, '
                f'not past {TURN:g} either way',
       'distances': f'a length in millimetres: a number from 0 to {DESK_REACH:g}'}

# A build as it was read: `build` is {part: {name: value}} for each of PARTS but `drawn`, every value
# checked (a place (x, y, z) and a pose (x, z, turn) as three floats, a distance as a float, a label, a
# line and a name of the project's own as a str), and `drawn` a tuple of names of DRAWINGS, in that
# order; `problems` what is wrong with the PC's file,
# in words, and `build` is then the sample; `path` the PC's file; `own` whether `build` is what
# that file says (False: no file, or a wrong one, and the sample stands).
Read = namedtuple('Read', 'build problems path own')

_FOLDER = None              # the folder use() named, or None: this PC's own
_HELD = None                # what read() gave when this program first asked for the build
_SAMPLE = None              # the sample build, once it has been read


def state_dir():
    """This PC's own folder. The rule is state.state_dir()'s and pair.state_dir()'s, written out
    here once more so that this file loads nothing of the app (tests/test_build.py holds the
    three alike): on Linux $XDG_STATE_HOME/rgb, or ~/.local/state/rgb where that is not set; on
    Windows %LOCALAPPDATA%\\rgb-hardware."""
    if os.name == 'nt':
        return Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'rgb-hardware'
    return Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local' / 'state') / 'rgb'


def use(folder):
    """Read this program's build from `folder` (None: this PC's own). It is for a program that
    is started on another folder, and is said before anything that reads the build is loaded.
    Said after the build was read it changes nothing of what the program holds (held): the
    tables made of that build stand, and held() goes on saying which file they are from."""
    global _FOLDER
    _FOLDER = Path(folder) if folder is not None else None


def build_file(folder=None):
    return Path(folder or _FOLDER or state_dir()) / FILE


def _said(value):
    """A value out of a file, for a line about it: as JSON writes it (so in plain ASCII, with
    nothing a terminal or a log would act on), and its beginning only."""
    try:
        return json.dumps(value)[:40]
    except (ValueError, RecursionError):        # nested too deep to write out
        return 'something else'


def _spot(said, reach):
    """(x, y, z) in millimetres as three floats, from a list of three numbers of which none is
    past `reach` either way. None for anything else: a truth value or a word for a number, one
    that is not finite, an integer too large to be a float."""
    if type(said) is list and len(said) == 3 and all(type(n) in (int, float) and -reach <= n <= reach for n in said):
        return tuple(float(n) for n in said)
    return None


def _pose(said):
    """(x, z, turn) as three floats, from a list of three numbers: x and z in millimetres, neither
    past DESK_REACH either way, and a turn in degrees, not past TURN either way. None for
    anything else, as _spot has it."""
    if type(said) is list and len(said) == 3 and all(type(n) in (int, float) for n in said) \
            and all(-DESK_REACH <= n <= DESK_REACH for n in said[:2]) and -TURN <= said[2] <= TURN:
        return tuple(float(n) for n in said)
    return None


def _length(said):
    """A length in millimetres as a float, from a number from 0 to DESK_REACH. None for anything
    else: a truth value or a word for a number, one that is not finite or is under 0."""
    if type(said) in (int, float) and 0 <= said <= DESK_REACH:
        return float(said)
    return None


def _label(said, most=LABEL):
    """`said` itself where it is a label: a str of 1 to `most` characters with no space at either
    end, every one of which prints (none of Unicode's control, format, surrogate, private-use
    or unassigned characters, and no line or paragraph separator). None for anything else."""
    if type(said) is not str or not 0 < len(said) <= most or said != said.strip():
        return None
    if any(unicodedata.category(c)[0] == 'C' or unicodedata.category(c) in ('Zl', 'Zp') for c in said):
        return None
    return said


def _shelf(part, name):
    """The names a build may say for `name` of `part`, where what it says there is one of the
    project's own names: a card's model, what stands in a place of the other PC. () for a name
    that has none."""
    if part == 'tower-posts':
        return ('front', 'rear')
    return CARD_MODELS if part == 'cards' else SECOND_PC.get(name, ()) if part == 'second-pc' else ()


def _checked(part, name, said):
    """What a file says for `name` of `part`, checked for its kind and its range: the value a
    build holds for it, or None where it is not one."""
    if part in REACH:
        return _spot(said, REACH[part])
    if part == 'poses':
        return _pose(said)
    if part == 'distances':
        return _length(said)
    if part in ('names', 'about'):
        return _label(said, LABEL if part == 'names' else LINE)
    return said if type(said) is str and said in _shelf(part, name) else None


def _how(part, name):
    """How a value for `name` of `part` is said, in words for whoever wrote one that is not."""
    return HOW[part] if part in HOW else f'one of {", ".join(_shelf(part, name)) or "no name: nothing is known by it here"}'


def _drawings(said, wrong):
    """What a file's `drawn` makes: a tuple of the drawings it names, in DRAWINGS' order. None
    where it is not a list of names, each one of DRAWINGS and none twice: what is wrong is put
    in `wrong`, in words."""
    if type(said) is not list:
        wrong.append(f'drawn: a list of names, as python3 -m orchestratorgb.pc.found prints it. The file says {_said(said)}')
        return None
    whole = True
    for at, name in enumerate(said):
        if type(name) is not str or name not in DRAWINGS:
            wrong.append(f'drawn: {_said(name)} is none of {", ".join(DRAWINGS)}')
            whole = False
        elif name in said[:at]:
            wrong.append(f'drawn: {_said(name)} is said twice')
            whole = False
    return tuple(name for name in DRAWINGS if name in said) if whole else None


def check(value, base):
    """What a build file's value makes: (the build, [what is wrong with it, in words]).

    The build is {part: {name: value}} for each of PARTS but `drawn`: what `value` says where
    it says it, checked, and `base` (the sample) where it says nothing, in the sample's order.
    `value` may use only the parts this file knows and, in each, only the names `base` has.
    `drawn` is a list of names (_drawings), and `base`'s where `value` says none. A value that
    is wrong anywhere makes no build (None): its caller takes the whole sample, never a mix.

    `base` None is for the sample itself, which may use any name and must say every part."""
    if type(value) is not dict:
        return None, ['the file holds one object: { ... }']
    wrong = [f'{_said(part)}: no such part (the parts: {", ".join(PARTS)})' for part in value if part not in PARTS]
    build = {}
    for part in PARTS:
        if part == 'drawn':                 # a list of names, not an object of them
            if part in value:
                build[part] = _drawings(value[part], wrong)
            elif base is None:
                wrong.append('drawn: the sample says every part, and says nothing of this one')
            else:
                build[part] = base[part]
            continue
        stands = {} if base is None else base[part]
        said = value.get(part, {})
        if type(said) is not dict:
            wrong.append(f'{part}: an object of names, as python3 -m orchestratorgb.pc.build sample has it')
            continue
        made = dict(stands)
        for name, one in said.items():
            got = _checked(part, name, one)
            if base is not None and name not in stands:
                wrong.append(f'{part}: {_said(name)} is none of {", ".join(stands)}')
            elif got is None:
                wrong.append(f'{part}: {_said(name)} is {_how(part, name)}. The file says {_said(one)}')
            else:
                made[name] = got
        if not made:
            wrong.append(f'{part}: it names nothing')
        build[part] = made
    if len(wrong) > MOST:
        wrong = wrong[:MOST] + [f'and {len(wrong) - MOST} more']
    return (None, wrong) if wrong else (build, [])


def _text(path):
    """What the file at `path` holds: (its text, None); (None, why it cannot be read); or
    (None, None) where there is no file. Only a plain file of at most LIMIT bytes is read. A
    pipe, a device or a folder in the file's place is not opened; were one put there between
    the look and the opening, it is opened without waiting for it and not read."""
    flags = os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_BINARY', 0)
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            return None, 'it is not a plain file'
        fd = os.open(path, flags)
    except FileNotFoundError:
        return None, None
    except OSError as error:
        return None, f'the file cannot be opened ({error.strerror or type(error).__name__})'
    try:
        plain, raw = stat.S_ISREG(os.fstat(fd).st_mode), b''
        while plain and len(raw) <= LIMIT:
            more = os.read(fd, LIMIT + 1 - len(raw))
            if not more:
                break
            raw += more
    except OSError as error:
        return None, f'the file cannot be read ({error.strerror or type(error).__name__})'
    finally:
        os.close(fd)
    if not plain:
        return None, 'it is not a plain file'
    if len(raw) > LIMIT:
        return None, f'the file is larger than {LIMIT} bytes'
    try:
        return raw.decode('utf-8-sig'), None        # with or without the mark Windows' tools put first
    except UnicodeDecodeError:
        return None, 'the file is not text in UTF-8'


def _no_such_number(word):
    raise ValueError(f'{word} is no number a build holds')


def _once(pairs):
    """An object of a file as a dict, refusing a name said twice in it (a plain reading keeps the
    last one, and which was meant nobody can say)."""
    held = {}
    for name, value in pairs:
        if name in held:
            raise ValueError(f'{_said(name)} is said twice in one object')
        held[name] = value
    return held


def _value(text):
    """The value a file's text holds, as JSON; ValueError where it is not."""
    try:
        return json.loads(text, parse_constant=_no_such_number, object_pairs_hook=_once)
    except RecursionError:
        raise ValueError('lists or objects nested too deep to read') from None


def sample():
    """The sample build, a copy of its own each time: the project's own file, read once and
    checked as a PC's is. A sample that is missing or wrong is a fault of the checkout, and
    raises RuntimeError saying so: there is then no value to give in its place."""
    global _SAMPLE
    if _SAMPLE is None:
        text, why = _text(SAMPLE)
        try:
            if text is None:
                raise ValueError(why or 'the file is not there')
            build, wrong = check(_value(text), None)
            if build is None:
                raise ValueError('; '.join(wrong))
        except ValueError as error:
            raise RuntimeError(f'orchestratorgb/{SAMPLE.name}, the sample build that comes with the project, cannot be used: {error}') from None
        _SAMPLE = build
    return {part: dict(names) if type(names) is dict else names for part, names in _SAMPLE.items()}


def read(folder=None):
    """The build of the PC whose own folder is `folder` (None: the one use() named, or this
    PC's own), as its file says it now: a Read. No file: the sample, and nothing wrong. A file
    that is wrong: the sample, whole, and why."""
    path = build_file(folder)
    text, why = _text(path)
    if text is None:
        return Read(sample(), (why,) if why else (), path, False)
    try:
        build, wrong = check(_value(text), sample())
    except ValueError as error:
        build, wrong = None, [f'the file cannot be read as JSON: {error}']
    if build is None:
        return Read(sample(), tuple(wrong), path, False)
    return Read(build, (), path, True)


def held():
    """This program's build, as read() gave it when it was first asked for: a Read."""
    global _HELD
    if _HELD is None:
        _HELD = read()
    return _HELD


def get():
    """This program's build: {part: {name: value}} for each of PARTS, and `drawn` a tuple of
    names. It is the one every reader in the program is handed: take from it, and change
    nothing in it."""
    return held().build


def problems():
    """What is wrong with this PC's file, in words: empty where it has none or a right one."""
    return list(held().problems)


def _lines(build):
    """What a build says, in plain words, a line for each value."""
    yield "fans, each one's middle in the case's millimetres (x toward the case's front, y up, z toward the glass):"
    for name, at in build['fans'].items():
        yield f'  fan {name}: ' + ', '.join(f'{n:g}' for n in at)
    yield 'places on the desk, in the same millimetres:'
    for name, at in build['places'].items():
        yield f'  {name}: ' + ', '.join(f'{n:g}' for n in at)
    yield "names, as the app and the 3D page show them:"
    for name, label in build['names'].items():
        yield f'  {name}: {label}'
    yield "what the 3D page's card says of a thing:"
    for name, line in build['about'].items():
        yield f'  {name}: {line}'
    yield "poses on the desk, each thing's middle in the same millimetres (x, z) and its turn in degrees:"
    for name, (x, z, turn) in build['poses'].items():
        yield f'  {name}: at {x:g}, {z:g}, turned {turn:g}'
    yield 'the light strips in the tower bases, toward the front or rear:'
    for name, facing in build['tower-posts'].items():
        yield f'  {name}: {facing}'
    yield 'distances the 3D page works places out from, in millimetres:'
    for name, length in build['distances'].items():
        yield f'  {name}: {length:g}'
    yield 'graphics cards, by the slot the 3D page draws each in:'
    for name, model in build['cards'].items():
        yield f'  {name}: {model}'
    yield 'the other PC on the desk, what stands in it where it is drawn in the 7000D:'
    for name, what in build['second-pc'].items():
        yield f'  {name}: {what}'
    yield ("what the 3D page draws that the app lights nothing of, each where what it stands in is drawn "
           "(drawings.py):")
    for name in build['drawn']:
        yield f'  {name}'
    if not build['drawn']:
        yield "  none: the page draws what the config's parts bring, and nothing more"


def main(argv=None, say=print):
    argv = sys.argv[1:] if argv is None else argv
    if say is print and hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='backslashreplace')       # a label this terminal cannot show is written in escapes
    if argv == ['sample']:
        sample()                                    # read and checked, or it says why not
        say(SAMPLE.read_text(encoding='utf-8').rstrip('\n'))
        return 0
    if argv not in ([], ['check']):
        say(__doc__.strip())
        return 2
    found = read()
    if found.problems:
        say(f'{found.path}: wrong, so nothing of it is used and the whole sample build stands. What is wrong:')
        for problem in found.problems:
            say(f'  {problem}')
        say('The sample build:')
    elif found.own:
        say(f"{found.path}: whole. This PC's build, which is the sample's wherever the file says nothing:")
    else:
        say(f'{found.path}: no file, which is fine: the sample build stands (python3 -m orchestratorgb.pc.build sample '
            "prints it, to start this PC's own file from):")
    for line in _lines(found.build):
        say(line)
    return 1 if found.problems else 0


if __name__ == '__main__':
    raise SystemExit(main())
