# orchestratorgb/themes/

The themes. A folder for each (`ember/`, `beads/`, `firefly/`) holds what is that theme's
alone: its look for a mapped PC (`look.py`), its scene on the engine (`kept.py`), its pictures
for the deck's keys and screen, its wallpaper for the deck's whole glass (`deck_wallpaper.py`: a plain one, in whose place a PC shows its own where it has one in its own folder),
its cooler screen's pictures and their picker, and its screen saver scene (`screensaver/`). Beside them is what the themes share: the engine's scenes
(`anims.py`, `SCENES`), where a look plugs in (`rig.py`, `THEMES`), what the looks share
(`looks.py`), the keyboard's picture in each theme (`kb_looks.py`), and where the twelve fans'
lights are for a scene that paints by place (`stage.py`).

A theme a person had made for their own desk is not here: it is a folder in their PC's own
folder, which the app finds by itself (`own.py` says what such a theme is and what takes it;
`python3 tools/theme.py new` makes one from a plain starter).

A new theme is a folder of its own here, its scene in `SCENES`, and its name and its key's
colour in the deck's list (`orchestratorgb/devices/deck/theme_menu.py`, `THEMES`), which puts it on
the deck's theme page; its look for a mapped PC is copied from `beads/look.py`, its name in
`rig.THEMES`. [docs/ADDING.md](../../docs/ADDING.md), "A theme", has every file a theme may
bring, where each goes and what shows until it is there.

Read [docs/THEMES.md](../../docs/THEMES.md) before designing or changing a
theme, and [docs/PARTS.md](../../docs/PARTS.md), "Themes and looks", for what each theme has.
