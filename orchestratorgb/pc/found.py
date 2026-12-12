"""Which parts of the project's shelf (parts.py) are on this PC, as far as it can be known
for sure without touching one.

    python3 -m orchestratorgb.pc.found

AGENTS.md, "Anyone's PC": the app reads what it can know for sure and the person says the
rest. This only looks. No byte goes to any device and none is opened: USB
ids, the board's name and the graphics cards' own files are read from /sys, the helper's
door is looked at, and the app's own record of what its hub holds is read (found.json in
this PC's folder, which the keeper writes each time it takes what it lights:
keeper.Keeper.say_found). No program is asked anything. It changes nothing and writes
nothing. It ends with the `parts` line for this PC's config.json (config.py), as JSON, and
then the names that line leaves to the person. Each part is named by its product (parts.py).

What counts as found:

    galleon-100-sd, galleon-100-sd-deck, st100-rgb
                                    the device's USB ids
    nightsword-rgb, mm700-rgb,      their USB ids; each one's line also says what stands in the
    lt100-starter-kit
                                    app's way to it, where something does: another program that
                                    holds it or will (the hub service: linkhub.LinuxDoor.held,
                                    as for `icue-link-hub` below), or a lighting interface this
                                    user may not open yet, with what lets them
    twelve-fans                     an iCUE LINK hub is plugged in (its USB ids, as for
                                    `icue-link-hub` below), and the app's record lists one hub (the rows
                                    on no hub in that file, a graphics card's and the board
                                    plug's fans', are left out: on_no_hub) whose list is
                                    linkmap.py's twelve fans, channel by channel and kind by
                                    kind, with nothing else on it but a power supply. The line
                                    says it is as the app wrote it down when it last took the
                                    hub, and when that was. With a hub plugged in and no record,
                                    or one that cannot be read, it is not found, and the line
                                    says how a record comes to be: what is on a hub is written
                                    down when the app first takes it, which `icue-link-hub`
                                    brings about. A record that differs is not found, with the
                                    first differences in words
    icue-link-psu                   that list has a power supply (told as the hub file tells
                                    one, linkhub.describe). Found only with twelve-fans: the app
                                    asks a power supply only on that hub
    x570-aorus-xtreme               the board's light chip, by its USB ids, on a board whose
                                    own light sections are known (BOARDS)
    it8297-strip                    never. The chip is looked for, but a strip on its header has
                                    no id of its own and nothing can see one: with the chip here
                                    it is the person's word, without it there is none
    it8297-fans                     never, for the same reason: fans chained on the chip's second
                                    plug have no id of their own. With the chip here it is the
                                    person's word, with the config's `chain` that says which fans
                                    are on that plug; without it there is none. Where the app's
                                    record says it could not light them when it last wrote it
                                    (the chip could not be reached), the line says why. The
                                    chip's three lines also say where this user may not open
                                    the chip's node yet (chip_node), with what lets them
    card-fans                       the door of the helper deploy/install-cardfans.sh installs
    trident-z-rgb-ddr4              never. The sticks are written over the board's memory bus at
                                    fixed addresses (ram.py), and nothing read here says what
                                    answers there: only the config's `ram` switches them on
    icue-link-hub                   never, and offered where it can be had: an iCUE LINK hub is
                                    plugged in (as the hub file finds them, linkhub.py, opening
                                    none) and no other program holds one. Then the line says
                                    what a yes means: the app takes every such hub itself and
                                    sets its fans and its pump from then on. That is the
                                    person's to say, so it is never in the `parts` line. Where
                                    another program holds a hub, or will when it starts (the hub
                                    service: linkhub.LinuxDoor.held, read from what the PC says
                                    in /sys and /proc of what runs on it), the line says who and
                                    `icue-link-hub` is not offered. This project's own app
                                    holding it is no other program: the line then says to leave
                                    `icue-link-hub` in. A node this user may not open yet is
                                    said, with the rule file that lets them. On Windows nothing
                                    says who holds a hub without listening to it, and the line
                                    says that too. Where twelve-fans is found the line says to
                                    leave `icue-link-hub` out: a PC has one or the other, never
                                    both

Where there is no /sys to read (Windows) every part that goes by it says so, and the
command still ends well: it never fails for what it cannot see.

After the parts it names what else is plugged in that the project knows by name and has
not added (known.py, the list of every such device): a line for each, with its name, its
kind and its USB ids, saying that it is not added yet and that docs/ADDING.md says how one
is. That too is read from the USB ids in /sys alone. A device the app has added has its
part's line above and no second one; a device on no list is not mentioned.

It then looks, the same way, for the things the 3D page only draws (drawings.py: a part
above brings its own drawing, these are the things the app lights nothing of), and prints
the `drawn` line for this PC's build.json (build.py) after the `parts` line. For these it
also reads the
graphics cards' ids and which sockets hold a monitor from /sys, the processor's name from
/proc and the memory table as udev keeps it. What counts as found among them:

    board                           the board names itself the one that is drawn
    memory                          the PC's memory table lists sticks
    processor                       the kernel's name for the processor has the drawn one's
    card-top, -middle, -bottom      a graphics card with the four PCI ids of the card this PC's
                                    build names for that slot (build.py, `cards`; the sample
                                    build has two cards alike over a third): the first such
                                    card for the highest slot that card is drawn in, a second
                                    for the next. Which slot a card is in cannot be read: the
                                    drawing's slot is said, for the person to take it out
    power-supply                    the app's record of the one hub lists a power supply by
                                    the drawn one's name
    light-towers                    the LT100 controller's USB ids, for the two starter kit towers
    antenna                         its USB ids and the name it gives itself there (another
                                    device of its maker has the same ids)
    monitor                         never. A monitor on a socket and the size of its picture
                                    can be read, which monitor it is cannot: the person's word
    palm-rest                       never: it has no cable

A drawing that stands in another (drawings.py, `needs`) is in the `drawn` line only where
that other is found too: without it its line says `not drawn` and why.
"""
import json
import os
from pathlib import Path
import re
import stat
import sys

from . import build, config
from ..devices import cardfans, cardlights, galleon, known, lt100, mm700, nightsword, parts, plug_fans, st100
from ..devices.deck import deck
from ..map import kinds
from ..map.linkmap import FANS, STRAND_ORDER
from .sysfs import read_text
from .usb_ports import USB_ROOT, read_usb
from ..page import drawings
from .cpu_sensor import CPUINFO
from .display_link import DRM_ROOT, connected_displays
from ..map.lighting_layout import DMI_TABLE, ram_modules
from .pci_cards import PCI_ROOT, read_gpus

FOUND, NOT_FOUND, YOUR_WORD = 'found', 'not found', 'your word'
CHIP = ('048d', '8297')                 # the board's light chip (it8297.IT8297.find_node looks for the same ids)
LINK_HUB = ('1b1c', '0c3f')             # an iCUE LINK hub (linkhub.py finds one by the same ids)
BOARD_NAME = Path('/sys/class/dmi/id/board_name')
# The boards whose own light sections are known: which of the chip's slots each is (it8297.py).
BOARDS = ('X570 AORUS XTREME',)
FLOORS = '/sys/bus/pci/devices'         # where a graphics card that offers a fan floor shows it (deploy/install-cardfans.sh)
USB = {'galleon-100-sd': (galleon.VID, galleon.PID), 'galleon-100-sd-deck': (deck.VID, deck.PID), 'st100-rgb': (st100.VID, st100.PID),
       'nightsword-rgb': (nightsword.VID, nightsword.PID), 'mm700-rgb': (mm700.VID, mm700.PID),
       'lt100-starter-kit': (lt100.VID, lt100.PID)}
RECORD = 'found.json'                   # what the keeper writes each time it takes what it lights (keeper.Keeper.say_found)
HIDRAW_ROOT, DEV_ROOT = Path('/sys/class/hidraw'), Path('/dev')     # where the chip's node is looked for, as it8297.IT8297.find_node looks
# What stands in the app's way to the chip where this user may not open its node: the one admin line of SETUP.md's step 4.
CHIP_RULE = ('. First, though: this user may not open the chip\'s node yet, and until they may the app lights nothing of it. The one '
             'admin line `sudo bash deploy/install-hardware.sh "$USER"` lets them (SETUP.md, step 4)')
# How a record comes to be, said where a hub is plugged in and there is none to read.
HOW_WRITTEN = ('What is on a hub is written down when the app first takes it, which "icue-link-hub" in the list brings about: that is '
               "the person's word, asked at SETUP.md, step 4")
_SERIAL_ENDS = re.compile(r'\w{4}\.\.\.\w{4}')       # the two ends of a serial, as the hub file says one


def _ids(vendor, product):
    """(vendor, product) as /sys writes them: four small hex digits each."""
    return tuple(part if isinstance(part, str) else f'{part:04x}' for part in (vendor, product))


def _plain(words, most=60):
    """What a file or another program said, fit for a line of ours: one line, no control
    characters, and no ends of a serial."""
    return _SERIAL_ENDS.sub('a serial', ''.join(c if c.isprintable() else '?' for c in str(words)))[:most]


def usb_devices(root=USB_ROOT):
    """{(vendor, product): how many are plugged in}, or None where the PC's USB devices
    cannot be listed (no /sys)."""
    if not os.path.isdir(root):
        return None
    counted = {}
    for device in read_usb(root)['devices']:
        ids = (device['vendor'], device['product'])
        counted[ids] = counted.get(ids, 0) + 1
    return counted


def known_here(usb):
    """A line for each device plugged in that the project knows by name and has not added
    (known.py), in that list's order: its name, its kind and its USB ids, that it is not
    added yet, where adding one is written, and what the list notes of it. `usb`: what
    usb_devices gave. Nothing where the USB devices cannot be listed, for a device the app
    has added, and for one on no list."""
    lines = []
    for row in known.ROWS:
        count = (usb or {}).get(row.ids, 0) if row.usb and not row.added else 0
        if not count:
            continue
        named = f'{row.name} (a {row.kind}, USB {row.usb})'
        here = f'{named} is plugged in' if count == 1 else f'{count} of {named} are plugged in'
        lines.append(f'{here}. The app knows it by name and has not added it yet: docs/ADDING.md says how it is added.'
                     + (f' Of this one: {row.note}.' if row.note else ''))
    return lines


def record_file(folder=None):
    """Where the app's record of what its hubs hold is: found.json in this PC's folder, the
    one config.py gives the app (`folder`: another, a test's own)."""
    return config.config_file(folder).parent / RECORD


def on_no_hub(entries):
    """Whether a row of the app's record is on no hub: the graphics card's, or the fans on a
    plug of the board's light chip (each written down with the rest: keeper.Keeper.say_found)."""
    return any(entry.get('name') == cardlights.MAP_ROW[0] or str(entry.get('name', '')).startswith(f'{plug_fans.PLUG}-')
               for entry in entries)


def hub_record(path):
    """The app's record of what its hubs hold, as the keeper wrote it when it last took
    them: (when, hubs, why not). hubs: each hub's own list, [its entries, in the file's
    order], the rows on no hub left out (on_no_hub); None where there is no
    record or it cannot be read, and `why not` then says which, in words. when: the
    record's own time, as it is written there. The file is read and nothing else is done:
    nothing is written, and the hub's short name in it is never handed on (no line of this
    command carries a serial or a part of one)."""
    try:
        with open(path, encoding='utf-8') as file:
            text = file.read()
    except FileNotFoundError:
        return None, None, 'the app has not written down what is on it yet'
    except (OSError, ValueError) as error:
        return None, None, f"the app's record of what is on it cannot be read ({type(error).__name__})"
    try:
        said = json.loads(text)
        when, hubs = said.get('found at'), []
        for row in said['hubs']:
            entries = [entry for entry in row['devices'] if isinstance(entry, dict)]
            if not on_no_hub(entries):
                hubs.append(entries)
    except (ValueError, KeyError, TypeError, AttributeError):
        return None, None, "the app's record of what is on it cannot be read (it is not as the app writes it)"
    return (_plain(when, 19) if isinstance(when, str) and when else 'at a time the record does not say'), hubs, None


def _supply(entry):
    """Whether an entry of the record is a power supply, as the hub file tells one: by the
    hub's own number for the device, and its model."""
    from ..devices import linkhub
    number = entry.get("the hub's number for it")
    return isinstance(number, int) and not isinstance(number, bool) and linkhub.describe(number, entry.get('model'))[2] == 'supply'


def _channel(channel):
    """A channel as a line of ours says it: its number. Where a record has anything else in
    that place it is not said at all: a device's name there would carry the start of its
    hub's serial."""
    text = str(channel)
    return f'channel {text}' if text.isdigit() and len(text) <= 3 else 'a channel the record gives no number for'


def fans_differ(entries):
    """Where a hub's own list is not linkmap.py's twelve fans, in words: every channel of the
    layout with its kind of fan, and nothing else on the hub but a power supply. Nothing
    when the two are alike. `entries`: one hub's list from the record (hub_record)."""
    differ, there = [], {}
    for entry in entries:
        there.setdefault(str(entry.get('channel')), entry)
    for channel in STRAND_ORDER:
        kind = FANS[channel][1]
        entry = there.get(str(channel))
        if entry is None or entry.get('kind') != kind:
            has = entry.get('the hub says') if entry is not None else None
            differ.append(f'channel {channel} has {_plain(has) if has else "nothing" if entry is None else "something else"} '
                          f'where the layout has {kinds.KINDS[kind].name}')
    layout = {str(channel) for channel in STRAND_ORDER}
    for channel in sorted(set(there) - layout, key=lambda name: (len(name), name)):
        entry = there[channel]
        if not _supply(entry):
            has = entry.get('the hub says')
            differ.append(f'{_channel(channel)} has {_plain(has) if has else "something"}, which the layout has not')
    return differ


def the_hub(link, record):
    """The one hub of this PC as the app wrote it down: (when, its entries, why not).
    `link`: link_hubs, or what stands in for it; `record`: what gives hub_record's three.
    The entries are None, and `why not` says why in a line, where no iCUE LINK hub is
    plugged in, where there is no record to read, and where the record has no hub or more
    than one."""
    ids = f'USB {":".join(LINK_HUB)}'
    try:
        plugged = len(list(link()))
    except Exception as error:              # a system with no way to a hub, or one that would not say
        return None, None, f'the hubs plugged in could not be looked for ({_plain(error, 120)})'
    if not plugged:
        return None, None, f'no iCUE LINK hub is plugged in (nothing is {ids})'
    here = f'{plugged} iCUE LINK hubs are plugged in ({ids})' if plugged > 1 else f'an iCUE LINK hub is plugged in ({ids})'
    try:
        when, hubs, trouble = record()
    except Exception as error:
        when, hubs, trouble = None, None, f"the app's record of what is on it cannot be read ({type(error).__name__})"
    if hubs is None:
        return None, None, f'{here}, and {trouble}. {HOW_WRITTEN}'
    if len(hubs) != 1:
        return None, None, (f'{here}, and the app wrote down {len(hubs) or "no"} hub{"" if len(hubs) == 1 else "s"} when it last '
                            f"took them ({when}): the twelve fans' layout is one hub's")
    return when, hubs[0], None


# -- `icue-link-hub`: a PC's own iCUE LINK hubs, for the app to take itself -------------------
# (the hub file, linkhub.py, finds the hubs and says who holds one; it is loaded where it is asked)

# What a yes to `icue-link-hub` means, said before the person gives it ({it}, {its}: one hub or several).
THE_YES = ('With "icue-link-hub" in the list the app takes {it} itself: it lights what is on {it} by this '
           "PC's map, and from then on it sets {its} fans and pump itself (orchestratorgb/engine/keeper.py), in place of whatever sets them "
           "now: the fans by the coolant of a liquid cooler on a hub; where no hub has such a cooler, at this PC's own fan "
           "number, which is 50 % until another is set (fan_percent in the app's API, docs/API.md); and a pump at 70 %. "
           'Whether that is wanted is the person\'s word, asked at SETUP.md, step 4: "icue-link-hub" goes into the list there, and '
           'never from this line alone')
# Two things link_hubs says of a hub in words of its own, among who holds it: that the holder is this project's own
# app, which is no other program; and that this user may not open the hub's node, which only a rule file changes.
THIS_APP = "this project's app has it open"
MAY_NOT_OPEN = 'this user may not open its node'
_HOLDER = re.compile(r'another program has it open for writing \(.*, process (\d+)\)')    # as linkhub.LinuxDoor.held says one


def _this_app(why):
    """Whether a holder linkhub.LinuxDoor.held names is this project's own app, by what the PC
    says that program was started as: `-m orchestratorgb` among its words, as its service starts
    it (deploy/rgb-app.service), or `-m orchestratorgb.engine.app`."""
    from ..devices import linkhub
    holder = _HOLDER.fullmatch(why)
    if not holder:
        return False
    words = (linkhub.LinuxDoor._text(linkhub.LinuxDoor.PROC, holder[1], 'cmdline') or '').split('\0')
    return any(pair in (('-m', 'orchestratorgb'), ('-m', 'orchestratorgb.engine.app')) for pair in zip(words, words[1:]))


def chip_node(system=None, root=HIDRAW_ROOT, dev=DEV_ROOT):
    """Whether this user may open the board's light chip's node, found as it8297.IT8297.find_node
    finds it (the hidraw whose device says the chip's ids), opening nothing: True or False;
    None where no such node is found, or on a system the chip's file does not open it on."""
    system = sys.platform if system is None else system
    if not system.startswith('linux'):
        return None
    ids = f'{CHIP[0]}:0000{CHIP[1]}'.upper()
    try:
        nodes = sorted(Path(root).iterdir())
    except OSError:
        return None
    for node in nodes:
        try:
            if ids in read_text(node / 'device' / 'uevent').upper():
                path = Path(dev) / node.name
                return os.access(path, os.R_OK | os.W_OK) if path.exists() else None
        except (OSError, ValueError):
            continue
    return None


def plug_trouble(path):
    """Why the app could not light the fans on the board's plug when it last wrote its record
    (the plug's row in found.json: `not lit`, keeper.Keeper.say_found), in words; None where
    it could, or the record does not say. The file is read and nothing else is done."""
    try:
        said = json.loads(Path(path).read_text(encoding='utf-8'))
        for row in said['hubs']:
            if row.get('hub') == plug_fans.PLUG and isinstance(row.get('not lit'), str):
                return _plain(row['not lit'], 120)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return None


def link_hubs(system=None):
    """Every iCUE LINK hub plugged into this PC, as the hub file finds them and opening none:
    for each one, who else holds it or will, each in words, and nobody as an empty list
    (linkhub.LinuxDoor.held: read from what the PC says of itself; THIS_APP where the holder
    is this project's own app, and MAY_NOT_OPEN added where this user may not open the
    node); None for a hub of which none of that can be told without listening to it
    (Windows). No hub is named: nothing here carries a serial."""
    from ..devices import linkhub
    system = sys.platform if system is None else system
    if system == 'win32':
        return [None for _ in linkhub.WindowsDoor.find()]
    if system.startswith('linux'):
        hubs = []
        for node in linkhub.LinuxDoor.find().values():
            said = [THIS_APP if _this_app(why) else why for why in linkhub.LinuxDoor.held(node)]
            hubs.append(said + [MAY_NOT_OPEN] * (not os.access(node, os.R_OK | os.W_OK)))
        return hubs
    raise NotImplementedError('the way to a hub is written for Windows and for Linux')


def pad_node(system=None):
    """The MM700's lighting interface as its own file finds it (mm700.look), opening nothing:
    who else holds it or will, each in words, as link_hubs says it of a hub, and nobody as
    an empty list; None where its node is not found, or on a system the file does not find
    it on."""
    system = sys.platform if system is None else system
    if not system.startswith('linux'):
        return None
    seen = mm700.look()
    if seen is None:
        return None
    return [THIS_APP if _this_app(why) else why for why in seen['held']] + [MAY_NOT_OPEN] * (not seen['may_open'])


def towers_node(system=None):
    """The same of the LT100 controller's lighting interface, as its own file finds it
    (lt100.look), opening nothing."""
    system = sys.platform if system is None else system
    if not system.startswith('linux'):
        return None
    seen = lt100.look()
    if seen is None:
        return None
    return [THIS_APP if _this_app(why) else why for why in seen['held']] + [MAY_NOT_OPEN] * (not seen['may_open'])


def mouse_node(system=None):
    """The same of the NIGHTSWORD's lighting interface, as its own file finds it
    (nightsword.look), opening nothing."""
    system = sys.platform if system is None else system
    if not system.startswith('linux'):
        return None
    seen = nightsword.look()
    if seen is None:
        return None
    return [THIS_APP if _this_app(why) else why for why in seen['held']] + [MAY_NOT_OPEN] * (not seen['may_open'])


def own_light(ids, node):
    """The rest of the line for a mouse, a mousepad or the light towers' controller that is
    plugged in. `node`: mouse_node, pad_node or towers_node, or what stands in for it."""
    try:
        said = node()
    except Exception as error:              # a look that would not say: the device is here all the same
        return f'{ids}. The app lights it itself; who else holds it could not be looked for ({_plain(error, 120)})'
    if said is None:
        return f'{ids}. The app lights it itself, over its lighting interface, whose node is not found here: it stays as it is'
    holders = [why for why in said if why not in (THIS_APP, MAY_NOT_OPEN)]
    if holders:
        more = f'; and {len(holders) - 1} more' if len(holders) > 1 else ''
        return (f'{ids}. The app lights it itself, and another program holds it or will: {_plain(holders[0], 160)}{more}. '
                'The app leaves it alone while that stands')
    if THIS_APP in said:
        return f"{ids}, and this project's app lights it now"
    if MAY_NOT_OPEN in said:
        return (f'{ids}. The app lights it itself, but this user may not open its lighting interface yet: {mm700.RULE} '
                'puts the rule in place that lets them')
    return f'{ids}. The app lights it itself'


def own_hubs(link, twelve=False):
    """The line for `icue-link-hub`: (verdict, why). `link`: link_hubs, or what stands in for
    it. `twelve`: `twelve-fans` is found on this PC, so its hub is lit that way and
    `icue-link-hub` is left out, whoever holds the hub now."""
    ids = f'USB {":".join(LINK_HUB)}'
    try:
        hubs = list(link())
    except Exception as error:              # a system with no way to a hub, or one that would not say: nothing is offered
        return NOT_FOUND, f'the hubs plugged in could not be looked for ({_plain(error, 120)})'
    if not hubs:
        return NOT_FOUND, f'no iCUE LINK hub is plugged in (nothing is {ids})'
    many = len(hubs) > 1
    it, its = ('them', 'their') if many else ('it', 'its')
    here = f'{len(hubs)} iCUE LINK hub{"s are" if many else " is"} plugged in ({ids})'
    said = []
    for held in hubs:
        said += [why for why in held or () if why not in said]
    holders = [why for why in said if why not in (THIS_APP, MAY_NOT_OPEN)]
    if twelve:                              # the twelve fans' hub: one hub is lit one way
        return NOT_FOUND, (f'{here}, and it is the hub of the twelve fans, which "twelve-fans" lights. Leave "icue-link-hub" out of the '
                           'list: a PC has one or the other, never both')
    if holders:
        more = f'; and {len(holders) - 1} more' if len(holders) > 1 else ''
        return NOT_FOUND, (f"{here}, and another program holds {it} or will: {_plain(holders[0], 160)}{more}. One hub cannot be "
                           f'driven two ways, so "icue-link-hub" is not for this PC while that stands')
    if THIS_APP in said:                    # a look taken while the app runs: the app's own hold is no other program's
        return YOUR_WORD, (f'{here}, and this project\'s app holds {it} now, so "icue-link-hub" is in the config it runs on. Leave it in '
                           f'the list')
    if any(held is None for held in hubs):
        return YOUR_WORD, (f'{here}. Whether another program drives {it} (iCUE does, while it runs) cannot be told from here '
                           f'without listening to {it}, which this does not do: the app listens before it takes a hub, and '
                           f'leaves a hub alone while it answers another program. ' + THE_YES.format(it=it, its=its))
    rule = '' if MAY_NOT_OPEN not in said else (
        f'. First, though: this user may not open {"their nodes" if many else "its node"} yet, and until they may the app can '
        f'take no hub. The one admin line `sudo bash deploy/install-hardware.sh "$USER"` lets them (SETUP.md says when)')
    return YOUR_WORD, f'{here} that no other program holds. ' + THE_YES.format(it=it, its=its) + rule


def _door(path):
    try:
        return stat.S_ISSOCK(os.stat(path).st_mode)
    except OSError:
        return False


def _floors(root):
    """How many graphics cards here offer a fan floor, the one thing the cards' helper sets."""
    try:
        return sum(os.path.isfile(os.path.join(root, card, 'gpu_od', 'fan_ctrl', 'fan_minimum_pwm'))
                   for card in os.listdir(root))
    except OSError:
        return 0


def look(folder=None, usb_root=USB_ROOT, board_name=BOARD_NAME, door=cardfans.SOCKET, floors=FLOORS, link=link_hubs, pad=pad_node,
         mouse=mouse_node, record=None, chip_open=chip_node, towers=towers_node):
    """([(part, FOUND | NOT_FOUND | YOUR_WORD, why in a line)] for every part of the shelf, in
    its order, [what else is here, a line each: known_here]). `folder`: the folder the
    app's record is read from (None: this PC's own, record_file); `link`: link_hubs, or
    what stands in for it; `pad`: pad_node, `mouse`: mouse_node and `towers`: towers_node, or
    what stands in for each; `record`: what gives hub_record's three in place of a reading of `folder` (main
    reads the record once for both tables); `chip_open`: chip_node, or what stands in for it."""
    usb = usb_devices(usb_root)
    link = Once(link)                       # the hubs are looked for once, for `twelve-fans` and for `icue-link-hub`
    when, entries, trouble = the_hub(link, record or (lambda: hub_record(record_file(folder))))
    said, also = {}, known_here(usb)

    def plugged(part):
        ids = _ids(*USB[part])
        if usb is None:
            return False, f'no /sys on this system to read USB ids from (USB {":".join(ids)})'
        return bool(usb.get(ids)), f'USB {":".join(ids)}'

    for part in ('galleon-100-sd', 'galleon-100-sd-deck', 'st100-rgb'):
        there, ids = plugged(part)
        said[part] = (FOUND, ids) if there else (NOT_FOUND, ids if usb is None else f'nothing plugged in is {ids}')
    for part, node in (('nightsword-rgb', mouse), ('mm700-rgb', pad), ('lt100-starter-kit', towers)):
        there, ids = plugged(part)
        said[part] = (FOUND, own_light(ids, node)) if there else (NOT_FOUND, ids if usb is None else f'nothing plugged in is {ids}')

    if entries is None:
        said['twelve-fans'] = said['icue-link-psu'] = (NOT_FOUND, trouble)
    else:
        differ = fans_differ(entries)
        more = f'; and {len(differ) - 3} more' if len(differ) > 3 else ''
        if differ:
            said['twelve-fans'] = (NOT_FOUND, f"the hub's list, as the app wrote it down when it last took the hub ({when}), is not "
                                              "linkmap.py's twelve fans: " + '; '.join(differ[:3]) + more)
            said['icue-link-psu'] = (NOT_FOUND, "the app asks a power supply only on the twelve fans' hub, and this hub's list is "
                                               'not theirs')
        else:
            said['twelve-fans'] = (FOUND, "the hub's list is linkmap.py's twelve fans, channel by channel and kind by kind, as the "
                                          f'app wrote it down when it last took the hub ({when})')
            supplies = [entry.get('channel') for entry in entries if _supply(entry)]
            said['icue-link-psu'] = ((FOUND, f'that list has a power supply on {_channel(supplies[0])}, as the app wrote '
                                             f'it down when it last took the hub ({when})') if supplies
                                     else (NOT_FOUND, f'that list has no power supply, as the app wrote it down when it last took '
                                                      f'the hub ({when})'))

    chip = None if usb is None else bool(usb.get(CHIP))
    ids = f'USB {":".join(CHIP)}'
    try:
        board = read_text(board_name).strip()
    except (OSError, ValueError):
        board = None
    if not chip:
        why = f'no /sys on this system to read USB ids from ({ids})' if chip is None else f"the board's light chip is not here (nothing is {ids})"
        said['it8297-strip'] = said['x570-aorus-xtreme'] = said['it8297-fans'] = (NOT_FOUND, why)
    else:
        said['it8297-strip'] = (YOUR_WORD, f"the board's light chip is here ({ids}), but a strip on its first D_LED header has no id "
                                           'of its own and nothing can see one. Whether one is plugged in there is the person\'s word '
                                           '(SETUP.md, step 2): with their yes, "it8297-strip" goes into the list')
        trouble = plug_trouble(record_file(folder))
        said['it8297-fans'] = (YOUR_WORD, f"the board's light chip is here ({ids}), but fans chained on its second D_LED plug have no "
                                          'id of their own and nothing can see them. Whether fans are chained there, which ones and in '
                                          'what order, is the person\'s word (SETUP.md, step 2): with it the config\'s "chain" says '
                                          'them, nearest the plug first (orchestratorgb/pc/config.py says its form), and "it8297-fans" '
                                          'goes into the list. Not with "twelve-fans"'
                                          + (f'. The app could not light them when it last wrote down what it lights: {trouble}'
                                             if trouble else ''))
        said['x570-aorus-xtreme'] = ((FOUND, f"the light chip, on a board whose three sections are known ({board})") if board in BOARDS
                                     else (NOT_FOUND, f"the light chip is here, but which of its slots are this board's own lights is "
                                                      f"known only for {', '.join(BOARDS)}" + (f', and this is {_plain(board)}' if board else '')))
        if chip_open() is False:                    # the chip's node is there and this user may not open it yet
            for part in ('it8297-strip', 'it8297-fans', 'x570-aorus-xtreme'):
                if said[part][0] != NOT_FOUND:
                    said[part] = (said[part][0], said[part][1] + CHIP_RULE)

    cards = _floors(floors)
    said['card-fans'] = ((FOUND, f"the helper's door is there ({door})") if _door(door)
                         else (NOT_FOUND, f"no helper's door at {door}. `sudo bash deploy/install-cardfans.sh \"$USER\"` installs it "
                                          f'where a graphics card offers a fan floor ({cards} here)'))
    said['trident-z-rgb-ddr4'] = (YOUR_WORD, "never looked for. The sticks are written over the board's memory bus at fixed addresses, "
                                             'and nothing read here says what answers there. Whether lit sticks are there is asked at '
                                             'SETUP.md, step 2; their kind and their two places are worked out then, and '
                                             '"trident-z-rgb-ddr4" goes into the list with them, never from this line alone')

    said['icue-link-hub'] = own_hubs(link, said['twelve-fans'][0] == FOUND)
    return [(part, *said.get(part, (NOT_FOUND, 'nothing here looks for it'))) for part in parts.NAMES], also


# The things the page only draws (the top of this file has what counts as found) --------------
NOT_DRAWN = 'not drawn'                 # a drawing whose thing is here, or may be, and that has nowhere to stand on this PC's page
# What each drawing's thing is known by, where anything read here knows it (drawings.SHELF).
DRAWN_BOARD = 'X570 AORUS XTREME'       # as the board names itself
DRAWN_PROCESSOR = 'Ryzen 9 5900XT'      # in the kernel's name for the processor
R9700 = ('1002', '7551')                # the Radeon AI PRO R9700's own PCI ids, whoever made the card


def drawn_cards(cards):
    """{drawing: (its maker's two ids for the card's model, which of the PC's cards with all four
    ids it is, the slot it is drawn in)} for each card drawing, top to bottom. `cards` is a
    build's: which card is drawn in which slot (build.py; case-gpus.js stands it there, and no
    reading says where a card is)."""
    return {name: (drawings.CARDS[model].maker, nth, slot) for name, (model, nth, slot, _) in drawings.card_places(cards).items()}


# The drawn cards of this PC's build: with the sample build, two cards alike in the top and the
# middle slot and one of another kind in the bottom one.
DRAWN_CARDS = drawn_cards(build.get()['cards'])
DRAWN_SUPPLY = 'HX1500i'                # in the name the hub gives its power supply
DRAWN_PICTURE = (5120, 2160)            # the drawn monitor's own picture, across and down
ANTENNA = ('303a', '4001')              # the ZWA-2's USB ids (case-antenna.js goes by the same)
ANTENNA_NAME = 'ZWA-2'                  # and its own name there: its maker's Zigbee and Thread antenna has the same ids


class Once:
    """A look for the command's two tables, taken once: what it gave the first time is
    given again, an error too, so the second table sees what the first saw."""

    def __init__(self, ask):
        self.ask, self.said = ask, None

    def __call__(self):
        if self.said is None:
            try:
                self.said = (self.ask(), None)
            except Exception as error:
                self.said = (None, error)
        answer, error = self.said
        if error is not None:
            raise error
        return answer


def _named(usb_root, ids):
    """The names the plugged-in USB devices with these ids give themselves (their `product`),
    one for each such device, '' for one whose name cannot be read."""
    names = []
    try:
        devices = sorted(os.listdir(usb_root))
    except OSError:
        return names
    for device in devices:
        base = os.path.join(usb_root, device)
        try:
            if (read_text(os.path.join(base, 'idVendor')).strip(), read_text(os.path.join(base, 'idProduct')).strip()) != tuple(ids):
                continue
        except (OSError, ValueError):
            continue
        try:
            names.append(read_text(os.path.join(base, 'product')).strip())
        except (OSError, ValueError):
            names.append('')
    return names


def _model(cpuinfo):
    """The kernel's name for the processor, or None."""
    try:
        return next((line.split(':', 1)[1].strip() for line in read_text(cpuinfo).splitlines() if line.startswith('model name')), None)
    except (OSError, ValueError, IndexError):
        return None


def look_drawn(has, folder=None, usb_root=USB_ROOT, board_name=BOARD_NAME, memory=DMI_TABLE, pci=PCI_ROOT, cpuinfo=CPUINFO, drm=DRM_ROOT,
               link=link_hubs, record=None):
    """[(drawing, FOUND | NOT_FOUND | YOUR_WORD | NOT_DRAWN, why in a line)] for every drawing
    of the shelf (drawings.SHELF), in its order. `has` is the parts found (look()'s);
    `folder`, `link` and `record` are look()'s. A drawing whose thing is found, or is the
    person's word, and that stands in another which is not found is NOT_DRAWN: it has
    nowhere to stand on this PC's page."""
    usb = usb_devices(usb_root)
    _, entries, trouble = the_hub(link, record or (lambda: hub_record(record_file(folder))))
    try:
        board = read_text(board_name).strip()
    except (OSError, ValueError):
        board = None
    said = {}
    said['board'] = ((FOUND, f'the board says it is {DRAWN_BOARD}') if board == DRAWN_BOARD else
                     (NOT_FOUND, f'this board says it is {_plain(board)}' if board else "the board's own name cannot be read here"))
    try:
        sticks = len(ram_modules(memory))
    except (OSError, ValueError):
        sticks = 0
    said['memory'] = ((FOUND, f"the PC's memory table lists {sticks} stick{'' if sticks == 1 else 's'}") if sticks else
                      (NOT_FOUND, "the PC's memory table lists no stick that can be read here"))
    model = _model(cpuinfo)
    said['processor'] = ((FOUND, f'the PC says its processor is {_plain(model)}') if model and DRAWN_PROCESSOR in model else
                         (NOT_FOUND, f'the PC says its processor is {_plain(model)}' if model else "the processor's name cannot be read here"))
    try:
        cards = read_gpus(pci)['cards']
    except (OSError, ValueError, KeyError):
        cards = []
    for name, (maker, nth, slot) in DRAWN_CARDS.items():
        ids = f'PCI {":".join(R9700)}, made as {":".join(maker)}'
        alike = sum((card.get('vendor'), card.get('device'), card.get('subsystem_vendor'), card.get('subsystem_device')) == (*R9700, *maker)
                    for card in cards)
        sees = f"the PC sees {alike} graphics card{'' if alike == 1 else 's'} with its ids ({ids})"
        said[name] = ((FOUND, f'{sees}. Which slot a card is in cannot be read: this one is drawn in the {slot} slot, so take it out of '
                              'the line if yours is not there') if alike >= nth else
                      (NOT_FOUND, sees + (f', and this is the drawing of card {nth} of them' if alike else '')))
    if entries is None:
        said['power-supply'] = (NOT_FOUND, trouble)
    else:
        supplies = [str(entry.get('the hub says') or '') for entry in entries if _supply(entry)]
        named = next((name for name in supplies if DRAWN_SUPPLY in name), None)
        said['power-supply'] = ((FOUND, f'the hub names its power supply {_plain(named)}') if named else
                                (NOT_FOUND, f'the hub names its power supply {_plain(supplies[0])}, and the one drawn is the {DRAWN_SUPPLY}'
                                 if supplies else 'the hub lists no power supply'))
    try:
        monitors = connected_displays(drm)
    except OSError:
        monitors = None
    across, down = DRAWN_PICTURE
    yours = 'Whether yours is this one is the person\'s word (SETUP.md, step 7): with their yes, "monitor" goes into the build\'s drawn'
    if not monitors:
        said['monitor'] = (YOUR_WORD, ("no monitor is on a graphics card's socket now (one that is fully asleep is off its socket), and "
                                       'which monitor one is nothing read here says. ' if monitors is not None else
                                       'the sockets for a monitor cannot be read here. ') + yours)
    elif any((monitor.get('width'), monitor.get('height')) == DRAWN_PICTURE for monitor in monitors):
        said['monitor'] = (YOUR_WORD, f"a monitor whose picture is {across} by {down}, as this one's is, is on a graphics card's socket; "
                                      'which monitor it is nothing read here says. ' + yours)
    else:
        said['monitor'] = (NOT_FOUND, f"no monitor on a graphics card's socket has this one's picture, {across} by {down}")
    said['palm-rest'] = (YOUR_WORD, 'it has no cable, so nothing can see it. Whether it lies at the keyboard is the person\'s word '
                                    '(SETUP.md, step 7): with their yes, "palm-rest" goes into the build\'s drawn')
    ids = f'USB {":".join(ANTENNA)}'
    names = [] if usb is None else _named(usb_root, ANTENNA)
    said['antenna'] = ((NOT_FOUND, f'no /sys on this system to read USB ids from ({ids})') if usb is None else
                       (NOT_FOUND, f'nothing plugged in is {ids}') if not names else
                       (FOUND, f'{ids}, and it names itself {ANTENNA_NAME}') if ANTENNA_NAME in names else
                       (YOUR_WORD, f'{ids} is plugged in, and the name it gives itself cannot be read here: another device of its maker '
                                   f'has the same ids. Whether it is the {ANTENNA_NAME} is the person\'s word (SETUP.md, step 7): with their yes, "antenna" goes '
                                   'into the build\'s drawn') if '' in names else
                       (NOT_FOUND, f'{ids} is plugged in and names itself {_plain(names[0])}: another device with these ids, not the '
                                   f'{ANTENNA_NAME}'))

    controller = (f'{lt100.VID:04x}', f'{lt100.PID:04x}')
    said['light-towers'] = ((FOUND, 'The LT100 controller is on USB. Only the two starter kit towers are drawn')
                            if usb and controller in usb else (NOT_FOUND, 'No LT100 controller seen on USB'))
    standing = list(drawings.brought(has))
    for name in drawings.NAMES:                     # the shelf's order: what a drawing needs comes before it
        verdict, why = said.get(name, (NOT_FOUND, 'nothing here looks for it'))
        lacking = next((need for need in drawings.SHELF[name].needs if need not in standing), None)
        if verdict == FOUND and lacking is None:
            standing.append(name)
        elif verdict in (FOUND, YOUR_WORD) and lacking is not None:
            was = 'it is here' if verdict == FOUND else 'it may be here'
            verdict, why = NOT_DRAWN, (f'{was}, but it is drawn only with {lacking}, which is not found on this PC'
                                       + (f' ({why.split(". ")[0]})' if verdict == FOUND else ''))
        said[name] = (verdict, why)
    return [(name, *said[name]) for name in drawings.NAMES]


def main(argv=None, say=print, drawn=None, **where):
    """`where`: where look() reads (a test's made-up PC); `drawn`: where look_drawn() reads besides."""
    argv = sys.argv[1:] if argv is None else argv
    if argv:
        say(__doc__.strip())
        return 2
    # both tables go by the same hubs and the same record: each is looked for, and read, once
    where['link'] = Once(where.get('link', link_hubs))
    where['record'] = Once(where.get('record') or (lambda folder=where.get('folder'): hub_record(record_file(folder))))
    try:
        seen, also = look(**where)
        things = None
    except Exception as error:          # it never fails for what it cannot see: said, and nothing is found
        seen = [(part, YOUR_WORD if part == 'trident-z-rgb-ddr4' else NOT_FOUND, f'the look could not be finished ({_plain(error, 200)})')
                for part in parts.NAMES]
        also = []
        things = [(name, NOT_FOUND, 'the parts could not be looked for, so no drawing was') for name in drawings.NAMES]
    try:
        if things is None:
            things = look_drawn([part for part, verdict, _ in seen if verdict == FOUND],
                                **{key: where[key] for key in ('folder', 'usb_root', 'board_name', 'link', 'record') if key in where},
                                **(drawn or {}))
    except Exception as error:          # the same for the drawings, whatever the parts' look found
        things = [(name, NOT_FOUND, f'the look could not be finished ({_plain(error, 200)})') for name in drawings.NAMES]
    say('Which of the parts this project drives are on this PC. Nothing was sent to any device and none was opened.')
    say('')
    wide = max(map(len, (*parts.NAMES, *drawings.NAMES)))
    for part, verdict, why in seen:
        say(f'  {part:<{wide}}  {verdict:<9}  {why}')
    for line in also:
        say('')
        say(line)
    say('')
    say('Which of the things this project only draws are on this PC, for its 3D page. A part above brings its own drawing; these '
        'are the things the app lights nothing of.')
    say('')
    for name, verdict, why in things:
        say(f'  {name:<{wide}}  {verdict:<9}  {drawings.SHELF[name].says}: {why}')
    say('')
    say("For this PC's config.json (python3 -m orchestratorgb.pc.config says where it is, and checks it):")
    say('')
    say('  "parts": ' + json.dumps([part for part, verdict, _ in seen if verdict == FOUND]))
    yours = [part for part, verdict, _ in seen if verdict == YOUR_WORD]
    if yours:
        say('')
        say('Not in the "parts" line, because each takes the person\'s word: ' + ', '.join(yours) + '. Each goes into the list '
            'only on that word, at the step of SETUP.md its line above names.')
    say('')
    say("For this PC's build.json (python3 -m orchestratorgb.pc.build says where it is, and checks it):")
    say('')
    say('  "drawn": ' + json.dumps([name for name, verdict, _ in things if verdict == FOUND]))
    yours = [name for name, verdict, _ in things if verdict == YOUR_WORD]
    if yours:
        say('')
        say('Not in the "drawn" line, for the same reason: ' + ', '.join(yours) + '. Each goes into the list only on that word, at the '
            'step of SETUP.md its line above names.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
