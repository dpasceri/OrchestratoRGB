# For anyone's PC

How the project is put together so that it runs on anyone's PC: what the app
reads for sure and what a person says, a PC's own config and build, the shelf
of parts, the keeper that holds a PC's hubs, the one app with no second
program beside it, and what is swept before a repository goes public. How
more than one PC keeps one show: [MULTI_MACHINE.md](MULTI_MACHINE.md). If the
code disagrees with a line here, the line is wrong.

## Three things, each with one home

The project is three things, and each has one home:

- **The capability**, in git and the same on every PC: the engine, the
  themes, how each part is spoken to, each part's drawing. None of it names
  one PC. Everything built ships, and a part shows up, with its drawing, on
  a PC that has it.
- **The instructions**, in git, written for the agent a person points at the
  repository: [SETUP.md](../SETUP.md), which CLAUDE.md, AGENTS.md and the
  README send a setting-up agent to first. They say what to read off the
  PC, what to ask the person in the chat, how that PC's config and build
  are written, what only the person does (the administrator's password, the
  PIN, looking at the lights), and the rules that hold for every setup
  (SETUP.md, "The rules that stay").
- **The config**, a folder on each PC and never in git: which parts that PC
  has, where each sits, its map, its keys. The folder is the one a PC's
  role, map and settings are in. What a person or their agent writes there
  by hand is `config.json`, what the app may open, light and run, and
  `build.json`, how the PC is put together and what its 3D page draws: the
  tops of `orchestratorgb/pc/config.py` and `orchestratorgb/pc/build.py` say
  every part of each. Both are checked by the code before they are used.

The instructions also say how a part nobody has added yet is added (how a
device's messages are learned, how a model is traced from its maker's
pictures: [ADDING.md](ADDING.md)), so that a person's own agent can add
theirs. Until someone has, that part is not drawn and not lit, and the rest
of the PC works without it.

**What is in the code, and what is a PC's own:**

- The app finds a hub itself, by its USB ids (`orchestratorgb/devices/linkhub.py`): no
  hub's serial is in the code. Every light the project knows is on a shelf
  of parts (`orchestratorgb/devices/parts.py`), and which of them a PC has is its config's
  `parts`. What the deck's three launcher keys open is the config's
  `launchers`; the lit memory sticks' kind, the board they are in and their
  places on the memory bus are its `ram`; the fans chained on the second
  D_LED plug of the board's light chip, which says nothing of what is on it,
  are its `chain`; the power supply's and the strip's names are the build's
  `names`.
- `orchestratorgb/page/case-view.js` builds what the viewer says stands on this PC,
  `desk` in the viewer's topology: a part's drawing where the PC has the
  part, another drawing where the build's `drawn` names it, the tabs that
  have something to show, and a line of plain words where nothing stands.
- Still one PC's, written in: the fan layout editor and its routes in
  `orchestratorgb/page/fan_map.py`, which are always the twelve fans of `linkmap.py`.
  The viewer's `GET /api/topology` lists those twelve fans under `fans` on
  every PC (the layout editor reads it); a page reads `desk`.
- **The way written for a mapped machine** (`orchestratorgb/engine/keeper.py`,
  `orchestratorgb/devices/linkhub.py`, `orchestratorgb/devices/plug_fans.py`,
  `orchestratorgb/map/machine.py`, a theme's `Look`) is the one another
  person's PC runs. How a device is plugged in decides nothing of it: a fan
  on a hub and a fan chained on a plug of the board's light chip are mapped,
  drawn on the 3D page, shown to a designer by `tools/twin.py` and lit by a
  theme alike.
  - `linkhub.py` reaches a hub on Windows, and on Linux through the hub's
    own node (`linkhub.LinuxDoor`). The Linux door refuses, before it opens
    anything, a hub another program holds or will hold: on a PC where a hub
    service runs or is set to start, the hub is that program's.
    [windows/hub.md](windows/hub.md), "The Linux way to a hub", has what a
    first real try must see, step by step. On Linux the keeper is handed no
    way to a graphics card's lights and fans, a board's own light or a
    cooler's screen (`keeper.ways`): those are written for Windows only.
  - A PC on its own plays the themes on the devices of its own map. A theme
    reaches a mapped machine on a master's beat, and where a PC follows no
    master, a keeper that is handed its PC's own settings plays those
    (`orchestratorgb/engine/ownshow.py`); the app starts that keeper beside
    its engine on a PC whose config names a part that brings devices onto
    its own map (`parts.MAPPED` in `orchestratorgb/devices/parts.py`:
    `icue-link-hub` for its hubs, `it8297-fans` for the fans on its board's
    plug, whose frames the chip's one worker sends, `case_strip.run`).
  - A keeper needs no hub, and what it lights on no hub never waits for
    one: the fans on the board's plug, and on a slave its graphics card's
    lights, its board's own light and its cooler's screen. The hubs are
    kept together: while another program holds one (its log says `left
    alone` and why), or one fails, every hub is left out, and they are
    asked for again every 5 s and taken as it runs once every one can be
    had. With nothing at all to light, it says why in its log and tries
    again every 5 s.
  - The fans on a PC's own hubs: by the coolant where a hub has a liquid
    cooler; where none has, which is most people's PC, at that PC's own fan
    number (the settings' `fan_percent`, 50 on a fresh PC, never under 20);
    and held at 70 % where a hub has something of a kind the hub file has
    never heard of, since that may be a cooler. A fan on the board's plug
    has only its lights there: what turns it is not the app's.
  - `kinds.CASES` has two kinds of case: the 7000D, and `plain`, for a case
    nobody has drawn: a box with places for a fan on every side, each on the
    right side and in the right order and not at that case's real
    millimetres. `python3 -m orchestratorgb.map.machine cases` says what each kind is,
    and `orchestratorgb/page/case-plain.js` is the box's model: a mapped PC in that case,
    or in a case no page has a drawing of, stands in the plain box on the
    mapper's page and on the 3D page.
- **The install.** [SETUP.md](../SETUP.md) is the path for a fresh Linux
  PC. Of what it runs, `deploy/install-hardware.sh` is the one admin line
  (it puts the app's one rule in place), and `deploy/install.sh` puts the
  app's services in place, which is all a PC that already has Python and
  its permissions needs.

**What holds for all of it:**

- A part switches on only where the PC's config names it.
- The looks of a PC do not change when something of it moves out of the
  code and into its config or its build: old against new they stay the same
  byte for byte (`python3 tools/verify/regress.py`), and its page the same
  pixels.
- **Tried cold.** `tools/walk/` is a made-up Linux PC to walk SETUP.md on
  ([WALK.md](WALK.md)). It proves the page's words and their order, never a
  real hub.

**Known and left** (each small, and said here so that nobody finds them
twice):

- The mapper's page says "at the bottom" and "on the glass side" in its top
  line for every row, which holds for the front and the back only (the line
  under the chosen device says it right); and the first time Intake or
  Exhaust is said for a fan, the facing is set from that word even where the
  tail's button was pressed before.
- On a PC with a deck and a liquid cooler on its own hub, the deck's fan
  dial and Tornado Mode reach no fan: the coolant decides.
- A slave on its own hubs has its fans at 70 % for a tenth of a second when
  its hubs are taken again.
- The checks: `e2e.py` has no feature that sends an order for this PC's own
  map (held by `tests/test_own_map.py` and `tools/map_trial.py --own`);
  `page.py shoot` calls the page of a PC with a map of its own not right
  while its app is down, and its lit floor misjudges a sparse PC's Desk tab
  at phone size.

## What the app knows for sure, and what a person says

The rule is simple: the app reads what it knows for sure, and a person guides it
on what it does not. The capability and the instructions are the app; the
config and the build are each PC's own; and every drawing ships, since the
files are there. A person installs it by telling their own agent to fetch the
repository; [SETUP.md](../SETUP.md) tells that agent what to do and what to ask
in the chat. What holds for anyone changing the project:

- **What is one PC's own is in that PC's own folder, never in git.** The
  folder is `pair.state_dir()` (`~/.local/state/rgb`; on Windows
  `%LOCALAPPDATA%\rgb-hardware`), and the part a person or their agent
  writes by hand is `config.json` (`orchestratorgb/pc/config.py`, whose top says every
  part): `parts`, `ram`, `chain`, `launchers`. Nothing in it is taken on trust: a part
  that is wrong is said in words and left out, and a wrong config stops no
  light it does not name. `python3 -m orchestratorgb.pc.config
  check` says whether the file is right, and is run before a restart. A new
  thing that is true of one PC and not of the next (a program's name, a
  place on a bus, which devices it has) goes there, with a checker and a
  usual value for the PC that says nothing. It does not go into the code,
  and never into the repository as this PC's value. Beside the config
  stands `build.json`, how the PC is put together and what its 3D page
  draws, all of it handed to the page (`orchestratorgb/pc/build.py`, whose
  top says every part): data only, never code, and
  a file that is wrong anywhere is not used at all, the sample build
  (`orchestratorgb/pc/sample-build.json`) standing whole in its place, as it does where
  a PC has none. `python3 -m orchestratorgb.pc.build` says whether it is whole. And
  `pictures/` there holds the picture tools' two programs, playwright-core
  at the one version `orchestratorgb/pc/pictures.py` names and its Chromium: the tools
  take them from there and nowhere else, and `python3 -m orchestratorgb.pc.pictures
  install` downloads them there (the setup runs it at its step 1, without
  asking). `tests/` there holds the PC's own tests (AGENTS.md, "What goes in the repository, and what stays on the
  PC").
- **The app starts, opens, lights and lists what the config's `parts` names,
  and nothing else.** `orchestratorgb/devices/parts.py` is the shelf: every part the project
  can drive, by name, with the lights it brings. `app.py` starts each worker
  by it, the state and the API hold only those lights, and the engine has a
  stand-in for a device of a part the PC lacks. With no `parts` the app
  lights nothing and opens nothing. A new device is a new name on the shelf,
  a worker that starts only where it is named, and its lights in the shelf's
  entry ([ADDING.md](ADDING.md), [PARTS.md](PARTS.md)).
  A test names the parts of the PC it stands up (`State(None, [...])`;
  `PARTS` in `tests/sample.py` is the list of a made-up PC that has every
  part).
- **`python3 -m orchestratorgb.pc.found` only looks.** It reads what the PC says of
  itself (USB ids, `/sys`, `/proc`) and the app's own record of what is
  plugged in (`found.json` in the PC's folder, written by the keeper),
  sends no byte to any device and opens none, and prints the config's
  `parts` line and the build's `drawn` line for what it saw. Four parts are
  never "found", because nothing read without touching says they are there:
  `it8297-strip` and `it8297-fans` (a strip or fans on a plug of the board's
  light chip have no id), `trident-z-rgb-ddr4` and `icue-link-hub`. Those
  are the person's word (for `it8297-fans`, with the config's `chain`). Keep
  it so: a look that writes to find out is no look.
- **The twelve fans' layout stays in the code** (`orchestratorgb/map/linkmap.py`),
  twelve fans by channel, as the stage the three kept themes were written
  for (fan numbers are written into `anims.py` in dozens of places), and the
  part `twelve-fans` switches it on (how it is found: "The look that asks no
  program anything", below). Taking the fan numbers out of the kept
  themes would change looks that are approved as they are, and a PC's looks
  never change to get the structure right. What draws from a map instead is
  the other way (`machine.py`'s map, `rig.py` and the `themes/<theme>/look.py`
  looks), which is what another person's PC runs. A new look for anyone's PC
  is written there, never against `linkmap.py`.
- **The memory sticks' driver** (`ram.py`) opens no bus without the config's
  `ram` (the kind of stick, the board's own name as the PC gives it, the two
  addresses). With it, `ram.allowed` still refuses where the kernel names
  another board, more than one bus of the name, a bus that is not the
  `piix4_smbus` driver's, or a device of its own at a place that would be
  written to (`ram.Refused`; a refusal stands until a restart).
- **How a lit device is plugged in decides nothing**: a device on a fan
  hub and one on a plug of the board's light chip are mapped, drawn on the
  3D page, shown to a designer and lit by a theme the same way. The parts
  that bring devices onto a PC's own map are `parts.MAPPED`
  (`orchestratorgb/devices/parts.py`): `icue-link-hub`, every iCUE LINK hub
  plugged into the PC, and `it8297-fans`, fans chained on the second D_LED
  plug of the board's light chip, which the config's `chain` says, nearest
  the plug first (a plug cannot say what is on it). Whatever asks whether a
  PC has such devices asks `parts.mapped()`. Where a PC has any of them,
  `ownshow.run`, a thread of the app, runs `keeper.Keeper` beside the
  engine, handed what the engine plays (`telemetry.playing`) and the show's
  one clock, so those devices, the engine's own lights and a slave's show
  the same moment. Each is lit by that PC's own map from the themes' looks
  (`orchestratorgb/themes/<theme>/look.py`): a hub's devices as that hub's
  row, the plug's fans as a row of their own, which the keeper leaves for
  the chip's one worker to send (`plug_fans.py`, `case_strip.run`). The
  plug carries their lights alone: what turns those fans is not the app's.
  A hub that holds the twelve fans of `linkmap.py` is `twelve-fans`, which
  the engine paints, and a PC is lit by its own map or on that stage, never
  both (`config.check` leaves the parts of `parts.MAPPED` out and says so;
  it leaves `it8297-fans` out too where no `chain` is right).
  What holds:
  - On Linux the door to a hub (`linkhub.LinuxDoor`) refuses before it
    opens anything while a hub service runs, is set to start, or its port
    listens, or another program has the node open for writing (`held`,
    `linkhub.Held`). Nobody works round that refusal, in code or by hand:
    while a hub service stands on a PC its hub is that service's, and
    stopping that service is the owner's to decide.
  - The keeper listens to every hub before it takes any: if one of them is
    another program's (refused so, or one that answers another program:
    `linkhub.Busy`), no hub is touched, and the log says `left alone` and
    why. The hubs are kept together: one that cannot be opened, listened to
    or taken, or that fails later, has every hub handed back.
  - The keeper needs no hub, and what it lights on no hub never waits for
    one: the plug's fans (and on a slave its card's lights, its board's own
    light and its cooler's screen). Where it has any of those, the hubs are
    left out instead (said once), asked for again every five seconds and
    taken as it runs once every one can be had; "no hub is plugged in", or
    `left alone`, ends a session only where there is nothing else to light.
    On a PC whose config names no `icue-link-hub` it looks for no hub and
    opens none.
  - A hub's fans and pump are the keeper's by its own rule, and the floors
    are the hub file's (a fan never under 20, a pump never under 50, a
    pump at 70 until someone says otherwise). Where a hub has a liquid
    cooler the fans go by its coolant and no setting reaches them. Where
    none has, they turn at that PC's own fan number (`State.fan_number`:
    the settings' `fan_percent`, 50 on a fresh PC). Where a hub has
    something of a kind the hub file has never heard of, "no hub has a
    cooler" is not known and the fans are held at 70 (`Keeper.unsure`). A
    hub's speeds not coming for ten seconds still makes every fan loud.
    `GET /v1/own` says which holds (`fans`).
  - A paired slave with a part of `parts.MAPPED` listens to its master
    exactly as the keeper run by itself does (`keeper.Keeper.look` finds the
    pairing first). Nothing new crosses the line for it, and the rules of
    the door between the PCs (AGENTS.md, "What holds for every change") are
    untouched.
  - The keeper run by itself on a Windows PC (`python -m orchestratorgb.engine.keeper`, its
    task, its stop file; docs/WINDOWS.md) is not this and stays as it is.
- **The twelve fans' hub is the keeper's too** (`twelve-fans`). There is one
  holder of a hub in the code, `keeper.Keeper`, and the engine is one of
  the things that hands it a picture: `stage.Stage` (which is `engine.Hub`)
  is where the engine leaves each frame, with the Time Warp that frame asks,
  and the keeper's one thread for that hub sends the newest
  (`Keeper.play`). What holds for anyone changing it:
  - The colours are the engine's, byte for byte: nothing between
    `engine.pack_colors` and the hub changes one (`tools/verify/regress.py`'s
    `engine` holds each of the 328 lights, frame for frame).
  - One thread writes to a hub. Frames, speeds, readings and Time Warp all go
    through `Keeper.play`; nothing else opens the hub, and no second class
    holds one with a fan rule of its own.
  - A fan goes into Time Warp only behind a frame that asked it, every fan
    is taken out as the hub is taken and as the keeper stops, and the engine
    learns what the hub holds from the hub's own answers (`timewarp.Link`).
  - Each fan turns at its own number from the settings
    (`State.fan_numbers`: `fan_percent`, a fan's own percent, 100 in Tornado
    Mode), never under the hub file's floor of 20, and the keeper's rule for
    trouble is unchanged: the hub's speeds not coming for ten seconds makes
    every fan at least 70 %.
  - The power supply's volts and amps are asked once a second with the
    hub's own readings, one question behind a frame, and `psu.py` checks
    every answer. A power supply that does not answer never ends a session.
  - It never follows a master with these fans and never plays the looks for
    a map on them. A hub that does not list exactly the twelve fans is kept
    with the still colour, and it is said why.
  - docs/windows/hub.md, "The app with `twelve-fans`", says what a first
    try on a real hub must see.

## One app

The app drives a fans' hub, a mouse and a mousepad itself, by code of its
own in Python. No hub service is part of the project, and nothing in the
project speaks to one. The app's own hub file reaches a hub on Windows and
on Linux: the part `icue-link-hub` has the app take a PC's hubs by itself,
and the part `twelve-fans` has the engine's kept themes reach the hub the
same way.

**The app never fights another program for a device.** Where a hub service
(OpenLinkHub) runs on a PC or is set to start, it leaves the hub, the mouse
and the mousepad alone and says why (`linkhub.LinuxDoor.held`), because a
person's PC may have that program installed: it takes nothing of the hub, no
fan on it is lit, and its log, `keeper.log` and each fan's `reason` say why.
The fans on the board's plug are lit all the same: they are on no hub. The
thanks are in THANKS.md.

Taking such a program off a PC for good is the owner's to do, one line as
root, once, from the checkout's folder:

    sudo bash deploy/remove-hub-service.sh "$USER"

It stops and removes the service, its folder, its rule file and its user,
and puts the app's own rule file in place. It is for a PC that had that
program installed from its own package: SETUP.md sends nobody to it.

**The fans and the power supply's watts, through the app's own hub file**
(`orchestratorgb/engine/stage.py`, `keeper.Keeper.play`). One holder of a hub in the code,
the keeper, which the engine hands its frames to:

- The engine leaves each frame of the twelve fans, three bytes a light in
  the hub's own order, on the stage; the keeper's one thread for the hub
  sends the newest.
- Each fan turns at its own number from the settings: `fan_percent`, a
  fan's own percent through the API, 100 in Tornado Mode. No fan is set
  under 20 (the hub file's floor; the settings still take 10), and there
  are no fan profiles: a fan that a settings file has on one turns at
  `fan_percent`, and the API refuses a new one.
- Once a second the keeper asks the hub's speeds and temperatures and the
  power supply's volts and amps, one question behind a frame.
  `orchestratorgb/devices/psu.py` checks every answer, and the readings' file is kept. A
  power supply behind a hub is asked only where the PC has `twelve-fans`
  and `icue-link-psu`.
- Time Warp is set on the hub by the keeper, behind the frame that asked
  it.
- What `/v1/state` says of the hub under `observed` (its `serial`) and
  `/v1/psu`'s `hub_serial` give the hub by its serial's two ends, and
  a fan's `hardware_id` in `/v1/devices` its id's two ends: nothing in the
  project reads them for more than a name.
- What the app plays on a PC's own map (what `icue-link-hub` and
  `it8297-fans` bring onto it) is the looks made for a map (`rig.py`), not
  the kept themes. Those are the engine's, on the stage of
  `orchestratorgb/map/linkmap.py`, and reach the hub where the PC has
  `twelve-fans`. A PC has `twelve-fans` or a map of its own, never both.
- `deploy/99-rgb-app.rules` gives the app's group the hub's control
  interface, so that the app may take the hub from the PC's start on, also
  before anybody has signed in.

**Seen on one real hub** (a power supply's built-in iCUE LINK hub, firmware
4.1.656, with twelve fans and the power supply on it, 328 lights), by the
lists in [docs/windows/hub.md](windows/hub.md), "The Linux way to a hub":

- The hub answered and gave its firmware. One colour on every light for
  ten seconds: every frame acknowledged, and the hub handed back.
- Sent as fast as it would take them: 91.7 frames a second, each one
  acknowledged.
- A second program that asked for the hub was refused with the name and the
  number of the one that held it.
- An interrupt and a hang-up: the hub was handed back 0.59 s later. Killed
  outright: the hub was still driven four seconds later and took itself
  back within 49 s.
- The hub took each change of Time Warp in 262 to 281 ms.
- The hub's node was opened by the rule's group alone, with no grant to
  whoever was signed in, from the PC's start on.
- Not tried: the hub unplugged; the app killed outright while it holds the
  hub; a hub with a liquid cooler through the Linux door.

**The mouse's and the mousepad's lights, by code of the app's own.** Lights
only: the mouse's buttons and its DPI steps are never read or set.

- **The mousepad** (`orchestratorgb/devices/mm700.py`). The app writes the pad's lighting
  interface itself, for writing alone, and nothing else of the pad: its
  three lights at 40 frames a second, handed back to its own lighting when
  the app stops and for `onboard`, taken again after a pull or a failed
  write. While a hub service runs on the PC or is set to start with it, the
  app opens nothing of the pad and says who holds it. The rule file has one
  line for it (`deploy/99-rgb-app.rules`). [HARDWARE.md](HARDWARE.md), "The
  mousepad, lit by the app itself", has the reports and what is still not
  known.
- **The mouse** (`orchestratorgb/devices/nightsword.py`). The one way known to light it
  from the PC hands its DPI up, DPI down and sniper buttons to the PC: a
  program that lights it that way reads the mouse's input interface for
  them and sets the DPI step itself, and the app may read no button. So the
  app lights the mouse with those buttons resting. It writes the mouse's
  lighting interface itself, for writing alone, and never opens the one its
  movement and buttons come from: its four lights on every second fan frame
  (47.5 a second), handed back to its own lighting and its own buttons when
  the app stops and for `onboard`, taken again after a pull or a failed
  write, and left alone while a hub service runs or is set to start. While
  the app lights it, those three buttons do nothing. They carry nothing
  sensitive, and resting is their default; a person has to hear of it
  before `nightsword-rgb` goes into `parts` (SETUP.md, step 2), and a
  person's own agent may set DPI handling up later from
  [HARDWARE.md](HARDWARE.md), "The mouse, lit by the app itself", which also
  has the three reports and what a first real try must see.
- **The rule file** (`deploy/99-rgb-app.rules`) gives the app's group one
  interface of each of the two, interface 1, the one that takes lighting
  commands, and for writing only. Their other interface is named there as
  root's alone, and not left unsaid: the mouse's interface 0 is the mouse
  itself, its movement, buttons and wheel, and it can send keys; another
  lighting program's own rule file on a PC may have handed it to whoever is
  signed in
  ([HARDWARE.md](HARDWARE.md), "Ownership and timing"). Seen on one PC with
  the rule in place and no such program's package on it: interface 0 of the
  mouse and of the pad is root's alone, mode 600, with no grant, and the
  user can neither read nor write it; interface 1 of each can be written and
  not read. Whether the rule's lines hold beside such a package's own rule
  file was never seen.

**Every device the project knows, by name.** `orchestratorgb/devices/known.py` is one list
of each of them with its USB ids, marked added or not yet
(`python3 -m orchestratorgb.devices.known` prints it). `python3 -m orchestratorgb.pc.found` names one
it sees and says which; [ADDING.md](ADDING.md) tells a person's agent where
that device's code is to be found and how it is written into the app and
tried with the person watching. A device nobody here owns is not written
into the app ahead of time. A device behind a wireless receiver has a row
with no USB ids, as the memory has: `/sys` shows the receiver alone.

**The look that asks no program anything.** `python3 -m orchestratorgb.pc.found` finds
`twelve-fans` and `icue-link-psu` from the app's own record of what the hub
holds: `found.json` in the PC's folder, which the keeper writes each time it
takes the hubs. With no iCUE LINK hub plugged in, neither is found. With one
plugged in and a record that lists exactly one hub (the rows of a graphics
card and of the fans on the board's plug in that file are on no hub:
`found.on_no_hub`) whose list is `linkmap.py`'s twelve fans,
channel by channel and kind by kind, with nothing else on it but a power
supply: `twelve-fans` is found, as the app wrote it down when it last took
the hub, with the record's time; `icue-link-psu` where that list has one;
and the line for `icue-link-hub` says to leave `icue-link-hub` out, since a
PC has `twelve-fans` or a map of its own and never both. With no record, or
one that cannot be read, neither is found, and the line says that what is on
a hub is written down when the app first takes it, which `icue-link-hub`,
the person's word, brings about. A record that differs: not found, with the
first differences in words. No line carries a serial, and the look opens
nothing and writes nothing. For a mouse or a
mousepad its line says what stands in the app's way. `python3 -m
orchestratorgb.devices.mm700` and `python3 -m orchestratorgb.devices.nightsword`, the looks that open
nothing, call the device another program's and say the app would not light
it while this project's own app is the one that holds it;
`python3 -m orchestratorgb.pc.found` tells the two apart.

## The repository, and going public

- **Nothing personal goes public.** `python3 tools/verify/sweep.py` reads
  every tracked file, the tests and the pictures too, for what a machine can
  tell: a network address that could be a real machine's (every sample
  address in the tests is from a range kept for examples or made-up
  networks), a hardware address, an e-mail address, a home folder with a
  user's name in it, a token, a picture that carries notes of its own.
  `tests/test_sweep.py` runs it at every check. What no machine can tell is
  a person's to read: a serial number, a name, a place. No password or key
  is in the tracked files. A file git keeps out of every archive of the tree
  (marked `export-ignore`) is read for a token alone: it is in no release
  made as an archive, though a push or a clone carries it
  (`tools/verify/released.py`).
- **A public repository starts from a clean history.** Every commit carries
  the address of whoever made it, and a repository's history holds what was
  since taken out of its files. `python3 tools/clean_start.py` makes a new
  repository of one commit from HEAD's files, in a folder the person names,
  by the name and address they give. It adds no remote and pushes nothing.
  Tried on made-up values only.
- `.github/workflows/tests.yml`: every check on Linux at every change. On
  Windows, the tests known to hold there (`tools/verify/windows_tests.py`;
  the files left out are in `tools/verify/windows.toml`, each with its
  reason) run only when that job is started by hand: it does not pass on
  GitHub's Windows machine yet, and the file's top says what fails there.
- [PARTS.md](PARTS.md): every module the project has, with its file, what
  it was drawn or learned from and how sure it is.
- [MARKS.md](MARKS.md): every maker's name and mark the project draws.
- The licence and the copyright line are in [THANKS.md](../THANKS.md),
  "Licence", and in the README.
- The state directory is not in git: the fan layout, the settings, the
  backups. The repository is a copy of the code and its history, not of
  those.
- Making a repository public is the owner's alone: which name and address
  its first public commit carries, and the push.
