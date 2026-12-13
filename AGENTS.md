# Working on OrchestratoRGB

**Setting the project up on a PC, and not changing it?** Then this file is
not where you start: read [SETUP.md](SETUP.md), which is the whole path for a
first setup, and [docs/ADDING.md](docs/ADDING.md) when the PC has a part
nobody has added. Everything below is for whoever changes the project.

Read [README.md](README.md), [docs/API.md](docs/API.md),
[docs/HARDWARE.md](docs/HARDWARE.md) and [docs/VIEWER_API.md](docs/VIEWER_API.md)
first, and [docs/ENGINE.md](docs/ENGINE.md) before touching the engine, a
theme or the deck. Device limits live in HARDWARE.md. Many rules below are
about the 3D case viewer and what other projects rely on; the lights
themselves have a section of their own. [docs/README.md](docs/README.md) lists
every page with what it is for, and the main folders of code each have a short note
on what is in them and which page to read.

On Windows, read [docs/WINDOWS.md](docs/WINDOWS.md) first. Before any work on
a second machine, the network, the map of the lights or how the code is laid
out, read [docs/MULTI_MACHINE.md](docs/MULTI_MACHINE.md).

If the code disagrees with a line here, the line is wrong: say so and fix it
in the same change. Check a claim about a tool (a path, a flag, what a browser
can do) again before leaning on it.

## What goes in the repository, and what stays on the PC

The repository is for what is true for everyone who has this project: how it works, how
to set it up, how to add a part, what it must never do.

What is true of one PC is that PC's own, and is kept on it, never in the repository:
which parts it has and where they sit, what was tried on it and what was seen, what its
owner asked for and in what words, its plans and what is still to do there, its history.
`python3 -m orchestratorgb.pc.notes` prints the folder those notes are kept in. Notes on a page's
subject go in a file of the page's own name in that folder (this page's are `AGENTS.md`
there), so read that file beside this one before working on a PC, and write there, not
here, what you learn about it.

The code is split the same way. A module is code in the repository: a driver for a
device, a drawing of a product, a kind of fan or of case, a theme and its looks. How one
PC is put together of them is data in that PC's own `build.json`, beside its config:
what its 3D page draws besides its parts, where its fans and the things on its desk
stand, which graphics card is in which slot, what its own things are called and what
stands in the slave it leads (`orchestratorgb/pc/build.py` says what it holds, and
`python3 -m orchestratorgb.pc.build` what a PC's file says). So a number or a name that
is true of one PC does not go into the code: it goes into that PC's build or its config,
and the code reads it from there.

Tests are split the same way. A test is a rule, and the repository keeps only the rules
that are true for almost anyone who has the project: what keeps a PC safe (writing to the
memory sticks' light chip, a fan hub taken over and handed back, the pump's and the fans'
floors, the line between two PCs, the typist, every device handed back), the sandbox's
guard and the proof that no test opens a real device, the checks of a PC's own config and
build, what other programs rely on (the API, the lighting stream, the page in Home
Assistant's frame), and one short test for each driver, drawing, theme or tool that says it
does its one job, with nothing in it about how any one PC is put together. A test about one
PC (its layout, its hubs, what its themes show on its fans, its desk, what was once seen on
it) is that PC's own, and is kept in `tests` in the PC's own folder
(`~/.local/state/rgb/tests`; on Windows `%LOCALAPPDATA%\rgb-hardware\tests`), each file
named for what it holds with `_here` before its ending, never in the repository. When the
repository's files move, `python3 tools/moved.py <that folder>` brings them along by the
same table (`tools/verify/moves.toml`). Nobody writes rules ahead of time
for a PC they have not seen. You are free to write tests for your own change as you see
fit: one that holds for anyone goes in the repository's `tests/`, one about the PC you work
on goes in its folder, and both run with every check ("Checking").

Nobody can list every case ahead of time, so use judgement: would someone with other
parts on another desk need the line? What you learn that holds for every unit of a device
(how it is spoken to, what it does when asked) is for everyone, and is said without the
story of how it was found. The story is the PC's.

No page names a particular PC, person or place. A PC is "this PC", or its role where two
keep time together: master and slave.

## One project: other people's work, and the hub service

- This project reads as one thing. The people and projects it learned from
  are thanked in one place, [THANKS.md](THANKS.md), and it is the only one.
  Code, comments, messages and docs say what a thing does, in this project's
  own words: never "as X does", "from X's file", "upstream", "stock" or
  "official". Saying which part came from where makes the code confusing to
  read and slow to work in. When something is learned from another project,
  thank it in THANKS.md in the same change.
- The project is called **OrchestratoRGB**: an orchestrator whose last letter
  is the R of RGB, so one R there, and RGB in capitals. It is the name on
  the README, in `pyproject.toml`, on the fun facts page (`python3
  tools/funfacts.py`, whose logo sets R, G and B in their colours) and of
  the repository. **What a PC knows by an older name keeps it**, by the rule
  below: the services `rgb-app`, `rgb-viewer` and `rgb-screensaver`, the
  command `rgb-app`, the state folder `~/.local/state/rgb`, and on Windows
  `%LOCALAPPDATA%\rgb-hardware` (a paired PC's key is in it), the task
  "rgb-hardware keeper" and the firewall rules "rgb-hardware beat". Renaming
  one of those is a job of its own, and the owner's to ask for.
- What keeps another name is what the PC itself knows by that name: a path, a
  service, a user, a process, a setting, a wire protocol where it is spelled
  out (`/opt/OpenLinkHub`, `OpenLinkHub.service`, the user `openlinkhub`:
  what `linkhub.LinuxDoor.held` and `deploy/remove-hub-service.sh` look
  for on a PC).
  Keep those exact; a made-up name there would send the next reader nowhere.
- OpenRGB itself is not part of this project. It is never installed or
  started for it: the app writes the RAM and the board's strip itself
  (`ram.py`, `it8297.py`). THANKS.md has what was learned from its source.
- "The hub service" is a program that can own a fan hub's USB, a mouse and
  a mouse pad: OpenLinkHub. **The app drives all three itself**
  (`orchestratorgb/engine/keeper.py`, "The engine's picture"; `orchestratorgb/devices/mm700.py`;
  `orchestratorgb/devices/nightsword.py`), and nothing in the project speaks to that program
  or builds it. What is left of it in the code is the refusal: on a PC where
  such a program runs or is set to start, which `linkhub.LinuxDoor.held`
  reads from what the PC says of itself, the app takes nothing of the hub,
  the pad or the mouse, lights none of them and says so (docs/HARDWARE.md,
  "The mousepad, lit by the app itself" and "The mouse, lit by the app
  itself"). `deploy/remove-hub-service.sh` takes such a program off a PC for
  good; it is run with sudo, by that PC's owner. THANKS.md has what was
  learned from it.
- **One app, not two.** A lighting app that needs a second program beside it
  is not one app. What the app needs of another program is written again in
  the app's own language and put inside the app, the thanks stay in
  THANKS.md, and the other program is not kept beside it, in the code or in
  the docs. The rules of it:
  - The app stays in Python.
  - **Lights and cooling, never keys.** What is taken over of a device is its
    lights and, where it turns fans or a pump, their speeds and readings. A
    key, a button, a macro or a remap is never read or set (the app has no
    way to a keystroke, and that is a rule of the project), and a device's
    own way of working is left as it is wherever that can be done. The
    NIGHTSWORD mouse is where that could not be done: the one way known to
    light it from the PC leaves its DPI up, DPI down and sniper buttons to a
    program. Those three are held to be buttons that are not sensitive, and
    are off by default. So the app lights the mouse over its lighting
    interface alone, for writing alone (`orchestratorgb/devices/nightsword.py`); while it
    does, those three buttons do nothing; and the app still reads no button
    and never opens the interface the mouse's movement and buttons come
    from. Acting on those buttons is left to a person's own agent
    (docs/HARDWARE.md, "The mouse, lit by the app itself"). For the next
    such device the order is the same: where lighting it means the PC
    reading or handling its buttons, or leaves some of them dead, nothing
    is written until the owner of the PC it is on has said
    (docs/ADDING.md).
  - **A device nobody has in hand is not written ahead of time.** The
    project either supports a device or says how to add it, without that
    being annoying or confusing: whoever has the device adds it with their
    own agent. The app knows every such device by name (`orchestratorgb/devices/known.py`),
    says that it is not added yet, and sends a person's agent to the page
    that says how to add it. The list those names are kept in is also the
    place where one is ticked off when it has been written.
  - Nothing the project itself takes over on a PC is taken before what replaces
    it has been seen working there by its owner. Another program that lights or
    cools is not this: a setup has the person remove it first (SETUP.md, step 2).
- The whole project is GPL-3.0-or-later ([LICENSE](LICENSE)): the hub service
  and the OpenRGB source the strip's driver was learned from are under the
  GPL, which asks that work built on them is shared on the same terms. The
  copyright line is in [THANKS.md](THANKS.md), "Licence", and in the README;
  write the name on it exactly as it stands there, comma and all.
  `orchestratorgb/page/vendor/three` is the only code here not written for this project;
  its own licence file stays beside it.

## More than one machine

[docs/MULTI_MACHINE.md](docs/MULTI_MACHINE.md) says how more than one machine
plays together. Of it this is built: every file loads on a machine without
any one PC's hardware or Linux (`tests/test_loads_anywhere.py` holds it); a
Windows PC drives its own hubs; and the beat: `orchestratorgb/link/beat.py` and
`orchestratorgb/link/beatlink.py` are the line, `orchestratorgb/link/pair.py` and `orchestratorgb/link/role.py`
how two PCs come by its key (the owner's own PIN, pair mode), and a PC set
up as the master tells its slave what it plays on every beat
(`orchestratorgb/link/leading.py`, a thread of the app; `telemetry.playing` is what the
engine says it plays, once a frame). `orchestratorgb/link/follow.py` is what a slave
shows from that before it has a map. What holds for new work:

- Do not fit new work tighter to one PC. The project is made to be packaged
  for anyone, so it has to be scalable and modular. Where a light is and how
  many there are is data another person's machine could also supply, not
  code.
- The same app goes on every machine, which is then the master or a slave.
  No picture crosses the network: a slave draws its own lights from the time
  and the settings the master gives it.
- Numbers over the network, programs by git. Nothing that is run ever arrives
  over the network, and the master opens no port for a slave.
- The beat's line is the only door between machines, and its rules are not
  loosened to make something work: a slave listens on one address and port
  for one master's address and one key; every line a slave takes is
  checked by `beat.check`; **a slave says nothing, and the master reads
  nothing a slave sends** (`beat.py` has no message of a slave's,
  `beatlink.Listener` writes none, `beatlink.Caller` throws away unread
  whatever arrives; only the seal's handshake and the network's own receipts
  go both ways, and they are the system's); no message carries a key press,
  a file's name, a command or a place to fetch from; no key is ever printed,
  logged or put in a message, a commit or these docs, and no address is
  written into the repository. The master's PIN is the owner's to type into
  the program themself (`python3 -m orchestratorgb.link.role`): never ask for it, never
  take it in a message, and never open the file a PIN or a key is kept in.
  The whole point is that the owner does not type it into a language model,
  and that a model is never able to read it. The programs that need a key
  read it themselves; to check one, ask whether the file is there and its
  owner's alone, not what is in it. Security and planning are the lead
  model's from the start: work on this door is the lead model's own, not
  handed to another agent. **Nothing a slave sends is to be added, however
  small (a temperature, a speed, a version), without the owner's word**; and
  say of this line that a slave never calls and never answers, not "listen
  only" in passing: words like those once stood in the notes while the code
  still answered, and the two drifted apart (docs/MULTI_MACHINE.md, "What
  may cross the network").
- The mapper is how a master maps a slave's lights, and its path is part of
  that door: the page `http://127.0.0.1:27602/map` (`machine-map.html`,
  `machine-map.js`) -> the viewer's `POST /api/map` -> the app's `POST
  /v1/machines/order` (`leading.Slaves`) -> the line's `test`, `entry`,
  `forget`, `air` -> the slave's `machine.Mapper`. Nothing comes back: as an
  order goes out, the app does it on this PC's own copy of that slave's map
  (`leading.Copy`, the same `machine.Mapper`), and the page shows the copy.
  The same page also maps the PC it runs on, where that PC has devices on a
  map of its own, however each is plugged in (a part of `parts.MAPPED`:
  `icue-link-hub` for its own hubs, `it8297-fans` for fans on the board's
  light plug): an order whose `machine` is `"own"`
  (`map_order.THIS_PC`) takes the same path as far as the app and ends
  there, done on this PC's own map by the keeper's own `machine.Mapper`
  (`ownshow.Shown.order`). **It goes on no line**: no caller is handed it
  and no message of the beat is made of it (`tests/test_own_map.py` holds
  that with every socket set to raise). On a PC with none of those parts
  such an order is refused by the viewer and by the app, as any unknown
  machine is. Who may send an order is no wider for it.
  docs/MULTI_MACHINE.md, "The map over the line", has the rules; what
  holds for anyone changing it:
  - one contract, `orchestratorgb/link/map_order.py`, read again at every hop, and each
    hop forwards only what it rebuilt;
  - a test is the name of one of `machine.py`'s pictures, never a colour or
    a frame; every string in a map message is matched whole against a short
    pattern (`beat.py`), so none can be a file's name, a command or an
    address; a slave is a number on the page and in the API, never an
    address, and this PC itself is the one word `"own"`;
  - the slave checks each message again as if typed there, and the master
    draws from its copy of a slave's map only what it knows itself; on the
    page the copy is only ever text;
  - `POST /api/map` takes an order only from a browser on the master, on
    this viewer's own page (a loopback address, a local name, this viewer's
    own `Origin`). Home Assistant cannot map; do not widen that door
    without the owner. It is the same door on a PC that is on its own and
    maps only itself;
  - where a light is drawn comes from `machine.lights` and the colours from
    `machine.split_colour`, in the viewer (`fan_map.drawn_map`): the page
    never works out a light's place, and draws a change only when the app
    has done the order on this PC's copy (for this PC itself: on its own
    map, as the app's `GET /v1/own` then tells it);
  - a slave is asked nothing and tells nothing. What the 3D view draws of a
    slave, with or without a mapper open, is this PC's own copy of its map,
    kept beside that slave's key: it stands through a restart, that PC
    being off, a new pairing, and the pairing going. A device that PC
    gains, loses or moves reaches the copy by git, from whoever works on
    that PC; nothing is built for taking that in yet;
  - the drawn fan never turns and the real lights do: the "split" picture
    is drawn by the slave from the entry (`machine.split_colour`, by where
    `machine.lights` puts each light), so a right entry shows one white
    light at the bottom of the outer ring with a short green tail on the
    glass side, and the page's buttons change the entry. Nothing drawn for
    a placed device may come from its turn or facing: the diagram stands
    still, a straight line up and down, and the person turns the real
    lights until they match it. Whoever keeps a test picture must keep it
    by the order's `sits` too;
  - the tail is what says which way round a device is (a single light
    looks the same in a mirror), and the facing's button moves the tail
    across and leaves the white light where it is. What the lights show is
    where each light is and which way round they run, and nothing more:
    **nothing is worked out from them about which way a fan blows**, on the
    page or anywhere (a QX's two faces look alike from either side, and a
    reverse-blade fan pushes the other way). Intake or exhaust is the
    owner's word, said with two buttons on the page and kept in the fan's
    entry as `air` (`machine.say_air`, the line's `air` message), as the 3D
    page's fan editor has it for the twelve fans. Saying it turns the fan
    round for the lights by a normal fan's rule, and the tail's button
    stays the last word on the lights;
  - a device whose lights can be turned by themselves is a device of its
    own in the map: the cooler and its screen cap (`kinds.apart`), each
    with its own place (`cpu`, `cpu-cap`), lit alone and turned alone;
  - a click on the page takes what is drawn on top where it lands: a placed
    device before any ring; of a place's two rings the inner one is drawn
    inside the outer one and takes a click inside it (a click on a fan
    under the radiator, seen from the top, once wrote the chosen fan into
    the free place above it);
  - try a change to the page's clicks or drawing with
    `tests/test_machine_map.mjs` (the page's own code, headless) first, then
    with `python3 tools/map_trial.py` (a made-up slave on this PC, the real
    path; `--own alone` or `--own master` for a made-up PC that maps
    itself), before a real slave is asked.

  The slave keeps its map, for its own lights. The master keeps a copy of
  its own (above), and the mapper's page works on that copy.
- A look that must match across machines takes its colours only from the show
  time and where the light sits: no dice rolled while it runs, no memory
  between frames. The three `themes/<theme>/look.py` looks keep it (the keyboard's
  too, drawn from the show time). The kept ember and firefly do not:
  `kb_looks.py` reads their scene's own state, which rolls its dice at each
  start, so two engines would show two keyboards. One engine draws the one
  keyboard, so nothing shows it; a look
  written for more than one PC must not lean on a kept scene's state.
- Themes are written after every machine and device is set up and mapped:
  that order matters in the flow. Before a machine's looks are designed, the
  designer is given a view of the whole render ("The lights and the engine",
  its first rule).
- The structure is made right first and tried on another machine after, in
  slices, each proven before the next. A PC's looks never change to get
  there.
- Whether a repository of this project is private or public is its owner's
  to say, and making one public is theirs to do; docs/MULTI_MACHINE.md, "The
  repository, and going public", says what must be swept first.
- A master's page draws its slave on the desk beside it (the drawing
  `second-pc`; `createSecondPC` in `case-second-pc.js`), from this PC's own
  copy of that slave's map. Where the map names the 7000D, the Corsair 7000D
  AIRFLOW stands there, with what this PC's build names for it (`second-pc`
  in `orchestratorgb/pc/build.py`: a power supply in its bay, its cable cover, its board
  and what stands on the board); a slave in any other case stands in the
  plain box ("Anyone's PC", below). [docs/PARTS.md](docs/PARTS.md) has each of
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
  - What goes to the real cooler and card is two files' work:
    `orchestratorgb/devices/coolerscreen.py` (our own pictures on the screen, a JPEG of 480
    by 480 at a time) and `orchestratorgb/devices/cardlights.py` (a still colour for each
    lit part of a graphics card; it never tells the card to keep one, so the
    colour its owner saved in the card stays theirs). A card's numbers
    (temperature and the rest) are not read, and are not to be built
    unasked.
  - The LX140's lights (`FAN_KINDS.LX140`) are byte for byte the first
    drawing's (`lights: 'drawn'`), not where the real fan's are
    ([docs/PARTS.md](docs/PARTS.md) has both): moving those lights changes a
    look the page has, and is the owner's to decide.

  A drawn slave has two tabs of its own ("The tabs", below), and stands
  whole in the Desk tab.

## Anyone's PC: what the app knows for sure, and what a person says

The project is made for anyone's PC
([docs/MULTI_MACHINE.md](docs/MULTI_MACHINE.md), "For anyone's PC"). The
rule is simple: the app reads what it knows for sure, and a person guides it
on what it does not. The capability and the instructions are the app; the
config and the build are each PC's own; and every drawing ships, since the
files are there. A person installs it by telling their own agent to fetch the
repository; [SETUP.md](SETUP.md) tells that agent what to do and what to ask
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
  asking). `tests/` there holds the PC's own tests ("Checking").
- **The app starts, opens, lights and lists what the config's `parts` names,
  and nothing else.** `orchestratorgb/devices/parts.py` is the shelf: every part the project
  can drive, by name, with the lights it brings. `app.py` starts each worker
  by it, the state and the API hold only those lights, and the engine has a
  stand-in for a device of a part the PC lacks. With no `parts` the app
  lights nothing and opens nothing. A new device is a new name on the shelf,
  a worker that starts only where it is named, and its lights in the shelf's
  entry ([docs/ADDING.md](docs/ADDING.md), [docs/PARTS.md](docs/PARTS.md)).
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
- **The twelve fans' layout stays in the code** (`orchestratorgb/map/linkmap.py`), as
  the stage the three kept themes were written for, and the part
  `twelve-fans` switches it on. Taking the fan numbers out of the kept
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
    the door above are untouched.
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
  tower ("New hardware must never break the view", below). A new
  page file is added to `fan_map.ASSETS`, and the viewer restarted, before a
  page imports it.
- **A mapped PC is drawn one way, whoever it is**: `createMappedPC` in
  `case-second-pc.js` draws a slave beside the desk (`createSecondPC`: the
  7000D with the parts drawn for it, "More than one machine" above) and the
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
- **[SETUP.md](SETUP.md) is kept true like code.** Every command in it has
  been run, on a real PC or on a made-up one, or is marked as not tried and
  on what. A change that makes a step of it false mends the step in the
  same commit. It asks a person for nothing the app can read for sure, and
  it never has an agent type a PIN, read a key, stop another program's service
  or install a root file by itself: those it hands to the person, in words.
- **The setup page is tried on a PC that does not exist** before a change
  to it is called done: `python3 tools/walk/pc.py` puts every command of
  SETUP.md on a made-up PC with a made-up hub, or with no hub and fans
  chained on the board's light plug (`--plug`), in the test sandbox's PC of
  its own (`docs/WALK.md` says what is faithful and what is not).
  A cold try is a fresh agent that is handed the repository and that
  prefix and nothing else, with someone playing the person from what the
  made-up hub or light chip was really sent (`--seen`). It proves the
  page's words and their order, never a real device. The agent's own file
  tools and any command typed without the prefix act on the real PC: say
  so in its brief, and check the real config afterwards.

## The lights and the engine

- **Whoever designs a theme is shown the whole render first.** On a major
  rework of a theme and on a new theme, the designer has a real view of the
  entire render. The digital copy is good enough to give the high-level
  context; it does not have to be perfect, and the engine dictates the very
  low-level things. This rule is crucial. What it means for anyone, person
  or agent, who makes a new theme or reworks one in a large way:
  - Before a line of the theme is written, the designer knows everything
    that is lit, on every machine: each device, where it sits in the room,
    which way it faces and how it is turned, which way its lights run, and
    what stands beside what. It does not have to be exact. A brief for
    theme work that leaves an agent without this is a faulty brief.
  - **The designer is handed the map itself and the 3D copy to paint on,
    never a description of them.** An x-ray is a copy of the map as a
    picture and a page is a copy of it in words, and a copy is right only
    until the map changes: a written page is weak and goes stale. The map
    is built, so the map is what conveys it:
    1. **The map itself, asked fresh.** The designer asks the code where
       every light is and is told what the engine paints with, at that
       moment. Nothing about where things are is written down for it.
    2. **The 3D copy as a canvas.** The designer lights whatever it likes
       on the drawn machines (one fan red, its own theme at second 12) and
       is given pictures back, from the owner's seat and from wherever
       else it asks. That is how it learns the setup, the way a person
       maps a PC's fans with one white light, and how it checks its own
       work.

    A designer that wants a sketch, a list or notes makes them itself from
    these two; nobody chooses its view for it. No x-ray is to be built, and
    no page about where things are is to be written for designers.
  - **The view is context. It is not an order to make one whole-scene
    theme.** A designer that is shown the whole picture tends to build one
    coherent thing every single time, and nothing forces that. The best
    scenes probably have a mix: single parts beautiful by themselves, and a
    whole scene as well. So a theme may make single parts beautiful by
    themselves, tie the whole scene into one, or do both, and which is the
    designer's to choose for that theme. A brief must not ask for "one
    coherent scene" as if it were the rule, and whoever judges a theme must
    not mark it down for parts that go their own way.
  - **How a theme reaches its lights is the designer's too.** That nobody
    writes light numbers into a theme by hand is not a rule: it would box a
    designer in. What holds: the engine can tell a theme where every light
    is (`linkmap.py` for the twelve fans, `machine.lights` for a mapped
    machine), so a designer does not have to count lights or know a PC's
    wiring to make something; and a theme is free to speak to one fan, one
    ring or one light outright when its idea wants that.
  - The one thing that does bind comes from keeping machines in step, not
    from taste: what is meant to happen at the same moment on two machines
    takes its colours from the show time ("More than one machine", above).
    A part that is one machine's own business is not bound by it.
  - **Things that react to each other stay open to a theme, across the
    machines too.** A look that only reads the show time has no memory, so
    "this firefly nudges that one and they fall into step" cannot be
    written that way directly, and there are two ways round it
    (docs/MULTI_MACHINE.md, "Things that react to each other"): write how
    it ends up as a curve of the time, or let the master do the real
    nudging and put its moments on the beat, which the slaves follow and
    never answer back. `themes/firefly/kept.py` does the second on one PC already, for
    its far fireflies, the mouse and the stand. Not built: the beat carries
    no such moments to another PC yet. A designer may ask for either;
    neither is a reason to keep a theme plain.
  - **The monitor is a member that joins when called.** It follows the
    orchestra when it is there, and the theme works without it. That is
    how it stands and how a designer is to treat it: its wallpaper (the
    screen saver) shows only when the owner starts it, follows whichever
    theme the lights play, and no light waits for it, so every theme must
    be whole without the screen. Not built: the wallpaper keeps its own
    time (it reads the theme about once a second and nothing of the show
    time), so a moment on the screen cannot be made to fall with a moment
    in the fans yet.
  - **The Corsair logos on the desk are one voice, inside each theme's own
    music.** All the Corsair logos in the room are on one string, playing
    their own game: it shows that they are one, and lets each piece keep
    its own beauty. So in every theme the four logos that light by
    themselves (the middle block of the keyboard's bar, `kb_looks.LOGO`;
    the mouse's palm, `nightsword.LOGO`; the mousepad's hub, `mm700.LOGO`;
    the stand's post, `st100.LOGO`) show the same colour at the same
    moment; what they do is the theme's own, taken from its own clocks and
    moments, never from a clock, timer or schedule of the logos' own (no
    second mechanism, and no play settled ahead of time); it is bold enough
    to read among all the room's lights, where nobody picks up a small
    nuance; and it is found by watching the theme run, not settled on paper
    first. The fans' logos are left out: a QX fan's is lit only by the ring
    that lights its blades. It is in the three themes' new looks
    (`logo_heat` in `themes/ember/look.py`, `logo_bead` in `themes/beads/look.py`,
    `Scene.logo` in `themes/firefly/look.py`), with every other light shown
    unchanged; the kept looks do not have it. The four stand at equal
    brightness (each look's `LOGO_LEVEL`, `LOGO_TRIM` or equal colours at
    one).
  - **What of those two stands**, so that nobody takes a plan for a thing
    built:
    - A mapped machine's map can be asked: `machine.lights(found, held)`
      gives every light's place in its case's millimetres, from the map
      its owner made on the mapper's page (docs/MULTI_MACHINE.md, "The
      map"). New themes are built on that kind of map.
    - A PC with `twelve-fans` is not mapped that way. The three kept themes
      paint on `linkmap.py`, a flat sketch of the twelve fans made by hand,
      and the 3D view places the same fans from a layout of its own
      (`fan-layout.json` in the state folder, set on the page). Those are
      two copies, kept in step by hand. They work and the kept themes stand
      on them; this rule asks for no change to them.
    - **The tool for both is `tools/twin.py`** (its top comment is the
      manual). `python3 tools/twin.py map` prints the map as the code holds
      it at that moment: this PC's lights, its own map of the devices on its
      hubs and on the board's light plug (as the app makes it from the PC's
      own folder), and each slave's written-down map, each map drawn by the
      code the 3D view uses, every light with its place; and, read off the
      3D page as it runs, where the page draws each light of this PC (the
      desk's too) and of each mapped PC, in one frame, the page's own
      millimetres. For that it stands the page up in a headless browser, as
      `look` does: run it under a memory cap ("Checking").
      `python3 tools/twin.py look PAINT.json --out DIR` shows a painting on
      the real 3D page and takes pictures: any colours on any light of this
      PC, of the devices on its own map and of a slave's devices, one frame
      or many (a theme at second 0, 0.5, 1, ...), from the page's own views.
      It stands up a viewer of its own with nothing behind it but the
      painting: the live page, the app, the PC's devices and the slave are
      not touched or asked. What it takes is colours, not a theme: how a
      designer makes them is the designer's. Nothing turns in it, and the
      monitor stands in the desk view with its glass dark. Both describe
      this PC as its own config and build have it, whatever it has and
      however its devices are plugged in, and say in words where nothing
      of it is mapped yet. The PC that has every part and every drawing
      stands only when asked for by name (`--every-part`), for work on the
      project's own themes, never in place of a PC.
    - This PC keeps its own copy of each slave's map (`leading.Copy`, beside
      that slave's key; a slave tells nothing), so the map can be asked
      while that PC is off.
    - What an owner's eye knows through the real glass (which spot shows
      its lights best, say) is in neither the map nor the 3D copy. That
      reaches a designer only as the owner's own words in the brief.
- **A theme is thought again for the whole setup when the setup grows.**
  When enough devices have been added, a theme is thought semi fresh for the
  new structure, keeping its essence; the tendency to rebuild on top of what
  is there, device by device, is to be resisted. So a theme's old code is
  something to read, not a base to bolt the next device onto. **The themes
  an owner has stay live and untouched, and each new one is on trial beside
  its old one** until they have looked. How it is built:
  - One file a theme, `orchestratorgb/themes/<theme>/look.py`, holds both halves. `Look` is
    the theme on a mapped machine (a slave, or a PC with a part of
    `parts.MAPPED`, however its devices are plugged in): handed
    every light with its place, it gives colours from the show time alone
    (`orchestratorgb/themes/rig.py` is where it plugs in, and its top is the contract).
    That machine lights itself through it (`keeper.py`, `see_map`) and a
    master draws that machine on the page through the same code
    (`fan_map.py`, `rows_of`), each through a copy of its own. A theme with
    no Look is the plain picture (`follow.py`), never dark. Every colour of
    every frame of a Look is checked, and a frame it cannot give is the
    plain picture for that frame alone, decided by the frame's show time,
    devices and theme, never by what either copy drew before
    (`rig.Machine.row`). So with the same code and the same map the page
    falls back where the real lights do; what can still differ is in
    docs/MULTI_MACHINE.md ("A Look that fails"). The brightness, the fade
    between themes, Time Warp's colour and its hold on the theme's picture
    stay `follow.py`'s for every look.
  - `Scene` is the theme on a PC with `twelve-fans`, an engine scene like
    those in `anims.py`. What must fall together with the other machine
    takes its time from `Frame.show`, the show time of the frame: the app
    makes one show clock (`beat.ShowClock`) and hands it to the engine and
    to the beat.
  - The trial: `python3 -m orchestratorgb.themes.rig` says which themes show their new
    look here, `... new` and `... kept` (with or without a theme's name)
    turn them. The running app sees it within a second and fades as between
    themes; nothing restarts. The choice is a file in the state folder
    (`looks.json`). A new look that ever fails gives way to the kept theme
    in that same frame and is written down as failed, so a restart does not
    try it again (`engine.Guarded`). Failing is any of: raising; drawing what
    is not a light (a list of the wrong length, a colour not three finite
    numbers) or a Time Warp no fan can be sent; its palette failing where
    the deck's screen asks it; its file not loading, or the look not being
    made; also while a switch fades it out (each of these, unguarded, crashes
    the app into the same look on every restart). Whoever mends one says
    `new` again: when the trial turns a theme new, the app reads its file
    again if it has changed (`rig.scene_class`), so the mended look is tried
    without a restart. Nothing else loads a changed file into the running
    app (a theme key does not), and the theme's Look for a slave and its
    cooler screen's picker wait for a restart. A slave is not asked: it
    shows a theme's Look whenever its copy of the code has one.
  - The three looks, each its theme's essence for the whole setup:
    - Ember (`themes/ember/look.py`): each PC a hearth burning the same fire. By
      place: low fans the coal bed, stacked fans flames, flat top fans the
      chimney, the lone rear fan the flue; a mapped PC's card three coals,
      its cooler the heart, gold at its hottest. Both breathe by one
      bellows, roar together (the roar's starts are read off the show time
      with `hashf`, 70 to 140 s apart) and catch together when ember is
      chosen (`chosen`). Screen: the fire's sparks as one flock that bursts
      with the roar, 450 frames at 20 a second.
    - Beads (`themes/beads/look.py`): one rain on everything. Drops gather where
      a machine's lights hang lowest, fall and splash, and what they land
      in answers; about every 100 s a heavy drop lands on both PCs at the
      same instant. On a mapped PC with a cooler the radiator fan gathers
      the bead, it falls on the cooler and blooms in the card. Screen: a
      soap film in the cooler's ring that each drop falls into, 398 frames
      at 15 a second.
    - Firefly (`themes/firefly/look.py`): one summer night, each tower a grove
      under its own moon (the rear fan of the twelve; a mapped PC's
      cooler). Each grove falls into step, the two call and answer half a
      beat apart, burst together and drift apart, about 100 s a round; the
      falling into step is written as curves of the show time, nothing on
      the beat. Screen: the wallpaper's own moon, crossed by the lights'
      clouds, 263 frames at 10 a second.
    - **Where the twelve fans' lights are, for a theme: the engine's
      answer, not the page's drawing.** The twelve fans have no map of the
      mapped kind, so each of the three works their places out, in its own
      file: a fan's middle and turn from the page's saved layout
      (`fan-layout.json`, with a copy to fall back on), a light's angle
      round its ring from `linkmap.py`, on all twelve fans. The three come
      to one answer.
      Mending a theme to the page's drawing instead is wrong on the real
      fans, because the page has only fan-2, fan-15 and fan-18 set by eye
      (`fan-layout.js`, `LED_FACE_DATUM`) and draws the other nine with
      their first light at the top, where `linkmap.py` and every kept theme
      have it at 120 degrees. **So on the page nine of the twelve fans show
      every theme turned**, and a theme is judged there on fans 2, 15 and
      18, on a mapped PC, and then on the real fans. Where a light is, is
      known when the owner has seen it, and a photo of a test frame settles
      the nine.
    - **A change of theme lands in step on both machines.** On a PC with
      `twelve-fans` a change rolls out from the deck and reaches the fans
      0.41 to 0.69 s after the key (`engine.FAN_DELAY`), by design. A
      follower that began at once would be ahead of it, by a quarter to
      half a second. So a follower begins `follow.ROLL` (0.58 s) after the
      change was chosen, in the middle of those fans, and fades for the
      same 1.2 s; a change replaced by the next goes on under it, as on the
      master's fans (no step however quickly the keys come); the cooler's
      screen takes each new picture as the lights half turn to it, by the
      show times alone: keys pressed quickly step it through each theme
      that began, never one taken back before it began (within
      `follow.ROLL`) and never back, however late a beat is heard. The wait
      is the fix and is on purpose.
    - **No light is blacked out to make a point**: a look gets its point
      across by dimming, not by blacking LEDs out. Firefly's look never
      puts a light out (its dimmest single light is 27 of 255); the rule
      stands for every look, and against making that dark deeper.
- More impressive is welcome; gimmicks are not. A theme gets better inside
  itself (colour, motion, light and shadow, timing). No light reacts to
  sound: the one thing in the project that moves to a voice is the deck's
  dictation page, which is there to show that a microphone is on ("The deck's
  dictation page", below), and no light follows it. Time Warp woven into a theme is a gimmick and is not done; read
  [docs/TIMEWARP.md](docs/TIMEWARP.md) before touching it. The deck has a
  Time Warp page, a quick way to turn Time Warp on across all fans in a
  picked colour: fan-wide, chosen by hand, separate from every theme
  (`warp_page.py`, `fanhold.py`). While Time Warp is on, the left dial turns
  the held fans' blades instead of the brightness and every light is at
  full. A new place reaches the fans no sooner than
  0.8 s after their last change (`timewarp.MIN_STATE_S`, `fanhold.Hold`),
  the newest winning, and the beat says the place they are asked; Off is
  never held back, and the page is not held to the hub's budget for scenes
  (docs/TIMEWARP.md says why). The RAM and the board's three lights stand in
  a picked colour too, and nothing else does: `warp_match.py`, a tint over
  each light's own look that comes and goes with the fans; the theme's
  picture is not matched. Those lights are at full numbers beside
  fans that Time Warp shows about a fifth as bright; nothing is dimmed to
  hide it (docs/TIMEWARP.md, "The RAM and the board in the picked colour").
  A slave follows the page: a picked colour, and the theme's picture too.
  The master says the show time of the frame its fans took their picture
  on, in a message of its own (`beat.hold`), and the slave holds its own
  fans on its own picture of that moment; no picture crosses
  (docs/MULTI_MACHINE.md, "Time Warp on the theme's picture"). The theme's
  picture held on a slave's fans is not yet seen on real fans.
- No speed-up may lower quality or a rate: not the deck's JPEG quality, colour
  depth, a frame rate or how often sensors are read. Faster means the same
  output for less work.
- For a look, never hand the owner a menu of directions. Give each theme its
  own idea and show a rough version early. Questions about behaviour (what a
  key does, when a thing starts) are still fine as concrete choices.
- The keyboard is the themes' own. Each of the three paints it through
  `render_kb` (`orchestratorgb/themes/kb_looks.py`): ember's coals and sparks, beads' drops
  off the top bar, firefly's meadow under the bar's sky. Nothing on it
  reacts to what is typed: the app cannot see keys and must not
  (docs/HARDWARE.md). Judge a keyboard look off the hardware first, with
  `python3 tools/kbview.py` (stills, a strip over time, the largest one-frame
  jump), then on the keyboard.
- Before changing a scene, a look or anything the app draws or sends,
  `python3 tools/verify/regress.py` proves what was meant to stay the same
  did (HEAD against the working tree over every surface it has, `--list`
  saying what each holds, `--expect` naming the ones the change means to
  change). `tools/regress.py OLD/orchestratorgb
  NEW/orchestratorgb` is the old command for the scenes alone.
- One engine owns the hardware. `python3 -m orchestratorgb --no-hardware --port 27601`
  is the safe way to run a second one. `tools/synctest/harness.py` fakes the
  hub, mouse, deck, strip and RAM, the headset stand, the mousepad, the light towers and
  `engine.run`'s `timewarp.Link` too (`tests/test_synctest.py` runs it with
  the device nodes, the live ports and the launchers refused). It fakes
  every one because a harness that opens a real device takes it from the
  live app: one that opened the real stand and pad took the pad from the
  live app on its exit, until that app was restarted. The Link sends nothing
  itself.
- A test that sends deck key 3, 4 or 5 through a real `Controls` must mock its
  `shortcuts`, or every test run opens a real app. Key 6 needs its `monitor`
  mocked (a real press blacks out the monitor) and key 7 its `screensaver`.
  Key 8 opens the Time Warp page, which then has every key, so a test that
  presses keys after it mocks all three just the same
  (`tests/test_warp_page.py` checks the page lets none through). Key 0 opens
  the number pad page, which has every key too and types: a `Controls` has no
  typist until it is handed one, so a test cannot type. Never hand a test a
  real `numpad.Typer` ("The deck's number pad" below). Key 1 starts a
  dictation where a `Controls` has a line to a dictation service, and it has
  none until it is handed one, so a test cannot turn a microphone on. Never
  hand a test a `dictation.Line` to a PC's real service: a test's service is
  a thread on a socket of its own (`tests/test_dictation.py`).
- A test that runs `engine.run()` fakes `engine.Hub` (and `timewarp.Link`).
  Neither sends anything by itself: only a keeper that was handed a hub's
  door does, and a test hands it a made-up one (`tests/test_stage.py`). The
  reason for the rule: tests with a real Link once took every fan out of
  Time Warp on every run, the owner's held fans too.
- Where an LED is, or what a light looks like, is known only when the owner has
  seen it. Leave a test up until they answer, and write "confirmed" only for
  what they said they saw.

## The screen saver

Read [docs/SCREENSAVER.md](docs/SCREENSAVER.md) before touching it.

- It is painted live, never recorded: nothing here is compressed, and a
  5K 165 Hz film without compression is about 330 GB a minute. Each frame
  is drawn at the monitor's own size and must hold the budget `bench`
  checks (a median of 4.5 ms at 5120 × 2160).
- `python3 -m orchestratorgb.screensaver show` takes over the owner's monitor. Never
  run it from a test, and say so before running it by hand. With `--hold`, as
  the deck's key runs it, it takes their keyboard too ("it holds the
  keyboard", below).
- `shots`, `strip` and `bench` draw off-screen on the monitor's own card,
  never on another: on a PC with more than one graphics card the others may
  be doing work of their own (running AI models, say), and a measuring run
  there makes a card hot and loud for nothing. While the screen saver is
  showing they do not draw at all. They look as they start, again once
  their turn on the card comes (`tools.take_card`), and about once a second
  while they draw (`tools.Lookout`). If it starts mid-run, `shots` and
  `strip` wait for it to end and go on (their pictures come out the same),
  `bench` stops and says so (a timing beside it is spoilt), the scene tests
  skip, the cooler-screen painters wait, and `tools/twin.py` stops and
  keeps the frames done. A tool that looks only as it starts is not enough:
  a measuring run that went on drawing beside the screen saver held it to 5
  to 41 frames a second for minutes. On its card they would make its
  picture stutter, and they never move to another card by themselves: an
  owner turns the screen saver on often and without a word, and each time
  that would put test pictures on a card that has other work. `--card`
  still names a card outright; ask the owner first. Look before saying what
  is running (`systemctl --user is-active rgb-screensaver`), and never from
  a check made earlier.
- Work goes to the card in short pieces. The driver resets the card when one
  job runs longer than about two seconds: a three-second bake handed over in
  one piece on the monitor's card lost its drawing context. A bake hands
  over each stage by itself (`mark` in ember), which also gives the desktop
  its turn in between.
- A start must show at once. The screen goes black before the scene is built,
  and for three seconds after a start a second press does not stop it: with a
  scene that takes long to build and a desktop that stands there unchanged,
  a person presses again and so cancels it. Measure a new scene's build
  time; over about 0.3 s is felt. Ember builds in 0.9 s: the driver makes a
  deleted program wait for its background compile (0.6 s of what had been
  1.6), so the bake's programs are kept until the scene goes.
- A better picture means more in it, not cleaner pixels. Work that makes a
  scene finer per pixel (many samples, finer baked pictures, measured
  against a slow reference) is invisible from the chair. What is wanted is
  more detail, added until the frame rate would drop. So no supersampling
  or precision work; add things the eye sees from the chair, up to the
  budget `bench` checks.
- A scene is reworked beside itself, in `themes/<name>/screensaver_next/`, and judged by
  the flip: `show --compare`, key 1 as it runs, key 2 reworked, a left click
  the other one, on the real monitor. It must be plain at a glance. A look
  the owner cannot tell from the old one goes back to the old one.
- What the three scenes are:
  - Ember: real moving air that carries smoke up from the logs, sparks
    riding it, glints along the cracks, ash.
  - Firefly: about 30,700 stars, and the Milky Way as a broad band of lumpy
    star clouds parted by broken dust lanes, its bulge rising out of the
    far wood, with about 200,000 stars of its own that stand where its
    light is and twinkle in the warm air, the bright ones low down in
    colours; the meadow from 6 to 31 m drawn blade by blade every
    frame so each bends to the gusts by itself, a flash lighting the single
    blades beside it, dew glints, more kinds of plants. Warm light on its
    sapphire sky reads pink, so the band is silver with only a little gold.
    The moon is a five-day-old crescent with the moon's real face (seas
    where the real ones are, crater shadows along the line of light), 121
    pixels across; a thin band of haze crosses it every four minutes or so,
    and the high cloud glows round it. **Its unlit side is pixels switched
    off**, to show an OLED's contrast between the lit moon and its shadow:
    its disc hides the sky behind it, and only a passing cloud, in front,
    lifts it. Over the disc the haze is one even veil (fibres drawn across
    the black side read as a banded planet), and a test holds it. At its
    lowest the moon keeps 95 pixels of sky above the treetops (a test reads
    it off the scene's own wood). How dark the night is (`NIGHT`) is the
    owner's to set at the monitor.
  - Beads: a room of slow rain, about 115 drips across the width and into
    the depth, rows of pearls that catch each other and close into one, a
    pool that mirrors and answers them, and real ray tracing written in
    GLSL (a bead shows the beads beside it, in it and behind it). No solid
    line of liquid may stand (a thread is only a neck that snaps; a
    standing stream looks strange and flickers), nothing bright is drawn
    thinner than about 2.5 pixels, and single-pixel peaks are capped
    (uncapped they reach 40 times the screen's limit).
- **A bright thing must not lie on the same pixels showing after showing**:
  that wears an OLED. In firefly the sky turns to and fro at an even pace
  over the same 2.5 degrees each way; every showing starts at a moment the
  show picks at random (`show.moment`, `kit.showing`), which sets where
  along its to-and-fro the sky starts and the moon's own place among the
  stars, up to 0.03 picture heights (65 pixels) to one side of its path;
  both versions in `--compare` get the same moment; off-screen there is no
  moment and a scene starts where it always did (`--showing S` draws a
  given showing). A sine that stands nearly still for minutes at each end
  of its swing, started at the same point every time, does the opposite. A
  new start alone buys little: the pace of the swing matters as much.
- What a scene does half an hour in is measured, not taken from its first
  minute, which is all a flip shows:
  - Firefly's motes (`fly.vert`) drift at their own pace for as long as the
    scene runs: the way across is the pace summed over the time, kept in
    double precision (the first shader here to use doubles). A pace times
    the time, over a width that sways, swings them to and fro ever wider:
    ten minutes in at about three times their pace, half an hour in at
    eight times, half of them backwards.
  - Ember's grain and fast shimmer do not ride a clock that wraps: the
    offsets go to the shader as whole noise cells plus the part of one,
    exact for about 17 years. On a clock that wraps at 4096, every grain in
    focus changes at once in the frame across the wrap.
- The screen saver rests while nobody can see it. The desktop goes on asking
  for frames when the monitor sleeps (key 6) or the picture is covered, as
  fast as they come, and without a rest every one is painted in full with
  none shown. The desktop also says of every frame whether it reached the
  screen, so after a second without one the window hands out one frame a
  second (`Window.resting`), and the first frame shown again brings the full
  rate back. A stop or a theme change while resting happens at once, with
  no fade.
- After 30 minutes of screen saver on a lit monitor the app puts the monitor to
  sleep itself (`monitor.ScreenRest`). The desktop's idle timer is not
  touched and the screen saver holds nothing awake.
- It starts and stops only with the deck's middle key of the third row (key 7)
  and never by itself; the monitor's own sleep is left alone. A test that
  sends key 7 through a real `Controls` must mock its `screensaver`, or the
  test run starts the real one.
- **Started by the key, it holds the keyboard.** It is not a picture behind
  the windows: the screen is locked to it. So the key's showing is `show
  --hold`: the desktop's shortcuts (the window switcher, the Super key, all
  of them) and Esc stop at the picture, and nothing typed reaches a window
  under it, until the key ends it. The pointer is pinned with the keyboard:
  while the picture holds, the mouse moves nothing, and the pointer is where
  it was left when the picture ends. [docs/SCREENSAVER.md](docs/SCREENSAVER.md), "The hold", says how.
  What holds for anyone changing it:
  - The desktop asks its owner once whether the picture may (Allow or Deny)
    and keeps the answer. That answer is the owner's click. Never write it
    into the desktop's store, and never answer the question on the owner's
    desktop from a test or a trial.
  - The stop must never need a key or the mouse: it is systemd stopping the
    unit. The desktop's own way out, Super+Esc, is not ours to take or to
    hide, and it must free the mouse with the keys: the pin on the pointer
    goes when the hold goes.
  - Try a change with `python3 tools/hold_trial.py` (a hidden desktop, 21
    checks), not with `show --hold` on the owner's desktop unasked. A
    `show --hold` by hand is not the key's unit, so the key cannot end it:
    give it `--seconds`.
  - Before blinking any window on the owner's screen to learn something, see
    that there is a screen: `wl.Display().globals.get('wl_output')`. With
    the monitor away no window can show at all, and a test window that does
    not show reads, wrongly, as "the desktop does not give a new window the
    keyboard".
  - The show's journal says at every start whether the keyboard and the
    pointer are held. The keyboard's hold is seen on a real desktop; the
    pin on the pointer is tried on the hidden desktop only.
- Key 7 stays one of `anims.DECK_KEYS`: the themes still paint it and their
  looks are the owner's. Its picture covers their colour; do not take the key
  away from them. Key 8 to its right, the Time Warp key, stays one of them
  the same way.
- The desktop picks its card at startup: after moving the monitor's cable to
  another card, restart, or every frame is drawn on the old card and copied
  across. A monitor on a card of its own gives the picture that card to
  itself.
- HDR: frames go out as BT.2020 with the PQ curve, 1.0 being the desktop's
  white (203 nits). Highlights go as far as the peak the monitor reports
  (604 nits on the monitor the scenes were made on, about three times
  white). Sending more than a screen has flattens the brightest spots and
  pales their colour, so the monitor's own number is the safe one and
  stays. `--headroom` and the `hdrcheck` scene are there to try another.
- The key left of it (key 6, `orchestratorgb/devices/monitor.py`) puts the monitor to sleep,
  so that an OLED's pixels rest. A second press brings the picture back only
  while the monitor is still on its socket; once fully asleep it cannot be
  woken from the PC (docs/HARDWARE.md). A press must ask the desktop for its
  power mode: deciding by the socket alone sends "off" again and again to a
  screen that is already dark. Like key 7 it stays one of the themes' six.
- No extra packages. It uses Python's standard library and the system's own
  `libEGL` and `libgbm`; the Wayland protocol tables in `protocols.py` were
  read out of the desktop's libraries (Mutter 50.1, Mesa 26.0).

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
  the module, or Home Assistant gets a page whose module is a 404. New data goes onto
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
  black in half a second, up in a second, a theme change up in 1.6.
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
  mapped that way, on real cards ([docs/PARTS.md](docs/PARTS.md) has their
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
  nothing at all on the line ("More than one machine", above). Do not
  propose a reading from that PC.
- The stream has two events for it (docs/VIEWER_API.md).
  `machine-screen-pictures`: each theme's pictures shrunk onto one sheet
  (`screen_sheet.py`: every frame, 128 dots each, or less so that a sheet
  stays within 1,536 dots a side: 61 dots for the 600 frames a loop may
  have), sent once a page and again only when the pictures change; with the
  three themes' loops, 0.4 to 0.7 MB a theme and 1.8 MB for the three, made
  in a few seconds on a thread of their own (at 2,048 dots a side they were
  2.7 MB, too much to hand every page). No frame is ever left off a sheet:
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
  the most basic thing that could be drawn there; [docs/PARTS.md](docs/PARTS.md)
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
  the Time Warp key and its whole page included (opened from Home Assistant,
  the real deck flips to it too). No app is started from the drawn deck.
- The contract every hop checks is docs/VIEWER_API.md, "Pressing the drawn
  deck"; change it there and in every hop at once (the Home Assistant
  integration builds to it). A press names what the key showed
  (`theme:ember`, `warp:red`, ...), as the app names it in the `deck` event,
  never a key number. Both knobs turn, each through the real knob's code
  (the fans' speed is meant to be set from there). Never pressable: the
  three app keys, the monitor and wallpaper keys, the number pad's key and
  every key of its page (a press from there must never type: "The deck's
  number pad" below), the dictation key and its page's Back (a microphone is
  turned on at the real deck alone: "The deck's dictation page" below) and
  anything for the keyboard. The dictation page is never drawn there and
  never named: while it has the real deck, the drawn one shows the page
  under it. No hop and not the page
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

## The deck's number pad

Read `orchestratorgb/devices/deck/numpad.py`'s header and docs/HARDWARE.md ("The number pad and
typing") before touching it. It is the one place the app has anything to do
with typing.

- The deck's top-left key opens a number pad page. The page is a number
  pad's three columns, 7 8 9, 4 5 6, 1 2 3, then Back, 0 and the full stop:
  Back stands in the left half of a real pad's wide 0, and there is no
  Enter. The keys match the theme, and the page types nothing for a third
  of a second after it opens (a second press of the key that opened it
  would type the 7 now under it). The pictures are one family a theme
  (`orchestratorgb/themes/<theme>/pad_keys.py`), and the digits are one size across the families: each
  keeps its own attributes, and none is scaled smaller or squeezed beside
  another. The sizes are in `orchestratorgb/devices/deck/pad_keys.py` (`DIGIT_H` for the page,
  `DOOR_H`, `DOOR_W` and `DOOR_Y` for the 123 key); each family draws to
  them in its own way, and `tests/test_numpad.py` measures every family's
  `sign()` against them, so a new or reworked family draws to the same
  sizes.
- The app cannot type, and must stay unable to. It hands a key to the typist
  (`deploy/numpad/rgb_numpad.py`, installed by the owner with
  `deploy/install-numpad.sh`), which can type 0 to 9 and the full stop and
  nothing else. Never add a key to its `CODES` without the owner's word (not
  Enter either: it confirms things). Never give the app's user `/dev/uinput`,
  never add it to the `input` group (that group reads every keyboard), never
  run the typist from the checkout, never let the hub service or another program
  type for the app instead.
- Only a press on the real deck types. `Controls._pad_key` is the one place
  that calls the typist, and only `on_event`'s key branch calls it. A press
  from the case viewer's drawn deck never can: no name stands for the page's
  key or for a key on it, in `deck_press.KEYS`, in `controls.REMOTE_KEYS` or
  in the Home Assistant integration's list, and none may be added. The drawn
  deck shows the page (its pictures and `page: "number-pad"`, every `names`
  entry null) and a tap on it does nothing.
- The app says, keeps and sends nothing of what is typed. Never print, count,
  keep, show or send a pressed digit or anything worked out from one: not in
  the journal, the API, the stream, the state file, the deck's screen or a
  light. The page's pictures stand still (a key's `steady` tag is its sign and
  the theme), so a press changes nothing the case viewer gets; the only trace
  is the time a key went down, kept while its squeeze shows on the real deck
  (a fifth of a second): the deck's output thread lets it go at its first pass
  after that (`Controls.pad_settled`), whether another key comes or not. The
  page's pictures are kept in the order they were first made and never moved
  for being used (`numpad._Still`), so their order says nothing of the keys
  pressed either. An error text must not name a key either: a failed
  write to the deck says "a page of a key's picture", never which key
  (`deck._what`), because that text reaches the journal, the API and the
  stream. `tests/test_numpad.py` holds all of this; keep it passing unchanged.
  What it cannot do is hide the digits from a program already running as the
  owner, which can read the deck's own USB node as the app does
  (docs/HARDWARE.md says so plainly; do not claim more).
- A key types only once the deck has drawn the page (`Controls.pad_shown`, set
  by `engine.Deck.send` when all twelve pictures are on the keys, cleared when
  the page opens and when the deck closes), so a slow or hung deck that still
  shows the main page types nothing; Back works either way. After Back the
  main page's keys do nothing until the deck has had no press for a second
  (`numpad.QUIET_S`), and every press in that time starts the second again:
  Back is where ember's key is, and it stands in the left half of the wide 0,
  so a slip onto it while typing must not turn the digits that follow into
  the main page's app launchers, the monitor's sleep, the screen saver or a
  theme (a third of a second there lets those digits through).
- Key 0 stays one of `anims.DECK_KEYS`, like keys 6 to 8: the themes still
  paint it, its picture covers their colour. Key 2 still shows the themes'
  colours, and so does key 1 on a PC whose config names no dictation service
  ("The deck's dictation page", below).
- Without the typist the page opens with its typing keys asleep (dim and
  grey) and Back awake, and types nothing.

## The deck's dictation page

Read `orchestratorgb/devices/deck/dictation.py`'s header before touching it. It
is the one place the app has anything to do with a microphone.

- **What it is.** A dictation service is a program of a PC's own, outside the
  app, that listens to the microphone and types what it hears. Where a PC's
  config names one (`dictation`, `orchestratorgb/pc/config.py`), the key right
  of the number pad's starts a dictation, and the deck's whole glass, the
  screen and the keys as one picture, then moves to the voice, band by band,
  until the page's Back key or until the dictation ends by itself. The page
  is what says that the microphone is on: it has the whole deck so that it
  is not overlooked, and it is never dimmer than `dictation.LEAST`, however
  low the lights are turned. On a PC whose config names no service the key
  is a colour key and the app has no way to a service at all.
- **The app never opens a microphone and never has a word.** The service
  sends loudness numbers (frames of 26 bytes: the whole voice and 24 bands of
  it) and the app says one word to it, `session`. Never add a second word,
  never have the app take audio, text or anything else from a service, and
  never have the app start, stop or install one. docs/HARDWARE.md,
  "Dictation and the microphone", says what a service does to be driven from
  the deck.
- **One connection is one dictation.** The service listens while the
  connection is open. Back closes it, and so does the app stopping, crashing
  or being restarted, so no microphone is left on that no page shows. A
  dictation that ends by itself closes the connection, and the page goes with
  it (`Controls.tick`). A service that sends what is no frame, or nothing for
  two seconds, has its connection closed. A page of which no picture has
  reached a deck for `dictation.GONE_S` (the deck unplugged, or dropped and
  not back, or its picture not coming) shows nothing, so its dictation is
  stopped too (`engine.run`, `Controls.unseen`); a deck that drops and is
  back sooner has its page again. And the lights stopping shuts the line:
  no dictation begins as they stop. Keep it so that a dictation can
  never go on with the page gone.
- **Only a press on the real deck starts or stops one.** `Controls._open_talk`
  and `Controls._talk_key` are the only places, and only `on_event`'s key
  branch calls them, for a real press. No name stands for the key or for
  Back in `deck_press.KEYS`, in `controls.REMOTE_KEYS` or in the Home
  Assistant integration's list, and none may be added; there is no API switch
  for it, and none is added without the owner's word.
- **Nothing outside the deck's glass knows of it.** The numbers are as good
  as the voice: speech can be put together again from 24 bands sixty times a
  second. So they go from the line to the picture and nowhere else: never
  printed, counted or kept, never in the API, on the stream, in the state
  file or in a light. The journal says that a dictation went on or off, and
  why it ended in fixed words of the app's own (`dictation.ENDED`), never in a
  service's. The case viewer's drawn deck is told what it would be told if
  the page did not exist: `engine.Deck.send` goes on working out the page
  under it (its pictures, its names, `page`), the screen's still is the
  screen under it, drawn for that alone each time one was asked for
  (`DeckView.asked`), and a press from
  there does what it would do without the page, on the page under it (the
  Time Warp page can be opened and used from there while the real deck shows
  the dictation). The key's own still is the same whether the service is
  there or not. `tests/test_dictation.py` holds all of this; keep it passing
  unchanged.
- **The pictures are one file's, and only pictures are in it**:
  `orchestratorgb/devices/deck/dictation_art.py`, three functions whose top
  says what each is handed and what it hands back. It imports `math`, Pillow's
  parts that draw and the glass's boxes and nothing else, reads no clock and
  opens nothing; a picture that fails or is not the size asked is replaced by
  the plain page (`dictation.Art`), said once by the kind of failure and its
  line, never in the failure's own words (a drawing is handed the loudness).
  The fence is a list of what may be used, not of what may not: a module of
  Pillow's carries the system's own modules inside it, so each is held to the
  names that draw and is only ever used as `module.name`
  (`tests/test_dictation_art.py`, `faults`). A name a drawing needs that the
  list has not is added there by whoever keeps the fence, never worked round. Whoever redraws the page changes that file
  and no other, and `tests/test_dictation_art.py` holds it to its top: Back
  plain to see at every height of the bars, the same numbers the same pixels,
  a picture drawn in time for 30 a second. `python3 tools/talkview.py DIR`
  draws the page off the hardware from a made-up voice and says how many
  pictures a second a deck would get of a look: judge a change there before
  the deck.
- **The glass is sent as changed parts**
  (`orchestratorgb/devices/deck/panel.py`). The deck takes about a megabyte
  of JPEG a second over all its pictures, and a whole panel is some 80
  kilobytes, so the page's worker (the screen's, at `dictation.HZ`) sends
  what differs from the last picture, in parts cut on a JPEG's 16 px grid,
  none across the screen's edge. While the page has the glass the keys'
  worker sends nothing, no colour and no picture, and when the page closes
  the screen's worker paints the glass under the screen black before the
  keys' worker has it back (`engine.Deck.glass_up`). Keep that order: without
  it a key's picture lands on the page, or the page's on a key.
- **The keys of the page.** Back is where the number pad's is, and no other
  key does anything. Both knobs do what they always do, and Tornado Mode is
  not armed from the page. After Back no key of the page under it acts until
  the deck has been quiet for a second (`Controls.talk_left`), whichever page
  that is, and the main page's only once the deck has drawn it again too, as
  after the number pad page: Back is where ember's key is, and where a colour
  of the Time Warp page is.
- Where each key's window is on the glass (`panel.key_box`) is worked out
  from the sizes, and is not yet seen on a deck.

## The fans' dial

The deck's right knob reaches a slave's fans too.
docs/MULTI_MACHINE.md, "The fans' dial", has how it crosses the line. What
holds for anyone touching it:

- **Three ways**: PC 1, PC 2, SYNC (`state.py`: `fan_dial`, kept in
  `fan-dial.json` beside the settings so that the settings file keeps its
  shape). PC 1 is the PC the deck is on, the master; PC 2 is its slave. PC 1
  and PC 2 each keep a number of their own. **SYNC keeps none**: the dial
  coming into it puts both PCs at 50, every time, and the dial leaving it
  leaves both PCs' own numbers at what it stood at. (A sync number that
  stays from one time to the next is the wrong reading of it.) `fan_percent`
  is still what this PC's fans turn at, for every reader and writer there
  ever was: the number of the way that stands for them (the sync number in
  SYNC, PC 1's otherwise).
- **The knob** (`controls.py`): a double tap is two presses within
  `DOUBLE_TAP_S`, 0.4 s, the desktop's own double-click time. It is the
  normal timing for a double tap, on purpose: do not tune it. A single press
  therefore waits that long before it sets 50. The fans go by a new way
  `SETTLE_S` after the last double tap; stepping past a way must never touch
  a fan (`tests/test_fan_dial.py` holds it).
- **With no slave's fans on the dial, nothing may differ from a PC on its
  own**: the knob to the letter (a press sets 50 at once), and the screen
  byte for byte (`GaugeTests` holds that too). The dial is then one single
  thing.
- **Nothing comes back for any of it** ("More than one machine", above).
  The slave keeps its floors, its pump, a rule of its own for a hot coolant
  and its own curves when the dial goes quiet (`keeper.py`); the master
  assumes its number landed. The speed the gauge shows for PC 2 is worked
  out on the master (`fan_speeds.py`) and is a plain number: it is not
  marked as an estimate. A kind or size of fan nobody measured is left out
  of it, never guessed.
- **The picture** (`gauges.WayRow`). At rest the way's word stands where
  FANS stood, drawn exactly as FANS is. For 1.6 s after a step of the knob
  the three names stand in a row, the chosen one bright with a short line in
  the theme's accent under it; on a further step the line slides to the next
  name; then the row closes back into the one word. `python3
  tools/gaugeview.py DIR` draws every frame of it off the hardware, on the
  three themes, and says the most anything moved in one frame: judge a
  change there before the deck. One thing to know when drawing there:
  `ImageDraw.bitmap` on the screen's RGB picture takes its fill's colour and
  not its alpha, so the alphas written in this file's fills do nothing
  (FANS, IN and OUT have always been full white); a fade goes through the
  mask (`_dimmed`).
- Not built: a slave's own percent or way through the API or Home
  Assistant (the drawn deck's knob works, since it is the real knob's
  code); turning a slave's drawn fans on the 3D page from the percent told.

## Tornado Mode

The deck's one easter egg, and the one gimmick the project has on purpose.
Read `orchestratorgb/devices/deck/tornado.py`'s header before touching it.

- **What it is.** Both knobs are pressed and held at the same time; an
  animation starts, and the hold is kept up to confirm. Then comes a launch
  code on the deck's keys: every key is black, one lights up green at
  random and has to be pressed, then the next one lights, and after ten of
  them the launch goes. It takes every fan the app turns and pushes it to 100 %:
  every one, the fans the ordinary fan control leaves alone too (the
  graphics cards'). Fans on the board's light plug get their lights from the
  app, not their speed. A press and hold of both knobs ends it. The hold that
  arms it is four seconds (two proved too short). The other times: six
  seconds for each key, three of countdown, a second and a half to end.
- **It changes nothing that is kept.** `state.State.blast` is in memory
  only: while it is set the hub is sent 100 % for every fan
  (`fans_wanted`), a slave is told 100 (`second_percent`) and that
  Tornado Mode blows (`beat.tornado`), and the graphics cards' helper is
  asked to blow. Cleared, every fan is where it stood; a restart of the app
  ends it. `tests/test_tornado.py` holds that.
- **Only the real deck's own knobs and keys** begin it, enter the code or
  end it. A press from the case viewer's drawn deck does none of these and,
  while the show has the deck, does nothing at all. Do not add an API
  switch for it without the owner's word: it is loud, and it is a thing
  done by hand at the deck.
- **The two presses of the hold are no presses of their own**: what either
  did as a press by itself (the lights to 100 %, the fans to 50 %) is
  taken back as the second knob goes down (`Controls._take_back`). The
  left knob's press still acts at once, as it always did, so with the
  lights dimmed they flash up for the instant between the two knobs. That
  keeps the knob's ordinary press exactly as it was.
- **The graphics cards' fans** (`orchestratorgb/devices/cardfans.py`,
  `deploy/cardfans/`): the cards let only root set anything, and only the
  slowest their fans may turn. The app is not root. It asks a helper the
  owner installs once (`sudo bash deploy/install-cardfans.sh "$USER"`),
  built like the number pad's typist: systemd hands it each card's one
  file and a socket only the app's user may write to, it runs as a user of
  its own, and a message carries no number, only blow or rest. It can make
  the cards loud and nothing else; a card refuses less than its own least.
  The blow must be kept up once a second or the cards let go by themselves
  after five. Without the helper Tornado Mode is every other fan, and the
  screen's count leaves the cards out. docs/HARDWARE.md, "GPUs", has the
  figures. The cards wind down slowly by themselves afterwards, about four
  minutes, and that is left to them: they come down on their own curve.
  Nothing is to be added that brings the cards' fans down sooner.
- **The power supplies' own fans are left out**, on every PC: reaching them
  may be possible, and there is no benefit in going that far.
- **A slave**: its hubs' fans follow the dial's 100. On Windows its
  graphics card's fans go through AMD's own library (`orchestratorgb/devices/amdfans.py`,
  handed to the keeper's `blow_card`; docs/windows/keeper.md, "The master's
  Tornado Mode: a slave's graphics card's fans"): every point of the card's fan curve to 100 %, and what
  stood before put back after, also by the next keeper when one was killed
  in the middle. **Giving the card back resets all of its tuning in AMD's
  program**, the only way AMD's library has back to the card's own fan
  curve. Where the owner of that PC has set an overclock, an undervolt or a
  power limit there, that has to change first (`amdfans.Fans(reset=False)`).
  The message is one flag of the master's and is not answered ("More than
  one machine", above).
- **The show** (`orchestratorgb/devices/deck/tornado_show.py`) only draws: the keys as twelve
  solid colours, the two rings, the screen. It decides nothing, and a show
  that fails gives the gauges back and takes nothing down. The show is a
  storm that gathers under the hands and touches down, grey until it does
  and in the theme's colours after, turning with the fans' measured speed;
  the code as ten cells; the total of every driven fan's speed as the big
  number. The gauges and the show cross over 0.3 s
  (`controls.SHOW_FADE_S`), so neither pops. `python3 tools/tornadoview.py
  DIR` plays whole launches off the hardware and writes every picture;
  judge a change there before the deck. The big number is every driven
  fan's speed added up: this PC's case fans and graphics cards as read that
  moment; a slave's fans worked out from what it is told, by speeds
  measured on such fans up to 100 % (`fan_speeds.MEASURED`), and its
  graphics card's three fans at the speed read for them at their most
  (`fan_speeds.CARD_MOST`) while that PC is told of Tornado Mode. Nothing of
  a slave's is read: it says nothing.
- **The show's keys are paced** (`engine.STORM_KEYS_HZ`, 15 a second, each
  colour 3 ms after the one before). A key's colour is a feature write, and
  the deck drops those sent back to back, which the rings' worker has
  always allowed for: with all twelve keys repainted at the fans' 95 frames
  a second the deck hung for five seconds at touchdown and had to be
  reopened. Anything new that repaints many keys quickly needs the same
  care.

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
  [docs/PARTS.md](docs/PARTS.md). How a part is drawn, checked and stood
  where a person's desk has it: [docs/ADDING.md](docs/ADDING.md), "A drawing
  of a part".
- Add no new objects without asking. What is drawn beside the case, board and
  fans is in [docs/PARTS.md](docs/PARTS.md), each drawing with what it is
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
  HARDWARE.md; [docs/PARTS.md](docs/PARTS.md) has how they are drawn). Change
  one only from a new photo of a test frame.
- The board's own three lights are the app's, the light `board`
  (`orchestratorgb/devices/board.py`; docs/HARDWARE.md, "The board's light chip";
  [docs/PARTS.md](docs/PARTS.md) has its sections, its looks and what has
  been seen). Its top left section is six lights that nothing found sets one
  by one: HARDWARE.md has what was tried; read it before trying again. A fade
  is believed to start over whenever it is sent, so a theme's fades must not
  change from moment to moment (`tests/test_board.py` holds that), and the
  worker's once-a-minute re-send of a fade goes as its own cycle starts over
  (`Board.forget`; a fade sent again mid-cycle starts over there, and one
  sent only every ten minutes leaves a lost fade lost that long).
- Speed work must never change the look. The phone comes first: check iPhone
  width.
- Talk to the owner in plain words, one question at a time. A question about
  behaviour is a concrete choice; a look is never a menu (see "The lights and
  the engine").

## Checking

A change is checked by running it, the way the owner meets it, before it is
committed. The `verify` skill
([.claude/skills/verify/SKILL.md](.claude/skills/verify/SKILL.md)) is that way
for this project, step by step, and `tools/verify/` holds its tools. What
holds:

- **The cheap checks before every commit:** `python3 tools/verify/check.py
  --jobs 6` (test files are tests/test_*.py and tests/test_*.mjs; a node file
  with no test() in it is a script, one test). It checks:
  - that every changed file compiles;
  - the project's rules a machine can check (`tools/verify/rules.py`);
  - that what a changed doc names is there (`tools/verify/docclaims.py`);
  - the questions the change's diff fires from `tools/verify/checklist.toml`,
    each item a real incident or a decision that was made;
  - the whole test suite, every file in its own process, inside a sandbox
    (`tools/verify/sandbox/`).

  The rules, the docs' claims, the checklist and the sweep judge what a
  release holds. git leaves a file or a folder marked `export-ignore` out of
  every archive it makes, so where a tree is handed on as an archive they
  pass such a file over, and git is asked which files those are
  (`tools/verify/released.py`). What must never be in git at all is looked
  for in it all the same: a file named like a key's or the PIN's, a private
  key block, a token. The mark keeps a file out of an archive and nothing
  else: a push, a clone and a fork carry it, so a marked file belongs only in
  a repository that is itself private.

  The sandbox fails a test that opens a real device, starts a program on the
  desktop, or talks to the live services or the beat line, and a test file in
  which no test runs. In a test's PC of its own the owner's home, the checkout
  and the sandbox are read-only to every program, a disk mounted inside them
  too, and the owner's private folders (/run, ~/.local/state, ~/.config,
  ~/.ssh, ~/.gnupg, ~/.cache/rgb) are seen empty; /tmp and /var/tmp stay
  writable (the display card's turn lock lives in /tmp). Where the machine
  allows less, only Python's open() is kept from the home and the checkout.
  One file again, judged the same way: `python3 tools/verify/sandbox/run.py
  tests/<file>` (Ctrl-C, `timeout` or a closed terminal stop the file and all
  it started). Never keep a hand list of test files: the tools find them.
- **A PC's own tests run with the repository's.** check.py also runs the test
  files in `tests` in the PC's own folder (`~/.local/state/rgb/tests`), in the
  same sandbox, and counts them apart: a failing one fails the check like any
  other. `--pc-tests DIR` names another folder and `--no-pc-tests` leaves them
  out; a PC without that folder (a stranger's, GitHub's) runs the repository's
  alone. They run in a copy of the checkout the check makes for them, read-only
  as the checkout is: they import `orchestratorgb`, the repository's test helpers
  (`tests/sample.py`, `tests/props.py`, the made-up hubs of
  `tests/test_linkhub.py`) and `../orchestratorgb/` by the names a test in the checkout
  uses, and a name the repository's `tests/` has is refused for one of them.
  One by hand: `python3 tools/verify/sandbox/run.py
  ~/.local/state/rgb/tests/test_x_here.py`.
- **Then, by what the change touches:**
  - old against new, surface by surface: `python3 tools/verify/regress.py`
    (`--expect <surfaces>` when a change means to change one; `--list` says
    what each surface holds): every look and picture, the bytes the deck's,
    keyboard's, headset stand's, mousepad's and mouse's drivers send and the
    engine's frame loop (the fans' hub as the colour of each of its 328
    lights), the bytes a slave's keeper sends (`second-pc-bytes`), and what
    the twelve fans are set to (by the app's own
    keeper on a made-up hub), what the cards' helper
    is told and when the kernel's sensors are read; and every question the
    keeper asks the fans' hub, and when (`fans-hub`). A change to what
    nothing holds (the RAM's and the IT8297's own writes, the monitor's DDC)
    is checked by reading it. Against an older tree, name it with `--old`.
    The surfaces that hold the fans' hub, the mouse or the mousepad reach
    back to the commits that gave them to the app and no further (b0ee5fc
    for the fans, 2a0eaf5 for the pad, e21b7ea for the mouse, the stream and
    the engine): before those the app went through a hub service, which the
    checks no longer stand up, and such a tree's surface reads as new;
  - the whole app on fake devices, feature by feature as the owner drives it,
    then that the stop hands every device back and that every frame the
    keyboard was sent is a colour frame (00 00 12 00 after its length) of its
    whole 440 bytes; a guard's stop, anything of the run left running, a stop
    that overstays SIGTERM or a failed start or calibration fails it whatever
    the features did: `python3 tools/verify/e2e.py`
    (`tools/verify/features.toml`, about three minutes; on a tree whose shelf
    has the part `icue-link-hub`, three more made-up PCs are stood up after
    the first, each with a hub of its own that the app drives, one of them
    with fans alone and no cooler: about a minute and a half more; on one
    whose shelf has `it8297-fans`, one more after those, with no hub and
    its fans chained on the board's light plug). A tree from
    before 3bbe6e5 is refused: before it the parts had other names, and before
    e21b7ea it needed a hub service stood up. One run at a time
    on a PC: its ports are fixed (27650 to 27659), and a second run says
    "another e2e run holds" them and ends; wait for the first, never move
    the ports;
  - the 3D page, every tab drawn at desktop and phone size, old against new:
    `python3 tools/verify/page.py compare` (its top says how, and which runs
    are stamped);
  - the live services after a restart: `python3 tools/verify/live.py --restart`
    (its stamp vouches for orchestratorgb/, what the services load).
- **Every commit says how it was checked.** git's hooks (installed with
  `python3 tools/verify/stamp.py install`) write a `Verified:` line from the
  stamps the checks leave, matched to the exact content each check saw;
  `Verified: none` when nothing saw it. Two checks vouch for part of the tree
  and the line names it: live for orchestratorgb/ (`live passed (orchestratorgb/: ...)`), the
  3D page for its own files (`page passed (the page's files: ...)`); a file
  the commit carries that no check saw is named at the line's end (`not seen:
  ...`), and the gate would stop that commit. The line says `[on an older
  HEAD]` when a commit that landed after the check left a file at content the
  check never saw, and FAILED in a partial line when that check failed. An
  amend that changes content gets a line of its own (write yours again if you
  had one); a cherry-pick keeps the line of the commit it was picked from.
  Write your own line in the trailers
  when that is right: `Verified: none (notes only)`, or what was run by hand.
  `python3 tools/verify/stamp.py log --none` lists the unchecked ones. The
  gate (`tools/verify/gate.txt`) is in observe: it stops
  nothing and writes what it would have stopped to gate.log under verify in
  the repository's own git folder; read that log for false stops before it
  becomes enforce.
- **Every heavy run has a memory cap**, so that a runaway never stops the
  app the agents run in: an agent app, its agents and the tests they had
  started once reached 40 GB together, and the kernel killed all of it. So:
  - check.py, regress.py, e2e.py, page.py, a test file, node or a browser
    is run as `systemd-run --user --scope -q -p MemoryMax=10G -p
    MemorySwapMax=0 -- <the command>` (3G is plenty for one test file), in
    the foreground, with a timeout. A runaway is then killed alone;
  - `check.py --jobs 6`, never its default of half the processors; one heavy
    run at a time per agent, and at most two agents working at once;
  - "Killed" or exit 137 is a finding to chase, never a reason to run it
    again. Two that were found: a failing node assertion that was handed
    a three.js object printed the whole scene (3 GB in 3 s), and a test that
    fed a recorded list back into itself. **Never hand an assertion a
    three.js object, a scene or a mesh**: assert on its name, a number or a
    boolean (`assert.equal(found === undefined, true)`).
- **Before the tree goes public, the whole of it is read by machine as well
  as by a person:** `python3 tools/verify/rules.py --whole` (every line as if
  it were added), `python3 tools/verify/sweep.py --this-pc` (addresses, home
  folders, e-mail, tokens, what a picture carries beside the picture, and the
  names this PC goes by), and `python3 tools/clean_start.py` for the first
  public commit ([docs/MULTI_MACHINE.md](docs/MULTI_MACHINE.md), "The
  repository, and going public"). `python tools/verify/windows_tests.py` runs
  the Python tests known to hold on Windows as a Windows PC runs them
  (`tools/verify/windows.toml` names what is left out and why); a new test
  file runs there from its first day unless it is put on that list with a
  reason. `.github/workflows/tests.yml` runs check.py on GitHub at every
  change, and the Windows tests only when that job is started by hand: they
  do not pass on GitHub's Windows machine yet (the file's top says what
  fails there).
- **Changes cannot grade themselves.** check.py runs the checks as HEAD has
  them, the checklist and docs/REVIEW.md are read from HEAD, and a change to
  `tools/verify/`, docs/REVIEW.md or the verify skill lands in a commit of its own,
  with no app code beside it.
- **Three rounds, then the owner.** A check still failing after three rounds
  of fixing: stop and say in plain words what fails, what was tried and what
  it seems to need.
- **No skip, sleep-wait or retry until green.** A flaky test is fixed at its
  cause or taken out with the reason in the commit. A wall-clock bound in a
  test fails whenever other sessions load the cores: count the work, or
  measure the thread's own processor time.
- **One reviewer, by `docs/REVIEW.md`.** For a change beyond a few lines, one
  reviewer with nothing but the diff reviews it by [docs/REVIEW.md](docs/REVIEW.md) as
  HEAD has it; a second round is handed the first one's findings. How well a
  reviewer finds this project's own past bugs is tried with
  `tools/verify/review_eval/`: in one trial three reviewers a change caught 7
  of the 13 tuning cases and 4 of the 7 held out, and 11 of the 12 changes
  taken as clean turned out not to be.
- **Misses become rules, and rules are pruned.** A bug a check missed gets the
  rule that would have caught it (a checklist item, a docs/REVIEW.md rule, a test)
  in the same change as its fix; an item that has stopped earning its place is
  taken out, saying so.
- The Claude app's built-in browser has no WebGL (the page says "This device
  could not start the 3D view"). `tools/verify/page.py` draws the page in
  headless Chromium through playwright-core, both from the project's own
  folder for them (`python3 -m orchestratorgb.pc.pictures` says whether they are there),
  on the display card, and stops while the screen saver shows. By hand, a
  page that starts WebGL the moment that browser opens loses its context
  (seen in two loads of three): first open `about:blank` there, make a WebGL
  context on it and wait a second, then load the page. Still read the page's
  `failed` class before believing a picture.
- `/case` is live wherever it is shown as soon as a file is saved: try changes to
  the look on a copy first (`python3 -m orchestratorgb.page.fan_map --port <spare>` from a
  copy of the checkout reads the same engine and changes nothing but
  `displays.json` in the state directory, the monitor's remembered socket,
  which it writes with what the live service would write), or with
  `tools/verify/page.py compare`, which stands both trees up with nothing
  behind them.
