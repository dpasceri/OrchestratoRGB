# The iCUE LINK hub's limits

What an iCUE LINK System Hub's ports may carry, what a frame costs it, and
how it hangs on USB. Each line says whether it was measured (on two hubs of
one PC running Windows), read or guessed.

## 1. Power

Corsair's own rule (read: its page "Addressing over current protection
issues and expanding the iCUE LINK System Hub to 24 devices", and its fan
manuals): since hub firmware 2.4 a port takes 12 devices, not 7, and a hub
24 (the hubs measured here run 4.1.656). Past "a seven device (238 LEDs)
soft limit on either channel" the brightness is cut in steps of 10 % for
each device added, up to 12; Corsair calls it "a physical limitation of the
power management of the System Hub". A port is rated 12 V 7 A.

### What the lights and the motors really draw

Measured with [tools/windows/hub_power.py](../../tools/windows/hub_power.py),
the PC otherwise at rest and nothing else run meanwhile. `--supply-hub` is
the start of the serial of the hub the power supply is behind, `--hub` the
start of the serial of the hub whose lights or fans are measured:

```
.venv\Scripts\python.exe tools\windows\hub_power.py --supply-hub <its hub> --part lights --hub <a hub> --cycles 8
.venv\Scripts\python.exe tools\windows\hub_power.py --supply-hub <its hub> --part fans --hub <a hub>
.venv\Scripts\python.exe tools\windows\hub_power.py --supply-hub <its hub> --part pump
```

How: the power supply behind a hub reports the amps it gives on its 12 V
rail, read through the hub as `orchestratorgb/devices/psu.py` reads them. With every light
black and every fan at its lowest (20 percent) that is the whole PC. Then
one thing at a time is changed and the difference read. **Every figure below
is what a thing adds**, and each carries the PC's own swings, about 0.1 to
0.2 A either way; the spread of the repeats is given.

**Lights, full white against black** (eight repeats each, the middle one):

| What | Lights | Adds on 12 V | Spread | Each |
| --- | --- | --- | --- | --- |
| Four QX fans on one port | 136 | 1.96 A | 1.87 to 2.24 | **0.49 A a QX fan**, 14 mA a light |
| A TITAN 360 cooler with its screen cap, alone on a port | 44 | 0.38 A, and 0.31 A measured a second time | 0.12 to 0.51 | **about 0.35 A** |
| Seven fans on one port: one QX, three RX, three LX | 112 | 1.19 A | 1.12 to 1.24 | |
| The three LX fans of those seven | 54 | 0.52 A | 0.38 to 0.79 | 0.17 A an LX fan |
| The three RX fans of those seven | 24 | 0.06 A | -0.10 to 0.53 | too small to tell: under 0.05 A an RX fan |
| The one QX fan of those seven, a QX 140 | 34 | 0.67 A | 0.46 to 0.75 | one fan alone is a rough figure |
| Four LX fans on one port | 72 | 0.76 A, and 0.78 A as the whole port | 0.56 to 0.90 | **0.19 A an LX fan**, 10 mA a light |

**Motors, full speed against their lowest** (once each, the lowest read
before and after):

| What | From | To | Adds on 12 V | Each |
| --- | --- | --- | --- | --- |
| Four QX fans | 481 to 484 rpm | 2,402 to 2,420 rpm | 0.86 A (0.86 to 0.87) | **0.22 A a QX fan** |
| Three RX fans | 302 to 304 rpm | 2,107 to 2,114 rpm | 0.77 A (0.75 to 0.78) | **0.26 A an RX fan** |
| Three LX fans | 403 to 404 rpm | 2,404 to 2,407 rpm | 0.57 A (0.50 to 0.64) | 0.19 A an LX fan |
| Four LX fans | 402 to 404 rpm | 2,398 to 2,411 rpm | 0.95 A (0.94 to 0.95) | **0.24 A an LX fan** |
| One QX 140 | 403 rpm | 2,013 rpm | -0.09 A | lost in the PC's swings: not a figure |
| A TITAN 360's pump, 50 percent to 100 | 1,886 rpm | 2,951 rpm | 0.26 A (0.13 to 0.38) | |

- **Not measured, and it cannot be this way:** what a fan draws at its
  lowest and the pump at 50 percent. They are inside the resting draw, and
  our file will not set a fan under 20 or a pump under 50 to find out.
- Set against Corsair's ratings (read): an LX120 is rated 0.4 A; lights and
  motor together added 0.36 to 0.43 A here. A QX is rated 1.02 A; here 0.71
  A, plus what it draws at 480 rpm.
- A QX 140 turns at 403 rpm at 20 percent and 2,013 at full, where a QX 120
  turns at 480 and 2,410.
- So seven on a port is not a limit of its own. It is what 7 A comes to when
  every device is a QX fan; an LX or an RX fan takes less than half of a
  QX's share.

### Which hub is the power supply's own

Read and seen, not opened:

- The power supply answers behind its own hub as its device 25 (volts, amps,
  its fan's speed, its temperature), and behind a separate hub nothing does.
- Corsair says of these supplies that the hub "is internal to the PSU" and
  takes "up to 24 devices", 12 on each of two channels (read on Corsair's
  page "How many fans or devices can the HXi SHIFT PSU control"). That page
  gives no amps for its ports. **Whether the built-in hub's ports are rated
  7 A like the separate hub's was not found.** The separate hub is fed by a
  cable from the power supply; the built-in one from inside it.

### What iCUE counted, and whether the hub does anything itself

- **What iCUE counts: not found.** Corsair's own page words the limit both
  ways at once: "a seven device (238 LEDs) soft limit".
- **Whether the hub itself dims: no sign of it, and not settled.** An LX
  fan's lights added 0.17 A on a port with seven devices and 0.19 A on one
  with four. That is inside the spread, and a 10 percent cut would be about
  that size, so this cannot rule it out. No port measured had more than
  seven devices, so the rule's first step could not be reached.
- **The hub never refused or reported anything about a port.** In every
  reply heard and received on two hubs, the error and status bytes were 0
  but for a hub refusing questions while it drives itself. Nothing a hub
  sends names a port's current; the amps above are the power supply's
  rails.

## 2. The rule in our file

Built, with tests, in `orchestratorgb/devices/linkhub.py` (`budgeted`, `PORT_BUDGET`;
`tests/test_linkhub.py`, "BudgetTests").

- A port's budget is in what its lights draw for the frame in hand: a light
  at full white counts 1, at half white a half, black nothing. A port may
  carry 238 of that.
- A frame is dimmed only if it would go over, only on that port, only as far
  as needed, every light on the port alike so the colours keep their mix. A
  picture that never reaches the budget is never touched, and a count of
  devices plays no part.
- Every frame our file sends goes through it. There is no setting to switch
  it off; a larger budget is the owner's word.
- It counts every light as a QX fan's, the heaviest kind measured. An LX's
  light draws about two thirds of that and an RX's far less, so a port of
  those is held short of what it could carry. The measurements above would
  allow more; that is the owner's to say.
- **238 lights at full white, in what was measured: about 3.4 A** (seven QX
  fans' lights at 0.49 A). The other half of a port's 7 A is those fans'
  motors.

## 3. Frames

Measured with [tools/windows/hub_frames.py](../../tools/windows/hub_frames.py),
four seconds a line, every write timed to its answer:

```
.venv\Scripts\python.exe tools\windows\hub_frames.py
```

### Where a frame's 8 ms goes

| A hub with 184 lights, two packets | First packet waits | Second packet waits | Our own wait | A frame takes |
| --- | --- | --- | --- | --- |
| back to back | 5.01 ms | 2.99 ms | none | 8.00 ms |
| 1 ms after each frame | 4.01 ms | 2.99 ms | 1 ms | 8.00 ms |
| 2 ms after each frame | 3.00 ms | 3.00 ms | 2 ms | 8.00 ms |
| 3 ms after each frame | 3.00 ms | 3.00 ms | 3 ms | 9.00 ms |
| 4 ms after each frame | 3.00 ms | 3.00 ms | 4 ms | 10.00 ms |

- **A packet's answer takes 3 ms**, never less. The hub's USB endpoints are
  asked once a millisecond (part 4), so that is three turns of the USB: out,
  the hub's own work, back.
- **After a frame the hub is busy for 2 ms more.** A next frame sent sooner
  only waits longer for its first answer. So a wait of up to 2 ms after a
  frame is free, and every millisecond past that adds a millisecond. The
  hub sets the time, not us.
- Another hub, 180 lights, the same test: 7.1 ms a frame back to back (4.1 +
  3.0) and still 7.0 with a 1 ms wait, 8.0 with 2 ms. Its busy time is about
  1 ms. At other moments of the same run it took 8.0 ms back to back.

### Does a frame take longer with more lights in it?

Frames padded with black, as if the hub carried more than it does. Both hubs
took every frame whole, with no error, whatever its size.

| A frame of | Packets | The hub with 184 lights | The hub with 180 |
| --- | --- | --- | --- |
| 160 lights (fewer than the hub has) | 1 | 8.00 ms: its one packet waits 8 | 7.07 ms |
| its own lights (184, 180) | 2 | 8.00 ms | 7.1 to 8.0 ms |
| 238 lights | 2 | 8.00 ms | 7.91 ms |
| 300 lights | 2 | 8.00 ms | 7.16 ms |
| **364 lights** | **3** | **9.00 ms: 3 + 3 + 3** | **9.00 ms** |

- **A hub has a pace of its own, and a frame cannot go faster than it:** 8
  ms on the one, 7 to 8 on the other. One packet or two makes no
  difference; the hub fills the time by answering later.
- **Three packets take 9 ms**, three answers of 3 ms with nothing between.
  So the third packet costs 1 ms here: 111 frames a second in place of 125.
- **One hub does not slow the other.** Both at once, each from its own
  thread: 125.0 and 126.3 frames a second, as each alone.

A hub's own pace seems to grow with what is on it (a guess): with 5 things
with lights and 180 lights, about 7.1 ms; with 11 and 184, 8.0 ms; a hub
with 12 fans and 328 lights, on another PC, 10.0 ms. A straight line through
those three gives about 11 ms for 16 things and 364 lights. Three points,
two unknowns and a hub in another PC: it is a guess, and only a hub that
really carries that much can replace it. The padded frames cannot show it,
because the lights they add are not there.

## 4. What is plugged where

Seen with [tools/windows/usb_tree.py](../../tools/windows/usb_tree.py),
which asks Windows' own USB hub driver and sends the devices nothing:

```
.venv\Scripts\python.exe tools\windows\usb_tree.py
```

| What | USB id | Speed | Endpoints |
| --- | --- | --- | --- |
| An iCUE LINK System Hub | `1b1c:0c3f` | high speed | 4 out, 4 in and 3 in: interrupt, 512 bytes a packet, asked every millisecond |
| A cooler's screen | `1b1c:0c4e` | high speed | 9 out, 1 in: interrupt, 512 bytes, asked every eighth of a millisecond |
| The GALLEON 100 SD keyboard's own hub | `1b1c:2b19` | high speed | |
| The keyboard | `1b1c:2b0c` | high speed | five interrupt endpoints, 64 and 128 bytes |
| The keyboard's Stream Deck | `1b1c:2b18` | high speed | 9 out and 1 in of 512 bytes, 4 and 6 in |
| The MM700 mouse pad, on port 1 of its own three-port hub (`05e3:0610`) | `1b1c:1bc9` | full speed | 64 bytes, every millisecond |
| The NIGHTSWORD mouse | `1b1c:1b5c` | full speed | 64 bytes, every millisecond |

- **A cooler's screen on the same USB hub as the hubs: it was not seen to
  matter.** They are high-speed devices on a high-speed hub; a hub's packet
  of 512 bytes once a millisecond is a small part of what that link carries.
- The hubs' answers take 3 ms because their endpoints are asked once a
  millisecond (interval 4 at high speed). The screen's are asked eight times
  as often.

## What was not found

- Whether the built-in hub's ports are rated like the separate hub's.
- What the RX fans and the cooler are rated at.
- What iCUE counted, devices or lights.
- Whether a hub dims by itself past seven devices on a port.
- A hub's real pace with 16 things and 364 lights on it.
- What a fan draws at its lowest, and the pump at 50 percent.
