# The viewer's pages

The viewer (`python3 -m orchestratorgb.page.fan_map`, the user service `rgb-viewer`) serves
three pages on `http://127.0.0.1:27602`: the layout editor of the twelve-fan
stage at `/`, the 3D page at `/case` and the mapper at `/map`. What it
answers and what it takes is in the [Viewer API](VIEWER_API.md). After the
three pages comes what holds for whoever changes the 3D page, from "The case
viewer is what Home Assistant shows" to the page's end.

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
runs one file again in the same sandbox. [The verify skill's page](../.claude/skills/verify/SKILL.md) has the rest:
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

## The case viewer is what Home Assistant shows

- `/case` can be the single source of a page in Home Assistant. The
  integration that shows it there (it is not part of this repository)
  keeps no copy; it passes this page, its modules and three data reads
  through. `rgb-viewer.service` runs from the checkout, so a saved JS change
  is live in Home Assistant immediately. A Python change needs
  `systemctl --user restart rgb-viewer`.
- The page runs in a sandboxed frame with an opaque ("null") origin. It must
  never use `localStorage`, `sessionStorage`, IndexedDB or cookies. URLs are
  resolved against `location.href`, and data comes only through
  `case-parent.js` when `transport=parent`.
- Home Assistant passes through only these paths:
  - the page `case`;
  - modules `assets/<lowercase-name>.js` and `assets/three/<Name>.js`;
  - the signed reads `topology`, `layout` and `stream`.

  Anything else is a 404 there. A new module needs a lowercase name in
  `orchestratorgb/page/`, an entry in `ASSETS` (`fan_map.py`) and a `modulepreload` line in
  `case-view.html`; `tests/test_fan_map.py` enforces this. Restart
  `rgb-viewer` after adding the entry and before saving the page that imports
  the module, or Home Assistant gets a page whose module is a 404. The one
  module of another kind is a theme of a PC's own's copy for the drawn
  monitor ("The drawn monitor's glass and socket"): it is answered from the
  theme's folder at `assets/case-screen-<name>.js`, a name the parent passes
  through, and loaded by `import()` after the page stands, with no preload
  line, so a page never waits on one and one that is missing breaks nothing. New data goes onto
  the stream as a new event, never as a new endpoint, unless the integration
  changes too.
- Never change an event's format. Only add events and fields (VIEWER_API.md,
  "Compatibility contract"). The legacy `colors` event has no reader left
  and may be retired.
- A print or a line on a face lies 0.05 mm or more off it, or is drawn with a
  polygon offset in depth steps only (no slope share where something solid
  stands a hair over it: a share of two drew the ASUS Turbo's backplate dark
  over its screws). From the 5000 FRAME tab on a phone one depth step is about 0.015
  mm, and the Turbo's corner screw, 0.01 mm proud, broke up.
  `tests/test_case_lighting.mjs` holds it for the Turbo; the PowerColor's
  prints are still 0.02 to 0.04 mm off and were not seen to shimmer.

## New hardware must never break the view

- Readers size every frame from the layout of its own revision. Never hard-code
  a light count, an order or a frame size. Skip a frame for another revision.
  Ignore unknown events, kinds and fields.
- Every light the stream reports is shown. One that is not drawn yet is listed
  with its name, LED count, a live swatch and its state (`listedLights`,
  `lightWords`, `lightSwatch` in `case-lights.js`). It is never dropped. To
  draw a light, paint it by id in `paintLights`, say where it shows in
  `lightPlaces`, and name it in `deskPlan`'s `lights` (`case-desk.js`), so
  that its row in the list says it is drawn.
- A drawing that cannot be built is left out, and the rest of the page
  stands. Each piece of a mapped PC is built in a guard of its own (`part`
  in `createMappedPC`, `case-second-pc.js`), and a new drawing is built in
  one like it. Each LT100 tower has its own guard and keeps its own place on
  the wire if the other fails. The older drawings in `case-view.js` (this
  PC's case, board, memory, cards and processor, and the other things on
  the desk) have no such guard yet: a builder there that throws stops the whole page ("The 3D view
  could not start"). A drawing's file that does not load stops the page
  whatever the guard, since the page imports every drawing's file as it
  starts; `tests/test_case_view_desk.mjs` builds the page with each drawing
  by itself.
- `onboard` mode reads "Showing its own lighting", never off.
  `Engine unavailable` reads "Offline". A stale heartbeat blanks everything.

## What a PC's page draws

- **Every drawing ships, and a PC's page shows the ones it has.** The viewer
  says what stands before the page builds anything: `desk` in `GET
  /api/topology`, `{parts, draws}`, worked out from the config and the build
  by `orchestratorgb/page/drawings.py` (`BROUGHT`: a part brings its own
  drawing; `SHELF`: a thing the app lights nothing of, named in the build's
  `drawn`). The page builds those and nothing else (`case-desk.js`: `DRAWS`,
  `deskPlan`), and its tabs are the ones that have something to show
  ("The tabs", below). A new drawing is a name in `drawings.py` and the same
  name in `case-desk.js`'s `DRAWS` (one of `SHELF` in `build.DRAWINGS` too),
  a box in `case-views.js`'s `THINGS`, and a branch in `deskPlan` and where
  `case-view.js` builds it, the building in a guard of its own, as `part`
  builds each piece in `createMappedPC` and `case-view.js` builds each LT100
  tower ("New hardware must never break the view", above). A new
  page file is added to `fan_map.ASSETS`, and the viewer restarted, before a
  page imports it.
- **A mapped PC is drawn one way, whoever it is**: `createMappedPC` in
  `case-second-pc.js` draws a slave beside the desk (`createSecondPC`: the
  7000D with the parts drawn for it, "The drawn slave", below) and the
  PC the page runs on in the main place (`createOwnPC`, the drawing
  `own-pc`, brought by any part of `parts.MAPPED`): the case its own map
  names, as a case alone, or the plain box, with the fans and a cooler's
  head where the map puts each, however each is plugged in (a fan on the
  board's light plug is a plain fan of its size), lit by the code the
  keeper lights the real ones by (`machines` event's `own`,
  `machine-lighting`'s machine `own`, from the app's `GET /v1/own` and the
  stream's `own`). A device nobody has placed is counted
  and listed and drawn nowhere, and a line of plain words says so. `own-pc`
  has the FRAME 5000D's place and stands only where that does not. The page
  of a PC with `twelve-fans` takes none of it.
- **A case nobody has drawn is the plain box** (`kinds.CASES['plain']`,
  `case-plain.js`): a box with places for fans, drawn for `plain` and for a
  case name the page does not know. It is never called the person's case,
  on the page or in words to them.

## The drawn slave

- A master's page draws its slave on the desk beside it (the drawing
  `second-pc`; `createSecondPC` in `case-second-pc.js`), from this PC's own
  copy of that slave's map. Where the map names the 7000D, the Corsair 7000D
  AIRFLOW stands there, with what this PC's build names for it (`second-pc`
  in `orchestratorgb/pc/build.py`: a power supply in its bay, its cable cover, its board
  and what stands on the board); a slave in any other case stands in the
  plain box ("What a PC's page draws", above). [PARTS.md](PARTS.md) has each of
  those drawings: what it is, what it is traced from and what is an estimate.
  Its fans stand in it, each where that PC's own map puts it, the lit face,
  the rings and the blades as the entry and the owner's word of intake or
  exhaust have them (`case-second-fans.js`, from the stream's `machines`
  event). They are lit as that PC lights them: the viewer works out what a
  slave shows, frame by frame, with the code the slave runs, from what the
  app says a slave makes of the beat (the stream's `machine-lighting`). No
  colour comes from that PC and none is made up: a fan is dark while that PC
  is not on the line, and a "split" test picture stands in the theme's place
  on the fan it is on. A fan is drawn at the size the owner says on the
  mapper's page, 120, 140 or 200 (the viewer keeps it, for drawing and for the
  deck's fans gauge, which reads it to show that PC's speeds; a fan is a 120
  until they say otherwise), a plain fan chained on the light plug of that
  PC's board at the size its config's `chain` says, and none turns. The parts
  `createSecondPC` builds into the case, those the build names (it returns
  the board, the memory and the cooler as `board`, `ram` and `cooler`), are
  each built in its own guard: one that
  cannot be built is left out, said once on the console, and the rest stand.
  So is the graphics card: if it cannot be built, the case is as it comes.
  The cooler's two groups of lights and the card's five lit parts are lit as
  that PC lights them (`case-second-lights.js`: painters by the map's kind,
  handed each device's own part of the `machine-lighting` frames by
  `case-second-fans.js`; a cooler's light lands where its entry in the map
  says it is, a card's part takes its one colour, and the card, which has
  no place in the map, is in the `machines` event without a pose). The
  cooler's screen shows the frame the real one shows ("The drawn cooler's
  screen", below). The board, the memory and the cooler's radiator stand as
  their makers' guides fit them, which is an estimate of how a real build is
  put together; the cooler's hoses and the card are laid from photographs of
  one real build. Every part is modelled from the real thing's details and
  dimensions, looked up. Each was traced from the maker's own pictures and
  laid over them; each file's top comment says what is traced and what is
  an estimate. One thing to know before tracing from Corsair's renders
  again: they are not flat pictures (each is taken square on from over a
  meter away, so a part set back shows smaller). What holds for the parts in
  it:
  - What goes to the real cooler's screen and the real card's lights:
    docs/HARDWARE.md, "A cooler's screen and a graphics card's lights".
  - The LX140's lights (`FAN_KINDS.LX140`) are byte for byte the first
    drawing's (`lights: 'drawn'`), not where the real fan's are
    ([PARTS.md](PARTS.md) has both): moving those lights changes a
    look the page has, and is the owner's to decide.

  A drawn slave has two tabs of its own ("The tabs", below), and stands
  whole in the Desk tab.

## The drawn monitor's glass and socket

- The page never gets anything from the real screen. The drawn monitor never
  shows what is on the real screen; it is limited to what the app already
  knows (whether the screen saver runs, true or false), and nothing looks
  at the screen for it. The stream's `screen` event (`display_link.py`)
  carries three facts and no more: whether a monitor is lit, whether the
  screen saver runs, and its theme. Never add pixels, a capture, window
  titles or EDID to it.
- From those the glass is black (asleep, or not known), a soft plain glow
  (lit, whatever is on it) or the theme's copy while the screen saver plays
  (`screenShows` in `case-screen.js`). It fades as the screen saver does: to
  black in half a second, up in a second, a theme change up in 1.6. The
  event names only a scene the screen saver has (`saver_scene`), so a theme
  it names that has no copy on the page is one the real screen shows: the
  glass glows for it, and never shows another theme's picture in its place.
- A copy (`case-screen-ember.js`, `-beads.js`, `-firefly.js`) is the real
  scene turned all the way down, not a look-alike: not the same colours and
  the same motion made anew, but the scene itself at very, very low
  settings, a basic copy that overwhelms nothing. So each is ported from its
  scene's own shaders (the same layout, colours and motion laws, far fewer
  things), as one stateless GLSL function of a point and the time, drawn
  into a 384 × 162 texture at most 30 times a second and only while it
  shows. It must never load a phone, and it must stay smooth: enlarged, the
  glass reads it through a soft filter, never as squares. When a real scene
  is reworked, port its copy again from the new shaders and compare with
  stills of the real one (`python3 -m orchestratorgb.screensaver shots`).
- A theme of a PC's own brings its copy in its own folder, `monitor_copy.js`,
  a module of the same kind as the project's three (orchestratorgb/themes/own.py
  says what such a theme is). The viewer answers the copies of the live
  themes that bring one at `/assets/case-screen-<name>.js` (`fan_map.own_assets`,
  read again whenever the page asks, so a copy written while the viewer runs
  shows from the page's next load) and their names in
  `/assets/case-screens.js`, a module it writes (`screens_module`). The page
  loads each after it stands, by itself (`case-view.js`), and hands it to the
  glass under its theme's name (`add`). One that does not load, is not a copy,
  or whose GLSL does not compile on the device is left out and said in the
  console, and its theme glows: a faulty copy never stops the page.
- `lit` comes from the connector's `dpms` in sysfs (`On` with `connected`).
  Seen on one PC: `On` while lit, and nothing connected once the monitor
  had fallen fully asleep. A monitor put to sleep but still on its socket
  is expected to read `Off`; that has not been watched.
- The glass's light is fitted to this page's tone curve (`SCREEN_LIGHT` in
  `case-view.js`, measured on the page: greys shown on the glass, the drawn
  pixels read back). The picture's white sits just under the glow threshold,
  so the screen's light stays on its own glass, and black stays black.
  Measure it again if the tone curve, exposure or grade changes.
- The cable: the stream's `display` event names the card by its PCI ids and
  the socket by its place among that card's sockets (`port` 1 to `ports`).
  The kernel's connector number (the 4 in `card1-DP-4`) counts across all
  cards and changes with the order they come up: never a key. Which opening on
  the bracket a port is must be seen on the real card: add it to
  `DISPLAY_PORTS` (`case-gpus.js`) only for an opening the owner has had the
  cable in. The way to see it: the cable is moved through every opening
  while a log of `/sys/class/drm/*/status` (read 20 times a second) keeps
  what the PC sees. Every DisplayPort opening of both drawn R9700 models is
  mapped that way, on real cards ([PARTS.md](PARTS.md) has their
  order). For a port not mapped the card's text names the card and the cable
  runs under the case, as an unmapped USB cable does.
- Not seen: the fourth socket the PC lists on an ASUS Turbo card. The PC
  calls it a DisplayPort too. It is taken to be the HDMI opening by the
  board. Nothing has shown that, so it has no entry: add it only once the
  owner has had a cable in it.
- Cards of one model carry the same ids. The event tells them apart with
  `nth` of `alike`: the card's place among the PC's cards with those ids, in
  the order of the board's own bridges (their PCI paths compared from the
  board down, so neither a renumbered bus nor `cardN` changes it; no path or
  address is sent). `DISPLAY_CARDS` (`case-gpus.js`) maps that to the slot.
  When the PC sees fewer of them than are drawn, none of them is named.

## The drawn cooler's screen

- A slave's cooler can have a round screen (the TITAN's screen cap), and on
  the master's page it shows the frame the real one shows, by the logic the
  drawn monitor shows the wallpaper by. What it shows is a theme's own
  pictures, because it is on a PC that says nothing: a live reading from
  that PC has no way onto the page, by the project's own design.
- So nothing comes from that PC for it, as for its lights. Both PCs hold the
  same pictures (`orchestratorgb/themes/<theme>/`, by git) and go by the same clock,
  and **one function picks the frame on both**: `rig.screen_frame` (the
  theme, the show time, when the theme was chosen, how many pictures, how
  many a second). The slave's keeper shows the frame it names (`keeper.py`,
  `screen_feed`); the master's viewer asks it too (`fan_map.py`,
  `machine_screen`) and tells the page the number. Whoever changes how a
  frame is picked changes that one function, never one side.
- What the screen may show is whatever both PCs can work out by themselves:
  scripted, not only still. A theme's pictures are a plain loop unless the
  theme picks for itself, with `screen_frame(t, chosen, count, rate)` in
  `orchestratorgb/themes/<theme>/cooler_screen.py`: then a moment of the theme (a roar, a
  landing drop) can fall on the screen when it falls in the lights. The
  timetable rule binds a picker as it binds a Look. One that fails, or
  answers no whole number in range, is the plain loop, so a faulty picker
  never stops a screen.
- What it cannot show is a reading only that PC has (its liquid's
  temperature, which is what that screen shows by itself whenever our
  program lets it go). No message carries one, and none will: a slave says
  nothing at all on the line (AGENTS.md, "What holds for every change"). Do not
  propose a reading from that PC.
- The stream has two events for it (docs/VIEWER_API.md).
  `machine-screen-pictures`: a theme's pictures shrunk onto one sheet
  (`screen_sheet.py`: every frame, 128 dots each, or less so that a sheet
  stays within 1,536 dots a side: 61 dots for the 600 frames a loop may
  have), of the themes in play only (`screen_sheet.in_play`: the one that
  stands and any it still fades from), sent again as another theme comes in
  (with its beat, ahead of the half turn that cuts the screen to it) and when
  the pictures change. A sheet is 0.4 to 1.3 MB, all of them are made in a few
  seconds on a thread of their own, and ten themes' together came to
  nearly 10 MB, too much to hand every page (at 2,048 dots
  a side the project's three alone were 2.7 MB). A PC's own theme is
  looked for only through `coolerscreen.PICTURES` itself, so `Sheets` keeps
  the folder it is handed, never a copy of it. No frame is ever left off a sheet:
  a theme that picks its own frames jumps from clip to clip, and a page that
  showed "the frame before" would flash another clip's picture.
  `machine-screen`: the theme, the frame's number and the brightness, sent
  when it changes. The sheets are a copy at low settings, as the drawn
  monitor's are: do not make them larger without trying a phone.
- The page (`case-second-screen.js`) shows that frame's cell on the cooler's
  glass, turned as the drawn head's picture stands (`screen.turn`), at the
  master's brightness. The glass is dark when that PC is not on the line,
  when this PC leads nobody, when the theme has no picture for the screen
  (the real one then shows its own), when a frame is told for other
  pictures than the sheet the page holds, and when the stream is gone. At a
  change of theme the picture that stood stays until the new sheet is
  decoded: the real screen cuts from one to the next, never through black.
- A machine has such a screen when its map has a screen cap (`kinds.py`,
  `cap`). Its drawn screen is lit for as long as it follows the beat, a test
  picture standing or not, as the real one is.
- Two things the page cannot know, and shows the theme's picture through:
  that PC's screen unplugged or not opened, and that PC's copy of the
  pictures older than this one's (not fetched, or its keeper not started
  again since: it reads a theme's pictures once). Both would want a word
  from that PC, and it says none on the line, so they stay.
- The three themes' screen pictures are each its theme's own idea and not
  the most basic thing that could be drawn there; [PARTS.md](PARTS.md)
  has what each is:
  - Firefly's is drawn by the wallpaper's own moon code
    (`tools/cooler_screen_firefly.py` reads `themes/firefly/screensaver`; nothing of the
    moon is copied). **When the wallpaper's moon changes, draw this screen
    again** with that tool, and a slave shows it after its next fetch.
  - What holds for the next one: a picture for this screen is its theme's
    own idea, fills the round, reads at 60 dots (the size it has from the
    chair), and keeps time with the lights where it can. Its tool is kept
    in `tools/`: pictures whose tool is lost cannot be mended. Frames a
    second times a frame's size stays under about 380 kB a second, the most
    seen to cost a slave's fans no frame (ember's and beads' busiest frames
    are saved coarser to hold it). A designer or a counter agent that draws
    on the card waits while the wallpaper shows, for as long as it shows:
    tell the owner at once when agents are held by it.
  - `follow.Following.shown` hands a picker when its theme was chosen, and
    moves that time at the moment a picture would cut, never when a beat
    arrives: also when the theme that shows is chosen again or another is
    taken back before it showed. A picker handed the time of the beat's
    arrival starts its opening over when a beat comes.

## The drawn deck's pictures

- The drawn Stream Deck can show the pictures the app itself draws for the
  real deck: each key's picture and the screen, as small stills from the
  engine (`deck_view.py`, `GET /v1/deck` and `/v1/deck/screen`) on the
  stream's `deck` and `deck-screen` events. It costs very little, because
  the data lives in the same app: nothing is pulled from the keyboard, it
  goes from the app to the render. The knobs and the screen are in it too.
- What may travel: pictures the app drew, as stills (a key's once its look has
  stood half a second, never per frame; the screen's at most once a second
  while a page watches), which page is on the keys and how bright the deck is
  set. What may never travel: presses, press times, anything typed, anything
  read back from the deck. A key's still is known by what it shows standing
  (which picture, awake or asleep, chosen or not), never by a press, so a press
  changes nothing on the stream; keep it so.
- The page decodes the stills from `data:` URLs (no fetch, no blob URLs, no
  storage) and draws a key's still scaled by the level as the deck scales its
  pictures, the screen's as it comes (its brightness is in it). Offline, a
  stale stream or no deck: no pictures, the screen dark.
- A tap on the drawn deck presses the real one. The drawn deck is the real
  deck's mirror, since both come from the same place: what is on the real
  deck matches one to one what is on the page in Home Assistant, and a press
  on the drawn one does exactly what the same press on the real deck does,
  the theme key and the Time Warp key with their whole pages included (opened
  from Home Assistant, the real deck flips to the page too). No app is started from the drawn deck.
- The contract every hop checks is docs/VIEWER_API.md, "Pressing the drawn
  deck"; change it there and in every hop at once (the Home Assistant
  integration builds to it). A press names what the key showed
  (`themes:open`, `theme:ember`, `warp:red`, ...), as the app names it in the `deck` event,
  never a key number. Both knobs turn, each through the real knob's code
  (the fans' speed is meant to be set from there). Never pressable: the
  three app keys, the monitor and wallpaper keys, the number pad's key and
  every key of its page (a press from there must never type: docs/DECK.md, "The deck's
  number pad"), the dictation key and its page's Back (a microphone is
  turned on at the real deck alone: docs/DECK.md, "The deck's dictation page") and
  anything for the keyboard. The dictation page is never drawn there and
  never named: while it has the real deck, the drawn one shows the page
  under it. The wallpaper page is drawn there over the main page, each key
  and the screen a piece of its picture, a new one each second, while presses
  still go to the page under it (docs/DECK.md, "The deck's wallpaper page"). No hop and not the page
  ever sends a press twice. The
  app's `POST /v1/deck/press` is the gate (`deck_press.py`); the press goes to
  the deck's own input thread and through the same code as a real one
  (`Controls.remote`, one entry a name in `REMOTE_KEYS`), and the journal marks
  it "(remote)". Still nothing about a press travels: no press, press time or
  "who pressed" in the API or on the stream; the pictures change because the
  state did.
- On the page only taps on the model and clicks on a card's buttons press: it
  listens to no key. A tapped key squeezes on the page as on the deck; a tap
  on either knob opens their card: both knobs with their live values and
  minus, press and plus each, one click a tap. A tap on a key the app gives
  no name opens the keyboard's card as before.

## The tabs (quick views)

- A PC's page has the tabs that have something to show there, in the order
  below, each showing only what stands, and opens on the first of them
  (`case-desk.js`, `deskPlan`: `views`, `groups`, `home`; a view stands
  when its subject does, and Desk when anything does). A PC with nothing
  drawn gets no tab and a line that says so, with its lights in the list.
  On a PC with devices on a map of its own, however each is plugged in, the
  first group looks at the case its map names, then its front and back.
  `tools/verify/page.py compare` draws every tab at desktop and phone size,
  old against new.
- **Use the case name for every PC in the camera HUD.** The first tab of
  each PC's group shows the short name of the case drawn there. Use
  `5000 FRAME` for the FRAME 5000D and `7000D` for the 7000D AIRFLOW.
  Use `Case` while waiting for a case or showing the plain box. When a
  map changes the case, update the label without changing the view ID or
  the selected camera. Front and Back keep their direction names.
- What follows is the page of a PC that has every drawing: nine tabs in
  three groups, the PC in the FRAME 5000D (5000 FRAME, Front, Back), its slave
  (7000D, Front) and the desk (Desk, Screen, Keyboard, Mouse). The views
  are chosen to show each thing once and well, without two that show the
  same: a picture of every tab at the four page shapes below, and a count
  of each fan's lit pixels in every view, each fan lit alone, say which
  views are redundant. The page opens on 5000 FRAME.
- What each shows that the others do not:
  - 5000 FRAME: square on through the FRAME 5000D's glass from 42° up (52° on a
    page taller than wide, which has height to spare): the side row with
    its X covers, the floor fans over the low row in front of them, the low
    row, the board, the memory and the cards, and on a wide page the
    neighbours that fit. A corner view shows each of its fans smaller and
    the side row not at all (the front fans hide it); a view square on and
    low hides the floor fans behind the low row; a view from the top shows
    them, through the roof's mesh, and little else.
  - Front and Back: the front's three fans, its light line and button, with
    its neighbours on the desk whole; the back's fan, sockets and cables.
  - 7000D: through the slave's glass along the line of sight from the chair
    (from the middle of its glass to `SECOND_PC_EYES`, which
    `case-second-pc.js` turns the glass square to): what stands behind its
    glass. The tab is named for the case; a slave in the plain box has the
    tab Case (`SECOND_PC_TABS`).
  - Front, the slave's: its front and its board side alike, from a little
    above: the faces of the fans behind each, which its glass does not
    show.
- No two views of one PC look from within 60° of each other on any page
  (`APART` in `case-views.js`): today's stand at least 87° apart.
- A tab's camera is never typed in. `case-views.js` gives each tab a direction
  and the things it must show, as boxes read from the models' own sizes and
  places (`THINGS`); `frameView` then puts them whole in the middle of the part
  of the page the bars leave free, as large as they fit, for the page's shape.
  The slave's two directions are turned with it (`SECOND_PC_POSE`). Fixed
  looks at the middle of the case cut the things on the desk off. A new
  thing on the desk gets a box there and joins Desk's list.
- Do not add a tab without asking: nine is two rows on a phone, and the page
  is not to become a wall of buttons. Keep each group together and each
  case name on one line. On a phone the two case groups share the first
  row, with the desk and the live count on the second. Check that all
  nine tabs fit in two rows from 340 px wide with the live count. A
  smaller screen or a longer status can need another row. When the bars
  change height, keep the lights list below the status button and frame
  the tab's camera again for the space left (`case-view.js`).
- The Keyboard tab aims at the drawn keyboard: `THINGS.keyboard` is its
  model's own box (`KEYBOARD_DIMENSIONS` where `KEYBOARD_POSE` puts it, its
  cable's plug out of the back and its palm rest on the front included; the
  cable is not part of it).
- The Screen tab takes the keyboard in while it costs the picture up to 1.125
  (`cost` in `case-views.js`), not `ALSO_COST`. With its palm rest the
  keyboard costs 1.11 on an iPad lying down, and under `ALSO_COST` it was
  left out there: its front under the bottom bar, the rest off the page. At
  1.125 the same shapes of page take it in as without the rest, to within
  2 px of width; a desktop window (1.18) leaves it out.
- A tab that stands far back (Desk on a phone is 9.5 m away) pushes the floor's
  fade behind the last thing it shows (`setFog` in `case-view.js`); the PCs'
  tabs keep the fade where it was (5000 FRAME on a phone moves it 6 cm). The tabs'
  looks are checked at four page shapes: 1600 × 900 (a desktop window),
  924 × 690 (an iPad lying down in Home Assistant: the frame is the page
  minus the sidebar, 112 px less than the screen's height), 820 × 1044 (an
  iPad upright) and 390 × 680 (a phone): every tab's things whole, in the
  middle of the free part of the page.

## USB sockets (the mouse's cable)

- The stream's `usb` event (`usb_ports.py`) carries vendor and product ids and
  each device's root-port firmware location code (ACPI `_PLD`). The code names
  the physical connector and survives PCI renumbering. Never key a socket by
  PCI address or bus number. Send no names, serials or paths.
- `USB_SOCKETS` in `case-board.js` ties codes to sockets drawn on the I/O
  shield (`board.sockets`) or on the case's front I/O (`model.sockets`, from
  `case-model.js`). Add a code only after the owner confirms which physical port it is,
  with a device plugged in. The owner walks a device through the ports one at
  a time when they choose. Do not ask them to map ports unprompted.
- Mapped so far on the X570 AORUS XTREME's rear I/O, each with a device
  plugged in: `0x80000204` is the red USB beside the USB-C (Intel LAN row),
  `0x80000203` is the USB-C. That board's code groups:
  - `0x8000000[1-4]`: the CPU's rear stack (red, red, white, blue);
  - `0x8000020[1-4]`: the chipset's rear ports (two red beside the 10 GbE
    jack; a red and the USB-C beside the Intel jack);
  - `0x80000206`: the USB 2.0 hub feeding the four black USB 2.0 ports (by
    hub port);
  - `0x800001xx`: internal headers and the case front.

  The `_PLD` left/right values are meaningless on that board.
- An unmapped socket, a device behind a hub, or no reading puts the cable under
  the case; the one exception is the mouse in the mouse pad's hub, whose cable
  goes to the pad's box (`mousePadPort`). On that hub, port 1 is the pad's own
  LED controller; port 3 is the USB-A in the box's right side (seen with a
  mouse in it) and port 2 the one in its front face, by elimination
  (`PAD_HUB_PORTS`). Never label unmapped ports.

## How the 3D page looks

- The case is smooth satin black steel, never textured.
- The look must hold with the lighting at full brightness (LEDs at 234–255).
  The light must stay in the fans: keep the loops' display knee (`KNEE`),
  the soft short spill (140 mm inset, 420 mm reach, linear falloff,
  half-second smoothing) and the bloom threshold. Measure flicker before and
  after any lighting change.
- The look in `case-look.js` also has:
  - the spill stopping at solid parts (`bakeSpill`: cards, panels and the PSU
    block it, a lattice passes half), with its inset, reach, falloff and
    smoothing unchanged;
  - a faint sheen on the floor (`createFloorMirror`): only what stands within
    about a hand's width of the floor shows in it (`MIRROR_REACH`), so it
    never washes the desk with colour. It is a second small picture of the
    scene, drawn every other frame, and the first thing a slow device drops
    (before any resolution);
  - soft boxes only the steel reflects (`SHEEN` in `case-view.js`), so the
    black case has a shape against the dark, a thin glint on the glass, and a
    slightly richer grade after the tone curve (`uGrade`).

  With these, flicker on the same recorded lighting is within 4 % of what it
  was without them, on a phone and on a desktop; keep it there.
- Likeness comes from the maker's own papers and pictures (its manual or
  quick start guide, its published dimensions, its product photos from every
  side) and from reviews' close-ups, with a person's ruler where nothing is
  published; not from a person's own photos, which only show what is wrong.
  Each drawing's sources are in its file's top comment and in its entry in
  [PARTS.md](PARTS.md). How a part is drawn, checked and stood
  where a person's desk has it: [ADDING.md](ADDING.md), "A drawing
  of a part".
- Add no new objects without asking. What is drawn beside the case, board and
  fans is in [PARTS.md](PARTS.md), each drawing with what it is
  traced from, what is an estimate and how it is lit. What holds for them:
  - A memory series not drawn yet stands as a plain DIMM (with a light bar
    when a light names its slot); add its shape to `RAM_MODELS` and
    `RAM_SERIES` (`case-ram.js`).
  - The ZWA-2 antenna's blue status light belongs to Home Assistant (Z-Wave
    JS UI holds the antenna's port, so this app must never open it); it is
    not in the stream and is drawn on, blue (`ANTENNA_LIGHT`).
  - Never key a graphics card by PCI address.
  - The keyboard is drawn like the rest of the project, with keystroke
    security kept in mind: the page never has access to a keystroke.
    Keystrokes: the drawn keyboard shows the stream's lights and nothing
    else. The page never listens to key or input events for it, keeps no
    pressed-key state and draws no lock lights, and its module touches no
    page at all (`tests/test_case_keyboard.mjs` reads the source for this).
    The page's own key handling is unchanged: Escape closes its cards, the
    arrow keys move the camera. A tap on one of the deck's keys or knobs can
    press the real deck ("The drawn deck's pictures" above); a tap anywhere
    else on the keyboard opens its card. What its deck's keys and screen may
    show, and what may travel, is in "The drawn deck's pictures" above.
  - What the monitor's glass shows has rules of its own: see "The drawn
    monitor's glass and socket".
  - A slave's case: its spot is worked out from named numbers and never typed
    in (`case-second-pc.js`). The numbers to nudge are this PC's, in its
    build: `eyes` and `second-pc` of its `distances` (`EYE_DISTANCE` and
    `SECOND_PC_GAP` in that file). Its card says only what is drawn
    (`secondPcStatus`).
    This PC's tabs and the keyboard's and the mouse's draw the same pixels as
    without it. Known and not
    mended, since mending changes looks: the key light's shadow map is
    redrawn by whichever picture is drawn first after something moves, and
    when that is the floor's mirror the parts on other layers cast no shadow
    until the next redraw; and after a camera jump the floor's reflection is
    placed from the camera's turn before it for a frame or two.
- The board's place in the case follows the ATX spec and its slots.
  PCIEX16 is ATX slot position 2, so it sits under cover 2 (`BOARD_TOP`). Its
  rear edge is 2.1 mm in front of the rear panel's inner face (`SLOT_PLANE`),
  where the covers and the cards' brackets sit. The I/O window (`IO_WINDOW`)
  is measured on a straight-on rear photograph. Don't move one without the
  others.
- The front light line and the power button are drawn from photos of four
  test frames on a real case (`FRONT_LINE` in `case-model.js`, the facts in
  HARDWARE.md; [PARTS.md](PARTS.md) has how they are drawn). Change
  one only from a new photo of a test frame.
- Speed work must never change the look. The phone comes first: check iPhone
  width.
