# The iCUE LINK hubs, on Windows and on Linux

How an iCUE LINK hub is found, heard, written to and handed back by our own
file for the hubs, `orchestratorgb/devices/linkhub.py`, on Windows and on Linux. Each line on
this page says whether it was heard, seen, read, built or guessed.

"Heard" means: listened to in the hubs' replies to iCUE with
[tools/windows/hub_listen.py](../../tools/windows/hub_listen.py), which opens
a hub for reading only and sends nothing
([baseline.md](baseline.md), part 3).

What was heard and tried on Windows was done on two hubs, named here where a
number is one hub's: **hub A**, the power supply's own hub (an HX1200i), with
four QX fans and a TITAN 360 cooler with its screen cap, 180 lights; **hub
B**, a separate iCUE LINK System Hub with one QX, three RX and seven LX fans,
184 lights.

## What is known before a single byte is sent

### Finding and opening a hub on Windows

Seen working, with Python's `ctypes` and nothing installed:

- A hub is `1b1c:0c3f`. It shows Windows two HID interfaces, `MI_00`
  and `MI_01`. The replies come on `MI_00`. That is interface 0, "input0"
  on Linux ("The Linux way to a hub").
- `CM_Get_Device_Interface_ListW` (cfgmgr32) with the HID class's id gives
  every HID interface's path; a hub's has `vid_1b1c&pid_0c3f&mi_00` in it.
- The path does not hold the hub's serial. Two steps up Windows' device tree
  from the interface (`CM_Locate_DevNodeW`, `CM_Get_Parent` twice,
  `CM_Get_Device_IDW`) is the USB device, whose name ends in the serial.
  Nothing is asked of the hub for this.
- `CreateFileW` for reading only, shared for reading and writing, opens
  beside iCUE without complaint. So iCUE does not hold the hubs to itself.
- A reply is 512 bytes. Windows puts a report number in front, always 0
  here, so a read is 513 (`HidP_GetCaps`, `InputReportByteLength`).

Not tried: anything on `MI_01`.

### What a reply looks like

Heard. The same layout `orchestratorgb/devices/psu.py` reads:

| Byte | What |
| --- | --- |
| 0 | who answers: 0 the hub itself, 25 the power supply behind the hub |
| 1 | an error; 0 in all 10,227 replies heard |
| 2 | the command being answered |
| 3 | a status; 0 in all of them |
| 4 on | the answer |

The commands iCUE was heard getting answers to:

| Command | Heard as | How often |
| --- | --- | --- |
| `0x06` then `0x07` | the two packets of a write: a colour frame (guessed from what the code that drove the hub then called its answer, and from nothing else being written steadily) | 21 pairs a second, 47 ms apart |
| `0x0d`, `0x09`, `0x08`, `0x05`, in that order | open, how much there is to read, read, close: one table fetched | twice every 0.83 s on each hub, once for speeds and once for temperatures |
| the same four, from 25 | the power supply's volts (`0x23`) and amps (`0x24`) | twice every 0.83 s, on the power supply's hub only |
| `0x02` from 25 | a "get" | 1.2 a second, on the power supply's hub only |

- **iCUE paints both hubs together.** For a frame on one hub the nearest
  frame on the other was 0 ms away in the middle and within 1 ms for 19 in
  20 (the largest, 41 ms; hub A took 58 fewer frames in the 90 s).
- A sensor fetch does not stop the painting for long. The usual wait
  between two frames is 47 ms; a wait with a fetch inside it was 46 ms in
  the middle on hub A and 66 ms on hub B. The longest waits of all were 149
  ms (hub A) and 104 ms (hub B).
- After a write, an open or a close, the bytes from 4 on are left over from
  the last read. Only a read's answer means anything there. (`psu.py` says
  the same of byte 4.)
- **Command `0x09` asks how much there is to read.** Heard in whole replies
  (four seconds kept at all 512 bytes): its answer carries 81 before the
  speeds are read and 159 before the temperatures, which are those two
  tables' sizes (a type, a count, three bytes for each of 26 and of 52
  channels), and 16 before the power supply's volts. What iCUE sends to ask
  it was not heard.

### The tables

Heard, and laid out as `psu.py` has them: a type in bytes 4 and 5, a count in
byte 6, then three bytes a channel (a status, 0 when something answers
there, and a signed 16-bit number).

| Type | What | Places | Unit |
| --- | --- | --- | --- |
| `0x25` | speeds | 26 | rpm |
| `0x10` | temperatures | 52 | tenths of a degree C |
| `0x23`, `0x24` | the power supply's volts and amps, from 25 | not read here | `psu.py` has them |

## How a hub is written to, as the hub service does it

Read in the hub service's source: OpenLinkHub 0.9.0, revision `42ef9ca`,
file `src/devices/lsh/lsh.go`. Where it can be set against what was heard
above, it fits.

### A packet

513 bytes go out: Windows' report number, 0, then 512.

| Byte of the 512 | What |
| --- | --- |
| 0 | who it is for: 0 the hub, 25 the power supply |
| 1 | always 1 |
| 2 on | the command, then what belongs to it |

The reply's byte 0 and byte 2 give the same "who" and the command back,
which is what was heard.

### The commands

| Bytes | What it does |
| --- | --- |
| `01 03 00 02` | we drive the hub ("software mode"); the hub service then waits half a second |
| `01 03 00 01` | the hub drives itself again ("hardware mode"). This is the hand-back: the hub service sends it when it stops |
| `02 13` | the firmware: the reply's bytes 4 and 5, then a 16-bit number |
| `0d 01` and a place | open a place for reading or writing |
| `05 01 01` and a place | close it |
| `08 01` | read the open place: the reply has the type in bytes 4 and 5, as heard |
| `06 01`, then a 16-bit length (the data and 2), two zero bytes, a type, the data | write to the open place |
| `0d 00 22` | open the place for colours, once, and leave it open |
| `06 00`, then the same length, zeros and the type `12 00`, then colours | the first packet of a colour frame; it holds at most 508 bytes of this |
| `07 00`, then more | each further packet of the frame |

The places: `36` the list of what is plugged in (type `21 00`), `17` the
speeds (`25 00`), `21` the temperatures (`10 00`), `18` setting speeds
(`07 00`), `22` colours, `20` how many lights each channel has, and for the
power supply `28` volts and `29` amps.

A read in the hub service is close, open, read (a second time when the
answer is of the kind it expects), close. iCUE was heard doing open, `09`,
read, close. So `09` is something iCUE asks and the hub service does not; a
hub can be read without it.

### What is plugged in

The reply to place `36`: a count of channels in byte 6, then for each
channel from 1 up eight bytes, of which the third is the kind, the fourth
the model and the eighth the length of the id that follows. A length of 0
means nothing is there.

Some of the kinds, from the hub service's own table
(`database/external/lsh.json`):

| Kind, model | What | Lights |
| --- | --- | --- |
| 1 | iCUE LINK QX RGB fan | 34 |
| 2 | iCUE LINK LX RGB fan | 18 |
| 15 | iCUE LINK RX RGB fan | 8 |
| 17, model 2 or 5 | iCUE LINK TITAN 360: the cooler, pump and lights one device on one channel | 20, and 24 more with the screen cap on it |
| 11, model 1 | HX1200i power supply | none |

Channels 13 and up are the hub's second port (`PortId` in the source).

A row of devices moved to the hub's other port, or plugged in by its other
end, may be given other channels: how the hub numbers a row after such a move
has not been tried. A machine's map names a device by its hub and its
channel (`orchestratorgb/map/machine.py`: `AB12-3`), so the themes would then light the
wrong fans. A row put back into the same port by the same end asks nothing
of the hub, and nothing takes an entry out of the map by itself
(`machine.forget` and the mapper's page are the only ways), so the cables
back as they were is the map back as it was.

### A colour frame

Every device that has lights, in the order of its channel, three bytes a
light. So:

- hub A: 4 x 34 and 44 is 180 lights, 540 bytes;
- hub B: 34, 3 x 8 and 7 x 18 is 184 lights, 552 bytes.

With the six bytes in front, each is over 508 and takes two packets. That is
what was heard: two packets a frame on both hubs. The order of a light's
three bytes was not read.

The hub service dims everything when one port carries more than 238 lights
("port power draw").

### Speeds

To place `18`, type `07 00`: a count, then four bytes a channel: the
channel, a mode (0 is percent), the value, a zero. While the reply's byte 3
is not 0 the hub service sends it again, up to 20 times.

What the hub service will not go under, which matters for the pump:

- a fan: 20 %;
- a pump set by hand: 50 %;
- a TITAN cooler's pump on a curve: 31 %.

When it starts it sets everything to 70 %, the pump too, before its curves
take over. It reads speeds and temperatures once a second.

### Starting and stopping, in the hub service's order

Firmware, software mode, two reads it calls the devices' "command codes"
(`1e` and `1d`), the list of what is plugged in, the lights' counts, open
the colour place, speeds to 70 %, then colours and the once-a-second reads.
Stopping: hardware mode, then close.

Not in the source, because the hub service never stops talking: whether a
hub takes itself back when we only fall silent, and after how long ("Part
4", below, has it). When the program that drove it stops, a hub's own log
shows it trying to run its cooling itself (`SELF_OPERATION`,
docs/psu-telemetry/README.md).

## Our own file: `orchestratorgb/devices/linkhub.py`

Written in parts, each with its tests (`tests/test_linkhub.py`; they need no
hub and no Windows). It imports nothing from the app.

| Part | What it does | Tried on real hubs? |
| --- | --- | --- |
| Packets | builds a packet, reads a reply, splits a write over packets of 508 | yes |
| What is plugged in | the list becomes devices: channel, kind, model, lights, pump or not | yes: two hubs' lists read as iCUE had listed them |
| Speeds and temperatures | one reader for the two tables; the listener uses it too | yes |
| Colours | a frame for every lit device in channel order; `Newest` keeps only the newest frame | frames: yes, every one acknowledged. `Newest` and `run`: against the made-up hub only |
| Speeds | floors that cannot be turned off; the pump in every write | yes: fans on both hubs, the pump on hub A |
| Starting and stopping | asks before it takes; the pump's speed first; always hands back | yes, at the end of a session. On an error or Ctrl-C: against the made-up hub only |
| Reaching a hub | `WindowsDoor`: found by USB ids, picked by serial, never by order | yes |
| Reaching a hub on Linux | `LinuxDoor`: the same, through the hub's node; it refuses a hub another program holds | yes, one hub ("The Linux way to a hub", below) |

What the file holds to, each with a test:

- **A session listens for two seconds before it sends anything.** A hub
  that answers someone else is left alone. Seen on two real hubs with iCUE
  driving: `python -m orchestratorgb.devices.linkhub ask` heard 131 and 102 replies in the
  two seconds, said so, and sent nothing; iCUE went on undisturbed.
- **Asking takes nothing over.** The firmware, the list, the speeds and the
  temperatures are read without the take-over command, and nothing is
  handed back after. Found on real hubs: a hub answers all of these only
  while a program drives it. One that drives itself gives its firmware and
  refuses the rest.
- **A hub with a pump is not taken without the pump's speed**, and neither
  is a hub that does not say what is plugged in. The refusal comes before
  the take-over. After it the pump's speed is the first thing written.
  Because a hub that drives itself does not say what is plugged in, this
  means in practice: every take-over names a pump's speed, pump or no pump.
  The front gives 70 unless told otherwise.
- **A fan is never set under 20 percent, a pump never under 50**, and every
  speed write carries the pump. 70 is what a pump gets until the owner says
  otherwise.
- **Leaving always hands back**: at the end, on an error, on Ctrl-C, when
  the hub fell silent half way through a start, and when the program exits
  without having left. A hand-back that gets no answer is sent again, three
  times in all. A program killed outright cannot send anything; the hub
  then takes itself back after 30 seconds of silence ("Part 4", below).
- The power supply's own fan is never written unless its channel is named.
- **A reading does not hold the lights.** `Hub.reading()` begins one, and
  from then on `show()` asks one of its eight questions behind each frame,
  never two, until it is `done`.
  `Hub.table()` still asks a table's four questions in a row, for a caller
  with no frames going; the keeper, which shows one still colour a second,
  uses that. A speed set while a reading is in hand goes at once, and the
  reading asks its table again from the start. What this gained on the real
  hubs, and what it could not, is under "What a question costs the lights"
  below.

The front: `python -m orchestratorgb.devices.linkhub ask` (every hub, or `--hub` and the
start of a serial; `--every 1 --for 300` goes on asking), `colour --hub ...`
(takes the hub, one plain colour for some seconds, hands back) and
`handback --hub ...`.

The made-up hub in the tests answers a read of its speeds and temperatures,
a colour packet and an open with replies the real hubs were heard to give.
Its firmware, its list, and what it answers to a change of mode and to a
speed write are built from the layout read, because nobody has heard those
yet. The tests say which is which.

## The real hubs, with iCUE quit

What the two hubs did with iCUE stopped and our own file sending.
Everything here was sent by `orchestratorgb/devices/linkhub.py`; each session listened two
seconds first and found the hub silent.

### Part 1: iCUE quit

- Asked to close (`taskkill /IM iCUE.exe`, which says the signal was
  sent), iCUE was still running ten seconds later.
  `Stop-Process -Name iCUE -Force` stops it outright, and its helper and its
  crash reporter go with it. **So iCUE is killed, not quit from its own
  menu: it has no chance to hand the hubs back.**
- Still running after it: the services `CorsairCpuIdService` and
  `CorsairGamingAudioConfig`. Neither talks to a hub: both hubs stayed
  silent with them running.

### Part 2: `ask`, hub B and then hub A

Seen three to four seconds after iCUE went:

- **Both hubs answered every question**: the firmware, the list, the
  speeds, the temperatures. No reply had its error or status set.
- **Firmware 4.1.656 on both.**
- **The list names the same things iCUE's file listed, now with their
  channels.** What the hubs say of each kind: a QX is "iCUE LINK QX RGB"
  (kind 1, model 0), 34 lights; an RX is "iCUE LINK RX RGB" (kind 15, model
  0), 8 lights; an LX is "iCUE LINK LX RGB" (kind 2, model 0), 18 lights; the
  cooler is "iCUE LINK TITAN 360" (kind 17, model 2), and so the pump, with
  20 lights and 24 for its cap; the cooler's screen cap is listed on the
  channel after the cooler's (kind 6, model 0), and its lights are counted
  with the cooler's; the power supply behind its own hub is "HX1200i" (kind
  11, model 1), on channel 25, with no lights.
- **How the cooler's lights are counted.** The hub lists the cooler and its
  screen cap on channels of their own. Our file for the hubs gives the
  cooler 20 lights and adds 24 when a cap is listed, so a colour frame has
  44 lights where the cooler is; the cap's own channel counts none. The 20
  and the 24 are read from the hub service's table, and that the hub takes
  a frame of that length was seen. For the map the keeper hands them on as
  two devices, a cooler of 20 and a cap of 24, the cooler's first
  (`kinds.apart`). **In the row the cooler's 20 lights come first and the
  cap's 24 after them**: the cooler alone and the cap alone were each lit
  and seen.
- Both hubs' temperatures also answer for channel 0 (25.6 C on A, 33.6 C on
  B), which the list does not have. What it is is not known.
- **The list's own shape**, seen in hub A's reply: 25 channels; for a thing
  plugged in the eight bytes are `00 00`, the kind, the model, `00 00 05`
  and the id's length, as the hub service reads them; the ids are letters
  and digits, 26 for a fan or the cooler, 24 for the screen cap, 34 for the
  power supply; an empty channel is eight zeros. Hub A's whole list is 391
  bytes, so it fits one read, and the second read the hub service always
  makes came back empty. The tests' made-up lists have this shape, with
  made-up ids.

**A hub answers these questions only while a program is driving it, or was
until lately.** Seen on two hubs: about six minutes after the program that
drove them was killed they stopped answering them. From then on a hub still
gives its firmware, but an open of the list or of a table is refused
(status 3). The same right after our own hand-back ("Part 4"). So a hub that
drives itself cannot be asked its speeds; they can only be read by taking it
over.

### Part 3: the pump, measured

- **The pump holds when its hub drives itself.** With iCUE gone it never
  left the band it ran in under iCUE (2,016 to 2,062 rpm), and each time hub
  A had driven itself for minutes it was at the same speed when next read:
  2,032 and 2,044 rpm. The coolant fell a degree over the whole time.
- A hub that drives itself cannot be asked its speeds, so those two
  readings are the first table after a take-over, 0.6 seconds after it and
  before the pump could answer our own order (it changes by about 50 rpm a
  second).
- **70 percent is about 2,380 rpm** on the TITAN 360's pump, reached in
  seven seconds. iCUE ran it at about 2,035, so ours runs it faster than
  iCUE did.
- The power supply's fan stood still throughout, at 42 to 43 C.

### Part 4: hub B, one plain colour, then the hand-back

Sent to a hub that was driving itself:

```
python -m orchestratorgb.devices.linkhub colour --hub <four letters> --rgb 255,0,0 --seconds 3
```

- **The hub let itself be taken** and then said what is plugged in: 184
  lights on 11 devices, the count the table of kinds gives.
- **54 frames of plain red in 3 seconds, and the hub acknowledged all 54**:
  both packets of every frame, no error, no status.
- **The hand-back was answered**, and at once the hub was back to driving
  itself: asked again in the same second, it gave its firmware and refused
  its list.

**What a hub can be asked afterwards, and what it does when its program
dies.** Tried on hub B:

- After a hand-back: its firmware, and nothing else, at once.
- **A hub takes itself back after 30 seconds of hearing nothing.** Our
  program took hub B, painted it blue and was ended with no hand-back, as a
  kill would end it. Left in silence, the hub still answered as a driven
  hub after 26.1 and 28.1 seconds and had taken itself back after 30.4.
  That is also what a hub does after iCUE is killed.
- **Any question counts as hearing something.** Asked for its list and its
  speeds every five seconds, the same hub stayed as the dead program had
  left it for ten minutes, until the asking stopped. So a hub stays ours as
  long as something reaches it at least every 28 seconds; frames do that
  many times over.
- So a kill, which no program can answer with a hand-back, is covered by
  the hub: half a minute later it drives itself again. Its fans held their
  speeds all through.

### Part 5, the frames: hub B at its own pace

Frames sent back to back, each as soon as the hub had acknowledged the one
before, with the listener beside it:

```
python -m orchestratorgb.devices.linkhub colour --hub <four letters> --rgb 0,255,0 --seconds 10 --every 0
```

| | Hub B, ours | Hub B, iCUE |
| --- | --- | --- |
| Frames the hub acknowledged in 10 s | 1,175 of 1,175 sent | about 213 |
| A second | **117.4** | 21.3 |
| Time between two, middle | 8.0 ms | 47.0 ms |
| Time between two, longest | 20.1 ms | 99.0 ms |

- Counted twice and the same both times: by our file, from the replies it
  waited for, and by the listener, which heard 1,175 replies to first
  packets and 1,175 to second ones.
- A frame's two packets are 3 ms apart. So about 8 ms a frame is this hub's
  own pace with 184 lights: it takes five and a half times the frames iCUE
  gave it.

### Part 5, the speeds: hub B, read and set

Hub B taken while it drove itself, and every fan set to 40 percent:

| Seconds after the order | QX | RX | LX |
| --- | --- | --- | --- |
| at the take-over, the hub's own speeds | 1,804 | 1,857 to 1,864 | 2,129 to 2,142 |
| 1 | 1,812 | 1,818 to 1,824 | 2,090 to 2,100 |
| 4 | 1,732 | 1,680 to 1,686 | 1,936 to 1,948 |
| 8 | 1,566 | 1,497 to 1,505 | 1,730 to 1,741 |

- **A hub left to itself may run its fans faster than iCUE did**: about
  1,800 to 2,140 rpm on hub B, where iCUE had them at 1,093 to 1,883. (Hub
  A's fans and pump kept iCUE's speeds when that hub drove itself; part 3.)
- **A speed order, every fan to 40 percent**: the hub accepted it at the
  first try and the fans slowed by about 45 rpm each second. They were
  still slowing when the hub was handed back after eight seconds, so what
  40 percent comes to in rpm was not reached.

### Part 6: hub A, the pump's speed first

To hub A while it drove itself:

```
python -m orchestratorgb.devices.linkhub colour --hub <four letters> --rgb 255,0,0 --seconds 3
```

- Taken: 180 lights on 5 devices. **The pump's speed, 70 percent, was the
  first thing written**, before the place for colours was opened; the hub
  took it at the first try.
- 54 frames of plain red in 3 seconds, all 54 acknowledged.
- Handed back, and at once back to giving its firmware and nothing else.
- Fans not given a speed keep theirs while ours drives the hub (seen: 479
  to 488 rpm).

**Frames at hub A's own pace**, the same line as for hub B: 1,276 frames in
10 seconds, all acknowledged, **127.5 a second**; the listener heard the
same, 7.9 ms between two in the middle and 17.0 ms at the longest. iCUE gave
this hub 20.6 a second.

**Speeds, read and set:**

| What was set | The four fans | The pump |
| --- | --- | --- |
| at the take-over: the pump to 70 percent, the fans left alone | 480 to 486 rpm | climbing to about 2,380 rpm |
| the fans to 30 percent | up to 728 to 733 rpm within six seconds | 2,373 to 2,400 rpm |
| the fans to 5 percent, which the floor makes 20 | down to 495 to 503 rpm after six seconds, still falling | 2,365 to 2,393 rpm |

- Every one of these writes carried the pump at 70, as the file promises;
  the hub's answers show it never left that speed.
- **20 percent is about 480 rpm on a QX fan and 30 percent about 730.**
  iCUE had these four at 480: its curve's floor is the same 20 percent.
- The power supply's fan was never written and stood still.

### The lights, looked at

One program took both hubs and painted every light of both the same plain
colour, a frame to each hub every 30 ms: `255,0,0` for 15 seconds, then
`0,255,0` for 5, then `0,0,255` for 5, and handed both back. The hubs
acknowledged every frame. Seen: every light went red, then green, then blue.

- **The lights come on from our file**, on the fans and on the cooler, with
  no "command codes" read first (the hub service makes two such reads; ours
  makes none).
- **A light's three bytes are red, green, blue**, in that order.
- **The light counts hold as far as an eye at the desk can tell**: 34 for a
  QX, 18 for an LX, 8 for an RX, 44 for the cooler with its screen cap. No
  fan showed dark or partly lit. Nobody has counted lights one by one.

Not known: what the lights show when the hubs drive themselves. (The
cooler's screen without iCUE shows the liquid's temperature:
[screen.md](screen.md).)

## What a question costs the lights

Measured on hub B, the keeper stopped, the hub taken by our file, a plain
colour going out frame after frame. Each time is from a packet's last byte
sent to its answer read, by our program's clock. Hub A was not timed this
way; in the frame test its waits show the same pattern ([ours.md](ours.md)).

**Six of a reading's eight questions take the hub 3 ms. The two reads take
it 14 to 18.** Twenty rounds, each question asked alone behind a frame:

| Question | Speeds (place 0x17) | Temperatures (place 0x21) |
| --- | --- | --- |
| close, in case it was left open | 3.0 ms | 3.0 ms |
| open | 3.0 ms | 3.0 ms |
| **read** | **15.0 ms** (14.0 to 24.0) | **18.0 ms** (18.0 to 21.0) |
| close | 3.0 ms | 3.0 ms |
| The frame sent right after any of them | 6.0 ms | 6.0 ms |

A frame behind another frame takes 8.0 ms. So a quick question costs the
lights about a millisecond (3 and 6 against 8), and a read costs them 12 to
16 (15 or 18 and 6 against 8).

**It is the frame before that makes a read slow, at least for the speeds.**
The place open already, five frames sent, then the read asked so long after
the last frame ended (eight rounds each):

| Asked after the frame | Speeds: the answer took | Temperatures: the answer took |
| --- | --- | --- |
| at once | 14.0 ms | 18.0 ms |
| 4 ms | 14.0 ms | 14.5 ms |
| 8 ms | 11.0 ms | 11.5 ms |
| 12 ms | 6.0 ms | 11.0 ms |
| 16 ms | 4.5 ms | 11.0 ms |
| 20 ms | 4.0 ms | 11.0 ms |
| 30 ms | 4.0 ms | 11.5 ms |
| 100 ms | 7.0 ms (4.0 to 12.0) | 12.0 ms |

The speeds are answered no sooner than about 18 ms after a frame, whenever
they are asked, and in 4 ms by a hub that has been left alone that long.
The temperatures take 11 ms even then. Waiting for the hub to be free is
the same wait, so nothing is gained by asking later.

**A frame sent while a read is still being answered waits behind it.** Tried
twenty times: the read, and without waiting for its answer the next frame's
two packets. Every time the answers came in the order sent: the read after
16 ms, the two colour packets after 17 and 18 (27 at the latest). So the
hub does one thing at a time. Sending this way would make a read and its
frame 18 ms together where they are 20 to 24 one after the other. It was
not built: it gains 4 ms on two waits a second, and it gives up asking one
thing and waiting for its answer, which is how our file knows a hub has
fallen silent.

So the wait that a reading leaves is the hub's: a read asked behind a frame
is not answered for 14 to 18 ms, and no frame goes meanwhile.

## Time Warp: what the hubs take and what they answer

Time Warp is a switch in each fan: the fan's own controller flashes its
lights in step with its blades, so they look frozen or slowly turning
([TIMEWARP.md](../TIMEWARP.md)). A PC only tells the hub, fan by fan. The
bytes are the ones the hub service sent, **read** in its source; what
follows is what two hubs **answered**, heard through our own file.

**What is sent** (`linkhub.Hub.set_warp`), as for a speed:

| Packet | Bytes | |
| --- | --- | --- |
| close, then open the place | `05 01 01 37`, `0d 01 37` | the place is `0x37` |
| the write | `06 01`, a length, `00 00`, the type `35 00`, a count, then four bytes a fan | channel; mode (0 off, 1 frozen, 2 turning clockwise, 3 counterclockwise); speed (0 slow, 1 medium, 2 fast); 1 for double blades |
| close | `05 01 01 37` | |
| apply | `15 01` | the hub is given 2 seconds for this one |

**What the hubs answered.** Hub B first, one fan, its QX on channel 1; then
every fan in turn, each frozen for two seconds and taken out again; then
several at once. "Taken" is error 0 and status 0.

| Named in the request | The write | The apply | Time for the change |
| --- | --- | --- | --- |
| Hub B, its QX | taken | **taken** | 41 to 44 ms |
| Hub B, each of its seven LX | taken | **taken** | 40 to 43 ms each |
| Hub B, each of its three RX RGB | taken | **refused: status 7** | 21 ms |
| Hub A, each of its four QX | taken | **taken** | 40 to 42 ms each |
| Hub B, all eleven at once, the three RX among them | taken | **refused: status 7** | 41 ms in, 48 ms out |
| Hub B, its eight QX and LX at once | taken | **taken** | 185 ms in, 185 ms out |

- **The QX and the LX are taken, on both hubs. An RX is not.** With an RX
  named the hub takes the write and then refuses the apply, and it does so
  for a taking-out too. So an RX is never named: not by the hub file's list
  of fans that can (`linkhub.WARP_KINDS`: QX and LX), not by the keeper,
  and the try tool refuses its channel before anything is sent.
- **A request with one RX in it is refused whole**, as far as its answer
  and its time say: status 7 after 41 ms, where the eight that can take 185.
  Whether a fan changed all the same was not seen.
- **The time is about what [TIMEWARP.md](../TIMEWARP.md) has** (25 ms and
  21 a fan): some 20 ms for each fan named and 20 to 25 ms besides (one fan
  41 ms, eight 185). It is the whole change, the four packets before the
  apply with it. No colour goes to the hub meanwhile.
- **The place reads back the last write and nothing else**: the fans it
  named, a fan taken out listed with mode 0. It is not a list of the fans
  that are in Time Warp. It stays through a hand-back and a new take-over
  (hub B began its second try with the first try's last write in it); hub
  A's was empty before its first write. So our file keeps its own count of
  the fans it put in (`Hub.warped`).
- The bytes that come after an answer to the open, the write and the apply
  are left over from whatever was read last (the list of type `35`, or the
  speeds' table of type `25`). They say nothing.
- **Not known:** what status 7 is called; what a fan in Time Warp does
  once its hub drives itself again.

**The tries above saw no blade**: nobody was asked to look. With the keeper
setting the switch from the master's beat the fans are seen frozen. In the
keeper the hubs took it the same way: hub A's four fans in 100 ms and out in
104, hub B's eight in 187 and out in 186.

`tools/windows/warp_try.py` makes such a try: it lights the hub in one still
colour first, keeps its fans' speeds, and writes every answer down; the
keeper is stopped for it and started after. A cooler is never named. **The
turning modes (2 and 3) and the speeds have not been sent to a real hub by
the try**; the keeper sends them when the master's dial is turned.

## The Linux way to a hub

Everything below was read or built, and the list at the end says what a
first real try must see. Such a try has been made on one real hub, on a PC
running Linux, and the app drives a hub this way
([MULTI_MACHINE.md](../MULTI_MACHINE.md), "One app", has what each showed).

`linkhub.LinuxDoor` stands beside `WindowsDoor`, for a PC that runs Linux
(where a hub service runs or is set to start it refuses, below).
`linkhub.hubs()` and `linkhub.door()` pick the door
by the system they run on, so the front (`python3 -m orchestratorgb.devices.linkhub`) and
the keeper are the same program on both. Its tests are
`tests/test_linkhub_linux.py`: a made-up PC (a `/sys` and a `/proc` of plain
files), a made-up node (a pair of sockets that keep each write whole, as a
node keeps a report whole) and the hub file's own made-up hub behind it.

### What is known before anything is opened

Read in `/sys` and nowhere else:

- The hub shows Linux two nodes under `/dev`, one for each interface. The
  control interface is number 0 (`bInterfaceNumber`), with one way out and
  one way in, 512 bytes each. That is Windows' `MI_00`.
- **The hub's own description of its reports** (`report_descriptor`, 34
  bytes): 512 bytes in, 512 out, and no report number. The door reads it for
  every hub (`linkhub.report_sizes`) and does not open one that says
  anything else. It is the question `WindowsDoor` asks Windows.
- The USB device above the interface has the two ids and the serial.
  `LinuxDoor.find()` reads them, and so finds the hub and its node. Nothing
  is asked of the hub for this.

Read in the hub service's source (`lsh.go`): it writes 513 bytes, a zero in
front, and reads 512. Linux's own driver holds the hub's interface (read in
`/sys`), so those packets reach the hub through this very node, and the hub
takes them.

Seen: a reply read from that node begins with who answers, nothing in
front. (The listener that saw it asked for 512 bytes at the most, so it
never saw that a reply is exactly 512 long.)

Read in Linux's own page on such nodes (docs.kernel.org, "HIDRAW"): what is
written begins with the report number, 0 for a device whose reports carry
none, and the report itself begins at the second byte; what is read begins with the report's
first byte for such a device; a read waits for a report unless the node
was opened not to wait. The page does not say how many bytes one read
gives.

So the door writes the same 513 bytes as on Windows, and reads 512 with
nothing in front. Every read asks for room for 1,024, so that a reply of
any other length shows itself. The node is opened not to wait, and
`receive()` waits with `poll`, so a read cannot hang.

### It refuses rather than fights

Two programs driving one hub get each other's answers. So a door for
writing asks the PC who else holds the hub **before it opens anything**
(`LinuxDoor.held`), and any answer but nobody is `linkhub.Held`, said in
words. `Held` is a `Busy`, so the front, the keeper and the tools leave
such a hub alone as they leave one that answers another program. What it
reads, none of it from the hub or its node:

| What | Where it is read | Why it is a reason |
| --- | --- | --- |
| a program named like the hub service | each program's name and command line in `/proc` | the hub service runs: the hub is its own |
| the hub service's unit with a program in it | `/sys/fs/cgroup` | the same, when the program's name does not show |
| something listening on port 27003 | the PC's table of sockets in `/proc/net` | the same, when neither shows |
| `OpenLinkHub.service` set to start with the PC | the folders units are switched on in | it is not running now, and takes the hub at the next start |
| a program that has the node open for writing | each program's open files in `/proc` | it can write packets to the hub |
| nothing can be read of what runs | `/proc` | it cannot be told, and refusing when unsure is right |

- A program that has the node open for reading only is taken for a
  listener and is no reason: it cannot write a packet to the node. (Such a
  program could still send the hub a report by a call of another kind.
  Nothing in this project does, and the door does not count it.)
- A door for listening only (`write=False`) opens beside another program,
  as `WindowsDoor` does, and its `send()` refuses.
- Once a door for writing is open it locks the node, and the lock goes
  when the door closes. So two of these doors never hold one hub, also
  when a different user runs the other and this user cannot see its open
  files.
- What it cannot see: a program of another user that drives the hub under
  another name, with no unit and no port. Against that there is what every
  session already does: it listens for two seconds first.
- It asks once, as it opens. A hub service started by hand while a door
  stands is not noticed by the door.

**With a hub service running**, `python3 -m orchestratorgb.devices.linkhub ask` says the
hub "is another program's on this PC, and nothing of it was opened: the hub
service runs here (...); the hub service is set to start with this PC
(OpenLinkHub.service)" and ends with 2. Every open, write and ioctl of such
a run was traced, and none of them was on anything under `/dev`. The same
run in a PC of its own whose `/dev` has no such node said the same, so the
refusal is decided before any node is looked for.

### Who may open the node

On a PC with no hub service, `deploy/70-rgb-hub.rules` lets the user who is
signed in at the PC open the control interface's node, and nothing else;
its top says when it is the right file, how it is put in place and how it
is taken off again. Nothing installs it, and nobody has tried it on a PC:
`udevadm verify` passes it, and the tag it uses is seen at work (below). It
names no user: `udevadm verify` (systemd 259) says that giving a node to a
person's own user or group by name is a way udev will stop taking. That
holds for the group in `deploy/99-rgb-app.rules` too, which is left as it
is here.

The same tag can be put on the node by another package's rules file, and
the user signed in at the PC can then open it for writing whatever the
node's owner and group are (seen with `getfacl`). So it is this door's
refusal, and not the node's permissions, that keeps a second writer off the
hub.

### A wrong guess fails at the first packet

What the door thinks of a node it has never met may be wrong. Built so
that it then stops before the hub is taken, each with a test:

- a write the system does not take whole (513 bytes) is an error;
- a reply of any length but 512 is an error, and no proof that the hub
  understands the door;
- **until the hub has answered a door's first packet, that door sends no
  other packet.** An answer is a reply of 512 bytes from whom the packet
  was for, to its command; a reply to something else is none. A hub that
  says nothing to its first question would otherwise be taken all the same
  by a caller that names the pump's speed (`Hub.start`); through this door
  the take-over is then never sent. The first packet itself may go again,
  as a hand-back that got no answer does (`handback`, the way out of a
  session that died);
- once a hub has answered, a later silence or a bad reply ends the session
  as on Windows, through the hand-back;
- a session whose listening fails closes its door, so the lock never
  outlives it (`Hub.__enter__`).

### What a first real try must see

On a PC with a hub, Linux and no hub service, the rule file in place, and
someone who can see the fans. (It has been made on one real hub, with no
rule file of this project's: [MULTI_MACHINE.md](../MULTI_MACHINE.md), "One
app".) In this order, each only when the one before held.

**Whose list this is.** Items 1 and 2 are what comes before the app on
anyone's PC: they are SETUP.md's own
steps (step 6: ask the hub, then one colour for three seconds and the
hand-back, with the person watching). Items 3 to 7 are for whoever makes the
first real try for the project. A person who is setting their PC up is
offered them in a line, as something they may leave, and told that item 6
means pulling the hub's USB plug inside the case while it is lit and can be
left out by itself. What held and what did not is written down in the chat,
for the person: the project has no place for reports yet (the repository is
private).

1. `python3 -m orchestratorgb.devices.linkhub ask`. Questions only; nothing is taken. It
   should give the firmware, and say that the hub did not say what is
   plugged in (a hub that drives itself refuses the rest: "Part 2"). That one
   line proves: the node opens for this user; the lock is taken on such a
   node; a write of 513 bytes is taken whole; the hub understood it, so
   Linux took the zero off; a reply is 512 bytes and begins with who
   answers; the two seconds of listening end by themselves on a quiet hub.
   What a wrong guess says instead: "took N bytes of a packet of 513",
   "gave N bytes where a reply is 512", "no answer to command 0x02", "may
   not open", "could not be locked".
2. `python3 -m orchestratorgb.devices.linkhub colour --hub <four letters> --rgb 255,0,0 --seconds 3`.
   It should say how many lights on how many devices, the pump's 70
   percent first when there is a pump, that the hub acknowledged every
   frame, and "handed back". Someone looks: everything red, then the hub's
   own light again. This is the first take-over, the first list read while
   driven, the first frame of two packets and the first hand-back through
   this door.
3. The same with `--seconds 10 --every 0`: frames a second at the hub's own
   pace. On Windows hub B took 117 and hub A 127; much less here would be
   this door's waiting, and worth a look before the keeper is trusted.
4. Leaving: Ctrl-C while it paints, and the terminal closed while it
   paints, should each end with the hub's own light at once. The program
   killed outright: the hub's own light after half a minute.
5. A second `ask` while a `colour --seconds 30` runs: the second should be
   refused in words (the first has the node open for writing) and the
   first should go on with every frame acknowledged.
6. The hub unplugged while it paints: the program should end in words, not
   hang.
7. `python3 -m orchestratorgb.engine.keeper --seconds 60`, then its log: "taken", the fans
   at the coolant's speed where a hub has a liquid cooler, and held at 70 %
   where none has (the keeper run by itself is told no fan number: "fans to
   70 % because a reading is missing"), one still colour, "handed back".

Not known, and not on that list: how long Linux lets a write wait on a hub
that takes nothing (the Windows door gives it a second; guessed here at
five, the system's own), and what the hub's second interface is for.

### The app with `hubs`: what a first real try must see

The app takes a PC's own hubs itself where its config names the part `hubs`
(`orchestratorgb/devices/parts.py`, `orchestratorgb/engine/ownshow.py`): the keeper as one more worker
beside the engine, lit from the theme and the brightness the app plays,
with the fans and the pump set by the keeper.

**The fans go by a liquid cooler's coolant where a hub has one, and by this
PC's own fan number where none has.** With a cooler the
keeper reads the coolant at its pump and sets the fans from it (the hub with
the cooler on one curve, any other hub on another); this PC's fan number
reaches none of them. With no cooler on any hub there is no coolant to read,
and a reading that does not exist is not one that is missing: the app's
keeper turns every fan at the settings' `fan_percent` (50 on a fresh PC,
never under 20), and a change of it reaches the fans within a second or two.
Its log says "by this PC's own fan number". That kind of hub, fans and no
cooler, is most people's. The look says both before a person says yes. The
keeper run by itself is told no number, and holds such fans at 70 %. So does the app's
keeper where a hub has something of a kind the hub file has never heard of:
that thing is given no speed and may be a liquid cooler, so "no hub has a
cooler" is not known, and the log names its channel.

**One real hub has been driven by it, on Linux**
([MULTI_MACHINE.md](../MULTI_MACHINE.md), "One app": twelve fans and a power
supply, no liquid cooler). **Nobody has started the app on Windows at
all:** but for that try all of it has only ever run on Linux,
on made-up hubs (`tests/test_parts.py`, `tests/test_ownshow.py`, and the
whole app as a process in `tools/verify/e2e.py`). What is Windows' own in it
was run on Linux under a stand-in: the app's folder there
(`orchestratorgb/engine/state.py`), its lock (`orchestratorgb/engine/app.py`), and the line
`python -m orchestratorgb.pc.found` prints for `hubs`.

**On Linux**, on a PC with a hub and no hub service, after items 1 and 2 of
the list above have held: the hub answered, and it took one colour and the
hand-back with someone looking. (For the project's own first real try, after
that list has held to its end; for a person's PC its items 3 to 7 are not a
condition.) In this order, each only when the one before held:

1. `python3 -m orchestratorgb.pc.found`. The line for `hubs` should read `your word`,
   say that no other program holds the hub, and say what a yes means. With
   the rule file not in place it should say that this user may not open the
   node; with a hub service running or set to start it should name it and
   not offer `hubs`.
2. `"parts": ["hubs"]` in the PC's `config.json`, with what else the look
   printed, then `python3 -m orchestratorgb.pc.config check`: `right`. With
   `twelve-fans` named beside it: one line that says so, and `hubs` left
   out.
3. `python3 -m orchestratorgb`, and `keeper.log` in its state folder: "the
   keeper starts", "taken:" with the fans counted (and, with a cooler, its
   pump at 70 %), "found:" with every device's kind and lights, "no master
   to follow: this PC plays its own settings", "fans to N % at a coolant
   of" (with no cooler on any hub: "fans to 50 % by this PC's own fan
   number"), and within two seconds "playing this PC's own settings".
   Someone looks: one second of soft white, then the theme moving on every
   device of the hub. Someone listens: the fans settle at the percent the
   log said; a pump is set to 70 % as the hub is taken and stays there.
4. `curl -s http://127.0.0.1:27600/v1/own`: `live` true, `follows` "own",
   every device with its kind and lights. `curl -s -X PUT
   http://127.0.0.1:27600/v1/controls -H 'Content-Type: application/json' -d
   '{"scene":"ember"}'`: the hub's lights fade to ember within two seconds;
   `'{"brightness_percent":30}'` dims them. The fans change with neither.
   `/v1/own` says what the fans go by (`fans`). With no cooler on any hub,
   `'{"fan_percent":80}'` should be heard within two seconds, and the log
   should never say "because a reading is missing" while the hub answers.
   With a cooler, the same command should change nothing.
5. A minute on, the log's line "following for 60 s": frames a second, and
   "frames over 50 ms late". The keeper on Windows, a program by itself,
   showed 117 and 127 frames a second on hubs B and A. Here the keeper
   shares one Python with the engine, and what that costs is not known:
   with a keyboard or a deck on the same PC the engine draws 36 frames a
   second beside it. Much less than a hundred, or late frames by the dozen,
   is the thing to bring back.
6. The map: `python3 -m orchestratorgb.map.machine case plain` (or the PC's own kind of
   case), then `set` for one device, then `/v1/own` again: that device has
   its place, and the theme's look sits on it where it was put.
7. Leaving: Ctrl-C, and the service's stop where the app runs as one: the
   hub's own light at once, and "the keeper has stopped; every hub it held
   was handed back" in the log. The app killed outright: the hub's own
   light after half a minute.
8. The hub unplugged while it plays: the log says the hubs were handed
   back and then, every five seconds, that no hub is plugged in; the API
   goes on answering, with `live` false. Plugged in again: taken again
   within ten seconds, the still colour for a second, then the theme.

Never beside a hub service: the Linux door asks who holds the hub once, as
it opens, and a hub service started later is not noticed. Two programs on
one hub is how lights strobe.

### The app with `twelve-fans`: what a first real try must see

The part `twelve-fans` goes this way too: the keeper holds the hub and the
engine paints it (`orchestratorgb/engine/stage.py`, `keeper.Keeper.play`). **Built on
made-up hubs** (`tests/test_stage.py`, the whole app in
`tools/verify/e2e.py`) **and run on one real hub**: the engine's frames
reach it and the power supply answers the app
([MULTI_MACHINE.md](../MULTI_MACHINE.md), "One app", has the numbers). Of this list, the fans, the dial, Time Warp and Tornado Mode have
been seen on a real hub; the rest has not been gone down. It is for a PC
with the hub service stopped and switched off (while one runs or is set to
start, step 1 below is all that can be seen), the config naming
`twelve-fans` and `power-supply`. In this order, each only when the one
before held:

1. With the hub service still running: start the app. No fan is lit by it.
   The app's log says once "the twelve fans are not lit: hub ... is another
   program's on this PC, and nothing of it was opened: the hub service runs
   here ...", `keeper.log` says "left alone" every five seconds, and `curl -s
   http://127.0.0.1:27600/v1/lighting/fan-1` has that reason under
   `observed`. The hub service's own lights and fans are untouched.
2. The hub service stopped and switched off, the app started. `keeper.log`:
   "taken: ... with 12 fans", "found:" with twelve fans and the power supply,
   "... is the engine's stage: its 328 lights are the engine's frames, and
   its power supply is asked for its volts and amps", "fans to N % by this
   PC's own fan number", "playing the engine's frames". (Where it says the
   hub's node could not be opened for writing, the rule file's line for the
   hub is not installed as it now stands: `sudo bash
   deploy/install-hardware.sh "$USER"`, the owner's to run.) Someone looks: the
   theme on all twelve fans as the engine draws it, no white first, no fan
   dark, no fan showing another's picture.
3. Each theme key, the brightness knob, a fan set to one colour through the
   API (`PUT /v1/lighting/fan-13`): as the engine draws them. A theme
   switch rolls from the rear fan to the front column.
4. A minute on, `keeper.log`'s line "playing the engine's frames for 60 s":
   about 90 frames a second or more (a hub with the twelve fans took 91.7
   flat out), "frames over 50 ms late" near nought, "frames the hub did not
   acknowledge: 0". `curl -s http://127.0.0.1:27600/v1/state`:
   `observed.hub_frames.per_s` the same number, `observed.engine`'s
   `hub_latency_ms` about 8 ms at p50.
5. The fans' dial: turned up and down, the fans are heard to follow within a
   second, and `keeper.log` has one "fans to N %" for a turn, not one for
   every click. `PUT /v1/fans/fan-13 {"percent": 85}`: that fan alone, and the
   log names channel 13. `PUT /v1/controls {"fan_percent": 10}`: the log says
   20, and the fans turn no slower than at 20. `observed.fan_control` goes
   from `pending` to `ok` within a second each time.
6. The speeds as read: `curl -s http://127.0.0.1:27600/v1/fans` gives each
   fan an `rpm` that moves with step 5, the QX fans a temperature, and `psu`
   an `rpm` and a temperature. The deck's fans gauge shows them.
7. The watts: `curl -s http://127.0.0.1:27600/v1/psu`: `status` "ok",
   `output_watts` against a number known another way (a wall meter less the
   supply's loss, or what the hub service said the day before at the same
   load), three rails near 12, 5 and 3.3 V, `oldest_sample_age_seconds` under
   two. The file `~/.local/state/rgb-psu/telemetry.json` has the same.
8. Time Warp from the deck's page: a colour picked, every fan stands still
   in it with no flash as it goes in; the left dial turns the blades; Off
   lets them go. `keeper.log` has "Time Warp for the engine, fans ... standing
   still: the hub took it in N ms" (about 270 ms for all twelve), one line
   for each change and none while nothing changes.
9. Tornado Mode: every fan to its most, and back to where each stood.
10. Leaving: the app stopped (`systemctl --user stop rgb-app`, the owner's):
    every fan out of Time Warp, the hub's own light at once, "handed back" in
    the log. The app killed outright: the hub's own light within a minute.
11. The hub's USB unplugged inside the case while it plays, if the owner
    wants it tried: the log says the hubs were handed back, the fans report
    `unavailable` with the reason, the keyboard and the deck go on; plugged
    in again, the theme is back within ten seconds.

Not known until then: how long the real hub takes over a question to the
power supply behind a frame (a read of the hub's own tables takes 14 to 18
ms: "What a question costs the lights"), and so how many of the 95 frames a
second the once-a-second readings cost.

**On Windows.** Where a PC's hubs are held by the keeper as a program by
itself (`python -m orchestratorgb.engine.keeper`), a try of the app there means that keeper
stopped first, and iCUE quit as in "Part 1: iCUE quit": the owner's to
decide. Before any hub, since none of the app has run on Windows:

1. `python -m orchestratorgb` with a config that names no part. It should
   start, answer `/health`, write `settings.json` into
   `%LOCALAPPDATA%\rgb-hardware`, and end on Ctrl-C with nothing left
   running. A second one started beside it should refuse ("already owns the
   hardware").
2. `python -m orchestratorgb.pc.found`: every part that goes by `/sys` should say so,
   and the line for `hubs` should read `your word` and say that who drives
   a hub cannot be told there without listening to it.
3. Then the Linux list from its step 2, with these differences:
   - The app's folder is the folder the pairing, the map and that keeper's
     own files are in. On a slave it holds the slave's pairing, so the app's
     keeper follows the master there (`follows` "master") and not this PC's
     own settings; a folder of its own (`--state-dir`) has no pairing in it.
     Both keepers write `keeper.log` in the one folder.
   - The Windows door has no lock and asks nobody who holds a hub. What
     keeps two programs off one hub is the two seconds the keeper listens
     before it takes any: with iCUE or the other keeper running, the log
     should say "left alone" and no hub should be touched.
   - The app's keeper is handed the hubs alone. The graphics card's lights
     and fans, the board's own light and the cooler's screen, which the
     keeper as a program by itself drives, are not lit by the app.

## Not understood yet

- Why a hub takes 14 to 18 ms to answer a read behind a colour frame, and 11
  ms for the temperatures even when left alone. That it is busy sending the
  frame on to the fans is a guess.
- What iCUE sends. Only the hubs' half was heard.
- What the two "command codes" reads are for. Our file does not make them,
  and the lights show without them.
- What `MI_01` is for.
- What the temperature on channel 0 measures.
- What a hub's lights show when it drives itself. Its speeds are in "The
  real hubs, with iCUE quit".
