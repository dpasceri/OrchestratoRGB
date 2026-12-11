# Windows: ours, measured and set beside iCUE

**What "ours" is here.** Our own file for the hubs (`orchestratorgb/devices/linkhub.py`)
driving the hubs through `tools/windows/hub_drive.py`: a moving test
picture (a wheel of colours going round each hub's lights), the speeds and
temperatures asked once a second as iCUE asks them, the pump at 70 percent
and the fans at fixed percents. So this measures the part that talks to the
hubs; drawing a theme comes on top.

## The frame test: the real themes on both hubs

This tests whether our own engine gets the hubs' pace: the app's own
themes, drawn frame by frame, feeding both hubs at once.

**What runs.** `tools/windows/frame_test.py`. For each of ember, beads and
firefly it makes the scene as the engine does (`anims.SCENES[name]()`,
`engine.Frame()`), draws it with `scene.render(frame, t, dt)` and the time
that really passed, and packs it as the engine does at full brightness
(`engine.pack_colors`). Each frame goes to both hubs through the hub file.
The next frame is drawn as soon as either hub has taken the one before, so
a hub always finds one waiting; the newest wins and none is queued. Then
the test picture goes the same way. Five minutes each.

**It measures time, not the picture.** The themes draw for twelve fans, 328
lights; each frame's 328 lights are laid onto the hubs' lights in order and
round again, so what the fans show is scrambled, as expected.

What it showed on one PC's two hubs:

- **The engine draws in time.** A frame of a real theme took half a
  millisecond to draw; a hub wants one every 8. A theme got each hub as
  many frames a second as the plain test picture did, to within one. So
  the drawing is not what sets the pace: the hubs are.
- **Each hub has its own pace.** A hub with four fans and the cooler took
  about 125 frames a second and one with eleven fans about 116, the test
  picture held to the same; with the readings five seconds apart, 128 and
  118. Why the second is the slower one is not known; that it carries more
  devices is a guess.
- **A new frame is drawn each time either hub takes one**, and two hubs do
  not take in step, so nearly half the frames reach only one hub. A slave
  that draws once for both hubs would draw about half as many.

### The once-a-second wait, before and after

A reading of the speeds and the temperatures is eight questions to a hub.
Asked in a row, no frame goes out meanwhile, and the lights wait about 50
ms once a second. So the hub file (`orchestratorgb/devices/linkhub.py`, `Hub.reading()`)
puts one question behind each frame, never two (held by tests on the
made-up hubs); `frame_test.py --at-once` reads the old way, to compare. On
one PC's two hubs:

- **The 50 ms wait is gone.** A hub's lights waited at the most 25 to 35
  ms.
- **The waits over 20 ms did not go away: one long one became two shorter
  ones.** Twice a second a wait is about 15 to 25 ms, where a usual one is
  8.
- **Why not better: the hub.** Six of the eight questions take a hub 3 ms,
  and those cost the lights about a millisecond each. The two reads take it
  14 to 18 ms when asked behind a frame, and it sends no frame meanwhile
  ([hub.md](hub.md), "What a question costs the lights").
- **The frames a second are the same**, to within half a frame. The
  questions take the hub as long spread out as in a row.
- Sending the next frame right behind a read without waiting for the
  answer (18 ms for the two together against 20 to 24) was tried on one hub
  and left out ([hub.md](hub.md) says why).

### How the frame test was run

```
.venv\Scripts\python.exe tools\windows\frame_test.py --out <a file outside the repository>
powershell -ExecutionPolicy Bypass -File tools\windows\program-load.ps1 -Seconds 1228 -Match python -Line frame_test -Out <a file outside the repository>
```

- **The counts** are the test's own: a frame is acknowledged when the hub
  answered every packet of it without an error. The waits are the time from
  one acknowledged frame to the next on the same hub.
- **Processor and memory** are the Python that runs the test, read once a
  second and cut by the times the themes began.
- **The keeper** is stopped for it, and the test does the keeper's work
  meanwhile: the pump at 70 percent, set first; the fans from the coolant on
  the keeper's curves.
- The test's own code is held by `tests/test_frame_test.py`, against the two
  made-up hubs.
- A frame that is on its way to a hub when a theme's time runs out is
  waited for before the tool counts.

### What the frame test does not say

- **How the themes look**: the picture is scrambled.
- **What a clock-paced slave gets.** The test draws when a hub takes; the
  tool can draw by the clock (`--rate`).
- **How far apart the two hubs' frames are.** Nothing listens. (The beat
  test, further down, has a number for a flash's first light on two hubs:
  3 ms apart as usual.)
- **One hub with sixteen devices.** A guess of about 90 frames a second
  ([limits.md](limits.md)); not measured.

## The beat across the wire: a listener by itself

A slave's listener can be run by itself, to hear the master's beat and
count it. It sends nothing to a hub:

```
.venv\Scripts\python.exe -u -m orchestratorgb.link.beatlink listen --key %LOCALAPPDATA%\rgb-hardware\beat.key --bind <this PC's wired address> --leader <the master's address> --seconds 420
```

The key is the one the pairing made: the program reads it, the agent
running it does not. The listener says a line once a second, and at its
end, for example:

```
heard in all: 1232 beats, 0 missed by their numbers, the longest wait between two 0.251 s; 0 out of order or twice; 2 lines taken; the show time found moved 0 times
the last settings: theme beads (chosen at show time 27451590.000), brightness 0.8, Time Warp off (colour 0,0,0, blades standing still), version 1.0.0
callers refused: none; lines ended: the leader hung up (2)
```

What the numbers count and do not, read in `orchestratorgb/link/beatlink.py`:

- The master sends a beat every 0.250 s.
- "Missed" and "the longest wait" are counted inside a line and begin anew
  with each line. So a pause between two calls is not in the longest wait:
  it is not a beat that came late.
- "Refused" counts the callers turned away: from another address, without
  the key, or while a line was live. The firewall lets in the master's
  address alone, so a caller from elsewhere does not get as far as the
  listener to be counted.
- The settings are taken and counted, and handed on to nothing: no light
  follows the beat in `listen`. A master's trial sends made-up ones
  (`beatlink.made_up`: ember, beads and firefly in turn, at 80 percent,
  Time Warp off).

Its first line holds the two addresses, so what the listener says is kept
outside the repository.

## The lights from the show time, and how late they are

This lights a slave's hubs from the show time the two PCs share, and
writes down for every frame how late the hub took it.

**The tool**, `tools/windows/beat_test.py`, built from the frame test's
parts:

- It starts the beat's listener with what the pairing kept and waits for
  the first beat, thirty seconds at most. **Until a beat has come no hub is
  touched and the keeper is left running.**
- Then every light shows one colour, the keeper's, in full at each whole
  second of the show time and fading evenly to dark over half a second. No
  theme, no map: the same show time gives the same look on any PC.
- **How late a frame is:** the show time it was drawn for, taken from the
  show time as the hub acknowledged its last packet. Both are kept for every
  frame.
- **Each hub draws its own frames:** a hub's thread reads the show time,
  makes the frame and sends it. So no frame waits for a hub, and the
  lateness is what a hub takes to be given a frame. A theme drawn once for
  both hubs would add the wait for the slower one; that is not measured
  here.
- The keeper's work goes on as in the frame test: the pump at 70 percent
  first, the fans from the coolant, one question of a reading behind each
  frame. For the time to be taken before that question, the hub file has
  `Hub.light()`: a frame with nothing behind it.

Held by `tests/test_beat_test.py`, on the made-up hubs with a made-up clock
for the show time. Anything new on a real hub is tried on one hub alone first.

```
.venv\Scripts\python.exe -u tools\windows\beat_test.py --seconds 300 --out <a file outside the repository> --frames <another>
.venv\Scripts\python.exe -u tools\windows\beat_test.py --seconds 300 --speeds-every 5 --out <...> --frames <...>
```

What it showed on one PC's two hubs, over two runs of five minutes:

- **A frame's light is 7 to 8 ms behind the show time it was drawn for, and
  never more than 20**: of 144,000 frames one was later than 20 ms.
- **A flash's first light is no later than any other frame.** What it adds
  is the wait for the next frame after the whole second: it is drawn 4 ms
  after it as usual and 21 at the most, so the hub has it 11 to 12 ms after
  the whole second as usual and 27 at the most.
- **The two hubs against each other**, worked out from the frames files
  (the tool does not print it): a flash's first light 3 ms apart either way
  as usual, under 7 ms in 90 flashes of 100, and 17 ms at the most.

**The speeds every fifth second, or every second? Every fifth.** It takes
about a fifth to a quarter of the waits over 20 ms, gives one frame a second
more on each hub, and costs the fans nothing: they are set from the
coolant, which is read every second.

What it does not say:

- **When the light itself changes.** The time is taken when the hub has
  acknowledged a frame; what a hub does between that and its lights is not
  seen from a PC.
- **How the two PCs' flashes fall against each other.** For that the master
  has to write down the same of the same flashes; the frames files have
  every frame to set beside it.
- **A theme.** One colour is drawn in no time; a theme takes about half a
  millisecond a frame (the frame test), and drawn once for both hubs it
  would wait for one of them.

The pairing's two files hold the key and the master's address, not the
slave's own address. The tool takes that as `role.be_slave` does, from
`pair.wired_networks()`, or from `--bind`.

## The keeper follows the master

The program that holds a PC's hubs, the keeper, also listens for the
master's beat, and from the first beat on it shows what the master plays:
`orchestratorgb/link/follow.py`'s plain picture of the master's theme, drawn from the
show time, each hub its own row of lights. How the keeper does it, what it
does when there is no beat, and how it was proven on the made-up hubs
first, is in [keeper.md](keeper.md), "Following the master".

- **A change reaches the lights with the next beat**, a quarter of a second
  at the most; the keeper's own line of it in its log can come up to a
  fifth of a second after that.
- **With no beat a slave goes on by its own clock with the last settings**
  ([MULTI_MACHINE.md](../MULTI_MACHINE.md)), both hubs lit at their full
  pace.
- **When the master's app starts anew, its show time can stand somewhere
  else.** The keeper's clock takes the new one in one jump, as
  `beat.PlayerClock` is written to ("the show time found moved"), and the
  one frame under way at that instant is counted as that late in the
  minute's line, on both hubs alike: that is the show time and not the
  hubs. What an eye could see of it is the picture moving on by that much
  at once, on both hubs together.
- **A hub was once seen to answer a read of the speeds with seven of its
  channels left out**, the other four there (once, on one PC; not
  understood). The fans are not set from the speeds, and nothing went loud.
  The keeper's minute line counts such readings.
- **Time Warp is a switch in each fan, not something the colours do**
  ([HARDWARE.md](../HARDWARE.md): "the fan's own controller flashes its LEDs
  in step with its blades"): per fan a mode, a speed and single or double
  blades, written to the hub's file `0x37` and applied
  ([TIMEWARP.md](../TIMEWARP.md)); the bytes are in `orchestratorgb/devices/linkhub.py`,
  `set_warp`. The light of a fan in Time Warp must not change at all, and
  such a fan looks about a fifth as bright.

## Time Warp on a slave's hubs

Time Warp is a switch in each fan; the hub file has the switch
(`linkhub.Hub.set_warp`) and the keeper sets it.

**What a hub takes** ([hub.md](hub.md), "Time Warp: what the hubs take and
what they answer", has every answer):

| A fan of the kind | Can the hub put it into Time Warp |
| --- | --- |
| QX | **yes** |
| LX | **yes** |
| RX | **no.** The hub refuses it (the apply answers status 7) |
| the cooler | never asked, and never will be: it is the pump |

An RX shows the master's still colour with the others and goes on looking
as fans do.

**What the keeper does with it** ([keeper.md](keeper.md)):

- The beat says Time Warp on: each hub's QX and LX go into it, with the
  blades' way the beat carries (standing still, or turning either way,
  slow, medium or fast, as the master's left dial has it). But only once
  the master's still colour is on the lights, and that colour is then sent
  byte for byte the same: the light of a fan in Time Warp must not change
  at all ([TIMEWARP.md](../TIMEWARP.md)).
- The beat says off: the fans come out first, and only then does the
  theme's light move again.
- They also come out whenever the keeper stops following, at every
  hand-back, at the program's end, and once at every take-over, in case a
  program that died left one in. At the take-over the log says nothing of
  it when the hub took it.
- A hub that will not take a setting is asked once and not once a frame,
  and the lights and the fans go on. Nothing of Time Warp can hand a hub
  back.
- **The fans' speeds are not held for it.** Corsair's own word, not tried
  by anyone, is that the look stops above about 2,000 rpm; what a frozen
  fan looks like faster than that is not known.
- **The beat lacks nothing for it.** On, the colour and the blades' way are
  all that is used. (Double blades are not in a beat.)

Held by tests on the made-up hubs, which answer Time Warp as the real ones
did: for the switch in the hub file, for the keeper, and for the try tool
(`tools/windows/warp_try.py`).

On real hubs the turning mode and its three speeds reach the fans and are
taken, every time. Only the counterclockwise side and standing still have
been told to a real hub; the clockwise side is the same packet with another
number, proven on the made-up hubs.

- **A still colour is taken faster.** While Time Warp is on and every frame
  is the same, a hub takes 161 to 162 frames a second and a frame is 6.0 ms
  late as usual, where a moving picture gets 127 and 119 and is 7 to 8 ms
  late (one PC's two hubs). It is not standing still alone that does it:
  the map's "all" picture also stands still, many colours and Time Warp
  off, and the hubs took it at 126 and 118. Whether it is Time Warp or the
  one colour on every light is not known.
- **A keeper stopped while Time Warp is on takes the fans out first**:
  "Time Warp off as it stops following: the hub took it", for each hub,
  before the hand-back. Started again, it puts them back in as soon as the
  beat says Time Warp is on.

## A frame 86 ms late

Once an hour a hub answers one packet 80 to 90 ms late (seen on one PC's
two hubs). Nobody hunts it further: it costs one frame a twelfth of a
second late on one hub, once an hour; no beat, no reading and no fan speed
is lost with it, and the frame after is on time. [keeper.md](keeper.md),
"The frame that is late once an hour", has how to see it in the keeper's
log.

**How to read the keeper's line of a late frame.** For every frame a hub
has more than 50 ms late it says how late the frame was by the show time,
how long the hub took over it by the PC's stopwatch, and so how far the
show time moved meanwhile; whether Time Warp was on, and how long since it
last changed; and how long each of the frame's packets took to be
answered. When the first two numbers agree, a hub or the PC was slow; when
they do not, the show time moved and no light was late. Both ways are
proven on a made-up hub (a hub slow by 78 ms; the show time moved by 78
ms).

What it is, as far as it is known:

- **One hub is slow, and the show time does not move.** The 79 ms more are
  in the frame's first packet: the hub's answer to it comes 82 ms after it
  was sent, where both packets together take 7 to 8 ms as a rule, and the
  second packet is answered in 3 ms. The other hub's thread goes on.
- **It is not the keeper's doing, nor the two PCs' clock, Time Warp or the
  theme**: it comes with a still colour and with a moving one.

### What it counts from, and what could be read of it

**It counts whole hours from when the PC was switched on, not from the
clock**, to the second. A restart of Windows does not move it, and that
fits: a restart leaves the power on. The count is not the BIOS's own (the
BIOS starts anew at a restart, and the second stays), nor anything that
stays alive on the standby power while the PC is off (a night's rest sets
it anew). What keeps such a count gets its power when the PC comes on and
keeps it through a restart of Windows: a hub, or a thing plugged into a
hub. Which of them is not known.

- **The hub is slow over whatever it is asked at that moment**, a frame's
  packet or a reading's question, by 80 to 90 ms; it is not about the
  lights. It came with no keeper running at all, under the project's own
  `hub_drive.py`.
- It came at most marks on the hub that also has the cooler, its pump, its
  screen cap and the power supply, and once, with Time Warp on, on a hub of
  fans alone, for six tenths of a second. Why Time Warp should move it from
  one hub to the other is not known.
- With nothing sending to the hubs it cannot be seen: a late answer needs a
  question. Whether it comes under iCUE could not be told: iCUE's own
  traffic has waits of up to 148 ms all through.
- **To find a PC's second**: Windows' System record has the time Windows
  took over from the BIOS (the hardware clock's, to the half second), and
  what the BIOS itself reports at each start of how long it had run
  (Kernel-Boot, entry 30, "ExitBootServicesExit"). The one less the other is
  when the PC came on, good to about a second.

## How it was measured: the same way

The same two tools as for iCUE, the same five minutes each, the same
numbers taken from them:

```
.venv\Scripts\python.exe tools\windows\hub_drive.py --seconds 335 --rate 100 --fans 34CD=20,AB12=53
powershell -ExecutionPolicy Bypass -File tools\windows\program-load.ps1 -Seconds 300 -Match python -Line hub_drive -Out <a file outside the repository>
.venv\Scripts\python.exe tools\windows\hub_listen.py --seconds 300 --out <a file outside the repository>
```

and the same with `--rate 21`. The load tool and the listener are started
25 seconds after the driver, once both hubs are taken and the fans have
settled.

- **Processor and memory** are the Python that runs `hub_drive.py`. (The
  readings show a second `python.exe` of 4 MB that uses no processor time:
  the virtual environment's starter. It is counted.) iCUE's are all of
  Corsair's programs together. Neither count sees work done inside a driver
  or inside Windows' own USB handling.
- The mean is given beside the middle because at 21 frames a second ours
  uses less processor time in most seconds than one reading can show.
- `-Line` holds for a program that starts while the load tool watches.
- **Colour updates, gaps and the two hubs against each other** are what the
  listener heard the hubs answer, counted as for iCUE. "Frames sent that the
  hub acknowledged" is our own program's count, which iCUE never gave.
- **Speeds and the coolant** are the middle of the tables each hub gave in
  the five minutes. The fans' percents are chosen to come near what iCUE
  ran at rest.
