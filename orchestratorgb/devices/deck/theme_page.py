"""The deck's theme page, played the way warp_page plays the Time Warp page.
theme_menu.py says which key does what and which themes there are, theme_keys.py
draws the page's plain pictures, and each theme's own picture is in its folder
(themes/<theme>/deck_key.py, made ready by deck_icons.IconBank).

The left key of the main page's third row (theme_menu.KEY) shows the theme
the lights are on and opens the page, and the page then has all twelve keys
until Back: no other key does its own job meanwhile. Choosing does not close
it, and nothing closes it by itself. Both dials do what they always do.

Picker is the page as one value, never changed once made, like warp_page.Warp:
Controls (the deck's input thread) replaces it whole on a press, and the deck's
output thread reads whole ones. It lives in memory only, so after a restart
the main page shows. Which theme is chosen is not in it: that is the lights'
scene, the app's own setting, which the page shows and sets like any other
remote (the API, a home automation system) and never keeps a copy of.

DoorKey plays the key that opens the page, PageKeys the page's twelve. Both
run on the deck's output thread (engine.Deck.send), never the frame thread,
and each keeps `steady`, what a key shows standing still, and still(), its
picture for the case viewer's drawn deck (deck_view.py), as the other pages'
players do.
"""
from collections import namedtuple
import threading
import traceback
from types import MappingProxyType

from . import deck_icons, theme_keys, theme_menu
from .deck import KEYS
from .deck_icons import PRESS_S
from .warp_page import _Keys

NEVER = float('-inf')    # Picker.since before the page has ever opened
_NO_PRESSES = MappingProxyType({})


class Picker(namedtuple('Picker', 'page sheet since pressed', defaults=(False, 0, NEVER, _NO_PRESSES))):
    """page: the page is on the keys. sheet: which nine themes show (0 the
    first). since: when it opened, or when a press of the theme key's own place
    was last held back (press). pressed: the page's own key presses (key ->
    monotonic time) for their squeeze; the main page keeps Controls.pressed, so
    a press never squeezes the key in its place on the other page."""
    __slots__ = ()

    def opened(self, scene, now, themes=theme_menu.THEMES):
        """The page as it opens: on the sheet the lights' scene is on."""
        return Picker(True, theme_menu.sheet_of(scene, themes), now)

    def press(self, key, now, themes=theme_menu.THEMES):
        """A key pressed on the page: (the next Picker, the theme it chooses or
        None). Back leaves the page; an arrow turns to the sheet it leads to,
        and one that leads nowhere does nothing; a theme's key chooses it at
        once. But for the theme that stands where the theme key is: the key
        that opened the page, pressed again within theme_menu.GUARD_S, is
        still that press, and each such press starts the wait again."""
        if key == theme_menu.BACK:
            return Picker(), None
        if key in (theme_menu.PREV, theme_menu.NEXT):
            before, after = theme_menu.arrows(self.sheet, themes)
            if not (before if key == theme_menu.PREV else after):
                return self, None
            sheet = self.sheet + (-1 if key == theme_menu.PREV else 1)
            return self._replace(sheet=sheet, pressed=MappingProxyType({key: now})), None
        there = theme_menu.on(self.sheet, themes).get(key)
        if there is None:
            return self, None
        if key == theme_menu.KEY and now - self.since < theme_menu.GUARD_S:
            return self._replace(since=now), None
        return self.squeezed(key, now), there[0]

    def squeezed(self, key, now):
        """The page with `key` pressed now, for its squeeze. Only the presses whose squeeze
        still shows are kept."""
        pressed = {k: at for k, at in self.pressed.items() if now - at < PRESS_S}
        pressed[key] = now
        return self._replace(pressed=MappingProxyType(pressed))

    def key_of(self, name, themes=theme_menu.THEMES):
        """The key a theme stands on while the page shows its sheet, else None."""
        if self.page:
            for key, (there, _) in theme_menu.on(self.sheet, themes).items():
                if there == name:
                    return key
        return None


_warming = []


def warm():
    """Make the page's plain pictures on a helper thread, once, ahead of the first flip
    (engine.Deck starts it). One that fails is told and made again when a key needs it,
    where a key that fails is a dark key: it never keeps a deck from opening."""
    if not _warming:
        _warming.append(threading.Thread(target=_warm, name='theme-keys', daemon=True))
        _warming[0].start()


def _warm():
    try:
        theme_keys.warm()
    except Exception:
        traceback.print_exc()


class DoorKey:
    """The key on the main page that opens the page: the picture of the theme
    the lights are on, playing. Another theme chosen, by any remote, and its
    picture wakes up on the key as a newly chosen theme's key does. While the
    lights are on a scene the page does not offer, the key shows the theme it
    last showed, asleep (the list's first before it has shown any). pictures()
    returns None until the themes' pictures are drawn, and leaves the key out
    where its theme brings none: it then keeps its solid colour
    (controls.paint_theme_key)."""

    def __init__(self, bank, key=theme_menu.KEY):
        self.bank, self.key = bank, key
        self.player = deck_icons.ThemeKeys(bank, {})
        self.steady = self.player.steady      # its key -> ('icon', name, asleep)
        self.name = None                      # the theme on the key

    def forget(self):
        """The keys were painted with something else: resend everything."""
        self.player.forget()

    def ready_keys(self):
        return {self.key} if self.name is not None and self.bank.has(self.name) else set()

    def still(self, identity):
        return deck_icons.poster(self.bank, identity[1], identity[2])

    def pictures(self, scene, t, k, now, pressed, themes=theme_menu.THEMES):
        """{key: jpeg} when its picture changed. scene: the lights' scene; t:
        engine time (drives the loop); k: the brightness the keys get; pressed:
        Controls.pressed, the main page's presses."""
        names = [entry[0] for entry in themes if entry is not None]
        if scene in names:
            name = scene
        else:
            name = self.name if self.name in names else names[0] if names else None
        if name != self.name or self.player.keys.get(self.key) != name:
            self.name = name
            self.player.keys = {} if name is None else {self.key: name}
            self.player.forget()
        return self.player.pictures(scene, t, k, now, pressed)


class PageKeys(_Keys):
    """The page's twelve keys (theme_menu): Back, the two arrows where there is
    a sheet to turn to, and a sheet's themes. A theme's key is the theme's own
    picture, played as the main page plays it: the one the lights are on at
    full colour, the others asleep, a newly chosen one waking up. A theme whose
    picture is not in the bank (it brings none, it failed, or it is not drawn
    yet) shows theme_keys.plain, and the rest are steady pictures made once.
    Every key has a picture, so no key of the page ever shows a colour."""

    def __init__(self, bank):
        super().__init__()
        self.bank = bank
        self.icons = deck_icons.ThemeKeys(bank, {})
        self.layout = None                # what stands where, as last drawn
        self.fresh = True                 # the page has not been drawn since it was last forgotten

    def forget(self):
        """The keys were painted with something else: resend everything."""
        super().forget()
        self.icons.forget()
        self.fresh = True

    def still(self, identity):
        if identity[0] == 'icon':
            return deck_icons.poster(self.bank, identity[1], identity[2])
        return self._kept(identity)

    def pictures(self, picker, scene, t, k, now, themes=theme_menu.THEMES):
        """{key: jpeg} for the page's keys whose picture changed. picker:
        Controls.picker; scene: the lights' scene; t: engine time; k: the
        brightness the keys get; themes: the list the page offers. Everything
        that changed comes at once: a flip rolls in at the deck (engine.Deck)."""
        there = theme_menu.on(picker.sheet, themes)
        ready = self.bank.ready.is_set()
        played = {key: name for key, (name, _) in there.items() if ready and self.bank.has(name)}
        layout = (picker.sheet, tuple(there.items()), tuple(played))
        if layout != self.layout:           # another sheet, or a picture just made ready: every key anew
            self.layout = layout
            self.icons.keys = played
            self.icons.forget()
            super().forget()
        if self.fresh:
            # the page opens on the theme as it stands: no key wakes up or falls asleep for a
            # change made while the page was shut
            self.fresh = False
            self.icons.selected, self.icons.previous, self.icons.changed_at = scene, None, -10.0
        out = dict(self.icons.pictures(scene, t, k, now, picker.pressed) or {}) if played else {}
        before, after = theme_menu.arrows(picker.sheet, themes)
        for key in range(KEYS):
            if key in played:
                self.steady[key] = self.icons.steady[key]
                continue
            if key == theme_menu.BACK:
                tag = ('back',)
            elif key == theme_menu.PREV:
                tag = ('earlier',) if before else ('empty',)
            elif key == theme_menu.NEXT:
                tag = ('later',) if after else ('empty',)
            elif key in there:
                name, rgb = there[key]
                tag = ('plain', name, tuple(rgb), name == scene)
            else:
                tag = ('empty',)
            self.steady[key] = tag
            self._show(out, key, tag, k, now - picker.pressed.get(key, -10.0))
        return out

    def _call(self, tag):
        what = tag[0]
        if what == 'back':
            return theme_keys.back()
        if what == 'earlier':
            return theme_keys.earlier()
        if what == 'later':
            return theme_keys.later()
        if what == 'plain':
            return theme_keys.plain(tag[1], tag[2], tag[3])
        return theme_keys.empty()
