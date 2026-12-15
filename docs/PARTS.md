# The modules this project has

This page is the project's shelf of modules: a driver for a model of device, a
kind of fan or case the map knows, a drawing of a model of product, a theme and
its looks, a page of the deck, a scene of the screen saver, a set of pictures
for a cooler's screen. Each entry says what the module is, its file, what it is
for and how sure it is. Which modules one PC has, and where each stands there,
is that PC's own and is not on this page: its config and its build. An agent
setting up a PC uses the modules that are here and makes the ones that are not
([ADDING.md](ADDING.md)); `python3 -m orchestratorgb.modules` lists them as the code
has them. Read it to learn whether your PC is covered.

Three things first.

- **Every module below was made for a part in one of the two PCs the project
  was built on**, one a Linux PC, the other a Windows PC, but those for fans on
  the second plug of the board's light chip and the plain fan kinds, which
  neither PC has. A part that works there has been seen working on that one
  unit, by the ids given.
- **Some of one PC is still written into the code**: which fan is on which
  channel of the twelve fans' stage, and the editor of their places. And the
  sample build (`orchestratorgb/pc/sample-build.json`), which stands on a PC
  that has no build of its own, is that PC's: where its drawings stand on its
  page and the names some of its lights go by. So "covered" below means: the
  project knows how this part is spoken to, or has its drawing. It does not
  mean a setup on your PC finds it: `python3 -m orchestratorgb.pc.found` says
  what it finds there.
- **Each entry says how sure it is**, in these words:
  - *seen*: a person looked at the real part and said so;
  - *measured* or *heard*: numbers read from the real part, by the project's
    own code or by listening, with nobody looking at a light;
  - *built from a reading*: written from another project's source or from a
    maker's papers, and **seen by nobody** on a real part;
  - for a drawing, *traced*: laid over the maker's own pictures and drawings
    (its file's top comment says which, and at what scale); *from one real
    build*: laid over photographs of one real PC, where no maker's picture
    shows it; *an estimate*: what no picture shows.

  Nothing on this page promises a part that has only been read about.

Whose work the reading rests on is in [THANKS.md](../THANKS.md). The makers'
names here name their parts and nothing more: this is not their product.

A device that is not on this page may be one the project knows by name and
has not added: `python3 -m orchestratorgb.devices.known` prints that list, and
[ADDING.md](ADDING.md) says how a device on it is added.

## Device drivers

A driver is the one file that speaks to a model of device; what each device may
and may not be asked is in [HARDWARE.md](HARDWARE.md). On Linux the app
(`rgb-app`) runs them, and takes the fan hub's USB, the mouse and the mouse pad
itself. On Windows the keeper runs them (`orchestratorgb/engine/keeper.py`), a stand-in for the
app that holds the fans and follows the master's themes, with no program of a
maker's running; [WINDOWS.md](WINDOWS.md) and the pages under `docs/windows`
have the rest.

| Device | Ids | What the project does with it | The file that speaks to it | How sure |
| --- | --- | --- | --- | --- |
| Corsair iCUE LINK System Hub | USB `1b1c:0c3f` | Lights the fans and the cooler on it (the twelve fans' stage, below: 328 lights at 95 frames a second); sets the fans' and the pump's speed; reads speeds and temperatures. What can be plugged into it: "Fan kinds and cases the map knows", below | `orchestratorgb/devices/linkhub.py`, held by `orchestratorgb/engine/keeper.py`: on Linux by the app, painted by `orchestratorgb/engine/engine.py` through `orchestratorgb/engine/stage.py` (the part `twelve-fans`) or lit by the PC's own map (the part `icue-link-hub`; while another program holds one of them, or one fails, the hubs are left out together and asked for again every 5 s, and what of that map is on no hub stays lit); on Windows by the keeper run by itself. Which fan is where on the twelve fans' hub: `orchestratorgb/map/linkmap.py` | Seen on the hub built into an HX1500i SHIFT power supply, firmware 4.1.656: each fan's place was found by lighting one fan red at a time, through the hub service (`orchestratorgb/map/linkmap.py`), and the rates are measured ([HARDWARE.md](HARDWARE.md), "Ownership and timing"). Through the app's own hub file that hub was lit by the looks for a map, and it takes the engine's own frames: measured, and seen, the dial, Time Warp and Tornado Mode too. Seen on two more hubs, one built into an HX1200i SHIFT power supply, with the keeper: every light red, then green, then blue ([windows/hub.md](windows/hub.md)). 125 and 116 frames a second measured, every one acknowledged |
| Corsair HX1500i SHIFT power supply | channel 25 of its built-in hub | Read only: watts out, and volts and amps of each rail, asked of the hub once a second (the part `icue-link-psu`). No setting of it is written | `orchestratorgb/devices/psu.py` checks the answers; the keeper asks (`orchestratorgb/engine/keeper.py`, `linkhub.Reading`) | Measured by listening to the hub service's own asking, while that program held the hub ([psu-telemetry](psu-telemetry/README.md)). The app's own asking is answered by the real supply; nobody has held its watts against a number known another way |
| Corsair HX1200i SHIFT power supply | behind its built-in hub | Read: its volts and amps | `orchestratorgb/devices/linkhub.py`, with the keeper | Heard (two answers, [windows/hub.md](windows/hub.md)) |
| Corsair GALLEON 100 SD keyboard, firmware 2.3.88 | USB `1b1c:2b0c`, its command interface (1) alone | Lit: 146 lights, the keys and the bar along its top. Never what is typed: the interface the PC types through is closed to the app | `orchestratorgb/devices/galleon.py` | Seen: photos of test frames. Firmware 1 spoke another form, which the file does not speak |
| The Stream Deck built into that keyboard | USB `1b1c:2b18` | Pictures on its twelve keys and its screen; its two dials' rings lit; its keys and dials read. Its pages: "The deck's pages", below | `orchestratorgb/devices/deck/deck.py`, `orchestratorgb/devices/deck/controls.py` | Seen: the rings' order, by eye on both rings; a knob's full turn measured |
| Corsair NIGHTSWORD RGB mouse | USB `1b1c:1b5c`, its lighting interface (1) alone, for writing alone | Lit: four lights. Nothing of it is read or set but its lights, and the interface its movement and buttons come from is never opened. While the app lights it, its DPI up, DPI down and sniper buttons do nothing; left alone while a hub service runs on the PC or is set to start | `orchestratorgb/devices/nightsword.py` | The four lights: seen, by eye, while the hub service lit the mouse. The app's own driver: proven on a made-up mouse and seen on the real one, on the theme and each light by itself in a colour of its own ([HARDWARE.md](HARDWARE.md), "The mouse, lit by the app itself") |
| Corsair MM700 RGB Extended 3XL mouse pad | USB `1b1c:1bc9`, its lighting interface (1) alone, for writing alone | Lit: three lights. Nothing of it is read or set but its lights; left alone while a hub service runs on the PC or is set to start | `orchestratorgb/devices/mm700.py` | The three lights: seen, each by eye, while the hub service lit the pad. The app's own driver: proven on a made-up pad and seen on the real one, each light in a colour of its own ([HARDWARE.md](HARDWARE.md), "The mousepad, lit by the app itself") |
| Corsair ST100 RGB headset stand | USB `1b1c:0a34` (its own hub is `1b1c:0a36`) | Lit: nine lights | `orchestratorgb/devices/st100.py` | Seen: each light, by eye |
| Corsair iCUE LT100 Smart Lighting Towers, the starter kit's two towers | USB `1b1c:0c23`, its controller's one interface (0), for writing alone | The part `lt100-starter-kit` (the light `light-towers`): the Ember trial lights the wall with rising plumes. A theme without its own picture sends a plain wash in its colours (`default_towers` in `orchestratorgb/engine/engine.py`). All run at 30 frames a second (`TOWERS_HZ`); `onboard` hands them back to their own lighting. Its driver also lights them from its own command (`python3 -m orchestratorgb.devices.lt100 show`): 27 lights a tower, the first tower's before the second's, each tower's foot first (one light for the whole band round it) and then its strip from the bottom up, one LED a light. Nothing of the towers' own lighting is set | `orchestratorgb/devices/lt100.py` | Seen, by eye on test frames from its `show`: every light lit, the order of the 54, the hand-back, each strip light its own spot, and the foot's light the whole band round it. Built from a reading: that the controller holds 108 lights. Worked out from the maker's 46 LEDs a tower: one LED a strip light, and the band's 20 lit as one |
| The light controller on a Gigabyte X570 AORUS XTREME board (ITE IT8297) | USB `048d:8297` | A light strip on its first D_LED header (the part `it8297-strip`). The page draws those lights only as the FRAME 5000D's front light line and the ring of its power button (`orchestratorgb/page/drawings.py`; that drawing's entry, below, has the strip's facts) | `orchestratorgb/devices/it8297.py`, `orchestratorgb/devices/case_strip.py` | Seen: photos of four test frames |
| The same board's own three light sections | the same controller, on the X570 AORUS XTREME alone | Lit: one colour or one fade each. Three sections, top left, bottom left and bottom right; each section is one colour, and the top left is six lights that nothing found sets one by one (HARDWARE.md has what was tried). From the app alone a look could be no more than flicker: a section changes about seven times a second at best. So ember, beads and firefly use the chip's own fades (`board.LOOKS` and the trials’ `case_strip.board_wanted`): three coals that swell and never quite go out, a drop passing down the three sections, three fireflies each at its own pace. Firefly's bottom right light is the palette's teal: the palette's yellow-green shows as orange on that light | `orchestratorgb/devices/board.py` ([HARDWARE.md](HARDWARE.md), "The board's light chip") | Seen: each section in the colour sent, and firefly's fades. Of the chip's fades only firefly's kind has been seen run: 1,200 to 1,600 ms, the rise as long as the fall, 200 held, no floor; longer ones have not been seen to work. Beads asks for a 600 ms rise and starts its sections 0.8 s apart. The Firefly trial asks for a 1,600 ms rise and fall, 400 ms held, a floor of 72 and starts 1.2 s apart. Both, like ember's uneven fades and floor, rest on things about the chip nobody has looked at ([HARDWARE.md](HARDWARE.md), "Open about the fades") |
| Fans chained on the same controller's second D_LED plug (D_LED2) | the same controller. The plug says nothing of what is on it: the config's `chain` says the fans, nearest the plug first, as `[{"lights": 24, "size": 120}, ...]` (1 to 64 lights and 120, 140 or 200 mm each; 16 fans and 256 lights at most), checked as `ram` is | Lit, each fan a device of the PC's own map (the part `it8297-fans`, left out without a right `chain` and beside `twelve-fans`): named by the plug's four letters and its number along the chain (`8297-1` is the one nearest the plug), a plain fan of its size (below), placed on the mapper's page, drawn on the 3D page and lit by the themes' looks as a hub's fans are. The keeper draws the chain's frames and never opens the chip; the chip's one worker sends them on pipe 0x59, one packet of 19 lights in a pass the strip and the board left free: a chain of 64 lights shows about eight frames a second where nothing else is on the chip, fewer beside a strip, and a frame that has not changed goes again every second. At the app's stop the plug is handed back to the chip's own engine. The plug carries lights alone: nothing turns these fans | `orchestratorgb/devices/plug_fans.py`, sent by `orchestratorgb/devices/case_strip.py` through `orchestratorgb/devices/it8297.py` | Built from a reading (the chip's published command layout), and seen by nobody: no chain on that plug has been lit. Its colour order is taken to be the strip's, GRB ([HARDWARE.md](HARDWARE.md), "The chip's second plug"). Proven on a made-up chip alone |
| G.Skill Trident Z RGB memory (ENE controllers), two sticks | the board's SMBus (PIIX4, port 0), at the two addresses the PC's config names (0x73 and 0x74 are the only ones tried) | Lit: five lights a stick | `orchestratorgb/devices/ram.py` | Seen: which stick is which and which end is first, by eye and photo |
| AMD Radeon AI PRO R9700 graphics cards (ASUS Turbo, PowerColor) | found by their PCI ids | Read: temperature and fan speed, from the kernel's sensors. In Tornado Mode their fans' least speed is raised to the most, by a helper the owner installs once. They have no lights | `orchestratorgb/engine/telemetry.py`, `orchestratorgb/pc/pci_cards.py`; the helper: `deploy/cardfans/rgb_cardfans.py`, `orchestratorgb/devices/cardfans.py` | Measured, Tornado Mode included |
| AMD Ryzen 9 5900XT processor | the kernel's `k10temp` | Read: its temperature | `orchestratorgb/pc/cpu_sensor.py` | Measured |
| LG UltraGear 39GX950B monitor | which card socket it is on, from the kernel | Put to sleep and woken through the desktop's own power saving; a screen saver drawn on it by the graphics card (GNOME, Wayland). Nothing is sent to the monitor itself | `orchestratorgb/devices/monitor.py`, `orchestratorgb/pc/display_link.py`, `orchestratorgb/screensaver/` | Seen ([HARDWARE.md](HARDWARE.md), "The monitor asleep") |
| Other sensors the kernel offers (memory, storage, the board) | `hwmon` | Read | `orchestratorgb/engine/telemetry.py` | Measured |
| A TITAN's round screen (Corsair iCUE LINK AIO LCD Screen Module) | USB `1b1c:0c4e` | Shows the project's pictures, 480 by 480, a still or a film ("The cooler screen's pictures", below) | `orchestratorgb/devices/coolerscreen.py`, on Windows | Seen: three stills whole and the right way up, a turning light at 29.9 pictures a second ([windows/screen.md](windows/screen.md)) |
| Gigabyte AORUS Radeon RX 9070 XT ELITE graphics card | through AMD's own libraries, which its driver brings | Its five lit parts set to a colour each; its fans to their most in Tornado Mode, and back; its temperature, power and load read | `orchestratorgb/devices/cardlights.py`, `orchestratorgb/devices/amdfans.py`, `tools/windows/card_numbers.py`, on Windows | Lights seen ([windows/card.md](windows/card.md)). Fans seen ([windows/keeper.md](windows/keeper.md), "The master's Tornado Mode: a slave's graphics card's fans"). Readings measured |
| The light on an MSI MAG B550 TOMAHAWK MAX WIFI board | USB `1462:7c91` | One colour for the board's own light. Every other byte of its settings goes back as it was read, and nothing is saved into the board | `orchestratorgb/devices/boardlight.py`, on Windows | Seen ([windows/board.md](windows/board.md)) |

## Fan kinds and cases the map knows

What is plugged into an iCUE LINK hub has no USB ids: the hub says what each
device is when it is taken, by a number of its own (`KINDS` in
`orchestratorgb/devices/linkhub.py`). What is chained on a plug of the board's
light chip says nothing at all: the person says each fan's lights and size in
the config's `chain`, and its kind is a plain fan of that size (`PLAIN` in
`orchestratorgb/map/kinds.py`). A kind the map knows is its rings of lights, in the order
they are sent: how many, how far from the middle in millimetres, and on
which face (`KINDS` and `OF_HUB` in `orchestratorgb/map/kinds.py`). Within a ring on the lit
face the lights run clockwise seen from that face, starting where the machine's
own entry says (its `turn`). A ring on the other face runs clockwise seen on its
own face, from the same place on that face, so seen from the lit face it runs
the other way (`kinds.ring_turns`). Where a device sits in a PC is that PC's own
map ([MULTI_MACHINE.md](MULTI_MACHINE.md), "The map").

| Kind | The hub's number | Lights | What the project does with it | How sure |
| --- | --- | --- | --- | --- |
| Corsair iCUE LINK QX RGB fan (`qx`) | 1 | 34, in four rings: 12 on each face at 54 mm from the middle, 6 and 4 round the hub at 18.3 | Lit; speed set and read; temperature read; Time Warp (the fan's own frozen-blade look: `orchestratorgb/engine/timewarp.py` and `linkhub.Hub.set_warp`) | Seen: the rings and their order, on real fans (`orchestratorgb/map/linkmap.py`); for its two outer rings, where the first light is (its `datum`, 135 degrees clockwise from its top, half past four) and that the two faces mirror. Not seen: where the first light of each of its hub rings is (taken to be as the outer rings'). Time Warp seen: frozen and both turning ways work on the QX ([HARDWARE.md](HARDWARE.md)) |
| Corsair iCUE LINK LX RGB fan (`lx`) | 2 | 18, on its lit face: 12 at 55.4 mm, 6 round the hub at 18.3 | Lit; speed set and read; Time Warp | Seen: the rings and their order, on real fans. Its lights are all on one face, so no `datum` is needed. Time Warp frozen seen on an LX fan through the glass |
| Corsair iCUE LINK RX RGB fan (`rx`) | 15 | 8, round the hub, lighting the blades | Lit; speed set and read. **A hub refuses Time Warp for an RX** | Seen lit, as the hubs. Which of its lights is first and which way they run has been seen by nobody |
| Corsair iCUE LINK TITAN 360 liquid cooler (`titan`), with its screen cap (`cap`) | 17, and 6 for the cap | 20 on the pump and 24 round the cap. The hub counts the 44 as the cooler's and lists the cap after it with none; `kinds.apart` gives the cap its own lights back, so that each is lit, placed and turned by itself | Its pump's speed set (never under its floor); the liquid's temperature read; the 20 lights on the pump and the 24 round the cap lit. Its screen is a USB device of its own (the drivers above) | Seen lit with the fans. The pump was measured holding its speed while its hub drove itself ([windows/hub.md](windows/hub.md)). Which ring is the outer one, where each one's first light is and which way it runs has been seen by nobody: both are drawn as rings round the head until someone has |
| A plain fan of 120, 140 or 200 mm (`fan120`, `fan140`, `fan200`): any fan whose lights are a chain of their own, as on the second plug of the board's light chip | none: on no hub. Its lights and its size are said where it is plugged in (the config's `chain` for the board's plug) | One ring of as many lights as the fan has, on its lit face: 55.4 mm from the middle on a 120 (an LX's outer ring), in proportion on a bigger one (64.6 on a 140, 92.3 on a 200) | Lit; placed, faced and turned on the map as any fan; drawn as a plain fan of its size (below); ember and firefly light it as a fan. Nothing sets or reads its speed | Seen by nobody. Where a real fan's lights are (round its frame, or in its hub lighting the blades) and which way they run is not known: the person turns the entry until the real lights match the "split" picture, as on any fan |

On the keeper's hubs the light counts hold as far as an eye at the desk can
tell; nobody has counted lights. A kind the map does not know is kind `other`,
its lights counted and nothing more (`kinds.kind_of`).

A case the map knows is its places for a fan: where the middle of a 120 mm fan
is, in the case's own millimetres (+X front, +Y up, +Z the glass side, the
floor's middle under the case at 0), and which way is out of the case there
(`CASES` and `ABOUT` in `orchestratorgb/map/kinds.py`; `python3 -m orchestratorgb.map.machine cases`
lists them, `places` prints a case's). A place can hold two fans with a radiator
between them, push and pull: the inner one a fan and a TITAN's radiator further
in, 25 mm and 27 (`kinds.STACK`); a map has no word yet for how deep its own
radiator is.

- **`7000d`**: the Corsair 7000D AIRFLOW. Its places are where its maker's own
  table puts a fan (`CASE_7000D_MOUNTS` in `case-7000d.js`): `front-1` to `front-4` (1 the
  top one), `top-1` to `top-3` (1 the one nearest the front), `rear-1`, and
  `tray-1` to `tray-4`, behind the board's tray on the cable side (1 the top
  one). `cpu` and `cpu-cap` are a cooler's head on the board and its screen cap
  on that: the middles of the drawn TITAN's cap's lit side and of the ring round
  its screen. Its drawing: below.
- **`plain`**: a plain box, for a case nobody has drawn. Each place is on the
  right side and in the right order, and not at the real millimetres of that
  case. That is enough for a map and for a look: a look is drawn from where the
  lights are, so it lights the right fans in the right order along each side;
  how far apart two fans really are, and how big the case is, it does not know
  there. A person whose case is not drawn says `plain` (`python3 -m
  orchestratorgb.map.machine case plain`) and puts each fan into the place on its own side
  that has its turn in the row. Its twenty-two places stand on one 120 mm step:
  four up the front, four along the top, four along the floor (`bottom-1` the
  one nearest the front), four along the glass side, four up the board's side
  (`tray-1` the top one) and two up the back; and `cpu` and `cpu-cap`. Its
  drawing: below.
- **The twelve fans' stage** (`orchestratorgb/map/linkmap.py`; the part `twelve-fans`,
  which brings the drawing `frame-5000d`): not a map of the mapped kind. Twelve
  iCUE LINK fans on one hub, 328 lights, in the layout the three kept themes
  were written for: which fan is on which channel, in which column and row,
  and which way its face points is `linkmap.py`'s, a flat sketch made by hand,
  and the
  order of its `FANS` is the order of those fans' lights in the API and the
  stream. The 3D view places the same fans from a layout of its own
  (`fan-layout.json` in the state folder, set on the fan map's page; their
  mounts on the page are `CASE_MOUNTS` in `case-fans.js`). Those are two
  copies, kept in step by hand ([THEMES.md](THEMES.md)).

## Known from a reading only: seen by nobody

The hub file holds a table of what can be plugged into an iCUE LINK hub, with
each kind's lights, read in another project's source (`KINDS` in
`orchestratorgb/devices/linkhub.py`; [THANKS.md](../THANKS.md)). Of that table, the QX, LX and
RX RGB fans, the TITAN 360 with its screen cap, and the HX1200i and HX1500i
power supplies have been on a hub the project drives (above). **Every other kind
in it, twenty of them, has been on no hub the project has driven**, and the
project has lit, set or read none of them:

- fans: RX RGB MAX, RX MAX and RX (the two without lights), the VRM Cooler
  Module, the COMMANDER DUO, the XG3 HYBRID;
- coolers: the H100i, H115i, H150i and H170i; the TITAN 240, 280 and 420;
- pumps and blocks: the XD5 ELITE and XD6 ELITE, the XC7 ELITE, the XG7 RGB,
  an XD5 ELITE's screen;
- the iCUE LINK ADAPTER, and the HX1000i power supply.

The speeds a fan and a pump are never set under are from that source too.
The TITAN 360's is the one pump the file has driven.

The second plug of the board's light chip is known from a reading too: its
pipe, its engine's bit and its classes are the chip's published command layout
(`orchestratorgb/devices/it8297.py`), and no chain on it has been lit (its row
above).

## Drawings of product models

The 3D view (`python3 -m orchestratorgb.page.fan_map`, then `/case`) draws the PC and the
desk from the drawings that PC has. A part of the PC's config brings its own
drawing, and the PC's build names the things the app lights nothing of (its
`drawn`; `orchestratorgb/page/drawings.py` is the shelf, with what each drawing `needs` to stand in;
`python3 -m orchestratorgb.pc.found` prints the line for what it can see). Where each
stands on the desk, and which card is in which slot, is the build's too
(`orchestratorgb/pc/build.py`: `poses`, `distances` and `cards`). Every drawing
ships, and each shows on the page of a PC that has the thing. Each is traced
from its maker's own pictures and drawings, and its file's top comment says what
is traced and what is an estimate. Every lit part is drawn and lit as the real
one is, from the stream. A drawing is a picture of the part, never proof that
the project can speak to it. The page works in millimetres, +X toward the case's
front, +Y up, +Z toward its glass, the origin on the floor under its middle; a
model built in a frame of its own says so at its top.

Cases:

- **The Corsair FRAME 5000D with its Cold Air Intake Kit** (`orchestratorgb/page/case-model.js`;
  on the shelf `frame-5000d`, which the part `twelve-fans` brings: the case with
  the twelve fans of the stage in it, its front light line and its power
  button). The black case in smooth satin black steel. Every mesh is Corsair's Y
  lattice at its measured size: the formed 3D-Y front, the rear grille and band,
  the slot covers, the roof and side panels. The back has the CORSAIR handle,
  the knurled thumbscrews on their lime O-rings and the slot covers' screws. The
  envelope, panels and fan mounts follow Corsair's QSG drawings; the rear was
  placed from straight-on review photographs (OC3D, TweakTown) and Corsair's
  product shots; small internal features are visual estimates. It is not a kind
  of case the map knows: its fans are the twelve fans' stage.
  - Its front light line and its power button (`FRONT_LINE` in `case-model.js`;
    the facts are in [HARDWARE.md](HARDWARE.md)), drawn from photos of four test
    frames on a real case: the strip's thirteen LEDs with LED 0 at the right
    end, positions 13 and 14 (the two after them) at the left end of the same
    line, each light glowing into its neighbours as the real bar does; and the
    button's ring, lit by its three lights, which repeat the strip's first three
    LEDs (strip LEDs 0–2), at half past ten, half past one and half past four.
    The button's LED values are drawn as the light they give (PWM duty), like
    the RAM's, so at a third of full it still glows at a third, as the real
    button does: bright red in ember, bright blue in beads and a dimmer blue in
    firefly, moving with the line's first lights. Drawn as screen
    colours it was nearly dark. It costs flicker, because the strip's pattern
    now shows on it, most of all in the Front tab on a phone; that is taken as
    close enough, since the timing cannot be made perfect. The line itself is
    still drawn as screen colours; as duty it doubled the flicker measure in the
    views that show it.
  - With `psu`, the Corsair HX1500i SHIFT power supply (on the shelf
    `power-supply`) stands fan down in its bay, traced from HWBusters' review
    photographs: its back rests on the rear steel behind a 145 × 70 mm cutout,
    screwed through its four corner holes, with the AC inlet's plate, the
    rocker, the sails and its own 12.2 mm Ys; its label side carries the white
    CORSAIR and HX1500i SHIFT.
- **The Corsair 7000D AIRFLOW** (`orchestratorgb/page/case-7000d.js`, `createCase7000D`; the
  kind `7000d` above), the black one (CC-9011218-WW): the case with every place
  it offers a fan or a radiator, its slots, the board's datum and the power
  supply's bay. The file's top comment says what each side is traced from,
  where Corsair's own pictures disagree and what was kept, and what is an
  estimate; each side has its own test file (`tests/test_case_7000d*.mjs`). Its
  glass is clear, without tint: about nine tenths of the light through, every
  colour alike, clearer than the FRAME 5000D's glass; the reflection that grows
  at a glancing angle, the polished edge and the black border print stay, and
  the PSU shroud's acrylic window keeps its tint. Its board's seat is traced
  from Corsair's quick start drawing, the white case's renders and ATX 2.2: ten
  standoffs, at ATX's holes A, B, C, F, G, H, J, K, L and M, meet ATX's pattern
  to 0.2 mm (`ATX_DATUM_7000D`, `STANDOFFS_7000D`), and the board's rear edge
  stands 20.8 mm in from the back, so the I/O window (ATX's aperture) and the
  eight slots are set in one pocket 17.8 mm deep. Its top fan places are at y 556
  (`kinds.py` follows), so the map's top fans hang under the drawn top tray,
  clear of the board. Its cable cover beside the board can be left off
  (`cableCover: false`), as Corsair's fan table has it for fans on the tray's
  bracket; a mapped PC's 7000D stands without it, because the cover would be
  drawn in front of fans that stand there. The tray it hid is drawn whole (no
  picture shows it bare). With `verticalMount` its slots are the case's other
  way, the "optional vertical configuration" in Corsair's quick start guide
  (the bracket comes in the box): it keeps the top two level covers and leaves
  the rest of the pocket to an upright bracket (`case-second-card.js`, below).
  `supply: false` leaves its power supply out (the HX1200i SHIFT, below).
- **The plain box** (`orchestratorgb/page/case-plain.js`, `createCasePlain`; the kind `plain`
  above): a dark steel frame, a clear pane on the glass side, holed steel on the
  front, the top, the back and the floor, a plain sheet on the far side (holed
  where the board's side fans blow through it) and a plain plate where the
  board's tray is; five meshes. It is no maker's case and carries no name and no
  mark. What it says of a real PC is which side a fan is on and where it comes
  in the row on that side, and nothing more, so nothing in it is traced and
  nothing is an estimate of anything. Its size is a big tower's, 550 long, 248
  wide and 600 high on its feet (the 7000D's), so that it fits the spot the 3D
  page has for a mapped PC and the tabs that frame it there. Its places are
  `kinds.py`'s (`CASE_PLAIN_MOUNTS`, `CASE_PLAIN_COOLER`; `tests/test_machine.py`
  holds the two alike). It is drawn for `plain` and for a case name the page
  does not know ([VIEWER.md](VIEWER.md), "What a PC's page draws").

Power supplies:

- **The Corsair HX1200i SHIFT** (CP-9020267, black; `orchestratorgb/page/case-psu-hx1200i.js`),
  the power supply with an iCUE LINK hub built in. It is Corsair's 200 × 150 ×
  86 mm: one review's 180 is the HX1000i SHIFT's length, and the photographs
  give 200 by the sockets' 3.00 mm pin pitch. Every face is traced from Hardware
  Busters' straight-on photographs of the unit, each at its own scale, and
  checked against Corsair's renders through fitted cameras, each face laid over
  its photograph; every word on it the module draws itself. Its back's holes are
  ATX's. Estimates: every depth, the top's pressed shapes, the fan's seven
  blades, and the label's print under a millimetre (bars along its measured
  lines). In a 7000D (`createCase7000D`) it stands in the bay as such a supply
  is usually fitted, fan down, sockets toward the cable side, print toward the
  glass, which is an estimate; its corner holes sit on the rear plate's oblong
  holes, so its top stands 1.65 mm above `PSU_BAY_7000D`'s. It has no lights.
  `tests/test_case_psu_hx1200i.mjs` holds its size.
- The HX1500i SHIFT is drawn with the FRAME 5000D, above.

Boards and processors:

- **The Gigabyte X570 AORUS XTREME** (`orchestratorgb/page/case-board.js`; on the shelf
  `board`), rev 1.0, E-ATX 305 × 271 mm, with its backplate. The socket, slots
  and connectors are placed from Gigabyte's to-scale manual drawings: the board
  layout on page 7 (at 1.1085 pt/mm) and the back panel on page 21 (at 1.86
  pt/mm) of 12ME-X57AXRE-1001R. Its I/O shield is cut from the same drawing. The
  I/O shroud, the VRM heatsink and heatpipe and the chipset armor are traced
  from Gigabyte's straight-down product photograph. Small parts are estimates.
  The board's own three lights are in the lighting stream as `board` and listed
  with their colours; their diffusers (the I/O shroud's light bar and the
  chipset armor's light edge) are drawn unlit and not wired to them yet, and the
  bottom left one has no diffuser drawn.
- **MSI's MAG B550 TOMAHAWK MAX WIFI** (MS-7C91; `orchestratorgb/page/case-board-b550tomahawk.js`,
  `createB550Tomahawk`), black and grey, with its I/O shield fitted. It is built
  in its own frame (u from the rear edge, v down from the top edge, h up from
  the parts' face, as `case-board.js`), and a `datum` stands it in a case; it
  exports its nine ATX holes, its shield, slots, socket, retention screws and
  rear sockets. Placed from ATX 2.2 and the to-scale layout in MSI's user guide,
  and traced from MSI's six board renders, each fitted with a camera on the nine
  holes, heights triangulated across them; its rear I/O is laid over MSI's
  square-on picture. The I/O cover's top is flat, the retention brackets stand
  on AM4's screws, the fins, socket, slots, capacitors and jacks are measured,
  MSI's lettering is drawn in its square type, and the board's print and about
  1,400 small parts are traced. Its top comment has the estimates and what is
  not drawn. Its lit parts (the chipset cover's light, four EZ Debug LEDs) are
  dark meshes: the app does not drive that board. `brackets: false` leaves out
  AM4's two retention brackets and their screws, which come off when a cooler
  with a bracket of its own goes on, as the TITAN does (Corsair's guide); alone
  it keeps them.
- **The AMD Ryzen 9 5900XT** (`orchestratorgb/page/case-cpu.js`; on the shelf `processor`),
  an AM4 package, traced from a straight-on photograph of the same package (a
  Ryzen 9 5900X's): the green 40 × 40 mm substrate, the nickel lid and its
  laser marking. No cooler is drawn on it. Tapping it opens its card, which
  keeps to simple stats: its temperature now (the stream's `cpu` event,
  `cpu_sensor.py`: the k10temp control temperature to the degree).

Memory:

- **G.Skill's Trident Z RGB and Ripjaws V Black** (`orchestratorgb/page/case-ram.js`; on the
  shelf `memory`), traced from G.Skill's product photos and drawn as
  themselves: the Trident Z RGB DDR4-3200 CL14 (F4-3200C14-16GTZR, 133.35 × 44
  mm), its light bar lit LED by LED from the stream and throwing its colour on
  the sticks and board round it, and the unlit Ripjaws V Black DDR4-3600 CL14
  (F4-3600C14-16GVKA, 42 mm). Each stick the firmware's memory table lists
  stands in the slot the firmware reports it in: the viewer reads that table and
  sends it as the stream's `memory` event (`ram_modules` in
  `lighting_layout.py`), and names each RAM light's slot in the layout, by which
  a lit stick is tied to its lights (`slot`); a light without a slot stays
  listed. A stick of a series not drawn yet stands as a plain DIMM (with a light
  bar when a light names its slot). A Trident Z RGB's first LED is at its top
  end as it stands in the slot, and that end is the tall one, the fins at the
  bottom (seen by eye and in a photo through the glass, which is the reference
  for the sticks' look from above). LED values are drawn as the light they give
  (PWM duty, light in proportion to the number), so a dim stick still glows as
  the real ones do. `createRamStick` gives the same stick
  unplaced, for a board this module does not place.
- **Ripjaws V sticks in the MAG B550 TOMAHAWK MAX WIFI's slots**
  (`orchestratorgb/page/case-second-ram.js`): each the Ripjaws V the page draws elsewhere
  (`createRamStick`), turned so its DDR4 notch sits on the key MSI's drawing
  shows in each slot. Where along the slot the key is and the socket's seating
  height are estimates. No lights. A stick that cannot be built is left out and
  named, and the others stand.

Graphics cards:

- **AMD Radeon AI PRO R9700 cards in a board's slots** (`orchestratorgb/page/case-gpus.js`;
  on the shelf `card-top`, `card-middle` and `card-bottom`, one drawing for each
  slot, each the model a PC's build names for that slot in `cards`: `turbo`,
  the ASUS Turbo, or `powercolor`, the PowerColor; the sample build has two ASUS
  Turbo cards over a PowerColor). Two-slot blower cards (266.7 × 111.1 × 40 mm), each built in
  its own frame (x along the card from the shroud's
  bracket end, y up from the PCB's mid-plane, z up from the gold fingers' edge;
  `CARD_FRAME`, and the models are `GPU_MODELS`) and set in its slot by a
  translation alone: its bracket on the rear panel's inner face (`SLOT_PLANE`),
  its fingers then in its slot, seated 2.5 mm above the board. The cards have no
  lights, and their blowers are drawn still. Tapping one opens a card like the
  antenna's: its model and maker, whether the PC sees it and which slot it is in
  (from the stream's `gpus` event, `pci_cards.py`: ids only, by the maker's PCI
  subsystem id), and what it is (`gpuInfo`, `gpuStatus`; its description,
  `R9700_ABOUT`, is factual). Two cards of one model carry the same ids, so
  neither is named when only one of them shows. Every DisplayPort opening of
  both models is mapped on real cards (`DISPLAY_PORTS`): ports 3, 2, 1 on an
  ASUS Turbo and 4, 3, 2, 1 on the PowerColor, so on every card port n is the
  nth DisplayPort from the glass ([VIEWER.md](VIEWER.md), "The drawn
  monitor's glass and socket", has how a port is mapped).
- **The ASUS Turbo Radeon AI PRO R9700 32GB** (TURBO-AI-PRO-R9700-32G;
  `orchestratorgb/page/case-gpu-turbo.js`), in the cards' frame, traced from ASUS's press
  photos: its product gallery's 2400 px renders, each scaled from the card's
  266.7 × 111.1 × 40 mm, the fan side, the top edge, the backplate and the
  bracket straight on, both logos traced outlines. Its bracket has three
  DisplayPorts and an HDMI port. Estimates: relief depths, the depth of the
  impeller's blades and of its hub behind the badge, the fan motor's board seen
  through the intake, how far the PCB runs under the shroud, and the 6 mm the
  fins and the ports sit back.
- **The PowerColor Radeon AI PRO R9700 32GB** (AI PRO R9700 32G-B;
  `orchestratorgb/page/case-gpu-powercolor.js`), AMD's reference design with PowerColor's
  badge on the fan hub, in the cards' frame, traced from PowerColor's product
  photos: its dimension drawing (266.7 × 111.2 × 40 mm) and the 1280-pixel
  product photographs of the card on Newegg, each measured on a millimetre grid.
  Its bracket has four DisplayPorts. Estimates (no photograph shows them): how
  deep the notch, the socket's latch pocket and the blower's well go, the
  impeller's height, the PCB's top edge inside the shroud.
- **Gigabyte's AORUS Radeon RX 9070 XT ELITE 16G** (GV-R9070XTAORUS E-16GD;
  `orchestratorgb/page/case-gpu-aorus9070xt.js`), in the cards' frame, black, with three
  rotors that turn as Gigabyte draws them and six lit parts left dark. It is not
  in `GPU_MODELS`: its bracket and fingers differ a little from `CARD_FRAME`
  (`AORUS_9070XT_FRAME`), it gives `rotors` where the R9700s give `rotor`, and it
  takes two covers and blocks a third slot. Its bracket is black. Traced from
  Gigabyte's gallery renders, each fitted with a pinhole camera, and reviews'
  photographs for the hubs, the blades and the lit parts; its top comment has
  the sources and the estimates.
- **A card upright on the 7000D's own vertical bracket**
  (`orchestratorgb/page/case-second-card.js`; the page reaches it as `second.card`): the
  case's "optional vertical configuration" (`createCase7000D`'s `verticalMount`),
  its five upright openings, posts, ledge and thumbscrews, the case's own covers
  in the openings no card takes, and the AORUS card standing on it, a black
  support on the shroud under its front end. Traced from
  two photographs of one real build through cameras fitted to points the models
  already have: the openings, posts, ledge and thumbscrews, where the card
  stands (to about a millimetre; raised 1 mm so its bracket's tongues clear the
  shroud) and the support's size. Estimates: the bracket's depth in the pocket,
  the base the card stands in, the extension cable's slot, ribbon and plug in
  `PCI_E1` (none is seen), how far the support reaches under the card. Its lit
  parts are five, in the order [windows/card.md](windows/card.md) has them, as
  `second.card.lights`; the clear fin by the far fan comes with part 4, whose
  light it catches. Nothing turns.

The cooler:

- **The Corsair iCUE LINK TITAN 360 RX LCD** (CW-9061023-WW, black;
  `orchestratorgb/page/case-titan.js`, `createTitanPump`): the pump head with its screen cap,
  the radiator, and a tube between two ports; its fans are not drawn there
  (`case-fans.js` has them). In this file the screen is a dark glass and the
  three lit parts are dark meshes; the page lights them
  (`case-second-lights.js`, `case-second-screen.js`). Traced from Corsair's
  product pages, its quick start guide's side and top views of the head, its
  photograph and line drawing of the cap, and Tech4Gamers' photographs; its top
  comment has the scales and the estimates.
- **The TITAN laid in a case** (`orchestratorgb/page/case-second-cooler.js`): the pump on a
  board's socket, its bracket on AM4's four holes and its copper at AM4's lid
  height; the radiator between two rows of fans (push and pull, `rows`); the two
  450 mm tubes laid clear of the fans, the glass, the memory and the board's own
  parts. How it is arranged is the function's arguments, so that one photo can
  correct it (`SECOND_COOLER_SAID`, which way the tubes leave the head and the
  end of the radiator they leave at, is a PC's build's: `head` and `tubes` of
  its `second-pc`; `SECOND_COOLER_ESTIMATES` has the rest; the two together,
  the defaults, are `SECOND_COOLER_ARRANGEMENT`), and `fit` says how
  far the laid tubes fall short of all that. The page reaches its screen, which
  `case-second-screen.js` lights, as `second.cooler.screen`, and its lit parts,
  which `case-second-lights.js` paints, as `second.cooler.pump.lights`.

Fans:

- **Corsair iCUE LINK fans: the QX, the LX and the RX** (`orchestratorgb/page/case-fans.js`),
  drawn from Corsair's product photos: a satin black rounded frame, light loops
  at the bore on the lit faces (QX fans have loops on both faces, LX fans on
  their reference face), a light bar along one side, a ring round the hub,
  frosted blades that pick up the loop's light, and motor struts on the face a
  fan's air leaves by: the QX's X of struts corner to corner with Corsair's
  sails (from its logo) glowing on the hub where a mount asks for it (`xCover`
  in `CASE_MOUNTS`), plain struts elsewhere. Each is lit from the observed LED
  colours in the engine's protocol order and angular datum; an unavailable fan
  is dark. Above about 140 of 255 a loop's brightness is compressed but never
  its hue, so a fan at full brightness stays its own colour. Each fan's light
  falls softly into the case round it, about 40 cm, following colour changes
  over half a second. A fan turns at its measured speed slowed 40 times. Thin
  streamlines show the saved airflow (an illustration). Fans seen through glass
  or mesh carry their RPM, and QX fans their temperature. `FAN_KINDS` and
  `createFan` draw a fan from its kind alone, without one PC's mount table:
  - the QX120, from its kind;
  - the LX120, laid over Corsair's pictures: on its inside face the bundle of
    motor wires runs out along one vane under two clips into the frame, the
    nine vanes stand on the slope round the bore and reach the corners, and the
    motor's cap is a printed disc in a plain rim;
  - the LX120-R (`FAN_KINDS.LXR120`), not a regular LX, from Corsair's two
    straight-on LX120-R renders: seven blades, the lit face the one the air
    leaves by, four straight offset struts on the other face. Every light shows
    where the drawing before it had it (the test holds this). Estimates: how
    deep the struts reach, and which way the rotor turns;
  - the LX140 (`FAN_KINDS.LX140`), laid over Corsair's LX140 pictures and
    Hardware Busters' photographs of both faces: seven blades, the LX120's plan
    at 7/6 of each radius; on the face that looks into the case nine vanes
    traced on the LX140's own picture, reaching the corners, the motor's wires
    out along one of them under two clips, and the motor's printed disc; the
    traced builders take a 140 frame. Its lights are byte for byte the first
    drawing's (`lights: 'drawn'`): its outer loop at 62.3 to 68.6 and hub ring at
    21.5 to 26.3, where the real fan's are at 62.5 to 66.7 and 19.1 to 21.95, and
    its one bar where the real fan has one on each side. So its cap face stays
    flat and the rotor's cap reaches out to the drawn ring ([VIEWER.md](VIEWER.md),
    "The drawn slave", has what holds for moving those lights);
  - the RX120, laid over Corsair's pictures too: Corsair's word stands on both
    side plates, traced; the plates are notched and sit in a channel; the cap
    face's opening, the blade tips, the corner pockets, the nine arms of the
    back face (its own, not the LX's), the motor's wires and the slotted edges
    are as the pictures have them; its eight lights and what paints them are as
    they were. Which way up the word stands on each plate no picture settles:
    Corsair's product pictures have both plates with the tops toward the cap
    face, its pictures in a case toward the stator face, and it calls the plate
    detachable. Drawn: the plate opposite the motor's wires as the product
    pictures and APH's photograph have it, the one on the wires' side the other
    way up (`rxWordTops`); `case-second-fans.js` turns an RX's frame alone half
    round about its axis when its plate toward the glass would read upside down
    (`halfTurn`), its lights where the map puts them.

  Where a ring's first light sits is an argument with a plain default: on a PC
  it is not known until its owner has seen test colours. A mapped PC's fans are
  these, by the kind its hub says and the size its owner says, 120, 140 or
  200 (`case-second-fans.js`): a 120 is the kind traced from Corsair's pictures; a
  QX or an LX at 140 is the 140 drawn for the twelve fans' stage (the QX from
  `FAN_MODELS`' proportions, the LX from the LX140's trace); a QX or an LX at
  200 is drawn from `FAN_MODELS`' proportions at that size (no 200 is traced);
  a size no fan of that kind is drawn at stays a 120, as an RX at 140 or 200
  does. A plain fan is the next drawing, at the size its kind says.
- **A plain fan** (`FAN` in `FAN_MODELS`, `orchestratorgb/page/case-fans.js`), for the
  map's plain kinds, such as a fan on the board light chip's second plug. Nobody
  has drawn one from a real fan, so nothing in it is traced: a fan of its size,
  120, 140 or 200, with seven blades and one loop of light on its lit face,
  where the map puts its one ring, every one of its lights on that loop
  (`plainSegments`); no hub ring and no light bar.

On the desk:

- **The Home Assistant Connect ZWA-2 Z-Wave antenna** (`orchestratorgb/page/case-antenna.js`;
  on the shelf `antenna`), traced from Nabu Casa's renders, 125 × 125 × 315 mm:
  the pole, its flared foot, the grey band and the frosted cap, the base and its
  cable bay. Nothing is asked of it: the view only reads which USB socket it is
  in (`orchestratorgb/pc/usb_ports.py`). Its USB-C cable runs to the port it is really
  plugged into, from the stream's `usb` event; an unmapped port leaves the cable
  under the case. Its blue status light belongs to Home Assistant (Z-Wave JS UI
  holds the antenna's port, so this app must never open it); it is not in the
  stream, so its cap is drawn glowing blue (`ANTENNA_LIGHT`). Tapping it opens a
  card with its model, whether the PC sees it and in which port, and what it
  does (`ANTENNA_INFO`, `antennaStatus`): that line is the PC's own to say, its
  build's `about` for the antenna.
- **The Corsair iCUE LT100 Smart Lighting Towers starter kit**
  (`orchestratorgb/page/case-towers.js`, drawing `light-towers`; the part
  `lt100-starter-kit` brings it). Each foot is
  95 × 95 mm and the tower stands 422 mm tall without the holder, from
  [Corsair's guide](https://assets.corsair.com/image/upload/corsairmedia/sys_master/productcontent/EU_iCUE_LT100_StarterKit_49_002022_AA.pdf#page=3).
  Traced from [Corsair's pictures](https://www.corsair.com/us/en/p/ambient-lights/cd-9010002-na/icue-lt100-smart-lighting-towers-starter-kit-cd-9010002-na)
  01, 08, 10, 12, 14 and 17–20, allowing for perspective. Only the controller
  has the button, power and USB sockets. The bevels, finish, underside,
  socket interiors, second foot's socket, spread of the light and spacing
  under the silicone are estimates. No loose leads or headset hook.
  The build's `poses` and `names` take `tower-1` and `tower-2` in wire order.
  Each post can be reversed in its foot (`tower-posts`). Each card reports
  the one controller's presence on USB. Where a PC's config names the part
  `lt100-starter-kit`, the drawing stands and shows the kit's colours from
  the stream, the light `light-towers`, all 54 in the driver's order, and
  `tools/twin.py` can paint them. Each group of
  27 starts with the entire band round the foot and continues up the strip.
  The map gives points round all four sides for that first light.
- **The Corsair ST100 RGB headset stand** (`orchestratorgb/page/case-stand.js`; the part
  `st100-rgb` brings it), traced from Corsair's product photos, 120 × 120 ×
  250 mm: the satin black base, the dark aluminium post and hook arm, its ports.
  It is checked against Corsair's four straight-on photos (renders through
  fitted cameras laid over them) and reviews' close-ups: outlines, ports,
  screws, logo and light pipe land within about half a millimetre; the arm's tip
  has its two front corners rounded in plan, the screws are 5 mm button heads in
  counterbores, the side ports' steel lips are small, the aluminium is matte,
  and the unlit logo is a lighter grey window. Left as they are: the base's
  polished top edge stays dark (Corsair's renders light it up, the reviews'
  photos show it dark), and the light pipe stays darker than the real frosted
  white, which washed its lit colours out on the page. Its nine LEDs come from
  the stream's `headset-stand` light: eight blend round the light pipe at the
  foot of the base, glowing a little onto the desk, and the ninth lights the
  logo. Their order (`STAND_LEDS`: back, back-right, right over the side USB
  port, front-right, logo, front, front-left, left, back-left) is confirmed by
  eye on a real stand, one LED at a time. Its cable is drawn as a 1 ft black
  USB-C to Micro-B, from the Micro-B port on the back of the base to the port it
  is really plugged into; its socket comes from the stand's own USB hub
  (`1b1c:0a36`, on the `usb` event), not the LED driver behind it, and an
  unmapped port leaves the cable under the case. Tapping it opens a card like
  the antenna's (`STAND_INFO`, `standStatus`); its description is factual.
  `tests/test_case_stand.mjs` holds that nine colours by id light it.
- **The Corsair MM700 RGB Extended 3XL mouse pad** (`orchestratorgb/page/case-mousepad.js`;
  the part `mm700-rgb` brings it): its controller, `1b1c:1bc9`, is the Extended
  3XL (1,220 × 610 × 4 mm), and it is drawn from the 3XL's photos, with the
  3XL's print: the black cloth, the stitched light edge all round, the white
  sails printed at its front-right corner and the hub box at its back-right
  corner with its ports and lit logo. Its three LEDs come from the stream's
  `mousepad` light, in an order confirmed by eye on a real pad, one LED at a
  time (`PAD_LEDS`: the long run of the edge, the right end, the logo): the
  first lights the long run of the edge from the box along the back, round the
  left end and along the front, fading out into the front-right corner, where
  the second, the right end, is brightest; the third lights the logo. The edge
  glows a little onto the desk. Its USB-C cable goes under the case (its port is
  not mapped). Tapping it opens a card like the antenna's (`PAD_INFO`,
  `padStatus`); its description is factual.
- **The Corsair NIGHTSWORD RGB mouse** (`orchestratorgb/page/case-mouse.js`; the part `nightsword-rgb`
  brings it), with its four LED zones, traced from Corsair's straight-on top,
  side, bottom and rear renders at measured scales, its quick start guide's
  drawings and button names, and Legit Reviews' and KitGuru's photos through
  fitted cameras: the split button tips, the slanted seams, the profile buttons
  behind the wheel and the DPI buttons on the left button's ridge, the side and
  sniper buttons where they are, the thumb rest's scoop, the light windows' true
  shapes, the underside's pads and weight door. The file's top comment has the
  sources and the estimates; `tests/test_case_mouse.mjs` holds that a frame of
  four colours lights its four parts. The four lights are the parts confirmed by eye on a real mouse.
  Its cable runs to the socket it is really plugged into, from the stream's
  `usb` event: the pad's own USB hub when it shares the pad controller's root
  port and hubs (`mousePadPort`), in the box's side or front socket as
  `PAD_HUB_PORTS` maps the hub's ports; otherwise a rear USB socket. A socket
  not yet tied to its place on the I/O shield (`USB_SOCKETS` in `case-board.js`)
  leaves the cable under the case.
- **The Corsair GALLEON 100 SD keyboard with its Stream Deck**
  (`orchestratorgb/page/case-keyboard.js`; the part `galleon-100-sd` or `galleon-100-sd-deck` brings it), 448 ×
  159 × 42 mm, the deck built into its right end. Its plan is traced from
  Corsair's own top view at the official 448 mm width (the 5-inch screen it
  shows comes out its true size, so the scale holds to about half a percent):
  the outline and bevel, the nine wells the keys stand in, every key's place (a
  19.2 mm pitch, the F row a quarter key above the number row, the navigation
  keys 0.37 of a key out: not the standard layout the lights' own key map
  assumes), the bar's printed marks, the deck's glass, screen, keys and dials;
  the sources are in the module's header. Heights are the weak part, as no side
  drawing exists: the case's 17.8 and 21.8 mm are a review's ruler; the caps'
  profile, the wells' depth, the bevel's drop and the dials' height are
  estimates. Not drawn: the feet, the small //GALLEON print. Its lights are the
  stream's, painted by id in `paintLights`, as screen colours through the fans'
  knee like the stand's and the pad's: each of its 87 keys from the slot of the
  `keyboard` light that the layout's `keys` names for it (by name, never by
  place), seen twice as on the real one, through its legend and on the sides of
  its cap, strongest at the cap's front foot, where the LED sits; the top bar's
  seven blocks from the slots the layout's `bar` lists, left to right, shining
  through the bar's printed marks and the CORSAIR letters (which have no light
  of their own); the deck's twelve keys from `deck-keys` by its 3 × 4 row-major
  `grid`; its two dial rings from `deck-rings`, four LEDs a dial at the top,
  left, bottom and right, the order confirmed by eye on real rings. It reads as
  lit only when the layout names at least one key drawn here, so "in the view"
  in the list means lit by it. The legends, Corsair's words and signs off its
  picture, are printed by the page on a canvas of its own (`printLegends` in
  `case-view.js`) from shapes the module makes: Corsair's keycap lettering drawn
  as lines and shapes, no font. Each legend's size, place and letter shapes are
  measured on Corsair's top view and laid back over it (overlap 0.88 on
  average); the caps' tops are fitted to the same picture; the FN layer's icons
  are printed on the caps' fronts in white, unlit, as reviews' photos show them;
  the bar's print is traced off the picture (its left half, mirrored) and the
  CORSAIR letters are Corsair's round wordmark. The module has no page. A deck
  key shows the app's own picture of it when the stream's `deck` event carries
  one (a small still, sent when it changes), over the colour `deck-keys`
  carries, which shows where there is no picture; the deck's screen shows the
  app's own picture of it from `deck-screen`, about once a second, and is dark
  without one ([VIEWER.md](VIEWER.md), "The drawn deck's pictures", has what
  may travel and what never may). On its onboard lighting the keyboard is dark,
  like the mouse. The deck's keys are clear, soft caps over its screen, so they
  are drawn as raised, domed, glossy cushions: a little elevated and plush, like
  gel, never flat-topped. It shows the stream's lights and nothing else; the
  page never listens to typing for it ([VIEWER.md](VIEWER.md), "How the 3D
  page looks", has the rules for keystrokes). Its card's description
  (`KEYBOARD_INFO`) is factual; the card says whether the PC sees the keyboard's
  own USB hub (`1b1c:2b19`, with the keyboard and the deck behind it) and which
  socket that hub is in (`keyboardStatus`). Its one braided cable
  (`setKeyboardCable`) runs from one of the two USB-C sockets low in the middle
  of its back (215 to 245 mm from its left end, give or take 10; which of the
  two is not known) to the socket its own USB hub is in; with no socket known it
  goes under the case. Corsair ships two braided cables and the PC sees one hub,
  so one is drawn. Its route, length and look are estimates.
- **The GALLEON 100 SD's palm rest** (`orchestratorgb/page/case-palm-rest.js`; on the shelf
  `palm-rest`), the magnetic cushioned rest Corsair lists in the box, 448 × 89
  × 21 mm: its plan traced from Corsair's and Elgato's top views at the
  keyboard's width (to about half a millimetre), its top's profile from a camera
  fitted to Elgato's angled render (about a millimetre); the plastic wedge under
  the cushion is seen in Elgato's renders, its heights are estimates. The page
  adds it to the keyboard's root against the front edge, so the Keyboard tab's
  box takes it in and a tap on it opens the keyboard's card; it has no lights.
- **The LG UltraGear evo GX9 39GX950B monitor** (`orchestratorgb/page/case-monitor.js`; on
  the shelf `monitor`), a 39-inch curved 5K2K OLED, traced from LG's own front,
  side, back and port views, its manual and two reviews: drawings here are exact
  copies from diagrams and pictures of the real thing. The sources and scales
  are in the module's header. Each of LG's views is laid over the model drawn
  from a camera fitted to it: the port bay is open from the seam down with its
  sockets under a lip, as reviews' photos of real units show (LG's back and side
  renders draw it closed); the cable hole is 63 × 21 mm, 136 mm up; the column's
  back is curved and its corners rounded; the glass's edge is black; the light
  bar is drawn as the real unlit light guide, pale and ribbed, never lit; LG's
  marks are drawn (the UG mark, the dotted UltraGear down the column, LG's logo,
  the foot's print), and the VESA plate, the stand's release knob, the joystick,
  the Dual-Mode button and the speaker and lock slots. Its height (the middle of
  the stand's travel) and its tilt are estimates. LG's spec sheet gives 322.8 mm
  of depth with the stand; LG's own side, top and front views and a review's
  measurement all show a 248 mm foot, so 248 is drawn (`drawnDepth`). Its rear
  light is not drawn lit. The page never sees the real screen. The stream's
  `screen` event says only whether the monitor is lit, whether the screen saver
  runs and its theme: the glass is black while the monitor sleeps, a soft plain
  glow while it is lit, and a basic copy of the theme's screen saver while that
  plays (`case-screen.js` and one small shader a theme, the real scene at very
  low settings, 384 × 162, at most 30 pictures a second and only while it
  shows). Its DisplayPort cable runs to the graphics card socket the stream's
  `display` event names, where that opening is mapped; otherwise under the case.
  Tapping it opens a card with its figures (`MONITOR_INFO.stats`), whether it is
  asleep, on or playing the screen saver, and the card socket it is in
  (`MONITOR_INFO`, `monitorStatus`). What its glass shows has rules of its own:
  [VIEWER.md](VIEWER.md), "The drawn monitor's glass and socket".

A mapped PC:

- **A mapped PC, drawn one way, whoever it is** (`orchestratorgb/page/case-second-pc.js`,
  `createMappedPC`). One function draws a mapped PC wherever it stands: a slave
  whose map this PC holds, beside the desk (the drawing `second-pc`,
  `createSecondPC`), and the PC the page runs on, in the main place, where a
  part that brings devices onto its own map brings it, however each is plugged
  in (`icue-link-hub` or `it8297-fans`, `parts.MAPPED`; the drawing `own-pc`,
  `createOwnPC`). Where the map
  names `7000d` the case is the Corsair 7000D AIRFLOW (`case-7000d.js`): for a
  slave with what this PC's build names for it (`second-pc` in
  `orchestratorgb/pc/build.py`: the HX1200i SHIFT in its bay, `case-psu-hx1200i.js`, and
  the parts `createSecondPC` builds into it), each by its module above and
  each in its own guard ([VIEWER.md](VIEWER.md), "The drawn slave");
  for this PC the case alone. For any other case name it is the plain box, in the same spot and
  the same way round. Its fans stand where its map puts them
  (`case-second-fans.js`, from the stream's `machines` event), and while that PC
  follows the beat its fans, its cooler and its card are lit as it lights them
  (`case-second-lights.js`); its cooler's screen shows the frame the real one
  shows (`case-second-screen.js`; [VIEWER.md](VIEWER.md), "The drawn cooler's
  screen"). A slave's spot is
  worked out from named numbers, never typed in (`SECOND_PC_POSE`); the numbers
  to nudge are this PC's, in its build: `eyes` and `second-pc` of its
  `distances` (`EYE_DISTANCE` and `SECOND_PC_GAP`). The key light's
  shadow map does not reach that far out (it covers the case in the page's main
  place, and taking both in would make that case's shadows 2.25 times
  coarser), so a slave stands on the same soft contact shadow as that case; it
  is in the floor's mirror except its top; it is not in the baked occlusion or
  the spill, whose volumes end at that case. Tapping it opens a card that says
  what stands and what is lit (`SECOND_PC_INFO`, `secondPcStatus`), with a line
  that is this PC's own to say, its build's `about` for the slave; for this PC,
  `ownPcStatus` says in words what stands there and why. A drawn slave has two
  tabs of its own and stands whole in the Desk tab.

## Themes and looks

A theme is a name the deck's theme page and the API choose: `ember`, `beads` or
`firefly`. Its looks are the modules that paint each device in it. The rules
every look keeps, and what each new look is, are in [THEMES.md](THEMES.md).

- **Ember**, **Beads** and **Firefly**, each with:
  - its kept look: the engine's scene of the theme's name (`anims.SCENES`, from
    `themes/ember/kept.py`, `themes/beads/kept.py` and `themes/firefly/kept.py` over the classes in
    `anims.py`), which paints the twelve fans' stage and every device the
    engine lights;
  - its new look for the whole setup, in `orchestratorgb/themes/ember/look.py`,
    `orchestratorgb/themes/beads/look.py` and `orchestratorgb/themes/firefly/look.py`: `Look`, the theme on a
    mapped machine (`orchestratorgb/themes/rig.py`'s top is the contract), and `Scene`, the
    theme on a PC with `twelve-fans`. The new look is on trial beside the kept
    one (`python3 -m orchestratorgb.themes.rig` says which show here), and a new look that
    fails gives way to the kept one in that same frame (`engine.Guarded`);
  - its keyboard (geometry in `orchestratorgb/themes/kb_looks.py`, each scene paints through its
    `render_kb`), the board's three fades (`board.LOOKS` or a trial's own colours), its
    picture on its deck key (`orchestratorgb/themes/<theme>/deck_key.py`), its wallpaper for the deck's whole
    glass (`orchestratorgb/themes/<theme>/deck_wallpaper.py`), its screen saver scene and its cooler
    screen's pictures (below).
  - On Firefly's trial the keyboard holds the near meadow, with the sky
    along the bar and the crescent at the logo. The two light towers wash
    the wall in broad bands of sky while the feet answer the groves.
    `render_case` paints the sticks and the visible end of the strip at
    show time. The independent fireflies on the board belong to the kept
    look. In the trial, three steady tints swell 1.2 seconds apart on the
    chip. Each rises and falls for 1.6 seconds each way with 0.4 seconds
    held at the crest. The floor of 72 still needs to be judged by eye.
    The wallpaper trial is `firefly_next`, beside the deck's usual scene
    ([comparing them](SCREENSAVER.md#reworking-a-scene)).
- **The plain picture** (`orchestratorgb/link/follow.py`): what a mapped machine shows for a
  theme with no Look, and for a frame a Look cannot give, each row of lights (a
  hub's, the chain on a plug's) from first to last; never dark. The brightness, the fade between
  themes, Time Warp's colour and its hold on the theme's picture are
  `follow.py`'s for every look.
- **The engine's other scenes** (`anims.SCENES`, each a class in `anims.py`
  whose docstring says what it is, chosen by name through `PUT /v1/controls`):
  `theme`, `candydrip`, `syrup`, `lavalamp`, `cycle`, `droplets`, `vortex`,
  `timewarp`, `identify` (a check of the twelve fans' map: each fan its own
  hue) and `fade` (the static fade, a sanity check).

## The deck's pages

The Stream Deck built into the GALLEON 100 SD has twelve keys, three across and
four down, numbered from 0 at the top left, two dials and a screen.

- **The main page** (`orchestratorgb/devices/deck/controls.py`; its pictures `orchestratorgb/devices/deck/deck_icons.py`
  and `orchestratorgb/devices/deck/key_icons`): key 0 opens the number pad page; key 1 starts a
  dictation and opens the dictation page where the PC's config names a
  dictation service (`dictation`), and shows the theme's colours where it
  names none; key 2 puts the monitor to sleep
  (`orchestratorgb/devices/monitor.py`); keys 3, 4 and 5 open the apps the PC's config names
  (`launchers`, `orchestratorgb/devices/deck/shortcuts.py`); key 6 shows the theme the lights are on
  and opens the theme page; key 7 starts and stops the screen saver, and the deck wears its wallpaper page while that shows; key 8 opens
  the Time Warp page; keys 9, 10 and 11, the bottom row, are empty and show
  the theme's own key colours. The
  left dial is the main brightness and the right one the fans' speed
  ([DECK.md](DECK.md), "The fans' dial"); each theme paints the dials'
  rings. The screen shows the gauges (`orchestratorgb/devices/deck/gauges.py`): the brightness and
  the fans, and under FANS the intake and exhaust air temperatures from the
  fans' own sensors.
- **The theme page** (`orchestratorgb/devices/deck/theme_page.py`, `orchestratorgb/devices/deck/theme_menu.py`; its
  plain pictures `orchestratorgb/devices/deck/theme_keys.py`, each theme's own key `orchestratorgb/themes/<theme>/deck_key.py`):
  Back top middle, nine themes at a time under it, each chosen by its key,
  and an arrow each way in the top corners where there are more than nine.
  The themes it offers are `theme_menu.THEMES`: ember, beads and firefly
  ([DECK.md](DECK.md), "The deck's theme page", has what holds;
  [ADDING.md](ADDING.md), "A theme", how one is added to it).
- **The number pad page** (`orchestratorgb/devices/deck/numpad.py`; its pictures `orchestratorgb/devices/deck/pad_keys.py`, each theme's in `orchestratorgb/themes/<theme>/pad_keys.py`, and for a theme of a PC's own that brings none, made there from its two colours):
  a number pad's three columns, 7 8 9, 4 5 6, 1 2 3, then Back, 0 and the full
  stop. It types through a helper outside the app, installed by the owner
  (`deploy/numpad/rgb_numpad.py`, `deploy/install-numpad.sh`), which types 0 to
  9 and the full stop and nothing else ([DECK.md](DECK.md), "The deck's
  number pad", has what holds).
- **The dictation page** (`orchestratorgb/devices/deck/dictation.py`; its pictures
  `orchestratorgb/devices/deck/dictation_art.py`; how its picture reaches the deck
  `orchestratorgb/devices/deck/panel.py`): the whole glass, the screen and the keys
  as one picture, moving to the voice for as long as a dictation service of
  the PC's own listens to the microphone; Back, bottom left, stops it. The
  app is told how loud the voice is and nothing else, and nothing outside
  the deck's glass is told anything ([DECK.md](DECK.md), "The deck's
  dictation page", has what holds; `python3 tools/talkview.py` draws it off
  the hardware).
- **The wallpaper page** (`orchestratorgb/devices/deck/wallpaper.py`; its pictures each
  theme's own, `orchestratorgb/themes/<theme>/deck_wallpaper.py`): the whole glass,
  the screen and the keys as one picture of the theme, for as long as the
  screen saver shows on the monitor. Back, bottom left, ends both, and so
  does a press where the screen saver's key is under the picture. A press of
  the right knob puts the lights on the next theme and of the left on the one
  before, and no knob sets a fan there
  ([DECK.md](DECK.md), "The deck's wallpaper page", has what holds;
  `python3 tools/wallview.py` draws it off the hardware).
- **The Time Warp page** (`orchestratorgb/devices/deck/warp_page.py`, `orchestratorgb/devices/deck/warp_menu.py`; its
  pictures `orchestratorgb/devices/deck/warp_keys.py`; on the fans `orchestratorgb/engine/fanhold.py`; the RAM and
  the board in the picked colour `orchestratorgb/engine/warp_match.py`): Back, Off and the
  theme's picture down the middle, nine colours round them; every fan is held in
  Time Warp in the colour picked or on the theme's picture
  ([TIMEWARP.md](TIMEWARP.md)).
- **Tornado Mode's show** (`orchestratorgb/devices/deck/tornado.py`, `orchestratorgb/devices/deck/tornado_show.py`): the
  deck's easter egg, its keys, rings and screen while it arms, takes its launch
  code and blows ([DECK.md](DECK.md), "Tornado Mode").

## The screen saver's scenes

Each is a live picture drawn by the graphics card at the monitor's own pixels
and rate, in HDR: a theme's in its folder (`orchestratorgb/themes/<theme>/screensaver/`), the others
under `orchestratorgb/screensaver/scenes`;
[docs/SCREENSAVER.md](SCREENSAVER.md) says how one is
written, and what holds for whoever changes one.

- **`ember`**, **`beads`** and **`firefly`**: the three themes' scenes, made for
  5120 × 2160 at 165 frames a second on a monitor that reports a 604-nit peak.
  Each has a copy for the drawn monitor's glass (`case-screen-ember.js`,
  `case-screen-beads.js`, `case-screen-firefly.js`): the real scene turned all
  the way down, ported from its shaders.
- **`example`**: a worked example, not a theme: a dark field, motes that drift
  on a flow and leave fading trails, and one slow light; the scenes started from
  it.
- **`hdrcheck`**: not a theme: a check of the monitor's highlights, white discs
  each told to be a given number of times the desktop's white.

## The cooler screen's pictures

Pictures for a TITAN's round screen (480 by 480; the driver
`orchestratorgb/devices/coolerscreen.py`), each its theme's own idea: both PCs hold them, by git,
in `orchestratorgb/themes/<theme>/cooler_pictures/`, and one function picks the frame on both
(`rig.screen_frame`; [VIEWER.md](VIEWER.md), "The drawn cooler's screen", has
what holds). Each theme's pictures are drawn by its own tool in `tools/`, and
its picker is `orchestratorgb/themes/<theme>/cooler_screen.py`.

- **Ember** (`themes/ember/cooler_screen.py`; `tools/cooler_screen_ember.py`): about 2,800
  embers fly as one flock, like starlings, over the coals' glow, faster on each
  breath. A few seconds before a roar the flock draws into a white-hot knot, and
  it bursts as the roar reaches the cooler's own lights; flames leap while the
  case roars; the flock gathers again. Chosen, the screen opens on that knot
  when no roar is near.
- **Beads** (`themes/beads/cooler_screen.py`; `tools/cooler_screen_beads.py`): the ring
  round the screen is a bubble wand and the screen its soap film, in the theme's
  fade. A drop falls into it when the lights' drop strikes the cooler, in its
  colour, runs down the rim and hangs as a glossy bead that lets go with the
  lights' bead; nothing comes on a slot that rests. The heavy drop stills the
  film and dims it to 42 % (never dark: a point is made by dimming), its light
  in the swelling bead, and a fresh film is drawn up as it lands.
- **Firefly** (`themes/firefly/cooler_screen.py`; `tools/cooler_screen_firefly.py`): the
  wallpaper's own crescent, drawn by the wallpaper's own moon code, big and
  still, without the wandering that spares an OLED: this screen is an LCD.
  Changed for this glass and said so: the unlit side is the night's deepest
  blue, since black on an LCD is a grey glow, and the glow round the crescent is
  stronger. The lights' clouds and veils cross it in step with
  `firefly.look.cloud`; thin wisps of its own pass between them; a shooting star
  crosses when the lights' one falls on that tower.

## Not spoken to at all

- No program of a hardware maker is needed, and none is driven.
- OpenRGB is not part of this project and must not run beside it
  ([HARDWARE.md](HARDWARE.md), "Ownership and timing").
- The mouse's buttons and keys of any kind: the project remaps no input and
  never reads what is typed.
- Any part not named on this page.
