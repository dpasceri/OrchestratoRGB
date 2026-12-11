# The viewer's pages, and the screen saver

The viewer (`python3 -m orchestratorgb.page.fan_map`, the user service `rgb-viewer`) serves
three pages on `http://127.0.0.1:27602`: the layout editor of the twelve-fan
stage at `/`, the 3D page at `/case` and the mapper at `/map`. What it
answers and what it takes is in the [Viewer API](VIEWER_API.md). The screen
saver is a program of its own and is last on this page.

## Fan LED map

This map is the part `twelve-fans`'s: the stage of twelve fans that the kept
themes were written for ([PARTS.md](PARTS.md)). A PC
whose hubs the app drives itself has a map of its own
instead, made by clicks on the mapper's page (`http://127.0.0.1:27602/map`)
or by typed commands (`python3 -m orchestratorgb.map.machine`); [SETUP.md](../SETUP.md),
step 10, has both.

Run `python3 -m orchestratorgb.page.fan_map`, then open `http://127.0.0.1:27602`.
The black 3D map displays all 328 LEDs on the twelve RGB fans. An existing
browser arrangement is imported into the XY plane, preserving its relative
positions. Every protocol LED remains separate, including the spread-out QX
front/back rings. This is provisional geometry in relative units, not measured
case dimensions until placement is aligned. One editor unit maps to 65 mm
in the case view, with case floor at editor Y=-4. Point at an LED to see its zero-based index and RGB value;
select a fan to see its LED numbers.

Drag a fan to move it in the current viewing plane, or use **Move** and its
axis handles for precise XYZ placement. **Rotate** exposes local rotation
handles. Position and orientation can also be entered in the side panel.
**Depth** locks the drag handle and direct fan dragging to world Z, preserving
X/Y and orientation. The dedicated Depth slider, numeric input, and Back/Forward
buttons also move only along Z. The map opens at an angle so front-to-back
separation is visible; the Front view is still available for flat alignment.
**Face**, **Side**, and **Floor** set common mounting angles without changing
position. The floor preset turns the reference-face normal upward (+Y).
Airflow is separate: choose toward the reference face (F) or away from it;
an arrow through the axle shows the resulting world direction. The back is
marked B. Airflow begins unconfirmed, with no arrow, until the user sets it.

Drag the background to orbit, right-drag to pan, and scroll to zoom. Front,
Side, Top and 3D camera views plus Fit all help inspect mounting orientation.
With the canvas focused, arrow keys move along X/Y, Page Up/Down along Z,
and Shift increases the step. Escape cancels a direct fan drag or resets the
active rotation/translation handle.

Layout edits are autosaved to `~/.local/state/rgb/fan-layout.json`, independently
of hardware settings, with a browser cache for pending saves. `/api/layout`
reads/writes only this validated twelve-fan layout. Positions are XYZ vectors;
rotations are XYZ Euler angles in degrees; airflow is 1 (toward F), -1 (away),
or 0 (unconfirmed). The legacy browser layout remains available for migration.
Arranging fans does not change the engine's physical LED map or airflow.

This map reads the API's lighting snapshots about four times a second
(`/api/fans`, one read of `/v1/lighting` each); the case view below takes the
engine's frames as they are made instead, about 32 a second. The viewer opens no
hardware. It reaches the app in three ways, all in the [Viewer API](VIEWER_API.md):
a press on the drawn deck, the mapper's orders, and what it saves. The three
themes' new looks (where `python3 -m orchestratorgb.themes.rig` has turned them on) place this PC's fan lights by
the layout this map saves, read when a theme's scene is made (a theme switch or a
restart), and the deck's fan gauge reads the fans' sizes the mapper saves. The
thirteenth fan on the
LINK hub is the PSU fan and has no LEDs. An unavailable engine or fan blanks
the corresponding pixels and is retried automatically. For an alternate local
API use `--api-url http://127.0.0.1:PORT`; authenticated APIs also need
`--token-file /path/to/token`.

## Case and mounted fans

The same viewer serves `http://127.0.0.1:27602/case`: the PC in 3D, filling the
page. This page is the single source of the drawing: a page that embeds the
viewer shows this same page, sandboxed
(see [Viewer API](VIEWER_API.md#parent-authenticated-embed)).

The page builds what the PC has and nothing else. Every drawing ships with
the project; the viewer tells the page which of them stand on this PC (`desk`
in `GET /api/topology`), from the parts and the drawn things the PC's config
names (`orchestratorgb/page/drawings.py`, `python3 -m orchestratorgb.pc.found`). A light the page has
no drawing for is in its list all the same.

What it draws: the PC and the desk, from the modules that PC has. Each drawing
is a module of its own, traced from its maker's pictures and drawings, and each
lit part is lit from the stream as the real one is. The page stands what the
PC's config names; a PC whose own hubs the app drives stands in the case its own
map names, and a slave whose map this PC holds stands beside the desk, in its
case or, for a case nobody has drawn, in a plain box with places for fans. Tap
the "fans live" pill for every fan, and every other light the stream reports
with its LED count, a live swatch and its state in words. That includes the
lights drawn in the view (their rows say so), the Stream Deck's screen, which
reports no colours, and any new kind of light. A light on its own onboard
lighting says so instead of reading as off.

The top bar's tabs turn the camera to one thing each (a PC's page has the
tabs that have something to show on it), in three groups: this
PC (PC, through its glass from above; Front; Back), a slave
(its case, through its glass from the chair; Front, its front and board
side) and the desk (Desk for everything, Screen, Keyboard, Mouse). No two
views of one PC look from within 60° of each other (`APART`). A tab's camera
is worked out, not typed in (`case-views.js`): its things land whole, in the
middle of the part of the page the bars leave free and as large as they fit,
whatever the page's shape (a desktop window, a tablet in a page that embeds
it, a phone, where the tabs take two rows). On a wide page a view also takes in the
neighbours that fit. The
Keyboard tab aims at the drawn keyboard, its box the model's own. The
round buttons hide the speeds, hide the airflow and pause the motion. The page paints
its loader before any script runs, builds the case from generated textures
(a few dozen draws) and fades into the first frame.

The view reads only the lighting events, never the legacy `colors` frame, and
sizes every frame from its layout. The engine pushes it every third frame it
sends the fans (about 32 a second), about 1 ms after making it, and the page
shows each on the engine's own clock. Off-screen or hidden viewers stop their
render loop and connection.

Checks: `python3 tools/verify/check.py --jobs 6` runs them all before a commit:
every Python and node test file in a sandbox of its own (the page's
loader, its module preloads and the USB reading among them; the 3D page's models,
each part of a drawn case as it stands in the case, and the mapper's page,
`/map`, run headless), the project's machine-checkable rules, and the paths,
commands, flags, tests, names, routes, units and commits a changed doc names
(`python3 tools/verify/docclaims.py` checks every doc; what it cannot check it
counts, and `python3 tools/verify/docclaims.py --skipped` lists). `python3 tools/verify/sandbox/run.py tests/<file>`
runs one file again in the same sandbox. [AGENTS.md](../AGENTS.md), "Checking", has the rest:
old against new, the whole app on fake devices, the 3D page drawn and compared,
and the live services after a restart.

`case-model.js` constructs the geometry in millimeters with +X toward the
front, +Y upward, +Z toward the glass, and the origin centered at floor level.
The case view reads `/api/topology`, `/api/layout` and `/api/stream`, and sends
nothing but a tap on the drawn deck (`POST /api/press`, which the viewer checks
and hands to the app as a press of the real deck). The editor at `/` remains the
layout writer.

## Screen saver

`python3 -m orchestratorgb.screensaver show` fills the monitor with a live picture of the
lights' theme (`ember`, `beads` or `firefly`), drawn by the graphics card at
the monitor's own pixels and rate, in HDR (its scenes are made for 5120 × 2160
at 165 frames a second); Esc ends it. The Stream Deck's middle
key of the third row starts and stops it as `rgb-screensaver.service`. Started by
the key it holds the keyboard and the pointer: the window switcher, every other
shortcut and Esc stop at the picture, nothing typed reaches a window under it and
the mouse moves nothing, until the key ends it (the desktop asks once whether it
may; Super+Esc is the desktop's own way out).
It follows
the theme the lights are on and never starts by itself. The key to its left puts the
monitor to sleep on demand. How it is built, how to
write a scene and the off-screen tools: [orchestratorgb/screensaver](SCREENSAVER.md).
