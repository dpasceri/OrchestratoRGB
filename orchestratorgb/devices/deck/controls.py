"""Stream Deck dials, the theme key and the theme page it opens (theme_page.py), app
shortcuts (shortcuts.py), the screen saver key (screensaver/control.py) and the
wallpaper page it opens (wallpaper.py), the Time Warp page (warp_page.py), the number
pad page (numpad.py), the dictation page (dictation.py) and the LCD gauges
(gauges.py), backed by the app's shared desired state.

The left dial is the main brightness, except while Time Warp is on: then it
turns the held fans' blades (warp_page.TURNS) and the lights are at full
brightness (warp_page.Warp.brightness). The right dial is the fans' speed.

While the wallpaper page has the deck's glass (wallpaper.py), the real deck's knobs
are that page's: a press of either changes the lights' theme instead of doing its own
job, the right knob's to the next theme of the theme page's list and the left's to the
one before, round from the last to the first (_step_theme); the fans are not set from
there at all (no turn of the fans' knob, no press, no double tap, no hold of both);
the left knob turns as ever.

The fans' dial has three ways: PC 1 (this PC's fans), PC 2 (a slave's) and
SYNC (one number for both). PC 1 and PC 2 each have a number of their own; coming
into SYNC both PCs go to 50, every time, and leaving it both keep what it stood at
(state.py). A double tap on the knob steps to the next; a turn moves the number of
the way that shows; a single press sets it to 50. A double tap is two presses within
DOUBLE_TAP_S, a desktop's usual double-click time, so a single press does its work
only once that time has passed without a second. The fans follow a new way SETTLE_S after the last
double tap, so that stepping past a way never touches a fan; a turn or a press
before that takes the way that shows at once.

All of it only while a slave's fans are on the dial (`second`,
leading.Slaves.dial). While they are not (that PC off, or on code that does
not know the dial), the knob is the plain fans' knob, to the letter: a turn
moves this PC's fans, a press sets 50 at once, a double tap is two presses. The way
the dial stood in is kept, and it is there again when that PC is.

Tornado Mode (tornado.py), the deck's one easter egg: both knobs
held down together arm it, a code of ten keys lit one at a time launches it, and
every fan is then at its most until both knobs are held down together again. The
two presses that make such a hold are no presses of their own: what either did by
itself (the brightness to 100 %, the fans to 50 %, the blades standing still, a
step of the dial's way) is taken back as the second knob goes down (_take_back).
From the hold until the fans go, no knob and no key does its own job; while the
fans blow, the fans' knob does nothing (they are at their most) and the rest of
the deck is its own again. Only the real deck's knobs and keys count for any of it.

The theme key (theme_menu.KEY) shows the theme the lights are on and opens the theme
page: Back, an arrow each way where there are more than nine themes, and nine themes
at a time, each chosen by its key (theme_page.py). The bottom row is empty: its three
keys have no picture and no job, and show the scene's own key colours (EMPTY_KEYS).

Presses on the case viewer's drawn deck (deck_press.py) come in through
remote(), on the deck's input thread, and do what the same press on the real
deck does; only the names in deck_press.KEYS and the two dials. They can never
type: only on_event, the real deck's own presses, reaches the number pad's
typist (_pad_key), and remote() has no way to a key of that page. Nor can they
begin, enter or end Tornado Mode, and while its show has the keys or the knobs
they do nothing at all. Nor can they start or stop a dictation: only on_event
opens the dictation page (_open_talk) and presses its Back (_talk_key), and
remote() has no name for either. While that page has the real deck, a press
from the drawn deck does what it would do without it, on the page under it. The
same holds for the wallpaper page: only on_event opens it (_open_wall, with the
screen saver's key), presses its keys (_wall_key) and steps the theme with its knobs
(_step_theme), and a press from the drawn deck, of a key or a knob, goes to the page
under it."""
import math
import threading
import time
import traceback

from PIL import Image

from . import dictation, numpad, theme_menu, theme_page, tornado, tornado_show, wallpaper, warp_menu
from .deck import KEYS as KEY_COUNT, RING_TURN
from .gauges import Dashboard
from ...map.linkmap import FANS
from ..monitor import MonitorSwitch
from ...screensaver.control import Switch
from ...pc import config
from .shortcuts import Shortcuts, launch_keys
from ...engine.state import FAN_WAYS, SYNC_STARTS
from .warp_page import Warp, said, turn_said

STEP_BRIGHT = 2          # percent per rotation unit reported by the deck
STEP_FAN = 2
FAN_MIN, FAN_MAX = 10, 100
FAN_DEFAULT = 50
DOUBLE_TAP_S = 0.4       # two presses of the fans' knob within this are a double tap (a desktop's usual double-click time)
SETTLE_S = 0.6           # the fans follow a new way this long after the last double tap
SECOND_MIN = 20          # a slave's hub runs no fan under this (linkhub.FAN_FLOOR): the knob's lowest in PC 2 and SYNC
WAY_SAID = {'pc1': 'PC 1', 'pc2': 'PC 2', 'sync': 'SYNC'}
SHOW_FADE_S = 0.3        # the gauges and Tornado Mode's show give way to each other over this long: neither pops
# When Time Warp goes off, the lights go back to the brightness the left dial
# had set before it (True), or stay at 100 % (False: Time Warp going on sets
# the saved brightness to 100, as a press of the dial does).
# Either way the saved brightness is always what the lights come back to, so an
# app restart in the middle of Time Warp (which is off after it) lands where
# Off would have: True never writes it, False writes 100 as Time Warp goes on.
BRIGHTNESS_BACK = True

# The left key of the third row shows the theme the lights are on and opens the theme
# page (theme_menu.KEY), which then has every key until its Back key. Which themes the
# page offers is theme_menu.THEMES.
THEMES_KEY = theme_menu.KEY
THEME_KEY_IDLE = 0.22    # the key's colour while the lights are on a scene the page does not offer
# The bottom row is empty: no picture, and a press does nothing. A scene colours six keys
# of its own (anims.DECK_KEYS: the row under the screen and the third row), and every key
# of the third row wears a picture, so each empty key shows what the scene painted for
# the key above it: the empty tiles match the theme, in the theme's own key colours.
EMPTY_KEYS = {9: 6, 10: 7, 11: 8}       # an empty key -> the key whose colour it shows
# The middle key of the third row, between the theme key and the Time Warp key, turns the
# full-screen screen saver on and off. The themes still paint this key (it is one
# of anims.DECK_KEYS, and their looks are left as they are): its picture covers their
# colour once it is drawn, and until then the key shows the theme's own colour.
# As it starts the screen saver the wallpaper page takes the deck's whole glass
# (wallpaper.py), until that page's Back key, a press where this key is under the
# picture, or the screen saver ending any other way.
SCREEN_KEY = wallpaper.KEY
# The top-right key puts the monitor to sleep (and asks for it back): rest for
# the OLED on demand. It too stays one of the themes' six keys under its picture.
MONITOR_KEY = 2
# The right key of the third row opens the Time Warp page (warp_menu.KEY), which then
# has every key until its Back key. It stays one of the six too.
WARP_KEY = warp_menu.KEY
# The top-left key opens the number pad page (numpad.KEY), which then has every
# key until its Back key. It stays one of anims.DECK_KEYS under its picture, as
# keys 2 and 6 to 8 do.
PAD_KEY = numpad.KEY
# The key right of it starts a dictation and opens the dictation page (dictation.KEY),
# where this PC's config names a dictation service: the page then has the deck's whole
# glass until its Back key or until the dictation ends. It stays one of
# anims.DECK_KEYS under its picture too; on a PC with no such service it is a colour key.
TALK_KEY = dictation.KEY
# A press from the case viewer's drawn deck names what its key showed
# (deck_press.KEYS, the same names). One entry a name: the page its key is on,
# the key there, and what it does, through the same code as the real key
# (remote()). The app keys and the monitor and screen saver keys have none:
# they cannot be pressed from there. The
# number pad's key and its whole page have none and never get one: a press from
# there must never type (numpad.py). The dictation key and its page's Back have
# none and never get one: a microphone is turned on at the real deck alone
# (dictation.py). A
# name added here is added to deck_press.KEYS too. Both dials, as their real
# knobs (on_event): the left the brightness or the blades' way, the right the
# fans' speed.
REMOTE_KEYS = {
    'themes:open': ('main', THEMES_KEY, 'themes'),
    'themes:back': ('themes', theme_menu.BACK, 'leave'),
    'themes:prev': ('themes', theme_menu.PREV, 'turn'),
    'themes:next': ('themes', theme_menu.NEXT, 'turn'),
    # a theme's key is where its sheet puts it (remote_names): no one key here
    **{f'theme:{name}': ('themes', None, 'theme') for name in theme_menu.NAMES},
    'warp:open': ('main', WARP_KEY, 'open'),
    'warp:back': ('time-warp', warp_menu.BACK, 'back'),
    'warp:off': ('time-warp', warp_menu.OFF, 'choose'),
    'warp:theme': ('time-warp', warp_menu.THEME, 'choose'),
    **{f'warp:{name}': ('time-warp', key, 'choose') for key, (name, _) in warp_menu.COLORS.items()},
}
REMOTE_DIALS = {'left': 0, 'right': 1}


def remote_names(page, sheet=0, themes=theme_menu.THEMES):
    """What the case viewer calls each key of `page` ('main', 'themes', 'time-warp'
    or 'number-pad') when it is pressed there: the names remote() takes, None for
    a key that cannot be pressed from there (every key of the number pad). The
    drawn deck is handed these with its pictures (deck_view), so it never works
    a name out by itself. sheet, themes: for the theme page, which nine of which
    themes it shows; a theme's key is named for its theme, an arrow only where it
    leads to a sheet, and a theme no press may name (deck_press.KEYS) has none."""
    names = [None] * KEY_COUNT
    for name, (on, key, _) in REMOTE_KEYS.items():
        if on == page and key is not None:
            names[key] = name
    if page == 'themes':
        before, after = theme_menu.arrows(sheet, themes)
        if not before:
            names[theme_menu.PREV] = None
        if not after:
            names[theme_menu.NEXT] = None
        for key, (name, _) in theme_menu.on(sheet, themes).items():
            names[key] = f'theme:{name}' if f'theme:{name}' in REMOTE_KEYS else None
    return tuple(names)


def _smooth(share):
    """0..1 eased at both ends (smoothstep), for a fade."""
    share = max(0.0, min(1.0, share))
    return share * share * (3.0 - 2.0 * share)


def screen_icon(scene, missing=None):
    """The screen saver key's picture for the lights' scene: the theme's own
    (themes/<theme>/screensaver_key.py; a theme of a PC's own that brings none, or whose
    own fails, has one made from its two colours, key_icons.made), and beads' for a scene
    that is no theme of the deck's, as the screen saver itself shows beads' for a scene
    with none of its own. missing(name): that picture was looked for and is not there
    (deck_icons.IconBank.missing); with it, a theme of the project's whose picture failed
    gets beads' too."""
    icon = f"screen_{scene if scene in theme_menu.NAMES else 'beads'}"
    return 'screen_beads' if missing is not None and missing(icon) else icon


def paint_empty_keys(keys):
    """The empty keys' colours (EMPTY_KEYS): what the scene painted for the keys above
    them, taken before those keys' own fallback colours go over it. They change when
    the scene's own keys do, so no oftener than a scene may repaint a key."""
    for empty, above in EMPTY_KEYS.items():
        keys[empty] = keys[above]


def paint_theme_key(keys, scene, t, themes=theme_menu.THEMES):
    """The theme key's colour under its picture (the picture covers it once it is
    drawn): the colour of the theme the lights are on, breathing; the first theme's,
    dim, while they are on a scene the page does not offer."""
    rgb = theme_menu.color(scene, themes)
    if rgb is not None:
        v = 0.88 + 0.12 * math.cos(t * 1.6)
    elif themes:
        rgb, v = next(entry for entry in themes if entry is not None)[1], THEME_KEY_IDLE
    else:
        return
    keys[THEMES_KEY] = (rgb[0] * v, rgb[1] * v, rgb[2] * v)


# how the dials' light rings feel a turn (Dials)
RIDE_S = 0.045           # s: how closely the light riding a knob follows it
STIR_PER_UNIT = 0.1      # stir from one rotate unit
STIR_S = 1.4             # s: a turn's stir dies away


class Dial:
    """One knob as the ring looks see it. angle: turns clockwise from the top
    of the knob where its light rides (it follows the knob on a short spring, so
    it glides between clicks and settles); spin: turns a second; stir: 0..1, how
    hard it has been turned lately; pressed: s since the last press (None before
    one); level: 0..1, what it sets (brightness, fan duty); whirl: turns run by
    the level (one a second at full), a phase for a ring that flows with it."""
    __slots__ = ('angle', 'spin', 'stir', 'pressed', 'level', 'whirl', 'target')

    def __init__(self):
        self.angle = self.spin = self.stir = self.level = self.whirl = self.target = 0.0
        self.pressed = None

    def ride(self, a):
        """(head, trail), 0..1 each, at ring angle a (turns): the light riding the
        knob, a soft spot under its angle that wakes with a turn (one click shows)
        and fades with the stir, and the trail it leaves behind, longer the faster
        it turns. The spot is wide enough to look the same between two LEDs."""
        awake = min(1.0, 3.0 * self.stir)
        if awake <= 0.0:
            return 0.0, 0.0
        d = (a - self.angle + 0.5) % 1.0 - 0.5          # turns ahead of the light
        head = awake * math.exp(-d * d / 0.0288)        # sigma 0.12 turn
        behind = -d if self.spin >= 0.0 else d
        speed = min(2.0, abs(self.spin))
        trail = awake * min(1.0, 2.0 * speed) * math.exp(-behind / (0.08 + 0.1 * speed)) if behind > 0.0 else 0.0
        return head, trail


class Dials:
    """The two knobs' motion for the ring looks: turns and presses arrive on the
    deck's input thread, step() moves them on the frame thread."""

    def __init__(self):
        self.lock = threading.Lock()
        self.knobs = (Dial(), Dial())
        self._turned = [0, 0]      # rotate units since the last step
        self._pressed = [False, False]

    def turn(self, enc, units):
        with self.lock:
            self._turned[enc] += units

    def press(self, enc):
        with self.lock:
            self._pressed[enc] = True

    def step(self, dt, levels):
        """Move both knobs on by dt; levels = (left, right) as 0..1. The light
        is a critically damped spring after the knob, solved exactly, so a long
        frame never overshoots."""
        with self.lock:
            turned, self._turned = self._turned, [0, 0]
            pressed, self._pressed = self._pressed, [False, False]
        dt = min(dt, 0.25)
        w = 1.0 / RIDE_S
        fade = math.exp(-w * dt)
        for knob, units, press, level in zip(self.knobs, turned, pressed, levels):
            knob.target += units / RING_TURN
            knob.stir = min(1.0, knob.stir * math.exp(-dt / STIR_S) + STIR_PER_UNIT * abs(units))
            d, v = knob.angle - knob.target, knob.spin
            c = v + w * d
            knob.angle = knob.target + (d + c * dt) * fade
            knob.spin = (v - w * c * dt) * fade
            if knob.spin * knob.spin < 1e-12 and abs(knob.angle - knob.target) < 1e-6:
                knob.spin, knob.angle = 0.0, knob.target
            if press:
                knob.pressed = 0.0
            elif knob.pressed is not None:
                knob.pressed += dt
            knob.level = level
            knob.whirl += level * dt
        return self.knobs


class Controls:
    def __init__(self, state, telemetry, second=None, second_rpm=None, launchers=None):
        self.state = state
        self.telemetry = telemetry
        # The fans' dial (the top of this file). second(): are a slave's fans on
        # this dial now. second_rpm(percent): the speed to show for them at a percent,
        # or None for none. Neither is there in a test or a tool unless handed in, so
        # the knob is then the plain fans' knob.
        self.second = second
        self.second_rpm = second_rpm
        self.clock = time.monotonic     # the fans' knob's clock (a test hands in its own)
        self.way_shown = None     # the way the knob was stepped to and the fans do not go by yet; None: the state's
        self.way_at = None        # when the knob was last stepped (monotonic): the gauge shows the three names a while
        self.press_at = None      # a press of the fans' knob that may yet be the first of a double tap
        self.pressed = {}         # picture key -> monotonic time it went down (for its squeeze)
        # Tornado Mode (tornado.py): replaced whole as it moves on, read whole by the
        # frame thread and the deck's two output threads; in memory only. down: when
        # each of the real deck's knobs went down (None while it is up); before: what a
        # press could change, as it stood just before each knob went down (_take_back);
        # storm_keys: its show had the keys at the last look (_storm). cards_ready():
        # can the graphics cards' fans be driven (cardfans), for the screen's count.
        self.storm = tornado.OFF
        self.down = [None, None]
        self.before = [None, None]
        self.storm_keys = False
        self.show_failed = False
        # the screen's own notes (its thread alone): when the show came onto it, its last
        # picture, and when it left: the two cross over SHOW_FADE_S (draw_overlay)
        self.show_since = self.show_last = self.show_left = None
        self.cards_ready = None
        self.dashboard = Dashboard(telemetry)
        # which keys open a program, and which: this PC's own (its config's launchers, read
        # once, here), or the ones handed in. {deck key: (picture, what it opens)}
        self.launchers = launch_keys(config.get()['launchers']) if launchers is None else dict(launchers)
        self.shortcuts = Shortcuts()
        self.shortcuts.launchers = self.launchers
        self.screensaver = Switch()
        self.monitor = MonitorSwitch()
        self.dials = Dials()
        # the Time Warp page and what the fans hold: replaced whole on each press,
        # read whole by the frame thread (fanhold.Hold) and the deck's output
        # thread; in memory only, so Time Warp is off after a restart
        self.warp = Warp()
        # the number pad page, replaced whole on each press like the Time Warp
        # page; in memory only. What its keys type goes to the typist and is
        # kept nowhere (numpad.py).
        self.pad = numpad.Pad()
        # The opening of the page (Pad.since) the deck has drawn in full, set by
        # the deck's output thread (engine.Deck.send): the page's keys type only
        # once the owner can see them, never while a slow or hung deck still
        # shows the main page under their finger. And when the page last closed,
        # or a press after that was last held back: the main page's keys act
        # only once the deck has had no press for numpad.QUIET_S, so a slip onto
        # Back while typing does not turn the next digits into the main page's
        # launchers, the monitor's sleep, the screen saver or the theme page.
        self.pad_shown = None
        self.pad_left = float('-inf')
        # And whether the deck has drawn the main page again since the number pad page
        # closed (engine.Deck.send, once it has rolled in): until then a slow or hung deck
        # still shows the pad's digits under the finger, and the main page's keys act only
        # after both this and the quiet second.
        self.main_shown = True
        # The number pad's way to type. Nothing is ever typed (numpad.NoTyper)
        # until the real app hands its Typer over (engine.run, from app.py), so
        # a test or a tool that presses keys cannot type into the owner's desktop.
        self.typer = numpad.NoTyper()
        # the dictation page, replaced whole like the two pages above; in memory only.
        # And the app's way to this PC's dictation service: none (dictation.NoLine, no key
        # and nothing to start) until the real app hands its Line over (engine.run, from
        # app.py), so a test or a tool that presses keys cannot turn a microphone on.
        self.talk = dictation.Talk()
        self.line = dictation.NoLine()
        # When a picture of the dictation page last reached the deck (engine.Deck._send_glass;
        # the page's opening until the first does): a dictation whose page reaches no deck
        # is stopped (unseen). And when that page last closed, or a press after that was
        # last held back: the keys of the page under it act only once the deck has had no
        # press for numpad.QUIET_S, whichever page that is.
        self.talk_drawn = float('-inf')
        self.talk_left = float('-inf')
        # the wallpaper page, replaced whole like the pages above; in memory only. It goes
        # with the screen saver (_wall_tick). follows: the page also opens by itself whenever
        # a screen saver shows; only the app itself says so (engine.run), so a test or a tool
        # with a Controls never has its page opened by the owner's own screen saver. wall_left:
        # when Back last closed the page, or a press after that was last held back, for the
        # quiet second as after the dictation page. wall_held: a key closed the page and the
        # screen saver may still show (it is stopping, or it is one Back cannot stop): the
        # page is not opened again by itself until that one is gone; wall_closed is when.
        self.wall = wallpaper.Wall()
        self.follows = False
        self.wall_left = float('-inf')
        self.wall_held = False
        self.wall_closed = float('-inf')
        # the theme page, replaced whole on each press like the pages above; in memory only
        # (which theme is chosen is the state's scene, never the page's). themes: the list
        # the page offers, theme_menu.THEMES unless a test or a tool hands in its own.
        # picker_left: when the page's Back last closed it, or a press where Back was has
        # last been held back since: the main page's key in that place (the dictation key,
        # where this PC has one) does nothing for theme_menu.GUARD_S after, so Back pressed
        # twice, or three times, is not that key.
        self.picker = theme_page.Picker()
        self.themes = theme_menu.THEMES
        self.picker_left = float('-inf')

    @property
    def brightness(self):
        with self.state.lock:
            return self.state.data['brightness_percent']

    @property
    def fan(self):
        return self.fans_face()[1]

    def there(self):
        """Are a slave's fans on this dial now. Never raises."""
        try:
            return bool(self.second is not None and self.second())
        except Exception:
            return False

    def fans_face(self, now=None):
        """What the fans' gauge shows: (way, number, stepped). way is 'fans' while no
        slave's fans are on the dial (the plain gauge, this PC's
        number), else 'pc1', 'pc2' or 'sync', the way the knob shows, with its number.
        stepped: seconds since the knob was last stepped to another way, None when it
        never was. Takes no lock: the frame thread and the screen's thread ask."""
        settings = self.state.view()
        if not self.there():
            return 'fans', settings['fan_percent'], None
        dial = settings['fan_dial']
        way = self.way_shown or dial['way']
        # The number of the way that shows, as it will be once the fans go by it: SYNC
        # begins at 50 whenever the dial comes into it, and coming out of SYNC a PC
        # keeps what SYNC stood at (state.State.dial).
        number = (dial[way] if way == dial['way'] or (way != 'sync' and dial['way'] != 'sync')
                  else SYNC_STARTS if way == 'sync' else dial['sync'])
        at = self.way_at
        return way, number, None if at is None else (self.clock() if now is None else now) - at

    def _settle(self):
        """The way the knob shows becomes the way the fans go by."""
        way, self.way_shown = self.way_shown, None
        if way is not None and way != self.state.data['fan_dial']['way']:
            self.state.dial(way=way)

    def _fan_turn(self, units):
        if not self.there():                                    # the plain fans' knob
            self.state.controls({'fan_percent': max(FAN_MIN, min(FAN_MAX, self.state.data['fan_percent'] + units * STEP_FAN))})
            return
        self._settle()                                          # a turn is for the way that shows: the fans go by it now
        dial = self.state.data['fan_dial']
        least = FAN_MIN if dial['way'] == 'pc1' else SECOND_MIN
        self.state.dial(number=max(least, min(FAN_MAX, dial[dial['way']] + units * STEP_FAN)))

    def _fan_press(self, now):
        if not self.there():                                    # the plain fans' knob: 50 at once
            self.press_at = None
            self.state.controls({'fan_percent': FAN_DEFAULT})
        elif self.press_at is not None and now - self.press_at <= DOUBLE_TAP_S:
            self.press_at = None                                # the second of two: the next way
            shown = self.way_shown or self.state.data['fan_dial']['way']
            self.way_shown, self.way_at = FAN_WAYS[(FAN_WAYS.index(shown) + 1) % len(FAN_WAYS)], now
            print(f"deck: the fans' dial -> {WAY_SAID[self.way_shown]}", flush=True)
        else:
            self.press_at = now                                 # one press, or the first of two: time will tell (tick)

    def tick(self, now=None):
        """What waits on time, asked often on the deck's input thread (engine.Deck):
        a single press of the fans' knob does its work once it cannot be the first of
        a double tap any more, the fans go by a new way once it has stood, and Tornado
        Mode moves on (tornado.Storm.tick)."""
        with self.state.lock:
            now = self.clock() if now is None else now
            there = self.there()
            if self.press_at is not None and now - self.press_at > DOUBLE_TAP_S:
                self.press_at = None
                if there:
                    self._settle()
                    self.state.dial(number=FAN_DEFAULT)
                else:
                    self.state.controls({'fan_percent': FAN_DEFAULT})
            if self.way_shown is not None:
                if not there:
                    self.way_shown = None                       # that PC went: the way the fans went by stands
                elif now - self.way_at >= SETTLE_S:
                    self._settle()
            self._storm(self.storm.tick(now))                   # Tornado Mode: its holds, its code's wait, its countdown
            if self.talk.page:                                  # a dictation that ended by itself takes its page with it
                why = self.line.over()
                if why is not None:
                    self._close_talk(time.monotonic(), why)
            self._wall_tick(time.monotonic())                   # the wallpaper page goes with the screen saver

    @property
    def status(self):
        return self.telemetry.fan_error()[:40]

    def on_event(self, ev, real=True):
        """An event of the deck (deck.Deck.events). real: it is the deck's own,
        read from the hardware (engine.Deck._read); remote() hands a dial on
        with False. Only a real key event can reach the number pad's typist."""
        with self.state.lock:
            kind = ev[0]
            storm = self.storm
            # Tornado Mode has the knobs from the hold that arms it until the fans go, and the
            # fans' knob for as long as they blow: a turn or a press then does nothing. While the
            # wallpaper page has the glass the real deck's knobs are its own: a press of either
            # steps the theme (_step_theme), while the fans blow too, and the fans' knob does
            # nothing else (the fans are not set from there)
            walled = real and self._walled()
            step = kind == 'enc' and ev[2] and walled
            idle = kind in ('rotate', 'enc') and (storm.has_knobs or (ev[1] == 1 and not step and (storm.blowing or walled)))
            if kind == 'key' and ev[2] and self.storm_keys and not storm.has_keys(self.clock()):
                self._storm(storm)          # the show let the keys go since the last look (tick): the quiet second starts now
            if kind == 'enc' and real and ev[2]:
                self.before[ev[1]] = self._before()     # as it stands before this press does anything
            if kind == 'rotate':
                self.dials.turn(ev[1], ev[2])       # the ring's light moves even at a stop
                if idle:
                    pass
                elif ev[1] == 0 and self.warp.choice is not None:
                    self._blades(self.warp.turned(ev[2]))   # Time Warp: the blades' way, not the brightness
                elif ev[1] == 0:
                    value = max(0, min(100, self.brightness + ev[2] * STEP_BRIGHT))
                    self.state.controls({'brightness_percent': value})
                else:
                    self._fan_turn(ev[2])
            elif kind == 'enc' and ev[2]:
                self.dials.press(ev[1])
                if idle:
                    pass
                elif step:
                    self._step_theme(1 if ev[1] == 1 else -1)    # the wallpaper page: the next theme, or the one before
                elif ev[1] == 0 and self.warp.choice is not None:
                    self._blades(self.warp.stood())          # Time Warp: back to standing still
                elif ev[1] == 0:
                    self.state.controls({'brightness_percent': 100})
                else:
                    self._fan_press(self.clock())
            elif kind == 'key' and ev[2] and storm.has_keys(self.clock()):
                # Tornado Mode's show has every key: none does its own job, and only
                # the real deck's own press of the code's lit key does anything
                if real:
                    self._storm(storm.key(ev[1], self.clock()))
            elif kind == 'key' and ev[2] and self.talk.page:
                # the dictation page has every key until Back: none does its own job
                self._talk_key(ev[1], time.monotonic(), real)
            elif kind == 'key' and ev[2] and time.monotonic() - self.talk_left < numpad.QUIET_S:
                self.talk_left = time.monotonic()   # the dictation page just closed and the presses go on: none is the
                                                    # page's under it, whichever that is, until the deck is quiet
            elif kind == 'key' and ev[2] and self.wall.page:
                # the wallpaper page has every key: Back and the screen saver's own end it, no other does anything
                self._wall_key(ev[1], time.monotonic(), real)
            elif kind == 'key' and ev[2] and time.monotonic() - self.wall_left < numpad.QUIET_S:
                self.wall_left = time.monotonic()   # Back just closed the wallpaper page and the presses go on: none is
                                                    # the page's under it until the deck is quiet
            elif kind == 'key' and ev[2] and self.pad.page:
                # the number pad page has every key until Back: none does its own job
                self._pad_key(ev[1], time.monotonic(), real)
            elif kind == 'key' and ev[2] and self.warp.page:
                # the Time Warp page has every key until Back: none does its own job
                self._page_key(ev[1], time.monotonic())
            elif kind == 'key' and ev[2] and self.picker.page:
                # the theme page has every key until Back: none does its own job
                self._picker_key(ev[1], time.monotonic())
            elif kind == 'key' and ev[2] and (not self.main_shown or time.monotonic() - self.pad_left < numpad.QUIET_S):
                self.pad_left = time.monotonic()    # the page just closed and the presses go on:
                                                    # none is the main page's until the deck is quiet
            elif (kind == 'key' and ev[2] and ev[1] == theme_menu.BACK
                  and time.monotonic() - self.picker_left < theme_menu.GUARD_S):
                self.picker_left = time.monotonic()     # the theme page's Back, pressed again: not the key now under it
            elif kind == 'key' and ev[2] and ev[1] == THEMES_KEY:
                self._open_picker()
            elif kind == 'key' and ev[2] and ev[1] == WARP_KEY:
                self._open_page()
            elif kind == 'key' and ev[2] and ev[1] == PAD_KEY:
                self._open_pad()
            elif kind == 'key' and ev[2] and ev[1] == TALK_KEY and self.line.wired:
                self._open_talk(time.monotonic(), real)
            elif kind == 'key' and ev[2] and ev[1] in self.launchers:
                self.pressed[ev[1]] = time.monotonic()
                self.shortcuts.press(ev[1])
            elif kind == 'key' and ev[2] and ev[1] == MONITOR_KEY:
                self.pressed[ev[1]] = time.monotonic()
                self.monitor.press()
            elif kind == 'key' and ev[2] and ev[1] == SCREEN_KEY:
                self.pressed[ev[1]] = time.monotonic()
                if self.screensaver.press() == 'start' and real:
                    self._open_wall(time.monotonic())           # the deck wears its wallpaper with the monitor
            if kind == 'enc' and real:
                self._knob(ev[1], ev[2], self.clock())

    def _before(self):
        """What a press of a knob can change, as it stands now (_take_back)."""
        data = self.state.data
        return (data['brightness_percent'], self.warp, data['fan_percent'], dict(data['fan_dial']),
                self.way_shown, self.way_at)

    def _walled(self):
        """The wallpaper page has the deck's glass (no dictation page over it): the real
        deck's knobs are its own (on_event, _knob)."""
        return self.wall.page and not self.talk.page

    def _knob(self, enc, down, now):
        """The real deck's knob `enc` went down or came up, after whatever its press
        does by itself was done. Both down together are Tornado Mode's hold: to arm
        it from the main page, or to end it from anywhere but the wallpaper page,
        whose knobs set no fan."""
        self.down[enc] = now if down else None
        if not down:
            self._storm(self.storm.let_go(now))
        elif None not in self.down and not self._walled() and (
                self.storm.stage != 'off'
                or not (self.pad.page or self.warp.page or self.picker.page or self.talk.page or self.wall.page)):
            self._take_back()
            self._storm(self.storm.both(now))

    def _take_back(self):
        """Both knobs are down: the two presses are the hold, so what each did as a
        press by itself is put back as it stood before the first of them (before).
        Only what a press does is touched, and only where it still stands as the
        press left it: a turn made meanwhile stays."""
        first = min((0, 1), key=lambda enc: self.down[enc])
        brightness, warp, fan, dial, way_shown, way_at = self.before[first]
        self.press_at = None            # the fans' knob's press: not one of its own, nor the first of a double tap
        self.way_shown, self.way_at = way_shown, way_at
        data = self.state.data
        if data['brightness_percent'] == 100 != brightness:
            self.state.controls({'brightness_percent': brightness})
        if self.warp is not warp and (self.warp.choice, self.warp.page) == (warp.choice, warp.page):
            self.warp = warp
        way = dial['way']
        if not self.there():            # the plain fans' knob: its press set this PC's fans
            if data['fan_percent'] == FAN_DEFAULT != fan:
                self.state.controls({'fan_percent': fan})
        elif data['fan_dial']['way'] == way and data['fan_dial'][way] == FAN_DEFAULT != dial[way]:
            self.state.dial(number=dial[way])

    def _storm(self, storm):
        """Tornado Mode moved on, or time went by (tornado.Storm): a stage's beginning is
        said in the log, the fans are told when they are to blow and when to stop, and
        when its show gives the keys back the main page's keys act only once the deck
        has been quiet, as after the number pad page (pad_left)."""
        old, self.storm = self.storm, storm
        if storm.stage != old.stage and (storm.stage != 'off' or old.stage == 'arming'):
            why = f' ({storm.why})' if storm.stage in ('off', 'aborted', 'calm') and storm.why else ''
            print(f"deck: tornado mode: {tornado.SAID[storm.stage]}{why}", flush=True)
        if storm.blowing != old.blowing:
            self.state.blow(storm.blowing)
        has = storm.has_keys(self.clock())
        if self.storm_keys and not has:
            self.pad_left = time.monotonic()
        self.storm_keys = has

    def knobs_up(self):
        """A deck was just opened (engine.Deck): neither of its knobs counts as held
        (one that dropped with a knob down never said that it came up), and a hold
        that was arming Tornado Mode is over."""
        with self.state.lock:
            self.down = [None, None]
            self._storm(self.storm.let_go(self.clock()))

    def fan_level(self):
        """What the fans' knob's ring goes by, 0..1: the dial's number, and full while
        Tornado Mode blows."""
        return 1.0 if self.storm.blowing else self.fans_face()[1] / 100

    def wind(self):
        """What Tornado Mode's screen can say of the air (tornado.Wind): the fans driven
        and their speeds added up. This PC's are read; a slave's are worked out
        from the percent it is told (fan_speeds), since nothing comes back from a slave."""
        (fans, rpm), (cards, cards_rpm) = self.telemetry.fan_speeds({str(ch) for ch in FANS})
        try:
            driven = bool(self.cards_ready is not None and self.cards_ready())
        except Exception:
            driven = False
        if driven:
            fans, rpm = fans + cards, rpm + cards_rpm
        second = self.there()
        if second and self.second_rpm is not None:
            try:
                more, more_rpm = self.second_rpm.total(100)
                fans, rpm = fans + more, rpm + more_rpm
            except Exception:
                pass
        return tornado.Wind(fans, rpm if fans else None, driven, second)

    def remote(self, press):
        """A press from the case viewer's drawn deck, checked by deck_press.check,
        on the deck's input thread like the real ones (engine.Deck): exactly what
        the same press on the real deck does, through the same code. A key comes
        by what it showed, never its number, so it is found here by its meaning:
        the page's picture may be a moment behind the deck, whose key in that
        place may do something else by now. A theme's key and a Time Warp choice
        work with their page open or not; the theme page's Back and its arrows
        only while it is open, and the theme key opens it only from the main
        page; the dials go through on_event as the real knobs' turns
        and presses do: the left the brightness, or the blades' way while Time
        Warp is on, the right the fans' speed (its steps, its 10 to 100 %, its
        press back to 50 %), and their rings ride. Nothing here types: no
        name stands for a key of the number pad page, and a dial never types.
        While that page is on the keys the Time Warp key is not on the deck, so
        its name opens nothing."""
        with self.state.lock:
            if self.storm.has_keys(self.clock()) or self.storm.has_knobs:
                return                          # Tornado Mode's show has the deck: nothing from there
            if 'dial' in press:
                enc = REMOTE_DIALS[press['dial']]
                self.on_event(('enc', enc, True) if press.get('press') else ('rotate', enc, press['turn']), real=False)
                return
            _, key, does = REMOTE_KEYS[press['key']]
            if does == 'theme':                 # a theme's key, the theme page open or not
                name = press['key'].partition(':')[2]
                on_key = self.picker.key_of(name, self.themes)
                if on_key is not None:          # its squeeze on the deck, as a real press, where the page shows it
                    self.picker = self.picker.squeezed(on_key, time.monotonic())
                self._theme(name, remote=True)
            elif does == 'themes':              # the theme key: the page, from the main page alone
                if not (self.picker.page or self.warp.page or self.pad.page):
                    self._open_picker()
            elif does in ('leave', 'turn'):     # the theme page's Back and its arrows: only while it is open
                if self.picker.page:
                    self._picker_key(key, time.monotonic(), remote=True)
            elif does == 'open':                # the Time Warp key: the page, unless it is open
                if not (self.warp.page or self.pad.page or self.picker.page):
                    self._open_page()
            elif does == 'back':                # its Back key: only while the page is open
                if self.warp.page:
                    self._page_key(key, time.monotonic(), remote=True)
            else:                               # a choice on the page, open or not
                self._page_key(key, time.monotonic(), remote=True)

    def _open_page(self):
        """The Time Warp key: its squeeze, and the page on the keys."""
        self.pressed[WARP_KEY] = time.monotonic()
        self.warp = self.warp.opened()

    def _open_pad(self):
        """The number pad key: its squeeze, the page on the keys, and the
        typist woken so its keyboard is there before the first digit."""
        now = time.monotonic()
        self.pressed[PAD_KEY] = now
        self.pad_shown = None
        self.pad = self.pad.opened(now)
        self.typer.wake()
        print("deck: number pad on", flush=True)

    def pad_settled(self, now):
        """The deck's output thread, each pass: a press on the number pad page is
        let go once its squeeze is over, not kept until the next key (numpad.py)."""
        pad = self.pad
        if pad.settled(now) is not pad:
            with self.state.lock:
                if self.pad is pad:
                    self.pad = pad.settled(now)

    def _pad_key(self, key, now, real):
        """A key of the number pad page (on_event alone calls this): Back
        leaves the page, any other is typed once by the typist. Only for the
        real deck's own press, and a typing key only once the deck has drawn
        this opening of the page (pad_shown): until then what is under the
        finger is still the main page. Which key it was is said and kept
        nowhere."""
        if not real or (key != numpad.BACK and self.pad_shown != self.pad.since):
            return
        pad, char = self.pad.press(key, now)
        if not pad.page:
            self.pad_left, self.main_shown = now, False
            print("deck: number pad off", flush=True)
        self.pad = pad
        if char is not None:
            self.typer.tap(char)

    def _open_talk(self, now, real):
        """The dictation key (on_event alone calls this): its squeeze, and where the
        service's door is there, a dictation begun and its page on the deck's glass. Only
        for the real deck's own press."""
        if not real:
            return
        self.pressed[TALK_KEY] = now
        if self.line.there() and self.line.begin():
            self.talk, self.talk_drawn = dictation.Talk(True, now), now
            print("deck: dictation on", flush=True)

    def _talk_key(self, key, now, real):
        """A key of the dictation page (on_event alone calls this): Back stops the
        dictation and leaves the page, and no other key does anything. Only for the real
        deck's own press."""
        if real and key == dictation.BACK:
            self._close_talk(now)

    def _close_talk(self, now, why=None):
        """The dictation is over, by Back or by itself (why: a key of dictation.ENDED):
        the connection is closed, which stops the service listening, and the page leaves
        the glass. The keys of the page under it act only once the deck has been quiet
        (talk_left), and the main page's only once the deck has drawn it again too, as
        after the number pad page: Back is where a colour of the Time Warp page is, and
        where a theme of the theme page can be."""
        self.line.end()
        self.talk = dictation.Talk()
        self.talk_left = self.pad_left = now
        self.main_shown = False
        print("deck: dictation off" + (f" ({dictation.ENDED[why]})" if why else ""), flush=True)

    def unseen(self):
        """No picture of the dictation page has reached a deck for dictation.GONE_S
        (engine.run, the frame thread): the dictation is stopped, since nothing shows
        that it is going."""
        with self.state.lock:
            if self.talk.page:
                self._close_talk(time.monotonic(), 'unseen')

    def _open_wall(self, now, seen=False):
        """The wallpaper page takes the deck's glass (on_event, as the screen saver's key
        starts one; _wall_tick, for one that shows already: seen)."""
        self.wall, self.wall_held = wallpaper.Wall(True, now, seen), False
        self.pad_shown = None           # a number pad page under it is not on the keys now: it types nothing
        print("deck: wallpaper on", flush=True)

    def _wall_key(self, key, now, real):
        """A key of the wallpaper page (on_event alone calls this): Back stops the screen
        saver and leaves the page; the place of the screen saver's own key does what that
        key always does, and where that is a stop the page leaves with it; no other key
        does anything. Only for the real deck's own press."""
        if not real:
            return
        if key == wallpaper.BACK:
            self.screensaver.end()
            self._close_wall(now, quiet=True)
        elif key == SCREEN_KEY and self.screensaver.press() == 'stop':
            self._close_wall(now)

    def _close_wall(self, now, why=None, quiet=False):
        """The wallpaper page leaves the glass: by a key, or by itself (why: a key of
        wallpaper.ENDED). After a key the page is not opened again by itself until the
        screen saver it was closed on is gone (wall_held). However it closed, the glass
        shows the picture a moment longer (for as long as a slow or hung deck takes), so
        the main page's keys act only once the deck has drawn it again (main_shown), and
        a number pad page under it types only once the deck has drawn that again
        (pad_shown), as after the number pad page. quiet: Back closed it, and Back is
        where a colour of the Time Warp page is and where a theme of the theme page can
        be, so the keys of the page under it also wait until the deck has been quiet
        (wall_left)."""
        self.wall = wallpaper.Wall()
        self.main_shown, self.pad_shown = False, None
        if why is None:
            self.wall_held, self.wall_closed = True, now
        if quiet:
            self.wall_left = self.pad_left = now
        print("deck: wallpaper off" + (f" ({wallpaper.ENDED[why]})" if why else ""), flush=True)

    def _wall_tick(self, now):
        """The wallpaper page goes with the screen saver (tick): it closes when the one
        that was seen showing shows no longer, or when none has shown wallpaper.START_S
        after the key; and where the app itself says so (follows) it opens for a screen
        saver that shows without it, unless a key just closed it on that one. The screen
        saver's lock is looked at only where one of those can come of it."""
        wall = self.wall
        if not (wall.page or self.wall_held or self.follows):
            return
        on = bool(self.screensaver.on)
        if wall.page:
            if on:
                if not wall.seen:
                    self.wall = wall._replace(seen=True)
            elif wall.seen:
                self._close_wall(now, 'ended')
            elif now - wall.since >= wallpaper.START_S:
                self._close_wall(now, 'absent')
        elif self.wall_held:
            if not on and now - self.wall_closed >= wallpaper.START_S:
                self.wall_held = False
        elif on and self.follows:
            self._open_wall(now, seen=True)

    def _page_key(self, key, now, remote=False):
        """A key of the Time Warp page (warp_menu): the next Warp."""
        warp = self.warp.press(key, now)
        if warp.choice != self.warp.choice:
            print(f"deck: time warp -> {said(warp.choice)}{' (remote)' if remote else ''}", flush=True)
            if self.warp.choice is None and not BRIGHTNESS_BACK:
                self.state.controls({'brightness_percent': 100})
        self.warp = warp

    def _open_picker(self):
        """The theme key: its squeeze, and the theme page on the keys, on the sheet the
        lights' theme is on."""
        now = time.monotonic()
        self.pressed[THEMES_KEY] = now
        self.picker = self.picker.opened(self.state.data['scene'], now, self.themes)

    def _picker_key(self, key, now, remote=False):
        """A key of the theme page (theme_menu): the next Picker, and the theme it chose."""
        picker, name = self.picker.press(key, now, self.themes)
        if self.picker.page and not picker.page and not remote:
            self.picker_left = now
        self.picker = picker
        if name is not None:
            self._theme(name, remote)

    def _theme(self, name, remote=False, by=''):
        """A theme chosen on the theme page, or stepped to with a knob on the wallpaper page
        (_step_theme): the lights' scene. Whether the lights are on it now: a name the engine
        has no scene for (a theme listed before it was written) is said and chooses nothing.
        by: how it was chosen, for the journal, where it was not on the theme page."""
        if self.state.data['scene'] == name:
            return True
        try:
            self.state.controls({'scene': name})
        except ValueError:
            print(f"deck: theme {name} is on the theme page and the engine has no scene of that name", flush=True)
            return False
        print(f"deck: theme -> {name}{' (remote)' if remote else by}", flush=True)
        return True

    def _step_theme(self, step):
        """A press of the real deck's knob while the wallpaper page has the glass (on_event):
        the lights go to the next theme of the theme page's list (step 1, the right knob) or
        to the one before (-1, the left), in the page's order, after the last the first and
        before the first the last, so every theme on the page is reached however many there
        are. The list is read at each press (self.themes, theme_menu.THEMES unless a test
        hands in its own). A place kept for a theme that is not live yet (None) is passed
        over, and so is a theme the engine has no scene for (_theme says so). From a scene
        the page does not offer, the right knob goes to the first theme and the left to the
        last. Each press is one step, at once: nothing waits for a second press. The change
        is the theme page's own (_theme): the lights, the glass's picture and the screen
        saver follow it as they follow any."""
        names = [entry[0] for entry in self.themes if entry is not None]
        scene = self.state.data['scene']
        at = names.index(scene) if scene in names else (-1 if step > 0 else len(names))
        for n in range(1, len(names) + 1):
            name = names[(at + step * n) % len(names)]
            if name == scene:
                return                  # round to where it began: no other theme could be chosen
            if self._theme(name, by=' (a knob, on the wallpaper page)'):
                return

    def _blades(self, warp):
        """The left dial moved the held fans' blades (warp_page.Warp.turned, stood)."""
        if warp.turn != self.warp.turn:
            print(f"deck: time warp blades -> {turn_said(warp.turn)}", flush=True)
        self.warp = warp

    # -- rendering ----------------------------------------------------
    def draw_overlay(self, img, scene):
        """Draw the two gauges on the (already brightness-scaled) LCD wash. While
        Time Warp is on the left one shows the blades' way instead of the brightness.
        While Tornado Mode shows, its show has the whole screen instead
        (tornado_show.lcd); the gauges and the show give way to each other over
        SHOW_FADE_S, the show's last picture standing while the gauges come back, so
        neither pops, however the show ended (a hold let go goes straight to off)."""
        storm, now = self.storm, self.clock()
        if storm.showing and not self.show_failed:      # Tornado Mode has the whole screen
            try:
                if self.show_since is None:
                    self.show_since = now
                age = now - self.show_since
                under = img.copy() if age < SHOW_FADE_S else None     # the show may draw on img itself
                shown = tornado_show.lcd(img, storm, now, self.wind(), scene)
                self.show_last, self.show_left = shown, None
                if under is None:
                    return shown
                return Image.blend(self._gauges(under, scene), shown, _smooth(age / SHOW_FADE_S))
            except Exception:                   # a show that fails: said once, and the gauges are back
                self.show_failed = True
                self.show_since = self.show_last = self.show_left = None
                traceback.print_exc()
        gauged = self._gauges(img, scene)
        last = self.show_last
        if last is None:
            return gauged
        if self.show_left is None:              # the show just left the screen
            self.show_since, self.show_left = None, now
        age = now - self.show_left
        if 0.0 <= age < SHOW_FADE_S and last.size == gauged.size and last.mode == gauged.mode:
            return Image.blend(last, gauged, _smooth(age / SHOW_FADE_S))
        self.show_last = None
        return gauged

    def _gauges(self, img, scene):
        """The two gauges on `img`, the screen's usual picture."""
        warp = self.warp
        way, number, stepped = self.fans_face()
        fans = None
        if way != 'fans':       # a slave's fans are on the dial: the gauge says which way it is in
            rpm = None
            if way == 'pc2' and self.second_rpm is not None:
                try:
                    rpm = self.second_rpm(number)
                except Exception:
                    rpm = None
            fans = (way, stepped, rpm)
        return self.dashboard.draw(img, scene, self.brightness, number, self.status,
                                   None if warp.choice is None else warp.turn, fans)
