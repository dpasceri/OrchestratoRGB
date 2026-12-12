# The viewer's pages, and the screen saver

The viewer (`python3 -m orchestratorgb.page.fan_map`, the user service `rgb-viewer`) serves
three pages on `http://127.0.0.1:27602`: the layout editor of the twelve-fan
stage at `/`, the 3D page at `/case` and the mapper at `/map`. What it
answers and what it takes is in the [Viewer API](VIEWER_API.md). The screen
saver is a program of its own and is last on this page.

## Fan LED map

This map is the part `twelve-fans`'s: the stage of twelve fans that the kept
themes were written for ([PARTS.md](PARTS.md)). A PC
whose devices the app lights by a map of its own, however each is plugged in,
has that map instead ("The mapper" below).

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
in `GET /api/topology`), from the parts the PC's config names and the drawings
its build names (`drawn`; `orchestratorgb/page/drawings.py`, `python3 -m orchestratorgb.pc.found`). A light the page has
no drawing for is in its list all the same.

What it draws: the PC and the desk, from the modules that PC has. Each drawing
is a module of its own, traced from its maker's manual, published dimensions and
pictures, and each lit part is lit from the stream as the real one is, each light
where a person saw it. Where each thing stands is the PC's build, in that person's
words. A part nobody has drawn is drawn as [ADDING.md](ADDING.md), "A drawing of a
part", says, and is done when the person has held the page against their desk.
Whoever designs the themes works from this page (`python3 tools/twin.py map` reads
where it draws each light), so a thing drawn out of place is designed for the wrong
place. The page stands what the
PC's config and build name; a PC with devices on a map of its own stands in
the case that map names, however each device is plugged in (a fan hub, a plug
of the board's light chip), and a slave whose map this PC holds stands beside
the desk, in its case or, for a case nobody has drawn, in a plain box with
places for fans. Tap
the "fans live" pill for every fan, and every other light the stream reports
with its LED count, a live swatch and its state in words. That includes the
lights drawn in the view (their rows say so), the Stream Deck's screen, which
reports no colours, and any new kind of light. A light on its own onboard
lighting says so instead of reading as off.

The camera HUD at the top shows only the tabs that have something to show.
Each PC's first tab uses its case name. `5000 FRAME` looks through the
FRAME 5000D's glass from above. `7000D` names the 7000D AIRFLOW on either
PC. A plain box or a place waiting for a case is labelled `Case`.
This PC also has Front and Back. The other PC's first tab looks through
its glass from the chair and its Front shows the front and board side.
The desk group has Desk for everything, Screen, Keyboard and Mouse. No two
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
and the live services after a restart. Pictures of the page come from `python3
tools/verify/page.py` and `python3 tools/twin.py`, in the Chromium of the project's
own folder for them (`python3 -m orchestratorgb.pc.pictures` says whether it is
there); the Claude app's built-in browser has no WebGL, and a page that cannot start
it says so.

`case-model.js` constructs the geometry in millimeters with +X toward the
front, +Y upward, +Z toward the glass, and the origin centered at floor level.
The case view reads `/api/topology`, `/api/layout` and `/api/stream`, and sends
nothing but a tap on the drawn deck (`POST /api/press`, which the viewer checks
and hands to the app as a press of the real deck). The editor at `/` remains the
layout writer.

## The mapper

The mapper, `http://127.0.0.1:27602/map`, says where each device of a PC's own map
sits, however it is plugged in: each fan, and a cooler's head and its screen cap. It
maps a PC whose config names a part that brings devices onto that map: `icue-link-hub`
for what is on its own fan hubs, `it8297-fans` for the fans chained on the second
D_LED plug of the board's light chip. What the page asks and sends is in the
[Viewer API](VIEWER_API.md#the-mapper). The map is `devices.json` in the PC's own
folder; the themes and the 3D page read it. Every click is written at once, and the
page shows the map as the app reads it.

The page lists each device by its name in the map: on a hub, four letters of the
hub's serial and its channel (`C0DE-1`); on the board's plug, the plug's `8297` and
the fan's number along the chain, 1 the one nearest the plug (`8297-1`, `8297-2`,
...). The fans on the plug are mapped on the same page by the same steps as a hub's.

- A device in the list: a click lights it on the real PC, one white light with a
  short green tail, every other light dark.
- A ring in the drawing: a click puts the chosen device there.
- `Intake` or `Exhaust`, before the lights are turned: the page takes a fan's lit
  face to be the one its air goes in at, and turns the picture round by that word.
- `120 mm`, `140 mm` or `200 mm`: the size of a fan on a hub. A fan on the board's
  plug has no such buttons: its size is the one the config's `chain` gives it.
- `Turn the lights`, either way: the real fan's lights move round by one light.
- `Tail is on the wrong side`: the tail moves across, and the white light stays.
- `Other layer`: a fan behind a radiator. `Take out`: the device has no place again.
- `Light every fan` shows that picture on every device; `Back to the theme` ends it.

Under the chosen device the page says where its white light and its tail should be,
in words for its place, and on a QX which of the two lights nearest the bottom the
white one is.

The page is the person's way, with their own eyes on the PC ([SETUP.md](../SETUP.md),
step 6). The way below is for an agent with no browser: it types, and asks the
person what they see. Both write the same file and light the same pictures.

### By commands, for an agent with no browser

    python3 -m orchestratorgb.map.machine places                      # the places of this PC's case
    python3 -m orchestratorgb.map.machine test one C0DE-1             # this one white, the rest dark
    python3 -m orchestratorgb.map.machine set C0DE-1 front-1 out 135  # place, facing (out or in), turn in degrees
    python3 -m orchestratorgb.map.machine test split C0DE-1           # this one: a white light and a short green tail
    python3 -m orchestratorgb.map.machine air C0DE-1 intake           # or exhaust, or none
    python3 -m orchestratorgb.map.machine test off
    python3 -m orchestratorgb.map.machine show                        # the map as it stands, and a test that stands

The case is said first (`case`: [SETUP.md](../SETUP.md), step 2). `GET /v1/own`
names each device and its kind
([API.md](API.md#this-pcs-own-mapped-devices)). A test
picture stands for ten minutes (`--minutes`, 60 at most), through every `set` and
`air`; only `test off`, another `test` or its time ends it. Leave it up until the
person has answered.

For each device:

1. **Which one.** `test one`: "One fan is lit white. Which side of the case is it
   on, and which one is it, counting from the top (or the front)?" Say the place
   back before you write it.
2. **Which way it faces.** "A fan has a round cap over its middle on one face. Does
   that face look out of the case, or into it?" `set` with the place, `out` or `in`,
   and the kind's first turn: 135 for a QX, 0 for any other.
3. **How it is turned.** `test split`: "Think of the fan as a clock, with TWELVE at
   twelve o'clock and THREE at three. At what time is the white light? Is the green
   tail on its three o'clock side, or its nine o'clock side?", with the clock's
   words for that place (below) in place of TWELVE and THREE.
4. **Which way it blows.** "Does it blow into the case, or out of it?" `air` with
   their word, `intake` or `exhaust`. Nothing works it out.

**The clock** is laid over the device and read with three on the right; six is
across from twelve. Twelve is the case's top, or its front for a place that lies
flat; three is the glass side, or the case's front for a place against the glass or
the tray (`machine.frame`, `machine.runs`):

| Places | Twelve | Three | The capped face looks at the reader when the entry says |
| --- | --- | --- | --- |
| `front-` | the case's top | the glass side | `in` |
| `rear-` | the case's top | the glass side | `out` |
| `top-` | the case's front | the glass side | `out` |
| `bottom-` | the case's front | the glass side | `in` |
| `glass-` | the case's top | the case's front | `out` |
| `tray-` | the case's top | the case's front | `in` |
| `cpu`, `cpu-cap` | the case's top | the case's front | `out` |

Someone who looks from where three is on their left has the clock mirrored (most
often at a front fan, from outside the case): have them name the spot instead ("at
the bottom, a little toward the glass") and put it on the clock yourself.

**A right entry shows** the white light at six, or where no light is at six the
first one before it on the three side, and the tail running on toward three
(`machine.split_colour`):

| Kind | Lit in the picture | The white light | The green tail |
| --- | --- | --- | --- |
| QX | the ring of twelve at the edge of each face, both alike | 5:30: its lights sit half an hour off the hours | 4:30 and 3:30 |
| LX | the ring of twelve at the edge | 6 | 5 and 4 |
| RX | eight round its middle | 6 | 4:30 and 3 |
| a cooler's head | twenty, run together behind its side wall | just under three | three to two: the side at three is green in its upper half and white in its lower |
| its screen cap | twenty-four | 6 | 5:30 down to 4 |
| a fan on the board's plug | its one ring, as many lights as the config's `chain` says | 6, or the first before it on the three side | the next ones toward three: a sixth of the ring, two at least |

Only the QX's first light is measured (`orchestratorgb/map/kinds.py`); for the other
kinds the table is the rule's word.

**From a reading to a turn.** The picture follows each `set` at once.

- The tail on the nine o'clock side of the white light: the facing is wrong. `set`
  again with the other facing, and ask again.
- The white light 3, 6 or 9 hours past its time, counted clockwise: the device is a
  quarter, a half or three quarters round. Add 30 degrees an hour to the turn where
  the capped face looks at the reader (the clock's table), take them away where it
  looks away. A QX in `front-2` set `in`, read at 8:30: three hours past 5:30, so
  135 + 90 = 225. The turn stays from 0 to 359.
- An hour or two off: on any kind but the QX the entry may be right and the kind's
  first light elsewhere. Correct it the same way once (an hour short is eleven
  hours past), and ask again. On a QX first ask the person to look again: the right
  fan, the capped face, the clock not mirrored. If the reading stands, correct it
  once. What the person sees stands.
- A fan on the board's plug can be any number of hours off: its first light sits
  wherever its maker put it, so no reading is wrong on its face. Correct it the same
  way, 30 degrees an hour, once, and ask again. On the page, `Turn the lights` moves it
  one light a press.

At the end, `test off`, and read the map as after the page ([SETUP.md](../SETUP.md),
step 6).

- A place holds a second fan behind a radiator as `inner`, the last word of `set`.
  A place that is taken refuses a second device: `forget` the first.
- A cooler's head and its screen cap are two devices, at `cpu` and `cpu-cap`.
- A hub's fan's size is said on the page only, and one nobody gave a size is drawn as
  a 120. A fan on the board's plug is drawn at the size the config's `chain` gives it.
- A device with no entry is still lit, in the theme's plain picture.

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
