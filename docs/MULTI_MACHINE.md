# More than one machine

How more than one PC keeps one show, and how the project is put together so
that it runs on anyone's PC: the layers, how machines stay in step, what may
cross the network, the map, the flow for a new setup, and where each of the
project's things has its home. If the code disagrees with a line here, the
line is wrong.

The app on a Windows PC: [WINDOWS.md](WINDOWS.md).

## The aims

- A second machine's lights run from this project, over the network.
- Any number of machines: it has to scale and be modular.
- Easy and readable, and a project agents can work in: an agent that is to
  change one theme is sent to one place for it. It does not have to be
  perfect. It has to be easy to change, fast, and well joined.

## The picture

One app, installed whole on every machine. After the install a machine is
either the **master** or a **slave**, the words the setup asks a person to
pick (`python3 -m orchestratorgb.link.role`). The beat's code calls the master the leader
and a slave a player.

- **The master** is the machine the owner sits at: the deck, the 3D page,
  the settings. It keeps the time and says what the settings are.
- **A slave** draws its own lights itself, from the time and the settings
  the master gives it.

No picture crosses the network: the master commands, and every slave runs
its own copy of the app. A band, not a puppet show: every machine has the
sheet music and plays its own instrument; the master calls the song and
keeps the beat.

**The app loads on any machine.** Devices load only where they are. Every
file under `orchestratorgb/`, the screen saver's included, and every test file loads
with what Windows' Python lacks taken away: `fcntl` and `termios`,
`os.O_CLOEXEC` and the few other Linux names the code reaches for, and
Linux's own libraries. `tests/test_loads_anywhere.py` proves it, a fresh
Python for each file. Only `orchestratorgb/__main__.py` is left out: it is
`python3 -m orchestratorgb` itself and starts the app when loaded. How it is kept:

- The looks' shared helpers (`hashf`, `flash` and its `window`, `swell`,
  `smoothstep`, `toward`, `hue_lerp`, `make_palette` and the themes'
  palettes with `spark_color`, the desk in millimetres with `travel`) and
  the deck rings' `RING_ANGLE` are in `orchestratorgb/themes/looks.py`, which touches no
  device. `anims.py`, `linkmap.py` and `deck.py` still give every one of
  those names. No theme loads the deck's file.
- A file that uses what only Linux has on every write imports it at its
  top inside a guard (`deck.py`, `it8297.py`, `ram.py`, and the screen
  saver's lock in `screensaver/control.py`); one that uses it once
  imports it there (`app.py`'s lock, `screensaver/tools.py`'s).
  `sysfs.py` and `screensaver/control.py` add `O_CLOEXEC` only where it
  exists. `screensaver/gl.py` loads without libEGL and libgbm, and a
  drawing context says why it cannot start.
- Files still use what only Linux has when they open a Linux PC's devices;
  none needs it to load.

## The layers

The engine and the themes sit in one layer, then the pathways they use to
communicate, and finally the end devices.

| Layer | What it is | Where it is today |
| --- | --- | --- |
| Engine and themes | What to show, and the loop that asks for it | `engine.py`, `anims.py`, `themes/ember/kept.py`, `themes/beads/kept.py`, `themes/firefly/kept.py`, `kb_looks.py`; what the looks share, `looks.py` |
| Pathways | How a frame, a setting or the time gets from one place to another | `engine.Output` and `engine.Peripheral`, `stage.py`, `api.py`, the viewer's stream; the beat (below), `beat.py` and `beatlink.py` |
| End devices | The one file that knows how a kind of hardware is spoken to | `galleon.py`, `deck.py`, `st100.py`, `it8297.py`, `ram.py`, `linkhub.py`, `nightsword.py`, `mm700.py` |

The rule: loose inside a layer, exact at the borders. What a theme hands the
engine, what a pathway hands a device, the beat and a device's entry are
agreements; each is written down and tested, so an agent can change a theme
without reading the engine or breaking a device. Inside a layer nothing has
to be perfect.

Every device in the engine is "open, `send(payload)`, `close(restore)`" on
its own newest-frame-wins thread (`Peripheral`, `Output`), and the lights
are described as data with a revision (`lighting_layout.py`).

A change to this structure is proven by the tests and by
`python3 tools/verify/regress.py` on every surface it has (`--list`). The
looks never change to get there, and no rate or quality is cut.

## How machines stay in step

### The timetable rule

A look that must match across machines is written so that a light's colour
comes only from **the show time and where the light sits**. No dice rolled
while it runs (no `random` stream) and no memory from one frame to the next.
Then two machines with the same time show the same moment without talking.
Nothing "fires": each frame asks what time it is and works the whole picture
out again.

Each theme has two forms in the code, and the code's words for them are
`kept` and `new` (`python3 -m orchestratorgb.themes.rig`). The kept one is the engine's
scene in `anims.py`, written for the twelve fans of `orchestratorgb/map/linkmap.py`. The
new one is the theme thought again for the whole setup, in
`orchestratorgb/themes/<theme>/look.py` (below, "Where a look plugs in").

The keyboard's looks are written the timetable way for the three new looks
(`kb_looks.py`: there everything is a function of the time handed in, so two
engines show the same picture); the kept beads' is a function of the time
too, but each engine hands it its own time since it started, so two would
show it out of step; with the kept ember and firefly it also reads the
scene's own state, which rolls dice at each start, so there two engines
would differ.

How a moment is found from the time alone, from the keyboard's beads look:

```python
n, a = divmod(t - lag, scene.MOUSE_DRIP)   # n: which drop this is; a: how old it is
```

The drop's age says what it is doing (swelling, falling, splashing). Its
number, put through `hashf` (`looks.py`), says where it lands. `hashf` gives
the same answer for the same number on every machine, so the look of chance
stays: everyone holds the same shuffled deck and the time says which card to
turn.

- It does not become a loop. `hashf` only comes round after 2^64 numbers: at
  one a second that is about 5.8 × 10^11 years.
- **Show time counts from a fixed date**, the same on every machine, never
  from when the app started. The engine hands a scene `t = now - t0`,
  seconds since its loop began (`engine.run`), so a look drawn from that
  begins the same way after every restart; and with every frame it hands
  the show time (`Frame.show`), from the one clock the beat goes by, which
  a scene written the timetable way takes its colours from. Counting from a
  date also lets a machine that restarts drop back in at the right place.

The kept fan themes are **not** written this way. They keep memory and roll
dice, seeded fresh at every start (`random.getrandbits`): the sparks, the
drips, the fireflies. They stay as they are. A look for another machine is
written the timetable way from the start, and so is every new look.

**Where a look plugs in.** `orchestratorgb/themes/rig.py` hands a theme's `Look`
(`orchestratorgb/themes/<theme>/look.py`) every light of a mapped machine with its place and
takes colours for a show time; a slave's keeper lights that PC through it,
and the master's viewer draws that PC through the same code; `follow.py`
keeps the fade, the brightness and Time Warp. A look is told when its theme
was chosen (the beat's `theme_at`, to a `frame()` that asks for `chosen`).
Until a look is written for it, and for a theme that has none, a machine
that follows the beat shows `follow.py`'s plain picture, each hub a row of
lights from first to last. The engine hands every frame its show time
(`Frame.show`), so a new scene on the master and a Look on a slave show the
same moment. A new scene for the engine's own lights is on trial beside the
kept theme (`python3 -m orchestratorgb.themes.rig`): the engine shows it only for the
themes the PC's trial file names, and it gives way to the kept one for good
if it fails. With no `themes/<theme>/look.py` in the repository all of this lights
exactly what it lights without one: the kept themes on the engine's lights,
the plain picture on a mapped machine.

**A Look that fails.** Every colour of every frame a Look gives is checked
(`rig.Machine.row`), and a frame it cannot give is the plain picture for
that frame alone; the next is the Look's again if it can give it. Which it
is comes from the frame's show time, devices and theme alone, so a slave and
its master's page, each asking a copy of its own at moments of its own, fall
back alike with the same code and the same map. What can still differ: the
code on the two PCs, until both have fetched; a graphics card, which is in a
slave's looks only once it has answered there while the master's copy of the
map always lists it (ember's hub colours depend on it); a map entry the
slave refuses whole where the page drops only that entry; a hub that counts
a device's lights otherwise than the map; each hub drawing at show times of
its own where the page draws all at one; a beat lost or late, which moves
the slave's brightness ease; and the last digit of the two PCs' maths
libraries.

**A screen that keeps time with its theme.** A cooler's screen on a slave
shows a picture for the theme (`orchestratorgb/themes/<theme>/cooler_pictures/`). Both PCs
hold the same pictures and the same clock, and one function,
`rig.screen_frame`, names the frame for a show time; a theme has a say in
which picture shows when (`screen_frame` in `orchestratorgb/themes/<theme>/cooler_screen.py`),
so that a screen can take the theme's own moments at the instant the lights
do. The keeper shows that frame on the real screen
(`coolerscreen.theme_loop`), and the master's viewer tells its page the same
number, with the pictures sent to the page once, small (AGENTS.md, "The
drawn cooler's screen"). Nothing new crosses the line for it.

**Lights that have no place in a map.** A graphics card's lit parts are one
more row of lights for a look, lit by the same call as a hub's row and told
in the map with no place (`cardlights.MAP_ROW`: `7550-1 aorus 5`, three fans
and two logos, each one colour). A board's own light
(`orchestratorgb/devices/boardlight.py`) follows the show in one colour of the plain
picture: it is not in a machine's map and no theme's own look lights it
(`boardlight.MAP_ROW` is the row it would be).

### The beat

The one message the master sends each slave, a few times a second, always
the same shape:

- the show time;
- the settings **as they stand**: the theme and the show time it was chosen
  at (so every machine starts the fade at the same instant: `follow.ROLL`
  after it, as the master's own fans do, since a change rolls out from the
  master's deck and reaches its fans about half a second later), the
  brightness, Time Warp (on or off, the colour, the blades' way). The
  slave's fan speed is a setting too, in a message of its own ("The fans'
  dial", below);
- the master's version of the project;
- for a look where one machine leads (below), the few numbers its followers
  need. No look has one machine lead today, and the beat has no such field.

Settings, never presses. A press that is lost, or made while a slave was
off, is gone; a setting that rides on every beat puts itself right on the
next one, and a slave that has just started catches up at once.

The time: a slave never changes its clock. It keeps one number, how far its
own stopwatch is from the master's. The master says the show time and the
slave takes it as it arrives, so the slave is behind the master by the time
a beat takes to get there: about 0.2 ms, measured between two PCs on one
wired network, which no light shows (a frame is about 10 ms). A slave says
nothing ("What may cross the network"), so nothing measures the trip and
nothing takes it away. A correction is eased in, never jumped, so the lights
never hiccup.

When the beat stops, a slave goes on playing by its own clock with the last
settings it had. It has the themes; it only drifts, slowly, until the beat
is back.

### The beat, as it is built

The design from the rules above and under "What may cross the network", and
how it is built. It is in two files that load on any machine and touch no
device: `orchestratorgb/link/beat.py` (the time, the messages, the slave's clock; no
network) and `orchestratorgb/link/beatlink.py` (the sealed line between a master and a
slave). `orchestratorgb/link/pair.py` and `orchestratorgb/link/role.py` are the install's questions
and pairing by the master's PIN. Each file's top says what was decided where
this page leaves it open.

Who listens and who calls. A PC on its own does neither. A slave listens:
for ten minutes while it waits to be paired (`python3 -m orchestratorgb.link.role`), and
from then on its keeper holds the line's listener, while its PC is a slave
that holds a pairing (`orchestratorgb/engine/keeper.py`). `python3 -m orchestratorgb.link.beatlink
listen` listens by hand, for a trial. The master never listens: in pair mode
(`python3 -m orchestratorgb.link.role pair`) it calls out, and its app calls every slave
it is paired with and sends its real settings (`orchestratorgb/link/leading.py`). A
slave's keeper lights its hubs from them (`orchestratorgb/engine/keeper.py` with
`orchestratorgb/link/follow.py`). Time Warp on a slave is a held colour and the blades'
way: the keeper sets the switch in each fan that has one (a QX or an LX; an
RX has none). Time Warp's other choice, "hold the theme's picture", which a
beat's fields cannot say, crosses in a message of its own ("Time Warp on the
theme's picture", below).

- **The show time** is the seconds since 2026-01-01 00:00:00 UTC. The master
  reads its wall clock once when it starts and counts on from there with its
  own stopwatch, so the show time never jumps while it runs. The kept themes
  go on getting the time since the engine's loop began (`now - t0` in
  `engine.run`); only a look written the timetable way for more than one
  machine takes the show time.
- **The line.** The slave listens on one port (27610) on its wired address;
  the master calls it and keeps the line open. TCP, sealed with TLS and a
  pre-shared key (Python's own `ssl`, which has such keys since 3.13): no
  certificates, no open mode. The key is 32 bytes, one for each slave, kept
  in a file only its owner can read and never in git; the two machines come
  by it by pairing with the master's PIN ("What may cross the network"). A
  caller without the key gets no further than the handshake.
- **A message** is one line of JSON, at most 4096 bytes, with a fixed list
  of names and for each name a fixed list of fields, each with its kind and
  its range. Anything else (an unknown name, a field too many or too few, a
  number out of range, a line too long, a line that takes too long to come)
  ends the line. It holds one way, because the line goes one way: a slave
  sends no message and the master reads nothing a slave sends, so nothing
  of a slave's is left to check. No field is ever a file's name, a command
  or an address.
- **The names**, and no others. From the master: `beat`, `fans` ("The fans'
  dial", below), `hold` ("Time Warp on the theme's picture", below),
  `tornado` ("Tornado Mode", below), and the map's four orders, `test`,
  `entry`, `forget`, `air` ("The map over the line", below). **From the
  slave: nothing.** `beat.py` can neither write nor read a message of a
  slave's, nor one of the master's that exists only to be answered.
- **A beat**, four a second: its number; the show time as it left; the trip
  one way, which is always 0 (no slave answers, so no trip is measured; the
  field stays until the beat's shape next changes, so that a slave on older
  code still takes the beat); the theme and the show time it was chosen at;
  the brightness; Time Warp (on or off, the colour, the blades' way); the
  master's version.
- **The slave's clock.** One number: how far the slave's stopwatch is from
  the master's show time. Each beat gives a new reading of it (the beat's
  show time plus the trip it says, less the slave's stopwatch as the beat
  arrived). The number moves toward the reading by a little each time and
  never jumps, except the very first reading, which is taken whole. With no
  beat the number stays and the slave plays on.
- **Whether a slave is there** is told by the line alone, since a slave
  says nothing whether all is well or its PC has lost its power. The line is
  up while that machine takes what is sent; when nothing sent has been
  received for 3 s (`beatlink.DEAD`) the system gives the line up, which the
  master asks it to (Linux's `TCP_USER_TIMEOUT`; another system's own,
  slower patience). `tests/test_beatlink.py` cuts the wire under a live
  line, in a network of its own, on every run: the line is taken for lost,
  and it comes back when the wire does. What cannot be seen: a slave whose
  program hangs while its PC stays up counts as there until the system's
  buffers are full, a minute or more. Its lights and fans are its own to
  look after.

### Things that react to each other

A timetable look has no memory, so "this firefly nudges that one and they
fall into step" cannot be written that way directly. The engine can still
make up for the nudging and almost do it, two ways:

1. **Write how it ends up.** Each firefly has its own lateness, and that
   lateness shrinks along a smooth curve of the time. No nudging is worked
   out and it looks the same. Firefly's pull is such a curve (`coupling(t)`
   in `themes/firefly/kept.py`), and the new firefly look falls into step this way on
   every machine, with nothing carried on the beat (`coupling` in
   `themes/firefly/look.py`).
2. **One leads, the others follow.** The master's swarm does the real nudging
   and puts the moments of its flashes on the beat. A slave's fireflies are
   nudged by them and never nudge back. `themes/firefly/kept.py` treats its far
   fireflies, the mouse's and the stand's that way (the kick heaps;
   `ph - nudge * sin(2π ph)`). It is one-way, and after a missed beat a
   slave's fireflies coast on their own clocks until the next flash. Not
   built between machines: no beat carries a flash.

### Ember's roar

In the kept ember a roar's *start* is rolled live
(`roar_due = t + roar_rng.uniform(*ROAR_EVERY)` in `anims.py`); only how it
travels is a fixed table (`EMBER_ROAR_AT`). For every machine to roar at the
same instant the start times are read off the show time with `hashf`, over
the same range, so it looks the same and comes as often. The new ember look
does so (`ROAR_SLOT` in `themes/ember/look.py`).

### The fans' dial

The deck's fan knob on the master turns a slave's fans too: the line carries
what the dial says, a percent.

- **Three ways for the deck's fan knob** (`state.py`, `fan_dial`,
  `State.dial`): `pc1`, the master's own fans; `pc2`, the slave's; `sync`,
  one number for both. The gauge names them PC 1, PC 2 and SYNC. PC 1 and
  PC 2 each have a number of their own. SYNC has one for both, and it starts
  afresh every time: the dial coming into SYNC puts both PCs at 50, and the
  dial leaving it leaves both PCs' own numbers at what SYNC then stood at.
  From PC 1 to PC 2 nothing moves. The gauge shows a way's number as it will
  be from the instant of the double tap (50 for SYNC), before the fans
  follow.
- **A double tap steps to the next way**, with ordinary timing: two presses
  within 0.4 s, a desktop's usual double-click time. So a single press,
  which still sets 50, does its work only once 0.4 s have passed without a
  second. The fans follow a new way 0.6 s after the last double tap, so
  stepping past a way never touches a fan (`controls.py`).
- **A slave looks after itself**, because nothing comes back from it: the
  master takes it that its number landed, and the slave's own rules take
  over where it did not. On the slave (`keeper.py`): under 40 C of coolant
  the dial's number rules; above that its fans turn at least 80 % at 42 C
  and 100 % at 45 C whatever the dial says; a reading that is missing still
  means louder; and when the dial has said nothing for 10 s the fans are on
  that PC's own curves again.
- **With no slave's fans on the dial the knob is one number**: a turn moves
  the master's fans, a press sets 50 at once, a double tap is two presses,
  and it steps to no other way. The way the dial stood in is kept, and it is
  there again when the slave is.
- **The gauge** (`gauges.py`): one tube and one number. While a slave's
  fans are on the dial, the word under the number is the dial's way, where
  FANS stands otherwise, and for a moment after the knob is stepped the
  three names stand in a row with a line under the chosen one (AGENTS.md,
  "The fans' dial"). Under it: for PC 1 the air in and out; for PC 2 a
  speed **worked out on the master** from the percent, a plain number, from
  speeds measured for each kind and size of fan, since a 140 and a 120 turn
  differently at one percent (`fan_speeds.py`; such a table is measured on
  a PC that has the fans, with `tools/windows/fan_speeds_measure.py`, and
  comes by git; a kind and size nobody measured has no speed and is left
  out, never guessed); for SYNC that it is both PCs.

How the percent crosses: a message of its own, `fans`, one whole number,
sent every second and at once when it changes (a setting, never a press).
It is not on the beat because a beat has one fixed shape, and a field more
would end the line to a PC that has not fetched yet. A PC on older code
does not know `fans` either and would end the line over it, and it cannot
say so beforehand (it says nothing). So the master goes by what the line
itself shows (`beatlink.Caller`): it sends none to a slave that still sends
on the line (code old enough to answer a beat), and a slave whose line ends
within a second of its first `fans` message is taken not to know it and is
sent none for ten minutes, or until its line, once up, ends for any other
reason (its program may have been started anew on newer code: it is then
told again at once); the app's log says so. **Whether a slave's fans are on
the dial** is likewise read off the line alone (`takes_fans`: a line is up,
`fans` messages go out, and it outlived the first).

What the master cannot know, since nothing comes back: whether a number
landed, and when the slave's safety net has sped its fans past it. The speed
on the gauge is what the percent would give, not a reading.

### Time Warp on the theme's picture

The deck's Time Warp page holds the master's fans in one of nine colours, or
on the picture the theme showed when its theme key was pressed
([TIMEWARP.md](TIMEWARP.md)). A beat says the first: on, the colour, the
blades' way. It cannot say the second.

What crosses is one more message of the master's, `hold`: whether a picture
is held, and **the show time of the frame the master's fans took theirs
on**. No picture crosses, as ever. The slave draws its own lights' picture
for that show time, with the look it lights itself by, and holds its own
fans on it. So the two PCs stand on the same moment of the theme, each on
its own lights.

- **On the slave.** The fans its hubs can put into Time Warp (a QX or an
  LX) go in and stand on that picture, the same bytes on every frame
  (`follow.still`; `keeper.held_runs` says where they are in a hub's row).
  Everything else there goes on with the theme, as the master's other lights
  do: an RX, a cooler and its cap, a graphics card, a board's light, a
  cooler's screen. For a colour every light there still takes the colour. A
  hub whose row is not known holds no picture.
- **Made up for the dimness.** A fan in Time Warp looks about a fifth as
  bright as it is lit. Once its hub has taken a fan in, that whole fan is
  lit up to five times its picture's numbers, as far as its brightest
  light leaves room: one step, as the master's own held fans get
  (`engine.warp_boost`).
- **The blades' way** is the beat's `warp_turn`, which says it while a
  picture is held too.
- **A change of theme** lets the picture go on both PCs, and the new
  theme's is taken when the change is over; the theme key pressed again
  is a new picture on both.
- **How it crosses.** `hold` goes out just before a beat: when a picture
  is taken, every second while it stands, and once when it ends. The
  listener keeps it and puts it into the settings with the beat that
  follows (`warp_picture`), so from a colour to the picture and back a
  slave never sees Time Warp off in between. A hold that is no longer said
  ends by itself there after three seconds.
- **A PC that has not fetched** does not know `hold` and would end the
  line over it. So nothing is sent while no picture is held, and, as with
  `fans`, a slave whose line ends within a second of its first `hold` is
  taken not to know it and is sent none for ten minutes, or until its
  program has been started anew (the app's log says so); the beat tells it
  Time Warp is off and it goes on with the theme. The first `hold` and the
  first `fans` on a line never go within that second of each other, so the
  line's end says which of the two was not known.
- **On the 3D page** a slave's held fans are drawn standing on the same
  picture, by the same call, as they are lit before the make-up.

What goes where: `fanhold.Hold.picture` (the frame), `telemetry.playing`
and `leading.settings_of` (its show time), `beat.hold` and `beatlink`
(the line), `follow.picture` (the lights), `keeper.py` (the hubs),
`fan_map.py` (the page).

How it is held: `tests/test_beatlink.py` (`HoldTests`) holds the message over
a real sealed line on this machine, one way like all the rest. On a slave, a QX
and an LX go into Time Warp on the keeper's own picture of the very frame the
master took, byte for byte the same until Off; an RX, a cooler and its cap go
on moving; nothing comes back on the line. Not seen on a slave's real fans.

### Tornado Mode

The master's deck has one easter egg that puts every fan at its most
(AGENTS.md, "Tornado Mode"). For a slave's fans on its hubs nothing new
crosses: while it blows, the dial says 100, and they follow the dial. For
the fans a slave's dial never moves (a graphics card's) one more message of
the master's crosses, `tornado`: one flag, that it blows or that it no
longer does. It is a state, never a press: said when it begins, again every
second while it blows, once when it ends, and a slave lets go by itself five
seconds after the last one (`beatlink.Listener.tornado`), so a master that
goes in the middle leaves nothing blowing. It is not answered.

Only a slave whose fans are on the dial is told, and one that ends its line
over its first `tornado` is taken not to know it and is left alone with it
for ten minutes, as with `fans` and `hold`; the first of any two of the
three never go within a second of each other on a line, so the line's end
says which was not known. What a slave does with it is its own
(`keeper.blow_card`). On Windows, for an AMD graphics card, that is
`orchestratorgb/devices/amdfans.py`: the card's fan curve to the most the card allows
through AMD's own library, and what stood before put back after, a note of
it kept in the keeper's folder so that a keeper killed in the middle is made
good by the next.

How it is held: `tests/test_beatlink.py`, "TornadoTests", over a real sealed
line to a real listener, and `tests/test_keeper.py`, "The master's Tornado
Mode", to a keeper on made-up hubs with a made-up way to a card's fans. Seen
once on a real slave with such a card: its hubs' fans and the card's all
went up, and all came down when it ended.

## What may cross the network

The rules, worked out from first principles, in the order they matter:

- **Numbers over the network, programs by git.** A number (a time, a colour,
  a brightness, a map) can only be looked at. A program is run. If the network
  could deliver a program, anyone who got a key or got into the master could
  run anything on every slave. So a theme, or any other code, reaches a
  machine the way any program does: someone installs it there, or that machine
  fetches it from git itself. A theme is not updated over the LAN.
- **The master calls; a slave never calls the master or another slave.**
  The less trusted machine is the one with games, mods and downloads on it.
  The master opens no door for this: everything the app listens on is this
  machine only (`127.0.0.1`: the API on 27600, the viewer on 27602).
- **A slave says nothing.** A slave only listens. It never calls anyone,
  and on the line the master opens it answers nothing: no echo of a beat, no
  map, no list of what it has. The master's beat is enough when the themes
  are already there by git; a map is made between the owner and whoever
  works on that PC, not by the master pulling a slave's devices; and for
  the fans the master takes it that its number landed, and the slave's own
  rules take over where it did not. So:
  - no message of a slave's exists: `beat.py` can neither write nor read
    one, nor a message of the master's that exists only to be answered;
  - a slave's program writes nothing on the line (`beatlink.Listener`
    answers no message);
  - the master reads nothing a slave sends. What arrives is taken off the
    line so that it cannot pile up, counted by its bytes, and thrown away
    unread (`beatlink.Caller`); more than 64 KiB in a second ends the line.
    A slave on code old enough to echo a beat echoes into that;
  - what still goes both ways is the system's, below this project, and no
    part of it is a message: the seal's own handshake, and the network's
    receipts for what arrived. Nothing in the project reads either.

  What it costs: a slave's lights are behind the master's by the trip
  (about 0.2 ms, measured between two PCs on one wired network); the master
  cannot say how far off a slave is, or which version it runs; a slave
  whose program hangs while its PC stays up counts as there for a minute or
  more ("The beat, as it is built"); and what a slave has plugged in
  reaches the master by git, from whoever works on that PC, not over the
  line ("The map over the line"). **Nothing a slave sends is to be added,
  however small, without the owner's word.**
- **One key for each slave.** A message without it is dropped. A slave
  will not start as a slave without one, and there is no open mode. One
  slave can be taken off without touching the others. Nobody has to carry
  a key from one machine to another: the two come by it by pairing with a
  PIN. The install asks whether the PC is used on its own or with others;
  with others, whether it is the master or a slave; a master sets a PIN of
  six digits of its own, and a slave is asked for its master's.
  - `orchestratorgb/link/role.py` asks those questions (`python3 -m orchestratorgb.link.role`) and
    keeps the answer in the machine's own folder. On its own, nothing
    listens and nothing is called.
  - The master keeps **a PIN of six digits its owner chose**, in a file only
    they can read; `role pin` says it again on the master. It is never put
    on the 3D page, which other devices are shown, nor in the app's answers
    to other programs. The few PINs anyone would try first are refused.
  - The PIN is typed once on a new slave, which then waits ten minutes to
    be found. **The master does nothing about pairing until its owner opens
    pair mode** (`role pair`): it does not look for connections all day,
    only while that window is open. For those ten minutes the master looks
    through its wired network for a waiting slave, and the two **agree on a
    new key** (`orchestratorgb/link/pair.py`), which never crosses the network and is
    never shown. Which of the two is started first does not matter. The
    master calls and the slave waits, and not the other way round, because a
    call in to the master is what a PC's own firewall stops, and the master
    would have to be opened by hand. So the master still takes no call,
    ever.
  - Six digits are never used as a key themselves (anyone listening could
    try all million at home): the two sides run SRP-6a, a published way to
    agree on a large secret from a small one (RFC 5054; checked against its
    test vectors), in which a listener learns nothing, someone posing as
    either side gets one guess a try, and a machine passing the lines on
    makes the pairing fail.
  - **The tries are counted for good**, because this PIN lasts: after five
    wrong tries pair mode closes and cannot be opened for ten minutes; each
    time it happens again the wait doubles, up to a day; a pairing that goes
    right clears it, and so does the owner on the master (`role unlock`). A
    guess against the master can only be made while its owner holds pair
    mode open. A slave counts for itself: five wrong callers and it stops
    waiting.
  - What the PIN is worth to someone who did guess it, from inside the same
    network: they could join as one more slave and be told the show time
    and the settings, or pose as the master to a slave being set up at that
    moment. Nothing more: the beat carries no command.
  - **The PIN is typed by the owner, and no agent reads it.** The point of
    it is that it is never typed into a chat with an agent, and that an
    agent is never able to read it. So the PIN is typed by the owner into
    the program itself (`python3 -m orchestratorgb.link.role`, in a window of their own)
    and is never given to an agent, and no agent reads a PIN's or a key's
    file. An agent runs as its owner's user, so that is a rule it keeps, not
    a lock.
  - Not built: a window to do all this in: the questions are asked in a
    terminal. The app acts on the role: it sends its beat only while this PC
    is the master (`leading.py`), and a keeper follows a master only while
    its PC is a slave. A master on Windows would look through too small a
    network (`wired_networks` reads the true size only from Linux's `ip`).
- **A short fixed list of messages.** A slave understands the beat and the
  mapper's four orders: one of the map's own test pictures, a device's
  entry, taking an entry away, and which way a fan blows ("The map over the
  line", below). It answers none of them. Anything else is dropped. No
  message names a file, a command or a place to fetch from, and none
  carries a colour or a frame.
- **The slave's firewall** lets that one port in from the master's address
  only. No router changes; nothing is reachable from the internet.
- **Never sent:** a key press, a press time, anything typed, and the keys that
  are the master's own business (the three app keys, the monitor key, the
  screen saver key, the number pad and its page). The rules in AGENTS.md about
  the deck and the number pad hold on every machine.
- **Versions.** Each beat carries the master's version. A slave that is
  behind goes on playing what it has and can say so in its own log; the
  master cannot know it (a slave says nothing). Later a slave may fetch
  the new version from git by itself on hearing that: the network still
  carried only a number.

Sealing a message with a shared key costs 0.05 ms a message, 0.08 at worst
(measured on one PC with Python's own `ssl` and a pre-shared key, sender and
listener both there).

### Ways that were looked at and dropped

So that no agent proposes them again without something new:

- **Lending the hub's USB over the network.** It has no lock at all; the
  master would accept a USB device the other machine describes, so a
  broken-into slave could pose as a keyboard to the master; and every USB
  message waits for a trip there and back.
- **The master draws every frame and sends them.** The wire becomes part of
  every frame, one machine draws for all, and a slave is dark without the
  master.
- **A recording made ahead of time and played back by the clock.** It works,
  and the fans' part of a theme can be drawn many times faster than real
  time (26 to 32 times, measured on one PC), but a recording ends, so the
  show repeats, and the master would have to play from it too. The timetable
  rule gives the same result with nothing recorded.

## The map

A machine's lights are put into a map the way a person sees them: a light is
lit, the person says where it is, and so a 1:1 map of the lights is built.
The master is given that ability for every machine.

So mapping is something the master can do, not something written into the
code:

- The master shows test pictures on any machine's lights ("light this one"),
  the person says where it is, and the answers go into that machine's
  **config file**: its map, a file of its own in that machine's folder
  (`orchestratorgb/map/machine.py`). What crosses for it is a picture's name and
  numbers, never a colour or a frame ("The map over the line").
- **One entry for each device, in the config file of the machine that has
  it.** A slave draws its own lights, so it needs its own map anyway; and a
  device is added or taken away by adding or removing its one entry. The
  themes and the 3D view both read those entries.
- Two things are kept apart. **What a kind of device is** (a QX fan has 34
  lights in four rings, and which comes first) is the same for everyone who
  owns one: it lives in the project, with that kind's end-device file.
  **Where this one sits** (which channel or socket it is on, its place in the
  case, which way it faces, which way its air goes) is that machine's own: it
  lives in its entry.
- The mapper is the tool that edits entries. It runs on the master and can
  edit any machine's: it sends a corrected entry there, a number one way.
  What that machine has plugged in the master knows from its own copy of
  that machine's map ("The map over the line"). It also edits the entries
  of the PC it runs on, where the app drives that PC's own hubs, and sends
  those nowhere ("This PC's own map", below).
- A config file is never in git. The project carries the ability to map,
  never anyone's map; a lost map can be made again in a sitting.
- The rule in AGENTS.md holds: where a light is, is known only when the person
  has seen it. Leave a test colour up until they answer.

The twelve fans of the kept themes are apart from this (the part
`twelve-fans`). Those themes read `linkmap.py`, written by hand in code, and
`fan_map.py` has a page of their own where the twelve are placed in 3D and
saved to `fan-layout.json` in the state directory: one entry a fan (its
position, its rotation, its air's way), which the 3D view reads and the new
looks' scenes stand those fans by. That page's rule is that a layout is
exactly those twelve fans (`validate_layout`).

What a map does not do: it says where a light is, not what a theme should do
there. In the kept ember the coal bed is the bottom row and the floor fans
because someone looked at that case and decided. On a new machine an agent
writes that part, for every theme, and a plain default drawn from positions
lights a new machine or device sensibly until an agent has.

### The map, as it is built

- `orchestratorgb/map/kinds.py` is what a kind is: a device's rings of lights in the
  hub's order (QX 34 in four rings, LX 18 in two, RX 8, the TITAN's 20 and
  24), and a case's places for a fan (the 7000D's twelve and the cooler's
  head, by name: `front-2`, `top-1`, `tray-4`, `rear-1`, `cpu`; the same
  numbers as the 3D model's). The QX's and LX's rings were seen on real
  fans; the RX's and the TITAN's order has been seen by nobody.
- `orchestratorgb/map/machine.py` is the machine's own map, a file beside its other
  settings and never in git: which kind of case it is, and for each device
  one entry, written only by whoever saw the lights
  (`python3 -m orchestratorgb.map.machine set AB12-3 front-2 out 90`): its place,
  whether its lit face looks out of the case or in, and where its first
  light is. A place holds two fans when a radiator is between them, an
  outer and an inner one: the 7000D's table has twelve places, and a PC
  with push and pull on a radiator in its top has six fans there, three
  each side of the radiator. Which fan is where is not known until it is
  seen. A device is named by four letters of its hub's serial and its
  channel. `machine.lights()` gives every light's place in the case from
  the entries and the kinds: what a look for that machine is drawn from.
- **Seeing which is which**: a test picture, ordered in a small file that
  whatever holds the hubs looks at, ending by itself when its time is up
  (`python3 -m orchestratorgb.map.machine test all`, `test one AB12-3`, `test split`,
  `test split AB12-3`, `test off`). "One" lights one device and leaves the
  rest dark. "All" gives every device a colour of its own, its first light
  white and its second dim white: one photograph of a side then says which
  device is where and how each is turned. On many fans at once that is a
  lot to take in, and the mapper's page orders only "split". "Split" shows
  only how a device is turned: on its outer ring one white light at the
  bottom and a short green tail beside it, and every other light dark
  ("White at the bottom, a short tail, and the cooler in two", below). It is
  drawn from where the map says each light is (`machine.split_colour`):
  **when a device's entry is right, its white light is at the bottom and
  its tail on the place's side** (`machine.frame`: a place's up is the
  case's up, and the front for a fan that lies flat, the top's; its side is
  the glass side, and the front for a place against the glass or the tray).
  A device with no entry is drawn as if it were screwed on upright with its
  lit face seen.
- Whatever holds the hubs (the keeper) shows a test that stands, and writes
  down what it found each time it takes its hubs.

**The mapping is done on a page, and not from photographs.** The mapper's
page shows the case with its places; the owner chooses one of that PC's
devices, which lights up there alone, and puts it into the place they see
it in.

**Which of the two is turned: the real lights, not the drawing.** A person
turns the real lights until they match the drawing, never the drawing until
it matches the lights:

- the drawn fan never turns: a line straight up, the white light at the
  bottom, its tail on the place's side, the same for every fan;
- "Turn the lights" changes the entry's turn by one light, the machine draws
  its picture from the entry, and so the picture goes round the real fan;
  the owner presses until the real one looks like the drawn one;
- "Tail is on the wrong side" is for the white light at the bottom with its
  tail on the other side: it sends the other facing alone, which leaves the
  white light where it is and moves the tail across;
- putting a device into a place, or moving it, never changes what the real
  one shows (it is given the facing that keeps which way its lights run);
- the buttons carry no promise of clockwise: while the facing is still
  wrong the real lights go round the other way.

**A QX's back rings mirror its front rings.** A QX has rings on both faces,
and each runs clockwise seen on its own face, from half past four on its own
face. So, seen from one side, the back rings run the other way, mirrored
across the fan's own upright (`kinds.py`: `datum`, `ring_turns`).
`machine.lights`, the split picture and the page's drawing all use it, so
both faces' rings are lit on the same side: with every ring taken to run
the same way round, the lit part of the ring on the far face would show as
the mirror of the near one's, two white lights side by side; with the back
rings mirrored, both faces show the same. A fan new to the map starts as one
screwed on upright (a QX at 135 degrees), and the turn steps from there, so
a square-mounted QX's four true turns can all be reached. Seen on a real QX,
for its two outer rings: where the first light is, and that the two faces
mirror. Not seen: where the first light of a QX's hub rings is (taken to be
as the outer rings'), the LX's datum (not needed: one face), and the RX's
and the cooler's lights altogether.

**The drawn fan is a sign, not a picture of the lights.** A placed device
is drawn as a sign made from its place and its rings' sizes alone: the line
straight up, a dark band for each size of ring that is lit, the white light
as a ball at its mark and its tail up the place's side. Nothing of it comes
from the entry's turn or facing: a press changes none of its pieces, only
the entry's turn in the list beside it, so only the real lights turn. (A
dot drawn for every light where the entry puts it does not work: a hub
ring's six or four dots sit at other angles after each press of one light,
so they hop, the drawing moves with the real lights, and a person can never
line the two up.)

**White at the bottom, a short tail, and the cooler in two.**

- The split picture is one white light at the bottom of a device's outer
  ring (a QX's two, one on each face, at the same spot) and nothing else but
  its tail. The inner rings are dark (`kinds.lit_rings`).
- One light looks the same in a mirror, so by itself it would not show the
  facing, and a mirrored map would look right. So the white light keeps a
  tail: the two or more lights beside it, up the place's side, green
  (`machine.tail`). With the facing wrong the tail is on the other side.
  The button for it sends the other facing alone, which leaves the white
  light at the bottom and moves the tail across. It is named for what the
  person sees: "Tail is on the wrong side".
- **Which way a fan blows is never worked out from its lights.** What the
  lights show is where each light is and which way round they run; that is
  all a look needs. Working it out from the facing, by way of which face
  each ring is said to be on and which way a normal fan's blades push, is a
  guess on a guess: a QX's two faces look alike from either side (so the
  tail says which of its two rings is the near one, not which face has the
  hub's cap), and a reverse-blade fan pushes the other way, which the hub
  does not tell. So the mapper has two buttons for a placed fan, Intake and
  Exhaust, and the word is kept in the fan's entry on its own machine
  (`air`: `machine.say_air`; over the line the master's `air` message, and
  one more word on the fan's row of the map; an entry message says nothing
  of it and leaves it be). Saying it also turns the fan round for the
  lights, as turning a real fan round would: by a normal fan's rule an
  intake's lit face looks out of the case. That is where the lights start
  from, not what decides them: the tail still shows whether they run as the
  entry says, its button still mends them, and a fan mended so stays mended
  when the word is changed.
- The hub counts the cooler's screen cap's 24 lights with the cooler's 20
  and lists the cap after it, on a channel of its own, with none. They are
  two devices in the map, `titan` and `cap` (`kinds.apart`, called by
  whatever tells what a hub has: the keeper), each chosen, lit alone, placed
  (`cpu`, `cpu-cap`, one ring inside the other on the page) and turned by
  itself, with no word added to the line or the map. Nobody has seen which
  of the two rings is the outer one, where either begins or which way it
  runs; the tail says the last, and the owner's entries the rest.

**The cooler's white light is half way up its side.** Through a case's
glass a cooler's light shows down one side only, and its bottom cannot be
seen at all. So where the picture is read is a kind's own
(`kinds.Kind.mark`, degrees clockwise from the place's up toward its side):
180, the bottom, for a fan and for the cooler's cap; 90 for `titan`. The
cooler's lights shine through its side wall and run together into two
glows; nobody sees one light there. So for the cooler the white light and
its tail **meet** at the mark (`Kind.meet`): the tail ends half way up and
the white light is the first one past it, green above and white below, and
the page draws it as those two glows. The picture (`machine.split_colour`)
and the page's drawn sign both take it from there. The page has no button
to save: every click is written at once on the machine that is mapped, and
for a slave on the master's own copy of that map too, which is what the
page shows.

**How exact a map is.**

- A turn goes by whole lights. On the cooler one light is always exactly at
  the mark: by the rule that one is the last green, and the white is the
  next one down. Green and white therefore meet half a light (9 degrees,
  some 5 mm on the cooler) below half way up, not exactly at it. **The
  cooler's turn is good to half a light**, and its lights cannot be told
  apart through its wall anyway.
- A QX's twelve lights sit either side of straight down, none on it, so
  "the white light at the bottom" fits two turns one light apart. A fan is
  screwed on square, so a QX's true turn is 135, the turn of one screwed on
  upright, or a quarter, a half or three quarters more: a QX whose entry
  says 165 is probably one light off. A picture with a white light either
  side of the mark would settle it for every ring whose lights straddle it;
  no such picture is built.

**A slave's devices on the master's 3D page.** The drawn case of a slave
holds that PC's devices where its map puts them:

- The map it draws from is the master's own copy of that slave's map
  (`leading.Copy`, "The map over the line"), so it is there with no mapper
  open, with that PC off, and after the master's app starts anew. A slave
  is asked nothing.
- The viewer's stream has an event, `machines`: every placed device's
  pose, worked out by `fan_map.drawn_map` with `kinds` and `machine` (its
  middle, the place's up, the way its lit face looks, each ring's first
  light and way round), its size, and the owner's word on its air. It rides
  the stream Home Assistant already passes on. Sent again only when a map
  changes.
- `case-second-fans.js` stands a traced 120 mm QX, LX or RX there
  (`case-fans.js`, `createFan`), its blades the way the owner's word has
  the air go.
- **Lit as the slave lights them, and no colour crosses the line for it.**
  A slave lights itself from the beat's settings and the show time alone, so
  the master can tell what it shows at any moment: `leading.Slaves` keeps
  what a slave makes of the beat (the same small memory a slave keeps), the
  app names it on its frame stream (`beat`), and the viewer runs the slave's
  own code (`follow.py`, and through `rig.py` a theme's `Look`) for the
  moment of each frame it relays, cuts each hub's row into the drawn devices
  (`fan_map.lights_plan`) and sends the stream's `machine-lighting` event,
  which `case-second-fans.js` paints. It is made for any device a map names,
  not for fans: a cooler's two groups of lights and a graphics card's five
  lit parts are painted from the same frames (`case-second-lights.js`).
  Known limits: a slave that is on the line but could not draw its picture
  (the keeper's "the lights give way") still shows as lit here; a test
  picture other than "split" shows as dark; the page's copy starts a change
  of brightness up to a quarter of a second before the slave does.

**A fan's size is the owner's word.** The fan hub tells no size (a QX120 and
a QX140 are one kind with the same 34 lights). So a fan's size is said as
which way a fan blows is: two buttons on the mapper, 120 and 140, beside
Intake and Exhaust, for a placed fan. Unlike that word it stays on the
master. The viewer keeps it (`fan-sizes.json` in its state folder, by the
device's name) and answers the order (`size`) itself; nothing of it goes on
the line or to the slave, and the app refuses it as an order. The app reads
that file itself, read only: the deck's fan gauge works out a slave's fans'
speed from their sizes (`fan_speeds.Second`). A fan is a 120 until the
owner says otherwise. The `machines` event says each fan's size, and the 3D
view draws a QX or LX at 140 as the 140 mm ones are drawn (an RX at 140
stays a 120: no RX140 is drawn). Not changed by it: where `machine.lights`
puts a fan's lights (at a 120's radii, as `kinds.py` has them, for the
looks and the mapper's drawing alike), and a place's middle (a 120's; the
7000D's rear 140 sits on the same middle).

**A second ring only where the radiator is.** A second ring behind a place
is for a fan on the other side of a radiator, and it is drawn only where a
radiator is said to be. The page has "Radiator at" with a button for each
row of places (the 7000D's front, top, back and board side; a row of a case
the page has no words for, by its own name); a second ring is drawn at
every place of a chosen row, from the start, and nowhere else. The top
starts chosen: that is where most are. It is only which rings the page
offers and is kept nowhere; a fan's layer is in its entry. The map has no
word for where a machine's radiator is, nor for how deep it is: an inner
fan sits 52 mm further in on every machine (`kinds.STACK`: a TITAN's
radiator, 27 mm, and a 25 mm fan).

**What a click takes, seen from the top.** Seen from the top, a place's two
rings lie one on the other. A click takes what is drawn on top where it
lands. A placed device is drawn over every ring, so a click on one chooses
it. The inner ring is drawn smaller, inside the outer one, as the cap's is
inside the cooler's, and takes a click inside it; the outer one takes it
around. Where two stand one behind the other, only one name stands in the
middle, that of what a click there takes; seen along the place's way out
(the top's from the top) the other moves beside the place, and seen from
aside, where the two stand apart, each stays in its own middle. A fan under
the radiator as wide as its ring hides the free ring above it from the top:
that ring is clicked from a slanted view, such as the corner the page opens
on. `tests/test_machine_map.mjs` runs the page's own code headless and holds
that a click takes what is drawn on top.

### The map over the line

`python3 tools/map_trial.py` proves it on one PC with a made-up slave: the
real page, viewer, app, sealed line and slave's files, with no hub and no
real slave, in a real browser: a device chosen, placed, turned, turned over,
two stacked in one place, taken out.

The path a click takes, and each hop checks it again by one contract
(`orchestratorgb/link/map_order.py`), forwarding only what it rebuilt:

    the mapper's page   orchestratorgb/page/machine-map.html, .js   http://127.0.0.1:27602/map
      -> the viewer     POST /api/map                  fan_map.py
      -> the app        POST /v1/machines/order        api.py, leading.Slaves
      -> the line       test, entry, forget, air       beatlink.Caller.order, beat.py
      -> the slave      machine.Mapper                 beatlink.Listener(mapper=...)
      -> its two files  devices.json, devices-test.json (machine.py)

Nothing comes back. As an order goes out on the line, the app does it on
**the master's own copy of that slave's map** (`leading.Copy`), with the
very code the slave runs (`machine.Mapper`), and the page reads the copy
(`GET /v1/machines`, `GET /api/machines`). Same code, same order, same
start: the two say the same without the slave saying anything
(`tests/test_leading.py` holds that through a run of orders, one of them
refused). One order goes no further than the viewer: a fan's size, which it
keeps for drawing and the app reads for the deck's fans gauge (above, "A
fan's size is the owner's word").

**This PC's own map.** On a PC whose app drives its own hubs (the part
`hubs`, "For anyone's PC"), the same page maps that PC: it opens on "Map
this PC's lights", and where the PC is also a master a button changes to its
slave. An order for it has `"own"` where a slave's has its number
(`map_order.THIS_PC`), is checked at every hop by the same contract, and
ends at the app:

    the mapper's page   orchestratorgb/page/machine-map.html, .js   http://127.0.0.1:27602/map
      -> the viewer     POST /api/map                  fan_map.py
      -> the app        POST /v1/machines/order        api.py, ownshow.Shown.order
      -> this PC's map  machine.Mapper                 the keeper's own, as a typed command's
      -> its two files  devices.json, devices-test.json (machine.py)

It goes on no line: no caller is handed it and no message of the beat is
made of it (`tests/test_own_map.py`, with every socket set to raise). The
page reads the map back from the app (`GET /v1/own`, through the viewer's
`GET /api/machines`, which has `own` only on such a PC). Who may send an
order is who may send one for a slave, and on a PC without `hubs` an order
for `"own"` is refused by the viewer and the app, as any unknown machine is.
The rate is one for every order, a slave's or this PC's. On a PC that has
`hubs` and follows a master, a click changes its own map and its master's
copy is not told, as with a typed command: nothing a slave sends is added
for it. Proven on made-up hubs (`python3 tools/map_trial.py --own alone`,
`--own master`, and real clicks in a headless browser from an empty map to
every device placed). On a real hub one fan has been lit by a test picture
and was where its owner said it was; the page has not been gone through
there by a person, start to end.

- **What a master can make a slave do by it, and nothing else**: show one
  of the map's own test pictures (`all`, `one`, `split`) on all devices or
  one, for 1 to 60 minutes, or end it; write where one device sits (a place
  by its name, facing out or in, a turn of 0 to 359, outer or inner); take
  one entry away; write of a device that has a place which way it blows
  (`intake`, `exhaust`, or nothing). A test is a picture's name, never a
  colour or a frame.
  Every string in these messages is matched whole against a short pattern
  of small letters, digits and dashes: none can be a file's name, a
  command or an address. The slave checks each again as if it had been
  typed there (`start_test`, `put`): a place its case does not have changes
  nothing. A device put where another sits takes its place, and the other
  then sits nowhere, in one write.
- **What a slave can make the master believe: nothing.** The map the page
  shows and the 3D view draws is the master's own copy: its kind of case,
  the test that stands, and up to 64 devices, each one string of a fixed
  shape (`AB12-3 lx 18 front-2 out 90 outer`), read by the map's own strict
  rules whenever it is taken from its file (`beat.told`). The master draws
  from it only what it knows itself: a place that is not one of that case's
  here is shown as "not placed". On the page it is only ever text.
- **Only the master's own browser may order.** `POST /api/map` takes a
  request only from this machine (a loopback address), by a local name, and
  carrying this viewer's own origin, which a browser sends with every POST.
  Another site's page carries its own origin; Home Assistant's server, which
  may press the drawn deck, sends none; both are refused. So the mapper
  works at the master itself (`http://127.0.0.1:27602/map`) and not from
  another device, such as a tablet that shows the 3D page. Letting Home
  Assistant map is not built, and is the owner's to ask for.
- **A slave is a number here, never an address.** The app numbers its
  paired slaves "1" to "8" in the order of their addresses; no order,
  answer or page holds an address or a key. The PC the page runs on is the
  one word "own".
- **Old and new together.** A slave on code old enough to answer (it echoes
  each beat and answers an order with its map) keeps the beat with a master
  on this code: the master throws both away unread (its log says once that
  the slave "still sends on the line", and once more when it has stopped).
  The other way round holds no line (a master on such old code hangs up on
  a slave that says nothing), so the master is the one that is updated
  first. A slave handed no mapper ends the line over an order (its line
  comes back by itself in a second).
- **Where a light is drawn** on the page is worked out by the viewer with
  `machine.lights`, the code a look is drawn from, from the slave's own
  entries; the colours are `machine.split_colour`, what the slave sends. The
  page decides neither, and it draws a change only when the app has done the
  order on the master's copy, which is as the order goes out.
- At most ten orders a second after a burst of ten, eight waiting on a
  line; an order is for the line it was given on and never for a later one.

**Who holds the map**: the slave. What it has is found on the slave, the
owner says where each thing sits from the master's page, and the slave keeps
the result in its own file. The master is where the mapping is done from and
owns no map of a slave's. (Its
own lights are another matter: the twelve fans of the kept themes are laid
out in the code, and a master whose app drives its own hubs has a map of its
own, made on the same page: "This PC's own map", above.) A slave draws its
own lights, so it needs its map whether or not a master is there; the map
outlives a master that is reinstalled or swapped; and one page maps any
number of slaves.

**The master's own copy** is in the master's state folder beside that
slave's key (one file a slave, never in git). The master remembers each
slave's map in it. Since a slave tells nothing, it is the one map of that
slave the master has, and the one the mapper's page works on. What holds
for it:

- the slave's own files stay the truth for the slave's own lights, and
  nothing is ever sent to a slave from the copy but the page's orders;
- an order is done on the copy when it has gone out on the line, never
  before and never without a line, and the copy is written down when the
  map changed (a test picture is not kept);
- it stands through a restart, through that PC being off, through a new
  pairing with the same PC, and when the pairing goes: it is the master's
  only copy, and what it is for is drawing;
- **a device a slave gains, loses or moves to another channel is not seen
  from the master.** That reaches the copy by git, from whoever works on
  that PC: it is between the owner and their agent there, and the master
  pulls no devices. Nothing is built for taking it in yet; until it is, the
  copy is changed by the page's orders alone;
- an order that was waiting when its line ended never went, and the app's
  log says so ("say it again on the mapper's page"). One the line took and
  that PC then lost its power under is not known to be lost: the page and
  that PC can then differ by that one order until it is said again.

Not built: taking a slave's changed devices in from git; saying which kind
of case a slave has from the mapper (today `python -m orchestratorgb.map.machine case
7000d` on the slave); more than the first slave on the page; mapping from
Home Assistant. Not known: the RX's and the TITAN's ring order; the split
picture on the real ones will show each.

## The flow for a new setup

The themes are made after every slave and all of their devices are set up.
That order matters:

1. Install on every machine.
2. Pick the master.
3. Find the devices.
4. Map every light.
5. Agents write the themes, for the whole setup: every device, and who leads.
6. Timing check: every machine flashes on the same beat and the gap is
   measured.

A device that comes later gets its own part in each theme; it shows the
plain default until then.

What a designer is handed before they begin (AGENTS.md, "The lights and the
engine", its first rule): the map itself, asked fresh from the code, and the
3D copy as a canvas, on which it lights what it likes on the drawn machines
and is given pictures back (`tools/twin.py`, `map` and `look`; AGENTS.md has
what it does and does not do). Not an x-ray of the 3D view or a page of
words: either is a copy of the map and goes stale.

## For agents: one place for one thing

A theme's own files are in one folder, `orchestratorgb/themes/<theme>/`: for firefly
its new look (`themes/firefly/look.py`), its kept scene (`themes/firefly/kept.py`),
its deck key and screen saver key, its number pad keys and the deck screen's
background, its cooler screen's table and pictures, and its screen saver scene.
What the themes share is beside them, and some of each theme is still a part of
a shared file: their fans in `anims.py` (all three kept themes), their colours in
`looks.py`, the keyboard in `kb_looks.py`, the board's fades
(`orchestratorgb/devices/board.py`), the deck's gauges, its Time Warp and Tornado
Mode colours and the screen saver key's drawing (in `orchestratorgb/devices/deck/`),
the copy in the 3D view; [PARTS.md](PARTS.md), "Themes and looks", names them. The
main folders of code each have a short note on what is in them and which page to
read, and [README.md](README.md) here lists every page, so an agent reads what its
job needs and no more.

## Not known yet

- How close two machines' lights are to each other. Their clocks are within
  a fraction of a millisecond (measured between two PCs on one wired
  network, while a slave still echoed each beat), and each PC can write
  down how
  long after the show time a frame was drawn for its hub had acknowledged
  it: the app keeps that of its own frames (`hub_latency_ms`, from a frame
  worked out to its last packet acknowledged), and
  `tools/windows/beat_test.py` lights a PC's hubs from the show time, a
  flash at each whole second, and writes it down for every frame. Nothing
  in a PC sees the moment a hub's lights change after it has the frame, so
  what each hub adds between a frame leaving the program and the lights
  changing is not measured across two machines.

## For anyone's PC

The rule the project is built to: the app reads what it knows for sure, and
the person guides it on what it does not. The capability and the
instructions are the app; the config is the thing that is one PC's own.
What is one PC's own belongs in its config and not in the code, and every
part's drawing ships: it shows where the part is there.

So the project is three things, and each has one home:

- **The capability**, in git and the same on every PC: the engine, the
  themes, how each part is spoken to, each part's drawing. None of it names
  one PC. Everything built ships, and a part shows up, with its drawing, on
  a PC that has it.
- **The instructions**, in git, written for the agent a person points at the
  repository: what to read off the PC, what to ask the person in the chat,
  how that PC's config is written, how it is all taken off again, and what
  an agent never does (the PIN, a key, the rules of the line between
  machines, above). A person tells their agent to fetch the project from
  git, and the pages there tell the agent what to ask the person in that
  same chat and how the project is set up on their computer.
- **The config**, a folder on each PC and never in git: which parts that PC
  has, where each sits, its map, its keys, its hours. The folder is the one
  a PC's role, map and settings are in. The part of it a person or
  their agent writes by hand is `config.json` there (`orchestratorgb/pc/config.py`;
  `python3 -m orchestratorgb.pc.config` says what it holds,
  `python3 -m orchestratorgb.pc.config check` whether it is right). Every part of it is
  checked before it is used, a wrong part is said in words and has its usual
  value. It has five parts. `night`: when the case strip and the RAM
  dim, and the running app sees a change within a second. `launchers`: what
  the three keys of the deck's second row open, read when the app starts;
  a PC that names none has three empty keys, and since a program is named
  there, they are taken only from a file and a folder nobody else on that PC
  may write. `ram`: a person's word that the PC's two lit memory sticks are
  a kind the app speaks to (the kind, the board's name, the two places on
  the memory bus), read when the app starts and taken only from such a file
  too; a PC that does not say it has no memory bus opened and nothing
  written to one (`orchestratorgb/devices/ram.py`). `parts`: which parts of the project's
  shelf this PC has, by name (`orchestratorgb/devices/parts.py`), read when the app starts:
  it starts a worker, opens a device and lists a light only for those, and a
  PC that names none starts, serves its API, lights nothing and opens
  nothing. `python3 -m orchestratorgb.pc.found` prints the line for what can be seen on
  a PC without touching a device. `drawn`: the things this PC's 3D page
  draws that the app lights nothing of (the board itself, the unlit memory,
  each graphics card by its slot, the processor, the power supply, the
  monitor, the palm rest, the antenna), by name from a shelf of drawings
  (`orchestratorgb/page/drawings.py`); `found` prints that line too, for what can be
  known for sure.

What is read and what is asked: the app reads what it can know for sure (a
USB device by its ids, a fan's or a cooler's kind from its hub, the graphics
cards by their ids) and the person says the rest (which case it is, where
each light is, which way a fan blows). Nothing in between is guessed.

The instructions also say how a part nobody has added yet is added (how a
device's messages are learned, how a model is traced from its maker's
pictures: [ADDING.md](ADDING.md)), so that a person's own agent can add
theirs. Until someone has, that part is not drawn and not lit, and the rest
of the PC works without it.

**What is in the code, and what is a PC's own:**

- The app finds a hub itself, by its USB ids (`orchestratorgb/devices/linkhub.py`): no
  hub's serial is in the code. Every light the project knows is on a shelf
  of parts (`orchestratorgb/devices/parts.py`), and which of them a PC has is its config's
  `parts`. The night's hours and the deck's three launcher keys are the
  config's `night` and `launchers`.
- **`orchestratorgb/map/linkmap.py` stays in the code**: twelve fans by channel, the
  stage the three kept themes are written for (fan numbers are written into
  `anims.py` in dozens of places, and those looks do not change). So it is
  capability, switched on by the part `twelve-fans`, which
  `python3 -m orchestratorgb.pc.found` finds only where the app's own record of the hub
  it last took (`found.json` in the PC's folder) lists those twelve fans
  channel by channel and kind by kind. Another PC's fans are lit the mapped
  way, from its own map. The themes without fan numbers in them are the
  themes' new looks (`themes/<theme>/look.py`).
- `orchestratorgb/page/case-view.js` builds what the viewer says stands on this PC,
  `desk` in the viewer's topology: a part's drawing where the PC has the
  part, another drawing where the config's `drawn` names it, the tabs that
  have something to show, and a line of plain words where nothing stands.
- Still one PC's, written in: the names in `orchestratorgb/map/lighting_layout.py` (the
  strip's, the board's, the sticks'), the power supply's name in
  `orchestratorgb/engine/telemetry.py`, and the fan layout editor and its routes in
  `orchestratorgb/page/fan_map.py`, which are always the twelve fans of `linkmap.py`.
  The viewer's `GET /api/topology` lists those twelve fans under `fans` on
  every PC (the layout editor reads it); a page reads `desk`.
- **The way written for a mapped machine** (`orchestratorgb/engine/keeper.py`,
  `orchestratorgb/devices/linkhub.py`, `orchestratorgb/map/machine.py`, a theme's `Look`) is the one
  another person's PC runs:
  - `linkhub.py` reaches a hub on Windows, and on Linux through the hub's
    own node (`linkhub.LinuxDoor`). The Linux door refuses, before it opens
    anything, a hub another program holds or will hold: on a PC where a hub
    service runs or is set to start, the hub is that program's.
    [windows/hub.md](windows/hub.md), "The Linux way to a hub", has what a
    first real try must see, step by step. On Linux the keeper is handed the
    hubs alone (`keeper.ways`): the ways to a graphics card's lights and
    fans, a board's own light and a cooler's screen are written for Windows
    only.
  - A PC on its own plays the themes on its hubs. A theme reaches a mapped
    machine on a master's beat, and where a PC follows no master, a keeper
    that is handed its PC's own settings plays those on its hubs
    (`orchestratorgb/engine/ownshow.py`); the app starts that keeper beside its engine on a
    PC whose config names the part `hubs` (`orchestratorgb/devices/parts.py`).
  - The fans on such hubs: by the coolant where a hub has a liquid cooler;
    where none has, which is most people's PC, at that PC's own fan number
    (the settings' `fan_percent`, 50 on a fresh PC, never under 20); and
    held at 70 % where a hub has something of a kind the hub file has never
    heard of, since that may be a cooler.
  - `kinds.CASES` has two kinds of case: the 7000D, and `plain`, for a case
    nobody has drawn: a box with places for a fan on every side, each on the
    right side and in the right order and not at that case's real
    millimetres. `python3 -m orchestratorgb.map.machine cases` says what each kind is,
    and `orchestratorgb/page/case-plain.js` is the box's model: a mapped PC in that case,
    or in a case no page has a drawing of, stands in the plain box on the
    mapper's page and on the 3D page.
- **The RAM's lock.** `orchestratorgb/devices/ram.py` opens no bus unless the PC's config
  says its sticks are the kind it speaks to, the config's `ram` part above,
  and what the kernel says of the board and the bus can only take that
  permission away; `python3 -m orchestratorgb.devices.ram` says what a PC and its config say
  and opens no bus. (It does not find a bus by the board's name and write
  to fixed addresses on it without that word: what sits on another PC's bus
  at those addresses may be anything.) Not asked: the thing that answers at
  an address, for its own name; the reader for it is built, has run on a
  made-up bus alone, and nothing calls it.
- **The install.** `deploy/install.sh` is for a PC that already has Python
  and its permissions. [SETUP.md](../SETUP.md) is the path for a fresh Linux
  PC, by hand and by the person's agent: the app drives the hubs itself. A
  Linux PC with a hub and no hub service needs one rule put in place by root
  before its user may open the hub (`deploy/70-rgb-hub.rules`, whose own
  notes say how and how it is taken off again; nothing installs it, and
  nobody has tried it on a PC).
- **The docs.** Another person's agent has a short page of its own to start
  from: [SETUP.md](../SETUP.md), from what the PC needs to taking it all off
  again, with what an agent never does there; and [ADDING.md](ADDING.md) for
  a part nobody has added. CLAUDE.md, AGENTS.md and the README send a
  setting-up agent there first.

**What holds for all of it:**

- A part switches on only where it is found. What can do harm (the RAM's
  writes, a pump's speed, anything near keystrokes, the line between
  machines) stays code with its checks: the instructions say which command
  to run, never how to work one out.
- The instructions say what only the person does: the administrator's
  password, the PIN, looking at the lights. A config an agent wrote is
  checked by the code before it is used.
- The looks of a PC do not change when something of it moves out of the
  code and into its config: old against new they stay the same byte for
  byte (`python3 tools/verify/regress.py`), and its page the same pixels.
- **Tried cold.** `tools/walk/` is a made-up Linux PC to walk SETUP.md on: a
  prefix puts every command on a PC that does not exist (a made-up iCUE LINK
  hub with four fans and no cooler, no hub service), so that an agent that
  knows only the repository sets it up from SETUP.md alone while someone
  plays the person from what the made-up hub was really sent. It proves the
  page's words and their order, and it has been walked to the page's end.
  **Not done yet: a real PC the page has never seen**, with a real hub and a
  real eye on the lights. One real hub has been driven by the app ("One
  app", below), and nobody has started the app on Windows.

**Known and left** (each small, and said here so that nobody finds them
twice):

- The mapper's page says "at the bottom" and "on the glass side" in its top
  line for every row, which holds for the front and the back only (the line
  under the chosen device says it right); on a QX it does not say which of
  the two lights beside the bottom is the right one; and the first time
  Intake or Exhaust is said for a fan, the facing is set from that word
  even where the tail's button was pressed before. SETUP.md, step 10, tells
  a person's agent all three.
- On a PC with a deck and a liquid cooler on its own hub, the deck's fan
  dial and Tornado Mode reach no fan: the coolant decides.
- A slave on its own hubs has its fans at 70 % for a tenth of a second when
  its hubs are taken again.
- The checks: `e2e.py` has no feature that sends an order for this PC's own
  map (held by `tests/test_own_map.py` and `tools/map_trial.py --own`);
  `page.py shoot` calls the page of a PC's own hubs not right while its app
  is down, and its lit floor misjudges a sparse PC's Desk tab at phone
  size.

## One app

The app drives a fans' hub, a mouse and a mousepad itself, by code of its
own in Python. No hub service is part of the project, and nothing in the
project speaks to one. The app's own hub file reaches a hub on Windows and
on Linux: a part named `hubs` has the app take a PC's hubs by itself, and
the part `twelve-fans` has the engine's kept themes reach the hub the same
way.

**The app never fights another program for a device.** Where a hub service
(OpenLinkHub) runs on a PC or is set to start, it leaves the hub, the mouse
and the mousepad alone and says why (`linkhub.LinuxDoor.held`), because a
person's PC may have that program installed: it takes nothing of the hub, no
fan is lit, and its log, `keeper.log` and each fan's `reason` say why. The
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
  power supply behind a hub is asked only where the PC has `twelve-fans`.
- Time Warp is set on the hub by the keeper, behind the frame that asked
  it.
- What `/v1/state` says of the hub under `observed` (its `serial`) and
  `/v1/psu`'s `hub_serial` give the hub by its serial's two ends, and
  a fan's `hardware_id` in `/v1/devices` its id's two ends: nothing in the
  project reads them for more than a name.
- What the app plays on `hubs` is the looks made for a map (`rig.py`), not
  the kept themes. Those are the engine's, on the stage of
  `orchestratorgb/map/linkmap.py`, and reach the hub where the PC has `twelve-fans`. A
  PC has one of the two parts and never both.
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
  hub; `deploy/70-rgb-hub.rules`; a hub with a liquid cooler through the
  Linux door; the mapper's page by a person, start to end.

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
  before `mouse` goes into `parts` (SETUP.md, step 2), and a person's own
  agent may set DPI handling up later from [HARDWARE.md](HARDWARE.md), "The
  mouse, lit by the app itself", which also has the three reports and what
  a first real try must see.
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
into the app ahead of time; nobody has added a device by that page's steps
yet. A device behind a wireless receiver has a row with no USB ids, as the
memory has: `/sys` shows the receiver alone.

**The look that asks no program anything.** `python3 -m orchestratorgb.pc.found` finds
`twelve-fans` and `power-supply` from the app's own record of what the hub
holds: `found.json` in the PC's folder, which the keeper writes each time it
takes the hubs. With no iCUE LINK hub plugged in, neither is found. With one
plugged in and a record that lists exactly one hub (the graphics card's own
row in that file is no hub) whose list is `linkmap.py`'s twelve fans,
channel by channel and kind by kind, with nothing else on it but a power
supply: `twelve-fans` is found, as the app wrote it down when it last took
the hub, with the record's time; `power-supply` where that list has one; and
the line for `hubs` says to leave `hubs` out, since a PC has one of the two
and never both. With no record, or one that cannot be read, neither is
found, and the line says that what is on a hub is written down when the app
first takes it, which `hubs`, the person's word, brings about. A record that
differs: not found, with the first differences in words. No line carries a
serial, and the look opens nothing and writes nothing. For a mouse or a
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
  is in the tracked files.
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
