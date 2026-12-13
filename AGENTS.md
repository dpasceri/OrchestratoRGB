# Working on OrchestratoRGB

**Setting the project up on a PC, and not changing it?** Then this file is
not where you start: read [SETUP.md](SETUP.md), which is the whole path for a
first setup, and [docs/ADDING.md](docs/ADDING.md) when the PC has a part
nobody has added. Everything below is for whoever changes the project.

This page has what holds for every change. What holds for one part of the
project is on that part's own page, with everything else about it. Read the
page for what you are about to touch before you touch it; the others can wait
until the work reaches them.

| Before work on | Read |
| --- | --- |
| anything | [README.md](README.md): what the project is and what it is made of |
| a device: its driver, which program may write to it and when | [docs/HARDWARE.md](docs/HARDWARE.md), and [docs/PARTS.md](docs/PARTS.md) for what is made already |
| a part nobody has added: a device, a case, a drawing | [docs/ADDING.md](docs/ADDING.md) |
| the engine, the app's state, its API | [docs/ENGINE.md](docs/ENGINE.md), [docs/API.md](docs/API.md) |
| a theme or a look, on the lights or on the keyboard | [docs/THEMES.md](docs/THEMES.md), and [docs/ENGINE.md](docs/ENGINE.md) for the modules a theme runs in |
| the deck: its keys, its pages, its dials | [docs/DECK.md](docs/DECK.md), and [docs/ENGINE.md](docs/ENGINE.md) for its workers |
| Time Warp | [docs/TIMEWARP.md](docs/TIMEWARP.md) |
| the screen saver | [docs/SCREENSAVER.md](docs/SCREENSAVER.md) |
| the 3D page, a drawing on it, what Home Assistant shows | [docs/VIEWER.md](docs/VIEWER.md), and [docs/VIEWER_API.md](docs/VIEWER_API.md) for what other programs rely on |
| a second machine, the network, the map of the lights, how the code is laid out | [docs/MULTI_MACHINE.md](docs/MULTI_MACHINE.md) |
| a PC's config and build, the shelf of parts, the keeper, a repository going public | [docs/ANYONES_PC.md](docs/ANYONES_PC.md) |
| [SETUP.md](SETUP.md) itself | [docs/WALK.md](docs/WALK.md) |
| a PC running Windows | [docs/WINDOWS.md](docs/WINDOWS.md) |
| checking a change, or reviewing one | "Checking", below, and [docs/REVIEW.md](docs/REVIEW.md) |

[docs/README.md](docs/README.md) lists every page with what it is for, and the
main folders of code each have a short note on what is in them and which page
to read.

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

What a PC's owner had made for their own desk is split the same way: a picture drawn to
their taste is theirs, as their words are. The repository keeps a plain one that works for
anyone, and the PC's own is kept in its folder and shown in its place, wherever the app
can load a PC's own (the deck's wallpaper can: docs/DECK.md, "The deck's wallpaper page").
Where the app cannot yet, teach it to before the picture is written, and do not put the
picture in the repository meanwhile.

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

## What holds for every change

- Do not fit new work tighter to one PC. The project is made to be packaged
  for anyone, so it has to be scalable and modular. Where a light is and how
  many there are is data another person's machine could also supply, not
  code.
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
- Whether a repository of this project is private or public is its owner's
  to say, and making one public is theirs to do; docs/ANYONES_PC.md, "The
  repository, and going public", says what must be swept first.
- One engine owns the hardware. `python3 -m orchestratorgb --no-hardware --port 27601`
  is the safe way to run a second one. `tools/synctest/harness.py` fakes the
  hub, mouse, deck, strip and RAM, the headset stand, the mousepad, the light towers and
  `engine.run`'s `timewarp.Link` too (`tests/test_synctest.py` runs it with
  the device nodes, the live ports and the launchers refused). It fakes
  every one because a harness that opens a real device takes it from the
  live app: one that opened the real stand and pad took the pad from the
  live app on its exit, until that app was restarted. The Link sends nothing
  itself.
- A test that runs `engine.run()` fakes `engine.Hub` (and `timewarp.Link`).
  Neither sends anything by itself: only a keeper that was handed a hub's
  door does, and a test hands it a made-up one (`tests/test_stage.py`). The
  reason for the rule: tests with a real Link once took every fan out of
  Time Warp on every run, the owner's held fans too.
- No speed-up may lower quality or a rate: not the deck's JPEG quality, colour
  depth, a frame rate or how often sensors are read. Faster means the same
  output for less work.
- Where an LED is, or what a light looks like, is known only when the owner has
  seen it. Leave a test up until they answer, and write "confirmed" only for
  what they said they saw.
- Talk to the owner in plain words, one question at a time. A question about
  behaviour is a concrete choice; a look is never a menu ([docs/THEMES.md](docs/THEMES.md)).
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

## Checking

A change is checked by running it, the way the owner meets it, before it is
committed. The `verify` skill
([.claude/skills/verify/SKILL.md](.claude/skills/verify/SKILL.md)) is that way
for this project, step by step, with every rule of it, and `tools/verify/`
holds its tools. It is a page like any other: read it before a first commit,
whichever agent you are. Two things of it hold for every change:

- **The cheap checks before every commit:** `python3 tools/verify/check.py
  --jobs 6`. It runs every test in a sandbox, the repository's and the PC's
  own, and asks the questions the change's diff fires; the skill's page says
  what else it checks, and what to run after it by what the change touches.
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
