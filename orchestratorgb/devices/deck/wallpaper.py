"""The deck's wallpaper page: while the screen saver shows on the monitor, the deck's
whole glass, screen and keys, is one picture of the theme too.

The screen saver's key (KEY, controls.SCREEN_KEY) starts the screen saver, and with it
this page takes the deck's glass: one picture over the screen and the twelve keys, the
theme's own, drawn by that theme's file. Two keys of the page end it: Back (BACK), which
stops the screen saver, and the place the screen saver's key has under the picture,
which does what that key always does. No other key does anything; both knobs do what
they always do.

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
- The case viewer's drawn deck is told what it would be told if this page did not exist:
  the page under it, whose screen saver key shows awake (engine.Deck.send).
- The glass is sent as changed parts (panel.py), and a theme's picture may fill the
  deck's line with them (MOST_KB_S) for as long as the screen saver shows, and no more.

The pictures are the themes' own files, orchestratorgb/themes/<theme>/deck_wallpaper.py,
and only pictures are in them: tests/art_fence.py holds each to that. A picture that
fails, or a file that does not load, is replaced by the plain page here (Art), so a
broken drawing never takes the page or the deck down.

Wall is the page as one value, never changed once made, like warp_page.Warp: Controls
(the deck's input thread) replaces it whole, the deck's output threads read whole ones.
It lives in memory only.
"""
from collections import namedtuple
import importlib
import os
import threading
import traceback

from PIL import Image, ImageDraw

from . import panel

KEY = 7                         # on the main page: the screen saver's key, which opens this page with it
BACK = 9                        # on the page: stops the screen saver and leaves
HZ = 30                         # the page's pictures a second
START_S = 6.0                   # a screen saver that has not shown this long after its key: the page closes; and
                                # for this long after a key closed the page it is not opened again by itself
FADE_S = 1.2                    # one theme's picture gives way to the next over this long, as the lights do (engine.FADE_S)
BACK_LEAST = 0.35               # Back's own key is never dimmer than this share, however low the lights are turned:
                                # with the screen saver up it is the way out
THEMES = ('ember', 'beads', 'firefly')      # the themes that have a picture; another scene's is beads'
MOST_KB_S = 1000                # what a theme's picture may cost a deck, in KB sent a second: all a deck takes (about
                                # 1,070 at the slowest it was seen to; its usual screen costs it 250 to 780). A picture
                                # may fill the line and no more: what is over it reaches the deck as fewer pictures a
                                # second. tests/wallpaper_art.py holds each theme's file to it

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


class Art:
    """The themes' pictures, each checked, with the plain page in its place for a theme
    whose picture fails, whose file does not load or whose picture is not the size asked:
    said once a theme, and the page goes on. One picture is drawn at a time (the screen's
    worker draws, and warm() once at the start). The app has one (shared())."""

    def __init__(self, arts=None):
        self.arts = dict(arts or {})    # theme -> what draws it (a theme's deck_wallpaper; a test hands its own)
        self.failed = set()
        self._lock = threading.Lock()

    def _art(self, theme):
        art = self.arts.get(theme)
        if art is None:
            art = self.arts[theme] = importlib.import_module(f'...themes.{theme}.deck_wallpaper', __package__)
        return art

    def _failed(self, theme, error):
        """Said once, by the kind of failure and where in the drawing it was."""
        if theme not in self.failed:
            self.failed.add(theme)
            last = traceback.extract_tb(error.__traceback__)[-1:]
            where = f' at line {last[0].lineno} of {os.path.basename(last[0].filename)}' if last else ''
            print(f"deck: the wallpaper page's {theme} picture failed ({type(error).__name__}{where}); the plain one shows",
                  flush=True)

    def panel(self, theme, t):
        """The whole glass of `theme` at t seconds: a panel.W x panel.H RGB picture, the
        caller's own."""
        if theme not in self.failed:
            try:
                with self._lock:
                    img = self._art(theme).panel(t)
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
        for theme in THEMES:
            self.panel(theme, 0.0)


_SHARED = []


def shared():
    """The app's one Art, for every deck it opens: made as the first deck asks, its
    pictures made ready then, once (a deck that drops and is opened again finds them)."""
    if not _SHARED:
        _SHARED.append(Art())
        _SHARED[0].warm()
    return _SHARED[0]


__all__ = ['Art', 'BACK', 'BACK_LEAST', 'ENDED', 'FADE_S', 'HZ', 'KEY', 'MOST_KB_S', 'START_S', 'THEMES', 'Wall',
           'plain_panel', 'shared', 'smooth', 'theme_of']
