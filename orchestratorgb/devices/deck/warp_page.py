"""The deck's Time Warp page, played the way deck_icons plays the other keys.
warp_menu.py says which key does what, warp_keys.py draws the pictures, and
fanhold.py does it on the fans.

The key right of the screen saver key (warp_menu.KEY) opens the page, and the
page then has all twelve keys until Back: no other key does its own job
meanwhile. Choosing does not close it, and nothing closes it by itself.

While Time Warp is on (a colour or the theme's picture chosen, the page open or
not) the left dial is no longer the brightness: it sets which way the fans'
blades seem to turn (TURNS), and every light is at full brightness
(Warp.brightness). When Time Warp goes off the dial is the brightness again.
The right dial is the fans' speed throughout.

Warp is the page, the choice and the blades' way as one value, never changed
once made: Controls (the deck's input thread) replaces it whole on a press or a
turn, and the engine's frame thread (fanhold.Hold, Warp.brightness) and the
deck's output threads read whole ones. It lives in memory only, so after a
restart Time Warp is off and the main page shows.

DoorKey plays the key that opens the page, PageKeys the page's twelve. Each
makes a picture once for its arguments (a warp_keys call can take tens of
milliseconds), scales it by the brightness, squeezes it under a press, and
hands out only the keys whose picture changed, like deck_icons.ThemeKeys. Both
run on the deck's output thread (engine.Deck.send), never the frame thread.
Like deck_icons' players each keeps `steady`, what a key shows standing still
(never a press or the brightness), and still() draws it for the case viewer's
drawn deck (deck_view.py) from the pictures it already made.
"""
from collections import OrderedDict, namedtuple
import threading
import traceback
from types import MappingProxyType

from PIL import Image

from ...engine import fanhold, timewarp
from . import warp_keys, warp_menu
from ...themes.anims import smoothstep
from .deck import KEY_PX, KEYS
from .deck_icons import PRESS_S, _jpeg, _scaled, _squeeze

SETTLE_S = 0.45          # the door's blades settle this long as Time Warp goes on,
LET_GO_S = 0.6           # and let go this long as it goes off
FLIP_KEYS = 3            # a page flip sends at most this many pictures a pass (engine.Deck)
_NO_PRESSES = MappingProxyType({})

# -- the left dial while Time Warp is on ----------------------------------------
# Seven places in a row, the Time Warp every fan the page holds is asked for:
# counterclockwise fast, medium, slow, standing still, clockwise slow, medium,
# fast. A turn to the right (clockwise: the deck counts it positive,
# docs/HARDWARE.md) moves toward clockwise, a press goes back to standing
# still, and Time Warp always goes on standing still. Single blades only:
# double ones look wispy (docs/TIMEWARP.md). Both ways were seen working on real
# fans (clockwise slow turning slowly; counterclockwise fast turning medium or fast
# counter clockwise), and this dial has been turned through every place on a real
# deck.
TURNS = (timewarp.turning(False, timewarp.FAST), timewarp.turning(False, timewarp.MEDIUM),
         timewarp.turning(False, timewarp.SLOW), fanhold.FROZEN,
         timewarp.turning(True, timewarp.SLOW), timewarp.turning(True, timewarp.MEDIUM),
         timewarp.turning(True, timewarp.FAST))
MOST = len(TURNS) // 2   # places each side of standing still
# Steps, not a sweep: every change of the setting is one request to the hub,
# which holds every fan's colours while it applies it, about 25 ms plus 21 ms a
# fan (all twelve: about 270 ms, timewarp.hold_ms), and its other work waits. A
# dial that changed it on every click would keep the hub busy for as long as it
# turned. So a place is this many clicks (an eighth of a turn: the deck counts
# 40 a turn), and the fans are asked a new place no sooner than
# timewarp.MIN_STATE_S after their last change (fanhold.Hold), the newest
# winning: a quick turn across several places is one request at once and one
# MIN_STATE_S later, never one each. `turn` is where the dial is, at once (the
# gauge shows it); the fans follow. Off is never held back. The fans the page
# holds are still meanwhile, so the hub's hold shows on none of them; only a fan
# the owner lights another way through the API waits. The page is not held to
# the hub's budget for scenes (timewarp.BUDGET_MS; docs/TIMEWARP.md says why).
STEP_CLICKS = 5
NEVER = float('-inf')    # Warp.since before Time Warp has ever gone on or off


def said(choice):
    """The choice in words, for the journal."""
    if choice is None:
        return 'off'
    if choice[0] == 'theme':
        return "the theme's picture"
    names = {rgb: name for name, rgb in warp_menu.COLORS.values()}
    return names.get(choice[1], str(choice[1]))


def place(setting, otherwise):
    """The dial's place (-MOST .. MOST) of a setting of TURNS, as the held fans
    are asked it (fanhold.Hold.setting), or `otherwise` for one that is not one
    (None: no fan is asked)."""
    return TURNS.index(setting) - MOST if setting in TURNS else otherwise


def turn_said(turn):
    """A place of the left dial in words, for the journal."""
    if turn == 0:
        return 'standing still'
    speed = ('slow', 'medium', 'fast')[abs(turn) - 1]
    return f"{'clockwise' if turn > 0 else 'counterclockwise'}, {speed}"


class Warp(namedtuple('Warp', 'page choice since start pressed takes turn clicks',
                      defaults=(False, None, NEVER, 0.0, _NO_PRESSES, 0, 0, 0))):
    """page: the page is on the keys. choice: what the fans hold, None (Time
    Warp off), ('color', (r, g, b)) or ('theme', n), n counting the presses of
    the theme key so a second press is a new choice. since and start: when
    Time Warp last went on or off (NEVER before it has), and how still the
    door's blades stood then. pressed: the page's own key presses (key ->
    monotonic time), for their squeeze; the main page keeps Controls.pressed,
    so a press never squeezes the key in its place on the other page. takes:
    the theme key's presses. turn: the left dial's place while Time Warp is on,
    -MOST (counterclockwise fast) .. 0 (standing still) .. MOST (clockwise
    fast); clicks: those turned toward the next place, not yet a place."""
    __slots__ = ()

    def opened(self):
        return self._replace(page=True)

    def press(self, key, now):
        """A key pressed on the page: the next Warp."""
        pressed = MappingProxyType({**self.pressed, key: now})
        if key == warp_menu.BACK:               # leaves the page and nothing else
            return self._replace(page=False, pressed=pressed)
        takes = self.takes
        if key == warp_menu.OFF:
            choice = None
        elif key == warp_menu.THEME:
            takes += 1
            choice = ('theme', takes)
        elif key in warp_menu.COLORS:
            choice = ('color', warp_menu.COLORS[key][1])
        else:
            return self._replace(pressed=pressed)
        since, start, turn, clicks = self.since, self.start, self.turn, self.clicks
        if (choice is None) != (self.choice is None):     # on or off: the door's blades go from where they are,
            since, start = now, self.frozen(now)
            turn = clicks = 0                               # and the fans' stand still
        return self._replace(choice=choice, since=since, start=start, pressed=pressed, takes=takes,
                             turn=turn, clicks=clicks)

    def turned(self, units):
        """The left dial turned `units` clicks (clockwise positive) while Time
        Warp is on: the next Warp. STEP_CLICKS clicks make a place; those left
        over wait for the next (a turn back takes them back first). A turn past
        either end is lost, so turning back from an end steps after
        STEP_CLICKS, as anywhere."""
        clicks = self.clicks + units
        steps = abs(clicks) // STEP_CLICKS * (1 if clicks > 0 else -1)
        turn, clicks = self.turn + steps, clicks - steps * STEP_CLICKS
        if turn >= MOST:
            turn, clicks = MOST, min(clicks, 0)
        elif turn <= -MOST:
            turn, clicks = -MOST, max(clicks, 0)
        return self._replace(turn=turn, clicks=clicks)

    def stood(self):
        """The left dial pressed while Time Warp is on: the blades stand still."""
        return self._replace(turn=0, clicks=0)

    @property
    def setting(self):
        """The dial's place as a setting: what every fan the page holds is asked
        for, from timewarp.MIN_STATE_S after their last change at the soonest
        (fanhold.Hold.apply)."""
        return TURNS[self.turn + MOST]

    def brightness(self, k, now):
        """The main brightness every light gets (0..1), k being the one the left
        dial set (state's brightness_percent / 100, which this never changes).
        Full while Time Warp is on: the held fans are sent all there is anyway
        (the make-up, engine.warp_boost), so the knob would only dim the other
        lights. When it goes off the fans rest timewarp.RELEASE_S and fade back
        to the theme over fanhold.FADE_OUT_S, and the brightness comes back to k
        with them, so no light steps by itself and every one returns together.
        After a restart Time Warp is off and k is what the dial last set."""
        if self.choice is not None:
            return 1.0
        x = (now - self.since - timewarp.RELEASE_S) / fanhold.FADE_OUT_S
        if x >= 1.0:
            return k
        return 1.0 if x <= 0.0 else 1.0 + (k - 1.0) * smoothstep(x)

    def frozen(self, now):
        """The door's blades: 0 a spinning blur, 1 standing still."""
        if self.choice is None:
            return max(0.0, self.start - (now - self.since) / LET_GO_S)
        return min(1.0, self.start + (now - self.since) / SETTLE_S)


_warming = []


def warm():
    """Make warp_keys' blade pictures on a helper thread, once, so the first
    picture a key needs does not wait for them (engine.Deck starts it)."""
    if not _warming:
        _warming.append(threading.Thread(target=_warm, name='warp-keys', daemon=True))
        _warming[0].start()


def _warm():
    try:
        warp_keys.warm()
    except Exception:
        traceback.print_exc()


class _Keys:
    """What DoorKey and PageKeys share: the steady pictures made once per
    arguments, their JPEGs once per brightness level, and what each key shows."""

    def __init__(self):
        self.shown = {}                   # key -> what it shows (tag, level); None while composed live
        self.steady = {}                  # key -> what it shows standing still, whatever the press
        self.drawn = OrderedDict()        # steady pictures at full brightness: tag -> image
        self.cache = OrderedDict()        # (tag, level) -> jpeg
        self.failed = set()

    def forget(self):
        """The keys were painted with something else: resend everything."""
        self.shown.clear()
        self.steady.clear()

    def still(self, identity):
        """The picture a `steady` identity stands for, at full brightness."""
        return self._kept(identity)

    def _make(self, tag):
        """tag's picture from warp_keys. One that fails is told once and a dark
        key stands in for it, so a broken picture never takes the deck down."""
        try:
            return self._call(tag)
        except Exception:
            if tag[0] not in self.failed:
                self.failed.add(tag[0])
                traceback.print_exc()
            return Image.new('RGB', (KEY_PX, KEY_PX), (8, 8, 10))

    def _kept(self, tag):
        """A steady picture, made once."""
        img = self.drawn.get(tag)
        if img is None:
            img = self.drawn[tag] = self._make(tag)
            if len(self.drawn) > 64:
                self.drawn.popitem(last=False)
        else:
            self.drawn.move_to_end(tag)
        return img

    def _show(self, out, key, tag, k, press):
        """Key's picture into out if it changed: a steady one from the cache, a
        squeeze composed live (a fraction of a second)."""
        level = round(k * 100)
        if press < PRESS_S:
            out[key] = _jpeg(_scaled(_squeeze(self._kept(tag), press), k))
            self.shown[key] = None
            return
        if self.shown.get(key) != (tag, level):
            jpeg = self.cache.get((tag, level))
            if jpeg is None:
                jpeg = self.cache[tag, level] = _jpeg(_scaled(self._kept(tag), level / 100))
                if len(self.cache) > 300:
                    self.cache.popitem(last=False)
            else:
                self.cache.move_to_end((tag, level))
            out[key] = jpeg
        self.shown[key] = (tag, level)


class DoorKey(_Keys):
    """The key on the main page that opens the page: a fan, asleep while Time
    Warp is off, lit in the colour the fans hold while it is on (in the theme's
    own colours while they hold the theme's picture, as the page's theme key
    is), its blades settling as it goes on and letting go as it goes off. It is
    always ready: its picture is made when first needed."""

    def __init__(self, key=warp_menu.KEY):
        super().__init__()
        self.key = key
        self.steps = getattr(warp_keys, 'FROZEN_STEPS', 8)     # door() draws its blades in this many steps

    def ready_keys(self):
        return {self.key}

    @staticmethod
    def light(choice, scene):
        """What the door is lit with: None while Time Warp is off, the colour the
        fans hold, or the scene's name while they hold the theme's picture."""
        if choice is None:
            return None
        return choice[1] if choice[0] == 'color' else scene

    def pictures(self, warp, scene, k, now, pressed):
        """{key: jpeg} when its picture changed. warp: Controls.warp; pressed:
        Controls.pressed, the main page's presses."""
        light = self.light(warp.choice, scene)
        tag = ('door', light, round(warp.frozen(now) * self.steps))
        self.steady[self.key] = ('door', light, warp.choice is not None)     # its blades as they settle to
        out = {}
        self._show(out, self.key, tag, k, now - pressed.get(self.key, -10.0))
        return out

    def still(self, identity):
        """The door standing: its blades still while Time Warp is on, a blur while off."""
        _, light, on = identity
        return self._kept(('door', light, self.steps if on else 0))

    def _call(self, tag):
        _, light, step = tag
        return warp_keys.door(light, step / self.steps)


class PageKeys(_Keys):
    """The page's twelve keys (warp_menu): Back, Off, the theme's picture and
    the nine colours, each a steady picture made once. Exactly one of Off, the
    theme key and the colours is chosen: what the fans were last told. The
    theme key is a fan in the lights' scene's own colours, so it follows the
    scene too."""

    def __init__(self):
        super().__init__()
        self.behind = False               # the last pass stopped at its limit: keys still to come

    def pictures(self, warp, scene, k, now, limit=None):
        """{key: jpeg} for the page's keys whose picture changed. warp:
        Controls.warp; scene: the lights' scene; k: the brightness the keys
        get. limit: at most this many, in key order (a page flip rolling in);
        the keys left come on the next passes, and are not even drawn before."""
        choice, out = warp.choice, {}
        self.behind = False
        for key in range(KEYS):
            if limit is not None and len(out) >= limit:
                self.behind = True
                break
            if key == warp_menu.BACK:
                tag = ('back',)
            elif key == warp_menu.OFF:
                tag = ('off', choice is None)
            elif key == warp_menu.THEME:
                tag = ('theme', scene, choice is not None and choice[0] == 'theme')
            elif key in warp_menu.COLORS:
                rgb = warp_menu.COLORS[key][1]
                tag = ('swatch', rgb, choice == ('color', rgb))
            else:
                continue
            self.steady[key] = tag
            self._show(out, key, tag, k, now - warp.pressed.get(key, -10.0))
        return out

    def _call(self, tag):
        what = tag[0]
        if what == 'back':
            return warp_keys.back()
        if what == 'off':
            return warp_keys.off(tag[1])
        if what == 'theme':
            return warp_keys.theme(tag[1], tag[2])
        return warp_keys.swatch(tag[1], tag[2])
