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

## Three rules above all

1. **A write to a device nobody has heard is tried with the person looking,
   and with a way back.** Before the first byte goes out, know how the device
   returns to its own lighting (a hand-back command, a replug, a power-off),
   say it to the person, and send the smallest thing: one plain colour, held
   until they say what they see, then the hand-back. Refuse rather than
   fight: if another program drives the device, stop.
2. **Which light is which is what a person sees.** How many lights a device
   has, their order, a fan's turn, which way it blows: each is the person's
   word on a test frame. Leave the test frame up until they answer. Ask for a
   photo when the question is where or which way and the part stands where
   it will stay; until it does, test frames that are answered in words settle
   the order (step 7 below). Write "seen" only for what they checked; their
   words and the day belong in that PC's notes, not in a page
   ([AGENTS.md](../AGENTS.md), "What goes in the repository, and what stays on
   the PC").
3. **A lit part is on the 3D page before a theme is designed for it.** The
   themes light each light by where it is, and whoever designs them looks at
   the 3D page as the person looks at their desk: the design goes back and
   forth between the two. So a lit part is drawn from its maker's real
   manual, published dimensions and photos, and stood on the 3D page where the
   person says it stands; the person checks that picture against their desk;
   then the themes are designed with it in the picture ("A drawing of a part"
   and "A theme", below). Where the person has not decided where it stands,
   the drawing is made all the same, and its place and the theme work wait
   for them; meanwhile the part can be lit by a plain wash in every theme, a
   quick filler, where the person wants it so (step 8 below).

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
   `sudo` that they run themselves; then where the part stands on their desk,
   a look at it on the 3D page, and the themes designed again with it in them
   (step 8 asks how far they want to go).
3. **Read how the device is spoken to.** The row's folder is in OpenLinkHub's
   public source, <https://github.com/jurkovic-nikola/OpenLinkHub>, at the tag
   `0.9.0`, under `src/devices/`. The list was read from that version; a newer
   one may differ. Read it and send nothing. Take from it:
   - which USB interface takes commands (the number beside the device's
     product id in `src/devices/devices.go`, where the ids are written in
     decimal: 3107 is 0c23);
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

   **Try the least first.** The source may set the device's own lighting (an
   effect, its colours, a brightness) before it lights the device from the
   PC. Leave that out at first: send the report that puts the lights in the
   PC's hands, the colours and whatever shows them. Where that lights the
   device, the rest is never sent, and the hand-back finds the device's own
   lighting as it was. Where it does not, say to the person which report you
   would add and what it changes before it is sent.

   **Read the maker's own manual too**, and keep it for the drawing (step 10):
   how the device's pieces connect (a kit of towers on one controller, say),
   what it does on its own (its own lighting, a button that changes it, what
   it shows with no program running), and its published dimensions and
   photos.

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
     For a device of many lights, `show` takes the lights and their colours
     as `orchestratorgb/devices/lt100.py`'s does (`--lights`, `--over`,
     `--mark`), so that step 7's test frames need no new code. Its stop
     (Ctrl-C, or `kill` with its default signal) hands the device back, so a
     frame is held until the person answers by a long `--seconds`, and
     stopped then.

   The tests stand up a made-up device in a folder of their own
   (`tests/test_mm700.py`, `MadeUpPC`: a made-up `/sys`, `/dev` and `/proc`),
   so every byte the file would send is known before a real device gets one.
6. **Add the one line for its node** to `deploy/99-rgb-app.rules`: the app's
   group may write the one interface, and nothing else of the device is
   named. The mousepad's line there is the pattern:

       SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1b1c", ATTRS{idProduct}=="1bc9", ENV{ID_USB_INTERFACE_NUM}=="01", GROUP="@GROUP@", MODE="0620"

   **The person installs it**, with `sudo bash deploy/install-hardware.sh
   "$USER"`, in a terminal of their own; give them the command with the
   checkout's full path, since a terminal opens in their home folder. An
   agent never runs `sudo` and never puts a rule file in place: hand the
   person the command, wait, then check that the node's group and mode are
   the rule's (the file run as a command says whether this user may open it).
7. **The first real try, with the person looking**, by the rules above. It
   needs only the file and its line, nothing of the app: try it now, before
   anything is built on how the device was read. Before the first byte, say
   how the device gets back to its own lighting. Then one plain colour on
   every light, held until the person says what they see; then the
   hand-back, and the person says the device's own lighting is back. Then
   which light is which, each frame held until they answer:
   - **a device of several pieces** (towers on one controller, strips on one
     plug): one colour a piece, and the person says which piece shows which,
     in their own words for the pieces. Those words are their PC's own (its
     notes, and later its build's names);
   - **the order along a piece**: a rainbow along its lights, red at its
     first and blue at its last; the person says where each end is. Then its
     first three lights in red, green and blue: they say where each one is,
     which finds a light in a foot or a logo before a strip begins. Two looks
     are enough for a strip of any length; one light at a time in a named
     colour ("a bright red over dim white") is the way for a few lights;
   - **where on the part, which way round**: where the part stands where it
     will stay, a photo of a test frame settles where each light is; where it
     does not stand there yet, the frames above settle the order in words,
     and the photo waits for its place (step 10).

   Write "seen" only for what they said. What is true of every unit of the
   part goes into the file's top, and into the device's row in
   [PARTS.md](PARTS.md), "Device drivers", with what was seen and what was
   only read; the person's words, the day and what was seen on their PC go
   into that PC's notes, in the folder
   `python3 -m orchestratorgb.pc.notes` prints ([AGENTS.md](../AGENTS.md),
   "What goes in the repository, and what stays on the PC").
8. **Ask how far to go.** Say to the person, plainly, that there are two ways
   from here, and recommend the second. **A quick add** lights the part in
   every theme now, by a plain wash in the theme's colours: the same wash
   wherever the part stands, and no theme knows it is there (steps 9 and 12
   now, 10 and 11 later). **The full way** draws the part, stands it on the 3D
   page where their desk has it, and designs every theme again with it in
   the picture, so that each theme uses where it stands (every step, rule 3).
   The themes are made for the whole desk, and a part they do not know is lit
   beside them rather than in them. Of the full way only the themes need to
   know where the part stands: its drawing can be made before that (step 10),
   and where the person has not decided yet, a quick add lights the part in
   the meantime.
9. **Give it its place in the app.** The first row of the table under "Where
   each kind of thing goes" names the files: the part on the shelf, named by
   its product as the others are (`orchestratorgb/devices/parts.py`, after the
   last part that brings lights), how it is found (`USB` in
   `orchestratorgb/pc/found.py`), its worker and its frame in the engine with
   its plain wash (the engine's `DESK_LIGHTS`: the quick add), the lights that
   have their own lighting to hand back to (`ONBOARD` in
   `orchestratorgb/engine/state.py`), the description of its lights, and a
   fake of it for the whole-app check. Every place the pattern's light is
   named is a place the new light goes: `grep -rln mousepad orchestratorgb
   tests tools` lists the files. This step takes the app's files and their
   tests; the 3D page's files are step 10's, and the themes' step 11's. A
   new light goes after the last one, never between: its place in the list
   is its place in the stream other programs read. On the person's PC the
   part goes into `parts` in its config (`python3 -m orchestratorgb.pc.config
   check`). Then the checks: `python3 tools/verify/check.py --jobs 6`, and
   what the `verify` skill asks of a change to a driver; then the app is
   restarted, and the person says the part is lit.
10. **Its drawing, and its place on the 3D page**, by "A drawing of a part",
    below: drawn from its maker's manual, published dimensions and photos,
    seen by itself in pictures before it goes on the live page, stood where
    the person says it stands (their PC's build), and the
    picture checked by the person against their desk. Where they have not
    decided where it stands, the drawing is made all the same (it needs only
    the maker's papers and pictures), and its place and their check of the
    picture wait for them.
11. **The themes**, by "A theme", below: whoever designs them looks at the 3D
    page with the part on it (`python3 tools/twin.py map` says where each of
    its lights is drawn, and `python3 tools/twin.py look` paints on the drawn
    PC), designs each theme again with the part in it, and the person sees
    the real desk and says what they see. A theme draws a light the engine
    paints itself in its scene, by a method named `render_` and the light's
    name in `DESK_LIGHTS` (`render_pad` for the mousepad's, in
    `orchestratorgb/themes/anims.py`, beside the ones it has for the other
    lights on the desk); one that does not draw it gives it the plain wash of
    step 9.
12. **Tick the row over.** In `orchestratorgb/devices/known.py` the row gets the part's name
    after its folder, as the rows that are `added` have theirs, and
    `tests/test_known.py` holds that the name is a real part. From then on
    `python3 -m orchestratorgb.pc.found` finds the part and no longer names the device
    as not added. Its row in [PARTS.md](PARTS.md), written at step 7, says
    now what the app does with it.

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
the rules at the top.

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
   fans by kind (`FAN_KINDS` in `orchestratorgb/themes/ember/fire.py`;
   `Look.__init__` in `orchestratorgb/themes/firefly/look.py`, which asks
   each light's kind).
6. **The checks**: tests against a made-up device (`tests/test_plug_fans.py`),
   a made-up PC for the whole-app check (`plug` in `tools/verify/fakes.py`) and
   a walk (`python3 tools/walk/pc.py PCFOLDER --make --plug`,
   [WALK.md](WALK.md)). Then the first real write, by the rules at the top: one plain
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
- The numbers come from the maker's own papers for that case: its manual or
  quick start guide (whose table of fans and radiators says which mount takes
  what), its published outer size, its drawings. Where the maker publishes
  none, they come from a ruler with the person at the PC: ask for the few
  that are needed, one at a time. The comment over the entry says which, and
  what is an estimate.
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

**2. Its drawing**, `orchestratorgb/page/case-<name>.js`, made as any drawing is ("A
drawing of a part", below: from the maker's manual, published dimensions and
photos, traced, checked by fresh eyes and by the person against their PC),
with the same places as `orchestratorgb/map/kinds.py` has (`tests/test_machine.py` holds
the plain case's two alike; a new case gets the same short test).

- `orchestratorgb/page/case-plain.js` is the smallest pattern: a frame, a pane and holed
  sides from one size and rows of places. For most towers a copy of it with
  the case's own size and places is most of the work.
- `orchestratorgb/page/case-7000d.js` is a traced one: its top says what is traced from
  the maker's pictures, how each picture's camera was worked out, and what is
  an estimate. It also says where a board sits in the case
  (`ATX_DATUM_7000D`, from the maker's side drawing and the ATX
  specification), and the board, its memory and its card stand on that.
- The mapper's page has a table of the cases it has a drawing of: `CASES` in
  `orchestratorgb/page/machine-map.js`. A new drawing is a line there.
- The 3D page stands a mapped PC in one drawn case or in the plain box
  (`secondCaseDrawing`, `SECOND_PC_TABS` and `createMappedPC` in
  `orchestratorgb/page/case-second-pc.js`). A further drawn case there is a change to that
  code, not a line in a table: read the file's top first, and draw every tab
  old against new when it is done (`python3 tools/verify/page.py compare`).

## A theme

Three themes are there. A person may want one changed, or more of them, and
nothing limits how many: the deck's theme page shows nine at a time and turns
to the next nine ([DECK.md](DECK.md), "The deck's theme page").

- **Whoever designs one sees the whole picture first**, and checks its own
  work by pictures ([THEMES.md](THEMES.md), "The designer sees the whole render first"):
  `python3 tools/twin.py map` is the map asked fresh, with where the 3D page
  draws each light, the things on the desk too (it starts a headless browser
  to read the page, as `look` does), and
  `python3 tools/twin.py look` is the drawn PC to paint on, which gives
  pictures back and changes no real light. Then the person sees it on the
  real PC and says what they see.
- **What a theme is made of, at the least.** Three things, and it can be
  chosen and lights the PC:
  1. **Its folder**, `orchestratorgb/themes/<theme>/`, named for the theme:
     two to twelve small letters and nothing else (`theme_menu.NAME`; the
     name travels in a press from the drawn deck). It holds what is the
     theme's alone, each file named for its job as in the three that are
     there; it has an empty `__init__.py`, and `pyproject.toml` names it
     among the packages and its pictures as its data
     (`tests/test_packaging.py` says what is missing).
  2. **Its scene for the lights the engine paints itself**: a class in
     `SCENES` in `orchestratorgb/themes/anims.py`, under the theme's name,
     which the API picks by that name ([ENGINE.md](ENGINE.md) says what a
     scene paints and what it is handed). The three themes' are each in
     their folder's `kept.py`, which `anims.py` loads by the short list at
     its foot: a new theme's file is loaded the same way, its name added
     there.
  3. **Its place on the deck's theme page**: one line in `THEMES` in
     `orchestratorgb/devices/deck/theme_menu.py`, the theme's name and the
     colour of its key. That list is the page, in its order: add a theme at
     the end and it takes the next free place, and the tenth starts a second
     sheet by itself, with the arrows that turn to it. Nothing else in the
     project lists the deck's themes: the key pictures made ready and the
     names a press on the drawn deck may use are read from that list. (A
     page that shows the 3D view inside a home automation system has a
     server of its own, which checks a press's names again: where that
     keeps a list, the theme's name goes on it too, [VIEWER_API.md](VIEWER_API.md),
     "Pressing the drawn deck".) **Its key's picture**
     is `deck_key.py` in its folder: `LOOP_S` (seconds, a whole number of
     1/18 s frames), `render(t)` giving a 160 × 160 RGB picture for loop
     time `t`, a pure function of `t` that runs from its end back into its
     start without a seam, and `POSTER_S`, the moment of the loop a sleeping
     key shows (`orchestratorgb/devices/deck/key_icons/__init__.py` is the
     agreement; copy `orchestratorgb/themes/beads/deck_key.py`). The same
     picture plays on the main page's theme key while the lights are on the
     theme. Until a theme has one, its key shows its name under a light of
     its colour, and chooses it all the same.
- **Its look for a mapped PC** is `orchestratorgb/themes/<theme>/look.py`: a class `Look`,
  handed every light with its place in that PC's map (the top of
  `orchestratorgb/themes/rig.py` is the whole agreement). Its name goes into `THEMES`
  in `orchestratorgb/themes/rig.py`: only a name in that table is ever loaded. Where PCs
  keep time together, each PC's checkout has the file and the name. Until a
  theme has one, a mapped PC shows the plain picture in the theme's colours
  where `follow.PLAIN` has them, and in beads' where it has not.
- **What else shows a theme** is each a file in the theme's folder and the
  theme's name in that thing's own list, and each has something to show for
  a theme that brings no file: a new theme is in as many of them as the
  person wants it shown on, and the rest wait.

  | Where | The theme's own | Its name also goes in | Until then it shows |
  | --- | --- | --- | --- |
  | The keyboard, the mouse, the pad, the stand, the towers, the deck's free keys and its dials' rings | its scene's `render_kb`, `render_mouse`, `render_pad`, `render_stand`, `render_towers`, `render_deck`, `render_rings` ([ENGINE.md](ENGINE.md)) | nothing | a wash in the scene's `palette` |
  | The board's three sections | a row in `LOOKS` in `orchestratorgb/devices/board.py` | nothing | three places of its palette, swaying slowly |
  | The deck's screen behind the gauges | `backdrop.py` | `NAMES` in `orchestratorgb/devices/deck/backdrops.py` | a wash in its palette |
  | The gauges on that screen | its tube, accent and glass in `orchestratorgb/devices/deck/gauges.py` | `NAMES` there, for the word on the screen | beads' gauges in its palette, its name in capitals |
  | The screen saver key | `screensaver_key.py`, with its painter in `orchestratorgb/devices/deck/key_icons/_screen.py` | nothing | beads' |
  | The number pad page | `pad_keys.py`, a family of thirteen signs | `STYLES` in `orchestratorgb/devices/deck/pad_keys.py` | beads' family |
  | The Time Warp page's theme key | a branch in `_theme_light` in `orchestratorgb/devices/deck/warp_keys.py` | nothing | a fan lit plain |
  | The dictation page | its two colours in `dictation_art.COLORS` | `THEMES` in `orchestratorgb/devices/deck/dictation.py` | beads' |
  | The deck's wallpaper page (on the 3D page's drawn deck too, from the same file) | `deck_wallpaper.py` ([DECK.md](DECK.md), "The deck's wallpaper page") | `THEMES` in `orchestratorgb/devices/deck/wallpaper.py` | beads' |
  | Tornado Mode's show | its sky in `orchestratorgb/devices/deck/tornado_show.py` | nothing | a sky from its palette |
  | The screen saver on the monitor | `screensaver/` ([SCREENSAVER.md](SCREENSAVER.md)) | `NAMES` in `orchestratorgb/screensaver/engine.py`, `SCENES` in `orchestratorgb/pc/display_link.py` | beads' |
  | The drawn monitor on the 3D page | `orchestratorgb/page/case-screen-<theme>.js` (a theme of a PC's own: `monitor_copy.js`, [VIEWER.md](VIEWER.md), "The drawn monitor's glass and socket") | where `case-view.js` hands the scenes to `createScreen`, `fan_map.ASSETS`, a `modulepreload` line in `case-view.html` (a theme of a PC's own: nothing) | the plain glow of a lit monitor |
  | A cooler's screen (on the 3D page's drawn cooler too, from the same pictures) | `cooler_screen.py`, `cooler_pictures/`, `cooler_still.jpg` ([PARTS.md](PARTS.md), "The cooler screen's pictures") | `THEMES` in `orchestratorgb/themes/rig.py` | the screen's own picture |

  [PARTS.md](PARTS.md), "Themes and looks", says what each of the three
  themes has. A theme of a PC's own (next) never shows another theme's
  colours on four of these: the screen saver key, the number pad page and
  its key, the Time Warp page's theme key, and the dictation page and its
  key wear its own two colours where it brings no file.
- **A theme made for one desk is that PC's own, and it is a folder.** What
  a person had made to their taste for their desk (a picture, a look, a
  whole theme) is kept in their PC's own folder and never in the
  repository, which keeps plain ones that work for anyone
  ([AGENTS.md](../AGENTS.md), "What goes in the repository, and what stays
  on the PC"). A whole theme of a PC's own is one folder,
  `themes/<name>/` in the PC's state folder, and nothing else is edited:
  the app finds it there (`orchestratorgb/themes/own.py` says what such a
  theme is and what takes it).
  - `python3 tools/theme.py new NAME --key R,G,B --place N` makes the
    folder from the starter (`tools/theme_starter/`): a plain theme that
    keeps every rule, each file's top its agreement, to be drawn over.
    The name is the theme's everywhere (two to twelve small letters, and
    not a name the project has).
  - Its files, each taken where it is there: `look.py` (its lights:
    `Scene` for the twelve fans and the desk, `Look` for a mapped PC),
    `deck_key.py` (its key), `screensaver/` (the monitor's wallpaper),
    `deck_wallpaper.py` (the deck's whole glass), `backdrop.py` (the
    deck's screen), `monitor_copy.js` (its wallpaper's copy on the drawn
    monitor of the 3D page), and `cooler_still.jpg`, `cooler_pictures/`
    and `cooler_screen.py` (a cooler's round screen). What it brings no file for shows as the table above
    says for any theme without one, but for the keys of the next point.
    Any other file there is the theme's own to load: the starter keeps
    what its parts share, one wave as a function of place in the room and
    show time, in `field.py`, and its lights, its wallpaper and its deck's
    glass each ask that one file ([THEMES.md](THEMES.md), the room table).
    That is the wiring shown working, not a look to keep: a theme is
    written on the room, each part of it stands by itself, and what the
    parts do together is the theme's to decide ([THEMES.md](THEMES.md),
    "Every part stands by itself").
  - `theme.toml` says its key's colour (`key`), its second colour
    (`accent`; a lighter tint of `key` where it names none), its place
    among the PC's own themes on the deck's theme page (they stand after
    the project's, lowest place first) and whether it is live. Only a
    live theme is taken, when the app and the viewer next start. One more
    line is there only where it is wanted: `instead_of = "firefly"` names
    one of the project's themes, and the theme then stands on the page
    where that one stood, and that one is off the page for as long as
    this one is live (`own.on_page`). It is how a rework a person has
    chosen over the theme it reworks takes that theme's key: nothing of
    the old theme is touched, and `live = false` puts it back.
  - **What shows such a theme by a wash runs between those two colours**
    (`own_scene.wash_of`: the key's deep shade, the key's colour, then
    the second): the gauges on the deck's screen, the strip, the sticks
    and the board where its `Scene` has no `render_case`, and the plain
    picture it falls to. A second colour left out is the key's made
    paler, and a paler colour is another colour (a red's is pink): a
    theme names its own.
  - **Four keys of the deck wear the theme in those two colours with no
    file of the theme's**, so a theme of a PC's own never shows another
    theme's colours there: the number pad's key and every key of its
    page (a plain family made from the two colours,
    `pad_keys.tinted`), the dictation's key and the bars of its page
    (their foot `key`, their top `accent`), the screen saver's key, and
    the Time Warp page's theme key (with the Time Warp key of the main
    page while the fans hold the theme's picture). A theme may draw two
    of them itself, as the project's themes do: `pad_keys.py` (a family
    of thirteen signs, `picture(label)` and `sign(label)`, to the sizes
    in `orchestratorgb/devices/deck/pad_keys.py`) and
    `screensaver_key.py` (a loop like its key's: `LOOP_S`, `render(t)`,
    `POSTER_S`). One of its own that does not load or fails as it draws
    is said, and the one made from its two colours shows. The colours
    are taken as the app starts, like the theme itself.
  - Its scene plays behind the engine's guard: the first time anything of
    it fails, a plain picture in its key's colour shows in that same frame
    and the reason is printed, so a faulty theme of a PC's own never stops
    the app and never leaves a light dark.
  - `python3 tools/theme.py check NAME` holds each part to its rules (the
    show time the only clock, no light put out, no light jumping, the four
    logos one voice, what a frame may cost, each picture's size and cost),
    and `python3 tools/theme.py view NAME PART --out DIR` shows a part off
    the hardware: the lights painted on the 3D copy of the room, the key's
    loop, the wallpaper's stills, the deck's glass and screen, (`pad`)
    the keys that wear its two colours: the number pad's page, the four
    keys and the dictation page, and (`monitor`) its copy on the drawn
    monitor of the 3D page, drawn through the page's own code. A theme
    need not be live for either. Its heavy pictures are drawn one to a
    graphics card, as many at once as the PC has free cards: on a spare
    card only while that card holds nothing (a card with a model loaded
    on it is never taken), else on the monitor's card, in turn.
  - A PC's own picture for one of the project's themes is a file in the
    same folder under that theme's name, where the app can load one
    (the deck's wallpaper: [DECK.md](DECK.md), "The deck's wallpaper page").
- **Its tests.** One short test for each file the theme brings, that it
  does its one job, as the three themes' have (`tests/test_rig_beads.py`,
  `tests/test_deck_wallpaper_beads.py`, `tests/test_cooler_screen_beads.py`);
  `tests/test_theme_page.py` holds every name on the deck's list to what a
  name there needs, and `tests/test_packaging.py` its folder to what a
  release carries. What a theme shows on one PC's lights is that PC's own
  test.
- **Done** is: the checks pass (`python3 tools/verify/check.py --jobs 6`,
  under the memory cap in [AGENTS.md](../AGENTS.md)); `python3 -m
  orchestratorgb.modules` lists the theme's scene, and its look where it has
  one; the app and the viewer both restarted (the viewer checks a press's
  names by the list it loaded as it started, so until then the drawn deck's
  key for the new theme does nothing), the theme's key is on the deck's
  theme page and choosing it turns the lights; [PARTS.md](PARTS.md), "Themes and looks",
  says what the theme has; and the person has seen it on their PC and said
  what they see ([THEMES.md](THEMES.md)).

## A drawing of a part

The 3D page is looked at from both sides. Whoever designs the themes looks at
it as a person looks at their desk, and designs from it; the person holds it
against their real desk and their real lights, and says what is off. So a
part is drawn as the real one is: at its maker's sizes, standing where the
person's stands, each light where they saw it. A drawing is a module like a
driver and is made the same way, in the person's own checkout and under the
checks, as a file of its own, so the next person with that part has it too
([SETUP.md](../SETUP.md), step 7). In order:

1. **Sources first, before any shape.** From the maker, on the model's
   product page and its support pages:
   - its manual or quick start guide (often a PDF linked from those pages),
     whose figures name the pieces and show where each cable goes in and
     where the lights are;
   - its specifications: the published dimensions (height, width and depth,
     with and without any piece that comes off);
   - every product photo there, from every side, lit and unlit, at the
     largest size the site serves. A render square on to a face is worth
     most, and one on a clear background can be measured by script.

   Reviews' close-ups fill in what the maker shows nowhere: an underside, a
   port, the finish unlit. A number the drawing needs that nobody publishes
   is the person's ruler: ask for the few that are needed, one at a time,
   saying what each is for ("How tall is the tower, from the desk to its
   top?"). Keep what you download outside the checkout: the repository holds
   no copy of anybody's picture ([MARKS.md](MARKS.md)).
2. **Trace it.** Scale each picture from a published dimension, and lay the
   drawing over it through a camera fitted to that picture: how far off and
   how high it was taken, worked out from parts of known size. A product
   picture is not flat. It is taken from a metre or so away, so a face set
   back shows smaller than one in front, and a scale read on one face is
   wrong on another. Where two pictures disagree, or a picture and a
   published number, follow one and say which. The file's top comment gives
   the source of every size and shape (the picture, by its name or its place
   in the gallery, and the scale it was read at) and marks as an estimate
   whatever no picture shows. `orchestratorgb/page/case-stand.js` and
   `orchestratorgb/page/case-mouse.js` are the pattern;
   `orchestratorgb/page/case-7000d.js` says how each of its pictures' cameras
   was worked out.
3. **See it by itself, before the live page.** The 3D page is live wherever
   it is shown, so a new drawing is first seen alone: its file drawn into
   pictures by itself, from the front, the side, the top and at an angle, and
   from each maker's picture's camera. Look at them as a person would and
   mend what is off. Then **fresh eyes**: hand a second agent the maker's
   pictures and those renders and nothing else (no code, no top comment, no
   notes of yours). It lists every difference it sees (outline, seams, ports,
   marks, where the lights sit, the finish). Mend, render again and hand it
   the new renders, until all it lists are the estimates the top names. Run
   `python3 tools/part.py case-towers createTower --out /tmp/tower` under the
   memory cap in [AGENTS.md](../AGENTS.md). Give it the drawing's module and
   builder. It draws the four standard views in the PC's own Chromium on the
   display card and stops for the screen saver. For the maker's views give it
   `--setup` with a JSON file. The top of `tools/part.py` gives a camera and
   says how to pass arguments and a test frame. The pictures stay outside
   the checkout.
4. **Its lights**, where the app lights the part. Which light is which is
   the person's word on test frames (rule 2, at the top of this page), and
   the driver's top says the order they saw. The drawing shows every light
   the app sends, in that order, each where they saw it. A maker may count
   more LEDs than the app has lights, since several LEDs can show one light:
   each light is drawn over all it lights. A part whose pieces stand apart
   (towers on one controller) has a spot in the build for each piece, named
   by its place along the wire, and each light shows on its own piece.
5. **Its file and its names.** The file is
   `orchestratorgb/page/case-<thing>.js`: geometry alone, no page, network or
   device, in the page's millimetres (+X toward the case's front, +Y up, +Z
   toward its glass) or in a frame of its own that its top names. It gives
   what the drawings beside it give: `orchestratorgb/page/case-antenna.js`
   gives its builder (`createCaseAntenna`), its size (`ANTENNA_DIMENSIONS`),
   where it stands (`ANTENNA_POSE`) and its card (`ANTENNA_INFO`, and
   `antennaStatus` for what the card says of it now); a lit thing also paints
   its lights from the stream by its light's id (`paintCaseStand` in
   `orchestratorgb/page/case-stand.js`) and says where on it each light shows
   (`standLightSpots` there). Its own short test builds it headless
   (`tests/test_case_<thing>.mjs`; `tests/test_case_stand.mjs` is the
   pattern).
   - Its name goes on the shelf of drawings, `orchestratorgb/page/drawings.py`:
     a lit part's drawing in `BROUGHT`, brought by the part's own name, so it
     stands wherever a PC's config names the part; a thing the app lights
     nothing of in `SHELF`, with what it `needs`, and in `build.DRAWINGS`,
     with `found.look_drawn` saying whether a PC has it (on a PC that has it,
     its build's `drawn` names it). A drawing made before its part is
     there stands by `drawn` and stays unlit; once the app lights the part,
     the drawing moves to `BROUGHT`, brought by the part, and comes out of
     `SHELF`, `build.DRAWINGS` and `found.look_drawn`.
   - The page takes the same name: `DRAWS`, a branch in `deskPlan` (a lit
     one's light ids in its `lights`) and its words in `deskWords`, in
     `orchestratorgb/page/case-desk.js`; a box in `THINGS` and the name in the
     Desk tab's `show`, in `orchestratorgb/page/case-views.js`; where
     `case-view.js` builds it and gives it its card (`DEVICES`); for a lit one
     `paintLights` and `lightPlaces`, in `orchestratorgb/page/case-lights.js`;
     and the file in `fan_map.ASSETS`, with a `modulepreload` line in
     `case-view.html` ([VIEWER.md](VIEWER.md), "The case viewer is what
     Home Assistant shows"). `grep -rln case-stand orchestratorgb tests tools`
     lists every file that names the stand's drawing.
   - For a case, give it a short model name in the camera HUD. The first
     tab for every PC uses the case it shows, in either position on the
     desk. Check both positions and the change to and from the plain
     box (`Case`). Keep the view IDs and direction labels stable. See
     [VIEWER.md](VIEWER.md), "The tabs (quick views)".
   - It is built in a guard of its own, as `part` builds each piece of a
     mapped PC in `createMappedPC` (`orchestratorgb/page/case-second-pc.js`),
     so that one that cannot be built is left out and the rest of the page
     stands. [VIEWER.md](VIEWER.md), "New hardware must never break the
     view", says where the page does not hold to that yet.
6. **Where it stands is the person's word, kept in their build.** Ask where
   it stands and which way it faces, in plain words ("the towers stand either
   side of the monitor, the one with the cable on the left, their lights
   toward me"). That goes into their PC's `build.json`, never into the
   drawing: the drawing takes its spot and its turn from the build's `poses`
   (`ANTENNA_POSE`), or works them out from another thing's and the build's
   `distances` (the keyboard's from the pad's). A new spot is a new name in
   the build: `orchestratorgb/pc/build.py` checks it and says at its top what
   it is and which way the thing faces with no turn,
   `orchestratorgb/pc/sample-build.json` has a value for it (a spot on the
   sample's desk that nothing else takes), and
   `orchestratorgb/page/case-build.js` is the page's copy of the sample, as
   `fan_map.build_module` writes it. **Where the person has not decided, its
   place waits for them, and the drawing does not:** steps 1 to 5 need only
   the maker's papers and pictures. A spot is never guessed. Until their
   build names one, the drawing of a part their config names stands at the
   sample's spot, which is not their desk: say so to them, and that the
   themes wait for its real place.
7. **The person checks the picture.** With the spot in their build and the
   app and the viewer restarted (both read the build as they start), look at
   it yourself first with `python3 tools/verify/page.py shoot`
   ([SETUP.md](../SETUP.md), step 7), and mend what is off. Then the person
   holds it against their desk: where it stands, which way it faces, its size
   beside what is round it. For a lit part, hold a test frame on the real one
   (its driver's `show`) and paint the same on the drawing (`python3
   tools/twin.py look PAINT.json --out DIR --views desk`): they say whether
   each light shows where the real one does. Mend and show again until they
   say it is right.
8. **The designer reads the same drawing.** `python3 tools/twin.py map` reads
   off the running page where each of the part's lights shows, in the page's
   millimetres, and `python3 tools/twin.py look` paints on that drawing:
   whoever designs the themes works from the picture the person checked ("A
   theme", above). A light of the part that `map` lists as not drawn is a
   drawing not finished.

**Done** is all of this: the file's top gives a source for every size and
marks every estimate, and the second agent's last list holds only those; its
test and the checks pass (`python3 tools/verify/check.py --jobs 6`, and
`python3 tools/verify/page.py compare`, with the tabs it shows in named in
`--expect`); `python3 tools/twin.py map` gives every light of it a spot; its
entry is in [PARTS.md](PARTS.md), "Drawings of product models" (what it is,
its file, what it is traced from, what is an estimate, how it is lit), and
each maker's name or mark it draws is in [MARKS.md](MARKS.md); and the person
has held the picture against their desk and said it is right. Until they
have said where it stands, it is not done: say what waits.

**Known only from doing it:**
- Pictures of the page come from the project's picture tools,
  `tools/verify/page.py` and `tools/twin.py` (each one's top says how), drawn
  in the Chromium that `python3 -m orchestratorgb.pc.pictures install` puts in
  the PC's own folder ([SETUP.md](../SETUP.md), step 1), under node 20 or
  newer, on the graphics card a monitor is plugged into, under a memory cap,
  and never while the screen saver shows ([AGENTS.md](../AGENTS.md),
  "Checking", and the verify skill's page it names). A browser of an agent's own may have no WebGL (the Claude
  app's built-in browser has none): the page then says it could not start
  the 3D view. Read the page's `failed` class before believing any picture.
- The viewer runs from the checkout, so a saved page file is on the person's
  page at once, and in Home Assistant where the page is shown there. Try a
  change where nothing stands behind the page: `python3 tools/verify/page.py
  world --parts NAME` prints a world whose made-up PC has the part, `python3
  tools/verify/page.py tree --tree PATH --world WORLD.json` stands a folder's
  page up for it, and `shoot` draws it.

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
- **A drawing is traced, not imagined.** Each model is drawn from its
  maker's manual, published dimensions and product pictures, with reviews'
  close-ups for what the maker shows nowhere; it is laid over the pictures
  through a camera fitted to each, and then checked again by an agent that
  had only the pictures and flagged the differences. A maker's product
  picture is not flat: it is taken from a metre or so away, so a part set
  back shows smaller. Each model's top comment says what is traced from what
  and what is an estimate (`orchestratorgb/page/case-7000d.js`), and a lit
  one shows its lights where a person saw them on test frames ("A drawing of
  a part", above).
- **Each line says how sure it is**: seen, measured, or built from a reading
  ([PARTS.md](PARTS.md) has the words). A part built from a reading is said
  to be that, until a person has seen it.

## Where each kind of thing goes

| The thing | Where it goes | Read as the pattern | What the checks ask |
| --- | --- | --- | --- |
| A device the app lights | The one file that speaks to it, `orchestratorgb/devices/<device>.py`: find it, open it, `send(payload)`, `close(restore)`. Its name (its product's, as `mm700-rgb`), lights and one-line description on the shelf, `orchestratorgb/devices/parts.py`, after the last part that brings lights. How it is found without touching it, in `orchestratorgb/pc/found.py`. Its place in the engine (`engine.Peripheral`) and its lights' description (`orchestratorgb/map/lighting_layout.py`). On Linux a line for its node in `deploy/99-rgb-app.rules`. The full way (rule 3): its drawing (the row "A drawing for the 3D page") and its place in each theme's scene (`render_` and its light's name in the engine's `DESK_LIGHTS`, `orchestratorgb/themes/anims.py`) | `orchestratorgb/devices/st100.py`, the smallest: software mode, nine colours, back to its own lighting | `tests/test_parts.py` and `tests/test_found.py` hold the shelf and the finding. `tests/test_loads_anywhere.py`: the file loads on a PC without the device, and on Windows. The whole app on fake devices needs a fake of it in `tools/verify/fakes.py`, in a commit of its own before the device's. `python3 tools/verify/regress.py` holds the bytes a driver sends. A row in [PARTS.md](PARTS.md) |
| A kind of fan, cooler or pump on a hub | What the hub calls it, its lights and whether it is a pump: `KINDS` in `orchestratorgb/devices/linkhub.py`. Its rings of lights for the map: `KINDS` and `OF_HUB` in `orchestratorgb/map/kinds.py` | `qx` in `orchestratorgb/map/kinds.py`, which is seen; `rx` there, which says what nobody has seen | `tests/test_linkhub.py`, `tests/test_machine.py`. A pump keeps its floor: an unknown model of a known kind is taken for that kind "so that a pump is never missed" |
| Devices on a plug the project does not drive yet ("Devices on a plug the project does not drive yet", above) | The part, on the shelf and in `parts.MAPPED` (`orchestratorgb/devices/parts.py`). The devices as the map's rows, from what the plug says or from a word of the config (`orchestratorgb/pc/config.py`). One more row of the keeper's (`orchestratorgb/engine/keeper.py`), handed in by `orchestratorgb/engine/app.py`, its frames sent by the device's one holder. A kind the map does not know, in `KINDS` in `orchestratorgb/map/kinds.py` | `orchestratorgb/devices/plug_fans.py` and the plug's row in the keeper; the graphics card's row (`cardlights.MAP_ROW`) for a device the keeper opens itself; `PLAIN` in `orchestratorgb/map/kinds.py` for a kind | `tests/test_plug_fans.py`, `tests/test_parts.py`, `tests/test_config.py`. The whole app on fake devices needs a made-up PC with the plug in `tools/verify/fakes.py` (`PCS`) and its features in `tools/verify/features.toml`, in a commit of its own. A walk with `--plug` ([WALK.md](WALK.md)). A row in [PARTS.md](PARTS.md) |
| A case ("A case", above) | Its places for a fan, in millimetres, and which way is out at each, from the maker's papers or the person's ruler: `CASES` and `ABOUT` in `orchestratorgb/map/kinds.py`. Its model for the pages, `orchestratorgb/page/case-<name>.js`, with the same places, drawn as any drawing is | `orchestratorgb/page/case-plain.js`, the smallest; `orchestratorgb/page/case-7000d.js`, a traced one | `tests/test_machine.py` holds the plain case's model and places alike (a new case gets the same short test); `tests/test_case_plain.mjs` |
| A drawing for the 3D page ("A drawing of a part", above) | The model, `orchestratorgb/page/case-<thing>.js`, from its maker's manual, published dimensions and photos, its top naming the source of every size. Its name on the shelf of drawings, `orchestratorgb/page/drawings.py`: in `BROUGHT` when a part brings it (a lit part's always is), in `SHELF` with what it `needs` when the app lights nothing of it, and then in `build.DRAWINGS` and `found.look_drawn` too. The same name in the page's files: `DRAWS` and `deskPlan` in `orchestratorgb/page/case-desk.js`, `THINGS` in `orchestratorgb/page/case-views.js`, where `case-view.js` builds it (in a guard of its own), for a lit one `paintLights` and `lightPlaces` in `orchestratorgb/page/case-lights.js`, and `fan_map.ASSETS` with `case-view.html`. Its spot: a name in the build's `poses` (`orchestratorgb/pc/build.py`, `orchestratorgb/pc/sample-build.json`); the person's spot goes into their PC's `build.json` | `orchestratorgb/page/case-stand.js` for a lit thing on the desk; `orchestratorgb/page/case-antenna.js` for one that is only drawn | Its own test, `tests/test_case_<thing>.mjs`. `tests/test_drawings.py`, `tests/test_found_drawn.py`, `tests/test_case_desk.mjs`, `tests/test_case_view_desk.mjs` (the page with each drawing alone), `tests/test_case_places.mjs` (where its lights show), `tests/test_case_build.py` (its spot), `tests/test_fan_map.py` (its file served and preloaded). `python3 tools/verify/page.py compare` draws every tab, old against new. A row in [PARTS.md](PARTS.md), each maker's name or mark on it in [MARKS.md](MARKS.md), and the person's yes on the picture held against their desk |
| A theme's look for a mapped PC | A class `Look` in `orchestratorgb/themes/<theme>/look.py`: it is handed every light with its place in that PC's map and gives the colours for a show time. `orchestratorgb/themes/rig.py`'s top is the whole agreement | `orchestratorgb/themes/beads/look.py` | `tests/test_rig_beads.py` and `tests/test_prop_looks.py`: a colour comes only from the show time and where the light is. No dice while it runs, no memory between frames. A theme with no look, and a look that fails, show the plain picture: nothing goes dark |

## The steps, for any of them

For a device on the list, "A device on the list as `not yet`" above is these
steps in full.

1. Say to the person what you are about to add and what it will take from
   them: looking at lights, a photo, a yes before each first write, where a
   lit part stands, and the themes designed again with it.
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
   Then ask how far to go: a quick add, or the full way of rule 3, which
   you recommend.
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
8. A lit part, the full way: its drawing and its place on the 3D page, the
   person's check of that picture, then the themes, by rule 3.

[AGENTS.md](../AGENTS.md) holds what holds for every change, and names the page
with the rules of each part. Read it before a first change.
