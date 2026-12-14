"""The deck's picture keys, played: the themes' keys (on the theme page, and the
chosen one on the main page's theme key: theme_page.py), the app shortcut keys
(the second row), the screen saver key and the monitor key.

The pictures themselves are seamless loops drawn by the modules in key_icons,
one each, and by each theme's own deck_key.py. For the themes:
  ember    two live coals leaning together, a three-tongued flame standing up
           out of the gap between them, the bellows breathing once a loop
  beads    one glossy candy drop holding the theme's whole fade (teal tip ->
           pink base), letting a pink bead go once a loop
  firefly  a firefly hovering in a night meadow, its lantern breathing, while
           the swarm behind it drifts into one synchronized flash
The loops are rendered once on a helper thread (IconBank) and kept on disk
(CACHE_DIR) under a hash of everything that draws them, so a start whose
pictures' code, fonts and libraries are unchanged reads them back instead of
drawing them again; ThemeKeys turns
them into the key pictures: the selected theme plays at full color, the
others sleep (a dim, desaturated still), a newly selected key ignites, and a
press squeezes the key like a real button. ShortcutKeys plays the shortcuts'.
ToggleKey plays the screen saver's and the monitor's: awake while on, asleep while off.
Each player also keeps `steady`: key -> what the key shows when it stands still,
('icon', name, asleep), never its frame, brightness or a press; still() draws
that picture (poster) for the case viewer's drawn deck (deck_view.py).
"""
import ast
from collections import OrderedDict
import hashlib
import importlib.util
import math
import os
from pathlib import Path
import struct
import sys
import tempfile
import threading
import time
import traceback
import zlib

import PIL
from PIL import Image, ImageChops, ImageEnhance, features

from . import key_icons
from .deck import Deck, KEY_PX as KEY
from ...themes import own

HZ = 18                    # icon frames per second (= the LCD rate)
# the loops as drawn at an earlier start, one file per icon named by fingerprint()
CACHE_DIR = Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache') / 'rgb' / 'deck-icons'
_KEPT = b'rgb deck icon loop 1\n'       # a kept loop's first line

IDLE_LEVEL = 0.40          # a sleeping key: this bright…
IDLE_SATURATION = 0.45     # …and this colorful
IGNITE_S = 0.55            # a newly selected key wakes up over this long
SLEEP_S = 0.45             # the previous one falls asleep over this long
PRESS_S = 0.22             # the squeeze when a key goes down


def _smooth(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


# -- the bank and the key compositor -------------------------------------------

class IconBank:
    """Every loop frame, rendered once on a helper thread (they take a few
    seconds; a key keeps its solid color until its icon is ready): the theme
    icons first (then `ready` is set), then the shortcut icons, each usable as
    soon as its own loop is done; one that is missing or fails to draw is left
    out. Frames are kept zlib-packed: hundreds of raw 160x160 frames would be
    tens of MB.

    Drawing them all is about 18 s of one core (measured on one PC), beside the
    frame loop, the same frames every time: a loop is a pure function of its
    time. So each loop drawn is also kept in `cache` (the bank that starts
    itself: CACHE_DIR; one built by hand, as the tests do, keeps nothing) under
    fingerprint(name), and read back, byte for byte the same, while that holds."""

    SHARED = 16             # unpacked frames kept for frame() (~100 KB each)

    def __init__(self, start=True, cache=None):
        self.frames = {}
        self.looked = set()                 # the icons looked for, drawn or not (missing)
        self.ready = threading.Event()
        self.cache = Path(cache) if cache is not None else (CACHE_DIR if start else None)
        self._lock = threading.Lock()
        self._unpacked = OrderedDict()      # (name, i) -> (packed frame, its image), the last SHARED
        self._sleeping = {}                 # (name, i) -> (packed frame, its asleep look)
        if start:
            threading.Thread(target=self._build, name="deck-icons", daemon=True).start()

    def _build(self):
        for name in key_icons.THEMES:
            self._add(name)
        self.ready.set()
        for name in key_icons.NAMES + key_icons.SCREENS + (key_icons.MONITOR,):
            self._add(name)

    def _add(self, name):
        try:
            self._draw(name)
        finally:
            self.looked.add(name)

    def _draw(self, name):
        source = key_icons.load(name)
        if source is not None:
            try:
                path = self._kept_at(name)
                frames = _read_loop(path) if path is not None else None
                if frames is None:
                    frames = self._loop(*source)
                    if path is not None:
                        _keep_loop(path, frames)
                self.frames[name] = frames
                return
            except Exception:
                traceback.print_exc()
        try:                        # a key of a PC's own theme whose own picture is missing or failed: the one made
            made = key_icons.made(name)     # from the theme's two colours, drawn at each start and never kept
            if made is not None:
                self.frames[name] = self._loop(*made)
        except Exception:
            traceback.print_exc()

    def _kept_at(self, name):
        """Where this icon's loop is kept, or None (no cache, or its sources unreadable)."""
        if self.cache is None:
            return None
        try:
            return self.cache / f'{name}-{fingerprint(name)}.frames'
        except (OSError, SyntaxError, ValueError, ImportError):
            return None

    @staticmethod
    def _loop(loop_s, draw):
        frames = []
        for i in range(round(loop_s * HZ)):
            img = draw(i / HZ)
            if img.size != (KEY, KEY) or img.mode != "RGB":
                img = img.convert("RGB").resize((KEY, KEY), Image.LANCZOS)
            frames.append(zlib.compress(img.tobytes(), 3))
            time.sleep(0.005)           # leave the frame thread its GIL
        return frames

    def has(self, name):
        return name in self.frames

    def missing(self, name):
        """That icon was looked for and there is none: its theme brings no such picture, or
        it failed. False while it is still to be drawn."""
        return name in self.looked and name not in self.frames

    def count(self, name):
        return len(self.frames[name])

    def image(self, name, i):
        return Image.frombytes("RGB", (KEY, KEY), zlib.decompress(self.frames[name][i]))

    def frame(self, name, i):
        """image(name, i), shared: the players' picture of a frame, unpacked
        once while it is in use (a key in a squeeze or a wake-up asks for the
        same frame up to five passes running, a third of a millisecond each).
        Never draw on it."""
        packed = self.frames[name][i]
        with self._lock:
            kept = self._unpacked.get((name, i))
            if kept is not None and kept[0] is packed:
                self._unpacked.move_to_end((name, i))
                return kept[1]
        img = self.image(name, i)
        with self._lock:
            self._unpacked[(name, i)] = (packed, img)
            self._unpacked.move_to_end((name, i))
            while len(self._unpacked) > self.SHARED:
                self._unpacked.popitem(last=False)
        return img

    def asleep(self, name, i):
        """_asleep(image(name, i)), shared and made once: a sleeping key's
        still (only POSTER_S frames are asked for). Never draw on it."""
        packed = self.frames[name][i]
        kept = self._sleeping.get((name, i))
        if kept is not None and kept[0] is packed:
            return kept[1]
        img = _asleep(self.image(name, i))
        with self._lock:
            if len(self._sleeping) >= 64:     # a few posters; the cap is only a backstop
                self._sleeping.clear()
            self._sleeping[(name, i)] = (packed, img)
        return img


def fingerprint(name):
    """A hash of everything an icon's loop is made from: the source of its module and of
    every orchestratorgb module it imports (with the packages they sit in), the files their
    source names by path (the fonts), any other file in key_icons/ (one a picture there
    might read; the files beside a theme's own key, in its theme's folder, are not), the artwork of a theme of this PC's own (every file
    in its folder's art/: own.py), this module (how a loop is drawn and packed) and the
    versions of Python, Pillow, FreeType, Raqm (text layout), zlib and the C library.
    Any change to one of them, and the loop is drawn again."""
    h = hashlib.sha256()
    for part in (sys.version, PIL.__version__, features.version('freetype2') or '', features.version('raqm') or '',
                 zlib.ZLIB_RUNTIME_VERSION, os.confstr('CS_GNU_LIBC_VERSION') or '', str(HZ), str(KEY)):
        h.update(part.encode() + b'\0')
    folder = os.path.dirname(os.path.abspath(key_icons.__file__))
    for entry in sorted(os.listdir(folder)):
        path = os.path.join(folder, entry)
        if not entry.endswith('.py') and os.path.isfile(path):
            with open(path, 'rb') as data:
                h.update(path.encode() + b'\0' + hashlib.sha256(data.read()).digest())
    for path in sorted(_sources(key_icons.module_of(name)) | {os.path.abspath(__file__)}):
        digest, named, _ = _source(path)
        h.update(path.encode() + b'\0' + digest)
        for file in named:
            with open(file, 'rb') as data:
                h.update(file.encode() + b'\0' + hashlib.sha256(data.read()).digest())
    two = key_icons.two_of(name)
    if two is not None:                 # a key made from a theme's two colours is drawn again when they change
        h.update(repr(two).encode())
    mine = own.named(name[len('screen_'):] if name.startswith('screen_') else name)
    if mine is not None:                # a picture a theme of this PC's own draws from is kept in its art/
        for path in sorted(p for p in (mine.folder / 'art').rglob('*') if p.is_file()):
            h.update(str(path).encode() + b'\0' + hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()[:32]


def _sources(module):
    """The files of `module` and of every orchestratorgb module it imports, as its import
    statements name them, and of the packages they sit in."""
    root = __name__.partition('.')[0]
    seen, todo, files = set(), [module], set()
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        try:
            spec = importlib.util.find_spec(name)
        except (ImportError, AttributeError, ValueError):     # an imported name, not a module
            continue
        if spec is None or not (spec.origin or '').endswith('.py'):
            continue
        path = os.path.abspath(spec.origin)
        files.add(path)
        parts = name.split('.')
        todo += ['.'.join(parts[:i]) for i in range(1, len(parts))]
        package = name if spec.submodule_search_locations is not None else name.rpartition('.')[0]
        for level, base, names in _source(path)[2]:
            if level:
                base = importlib.util.resolve_name('.' * level + base, package)
            if base and base.partition('.')[0] == root:
                todo += [base] + [f'{base}.{alias}' for alias in names]     # an imported name may be a module
    return files


_SOURCES = {}           # path -> (mtime, size, what _source found): each file is read once a start


def _source(path):
    """(sha256 of a module's source, the files it names by their full path (a font, say),
    its imports as (dots, module, names))."""
    stat = os.stat(path)
    known = _SOURCES.get(path)
    if known is not None and known[:2] == (stat.st_mtime_ns, stat.st_size):
        return known[2]
    with open(path, 'rb') as source:
        text = source.read()
    named, imports = set(), []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            imports += [(0, alias.name, ()) for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            imports.append((node.level, node.module or '', tuple(alias.name for alias in node.names)))
        elif (isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.startswith('/')
              and os.path.isfile(node.value)):
            named.add(node.value)
    found = (hashlib.sha256(text).digest(), sorted(named), imports)
    _SOURCES[path] = (stat.st_mtime_ns, stat.st_size, found)
    return found


def _read_loop(path):
    """The frames kept at path, or None: nothing there, or not all of it."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    body = data[len(_KEPT):-32]
    if not data.startswith(_KEPT) or hashlib.sha256(body).digest() != data[-32:]:
        return None
    frames, at = [], 0
    while at + 4 <= len(body):
        size, = struct.unpack_from('<I', body, at)
        frames.append(body[at + 4:at + 4 + size])
        at += 4 + size
    return frames if frames and at == len(body) else None


def _keep_loop(path, frames):
    """Keep a loop's frames at path, whole or not at all, in place of the icon's older ones."""
    body = b''.join(struct.pack('<I', len(frame)) + frame for frame in frames)
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=path.name + '.', dir=path.parent)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(_KEPT + body + hashlib.sha256(body).digest())
        os.replace(temporary, path)
        temporary = None
        for old in path.parent.glob(path.name.rpartition('-')[0] + '-*.frames'):
            if old != path:
                old.unlink(missing_ok=True)
    except OSError as error:                # the loop is still drawn; only the next start draws it again
        print(f"deck: could not keep the {path.name} pictures ({error})", flush=True)
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary)
            except OSError:
                pass


_jpeg = Deck.jpeg                           # the same quality as the LCD
_TABLES = {}                                # k -> _scaled's lookup table for one band


def _scaled(img, k):
    """img with every channel v at int(v * k) (k < 1). The table is made once
    per k (Image.point would build it from a function on every call)."""
    if k >= 1.0:
        return img
    table = _TABLES.get(k)
    if table is None:
        if len(_TABLES) >= 256:             # a fading k is a new one each pass: only a backstop
            _TABLES.clear()
        table = _TABLES[k] = [int(v * k) for v in range(256)]
    return img.point(table * len(img.getbands()))


def _asleep(img):
    """A sleeping key's look: dimmed and desaturated."""
    return _scaled(ImageEnhance.Color(img).enhance(IDLE_SATURATION), IDLE_LEVEL)


def poster(bank, name, asleep):
    """An icon standing still at full brightness: the frame at its POSTER_S
    (frame 0 without one), asleep as a sleeping key shows it. A key's still for
    the case viewer (deck_view.py); the deck itself is never sent it."""
    img = bank.image(name, round(key_icons.POSTER_S.get(name, 0.0) * HZ) % bank.count(name))
    return _asleep(img) if asleep else img


class ThemeKeys:
    """Decides each theme key's picture for a frame and sends only changes.
    pictures() returns {key: jpeg} for the keys whose picture changed; a key
    whose icon is not in the bank is left out (and keeps its solid color)."""

    def __init__(self, bank, keys):
        self.bank = bank
        self.keys = keys                  # key -> scene name
        self.selected = None
        self.changed_at = -10.0
        self.previous = None
        self.shown = {}                   # key -> what it shows now (a cache key)
        self.steady = {}                  # key -> what it shows standing: ('icon', name, asleep)
        self.cache = OrderedDict()        # steady pictures, (name, i, level, asleep) -> jpeg

    def forget(self):
        """The keys were painted with something else: resend everything."""
        self.shown.clear()
        self.steady.clear()

    def ready_keys(self):
        return {key for key, name in self.keys.items() if self.bank.has(name)}

    def still(self, identity):
        """The picture a `steady` identity stands for, at full brightness."""
        return poster(self.bank, identity[1], identity[2])

    def _steady(self, name, i, level, asleep):
        key = (name, i, level, asleep)
        jpeg = self.cache.get(key)
        if jpeg is None:
            img = self.bank.asleep(name, i) if asleep else self.bank.frame(name, i)
            jpeg = self.cache[key] = _jpeg(_scaled(img, level / 100))
            if len(self.cache) > 300:
                self.cache.popitem(last=False)
        else:
            self.cache.move_to_end(key)
        return jpeg

    def pictures(self, scene, t, k, now, pressed):
        """scene: selected scene; t: engine time (drives the loops); k: the
        brightness the keys get; pressed: key -> monotonic time of its press."""
        if not self.bank.ready.is_set():
            return None
        if scene != self.selected:
            self.previous, self.selected, self.changed_at = self.selected, scene, now
        level = round(k * 100)
        out = {}
        for key, name in self.keys.items():
            if not self.bank.has(name):
                continue
            self.steady[key] = ('icon', name, name != self.selected)
            i = int(t * HZ) % self.bank.count(name)
            since = now - self.changed_at
            press = now - pressed.get(key, -10.0)
            live = name == self.selected or (name == self.previous and since < SLEEP_S)
            if name == self.selected and since >= IGNITE_S and press >= PRESS_S:
                tag = (name, i, level, False)
                if self.shown.get(key) != tag:
                    out[key] = self._steady(name, i, level, False)
                self.shown[key] = tag
                continue
            poster = round(key_icons.POSTER_S.get(name, 0.0) * HZ) % self.bank.count(name)
            if not live and press >= PRESS_S:
                tag = (name, poster, level, True)
                if self.shown.get(key) != tag:
                    out[key] = self._steady(name, poster, level, True)
                self.shown[key] = tag
                continue
            # transitions and presses: composed live (a fraction of a second),
            # from the shared frame and sleeping still (never drawn on)
            img = self.bank.frame(name, i)
            asleep = self.bank.asleep(name, poster)
            if name == self.selected:
                img = Image.blend(asleep, img, _smooth(since / IGNITE_S))
                burst = max(0.0, 1 - since / IGNITE_S)
                if burst > 0:          # the wake-up bloom
                    img = ImageChops.add(img, img.point(lambda v: int(v * 0.6 * burst)))
            elif name == self.previous and since < SLEEP_S:
                img = Image.blend(img, asleep, _smooth(since / SLEEP_S))
            else:
                img = asleep
            out[key] = _jpeg(_scaled(_squeeze(img, press), k))
            self.shown[key] = None
        return out


def _squeeze(img, press):
    """A key going down: shrink and spring back over PRESS_S."""
    if press >= PRESS_S:
        return img
    s = 1 - 0.1 * math.sin(math.pi * press / PRESS_S)
    small = img.resize((round(KEY * s), round(KEY * s)), Image.BILINEAR)
    out = Image.new("RGB", (KEY, KEY))
    out.paste(small, ((KEY - small.width) // 2, (KEY - small.height) // 2))
    return out


LAUNCH_S = 0.5             # a pressed shortcut flashes this long while its app opens


class ShortcutKeys:
    """The app shortcut keys: each icon plays its loop all the time, and a
    press squeezes the key and flashes it bright. pictures() returns
    {key: jpeg} for the keys whose picture changed; a key whose icon is not
    ready is left out (and keeps its solid color)."""

    def __init__(self, bank, keys):
        self.bank = bank
        self.keys = keys                  # key -> icon name
        self.shown = {}
        self.steady = {}                  # key -> ('icon', name, False): always awake
        self.cache = OrderedDict()        # (name, i, level) -> jpeg

    def forget(self):
        self.shown.clear()
        self.steady.clear()

    def ready_keys(self):
        return {key for key, name in self.keys.items() if self.bank.has(name)}

    def still(self, identity):
        return poster(self.bank, identity[1], identity[2])

    def pictures(self, t, k, now, pressed):
        level = round(k * 100)
        out = {}
        for key, name in self.keys.items():
            if not self.bank.has(name):
                continue
            self.steady[key] = ('icon', name, False)
            i = int(t * HZ) % self.bank.count(name)
            press = now - pressed.get(key, -10.0)
            if press >= LAUNCH_S:
                tag = (name, i, level)
                if self.shown.get(key) != tag:
                    jpeg = self.cache.get(tag)
                    if jpeg is None:
                        jpeg = self.cache[tag] = _jpeg(_scaled(self.bank.frame(name, i), k))
                        if len(self.cache) > 600:
                            self.cache.popitem(last=False)
                    out[key] = jpeg
                self.shown[key] = tag
                continue
            img = self.bank.frame(name, i)          # shared: never drawn on
            flash = 1 - press / LAUNCH_S
            img = ImageChops.add(img, img.point(lambda v: int(v * 0.9 * flash)))
            out[key] = _jpeg(_scaled(_squeeze(img, press), k))
            self.shown[key] = None
        return out


class ToggleKey:
    """A key for something that is on or off: its picture plays while on and sleeps
    (the same dim, desaturated still as a theme key) while off, waking and falling
    asleep the way a theme key does. Which picture it is may change from frame to
    frame (the screen saver key shows the lights' theme). pictures() returns
    {key: jpeg} when the picture changed; without a ready icon the key is left
    out (and keeps its color)."""

    def __init__(self, bank, key):
        self.bank, self.key = bank, key
        self.players = {}                 # icon name -> the ThemeKeys that plays it
        self.name = None
        self.steady = {}                  # its key -> ('icon', name, asleep)

    def forget(self):
        for player in self.players.values():
            player.forget()
        self.steady.clear()

    def ready_keys(self, name):
        return {self.key} if self.bank.has(name) else set()

    def still(self, identity):
        return poster(self.bank, identity[1], identity[2])

    def pictures(self, name, on, t, k, now, pressed):
        if not self.bank.has(name):
            self.steady.clear()
            return {}
        self.steady[self.key] = ('icon', name, not on)
        player = self.players.get(name)
        if player is None:
            player = self.players[name] = ThemeKeys(self.bank, {self.key: name})
        if name != self.name:
            self.name = name
            player.forget()               # another picture was on the key
        return player.pictures(name if on else None, t, k, now, pressed) or {}
