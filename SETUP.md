# Setting OrchestratoRGB up on a PC

This page is for an agent. A person has told you something like "go get this
project and set it up on my PC". You have the repository and know nothing
else. Read this page to its end before you run anything. You do not need
[AGENTS.md](AGENTS.md) for this: that file is for changing the project.

The rule for a setup: the app reads what it knows for sure, and the person
says what it does not.

## How to work through this page

- Go in order. Each step has its command, what it prints, and what to tell or
  ask the person.
- Ask one question at a time, in plain words, in the chat. Wait for the answer.
- What a command reads off the PC you may take as it is. Everything else is
  the person's word. Nothing in between is guessed: not where a light is, not
  which way a fan blows, not which monitor it is.
- **Four things are locks.** A hub that another program holds or that the user
  may not open. The memory bus. The PIN and the line between PCs. Anything
  that needs root. When one of them refuses, read its words to the person and
  stop that step. Never look for a way round. (A slip of your own, such as a
  misspelt name in the config, you mend and try again.)
- Run every command from the checkout's folder, as the person's own user,
  never as root. A line that needs root is the person's to run, in a terminal
  of their own. Give them the whole line and say what it does. Their terminal
  opens in their home folder: give them `cd` and the checkout's full path
  first (`pwd`, typed in the checkout's folder, prints it).
- **A setup that is broken off is picked up where it stopped.** Nothing of
  the project runs before step 8, and nothing starts by itself before step
  11. So a PC left before those has at most a config file (step 3), the
  answer of step 5, a kind of case (step 6) and a rule file the person put
  in place as root. `python3 -m orchestratorgb.pc.config` says what the file names; go
  on at the step that was left. Step 8 has how to see whether the app runs
  and how to stop it, and step 13 takes everything off.
- On Windows read `python3` as `.venv\Scripts\python.exe`, and `curl` as
  `curl.exe` (step 1).

## How far this has been tried

Read this yourself first. Tell the person the lines that hold for their
system after step 2, when you know which system it is and what the PC has. You
ask for no go-ahead there: the yes that counts is step 6's, before a hub is
taken.

On every system:

- The project runs on the two PCs it was built on, one Linux and one
  Windows, and on no other PC. No light on anyone else's PC has been seen by
  following this page.
- This page was walked on a made-up Linux PC: a folder for a
  home, no device that can be opened, a made-up fan hub. By its writer, then
  by an agent that knew only the repository, with a person answering, and
  once more by its writer when what that agent found had been mended. Each
  command below is marked *tried* (it ran there and printed what the step
  says) or *not tried*, with the reason.
- That made-up PC can open no browser. The mapper's page (step 10) and the 3D
  page (step 12) were tried by the one who built them, in a headless browser
  over a made-up hub, and by no person on a PC's own hubs.

On Linux:

- A line that needs root is *not tried*, but for one: step 7's has been run
  on one PC, where its rule file is in place. The
  hub's own rule file (step 6) has been on no PC.
- One real fan hub has been driven by the app itself on Linux, with twelve
  fans and a power supply on it and no liquid cooler. No other has (step 6).

On Windows:

- **Nobody has started the app on Windows at all.** What has run on Windows
  is one part of it, the keeper, as a program by itself. Every line
  for Windows is *not tried*: nobody has followed this page on Windows.
- Of all the parts only `hubs` (step 6) can be found on Windows.

## 1. What the PC needs

| Needed | Ask the PC | It must say |
| --- | --- | --- |
| Linux, or Windows 10 or 11 | `uname -sr` (*tried*), or on Windows `ver` | `Linux` and a version, or Windows' own line. (macOS is not written for.) |
| On Linux, systemd: it is what starts the app at sign-in | `systemctl --version` (*tried* on a stand-in) | a first line that begins `systemd` |
| Python 3.11 or newer | `/usr/bin/python3 --version` (*tried*) | `Python 3.11` or more |
| Pillow 10, 11 or 12: the one package | `/usr/bin/python3 -c "import PIL; print(PIL.__version__)"` (*tried*) | a version from 10 to 12 |
| git, and curl for asking the app | `git --version`, `curl --version` (*both tried*) | any |

- On Linux it is `/usr/bin/python3` that counts, not another Python on the
  PATH: the start at sign-in runs that one (`deploy/rgb-app.service`). On
  Debian and Ubuntu its Pillow is the package `python3-pil`. Installing a
  package needs root: the person's line (*not tried*).
- On Windows a PC has been set up like this
  ([docs/windows/setup.md](docs/windows/setup.md)): Python from python.org for
  this user, then, in the checkout, `py -m venv .venv` and
  `.venv\Scripts\python.exe -m pip install "Pillow>=10,<13"` (*not tried*
  here). Ask before you install anything.
- Steps 2 to 5 need Python alone. Only the app itself needs Pillow.

## 2. What the PC has

    python3 -m orchestratorgb.pc.found

*Tried.* It only looks. It opens no device, sends nothing to one and asks no
other program: it reads what the PC says of itself and, for the two parts of
the twelve-fan layout (below), what the app wrote down in the PC's own folder
when it last took a hub. It prints one line for every part the project can
drive, then one for every thing the 3D page can only draw, each `found`,
`not found`, `your word` or `not drawn`, with the reason. It ends with two
lines for the config, like:

    "parts": ["keyboard", "deck", "headset-stand"]
    "drawn": ["antenna"]

and names what it left to the person. On Windows it can read almost nothing
of this (there is no `/sys`), says so line by line, and still ends well.

Then, in the chat:

1. Tell the person what the look saw, in their words and not the command's:

   | In the lines | Say |
   | --- | --- |
   | `hubs` | fans, or a liquid cooler, on a Corsair iCUE LINK hub |
   | `keyboard`, `deck` | the Corsair GALLEON 100 SD keyboard's lights; the Stream Deck built into it |
   | `headset-stand` | the Corsair ST100 headset stand |
   | `mouse` | the Corsair NIGHTSWORD RGB mouse's lights |
   | `mousepad` | the Corsair MM700 RGB mousepad's lights |
   | `case-strip` | a light strip on the motherboard's first D_LED header |
   | `board` | the motherboard's own lights (one board is known: the X570 AORUS XTREME) |
   | `ram` | memory sticks with lights |

   "I see you have x and y." On most PCs nothing reads `found`, and a hub is
   a `your word` line. Say that as it is: "The look found none of the
   devices it can tell by itself. A Corsair iCUE LINK hub is plugged in; it
   never takes one without your word, so I will ask you about it." Where
   there is no hub either, nothing on this PC is lit by the project today:
   say so, and stop.
   The look's second list is what the 3D page only draws: the motherboard,
   the memory, the processor, three graphics cards, the power supply, an
   antenna, the monitor and a palm rest, each one particular model. Of those
   say what was found, ask what items 4 and 5 below ask, and for the rest
   one line is enough: "Your motherboard, processor, memory and graphics
   cards are not the ones the 3D page can draw, so it leaves them out."
   `board` and `power-supply` stand in both lists: in the first as what the
   app lights or reads, in the second as a drawing.
2. Now the lines of "How far this has been tried" that hold for their system.
3. "Is another program installed on this PC that sets lights or fan speeds?
   iCUE, OpenRGB, your motherboard maker's tool, a hub service?" Two programs
   on one device is how lights strobe. Whatever such a program holds is left
   to it, until the person has closed it for good themself.
4. For each `your word` line, one question. Each of those lines names its
   step of this page, and none is taken from the line alone:
   - `case-strip`: "Is a light strip plugged into the first D_LED header of
     your motherboard?"
   - `ram`: leave it for step 4. `hubs`: leave it for step 6.
   - `monitor`, `palm-rest`: "Is your monitor the LG UltraGear 39GX950B?", "Does
     the GALLEON's palm rest lie at your keyboard?"
5. For each graphics card it found: the line says which slot that drawing
   stands in (top, middle or bottom). "Is that card in the top slot?", with
   the slot its line names. Take it out of `drawn` if not.
   Which card each slot's drawing shows is this PC's build's to say: at
   step 12 a card of a model the page has can be drawn in the slot the
   person names.
6. Say plainly what is not covered: a part with no line here is not lit and
   not drawn, and the rest works without it.
   [docs/PARTS.md](docs/PARTS.md) has every part the project knows and how
   sure each one is; [docs/ADDING.md](docs/ADDING.md) is how a new one is added.
   `python3 -m orchestratorgb.modules` lists every module the project comes with,
   read from the code itself (*tried*). What is not there is made by the
   person's own agent, in its own checkout of the project, as code under
   the project's checks ([docs/ADDING.md](docs/ADDING.md)), and never put
   into the PC's own folder: that is development, not setup. A module that
   works is worth offering back to the project.

Five things to know about those lines:

- **`deck`.** With it in `parts` the GALLEON's built-in Stream Deck is the
  app's, and its keys act. The bottom row picks a theme. One key of the third
  row fills the monitor with a picture and holds the keyboard and the pointer
  until that key is pressed again; the key to its left puts the monitor to
  sleep. Those two were made for one PC's desktop and have run on no other.
  Tell the person before the deck goes into `parts`.
  [docs/VIEWER.md](docs/VIEWER.md), "Screen saver", has the way out.
- **`mouse`.** While the app lights a NIGHTSWORD, the mouse's DPI up, DPI
  down and sniper buttons do nothing, and its DPI stays where it was: the
  mouse hands those three to the PC in that mode, and the app reads no
  button. Left, right, middle, back, forward, the wheel and the movement go
  on as ever. Tell the person before `mouse` goes into `parts`. With their
  no, leave it out: the mouse keeps its own lighting and its own buttons.
  [docs/HARDWARE.md](docs/HARDWARE.md), "The mouse, lit by the app itself",
  has what an agent needs who is asked to make those buttons work.
- **`card-fans`.** Its line names a helper that is installed as root. It is
  for one thing the deck does on the graphics cards of the PC it was made
  for. Do not offer it.
- **A PC where a hub service runs** (the program is OpenLinkHub). The app
  takes no hub, no mouse and no mousepad for as long as that program runs or
  is set to start: `hubs`, `mouse` and `mousepad` are left alone there, and
  each one's line says who holds it. So this project lights no fan on such a
  PC. The way on is the person's own: to switch that program off for good.
  Say that this is the choice, and leave it with them.
- **`twelve-fans` and `power-supply`.** They are made for one layout: twelve
  fans in the layout the themes were written for and no other, and the power
  supply behind their hub. The look asks no hub for them. It reads what the app itself
  wrote down when it last took this PC's hub (`found.json` in the PC's own
  folder, the one of step 3). On a PC whose hub the app has never taken
  both read `not found`, and the line says that what is on a hub is written
  down when the app first takes it, which `hubs` brings about (step 6): go
  by `hubs`. Should a later look read `found` for `twelve-fans`, the hub
  holds exactly that layout, channel by channel, and the line for `hubs`
  then says to leave `hubs` out: a PC has one of the two, never both.
  Which one is the person's word. `twelve-fans` lights the fans where that
  layout has them; `hubs` lights them by the map the person makes in
  step 10. Read both lines to them and ask.

## 3. The config file

    python3 -m orchestratorgb.pc.config            # where the file is, and what it says now
    python3 -m orchestratorgb.pc.config check      # whether it is right: run before anything is started

*Both tried.* The file is `config.json` in the PC's own folder, never in git:
`~/.local/state/rgb` on Linux, `%LOCALAPPDATA%\rgb-hardware` on Windows. The
first command's first line is its full path. The folder may not be there yet:
make it (`mkdir -p ~/.local/state/rgb`, *tried*). You write the file, now,
with what step 2 settled: the names that read `found`, and what the person
said yes to there. `ram` and `hubs` are not in it yet: each goes in at its own
step (4 and 6), and `check` is run again then. It holds one JSON object, and
every part of it may be left out:

| Part | What it is | Who says it |
| --- | --- | --- |
| `parts` | the parts the app starts, opens and lights: names from step 2's line | the `found` names from the PC; `case-strip`, `ram` and `hubs` only by the person's word |
| `drawn` | what the 3D page draws that the app lights nothing of | the same: the PC for `found`, the person for the rest |
| `night` | when the case strip and the memory sticks dim: `{"from": "22:30", "to": "09:00"}`, or `false` for never | the person, asked only where `case-strip` or `ram` is in `parts`: nothing else dims by the clock. Left out, it is 22:30 to 09:00 |
| `launchers` | what the three keys of the deck's second row open | the person, word for word: a program is named there. Leave it out unless they ask. Not on Windows |
| `ram` | the person's word that their two lit memory sticks are a kind the app writes to | the person alone: step 4 |

A whole file, for a PC with a headset stand and a strip, whose nights never dim:

    {"parts": ["case-strip", "headset-stand"], "drawn": ["antenna"], "night": false}

`check` prints one line for each thing that is wrong and what it did about it
(a name that is no part's is left out; a wrong part has its usual value), then
`right` or `N wrong`. It exits 0 only when the file is right. Mend the file
until it does. A file with no `parts` is right and lights nothing; `check`
says that too. Before there is a file it says, after that same line about the
parts, "no file, which is fine".

**Beside it, the build.** `build.json`, in the same folder and never in git
either, is the PC's other file of its own: the config says which parts the
PC has, the build says where they are and what they are called. With no file
the sample build stands, and that is fine until step 12 asks for this PC's
own, with the 3D page in front of the person:

    python3 -m orchestratorgb.pc.build sample      # the sample build, to start this PC's own file from
    python3 -m orchestratorgb.pc.build             # which file was read, whether it is whole, and what it says

*Both tried*, on a folder made up for it: with no file, the second says "no
file, which is fine".

## 4. The memory sticks

Ask first: "Do you have memory sticks with lights on them that you want this
project to light?" If not, go on to step 5.

Then: "Which sticks are they? The maker and the name are printed on them."
The app speaks to one kind: G.Skill Trident Z RGB for DDR4
(`trident-z-rgb-ddr4`). For any other kind the sticks stay as they are, and
this step ends here. Lighting another kind would begin at
[docs/ADDING.md](docs/ADDING.md): that is development, not setup.

It is the one part that writes to a bus other things live on.

    python3 -m orchestratorgb.devices.ram

*Tried.* It opens no bus and writes nothing. It prints the board's name, the
memory bus the kernel names, the kernel's own devices on it, what the config
says, and then either where the app would write or "nothing is written to
the memory bus:" and why. It exits 0 only when the app would write.

Run it first with no `ram` part in the config. Then tell the person, before
they say yes:

- Two lit sticks of that kind, on a board whose memory bus has "PIIX4 adapter
  port 0" in the name the kernel gives it (the command prints the whole name,
  on the one PC it has run on `"SMBus PIIX4 adapter port 0 at 0b00"`). Where the PC has
  no such bus the command says "the memory bus: PIIX4 SMBus port 0 not
  found", and the sticks stay as they are. It has run on one PC.
- It writes to three places on that bus: the two the sticks stand at, and one
  more where every such stick wakes after a cold start. On another PC
  something else may answer at those places. The file's own words: "a write
  there is a write to a stranger's hardware."
- No other lighting program may write the sticks while the app does.
- Nothing in the project finds the two places. They are known for that one
  PC and for no other. If the person does not know theirs for sure,
  the sticks stay as they are.
- The project does not set up permission to open the bus. On that one PC
  the user is in the group `i2c`. Where the user may not open it, the app
  reports the sticks as unavailable, with the reason, and writes nothing.

**You never write the `ram` part on your own reading**, and you never ask the
bus what is on it. The person gives you three things in the chat: the kind,
the board's name exactly as the command printed it, and the two places, the
stick nearer the processor first. Then you write

    "ram": {"kind": "trident-z-rgb-ddr4", "board": "<as printed>", "addresses": ["<first>", "<second>"]}

add `"ram"` to `parts`, and run `python3 -m orchestratorgb.pc.config check` and
`python3 -m orchestratorgb.devices.ram` again (*tried*, with a real board's name). If the
second still says "nothing is written", read the reason to the person and
stop: the board is another one, the bus has another name, or the kernel keeps
a device of its own at one of the places. That is the lock doing its work.

## 5. On its own, or with other PCs

Ask:

1. "Is this PC used on its own, or together with other PCs that one of them
   leads?"

Say what "together" gives today: **what follows a master is what is on a
slave's fan hubs** (step 6). The slave's other lights, a keyboard or a strip,
play that PC's own theme.

On its own, you run:

    python3 -m orchestratorgb.link.role --single     # "This PC is used on its own. Nothing listens and nothing is called."
    python3 -m orchestratorgb.link.role show         # says how the PC is set up, any time

*Both tried.* With other PCs, ask:

2. "Is this PC the master, the one the others follow, or a slave?"

Set the master up first: a slave is asked for its PIN. The person runs the
questions **themself, in a terminal window of their own, not one you can
read**:

    python3 -m orchestratorgb.link.role

It asks the same two questions. A master chooses a PIN of six digits there; a
slave is asked for its master's. *Not tried by the agent who wrote this page,
and never to be run by you*: two PCs have been paired this way
([docs/windows/setup.md](docs/windows/setup.md), "Step 3").

- **The PIN is never typed into the chat, and you never read it.** The whole
  point of the PIN is that the person never types it into an AI, and that you
  are never able to read it. So these are the person's alone, and
  never yours to run: `python3 -m orchestratorgb.link.role` with `--master`, `--slave` or
  `--pin`; `python3 -m orchestratorgb.link.role pin`; `python3 -m orchestratorgb.link.role pair`;
  `python3 -m orchestratorgb.link.role unlock`. And you never open a file in the PC's own
  folder whose name has `key` or `pin` in it. If the person pastes a PIN into
  the chat, tell them to change it (`python3 -m orchestratorgb.link.role pin --new`).
- To pair, the slave runs the questions and waits, for ten minutes. Then the
  person opens pair mode on the master: `python3 -m orchestratorgb.link.role pair`.
- A slave with more than one network is told to "say which address to listen
  on with --bind". The person then runs the questions as
  `python3 -m orchestratorgb.link.role --bind <that PC's own address>`.
- You may run `python3 -m orchestratorgb.link.role show` on either PC to see that it took.
  It prints an address: copy that into no file of the repository.
- A slave listens on one port, 27610, for its one master. On a Windows slave
  the firewall rule is
  `powershell -ExecutionPolicy Bypass -File tools\windows\allow-beat.ps1 -Leader <the master's address> -Show`:
  with `-Show` it says what it would make and makes nothing; without it,
  Windows asks the person for permission (*not tried* here; seen on one
  Windows PC). For a Linux slave no such script is written, and nobody
  has set one up.
- The line between the PCs has rules of its own, and they are not yours to
  change on any PC: a slave says nothing, and the master reads nothing a
  slave sends.

## 6. A fan hub the app drives itself

For a PC with an iCUE LINK System Hub (USB `1b1c:0c3f`): the part `hubs`.
With it in the config's `parts` the app takes every such hub
itself, lights what is on it and sets its fans and its pump. The part of the
app that does this is called the keeper, and it writes what it does to
`keeper.log` in the PC's own folder.

Step 2's line for `hubs` says where the PC stands. `your word`: a hub is
plugged in and nothing the PC shows holds it. `not found`: none is plugged
in, or another program holds one or will ("One hub cannot be driven two
ways"). **Read that to the person and stop this step.** The line cannot see
every program, and on Windows it cannot see any. So step 2's question about
other programs counts here most of all: iCUE must be closed for good, its
background services too
([docs/windows/hub.md](docs/windows/hub.md), "Part 1: iCUE quit", is how one
Windows PC did it).

**Ask what is on the hub**, since a hub that drives itself does not say. Two
questions, one at a time: "Is a liquid cooler plugged into the hub, or only
fans?", then "How many fans are on it?" Keep both answers: what you tell the
person next turns on the first, and step 9 holds what the app found against
both.

**Tell the person before anything is sent, and get a plain yes:**

- The app takes the hub over. From then on the hub's fans are the app's, in
  place of whatever sets them now, and so is a pump on it.
- A pump is set to 70 percent. Fans are never set under 20.
- With a liquid cooler on a hub, the fans follow its coolant's temperature, on
  curves that were made for one particular cooler (`COOLER_CURVE` and
  `CASE_CURVE` in `orchestratorgb/engine/keeper.py`).
- **With no liquid cooler on any hub there is no coolant to read, and every
  fan on the hubs turns at one number, the PC's own: 50 percent until the
  person sets another.** It is `fan_percent` in the app's API, 10 to 100
  (a number under 20 is kept as given, and the fans are sent 20), and the
  fans hear a new one within a second or two:

      curl -s -X PUT http://127.0.0.1:27600/v1/controls -H 'Content-Type: application/json' -d '{"fan_percent":40}'

  With a liquid cooler on a hub that number reaches no fan.
- Should a hub stop saying its fans' speeds for ten seconds, or a coolant
  that was being read stop coming, every fan goes to 70 percent or stays
  faster, until the reading is back.
- When the app stops, the hub is handed back and runs itself again.
- **One real hub has been driven this way.** That was on Linux,
  with twelve fans on the hub and no liquid cooler. The app
  with `hubs` has run on no other real hub, and never on Windows. So on this
  PC it is a first real try, and the person watches the fans and the lights
  through it.
- **On Linux one line as root comes first, and it is the person's.** Their
  user may not open the hub until a small rule file is in place ("The rule
  file", next). Say so before the yes, so that the yes covers it.

**The rule file (Linux).** The person's user must be allowed to open the hub.
Until then step 2's line for `hubs` says "this user may not open its node
yet". One file does it, `deploy/70-rgb-hub.rules`. Say what it is, in these
five lines, and no more of its top than they ask for:

1. "It lets you, signed in at this PC's own screen, open the hub's one
   connection for commands. Without it only root can."
2. "It opens nothing else: not the hub's other connection, no other device.
   It changes nobody's files."
3. "It does not let in a program that starts before you sign in, or someone
   who comes in over the network."
4. "Nobody has put this rule on a real PC yet: you would be the first."
5. "It comes off again by deleting that one file and restarting the PC."

The person puts it in place as root, from the checkout's folder (*not
tried*):

    sudo cp deploy/70-rgb-hub.rules /etc/udev/rules.d/70-rgb-hub.rules
    sudo udevadm control --reload-rules
    sudo udevadm trigger --action=change --subsystem-match=hidraw

When they say it is done, see that it took: `python3 -m orchestratorgb.pc.found` again,
whose line for `hubs` no longer says "this user may not open its node yet"
(*tried*); then ask the hub.

**Ask the hub.**

    python3 -m orchestratorgb.devices.linkhub ask

*Tried*, on a made-up hub, free and held. It listens for two seconds, asks its
questions and takes nothing over. What it prints has this shape (the numbers
are an example):

    === hub C0DE...B099 ===
    firmware 4.1.656
      the hub did not say what is plugged in

That last line is no fault: a hub that has been driving itself gives its
firmware and no more. Only a hub that a program drove in the last minutes
lists its devices, one line a channel:

      channel  1: iCUE LINK QX RGB (kind 1, model 0), 34 lights, 1500 rpm, 24.1 C
      answering in the table of temperature_c but not in the list: channel 0: 25.0 C

and that last line is no fault either: a hub gives one temperature that
belongs to none of its devices. A hub another program holds is refused in
words, with nothing opened ("is another program's on this PC, and nothing of
it was opened"), and so is a hub the user may not open ("this user may not
open hub"). **Read a refusal to the person and stop.**

**The first take-over, a small one.** Tell the person to watch the hub's
lights, wait until they say they are looking, and use the four letters `ask`
printed for the hub:

    python3 -m orchestratorgb.devices.linkhub colour --hub C0DE --rgb 255,0,0 --seconds 3

*Tried* on the made-up hub. Its three lines, the numbers an example: "hub
C0DE...B099 taken: 94 lights on 4 devices", "52 frames of (255, 0, 0) sent in
3.0 s; the hub acknowledged 52: 17.2 a second", "hub C0DE...B099 handed back".
The two counts of frames must be alike. With a pump it also says the pump was
set to 70 %. Ask: "Did everything on the hub go red for three seconds, and
then back to what it showed before?" If it did not come back,
`python3 -m orchestratorgb.devices.linkhub handback --hub C0DE` tells the hub to drive itself
again (*tried*), and a hub that hears nothing takes itself back after half a
minute. If the red did not come or the hand-back did not hold, stop here and
tell the person what the command said.

`ask` and that one colour are what comes before the app on a person's PC, and
they are the first two lines of "What a first real try must see" in
[docs/windows/hub.md](docs/windows/hub.md). The rest of that list is for
whoever makes the first real try for the project. They are: the same colour
for ten seconds at the hub's own pace; leaving in the middle (Ctrl-C, and the
terminal closed), after which the hub must run itself again; a second `ask`
while a colour stands, which must be refused; the hub's USB plug pulled while
it is lit; and the keeper by itself for a minute, with its log. That page has
each one's command and what it must show. Offer them in a line, as
something they may leave: "There are five more checks the project would like
to have seen on a real hub, about ten minutes. One of them means pulling the
hub's USB plug inside the case while it is lit, and can be left out. Shall
we?" What held and what did not, there and in "The app with `hubs`: what a
first real try must see" after it, you write down in the chat, for the
person: the project has no place for reports yet.

**Then the config.** Add `"hubs"` to `parts` and run
`python3 -m orchestratorgb.pc.config check` (*tried*: `right`; with `twelve-fans` beside
it, one line that says so, and `hubs` is left out). For a first try let `hubs`
be the only part, and add the others when the hub has held.

**The kind of case.** Ask first: "Which case is your PC in? The maker and
the model."

    python3 -m orchestratorgb.map.machine cases         # the kinds known, and what each is
    python3 -m orchestratorgb.map.machine case NAME     # sets it: a name `cases` lists, or `plain`
    python3 -m orchestratorgb.map.machine places        # the case's places, side by side

*Tried.* `places` refuses until a case is set ("say which kind of case this
machine has first"). If the person's case is one `cases` lists, set that
one.

If it is not, their case is yours to make, with the case tools the project
has ([docs/ADDING.md](docs/ADDING.md), "A case"): first its places for a fan,
from its maker's measurements, which is enough for the map and the lights;
then its drawing, with the cases already made as the pattern. Nobody has
made a case by that page on a PC other than the ones the project was built
on. Until it is made, set `plain` and go on, and tell the person what `plain`
is meanwhile: it is not their case. It is a box with places on every side,
each on the right side and in the right order, and not at their case's real
millimetres. The lights are lit in the right order, and the 3D page shows a
plain box.

The app is started in step 8, and the hub's devices get their places in step
10, with the app running.

## 7. A keyboard, a deck, a headset stand, a mouse, a mousepad or the board's light chip (Linux)

Do this step only if one of `keyboard`, `deck`, `headset-stand`, `mouse`,
`mousepad`, `case-strip` or `board` is in the config's `parts`. A PC with a
hub alone has nothing here.

The user must be allowed to open these devices. One rule does it for all of
them. Of the keyboard it gives the one interface that takes commands; the
interface the PC types through stays root's. Of the mouse and the mousepad
it gives the lighting interface alone, to write and not to read. It also
lets the user's group open an iCUE LINK hub's control interface from the PC's
start on, so where this rule is in place the hub needs no rule of step 6.

    bash deploy/install-hardware.sh --print "$USER"     # the rule, printed; nothing is changed
    sudo bash deploy/install-hardware.sh "$USER"        # the person's line, from the checkout's folder

The first is *tried*; show its output to the person. The second has been run
on one PC alone, as it is now. Besides writing the rule it keeps a copy of a rule of the
same name that was there, and tells the system to read its rules again. It
gives the devices to the user's own group (`id -gn` says which): other people
on the PC who are in that group can light them too. Without the rule the app
reports such a part as unavailable, with the reason, and tries again every
five seconds.

## 8. Starting it by hand

First by hand, so that you both see it come up.

**Before you start it, have the person looking.** Say what they will see and
wait for their "ready": "When I start it, the lights on the hub go to a soft
white for about a second and then to moving colours, and the fans settle.
Tell me when you are looking at them." (With no hub: "the keyboard lights
up", or whatever the config's parts are.)

Start each program so that you can stop it again: in the background, keeping
the number the line prints. That number is the program's own:

    python3 -m orchestratorgb > /tmp/rgb-app.log 2>&1 & echo $!           # the app: http://127.0.0.1:27600
    python3 -m orchestratorgb.page.fan_map > /tmp/rgb-viewer.log 2>&1 & echo $!  # the 3D page's server: http://127.0.0.1:27602

*Tried.* Each only once: a second app beside the first refuses, "rgb-app
already owns the hardware". `pgrep -af '[l]edlab'` lists both with their
numbers at any time (*tried*; the brackets keep the shell that runs the line
out of its own list). Where you have a terminal of your own for each, the
foreground does as well, and Ctrl-C stops it.

**Stopping one**, now or in step 11:

    kill NUMBER        # the number that program's line printed

*Tried.* It asks the program to end; the app then hands back what it holds.
Never `kill -9`: an app that is ended outright hands nothing back, and a hub
then takes itself back only after half a minute. **See that it took before
anything else is started** (*tried*):

    curl -s http://127.0.0.1:27600/health
    echo $?                                            # 7, right after that curl, which printed nothing: nothing answers
    pgrep -af '[l]edlab'                               # prints nothing
    tail -n 1 ~/.local/state/rgb/keeper.log            # with `hubs`: "the keeper has stopped; every hub it held was handed back"

When the app stops it lets its devices go: a hub, a keyboard, a deck and a
headset stand go back to their own lighting, the board's chip to its own
colour cycle. Memory sticks stay on the two still colours the app leaves them
in.

## 9. Is it green

Ask the app, then the person:

    curl -s http://127.0.0.1:27600/health
    curl -s http://127.0.0.1:27600/v1/lighting
    curl -s http://127.0.0.1:27602/api/topology
    curl -s http://127.0.0.1:27600/v1/own        # with `hubs`

*All tried.*

- `/health`: `"status": "ok"`, `"hardware_enabled": true`, and under `"engine"`
  a count of `"frames"` that is larger at a second asking. Its
  `"fan_control"` is about the part `twelve-fans`:
  on every PC without it, it reads `"unavailable"`, and that is no fault. The fans
  of a hub the app drives itself are under `/v1/own`.
- `/v1/lighting`: one entry for each light of the config's parts. Its
  `observed.status` is `ok`, or `unavailable` with a `reason`: read the reason
  to the person. A hub's lights are not in it: with `hubs` alone it is empty.
- `/api/topology`: read its `desk`, which holds the parts and what the 3D
  page draws, and nothing else of it.
- `/v1/own`, under `"own"`: `"live": true` says the app holds the hubs;
  `"follows": "own"` that they play this PC's own theme and brightness
  (`"master"` on a PC paired as a slave); `map.devices` lists every device
  with its `name`, `kind` and `lights`. A name is four letters of its hub, a
  dash and its channel: `C0DE-1`. `"fans"` says what the fans go by: `"by":
  "number"` with the percent, or `"by": "coolant"`. With `"live": false`,
  `keeper.log` says why: read it to the person.

With `hubs`, read `keeper.log` too, in the PC's own folder. *Tried* on the
made-up hub, it said: "taken: C0DE...B099 with 4 fans", "found: C0DE-1 qx 34,
C0DE-2 lx 18, ...", "fans to 50 % by this PC's own fan number" (no cooler;
with one, "fans to N % at a coolant of"), then "playing this PC's own
settings". "because a reading is missing" in that log is a hub that stopped
answering: read the lines around it to the person.

**Hold the "taken:" line against what the person said in step 6.** It counts
the fans: "with 4 fans" where they said four. A fan too few or too many: tell
them, and ask them to count again before you go on. **Where they said a
liquid cooler is on the hub, the line must name its pump** ("and the pump on
channel N at 70 %"). If it does not, the hub file does not know that cooler
as a pump and gave it no speed: stop the app at once (step 8), tell the
person, and go to [docs/ADDING.md](docs/ADDING.md).
Where the log says "has a kind this program has never heard of", that is the
case, or may be: the app then holds every fan at 70 percent and the fan
number reaches none (`/v1/own` says `"by": "nothing"`), whatever the thing
turns out to be. Stop the same way and go to the same page.
A device whose `kind` is `other` is one the map does not know yet: its lights,
if the hub counts any, show the theme's plain picture, and a place written for
it places nothing.

Then one question for each device, with their own eyes. They were looking
when it started: "Did the lights on the hub go to a soft white for a second
and then to moving colours?", "Have the fans settled?", "Is the headset stand
lit now?" Software sees the frames, never the light.

## 10. The map of a hub's devices

One device at a time, with the app and the 3D page's server running (step
8). A place is never a guess: an entry is written only from what the person
saw. There are two ways, and they write the same file: the person does it on
the mapper's page, or you type commands and ask them what they see. Both put
the same picture on the real device: one white light with a short green tail,
and every other light on the hub dark. What that picture looks like when the
entry is right is the same for both ways, so it comes first.

**The clock.** Where a light is on a device is said as a time on a clock face
laid over it, read with three on the right. What twelve and three are goes by
the row the device sits in; six is across from twelve.

| The row | Twelve | Three | Six | Its capped face looks at the clock's reader when the entry says |
| --- | --- | --- | --- | --- |
| the front | the case's top | the glass side | the bottom | `in` |
| the back | the case's top | the glass side | the bottom | `out` |
| the top | the case's front | the glass side | toward the back of the case | `out` |
| the floor | the case's front | the glass side | toward the back of the case | `in` |
| the glass side | the case's top | the case's front | the bottom | `out` |
| beside the board | the case's top | the case's front | the bottom | `in` |
| the cooler, `cpu` and `cpu-cap` | the case's top | the case's front | the bottom | `out` |

The mapper's page says six and three in those words under the chosen device:
the white light "at the bottom" or "toward the back of the case", its tail
"on the glass side" or "toward the front of the case". Its line at the top
says "at the bottom" and "on the glass side" for every row: the line under
the chosen device is the one that holds.

**What a right entry shows**, by the map's own rule (`split_colour` in
`orchestratorgb/map/machine.py`): the white light is the one at six, or where no light is
just there the first one from six toward three, and the tail runs on from it
toward three.

| Kind | Its lights in this picture | The white light | The green tail |
| --- | --- | --- | --- |
| QX | a ring of twelve at the edge of each face, both alike | 5:30. Its lights sit half a step off the hours: none is at six, one is at 5:30 and one at 6:30 | 4:30 and 3:30 |
| LX | a ring of twelve at the edge | 6 | 5 and 4 |
| RX | eight, round the hub in its middle, and none at the edge | 6 | 4:30 and 3 |
| a cooler's head | twenty, which shine through its side wall and run together | 3:30, just under three | 3, 2:30 and 2: the side that is at three glows green in its upper half and white in its lower, the two meeting half way up |
| its screen cap | twenty-four | 6 | 5:30, 5, 4:30 and 4 |

Where the first light sits has been measured on a QX and on nothing else
(`orchestratorgb/map/kinds.py` says what was seen): for the other kinds the table is the
rule's word, not a thing someone saw on a real one. A fan is screwed on
square, so by the rule a QX's turn in the map is 135 or a quarter, a half or
three quarters more: 45, 135, 225 or 315. One real map has a QX at another
number: of five QX on one PC, mapped by eye on the page, four stand at 135
and one at 165, which reads as probably one light off.

**The mapper's page: the person does it, with their own eyes on the PC.**
Tell them to open `http://127.0.0.1:27602/map` in a browser on that PC (it
works from no other device), and what to do there:

1. Click a device in the list on the right. On the real PC it shows one white
   light with a short green tail, and everything else goes dark.
2. Click the ring in the drawing where they see it. `Front`, `Top`, `Back`
   and the other buttons turn the drawing; `Radiator at` draws a second ring
   behind each place of a side that has a radiator with fans on both sides.
   Then, for a fan, `Intake` or `Exhaust`, and `140 mm` if it is a 140. The
   air is said here, before the lights are turned, as the page's own line
   has it: the page takes a fan's lit face to be the one its air goes in at
   and turns the picture round by that word, so said later it can move a
   tail that was right already.
3. Press `Turn the lights`, which moves the picture by one light, until the
   real one looks as the line under "The chosen one" says and as the drawn
   one shows: the white light at six, the green tail toward three. If the
   tail is on the other side from the drawn one, press
   `Tail is on the wrong side`. If the lights go round the wrong way, the
   other `Turn the lights` button. On a cooler's head the white and the
   green meet half way up its side.
4. The next device. When all are placed, `Back to the theme`.

**Tell them this about a QX before they start**, because the page does not:
"On a QX fan no light is right at the bottom. The drawn white dot sits on
the line through the middle, and the real fan has one light just either side
of that line. The right one is the one on the green tail's side: the white
light and both green ones are then all on the same side of the line. If the
white light is across the line from its tail, press Turn once more, so that
it steps over to the tail's side." With the white light on the far side the
entry is one light off, and nothing on the page shows it: the QX at 165 above
is how that looks afterwards. (The words for the person are read from the
page's code and the map's rule; nobody has been told them at a real fan.)

Nothing on the page tells a fan with reverse blades from another, and nothing
works the air out: the person's word is what counts, and the button
`Tail is on the wrong side` is what puts such a fan's picture right.

Nothing is to be saved: every click is written to the map at once, and the
page shows the map as the app reads it. The page's top right says how many
are placed, or what is in the way ("does not hold this PC's fan hub", "does
not say which case it is in": step 6 says the case).

**When they say they are done, read the map yourself**
(`python3 -m orchestratorgb.map.machine show`, *tried*) and hold it against the two
tables: every device has a place, every fan says `intake` or `exhaust`, and
each QX's "first light at" is 45, 135, 225 or 315 degrees. A QX at another
number is probably one light off: have them click that fan on the page again
and look on which side of the line its white light is. If they have looked
and it stands, it stays as they set it: what the person sees is what the map
is for. Write down which fan it is, its size and its number, in the chat (the
project has no place for reports yet), as a finding for the project.

*Tried* on the made-up hub in a headless browser, from nothing placed to
every device placed; no person has used the page for a PC's own hubs.
`python3 tools/map_trial.py --own alone` is how the page is tried without a
PC of that kind: it stands the page up over a made-up PC's own map and lights
nothing (*tried*: it names the page's address, and the page's server lists
the six devices of a made-up hub there, none placed). The made-up PC this
page was walked on ([tools/walk](docs/WALK.md)) can open no browser:
every walk mapped by the commands below.

**By commands: you type, and ask the person what they see.**

    python3 -m orchestratorgb.map.machine test one C0DE-1            # this one white, the rest dark
    python3 -m orchestratorgb.map.machine set C0DE-1 front-1 out 135 # place, facing (out or in), turn in degrees
    python3 -m orchestratorgb.map.machine test split C0DE-1          # on this one: a white light and a short green tail
    python3 -m orchestratorgb.map.machine air C0DE-1 intake          # or exhaust, or none
    python3 -m orchestratorgb.map.machine test off
    python3 -m orchestratorgb.map.machine show                       # the map as it stands, and a test that stands

*All tried* on the made-up hub, beside the app. A test picture stands for ten
minutes (`--minutes 30` for longer, 60 at the most), through every `set` and
`air` (*tried*): only `test off`, another `test` or its time ends it. **Leave
it up until the person has answered**, and start it again if it has ended.

For each device:

1. **Which one it is.** `test one`: "One fan is lit white now. Which side of
   the case is it on, and which one is it, counting from the top (or from the
   front)?" Say the place back before you write it: "So that is front-2."
   `python3 -m orchestratorgb.map.machine places` has the names.
2. **Which way it faces.** "A fan has a round cap over its middle on one of
   its two faces. Does that face look out of the case, or into it?" Write
   `set` with the place, `out` or `in`, and the kind's first turn: 135 for a
   QX, 0 for anything else (`kind` in `/v1/own` says which it is).
3. **How it is turned.** `test split`, and the person reads it off the clock:
   "Think of that fan as a clock face, with TWELVE at twelve o'clock and
   THREE at three. At what time is the white light? And is the green tail on
   the three o'clock side of it, or the nine o'clock side?", with the first
   table's words for that row in place of TWELVE and THREE. A person who
   looks at the fan from where its three is on their left has the clock
   mirrored (most often a front fan seen from outside the front). Have them
   name the spot instead, "at the bottom, a little toward the glass", and
   put it on the clock yourself.

   Then, by what they read against the second table:

   - **The tail is on the nine o'clock side of the white light.** The facing
     is wrong. Write `set` again with `in` for `out`, or the other way, and
     ask again.
   - **The white light is at its time, the tail toward three.** Done.
   - **The white light is 3, 6 or 9 hours past its time**, counted clockwise.
     The fan is a quarter, a half or three quarters round, and the reading
     says which. One `set` puts it right: 30 degrees for each hour, added to
     the turn when the capped face looks at the reader (the first table's
     last column), taken away when it looks the other way. A QX on the front
     row with the entry `in`, read at 8:30: 3 hours past 5:30, so
     135 + 90 = 225. The turn stays from 0 to 359; 360 more or less is the
     same turn.
   - **Anything else**, an hour or two off. On an LX, an RX, a cooler or its
     cap that may be right, since nobody has measured where its first light
     sits: correct by the same rule, 30 degrees for each hour past its time
     (an hour short of it is eleven hours past), once, and ask again.
     *Tried* on the made-up hub: an hour past, on both ways the face can
     look, and an RX one light short. On a QX it should not be, by the rule,
     so first ask the person to look again: the right fan? the capped face?
     the clock mirrored? If the reading stands, correct it the same way,
     once, and ask again. When the picture then reads right, keep it: what
     the person sees is what the map is for. Tell them it is a finding for
     the project and no fault of theirs, and write down which fan, its size
     and both readings, in the chat. Where one correction does not land it,
     on any kind, have them turn that device's lights themselves on the
     mapper's page.

   The picture follows the entry at once.
4. **Which way it blows.** "Does this fan blow into the case or out of it?"
   Write `air` with their word, `intake` or `exhaust`. It is their word and
   nothing else: no light shows it, and nothing here works it out. One
   sentence may give it for several fans ("the three in front blow in"):
   write each fan's when that fan has its place, since `air` refuses a
   device that has none yet.

For both ways:

- A place holds a second fan behind a radiator as `inner`, the last word of
  `set`. A place that is taken refuses a second device: move or
  `python3 -m orchestratorgb.map.machine forget C0DE-1` the first.
- A liquid cooler's head and its screen cap are two devices, with the places
  `cpu` and `cpu-cap`.
- The map is `devices.json` in the PC's own folder. A device without an entry
  is still lit, in the theme's plain picture.
- A fan's size (120 or 140 mm) is said on the mapper's page only; no command
  says it. A fan nobody has said a size of is drawn as a 120.

## 11. From sign-in on, and stopping it

Ask first: "Until now it runs only while I keep it running. Shall it start by
itself each time you sign in to this PC?" Go on only on their yes.

**Stop what you started by hand, and see that it took**, as step 8 says: both
programs, then the three checks there. The installer starts the app itself,
and two apps cannot run. The installer looks too: where
something still answers at the app's address it stops with "An app that was
started by hand still runs on this PC ... Nothing was installed."

**Have the person looking again** before you run it: the hub's lights go to
soft white and then to the theme once more.

**Linux** (*tried* with a stand-in for `systemctl` that started and stopped
what the unit files name; not with systemd itself):

    bash deploy/install.sh

It prints "RGB app active." and where its backup is. All it puts on the PC:

- `rgb-app.service` and `rgb-viewer.service` in `~/.config/systemd/user`,
  with the checkout's folder written into them: if that folder is ever moved,
  run the installer again. Both are switched on, so they start at each
  sign-in, and started now.
- `rgb-screensaver.desktop` in `~/.local/share/applications`: it tells the
  desktop the name of a window the deck's key can open. It starts nothing.
- In the PC's own folder, at every run, one more folder under `backups`,
  named for the day and the time: the unit files that stood before, which of
  the two ran and were switched on, and a copy of `settings.json`. And
  `settings.json` and `fan-dial.json` themselves, where there were none.
- Once the services run they keep compiled Python in `~/.cache/rgb`.

If the app does not come up it puts back what was there. Then look, and have
the person look: `curl -s http://127.0.0.1:27600/health` answers, `keeper.log`
says "taken:" once more, and "Is it lit again, as before?" After that:

    systemctl --user stop rgb-viewer rgb-app      # stop both
    systemctl --user start rgb-app rgb-viewer     # start both
    journalctl --user -u rgb-app -n 50            # what the app said

**Windows** (*not tried*; see "How far this has been tried"). Before any
task, start the app once by hand with a config that names no part, and see
that it answers `/health` and ends when it is stopped, with nothing left running:
[docs/windows/hub.md](docs/windows/hub.md), "The app with `hubs`: what a first
real try must see", has that list under "On Windows". Nothing in the project
makes the start at sign-in there. The keeper has been started on Windows
from a task of Windows' own Task Scheduler; one like it for the app, in
PowerShell, in the checkout, as the person's own user:

    $run = New-ScheduledTaskAction -Execute "$PWD\.venv\Scripts\pythonw.exe" -Argument "-m orchestratorgb" -WorkingDirectory "$PWD"
    Register-ScheduledTask -TaskName "OrchestratoRGB" -Action $run -Trigger (New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME")
    Start-ScheduledTask -TaskName "OrchestratoRGB"       # start it now
    Stop-ScheduledTask -TaskName "OrchestratoRGB"        # stop it

Tell the person two things about it. Stopping the task ends the app outright,
so nothing is handed back: a hub then takes itself back after half a minute.
And what the app says is not kept anywhere when it runs this way; `keeper.log`
still is. That task does not start the 3D page's server.

## 12. A theme, the brightness, and the 3D page

Without a deck, the app's API is the control:

    curl -s -X PUT http://127.0.0.1:27600/v1/controls -H 'Content-Type: application/json' -d '{"scene":"ember","brightness_percent":60}'

*Tried*: it answers `"status": "accepted"`, and a hub's lights follow within
two seconds. The three themes are `ember`, `beads` and `firefly` (the app
knows more scene names: test pictures and older looks).
[docs/API.md](docs/API.md) has the rest. In Windows' PowerShell that line
loses its inner quotes; the same there is
`Invoke-RestMethod -Method Put -Uri http://127.0.0.1:27600/v1/controls -ContentType 'application/json' -Body '{"scene":"ember","brightness_percent":60}'`
(*not tried*).

What each theme is, in a line, for the person who picks one:

- `ember`: a wood fire. Coals low in the case, flames up the fans, and one
  slow breath over all of it.
- `beads`: drops of colour, teal and pink, that gather at the lowest lights,
  swell, let go and fall.
- `firefly`: a summer night. Fireflies that blink each by itself, fall into
  step with one another and drift apart again.

A hub's fans show a theme's own look once they have their places (step 10),
and a plain picture in the theme's colours until then.

**Looking at it yourself, and changing a theme.** You can see the 3D page as
the person does:

    python3 tools/verify/page.py shoot --url http://127.0.0.1:27602/case --out DIR

presses every tab of the live page and writes a picture of each into DIR,
with whether it drew. `python3 tools/twin.py map` says where every light is,
and `python3 tools/twin.py look PAINT.json --out DIR` lights what you like on
a copy of the page and gives pictures back, with no real light changed. So a
theme can be designed or changed, looked at and changed again before the
person sees it, and then seen by the person on the real PC
([AGENTS.md](AGENTS.md), "The lights and the engine": what a designer is owed
first; [docs/ADDING.md](docs/ADDING.md), "A theme": where a theme's files
are). The three themes are a start, not a limit.

*Not tried* on a PC other than the ones the project was built on, and two
things to know first. The pictures need node (20 or newer), and
playwright-core and Chromium, which both tools take from a folder of the
project's own, `pictures` in the PC's own folder, and from nowhere else.
`python3 -m orchestratorgb.pc.pictures` says whether both are there, and

    python3 -m orchestratorgb.pc.pictures install

puts them there. It downloads two programs, playwright-core from npm's
registry (checked against the registry's own sha512 before it is unpacked)
and Chromium from Playwright's own servers, about 420 MB once unpacked:
running it is the person's yes. Until then both tools say so and draw
nothing (*tried* on made-up folders; the download itself is *not tried*
here). And on a PC whose own hubs the app drives, `tools/twin.py` reads that
PC's own map as the app makes it (what the app last found on the hubs, and
where step 10 put each): `map` prints it as `own`, and a painting names those
devices under `own`, as a slave's are named under `second`. Its pictures are
that PC's own page, so a tab the page does not have there is refused (*tried*
on a made-up PC with a hub of its own).

**The remote is the person's to place.** The line at the top of this step is
all a remote does: a theme, the brightness, and with `fan_percent` the fans'
speed. A deck is one that is already made. A key, a page or a button in a
home automation system that makes that call on this PC is another.

**Nothing dims a hub's lights by the clock.** The config's `night` (step 3)
dims a case strip and the memory sticks, and those two only. A hub's lights,
a keyboard and the rest go by `brightness_percent`, one number, which the
line above sets whenever the person wants it darker.

The 3D page is `http://127.0.0.1:27602/case`, in a browser on that PC. It
draws what the config's `parts` and `drawn` bring, and says so where nothing
stands. (The page at `/` is the layout editor of the part `twelve-fans`, and
of nothing else.)

With `hubs` the page shows the PC itself (*tried* on the
made-up hub, in a headless browser): the case its map names, or a plain box
when that is `plain`, with each fan and the cooler's head where the map puts
it, lit as the app lights the real ones. Tell the person what it is not: a
plain box is not their case, and nothing of the PC is drawn but the case and
what is on the hub. A device with no place yet is not drawn; it is counted at
the top right and listed there, and a line on the page says how many are
left. While the app does not hold the hub, or the hub shows its still colour,
the drawing is unlit and the same line says why. If the page says the app
does not say what is on the hubs, the app is not running, or it was started
before `hubs` was in the config: stop it and start it again (step 8).

The mapper's page is `http://127.0.0.1:27602/map` (step 10). On a master it
maps its slave as well, and two buttons there say which PC is mapped.

**Where things stand on the page, and what they are called: the build.**
The page draws each thing where this PC's build puts it (step 3), and until
there is one where the sample puts it, on a desk that is not the person's.
Now that they can see the page, ask for what applies to what this PC has:
one question at a time, in plain words, and none for a thing its page does
not draw or a part its config does not name. Whatever is not asked keeps the
sample's value. `python3 -m orchestratorgb.pc.build` prints what stands now, and
`python3 -m orchestratorgb.modules` the names the page has for a graphics card and
for what stands in a slave. No person has been asked these yet.

1. **The graphics cards** (`cards`), where step 2 found a card of a model
   the page has. Its line says how many of that model the PC sees; which
   slot each is in, nothing read says. "Which slot is your PowerColor card
   in: the top, the middle or the bottom one?", with the card's own name.
   For each slot they name: that card's model in the build, and the slot's
   drawing (`card-top`, `card-middle` or `card-bottom`) in the config's
   `drawn`, with `python3 -m orchestratorgb.pc.config check` run again.
2. **Where the things on the desk stand, and which way each faces**
   (`poses`): the headset stand where `headset-stand` is in `parts`, the
   antenna where `antenna` is in `drawn`, the mouse where `mouse` is in
   `parts`, and the mouse pad where `mousepad` is in `parts` or where the
   keyboard or a slave is drawn, since both are placed from the pad (on a
   PC with the keyboard and no such pad, the pad stands where one under the
   keyboard would lie, and is not drawn). You can read which of them are
   drawn (the config) and where the sample puts each; where each really
   stands is the person's word alone. For each: "Measured from the middle
   of the spot your case stands on, how far in front of it or behind it is
   your mouse pad, and how far toward the case's glass side or the other
   side?", then "Which way does it face?" Write it as the build has it: x
   toward the case's front and z toward its glass, in millimetres, and the
   turn in degrees, anticlockwise seen from above, from the way
   `orchestratorgb/pc/build.py` says each thing faces with no turn.
3. **The three lengths the page works places out from** (`distances`), the
   person's word each: `keyboard` where the keyboard is drawn, "How far in
   from the mouse pad's front edge is your keyboard's front edge?"; and
   where a slave is drawn beside the desk, `eyes`, "When you sit at the
   monitor, how far are your eyes from the middle of its screen?", and
   `second-pc`, "How far is the other PC's front corner from the mouse
   pad's far left corner, as you see it from your chair?"
4. **What stands in the slave** (`second-pc`), on a master whose slave's
   map names the 7000D: `curl -s http://127.0.0.1:27600/v1/machines` says
   which case each slave's map names (`case`, under `map`). What stands in
   it is the person's word, one place at a time, of the names the modules'
   list has for that place: "Is the power supply in its bay an HX1200i
   SHIFT?", then the cable cover beside its board, its board, the memory
   and the liquid cooler on that board ("Which way do the cooler's tubes
   leave its head, toward the case's front or its back? And at which end of
   the radiator?"), and its graphics card. Where theirs is none the page
   has, it is `none`, and a cover that is not there `off`. The memory, the
   cooler and the card are drawn only where the board is named too.
5. **What things are called** (`names`): `case-strip` where `case-strip` is
   in `parts`, the strip's name wherever its lights are listed, which is the
   person's word ("What shall I call the light strip on your board's
   header?"); `power-supply` where `power-supply` is in `parts`, the name
   the app gives it among its devices: step 2's line for the drawn
   `power-supply` says the name the hub gives it, and the person says
   whether that is the one to use; `page` where `twelve-fans` is in
   `parts`, the words on the page's tab.
6. **What the page's card says of a thing** (`about`), where that is the
   person's own to say: a line of their words, of at most 200 characters,
   for the antenna where it is drawn ("What does the antenna do in your
   home?") and for a slave drawn in the 7000D.

**A number the person does not know.** Nobody needs to know a millimetre. A
rough measure is good enough: one they read off a tape or a ruler, which you
turn into millimetres; or leave the sample's value and say so ("I have left
the stand where the sample has it"). The thing then stands a little off on
the page, and that is all: nothing in the build sizes or addresses what is
written to a device, so no value in it can harm one.

**Writing it.** Write `build.json` in the PC's own folder, beside
`config.json`: one JSON object with the parts and the names that differ from
the sample, or all of them; each part and each name left out keeps the
sample's value. Two parts are not asked, and are left out: `fans`, where the
twelve fans' stage has each fan, and `places`, where the themes time what
crosses the desk. Then:

    python3 -m orchestratorgb.pc.build             # the file is used only when this says "whole"

*Tried*, on a folder made up for it, with a whole file and with a wrong one.
A file that is wrong anywhere is not used at all: the whole sample stands in
its place, and the command says "wrong" and lists what is wrong, a line
each. Mend the file until it says "whole". The app and the 3D page's server
read the file when they are next started: stop both and start them again
(step 8 for what was started by hand, step 11 for the services), with the
person looking, as at every start, and ask whether the page now shows their
desk.

What is not in it, and where that goes: which parts the PC has is the
config's (step 3); where each fan of a hub the app drives is, the map's
(step 10); anything that names a program, a path, a bus or an address, the
config's; and what the person said, what was tried and what was seen goes
to the PC's notes, in the folder `python3 -m orchestratorgb.pc.notes` prints (it makes
the folder where there is none). The whole build is handed to the 3D page,
whose files whoever can reach the page can read: a name or a line in it
holds nothing the person would not show there.

## 13. Taking it all off again

Three things a person can mean, in this order. Ask which, and do no more
than that one. Stopping the app lets its devices go, as step 8 says.

**Stop it.** Everything stays: the config, the map, the settings, the start
at sign-in.

| | Linux | Windows |
| --- | --- | --- |
| stop | `systemctl --user stop rgb-viewer rgb-app` (*tried* with the stand-in) | `Stop-ScheduledTask -TaskName "OrchestratoRGB"` |
| start again | `systemctl --user start rgb-app rgb-viewer` | `Start-ScheduledTask -TaskName "OrchestratoRGB"` |

It starts again by itself at the next sign-in. One that was started by hand
is stopped as step 8 says.

**Stop it for good.** No start at sign-in any more; the two unit files and
the desktop entry are gone. Everything the person set up is still there,
their map above all, and `bash deploy/install.sh` puts the services back.

| | Linux | Windows |
| --- | --- | --- |
| the app and its start at sign-in | `systemctl --user disable --now rgb-viewer rgb-app`, then `rm ~/.config/systemd/user/rgb-app.service ~/.config/systemd/user/rgb-viewer.service` and `systemctl --user daemon-reload` (*tried* with the stand-in) | `Stop-ScheduledTask -TaskName "OrchestratoRGB"`, then `Unregister-ScheduledTask -TaskName "OrchestratoRGB" -Confirm:$false` |
| the desktop entry | `rm ~/.local/share/applications/rgb-screensaver.desktop` (*tried*) | none |

**Remove what is left.** Each row is asked for by itself, and each is final:
say what goes, and wait for a yes to that row.

| What, and what goes with it | Linux | Windows |
| --- | --- | --- |
| **The PC's own folder.** `config.json`; `build.json`, where its things stand and what they are called; `devices.json`, the map the person made by eye, fan by fan; `settings.json`, the theme, the brightness and the fan number; `keeper.log`; `found.json`, what the app wrote down of its hubs; the installer's `backups`; the PC's notes, in `notes`; and on a paired PC its role and the pairing's key, after which it must be paired again with the master's PIN. Ask: "This deletes the map you made and your settings. It cannot be brought back. Remove it?" | `rm -r ~/.local/state/rgb` (*tried*) | `rmdir /s /q "%LOCALAPPDATA%\rgb-hardware"` |
| The keeper's own folder. Only there if the keeper was run by itself (`python3 -m orchestratorgb.engine.keeper`) | `rm -r ~/.local/state/rgb-hardware`, if it is there | the folder above |
| Compiled Python. Only there once the services have run | `rm -r ~/.cache/rgb`, if it is there (`ls ~/.cache/rgb` says) | none |
| The hub's rule: the person's line, as root. The hub is root's alone again after a restart | `sudo rm /etc/udev/rules.d/70-rgb-hub.rules`, `sudo udevadm control --reload-rules`, then restart the PC | none |
| The other devices' rule: the person's line, as root | `sudo rm /etc/udev/rules.d/99-rgb-app.rules`, and `99-rgb-app.rules.backup` beside it if there is one; `sudo udevadm control --reload-rules`; then replug the devices or restart | none |
| The firewall rule of a slave | none was made | `powershell -ExecutionPolicy Bypass -File tools\windows\forbid-beat.ps1` |
| Python packages you installed in step 1 | what you installed there | delete `.venv` |
| The checkout | delete its folder | delete its folder |

The lines for root (but for step 7's, run on one PC) and for Windows
are *not tried*. After "stop it for good"
and the first row, nothing of the setup was left under the made-up PC's home,
and nothing answered. Where the PC keeps its state folders somewhere else
(`XDG_STATE_HOME`), `python3 -m orchestratorgb.pc.config` names the folder.

## 14. What an agent never does here

- Never asks for a PIN, takes one in the chat, runs a command that prints or
  takes one, or opens a file a PIN or a key is kept in.
- Never changes the files of the line between PCs (`beat.py`, `beatlink.py`,
  `pair.py`, `role.py`, `leading.py`, `map_order.py`) to make a setup work.
- Never writes the `ram` part, a place in the map, a facing, a turn or which
  way a fan blows from its own reading. Those are the person's words.
- Never works round a lock: a hub that is held or may not be opened, a memory
  bus that is not written, the PIN, a line for root. It reads the words to
  the person and stops.
- Never runs anything as root, and never types the person's password.
- Never starts another lighting program beside the app, never starts the app
  beside one, and never leaves two programs driving one device.
- Never sets a pump's or a fan's speed by a way of its own. The floors are in
  `orchestratorgb/devices/linkhub.py`, and they stay.
- Never ends the app outright (`kill -9`) while it holds a hub, and never
  starts a second thing before it has seen that the first has stopped.
- Never writes an address, a serial number, a key, a PIN or a user's name
  into a file of the repository.
- Never says "done" for a light nobody has looked at.
