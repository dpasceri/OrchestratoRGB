# Adding a part nobody has added

For an agent whose person has a part this project does not know: a device it
does not light, a fan or a cooler its hub file has never met, fans on a plug
it does not drive yet, a case nobody has drawn, a thing the 3D page cannot
stand on the desk, a theme with no look for a mapped PC. Until someone adds
it, that part is not lit and not drawn, and the rest of the PC works without
it ([SETUP.md](../SETUP.md)).

**The list.** `orchestratorgb/devices/known.py` holds every device the project knows by
name, each with its USB ids and marked `added` (the app drives it) or `not
yet` (the app knows what it is and sends it nothing). `python3 -m
orchestratorgb.devices.known` prints it kind by kind, and `python3 -m orchestratorgb.pc.found` names
each `not yet` device it sees plugged into this PC.

**Three places, kept apart.** A module is code in the checkout: a driver, a
drawing, a kind of fan or of case, a look. One that is not there is made in
the person's own checkout of the project, under its checks, and is worth
offering back from there; `python3 -m orchestratorgb.modules` lists the ones there
are. How one PC is put together of them is that PC's `build.json`, beside
its config in the PC's own folder (`orchestratorgb/pc/build.py` says what it holds).
What was said, tried and seen on one PC is that PC's notes, in the folder
`python3 -m orchestratorgb.pc.notes` prints. No code goes into the PC's folder, and
nothing true of one PC alone goes into the code.

What this project hands on is instructions for an agent, and with them what
took long to work out: how to talk to each part, how the engine lights it and
how each one is drawn. This page is where that lies and how it was come by.
It is short on purpose: each file named here says the rest at its own top.

## Two rules above all

1. **A write to a device nobody has heard is tried with the person looking,
   and with a way back.** Before the first byte goes out, know how the device
   returns to its own lighting (a hand-back command, a replug, a power-off),
   say it to the person, and send the smallest thing: one plain colour, a few
   seconds, then the hand-back. Refuse rather than fight: if another program
   drives the device, stop.
2. **Which light is which is what a person sees.** How many lights a device
   has, their order, a fan's turn, which way it blows: each is the person's
   word on a test frame. Leave the test frame up until they answer. Ask for a
   photo when the question is where or which way. Where a thing stands on the
   desk is their plain words, checked on the picture ("A drawing of a part",
   below). Write "seen" only for what they checked; their words and the day
   belong in that PC's notes, not in a page ([AGENTS.md](../AGENTS.md), "What
   goes in the repository, and what stays on the PC").

Fans and pumps never go to zero. What keeps a PC safe stays code with its
checks, and is not this page's to loosen: the keyboard's typing interface
(`deploy/99-rgb-app.rules`) and the line between PCs.

## A device on the list as `not yet`

For a device that `python3 -m orchestratorgb.pc.found` named in a line ending
"docs/ADDING.md says how it is added", or whose row `python3 -m orchestratorgb.devices.known`
prints as `not yet`. Nobody who built the project owns one, so nothing was
written for it ahead of time: a device the project knows has either its
driver or these instructions. These are the instructions, in
order; each step needs only the ones before it.

1. **Find its row** in `python3 -m orchestratorgb.devices.known`. It gives the device's name,
   its USB ids and, as its last word, a folder. A device that works through a
   wireless receiver has a row for the receiver, which is what `/sys` shows,
   and a row of its own with no USB ids that names the receiver's folder: both
   folders are read then. A device that also has a cable is simpler to add on
   its cable first.
2. **Say to the person what this takes from them:** looking at the lights and
   saying what they see, a yes before the first write, and one command with
   `sudo` that they run themselves.
3. **Read how the device is spoken to.** The row's folder is in OpenLinkHub's
   public source, <https://github.com/jurkovic-nikola/OpenLinkHub>, at the tag
   `0.9.0`, under `src/devices/`. The list was read from that version; a newer
   one may differ. Read it and send nothing. Take from it:
   - which USB interface takes commands (the number beside the device's
     product id in `src/devices/devices.go`);
   - the report that puts the lights in the PC's hands, and the one that
     hands them back to the device's own lighting;
   - the report that carries the colours: its length, its first bytes, how
     many lights it holds and the order of the colours in it;
   - what has to be sent again for the device to stay lit from the PC, and
     how often;
   - for a hub, a cooler or a power supply: how a fan's or a pump's speed is
     set, and how speeds and temperatures are read.

   **Never take** ([AGENTS.md](../AGENTS.md), "One project": "Lights and
   cooling, never keys"):
   - anything that reads or sets a key, a button, a macro or a remap. The app
     has no way to a keystroke and gets none;
   - anything else of the device's own way of working: a mouse's DPI steps, a
     headset's sidetone, a polling rate. They stay as the device has them;
   - anything saved into the device's own memory: a profile, a "save to
     device", firmware. What the app sends lasts until the hand-back.

   **If the device cannot be lit from the PC without the PC also handling its
   buttons, write no driver.** Tell the person what you found and put it in the
   row's `note`; what becomes of that device's lights is theirs to decide. The
   NIGHTSWORD RGB mouse is the one found so far: it is
   lit, and the buttons the PC would have to handle rest while it is
   ([HARDWARE.md](HARDWARE.md), "The mouse, lit by the app itself"). That is
   the person's decision, made knowing which buttons; it is never the agent's.

   This page and the list name OpenLinkHub only as the place where a `not
   yet` device's protocol can be read. Everywhere else the project thanks
   other people's work in [THANKS.md](../THANKS.md) alone: add the device to
   what was learned from OpenLinkHub there, in the same change.
4. **Look at the device on this PC, touching nothing.** Under `/sys`: the
   device with the row's `idVendor` and `idProduct` in
   `/sys/bus/usb/devices/`, the `bInterfaceNumber` of each of its interfaces
   there and, for each of its nodes, how
   `/sys/class/hidraw/hidraw*/device/report_descriptor` starts. An interface
   for lighting commands starts with a maker's own page (06 xx FF); a mouse,
   a keyboard or a media control starts 05. Hold that against what the source
   says.
5. **Write the one file that speaks to it, `orchestratorgb/devices/<device>.py`, with its
   tests first.** Read two as the pattern: `orchestratorgb/devices/mm700.py`, which has every
   guard, and `orchestratorgb/devices/st100.py`, the smallest, written before the guards
   were the rule. A new file has mm700.py's shape:
   - the device is found in `/sys` by its two USB ids and the interface's
     number, never by a node's name, which changes between starts;
   - it is opened as narrowly as can be: the one interface that takes
     lighting commands, for writing alone where nothing has to be read, and
     only if it describes itself as a maker's own page. An interface the PC
     types or points through is never opened;
   - it refuses rather than fights: where another program holds the device
     or will (`linkhub.LinuxDoor.held`), nothing is opened and the reason is
     said. Once open, the node is locked, so that two programs of this
     project never light one device;
   - `send(payload)` takes three bytes a light, in the device's own order of
     lights;
   - `close(restore)` hands the device back to its own lighting when
     `restore` is true;
   - a stale handle never writes to another device: the open node's own
     device number is held against what `/sys` says of that name, and before
     every report the device's plug-in is looked at (its `devnum` changes on
     every re-plug);
   - run as a command, the file says what the PC says of the device and
     opens nothing, and with `show` it lights the device for some seconds
     and hands it back, as `python3 -m orchestratorgb.devices.mm700` does for the pad.

   The tests stand up a made-up device in a folder of their own
   (`tests/test_mm700.py`, `MadeUpPC`: a made-up `/sys`, `/dev` and `/proc`),
   so every byte the file would send is known before a real device gets one.
6. **Give it its place in the app.** The first row of the table under "Where
   each kind of thing goes" names every file: the part on the shelf, named by
   its product as the others are (`orchestratorgb/devices/parts.py`, after the
   last part that brings lights), how it is
   found (`USB` in `orchestratorgb/pc/found.py`), its worker in the engine, the
   description of its lights, and a fake of it for the whole-app check.
7. **Add the one line for its node** to `deploy/99-rgb-app.rules`: the app's
   group may write the one interface, and nothing else of the device is
   named. The mousepad's line there is the pattern:

       SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1b1c", ATTRS{idProduct}=="1bc9", ENV{ID_USB_INTERFACE_NUM}=="01", GROUP="@GROUP@", MODE="0620"

   **The person installs it**, with `sudo bash deploy/install-hardware.sh
   "$USER"` from the checkout. An agent never runs `sudo` and never puts a
   rule file in place: hand the person the command, wait, then check that
   the node's group and mode are the rule's.
8. **Run the checks:** `python3 tools/verify/check.py --jobs 6`, and what the
   `verify` skill asks of a change to a driver.
9. **The first real try, with the person looking**, by the two rules above.
   Before the first byte, say how the device gets back to its own lighting.
   Then one light at a time in a named colour ("a bright red over dim white"
   is how the stand's and the pad's lights were confirmed). The person says
   which light they see; the frame stays up until they answer, and a photo
   settles where a light is. Then the hand-back, and the person says the
   device's own lighting is back. Write "seen" only for what they said. What
   is true of every unit of the part goes into the pages; the person's
   words, the day and what was seen on their PC go into that PC's notes, in
   the folder `python3 -m orchestratorgb.pc.notes` prints ([AGENTS.md](../AGENTS.md),
   "What goes in the repository, and what stays on the PC").
10. **Tick the row over.** In `orchestratorgb/devices/known.py` the row gets the part's name
    after its folder, as the rows that are `added` have theirs, and
    `tests/test_known.py` holds that the name is a real part. From then on
    `python3 -m orchestratorgb.pc.found` finds the part and no longer names the device
    as not added. The device gets its row in [PARTS.md](PARTS.md), with what
    was seen and what was only read.

## Devices on a plug the project does not drive yet

Fans, or any lit device that stands on the map, on a plug no file here speaks
to: another maker's board light chip, say. However a device is plugged in, it
is a device of the PC's own map like any other: named, placed on the mapper's
page, drawn on the 3D page and lit by the themes' looks by the same code. What
a new plug brings is how its devices come onto the map and how their frames
reach them. The fans on the second plug of the board's light chip are the
pattern (`orchestratorgb/devices/plug_fans.py`, whose top says it whole). The
device the plug is on is spoken to first: by its driver where it has one
(`orchestratorgb/devices/it8297.py` for that chip), else by the steps above and
the two rules.

1. **The part**: a name on the shelf, by its product, with no lights of its
   own there (the map's lights are none of the shelf's), and the same name in
   `parts.MAPPED` (`orchestratorgb/devices/parts.py`). Whatever asks whether a
   PC has devices on its own map asks `parts.mapped()`: the app starts the
   keeper by it, and the API's `own`, the mapper's page, the 3D page's own PC
   and `tools/twin.py` show that map.
2. **What is on the plug.** A hub says it; a board's plug says nothing, so the
   person does, in a word of the PC's config checked as `ram` is (`chain` in
   `orchestratorgb/pc/config.py`), and the look gives the part a `your word`
   line (`orchestratorgb/pc/found.py`). The devices are then rows of (name,
   kind, lights), in the order their lights are sent (`plug_fans.rows`): a name
   is four hex digits for the plug, a dash and the device's number along it
   (`8297-1`; `machine.NAME`), four that no other row of that PC has, since the
   3D page finds a row by them (`fan_map.lights_plan`).
3. **The keeper's row** (`orchestratorgb/engine/keeper.py`, "Fans on a plug of
   the board's light chip"): the devices are one more row, lit by the call a
   hub's row is lit from, on a thread of its own (`plug_feed`), with the map's
   test pictures (`plug_test`), written into `found.json` after the hubs'
   devices (`say_found`) and named in `beside`, so that a keeper with no hub
   goes on for them. `orchestratorgb/engine/app.py` hands the row in. The
   graphics card's row is the other pattern (`cardlights.MAP_ROW`,
   `card_feed`): a device the keeper opens itself.
4. **One holder for the device.** Where a worker of the app already holds the
   device the plug is on, as `case_strip.run` holds the chip, the keeper never
   opens it: it leaves its newest frame (`plug_fans.Chain`), and that worker
   sends it in the gaps its own packets leave (`plug_fans.Sending`) and hands
   the plug back at its stop.
5. **A kind the map does not know** goes into `KINDS` in
   `orchestratorgb/map/kinds.py` with its rings (`PLAIN`, one ring of as many
   lights as the fan has, is the pattern), then into its drawing (`FAN_MODELS`
   in `orchestratorgb/page/case-fans.js`), the pages' words for a kind
   (`SECOND_FAN_KINDS` in `orchestratorgb/page/case-second-fans.js`,
   `MAPPED_DEVICE_WORDS` in `orchestratorgb/page/case-second-pc.js`, `KINDS`
   and `FANS` in `orchestratorgb/page/machine-map.js`) and the looks that pick
   fans by kind (`FAN_KINDS` in `orchestratorgb/themes/ember/look.py`;
   `RINGED` and `FAN_KINDS` in `orchestratorgb/themes/firefly/look.py`).
6. **The checks**: tests against a made-up device (`tests/test_plug_fans.py`),
   a made-up PC for the whole-app check (`plug` in `tools/verify/fakes.py`) and
   a walk (`python3 tools/walk/pc.py PCFOLDER --make --plug`,
   [WALK.md](WALK.md)). Then the first real write, by the two rules: one plain
   colour and the hand-back first, then the split picture on each device.

## A case

A person says which case their PC is in, and where the project does not have
that case yet, their agent makes it from the two that are there.
`python3 -m orchestratorgb.map.machine cases` lists the ones it has. A case is two
things, and the first alone is enough for the map and the lights.

**1. Its places for a fan**, in `CASES` in `orchestratorgb/map/kinds.py`, with a line of
words for it in `ABOUT` beside it.

- A place is where the middle of a fan sits, in millimetres, and which way is
  out of the case there: +X toward the case's front, +Y up, +Z toward its
  glass side, and the origin on the floor under the case's middle.
- A place's name says its side and its turn on that side, the same in every
  case (`SIDES`, in that file): `front-1` is the top one at the front,
  `top-1` the one nearest the front on the top, and so on for `rear`,
  `bottom`, `glass` and `tray`; `cpu` and `cpu-cap` are a cooler's head and
  its screen cap.
- The numbers come from the maker's own table or drawing of the case (its
  outer size, where each fan mount is), or from a ruler with the person at
  the PC. The comment over the entry says which, and what is an estimate.
- The same table says which fan sizes each place takes (120, 140 or 200 mm).
  A place has no word for that yet: the comment over the entry says it, and
  where the case needs more, fit the tool to it.
- The patterns are the two entries there: one written from a maker's table,
  and `plain`, a box of rows on one step.
- Where another PC leads this one, the entry goes into both PCs' checkouts: a
  master places a slave's lights by the places it has itself for the case
  the slave's map names (`orchestratorgb/themes/rig.py`), and a case it does not have gets
  none there.

With the entry in, `python3 -m orchestratorgb.map.machine case NAME` sets it and
`python3 -m orchestratorgb.map.machine places` shows it, and from then on the map, the
themes' looks and the mapper's page have each fan at its real place in that
case. Until the case also has a drawing, the pages stand the PC in the plain
box: the mapper's page with its rings at the case's own places, in or out of
the box, and the 3D page with each fan on its side and in its turn.

**2. Its drawing**, `orchestratorgb/page/case-<name>.js`, made as any drawing is (below),
with the same places as `orchestratorgb/map/kinds.py` has (`tests/test_machine.py` holds
the plain case's two alike; a new case gets the same short test).

- `orchestratorgb/page/case-plain.js` is the smallest pattern: a frame, a pane and holed
  sides from one size and rows of places. For most towers a copy of it with
  the case's own size and places is most of the work.
- `orchestratorgb/page/case-7000d.js` is a traced one: its top says what is traced from
  the maker's pictures and what is an estimate.
- The mapper's page has a table of the cases it has a drawing of: `CASES` in
  `orchestratorgb/page/machine-map.js`. A new drawing is a line there.
- The 3D page stands a mapped PC in one drawn case or in the plain box
  (`secondCaseDrawing`, `SECOND_PC_TABS` and `createMappedPC` in
  `orchestratorgb/page/case-second-pc.js`). A further drawn case there is a change to that
  code, not a line in a table: read the file's top first, and draw every tab
  old against new when it is done (`python3 tools/verify/page.py compare`).

## A theme

Three themes are there. A person may want one changed, or more of them, and
nothing limits how many.

- **Whoever designs one sees the whole picture first**, and checks its own
  work by pictures ([AGENTS.md](../AGENTS.md), "The lights and the engine"):
  `python3 tools/twin.py map` is the map asked fresh, with where the 3D page
  draws each light, the things on the desk too (it starts a headless browser
  to read the page, as `look` does), and
  `python3 tools/twin.py look` is the drawn PC to paint on, which gives
  pictures back and changes no real light. Then the person sees it on the
  real PC and says what they see.
- **Its look for a mapped PC** is `orchestratorgb/themes/<theme>/look.py`: a class `Look`,
  handed every light with its place in that PC's map (the table below; the
  top of `orchestratorgb/themes/rig.py` is the whole agreement). Its name goes into `THEMES`
  in `orchestratorgb/themes/rig.py`: only a name in that table is ever loaded. Where PCs
  keep time together, each PC's checkout has the file and the name.
- **Its scene for the lights the engine paints itself** is a class in
  `SCENES` in `orchestratorgb/themes/anims.py`, which the API picks by name.
- **Its folder**, `orchestratorgb/themes/<theme>/`, holds what is the theme's alone, each
  file named for its job as in the three that are there; it has an empty
  `__init__.py`, and `pyproject.toml` names it among the packages and its
  pictures as its data (`tests/test_packaging.py` says what is missing).
- **What else shows a theme** keeps the theme's name in a list of its own:
  the deck's key pictures, the keyboard's looks, the backdrops, the screen
  saver's scenes, a cooler screen's pictures ([PARTS.md](PARTS.md), "Themes
  and looks"). A new theme is in as many of them as the person wants it
  shown on.

## A drawing of a part

A drawing is a module like a driver, and is made the same way: in the
person's own checkout, under the checks. Each part the project has not drawn
is drawn as a file of its own, so the next person with that part has it too
([SETUP.md](../SETUP.md), step 7).

- **Its file** is `orchestratorgb/page/case-<thing>.js`: geometry alone, no page, network
  or device, in the page's millimetres (+X toward the case's front, +Y up, +Z
  toward its glass) or in a frame of its own that its top names. It is traced
  from its maker's own pictures and drawings (below, "A drawing is traced,
  not imagined"), and its top comment says what is traced from what and what
  is an estimate. It gives what the drawings beside it give:
  `orchestratorgb/page/case-antenna.js` gives its builder (`createCaseAntenna`), its size
  (`ANTENNA_DIMENSIONS`), where it stands (`ANTENNA_POSE`) and its card
  (`ANTENNA_INFO`, and `antennaStatus` for what the card says of it now); a
  lit thing also paints its lights from the stream (`paintCaseStand` in
  `orchestratorgb/page/case-stand.js`) and says where on it each light shows
  (`standLightSpots` there, gathered by `lightPlaces` in
  `orchestratorgb/page/case-lights.js`): that is where
  `python3 tools/twin.py map` reads its lights' spots.
- **Its name** goes on the shelf of drawings, `orchestratorgb/page/drawings.py`: in
  `BROUGHT` where a part brings it, in `SHELF` with what it `needs` where the
  app lights nothing of it. The page's own files take the same name, as
  [AGENTS.md](../AGENTS.md), "Anyone's PC: what the app knows for sure, and
  what a person says", lists them, each in its own guard: a drawing that
  cannot be built is left out and the rest of the page stands
  ([AGENTS.md](../AGENTS.md), "New hardware must never break the view").
- **Where it stands is the build's, never the drawing's.** A thing on the
  desk takes its spot and its turn from the PC's build (`ANTENNA_POSE` is the
  build's `poses` for the antenna), or has them worked out from another
  thing's and the build's `distances`; which card a slot holds is the build's
  `cards`. A new spot is a new name in a part of the build: `orchestratorgb/pc/build.py`
  says what each name is, `orchestratorgb/pc/sample-build.json` has a value for each,
  and `orchestratorgb/page/case-build.js` is the page's copy of the sample, as
  `fan_map.build_module` writes it.
- **A thing on the desk is drawn from the person's words** ("the stand is
  left of the case"): you place it, they check the picture, and the spots of
  its lights are read off the drawing (`python3 tools/twin.py map`). Where it
  stands goes into their PC's `build.json` ([SETUP.md](../SETUP.md), step 7).
- **Its entry** goes into [PARTS.md](PARTS.md): what it is, its file, what it
  is traced from, what is an estimate and how it is lit. A maker's name or
  mark on it goes into [MARKS.md](MARKS.md).

## How the parts on the shelf were learned

- **Read first, send nothing.** What the PC itself says of the device (its
  USB ids and interfaces, under `/sys`), and what another project's source
  says of its messages. Whoever's work was read is thanked in
  [THANKS.md](../THANKS.md), in the same change, and nowhere else.
- **Listen before speaking.** The hub's messages were first heard while its
  maker's program drove it ([windows/hub.md](windows/hub.md), "What is known
  before a single byte is sent"). That page is the fullest record of one
  device learned from nothing: read, then built against a made-up hub, then
  the real hubs, one question at a time.
- **Build against a made-up device.** The one file that speaks to the device
  is written with its tests first, so every byte it would send is known
  before a real device gets one (`tests/test_linkhub.py`, `MadeUpHub`: its
  top says which replies were heard and which are built).
- **Then the real one, with the person looking.** The fans' channels were
  found by lighting one fan red at a time. The headset stand's nine lights
  were confirmed one by one, "a bright red over dim white"
  (`orchestratorgb/devices/st100.py`). The keyboard's frame was settled by photos of test
  frames.
- **A drawing is traced, not imagined.** Each model is traced from its
  maker's own pictures and drawings, laid over them through a fitted camera,
  and then checked again by an agent that had only the pictures and flagged
  the differences. A maker's product picture is not flat: it is taken from a
  meter away, so a part set back shows smaller. Each model's top comment says
  what is traced and what is an estimate (`orchestratorgb/page/case-7000d.js`).
- **Each line says how sure it is**: seen, measured, or built from a reading
  ([PARTS.md](PARTS.md) has the words). A part built from a reading is said
  to be that, until a person has seen it.

## Where each kind of thing goes

| The thing | Where it goes | Read as the pattern | What the checks ask |
| --- | --- | --- | --- |
| A device the app lights | The one file that speaks to it, `orchestratorgb/devices/<device>.py`: find it, open it, `send(payload)`, `close(restore)`. Its name (its product's, as `mm700-rgb`), lights and one-line description on the shelf, `orchestratorgb/devices/parts.py`, after the last part that brings lights. How it is found without touching it, in `orchestratorgb/pc/found.py`. Its place in the engine (`engine.Peripheral`) and its lights' description (`orchestratorgb/map/lighting_layout.py`). On Linux a line for its node in `deploy/99-rgb-app.rules`. | `orchestratorgb/devices/st100.py`, the smallest: software mode, nine colours, back to its own lighting | `tests/test_parts.py` and `tests/test_found.py` hold the shelf and the finding. `tests/test_loads_anywhere.py`: the file loads on a PC without the device, and on Windows. The whole app on fake devices needs a fake of it in `tools/verify/fakes.py`, in a commit of its own before the device's. `python3 tools/verify/regress.py` holds the bytes a driver sends. A row in [PARTS.md](PARTS.md) |
| A kind of fan, cooler or pump on a hub | What the hub calls it, its lights and whether it is a pump: `KINDS` in `orchestratorgb/devices/linkhub.py`. Its rings of lights for the map: `KINDS` and `OF_HUB` in `orchestratorgb/map/kinds.py` | `qx` in `orchestratorgb/map/kinds.py`, which is seen; `rx` there, which says what nobody has seen | `tests/test_linkhub.py`, `tests/test_machine.py`. A pump keeps its floor: an unknown model of a known kind is taken for that kind "so that a pump is never missed" |
| Devices on a plug the project does not drive yet ("Devices on a plug the project does not drive yet", above) | The part, on the shelf and in `parts.MAPPED` (`orchestratorgb/devices/parts.py`). The devices as the map's rows, from what the plug says or from a word of the config (`orchestratorgb/pc/config.py`). One more row of the keeper's (`orchestratorgb/engine/keeper.py`), handed in by `orchestratorgb/engine/app.py`, its frames sent by the device's one holder. A kind the map does not know, in `KINDS` in `orchestratorgb/map/kinds.py` | `orchestratorgb/devices/plug_fans.py` and the plug's row in the keeper; the graphics card's row (`cardlights.MAP_ROW`) for a device the keeper opens itself; `PLAIN` in `orchestratorgb/map/kinds.py` for a kind | `tests/test_plug_fans.py`, `tests/test_parts.py`, `tests/test_config.py`. The whole app on fake devices needs a made-up PC with the plug in `tools/verify/fakes.py` (`PCS`) and its features in `tools/verify/features.toml`, in a commit of its own. A walk with `--plug` ([WALK.md](WALK.md)). A row in [PARTS.md](PARTS.md) |
| A case ("A case", above) | Its places for a fan, in millimetres, and which way is out at each: `CASES` and `ABOUT` in `orchestratorgb/map/kinds.py`. Its model for the pages, `orchestratorgb/page/case-<name>.js`, with the same places | `orchestratorgb/page/case-plain.js`, the smallest; `orchestratorgb/page/case-7000d.js`, a traced one | `tests/test_machine.py` holds the plain case's model and places alike (a new case gets the same short test); `tests/test_case_plain.mjs` |
| A drawing for the 3D page | The model, `orchestratorgb/page/case-<thing>.js`. Its name on the shelf of drawings, `orchestratorgb/page/drawings.py`: in `BROUGHT` when a part brings it, in `SHELF` with what it `needs` when the app lights nothing of it. The same name in the page's own list, `DRAWS` in `orchestratorgb/page/case-desk.js`. How it is found, in `found.look_drawn` | `orchestratorgb/page/case-stand.js` for a lit thing on the desk; `orchestratorgb/page/case-antenna.js` for one that is only drawn | `tests/test_drawings.py`, `tests/test_found_drawn.py`, `tests/test_case_desk.mjs`. A new part is built in its own guard: one that cannot be built is left out and the rest of the page stands. `python3 tools/verify/page.py compare` draws every tab, old against new. A maker's name or mark on it goes into [MARKS.md](MARKS.md) |
| A theme's look for a mapped PC | A class `Look` in `orchestratorgb/themes/<theme>/look.py`: it is handed every light with its place in that PC's map and gives the colours for a show time. `orchestratorgb/themes/rig.py`'s top is the whole agreement | `orchestratorgb/themes/beads/look.py` | `tests/test_rig_beads.py` and `tests/test_prop_looks.py`: a colour comes only from the show time and where the light is. No dice while it runs, no memory between frames. A theme with no look, and a look that fails, show the plain picture: nothing goes dark |

## The steps, for any of them

For a device on the list, "A device on the list as `not yet`" above is these
steps in full.

1. Say to the person what you are about to add and what it will take from
   them: looking at lights, a photo, a yes before each first write.
2. Read the pattern file's top, and the page of the device that was learned
   the same way.
3. For a device: `python3 -m orchestratorgb.pc.found` and what `/sys` says, first. For
   something on a hub: the app shows it as kind `other`
   (`curl -s http://127.0.0.1:27600/v1/own`, and "found:" in `keeper.log`).
   The hub's own numbers for it come from `python3 -m orchestratorgb.devices.linkhub ask`,
   which prints "not known to this file" beside them. A hub answers that
   only for some minutes after a program has driven it, so stop the app and
   ask at once; a hub that has been driving itself says only its firmware.
4. Write the file and its tests against a made-up device. Run
   `python3 tools/verify/check.py` (the `verify` skill,
   [.claude/skills/verify/SKILL.md](../.claude/skills/verify/SKILL.md), says
   what else a change needs).
5. The first real write, by rule 1. Then the test frames, by rule 2.
6. Write down what was seen, measured and only read: at the file's top, and
   as a row in [PARTS.md](PARTS.md). The person's words and the day go into
   that PC's notes.
7. A new part's name goes into that PC's `config.json`, in `parts`, by hand
   (`python3 -m orchestratorgb.pc.config check`), or `python3 -m orchestratorgb.pc.found` learns to
   find it. What is on a plug that cannot say it goes into the same file, in
   the part's own word (`chain`). A new drawing of a thing the app lights
   nothing of goes into that PC's `build.json`, in `drawn`. Where it stands on that PC, and what it is
   called there, go into the same `build.json` (`python3 -m orchestratorgb.pc.build`
   says whether it is whole).

[AGENTS.md](../AGENTS.md) holds the project's rules for whoever changes it.
Read its top, "One project" and "Checking" before a first change.
