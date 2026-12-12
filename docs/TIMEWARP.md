# Time Warp: what we found

Time Warp is Corsair's frozen-blade look for the iCUE LINK fans. This page is for
whoever picks it up for a theme: what it can do, what it cannot, and why.

**Where it stands.** The app can switch Time Warp per fan, tested and proven on real
fans. No theme uses it. The deck has a page for it: every fan the theme lights, held
in one colour or on the theme's picture ([the deck's page](#the-decks-page) below).
While they are held the left dial sets which way their blades seem to turn. Nothing
is sent to the hub while no scene asks and nothing is chosen there. The RAM and the
board's three lights stand in a picked colour too
([below](#the-ram-and-the-board-in-the-picked-colour)). A slave follows the page: its
fans freeze in a picked colour, and on the theme's picture ([below](#on-a-slave)),
which nobody has seen on a slave's fans yet.

## What it is

Time Warp is a switch inside each fan, not a pattern the app sends. The fan's own
controller flashes its LEDs in step with its own blades, so the blades look frozen,
or slowly turning either way, while the fan really keeps spinning. The PC only
tells the hub, per fan: off, frozen, turning clockwise or counterclockwise; a
speed (slow, medium, fast); single or double blades.

## Using it in a theme

A scene asks every frame, like a color (`orchestratorgb/engine/timewarp.py`, `Frame.warp`):

```python
frame.warp[18] = timewarp.frozen()
frame.warp[13] = timewarp.turning(clockwise=False, speed=timewarp.FAST)
```

A fan left out is not in Time Warp. The engine does the rest:

- sends only the fans that changed, and all of them again after the hub comes back;
- leaves out a fan the owner lit some other way, and a fan a theme switch is still
  fading;
- keeps a frozen fan's numbers fixed while the brightness knob turns;
- sends a frozen fan up to five times the numbers, where 0-255 has room, to make
  up for its dimness: from the hub's answer that takes the fan until its answer
  that lets it go, so the numbers do not move as the scene lets go while the hub
  may still hold it, and 0.4 s after the let-go at the latest (`warp_made_up`).
  A fan let go before the hub took it never gets it;
- takes every fan out of Time Warp when the app stops.

`tests/warp_check.py` holds a scene's frames to the limits below. Run a theme's
frames through it (`tests/test_timewarp.py` shows how).

## The deck's page

A page on the deck turns Time Warp on across all the fans at once, in one of nine
colours or on the theme's picture. It is fan-wide and separate from every theme: the
themes do not use Time Warp.

The key right of the screen saver key (key 8) opens it. The page then has all twelve
keys until Back; no other key does its own job meanwhile, and nothing closes it by
itself. The dials work as ever until something is chosen; then the left one turns the
blades ([below](#the-left-dial-while-time-warp-is-on)):

| | | |
| --- | --- | --- |
| red | back | white |
| orange | off | pink |
| yellow | current theme | purple |
| green | cyan | blue |

Back only leaves the page. Off gives the fans back to the theme. A colour holds
every fan the theme lights in that colour; current theme holds them on the picture
they show, and a second press takes a new picture. Choosing does not leave the page.
What was chosen lives in memory only: after a restart Time Warp is off.

The colour keys and the theme key are fans, running while not chosen and standing,
framed, while chosen; the theme key's fan is lit in the theme's own colours, over the
word THEME. Back is an arrow and Off a power mark over the word OFF, so neither is
taken for a colour. On the main
page key 8 shows a fan lit as the fans are held (in the theme's colours for its
picture), its blades standing while they are held.

On the fans, by the limits below:

- a colour chosen while the fans move: they fade into it over half a second with
  nothing asked, and are asked from the first frame it stands still;
- another colour, or the theme's picture, while they are held: one step on one frame,
  asked throughout. A fade would strobe; the one flash is the price;
- the theme's picture: the fans keep the colours they show on that frame. While a
  theme switch still fades, it is taken on the first frame after the switch;
- off: nothing asked from that frame, the numbers kept 0.4 s, then a fade back to the
  moving theme over 0.6 s. A choice in the 0.4 s steps and asks again; one in the
  fade starts from what the fans show;
- a theme switch while a colour is held does not reach the fans. The theme's picture
  is let go as by off, and the new theme's is taken once the switch is over;
- a fan the owner lights another way through the API is left alone.

The layout and colours are `orchestratorgb/devices/deck/warp_menu.py`, the pictures `warp_keys.py`, the
page and its keys `warp_page.py`, the fans `fanhold.py` (`engine.run` applies it
after the scene and a switch and before a fan's own setting, and `warp_asked` keeps
its fans in through a switch). `tests/test_fanhold.py` holds that a new place
reaches the fans no sooner than 0.8 s after the last and that Off is never held back,
and `tests/test_warp_page.py` that the page lets no key through.

### The RAM and the board in the picked colour

While the page holds the fans in a colour, both RAM sticks (all ten lights) and the
board's three sections stand in that same colour, the numbers of `warp_menu.COLORS` as
they are. Nothing else follows: the case strip with the power button, the keyboard, the
mouse, the pad, the headset stand and the deck keep the theme. The theme's picture is
not matched (the fans then show the theme's own colours, and so do these lights
already), and Off is the theme again.

These lights are not in Time Warp, so their light may move, and it moves with the fans:

- a colour chosen while the fans move: the RAM fades into it over the fans' half second.
  A section of the board cannot fade (about seven changes a second at best), so all three
  step, when the fans are half turned;
- another colour while they stand in one, or a colour while the fans hold the theme's
  picture: one step, as on the fans;
- the theme's picture while they stand in a colour: one step back to their own look, as
  the fans step onto the picture;
- after Off they keep the colour while the fans rest (0.4 s). The RAM fades back to
  the theme over the fans' 0.6 s. The board returns to the theme's fades when the fans
  are half turned. In the kept Beads the lower sections hold the colour another 0.8 s
  and 1.6 s. In the trial they wait 1.2 s and 2.4 s for the drop to reach them.
- The RAM's swaps keep going under the colour. In the Beads trial the sticks return
  to the two strings of pearls where they are in the rain. In the Ember trial
  the sticks return to the passing glow, and all three board fades start together.
- the brightness set for one of them through the API stays, and one set to a colour of
  its own there is left alone, as a fan is. The RAM follows the main brightness too,
  which is full while Time Warp is on (below).

They stand in the colour at full numbers, and a fan in Time Warp looks about a fifth as bright as
a normal one (the limits, below), so the RAM and the board look brighter than the
fans beside them. Nothing is dimmed to hide that. No colour has been checked on these
lights by itself, and the board's bottom right light has shown a yellow-green as orange
(in firefly).

Tried on the live app by pressing the page's keys through the drawn
deck's door, and read back from what the two workers say they sent (nobody watching the
lights): a colour pressed from the moving theme, the board whole in it 0.29 to 0.35 s
after the press and the RAM 0.50 to 0.56 s, where the fans' fade is over at 0.5; a
colour pressed while one is held, or from the theme's picture, both within 0.2 s; Off,
the RAM back on its pair about 1.1 s after the press, the fans at 1.0.

`orchestratorgb/engine/warp_match.py` is all of it: `chosen` reads the choice from what the engine
says it plays (`telemetry.playing`, once a frame), and a `Tint` in each worker follows
it (`ram.RamOutput`, `case_strip.board_wanted`). The board decides a step 0.15 s ahead
and the RAM paints its tint 0.1 s ahead, about what each takes to show a change
(`case_strip.BOARD_LAG`, `ram.TINT_AHEAD`).

### On a slave

A slave follows whatever the page holds on the master, by the beat
([MULTI_MACHINE.md](MULTI_MACHINE.md)). QX and LX fans there can be put into Time Warp;
RX fans cannot (their hub refuses), and a cooler is never asked.

- **A colour**: every light there takes the colour, still and at full
  numbers, and the fans that can go into Time Warp.
- **The theme's picture.** The master says the show time of the frame its own fans
  took their picture on, and the slave holds its own fans on its own picture of that
  same moment: the fans that can go into Time Warp stand still on it, lit up to five
  times its numbers once their hub has them in (the same make-up as on the master),
  and every other light there goes on with the theme, as the RAM, the board and the
  desk do on the master. The theme key pressed again is a new picture on both PCs; a
  change of theme lets both go and takes the new theme's when it is over; Off gives
  both back. MULTI_MACHINE.md, "Time Warp on the theme's picture", has how it crosses.
- **The left dial** turns the slave's blades with the master's, in a colour or on the
  picture: the beat says the place the master's held fans are asked,
  which waits 0.8 s after their last change as they do
  ([below](#the-left-dial-while-time-warp-is-on)), not the dial's own.

A slave whose code does not know that message yet goes on with the theme, and the
master's log says that it does not know the message. **Nobody has seen the picture
held on a slave's fans.**

### The left dial while Time Warp is on

While a colour or the theme's picture is held, the page open or not, the left dial
sets which way the held fans' blades seem to turn. It has seven places in a row:
counterclockwise fast, medium, slow, standing still, clockwise slow, medium, fast
(`warp_page.TURNS`). Turning it right goes toward clockwise, a press stands the blades
still again, and Time Warp always goes on standing still. Another colour or picture
keeps the place; Off forgets it.

A place is five clicks, an eighth of a turn (`STEP_CLICKS`). Each change is one
request to the hub for every fan the page holds, and while the hub applies it (about a
quarter of a second for all twelve) it holds every fan's colours and the rest of its
work waits, so a dial that changed it on every click would keep the hub busy for as
long as it turned. So the fans are asked a new place no sooner than
0.8 s after their last change (`timewarp.MIN_STATE_S`, in `fanhold.Hold`): after they
were first asked, after the last place, and after a fan given back through the API.
The newest place wins and none waits in a queue: a quick turn across several places is
one change at once and one 0.8 s later, and a place passed on the way is never asked.
The dial itself and its gauge are at each place as it is turned; the fans follow. Off
is never held back: it ends the hold. The held fans are still meanwhile, so the hold
shows on none of them. Their colours do not move for a change: only the setting goes
to the hub.

The page is not held to the hub's budget for scenes (holds of 600 ms at most in any
10 s, `timewarp.BUDGET_MS`): going on, one place and Off are already three requests for
all twelve fans, about 830 ms, and a hand on the dial can make one every 0.8 s. The
budget keeps a scene's holds rare, for no fan gets a new colour while the hub applies a
request and a scene's other fans are moving. The page holds every fan the theme lights
still, so its holds show on none of them. What waits for one is the hub's other work:
a fan lit another way through the API, the once-a-second readings and
a change of fan speed (one thread writes to the hub, so each waits through an apply:
`keeper.Keeper.play`), each one hold at most.

The LCD's left gauge shows the place instead of the brightness: the tube runs from the
top of its groove to the right for clockwise and to the left for counterclockwise,
the theme's light runs along it that way, the fan above it turns the same way at
about the blades' speed, the word in the middle is the speed (or STILL), and under
TIME WARP stands the way. The dial's light ring is the themes' and is unchanged.

Every light is at full brightness while Time Warp is on. The held fans already get all
there is (the make-up), so the knob would only dim the RAM, the keyboard, the mouse, the
pad, the headset stand and the deck's own keys and screen; the case strip and the
board never follow it. The brightness the app saves is not touched: when Time Warp goes off the
lights stay at full while the fans rest, then come back to it as the fans fade back to
the theme (`Warp.brightness`), and the dial is the brightness again. So an app restart
in the middle (Time Warp is then off) comes back at what the dial last set, never at a
100 % nobody chose. `controls.BRIGHTNESS_BACK = False` makes Time Warp set the saved
brightness to 100 as it goes on, as a press of the dial does, so Off and a restart
both come back at 100 %. The right dial is the fans' speed throughout.

## The limits, as seen on the fans

| Limit | What was shown | What was seen |
| --- | --- | --- |
| **The light must not change at all** | Frozen fan under ember's flicker | rough: it goes in and out |
| | Frozen fan, still color | perfect |
| | Frozen fan, light breathing slowly (5 s) or drifting in color (8 s) | a violent strobe |
| | Frozen fan, one jump of brightness every 2 s | calm, but a flash at the jump |
| | Frozen fan, a patch hopping one LED once a second | a quick bright flash, then still again |
| **It is about 5 times dimmer** | Frozen at full numbers beside a normal fan at 22 % | about the same |
| | Fan at 1,700 against 1,000 RPM | at most a little brighter in the middle |
| | Double blades against single | the same |
| | Speed slow against fast | the same |
| **Double blades are not crisp** | Frozen, double | wispy |

So a frozen fan can hold any still picture, each LED its own color, but the picture
cannot move, and every change costs one bright flash. A scene has to put the exact
same numbers on such a fan every frame, from the frame it asks until 0.4 s after it
lets go.

What else was seen:

- Frozen works on QX fans and on an LX fan seen through the glass (from the
  front of the case that LX still seemed to move). Both turning directions work.
- A fan that is not named in a request keeps what it had.
- A change costs time: the hub takes about 25 ms plus 21 ms for each fan in the
  request, and no fan gets a new color meanwhile. One fan is about 45 ms, all
  twelve about 270 ms. So a scene keeps each fan's setting, off included, 0.8 s at
  least (`timewarp.MIN_STATE_S`), and its holds to 600 ms in any 10 s
  (`timewarp.BUDGET_MS`); `tests/warp_check.py` checks both. The deck's page keeps
  the first for its dial's places but never holds Off back, and is not held to the
  second ([why](#the-left-dial-while-time-warp-is-on)).
- Corsair's own fan package gives 2,000 RPM as the speed above which the look stops
  on a QX. Not tested.

## Why it cannot do more

- **Colors while frozen.** The flash on a color change is the fan's own reaction.
  The hub's firmware only starts or stops Time Warp when told to; a color update
  goes to the fan as an ordinary lighting message.
- **Brightness.** The hub passes a fan three numbers only (mode, speed, blades) and
  refuses any other value. How long each flash lasts is decided inside the fan.
- **The fan's firmware.** Corsair has never published it. Its own packages for the
  QX and LX say these fans have no update path, so there is no file to change.
- **Our own strobe through the hub.** Our shortest flash is one hub update, about
  10 ms; the fan's own is about 2 ms. At 1,000 RPM a blade crosses more than a
  whole gap in 10 ms. A QX at its slowest (400 RPM, measured) crosses half a gap:
  soft ghost blades at best, flickering about 47 times a second, and drifting,
  because nothing tells the PC where the blades are. An LX cannot even match.
  Never tried on the fans.
- **The hub's speed.** It accepts a new update about 8 ms after the last, about 100
  a second (measured). Whether that is real work or a fixed beat in its
  program is not known.

## Underneath

`linkhub.Hub.set_warp` is how the app sets it on the hub, on the keeper's one
thread for that hub and behind the frame that asked it (`keeper.Keeper.play`).
In Corsair's protocol Time Warp is
"playback strobing": hub file `0x37`, four bytes a fan (channel, mode, speed,
blades), then "apply" (`15 01`). The names and numbers come from iCUE 5.49.34's
own protocol library, and the hub's firmware 4.1.656 agrees.

## Loose ends

- Whether the hub keeps a fan's Time Warp by itself when it is handed back (the keeper takes every fan out first).
- Why the hub needs 8 ms between updates.
- The 3D case viewer does not know about Time Warp. It would draw a frozen fan
  spinning, and brighter than it looks.
- The make-up's hand-over, not yet seen on the fans. While the hub applies a change
  it holds every fan's colours, and the first frame it takes after is the newest one
  made before the engine heard its answer. So a fan just let go still gets the
  made-up numbers for a frame or two (10 to 20 ms at 95 fps), up to five times too
  bright where there was room for make-up (a held picture; every page colour has a
  channel at 255, and the page holds at full brightness). A fan just taken gets them
  the same frame or two late: its one change while frozen. If the hub
  has not answered the request that lets a fan go 0.4 s after the let-go, the
  make-up ends then: while the hub is still applying it the change waits with every
  colour, but after a request the hub refused, a fan it may still hold gets the plain
  numbers (one flash). A fan is set on the hub only behind a frame
  that asked it, so a fan goes in with its still light already on it.
- The left dial's turning places: each has been seen on real fans, and medium is a
  speed of its own; whether a change of setting shows on a held fan (a flash, a jump
  of the blades) is not known. Clockwise is Corsair's, as a row of fans was seen face
  on; a fan seen from its back should seem to turn the other way. A new place waits
  0.8 s after the fans' last change, so a quick turn reaches the fans in two steps;
  that has not been seen on the fans.
- The scene called `timewarp` in `anims.py` is an older experiment and
  has nothing to do with any of this.
- The app does not start when the saved theme's name is unknown to it, so a
  look-test that leaves such a name saved takes the lights down.
