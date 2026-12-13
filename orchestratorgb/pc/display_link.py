"""What the monitor's glass shows and which card socket it is on, for the case viewer.

The rule for the drawn monitor: it shows only something the app already knows
(whether the screen saver runs, say), never what is on the screen. Nothing here
looks at the screen. Only these facts leave this
module: whether the screen saver runs and which scene it shows, whether a
monitor is lit, and for each monitor on a socket the socket's kind, its place
among its card's sockets of that kind, the card's PCI ids, which of the cards
with those ids it is (two numbers) and the monitor's own picture size. No
EDID, names, serials, paths, PCI addresses or pixels.
Sysfs and the screen saver's lock are only read, the one file written is the
memory of the last socket seen (Displays), no device is opened and nothing is
sent to the monitor.

The kernel's connector number (the 4 in card1-DP-4) counts across all cards in
the order they came up, and cardN changes per boot, so neither is sent or used
as a key: a socket is its card's ids, its kind and its place on that card.
Two cards of one model carry the same ids; they are told apart by their order
on the board (`nth` of `alike`), which the board's wiring fixes."""
import json
import os
from pathlib import Path
import re

from .pci_cards import HEX, IDS
from ..screensaver import control
from ..engine.state import atomic_json
from .sysfs import read_text
from ..themes import own

DRM_ROOT = Path('/sys/class/drm')
KIND = r'[A-Za-z]+(?:-[A-Za-z]+)*'                  # DP, HDMI-A, DVI-D, eDP
CONNECTOR = re.compile(rf'card(\d{{1,3}})-({KIND})-(\d{{1,4}})')
SKIP = ('Writeback',)                               # the driver's own picture taps, not sockets
MODE = re.compile(r'([1-9]\d{0,4})x([1-9]\d{0,4})')
FIELDS = ('connector', 'port', 'ports', 'connected', 'width', 'height', 'card', 'nth', 'alike')
# The screen saver's scenes, and the one it stands in with while the lights are on
# a theme it has none for: NAMES in screensaver/engine.py, STANDING in show.py.
# Copied, not imported: those modules load libEGL and libgbm. A test ties them.
SCENES = ('ember', 'beads', 'firefly') + own.having('screensaver')
STANDING = 'beads'


def _text(path):
    """A sysfs file's text without its newline; None when it cannot be read."""
    try:
        return read_text(path).strip()
    except (OSError, ValueError):
        return None


def _connectors(root):
    """(card, kind, number, name) of every connector but the Writeback ones, by card,
    kind and number. Raises OSError when the tree cannot be listed."""
    found = []
    for name in os.listdir(root):
        match = CONNECTOR.fullmatch(name)
        if match and match[2] not in SKIP:
            found.append((int(match[1]), match[2], int(match[3]), name))
    return sorted(found)


def lit(root=DRM_ROOT):
    """True while a monitor is on a socket and lit (`dpms` On: the desktop has not put
    it to sleep); False when none is: put to sleep, or fully asleep and off its
    socket. None when the connectors cannot be listed."""
    root = Path(root)
    try:
        found = _connectors(root)
    except OSError:
        return None
    base = os.fspath(root)
    return any(_text(f'{base}/{name}/status') == 'connected' and _text(f'{base}/{name}/dpms') == 'On'
               for *_, name in found)


def _card(device):
    """A card's four PCI ids as pci_cards.py formats them; None without all four."""
    base = os.fspath(device)
    ids = [HEX.fullmatch(_text(f'{base}/{name}') or '') for name in IDS]
    return dict(zip(IDS, (match[1] for match in ids))) if all(ids) else None


def _alike(root, cards):
    """{card number: (ids, nth, alike)} for the numbered cards whose ids read. `nth`
    is the card's place (from 1) among the `alike` cards that carry the same four
    ids, in the order of their PCI paths compared from the board down. Two cards in
    different slots differ first at the board's own bridge, which is wired to the
    slot, so neither a renumbered bus nor cardN changes the order. Only the two
    numbers leave this module, never the paths."""
    groups = {}
    for card in cards:
        device = root / f'card{card}' / 'device'
        ids = _card(device)
        if ids:
            try:
                path = device.resolve().parts
            except (OSError, RuntimeError):
                path = ()
            groups.setdefault(tuple(ids.values()), []).append((path, card, ids))
    placed = {}
    for group in groups.values():
        for nth, (_, card, ids) in enumerate(sorted(group, key=lambda entry: entry[:2]), 1):
            placed[card] = (ids, nth, len(group))
    return placed


def _order(display):
    """By card ids and the card's place among those alike, then socket: an order that
    survives a renumbered bus or boot."""
    card = display['card']
    return (tuple(card.values()) if card else (), display['nth'] or 0, display['connector'], display['port'],
            display['ports'], display['width'] or 0, display['height'] or 0)


def connected_displays(root=DRM_ROOT):
    """Each monitor on a socket now, as the `display` event lists it. `port` is the
    connector's place (from 1) among its card's connectors of that kind, by the
    kernel's numbers; `width` and `height` are the first of its modes (the monitor's
    preferred one), None when that does not read as one. `card` is the card's ids and
    `nth` of `alike` which of the cards with those ids it is (_alike); all three None
    when the ids do not read. Raises OSError when the connectors cannot be listed."""
    root = Path(root)
    found = _connectors(root)
    sockets = {}                                    # (card, kind): its connectors' numbers, in order
    for card, kind, number, _ in found:
        sockets.setdefault((card, kind), []).append(number)
    placed = _alike(root, sorted({card for card, *_ in found}))
    displays = []
    base = os.fspath(root)
    for card, kind, number, name in found:
        if _text(f'{base}/{name}/status') != 'connected':
            continue
        size = MODE.fullmatch((_text(f'{base}/{name}/modes') or '').split('\n', 1)[0])
        displays.append({'connector': kind, 'port': sockets[card, kind].index(number) + 1,
                         'ports': len(sockets[card, kind]), 'connected': True,
                         'width': int(size[1]) if size else None, 'height': int(size[2]) if size else None,
                         **dict(zip(('card', 'nth', 'alike'), placed.get(card, (None, None, None))))})
    return sorted(displays, key=_order)


def _whole(value, low, high):
    return type(value) is int and low <= value <= high


def _kept(display):
    """A remembered entry in the event's own shape, or None unless it is exactly one
    connected_displays makes: a file that is not ours sends nothing of its own."""
    if not isinstance(display, dict) or set(display) != set(FIELDS):
        return None
    card, width, height, nth, alike = (display[name] for name in ('card', 'width', 'height', 'nth', 'alike'))
    valid = (isinstance(display['connector'], str) and re.fullmatch(KIND, display['connector'])
             and display['connector'] not in SKIP
             and _whole(display['ports'], 1, 9999) and _whole(display['port'], 1, display['ports'])
             and display['connected'] is True
             and ((width is None and height is None) or (_whole(width, 1, 99999) and _whole(height, 1, 99999)))
             and ((card is None and nth is None and alike is None) or (
                 isinstance(card, dict) and set(card) == set(IDS) and all(
                     isinstance(card[name], str) and re.fullmatch(r'[0-9a-f]{4}', card[name]) for name in IDS)
                 and _whole(alike, 1, 9999) and _whole(nth, 1, alike))))
    if not valid:
        return None
    return {**{name: display[name] for name in FIELDS}, 'card': card and {name: card[name] for name in IDS}}


def _remembered(path):
    """The displays last seen connected, from `path`; [] when it is missing or unreadable."""
    try:
        value = json.loads(Path(path).read_text())
    except (OSError, ValueError, RecursionError):
        return []
    displays = value.get('displays') if isinstance(value, dict) else None
    kept = [_kept(display) for display in displays] if isinstance(displays, list) else [None]
    return kept if all(kept) else []


def saver_scene(state):
    """The scene the screen saver shows, or would show if started, for the engine's
    /v1/state reply: the lights' scene (`desired.scene`) when the screen saver has
    it, else STANDING. None when the state could not be read (None, or not an object).

    One case it misses: when the lights move to a theme without a screen saver scene
    while it runs, it keeps the scene it shows, and this says STANDING."""
    if not isinstance(state, dict):
        return None
    desired = state.get('desired')
    scene = desired.get('scene') if isinstance(desired, dict) else None
    return scene if scene in SCENES else STANDING


def read_screen(scene, running=control.running, root=DRM_ROOT):
    """The `screen` event: whether the screen saver runs (the lock it holds), the scene
    it shows or would show (`scene`, from saver_scene) and whether a monitor is lit."""
    return {'saver': bool(running()), 'scene': scene, 'lit': lit(root)}


class Displays:
    """The `display` event, and its memory. A monitor that falls fully asleep drops off
    its socket though its cable has not moved, so the last displays seen connected are
    sent on with `connected` false until something is seen connected again; then the
    list is what is connected now. The memory is kept here and in `path` (a small JSON
    file, written only when it changes), so a restart while the monitor sleeps still
    knows. Nothing is read or written before the first reading."""

    def __init__(self, path, root=DRM_ROOT):
        self.path, self.root = Path(path), root
        self.remembered = self.saved = None         # from `path`, at the first reading

    def read(self):
        if self.remembered is None:
            self.remembered = self.saved = _remembered(self.path)
        try:
            seen = connected_displays(self.root)
        except OSError:
            seen = []
        if not seen:
            return {'displays': [{**display, 'connected': False} for display in self.remembered]}
        self.remembered = seen
        if seen != self.saved:
            try:
                atomic_json(self.path, {'displays': seen})
                self.saved = seen
            except OSError:
                pass                                # still kept here; written at a later reading
        return {'displays': seen}
