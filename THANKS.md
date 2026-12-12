# Thanks

This project stands on work other people gave away. This page is where that is
said, once and in full. Everywhere else, the code and the docs describe what
things do in this project's own words.

## The work this project is built on

**[OpenLinkHub](https://github.com/jurkovic-nikola/OpenLinkHub)** by Nikola
Jurković (GPL-3.0-or-later). The Linux driver for Corsair's iCUE LINK hubs and a
long list of other Corsair devices. This project's hub service, the program that
talked to the fan hub, the mouse and the mouse pad until our own drivers for
them were written, was OpenLinkHub 0.9.0 with our
frame pacing and Time Warp built into it.
Its source is also where we learned how the keyboard and the headset stand are
spoken to, the order of the fans' lights and how the power supply reports.
How the mouse pad is spoken to ([orchestratorgb/devices/mm700.py](orchestratorgb/devices/mm700.py)) was learned
there as well: which of its interfaces takes the lighting commands, the five
reports, the order of its three lights within a frame and how often it is told
that the PC is still there. So was how the mouse is spoken to
([orchestratorgb/devices/nightsword.py](orchestratorgb/devices/nightsword.py)): which of its interfaces takes
the lighting commands, the report that puts it in the mode it is lit in and the
one that takes it out, the report for its colours and the mouse's own number
for each light, and the report that sets a DPI step. And so was what that
program does for the mouse besides its lights: it acts on the mouse's DPI and
sniper buttons, which this project does not.
How the LT100 light towers are spoken to
([orchestratorgb/devices/lt100.py](orchestratorgb/devices/lt100.py)) was learned there too: their
controller's one interface, the report that puts the lights in the PC's hands and the
one that hands them back, the colour reports and the one that shows them, how many
lights a tower has and how many the controller holds.
The list of every device this project knows by name and has not added yet
([orchestratorgb/devices/known.py](orchestratorgb/devices/known.py)) was read from that same source: its table
of product ids, its rule file, what each of its wireless receivers hands on,
and its page of supported devices for some of the names. Each row names the
folder there that speaks to the device, so that whoever adds one knows where
to read ([docs/ADDING.md](docs/ADDING.md)).
Our own file for the hubs ([orchestratorgb/devices/linkhub.py](orchestratorgb/devices/linkhub.py)), begun on
Windows, is written from what its hub driver shows: a packet's layout,
the commands, the table of what can be plugged in and its lights, and the
speeds a fan and a pump are never set under. That file drives the twelve
fans' hub too, and what it needed for it was read in the same
driver: the two places a power supply behind a hub is asked for its volts and
its amps, that those questions are put to the supply and not to the hub, how
often the hub is asked for its readings, and that a frame's lights go to the
hub in the order of its channels. How a liquid cooler's round
screen takes its pictures ([orchestratorgb/devices/coolerscreen.py](orchestratorgb/devices/coolerscreen.py))
was learned there too.
Every fan that lights up here does so because of it.

**[OpenRGB](https://openrgb.org)** by Adam Honse and its contributors
(GPL-2.0-or-later). This project does not run OpenRGB. Its source is where we
learned how the motherboard's light controller is spoken to (jackun's and
megadjc's work), which the case strip's driver rests on, and how the memory
sticks are given their addresses and asked their names. How the Gigabyte
AORUS Radeon RX 9070 XT ELITE's lights
are spoken to ([orchestratorgb/devices/cardlights.py](orchestratorgb/devices/cardlights.py)) was learned
there as well: the words its light controller takes, where on the card it
answers, and the way to the card's own line through its maker's library.
So was how the MSI MAG B550 TOMAHAWK MAX WIFI's own light is spoken to
([orchestratorgb/devices/boardlight.py](orchestratorgb/devices/boardlight.py)): the shape of its page of
settings, the byte that must stay 0 so nothing is saved into the board, and
the warning that a page of the wrong length can harm such a controller.

**[ckb-next](https://github.com/ckb-next/ckb-next)** by its contributors, grown
from MSC's ckb (GPL-2.0). The open driver for Corsair's older keyboards and mice.
This project does not run it and has no code of it. Its source is where we read
what the mode a NIGHTSWORD mouse is lit in from the PC hands over to the PC, the
mouse's DPI and sniper buttons, and that the family has a lighting mode apart
from it ([docs/HARDWARE.md](docs/HARDWARE.md), "The mouse, lit by the app
itself").

**[three.js](https://threejs.org)** by its authors (MIT). The 3D view of the PC
and the desk is drawn with it. Version 0.180.0 is kept in
[orchestratorgb/page/vendor/three](orchestratorgb/page/vendor/three) with its licence. Those are the only
files in this repository that were not written for this project.

**[node-elgato-stream-deck](https://github.com/Julusian/node-elgato-stream-deck)**
by Julian Waller (MIT). Where we learned how the keyboard's built-in Stream Deck
takes its pictures and dial lights and reports its keys and dials.

**[Wayland](https://wayland.freedesktop.org)** and the authors of its protocols.
The screen saver speaks to the desktop in them.

**[GNOME](https://www.gnome.org)**: Mutter and GNOME Shell, the desktop the screen
saver is written for. How a window asks it for the keyboard, how it puts that question to its
owner and under what name it keeps the answer was read in its own code, and the
trial of the screen saver's hold ([tools/hold_trial.py](tools/hold_trial.py)) runs
on a hidden copy of it, typed on through its remote-desktop door.

**[Linux](https://docs.kernel.org/hid/hidraw.html)** and the people who wrote
its page on raw HID nodes. What the Linux way to a hub
([orchestratorgb/devices/linkhub.py](orchestratorgb/devices/linkhub.py), `LinuxDoor`) puts in front of a write
and expects of a read was read there.

**[Pillow](https://python-pillow.org)**. It draws every picture on the deck, and
is the one Python package the app needs beyond Python itself.

## Published methods the pictures use

Ideas their authors published for anyone to use, written out again here:

- Oklab, Björn Ottosson's colour space, for every blend that has to stay vivid.
- The PCG hashes (Melissa O'Neill's generator, in the forms Mark Jarzynski and
  Marc Olano published for graphics cards), for the shaders' random numbers.
- Ken Perlin's gradient noise and simplex noise.
- Tanner Helland's fit for the colour of a glowing body at a temperature.
- Inigo Quilez's distance functions and smooth minimum.

## Published methods the beat uses

- Telling the time across a network from the least delayed of the last few
  readings, as David Mills's Network Time Protocol does with its clock
  filter. No code of it is here; the idea is.
- The Secure Remote Password protocol (SRP-6a) of Tom Wu, as RFC 5054 by
  David Taylor, Tom Wu, Nikos Mavrogiannopoulos and Trevor Perrin gives it:
  how two PCs agree on the beat's key from a PIN of six digits
  ([orchestratorgb/link/pair.py](orchestratorgb/link/pair.py)), written out from the RFC and checked
  against its test vectors.

## Licence

This project's own work is Copyright (C) 2026 Buffalo Semi Group, LLC.

OpenLinkHub and OpenRGB ask that work built on theirs is shared on the same
terms. So this whole project is free software under the GNU General Public
License, version 3 or (at your option) any later version: see
[LICENSE](LICENSE). It comes with no warranty. three.js keeps its own MIT licence,
beside its files.

## Not a product of the companies named

This is an independent project. It is not made, endorsed or supported by
Corsair, Elgato, Gigabyte, MSI, G.Skill, LG, AMD, ASUS, PowerColor, Nabu Casa
or anyone else whose hardware it drives or draws; their names and marks are
their own.
