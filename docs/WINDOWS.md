# On a PC running Windows

For an agent started on a PC running Windows.

You know nothing but this repository. Read
[MULTI_MACHINE.md](MULTI_MACHINE.md) first: it says how more than one machine
plays together. [windows/setup.md](windows/setup.md) says what is installed on
Windows and how the tests run; [windows/baseline.md](windows/baseline.md) how iCUE's
numbers are taken while it still runs; [windows/hub.md](windows/hub.md) has
our own file for the hubs; [windows/removal.md](windows/removal.md) how iCUE
is uninstalled and how it comes back; [windows/limits.md](windows/limits.md)
the limits of a hub's ports and frames. Once iCUE is gone, the keeper runs
from Task Scheduler and holds the fans ([windows/keeper.md](windows/keeper.md)).

## Rules on this PC

- Talk to the owner in plain words, one question at a time.
- Nothing is "confirmed" until it was seen. Say what you checked and what you
  only read or were told.
- **Removing iCUE** happens when its numbers are saved (step 1) and, where a
  liquid cooler is on a hub, the pump was measured holding with iCUE quit
  (below). The uninstall needs Windows' permission box, so that is when the
  owner's hand is asked for: one line, what the click is for.
- **Fan and pump speeds.** While iCUE runs, it sets them. Once it is gone,
  nothing sets them but what we write and what the hubs do by themselves. A
  program cannot read the processor's temperature on Windows without a
  driver.
- **The pump**, where a liquid cooler is on a hub. It is measured with iCUE
  quit: the pump's speed and the coolant's temperature for five minutes. If
  it holds, say so and go on. If its speed falls and stays down, start iCUE
  again and tell the owner: that is help needed. Our own file keeps its
  floors whatever happens; they are there for a mistake of ours, not
  something to ask the owner about.
- **Never send to a hub that another program is driving.** With two writers
  a hub's answers go to the wrong one. Before every sending session listen
  for two seconds (`tools/windows/hub_listen.py`): a hub that is answering
  someone is not ours yet. Once the keeper runs it has the hubs: stop it for
  anything else that takes them (`python -m orchestratorgb.engine.keeper --stop`), and start
  it again after.
- The hub without a pump goes first, every time something is tried on a real
  hub for the first time.
- Anything loud, such as every fan set by hand for a measurement, is done
  with the owner knowing. With the keeper stopped for it, the pump at 70
  first, watch the coolant throughout and stop if it passes 40 C.
- **A port's budget** is in what its lights would really draw for the frame
  in hand, never in a count of devices
  ([windows/limits.md](windows/limits.md), "2. The rule in our file"). Like
  the floors it cannot be switched off, and raising the budget is the
  owner's word. Do not drive a port past the budget to see what happens.
- Installing a driver or a service needs Windows' permission box, and so the
  owner's hand: say what it is and what it is for when you ask for the
  click. Nothing else is installed: the project needs one outside package,
  and that stays so unless there is truly no other way.
- **The graphics card.** Nothing is installed and nothing is downloaded to
  reach it: only what Windows and the card's own driver already have, from
  Python. No monitoring program, and nothing that loads a driver of its own
  (WinRing0 and its like are a way into the whole PC). On a card's I2C lines
  nothing is written, and no address on them is tried, not even to read, but
  what `orchestratorgb/devices/cardlights.py` sends to the card it is written for: the probe
  and the words of `cardlights.words()`, to the two addresses in
  `cardlights.ADDRESSES`. No other address, no other word. Other things than
  lights hang on a card's lines (the monitors' own memory, the card's power
  parts), and a wrong word there can do lasting harm. If the controller
  answers at neither address, stop there and say so. The word that makes the
  card keep a colour in its own memory is not in the file and is never sent:
  the owner's saved colour stays theirs.
- **Do not change the PC to hunt a fault**: no setting of Windows, no
  driver, no service stopped or removed, no USB port changed. If the cause
  is named and the cure is such a change, write what and why, and stop: it
  is the owner's.
- Nothing here ever reads, records or sends a key press. The rules about
  keystrokes ([AGENTS.md](../AGENTS.md), "Lights and cooling, never keys") and
  about the number pad ([DECK.md](DECK.md)) hold on every machine.
- Open no port but the beat's. The beat has one, 27610, from the master's
  address only (MULTI_MACHINE.md, "What may cross the network" and "The
  beat, as it is built"). It is opened by the owner's click on
  Windows' permission box ("After that", below), and by nothing else.
- Leave the owner's games, their anti-cheat programs and their saved files
  alone.
- Other people's work is thanked in [THANKS.md](../THANKS.md) and only there.
  If you learn something from a project that page does not name yet, add it
  there in the same change.

What holds here from AGENTS.md: plain talk, the probe rule, the keystroke
rules, no cut to a rate or to quality, and the thanks rule.

## How to work through this page

- **What only the owner can give.** Ask for it in one line: what you need and
  why nothing else will do.
  1. A hand: Windows' permission box, something plugged or unplugged,
     something only the PC's own screen can do.
  2. An eye, when the quality of the work hangs on it: how the lights look,
     which fan lit, whether a colour is right. Save these up and ask them
     together at the end of a step, not one at each part.
  3. Truly stuck, with no other way left. Say what you tried.

  Ask first about anything this page does not cover that cannot be undone on
  the owner's PC.
- **When the owner is not at the PC.** Windows' "allow this app to make
  changes?" box cannot be clicked from afar, and nobody can look at the
  lights for you. Do first what needs neither, and keep one list of what is
  waiting for them. If you quit iCUE while they are away, the pump's speed is
  the first thing you read after, and you start iCUE again yourself if it
  falls.
- **Every step has a "done when".** A step is done when those lines are true
  and saved, and not before. What a step finds on this PC (its numbers, what
  was seen, what the owner said, and the day) is saved in this PC's notes, the
  folder `python -m orchestratorgb.pc.notes` prints; what holds for every unit of a part
  goes into the pages ([AGENTS.md](../AGENTS.md), "What goes in the
  repository, and what stays on the PC").
- Steps 1 to 4 do not need the app: they need Windows' own tools and, for
  step 3, a file that loads by itself.

## Step 0: get set up

- Python 3.13 or newer, and git.
- Fetch this repository. Never rewrite history, never force a push.
- Run `python -m unittest discover -s tests` and write down what happens.
  Some of it is expected to fail here, where a test reaches for what only
  Linux has ([windows/setup.md](windows/setup.md) says which and why; the
  number pad's typist in `test_numpad.py` is Linux's own, for one). A test
  file that does not load at all is the project's to mend: say which, with
  its error, and go on. Do not make a test pass by deleting or skipping it;
  write down what failed and why.
- Some tests skip here and say why: in `tests/test_beatlink.py` the one that
  cuts a wire needs Linux; `tests/test_cardfans.py` is for the graphics
  cards' fan helper, which is Linux's; a test that draws a picture again
  skips where there is nothing to draw with; and some other test files run
  only on Linux and say so as skipped.

## Step 1: the baseline, with iCUE running

Write it down; [windows/baseline.md](windows/baseline.md) says how each
part is measured. For every number say how it was measured, the exact
command or the place in iCUE it was read from, so it can be measured the
same way later. Windows' own tools (PowerShell) are enough for all of it but
the frame count, which `tools/windows/hub_listen.py` makes; nothing needs
installing.

1. **What is here.** Every Corsair device Windows sees, with its USB id. The
   hub's id: is it `1b1c:0c3f`? What iCUE lists on the hub, channel by
   channel: each fan's model, and anything that is not a fan (a pump, a
   screen, a strip). iCUE's version. Any other Corsair gear iCUE runs on this
   PC: say what would be left without its program once iCUE is gone.
2. **How heavy iCUE is.** Its programs and services by name; their processor
   use and memory, sampled over at least five minutes at rest and five while
   a moving lighting effect runs. Give the samples' middle value and their
   highest, not one reading.
3. **What it does to the fans' speeds.** The curves or fixed speeds it runs,
   each fan's speed at rest, the temperatures at rest, and which sensor each
   curve follows.
4. **How fast it paints the fans.** The number of colour updates a second
   that reach the hub, counted over at least a minute of a moving effect. It
   is counted with nothing installed, by listening to the hubs' replies
   (`tools/windows/hub_listen.py`), so no capture tool is needed for the
   count; do not estimate it by eye. A capture tool would add what iCUE
   sends, byte for byte. It is a driver: say what it is and ask, and keep a
   capture file outside the repository.
5. **What the hub does alone.** Measured with iCUE quit (step 3): the speeds
   and temperatures asked of the hubs themselves. What the lights show then
   is for the owner's eye, asked once.
6. **iCUE's profiles**, saved with its own export to a folder outside this
   repository. Write down where. They are how it can be put back as it was.

**Done when** all six are written down, each number with how it was got. A
part that could not be done says so and why.

One thing to know before comparing: a hub itself takes only so many colour
frames a second, whoever drives it; a hub with twelve fans on it takes at
most about 100 ([HARDWARE.md](HARDWARE.md), "Ownership and timing";
[windows/limits.md](windows/limits.md), "3. Frames"). If iCUE is already near
that, we can only tie on frame rate. Where ours should win is how little of
the PC it uses, and that it runs the themes.

## Step 2: remove iCUE

It happens as soon as step 1 is saved and, where a liquid cooler is on a
hub, the pump was measured holding with iCUE quit (step 3); it does not wait
for the rest of step 3. The uninstall needs the permission box: ask the
owner for that click. With it they need to hear one thing: every other
Corsair device iCUE runs on the PC (step 1, part 1) loses iCUE too.

All of it goes: the program, its services, what it leaves behind.
[windows/removal.md](windows/removal.md) says how, and how iCUE comes back.
Write down what was removed. Then ask the hubs again what they do alone, and
write that down too. A hub that no program drives was seen to keep a liquid
cooler's pump at about 2,030 rpm by itself, and it takes itself back 30
seconds after a program that drove it goes silent
([windows/hub.md](windows/hub.md)).

From then until our file runs all the time, the hubs run by themselves: say
that to the owner in one line. iCUE quit is enough to work on the hubs
meanwhile.

**Done when** no Corsair program or service is left running or set to start
(checked, with the command). Then go on to step 3.

## Step 3: our own file for the hub

The file is `orchestratorgb/devices/linkhub.py`. It belongs in the end-devices layer
(MULTI_MACHINE.md, "The layers"): one Python file that knows how the hub is
spoken to on Windows, and nothing else.

A PC may have **two hubs with one USB id**. Everything below is done for
each, and a hub is always picked by its serial, never by the order Windows
lists them in. Start with the hub that has no pump on it; the hub with the
cooler comes second, when the first one does what was meant.

It is done in parts, each saved before the next: what was tried, what the
hub answered, what is still not understood. First quit iCUE, then listen: if
a hub still answers someone, a part of iCUE is still talking and has to stop
too. If stopping it needs the permission box, that is a hand to ask for. The
file has a small front, run as `python -m orchestratorgb.devices.linkhub`: `ask` (questions
only: the firmware, the list, speeds, temperatures, once or every second),
`colour` (one plain colour on one hub, then hand back), `handback`.

1. **Find the hub and open it.** No colour yet: read something back from it
   (its firmware, its list of channels) and compare with what iCUE listed in
   the baseline.
2. **One plain colour on every fan.** What it looked like is asked of the
   owner once, at the end of the step, with a short list of what to look at.
3. **Hand back.** When the file stops, by itself or by being killed, the fans
   return to their own lighting. Tried both ways.
4. **Frames at the hub's pace.** The newest frame wins and none is queued.
   Find what this hub takes, and measure how many it acknowledged, not how
   many were sent.
5. **The fans' speeds**, read and set, and whatever the hub needs to hear
   regularly to stay with us; on the hub with a pump, the pump's speed
   first. From here on this file is what sets the speeds on this PC: say
   plainly to the owner what it sets them to and why.

How it is built:

- The file loads by itself. It imports nothing from the app, so it runs on
  Windows and on Linux alike. The Windows way in (`ctypes`) sits behind one
  small class, and the Linux way beside it.
- It has its own test file, which runs on Windows and on Linux with no hub
  plugged in (a made-up hub that answers as the real one was seen to).
- Reaching a USB device from Python: the project needs one outside package
  (Pillow). The hub is reached through Windows' own doors, through Python's
  `ctypes`, which need no install. Ask the owner before adding a package,
  and thank it in THANKS.md in the same change.
- What is plugged in: the hub's list becomes devices (channel, kind, model,
  lights, whether it has a pump). A kind that is not known is kept, with no
  lights, and is never an error.
- Colours: one frame for every device with lights, in channel order. The
  newest frame wins and none is queued.
- **Floors that cannot be turned off.** A fan is never set under 20. A pump
  is never set under 50, and is 70 until the owner says otherwise. A speed
  write never leaves the pump's channel out, and the file refuses to drive a
  hub that has a pump unless it was given the pump's speed.
- Stopping always hands the hub back to itself (the hand-back command),
  whatever went wrong: also on Ctrl-C and when an error ends the program. A
  fan the file put into Time Warp is taken out of it first: a fan left in it
  by a program that died would go on flashing by itself.
- A reading's questions go one behind each frame, so the lights do not wait
  for a reading. A speed that has to be set is never put off for a frame:
  fans before lights.
- What a hub is told and what it answers was read in the source of the
  program [THANKS.md](../THANKS.md) names for the hub (its fan hub's part is
  `src/devices/lsh/lsh.go`) and heard on real hubs.
  [HARDWARE.md](HARDWARE.md) has what was learned about the hub the hard
  way. Fetching that source to read it is a download, so it needs the
  owner's yes; keep it outside the checkout.

A light's place is not known from this file. Which fan is which, and where
each light sits, is the map, and the map is made from the master with the
owner looking (MULTI_MACHINE.md, "The map").

**Done when** the five parts each have their lines written down, with what
the owner saw, and the tests pass on this PC. A part that is not done says
where it stands and what stopped it. Then go on to step 4.

## Step 4: measure ours, and compare

The same numbers as the baseline, measured the same way, with the two side
by side. Say plainly where ours is better, where it is the same and where it
is worse.

- **The frame test** (`tools/windows/frame_test.py`) draws each of ember,
  beads and firefly as the engine does and sends every frame to the hubs
  through the hub file at the hubs' own pace, the newest frame winning, five
  minutes a theme. What to count: the frames each hub acknowledged a second;
  the longest wait between two; the time one frame takes to draw (middle and
  longest); and the processor and memory, with
  `tools/windows/program-load.ps1` as for iCUE. It stops the keeper first
  and does the keeper's work while it runs; start the keeper again after.
- What a theme's look costs on this PC's Python, away from the hubs:
  `tools/windows/look_cost.py`. No rate may be lower and no frame later with
  a theme's look than with the plain picture. If one is, write the numbers
  down and say so; the looks are not trimmed to mend it.

**Done when** every number in the baseline has its partner, or a line saying
why it has none.

## After that

**The keeper** holds the hubs once iCUE is gone: one small program on top of
`orchestratorgb/devices/linkhub.py` that starts when the owner signs in (Windows' own Task
Scheduler, for this user; no service, no driver) and takes every hub.
Nothing else is installed for it. The pump first, at 70, as the hub file
insists. With a liquid cooler on a hub, the fans are on curves from the
coolant's temperature, which the hub gives; fans that followed the
processor's temperature under iCUE get a curve from the coolant too, set so
that at rest they turn about as iCUE had them, and it is said plainly that
this is a stand-in and how it was chosen. When in doubt, faster. If
something goes wrong it gets louder, never hotter: if the temperature cannot
be read, or the speeds are more than 10 seconds late, every fan goes to 70;
if that cannot be sent, it hands the hubs back, and they run themselves. It
always hands back when it stops. [windows/keeper.md](windows/keeper.md) says
how to switch it off and take it out.

**As a slave.** On a PC paired as a slave the keeper listens for its
master's beat and lights the hubs from what the master plays
(MULTI_MACHINE.md, "The beat, as it is built": read it first). A PC
that is on its own starts no listener and opens nothing. When the beat stops
after it had come, the lights go on from this PC's own clock with the last
settings. The fans and the pump are the keeper's as before, and come first:
if drawing ever cannot keep up, the lights give way, never the fans.

- **The door.** `tools/windows/allow-beat.ps1 -Leader <address>` lets TCP
  port 27610 in from that one address, on the wired network's profile;
  `tools/windows/forbid-beat.ps1` takes the rule away. Each asks for
  Windows' permission box and does that one thing. Show the owner what
  `allow-beat.ps1 -Leader <address> -Show` says, with the master's address
  as the owner gives it; then the owner runs it without `-Show` (their
  click). The rule may stay (it lets in one port from one address) unless
  the owner wants it gone. If no beat comes, write down what Windows'
  firewall has for port 27610; do not try another way in.
- **Write no address into the repository**: this PC's and the master's
  belong in this machine's own settings (`%LOCALAPPDATA%\rgb-hardware`).
- **The key, by the master's PIN.** Nothing is carried over, and **the PIN
  is never given to an agent**. The owner runs `python -m orchestratorgb.link.role`
  themself, in a window of their own, answers that this PC is a slave and
  types the master's PIN there; then opens pair mode on the master. It says
  "Paired". The key it keeps is in `%LOCALAPPDATA%\rgb-hardware\beat.key`,
  readable by this user alone: an agent does not open it, print it or copy
  it, ever; the programs that need it read it themselves
  ([windows/setup.md](windows/setup.md), "Step 3: the key, by the master's
  PIN, typed by the owner and by nobody else").
- **Do not change** `orchestratorgb/link/beat.py`, `beatlink.py`, `pair.py`, `role.py` or
  `private.py` from here: they are the door between the PCs. If one of them
  is wrong for this PC, say what and stop.
- **A slave says nothing on the line**: the master reads nothing a slave
  sends and throws it away unread (MULTI_MACHINE.md, "What may cross the
  network" ("A slave says nothing")). The map's two files here stay the
  truth for this PC's own lights; the master works on a copy of its own and
  learns nothing over the line of what is plugged in here. If a device is
  added, taken out or moved to another channel, say so to the owner, with
  the device's name, kind, count of lights and entry; a command for that is
  not built. **Nothing a slave sends is to be added again, however small,
  without the owner's word.**
- **No entry of the map is written by an agent from a guess.** Which device
  is where is known when the owner has seen it, or a photograph of the "all"
  picture shows it. The entries are written after that, by `machine set`; an
  entry the master's mapper sends is written the same way
  (MULTI_MACHINE.md, "The map over the line").
- `orchestratorgb/map/machine.py`, which writes the map's files, tries again for up to a
  second when Windows refuses to replace or take away a file another program
  has open.

**After a fetch that changes what the keeper runs** (the keeper itself, the
beat's files, a theme's look, the cooler's screen's pictures): run
`python -m unittest discover -s tests`, then restart the keeper and read its
log for a few minutes: it follows as before (a line is live, beats heard,
none missed but for the restart). A theme's looks and pictures come by git
like everything else; nothing of them crosses the line. The keeper reads a
theme's pictures once, so new ones show only after a restart. The log must
have no "the look for ... is not used" and no "the lights give way"; if one
appears, write the whole line down. A keeper that has not fetched a new
message of the line hangs up on the first such message, as on any name it
does not know; the master then sends it none of that message for ten
minutes, or until it is restarted on the new code. So a fetch that brings a
new message is worth restarting the keeper for at once.

**The graphics card's fans**, which are on no hub, follow the master's
Tornado Mode through AMD's own library (`orchestratorgb/devices/amdfans.py`): to the most the
card allows, and given back after. What stood before is written down in the
keeper's folder first, so a keeper killed in the middle is made good by the
next one. Giving the fans back resets all of the card's tuning in AMD's
program (`orchestratorgb/devices/amdfans.py` says what that undoes, and the way for a PC
whose owner tunes the card).
