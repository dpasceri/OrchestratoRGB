# orchestratorgb/

The Python package of the app: `python3 -m orchestratorgb` runs it, and `python3 -m orchestratorgb.modules`
lists every module the project comes with. Its code has a folder for each kind of thing:

- `engine/`: the app itself, with its API, the frame engine and the keeper, which lights the
  devices on this PC's own map and holds the fans' hubs.
- `devices/`: a file for each device the app lights, sets or reads, and the shelf of parts;
  `devices/deck/` is the Stream Deck.
- `themes/`: the engine's scenes and the themes' looks, with a folder for each theme.
- `map/`: kinds of fan and of case, and where each light of a machine sits.
- `link/`: PCs that keep time together: pairing, the beat, a master's settings.
- `page/`: the viewer service, the 3D page and its drawings, the layout editor, the mapper.
- `pc/`: what is one PC's own (its config, its build, its notes) and what can be read of a
  PC without touching a device.
- `screensaver/`: the full-screen screen saver.

Where a new driver, kind of fan, case, drawing or theme goes:
[docs/ADDING.md](../docs/ADDING.md), "Where each kind of thing goes".

Read [docs/ENGINE.md](../docs/ENGINE.md) for what each module does, and
[docs/PARTS.md](../docs/PARTS.md) for every module the project has and how sure each one is.
