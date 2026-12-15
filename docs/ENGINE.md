# Engine internals

Run the app with `python3 -m orchestratorgb`. Only `app.py` starts hardware workers,
and only for the parts this PC's config names (`parts.py`).
Use the API when changing a scene or taking over a light.

Each module is named from `orchestratorgb/`, with its folder; its main folders each have a
short note of their own on what they hold.

| Module | Responsibility |
| --- | --- |
| `engine/app.py` | Process ownership, workers, shutdown and CLI |
| `engine/api.py`, `engine/schema.py` | JSON HTTP routes, validation errors and OpenAPI |
| `engine/state.py` | Validated, atomically persisted desired state shared by API and dials |
| `pc/config.py` | This PC's own settings, `config.json` in the state folder: what the app may open, light and run. The module's own top says what the file may hold. Checked part by part, the usual value where one is wrong; `python3 -m orchestratorgb.pc.config check` |
| `pc/build.py` | This PC's build: how one PC is put together, as data in its own folder (`build.json` beside the config): what its 3D page draws besides its parts (`drawn`), where each thing stands and what it is called. The module's own top says what the file may hold. Data only, every value checked for kind and range; a file that is wrong anywhere is not used and the sample build (`sample-build.json`, which comes with the project) stands whole, as it does where a PC has no file; `python3 -m orchestratorgb.pc.build check`, and `python3 -m orchestratorgb.pc.build sample` prints the sample |
| `devices/parts.py` | The project's shelf of parts: everything it can drive, by name, the lights each brings and what the app does only where a PC has it. A PC's config names the ones it has; the rest is started, opened and listed nowhere (`state.State.parts`, `.lights`) |
| `page/drawings.py` | The project's shelf of drawings: every thing the 3D page can stand on a PC's desk, by name, what each is by its maker's name and what it stands in. A part brings its own drawing; a thing the app lights nothing of (the board itself, a graphics card, the monitor) is drawn where the PC's build names it in `drawn`. `stands()` is what the viewer tells the page |
| `pc/found.py` | `python3 -m orchestratorgb.pc.found`: which of those parts can be seen on this PC without sending any device a byte (USB ids, the board's light chip and name, the cards' helper's door; for `twelve-fans` and `icue-link-psu`, what the app itself wrote down when it last took the hub, `found.json` in this PC's folder, against `linkmap.py`: no hub and no other program is asked), and which of the things the page only draws (the board by its name, the memory by the PC's memory table, the processor by its name, a graphics card by its ids, the power supply by the name its hub gave it in that same record, the antenna and the LT100 controller by their USB ids); the `parts` line for its config and the `drawn` line for its build. The RAM, a strip on the board's chip, fans chained on its second plug (`it8297-fans`, which the config's `chain` says), the monitor and the palm rest are never found: the person says whether they are there. Nor is `icue-link-hub`: where an iCUE LINK hub is plugged in that no other program holds it is offered, with what a yes means (the app then sets that hub's fans and pump itself). After the parts it names each device plugged in that `known.py` has as not yet added |
| `devices/known.py` | `python3 -m orchestratorgb.devices.known`: every device the project knows by name, with its USB ids, its kind and whether the app has it (`added`, with the part's name) or not yet (with where the way it is spoken to can be read). [docs/ADDING.md](ADDING.md) says how one is added; its row is then given the part's name |
| `modules.py` | `python3 -m orchestratorgb.modules`: every module the project comes with, read from the code's own shelves and grouped as [docs/PARTS.md](PARTS.md) groups them: the parts and their lights, the kinds of fan and the cases the map knows, the drawings and what each needs, the graphics cards and what can stand in a slave drawn in the 7000D, the themes with a look for a map and the engine's scenes. It opens no device and no network, and reads no PC's build |
| `engine/engine.py` | 95/36 FPS rendering (auto-paced), hot-plug and latest-frame output workers |
| `themes/anims.py`, `map/linkmap.py` | Existing scenes, fan layout and LED geometry |
| `themes/looks.py` | What the looks share and no device: a moment's shape over time (`flash`, `swell`, `smoothstep`), `hashf`, colour blends and the themes' palettes, the desk in case millimetres (`travel`), where the dial rings' lights sit (`RING_ANGLE`). `anims.py`, `linkmap.py` and `deck.py` give every one of these names too |
| `devices/deck/controls.py` | Stream Deck dial events (the left dial the brightness, or the blades' way while Time Warp is on), the knobs' motion for the dial rings, the theme key and its page's keys (`devices/deck/theme_page.py`, whose themes are `devices/deck/theme_menu.py`'s list), the wallpaper page's knobs (a press a step of the theme, no fan set) and the Time Warp page's keys; the drawn deck's presses (`remote`) |
| `devices/deck/gauges.py` | The LCD's animated brightness and fan gauges, in the theme's colors; while Time Warp is on the left one shows the blades' way; while a slave's fans are on the fans' dial the right one names the dial's way (PC 1, PC 2, SYNC), in a row of three for a moment after a double tap |
| `devices/deck/backdrops.py` | Each theme's animated LCD background behind the gauges; each theme's own is in its folder (`themes/<theme>/backdrop.py`) |
| `devices/deck/shortcuts.py` | Second-row deck keys that open apps: which, is this PC's own (its config's `launchers`) |
| `devices/deck/key_icons/` | The animated pictures of the shortcut keys, one module each; a theme's key and its screen saver key are in the theme's folder (`themes/<theme>/deck_key.py`, `screensaver_key.py`) |
| `screensaver/` | The full-screen screen saver the deck's middle key of the third row turns on and off ([SCREENSAVER.md](SCREENSAVER.md)); a theme's scene is in its folder (`themes/<theme>/screensaver/`) |
| `devices/monitor.py` | The deck's top-right key: puts the monitor to sleep through the desktop's power saving, and does so by itself after 30 minutes of screen saver |
| `devices/deck/deck_icons.py` | Plays the key pictures: rendered on a helper thread and kept in `~/.cache/rgb/deck-icons` until the code, fonts or libraries that draw them change (about 18 s of one core to draw, 0.1 s to read back), the chosen theme's awake, the others asleep |
| `devices/deck/deck_view.py` | Small stills of what the deck's keys and screen show, for the case viewer's drawn deck (`GET /v1/deck`, `/v1/deck/screen`): a key's once per picture, the screen's only when asked; no presses |
| `devices/deck/deck_press.py` | Presses on the case viewer's drawn deck: the contract's names and body rules (checked by the API and again by the viewer) and the queue to the deck's input thread, where `Controls.remote` does what the same press on the real deck does |
| `themes/ember/kept.py`, `themes/beads/kept.py`, `themes/firefly/kept.py` | The ember, beads and firefly scenes: each a rework standing on its class in `anims.py` |
| `themes/own.py`, `themes/own_scene.py` | A PC's own themes: whole themes kept as folders in the PC's own folder, found by their `theme.toml` and put on the deck's list when live (`own.py`, which loads nothing else of the project); each one's scene among the engine's, behind `engine.Guarded` with a plain picture to fall to (`own_scene.py`) ([ADDING.md](ADDING.md), "A theme") |
| `themes/room.py` | The room table: every light of a desk (both PCs, everything on it) as a point in one frame, and every screen a picture is drawn on (the monitor's, the deck's glass, a cooler's) as a surface in it, made by `tools/theme.py room`, kept as the PC's own and read by a theme that paints by place (`slots`, `place`, `lights`, `screens`) |
| `themes/stage.py` | Where the twelve fans' lights are, for a theme's scene: each light of `frame.buf` with its fan, its ring, its angle and its place in the case's millimetres (`fan_lights`) |
| `themes/kb_looks.py` | The keyboard geometry, shared drawing tools and kept pictures (the trials paint their own in `render_kb`) |
| `engine/stage.py` | The twelve fans' hub between the engine that paints it and the keeper that holds it: the newest frame with the Time Warp it asks, whether the hub is held and why not, what the hub answered (`engine.Hub` is this) |
| `devices/psu.py` | What the fans' hub said, checked and told once a second: the power supply's watts from its volts and amps, the fans' RPM and the hub's temperatures; the power supply's readings and their file only where the PC has `icue-link-psu` |
| `engine/telemetry.py` | Timestamped observations and kernel sensor reads |
| `devices/galleon.py`, `devices/deck/deck.py` | Keyboard and Stream Deck color transports |
| `devices/nightsword.py` | NIGHTSWORD RGB mouse: 4 LEDs written straight to its lighting interface's own USB node, for writing alone; the interface its movement and buttons come from is never opened. While the app lights it, its DPI and sniper buttons rest; left alone while a hub service stands on the PC. `python3 -m orchestratorgb.devices.nightsword` says what the PC says of the mouse and opens nothing |
| `devices/mm700.py` | MM700 mousepad: 3 LEDs written straight to its lighting interface's own USB node, for writing alone; left alone while a hub service stands on the PC. `python3 -m orchestratorgb.devices.mm700` says what the PC says of the pad and opens nothing |
| `devices/st100.py` | ST100 headset stand: 9 LEDs written straight to its own USB node |
| `devices/lt100.py` | LT100 light towers' controller: 54 lights (two towers) written straight to its one interface's own USB node, for writing alone, eleven reports a frame. `python3 -m orchestratorgb.devices.lt100` says what the PC says of the controller and opens nothing; `show` lights them and hands them back |
| `devices/case_strip.py`, `devices/it8297.py` | Case-strip register scene and paced IT8297 transport; the worker also sends for the board's lights and for the fans chained on the chip's second plug (the keeper's frames for them, `devices/plug_fans.py`, one packet in a pass the strip and the board left free), and writes only the share of the chip that is this PC's (`it8297-strip`, `x570-aorus-xtreme`, `it8297-fans`) |
| `devices/board.py` | The motherboard's own three light sections on that chip: what they show in a theme and which packets it takes |
| `devices/ram.py` | RAM bit-swap scene and single-byte ENE SMBus transport; both sticks follow the main brightness, read from what the engine says it plays. It opens a memory bus only where the PC's config says its sticks are the kind it speaks to (`ram`), and the kernel's own account of the board and the bus does not speak against it; `python3 -m orchestratorgb.devices.ram` says both and opens no bus |
| `engine/timewarp.py` | What a scene asks per fan for Corsair's Time Warp (`frame.warp`); no theme uses it, the deck's Time Warp page does ([findings](TIMEWARP.md)) |
| `devices/deck/warp_menu.py`, `devices/deck/warp_keys.py` | The deck's Time Warp page: which key does what and the nine colours; the keys' pictures |
| `devices/deck/warp_page.py` | The page's state (`Controls.warp`, in memory only) and its keys played, and the key on the main page that opens it; the left dial's seven places while Time Warp is on, and the full brightness that goes with it |
| `devices/deck/tornado.py`, `devices/deck/tornado_show.py`, `devices/cardfans.py` | Tornado Mode, the deck's one easter egg (both knobs held, a launch code of ten keys, every fan at its most until both knobs are held again): its stages (`Controls.storm`, in memory only), its show on the keys, the rings and the screen, and the app's one message to the graphics cards' fan helper outside the app (`deploy/cardfans/`: blow and rest, nothing else). Only the real deck's knobs and keys count ([DECK.md](DECK.md), "Tornado Mode") |
| `devices/deck/numpad.py`, `devices/deck/pad_keys.py` | The deck's number pad page (its top-left key): which key types what, the page's state (`Controls.pad`, in memory only), `Typer`, the app's one message a key to the typist outside the app (`deploy/numpad/`: 0 to 9 and the full stop, nothing else), and the keys played; the pictures, one family a theme (each in its folder, `themes/<theme>/pad_keys.py`). Only the real deck's presses type; nothing typed is said or kept ([HARDWARE.md](HARDWARE.md)) |
| `devices/deck/dictation.py`, `devices/deck/dictation_art.py`, `devices/deck/panel.py` | The deck's dictation page (the key right of the number pad's, where the PC's config names a dictation service): the page's state (`Controls.talk`, in memory only), `Line`, the app's one connection a dictation to that service (one word said, loudness numbers taken, closing it to stop), and `Meter`, the numbers as the page draws them; the pictures, and nothing but pictures; and the whole glass as one picture, of which only what changed is sent. Only the real deck's presses start and stop one; nothing of it is said, kept or sent anywhere but the deck's glass ([DECK.md](DECK.md), "The deck's dictation page") |
| `devices/deck/wallpaper.py`, `themes/<theme>/deck_wallpaper.py` | The deck's wallpaper page (opened by the screen saver's key as it starts one): the page's state (`Controls.wall`, in memory only), which goes with the screen saver, and `Art`, which stands behind each theme's picture with a plain page; the themes' pictures of the whole glass, and nothing but pictures. Back or the screen saver's own key ends it ([DECK.md](DECK.md), "The deck's wallpaper page") |
| `engine/fanhold.py` | The page on the fans: every fan the scene lights held still in a colour or on the theme's picture, asked into Time Warp, and let go |
| `engine/warp_match.py` | The page's colour on the RAM and the board's three sections: read from what the engine says it plays, laid over each light's own look as a tint that comes and goes with the fans |
| `engine/sync_probe.py` | Times a fan frame from the engine to the hub (`hub_latency_ms`) |
| `page/fan_map.py`, `page/viewer_stream.py` | The viewer service (`rgb-viewer`, port 27602): the layout editor, the `/case` page and its read-only stream ([Viewer API](VIEWER_API.md)) |
| `map/lighting_layout.py` | What every light is and where its LEDs sit, for the viewer's `lighting-layout` event |
| `pc/usb_ports.py`, `pc/pci_cards.py`, `pc/cpu_sensor.py` | Read-only USB socket, graphics card and processor readings for the viewer |
| `pc/sysfs.py` | The small sysfs and `/proc` reads those, the kernel sensors (`telemetry.py`) and the mouse's and mousepad's plug check (`nightsword.py`, `mm700.py`) make every second or frame: the same text as `Path.read_text`, from plain system calls |
| `engine/stretch.py` | `nearest(img, size)`, the deck pictures' nearest-neighbour stretch: the same pixels `resize(..., Image.NEAREST)` gave, without that call, which a Pillow update once broke; `tests/test_stretch.py` fails on any `resize` with `NEAREST` |
| `page/case-*.js`, `page/case-view.html` | The 3D case page itself (its rules are in [VIEWER.md](VIEWER.md)). `case-desk.js`: what of the desk stands on this PC's page, from the viewer's word (`desk`), and the tabs it then has |
| `page/fan-map.*`, `page/fan-layout.js` | The layout editor's page |

Every file in `orchestratorgb/` loads on any machine, with this PC's hardware or without it,
on Linux or not. What only
Linux has is never needed to load: a device file that uses it on every write
imports it at its top inside a guard (`deck.py`, `it8297.py`, `ram.py`), one
that uses it once imports it where it is used (`app.py`'s lock), and a flag
or library is looked for once with what the system has (`sysfs.py`,
`screensaver/gl.py`). Never put such an import inside code that runs every
frame. `tests/test_loads_anywhere.py` loads every file and every test file
with all of it taken away.

HTTP handlers persist desired settings. The frame engine reads a snapshot at a
frame boundary, and workers handle USB, SMBus and fan commands. A batch lighting
request is accepted atomically, but different devices apply it at their own rates.
The keeper of the fans' hub sends a fan's new number once it has stood for 0.15 s
(a turned dial is one speed write) and sets every speed again whenever it takes
the hub; the hub-control worker only tells the API which command the hub's speeds
stand for. A command the hub has not taken cannot be recorded as applied.

Keyboard, deck and mouse workers have one pending frame each; a slow device drops
old pending frames. The mouse gets every second fan frame, 47.5 a second, evenly
spaced and the same frame the fans show (`engine.mouse_every`; never fewer a second
than `MOUSE_HZ`). The deck's screen is drawn and sent on its own worker, so its key
colours go every frame and slip in between the screen's pages. Its dial rings have a
third worker at 30 FPS, since their writes must go 3 ms apart; the scene draws them
from the knobs' motion (`controls.Dials`: a light that rides under the finger, how
hard the knob was turned, the last press). The screen
and keys are one 720x1280 panel; each time the deck opens, everything below the
screen is painted black first, so the strips between keys hold no stale pixels. The three deck themes each draw their own mouse,
headset stand, mousepad, dial-ring and deck-key looks (`render_mouse`, `render_stand`,
`render_pad`, `render_rings`, `render_deck` for their six keys, `anims.DECK_KEYS`, of which
0, 6, 7 and 8 have pictures over the colour, through `anims.KeyPainter`); other scenes get the
palette wash. Key 0 opens the number pad page (`numpad.py`): twelve steady pictures in the theme's family, each typing key handed to
the typist once a press, Back to leave. Key 8 opens the Time Warp page (`warp_page.py`): while it is open it has all twelve keys, each
choice is one value on `Controls.warp`, and a flip from one page to the other rolls in
three pictures a deck pass. On the fans, `fanhold.Hold` paints what was chosen over the
scene's own fans after the scene and a switch and before a fan's own setting, and asks
Time Warp for them; with nothing chosen it does nothing ([TIMEWARP.md](TIMEWARP.md)).
The RAM and the board's sections stand in a picked colour too
(`warp_match.py`: their workers read `telemetry.playing`; the strip and the desk do not follow).
While something is chosen the left dial turns the held fans' blades instead of the
brightness (seven places, five clicks each, `warp_page.TURNS`; the setting goes to the
hub, never a colour, and the fans are asked a new place no sooner than
`timewarp.MIN_STATE_S` after their last change, `fanhold.Hold`), the LCD's left gauge
shows which way, and every light is at full
brightness (`Warp.brightness`, read once a frame in `engine.run`; the saved brightness
is not touched and comes back with the fans after Off).
A scene may paint the keyboard the same way (`render_kb`, the 146 slots of `frame.kb`), or it gets the palette
wash too (`default_kb`). The three themes do, sharing the geometry in `kb_looks.py`. In
ember every key is a lump of coal on its own slow clock, banked at the F row and hot toward
the hand; the bellows' breath crosses the bed from the case's side, a coal pops gold now
and then, most pops throw a spark up the board, and the top bar is the back log, catching
for a moment where a spark lands. In the Ember trial a pocket of air opens a seam
between keys and lifts a spark over the log. The same flight feeds a plume on one
of the two wall-facing towers, even if the keyboard is absent. A slower swell
climbs the strip of each tower while its foot picks up the desk glow. Under the
glass, `render_case` paints the two sticks, the strip and the board's three fade
colours for the case workers. In beads the keys wear the theme's fade, teal at the back to
pink at the hand, poured down the rows; on the desk's drip clock a bead swells on the bar,
lets go, runs down the keys and splashes along the front row in its colour, two to each
slot in the kept look. The trial sends one drop per slot. When a heavy drop
hangs from the bar, the drops around it make way.
In firefly the keyboard is the night laid flat. The bar is the
sky with the moon at the logo, the F row the tree line, the rows below grass combed by
the wind; the swarm's flashes show in the grass a little after their fans, a cloud over
the moon drags its shadow across the keys, and a shooting star that crosses the case
crosses the bar. `python3 tools/kbview.py` judges a keyboard look off the hardware:
pictures of the keyboard, a strip of every light over time, and numbers such as the
largest one-frame jump. The keyboard alone is drawn only when something reads it: the
keyboard itself, or the report every 0.25 s, the only reader while it is unplugged or on
its onboard lighting. So `render_kb` is not called every frame: a look is worked out from
the time handed in and the scene's own state, never added up from one call to the next. A scene's `render` sees the knobs too
(`frame.dials`, stepped once a frame before it draws). A theme switch rolls out from
the deck (`engine.Switch`): the outgoing scene keeps animating under the new one, the
deck keys turn first, then the rings, the keyboard the deck is built into, the mouse and
the pad, the fans from the rear to the front, and the headset stand last, about 1.9 s in
all. A key pressed while a
switch still fades leaves that switch running under the scene it leaves, so every light
goes on from what it shows. However many presses still fade, each scene that still shows
is drawn once a frame, and a light is each scene's share of it: a frame costs what the
scenes on the lights cost, not what the presses were. A theme chosen again while its scene
still fades out under a switch comes back as that scene, where it stands, and no second one
is made beside it. Such a scene is not made again and has no second first frame, so it is
told: its `chosen_again()` is called, where it has one, before the frame. A scene that
begins with something when its theme is chosen begins it again there, as a slave's look
does from the time the beat tells it (ember's fire catches again, and a catch that still
burns is not cut short); a scene that begins with nothing needs none. Once a switch is over
the scene it left is gone, and its theme chosen after that is made new. A new look that
failed, or whose file was read again since, is never the one that comes back
(`engine.scene_key`). At 36 FPS the six free keys step up to about 48/255 a
frame through a switch (two keys a frame, each catching up every third frame); at 95,
about 30. On a PC with the twelve fans the engine runs at
95 FPS, just under the hub's own limit of about 100; the keeper that holds the hub
sends the newest frame, and one the hub was not ready for is replaced by the next.
A PC with lights of the engine's and none of those fans runs 36 FPS. `--fps`
fixes a rate up to 120. Scenes move by elapsed
time, so they look the same at either rate. The LCD keeps its own 18 Hz clock and
draws each screen 50 ms ahead (`LCD_LEAD_S`), the time it takes to reach the deck, so
it shows the fans' moment. While the deck's dictation page is open the same worker
sends the whole glass instead, 30 times a second (`dictation.HZ`), and the keys'
worker sends nothing; so it does while the wallpaper page is open (`wallpaper.HZ`). `hub_latency_ms` in `/v1/state` is measured: from a fan
frame being made to the hub answering its last packet, as the keeper's thread has
that answer (`sync_probe.py`). The
case strip keeps its 8 FPS cadence and the RAM its 10 FPS cadence. The hub's readings
and kernel polling are told separately.

A look on trial can draw the case on the shared clock with `render_case(show)`.
Ember and Firefly give the strip 64 colours, the two sticks five each and the board three.
`Guarded` checks and copies the rows before the engine hands the latest whole
picture to the workers as `telemetry.case_lights`. The strip and sticks fade
over their usual patterns. The board starts its own long rise on entry and
goes back to its usual programme when the picture ends. On a PC with only
these slower outputs the frame stream keeps its four frames a second.
During the trial, three extra samples of the strip and sticks between frames
give their workers 16 pictures a second. No worker runs the look or waits
for it. The workers still
apply the owner's settings and the board and sticks still take Time Warp's tint.

The `timewarp` scene (it strobes the LEDs from the PC; it is
not Corsair's Time Warp, for which see `timewarp.py`) uses the shared RPM snapshot
instead of spawning a polling thread for each scene selection. A scene change
starts no competing USB owner.

An unexpected worker failure stops the app so systemd can restart it. Missing
hardware retries in its own worker. Shutdown waits for output/opening workers
before closing devices and restores onboard/default lighting where supported.
There are no fan profiles: each fan turns at the percent the settings give it, and
the keeper holds every fan at 70 % or more while the hub's speeds do not come.

## What holds for whoever changes it

What holds for every change holds here first: one engine owns the hardware,
a test that runs the engine fakes its hub, and no speed-up lowers quality or a
rate ([AGENTS.md](../AGENTS.md), "What holds for every change").

- Before changing a scene, a look or anything the app draws or sends,
  `python3 tools/verify/regress.py` proves what was meant to stay the same
  did (HEAD against the working tree over every surface it has, `--list`
  saying what each holds, `--expect` naming the ones the change means to
  change). `tools/regress.py OLD/orchestratorgb
  NEW/orchestratorgb` is the old command for the scenes alone.
