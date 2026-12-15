# RGB API v1

Base URL: `http://127.0.0.1:27600`. All bodies and responses are JSON.
`GET /openapi.json` describes the routes. Poll readings about once per second;
lighting observations update about four times per second, with slower device
cadences where appropriate. The API never starts another hardware poller for a client.

## Read

```bash
curl -s http://127.0.0.1:27600/v1/devices
curl -s http://127.0.0.1:27600/v1/psu
curl -s http://127.0.0.1:27600/v1/sensors
curl -s http://127.0.0.1:27600/v1/state
```

`/health` reports API liveness and the engine/fan-controller status. HTTP 200 on
a read means the API answered; individual readings can still be unavailable.
Check `status` and use `null` as missing, never as zero.

The app drives and lists only the parts this PC's config names (`parts` in its
`config.json`: names from the project's shelf, `orchestratorgb/devices/parts.py`; `python3 -m
orchestratorgb.pc.found` prints the line for what it can see on a PC, `python3 -m
orchestratorgb.pc.config` says what the file holds). `/v1/state` carries them as `parts`.
A part is named by its product (`galleon-100-sd`); its lights have names of
their own (`keyboard`, "Lighting" below).
`/v1/lighting`, `/v1/devices`, `/openapi.json` and the
frames' `lights` hold this PC's lights and no other: a light of a part the PC has
not is answered as one nobody knows (404), a fan of it too, and what an older
settings file holds for it stays in the file, through every later command, and
is not shown. `psu` is among
`/v1/devices` only with `icue-link-psu`. With no parts named `/v1/lighting` is
empty, `/v1/devices` and `/v1/fans` hold only what the kernel shows by itself
(a graphics card as `gpu-PCI_ADDRESS`), and the API still answers. The examples
on this page are those of a PC that has every part but `icue-link-hub` and
`it8297-fans`.

Two parts put devices on this PC's own map, and how a device is plugged in
decides nothing about whether it is mapped, drawn or lit: `icue-link-hub`, this
PC's own iCUE LINK hubs, taken by the app itself, and `it8297-fans`, fans chained on
the second D_LED plug of the board's light chip, as the config's `chain` says
them (without a `chain` that is right the part is left out). They bring none of
the lights above: what is on a hub is read from the hub when it is taken, what
is on the plug is the config's word, and every such device is lit by this PC's
own map (`orchestratorgb/engine/ownshow.py`), from `scene` and
`brightness_percent` as every other light is. None of it is in `/v1/lighting`,
`/v1/devices` or the frames: `GET /v1/own` tells of it
("This PC's own mapped devices" below). The plug carries the fans' lights alone:
what turns those fans is not the app's. A hub's fans and its pump are set by the
app's own rule (`orchestratorgb/engine/keeper.py`), one of two:

- Where a hub has a liquid cooler, the fans go by its coolant, and nothing on
  this page reaches them: `fan_percent` does not.
- Where no hub has one there is no coolant to read, and every fan on the hubs
  turns at `fan_percent`: 10 to 100, 50 on a fresh PC, set with `PUT
  /v1/controls` or with `PUT /v1/fans` and a percent. No fan is ever set under
  20. A change reaches the fans within a second or two; one of a single
  percent, within half a minute. That holds on a PC that follows a master
  too: a master's dial goes with the coolant, and reaches no fan of hubs that
  have none. (Where the PC has a deck, the deck's fan dial sets the same
  number, and its Tornado Mode sends 100 for as long as it blows.)

A pump is at 70 %. One fan by itself (`/v1/fans/{id}`), a fan profile and Time
Warp reach none of these fans. `GET /v1/own` says which of the two holds
(`fans`). A config never has `icue-link-hub` or `it8297-fans` together with
`twelve-fans`: named with it, they are left out.

`/v1/state` separates `desired` from `observed`. Fan commands have an
`acknowledged` desired snapshot; an older acknowledgement is reported as pending.
Acknowledgement means the fans' hub took the speeds the command stands for, not that
a rotor has already reached its requested speed. Use RPM to observe mechanical
response. While the app does not hold the hub (another program has it, it is
unplugged), `observed.fan_control` is `unavailable` and its `reason` says why; so
does each fan's `observed.reason` in `/v1/lighting`.
While the deck's Tornado Mode blows (docs/DECK.md, "Tornado Mode"), every case fan is
sent 100 % whatever `desired` says: `observed.fan_control.acknowledged` then shows
that command and `observed.fan_control.tornado` is `true`. `desired` is not changed
by it, and fan commands accepted meanwhile take effect when it ends. No endpoint
starts or ends it.

Fan RPM and temperature come from the hub's own typed, status-checked answers to
the app, which asks them once a second with the PSU's volts and amps. Zero RPM with a successful sensor status
is valid. Missing sensors, failed replies or samples older than five seconds
return null. LX fans do not have a usable temperature sensor; their temperature
is null, never a remembered zero. `sensor_samples` contains ages and
per-reading status. Each HTTP snapshot adds elapsed time to sample age.

PSU power is **DC output watts**, summed from measured rail voltage × current.
It is not AC wall power or rated capacity. `output_watts` is null when invalid;
`input_watts` is always null. The API also expires stale publications and samples.
The legacy file has its existing ten-second publication expiry contract; see
[PSU integration](psu-telemetry/INTEGRATION.md).

`/v1/sensors` exposes kernel hwmon values with explicit units, timestamps and
stable IDs derived from chip, physical device path and sensor input. This includes
the GPUs' fan RPM and CPU/GPU/RAM/storage readings where exported by the kernel.
GPU devices also appear in `/v1/devices` as `gpu-PCI_ADDRESS`, and `/v1/fans`
lists case, PSU and GPU fans together. Check the `fan_speed` capability to find
writable case fans; PSU/GPU fans expose readings only. Kernel sensors are
read-only; the API does not change GPU firmware controls.

## Controls

```bash
curl -s -X PUT http://127.0.0.1:27600/v1/controls \
  -H 'Content-Type: application/json' \
  -d '{"scene":"beads","brightness_percent":50}'

curl -s -X PUT http://127.0.0.1:27600/v1/fans \
  -H 'Content-Type: application/json' -d '{"percent":40}'

curl -s -X PUT http://127.0.0.1:27600/v1/fans/fan-1 \
  -H 'Content-Type: application/json' -d '{"percent":45}'
```

Case-fan duty is an integer from 10 to 100. The app sets it on the fans' hub itself,
and no fan is ever set under 20: a lower number is kept as it was
given and sent as 20. There are no fan profiles: `/v1/fan-profiles` lists none, a
profile is refused (422), and a fan that an older settings file has on one turns at
`fan_percent`. While the hub's own
speeds do not come for ten seconds every fan is held at 70 % or more, and
`observed.fan_control` says so. No fan endpoint targets the PSU fan or GPU fans.

An all-fan command replaces individual fan settings. The right physical dial
also returns every case fan to a common duty whenever it moves this PC's
number; pressing it resets to 50%. A turn or press that leaves this PC's
number where it was (the dial standing on `pc2`, or the number already at its
end, or at 50 for a press) leaves a fan's own setting as it is.
The left dial controls the same `brightness_percent` as `/v1/controls` and resets
to 100%, except while Time Warp is on (the deck's page, below): then it turns the
held fans' blades and the main brightness is full, while `brightness_percent` keeps
what was set and applies again once Time Warp is off. The main brightness dims the fans, the RAM, keyboard,
mouse, mousepad, headset stand, light towers, deck keys and LCD background: at 0 each of them is dark. Dial rings and gauge
text stay legible, and the case strip and the board do not follow it. Use per-device
`brightness_percent` for those two lights or to dim one main output further.

`GET /v1/scenes` lists scene names. Scene selection preserves explicit per-device
lighting overrides; send `{"mode":"scene"}` to release an override.

The Stream Deck's second row of keys opens apps: which, is this PC's own, the
`launchers` of its config (`python3 -m orchestratorgb.pc.config`; with none said the three keys
are empty). Each
app runs in its own systemd user unit so it outlives restarts of
this service; their keys show animated icons. The left key of the third row
shows the theme the lights are on and opens the deck's theme page, where a
theme's key chooses it, the same as setting `scene`: `ember` (a wood fire), `beads` (the standing look)
and `firefly` (a night meadow whose fireflies drift in and out of flashing
together). Each theme's key shows an animated picture of its theme (a flame standing
between two glowing coals, one glossy candy drop holding the whole beads fade
and letting a pink bead go, a firefly in a meadow): the selected one
plays at full color, the others sleep dimmed, and a press squeezes the key.

The middle key of the third row turns the full-screen screen saver on and
off ([orchestratorgb/screensaver](SCREENSAVER.md)): a live picture of the
lights' theme on the monitor, in `rgb-screensaver.service`, a unit of its own. It
never starts by itself. The key shows a small curved monitor playing the theme,
asleep while the screen saver is off. The themes still paint this key as one of
their six; the picture covers their colour once it is drawn.

The top-right key puts the monitor to sleep: the desktop's own power saving, on
demand, without waiting for the idle timer. A second
press brings the picture back for as long as the monitor is still on its socket;
mouse and keyboard do not undo the key's off. Once the monitor has fallen fully
asleep nothing the PC sends wakes it (see [Hardware](HARDWARE.md)). The key shows
the monitor with a power mark, asleep while the monitor is.

When the screen saver has shown on a lit monitor for 30 minutes without a break,
the app presses that key itself: the monitor goes to sleep and the screen saver
is left as it is. The desktop's own idle timer is not touched, so with nobody at
the keyboard the monitor still sleeps when that timer runs out.

The key to its right opens a page of Time Warp keys: down the
middle Back, Off and the theme's current picture, round them nine colours. A colour or the picture puts every fan
the theme lights in Time Warp, standing still (the RAM and the board's
three lights stand in a picked colour too); Off gives them back to the theme;
only Back leaves the page, which has every key until then. While Time Warp is on the
left dial sets which way the blades seem to turn. It has no setting of its own in this API (a press on the drawn deck works its keys, "Pressing the deck" below) and is not saved: after a restart
Time Warp is off ([Time Warp](TIMEWARP.md)).

A press of the screen saver key turns the screen black within a quarter of a
second, before the scene is built (ember takes about a second), and for three seconds after
a start another press does not stop it.
With a `deck-keys` override the theme key and the empty bottom row show that color instead (the theme page
and the Time Warp page still show their pictures).

The descriptions of `beads` below are for the kept look unless marked as a trial.
In the trial a drop on the keyboard sends a wave along the mousepad and
across the mouse from front to back. The palm follows the other logos.

The Ember descriptions below cover the kept look. In the trial, a seam opens
through the keys and a spark lifts over the back log into the glow on the wall.
Both rings breathe with the coals under the deck keys. The wheel and the short
end of the pad pick up stray sparks. Two glowing edges move around the stand.
All four logos share the same timing, described below.

On the fans: `ember`'s fire has an edge, the
columns burning gold to orange below it and staying banked above, with tongues
that leap into the top fans; each bellows breath crosses the coal bed from
front to rear, and the flue is two flame comets. `beads` pours its fade down
the front column fan to fan, the cold row's ribbon is electric cyan with deep
blue edges, the rear exhaust winds inward like a whirlpool and the side
column's hub blooms in each landing drop's colour. `firefly` is a moonlit
night: a sapphire sky with standing stars, moonlight on one edge of every fan,
clouds that dim the whole case, a glow that ebbs where each firefly flashed,
far single-LED fireflies and one that drifts along the bottom row. The top
screen shows each theme's animated background (a fire, candy drips into a neon
pool, a night meadow with fireflies) behind two frosted-glass gauges; under FANS
it shows the intake and exhaust air temperatures from the fans' own sensors. The
fans crossfade over 1.2 s; the deck, case strip and RAM follow the theme's own
palette. Each theme paints the keyboard itself: in `ember` the keys are coals
raked out across the desk, popping gold and throwing sparks up the board, and
the top bar is the back log; in `beads` drops gather on the bar on the desk's
drip clock and run down the keys to splash along the front row; in `firefly` the
keys are the meadow, the bar its night sky with the moon at the logo, and the
swarm's flashes show in the grass. Other scenes lay their palette over it from
the bar down. On a theme change the keyboard crossfades over 0.8 s, as the
mouse, the mousepad, the headset stand and the deck's rings do, starting 0.1 s
after the key, just after the rings; the light towers follow at 0.5 s.
In `firefly` the case strip's colours run the other way,
green at its right end, so the power button, which shows the strip's first three
lights, is green. Each theme also has its own mouse look: in `ember` the
front flickers like flame, the wheel is the hottest coal, the logo pops and
throws sparks out over the front; in `beads` a teal or pink bead swells on the
wheel, drops through the logo and splashes on the back; in `firefly` the logo is
the moon (the case's cloud crosses it too), the wheel a starry sky, front and back
windblown grass, and one firefly on the mouse joins the case's flash waves.
Other scenes paint their palette from the front of the mouse to the back.
The headset stand has a look per theme too: in `ember` its band is a ring of
coals, each glowing up and dying back on its own, swelling with each breath of
the fire while a wave of heat rolls from the front round both sides to the post;
the logo is a flame that flares gold with the breath, and now and then a coal
pops or a spark leaves the hottest coal and reaches the logo. In `beads` the band
is the theme fade turning slowly; half a drip after each mouse bead, a bead of
the same colour swells on the logo, runs down the post, splashes on the back of
the band and splits into twin streams that race round both sides to meet at the
front in a glittering splash. In `firefly` the band is meadow grass combed by the
case's wind, the logo is the moon (the case's cloud crosses it, and its shadow
crosses the band), and two fireflies on the base join the case's flash waves.
Other scenes turn their palette slowly round the band, the logo at its far end.
The mousepad has a look per theme as well: in `ember` its rim is the hearth's
glow, deep red at rest and swelling to orange with each breath of the fire as a
wave of heat rolls round to the right end, where the logo is a live coal that
catches when the mouse's logo pops and flashes gold when a spark lands. In
`beads` the rim is the pool the drips land in, deep blue turning toward violet;
when the mouse's bead splashes, the logo rings in its teal or pink and the colour
runs down the right end and round the whole rim, and the stand's bead echoes it
half a drip later. In `firefly` the rim is meadow grass combed by the case's wind
and shaded by its cloud, the logo is a glow-worm that brightens with the mouse's
firefly, and when the case's fireflies flash together their light ripples round
the rim a beat behind. Other scenes paint their palette from the long edge to
the logo.
In the themes' new looks (where `python3 -m orchestratorgb.themes.rig` has turned them on) the four
Corsair logos on the desk, the middle of the keyboard's bar, the mouse's palm, the
mousepad's hub and the headset stand's post, are one voice: the same colour at the
same moment on all four, taken from the theme's own moments. In `ember` they rest
as one orange coal, swell toward gold a little
ahead of each breath of the fire, and climb to white-hot in the 2.4 seconds
before a roar, while the room is still red, holding it until the roar has
crossed the desk. In `beads` they are the side column's bead: as it gathers they
turn to its teal or pink and swell, they are brightest as it lands in the pool,
and they keep its colour until the next one gathers; while the heavy drop hangs
they fill as the rest of the room dims, and ring with its shock. In `firefly`
they show moonlight between flashes. They brighten with this PC's grove while
the swarm is scattered, with each grove while the two answer each other, and
in trains at the peak. A shooting star over this PC glints on all four.
In this trial the other mouse lights carry a firefly from the back to the
wheel. Two insects glow on the near rim of the stand. The mousepad edge
reflects the sky slowly. The dial rings have arcs of sky with a firefly
that follows a turn, and a press draws an answer from the keys and fans.
The other Firefly descriptions here are for the kept look.
The light rings round the deck's two knobs follow the theme as well, and play
along when a knob is turned: a light rides round under the finger, with a tail
behind it the faster it turns, and a press sets off a flash. In `ember` the
left ring is a grate of coals breathing with the fire and the right one the
draft, two arms of hot air spinning as fast as the fans are set to blow;
turning works the bellows (the ring roars hotter, a gold tongue of flame rides
round, a quick turn throws sparks) and a press pops it white-hot. In `beads`
each ring is the theme fade turning slowly, the left with its cyan end, the
right with its pink end and at the fans' speed; turning rolls a glossy bead
round in the mouse's bead colour, and a press splashes it into twin rivulets
that race round to meet opposite. In `firefly` each ring is meadow grass combed
by the wind (the fans' wind on the right), with a firefly that joins the case's
flash waves; turning startles fireflies out of the grass, one riding under the
finger, and a press makes them all flash at once. Other scenes turn their
palette round each ring and light its far end under the finger. The rings are
never dimmed by the main brightness, so the knobs stay easy to find.

## Lighting

| Device ID | Pixel count and meaning |
| --- | --- |
| `fan-1`, `fan-2`, `fan-4`, `fan-6`, `fan-13`, `fan-15`, `fan-18` | 34 logical LEDs per QX fan |
| `fan-3`, `fan-5`, `fan-14`, `fan-16`, `fan-17` | 18 logical LEDs per LX fan |
| `keyboard` | 146 protocol slots; named keys are in `orchestratorgb/devices/galleon-keymap.json`; slots 139–145 are the top light bar's seven blocks, left to right |
| `deck-keys` | 12 keys, row-major in a 3-column × 4-row grid |
| `deck-rings` | 8 pixels: left dial's four, then right dial's four, each seen from the seat: top, left, bottom, right |
| `deck-lcd` | Solid LCD background; scene/off also supported; no pixel-array mode |
| `mouse` | 4 LEDs: front, scroll wheel, palm logo, back |
| `headset-stand` | 9 LEDs, facing the logo: back, back-right, right, front-right, the post's logo, front, front-left, left, back-left |
| `mousepad` | 3 LEDs: the long run of the light edge (back, left end, front), the right end, the hub box's logo |
| `case-strip` | 64 clocked positions. The first 13 are the strip, position 0 at its right end facing the front; positions 13 and 14 show at the left end of the same light line and nothing after them is seen; the power button's three lights repeat positions 0–2 |
| `ram-0`, `ram-1` | 5 LEDs each: the Trident Z RGB stick near the CPU and the far one |
| `board` | 3 lights, the motherboard's own, seen through the glass: top left (the cover by the rear ports), bottom left, bottom right; one colour each |
| `light-towers` | 54 lights, the LT100 kit's two towers, the first tower's 27 first: on each, the band round its foot as one light, then 26 up the strip, from its bottom to its top |

Every light accepts one of these complete settings:

```json
{"mode":"scene"}
{"mode":"off"}
{"mode":"solid","color":[0,180,255],"brightness_percent":70}
{"mode":"pixels","pixels":[[255,0,0],[0,255,0],[0,0,255],[255,0,0],[0,255,0]]}
```

The keyboard also accepts `{"mode":"onboard"}`: the app stops driving it and
leaves the lighting stored in the keyboard itself (Corsair's hardware mode, set
with iCUE or Web Hub), so the main brightness no longer dims it. Send
`{"mode":"scene"}` to take it back. The mouse, the headset stand, the mousepad and
the light towers (`light-towers`) accept `onboard` too: the app puts each back on the
lighting stored in it. For the
mouse that also gives its DPI and sniper buttons back to the mouse: they rest while
the app lights it ([HARDWARE.md](HARDWARE.md), "The mouse, lit by the app itself").
And so does `board`: its three sections go back to the chip's own colour cycle.

The pixel example fits one RAM stick. Pixel arrays must match the device's full
count exactly. RGB values are integers 0–255; brightness is an integer 0–100 and
defaults to 100 when replacing a setting. `off` on the LCD hides its gauges too.

```bash
curl -s -X PUT http://127.0.0.1:27600/v1/lighting/keyboard \
  -H 'Content-Type: application/json' \
  -d '{"mode":"solid","color":[0,180,255]}'

curl -s -X PUT http://127.0.0.1:27600/v1/lighting \
  -H 'Content-Type: application/json' \
  -d '{"fan-1":{"mode":"solid","color":[255,0,0]},"ram-0":{"mode":"off"}}'

curl -s -X PUT http://127.0.0.1:27600/v1/lighting/keyboard \
  -H 'Content-Type: application/json' -d '{"mode":"scene"}'
```

`GET /v1/lighting/frames?every=N` is a Server-Sent Events stream of every N-th
engine frame (1–120, default 3), sent as the engine makes it; nothing is queued,
a slow reader gets the newest. It opens with `event: lights` (the `[id,
led_count]` list of `/v1/lighting`, in its order), then `event: frame` with
`data: <frame number> <engine monotonic ms> <base64>`: one availability bit per
light (bit `i % 8` of byte `i // 8`), then each light's RGB bytes in that order.
Fans, keyboard, deck keys, mouse, mousepad, headset stand and light towers are exactly what the engine last sent them; the
strip, RAM and deck rings come from their own workers' latest output. It also
carries `event: deck` with `data: <revision>`, the revision of the stills
`/v1/deck` holds, at its start and the moment they change, so the viewer
fetches new stills at once instead of at its next one-second look at
`/v1/state` (which names the same revision). On a PC that may lead slaves it
also carries `event: beat`, at its start and whenever it
changes: `data: null` while this PC calls no slave, else what a slave makes
of the beat as it stands,
`{"ahead":<show time less this PC's monotonic clock, seconds>,"settings":{"theme","theme_at","brightness","warp","warp_colour","warp_turn","warp_picture"},"before":<the settings those took the place of, or null>,"came_from":<the brightness it eases from>,"since":<the show time they went out at>}`.
`warp_picture` is the show time of the picture Time Warp
holds the fans on, or `null` while it holds none.
`before` carries a `before` of its own, the same way, while the settings it
holds were still fading in when they were replaced.
With it the viewer draws a slave's lights by the code the slave runs
(`follow.Following((settings, before, came_from, since)).frame(show time,
lights)`), for the moment of a frame: its monotonic milliseconds over 1000,
plus `ahead`. It names no slave and no address. It is for
the viewer service; poll `/v1/lighting` otherwise.
On a PC with devices on its own map (`icue-link-hub` or `it8297-fans`) it also
carries `event: own`, at its start and whenever it changes: `data: null` while
the app lights none of them, or they show the still colour because nothing can
be played, else what their lights stand on, in the `beat` event's own shape
("This PC's own mapped devices" below). A PC with neither part is never sent it.

`GET /v1/lighting` and `GET /v1/lighting/{id}` expose settings and recent rendered
colors. These are software observations of the submitted output, not optical
measurements or guaranteed physical readback. Deck key colors are quantized by
its transport. An unavailable
output has null rendered colors and a `reason` (not found, no reply, dropped,
onboard lighting selected, or, for the RAM, that the PC's config does not say its
sticks are a kind the app lights: docs/HARDWARE.md). LCD image pixels are not returned.

## The deck's pictures

```bash
curl -s http://127.0.0.1:27600/v1/deck
curl -s http://127.0.0.1:27600/v1/deck/screen
```

Small stills of the pictures the app itself draws for the Stream Deck, for the
case viewer's drawn deck. They are made from the app's own
drawings; nothing is read back from the deck.

`GET /v1/deck`:
`{"revision":"4f7ede52","present":true,"page":"main","level":1.0,"keys":[null,null,null,"/9j/4AAQ…",…]}`.
`keys` are the twelve keys in `deck-keys` order (row-major from the back-left),
each a base64 JPEG, 80 × 80 at quality 80, of the key's picture at full
brightness, or null for a key that shows its colour instead (`deck-keys` has
it): the three keys of the main page's bottom row, which are empty and show the
scene's own key colours, and key 1 too on a PC whose config names no dictation
service, every key while `deck-keys` is overridden, a key whose picture is not drawn yet. A key's still is what it shows standing: an
animated picture's poster frame, a sleeping key dimmed and greyed as the deck
shows it. Never a frame of its loop, a press's squeeze or flash, or the
brightness: `level` is the brightness the deck scales its pictures by (the main
brightness times `deck-keys`' own, 0 to 1), for a reader to scale them the same
way (each value times `level`). `page` is `main`, `themes` (the theme page:
twelve pictures), `time-warp` (the Time Warp
page: twelve pictures) or `number-pad` (the number pad page: twelve pictures,
and every one of its `names` null, since nothing on it can be pressed from the
page; what is typed there is in no answer of this API). The deck's dictation
page is never told here: while it has the deck's glass, `page`, the pictures
and the names are those of the page under it, and nothing in any answer of
this API says that a dictation is going or has been. Nor is its wallpaper page,
which the deck wears while the screen saver shows: `page` and the names are then
those of the page under it; while that is `main` the pictures are the wallpaper's
own, each key the piece of it in its window, made anew each second, and the
screen's still is the wallpaper's top; under any other page they are that page's;
and what is set for `deck-keys` and `deck-lcd` does not reach the real deck's
glass meanwhile, which is that page's one picture at the main brightness. A change is published once the deck's look has stood
for half a second (a theme's key ignites, the Time Warp door settles, a page flip
rolls in), so the stills follow the deck within about a second. `revision` is a
hash of the content: the same pictures give the same revision, across a restart
too. While no deck is open, and under `--no-hardware`, `present` is false, `page`
and `level` are null and every key is null. With the stills go `names`, what a
press (below) calls each key of the page shown, null for one that cannot be
pressed from there, and `dials`, the dials a press may turn and what each sets
now in words: `{"left":{"sets":"brightness","value":"75 %"},"right":{"sets":"fans","value":"50 %"}}`,
the left `"blades"` with the blades' way while Time Warp is on. They are the
app's own, so the drawn deck never works a name out by itself.

`GET /v1/deck/screen`: the screen as the app last drew it, as one 240 × 128
JPEG at quality 75 (a third of its 720 × 384 each way, its brightness and gauges
in it; 7–8 KB): `{"revision":"…","jpeg":"/9j/…","width":240,"height":128}`,
every field null without a deck. It is made only when asked, at most once a
second; asked again within the second, the same one comes back.

`/v1/state`'s `observed.deck` is `{"revision","page"}` (`page` null without a
deck): poll that and ask `/v1/deck` only when the revision changes. Both are
read-only (a `PUT` is a 404) behind the same Host, Origin and token checks as
every read. Nothing about presses is in them, no press times either. Stills are
made on the deck's own output thread once per picture and kept: the main page's
nine are about 14 KB (19 KB as JSON), the Time Warp page's twelve about 26 KB
(34 KB as JSON); with nothing changing they cost that thread about 2 µs a pass.

## Pressing the deck

```bash
curl -s -X POST http://127.0.0.1:27600/v1/deck/press \
  -H 'Content-Type: application/json' -d '{"key":"theme:ember"}'
```

`POST /v1/deck/press` is what a tap on the case viewer's drawn deck becomes:
exactly one of
`{"key": "<name>"}`, `{"dial": "left" | "right", "turn": <-10..10, not 0>}` or
`{"dial": "left" | "right", "press": true}`, as UTF-8 JSON of at most 256 bytes
with no name twice. A key is named by what it showed (`themes:open`, `themes:back`,
`themes:prev`, `themes:next`, `theme:ember` and each other theme of the deck's
theme page by its own name, `warp:open`,
`warp:back`, `warp:off`, `warp:theme`, `warp:red` and the other eight colours),
never by its number. The press does exactly what the same press on the real deck
does, through the same code, on the deck's own input thread: the theme key opens
the theme page (from the main page alone), its Back and its arrows work while it
is open, a theme is chosen as its key on that page chooses it (with the page open
or not, even while the Time Warp page is on the keys), the Time
Warp key and its page's keys through the same Time Warp value (a choice works
with the page open or not), a dial as a real turn or press of that knob (the
left: the brightness, or the blades' way while Time Warp is on; the right: the
fans' speed, 2 % a click from 10 to 100 %, a press back to 50 %; and while a
slave's fans are on the dial, two presses within 0.4 s step it to the next
of its three ways, as on the real knob: "The fans' dial" below), its ring
riding as for a real turn. The journal says it, marked `(remote)`. The three app
keys, the monitor and screen saver keys and anything for the keyboard are
refused; nothing is ever sent on twice.

Answers come at once: 200 `{"ok":true}` (accepted; the lights follow), 422
`{"ok":false,"error":"refused"}` (anything else; a body with no declared length
or over 256 bytes is refused unread, and the content type alone is never a reason),
429 `{"ok":false,"error":"busy"}` (more than 10 a second after a burst of 10),
503 `{"ok":false,"error":"unavailable"}` (no deck open, or `--no-hardware`). The
route has the access rules of every write: a loopback `Host`, no `Origin`, the
token when one is set. Nothing about a press is kept or shown: not in
`/v1/deck`, `/v1/state` or the frames. The whole contract, with the viewer's
and an embedding page's hops, is in [Viewer API](VIEWER_API.md), "Pressing the
drawn deck".

## The fans' dial

See [MULTI_MACHINE.md](MULTI_MACHINE.md), "The fans' dial".
`desired` in `GET /v1/state` carries `fan_dial`: `{"way": "pc1" | "pc2" |
"sync", "pc1": n, "pc2": n, "sync": n}`, the way the deck's fan knob stands in
and its numbers (10 to 100): this PC's own (`pc1`), its slaves' (`pc2`), and
the one for both (`sync`). The
one for both is not kept from one time to the next: the knob coming into `sync`
sets it to 50, and the knob leaving `sync` sets `pc1` and `pc2` to what it was.
`fan_percent` means what it always
did, what this PC's fans turn at: it is the `sync` number in the way `sync`
and the `pc1` number otherwise, and `PUT /v1/controls` with `fan_percent`
(or `PUT /v1/fans` with a percent) sets that number. A slave's fans
are told the `sync` number in the way `sync` and the `pc2` number otherwise,
never under 20; nothing in the API sets the way or the `pc2` number
(the knob does, and so a press on the drawn deck). `fan-dial.json` in the
state folder holds it; `settings.json` keeps its shape.

## The paired slaves, for the mapper

On a PC set up as a master
([MULTI_MACHINE.md](MULTI_MACHINE.md), "The map over the line").

```bash
curl -s http://127.0.0.1:27600/v1/machines
curl -s -X POST http://127.0.0.1:27600/v1/machines/order \
  -H 'Content-Type: application/json' -d '{"machine":"1","order":"test","picture":"off","device":"","minutes":1}'
```

`GET /v1/machines` gives `{"machines": [...]}`: each paired slave by its
number on this master ("1" to "8", in the order of their addresses; never an
address or a key), `live` (a line to it is up) and `map`, `null` when this
PC holds no map of it, else its kind of `case`, the `test` picture that
stands there and the `test_device` it is for, the `age` in seconds of what
is written down, and its `devices`, each with `name`, `kind`, `lights`,
`place`, `facing`, `turn`, `layer` and `air`, the last five `null` for a device
nobody has placed. The map is this
PC's own copy (`leading.Copy`): a slave tells nothing
([MULTI_MACHINE.md](MULTI_MACHINE.md), "What may cross the network"). A PC
that is on its own gives an empty list.

`POST /v1/machines/order` hands one order to one slave's line: exactly one of
`{"machine", "order": "test", "picture": "all" |
"one" | "split" | "off", "device": "<name>" | "", "minutes": 1..60}`,
`{"machine", "order": "entry", "device", "place", "facing": "out" | "in",
"turn": 0..359, "layer": "outer" | "inner"}`, `{"machine", "order":
"forget", "device"}` or `{"machine", "order": "air", "device", "air": "intake"
| "exhaust" | ""}` (which way a fan blows, as its owner says; `""` takes the
word back), as UTF-8 JSON of at most 256 bytes with no name twice
(`orchestratorgb/link/map_order.py`). `{"ok": true}` means it waits for the line, not that
the slave did it: nothing comes back from a slave. As the order goes out the
app does it on its own copy of that slave's map, which `GET /v1/machines`
then shows. Otherwise
`{"ok": false, "error": "refused"}` (422), `"busy"` (429: more than ten a
second, or eight waiting on that line) or `"unavailable"` (503: no such slave,
or no line to it). The route has the access rules of every
write: a loopback `Host`, no `Origin`, the token when one is set. A test is a
picture's name, never a colour or a frame. The mapper's `size` order (how big
a fan is) is the viewer's own and never comes here: sent here, it is refused
(422) like anything else that is not one of these ([Viewer API](VIEWER_API.md),
"The mapper").

`machine` is a slave's number, `"1"` to `"8"`, or `"own"`:
this PC itself, where the app lights devices of its own map
("This PC's own mapped devices" below). An order for `"own"` is one of the same
four shapes, checked by the same contract word for word, and is handed to no
line: the app does it on this
PC's own map, by the code that does a typed `python3 -m orchestratorgb.map.machine`
command and a master's order on a slave (`ownshow.Shown.order`, the keeper's
`machine.Mapper`), which checks it again as if it had been typed there.
`{"ok": true}` then means it is done, and `GET /v1/own` shows the map as it
stands. `"refused"` (422) is also what the map itself refuses (a place this
PC's case has not, a word on a device that has no entry), `"busy"` (429) the
same ten a second, shared with the slaves' orders, and `"unavailable"` (503)
that the app lights none of them right now, or has not yet looked at what is
plugged in. On a PC with neither `icue-link-hub` nor `it8297-fans`, `"own"` is
no machine and such an order is `"refused"` (422).
Nothing of such an order goes on the network.

## This PC's own mapped devices

For a PC whose config names `icue-link-hub` or `it8297-fans` (above): the app
itself lights what is on its own iCUE LINK hubs and the fans chained on the
second plug of its board's light chip, each by this PC's own map
(`orchestratorgb/engine/ownshow.py`), and none of it is among the lights above.
For whoever draws them:

```bash
curl -s http://127.0.0.1:27600/v1/own
```

`GET /v1/own` gives `{"own": null}` on a PC that has neither part, and else
`{"own": {"live", "follows", "map", "standing", "fans"}}`:

- `live`: the app lights them now. `false` while it lights nothing: where no
  hub can be had (none is plugged in, another program holds one, or one
  fails) and the fans on the plug are not lit either (there are none, or the
  board's light chip cannot be reached). While another program holds a hub,
  or one fails, every hub is left out and the fans on the plug are lit all
  the same; the hubs are asked for again every 5 s. The app's `keeper.log`,
  in its state folder, says why (`left alone: hub ...`, the hub's fault, or
  that the chip cannot be reached).
- `follows`: whose settings light them. `"own"`, this PC's (`scene` and
  `brightness_percent`); `"master"`, a master's beat, on a PC paired as a
  slave; `null` while they are not lit, or show the still colour because
  nothing can be played.
- `map`: `null` until the app has looked at what is plugged in, else what `GET
  /v1/machines` gives as a slave's `map`, from this PC's own map file as it
  stands (`python3 -m orchestratorgb.map.machine`) and what was found plugged in: `case`,
  `test`, `test_device`, `age` (always 0: the file is read as this is asked)
  and `devices`, each with `name`, `kind`, `lights`, `place`, `facing`,
  `turn`, `layer` and `air`, the last five `null` for a device nobody has
  placed. Never a serial: a device's name begins with four letters of what it
  is plugged into, its hub's, or `8297` for a fan on the board's plug, whose
  number is then its place along the chain (`8297-1` is the one nearest the
  plug). A fan on the plug is a plain fan of its size, `fan120`, `fan140` or
  `fan200`: one ring of as many lights as the config's `chain` gives it.
- `standing`: what their lights stand on, or `null`: the `beat` event's
  own shape, `{"ahead", "settings", "before", "came_from", "since"}`, from the
  memory they are lit from. With it and the map a reader draws each row as the
  app sends it (the devices whose names begin with the same four letters: a
  hub's, or the chain on the plug): `follow.Following((settings, before,
  came_from, since)).frame(show time, lights, row_of)` with `rig.row_of` for
  that row's devices, at this PC's monotonic clock plus `ahead`. Two things a
  row shows are not in it: for the first second after the settings are first
  known it still shows the still colour, while the hubs' fans are set; and
  while a test picture for the map stands (`map.test`), it shows that.
- `fans`: what the fans on its hubs go by, or `null` while no hub is held, and
  so always on a PC with no hub (what turns the fans on the plug is not the
  app's). `{"by": "coolant"}` where a hub has a liquid cooler:
  the app's curves by its coolant, and `fan_percent` reaches no fan.
  `{"by": "dial", "percent": n}` where a hub has one and this PC follows a
  master whose fans' dial says a percent for it: that percent, and never less
  than a hot coolant asks.
  `{"by": "number", "percent": n}` where no hub has one: this PC's own fan
  number, `fan_percent`, as the percent the fans are sent (never under 20;
  100 while a deck's Tornado Mode blows).
  `{"by": "nothing", "percent": 70}` where no hub has one and the number
  cannot be read, or where a hub has something plugged in of a kind the app
  has never heard of (it may be a liquid cooler, so "no hub has one" is not
  known; the keeper's log names the channel): every fan held at 70. This is
  the rule while every reading comes:
  when a hub's speeds, or a coolant that should come, have not been read for
  ten seconds, the fans are sent 70 % or what they had, whichever is more.

The frame stream's `event: own` carries `standing` alone, so a reader need
not poll for a change of theme. `GET /v1/own` sets nothing: the theme and the
brightness are `/v1/controls`, and the fans and the pump on its hubs go by
the app's own rule. The map is changed with `python3 -m orchestratorgb.map.machine` on that
PC, or by the mapper's page through `POST
/v1/machines/order` with `"machine": "own"` ("The paired slaves, for the
mapper" above). Either way it is the map's file that is written, and `map`
here is read from it at every asking.

## The show's clock

For a program on the same PC that draws with the lights (the screen saver's
picture does):

```bash
curl -s http://127.0.0.1:27600/v1/show
```

`GET /v1/show` gives `{"show": s, "stopwatch": m}`: the show time, the one
clock every light of the show goes by (`beat.ShowClock`,
[MULTI_MACHINE.md](MULTI_MACHINE.md)), as it was at `m`, a reading of this
PC's `time.monotonic()`. Every program on a PC reads that stopwatch the same,
so the show time at any later reading is `s + (that reading - m)`; a reader
keeps the difference and asks again now and then. `{"show": null}` where the
app has no show clock (its wall clock is not set, or it runs without its
workers). It sets nothing and tells nothing but the time.

## Command and connection behavior

Writes return **202 Accepted** after validation and atomic persistence. Worker
application happens asynchronously; inspect `/v1/state` for acknowledgement and
availability. Invalid input returns 422, unknown IDs/routes 404. Malformed HTTP
framing, missing JSON Content-Type and
oversized bodies are rejected. No command accepts arbitrary paths or shell code.
A lighting batch validates in full before accepting any member. Cross-device
hardware writes cannot be simultaneous. Concurrent clients use last accepted
setting per control/device; unrelated settings are preserved.

Defaults bind only to `127.0.0.1`. Local host/container clients can use that address
when they share the host network namespace. Remote/container bridges need an
explicit binding and bearer token; the app does not alter a client's network.
Set `RGB_API_HOST`, `RGB_API_PORT` and `RGB_API_TOKEN_FILE` in
`~/.config/rgb/environment`, then restart `rgb-app`. Use a token file containing
at least 32 random characters, mode 0600. A non-loopback bind without a token is
refused. All endpoints require `Authorization: Bearer ...` when a token is set.
Use a trusted private transport or TLS proxy for remote connections; the server
itself speaks HTTP. Browser cross-origin access is disabled. Future browser UIs
can use their own backend to call this API.
