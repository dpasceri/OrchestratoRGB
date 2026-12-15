# RGB viewer receiver — API v1

A page that embeds the viewer, or another program that reads it, connects to
this service. This project does not discover or configure such a program.
Default service: `http://127.0.0.1:27602`.
The existing hardware API remains separate on port 27600.

## Probes and discovery

| Method / path | Response |
| --- | --- |
| `GET /health` | Viewer process health, service name and API version. Does not assert hardware health or wake samplers. |
| `GET /api/viewer` | Endpoint discovery, stream transport/encoding, authentication mode and embed path. No hardware request. |
| `GET /api/topology` | `fans`: twelve RGB fan IDs, channel numbers, models and LED counts, the twelve-fan layout's own and the same on every PC. `desk`: what of the project's drawings stands on this PC's page ("What the page draws" below). No hardware request. |
| `GET /api/layout` | Saved version-2 fan poses, or `null` before any are saved; 503 if the saved file is unreadable. |
| `GET /api/lighting` | JSON snapshot of every light: the lighting layout plus each light's mode, status, reason and colors. 503 while the engine is unreachable. |
| `GET /api/fans` | JSON snapshot of observed fan and strip RGB values. |
| `GET /api/motion` | JSON snapshot of 13 RPM readings and seven QX temperatures with independent freshness. |
| `GET /api/stream` | One Server-Sent Events connection with lossless lighting frames, telemetry and layout updates. |
| `GET /case` | The case viewer: whatever of the project's drawings this PC has, and nothing else ("What the page draws" below), live, with a list of every light. On a PC that has them all, that is the PC, its board, fans and strip, and the lit devices on the desk (mouse, mouse pad, headset stand, keyboard and its Stream Deck); beside them a slave whose map this PC holds, its fans, cooler and card lit as it lights them while it follows this one (`machine-lighting`: worked out here by the code that PC runs, from the beat; nothing on the stream comes from that PC itself). A PC with nothing to draw has the floor, the list and a line that says so. |
| `GET /case?embed=1` | The same page for an embedding app (it has no header or sidebar either way). |
| `GET /assets/case-build.js` | This PC's build as one of the page's modules, written by the viewer from the checked data: how this PC is put together of the drawings it has, which the page's files import as `./case-build.js` ("This PC's build" below). No hardware request. |
| `POST /api/press` | A press on the drawn Stream Deck, local requests only, checked and forwarded to the lighting app: see "Pressing the drawn deck". |

Hardware access is observational through the existing API but for three routes:
`POST /api/press` presses the drawn Stream Deck, only as "Pressing the drawn
deck" below allows (the theme page's keys, the Time Warp page's keys, the two dials);
`POST /api/map` hands the mapper's orders to the app, only
from this viewer's own page ("The mapper" below: a test picture on a slave
or on this PC's own mapped devices, a device's entry or its air), and keeps a fan's size
here, in `fan-sizes.json`,
which the app reads too (every 2 s, for a slave's speed on the deck's fan
gauge); and `PUT /api/layout` saves the validated
fan layout, which the 3D view draws by and by which this PC's themes in their
new looks (where `python3 -m orchestratorgb.themes.rig` has turned them on) place the real
fans' light, read when a theme's scene is made (a theme switch or a restart).
No stream message changes anything, and no other route changes lighting, fan
duty or engine state. A read-only proxy in front of the viewer can omit all
three.

## Stream

Response: `Content-Type: text/event-stream`, `Cache-Control: no-store, no-transform`,
`X-Accel-Buffering: no`. Disable buffering in any proxy in front of the viewer
and allow a long-lived response. The viewer handles native reconnects and closes its feed
when the document or viewport is hidden. It resumes with current snapshots.

Lighting frames are pushed: the engine hands every third frame it sends the
fans (about 32 a second at 95 fps; `--lighting-hz`) to one shared relay as it
makes it, and the relay sends it on at once (about 1 ms engine to browser on the
PC). An engine without the push stream is sampled instead, at up to 8 Hz, timed
just after the engine records its colours. The legacy `colors` frame, layouts
and states come from that sampler in either case. One telemetry worker samples
at 1 Hz. Neither depends on the subscriber count. Workers sleep when the
last subscriber disconnects. Each topic retains only its latest snapshot.
Static colors and unchanged layouts are not retransmitted; telemetry renews its
remaining validity even when measured values are constant.

Events:

* `lighting-layout`: what every light is (see Lighting stream below). Sent
  before any `lighting` frame packed with it, and again whenever it changes.
* `lighting`: base64 `rgb8-lights-v1` frame with every LED of every light.
* `lighting-clock`: when the engine time of the next `lighting` frame is known
  (pushed frames), sent directly before it:
  `{"revision":"f8c0b403","frame":7681828,"engine_ms":199341319.952}`.
  `frame` is the engine's frame number (gaps are frames not sent), `engine_ms`
  the engine's monotonic clock when it made the frame (the same clock as the
  SSE `id`, so `id - engine_ms` is the relay's delay). It belongs to the one
  `lighting` frame that follows it and only for the same layout revision. A
  reader may show frames on this clock to keep their even spacing; a frame
  without one is shown on arrival.
* `lighting-state`: each light's mode, status and reason, sent when it changes.
* `colors`: legacy base64 `rgb8-base64-v1` frame (fans and strip only), kept
  byte-for-byte for readers that predate the lighting events. Frozen: it never
  gains devices. New readers ignore it.
* `motion`: the `/api/motion` JSON shape, with replay/sampling delay deducted
  from `valid_for_ms`. Expired values become null/unavailable. QX
  `temperature_c` records expire independently of RPM. Its entries are those
  of the parts the engine says this PC has (`parts` in its `/v1/state`):
  the twelve fans with `twelve-fans`, `psu` with
  `icue-link-psu`. An engine that does not say, or cannot be read, is taken
  to have both.
* `layout`: the saved layout, or `{"error":"Saved layout unavailable"}`.
  Keep the last valid arrangement if unavailable.
* `usb`: which physical USB socket each device is plugged into, sent when it
  changes (checked every second):
  `{"devices":[{"vendor":"1b1c","product":"1b5c","location":"0x80000204","hubs":[]},…]}`.
  `location` is the firmware's location code of the root port the device
  hangs from: the kernel's port `location`, from ACPI `_PLD`, shared by a
  socket's USB 2 and USB 3 halves, so it survives PCI re-enumeration. `hubs`
  lists the hub ports below that root port. Only ids and codes are sent, no
  names, serials or paths. The case viewer ties codes to sockets drawn on the
  I/O shield and the case's front I/O (`USB_SOCKETS` in `case-board.js`).
* `memory`: every memory stick on the board and its DIMM slot, from the
  firmware's memory table, sent once per connection (it cannot change while
  the PC runs):
  `{"modules":[{"slot":"DDR4_A1","model":"Ripjaws V","part":"F4-3600C14-16GVKA","lit":false},…]}`.
  `model` is the series' name, or the part number for a series this service
  does not know; `lit` says whether the engine drives its lighting. The lit
  sticks are also `ram` lights, whose layout entries name the same `slot`.
  `modules` is empty when the table cannot be read.
* `gpus`: every graphics card the PC sees, sent when it changes (checked
  every second):
  `{"cards":[{"vendor":"1002","device":"7551","subsystem_vendor":"1043","subsystem_device":"0626"},…]}`.
  Each display-class PCI device's ids and its card maker's (subsystem) ids, in
  id order. No addresses, paths or names are sent. The case viewer tells its
  drawn cards apart by maker (`GPU_MODELS` in `case-gpus.js`).
* `cpu`: the processor's model and temperature, sent when either changes
  (checked every second): `{"model":"AMD Ryzen 9 5900XT 16-Core Processor","temperature_c":62}`.
  `model` is the kernel's model name; `temperature_c` is the k10temp
  driver's control temperature (Tctl) to the whole degree. Either is null when
  it cannot be read.
* `screen`: what the monitor's glass shows as far as the app knows, sent when
  it changes (checked every second): `{"saver":true,"scene":"ember","lit":true}`.
  `saver` is whether the screen saver is running (the lock it holds). `scene`
  is the scene it shows, or would show if started: the lights' scene (the
  engine's `desired.scene`) when the screen saver has one of that name
  (`ember`, `beads`, `firefly`), otherwise `beads`, the one it stands in with;
  null while the engine cannot be read. One case reads wrong: when the lights
  move to a theme without a screen saver scene while it runs, it keeps the
  scene it shows, and this says `beads`. `lit` is whether a monitor is lit: a
  connector `connected` with its `dpms` On. It is false when the monitor is put
  to sleep or has fallen fully asleep and off its socket, and null when the
  connectors cannot be read. Nothing comes from the screen itself: no picture,
  EDID or names. The drawn monitor shows only what the app already knows.
* `display`: which graphics card socket each monitor is plugged into, sent when
  it changes (checked every second):
  `{"displays":[{"connector":"DP","port":4,"ports":4,"connected":true,"width":5120,"height":2160,"card":{"vendor":"1002","device":"7551","subsystem_vendor":"148c","subsystem_device":"2443"},"nth":1,"alike":1}]}`.
  `connector` is the socket's kind (`DP`, `HDMI-A`, …; `Writeback` connectors
  are not sockets and are never listed). `port` is the socket's place among its
  card's sockets of that kind, from 1, in the order of the kernel's numbers,
  and `ports` is how many of that kind the card has. Which opening on the card's
  bracket a `port` is cannot be read: the case viewer maps only the openings
  in `DISPLAY_PORTS` in `case-gpus.js`, every DisplayPort opening of the three
  cards. `card` is the
  card's ids as `gpus` gives them. Two cards of one model carry the same ids:
  `alike` is how many cards with these ids the PC has, and `nth` (from 1)
  which of them this one is, in the order of the board's own bridges (the
  cards' PCI paths compared from the board down, so a renumbered bus or
  another `cardN` does not change it). The case viewer maps `nth` to a slot
  (`DISPLAY_CARDS`). `card`, `nth` and `alike` are all null when the ids
  cannot be read. `width` and `height` are the monitor's preferred
  picture size (its first mode), both null when that cannot be read. The
  kernel's own connector number (the 4 in `card1-DP-4`) counts across all cards
  in the order they came up, and `cardN` changes per boot, so neither is sent.
  A monitor that falls fully asleep drops off its socket though its cable has
  not moved, so the last displays seen connected are sent on with `connected`
  false until a monitor is seen connected again; the list is then what is
  connected. The service keeps that memory in `displays.json` in its state
  directory, so it outlasts a restart. `{"displays":[]}` until a monitor has
  been seen. No EDID, names, serials, paths or PCI addresses are sent.
* `deck`: small stills of the pictures the app draws for the Stream Deck's
  twelve keys, sent when they change and replayed on connect (the engine's
  `GET /v1/deck`, read only when a new revision is named: by the engine's frame
  stream the moment the stills change, about 0.6 s after a press, or without
  that stream by `/v1/state`, checked every second): `{"revision":"4f7ede52","present":true,"page":"main","level":1.0,"keys":[null,null,null,"/9j/4AAQ…",…],
  "names":[null,…,"themes:open",null,"warp:open",null,null,null],"dials":{"left":{"sets":"brightness","value":"100 %"}}}`.
  `keys` are in `deck-keys` order (row-major from the back-left), each a base64
  80 × 80 JPEG of the key's picture at full brightness, upright as the owner
  sees the key (its top toward the dials), or null where the key shows its
  colour (`deck-keys` has it). A reader draws each still scaled by `level` as
  the deck scales its pictures (each value times `level`, 0 to 1), and the key's
  colour where its still is null. `page` is `main`, `themes` (the deck's
  theme page: its twelve pictures, and a name for Back, for each theme and
  for an arrow that leads to more themes), `time-warp`,
  `number-pad` (the deck's number pad page: its twelve pictures, every `names`
  entry null) or `tornado` (Tornado Mode's show has the keys: every still
  null, so each key is its colour, and every `names` entry null); a reader that does not know a page still draws its stills.
  The deck's dictation page is never one of them: while it has the real
  deck's glass this event goes on telling the page under it, and a press from
  the drawn deck does what it would do on that page. Nor is the deck's
  wallpaper page, which the real deck wears while the screen saver shows:
  this event then tells the page under it and its names; while that is `main`
  every still is the piece of the wallpaper in that key's window, made anew each
  second (and `deck-screen` the wallpaper's top). Otherwise a still is
  what the key shows standing (its poster frame, asleep as the deck shows a
  sleeping key), published once the deck's look has stood for half a second:
  never a frame of a loop, the brightness or a press. `names` says what a press
  calls each key of the page shown ("Pressing the drawn deck"), null for a key
  that cannot be pressed from the page: the app's own names, so a reader never
  works one out. `dials` lists the dials a press may turn (`left` and `right`)
  and what each sets now in words to show: the left
  `{"sets":"brightness","value":"75 %"}`, or `{"sets":"blades","value":"clockwise, slow"}`
  while Time Warp is on; the right `{"sets":"fans","value":"50 %"}`.
  `present` is false, every key and name null and `dials` empty, while there
  is no deck, no engine, or an engine without stills: no pictures, nothing to
  press. About 19 KB on the main page and 34 KB on the Time Warp page; a
  brightness change sends the same stills with the new `level`; nothing while
  nothing changes.
* `deck-screen`: the deck's screen as one small still, read once a second
  while a page is connected and sent only when it changed:
  `{"revision":"…","jpeg":"/9j/…","width":240,"height":128}`, every field null
  without a deck. The picture's top is toward the dials; its brightness and
  gauges are drawn into it, so it is shown as it comes. About 10 KB, so about
  10 KB/s while the screen moves (the themes' backdrops always do), only while a
  page watches. Both deck events carry the app's own drawings for the deck and
  nothing from any device: no presses, no press times, nothing typed.
* `machines`: every paired slave PC's placed devices as the 3D view stands
  them in that PC's drawn case, read once a second while a page is connected
  and sent only when a map or a fan's size changed:
  `{"machines":[{"machine":"1","live":true,"case":"7000d","devices":[{"name":"AB12-3","kind":"lx","lights":18,"place":"front-2","layer":"outer","air":"intake","size":120,"at":[204.5,360,0],"up":[0,1,0],"lit":[1,0,0],"out":[1,0,0],"rings":[[90,1],[90,1]],"colours":null}],"key":"a1b2c3d4"}]}`.
  `at` is the device's middle in the case's own millimetres, `up` the place's
  up, `lit` the way its lit face looks, `out` the way out of the case there,
  `rings` each ring's first light (degrees clockwise from up seen from the
  lit face) and way round (1 or -1); all worked out by `fan_map.drawn_map`
  from the map the slave told. `air` is the person's word, `"intake"`,
  `"exhaust"` or `null`. `size` is a fan's size in
  millimetres, 120, 140 or 200: for a `qx`, `lx` or `rx` the person's word on the
  mapper's page, kept by this viewer and not by the slave ("The mapper" below),
  120 unless said; for a plain fan (`fan120`, `fan140`, `fan200`: one chained on a
  plug of the board's light chip) its kind's, as the config's `chain` says it;
  `null` for a device that is not a fan. `colours` is the device's lights one by one
  while a "split" test picture shows it, else `null`: what a slave shows of a theme
  is not in this event but in `machine-lighting`. `key` is eight letters
  that name these devices and their counts of lights; a `machine-lighting`
  frame made for them carries the same. `{"machines":[]}` with no slave or
  no app. `case` is the kind of case that PC's map names (`orchestratorgb/map/kinds.py`:
  `7000d`, or `plain` for a case nobody has drawn; `""` when the map says
  none). The 3D view reads it: the 7000D with that PC's
  parts stands for `7000d`, and a plain box (`case-plain.js`) with the fans
  in it for any other name, one this page has never heard of too
  (`case-second-pc.js`, `dress`), and the cooler's head
  where that map places a `titan` or a `cap` (its screen dark there: the
  screen's pictures go to the cooler the 7000D is drawn with); with no name, or no slave in the event,
  what stands stays, which is the 7000D on a page never told a case. The 3D view draws a `qx`, `lx` or `rx` as a fan of its `size`
  (`case-second-fans.js`: a QX or LX at 140 as the twelve fans' 140s are drawn,
  and at 200 from its kind's proportions, since no 200 is traced; an RX at 140
  or 200 as a 120, since no RX of either size is drawn), a plain fan as a fan of
  its size with one ring of lights, traced from no real fan (`case-fans.js`),
  and paints the cooler's
  two groups of lights (`titan`, `cap`) and a graphics card's lit parts
  (`aorus`) on its own drawings of them (`case-second-lights.js`). A device
  the page stands by its own drawing and not by a place of the map (a
  graphics card) is in the event with `place`, `at`, `up`, `lit`, `out`
  and `rings` all `null`, so that its lights travel in `machine-lighting`
  with the others'.

  On a PC whose config names `icue-link-hub` (its own iCUE LINK hubs) or
  `it8297-fans` (fans chained on a plug of its board's light chip), and so has
  devices on a map of its own, however each is plugged in, the event also has
  `own`: that PC itself, for the main place of the page, in a slave's shape. It is `null` while the app
  does not say (it is down, or was started before the config named such a part),
  and else
  `{"machine":"own","live":true,"follows":"own","mapped":true,"case":"plain","test":"","devices":[...],"key":"f6bb0d33"}`,
  made from the app's `GET /v1/own` ([API.md](API.md), "This PC's own mapped devices")
  once a second (`fan_map.Server.own_entry`). `live`: the app lights them
  now. `follows`: whose settings light them, `"own"`, `"master"` or `null`
  (the still colour, or nothing). `mapped`: the app has looked at what is
  plugged in and tells a map. `case`: the kind of case that map names, `""` when
  it names none. `test`: the test picture that stands on them (`"all"`, `"one"`,
  `"split"`), or `""`. `devices` are as a slave's, with one difference:
  every device that has lights is in it. One nobody has placed yet has
  `place`, `at`, `up`, `lit`, `out` and `rings` all `null`. One that has a
  place in the map and no drawing here (a kind the map does not know) keeps
  its `place` and `layer` and has the other five `null`. Either is lit all
  the same (the theme's plain picture), so its colours travel in
  `machine-lighting`, and a reader lists it and draws it nowhere. The 3D view
  (`case-second-pc.js`, `createMappedPC`: the one way a mapped PC is drawn,
  for a slave and for this) stands the case that kind gets where the FRAME
  5000D stands on the page of a PC with the twelve fans: the 7000D as a case alone for `7000d`,
  the plain box for any other name, and nothing while no case is said. Where
  the map places a cooler (`titan`) or its screen cap (`cap`) it stands the
  cooler's head there; its radiator and hoses are not in a map and are not
  drawn, and its screen stays dark (the app shows no picture on it). Any
  other PC's event has no `own` at all.
* `machine-lighting`: what each slave PC shows of the
  theme, for the moment of every relayed frame of this PC's own lights,
  sent only when it changed:
  `{"machines":[{"machine":"1","key":"a1b2c3d4","rgb":"<base64>"}]}`. `rgb`
  is three bytes a light, the lights of that machine's devices in the
  `machines` event, in that event's order, each device's in the order they
  are sent to it. A reader paints a frame only when its `key` is the `key` of
  the `machines` event it holds for that machine, so one map's colours never
  land on another's devices. No colour comes from the slave for this: a
  slave lights itself from the beat's settings and the show time alone
  (`follow.py`), and the viewer runs that same code with what the app says
  a slave makes of the beat (the engine frame stream's `beat`,
  [API.md](API.md)). A machine is in it only while it is on the line and
  shows no test picture; `{"machines":[]}` while this PC leads nobody, and
  a reader then takes the theme's colours off that machine's devices. It
  needs the engine's frame stream: with sampled colours only, it is not
  sent.

  This PC's own mapped devices are in it too, after the slaves, as
  the machine `"own"` with the `key` of the `machines` event's `own`: what
  they show at that moment, worked out the same way from what the app
  says their lights stand on (the engine frame stream's `own`), by the code
  the app's keeper lights them with (`follow.py`, `rig.py`). It is there only
  while the app lights them and they show a theme: not for the still
  colour, and not while a test picture stands. On a PC with none of the
  engine's own lights the engine's frames come four a second; there the
  mapped machines' colours are made thirty times a second by this viewer's
  own clock, which is the engine's (`fan_map.Server.light_between`).
* `machine-screen-pictures`: the pictures the round
  screen on a slave's cooler shows, for the page to show the same frame:
  `{"themes":[{"theme":"ember","key":"b39d4a5c","rate":12,"count":120,"every":1,"cell":128,"columns":11,"rows":11,"picture":"data:image/jpeg;base64,..."}]}`.
  One sheet a theme: a JPEG of `columns` by `rows` cells of `cell` dots,
  the first frame top left, running in rows. `count` and `rate` are the
  real loop's (how many pictures, how many a second; 1 and 1 for a theme
  that has one still). Every frame is on the sheet: `every` is 1, and a
  reader shows frame n as cell `floor(n / every)`. `cell` is 128, or less
  for a long loop, so that a sheet is at most 1,536 dots a side. `key` is
  eight letters that name these very pictures. They are this PC's own copy of
  the files that slave plays (`orchestratorgb/themes/<theme>/cooler_pictures/`, which travel by
  git); nothing comes from the slave. Only the themes in play are in it
  (the one that stands and any it still fades from); sent once a connection and
  again as another theme comes in, ahead of the moment the screen cuts to it, or
  the pictures change; `{"themes":[]}` while no slave with such a
  screen follows the beat and for the few seconds the sheets take to make.
  It is large (0.4 to 0.6 MB a theme): a reader decodes a sheet only when
  it is to show.
* `machine-screen`: which of those pictures each
  slave's screen shows, for the moment of every relayed frame of this PC's
  own lights, sent only when it changed:
  `{"machines":[{"machine":"1","theme":"ember","key":"b39d4a5c","frame":37,"level":0.8}]}`.
  `frame` is a number of the real loop, picked by the function the slave
  itself picks it by (`rig.screen_frame`); `level` is the brightness that
  screen is set to, 0 to 1. A reader shows a frame only from the sheet
  whose `key` it names, and shows nothing otherwise. A machine is in it
  only while it follows the beat, its map has a screen cap, and the theme
  has a picture for the screen: with no entry that screen shows its own
  picture, or nobody knows what it shows, and a reader draws it dark. It
  needs the engine's frame stream, as `machine-lighting` does.
* `heartbeat`: `{"colors_age_ms":N}` about once per second. `N` is the age
  of the latest color sampling attempt; null means none yet. An unavailable
  engine also publishes an all-unavailable color frame. Treat a five-second
  gap in stream messages or color sampling as unavailable.

SSE `id` is the sender's monotonic timestamp in milliseconds. It permits
relative delivery-lag detection without synchronizing wall clocks; it is not
a replay cursor. The bundled client ages telemetry by increasing delivery lag
and reconnects if the stream falls at least five seconds behind. Absolute
one-way latency is not measured. Every reconnect replays the latest snapshot
of each topic; historical frames are intentionally not retained.

## What the page draws (`desk`)

The answer to `GET /api/topology` says what of the project's
drawings stands on this PC's page, for a reader that builds what a PC has and
nothing else ([ANYONES_PC.md](ANYONES_PC.md)):

    {"fans": [ ...the twelve, as ever... ],
     "desk": {"parts": ["twelve-fans", "galleon-100-sd", "galleon-100-sd-deck", "nightsword-rgb"],
              "draws": ["frame-5000d", "keyboard", "mouse", "board", "card-top", "monitor", "second-pc"]}}

`parts` are the names of this PC's parts, as its config's `parts` has them
(`orchestratorgb/devices/parts.py`, in the shelf's order). `draws` are the names of the
drawings that stand, in the order below, worked out by `orchestratorgb/page/drawings.py`
(`stands`):

| name | the drawing | it stands where |
| --- | --- | --- |
| `frame-5000d` | the Corsair FRAME 5000D with the twelve fans, its front light line and its power button | the PC has the part `twelve-fans` |
| `own-pc` | this PC in the case its own map names, with each device of that map where the map puts it, however it is plugged in (`machines`, `own`); it has the FRAME 5000D's place on the page | the part `icue-link-hub` or `it8297-fans` |
| `keyboard` | the GALLEON 100 SD with its Stream Deck | the part `galleon-100-sd` or `galleon-100-sd-deck` |
| `mouse` | the NIGHTSWORD RGB | the part `nightsword-rgb` |
| `mousepad` | the MM700 RGB | the part `mm700-rgb` |
| `headset-stand` | the ST100 RGB | the part `st100-rgb` |
| `light-towers` | both Corsair iCUE LT100 towers | the part `lt100-starter-kit` |
| `board` | the X570 AORUS XTREME | the build's `drawn` names it, and `frame-5000d` stands |
| `memory`, `processor`, `card-top`, `card-middle`, `card-bottom` | the sticks the PC's memory table lists, the Ryzen 9 5900XT, the three graphics cards by the board's slot (which card stands in a slot is the build's, below) | `drawn` names it, and `board` stands |
| `power-supply` | the HX1500i SHIFT | `drawn` names it, and `frame-5000d` stands |
| `monitor`, `antenna` | the LG 39GX950B, the ZWA-2 | `drawn` names it |
| `palm-rest` | the keyboard's palm rest | `drawn` names it, and `keyboard` stands |
| `second-pc` | a slave PC beside this one, with what its own map lists (`machines`) | this PC holds a copy of a slave's map (written down when the slave last told it), that PC on or off |

The build's `drawn` ("This PC's build" below) is a list of the names from `board`
to `antenna` (`python3 -m orchestratorgb.pc.found` prints the line for what it can see
on a PC). A name whose drawing has nothing to stand in makes no build wrong: it is
left off the page until what it stands in stands. A PC whose config and build name
nothing answers `{"parts": [], "draws": []}`.

- It is added to the answer and changes nothing of it: `fans` is the twelve
  whatever the PC has, and a reader that does not know `desk` ignores it.
  Names are only ever added to the list; a reader leaves out a name it does
  not know.
- The viewer answers from this PC's own folder: its `config.json`, read at
  every asking, the `drawn` of its `build.json`, read when the viewer starts,
  and its copies of its slaves' maps. Nothing is asked of the app, so the
  answer is the same while the app is down. A change to the config's `parts`
  shows at a page's next load, a change to the build's `drawn` once
  `rgb-viewer` is restarted.
- A viewer told of no PC (a test's, a tool's: `Server(...)` with no `has`)
  answers the whole of both shelves, which is no PC's: `frame-5000d` and
  `own-pc` are never one PC's (a config never has `icue-link-hub` or
  `it8297-fans` with `twelve-fans`), and a reader told both stands the FRAME
  5000D. `python3 -m orchestratorgb.page.fan_map` is always told this PC's
  config and build.
- When the viewer cannot say it, the answer has `fans` and no `desk`: this
  PC's `config.json` is there and cannot be read as a config at all (cut
  short while it is being saved, not JSON), or its folder cannot be read. No
  file at all is a PC that names nothing, and a file with one wrong part is
  a config whose other parts stand. A reader must not take an answer with no
  `desk` for a PC that has everything, nor for one that has nothing: it
  draws nothing and asks again.
- A light of a part whose drawing does not stand is in `lighting-layout` and
  in every frame all the same, and a reader lists it ("New hardware must
  never break the view" in [VIEWER.md](VIEWER.md)).

A page that embeds the viewer needs nothing new for it: `topology` is one of
the three reads its parent passes through, whole.

The case viewer (`case-desk.js`, `case-view.js`) reads it once, before it
builds anything, and builds exactly the drawings named:

- Its tabs are those that have something to show, each showing only what
  stands. It opens on this PC's case where it stands, else a slave's,
  else Desk. A tab with nothing to show is taken out of the page.
- The camera HUD labels each PC's first tab with its case name. The view
  IDs `pc` and `second` stay the same. The FRAME 5000D reads `5000 FRAME`.
  For either mapped PC the tab follows the drawing as `machines` changes
  it, reading `7000D` for the 7000D AIRFLOW and `Case` for the plain box
  or while waiting for a drawing. The other tabs keep their view names.
- Where nothing stands it has no tab: the floor, the status pill with the
  list of whatever is lit, and in the middle of the page a line that says
  there is nothing to draw here and that `python3 -m orchestratorgb.pc.found`
  says what this PC can name (the element `nothing-drawn`).
- A light is painted on its drawing where that stands and listed otherwise.
  The case strip's line is the FRAME 5000D's, and the lit memory stands in
  the drawn board's slots. Without the twelve fans the status pill counts
  the lights (`3/4 lights live`, or `No lights`), and the Fans part of the
  list, the saved fan map and the three round buttons are not there.
- Where `own-pc` stands, the first group's tabs look through this PC's
  glass, at its front and at its back. Nothing of it is built
  until the stream's `machines` event has told its map. Each lit device of
  its own map is one more light for the status pill, live while the app
  lights them, and has a row in the list by its name in the map, placed
  or not. While the place is empty or what stands is unlit, a line of plain
  words says why, from what the app says of them: in the middle of the
  page while nothing stands there and the page looks there (the element
  `nothing-drawn`), else at the bottom (`caption`). It says so when the app
  does not answer, has not yet said what is plugged in, lights none of them
  right now, has a map that names no case, has devices with no place yet or
  with no drawing, shows a test picture, or shows its still colour
  (`case-second-pc.js`, `ownPcStatus`). What it says never calls the plain
  box that PC's case and names no maker the map does not.
- A cable is drawn where its far end is: in a socket of something that
  stands, or, with no socket known, under the case. With no case and no
  socket it is not drawn.
- While the viewer does not answer, or answers without `desk`, or the saved
  fans of a PC that has the twelve fans cannot be read, it builds nothing:
  its loader says what it waits for and it asks again every three seconds.
  It never draws a desk it was not told of, and it never stops asking. Its
  tabs and round buttons are not there to press until it has built.
  The page of a PC whose `build.json` names no drawings (`drawn`) has only
  what its parts bring, and no board, memory, card, processor, supply,
  monitor, palm rest, antenna or lighting towers.

## This PC's build (`/assets/case-build.js`)

`GET /assets/case-build.js` is one more of the page's modules, and the only
one the viewer writes itself, from this PC's build as `orchestratorgb/pc/build.py` read
and checked it. `desk` above says which drawings a PC has (from its parts and
the build's `drawn`); the build says how that PC is put together of them:
where the things on its desk stand, which graphics card is in which slot, what
stands in the other PC on the desk, and the words that are this PC's own. The
page's files import it (`import { BUILD } from './case-build.js'`) and take
those from it.

    // A PC's build (orchestratorgb/pc/build.py) as the 3D page reads it. The viewer writes this from the checked data of the PC it runs on; the file of this name in the repository is the sample build, written the same way, and is never served.
    export const BUILD = {"fans":{"1":[-261.0,392.0,45.0]},"places":{"mouse":[-611.0,20.0,312.0]},"names":{"page":"FRAME 5000D \u00b7 Live fans","this-pc":"This PC","other-pc":"The other PC"},"about":{"antenna":"A Z-Wave radio on a USB cable. A home automation system reaches the home's Z-Wave devices through it."},"poses":{"pad":[-825.0,805.0,85.0]},"distances":{"keyboard":94.0},"cards":{"card-top":"turbo"},"second-pc":{"cooler":"titan-360"},"drawn":["board","monitor"]};

The module is a line of comment and one `export const BUILD` of plain data,
in plain ASCII (the example is cut short: every part has more names).
`orchestratorgb/pc/build.py` says what each part and each name is, and what a PC's own
`build.json` may say for it.

- What the page draws by:
  - `poses`: where the headset stand, the antenna, the mouse pad, the mouse
    and the two LT100 feet stand, each `[x, z, turn]`: its middle on the desk in case
    millimetres (x toward the case front, z toward the glass, from the
    centre of the case floor) and its turn about the upright in degrees.
  - `tower-posts` tells which way each LT100 strip faces in its base.
    `front` faces the sails and `rear` the sockets. With zero turn the sails
    face +Z. Here, in `poses` and in `names` the two towers are `tower-1`
    and `tower-2` in wire order. The controller appears in the USB reading.
    The stream carries the 54 colours of `light-towers` (a band and 26
    lights up each post) where the PC's config names the part
    `lt100-starter-kit`, which brings the drawing; `tools/twin.py` can
    paint them there.
  - `distances`: lengths in millimetres the page works other places out
    from: how far in from the pad's front edge the keyboard lies, how far
    in front of the monitor's glass the eyes are, how far out from the pad's
    corner the other PC stands. The keyboard, the monitor and the other PC
    are placed from the pad's pose and these, never typed in.
  - `cards`: for each of the three card drawings (`card-top`,
    `card-middle`, `card-bottom`) the page's name of the card that stands
    in that slot. Which of the three a PC has is `desk`'s to say.
  - `second-pc`: what stands in the other PC where it is drawn in the 7000D
    (its power supply, its cable cover, its board, memory, cooler and
    graphics card, each by the page's name for it or `none`), and how its
    cooler's tubes leave the head and the radiator.
  - `names.page`: the page's title where the case of the twelve fans stands.
    `names.this-pc` and `names.other-pc`: the names of the page's group of
    tabs that look at this PC and of its group that look at the other PC, as
    a screen reader says them. `about`: the line the antenna's card and the
    other PC's card say.
- `fans` and `places` are the lights' side's: the middle of each fan of the
  twelve-fan stage by its channel, and where the things on the desk are, as
  `[x, y, z]` in case millimetres, which the themes time by. `names` also
  holds what this PC's power supply and case strip are called, which reach
  the page in the lists of the lights and the fans. The page's files read
  none of those three from this module.
- `drawn` is the viewer's: the drawings this PC's page stands besides what
  its parts bring ("What the page draws" above). The viewer makes `desk` of
  it, and the page's files go by `desk`.
- Parts and names are only ever added; a reader leaves out one it does not
  know.
- It holds the checked data and nothing else: no text out of the PC's
  `build.json`, no path, and nothing else of the PC's own folder. Every
  number was checked for its kind and its range, and every name is one the
  project has (a card the page has a model of, a thing the page can stand in
  the other PC, a drawing). A label in `names` and a line in `about` are text a person
  or their agent wrote: a reader shows them as text (`textContent`, the
  page's title), never as markup, and never makes an address or a file's
  name of them.
- Where the PC has no `build.json`, or one that is wrong anywhere, the
  module is the sample build (`orchestratorgb/pc/sample-build.json`), whole, never a
  mix of the two. `python3 -m orchestratorgb.pc.build` says which it is, and why.
- The viewer reads the build once, when it starts. A change to `build.json`
  shows on the page after `rgb-viewer` is restarted, and in the lights after
  `rgb-app` is.
- It is answered as the page's files are ("Cache and detail" below), and a
  parent that passes the page through passes it as it passes any
  `assets/<lowercase-name>.js`, with no change on its side. A parent may hand
  the page's modules to whoever can reach it, since they are display code:
  so nothing goes into a build that could not stand in the page's own files.
- `orchestratorgb/page/case-build.js` in the repository is that module for the sample
  build, byte for byte as the viewer would write it. It is there for the
  tests that load the page's files from the folder and for whoever reads the
  code. The viewer never answers with that file: what a page is sent is
  always written from the build of the PC the viewer runs on. The module has
  its `modulepreload` line in `case-view.html`, as every module has.

## Pressing the drawn deck

The one contract every hop checks: the page, the parent that embeds it and
that parent's server, this viewer and the lighting app. A change to this
contract changes every hop. The drawn
deck is the real deck's mirror: one state in the lighting app, shown on the
deck and on the page, and a press on either does the same thing. Opening the
Time Warp page from an embedding page flips the real deck's keys to that page
too; that is wanted.

**What travels.** One small JSON object, the same at every hop (page, its
parent, the parent's server, this viewer on 127.0.0.1:27602, the lighting app
on 127.0.0.1:27600). Exactly one of:

    {"key": "<what the key showed>"}
    {"dial": "left" | "right", "turn": <whole number from -10 to 10, not 0>}
    {"dial": "left" | "right", "press": true}

The body's rules, the same at every check: UTF-8 JSON, one object, at most 256
bytes, no name twice, exactly the names shown and no others; `turn` a whole
number (not true or false, not 2.0); `press` exactly `true`. Both dials: the
left is the main brightness, or the blades' direction while Time Warp is on;
the right is the fans' speed, with the real knob's steps (2 % a click), its
lowest and highest speed (10 to 100 %) and its press back to 50 %. While a
slave's fans are on the dial ([API.md](API.md), "The
fans' dial") it is that knob too: two presses within 0.4 s step it to the next
of its three ways (`pc1`, `pc2` and `sync`), a single press sets 50 once 0.4 s
have passed, and the value the stream names for the right dial is the number
of the way it shows (`pc2`'s and `sync`'s lowest is 20 %). A turn is
clicks of the real dial, so one request moves either 20 % at most.

`key` names what the key showed when it was tapped, never a key number. A
number would do the wrong thing whenever the page's picture is a moment behind
the deck (the page shows the main page, the deck has already flipped to the
Time Warp page: "key 6" would freeze the fans yellow where the theme key was
tapped). The page takes each name from the `deck` event's `names`, which
the lighting app assigns with its pictures. The names:

| name | does | as on the real deck |
| --- | --- | --- |
| `themes:open` | open the theme page (on the real deck too), from the main page alone | the theme key: the third row's left key, which shows the lights' theme |
| `themes:back` | leave the theme page | its Back key |
| `themes:prev`, `themes:next` | turn the theme page to the nine themes before, or the next nine; named only where there is such a sheet | its two arrows |
| `theme:ember`, `theme:beads`, `theme:firefly`: `theme:` and a theme's name, for each theme of `orchestratorgb/devices/deck/theme_menu.py` THEMES | choose that theme | its key on the theme page |
| `warp:open` | open the Time Warp page (on the real deck too) | the Time Warp key |
| `warp:back` | leave the Time Warp page | its Back key |
| `warp:off` | Time Warp off | its Off key |
| `warp:theme` | Time Warp on the theme's picture (again: a new picture) | its Theme key |
| `warp:red`, `warp:orange`, `warp:yellow`, `warp:green`, `warp:cyan`, `warp:blue`, `warp:purple`, `warp:pink`, `warp:white` | Time Warp in that colour | its nine colour keys (`orchestratorgb/devices/deck/warp_menu.py` COLORS) |

A `theme:` name and a `warp:` choice work whether or not their page is open;
`themes:back` and the two arrows only while the theme page is. A name is two to
twelve small letters after its kind (`theme`, `themes` or `warp`) and a colon,
and a theme's name is held to that. A remote turn or press
of either dial goes through the same code as the real knob's, by the app's own
rules, and its ring rides as for a real turn.

**Never.** The three app keys (a PC's own launchers: they open windows on
that PC's desktop): they are drawn,
and a tap on them does nothing. Key numbers, raw event tuples, scene names
beyond the three, bytes of any kind, anything for the keyboard itself (its
lighting interface also takes remaps and firmware). The monitor key and the
wallpaper (screen saver) key: they are drawn as they are on the desk (lit or
asleep); a tap on them does nothing but open the keyboard's card. The number
pad's key and every key of its page: on the real deck those type digits into
the PC's desktop, and nothing that arrives over a network may ever type. They
have no name, at any hop, and none may be given one; the page is drawn, and
what is pressed on it never travels (docs/HARDWARE.md, "The number pad and
typing").

**Who checks.** The lighting app's endpoint is the one place nothing gets round:
it accepts exactly the shapes above and refuses everything else (422). This
viewer and the parent's server check the same rules again and build
the forwarded request themselves; they never pass a caller's bytes on. The page
is only the finger.

**Hops.**
- The page, standalone on the PC: `POST api/press` to its own viewer (same origin).
- The page embedded in another page (a sandboxed frame): a message to its parent,
  `{type: 'rgb-viewer-press', press: <the object above>}` (a plain object with
  exactly the contract's names), with a MessagePort for the answer,
  `{ok: true}` or `{ok: false, error: '<code>'}` (the codes under "Answers"),
  like the `rgb-viewer-url` request; the parent calls its own server as its
  signed-in user.
- The parent's server: an authenticated `POST` that checks the
  rules and forwards a JSON `POST` it builds itself to this viewer's `/api/press`.
- This viewer: `POST /api/press`, local requests only (a loopback `Host` and no
  foreign `Origin`; a request with no `Origin`, as a server sends, is local;
  with `--access-token-file`, its bearer), forwarded to the
  lighting app's `POST /v1/deck/press` (docs/API.md).

**Answers.** `{"ok": true}` means the press was accepted, not that the lights
have changed; the pictures and lights follow on the stream. A failure is
`{"ok": false, "error": "<code>"}`, and the page turns the code into its own
plain words, so they are the same standalone and embedded:

| HTTP | code | means |
| --- | --- | --- |
| 200 | (ok) | accepted |
| 422 | `refused` | a shape or a name that is not allowed |
| 429 | `busy` | too many presses a second (the lighting app takes 10 a second) |
| 403 | `forbidden` | this user of the embedding page may not press (the embedding side only) |
| 503 | `unavailable` | no deck, the app runs without hardware, or a hop could not reach the next |
| (none) | `timeout` | no answer in time: the page says pressing is not available here |

A hop that gets anything else from the next one, or whose own wait runs out,
answers 503 `unavailable`; `timeout` is only ever the page's own word for
hearing nothing at all.

**Waits, and never twice.** Each hop waits less than the one before it: the
page 10 s, its parent 8 s, the parent's server 5 s, this viewer 3 s; the
lighting app answers at once. A press that got no answer may still have
happened, so no hop ever sends one again (a dial turn would count twice), and
neither does the page. The parent also calls its request off at its
8 s, so a press still waiting to start is never sent late. One thing below
every hop's code can still deliver a press twice: a browser may send a request
again by itself when the kept-open connection it reused was dead before any
answer came. Nobody has seen it; the cure would be a press id in this contract.

**Small print.** Every hop sends the press as JSON with a
`Content-Type: application/json` header and a declared length. A hop may refuse
a request with no declared length or one over 256 bytes without reading it; no
hop refuses for the content type alone. In an embedding page the parent gets the
page's object, not its bytes: it checks the shape (a key's name by its form,
`theme:<word>`, `themes:<word>` or `warp:<word>`) and builds the press anew; which names exist,
and the byte rules (size, UTF-8, no name twice, 2.0 is not a whole number), are
checked by the parent's server, this viewer and the lighting app. This viewer's
`POST /api/press` accepts a request with no `Origin` header (a server sends
none) as long as it is local. A parent cached in a browser that does
not know the message ignores it, maybe for weeks: no answer means "not
available here", nothing else (the page says "Pressing from here needs the Home
Assistant side to be updated"). Nothing about a press is kept or shown anywhere: no press, press time
or "who pressed" in `/v1/deck`, `/v1/state` or the stream; the pictures change
because the state did. The lighting app's journal marks a remote press's line
"(remote)", as `deck: time warp -> red (remote)`. `GET /api/viewer` names the
route (`press`) and says `hardware_access: read-only-and-deck-presses`.

## The mapper

On a master: a page of its own, `GET /map`
(`machine-map.html`, `machine-map.js`), on which the owner maps a slave PC's
lights ([MULTI_MACHINE.md](MULTI_MACHINE.md), "The map over the line", has
the design and its rules). It is not part of `/case` and not embedded in
another page. It maps the PC it runs on as well, where that PC has devices on
its own map, however each is plugged in (its config names `icue-link-hub` or
`it8297-fans`): the same page, clicks, pictures and rules, for the machine
`"own"`. With a slave as well, two buttons on the page say which PC is mapped.
A PC whose config names neither has no `"own"` on the page: there `"own"` is
no machine, and an order for it is `refused` (422) by this viewer and sent
nowhere.

- `GET /api/machines` (a local request, like every read): the app's
  `GET /v1/machines` ([API.md](API.md)), rebuilt here field by field, and for
  each slave this PC holds a map of also `drawn`: `null` for a kind of case this
  project does not know, else `places` (`{name: {at, out, up, side,
  clockwise}}`, the case's own millimetres; a turn is counted from `up`, the
  "split" picture's lit half is on `side`, and `clockwise` is the facing with
  which a device there is lit as one that has no place is), `stack` (how much
  further in an inner device sits), `devices` (`{name: {rings: [[[x, y,
  z], ...], ...], faces: [1 | -1, ...], colours: [[[r, g, b], ...], ...],
  way: 1 | -1}}`: where every light of each placed device is, worked
  out by `machine.lights`; the "split" picture's colour for each of them, as
  the slave sends it for that entry (`machine.split_colour`); and which way its
  lights run for someone with `side` on their right) and `kinds` (`{kind:
  {turn, step, mark, meet}}`: for each kind of device, the turn of one screwed
  on upright, the degrees that move the picture by one light, and where the
  picture is read, `kinds.mark`). A plain fan (`fan120`, `fan140`, `fan200`)
  has as many lights as it has, so its kind is not in `kinds`: it is turned
  from 0 and read at the bottom, and its entry in `devices` has its own `step`,
  exact where its lights do not divide 360 (22.5 for sixteen): the page counts a
  press in those steps and rounds only the turn it sends (`machine.turned`), so
  a whole round comes back to where it began.
  `{"machines": []}` while the app cannot be reached. Each device of `map`
  also says `size`, as the `machines` event does: this viewer's, not the
  slave's (a plain fan's is its kind's). The page draws the 7000D round a
  `7000d` map's places and the plain box (`case-plain.js`) round any other
  case's; for a case with no `drawn` it draws the box,
  no ring, and says that nothing can be placed.
  On a PC whose config names `icue-link-hub` or `it8297-fans`, and on no other,
  the answer also has `own`: this PC's own mapped devices in a slave's shape,
  `{"machine": "own", "live", "follows", "map", "drawn"}`, from the app's
  `GET /v1/own` ([API.md](API.md), "This PC's own mapped devices"), or `null`
  while the app does not say. Its `map` is this PC's own map file as the app
  reads it at that asking, so the page shows what the file holds, a typed command's change as a
  click's, and never what the page sent. The page draws this PC's own 7000D
  as a case alone, without the power supply and the cable cover that a
  slave's is drawn with: its map names neither (as on `/case`).
- `POST /api/map`: one order, exactly one of `map_order.py`'s shapes (the
  same body as the app's `POST /v1/machines/order`), checked here again and
  forwarded as a request built here. **Its door is narrower than a press's**:
  the caller must be on this machine (a loopback address), name this viewer by
  a local name, and send this viewer's own `Origin`, as a browser does with
  every POST from this viewer's own page. A request with no `Origin` (a
  server's) or another one is `403`. Answers as a press's:
  `{"ok": true}`, or `{"ok": false, "error": "refused" | "busy" |
  "unavailable"}`. An order for this PC itself (`"machine": "own"`) has the
  same door, no wider, and goes the same one way: to the app's route, which
  does it on this PC's own map and sends nothing to any other PC.
- One order is this viewer's own and goes no further: how
  big a QX, LX or RX fan is, `{"machine": "1", "order": "size", "device": "AB12-1",
  "size": 140}`, 120, 140 or 200, the person's word from the page's three buttons (the
  fan hub tells no size; a plain fan's is its kind's, from the config's `chain`,
  and it has no buttons). Same door, same body rules. It is kept here, for drawing and for the
  deck's gauge, in `fan-sizes.json` in the state folder beside `fan-layout.json` (its user's
  alone, 0600: `{"version": 1, "sizes": {"AB12-1": 140}}`, by the device's
  name, no address or machine's number; a fan not named is a 120, so 120 takes
  its name out), read back strictly: anything not of that shape is as if
  nothing was said. The order goes no further: nothing of it is sent to the app,
  the line or a slave (the viewer only reads the app's `GET /v1/machines` to
  check that the device is a QX, LX or RX fan that slave told the master it
  has; for `"machine": "own"` the app's `GET /v1/own`, that it is one on this
  PC's own map), and the app
  refuses it as anything it cannot send. The app reads the file itself
  (`fan_speeds.py`, every 2 s), for a slave's speed on the
  deck's fan gauge. It is `refused` for any other device, `unavailable` while
  the app cannot say what that slave has, `busy` past ten a second.
- `GET /api/viewer` names them under `mapper`.

`python3 tools/map_trial.py` stands the whole path up on one PC with a
made-up slave, for trying a change to any of it; `--own alone` stands up a
made-up PC whose own hubs the app drives, and `--own master` that PC with the
made-up slave beside it.

## Lighting stream (`rgb8-lights-v1`)

Everything the engine lights travels here, exactly as rendered: the twelve
fans, the case strip (all 64 clocked positions), the mouse, the mousepad, the headset stand, the light
towers, the keyboard, the Stream Deck keys and dial rings, the LCD background and both RAM sticks.
Lights, LED counts and order come from the engine's `/v1/lighting`, so
hardware the engine gains later appears without changes here or in readers.
On a PC whose config names fewer parts (`orchestratorgb/devices/parts.py`) the layout holds
that PC's lights and no other, down to none; until the engine has answered,
the viewer goes by the same config, read when the viewer starts. (A viewer
left running while a config goes down to no lit part keeps the layout it had
where it samples the engine, until it is restarted: an engine with no light
reports `{}`, which the viewer has always read as no report.)

`lighting-layout` (also `layout` in `GET /api/lighting`):

```json
{"format":"rgb8-lights-v1","revision":"f8c0b403","led_total":585,"devices":[
  {"id":"fan-1","kind":"fan","name":"Rear Exhaust","led_count":34,"first_led":0,
   "channel":1,"model":"QX","zones":[{"name":"front outer ring","start":0,"count":12},…]},
  {"id":"keyboard","kind":"keyboard","led_count":146,"keys":[null,null,null,null,"A",…],
   "bar":[139,140,141,142,143,144,145],…},
  {"id":"case-strip","kind":"strip","led_count":64,"zones":[{"name":"strip","start":0,"count":13},
   {"name":"downstream","start":13,"count":51,"mapped":false,"note":"…"}],…},
  …]}
```

Every device has `id`, `kind`, `name`, `led_count` and `first_led` (its first
LED's index across the frame). Kinds today: `fan`, `strip`, `mouse`,
`mousepad`, `headset-stand`, `light-towers` (with `zones`: each tower's foot band, then its strip from the
bottom up), `keyboard`, `keypad`, `dial-rings`, `lcd`, `ram`; a light this service does not
know yet is `unknown` with no further map. Optional maps say where each LED
sits and are present only when they cover the device's count exactly:
`zones` (named runs of `start`/`count`, in protocol order), `keys` (key name per
keyboard slot, null where no key sits), `bar` (the keyboard's top light bar:
the slots of its blocks, left to right as the owner sits, slots no key sits
in; sent only with the 146 slots of the keyboard's firmware 2, so a reader
draws the bar only when it is there), `grid` (columns, rows, order),
`led_names`, and fields such as `channel`, `model`, `position`, `width`,
`height`, `note`. A `ram` light also carries `slot` (the board's DIMM slot,
such as `DDR4_A2`), `model` and `part` when the firmware's memory table names
the stick; without them it has no place, only its LEDs. Fan rings follow the hub's protocol order: QX front outer,
back outer, front inner, back inner; LX outer, inner.

The case viewer draws the keyboard from these maps alone: each of its keys
from the slot `keys` names for it, by the name and never by the slot's place
(a light whose `keys` name none of the keys it draws reads as not lit), the
top bar's blocks from the slots in `bar`, the Stream Deck's twelve keys by
`grid` (only 3 columns, 4 rows, row-major) and its dial rings four LEDs a dial
in the order of `led_names` (top, left, bottom, right of each dial, as seen
from the chair). The deck's `lcd` light carries no colours and is not drawn
from the stream. Nothing else reaches the drawn keyboard: no key presses and
no lock lights, which the stream does not carry and the page never reads.

`lighting` frame, base64-decoded:

1. One version byte, `1`.
2. The layout's 4-byte revision (its 8 hex characters as bytes).
3. One availability bit per device in layout order: bit `i % 8` of byte `i // 8`.
4. Each device's LEDs in layout order, three bytes (R, G, B) each.

Its size is always `5 + ceil(devices / 8) + 3 × led_total` of the layout with
the same revision. An unavailable light has its bit cleared and zero bytes; a
set bit with black is a real black. Values are the engine's unsigned 8-bit
colors with no palette, quantization or smoothing. The LCD reports no
per-pixel colors, so its slot stays dark; `lighting-state` carries its mode.

`lighting-state`:

```json
{"revision":"f8c0b403","devices":{"keyboard":{"mode":"onboard","status":"unavailable",
 "reason":"onboard lighting selected; the app leaves it alone"},…}}
```

`mode` is the light's setting (`scene`, `solid`, `pixels`, `off`, `onboard`);
`onboard` means the device shows its own stored lighting, which the engine does
not observe. `reason` is `Engine unavailable` while the engine cannot be read.

### Compatibility contract

This service guarantees:

* An event's format never changes. A breaking change would ship as a new
  format string under a new event name, beside the old one.
* New hardware only adds layout entries. Existing ids keep their meaning;
  optional fields may be added to devices and layouts.
* Every frame carries the revision of the layout it was packed with, and that
  layout is sent first on every connection.

Readers must, to stay working through any hardware change:

* Decode a `lighting` frame only with the layout of the same revision; skip
  a frame whose revision differs until its layout arrives.
* Size and slice frames from the layout. Never assume a number of devices or
  LEDs, a device order or a total size.
* Ignore unknown events, kinds and fields, and draw what they know.

## Legacy color frame (`rgb8-base64-v1`)

The `colors` event predates the lighting stream and stays exactly as below for
readers built against it. It never gains devices; read `lighting` instead.
Base64 decoding produces exactly **1,028 bytes**:

1. Two-byte little-endian availability mask.
2. 328 RGB triplets for fans in channel order
   `1,2,3,4,5,6,13,14,15,16,17,18`, preserving each fan's protocol LED order.
3. Thirteen RGB triplets for the physical front strip.
4. One RGB triplet for the positions after the strip (the old "tail readout"; they are
   not the power button, see [HARDWARE.md](HARDWARE.md)).

Mask bits 0–11 correspond to those fans, bit 12 to the strip, bit 13 to the tail.
Unavailable groups have their bit cleared and zero-filled bytes. A black LED
with a set availability bit is a valid observed black value. QX fans have 34
LEDs; LX fans have 18. The tail's bit is set only when the positions after the
strip agree on one RGB value.

Each channel value is its original unsigned 8-bit RGB value, with no palette,
quantization, interpolation or geometry reduction. Base64 payloads are 1,372
bytes for the legacy frame and 2,364 for the lighting frame of a PC with every
lit part (23 lights, 588 LEDs; it
grows with every light). With SSE framing a pushed frame and its clock are about
2.5 KB: about 79 KB/s at 32 frames a second, plus 11 KB/s for the legacy frame
at 7.5 Hz and roughly 1.3 KB/s of telemetry. Model
detail and local render rate are independent of network update rate.

## HA-side transport and authentication

Local access stays on loopback by default. For a LAN listener, whoever deploys
an embedding page can configure `python3 -m orchestratorgb.page.fan_map` with:

* `--host <PC LAN IP>` and optionally `--port <port>`.
* `--access-token-file <file>` containing a viewer bearer token of at least
  32 characters. Required on any non-loopback bind; every request then needs
  `Authorization: Bearer <token>`.
* `--frame-origin https://<HA origin>` when embedding across origins. Repeat
  for additional exact origins; frame embedding defaults to same-origin only.

Keep the viewer bearer token in the embedding side's backend/proxy. A direct
iframe or native EventSource cannot attach a custom bearer header; that proxy
authenticates its user and adds the header upstream. Do not put tokens in URLs
or frontend configuration. Serve the browser-facing proxy over HTTPS when the
embedding page uses HTTPS. This service supplies local HTTP; it does not
terminate TLS.

The case page, assets and API URLs support a shared proxy path prefix. Preserve
the suffixes `/case`, `/assets/...`, `/api/...` behind that prefix. The proxy
must forward streaming responses without buffering. `/case/` redirects to the
canonical `/case` so relative module URLs resolve correctly. The separate
layout editor at `/` remains intended for direct local use.

`--token-file` is distinct: it authenticates this viewer to the upstream hardware
API selected by `--api-url`, which must remain loopback. It never becomes a
browser or embedding-side access credential. Starting this feature does not change the
running service's network binding or tokens automatically.

## Cache and detail

HTML and JavaScript use gzip when supported, a representation-specific ETag,
and `Cache-Control: private, no-cache`: browsers keep files and revalidate them,
receiving 304 while unchanged. Edits invalidate the file cache automatically.
The one module the viewer writes itself (`/assets/case-build.js`) is answered
the same way, its ETag made of what it says.
Live endpoints are never browser-cached. The detailed model is constructed
once per page load and retained through stream disconnect/reconnect cycles.
All grille geometry, LED indices, shading quality and touch interaction remain
intact. Panels and glass stay fitted; the GPU support bracket is absent.

## Parent-authenticated embed

`/case?embed=1&transport=parent` obtains observation URLs from its parent instead
of accessing its own API directly. It sends a `rgb-viewer-url` message with
endpoint `topology`, `layout` or `stream` and one MessagePort. The parent replies
on that port with `{url: <authorized URL on the page's own origin>}` or
`{error: true}`. The parent must check the message's source iframe and allow
only those three reads. Signed URLs are retained only in memory. A tap on the
drawn deck sends one more message, `rgb-viewer-press` ("Pressing the drawn deck"
above); a parent that does not know it never answers, and the page says that
pressing is not available there. A stream
reconnect requests a fresh URL; closing while authorization is pending cannot
reopen a hidden viewer. Standalone viewing keeps its existing local API.

The page also runs in a sandboxed frame without `allow-same-origin`, where its
document has an opaque ("null") origin. It then takes the parent's origin from
its own URL (the parent served it) for its message and for resolving and
checking the signed URLs. Messages from such a frame arrive at the parent with
origin `"null"`, so the parent identifies its frame by `event.source`. The
frame's module scripts, fetches and stream are cross-origin to the parent's
origin, so the parent serves them with `Access-Control-Allow-Origin`.

A parent that shows this page, proxied from this service, in exactly such a
sandbox keeps code served from here from ever running with the parent's
origin or session. The parent's deployment, service and dashboard are its
own, not this project's. The viewer's stage has a plain dark background,
and the PC's own panels, feet and internal mounting geometry remain part of the
model.

Check the parent bridge with `node tests/test_case_parent.mjs`.
