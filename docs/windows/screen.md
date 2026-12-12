# Windows: the cooler's screen

Our own pictures go on it: "Our pictures, tried", and the parts after it.
What comes before that is what the screen is and says of itself.

The screen is the USB device `1b1c:0c4e`, "CORSAIR iCUE LINK AIO LCD Screen
Module" ([baseline.md](baseline.md)). It is the round screen on the pump of
the iCUE LINK TITAN 360 cooler. The ring of 24 lights round it is another
thing: that is the cooler's screen cap, a device of its own on the LINK hub,
lit by the keeper ([setup.md](setup.md)).

## The answer, in short

| Question | Answer | How it is known |
| --- | --- | --- |
| Can it be opened beside another program? | **A program can open it beside whatever else holds it**: our file opened it to read and write, shared, and closed it at once, three times | seen |
| Does something else hold it open? | **Yes, on Windows.** Opening it alone is refused as "in use". Most likely Windows itself, whose service for volume and media keys reads devices of the kind the screen says it is | the refusal seen; who it is, guessed |
| What holds it for Windows? | Windows' own plain HID driver (`HidUsb`) | seen |
| What is it to Windows? | One HID interface with one collection, a "consumer control". Its reports: 512 bytes in, 1,024 bytes out, and twenty feature reports of 32 bytes | seen |
| Our own picture, or a film? | **Yes, both.** Stills show whole and the right way up, a turning light runs smoothly at 29.9 pictures a second, and the screen goes back to the liquid's temperature when let go ("Our pictures, tried", below) | seen |
| What does it show with no program driving it? | **The liquid's temperature: the screen's own default** | told |

## What it says of itself to Windows

Seen with [tools/windows/screen_look.py](../../tools/windows/screen_look.py),
which opens and closes and sends nothing, and in Windows' own records
(`Get-PnpDevice`, `Get-PnpDeviceProperty`). What the file prints comes from
Windows' HID driver, which read the device's description when it was plugged
in:

```
.venv\Scripts\python.exe tools\windows\screen_look.py
```

| | What it says |
| --- | --- |
| USB | one device, `1b1c:0c4e`, revision 0200, of USB's class 3 (HID). One interface: it is not a device of several parts, as the LINK hubs are |
| What Windows made of it | "USB Input Device", held by Windows' own driver `HidUsb` (`input.inf`, Microsoft, 10.0.26100.9974). Under it one child: "HID-compliant consumer control device" (`hidserv.inf`, Microsoft) |
| HID | one collection: usage page `0x000C`, usage `0x0001`, which is HID's "consumer control" (the kind a volume knob or media keys are). The fields inside it bear the usage `0xFF00` |
| Reports in | report 1: 511 bytes, 512 with the report's number |
| Reports out | report 2: 1,023 bytes, 1,024 with the report's number |
| Feature reports | reports 3 to 22, twenty of them, each of 31 fields; 32 bytes at the most with the report's number, so a byte a field |

- So a program speaks to it in **packets of 1,024 bytes out and 512 in**,
  and has twenty short feature reports beside. What any of them means is not
  said by the description and was not asked of the device.
- On the USB (seen with
  [tools/windows/usb_tree.py](../../tools/windows/usb_tree.py)): high speed;
  two endpoints, number 1 in and number 9 out, both interrupt, 512 bytes a
  packet, asked every eighth of a millisecond. A report of 1,024 bytes out
  is two such packets (worked out).

### Opening it

Seen three times, the same each time:

| How it was opened | What Windows said |
| --- | --- |
| As a question only, with no right to read or write | opened |
| To read and write, letting others do the same | **opened**, and closed at once |
| To read and write, alone | **refused: "in use"** (Windows' error 32) |

- **A second program can open it** beside whatever holds it.
- **Something holds it open.** That the refusal means this was checked: the
  same look pointed at the two LINK hubs (opened and closed, nothing sent)
  was refused "in use" on the interface the keeper holds, and opened alone
  on each hub's second interface, which nothing holds.

## iCUE, and who holds the screen

- Opening it beside iCUE has not been tried. iCUE would take the hubs from
  the keeper.
- **Who holds the screen open: most likely Windows itself. Guessed.** The
  screen calls itself a consumer control, and Windows has a service that
  opens every device of that kind to hear volume and media keys: the "Human
  Interface Device Service" (`hidserv`), whose own file (`hidserv.inf`) is
  the one Windows put on the screen's child. It is running (seen; it starts
  on demand). When this was seen the keeper opened only the hubs. Naming
  the holder for certain needs administrator rights, and has not been
  done.
- So a program of ours does not have the screen to itself: it shares it
  with whatever holds it.

## What iCUE offered for it

**What iCUE's own files say of the screen** (read in a copy of iCUE's
settings):

- iCUE lists the screen as "iCUE LINK LCD Cap for LINK coolers".
- A profile gives the cooler a screen effect at 30 frames a second. The
  sensor read-outs found there: "DualBar", fed by two temperatures (one the
  processor's, by its name `TemperaturePackage`), and one fed by the
  cooler's own "Coolant Temp". "ConcentricFill" is another kind of read-out
  in iCUE's files.
- Each profile carries six pictures of iCUE's own for the screen:
  `black_image.png`, `logo_01.png` to `logo_03.png`, and two moving ones,
  `logo_04.gif` and `logo_05.gif`.
- Each profile also has a place for a list of screens ("ScreenGalleries").
- **What the screen does with no program, by iCUE's own files**: the
  profiles iCUE keeps for the devices themselves (its "hardware" profiles)
  name the screen's effect "HardwareDefault". With no picture stored in the
  device and nothing driving it, the screen falls back to its own default:
  the liquid's temperature ("What it shows by itself", below).

**What Corsair says iCUE offers** (told; Corsair's page "How to use Gallery
Screens List in iCUE", and its press text for this cooler as TechPowerUp and
KitGuru print it):

- temperatures and loads of the PC's parts, as read-outs
- a picture of the owner's
- a GIF, the owner's or one picked from GIPHY inside iCUE
- a YouTube video
- a list of such screens that turns by itself, each with its own time: 30
  seconds unless set, one second at the least
- the screen: 2.1 inches, 480 by 480, 30 pictures a second

Not found on Corsair's pages: which kinds of file it takes, or any limit of
size or length.

## Can a program that is not iCUE put its own picture there?

**Yes: "Our pictures, tried", below**, which also has the pictures a
second. What follows here was read and told.

- **iCUE drew the pictures on the PC.** It ran a helper for exactly that,
  `QmlRenderer.exe` ([baseline.md](baseline.md), "The crashing helper"), and
  its effects are set in frames a second. So the device shows what it is
  sent, picture by picture, and is not a player that is handed a file.
- **An open program already does it on this device** (told; read in its
  source on GitHub, `jurkovic-nikola/OpenLinkHub`, `src/devices/lcd/lcd.go`):
  OpenLinkHub, for Linux, names `1b1c:0c4e` "iCUE LINK AIO LCD", opens its
  HID interface 0, and makes 480 by 480 JPEG pictures for it out of JPEG,
  BMP, WebP and GIF files, a GIF as a run of pictures each with its own
  time. How the pictures are cut into packets is in another of its files,
  which was not read here.
- So **not only iCUE's presets**: by those two, our own picture and a film
  as a run of pictures are possible.

## What it shows by itself

**The liquid's temperature**, when nothing drives it (told).

- That is what the screen does **by itself**: it was told of a time when
  nothing of ours or anyone's sent to the screen.
- It fits iCUE's own files, which name the device's stored effect
  "HardwareDefault" ("What iCUE offered for it", above): the screen left on
  its default, and the default is the liquid's temperature.
- The screen has that temperature without any program on the PC handing it
  over. Where it takes it from has not been looked into; the cooler's own
  link is a guess.
- Not known: whether the number on it moves as the liquid warms.

## Our pictures, tried

Our own pictures go to the screen from `orchestratorgb/devices/coolerscreen.py`;
[tools/windows/screen_try.py](../../tools/windows/screen_try.py) tries it,
with a person looking at the cooler:

```
.venv\Scripts\python.exe tools\windows\screen_try.py
```

`Screen()` opens the device shared, as the look above does; the pictures and
the two kinds of report go out as the file has them. The tool shows three
stills, each standing 6 seconds, then a light going round for 15 seconds as
fast as the screen takes pictures, and then lets the screen go. Seen: the
stills show whole and the right way up, the light goes round smoothly, and
the screen goes back to the liquid's temperature.

- **A still of 23 to 25 kB goes over in 9 to 10 ms**, 23 to 25 reports of
  1,024 bytes.
- **The screen takes 29.9 pictures a second and no more.** The tool sent
  the turning light's pictures (about 8 kB each) with no wait of its own,
  and the screen held it to that: 450 pictures in 15.1 s. It is the "30
  pictures a second" of Corsair's own text (above).
- **Let go, it goes back to its own picture by itself**: the liquid's
  temperature. That is with the three reports the file sends on letting go.
  A program that stops sending and does not let go: "In the keeper", below.
- **Windows' holding it open as well gets in nobody's way** ("iCUE, and who
  holds the screen", above): every report is taken.

### What is still not known

- Whether 30 pictures a second for hours, beside the lights, stays as free
  of cost as 15 seconds of it.
- Dimming the screen and turning the picture were not tried: the tool sets
  the brightness only once, to full, as it lets go, and the pictures stand
  the right way up as they are.

## In the keeper

**The screen shows the picture of the theme that plays, by itself, whenever
the keeper follows the master**, and is let go when it does not.
[keeper.md](keeper.md), "The graphics card and the cooler's screen follow
the master", has all of it. What bears on the screen:

- **A picture does not stay on it.** Sent once and nothing after, it was
  gone three minutes later, and the screen showed the liquid's temperature;
  a picture stands for six seconds until the next comes. So the screen keeps
  a picture for at least six seconds and for less than three minutes, and
  goes back to its own by itself, with nothing sent to let it go. How long
  exactly was not looked for.
- **So the keeper sends the picture again every two seconds.** With that the
  picture stands on the screen and stands still, without flicker (seen).
  That is 31 pictures a minute, each of about 19 kB.
- **It follows the theme**, changing with the fans and the card (seen, with
  the theme changed at the master four times in five seconds).
- Its brightness is the master's (`coolerscreen.brightness`, in percent),
  sent when it changed and no oftener than four times a second. A dimmed
  screen has not been seen.
- Let go when the keeper stops following (its log: "the cooler's screen is
  let go as the master is no longer followed").
- The still pictures are the three `orchestratorgb/themes/<theme>/cooler_still.jpg`, one for each
  theme.

## Its moving pictures

**The screen plays a moving picture for each theme**, frame by frame by the
show time, so that it is at the same frame as any other screen that plays
it. The frames are in `orchestratorgb/themes/<theme>/cooler_pictures/`; the keeper shows the
one the show time names and looks twice a frame. [keeper.md](keeper.md),
"The three themes' own looks in the keeper", has the whole of it. What bears on
the screen:

- **Every frame is sent**: loops of 10, 12 and 20 frames a second, of 17.8
  to 23.6 kB a frame (18 to 24 reports; 382 kB a second at 20 frames of
  19.1 kB), went whole, the pictures sent in a minute each loop's own rate
  times sixty, five minutes a theme. Nothing was refused (measured).
- With the theme changed often, several times a second, the screen shows
  each one's moving picture and is never left alone (the keeper's log).

## The three themes' pictures, measured

The screen's moving pictures are ember's 450 frames at 20 a second, beads'
398 at 15 and firefly's 263 at 10; the keeper's log names each as it shows
it ("it moves, 450 frames at 20 a second"). Each theme picks its own frames:
the pictures sent a minute are not a plain loop's, and are what each picker
names (measured; worked out).

**How much goes to the screen.** The keeper counts pictures, not bytes. By
the pictures' own sizes and the frames each picker names (worked out for
five minutes of show time, 60 looks a second, no hub and no screen touched):

| | Pictures | A picture | Sent a minute, worked out | kB a second over five minutes | In the busiest second |
| --- | --- | --- | --- | --- | --- |
| Ember | 450 at 20 a second | 8.8 to 18.3 kB, 16.7 in the middle | 1,141 to 1,161 | 325 | 362 kB |
| Beads | 398 at 15 | 13.4 to 25.0 kB, 18.8 | 762 to 831 | 270 | 364 kB |
| Firefly | 263 at 10 | 24.3 to 32.2 kB, 29.7 | 201 to 314 | 133 | 318 kB |

- **The pickers are at work**: a plain loop would send 1,200, 900 and 600
  pictures a minute. Of ember's changes of picture one in ten goes
  somewhere other than the loop's next frame, of beads' one in thirty, of
  firefly's more than one in three.
- **At these sizes the fans' rates and the lateness of a frame do not move
  at all** (measured on one PC, with the screen on the same USB hub as two
  LINK hubs). Finer frames, above 364 kB in a second, have not been tried;
  the measuring of the screen alone ("Our pictures, tried") is what there is
  of that.
