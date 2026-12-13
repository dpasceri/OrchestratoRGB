# orchestratorgb/devices/deck/

The Stream Deck built into the GALLEON 100 SD keyboard: its driver (`deck.py`), what its keys
and dials do (`controls.py`), the pictures on its keys and screen (`deck_icons.py`,
`key_icons/`, `gauges.py`, `backdrops.py`), its theme page (`theme_page.py`, whose list of
themes is `theme_menu.py`), its number pad and Time Warp pages and Tornado
Mode (`numpad.py`, `warp_page.py`, `tornado.py` and the files beside them), its dictation
page (`dictation.py`, whose pictures alone are `dictation_art.py`, sent as the whole glass
by `panel.py`), its wallpaper page (`wallpaper.py`, the whole glass too, each theme's
picture in that theme's folder), and the 3D page's drawn copy of it (`deck_view.py`,
`deck_press.py`).

A deck is optional: it is one remote among others. What it sets (the theme, the brightness,
the fans' speed) is one call each to the app's API ([docs/API.md](../../../docs/API.md)), and
a key, a page or a button in a home automation system can make the same call
([README.md](../../../README.md), "What a person makes of it").

A picture a launcher key can wear is one module in `key_icons/` and its name in `NAMES` there
(copy `key_icons/claude.py`); which apps the keys open is a PC's own, its config's
`launchers`. A theme's own key pictures are in its theme's folder, and a theme is on the
deck's theme page by one line in `theme_menu.py`
([docs/ADDING.md](../../../docs/ADDING.md), "A theme").

Read [docs/PARTS.md](../../../docs/PARTS.md), "The deck's pages", for what each key does,
[docs/ENGINE.md](../../../docs/ENGINE.md) for its workers, and [docs/DECK.md](../../../docs/DECK.md)
for what holds.
