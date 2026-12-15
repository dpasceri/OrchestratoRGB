"""The deck's wallpaper page: while the screen saver shows on the monitor, the deck's
whole glass, screen and keys, is one picture of the theme too.

The screen saver's key (KEY, controls.SCREEN_KEY) starts the screen saver, and with it
this page takes the deck's glass: one picture over the screen and the twelve keys, the
theme's own, drawn by that theme's file. Two keys of the page end it: Back (BACK), which
stops the screen saver, and the place the screen saver's key has under the picture,
which does what that key always does. No other key does anything. The real deck's knobs
are the page's: a press of the right one puts the lights on the next theme of the theme
page's list and of the left one on the one before, round and round, and no knob sets a
fan here (controls.Controls._step_theme).

What holds, and what every change here must keep (docs/DECK.md, "The deck's wallpaper page"):

- The page goes with the screen saver. It opens as the key starts one, and it closes when
  the screen saver that was seen showing shows no longer, or when none has shown START_S
  after the key. In the app itself (Controls.follows) it also opens whenever a screen
  saver shows that this page was not just closed on, so the deck wears its wallpaper
  after the app is restarted under a screen saver, and for one started by hand.
- Back is always there and always plain to see: a test measures its sign against what is
  round it in every theme's picture, the plain page that stands in for a picture that
  fails has it too, and its key is never dimmer than BACK_LEAST, however low the lights
  are turned. With the screen saver up the keyboard is held and the pointer pinned
  (screensaver/window.py), so the deck is where the way out is.
- The case viewer's drawn deck shows this page's picture too, while the page under it is
  the main page: each key's still is the piece of the picture in that key's window and its
  screen the picture's top, made anew each SEEN_EVERY_S (Seen, engine.Deck.send). Its names
  and its page are still the page under it, so a press from there goes to that page; once
  such a press opens another page there, the drawn deck shows that page.
- The glass is sent as changed parts (panel.py), and a theme's picture may fill the
  deck's line with them (MOST_KB_S) for as long as the screen saver shows, and no more.

The pictures are the themes' own files, orchestratorgb/themes/<theme>/deck_wallpaper.py,
and only pictures are in them: tests/art_fence.py holds each to that. A file draws by
the time its page has been open, `panel(t)`; one that is to be one thing with the lights
round the deck draws by the lights' clock too, `panel(t, show)`, and is handed the show
time as each picture is made (drawn; engine.Frame.show is the same clock). A picture that
fails, or a file that does not load, is replaced by the plain page here (Art), so a
broken drawing never takes the page or the deck down.

A PC may have a picture of its own for a theme, drawn for its owner's desk: the file
themes/<theme>/deck_wallpaper.py in the PC's own folder (OWN in the state folder, never in
the repository), with the same two functions under the same contract. Where it is there
it shows in place of the project's (own_art, Art); one that does not load is said once,
and the project's shows. Only the themes of THEMES are looked for, by those names alone.

Wall is the page as one value, never changed once made, like warp_page.Warp: Controls
(the deck's input thread) replaces it whole, the deck's output threads read whole ones.
It lives in memory only.
"""
from collections import namedtuple
import importlib
import importlib.util
import inspect
import os
from pathlib import Path
import sys
import threading
import traceback

from PIL import Image, ImageDraw

from . import panel
from ...themes import own

KEY = 7                         # on the main page: the screen saver's key, which opens this page with it
BACK = 9                        # on the page: stops the screen saver and leaves
HZ = 30                         # the page's pictures a second
START_S = 6.0                   # a screen saver that has not shown this long after its key: the page closes; and
                                # for this long after a key closed the page it is not opened again by itself
FADE_S = 1.2                    # one theme's picture gives way to the next over this long, as the lights do (engine.FADE_S)
SEEN_EVERY_S = 1.0              # the drawn deck's stills of the page: a new one this often (deck_view.SCREEN_EVERY_S)
BACK_LEAST = 0.35               # Back's own key is never dimmer than this share, however low the lights are turned:
                                # with the screen saver up it is the way out
# the themes that have a picture (the project's, and this PC's own themes that bring one: themes/own.py); another scene's is beads'
THEMES = ('ember', 'beads', 'firefly') + own.having('deck_wallpaper.py')
OWN = 'themes'                  # in a PC's own folder: OWN/<theme>/deck_wallpaper.py is that PC's own picture of the
                                # theme, shown in place of the project's
MOST_KB_S = 1000                # what a theme's picture may cost a deck, in KB sent a second: all a deck takes (about
                                # 1,070 at the slowest it was seen to; its usual screen costs it 250 to 780). A picture
                                # may fill the line and no more: what is over it reaches the deck as fewer pictures a
                                # second. tests/wallpaper_art.py holds each theme's file to it
WARM_TURN_S = 0.0002            # while the pictures are made, a thread that wants the interpreter waits this long
                                # for it, not the usual 5 ms: the making is seconds of Python of its own, and at
                                # 5 ms a loop of 95 frames a second beside it made 594 frames of 842 and was a
                                # frame late 96 times; at this, 849 of 857 and 5 (one PC, 2026-12-13)

# what closed a page that no key closed, in the journal's words
ENDED = {'ended': 'the screen saver ended', 'absent': 'the screen saver did not show'}


class Wall(namedtuple('Wall', 'page since seen', defaults=(False, 0.0, False))):
    """page: the page has the deck's glass. since: when it opened (monotonic). seen: the
    screen saver has been seen showing since."""
    __slots__ = ()


def theme_of(scene):
    """The theme whose picture the page shows for the lights' scene."""
    return scene if scene in THEMES else 'beads'


def smooth(share):
    """0..1 eased at both ends, for the fade from one theme's picture to the next."""
    share = max(0.0, min(1.0, share))
    return share * share * (3.0 - 2.0 * share)


_PLAIN = []


def plain_panel():
    """The page with nothing but what it must have: a dark glass, and Back. What shows
    when a theme's picture fails."""
    if not _PLAIN:
        img = Image.new('RGB', (panel.W, panel.H))
        draw = ImageDraw.Draw(img)
        left, top, right, bottom = panel.key_box(BACK)
        draw.rectangle((left, top, right - 1, bottom - 1), fill=(0, 0, 0), outline=(255, 255, 255), width=4)
        middle = (top + bottom) // 2
        draw.polygon(((left + 36, middle), (left + 84, middle - 40), (left + 84, middle + 40)), fill=(255, 255, 255))
        draw.rectangle((left + 84, middle - 12, right - 36, middle + 12), fill=(255, 255, 255))
        _PLAIN.append(img)
    return _PLAIN[0].copy()


def takes_show(art):
    """Whether a theme's file draws by the show time too: its panel names two things it is
    handed, `panel(t, show)`."""
    try:
        named = [p for p in inspect.signature(art.panel).parameters.values()
                 if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    except (AttributeError, TypeError, ValueError):
        return False
    return len(named) >= 2


def drawn(art, t, show=None):
    """The picture a theme's file `art` gives t seconds into its page. A file whose panel
    takes two is handed the show time as well: `show`, in seconds on the clock the lights
    go by (engine.Frame.show), or t itself where nothing says one (a test, a tool, a PC
    with no show clock)."""
    return art.panel(t, t if show is None else show) if takes_show(art) else art.panel(t)


def own_art(folder, theme):
    """This PC's own picture of `theme`: what folder/<theme>/deck_wallpaper.py holds, loaded
    as a file of the theme (so it reaches the glass's boxes as the project's does, by
    `from ...devices.deck import panel as glass`), or None where the PC has none. Each call
    loads it anew, and it is nobody else's: no other module finds it by a name."""
    path = Path(folder) / theme / 'deck_wallpaper.py'
    if theme not in THEMES or not path.is_file():
        return None
    home = importlib.import_module(f'...themes.{theme}', __package__)        # the theme the file is one of
    spec = importlib.util.spec_from_file_location(f'{home.__name__}.deck_wallpaper_own', path)
    art = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(art)
    return art


class Art:
    """The themes' pictures, each checked, with the plain page in its place for a theme
    whose picture fails, whose file does not load or whose picture is not the size asked:
    said once a theme, and the page goes on. One picture is drawn at a time (the screen's
    worker draws, and warm() once at the start). The app has one (shared()).

    own: the folder of this PC's own pictures (OWN in its state folder), or None for the
    project's alone. A theme that has one there shows it (`mine` names those themes)."""

    def __init__(self, arts=None, own=None):
        self.arts = dict(arts or {})    # theme -> what draws it (a theme's deck_wallpaper; a test hands its own)
        self.shows = {}                 # theme -> whether its file draws by the show time too (takes_show), looked at once
        self.own = own
        self.mine = set()
        self.failed = set()
        self._lock = threading.Lock()

    def _art(self, theme):
        art = self.arts.get(theme)
        if art is None:
            art = self.arts[theme] = self._own(theme) or importlib.import_module(f'...themes.{theme}.deck_wallpaper',
                                                                                 __package__)
        return art

    def _own(self, theme):
        """This PC's own picture of the theme, or None: it has none, or its file did not load
        (said, and the project's shows)."""
        if self.own is None:
            return None
        try:
            art = own_art(self.own, theme)
        except Exception as error:
            last = traceback.extract_tb(error.__traceback__)[-1:]
            line = error.lineno if isinstance(error, SyntaxError) else last[0].lineno if last else None
            where = '' if line is None else f' at line {line}'
            print(f"deck: this PC's own {theme} wallpaper did not load ({type(error).__name__}{where}); "
                  "the project's shows", flush=True)
            return None
        if art is not None:
            self.mine.add(theme)
        return art

    def _failed(self, theme, error):
        """Said once, by the kind of failure and where in the drawing it was."""
        if theme not in self.failed:
            self.failed.add(theme)
            last = traceback.extract_tb(error.__traceback__)[-1:]
            where = f' at line {last[0].lineno} of {os.path.basename(last[0].filename)}' if last else ''
            print(f"deck: the wallpaper page's {theme} picture failed ({type(error).__name__}{where}); the plain one shows",
                  flush=True)

    def panel(self, theme, t, show=None):
        """The whole glass of `theme` t seconds into its page: a panel.W x panel.H RGB
        picture, the caller's own. show: the show time now (the lights' clock), for a file
        that draws by it (drawn); None where nothing says one."""
        if theme not in self.failed:
            try:
                with self._lock:
                    art = self._art(theme)
                    if theme not in self.shows:
                        self.shows[theme] = takes_show(art)
                    img = art.panel(t, t if show is None else show) if self.shows[theme] else art.panel(t)
                if img.size == (panel.W, panel.H) and img.mode == 'RGB':
                    return img
                raise ValueError(f'a {img.size[0]}x{img.size[1]} {img.mode} picture')
            except Exception as error:
                self._failed(theme, error)
        return plain_panel()

    def warm(self):
        """Make what each theme's picture is drawn from, on a helper thread, so the page
        does not wait for it as it opens (shared() starts it, once)."""
        threading.Thread(target=self._warm, name='deck-wallpaper', daemon=True).start()

    def _warm(self):
        """Every theme's picture drawn once, with the interpreter's turns short for as long as
        that takes (WARM_TURN_S), so the lights' loop is not kept waiting, and as they were
        after it, whatever a picture did. Then it says which themes show this PC's own."""
        turn = sys.getswitchinterval()
        short = turn > WARM_TURN_S              # turns already this short are left as they are
        if short:
            sys.setswitchinterval(WARM_TURN_S)
        try:
            for theme in THEMES:
                self.panel(theme, 0.0)
        finally:
            if short:
                sys.setswitchinterval(turn + 5e-7)      # kept in whole microseconds, cut off: half of one more
                                                        # hands back the very number that was read
        if self.mine:
            print(f"deck: this PC's own wallpaper shows for {', '.join(sorted(self.mine))}", flush=True)


_SHARED = []


def shared(own=None):
    """The app's one Art, for every deck it opens: made as the first deck asks, its
    pictures made ready then, once (a deck that drops and is opened again finds them).
    own: the folder of this PC's own pictures, as the first to ask names it (Art)."""
    if not _SHARED:
        _SHARED.append(Art(own=own))
        _SHARED[0].warm()
    return _SHARED[0]


__all__ = ['Art', 'BACK', 'BACK_LEAST', 'ENDED', 'FADE_S', 'HZ', 'KEY', 'MOST_KB_S', 'OWN', 'START_S', 'THEMES',
           'WARM_TURN_S', 'Wall', 'drawn', 'own_art', 'plain_panel', 'shared', 'smooth', 'takes_show', 'theme_of']


class Seen:
    """The page as the case viewer's drawn deck shows it: an owner of deck_view's, whose
    `steady` names each key's still and whose still() makes it, the piece of the page's
    picture in that key's window (panel.key_box). take() is handed each picture as made, at
    full brightness, on the screen's worker; each SEEN_EVERY_S, and with the theme, it keeps
    the one it was handed then and names the stills anew, so the twelve are pieces of one
    picture and the drawn keys move about as often as the drawn screen. What the deck's other
    thread reads (`steady`, `held`) is replaced whole, never changed, and a still asked for
    after forget() is dark rather than an error."""

    def __init__(self):
        self.steady, self.mark, self.held = {}, None, None

    def take(self, picture, theme, now):
        mark = (theme, int(now // SEEN_EVERY_S))
        if mark != self.mark:
            self.held, self.mark = picture, mark        # the picture is never drawn on once made (engine.Deck.wall_last)
            self.steady = {key: ('wallpaper', theme, mark[1], key) for key in range(panel.KEYS)}

    def forget(self):
        self.steady, self.mark, self.held = {}, None, None

    def still(self, identity):
        held = self.held
        if held is None:
            return Image.new('RGB', (panel.KEY_PX, panel.KEY_PX))
        return held.crop(panel.key_box(identity[3]))
