# Hardware adapter boundaries

The application's supported lighting outputs are the fans and coolers on the PC's
own iCUE LINK hubs (twelve fans on one hub as the kept themes' stage), fans chained
on the second plug of the board's light chip, the GALLEON keyboard and Stream Deck,
the NIGHTSWORD RGB mouse, the MM700 RGB mousepad, the ST100 RGB headset stand, the
LT100 light towers, the case ARGB strip, the motherboard's own three light sections and
two ENE RAM sticks.
Kernel telemetry also covers the CPU, GPUs, RAM, storage and other hwmon devices.

## Ownership and timing

**The app is the LINK hub's one writer** (the part `twelve-fans`). The app's keeper
(`orchestratorgb/engine/keeper.py`, "The engine's picture") takes the hub through the app's own hub
file (`orchestratorgb/devices/linkhub.py`), on one thread: it sends the engine's frames, sets each
fan's speed from the settings (never under 20 %), asks the hub's speeds and
temperatures and the power supply's volts and amps once a second, sets Time Warp,
and hands the hub back when the app stops. It opens nothing while another program
holds the hub: a hub service that runs or is set to start is found before any node
is opened (`linkhub.LinuxDoor.held`), the app then lights no fan, says so in its
log and in each fan's `reason`, and never stops that service itself.

The mouse and the mouse pad each have a driver of the app's own ("The mouse, lit by
the app itself" and "The mousepad, lit by the app itself", below), and the app leaves
both alone while a hub service runs or is set to start. Where that program, the hub
service (OpenLinkHub), is installed on a PC it is the system service
`OpenLinkHub.service`, with its files in `/opt/OpenLinkHub`. The OpenRGB program
itself is not used by this project, and it must never run beside the app: the app is
the only writer of the RAM sticks and the case strip, and a second one makes the
lights fight. If they ever strobe, look for it first (`pgrep -a openrgb`).
OpenRGB's package also brings a rule file of its own
(`/usr/lib/udev/rules.d/60-openrgb.rules`) which hands whoever is signed in at the PC
every interface of the mouse, the mousepad, the headset stand and the fans' hub, the
mouse's own movement and buttons among them. The app opens none of what it has no
line for; its own rule names the mouse's and the pad's other interface as root's
alone.
The engine's frames go to the hub only when what the hub lists is the twelve fans the
themes were written for, channel for channel (`stage.Stage.fits`); a hub that lists
anything else is kept with the keeper's still colour and asked again every ten
seconds. Device absence is retried; API data becomes unavailable.

Time Warp (the fans' frozen-blade look) is a switch in each fan, not a pattern the
app sends: the fan's own controller flashes its LEDs in step with its blades. The
hub is told per fan a mode (off, frozen, turning either way), a speed and
single or double blades (`linkhub.Hub.set_warp`). A scene asks for it per fan in
`frame.warp` (`orchestratorgb/engine/timewarp.py`); the keeper sets only the fans that changed,
behind the frame that asked them, never for a fan
the owner has set to a color of their own or one a theme switch is still fading, and
takes every fan out of it when the app stops. Seen on real fans at about 1,000 RPM,
streaming at 95 FPS:

- frozen works on QX fans and on an LX fan (seen through the glass; from the
  front of the case that fan still seemed to move); both turning modes work; double
  blades look wispy, not crisp;
- the light of a fan in Time Warp must not change at all. Still light looks
  perfect. A flicker such as ember's is rough, and even a slow breath or a slow
  color drift is a violent strobe; one jump of brightness flashes at the jump. So
  every LED of such a fan is sent the same numbers until it is let go
  (`tests/warp_check.py` holds every theme to it);
- a fan that is not named in a request keeps what it had;
- one change of a frozen fan's colors, once a second, makes it flash quickly
  bright and then lock again. So a frozen fan can show any still picture, each LED
  its own color, but the picture cannot move;
- a fan in Time Warp looks about a fifth as bright as a normal one (one at full
  numbers matched a normal fan at 22 %). Fan speed, double blades
  and the speed setting do not change that, and the hub's firmware (4.1.656) passes
  a fan only mode, speed and blades. The engine sends a fan the hub holds in Time
  Warp up to five times the numbers where the 0-255 range has room
  (`engine.warp_boost`), and keeps its numbers fixed while the brightness knob
  turns (`engine.warp_still`).

No theme uses it. [TIMEWARP.md](TIMEWARP.md) has everything found, for when a theme
wants it.

Measured: the hub answers a change after about 25 ms plus 21 ms for
each fan in the request (one fan 45 ms, all twelve 270 ms) and no fan gets a new
color meanwhile. Untested: the speed above which Corsair says the effect stops
(about 2,000 RPM), and whether the hub keeps the setting by itself when it is
handed back (the keeper takes every fan out as it takes the hub, and the engine's
asks are set again behind its frames).

The hub itself takes a frame in about 5 ms (2 packets, 2.0 ms each, measured
passively). The engine runs the fans at 95 FPS and the keeper sends the newest
frame: one the hub was not ready for is replaced by the next, and none queues.
(A PC with lights of the engine's and none of the twelve fans runs 36 FPS.) What
follows was measured through the hub service, while that program held the hub;
through the app's own hub file a real hub took 91.7 frames a second flat out. The
hub itself answers the next frame's first packet 8 ms after finishing one, so it
takes at most ~100 frames a second (asking 100 loses ~6%, 95 loses none). Fan-speed
and PSU readings stay healthy at that rate. Checked again by listening: at 95 asked
the hub acknowledged 89.3 frames a second, 10.00 ms from frame to frame (2.00 ms for
the second packet, 8.01 until the next frame's first packet is answered; 4.00 at the
least, after a hold); asked for 110, still 89.8 a second and 10.00 ms. So asking for
more gains nothing. Not known: whether 2 of those 10 ms were the hub service's own
wait.
The once-a-second readings (the speeds, the temperatures, the power supply's volts and
amps: sixteen questions) go one question behind a frame, so no frame waits for more
than one. Keyboard, deck, mouse, mousepad, headset stand and light towers have separate
latest-frame workers; LCD updates at 18 Hz. The deck's two dial rings have a worker of
their own at 30 Hz (`RING_HZ`): each ring pixel is a feature write the deck drops when
they come back-to-back, so they go 3 ms apart and all eight take about 27 ms, and one
pixel a frame is re-sent unchanged in case one was dropped. Key colours are feature
writes too, sent as they change on the deck's frame worker, so they can land right after
a ring pixel. Spacing every feature write 3 ms apart was measured (`tools/synctest`,
ember's rings and six keys changing): the rings fell from 30 to 25
passes a second. So instead a theme's `render_deck` should paint its keys through
`anims.KeyPainter`, at most 2 keys a frame and 60 a second, and a theme switch fades
them through one too (120 a second for its second or so). Ember, beads and firefly do;
the other scenes' keys are the palette wash (`default_deck`), which is not limited. With
the three themes' keys the deck still sent the rings 30 passes a second and the screen
18 (`tools/synctest` with a fake stand and pad), about 45 key writes a
second with the heal. Every 0.1 s one key colour
that did not change is re-sent, in turn, in case the deck dropped it. Each ring has four LEDs
under a diffused collar; seen from the seat, pixels 0–3 of each ring are top, left,
bottom and right (seen by eye on both rings of one deck). A full turn of a knob
is 40 rotation steps, clockwise positive (measured).

The mouse (1b1c:1b5c) has four LEDs (front, scroll wheel, palm logo, back; seen by
eye on one mouse). The app lights it itself ("The mouse, lit by the app itself",
below): it takes every second fan frame, 47.5 a second (`engine.mouse_every`; on a PC
with no fans, every frame).

The ST100 RGB headset stand (LED driver 1b1c:0a34, behind the stand's own USB hub)
is the app's: it writes the stand's hidraw node
directly (`st100.py`), software
mode on open, nine RGB colours per 64-byte report, and on exit
or in `onboard` mode the stand's own hardware lighting. A write
takes 8 ms (the endpoint is polled every 8 ms), so the stand takes every fan frame
up to 125 a second. The app re-sends software mode every 5 s, in case something
else puts the stand back in hardware mode. Its LED order (facing the logo: back,
back-right, right over the side USB-A port, front-right, the logo, front,
front-left, left, back-left) was seen by eye one LED at a time, on one stand.

The app owns its process lock: starting a competing app is refused; scenes change
through the API. Existing PSU power consumers keep the same atomic JSON path.

No part of the project asks a hub service anything.

### The mousepad, lit by the app itself

The MM700 RGB mousepad (1b1c:1bc9, the Extended 3XL; a mouse can plug into its USB
hub) has three LEDs, seen by eye one at a time on one pad: the long run of the light
edge (from the hub box along the back, round the left end and along the front), the
short right end (brightest at the front-right corner) and the logo on the hub box. The
app has a driver of its own (`mm700.py`), as for the keyboard and the headset stand:

- It opens the pad's USB interface 1, the one that takes commands, and no other, for
  writing alone: it never reads the pad, and its handle cannot. It sets nothing but
  the lights and saves nothing into the pad.
- Five reports of 65 bytes, each the report number 0, then `08` and a command:
  `01 03 00 02` (lit from the PC from here on), `0d 00 01` (its lights opened for
  writing), `06 00`, the count of 9 in four bytes, then every red, every green and
  every blue (a frame; within each colour the lights stand in the order above), `12`
  (still here, every 15 s) and `01 03 00 01` (back to the pad's own lighting). The pad
  answers each report and nobody reads the answer, so two reports are never sent back
  to back.
- The colours are the engine's, byte for byte, for the three lights
  (`tools/verify/regress.py`, surface `engine`, holds old against new). The rate is
  40 frames a second on the app's own clock (`PAD_HZ`). Nothing faster has been
  tried on it.
- The app's stop and `onboard` put the pad back on its own lighting. A pad that is
  pulled, or a write that fails, is dropped without another byte and taken again when
  it is back (looked for every 5 s). Before every report the pad's plug-in is looked
  at in `/sys`, and a node is opened only if it describes itself as a maker's own
  page and is still the one `/sys` described once it is open.
- It refuses rather than fights: while a hub service runs on the PC or is set to
  start with it, or another program has the node open for writing, nothing of the pad
  is opened and the light's reason says who holds it. Where a hub service stands, the
  pad shows what that program gives it, not the theme.
- `python3 -m orchestratorgb.devices.mm700` says what the PC says of the pad and whether the app
  would light it, and opens nothing; `python3 -m orchestratorgb.devices.mm700 show 255,0,0 0,0,0 0,0,0`
  lights the three in those colours for ten seconds and hands the pad back.

The driver is proven on a made-up pad (`tests/test_mm700.py`; the whole app on one in
`tools/verify/e2e.py`), and its commands are the ones the hub service sent a real pad.
Seen on a real pad: both of its interfaces describe themselves as a maker's own page
(they start `06 42 ff 09 02` and `06 42 ff 09 01`); interface 1 is the one written.
Plugged in again, the pad was taken by the app three seconds later, and a mouse plugged
through it was the app's again two seconds after that. The pad plays the theme, and
three plain colours set through the API show red on the long edge, green on the right
end and blue on the logo. From the taking on no write was refused and the pad stayed
lit, so the pad takes its two first reports 50 ms apart with nobody reading the answer,
and the keep-alive holds it. Still not known: what the pad does when the keep-alive
stops (an app that is killed outright); what the button on its hub box does while the
PC lights it (no program has ever handled it: the hub service read nothing of the pad
but the answers to its own commands); and the hand-back, for `onboard` and when the app
stops, which nobody has watched on a real pad.

What a first real try of the mousepad must see (on a real pad, 2 has been seen by the
API's way, 5 and the first and third of 6 have been seen, and 1, 3, 4, 7 and the rest
of 6 are open):

1. `python3 -m orchestratorgb.devices.mm700` names the lighting interface, says how both interfaces
   start, and ends "The app would light it." If it says the user may not open the
   node, the rule file has to be installed first (below, "Host provisioning").
2. `python3 -m orchestratorgb.devices.mm700 show 255,0,0 0,0,0 0,0,0`: only the long edge run is red,
   the right end and the logo are dark. Then `show 0,0,0 0,255,0 0,0,0`: only the
   right end, green. Then `show 0,0,0 0,0,0 0,0,255`: only the logo, blue. The owner
   says where each is.
3. As each of those ends, and on Ctrl-C in the middle of one: the pad goes back to its
   own lighting.
4. The button on the pad's hub box, pressed while a `show` runs and again after it:
   what it does each time is written down.
5. The mouse, plugged into the pad's hub, moves, clicks and scrolls throughout.
6. With the app running: the pad plays the theme with the rest; `onboard` for
   `mousepad` puts it on its own lighting and `scene` takes it back; the pad's plug
   pulled and put back, it is lit again within about ten seconds; the app stopped,
   the pad is on its own lighting.
7. `show` for a minute (`--seconds 60`): the colours stand the whole minute (the
   keep-alive's first turn comes after 15 s).

### The mouse, lit by the app itself

The NIGHTSWORD RGB mouse (1b1c:1b5c, firmware 3.41) has four LEDs, seen by eye on one
mouse: the front, the scroll wheel, the palm logo and the back. The app has a driver of
its own (`nightsword.py`), as for the mousepad:

- The mouse is two USB interfaces, read in `/sys`, nothing opened. Interface 0 is
  the one the PC takes its movement, buttons and wheel from; it also describes media
  keys, a keyboard (the mouse can send keys) and three pages of
  the maker's own. Interface 1 is a maker's own page of 64 bytes each way: it takes the
  commands, the lights among them. **The app opens interface 1 alone, for writing
  alone.** It never opens interface 0, never reads the mouse (its handle cannot), sets
  no DPI step, no button and no key, and saves nothing into the mouse.
- Three reports of 65 bytes, each the report number 0, then `07` and a command:
  `04 02` (lit from the PC from here on); `22 04 01` and then the four lights, each as
  the mouse's own number for it and its red, green and blue, in the order front 1,
  logo 2, wheel 4, back 6 (a frame); and `04 01` (back to the mouse's own lighting).
  The mouse's light number 3 is its DPI lamp, and the app never sets it.
- **What that costs.** The mode the mouse is lit in from the PC (`07 04 02`) takes its
  DPI up, DPI down and sniper buttons out of the mouse's own hands: a program on the PC
  is then meant to act on them. The hub service did. It opened interface 0 as well,
  read every report the mouse sends there, and on those buttons told the mouse which
  DPI step to use (`07 13 02 00` and the step). It also wrote the three DPI steps, the
  sniper step and the DPI lamp's colour into the mouse at every start, and told it
  which buttons it wanted reported. For this family of mice that command is the one
  that takes the DPI and sniper buttons from the mouse's own control and hands them to
  the PC ([THANKS.md](../THANKS.md) has where that was read). The app reads no button,
  so while it lights the mouse those three buttons do nothing and the DPI stays at the
  step it had. The left, right, middle, back and forward buttons, the wheel and the
  movement are the PC's as ever.
- So by default, while the app lights the mouse, its DPI up, DPI down and sniper
  buttons rest, and a person's own agent may set DPI handling up later ("For a
  person's agent who wants the DPI buttons", below).
- The colours are the engine's, for the four lights (`tools/verify/regress.py`,
  surface `engine`, holds old against new by what each light is given). The rate is
  every second fan frame, 47.5 a second at the fans' 95 (`engine.mouse_every`).
- The app's stop and `onboard` put the mouse back in its own mode: its own stored
  lighting, its buttons its own again, and the DPI steps stored in the mouse, which
  are not the ones the hub service wrote at each start. A mouse that is pulled, or a
  write that fails, is dropped without another byte and taken again when it is back
  (looked for every 5 s). Before every report the mouse's plug-in is looked at in
  `/sys`, and a node is opened only if it describes itself as a maker's own page and
  is still the one `/sys` described once it is open.
- It refuses rather than fights: while a hub service runs on the PC or is set to
  start with it, or another program has the node open for writing, nothing of the
  mouse is opened and the light's reason says who holds it. The node is locked while
  the app holds it.
- `python3 -m orchestratorgb.devices.nightsword` says what the PC says of the mouse and whether the
  app would light it, and opens nothing; `python3 -m orchestratorgb.devices.nightsword show 255,0,0
  0,255,0 0,0,255 255,255,255` lights the front, the wheel, the logo and the back in
  those colours for ten seconds and hands the mouse back.

Seen on a real mouse: it took a test picture from this driver for ten minutes, then was
handed back, with no write refused; lit by the app it plays the theme and still moves,
clicks and scrolls as normal; with red on the front, green on the wheel, blue on the
logo and white on the back set through the API, each colour is on the right light.
Nobody has pressed its DPI or sniper buttons in that mode, or looked at its DPI lamp,
and the hand-back has not been watched.

The driver is proven on a made-up mouse (`tests/test_nightsword.py`; the whole app on
one in `tools/verify/e2e.py`). Read and not seen: what the DPI buttons, the sniper
button and the DPI lamp do in that mode with no program acting on them; that the DPI
stays at the step it had; and whether the mouse takes a frame 50 ms after `07 04 02`
with nobody reading its answer. Nothing hands the mouse back when the app is killed
outright: it then stays in the PC's mode, its last colours standing and those three
buttons resting, until the app is started and stopped, a `show` is run, or the mouse is
plugged again; that too is read, not seen. Whether the mouse takes colours without that
mode is not known either: nothing read does it, and the family has a command of its own
for who lights a device (`07 05`), which nobody has tried on this mouse.

What a first real try of the mouse must see, with no hub service running or set to
start, and the owner watching:

1. `python3 -m orchestratorgb.devices.nightsword` names the lighting interface (interface 1), says how
   both interfaces start (interface 0 as a mouse does, `05 01 09 02`), says "The app
   never opens it" of interface 0, and ends "The app would light it." If it says the
   user may not open the node, the app's user needs a rule for it first (below, "Host
   provisioning").
2. `python3 -m orchestratorgb.devices.nightsword show 255,0,0 0,255,0 0,0,255 255,255,255`: the front
   is red, the wheel green, the logo blue, the back white. The owner says where each
   is.
3. While it shows: the mouse moves; left, right, middle, back and forward click; the
   wheel scrolls. Then DPI up, DPI down and the sniper button: what each does, and
   what the DPI lamp shows, is written down. Nothing is what is expected of the three.
4. As the show ends, and on Ctrl-C in the middle of one: the mouse goes back to its
   own lighting, and its DPI buttons and sniper button work again, by the steps
   stored in the mouse.
5. With the app running: the mouse plays the theme with the rest; `onboard` for
   `mouse` puts it on its own lighting with its buttons its own, and `scene` takes it
   back; the mouse's plug pulled and put back, it is lit again within about ten
   seconds; the app stopped, the mouse is on its own lighting.
6. `show` for a minute (`--seconds 60`): the colours stand the whole minute. The
   driver sends no keep-alive, and this is what shows whether the mouse wants one.

#### For a person's agent who wants the DPI buttons

The app does not do this and will not: it reads no button (AGENTS.md, "Lights and
cooling, never keys"). What is known, for whoever sets it up on their own PC:

- With `onboard` chosen for `mouse` the app leaves the mouse alone: its lights are its
  own stored ones, and every button works as the mouse has it stored. That needs no
  program at all.
- To have the theme on the mouse and the DPI buttons too, something on the PC has to
  act on those buttons, because in that mode the mouse hands them over. Acting on them
  means **a program that reads the mouse's input interface** (interface 0), where
  every movement and click of the mouse arrives as well. The app itself never opens
  that interface. Such a program stands beside the app, as the number pad's typist
  does, and who may run it is for the person to decide.
- What it would write is one report to interface 1: `07 13 02 00` and a step number
  sets the DPI step. That is read, not tried by the project; the hub service did it.
- What the hub service did besides: at every start it wrote the three DPI steps, the
  sniper step and the DPI lamp's colour into the mouse and told it which buttons to
  report. The steps stored in the mouse are the ones it uses in its own mode.

### The light towers, lit by the app itself

The iCUE LT100 Smart Lighting Towers starter kit (1b1c:0c23) is one controller and two
towers, 27 lights a tower: the band round its foot as one light, then 26 up the post,
one LED each, from the bottom up; the first tower's 27 first. The app has a driver of its
own (`lt100.py`, the part `lt100-starter-kit`, the light `light-towers`):

- It opens the controller's one interface, 0, for writing alone, and sets nothing but the
  lights: no effect, no brightness, nothing saved into the kit.
- A frame is eleven reports of 65 bytes: `38 00 02` (lit from the PC), nine colour
  reports for the 108 lights the controller holds (the kit's 54, the rest dark), and
  `33 ff` (shown). Writing one takes about 22 ms (measured on one PC), so the engine
  sends the towers 30 frames a second on their own clock (`TOWERS_HZ`).
- The app's stop and `onboard` put the towers back on their own lighting (`38 00 01`,
  `33 ff`). Where another program holds the controller or will, the app leaves it alone
  and says why.
- The Ember trial draws two rising plumes against the wall, with a separate
  glow at the foot of each tower.
- A scene without `render_towers` (docs/ADDING.md, step 11), including
  Beads, gets a slow wash in its own colours
  (`default_towers` in `orchestratorgb/engine/engine.py`).

## Device constraints

- Monitor and graphics cards: the LG 39GX950B is 5120 × 2160, 165 Hz, HDR; its own
  data gives a peak of 604 nits and a frame average of 336. `/dev/dri/cardN`
  numbers change between boots: name a card by PCI address. Over HDMI, on one
  system, this monitor only reached 3440 × 1440 at 85 Hz: use DisplayPort. The
  screen saver draws on the card the desktop draws on (it asks the compositor
  which), and so do its off-screen tools: the other cards are left alone. A job
  that keeps a card busy for more than about two seconds makes the driver reset it
  (seen once).
- The monitor asleep: it drops off its socket (`status` reads `disconnected`, and the
  compositor offers no output at all) and its control channel goes dead with it.
  Nothing the PC sends wakes it then (tried: the desktop's power mode off and on, a
  re-read of the screens, DDC on both of its buses). The desktop's own power mode
  reads "on" again once the monitor has dropped off, so the monitor is lit only when
  it is on a socket AND the power mode is on. After an off through the power mode
  the monitor stays on its socket for a while (still there 30 s later), and mouse
  and keyboard do not turn the mode back on: it stayed off through half a minute of
  input. In a log of one wake a key or mouse touch did not wake it, and it came back
  on its socket after seven minutes without any input: woken from its own side, by
  what is not known.
- GALLEON keyboard: **146 protocol slots, 440 bytes of colour at most**. Firmware
  2.3.88 wants three bytes `00 01 00` in front of every command where firmware 1
  had `08`, answers two bytes further along, and starts with a login; it ignores
  the old form entirely. `galleon.py` speaks the new form. On firmware 2.3.88 the
  keyboard acknowledges the login, software mode, a 426-byte colour frame in about
  6 ms and a whole 440-byte frame, and goes back to its stored lighting on request.
  Nothing longer than 440 bytes has been tried on
  this firmware: on firmware 1, frames of 492 bytes and more hung the keyboard
  (typing included) until it was unplugged, so the driver and the API both
  refuse more.
- GALLEON top light bar: seven blocks at slots 139 to 145, left to right across
  the keyboard's whole width, each glowing into its neighbours over the
  boundary. Seen in photos of test frames: red, green, yellow, pink, white, red,
  green sent show in that order from the Esc end to the Pause end, in seven even
  stretches, with none of it left on the stored lighting, the last reaching the
  bar's right tip. The bar's pattern thins out toward the CORSAIR logo in the
  middle, so the middle stretch shows little but the logo. The logo is the middle
  block's, slot 142, and it has no light of its own: with every slot sent black
  the keyboard is all dark. The bar is only
  all ours when the whole 440-byte frame is sent: with 438 bytes, the 146
  slots and no more, its far right end stays on the stored lighting, and with
  440 it goes dark with the rest. The driver
  pads every frame to 440. (On firmware 1 the bar was wired
  differently: slots 128 and 130 to 141 lit its left quarter and the rest
  could not be reached.)
- GALLEON keyboard and keystrokes: the app must never have access to what is
  typed. The keyboard is five USB interfaces: 0 is the
  one the PC types through, 1 takes commands and answers them, 2 only sends
  events (in software mode: which keys are held, for Corsair's macros), 3 is a
  mouse, 4 has no endpoint. Lighting needs interface 1 alone and `galleon.py`
  refuses any other. Do not let a hub service drive this keyboard: the driver
  OpenLinkHub has for it from version 0.9.4 on opens the interface the keys are
  reported on. Interface 1 also carries settings (key remaps, macros,
  firmware updates are sent through it by Corsair's Web Hub), so who may open
  it still matters.
- The deck's lettering: the gauges on its screen and the text on some of its key
  pictures are drawn in Ubuntu Sans, or in DejaVu Sans Bold where that is not
  installed (`orchestratorgb/devices/deck/gauges.py`).
- The number pad and typing: the deck has a number pad page
  (`orchestratorgb/devices/deck/numpad.py`). Its keys have to be typed into whatever window has the
  focus, and the rule above still holds, so typing is fenced like this:
  - The app cannot type. Its user has no way to the kernel's door for making a
    keyboard (`/dev/uinput`: the app's user is neither its owner nor in its
    group; keep it so: the `input` group could also read every keyboard). The
    app hands a key to the typist, a helper root installs
    outside the checkout (`deploy/numpad/rgb_numpad.py`, run by
    `rgb-numpad.service`), over a socket only the app's user may write to
    (`/run/rgb-numpad.sock`).
  - The typist can send eleven key codes: 0 to 9 and the full stop, and no
    other (not Enter, no letter, no modifier). A modifier held on the real
    keyboard combines with them as with any key (Shift and 1 is still "!").
    It tells the kernel its keyboard has
    exactly those keys, and the kernel refuses the rest: `B: KEY=` under
    `N: Name="RGB number pad"` in `/proc/bus/input/devices` shows them (bits
    2 to 11 and 52). They are the digit row's key codes, not the keypad's:
    keypad digits turn into arrows when NumLock is off, and this keyboard has
    no NumLock key. That takes a layout whose digit row gives digits unshifted.
  - The typist can read nothing. systemd opens `/dev/uinput` and the socket
    and hands both over; the program runs as a user of its own with no group,
    no device node it could open but that one, no network and no disk it can
    write (`systemd-analyze security rgb-numpad.service`: 0.7, "SAFE").
  - A message is one tap (down and up together, so no key can stay held) and
    carries the app's clock (the time since boot, sleep included): one older
    than half a second is dropped, so a digit is typed within half a second of
    the app handing it over or not at all, and more than 25 a second are
    dropped.
  - Only a press on the real deck types, and only once the deck has drawn the
    page: while a slow or hung deck still shows the main page, its keys type
    nothing. No press from the case viewer or Home Assistant has a name for
    the page's keys at any hop, and `Controls.remote` has no path to the
    typist (`tests/test_numpad.py`).
  - The app and the typist say, keep and send nothing of what is typed: no
    digit is printed, counted, put in the API or on the stream. The journal
    says "deck: number pad on" and "off" and no more, and a failed write to
    the deck does not say which key's picture it was (`deck._what`): on this
    page that would be the key just pressed.

  What this does not do, said plainly. Every program running as the owner (the
  viewer, which Home Assistant reaches, among them) can have those eleven keys
  typed by writing to that socket: digits and full stops, into whatever has
  the keyboard then, the lock screen included, up to 25 a second, and it can
  use up that rate so the owner's own digits drop. It cannot have Enter, a
  letter or a shortcut typed. (A program inside the owner's desktop session
  could already type anything through the desktop's own remote-control door,
  `org.gnome.Mutter.RemoteDesktop`, which shows a sign while used; this adds a
  much narrower way that shows none.) And a program running as the owner can
  read the deck's presses, as it always could: the deck's USB node is the app
  user's (`/dev/hidraw*` of `1b1c:2b18`, root's, with the app user's group, mode 660), or the app
  could not read the deck. On the number pad page those presses are digits. So
  the fences keep digits from the network, Home Assistant, the journal and the
  API; they do not keep them from a program already running as the owner.
  If the page's keys stay asleep, look at
  `systemctl status rgb-numpad.socket rgb-numpad.service`; a typist that
  failed to start too often needs the installer run again.
- The deck's glass: the screen and the keys are one panel of 720 by 1280, the
  screen its top 384 rows and each key a window onto a 160 px square of the
  rest, three across and four down, 64 px apart
  (`orchestratorgb/devices/deck/panel.py`). A region write paints any box of
  it, under the keys as well. The deck takes about a megabyte of JPEG a
  second over everything it is sent (measured flat out: whole panels of some
  80 kilobytes at 13 or 14 a second, small parts adding up to 34 kilobytes at
  37), so a page that draws on the whole glass sends only the parts that
  changed. Where exactly the keys' windows are is worked out from those
  sizes and not yet seen on a deck.
- Dictation and the microphone: the deck has a dictation page
  (`orchestratorgb/devices/deck/dictation.py`) for a PC that has a dictation
  service, a program of its own outside the app that listens to the
  microphone and types what it hears. The app opens no microphone and types
  nothing; what crosses between the two is this, and a service that does it
  can be driven from the deck:
  - The service has a socket in its user's own runtime folder
    (`$XDG_RUNTIME_DIR`), a stream socket that is that user's own, and the
    PC's config names it (`dictation`). The app says nothing to a socket of
    another user's, and looks at the socket without speaking to it to know
    whether the key is awake.
  - A connection on which the app says `session` and a line's end is one
    dictation. The service answers `listening` and a line's end, and listens
    from then until the connection closes at either end. While it is still
    finishing the last dictation it answers `busy`, and the app asks again
    for a few seconds; at any other answer nothing starts. The app waits
    three seconds for an answer and then closes the connection, so a service
    that has begun to listen and finds it cannot say so stops at once: it
    never listens for a connection it could not answer.
  - While it listens the service sends frames of 26 bytes: the letter `L`, a
    byte for the whole voice, and 24 bytes for 24 bands of it from low pitch
    to high. A byte is 0 to 255 for -100 to 0 dB, 0 dB being a sine as loud
    as the microphone can say. About sixty frames a second is what the page
    is drawn for; it takes the most each number was since its last picture.
  - The app's end closing is how a dictation is stopped: by the page's Back,
    and by the app stopping in any way. A service must stop listening then,
    and also when the app's end no longer takes the frames. When a dictation
    ends by itself the service closes the connection, and the page closes.
  - Those numbers are as good as the voice (speech can be put together again
    from 24 bands sixty times a second), so the app keeps them in memory for
    the picture and nowhere else, and nothing of a dictation reaches the
    journal beyond on and off, the API, the stream or Home Assistant
    ([DECK.md](DECK.md), "The deck's dictation page").

  What this does not do, said plainly: a program running as the owner can
  speak to that socket as the app does, and can open the microphone itself.
  The fences keep a dictation from being started from the network or Home
  Assistant, and its numbers from leaving the deck.
- Case strip: IT8297 D_LED1 only, header 7 / data pipe 0x58, GRB. It needs the known
  wake handshake and paced feature packets. The app clocks 64 positions.
  When a trial draws the strip, the register effect keeps running underneath.
  The strip's worker also sends for the board's own lights, which sit on the
  same chip ("The board's light chip" below), and for fans on the chip's second plug
  ("The chip's second plug" below). What the positions are, from the eye
  and photos of four test frames on one case (`FRONT_LINE` in `case-model.js` holds
  the numbers):
  - The front of the case shows one light line, a single diffusing bar. Facing the
    front, position 0 is at its right end and the 13 strip LEDs run leftwards from
    there, about 6.6 % of the line apart.
  - Positions 13 and 14 show at the left end of the same line. Nothing after them is
    seen: positions 15 to 18 were lit in a test and did not show, and nothing else on
    the front lit up.
  - Each light glows into its neighbours: two colours side by side blend over most of
    an LED spacing, and lights three apart leave no dark gap.
  - The power button has no light of its own to set. Three lights behind its ring
    repeat positions 0, 1 and 2, at about half past ten, half past one and half past
    four on the clock face seen from the front. Each one's light runs round the whole
    ring, so the lower left, where none sits, is its dimmest part. A probe found the
    button wired in parallel at the head of the chain. It follows those three at
    once: with positions 0–5 switching between red and blue every 1.5 s it switches
    in step, and in a theme it gets brighter and dimmer with the line's right end.
  - When the register shows, its readout (positions 13 and up) is
    only the left eighth of the line, and the button shows the register's first three
    bits, in the colours of that end of the theme's palette. In firefly the palette is
    laid the other way along the strip (`FLIPPED` in `case_strip.py`), green at the
    right end and blue at the left, so that the button is green there, not blue.
- The board's light chip: the same IT8297 (`048d:8297`) carries the motherboard's own
  three light sections, the light `board` (`orchestratorgb/devices/board.py`, sent by the strip's
  worker so that one sender paces every packet). Seen through the glass, with the
  chip's effect slot for each:
  - top left, the cover by the rear ports: slot 6;
  - bottom left: slot 2;
  - bottom right: slot 3.

  Each takes one colour: a steady effect
  in its slot, then an apply that names the slot. What else is known:
  - Until its slots have been emptied once (an all-zero packet to each of 0 to 6, then
    one apply), the chip runs its own colour cycle over whatever a slot is sent:
    steady colours sent without that give no error, and the board stays on its own
    cycle. After the emptying they show at once. The chip needs no wake and no restart
    for it. The app empties the slots every time it takes the sections
    (`Board.claim`).
  - The chip's info report can be read: the first read after `CC 60` fails with a
    broken pipe, a second `CC 60` and read works. It says `IT8297BX-GBX570-XTREME`,
    firmware 0x00040001, byte orders GRB for the first data line (the case strip) and
    plain RGB for the second and for the board's sections.
  - The top-left cover is six lights (the published layout for this board lists six),
    but nothing found sets them one by one, so it is driven as one light. What was
    tried, each read either by eye or off the power supply (below):
    the published sequence for an onboard strip (slots emptied, engine mask bit 0x02,
    per-light data on pipe 0x59, no apply) shows nothing. With mask 0x01, 0x02, 0x03,
    0x08, 0x0B or 0x10 the cover goes on following its effect slot. Only bit 0x04,
    which no published driver lists, stops that (0x04, 0x7F and 0xFF all did); but
    with it set no data showed either, on pipe 0x59, 0x5A or 0x62. Data on 0x59 did
    reach the cover's lights as short flashes of the right colours (about every 7
    seconds, for a red, green and pink frame), and only while other packets were
    going to the chip at the same time; alone on the chip, sent once or ten times a
    second, it never showed. Do not try again without a new idea: each try needs a
    person watching a blinking board for a long time.
  - A test can be checked without eyes. The power supply's 5 V current (`GET /v1/psu`,
    one reading a second, steps of about 0.06 A, a drift of 0.1 to 0.3 A) rises when a
    section goes from black to white: the top left by about 0.17 A, the bottom right by
    about 0.3 A, the bottom left by about 0.05 A. Switch between the two a few times
    and compare the means; four rounds of five seconds each showed all three through
    the app. It cannot see a short flash.
  - Never send `0x33` (byte orders), `0x47` or `0x5E` (they write the chip's flash). A
    full power cut always brings back the chip's own state.
  - The chip can fade a section by itself: effect type 2 with the colour and the
    milliseconds up, down and held (`p0`, `p1`, `p2`). With 1,600, 1,400 and 1,200 ms,
    each the same up as down, and 200 held, a different pace on each section, all
    three were seen to fade smoothly; firefly's fades are those, with no floor
    (`board.LOOKS`). A try that showed all black differed in two ways: the strip's
    worker sent an apply-everything after each of its packets, 8 a second, and the
    fades were 2,200 to 3,000 ms long. Which one mattered is not known. Fades longer
    than 1,600 ms have not
    been seen to work (3,000 and 8,000 ms showed no clean wave in the 5 V current).
  - Open about the fades: believed, never looked at, and the app's fades rest on them:
    - byte 13 of an effect packet (`floor` in `it8297.py`) is the bottom a fade comes
      down to, 0 dark and 255 the colour: it is that byte's name in the chip's
      published packet layout. Ember's coals, with a floor of 70, rest on it;
    - a fade starts over from its bottom whenever it is sent (its packet, then an
      apply naming its slot). If an apply alone does it, the apply-everything 8 times
      a second kept every fade at its bottom, which would explain the try that showed
      all black; which change mended that is not known (above);
    - an apply that names one slot leaves the other slots' fades where they are.
      Beads relies on this to start its sections 0.8 s apart.
    - the chip runs a fade's cycle in exactly its up, held and down, with no rest at
      the bottom. The app works out the colour it reports from that count, and once a
      minute sends each fade again at the moment the count says its cycle starts over
      (`Board.forget`), so that a fade the chip lost is back within about a minute and
      nothing shows otherwise. If one slot's apply moves the others, or the chip
      counts apart from the app, that re-send shows as a jump about once a minute;
    - nobody has checked Beads' 600 ms rise, the Firefly trial's 400 ms
      hold and floor of 72, or ember's rises shorter than their falls.

    The 5 V current cannot settle these: it showed no clean wave even for long fades.
    A person's eye can: in ember, whether the coals stay lit at their dimmest; in
    beads, whether the drop passes top left, bottom left, bottom right, or all three
    swell together; in any of the three, whether anything jumps about once a minute.
  - The strip's packets go without an apply. Its lights take the data
    as it comes: white against off is the same 0.66 A step in the 5 V current either
    way.
  - `{"mode":"onboard"}` on `board`, and stopping the app, put the three back on the
    chip's own colour cycle. Whether the cycle then runs or stands on its first
    colour has not been looked at (after one hand-back from a test script, while an
    apply-everything was still being sent, the top left stood solid red).
- The chip's second plug: D_LED2, for fans chained there (the part `it8297-fans`,
  `orchestratorgb/devices/plug_fans.py`). What the app sends it is the chip's published
  command layout (`it8297.py`), in the strip's form: each light's colour on data pipe
  0x59, 19 lights a packet from the light its offset names, with no apply after; the
  plug's own engine stopped by bit 0x02 of the engine mask (beside the strip's 0x01
  where the PC has the strip too); and how many lights the chip clocks there, by a
  class set in the one command that sets every plug's (`set_led_counts`: the smallest
  of 32, 64 and 256 that holds the chain; beside the app's strip the first plug kept at
  the strip's 64, and without it every plug that is not the app's at the largest, 1024,
  so that nothing the chip runs there itself is cut). The plug is claimed three times as the chip is opened and again once a minute,
  and at the stop every engine of the chip is on again (mask 0x00). One worker sends
  everything the chip is sent (`case_strip.run`): the plug's packets go one a pass,
  only in a pass where neither the strip nor the board sent one, so a chain of 64
  lights (four packets) takes about eight frames a second where nothing else is on the
  chip, fewer beside a strip; a frame that has not changed goes again every second,
  since the chip drops a packet now and then and cannot be read back.

  No chain on this plug has been lit: all of the above is tried on made-up chips
  alone. Not known:
  - whether the pipe, the bit and the class reach a chain on the plug at all;
  - its colour order. The app sends the strip's, GRB (`STRIP_BO`), the order such
    lights usually take; the byte order the chip keeps for its second line is plain
    RGB (its info report, above). A chain that takes RGB shows red and green
    swapped, and the split picture's green tail comes out red;
  - on the X570 AORUS XTREME, data on 0x59 reached the top-left cover's lights as
    short flashes (above): whether that cover flashes while a chain on the plug is
    lit has not been looked at.
- RAM: PIIX4 SMBus port 0, ENE controllers at the two addresses the PC's config
  names (0x73/0x74 are the only ones tried). The app opens
  that bus and writes to it only where the PC's own config says its sticks are the
  kind `orchestratorgb/devices/ram.py` speaks to (`ram` in `config.json`: the kind of stick, the
  board's name, the two addresses). Without that word, or where the kernel's own
  account speaks against it (the board has another name, the bus is not
  `piix4_smbus`'s, two buses have the name, or the kernel keeps a device of its own
  at 0x77 or at one of the two addresses), the RAM is reported as not there and no
  bus is opened; `python3 -m orchestratorgb.devices.ram` says what the PC and its config say, and
  opens no bus either. The app opens the bus's node, `/dev/i2c-N`, as its own user,
  and the project's rule (`deploy/99-rgb-app.rules`) does not give it: on Debian and
  Ubuntu the `i2c-tools` package's rule gives those nodes to the group `i2c`, whose
  members may open them. Cold boots park every controller at 0x77; under the same word
  the app moves the two from there (the slot remap). It hands out the config's first
  address, then its second, in SPD order (`ram-0` gets the first). Use the established
  single-byte register writes. Block writes previously wedged this bus/controller
  combination until a cold power-off. No register of the sticks has been read back by
  the app (its one read is the bare byte that asks whether an address answers):
  `ram.ene_name` (a controller's own name, meant as a second lock before the first
  write) has run on a made-up bus alone and nothing calls it.
- PSU: channel 25 of the hub, behind it. The app finds the hub itself, by its USB
  ids (`orchestratorgb/devices/linkhub.py`), and no hub's serial is written in the project: one is
  said by its two ends. The keeper asks the power supply's volts (place 0x28) and
  amps (0x29) once a second, each question addressed to 25, and `orchestratorgb/devices/psu.py`
  checks every answer before a watt is believed. A power supply that does not
  answer is asked again half a minute later and holds up no light. There are no USB
  reset/firmware update API operations. Case-fan duty commands exclude the PSU.
- Fan sensor replies: root route 0, command 8, types 0x25 (RPM) and 0x10 (temperature).
  After the type's u16 comes a u8 count and (status u8, value i16) entries indexed by
  channel. Live tables have 26 speed entries and 52 temperature entries. Temperature
  units are tenths of a degree C. Validate outer and per-sensor statuses. Invalid
  entries replace previous values, including channels that have disappeared.
- GPUs: the R9700's ordinary manual fan interface is locked by firmware
  (confirmed); its minimum-PWM floor is a different control. This app exposes GPU
  readings only. A system unit `gpu-fans-always-on.service` stays independent of it;
  its reference unit is in `deploy/host/`.
- GPU fans in Tornado Mode (docs/DECK.md, "Tornado Mode"): that floor is the
  one lever, a file for each card
  (`/sys/bus/pci/devices/<place>/gpu_od/fan_ctrl/fan_minimum_pwm`) that only root may
  write: a whole percent inside the range the file itself states, then `c` to take it.
  At rest a PowerColor R9700 reads 20 (range 20 to 100) and an ASUS R9700 Turbo 30
  (30 to 100). The app never writes it. A helper does, installed once
  by the owner (`sudo bash deploy/install-cardfans.sh "$USER"`;
  `bash deploy/install-cardfans.sh --print-unit` shows what would be installed and
  changes nothing):
  - `deploy/cardfans/rgb_cardfans.py`, run by `rgb-cardfans.service` as a user of its
    own with no group, device, network or writable disk. systemd opens each card's
    floor file and the socket (`/run/rgb-cardfans.sock`, the app's user alone may
    write to it) and hands them over; the installer writes one `OpenFile=` line for
    each card found, a colon in the path as `\x3a`. Run the installer again after a
    card is added, removed or moved.
  - A message is one byte and the sender's clock: blow, or rest. Blow puts each
    floor at the top of the card's own range; rest puts it back where it was. No
    message carries a number, and the card refuses a floor under its own least.
  - The blow must come again within five seconds (the app sends one a second) or the
    floors go back by themselves; so do they when the helper is stopped.
  - Tried without root: the helper under a user's own service with real cards'
    floor files handed over read-only read every card, took blow and rest over its
    socket, and was refused every write, as it had to be; the unit the installer
    writes passes `systemd-analyze verify`.
  - Seen on real cards, a reading every four seconds: the floors at 100 in the first
    reading and the cards' fans at their top within four seconds; at the end the
    floors back where they were in the first reading, and the cards' fans coming down
    by themselves, about four minutes back to idle. That wind-down is left to the
    cards. Not looked at: a card that is busy.
- A cooler's screen and a graphics card's lights: what goes to them is two files' work:
  `orchestratorgb/devices/coolerscreen.py` (our own pictures on the screen, a JPEG of 480
  by 480 at a time) and `orchestratorgb/devices/cardlights.py` (a still colour for each
  lit part of a graphics card; it never tells the card to keep one, so the
  colour its owner saved in the card stays theirs). A card's numbers
  (temperature and the rest) are not read, and are not to be built
  unasked.
- Do not route mouse hotkeys through this app. A NIGHTSWORD mapping has been found
  to send Power/SysRq; the application adds no input remapping. Of
  the mouse the app opens the lighting interface alone, for writing alone, and never
  the one its movement and buttons come from; while it lights the mouse, the DPI and
  sniper buttons rest ("The mouse, lit by the app itself", above).

A rendered RGB array describes what the engine submitted. It does not prove a
physical LED's position or color. Mapping probes require the user's observation;
keep a test state visible until that observation is received.

## Host provisioning and boot access

`deploy/install.sh` migrates the user application; it does not reinstall the OS or
change kernel parameters, and a hub service that is still installed is neither
started nor stopped. With user lingering enabled, the user service is started at
boot. The app's user opens the USB devices it lights through one rule, the setup's
one admin line ([SETUP.md](../SETUP.md), step 4), from the PC's start on, before
anybody has signed in:

```bash
sudo bash deploy/install-hardware.sh "$USER"     # from the checkout's folder
```

It puts the rule `deploy/99-rgb-app.rules` in place as
`/etc/udev/rules.d/99-rgb-app.rules`. The prepared rule grants the app's group
keyboard/deck/headset-stand/strip access and the control interface of the fans' hub
(interface 0, the one the keeper opens), with no other program's user named in it. It
also lets that group write, and not read, interface 1 of the mousepad and of the mouse,
the one that takes lighting commands, and names every other interface of the two as
root's alone, as it does the keyboard's typing interfaces; and the same of the LT100
light towers' controller, whose one interface, 0, takes the lighting commands. It reloads udev rules
and emits change events; it does not reset USB or restart services. The rule opens the
keyboard's interface 1 alone, and the script sets aside an older rule,
`70-galleon-ledlab.rules`, where it finds one: that rule opened all of the keyboard's
interfaces and its raw USB device to the group. Under the rule the keyboard's
interfaces 0, 2 and 3 are root's alone (`root:root 600`; opening the one the PC types
through as the owner is refused), interface 1 is the group's, and the keyboard's and
the deck's raw USB devices are `root:root 664`.
The rule names the closed interfaces outright: on a change udev (version 259) sets
only what a rule names and leaves the rest of a node as it finds it, so a rule that
simply stopped mentioning them would leave them open until the keyboard is next
plugged in. Run it again after
adding a device to the rule: it needs sudo, so the owner runs it in their own
terminal, from the checkout's folder. Without the rule an absent permission is
reported as unavailable and retried.
`bash deploy/install-hardware.sh --print "$USER"` prints the rule it would put in
place, as this user, and changes nothing. The rule is the same on
every PC and names no other program's user: the mousepad's, the mouse's and the light
towers' lighting interfaces are the group's to write and nobody's to read, and the control interface of
an iCUE LINK hub is the group's, so the app may take the fans' hub from the PC's start
on, also before anybody has signed in (`tests/test_install_hardware.py` holds the
printing). `deploy/remove-hub-service.sh` puts the same rule in place on a PC where it
takes a hub service off: that program's service, its folder, its rule file and its
user, with a copy of its settings kept in the owner's folder for backups
(`tests/test_remove_hub_service.py` holds what it would do; the removing itself has
been seen once, on one PC). Until that PC is next restarted the nodes the old rule had
given to that program's user keep that user's number, which then names nobody.

The number pad's typist (above, "The number pad and typing") is a setup of its
own, and without it the deck's number pad page opens with its keys asleep and
types nothing:

```bash
sudo bash deploy/install-numpad.sh "$USER"     # from the checkout's folder
```

It copies the helper to `/usr/local/lib/rgb-numpad/` as root's file (it never
runs from the checkout, so a change to the checkout cannot widen what it
types), installs `rgb-numpad.socket` and `rgb-numpad.service`, wakes the helper
with a message that types nothing and looks for its keyboard; it ends with
"Number pad typist installed and answering. Nothing was typed." Run it again
after changing a file under `deploy/numpad/`. To take it out:
`sudo bash deploy/install-numpad.sh --remove`.

What an install shows when checked right after, without the password: the socket
and the service are active (the socket enabled); the socket is the app's user's,
group `root`, mode 600; the installed helper and service unit are byte for byte the
checkout's; the helper runs as `rgb-numpad` with no other group; the kernel lists its
keyboard with `B: EV=3` and `B: KEY=10000000000ffc`, which is key events only and the
eleven keys (bits 2 to 11 and 52); opening `/dev/uinput` or that keyboard's own
event node as the app's user is refused; `systemd-analyze security` gives 0.7.
The app sees the typist at once, with no restart. Only the owner can see whether
the digits land in a window.
