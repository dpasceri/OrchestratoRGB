# orchestratorgb/screensaver/

The full-screen screen saver (`python3 -m orchestratorgb.screensaver show`): one live picture per
theme, drawn by the graphics card at the monitor's own size and rate. `gl.py`, `wl.py`,
`protocols.py` and `window.py` take a frame to the screen; `engine.py` says what a scene is;
`show.py` is the loop on the monitor, `tools.py` the stills and timings made off-screen, and
`control.py` how the app starts and stops it. `glsl/` is the shader library a scene may
include. A theme's scene is in its theme's folder (`orchestratorgb/themes/<theme>/screensaver/`);
`scenes/` holds the others: `example`, and `hdrcheck`, a check of the monitor's highlights.

A new scene starts as a copy of `scenes/example/`:
[docs/SCREENSAVER.md](../../docs/SCREENSAVER.md), "Writing a scene".

Read that page before changing anything here, and
[AGENTS.md](../../AGENTS.md), "The screen saver", before running it.
