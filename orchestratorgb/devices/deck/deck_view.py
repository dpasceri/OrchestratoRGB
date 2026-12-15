"""What the Stream Deck's keys and screen show, as small stills for the case
viewer's drawn deck (GET /v1/deck, /v1/deck/screen; docs/API.md).

Everything here is a picture the app drew itself for the deck. Nothing is read
back from the deck, and nothing about presses is kept or handed on: a key's
still is known by what the key shows while it stands (which picture, awake or
asleep, chosen or not), never by a press, a frame of its loop or the
brightness. So a still is made once per picture, not per frame:

- engine.Deck.send hands note() each pass the twelve keys' identities (the
  players' `steady` tags, None for a colour key), the players that draw them
  and the keys' brightness. While nothing changes that is one comparison.
- A look must stand STAND_S before it is published, which lets a theme key
  ignite, the Time Warp door settle and a page flip roll in first.
- A still is the player's own picture at full brightness (the poster frame of
  a loop; a sleeping key dimmed and greyed as the deck shows it), halved to
  STILL_PX and JPEG-encoded once per identity (kept in `cache`). The page
  scales it by `level`, as the deck scales its pictures. One page is drawn
  anew: the deck's wallpaper page over the main page (wallpaper.Seen), whose
  twelve stills are named anew each second while it shows, so the drawn deck
  moves with it; they pass through the cache like any others.
- The screen: engine.Deck.send_lcd keeps a reference to its last finished
  picture (`lcd`, one attribute store a frame); screen() makes a small JPEG of
  it only when asked, at most once every SCREEN_EVERY_S.
- With the stills go what a press on the drawn deck calls each key of the page
  shown (`names`, the app's own: controls.remote_names) and what the dials a
  press may turn set now (`dials`), so the page never works either out itself.
  They describe the deck, never a press: nothing here knows of one.

All of it exists only while the deck is open (opened() .. closed()); a missing
deck, or an engine without hardware, answers `present: false`.
"""
import base64
from collections import OrderedDict
import io
import json
import threading
import time
import traceback
import zlib

KEYS = 12                      # deck.KEYS
KEY_PX = 160                   # deck.KEY_PX: the size of a key's picture
STILL_PX = 80                  # a still: half of it, a box filter (Image.reduce)
STILL_QUALITY = 80
SCREEN_W, SCREEN_H = 240, 128  # the screen's still: a third of its 720 x 384
SCREEN_QUALITY = 75
SCREEN_EVERY_S = 1.0           # a new screen still at most this often, and only when asked;
SCREEN_SLACK_S = 0.05          # less this, so a reader asking once a second (give or take a few
                               # ms) gets a new one each time, and several readers one between them
STAND_S = 0.5                  # a look stands this long before it is published
STILLS_PER_PASS = 3            # new stills made in one pass at most (warp_page.FLIP_KEYS)
CACHE = 96                     # stills kept by identity: every page, both states, every scene
_FAILED = ''                   # a still that could not be made: the key keeps its colour


def _revision(value):
    """An 8-hex revision of an answer's content: the same pictures give the same
    revision, so a reader holding one never needs to fetch it again, an engine
    restart included."""
    return f'{zlib.crc32(json.dumps(value, separators=(",", ":")).encode()):08x}'


def _jpeg(img, quality):
    buf = io.BytesIO()
    (img if img.mode == 'RGB' else img.convert('RGB')).save(buf, 'JPEG', quality=quality)
    return base64.b64encode(buf.getvalue()).decode('ascii')


def _absent():
    value = {'present': False, 'page': None, 'level': None, 'keys': [None] * KEYS, 'names': [None] * KEYS, 'dials': {}}
    return {'revision': _revision(value), **value}


def _dials(dials):
    """The dials a press may turn (deck_press.DIALS) and what each sets now, in
    words to show: {'left': {'sets': 'brightness', 'value': '75 %'}, 'right':
    {'sets': 'fans', 'value': '50 %'}}, the left the blades' way while Time
    Warp is on."""
    out = {}
    for name, (sets, value) in zip(('left', 'right'), dials or ()):
        if sets == 'blades':
            from .warp_page import turn_said
            out[name] = {'sets': 'blades', 'value': turn_said(value)}
        else:
            out[name] = {'sets': sets, 'value': f'{value} %'}
    return out


ABSENT = _absent()
NO_SCREEN = {'revision': None, 'jpeg': None, 'width': None, 'height': None}


def shown(owners, covered):
    """The twelve identities of a pass: each key's owner's steady tag, None for
    a key with no picture (no owner, or not covered by one this pass)."""
    return tuple([None if owner is None or key not in covered else owner.steady.get(key)
                  for key, owner in enumerate(owners)])


class DeckView:
    """The deck's stills, made on its output threads and read by the API. One
    for the app's life (Telemetry.deck); each opened deck uses it in turn."""

    def __init__(self):
        self._lock = threading.Lock()           # the published answer
        self._screen_lock = threading.Lock()    # the screen's still, made on an API thread
        self._answer = ABSENT
        self._screen = None                     # (made at, answer)
        self.lcd = None                         # the deck's last finished screen picture (send_lcd)
        self.asked = None                       # when the screen's still was last asked for (screen): what engine.Deck
                                                # goes by to draw the screen under the dictation page only for a reader
        self.cache = OrderedDict()              # identity -> base64 JPEG still
        self._reset()

    def _reset(self):
        self._shown = self._level = self._page = self._owners = self._names = self._dials = None
        self._since, self._pending = 0.0, False

    # -- the deck's side (its output threads) ---------------------------------
    def opened(self):
        """A deck is open: its first passes start the look."""
        self._reset()

    def closed(self):
        """The deck is gone (dropped, unplugged or the app stopping): no pictures,
        no screen, and nothing made until one opens again."""
        self.lcd = None
        self._reset()
        with self._lock:
            self._answer = ABSENT
        with self._screen_lock:
            self._screen = None

    def note(self, now, identities, owners, level, page, names=None, dials=None):
        """One pass of engine.Deck.send: identities, what each key shows
        (shown()); owners, the players that draw them (their still()); level,
        the keys' brightness 0..1; page, 'main', 'themes', 'time-warp' or 'number-pad'; names, what a
        press calls each key of that page (controls.remote_names); dials, what
        the left and right dials set now: (('brightness', percent) or
        ('blades', turn), ('fans', percent))."""
        if (identities != self._shown or level != self._level or page != self._page
                or names != self._names or dials != self._dials):
            self._shown, self._level, self._page, self._owners = identities, level, page, owners
            self._names, self._dials = names, dials
            self._since, self._pending = now, True
        elif self._pending and now - self._since >= STAND_S:
            try:
                self._publish()
            except Exception:                   # the stills never take the deck down, nor fill the journal
                traceback.print_exc()
                self._pending = False

    def _publish(self):
        keys, made = [], 0
        for identity, owner in zip(self._shown, self._owners):
            if identity is None:
                keys.append(None)
                continue
            still = self.cache.get(identity)
            if still is None:
                if made >= STILLS_PER_PASS:       # the rest on the next passes, then all at once
                    return
                still = self._make(owner, identity)
                made += 1
            else:
                self.cache.move_to_end(identity)
            keys.append(still or None)
        self._pending = False
        value = {'present': True, 'page': self._page, 'level': round(self._level, 3), 'keys': keys,
                 'names': list(self._names) if self._names else [None] * KEYS, 'dials': _dials(self._dials)}
        answer = {'revision': _revision(value), **value}
        with self._lock:
            self._answer = answer

    def _make(self, owner, identity):
        """identity's still from its player's own full-brightness picture."""
        try:
            img = owner.still(identity)
            if img.size != (KEY_PX, KEY_PX):
                img = img.resize((KEY_PX, KEY_PX))
            still = _jpeg(img.reduce(KEY_PX // STILL_PX), STILL_QUALITY)
        except Exception:                       # a broken picture never takes the deck down
            traceback.print_exc()
            still = _FAILED
        self.cache[identity] = still
        if len(self.cache) > CACHE:
            self.cache.popitem(last=False)
        return still

    # -- the API's side ---------------------------------------------------------
    def answer(self):
        """GET /v1/deck: {revision, present, page, level, keys: [null | base64 JPEG] x 12,
        names: [null | what a press calls the key] x 12, dials: {name: {sets, value}}}."""
        with self._lock:
            return self._answer

    def summary(self):
        """/v1/state's observed.deck: enough to see a change cheaply."""
        with self._lock:
            return {'revision': self._answer['revision'], 'page': self._answer['page']}

    def screen(self, now=None):
        """GET /v1/deck/screen: the screen's last picture as a small JPEG, made
        now if the last one is SCREEN_EVERY_S old; NO_SCREEN without one."""
        now = time.monotonic() if now is None else now
        self.asked = now
        with self._screen_lock:
            img = self.lcd
            if img is None:
                self._screen = None
                return NO_SCREEN
            if self._screen is None or now - self._screen[0] >= SCREEN_EVERY_S - SCREEN_SLACK_S:
                scale = max(1, img.width // SCREEN_W)
                small = img.reduce(scale) if (img.width, img.height) == (SCREEN_W * scale, SCREEN_H * scale) \
                    else img.resize((SCREEN_W, SCREEN_H))
                jpeg = _jpeg(small, SCREEN_QUALITY)
                self._screen = (now, {'revision': f'{zlib.crc32(jpeg.encode()):08x}', 'jpeg': jpeg,
                                      'width': SCREEN_W, 'height': SCREEN_H})
            return self._screen[1]
