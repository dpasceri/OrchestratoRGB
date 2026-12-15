"""Frame engine: runs a Scene on the iCUE LINK fans (through the keeper that holds their
hub: stage.py), the GALLEON 100 SD keyboard, its Stream Deck, the NIGHTSWORD RGB mouse, the
ST100 RGB headset stand, the MM700 RGB mousepad and the LT100 light towers.

Lifecycle: the fans' hub is the keeper's to take and to hand back (keeper.py, started
beside this loop by app.py); while it holds the hub, each frame's 328 lights are left for
it (Hub, which is stage.Stage), newest first, and it sends them on its own thread. On exit
every device this loop opened is handed back to its own lighting. Ctrl-C always lands on
that.
Every device is hot-pluggable: absent ones are re-probed every RECONNECT_S, and a device
that fails mid-run is dropped and re-probed the same way; the keeper takes the hub again
by itself. Only a device of a part this PC has is ever looked for (parts.py; run goes by
the lights the state holds): one that is not this PC's is never opened, sent to or
reported (NotHere).

Frame budget: the hub takes a frame every 10 ms at most (measured: it answers the next
frame's first packet 8 ms after finishing one), so the fans run at PACED_FPS, just under
that, wherever a PC has them. A frame the hub is not ready for is replaced by the next:
the newest wins and nothing queues. A PC with other lights of this loop and none of the
twelve fans runs FPS.
The mouse takes every Nth fan frame, the same frame the fans get, evenly
spaced and never fewer a second than MOUSE_HZ: every second one at 95, the
47.5 a second it takes (mouse_every, nightsword.py).
The mousepad gets PAD_HZ on
its own clock, the rate it takes (mm700.py), and the light towers TOWERS_HZ on
theirs (lt100.py: a frame of theirs takes about 22 ms to write). The
headset stand takes a frame in 8 ms, so it gets every fan frame (st100.py).
The deck's dial rings
get RING_HZ: every ring pixel is a feature write the deck needs 3 ms apart
(deck.py), so all eight take ~27 ms. The keyboard, deck (keys, screen and
rings each), mouse, pad, stand and towers run on latest-frame-wins output threads, so
a slow device never holds the fan loop back.
"""
from collections import deque, namedtuple
from functools import partial, partialmethod
from itertools import chain
import math
import threading
import time
import traceback

from PIL import Image

from ..devices.deck import backdrops
from ..devices.deck import controls as controlsmod
from ..devices.deck import deck as deckmod
from ..devices.deck import deck_icons
from ..devices.deck import deck_view
from ..devices.deck import dictation
from ..devices.deck import wallpaper
from . import fanhold
from ..devices.deck import key_icons
from ..devices import monitor as monitormod
from ..devices.deck import shortcuts
from ..devices import galleon
from ..devices import lt100
from ..devices import mm700
from ..devices import nightsword
from ..devices.deck import numpad
from ..devices.deck import panel
from ..themes import rig
from ..devices import st100
from ..devices.deck import theme_page
from . import timewarp
from ..devices.deck import tornado_show
from ..devices.deck import warp_page
from ..themes.anims import DECK_KEYS, KeyPainter, smoothstep, travel
from ..map.linkmap import FAN_LEDS, LEDS, STRAND_LEN, palette
from .stage import Stage
from .stretch import nearest

FPS = 36                 # a PC with lights of this loop and none of the twelve fans: see module docstring
PACED_FPS = 95           # a PC with the twelve fans: just under the hub's ~100
IDLE_FPS = 4             # a PC with none of this loop's lights: it only says what is played, at a beat's pace (run)
MAX_FPS = 120            # limit for a fixed --fps
LCD_HZ = 18              # LCD JPEG rate, on its own clock; the keys go every frame
RING_HZ = 30             # dial rings, on their own clock and worker: 8 paced writes take ~27 ms
MOUSE_HZ = 40            # the fewest frames a second the mouse is sent: it takes every Nth fan frame (mouse_every)
PAD_HZ = 40              # mousepad rate, on its own clock: what the pad takes (mm700.py)
TOWERS_HZ = 30           # light towers' rate, on their own clock: a frame takes ~22 ms to write (lt100.py)
LCD_LEAD_S = 0.05        # draw LCD frames this far ahead of the fans' t. On its own worker a
                         # screen is fully sent ~24 ms after it is due and stays ~56 ms (18 Hz),
                         # so 0.05 centres it on the fans (tools/synctest); 0 = no lead
RECONNECT_S = 5.0        # re-probe interval for absent devices
FADE_S = 1.2             # the fans crossfade this long when the scene changes,
DESK_FADE_S = 0.8        # each desk light this long, starting this long after the theme key:
SWITCH_DELAYS = {'deck': 0.0, 'rings': 0.06, 'kb': 0.1, 'mouse': 0.15, 'pad': 0.25, 'towers': 0.5, 'stand': 1.0}
SWITCH_MPS = 1.6         # m/s: the switch reaching each fan from the deck (anims.travel)
SWITCH_KEYS_PER_S = 120  # deck key changes a second at most while a switch fades them
KEY_HEAL_S = 0.1         # one unchanged deck key colour is re-sent this often

_ZERO = (0.0, 0.0, 0.0)
_NO_FANS = frozenset()
TWO_PI = 2 * math.pi


# -- color packing -----------------------------------------------------------

def pack_colors(colors, k, stride=3, prefix=b""):
    """Scale float (r, g, b) tuples by k, limit hue-preservingly (an
    overdriven color scales down instead of clipping per channel, which
    would bleach it toward white), and pack to bytes, `stride` bytes per
    LED (3 = RGB, as the fans' hub takes them; 4 = RGBx for the light socket). One
    pass, no intermediates.

    At full brightness (k 1, and every light while Time Warp is
    on) nothing is multiplied, as r * 1.0 is r, and the limit is looked at
    only for an LED with a channel over 255 (the most of r, g, b is over 255
    only then): the same bytes, about a fifth sooner."""
    n = len(prefix)
    out = bytearray(n + stride * len(colors))
    out[:n] = prefix
    if k == 1.0:
        whole = int
        for r, g, b in colors:
            if r > 255.0 or g > 255.0 or b > 255.0:
                m = r if r > g else g
                if b > m:
                    m = b
                if m > 255.0:
                    s = 255.0 / m
                    r *= s
                    g *= s
                    b *= s
            if r > 0.0:
                out[n] = whole(r)
            if g > 0.0:
                out[n + 1] = whole(g)
            if b > 0.0:
                out[n + 2] = whole(b)
            n += stride
        return bytes(out)
    for r, g, b in colors:
        r *= k
        g *= k
        b *= k
        m = r if r > g else g
        if b > m:
            m = b
        if m > 255.0:
            s = 255.0 / m
            r *= s
            g *= s
            b *= s
        if r > 0.0:
            out[n] = int(r)
        if g > 0.0:
            out[n + 1] = int(g)
        if b > 0.0:
            out[n + 2] = int(b)
        n += stride
    return bytes(out)


def clamp_colors(colors, k):
    """Same limit as pack_colors, as int tuples (for the deck's few keys)."""
    p = pack_colors(colors, k)
    return [(p[i], p[i + 1], p[i + 2]) for i in range(0, len(p), 3)]


# -- viewer push stream ------------------------------------------------------

class FramePayloads(tuple):
    """The bytes one engine frame sent to each fast light (None: not sent)."""
    __slots__ = ()

    def __new__(cls, hub, keyboard, deck_keys, mouse, stand=None, pad=None, towers=None):
        return super().__new__(cls, (hub, keyboard, deck_keys, mouse, stand, pad, towers))


_SPANS = fanhold.SPANS          # each fan's run of the strand: (first LED, past its last)
# ... and of the hub's payload, three bytes a light: (first byte, past its last), by the light's name
_FAN_BYTES = {f'fan-{ch}': (3 * a, 3 * b) for ch, (a, b) in _SPANS.items()}


def light_frame(lights, payloads, telemetry):
    """One engine frame as (availability mask, RGB bytes) for `lights`
    ((id, led_count), ... in /v1/lighting order): fans, keyboard, deck keys,
    mouse, headset stand, mousepad and light towers as the engine last sent them (the
    mouse, pad and towers keep their last frame between ticks); the strip, RAM and the deck's rings
    and LCD from their own workers' latest outputs. Availability follows the
    recorded outputs, as /v1/lighting does. Runs on the reader's thread."""
    hub, keyboard, deck_keys, mouse, stand, pad, towers = payloads
    outputs = telemetry.light_outputs([device for device, _ in lights])
    mask, pixels = bytearray((len(lights) + 7) // 8), bytearray()
    for i, ((device, count), (ok, recorded)) in enumerate(zip(lights, outputs)):
        data = None
        if device in _FAN_BYTES:
            data = hub[slice(*_FAN_BYTES[device])] if hub else None
        elif device == 'keyboard':
            data = keyboard
        elif device == 'deck-keys':
            data = bytes(chain.from_iterable(deck_keys)) if deck_keys else None
        elif device == 'mouse':
            data = mouse
        elif device == 'headset-stand':
            data = stand
        elif device == 'mousepad':
            data = pad
        elif device == 'light-towers':
            data = towers
        elif recorded is not None and len(recorded) == count:
            data = bytes(chain.from_iterable(recorded))
        if ok and data is not None and len(data) == 3 * count:
            mask[i // 8] |= 1 << (i % 8)
            pixels += data
        else:
            pixels += bytes(3 * count)
    return bytes(mask), bytes(pixels)


# -- frame -------------------------------------------------------------------

class Frame:
    """What a scene paints, as float (r, g, b) tuples at full brightness:
    the 328-LED hub strand (buf, indexed by Led.i), the keyboard (kb, in
    packet order), the deck's 12 keys (row*3+col), the mouse's 4 LEDs
    (nightsword.FRONT ... REAR), the headset stand's 9 (st100.BACK ...
    BACK_LEFT, the logo at st100.LOGO), the mousepad's 3 (mm700.EDGE,
    RIGHT, LOGO), the light towers' 54 (lt100.py: each tower's foot, then its
    strip from the bottom up, the first tower's first) and the deck's dial rings (rings: the left knob's 4, then the
    right's, each at deck.RING_ANGLE). Reused every frame. dials is not a light:
    the two knobs (controls.Dial), stepped once a frame before the scene draws,
    so render() can answer a turn or a press too (empty when a test or tool
    does not set it); clear() keeps it. warp is each fan's Time Warp by channel
    (timewarp.frozen(), timewarp.turning()): a fan left out is not in it, and
    clear() empties it, so a scene says it again every frame. show is not a light
    either: the show time of this frame, in seconds on the clock every machine
    shares (beat.EPOCH, beat.ShowClock), which a scene written the timetable way
    takes its colours from so that a machine following the beat shows the same
    moment (docs/MULTI_MACHINE.md); the engine sets it before every render, and it
    is the frame's own `t` where there is no such clock (a test, a tool)."""
    __slots__ = ("buf", "kb", "deck_keys", "mouse", "stand", "pad", "towers", "rings", "dials", "warp", "show")

    def __init__(self):
        self.buf = [_ZERO] * STRAND_LEN
        self.kb = [_ZERO] * galleon.LED_COUNT
        self.deck_keys = [_ZERO] * deckmod.KEYS
        self.mouse = [_ZERO] * nightsword.LED_COUNT
        self.stand = [_ZERO] * st100.LED_COUNT
        self.pad = [_ZERO] * mm700.LED_COUNT
        self.towers = [_ZERO] * lt100.LED_COUNT
        self.rings = [_ZERO] * RING_LEDS
        self.dials = ()
        self.warp = {}
        self.show = 0.0

    def clear(self):
        self.warp.clear()
        self.buf[:] = _ZERO_BUF
        self.kb[:] = _ZERO_KB
        self.deck_keys[:] = _ZERO_KEYS
        self.mouse[:] = _ZERO_MOUSE
        self.stand[:] = _ZERO_STAND
        self.pad[:] = _ZERO_PAD
        self.towers[:] = _ZERO_TOWERS
        self.rings[:] = _ZERO_RINGS


_ZERO_BUF = [_ZERO] * STRAND_LEN
_ZERO_KB = [_ZERO] * galleon.LED_COUNT
_ZERO_KEYS = [_ZERO] * deckmod.KEYS
_ZERO_MOUSE = [_ZERO] * nightsword.LED_COUNT
_ZERO_STAND = [_ZERO] * st100.LED_COUNT
_ZERO_PAD = [_ZERO] * mm700.LED_COUNT
_ZERO_TOWERS = [_ZERO] * lt100.LED_COUNT
RING_LEDS = 2 * deckmod.RING_STEPS
_ZERO_RINGS = [_ZERO] * RING_LEDS
_KB_KEYS = [(galleon.KEY_INDEX[n], x, y) for n, (x, y) in galleon.KEY_POS.items()
            if n in galleon.KEY_INDEX]
# the top light bar: seven blocks across the keyboard's whole width (firmware
# 2; galleon.BAR_SLOTS). They take the wash a row above the F keys, the top of
# the fade.
_KB_KEYS += [(slot, galleon.KB_WIDTH * (i + 0.5) / len(galleon.BAR_SLOTS), -0.5)
             for i, slot in enumerate(galleon.BAR_SLOTS)]


def default_kb(frame, t, dt, pal=palette):
    """Keyboard wash for scenes that don't draw on it: the theme's drip fade
    laid over the board top-to-bottom (same palette as the fans' y-fade),
    with a slow horizontal shimmer so it visibly belongs to the engine.
    pal is the scene's own palette when it has one."""
    kb = frame.kb
    for i, x, y in _KB_KEYS:
        kb[i] = pal(y / galleon.KB_HEIGHT + 0.08 * math.sin(t * 0.6 + x * 0.45))


def default_deck(frame, t, dt, pal=palette):
    """Deck key wash: keys pick their color from the theme fade by row, with
    the keyboard's shimmer (the LCD's band is default_lcd, on the deck thread)."""
    keys = frame.deck_keys
    for k in range(deckmod.KEYS):
        row, col = divmod(k, deckmod.COLS)
        keys[k] = pal(0.35 + 0.16 * row + 0.05 * math.sin(t * 0.6 + col * 0.9))


def default_mouse(frame, t, dt, pal=palette):
    """Mouse wash for scenes that don't draw on it: the theme fade from the
    front of the mouse to the back, with the keyboard's slow shimmer."""
    mouse = frame.mouse
    for i, y in enumerate(nightsword.POS):
        mouse[i] = pal(0.1 + 0.8 * y + 0.08 * math.sin(t * 0.6 + 3.0 * y))


def default_stand(frame, t, dt, pal=palette):
    """Headset stand wash for scenes that don't draw on it: the theme fade
    round the base band, turning slowly, with the logo at the fade's far end."""
    stand = frame.stand
    for led in st100.BAND:
        stand[led] = pal(0.1 + 0.8 * (0.5 + 0.5 * math.cos(TWO_PI * (st100.ANGLE[led] - 0.04 * t))))
    stand[st100.LOGO] = pal(0.9 + 0.08 * math.sin(t * 0.6))


def default_pad(frame, t, dt, pal=palette):
    """Mousepad wash for scenes that don't draw on it: the theme fade from the
    long edge to the logo, with the keyboard's slow shimmer."""
    pad = frame.pad
    for i, y in ((mm700.EDGE, 0.15), (mm700.RIGHT, 0.55), (mm700.LOGO, 0.9)):
        pad[i] = pal(y + 0.08 * math.sin(t * 0.6 + 3.0 * y))


# Where each light of a tower is in the theme's fade: the foot's band at the fade's
# low end, then the strip from its foot (0.1) to its top (0.9). Both towers alike.
_TOWER_FADE = (0.1,) + tuple(0.1 + 0.8 * step / (len(lt100.STRIP) - 1) for step in range(len(lt100.STRIP)))
FOOT_SOFT = 0.6         # the foot's band glows down onto the desk: a little softer than the strip


def default_towers(frame, t, dt, pal=palette):
    """Light towers' wash for scenes that don't draw on them: a filler until a theme
    does. The theme's fade up each tower, the foot's band at its low end and a little
    softer, and the keyboard's shimmer made half as wide and two and a half times
    slower, the whole tower at once: two tall towers in view are seen, not watched."""
    towers = frame.towers
    drift = 0.04 * math.sin(t * 0.25)
    for first in range(0, lt100.LED_COUNT, lt100.PER_TOWER):
        for i, x in enumerate(_TOWER_FADE):
            towers[first + i] = pal(x + drift)
        r, g, b = towers[first + lt100.BASE]
        towers[first + lt100.BASE] = (FOOT_SOFT * r, FOOT_SOFT * g, FOOT_SOFT * b)


def default_rings(frame, t, dt, dials, pal=palette):
    """Dial rings for scenes that don't draw on them: the theme fade round each
    ring, the left one turning slowly anticlockwise, the right one clockwise
    with the fans' duty. A turn brings the fade's far end round under the
    finger; a press flashes the ring."""
    rings = frame.rings
    hi = pal(1.0)
    hi = tuple(c + (255.0 - c) * 0.25 for c in hi)
    for e, dial in enumerate(dials):
        flow = -0.05 * t if e == 0 else 0.3 * dial.whirl
        flash = (1.0 - dial.pressed / 0.6) ** 2 if dial.pressed is not None and dial.pressed < 0.6 else 0.0
        for j, a in enumerate(deckmod.RING_ANGLE):
            r, g, b = pal(0.1 + 0.8 * (0.5 + 0.5 * math.cos(TWO_PI * (a - flow))))
            head, trail = dial.ride(a)
            w = max(head, 0.7 * trail, 0.8 * flash)
            rings[4 * e + j] = (r + (hi[0] - r) * w, g + (hi[1] - g) * w, b + (hi[2] - b) * w)


def default_lcd(t, k=1.0, pal=palette):
    """The original wash, interpolated once per row before repeating columns."""
    col = Image.new("RGB", (1, 64))
    px = col.load()
    shimmer = 0.04 * math.sin(t * 0.6)
    for i in range(64):
        px[0, i] = tuple(int(c) for c in pal(0.12 + 0.2 * i / 63 + shimmer))
    col = col.resize((1, deckmod.LCD_H), Image.BILINEAR)
    col = deck_icons._scaled(col, k)        # int(v * k) a channel, its table made once per k
    return nearest(col, (deckmod.LCD_W, deckmod.LCD_H))


def crossfade(frame, old, t, dt, p):
    """Mix the outgoing scene (still animating) under the new one already in
    frame.buf, p going 0 -> 1 over FADE_S: one number for every LED, or one
    for each LED (by Led.i), held to 0..1 (all old before, all new after).
    Returns the old scene's own colors."""
    new = frame.buf[:]
    frame.buf[:] = _ZERO_BUF
    old.render(frame, t, dt)
    mine = frame.buf[:]
    if not isinstance(p, (int, float)):
        if len(p) != len(new):
            raise ValueError(f"crossfade: {len(p)} p for {len(new)} LEDs")
        out = []
        for a, b, x in zip(mine, new, p):
            if x <= 0.0:
                out.append(a)
            elif x >= 1.0:
                out.append(b)
            else:
                x = x * x * (3 - 2 * x)
                y = 1.0 - x
                out.append((a[0] * y + b[0] * x, a[1] * y + b[1] * x, a[2] * y + b[2] * x))
        frame.buf[:] = out
        return mine
    p = min(1.0, max(0.0, p))           # one number is held to 0..1 too, as the docstring says
    p = p * p * (3 - 2 * p)
    q = 1.0 - p
    frame.buf[:] = [(a[0] * q + b[0] * p, a[1] * q + b[1] * p, a[2] * q + b[2] * p)
                    for a, b in zip(mine, new)]
    return mine


# the desk lights in the order run() draws them: (light, its Frame list, the wash
# a scene that does not draw it gets). The keyboard alone is drawn only when
# something reads it: the keyboard itself, or the report every 0.25 s, the only
# reader while it is unplugged or on its onboard lighting. So render_kb, unlike
# the others, is not called every frame
DESK_LIGHTS = (('kb', 'kb', default_kb), ('mouse', 'mouse', default_mouse),
               ('stand', 'stand', default_stand), ('pad', 'pad', default_pad), ('towers', 'towers', default_towers),
               ('rings', 'rings', default_rings), ('deck', 'deck_keys', default_deck))
_DESK_SLOT = {name: slot for name, slot, _ in DESK_LIGHTS}


def desk_hooks(scene):
    """{light: hook} for the desk lights: the scene's own render_<light>, or the
    wash in its palette."""
    wash = getattr(scene, 'palette', palette)
    return {name: getattr(scene, 'render_' + name, None) or partial(default, pal=wash)
            for name, _, default in DESK_LIGHTS}


# each of a frame's lists as clear() leaves it, by its name in Frame
_CLEAR = {'buf': _ZERO_BUF, 'kb': _ZERO_KB, 'deck_keys': _ZERO_KEYS, 'mouse': _ZERO_MOUSE,
          'stand': _ZERO_STAND, 'pad': _ZERO_PAD, 'towers': _ZERO_TOWERS, 'rings': _ZERO_RINGS}
_DESK_COUNT = {name: len(_CLEAR[slot]) for name, slot in _DESK_SLOT.items()}
_LAST_DESK = DESK_LIGHTS[-1][0]     # the deck's: run() asks it last in every frame
_finite = math.isfinite


def lights_sound(lights, count):
    """True when `lights` is what the engine can send for a light: a list of `count`
    colours, each three numbers, all of them finite. Anything else from a new look on
    trial is its failure (Guarded). Let through, a colour that is None, a complex number
    or four numbers stops the app where it is packed or reported, outside the guard; a
    list of the wrong length stops it too, or sends a device a frame of the wrong size;
    NaN or an infinity leaves a light dark. It takes about 17 us for the fans' 328 lights
    (measured on one PC), only while a new look is on trial."""
    if type(lights) is not list or len(lights) != count:
        return False
    try:
        for r, g, b in lights:
            if not (_finite(r) and _finite(g) and _finite(b)):
                return False
    except Exception:                       # no colour of three, no number, a number too big to be one
        return False
    return True


def _unsound(lights, count):
    """What lights_sound() found wrong with `lights`, in a few words, for the record."""
    if type(lights) is not list:
        return f'a {type(lights).__name__}, not a list of lights'
    if len(lights) != count:
        return f'{len(lights)} lights for {count}'
    for i, colour in enumerate(lights):
        if not lights_sound([colour], 1):
            return f'{repr(colour)[:60]} for light {i}'
    return 'nothing wrong'


def _warp_sound(warp):
    """True when `warp` is what Frame.warp may hold: nothing, or {fan of the hub: a
    setting timewarp.valid() takes}."""
    return type(warp) is dict and (not warp or all(ch in FAN_LEDS and timewarp.valid(setting)
                                                   for ch, setting in warp.items()))


def _clear(frame):
    """frame.clear(), whatever a failed look made of the frame's lists and its Time Warp
    (one cut short, or put back as something else)."""
    for slot in _CLEAR:
        if type(getattr(frame, slot)) is not list:
            setattr(frame, slot, [])
    if type(frame.warp) is not dict:
        frame.warp = {}
    frame.clear()


class CaseLights(namedtuple('CaseLights', 'strip ram board weight theme', defaults=(None,))):
    """The latest trial colours under the workers' own overrides. Take a
    copy while still in the guard. No worker calls into a theme."""
    __slots__ = ()

    @classmethod
    def picture(cls, rows):
        strip, (near, far), board = rows

        def checked(row, count):
            if not lights_sound(row, count):
                raise ValueError(f'bad case light: {_unsound(row, count)}')
            return tuple(clamp_colors(row, 1.))

        return cls(checked(strip, 64), (checked(near, 5), checked(far, 5)), checked(board, 3), 1.)

    def between(self, before, age):
        """Two trials paint their own cases. Crossfade the moving lights
        as the fans turn. The board takes one programme, never a stream
        of intermediate colours that would keep restarting the chip."""
        if age >= FADE_S:
            return self
        mix = self._replace(weight=smoothstep(age / FADE_S))
        return self._replace(strip=tuple(mix.over(before.strip, self.strip)),
                             ram=tuple(tuple(mix.over(a, b)) for a, b in zip(before.ram, self.ram)))

    def over(self, base, colours):
        if self.weight == 1.:
            return list(colours)
        return [tuple(a + self.weight * (b - a) for a, b in zip(old, new))
                for old, new in zip(base, colours)]


class Guarded:
    """A theme's new look on trial (rig.py), with the kept theme behind it. It
    is a scene like any other to the engine. The first time anything of the new one
    fails, the kept theme takes its place in that same frame and stays; `failed` then
    says why, and `fail` (rig.Trial.fail) is told at once, so that the new one is not
    tried again, after a restart neither. Failing is any of: its fans' render or one
    desk light's raising, or drawing what the engine cannot send (lights_sound; a Time
    Warp that no fan of the hub can be asked); its palette, which the deck's own thread
    asks for the screen's wash (`palette`), raising or giving no colour; and, made by
    trial_scene, `error`: its file not loading, or the look not being made. It is the
    same while a switch fades it out. The kept theme's own faults are not hidden: they
    are whatever they were before there was a trial."""

    def __init__(self, scene, kept, name, fail=None, error=None):
        self._kept, self._name, self._fail, self.failed = kept, name, fail, None
        self._kept_wash = getattr(kept, 'palette', palette)     # the kept theme's own, before it is made
        self._later = None          # its palette's failure on the deck's thread, put down at the next frame
        if error is None:
            self._take(scene, True)
        else:
            self._fall(error)

    def _take(self, scene, new=False):
        self.scene, self._hooks = scene, desk_hooks(scene)
        self.case_lights = None
        self._wash = (getattr(scene, 'palette', palette), new)     # one tuple: the deck's thread reads it whole

    def _fall(self, error):
        self.failed = repr(error)
        print(f"theme {self._name}: its new look failed ({error!r}) — showing the kept one", flush=True)
        if self._fail is not None:          # written down before the kept theme is made: a fault of that one is its own
            self._fail(self._name, self.failed)
        self._take(self._kept())

    def __getattr__(self, name):            # whatever else a scene carries
        scene = self.__dict__.get('scene')
        if scene is None:
            raise AttributeError(name)
        return getattr(scene, name)

    def palette(self, at):
        """The theme's colour at `at` for the deck's screen: run() hands this to the deck's
        own thread as the wash (default_lcd). The new look's while it stands, the kept
        theme's once it has failed, so nothing of a failed look runs on after it. A new
        look's palette that raises, or gives what is not a colour, has failed: the kept
        theme's colour shows at once, and the engine's thread puts the failure down at its
        next frame (render)."""
        wash, new = self._wash
        if new:
            try:
                colour = wash(at)
                if lights_sound([colour], 1):
                    return colour
                raise ValueError(f'its palette gave {repr(colour)[:60]} at {at!r}')
            except Exception as error:
                self._later = error
            wash = self._kept_wash
        return wash(at)

    def render(self, frame, t, dt):
        if self.failed is None:
            try:
                if self._later is not None:
                    raise self._later
                self.scene.render(frame, t, dt)
                case = getattr(self.scene, 'render_case', None)
                if case is not None:
                    self.case_lights = CaseLights.picture(case(frame.show))._replace(theme=self._name)
                if not lights_sound(frame.buf, STRAND_LEN):
                    raise ValueError(f'its fans drew {_unsound(frame.buf, STRAND_LEN)}')
                if not _warp_sound(frame.warp):
                    raise ValueError(f'its fans asked a Time Warp no fan can be sent: {repr(frame.warp)[:80]}')
                return
            except Exception as error:
                self._fall(error)
                _clear(frame)
        self.scene.render(frame, t, dt)

    def chosen_again(self):
        """run() brought this scene back: its theme was chosen again while it still faded
        out (Switch.still). The look is told, if it wants to be (a scene's own
        chosen_again), inside the guard like everything else of it."""
        if self.failed is None:
            try:
                told = getattr(self.scene, 'chosen_again', None)
                if told is not None:
                    told()
            except Exception as error:
                self._fall(error)

    def case_between(self, show, share):
        """A PC with no fast lights can still have a strip or sticks.
        Draw only those in the gaps between its four frames a second."""
        try:
            self.case_lights = CaseLights.picture(self.scene.render_case(show))._replace(theme=self._name)
            return self.case_lights._replace(weight=smoothstep(share))
        except Exception as error:
            self._fall(error)
            return None

    def _desk(self, name, frame, t, dt, *args):
        if self.failed is None:
            slot = _DESK_SLOT[name]
            try:
                self._hooks[name](frame, t, dt, *args)
                if not lights_sound(getattr(frame, slot), _DESK_COUNT[name]):
                    raise ValueError(f'its {name} drew {_unsound(getattr(frame, slot), _DESK_COUNT[name])}')
                if name == _LAST_DESK:
                    # the frame's last hook: every list once more, for a hook may write into
                    # another light's list after that one was checked (and the report reads them all)
                    for other, zero in _CLEAR.items():
                        if not lights_sound(getattr(frame, other), len(zero)):
                            raise ValueError(f'its {other} held {_unsound(getattr(frame, other), len(zero))} at the end of a frame')
                    if not _warp_sound(frame.warp):
                        raise ValueError(f'it asked a Time Warp no fan can be sent: {repr(frame.warp)[:80]}')
                return
            except Exception as error:
                self._fall(error)
                # the kept theme draws a frame before its desk lights are asked, as in every
                # frame of run() (a fresh firefly's keyboard needs the clock its render sets);
                # this light starts from dark, as clear() leaves it, and so does any other list
                # the new look left what the engine cannot send
                first = Frame()
                first.dials, first.show = frame.dials, frame.show
                self.scene.render(first, t, dt)
                for other, zero in _CLEAR.items():
                    lights = getattr(frame, other)
                    if other == slot or not lights_sound(lights, len(zero)):
                        if type(lights) is list:
                            lights[:] = zero
                        else:
                            setattr(frame, other, list(zero))
                if not _warp_sound(frame.warp):
                    frame.warp = {}
        self._hooks[name](frame, t, dt, *args)


for _light, _, _ in DESK_LIGHTS:            # render_kb, render_mouse, ...: each desk light's hook, guarded the same way
    setattr(Guarded, 'render_' + _light, partialmethod(Guarded._desk, _light))


def scene_key(name, fresh, kept):
    """What run() knows a scene by while a switch fades it out (Switch.still): its theme,
    which of its two looks (fresh: the new one, on trial), and what a scene of it would be
    made from now: `kept`, or the new look's class. So a new look whose file was read again
    since (rig.scene_class, after the trial turned the theme new) is no scene that was left:
    the changed file is tried. None, which no scene is known by, where that file does not
    load."""
    if not fresh:
        return name, False, kept
    try:
        return name, True, rig.scene_class(name)
    except Exception:
        return None


def trial_scene(name, kept, fail=None):
    """The scene for a theme that is on trial: its new look, guarded, or the kept one when
    it has none. A new look whose file does not load, or that cannot even be made, has
    failed as surely as one that fails as it plays: the kept one shows, guarded, and
    `fail` (rig.Trial.fail) is told why at once."""
    try:
        made = rig.scene_class(name)
        scene = None if made is None else made()
    except Exception as error:
        return Guarded(None, kept, name, fail, error)
    return kept() if made is None else Guarded(scene, kept, name, fail)


# s after the theme key that the switch reaches each fan: from the deck at
# SWITCH_MPS, so the rear fans turn first (0.41 s) and the front column last
# (0.69 s); the stand, in front of the case, follows at 1 s. The desk lights go
# by nearness to the deck as well: its rings (90 mm away, 0.06 s at SWITCH_MPS),
# then the keyboard it is built into (0.1 s, no later than the mouse 166 mm away
# would be at SWITCH_MPS), then the mouse (0.15) and the pad (0.25)
FAN_DELAY = {ch: travel('keys', ch) / SWITCH_MPS for ch in FAN_LEDS}
_DELAY_AT = {led.i: FAN_DELAY[led.ch] for led in LEDS}
_LED_DELAY = [_DELAY_AT.get(i, 0.0) for i in range(STRAND_LEN)]   # by Led.i, as crossfade takes it
SWITCH_S = max(max(FAN_DELAY.values()) + FADE_S, max(SWITCH_DELAYS.values()) + DESK_FADE_S)
# each fan's LEDs are one run of the strand, all at its delay: (first, past the
# last, the delay), in strand order. So a switch has one share a fan (Switch.fans)
_FADE_RUNS = tuple((leds[0].i, leds[0].i + len(leds), FAN_DELAY[ch])
                  for ch, leds in sorted(FAN_LEDS.items(), key=lambda item: item[1][0].i))
assert [d for a, b, d in _FADE_RUNS for _ in range(a, b)] == _LED_DELAY
assert [i for a, b, _ in _FADE_RUNS for i in range(a, b)] == list(range(STRAND_LEN))


def _share(shares, lights, share):
    """`share` more of `lights` in shares, a list of [a scene's lights, its share of a light]."""
    for entry in shares:
        if entry[0] is lights:
            entry[1] += share
            return
    shares.append([lights, share])


def _mix(shares, a, b):
    """Lights a to b as `shares` mix them, colour by colour. Two scenes are the old one
    under the new one, as crossfade mixes them (old * its share + new * its share)."""
    (q, x), (p, y) = shares[0], shares[1]
    out = [(m[0] * y + n[0] * x, m[1] * y + n[1] * x, m[2] * y + n[2] * x) for m, n in zip(p[a:b], q[a:b])]
    for lights, w in shares[2:]:
        out = [(c[0] + m[0] * w, c[1] + m[1] * w, c[2] + m[2] * w) for c, m in zip(out, lights[a:b])]
    return out


class _Left:
    """A scene a switch left, which goes on drawing while that switch fades: its desk
    hooks, when it was left, what run() knows it by (key), and a frame of its own, which
    holds its fans and its desk lights as it draws them alone, as its hooks would find
    them if it were the one shown."""
    __slots__ = ('scene', 'hooks', 'at', 'key', 'own')

    def __init__(self, scene, hooks, at, key, own):
        self.scene, self.hooks, self.at, self.key, self.own = scene, hooks, at, key, own


class Switch:
    """A theme switch rolling out from the key that was pressed. The outgoing
    scene keeps animating under the new one, and each light turns over in its
    own time: the deck first, then its rings, the keyboard it is built into,
    the mouse and the pad beside it, the fans from the rear to the front, the
    headset stand in front of the case last. Both scenes read the same stepped
    knobs. The deck keys fade through a KeyPainter, so a switch never asks the
    deck for more key writes than a theme may (at most 2 keys a frame). The old
    scene's desk lights are drawn again only while they fade, into a frame of
    its own that also holds its fans as its hooks would find them (_desk).

    A key pressed while the switch before (prev) still fades leaves that
    switch running under the scene being left, so every light goes on from
    what it shows: the stand, still all the first scene for 1 s, fades from
    it, not from the second. However many presses still fade, each scene that
    still shows is drawn once a frame, and a light is each scene's share of it:
    the newest press takes its share of the light, the press before it its
    share of what is left, and so on down (_shares), which is the same light
    as fading each press over the mix under it. So a frame costs what the
    scenes that show cost, not what the presses were.

    new: the scene now shown, and key: what run() calls the scene being left.
    A scene that is shown and also still fading out under an earlier press (a
    theme chosen again before it was gone: run() brings that scene back,
    still()) is one scene, drawn once."""

    def __init__(self, old, hooks, now, prev=None, new=None, key=None):
        left = [] if prev is None else [was for was in prev.left if now - was.at < SWITCH_S]
        self.leaving = bool(left)       # the switch before still fades
        own = next((was.own for was in left if was.scene is old), None)
        left.append(_Left(old, hooks, now, key, Frame() if own is None else own))
        self.left = left                # the scenes left and still fading, the oldest first
        self.old, self.hooks, self.t0, self.new = old, hooks, now, new
        self.keys = prev.keys if self.leaving else None    # the deck keys' painter while they fade
        self.drawn = {}                 # this frame: a scene (by id) -> its own fans (fans)

    def over(self, now):
        return now - self.t0 >= SWITCH_S

    def still(self, key, now):
        """The scene run() called `key`, while it still fades out under this switch
        (None once it is gone, or for no key): chosen again, it is that scene that
        comes back, as it stands, and no second one is made beside it."""
        if key is not None:
            for was in reversed(self.left):
                if was.key == key and now - was.at < SWITCH_S:
                    return was.scene
        return None

    def _shares(self, now, delay, fade, top, under, count=None):
        """What shows on a light that a press reaches `delay` s after its key and that
        fades over `fade` s: [[a scene's lights, its share]], the shares adding up to
        one. top: the lights of the scene on top; under(i): those of left[i]'s scene,
        asked for each scene that can still show under it, the last left first, and
        for none under a press that has the light whole. count: only the first so many
        of the scenes left are under it (all of them, under the scene now shown)."""
        left = self.left
        shares, rest = [], 1.0
        for i in range((len(left) if count is None else count) - 1, -1, -1):
            x = (now - left[i].at - delay) / fade
            if x >= 1.0:
                break
            if x > 0.0:
                x = x * x * (3 - 2 * x)
                _share(shares, top, rest * x)
                rest *= 1.0 - x
            top = under(i)
        _share(shares, top, rest)
        return shares

    def _fans(self, now, top, buf, count=None):
        """Into buf, which holds `top` already (the fans of the scene on top): the fans
        as the scenes under it leave them, one share a fan (_FADE_RUNS)."""
        left, drawn = self.left, self.drawn

        def under(i):
            return drawn[id(left[i].scene)]
        for a, b, d in _FADE_RUNS:
            shares = self._shares(now, d, FADE_S, top, under, count)
            if len(shares) > 1:
                buf[a:b] = _mix(shares, a, b)
            elif shares[0][0] is not top:
                buf[a:b] = shares[0][0][a:b]

    def fans(self, frame, t, dt, now):
        """After the new scene's render(): its fans over those of the scenes being
        left. Each of those draws its own fans first, once, into its own frame (the
        last left first), with the knobs and the show time of this frame; a Time Warp
        it asks there is asked of nobody: only the scene shown asks one. Then each fan
        is the scenes' shares of it."""
        left = self.left
        while len(left) > 1 and now - left[0].at >= SWITCH_S:
            del left[0]                 # its press has every light whole: nothing of it shows
        new = frame.buf[:]
        drawn = self.drawn = {}         # this frame: a scene (by id) -> its own fans
        if self.new is not None:
            drawn[id(self.new)] = new
        for was in reversed(left):
            if id(was.scene) not in drawn:
                own = was.own
                _clear(own)             # whatever a look on trial left of it (a hook asked after its last check)
                own.dials, own.show = frame.dials, frame.show
                was.scene.render(own, t, dt)
                drawn[id(was.scene)] = own.buf
        self._fans(now, new, frame.buf)

    def _desk(self, i, name, slot, frame, t, dt, now, args, seen):
        """Desk light `name` as left[i]'s scene draws it this frame: by its own hook
        into its own frame, once; the frame's own list where that scene is the one
        shown (its hook has just drawn it there). A hook may read the fans from its
        frame, and while its scene was shown they were the fans as they showed, the
        scene's own over what was still fading out under it. They are that still: its
        own over the scenes left before it, as if no key had been pressed since, so
        what such a hook draws does not jump as its scene is left. The other desk
        lights in that frame are the scene's own alone, those it has drawn this frame."""
        was = self.left[i]
        lights = seen.get(id(was.scene))
        if lights is None:
            if was.scene is self.new:
                lights = getattr(frame, slot)
            else:
                own = was.own
                if i and own.buf is self.drawn.get(id(was.scene)):      # not yet this frame
                    own.buf = own.buf[:]
                    self._fans(now, self.drawn[id(was.scene)], own.buf, i)
                if type(getattr(own, slot)) is list:
                    getattr(own, slot)[:] = _CLEAR[slot]
                else:                   # a look on trial left it as something else, after its last check
                    setattr(own, slot, list(_CLEAR[slot]))
                own.dials, own.show = frame.dials, frame.show
                was.hooks[name](own, t, dt, *args)
                lights = getattr(own, slot)
            seen[id(was.scene)] = lights
        return lights

    def light(self, frame, name, t, dt, now, *args):
        """After the new scene has drawn desk light `name` (SWITCH_DELAYS):
        draw it again with the hook of each scene that still shows on it (args:
        the knobs, for the rings) and mix them under the new."""
        if name == 'deck':
            self._deck(frame, t, dt, now)
            return
        delay = SWITCH_DELAYS[name]
        if (now - self.t0 - delay) / DESK_FADE_S >= 1.0:
            return
        slot, seen = _DESK_SLOT[name], {}
        new = getattr(frame, slot)
        shares = self._shares(now, delay, DESK_FADE_S, new,
                              lambda i: self._desk(i, name, slot, frame, t, dt, now, args, seen))
        if len(shares) > 1:
            new[:] = _mix(shares, 0, len(new))
        elif shares[0][0] is not new:
            new[:] = shares[0][0]

    def _deck(self, frame, t, dt, now):
        keys, seen = frame.deck_keys, {}
        fading = (now - self.t0 - SWITCH_DELAYS['deck']) / DESK_FADE_S < 1.0
        if fading:
            shares = self._shares(now, SWITCH_DELAYS['deck'], DESK_FADE_S, keys,
                                  lambda i: self._desk(i, 'deck', 'deck_keys', frame, t, dt, now, (), seen))
            if len(shares) > 1:
                mixed = _mix(shares, 0, len(keys))
                want = {k: mixed[k] for k in DECK_KEYS}
            else:
                want = {k: shares[0][0][k] for k in DECK_KEYS}
        elif self.keys is None:
            return
        else:                       # faded: the painter catches up with the new scene
            want = {k: keys[k] for k in DECK_KEYS}
        if self.keys is None:
            self.keys = KeyPainter(SWITCH_KEYS_PER_S)
        self.keys.show(frame, want, dt)
        if not fading and not self.keys.pending:
            self.keys = None


# -- devices -----------------------------------------------------------------

class Output(threading.Thread):
    """Latest-frame-wins worker for a slow device: the main loop drops each
    new payload into the slot, the worker sends whichever is current when
    it gets around to it. A failed send parks the error for the owner.

    The slot is a deque of one (a new payload pushes out the one not yet
    taken; None is no payload) and the wake-up a plain lock, held while
    nothing is pending: both in C, so a hand-over costs the frame loop about
    5 us instead of a Condition's 9, and the worker about 5 us less
    (measured on one PC)."""

    def __init__(self, name, send):
        super().__init__(name=name, daemon=True)
        self.send = send
        self.slot = deque(maxlen=1)
        self.pending = threading.Lock()     # released: something to look at
        self.pending.acquire()
        self.error = None
        self.last_sent = 0.0
        self.stopping = False
        self.start()

    def submit(self, payload):
        self.slot.append(payload)
        self._wake()

    def _wake(self):
        try:
            self.pending.release()
        except RuntimeError:                # already released: the worker will look
            pass

    def run(self):
        while True:
            self.pending.acquire()
            if self.stopping:
                return
            try:
                payload = self.slot.pop()
            except IndexError:              # its wake-up came with one already taken
                continue
            if payload is None:
                continue
            try:
                self.send(payload)
                self.last_sent = time.monotonic()
            except Exception as e:
                self.error = e
                return

    def stop(self):
        self.stopping = True
        self._wake()
        self.join()  # never close a USB fd while its writer is still using it


class Peripheral:
    """Hot-plug wrapper: `opener()` returns an object with send(payload) and
    close(restore). It is opened lazily on a helper thread (a keyboard init
    sleeps half a second — never on the frame thread), re-tried every
    RECONNECT_S while absent, and dropped (then re-tried) when a send fails.
    `reason` says why it is not running, for the API."""

    def __init__(self, name, opener):
        self.name, self.opener = name, opener
        self.dev = self.out = self.lcd_out = self.rings_out = None
        self.opening = None
        self.next_try = 0.0
        self.announced = False
        self.reason = None

    def poll(self, now, wanted=True):
        """(Re)open if due; True while the device is present. wanted=False
        hands an open device back to its onboard lighting and stops retrying."""
        for out in (self.out, self.lcd_out, self.rings_out):
            if out is not None and out.error is not None:
                print(f"{self.name} dropped: {out.error} — will retry", flush=True)
                self.reason = f"dropped: {out.error}"
                self.close(restore=False)
                break
        if not wanted:
            if self.dev is not None:
                self.close(restore=True)
            self.reason = "onboard lighting selected; the app leaves it alone"
            return False
        if self.dev is None and self.opening is None and now >= self.next_try:
            self.next_try = now + RECONNECT_S
            self.opening = threading.Thread(target=self._open, name=f"open-{self.name}",
                                            daemon=True)
            self.opening.start()
        return self.dev is not None

    def _open(self):
        try:
            dev = self.opener()
            self.out = Output(self.name, dev.send)
            if hasattr(dev, 'send_lcd'):    # its slow image stream runs beside the fast one
                self.lcd_out = Output(self.name + '-lcd', dev.send_lcd)
            if hasattr(dev, 'send_rings'):  # and its paced ring writes, so the keys never wait
                self.rings_out = Output(self.name + '-rings', dev.send_rings)
            self.dev = dev
            self.reason = None
        except OSError as e:
            self.reason = str(e)
            if not self.announced:
                print(f"{self.name}: absent ({e}) — retrying every "
                      f"{RECONNECT_S:.0f}s", flush=True)
            self.announced = True
        finally:
            self.opening = None

    def submit(self, payload):
        self.out.submit(payload)

    def submit_lcd(self, payload):
        self.lcd_out.submit(payload)

    def submit_rings(self, payload):
        self.rings_out.submit(payload)

    def healthy(self):
        return (self.out is not None and self.out.error is None
                and time.monotonic() - self.out.last_sent < 5)

    def close(self, restore):
        for out in (self.out, self.lcd_out, self.rings_out):
            if out is not None:
                out.stop()
        if self.dev is not None:
            try:
                self.dev.close(restore)
            except OSError as e:
                print(f"{self.name} restore failed: {e}", flush=True)
        self.dev = self.out = self.lcd_out = self.rings_out = None


class NotHere:
    """A device of a part this PC has not (parts.py), where run() would have its Hub or
    one of its Peripherals: never looked for, never opened, and nothing is sent to it."""
    opening = client = reason = None
    connections = 0

    def poll(self, now, wanted=True):
        return False

    def healthy(self):
        return False

    def close(self, restore):
        pass


class Keyboard:
    def __init__(self):
        self.kb = galleon.Galleon()
        try:
            self.kb.begin()
        except Exception:
            self.kb.close(restore=False)
            raise
        print(f"keyboard: GALLEON 100 SD on {self.kb.path} (fw {self.kb.firmware}, "
              f"{galleon.LED_COUNT} LEDs)", flush=True)

    def send(self, payload):
        self.kb.write_raw(payload)

    def close(self, restore):
        self.kb.close(restore=restore)      # restore = back to onboard profile


GLASS_PAGES = ('dictation', 'wallpaper')        # the pages that are one picture over the deck's whole glass


class Deck:
    def __init__(self, ctl, bank, screens=None, view=None, presses=None, wall_own=None, show=None):
        """bank: the keys' pictures (deck_icons.IconBank); screens: the themes'
        animated screens (backdrops.Bank), or None for the wash alone. Both
        outlive the deck, so one that drops and is reopened draws at once.
        view: the stills of what the keys and the screen show, for the case
        viewer (deck_view.DeckView, Telemetry.deck), or None. presses: the case
        viewer's presses on its drawn deck (deck_press.Presses), taken on this
        deck's input thread between its own, or None. wall_own: the folder of this PC's
        own wallpapers for the glass (wallpaper.Art), or None for the project's alone.
        show: the show's clock (beat.ShowClock), for the wallpaper page's picture, which a
        theme may draw by the lights' clock; None where there is none."""
        self.ctl = ctl
        self.bank = bank
        self.show = show
        # the theme key on the main page, and the page it opens (theme_page.py)
        self.theme_icon = theme_page.DoorKey(bank)
        self.theme_keys = theme_page.PageKeys(bank)
        self.theme_sheet = None         # the theme page's sheet and whether the themes' pictures were ready, as last drawn
        self.theme_names = {}           # what the case viewer calls its keys, by sheet and list of themes
        self.shortcut_icons = deck_icons.ShortcutKeys(
            bank, {k: name for k, (name, _) in ctl.launchers.items()})
        self.screen_icon = deck_icons.ToggleKey(bank, controlsmod.SCREEN_KEY)
        self.monitor_icon = deck_icons.ToggleKey(bank, controlsmod.MONITOR_KEY)
        # the Time Warp key on the main page, and the page it opens (warp_page.py)
        self.warp_icon = warp_page.DoorKey()
        self.warp_keys = warp_page.PageKeys()
        # the number pad key on the main page, and the page it opens (numpad.py)
        self.pad_icon = numpad.DoorKey()
        self.pad_keys = numpad.PageKeys()
        self.pad_look = None            # the number pad page's family and whether its keys are awake, as last drawn
        # the dictation key on the main page (where this PC has a dictation service), and the
        # page it opens: the whole glass, sent by the screen's worker (dictation.py, panel.py)
        self.talk_art = dictation.Art()
        self.talk_icon = dictation.DoorKey(self.talk_art)
        self.glass = panel.Panel()
        self.glass_up = False           # a page's picture is on the whole glass, the dictation page's or the
        self.glass_page = 'dictation'   # wallpaper page's (send_lcd's alone to set), and which of the two it was
        self.meter = self.meter_of = None       # the loudness as the page draws it, and the opening it is for
        self.talk_state = self.talk_state_at = None     # 'starting' or 'listening', and since when
        self.talk_seen = object()       # the case viewer's asking (DeckView.asked) the screen under the page was last drawn for
        # the wallpaper page (wallpaper.py): the themes' pictures (the app's one Art, made ready once), the
        # theme whose picture shows, the picture as it was last made at full brightness, and the still a
        # change of theme is fading from and since when (None: no fade)
        self.wall_art = wallpaper.shared(wall_own)
        self.wall_theme = self.wall_last = self.wall_from = self.wall_turned = None
        self.wall_seen = wallpaper.Seen()       # its picture as the case viewer's drawn deck shows it
        self.drawn = 'main'             # the page the case viewer was last told (send)
        ctl.pad_shown = None            # this deck has drawn no page yet: its keys type nothing (Controls._pad_key)
        ctl.knobs_up()                  # nor is a knob of it held: Tornado Mode's hold begins anew (Controls._knob)
        ctl.typer.wake()                # the typist's keyboard is there long before the first digit
        self.on_page = 'main'           # the page on the keys: 'main', 'themes', 'time-warp', 'number-pad', 'tornado',
                                        # 'dictation' or 'wallpaper'
        self.rolling = False            # a flip from one page to the other is rolling in
        self.waiting = {}               # meanwhile, back on the main page: key -> its newest picture not yet sent
        self.rolled = set()             # and the keys that have had their first picture of this flip (_roll)
        # the player that draws each key's picture, for the view: the main page's
        # (None on a colour key), the Time Warp page's, none while overridden
        main = [None] * deckmod.KEYS
        main[self.theme_icon.key] = self.theme_icon
        for key in ctl.launchers:
            main[key] = self.shortcut_icons
        main[controlsmod.SCREEN_KEY], main[controlsmod.MONITOR_KEY] = self.screen_icon, self.monitor_icon
        main[self.warp_icon.key] = self.warp_icon
        main[self.pad_icon.key] = self.pad_icon
        if ctl.line.wired:
            main[self.talk_icon.key] = self.talk_icon
        self.owners = {'main': tuple(main), 'time-warp': (self.warp_keys,) * deckmod.KEYS,
                       'themes': (self.theme_keys,) * deckmod.KEYS,
                       'number-pad': (self.pad_keys,) * deckmod.KEYS, None: (None,) * deckmod.KEYS,
                       'tornado': (None,) * deckmod.KEYS}       # Tornado Mode's show: colours, no pictures
        # and what the case viewer calls each key when it is pressed there, by page
        # (the number pad's and Tornado Mode's are all None: nothing presses them from there;
        # the theme page's go by its sheet: _theme_names)
        self.names = {page: controlsmod.remote_names(page)
                      for page in ('main', 'time-warp', 'number-pad', 'tornado')}
        self.view, self.presses = view, presses
        warp_page.warm()
        theme_page.warm()
        numpad.warm()
        storm_warm()
        self.d = deckmod.Deck()
        try:
            self.d.ping(force=True)
            self.d.brightness(100)
            self.d.clear_below_screen()
            print(f"deck: Galleon Stream Deck on {self.d.path} (fw {self.d.firmware()}, "
                  f"{deckmod.KEYS} keys + 2 rings + LCD)", flush=True)
        except Exception:
            self.d.close()
            raise
        self.error = None
        self.heal = 0                   # the ring pixel re-sent next even if unchanged
        self.key_heal = deckmod.KEYS - 1    # the key colour re-sent last (KEY_HEAL_S)
        self.key_heal_due = time.monotonic() + KEY_HEAL_S
        self.storm_keys_due = 0.0       # when Tornado Mode's show may next repaint the keys (STORM_KEYS_HZ)
        self.stopping = threading.Event()
        self.reader = threading.Thread(target=self._read, name="deck-input", daemon=True)
        self.reader.start()
        self.backdrops = screens.start() if screens is not None else {}
        if view is not None:
            view.opened()
        if presses is not None:
            presses.attach()

    def _backdrop(self, scene, t):
        """The theme's backdrop frame, or None (no backdrop, not built yet, or it
        failed — then it is dropped for good and the wash takes over)."""
        backdrop = self.backdrops.get(scene)
        if backdrop is None:
            return None
        try:
            return backdrop.render(t)
        except Exception as error:
            print(f"deck: the {scene} backdrop failed ({error!r}) — showing the wash", flush=True)
            self.backdrops[scene] = None
            return None

    def _read(self):
        """Read dials even while LCD USB writes or paced ring updates are busy.
        The case viewer's presses on the drawn deck are taken here too, between
        reads (within 0.1 s), so they go through the same code as the deck's own
        presses, one at a time with them."""
        try:
            while not self.stopping.is_set():
                for ev in self.d.events(0.1):
                    if self.stopping.is_set():
                        return
                    self.ctl.on_event(ev)
                for press in self.presses.take() if self.presses is not None else ():
                    try:
                        self.ctl.remote(press)
                    except Exception:   # a press from there never takes the deck down
                        traceback.print_exc()
                self.ctl.tick()         # what waits on time: the fans' knob (controls.Controls.tick)
        except Exception as e:          # send() raises it, so the deck is dropped and reopened
            self.error = e

    def send(self, payload):
        """Every frame: key colors and key pictures. The LCD is send_lcd and the
        rings send_rings, each on its own worker, so these never wait for a screen
        to be drawn, encoded and sent or for the rings' paced writes; deck.Deck
        lets these small writes in between the screen's pages. Only changed key
        colors go, so every KEY_HEAL_S one that did not change this pass goes
        again, in turn, like the rings' heal pixel: a color the deck dropped is
        put right. While the Time Warp page (Controls.warp), the theme page
        (Controls.picker) or the number pad page (Controls.pad) is open it has
        all twelve keys; going from one page to another rolls in (_roll). While Tornado Mode's show has the keys
        (tornado.Storm.has_keys) it has all twelve too, as colours alone: the
        frame thread has painted them (run), so no picture goes and every key
        shows its colour at once; the show's colours are paced (STORM_KEYS_HZ).
        While the dictation page or the wallpaper page has the glass (Controls.talk,
        Controls.wall, and until send_lcd has given the glass back) nothing goes to
        the keys from here: the page is one picture over the screen and the keys,
        and send_lcd sends it. The page under it is worked out all the same, for the
        case viewer alone, which is told what it would be told if that page did not
        exist; but for the wallpaper page's picture, which its drawn deck shows over
        the main page's keys while that page is under it (wallpaper.Seen)."""
        keys, k, settings, scene, t = payload
        if self.error is not None:
            raise self.error
        d, ctl = self.d, self.ctl
        now = time.monotonic()
        d.ping()
        main = (self.theme_icon, self.shortcut_icons, self.screen_icon, self.monitor_icon, self.warp_icon,
                self.pad_icon, self.talk_icon)
        ctl.pad_settled(now)            # a press on the number pad page is kept no longer than its squeeze
        warp, pad, picker, themes = ctl.warp, ctl.pad, ctl.picker, ctl.themes
        below = 'number-pad' if pad.page else 'time-warp' if warp.page else 'themes' if picker.page else 'main'
        page = ('tornado' if ctl.storm.has_keys(ctl.clock()) else
                'dictation' if ctl.talk.page else 'wallpaper' if ctl.wall.page else
                self.glass_page if self.glass_up else below)
        drawn = below if page in GLASS_PAGES else page      # the page worked out below, and the one the case viewer is told
        if page != self.on_page:        # a page opened or closed: the other one rolls in
            self.on_page, self.rolling, self.waiting, self.rolled = page, True, {}, set()
            for player in main + (self.warp_keys, self.pad_keys, self.theme_keys):
                player.forget()
        # theme and shortcut keys show their animated pictures unless the keys
        # are overridden; a key without a ready picture keeps its solid color
        pictures, covered = {}, set()
        setting = settings['lighting'].get('deck-keys', {'mode': 'scene'})
        level = k * setting.get('brightness_percent', 100) / 100
        if drawn == 'tornado':
            pass                        # no key has a picture: all twelve are the show's colours
        elif drawn == 'number-pad':
            # the number pad page has every key, overridden keys or not, like the
            # Time Warp page below; its keys sleep while the typist is not there.
            # A change of all twelve (the theme, the typist coming or going) rolls
            # in like a flip, so the deck is never handed a whole page in one pass
            ready = ctl.typer.ready(now)
            look = (numpad.pad_keys.style(scene), ready)
            if look != self.pad_look:
                self.pad_look, self.rolling = look, True
            pictures.update(self.pad_keys.pictures(pad, scene, ready, level, now,
                                                   warp_page.FLIP_KEYS if self.rolling else None))
            self.rolling = self.rolling and self.pad_keys.behind
            covered.update(range(len(keys)))
        elif drawn == 'time-warp':
            # the Time Warp page has every key, even while the keys are
            # overridden: a page nobody could see would still hold every key.
            # Rolling in, it hands out FLIP_KEYS pictures a pass and draws no more
            pictures.update(self.warp_keys.pictures(warp, scene, level, now,
                                                    warp_page.FLIP_KEYS if self.rolling else None))
            self.rolling = self.rolling and self.warp_keys.behind
            covered.update(range(len(keys)))
        elif drawn == 'themes':
            # the theme page has every key, overridden keys or not, like the Time Warp page
            # above. Every key of it has a picture; another sheet is a change of all twelve,
            # and so is the themes' own pictures coming ready under their stand-ins, so
            # either rolls in like a flip (_roll, below)
            sheet = (picker.sheet, self.bank.ready.is_set())
            if sheet != self.theme_sheet:
                self.theme_sheet, self.rolling, self.rolled = sheet, True, set()
            pictures.update(self.theme_keys.pictures(picker, scene, t, level, now, themes))
            covered.update(range(len(keys)))
        elif setting['mode'] == 'scene':
            # the theme key: the picture of the theme the lights are on, playing
            themed = self.theme_icon.pictures(scene, t, level, now, ctl.pressed, themes)
            if themed is not None:
                pictures.update(themed)
                covered.update(self.theme_icon.ready_keys())
            pictures.update(self.shortcut_icons.pictures(t, level, now, ctl.pressed))
            covered.update(self.shortcut_icons.ready_keys())
            # the screen saver key: the theme's little monitor, awake while it shows
            icon = controlsmod.screen_icon(scene, self.bank.missing)
            pictures.update(self.screen_icon.pictures(icon, ctl.screensaver.on, t, level, now, ctl.pressed))
            covered.update(self.screen_icon.ready_keys(icon))
            # the monitor key: awake while the monitor is
            pictures.update(self.monitor_icon.pictures(key_icons.MONITOR, ctl.monitor.on, t, level, now,
                                                       ctl.pressed))
            covered.update(self.monitor_icon.ready_keys(key_icons.MONITOR))
            # the Time Warp key: a fan in the colour the fans hold, its blades
            # standing while they do
            pictures.update(self.warp_icon.pictures(warp, scene, level, now, ctl.pressed))
            covered.update(self.warp_icon.ready_keys())
            # the number pad key, in the theme's own family
            pictures.update(self.pad_icon.pictures(scene, level, now, ctl.pressed))
            covered.update(self.pad_icon.ready_keys())
            if ctl.line.wired:          # the dictation key: awake while the service's door is there
                pictures.update(self.talk_icon.pictures(scene, ctl.line.there(now), level, now, ctl.pressed))
                covered.update(self.talk_icon.ready_keys())
        else:
            for player in main:
                player.forget()
        if self.view is not None:       # what each key shows, for the case viewer's stills
            owners = self.owners[drawn if drawn != 'main' or setting['mode'] == 'scene' else None]
            # and what the dials set now: the left the brightness (the blades' way in Time Warp), the right the fans
            dials = (('brightness', settings['brightness_percent']) if warp.choice is None else ('blades', warp.turn),
                     ('fans', ctl.fans_face()[1]))
            names = self._theme_names(picker.sheet, themes) if drawn == 'themes' else self.names[drawn]
            seen, told = covered, level
            if page == 'wallpaper' and drawn == 'main' and self.wall_seen.steady:
                # the wallpaper's picture over the main page's keys, as bright as the real glass shows it
                owners, seen, told = (self.wall_seen,) * len(keys), set(range(len(keys))), k
            self.drawn = drawn
            self.view.note(now, deck_view.shown(owners, seen), owners, told, drawn, names, dials)
        if page in GLASS_PAGES:
            return                      # the glass is the page's: no colour and no picture goes from here
        colored = [i for i in range(len(keys)) if i not in covered]
        changed = set()
        paced = page == 'tornado'       # the show repaints every key: no oftener than STORM_KEYS_HZ, a gap after each write
        if paced and now < self.storm_keys_due:
            colored = []                # not this pass: what the keys show stands a moment longer
        elif paced:
            self.storm_keys_due = now + 1.0 / STORM_KEYS_HZ
        for i in colored:
            r, g, b = keys[i]
            if d.key_color(i, r & ~3, g & ~3, b & ~3):
                changed.add(i)
                if paced:
                    time.sleep(deckmod.RING_GAP_S)
        unchanged = [i for i in colored if i not in changed]    # a key just sent needs no heal
        if unchanged and now >= self.key_heal_due:
            self.key_heal_due = now + KEY_HEAL_S
            i = self.key_heal = min(unchanged, key=lambda j: (j - self.key_heal - 1) % len(keys))
            r, g, b = keys[i]
            d.key_color(i, r & ~3, g & ~3, b & ~3, force=True)
            if paced:
                time.sleep(deckmod.RING_GAP_S)
        if page in ('main', 'themes') and (self.rolling or self.waiting):
            pictures = self._roll(pictures, covered)
        for i, jpeg in pictures.items():
            d.key_jpeg(i, jpeg)
        if page == 'number-pad' and not self.rolling:
            ctl.pad_shown = pad.since   # this opening of the page is on the keys: they may type now
        elif page == 'main' and not self.rolling:
            ctl.main_shown = True       # the main page is on the keys again: they may act (after the quiet second)

    def _theme_names(self, sheet, themes):
        """What the case viewer calls each key of the theme page on that sheet
        (controls.remote_names), worked out once a sheet."""
        names = self.theme_names.get((sheet, themes))
        if names is None:
            if len(self.theme_names) >= 64:     # only a backstop: a sheet's names are a dozen words
                self.theme_names.clear()
            names = self.theme_names[sheet, themes] = controlsmod.remote_names('themes', sheet, themes)
        return names

    def _roll(self, pictures, covered):
        """Back to the main page, or the theme page opening or turning to another sheet
        (its players, like the main page's, hand out everything at once), rolling in like
        the other pages do: at most
        FLIP_KEYS pictures a pass, each key's newest (its players
        hand out everything at once, from pictures made long before), so the
        deck is never handed a whole page at once and the key colours keep
        going between them. Every key has its first picture, in key order,
        before any key has a second: a key whose picture plays has a new one
        every pass, and going by key order alone it kept the keys after it
        waiting for as long as it played. The page is rolled in once each key
        has had one; what changed again meanwhile and found no room goes on
        the pass after, as it would have gone by itself. A key without a
        picture shows its colour again (sent above): a fill after a picture
        always goes (deck.Deck.key_jpeg)."""
        waiting, rolled = self.waiting, self.rolled
        waiting.update(pictures)
        for i in [i for i in waiting if i not in covered]:
            del waiting[i]
        if not self.rolling:            # rolled in on the pass before: what is left, each key's newest
            self.waiting = {}
            return waiting
        first = sorted(i for i in waiting if i not in rolled)[:warp_page.FLIP_KEYS]
        again = sorted(i for i in waiting if i in rolled)[:warp_page.FLIP_KEYS - len(first)]
        rolled.update(first)
        self.rolling = any(i not in rolled for i in waiting)    # rolled in: every picture goes as it changes again
        return {i: waiting.pop(i) for i in first + again}

    def send_rings(self, rings):
        """Both dial rings (RING_HZ): the changed pixels, 3 ms apart, and one more
        in turn even if unchanged, so a write the deck dropped is put right
        within a few frames."""
        if self.error is not None:
            raise self.error
        heal = self.heal = (self.heal + 1) % RING_LEDS
        steps = deckmod.RING_STEPS
        for e in (0, 1):
            self.d.ring_colors(e, rings[e * steps:(e + 1) * steps],
                               heal - e * steps if heal // steps == e else None)
        self.ctl.telemetry.output('deck-rings', True, rings)

    def send_lcd(self, payload):
        """An LCD frame (18 Hz): the theme's screen at t + LCD_LEAD_S under the gauges.
        While the dictation page is open (dictation.HZ a second then) it is the whole
        glass instead, screen and keys as one picture (_send_glass), from the pass
        after send has stopped sending the keys theirs; so it is while the wallpaper
        page is open (_send_wall, wallpaper.HZ a second); and once such a page has
        closed, the glass under the screen is painted black again before send has it
        back."""
        if self.error is not None:
            raise self.error
        talk, wall = self.ctl.talk, self.ctl.wall
        if talk.page and self.on_page == 'dictation':
            self._send_glass(talk, payload)
            return
        self.meter = self.meter_of = self.talk_state = None     # no dictation's page shows: nothing of a voice is kept
        if wall.page and self.on_page == 'wallpaper':
            self._send_wall(wall, payload)
            return
        self.wall_theme = self.wall_last = self.wall_from = None
        self.wall_seen.forget()
        if self.glass_up:               # the page closed: its picture comes off the keys, and they are send's again
            self.d.clear_below_screen()
            self.glass.forget()
            self.glass_up = False
        lcd = self._screen(payload)
        self.d.lcd_image(lcd)
        if self.view is not None:       # the screen as sent, kept for a still made only when asked
            self.view.lcd = lcd

    def _send_glass(self, talk, payload):
        """The dictation page's picture: the loudness the line has had since the last one,
        drawn by dictation_art over the whole glass, and what changed of it sent
        (panel.Panel). Never dimmer than dictation.LEAST: it says the microphone is on.
        The numbers go from the line to the picture and are kept nowhere else. The case
        viewer's screen is the one under the page, drawn for it alone: once as the page
        opens, and again each time a still of it was asked for (DeckView.asked), so a
        reader gets a new one each time and the page pays for none while nobody reads."""
        _, _, k, _, scene = payload
        now, line = time.monotonic(), self.ctl.line
        if self.meter_of != talk.since:
            self.meter, self.meter_of, self.talk_state = dictation.Meter(), talk.since, None
        state = 'listening' if line.state == 'listening' else 'starting'
        if state != self.talk_state:
            self.talk_state, self.talk_state_at = state, now
        levels = self.meter.step(line.take(), now) if state == 'listening' else dictation.SILENT
        img = self.talk_art.panel(dictation.theme_of(scene), levels, state, now - talk.since, now - self.talk_state_at)
        k = max(k, dictation.LEAST)
        img = deck_icons._scaled(img, k) if k < 1.0 else img.copy()    # the glass keeps it: never one drawn on again
        self.glass_page, self.glass_up = 'dictation', True      # from the first write on the glass is the page's (send)
        self.glass.send(self.d, img)
        self.ctl.talk_drawn = now       # the page is seen: what keeps its dictation going (run)
        self._under(payload)

    def _under(self, payload, glass=None):
        """The case viewer's screen while a page has the whole glass: the screen under that
        page, drawn for the viewer alone, each time a still of it was asked for; or, given
        the page's picture as the glass shows it (`glass`), that picture's screen."""
        asked = self.view.asked if self.view is not None else self.talk_seen
        if asked != self.talk_seen:     # the case viewer asked for the screen since the last one drawn for it: its next
            self.talk_seen = asked      # still is the screen under the page as it stands now, never the same one twice
            self.view.lcd = self._screen(payload) if glass is None else glass.crop(panel.SCREEN)

    def _send_wall(self, wall, payload):
        """The wallpaper page's picture: the theme's own, drawn by that theme's file over the
        whole glass for the time the page has been open, and what changed of it sent
        (panel.Panel). As bright as the lights are set, like every picture of the deck's,
        but for Back's own key, which is never dimmer than wallpaper.BACK_LEAST: it is the
        way out. When the lights' theme changes under it, what the glass showed gives way
        to the new theme's picture over wallpaper.FADE_S: from a still of it, so a second
        change in the middle of a fade goes on from what shows and nothing pops. The case
        viewer's drawn deck shows the picture while the main page is under it (send,
        wallpaper.Seen; its screen: _under), else the screen under the page. A theme's file that draws by
        the show time too is handed it (wallpaper.Art.panel): the lights' own clock, as
        this picture is made."""
        _, _, k, _, scene = payload
        now = time.monotonic()
        theme, t = wallpaper.theme_of(scene), now - wall.since
        if theme != self.wall_theme:
            fading = self.wall_theme is not None and self.glass_up
            self.wall_from, self.wall_theme, self.wall_turned = self.wall_last if fading else None, theme, now
        img = self.wall_art.panel(theme, t, None if self.show is None else self.show.now(now))
        if self.wall_from is not None:
            share = (now - self.wall_turned) / wallpaper.FADE_S
            if share < 1.0 and self.wall_from.size == img.size:
                img = Image.blend(self.wall_from, img, wallpaper.smooth(share))
            else:
                self.wall_from = None
        self.wall_last = img            # as made, at full brightness: what a change of theme fades from; never drawn on
        self.wall_seen.take(img, theme, now)
        if k < 1.0:
            shown = deck_icons._scaled(img, k)
            if k < wallpaper.BACK_LEAST:
                box = panel.key_box(wallpaper.BACK)
                shown.paste(deck_icons._scaled(img.crop(box), wallpaper.BACK_LEAST), box[:2])
        else:
            shown = img.copy()          # the glass keeps what it is sent: never the one kept here
        img = shown
        self.glass_page, self.glass_up = 'wallpaper', True      # from the first write on the glass is the page's (send)
        self.glass.send(self.d, img)
        self._under(payload, img if self.drawn == 'main' else None)

    def _screen(self, payload):
        """The screen's usual picture for a frame: the theme's screen under the gauges."""
        t, pal, k, settings, scene = payload
        ctl = self.ctl
        t += LCD_LEAD_S
        lcd = self._backdrop(scene, t)               # the theme's animated screen
        if lcd is None:
            lcd = default_lcd(t, k, pal)
        elif k < 1.0:                                # int(v * k) a channel (deck_icons._scaled)
            lcd = deck_icons._scaled(lcd, k)
        setting = settings['lighting'].get('deck-lcd', {'mode': 'scene'})
        if setting['mode'] != 'scene':
            color = clamp_colors(ctl.state.colors('deck-lcd', [(0, 0, 0)], settings), k)[0]
            lcd = Image.new('RGB', (deckmod.LCD_W, deckmod.LCD_H), color)
        elif setting.get('brightness_percent', 100) != 100:
            lcd = deck_icons._scaled(lcd, setting['brightness_percent'] / 100)
        if setting['mode'] != 'off':
            lcd = ctl.draw_overlay(lcd, scene)
        return lcd

    def close(self, restore):
        self.ctl.pad_shown = None       # no deck shows the number pad page: nothing is typed
        self.ctl.pad_settled(math.inf)  # and no pass of it will let a press go: let it go now
        if self.presses is not None:
            self.presses.detach()
        if self.view is not None:
            self.view.closed()
        self.stopping.set()
        self.reader.join()              # bounded select; never close an fd still being read
        try:
            if restore:
                self.d.reset()                      # back to its logo screen
        finally:
            self.d.close()


# The 328-LED strand on its way to the fans' hub. The hub is the keeper's (keeper.py: the one
# holder of a hub in this project); run() leaves each frame with this, and the keeper takes the
# newest and sends it on its own thread (stage.py has both sides).
Hub = Stage


# -- main loop ---------------------------------------------------------------

_storm_warming = []


def storm_warm():
    """Make what Tornado Mode's show draws from on a helper thread, once, so the first
    hold of both knobs does not wait for it on the screen's thread (Deck starts it, as
    it does the pages' pictures). A show that has nothing to warm, or fails to: nothing."""
    if not _storm_warming:
        _storm_warming.append(threading.Thread(target=_storm_warm, name='tornado-show', daemon=True))
        _storm_warming[0].start()


def _storm_warm():
    try:
        warm = getattr(tornado_show, 'warm', None)
        if warm is not None:
            warm()
    except Exception:
        traceback.print_exc()


# Tornado Mode's show repaints every key, where the deck's own pages change a key's colour now and
# then. A key's colour is a feature write, and the deck drops feature writes sent back to back
# (deck.RING_GAP_S; the rings' worker spaces its own). With all twelve keys repainted at the
# fans' 95 frames a second, the deck once hung for 5 s at touchdown and was reopened.
# So the show's keys go no oftener than this, each write a gap after the one before.
STORM_KEYS_HZ = 15
STORM_KEYS_LEAST = 0.4      # Tornado Mode's keys are never dimmer than this share, however low the lights are turned:
                            # the code's lit key has to be found
_storm_said = set()


def storm_lights(draw, lights, storm, now):
    """Tornado Mode's show on the keys or the rings (tornado_show.keys, .rings), which
    must never take the frame down: when it fails, the lights are as they were, and
    the failure is said once. Returns the lights."""
    try:
        if draw is tornado_show.keys:
            painted = [tuple(colour) for colour in draw(storm, now)]
            if len(painted) == len(lights) and all(len(colour) == 3 for colour in painted):
                return painted
            raise ValueError(f'the show gave {len(painted)} keys')
        draw(lights, storm, now)
    except Exception:
        if draw not in _storm_said:
            _storm_said.add(draw)
            traceback.print_exc()
    return lights


def frame_rate(value):
    """Validate a fixed CLI frame rate before opening any device."""
    fps = float(value)
    if not 0 < fps <= MAX_FPS:
        raise ValueError(f"fps must be greater than 0 and at most {MAX_FPS}")
    return fps


def rate_tick(now, due, period, hz):
    """(send on this frame?, next due time): the frame nearest each 1/hz
    tick, so a device on its own clock (the LCD, the mousepad) keeps hz at any
    frame rate — or every frame, when frames come slower than that."""
    if now < due - period / 2:
        return False, due
    due += 1 / hz
    return True, (due if due >= now else now + 1 / hz)


def scene_fans(settings):
    """The fans the scene itself lights: only those follow its Time Warp."""
    lighting = settings['lighting']
    return frozenset(ch for ch in FAN_LEDS if lighting.get(f'fan-{ch}', {'mode': 'scene'})['mode'] == 'scene')


def warp_asked(asked, own_fans, switching, still=()):
    """The Time Warp to send for what the scene asked (Frame.warp). It is the
    scene's only for the fans it lights itself (own_fans), and only once a theme
    switch (switching: seconds since the key, None when there is none) has
    finished fading a fan: until then that fan's light is two scenes' mixed and
    still changing, which a fan in Time Warp must never be sent. still: the fans
    the deck's Time Warp page holds (fanhold.Hold.apply); it paints them still
    over whatever a switch mixes, so their ask stands through one."""
    if not asked or (switching is None and len(own_fans) == len(FAN_LEDS)):
        return asked
    return {ch: setting for ch, setting in asked.items()
            if ch in own_fans and (switching is None or ch in still
                                   or switching >= FAN_DELAY.get(ch, 0.0) + FADE_S)}


def warp_still(held, asked, k, now):
    """Keep `held` for this frame: {fan: [the brightness k it went into Time Warp
    at, when the scene let it go or None]}. A fan in Time Warp must be sent the
    same numbers every frame, and the main brightness is applied after the scene,
    so such a fan keeps the brightness it had when the scene asked, until
    timewarp.RELEASE_S after the scene lets it go: a turn of the brightness knob
    reaches it then, not while it flashes."""
    for ch in asked:
        entry = held.get(ch)
        if entry is None:
            held[ch] = [k, None]
        else:
            entry[1] = None
    for ch in [ch for ch in held if ch not in asked]:
        entry = held[ch]
        if entry[1] is None:
            entry[1] = now
        elif now - entry[1] >= timewarp.RELEASE_S:
            del held[ch]


def warp_boost(buf, fans, held, k):
    """Make up for Time Warp's dimness (timewarp.DIM) on `fans`, the fans the hub
    holds in it: each whole fan times one gain, timewarp.GAIN or as much of it as
    its brightest LED leaves room for at its brightness (the one it is held at,
    warp_still), so its pattern and hues stay as painted. The gain only moves
    when the fan's colors do, which a fan in Time Warp is not given. run() hands
    it the fans of warp_made_up: a fan has it from the hub's answer that took it
    to the hub's answer that let it go, RELEASE_S after it was let go at the
    latest, so its numbers do not move at the let-go while the hub may still
    hold it. Each fan is one run of the strand (fanhold.SPANS) and is read and
    written as a slice: the same maxima in the same order, the same products."""
    for ch in fans:
        a, b = _SPANS[ch]
        top = max(map(max, buf[a:b])) * (held[ch][0] if ch in held else k)
        gain = min(timewarp.GAIN, 255.0 / top) if top > 0.0 else 1.0
        if gain > 1.0:
            buf[a:b] = [(r * gain, g * gain, bl * gain) for r, g, bl in buf[a:b]]


def warp_made_up(holding, asked, before):
    """The fans that get the make-up (warp_boost) this frame. holding: the fans
    the hub holds as it last answered (Link.holding of warp_held); asked:
    this frame's Time Warp; before: what this gave on the frame before. An asked
    fan gets it from the hub's answer that took it. A fan let go keeps it until
    the hub's answer that lets it go, or until it leaves warp_held RELEASE_S
    later; one the hub took only after it was let go never gets it, for that
    would change its numbers once more while it may be frozen."""
    return frozenset(ch for ch in holding if ch in asked or ch in before)


def warp_pack(payload, buf, held, k):
    """The hub payload with every held fan (warp_still) packed at the brightness
    it is held at instead of k."""
    out = None
    for ch, (k0, _) in held.items():
        if k0 != k:
            a, b = _SPANS[ch]
            if out is None:
                out = bytearray(payload)
            out[3 * a:3 * b] = pack_colors(buf[a:b], k0)
    return payload if out is None else bytes(out)


def fans_untouched(settings):
    """True when State.colors would hand every fan's scene colors back as they
    are (scene mode at 100 %), so the per-fan override pass can be skipped."""
    lighting = settings['lighting']
    for ch in FAN_LEDS:
        setting = lighting.get(f'fan-{ch}', {'mode': 'scene'})
        if setting['mode'] in ('solid', 'pixels', 'off') or setting.get('brightness_percent', 100) / 100 != 1:
            return False
    return True


def mouse_every(fps):
    """N: the mouse takes every Nth fan frame, the same frame the fans get, evenly
    spaced, never fewer a second than MOUSE_HZ gives: every second one at 95 fps, the
    47.5 a second the mouse takes."""
    return max(1, int(fps // MOUSE_HZ))


def run(state, telemetry, stop, fps=None, presses=None, typer=None, show=None, second=None, second_rpm=None,
        cards_ready=None, hub=None, line=None, follows=False):
    """One owner for every frame output; scene selection changes at a frame boundary.
    fps=None runs PACED_FPS on a PC with the twelve fans, FPS on one with other lights
    of this loop and no fan, and IDLE_FPS on a PC with none of the lights this loop
    sends; a number fixes the rate. presses: the
    case viewer's presses on its drawn deck (deck_press.Presses), handed to the
    deck, which takes them on its input thread as it does its own. typer: the
    number pad page's way to type (numpad.Typer); without one the page types
    nothing. show: the show's clock (beat.ShowClock), the one the beat to the
    slaves goes by; every frame is handed its show time (Frame.show). second,
    second_rpm: for the fans' dial, whether a slave's fans are on it and the
    speed to show for them (controls.Controls); without them the dial is this
    PC's alone. cards_ready: whether the graphics cards' fans can be driven
    (cardfans.Cards.ready), for what Tornado Mode's screen counts. hub: the twelve
    fans' hub as the keeper that holds it is handed it too (a Hub; app.py makes the one
    for both); without one, nobody holds the hub and no fan is lit. line: the deck's way
    to this PC's dictation service (dictation.Line); without one the deck has no
    dictation key and nothing can start a dictation. follows: the deck's wallpaper page
    opens by itself whenever a screen saver shows (controls.Controls.follows); the app
    itself says so, and nothing else does.

    Which devices are this PC's is the state's to say (state.State.lights, from the
    parts its config names): the hub for a fan, the keyboard, the deck, the mouse, the
    headset stand, the mousepad and the light towers each for its own light. Another is NotHere."""
    from ..themes.anims import SCENES
    have = state.lights
    fans, deck = any(f'fan-{ch}' in have for ch in FAN_LEDS), 'deck-keys' in have
    # A PC with none of the lights this loop sends (no fan of the twelve, no keyboard, deck, mouse, stand, pad or towers) is
    # sent nothing from here. The loop still says what is played (telemetry.playing: the beat to the slaves and the
    # keeper of a PC's own hubs read it, each at a beat's pace), so there it goes round IDLE_FPS times a second and
    # no faster, unless a rate was asked for. Where one such light is lit, not a frame or a rate changes.
    lit = fans or deck or any(light in have for light in ('keyboard', 'mouse', 'headset-stand', 'mousepad', 'light-towers'))
    case_only = not lit and fps is None and ('case-strip' in have or 'ram-0' in have)
    fps = frame_rate(fps) if fps is not None else PACED_FPS if fans else FPS if lit else IDLE_FPS
    period = 1.0 / fps
    ctl = controlsmod.Controls(state, telemetry)
    ctl.second, ctl.second_rpm = second, second_rpm     # the fans' dial: is a slave on it, and the speed to show for it
    ctl.cards_ready = cards_ready
    if typer is not None:
        ctl.typer = typer
    if line is not None:
        ctl.line = line
    ctl.follows = bool(follows)
    # the monitor sleeps by itself once the screen saver has shown for half an hour
    monitormod.ScreenRest(ctl.screensaver, ctl.monitor, stop).start()
    bank = deck_icons.IconBank() if deck else None      # renders the key loops in the background, and keeps them
    screens = backdrops.Bank()              # and the themes' screens, once a deck is there
    hub = (Hub() if hub is None else hub) if fans else NotHere()
    warp = timewarp.Link()                  # the scenes' Time Warp: what the frames ask, and what the hub holds
    hub.warp = warp                         # whoever holds the hub sets it there, behind the frame that asked it
    hold = fanhold.Hold()                   # the deck's Time Warp page on the scene's fans
    kb = Peripheral("keyboard", Keyboard) if 'keyboard' in have else NotHere()
    # this PC's own wallpapers for the deck's glass are in its own folder, beside its settings (wallpaper.OWN)
    wall_own = None if getattr(state, 'path', None) is None else state.path.parent / wallpaper.OWN
    dk = Peripheral("deck", lambda: Deck(ctl, bank, screens, telemetry.deck, presses, wall_own, show)) if deck else NotHere()
    ms = Peripheral("mouse", nightsword.Nightsword) if 'mouse' in have else NotHere()
    st = Peripheral("headset-stand", st100.Stand) if 'headset-stand' in have else NotHere()
    pd = Peripheral("mousepad", mm700.MM700) if 'mousepad' in have else NotHere()
    towers_here = 'light-towers' in have      # the towers are drawn only on a PC that has them
    tw = Peripheral("light-towers", lt100.LT100) if towers_here else NotHere()
    scene_name = scene = hooks = switch = scene_fresh = scene_known = None
    case_source, case_share = None, 0.
    # the themes shown in their new look, on trial beside the kept ones (rig.py)
    trial = rig.Trial(None if getattr(state, 'path', None) is None else state.path.parent / rig.TRIAL_FILE)
    frame = Frame()
    every = mouse_every(fps)     # the mouse takes every Nth fan frame
    t0 = prev = next_t = next_lcd = next_pad = next_towers = next_rings = time.monotonic()
    frames = late = 0
    next_report = 0
    fan_settings = fans_as_scene = None
    own_fans = frozenset(FAN_LEDS)          # the fans in scene mode (scene_fans)
    warp_held = {}                          # the fans whose numbers must not move (warp_still)
    made_up = _NO_FANS                      # and those of them sent the make-up (warp_made_up)
    mouse_payload = None      # the mouse keeps the last frame sent to it (every Nth fan frame)
    pad_payload = None        # and the pad (PAD_HZ)
    towers_payload = None     # and the towers (TOWERS_HZ)
    try:
        while not stop.is_set():
            now = time.monotonic()
            t, dt = now - t0, now - prev
            prev = now
            settings = state.view()
            if scene_fresh and getattr(scene, 'failed', None):
                scene_fresh = False         # it shows the kept theme already, written down as it fell: no second fade
            fresh = trial.shows(settings['scene'], now)
            if settings['scene'] != scene_name or fresh != scene_fresh:
                left, left_hooks, left_known = scene, hooks, scene_known
                if settings['scene'] != scene_name:         # the same theme in its other look is no new theme to the slaves
                    scene_name, scene_since = settings['scene'], now
                scene_fresh = fresh
                # a theme chosen again while it still fades out under a switch comes back as the scene
                # it is, where it stands: no second one is made beside it (Switch.still). It is told
                # so, for what it begins with when chosen (chosen_again). Never a look that failed:
                # that one is tried anew, as it always was
                scene_known = scene_key(scene_name, fresh, SCENES[scene_name])
                scene = None if switch is None else switch.still(scene_known, now)
                if scene is not None and getattr(scene, 'failed', None):
                    scene = None
                if scene is None:
                    scene = trial_scene(scene_name, SCENES[scene_name], trial.fail) if fresh else SCENES[scene_name]()
                else:
                    told = getattr(scene, 'chosen_again', None)
                    if told is not None:
                        told()
                if left is not None:                # None at startup: no fade
                    switch = Switch(left, left_hooks, now, switch, scene, left_known)
                    # On a second press during a fade, start from the blend
                    # the workers have, not the last theme at full strength.
                    switch.case_start = getattr(telemetry, 'case_lights', None) if switch.leaving else None
                wash = getattr(scene, 'palette', palette)
                hooks = desk_hooks(scene)
                render_kb, render_mouse, render_stand, render_pad, render_towers, render_rings, render_deck = (
                    hooks[name] for name, _, _ in DESK_LIGHTS)
            if scene_name == 'timewarp' and now >= next_report:
                readings = telemetry.snapshot()['link_sensors'].get('channels', {})
                for ch in scene.rpm:
                    rpm = readings.get(str(ch), {}).get('rpm', {}).get('value')
                    scene.rpm[ch] = rpm if rpm is not None else 0
            have_hub = hub.poll(now)
            have_kb = kb.poll(now, settings['lighting'].get('keyboard', {}).get('mode') != 'onboard')
            have_dk = dk.poll(now)
            # a dictation is shown by its page: one of whose page no picture has reached a deck for
            # dictation.GONE_S (the deck unplugged, or dropped and not back, or the picture not coming) is stopped
            talk = ctl.talk
            if talk.page and now - max(talk.since, ctl.talk_drawn) >= dictation.GONE_S:
                ctl.unseen()
            have_ms = ms.poll(now, settings['lighting'].get('mouse', {}).get('mode') != 'onboard')
            have_st = st.poll(now, settings['lighting'].get('headset-stand', {}).get('mode') != 'onboard')
            have_pd = pd.poll(now, settings['lighting'].get('mousepad', {}).get('mode') != 'onboard')
            have_tw = tw.poll(now, settings['lighting'].get('light-towers', {}).get('mode') != 'onboard')

            # the deck's Time Warp page, read once a frame (the deck's input thread
            # replaces it whole): while it holds the fans every light is at full
            # brightness and the left dial turns their blades (warp_page.Warp)
            page = ctl.warp
            k = page.brightness(settings['brightness_percent'] / 100, now)
            knobs = frame.dials = ctl.dials.step(dt, (k, ctl.fan_level()))
            storm = ctl.storm               # Tornado Mode, read once a frame like the page above
            frame.clear()
            frame.show = t if show is None else show.now(now)
            scene.render(frame, t, dt)
            if switch is not None and switch.over(now):
                switch = None
            if switch is not None:
                switch.fans(frame, t, dt, now)
            if settings is not fan_settings:            # commits replace the tree: test once per change
                fan_settings, fans_as_scene = settings, fans_untouched(settings)
                own_fans = scene_fans(settings)
            # the deck's Time Warp page: the scene's fans held still in a colour or
            # on the theme's picture (nothing at all while nothing is chosen), under
            # what the owner set for a fan through the API
            still = hold.apply(frame, page.choice, now, own_fans, switch is not None, page.setting)
            # for the beat to the slaves, the RAM's brightness, and the RAM's and the board's tint: what is played, whole
            # and of one frame; the blades' way as the held fans are asked it (fanhold.Hold spaces
            # the dial's places), so a slave's fans turn with these; last, when the fans are held
            # on the theme's picture, the frame it was taken on
            turn = warp_page.place(hold.setting, page.turn)
            telemetry.playing = (scene_name, scene_since, k, page.choice, turn, hold.picture)
            if not fans_as_scene:
                for ch, leds in FAN_LEDS.items():
                    colors = state.colors(f'fan-{ch}', [frame.buf[l.i] for l in leds], settings)
                    for led, color in zip(leds, colors):
                        frame.buf[led.i] = color
            asked = warp_asked(frame.warp, own_fans, None if switch is None else now - switch.t0, still)
            warp.show(asked, hub.connections if have_hub else None)
            if asked or warp_held:
                warp_still(warp_held, asked, k, now)
            hub_payload = kb_payload = deck_payload = stand_payload = None
            if have_hub:
                # the make-up for Time Warp's dimness, on the fans the hub holds as it
                # last answered: it stays through a let-go until the hub lets go
                made_up = warp_made_up(warp.holding(warp_held), asked, made_up) if warp_held else _NO_FANS
                if made_up:
                    warp_boost(frame.buf, made_up, warp_held, k)
                hub_payload = pack_colors(frame.buf, k)
                if warp_held:
                    hub_payload = warp_pack(hub_payload, frame.buf, warp_held, k)
                hub.send(hub_payload)
                telemetry.hub_latency.sent(now, time.monotonic())
            reporting = now >= next_report
            if have_kb or reporting:            # nobody else reads it (onboard: 85 us a frame)
                render_kb(frame, t, dt)
                if switch is not None:          # the old scene's keyboard too, only when drawn
                    switch.light(frame, 'kb', t, dt, now)
                frame.kb[:] = state.colors('keyboard', frame.kb, settings)
            if have_kb:
                kb_payload = pack_colors(frame.kb, k)
                kb.submit(kb_payload)
            render_mouse(frame, t, dt)
            if switch is not None:
                switch.light(frame, 'mouse', t, dt, now)
            frame.mouse[:] = state.colors('mouse', frame.mouse, settings)
            if not have_ms:
                mouse_payload = None
            elif frames % every == 0:
                mouse_payload = pack_colors(frame.mouse, k)
                ms.submit(mouse_payload)
            render_stand(frame, t, dt)
            if switch is not None:
                switch.light(frame, 'stand', t, dt, now)
            frame.stand[:] = state.colors('headset-stand', frame.stand, settings)
            if have_st:
                stand_payload = pack_colors(frame.stand, k)
                st.submit(stand_payload)
            render_pad(frame, t, dt)
            if switch is not None:
                switch.light(frame, 'pad', t, dt, now)
            frame.pad[:] = state.colors('mousepad', frame.pad, settings)
            want_pad, next_pad = rate_tick(now, next_pad, period, PAD_HZ)
            if not have_pd:
                pad_payload = None
            elif want_pad:
                pad_payload = pack_colors(frame.pad, k)
                pd.submit(pad_payload)
            if towers_here:
                render_towers(frame, t, dt)
                if switch is not None:
                    switch.light(frame, 'towers', t, dt, now)
                frame.towers[:] = state.colors('light-towers', frame.towers, settings)
                want_towers, next_towers = rate_tick(now, next_towers, period, TOWERS_HZ)
                if not have_tw:
                    towers_payload = None
                elif want_towers:
                    towers_payload = pack_colors(frame.towers, k)
                    tw.submit(towers_payload)
            # the screen's own clock; the dictation page's whole glass goes by its own, faster one, and so does
            # the wallpaper page's
            want_lcd, next_lcd = rate_tick(now, next_lcd, period, dictation.HZ if ctl.talk.page else
                                           wallpaper.HZ if ctl.wall.page else LCD_HZ)
            render_rings(frame, t, dt, knobs)
            if switch is not None:
                switch.light(frame, 'rings', t, dt, now, knobs)
            frame.rings[:] = state.colors('deck-rings', frame.rings, settings)
            if storm.showing:               # Tornado Mode: the holds fill the rings
                storm_lights(tornado_show.rings, frame.rings, storm, ctl.clock())
            want_rings, next_rings = rate_tick(now, next_rings, period, RING_HZ)
            render_deck(frame, t, dt)
            if switch is not None:
                switch.light(frame, 'deck', t, dt, now)
            # After the last guarded hook, so a faulty trial leaves no
            # part of its picture on the workers. Fade both ways, including
            # when the owner flips a look without changing the theme.
            drawing = isinstance(scene, Guarded) and scene.case_lights is not None
            if drawing or case_source is not None:
                if drawing:
                    case_source = scene
                    case_share = min(1., case_share + dt / FADE_S) if switch else 1.
                else:
                    case_share = max(0., case_share - dt / FADE_S)
                # Switch.fans keeps rendering the outgoing guard, even in
                # a second switch. Take its latest picture or its failure.
                picture = case_source.case_lights
                if picture is None or not case_share:
                    case_source, case_share, picture = None, 0., None
                elif case_share < 1.:
                    picture = picture._replace(weight=smoothstep(case_share))
                if drawing and switch is not None:
                    before = (switch.old.case_lights if isinstance(switch.old, Guarded) and not switch.leaving
                              else switch.case_start)
                    if isinstance(before, CaseLights):
                        picture = picture.between(before, now - switch.t0)
                telemetry.case_lights = picture
            controlsmod.paint_empty_keys(frame.deck_keys)
            controlsmod.paint_theme_key(frame.deck_keys, scene_name, t, ctl.themes)
            shortcuts.paint_shortcut_keys(frame.deck_keys, ctl.launchers)
            frame.deck_keys[:] = state.colors('deck-keys', frame.deck_keys, settings)
            storm_keys = storm.has_keys(ctl.clock())
            if storm_keys:                      # Tornado Mode's show has every key, whatever is set for them
                frame.deck_keys[:] = storm_lights(tornado_show.keys, list(frame.deck_keys), storm, ctl.clock())
            if have_dk:
                deck_payload = clamp_colors(frame.deck_keys, max(k, STORM_KEYS_LEAST) if storm_keys else k)
                dk.submit((deck_payload, k, settings, scene_name, t))
                if want_lcd:
                    dk.submit_lcd((t, wash, k, settings, scene_name))
                if want_rings:      # never dimmed: the knobs stay easy to find in the dark
                    dk.submit_rings(clamp_colors(frame.rings, 1))
            # What every fast light was just sent, for the viewer's push stream.
            telemetry.publish_frame(frames, now, FramePayloads(hub_payload, kb_payload, deck_payload, mouse_payload, stand_payload, pad_payload,
                                                               towers_payload))
            if reporting:                       # each light this PC has, and no other
                next_report = now + 0.25
                for ch, leds in FAN_LEDS.items() if fans else ():
                    telemetry.output(f'fan-{ch}', hub.client is not None,
                                     clamp_colors([frame.buf[l.i] for l in leds], k), hub.reason)
                if 'keyboard' in have:
                    telemetry.output('keyboard', kb.healthy(), clamp_colors(frame.kb, k), kb.reason)
                if deck:
                    telemetry.output('deck-keys', dk.healthy(), clamp_colors(frame.deck_keys, k), dk.reason)
                    telemetry.output('deck-rings', dk.healthy(), reason=dk.reason)
                    telemetry.output('deck-lcd', dk.healthy(), reason=dk.reason)
                if 'mouse' in have:
                    telemetry.output('mouse', ms.healthy(), clamp_colors(frame.mouse, k), ms.reason)
                if 'headset-stand' in have:
                    telemetry.output('headset-stand', st.healthy(), clamp_colors(frame.stand, k), st.reason)
                if 'mousepad' in have:
                    telemetry.output('mousepad', pd.healthy(), clamp_colors(frame.pad, k), pd.reason)
                if towers_here:
                    telemetry.output('light-towers', tw.healthy(), clamp_colors(frame.towers, k), tw.reason)
                telemetry.engine(frames, late, fps, scene_name)
            frames += 1
            next_t += period
            if case_only and case_source is not None:
                # The viewer chooses its clock once per connection. Keep
                # the frame stream at IDLE_FPS across changes of theme but
                # feed the 8 and 10 Hz workers at 16 Hz during the trial.
                for steps in (3, 2, 1):
                    wait = next_t - steps * period / 4 - time.monotonic()
                    if wait <= 0:
                        continue
                    if stop.wait(wait) or stop.is_set():
                        break
                    elapsed = time.monotonic() - now
                    share = case_share + (elapsed if drawing else -elapsed) / FADE_S
                    picture = case_source.case_between(frame.show + elapsed, share)
                    if picture is not None and drawing and switch is not None and isinstance(before, CaseLights):
                        picture = picture.between(before, now + elapsed - switch.t0)
                    telemetry.case_lights = picture
                    if picture is None:
                        break
            delay = next_t - time.monotonic()
            if delay > 0:
                stop.wait(delay)
            elif delay < -period:
                next_t = time.monotonic()
                late += 1
    finally:
        ctl.line.shut()         # a dictation the deck began ends with the lights, and none begins as they stop
        warp.close()            # no Time Warp is asked any more; the keeper takes every fan out as it lets the hub go
        # Join openers before closing: hot-plug setup must not resurrect a closed device.
        for device in (kb, dk, ms, st, pd, tw, hub):
            opener = device.opening         # its thread clears it when done
            if opener is not None:
                opener.join()
            device.close(restore=True)
        print(f'lighting stopped after {frames} frames; {late} stalls', flush=True)
