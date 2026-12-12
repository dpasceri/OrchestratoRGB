# Windows: the keeper

**A stand-in.** Without iCUE, a hub left to itself runs its fans loud.
Where the app does not run, one small program keeps the hubs:
`orchestratorgb/engine/keeper.py`, on top of our own file for the hubs. When the app runs
on the PC as a slave, the keeper goes; the end of this page says how.

**It also follows a master**: on a slave, from the master's first beat on,
the keeper shows the master's theme and not the still colour. "Following
the master" below has all of it. What comes first on this page is the
keeper before any beat has come, and its fans and pump at all times.

## What it does

Every second, on every hub it holds:

- reads the speeds and the temperatures;
- sets the fans from the coolant's temperature;
- shows one still colour.

The pump is given its speed at the take-over, 70 percent, before anything
else is written, and is in every speed write after: our file for the hubs
insists on that, not the keeper. The power supply's own fan is never
written.

### The two curves

Straight lines between the points, flat outside them. A new speed is sent
when it differs by 2 percent, or by 1 once it has stayed for half a minute.

| Coolant | 30 C and under | 31 | 32 | 33 | 35 | 37 | 42 | 45 and over |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **The hub with the cooler: its fans** | 20 % | 25 | 30 | 35 | 50 | 60 | 80 | 100 |

The first seven points are the curve iCUE was seen to run for a cooler's
fans ([baseline.md](baseline.md), part 3), point for point; the last point
is ours: iCUE's stopped at 80 percent.

| Coolant | 27 C and under | 28 | 29 | 30 | 32 | 34 and over |
| --- | --- | --- | --- | --- | --- | --- |
| **Any other hub: its fans** | 55 % | 62 | 70 | 78 | 90 | 100 |

**This one is a stand-in.** iCUE can run these fans from the processor's
temperature. A program cannot read that on Windows without a driver, so
they follow the coolant too. The points were placed on one PC: at rest 55
percent turned these fans where iCUE had them, and with every core of the
processor busy the coolant levelled at 29 C, where iCUE's curve had them at
its top, 70 percent. Past that the stand-in goes on up to 100, which iCUE's
curve for them did not: when in doubt, faster.

What it cannot do: the coolant warms with the room as well as with the
processor, and hardly at all with the graphics card. In a warmer room the
stand-in turns these fans faster than a curve from the processor would;
while only the graphics card works hard it turns them slower than a curve
from the card's own heat would.

### When something goes wrong: louder, never hotter

- If the coolant's temperature cannot be read, or a hub's speeds stop
  coming, for 10 seconds: every fan on every hub goes to 70 percent, or
  stays where it was if that was faster.
- If that cannot be sent, or a hub stops answering: every hub is handed
  back and runs itself (seen on one PC: the pump at about 2,030 rpm, the
  fans of the hub without the cooler at 1,800 to 2,140), and the keeper
  tries again five seconds later.
- It listens to every hub before it takes any. If one of them is
  answering another program, it touches none, and the log says "left
  alone" and why.
- It needs no hub, and what it lights on no hub never waits for one: the
  graphics card's lights, the board's own light and the cooler's screen,
  which it lights while it follows the master. Where it has any of those
  (on Windows it does), it goes on whatever the hubs do (none plugged in,
  another program answering one, a hub that fails): the hubs are left out
  together, the log says why once, and every five seconds they are asked
  for again and taken as it runs once every one can be had. Only where it
  has nothing at all to light (on Linux the keeper run by itself is handed
  none of those three) does it stop there, say why ("no hub is plugged
  in", "left alone" with the held hub's words, or the hub's fault), and
  try again every five seconds.
- It hands back whenever it stops. Killed outright, or at shutdown, it
  cannot; the hub then takes itself back half a minute later
  ([hub.md](hub.md), "The real hubs, with iCUE quit").

These are held by `tests/test_keeper.py`, against the made-up hubs with a
made-up clock. On real hubs none of these faults has been seen.

### The light

One still colour, sent once a second. With no colour chosen it is a soft
white at half (red 128, green 112, blue 96). The colour is in one small
file, and the keeper takes a change up within a second:

```
%LOCALAPPDATA%\rgb-hardware\keeper.json        {"colour": [0, 110, 255]}
```

## Following the master

The master's app calls its slave all the time and says on every beat what
it plays: the theme, the show time it was chosen at, the brightness, Time
Warp. `orchestratorgb/link/follow.py` turns that and the show time into a plain picture
for a row of lights. The keeper puts the two together.

**When it follows.** Every five seconds the keeper asks whether this PC is
set up as a slave and holds a pairing (`role.read()`, `pair.kept`). If so
it starts the beat's listener (`beatlink.Listener`) with what the pairing
kept; the key is read by the beat's own file and by nothing of the
keeper's. So a PC paired while the keeper runs follows without a restart,
a pairing made anew gets a new listener, and a PC set back to "on its own"
stops listening.

| | What the lights show | Does it listen |
| --- | --- | --- |
| A PC on its own, or a master | the still colour, once a second: the keeper as above | **no: no listener is started and no network is asked** |
| A slave whose master has not said a word yet | the still colour, once a second, packet for packet as above | yes, on its one wired address, the beat's port, for the master's address alone |
| **From the first beat on** | **the master's theme**, each hub its own row, drawn from the show time at the hub's own pace | yes |
| **The beat stops after it had come** | the master's theme still, from this PC's own clock and the last settings. Not the still colour | yes |
| The picture cannot be drawn (a fault in it) | the still colour again, until the keeper is next started or paired anew | yes |

**How a hub is lit.** Each hub has a thread of its own. It reads the show
time, draws the row for it (`Following.frame(the show time, that hub's
lights)`), sends it, and draws the next: no frame waits for a hub.

**The fans and the pump come first, and are decided as before.** The rule
that decides a hub's fans is one function, `set_fans`, used whether or not
the master is followed: the same curves, the same steps, louder after ten
seconds without the coolant or a hub's speeds. What differs while following
is only how the readings are asked:

- one question behind each frame and never two, so the lights do not wait
  for a reading;
- the coolant's temperature every second, the speeds every fifth;
- **a hub without a pump is not asked for its temperatures at all while
  following.** Nothing is done with them: the coolant is on the hub with
  the cooler;
- if drawing does not keep up, a reading that has taken half a second is
  asked to its end in a row and the lights wait for it. The lights give
  way, never the fans;
- a hub that stops answering, or a speed that cannot be sent, hands every
  hub back, as before; when the keeper holds them again it follows again.

No fault of the beat's reaches the fans. A listener that cannot be started
(the network not up yet, a key file that others may read) is said in the
log once and tried again five seconds later, and the keeper goes on as it
was.

**What it writes to its log while it follows**
(`%LOCALAPPDATA%\rgb-hardware\keeper.log`):

- once a minute, for each hub the frames a second and how late a frame was,
  usually and at the most; the beats heard and missed and whether a line is
  live; how often the coolant and the speeds were read and how often they
  did not come whole; and what the minute cost, the processor and the
  memory;
- what the master told, when it changes: the theme with the show time it
  was chosen at, the brightness, Time Warp. While only the brightness
  moves, at most a line every two seconds;
- the readings every ten seconds and every speed order, as before.

**Proven on the made-up hubs**, with a clock of their own (every packet a
hub is sent moves it on, so no real time passes and each hub can have its
thread): a test for each line of the table above and for each point of the
list, among them:

- before any beat a slave's keeper sends the hubs the same packets as a
  keeper on its own, one for one;
- **the fans' speed orders are the same with and without a beat**, through
  a coolant that warms to 35 C and cools again;
- every frame is the picture of the show time it was drawn at, and a minute
  after the last beat it still is;
- a real caller and a real listener on this machine alone, followed
  through the keeper as Task Scheduler runs it.

## Time Warp

The switch itself is in the hub file (`linkhub.Hub.set_warp`), and what a
hub answers to it is in [hub.md](hub.md): it takes it for a QX and an LX
and refuses it for an RX.

What the keeper does while it follows the master:

| The beat says | The keeper |
| --- | --- |
| Time Warp on | sends the master's colour to every light, and **then** puts each hub's QX and LX fans into Time Warp with the blades' way the beat carries. From then on the colour goes out byte for byte the same: the light of a fan in Time Warp must not change at all |
| the blades another way (the master's left dial) | one new setting for those fans; the light does not change |
| another colour | one step of the light; the fans stay as they are |
| Time Warp off | takes the fans out **first**, and only then lets the theme's light move again |

- **An RX is never named**, nor the cooler. An RX shows the colour and
  nothing more.
- **The fans come out whenever the keeper stops following** (the PC set on
  its own again, a new pairing, a picture that cannot be drawn), at every
  hand-back, at the program's end, and once at every take-over: a program
  that died with a fan in Time Warp would leave it flashing by itself. The
  last of these the keeper does on any PC, a slave or not.
- When the beat stops while Time Warp is on, the fans stay in it under the
  still colour, as the lights stay on the last settings.
- A hub that will not take a setting is asked once, not once a frame; it
  is said in the log with the hub's answers, and no hub is handed back for
  it. A taking-out that a hub refuses is tried again every five seconds.
- The fans' speeds are the keeper's throughout and are not held for Time
  Warp.
- The log has a line for every change: which hub, on or off and the
  blades' way, the fans named, and that the hub took it and in how many
  milliseconds, or its answers when it did not.

Held by tests on the made-up hubs, which answer as the real ones were
heard to.

**What a hub does at a change** (seen on one PC's two hubs): it takes about
100 ms to put four fans into Time Warp and about 185 ms for eight. In the
second Time Warp is switched on, or its colour changed while it is on, two
frames of each hub have been seen about 85 ms late, the frame's first
packet answered after about 82 ms, where the latest frame of a minute is
usually 13 to 18 ms. That comes with the switch, not with the theme, the
card or the screen, and nothing of it can be seen: the lights are one still
colour then.

## The map's test pictures

`orchestratorgb/map/machine.py` holds a machine's map and makes the test pictures a
person tells the devices apart by; the keeper is what shows them on its
hubs.

- **What it writes down.** Each time it takes the hubs: `found.json` in its
  folder, for each hub in order every device's name (four letters of the
  hub and its channel), its kind and its lights. No whole serial is in it.
  `tools\windows\devices.py` makes a person's list from it and from the
  map, with no hub touched.
- **What it shows.** Once a second it asks whether a test stands
  (`python -m orchestratorgb.map.machine test all`, `test one AB12-3`, `test off`).
  While one does, each hub shows that picture, the same bytes again and
  again, in place of the master's picture or the still colour. A fan in
  Time Warp is taken out of it first. When the test ends, by its time or by
  `test off`, the keeper goes back to what it showed, Time Warp with it.
  The fans and the pump are kept all the while, and no fault of the map's
  reaches them.
- A test counts as ended when it is not there twice running, so a second
  later than its time. That is for Windows, where a file cannot be read at
  the instant another program writes it anew.
- **It writes no place.** Where a device sits is `machine set`, by whoever
  saw the lights.

Held by tests on the made-up hubs, and the list by tests of its own.

### The split picture

`python -m orchestratorgb.map.machine test split` lights every device to show how it
is turned, and `test split AB12-3` one device with the rest dark
(`machine.py` and `kinds.py` make the picture; the keeper shows it):

- **"split" is one white light at the bottom of a device's outer ring,
  with a short green tail beside it** (two lights, three on a ring of 20
  and four on one of 24), and every other light dark. A QX has two outer
  rings, one on each face, and shows it on both at the same spot; its two
  inner rings are dark, and so is an LX's inner one.
- The tail is there because one light alone looks the same in a mirror:
  with a fan's facing wrong in its entry, the tail is on the other side.
- **The picture is drawn from where the map says each light is.** A device
  with no entry is lit as one screwed on upright with its lit face seen. A
  device with an entry is lit by the entry's turn and facing: when the
  entry is right, the white light is at the bottom and the tail on the side
  every device's is. A person turns the entry from the master's page, and
  so the real lights go round, until the real fan looks like the drawn one,
  which never turns.
- **A QX has rings on both faces, each running clockwise seen on its own
  face.** Seen from the lit face its back rings are counted the other way
  round, so all four rings are lit on the same side. A QX's first light is
  at half past four on its own face (135 degrees), not on top.
- **For the cooler alone** the white light and its green tail meet half way
  up the place's side, green above and white below. The cap and every fan
  have the white light at the bottom.
- **The cooler and its screen cap are two devices for the map.** The hub
  counts 44 lights on the cooler's channel and none on the cap's; the
  keeper gives the cap's 24 back to the cap (`kinds.apart`, a few lines in
  `say_found`), so `found.json`, the row for a test picture and what the
  mapper is told give the cooler 20 lights (`titan`) and the cap 24
  (`cap`). The row on the hub is as it was: the cooler's 20 and then the
  cap's 24 where the 44 were. That the cap's 24 are the last of the 44 was
  seen on one cooler, the cooler alone and the cap alone each lit from the
  master's page.
- **The keeper's part:** the row it hands `machine.picture` says each
  device's kind beside its name and its lights, so a device is cut into the
  rings its hub says it has; and it keeps a test picture for as long as the
  order stands **and the map says the same of the devices it shows** (the
  order's `sits`), so the picture is made anew when an entry is turned.
  With a split standing the map is read at every asking too.
- Whether a fan is intake or exhaust is said from the master's page as
  well: it comes over the line as a fifth message of the mapper's (`air`),
  which the slave's `machine.Mapper` writes into the fan's entry. A keeper
  ends the line over a message whose name it does not know.

Proven on the made-up hubs: every QX in rings of 12, 12, 6 and 4 with the
white light and its tail on its two outer rings and its inner two dark,
every LX in 12 and 6 with the 6 dark, an RX in 8, the cooler in its own 20
and its cap in its 24 as two devices; one device named, every other dark
on both hubs; fans in Time Warp taken out for it; the fans and the pump as
always.

**The tests' clock.** The keeper's wait is a thing a test can hand it, and
the made-up clock hands it one that comes back when that clock has moved on
a fifth of a second, which is how a real keeper waits by the real one.

**On Windows a file cannot be replaced or deleted at the instant another
program has it open.** The keeper reads the order once a second, so
`machine.start_test` and `end_test` can be refused for that instant, and
the keeper's own read can find nothing for one second. The keeper rides its
side out; `machine.py` tries again for up to a second when Windows refuses.

## The master's mapper reaches a slave

The master has a page, the mapper, on which a person chooses one of a
slave's devices, sees it light up there alone, and says where it sits
(MULTI_MACHINE.md, "The map over the line"). Its messages come over the
beat's line, and the keeper hands its listener this machine's map, in
`orchestratorgb/engine/keeper.py`:

1. **One `machine.Mapper` for the keeper's life**, on the folder the map is
   in (the one `machine.order` is asked with), and on the keeper's own wall
   clock.
2. **At every take-over it is told what was found**: every device of every
   hub in the hubs' order, lit or not, as `found.json` has them.
3. **The listener is handed it.** A PC on its own makes the mapper too, and
   no master can reach it: nothing listens.
4. **While it follows, the keeper asks whether a test stands four times a
   second**, at every look of its main thread. A person clicks a device at
   the master and looks at the slave; a second's wait is felt. Before it
   follows it asks once a second.

A test the master orders is written by the mapper as `machine test` writes
one, and an entry as `machine set` writes one, so the keeper shows the
first as it shows any and never writes the second itself.

**Proven on the made-up hubs:**

- A made-up master sends `beat.test('split', a device of one hub, 5)` and
  then `beat.entry(...)` through the keeper's own mapper: that hub shows
  that device alone and the other hub goes dark, the entry is in the map
  file as if typed at the slave, the answer is a map with all the devices, and
  `test off` brings the master's picture back.
- **The same over a real line**, on the PC's own loopback address: a real
  `beatlink.Listener`, made by the keeper, and a real `beatlink.Caller`. By
  a real clock the picture stands on the made-up hub **less than half a
  second after the order was sent** (the test fails at half a second).
- One mapper for every listener the keeper ever makes (a new pairing makes
  a new listener and hands it the same one).
- Four asks a second while following and one a second before.

Asking whether a test stands costs about a fifth of a millisecond each time
(measured on one PC); the minute line counts the asks.

**The tests, steadied.**

- Steps that pair or unpair in the middle of a run are tried again when
  Windows will not replace a file that is being read.
- Both made-up hubs' packets move one made-up clock on, so a thread Windows
  holds for a few real milliseconds sees half a made-up second go by, and
  the keeper's patience (half a second without a frame, then the rest of a
  reading's questions in a row) can run out by the made-up clock alone. So
  the test of "one question behind a frame" holds the patience out of the
  way; the next test is the patience's own.

## The graphics card and the cooler's screen follow the master

**Both follow, by themselves, whenever the keeper follows the master.**

### What was built

All of it is in `orchestratorgb/engine/keeper.py`; the file's own words at its top say it
whole.

- **The card is one more row of five lights.** While the master is
  followed a thread of its own asks `following.frame(show, 5)`, the call
  each hub's row is lit from with its own count, and hands the card the
  five colours when they changed (`cardlights.Lights.colour`). While a test
  picture stands it shows its own part of that (`machine.picture` with its
  one row), as a hub does.
- **The card is told in what was found**: `cardlights.MAP_ROW`
  (`7550-1 aorus 5`) after the hubs' devices, in `found.json`, in the log's
  "found" line and in what the master's mapper is handed. It is asked
  whether it is there at every take-over, for that; if it answers only
  later, what was found is told anew then.
- **The screen shows the theme's picture** (`coolerscreen.theme_picture`),
  on a thread of its own: when the theme changes, and again every two
  seconds while it stands (`SCREEN_AGAIN`, below). Its brightness is the
  master's, sent when it changed and no oftener than four times a second. A
  theme with no picture, or the keeper no longer following: the screen is
  let go, back to its own.
- **Outside following nothing is sent to either**, but for the one word
  that asks the card whether it is there. When following ends the card
  keeps the colour it last had. Nothing is ever saved into it.
- **Neither can stop a hub.** A library that is missing, a card that does
  not answer, a screen that is unplugged, a word refused past its waits: it
  is said in the log once, the thing is let be, and it is looked for again
  every five seconds (`LOOK`).
- **A keeper has neither unless it is given them** (`open_card`,
  `open_screen`): the program gives it both (`the_card`, `the_screen`), and
  the tests give it made-up ones or none, so no test can reach the real
  card or screen.
- **The minute line** has two more parts: "the card changed colour 21.1
  times a second; the cooler's screen was sent 31 pictures".

### Tested on made-up devices

Tests with made-up devices: `tests/test_card_and_screen.py` holds that the
card's controller is asked for only where it is known to be, that the colour
words alone change and the word that saves is never sent, and how a picture
is cut into the screen's reports; `tests/test_keeper.py` that a keeper given
neither a card nor a screen has neither.

### On the real card and screen

Seen on one PC's card and screen:

- **The card's words are what it costs.** A change of the card's colour is
  four words through AMD's library; each word cost about 1.3 ms of
  processor time, some 11 percent of one core at 21 changes a second.
  The screen's part is small: one picture of 19 kB every two seconds.
- **About 21 changes a second, not 30.** The thread looks, sends the four
  words (some 6 ms) and waits a thirtieth of a second, and Windows wakes a
  waiting thread only at its clock's ticks, so a round takes about 47 ms.
- The fans' lights are not later for either.
- **Not known: whether a game feels the card's words going through its
  driver**, some 84 a second.

### A picture does not stay on the screen

**A picture sent a single time does not stay on the cooler's screen**: on
one screen it was gone three minutes later, the liquid's temperature back
in its place, and a picture stood for the six seconds until the next came.
So the screen keeps a picture for at least six seconds and for less than
three minutes, and the keeper sends it again every two seconds
(`SCREEN_AGAIN = 2.0`), well inside; it then stands, steady. How long
exactly the screen keeps a picture is not known.

### The card and the screen after a restart

After a restart everything comes back by itself at the sign-in, with nobody
starting anything: Task Scheduler starts the keeper's task and the card
fans' task, and the fans, the card and the screen follow the master within
seconds (13 after the sign-in, on one PC). AMD's library is there for the
card before AMD's own programs have started.

### What is not done, and not known

- Outside following the card shows nothing of ours, so a test picture
  typed at the PC while no master is followed lights the hubs and not the
  card.
- What a card or a screen that fails does to the keeper is known from the
  made-up ones only.
- What the card shows at a real power-on, before the keeper follows: not
  seen.

## The three themes' own looks in the keeper

The keeper shows each theme's own look for the machine, made from the
machine's map (`orchestratorgb/themes/ember/look.py`, `themes/beads/look.py`, `themes/firefly/look.py`), on
the hubs, the card and the screen. Where it cannot, its log says "the look
for ... is not used", or "this machine's looks could not be made".

- **A theme's look is made when it is first asked for**, so the first frame
  of each hub after the keeper begins to follow can be late: about 60 ms on
  one PC, where the hubs answered it in 23 and 6 ms and the rest was the PC
  working the frame out. The plain picture has no such frame.
- **The cooler's screen plays a theme's moving picture** at that picture's
  own rate, and the log says so as it begins: "the cooler's screen shows
  the picture of firefly: it moves, 200 frames at 10 a second".

### What a look costs in Python

[tools/windows/look_cost.py](../../tools/windows/look_cost.py) measures it,
away from the hubs: the machine's looks made as the keeper makes them, from
what it found and the machine's map, and `row(theme, t)` called 2,000
times. It says the middle of the calls in milliseconds, for the whole
machine, for each hub's devices alone and for the card alone, with the
plain picture's beside them. What a row costs in Python does not by itself
say why one look gets fewer frames a second on the hubs than another: on
one PC the dearest row was not the look the hubs took slowest.

## A change of theme, master and slave together

A change of theme begins to show on a slave `follow.ROLL` (0.58 s) after
the show time it was chosen at, the middle of the master's own fans' delay,
so the two turn together. A beat brings a change within half a second, so a
slave hears of it before it begins. The wait of 0.58 s after the key is on
purpose.

## A slave says nothing on the line

A slave writes nothing to its master: no echo of a beat, no list of
devices, no map. It follows all the same. `beatlink.Listener` has no call that
sends (read in the code and tested, not measured on a wire), and these
tests in `tests/test_beatlink.py` hold it:

- `test_a_player_never_says_a_word_whatever_it_is_sent`,
- `test_beats_are_taken_the_settings_handed_on_the_players_clock_follows_and_nothing_comes_back`,
- `test_whatever_a_player_sends_is_thrown_away_unread_and_the_line_goes_on`,
- `test_a_player_on_the_code_before_still_answers_and_every_byte_of_it_is_thrown_away`,
- `test_an_order_goes_between_two_beats_is_done_there_and_nothing_is_answered`.

With nothing sent back, a slave's show time is behind the master's by the
trip, about 0.2 ms by estimate. A listener counts beats from its own first
beat, so the seconds without a keeper at a restart are in no count of
missed beats.

### What the master does not learn

The master does not learn over the line what is plugged in at a slave. A
device added, taken out or moved to another channel there has to be told to
the master's side, with its name, kind, count of lights and entry, for its
copy of the slave's map. **Nothing a slave sends is to be added, however
small, without the owner's word.**

## A slave's fans on the master's dial

While the master's dial speaks for a slave's fans, every fan of every hub
there turns at it. Each speed order is in the keeper's log, a line for each
hub: "fans to 50 % by the master's dial" while the dial rules; lines that
say "for a coolant of", "though the master's dial says" or "because a
reading is missing" are the slave's own rules taking over. No fan is told
under 20 %. The safety net for a coolant over 40 C (the fans at least as
`NET` says, whatever the dial says) is held by the keeper's tests and has
not been tried on real hubs.

A master sends a slave no `fans` for ten minutes after a line that ended
within a second of its first `fans` message (`FANS_BEHIND`), since a slave
that does not know the message ends the line over it. So a slave that ran
such code may stay on its own curves for up to ten minutes after it is
started on code that knows the message.

### The speeds, measured

`tools/windows/fan_speeds_measure.py` measures them
(`tests/test_fan_speeds_measure.py` holds it with made-up hubs), with the
keeper stopped and whoever is near told first: it gets loud near the end.
It takes the hubs with the hub file, the pump at 70 % first, a still soft
white on the lights, and tells every fan one percent after another, half a
minute at each. Each hub is asked its speeds and temperatures once a
second. **A fan's speed at a percent is the mean of its last ten readings
there.** It ends at once, and hands the hubs back, when the coolant passes
40 C or is not read for ten seconds.

**The table** (rpm; the mean over the fans of a kind and size, on one PC's
fans, the coolant at 25 to 26 C):

| Percent | QX 120 (4 fans) | QX 140 (1) | RX 120 (3) | LX 120 (7) | Widest between fans of one kind | Most a fan still moved in its last 10 s |
| --- | --- | --- | --- | --- | --- | --- |
| 20 | 482 | 402 | 303 | 403 | 3 | 4 |
| 30 | 729 | 608 | 532 | 658 | 6 | 4 |
| 40 | 966 | 808 | 758 | 903 | 6 | 5 |
| 50 | 1,210 | 1,009 | 983 | 1,154 | 8 | 8 |
| 60 | 1,456 | 1,214 | 1,209 | 1,406 | 10 | 8 |
| 70 | 1,696 | 1,420 | 1,432 | 1,658 | 11 | 9 |
| 80 | 1,950 | 1,620 | 1,658 | 1,909 | 12 | 14 |
| 90 | 2,185 | 1,815 | 1,886 | 2,156 | 16 | 10 |
| 100 | 2,417 | 2,013 | 2,110 | 2,406 | 20 | 11 |

- **The hubs do not tell a 140 from a 120** (both say "iCUE LINK QX RGB",
  model 0). The QX 140 turns slower than a QX 120 at every percent, by a
  sixth (2,013 against 2,417 at the top).
- **The QX turn in step with their percent** (24.1 and 20.1 rpm a percent
  at the bottom and at the top). **The LX and the RX do not**: an LX turns
  20.2 rpm a percent at 20 % and 24.1 at 100 %, an RX 15.1 and 21.1.
- **The ramp is the fans' own**: told a new percent, a fan gets there in
  about seven seconds going up by ten percent, and comes down about 50 rpm
  a second. So a fan that comes from a far faster speed (a hub running
  itself) takes longer than half a minute to settle at 20 %.
- `orchestratorgb/map/fan_speeds.py` holds these rows as `MEASURED`, for each of the
  four.

## Time Warp on the theme's picture

The master's Time Warp page can also hold the fans on the picture the theme
showed; the beat then carries the show time of that picture. A slave puts
its QX and LX fans into Time Warp, each standing on its own picture of that
show time, and its log says "Time Warp on the theme's picture of show time
..., the blades standing still"; the cooler and every other light go on with
the theme.

While a picture is held the hubs take frames faster, not slower: on one PC
about 160 frames a second, where the theme moving has 127 and 119, and a
frame 6.0 ms late as usual where it is 7.5 and 8.0.

## No step when theme keys come quickly

Theme keys pressed quickly at the master: a slave's fans fade from one
theme through the next, with no step (seen on one slave).

## A frame a look cannot give is the plain picture

Every colour of every frame of a look is checked, and a frame a look cannot
give is the plain picture. To see whether that happens, search the keeper's
log for "the look for ... is not used", "the lights give way" and "this
machine's looks could not be made".

### What the checking costs in Python

By [tools/windows/look_cost.py](../../tools/windows/look_cost.py), as above:
the checking of every colour costs a whole machine of 369 lights about 0.02
ms more a call, 4 to 7 percent (measured on one PC), and does not show in
the hubs' rates.

## The master's Tornado Mode: a slave's graphics card's fans

**The way to the graphics card's own fans is in the keeper: told to blow,
the card's fans are at their most two seconds later, and about eight
seconds after the word to give them back they are where they were, on the
card's own curve.** A keeper killed in the middle leaves a note behind, and
the next one gives the fans back before it takes a hub.

Seen on one card ([card.md](card.md) says which): the most it allows is
100 %, which is 3,510 to 3,536 rpm for its three fans (they read as one
speed), where they rest at about 1,005. AMD's library refused nothing that
was asked of it; it says the card has no least fan speed, no target fan
speed and no acoustic limit to set: the curve and Zero RPM are all there
is. AMD's own program and this were not seen to pull against each other:
with it running, the card held what it was set to for as long as it blew,
two minutes at the longest.

### What was built for Tornado Mode

- **`orchestratorgb/devices/amdfans.py`**: the card's fans through AMD's own newer library
  (ADLX), the door AMD's own program uses and the one
  `tools/windows/card_fans.py` already goes through for Zero RPM. Its
  `blow(True)` gives every point of the card's fan curve the most the card
  allows; its `blow(False)` puts back what stood before. It raises when the
  card did not take it (what the card holds is read back each time), and
  either word may be said again.
- **Each word is a program of its own**, started by the keeper and waited
  for (`python -m orchestratorgb.devices.amdfans blow`, `... rest`; a third of a second for
  the first, six seconds more for the second). AMD's library does not take
  being opened twice in one program ([card.md](card.md), "The fans keep
  turning"), and a
  fault inside it must never be the keeper's, which holds the fans and the
  pump. Without a word the same command only reads, and says what the card
  holds.
- **The note.** Before anything is set, what stood before (the curve, and
  whether Zero RPM is on) is written into the keeper's folder,
  `card-fans-before.json`, whole or not at all. It is taken away when all
  of it is back and read back from the card. A note that is already there
  is never written over: it is what stood before the first time.
- **In the keeper** (`orchestratorgb/engine/keeper.py`): `main` hands the way in
  (`open_card_fans=the_card_fans`), and before it keeps anything it looks
  for a note (`card_fans_left`): one that is there means a keeper before it
  was killed while Tornado Mode blew, and the fans are given back before a
  hub is taken. A card that failed while it was told to blow is neither
  blowing nor not (`card_blows` is `None`), so it is told to rest when
  Tornado Mode ends, whatever it then says. A PC on which the way cannot
  even be opened (no such library) is never asked to give anything back.
- **Tests, against a made-up card** that behaves as the real one was seen
  to: `tests/test_amdfans.py`, and more in `tests/test_keeper.py` under "The
  master's Tornado Mode". No test opens AMD's library or starts a program.
  **The Windows way itself (`amdfans.Card`, the calls into AMD's library)
  has no test**: it rests on the trials on one real card, and on a review
  that laid each place it calls over AMD's headers.
- **`tools/windows/card_blow_try.py`**: the trial below, to run again.
- A line for each time the fans were set, or would not be, goes into
  `card-fans.log` beside the keeper's log.

### What the real card taught: putting the points back is not enough

- **A curve that was set stays a curve set by hand**, also when its points
  are the card's own. The card then runs its fans by those points (on one
  card 22 % for its hot spot of 33 C, where by itself it rests them at 20
  %). What the fans would do under load on such a curve was not measured;
  by the points it would be more than the card does by itself.
- **AMD's library has one way back to the card's own curve**: "back to the
  maker's" for all of the card's tuning (`ResetToFactory`). It also
  switches Zero RPM on again, and it would undo an overclock, an undervolt
  or a power limit set in AMD's program.
- **AMD's "as it came from the maker" does not say which of the two the
  card is on.** It reads "yes" after a reset and "no" after anything was
  set since, also when what was set was Zero RPM back to where it stood. So
  the keeper cannot know from it whether the card has been tuned.
- **So `blow(False)` resets the card's tuning** and switches Zero RPM back
  as the note has it: **each time Tornado Mode ends, an overclock, an
  undervolt or a power limit set in AMD's program is undone.** A curve of
  the owner's own, if there ever is one, is set by hand again after the
  reset. On a PC whose card is tuned in AMD's program this has to change
  first (`Fans(reset=False)` puts back the points and Zero RPM alone).
- **Reset while they turn at their most, the fans take two minutes to wind
  down by themselves.** Put back by hand first, they are down in six
  seconds, and a reset then leaves them there. So `blow(False)` does both,
  six seconds apart (`amdfans.SETTLE`).

### The trials on the real card

By `tools/windows/card_blow_try.py`, the keeper running all the while: it
reads the fans' speed and the card's temperature at rest (the card's own
sensors), puts the fans to their most by the way the keeper is handed,
reads both every two seconds while they blow, and gives them back. It is
loud for as long as it blows: whoever is near the PC is told first. Not
tried: a card that is warm, or the fans given back while a game runs.

### A keeper killed in the middle

A keeper that finds a note gives the card's fans back before it takes a
hub, which takes about six seconds (`amdfans.SETTLE`). Its log says:

```
the graphics card's fans were left at their most by a keeper that did not get to give them back
the graphics card's fans are the card's own again
```

**The hubs wait those six seconds**: a keeper that finds a note takes the
hubs six seconds later than one that finds none. They run themselves
meanwhile, as after any kill.

### With the master's real Tornado Mode, and a keeper killed in the middle of it

While the master's Tornado Mode blows, the hubs' fans are at 100 % by the
master's dial, and the card's are put to their most: "the graphics card's
fans to their most: the master's Tornado Mode blows". A keeper killed while
it blows: the next one gives the card's fans back before it takes a hub,
and puts them to their most again once it follows, since the master still
says that it blows. When Tornado Mode ends the fans go back to the dial and
the card's fans are the card's own again.

### How the way to the card fails safe

The way to the card fails safe in these ways, each held by a test:

- **The five seconds between two tries are counted from when a try ended**
  (`keeper.blow_card`), so one that lasts long still leaves the keeper's
  own thread time between them.
- **Tornado Mode ending while no hub can be kept** (a hub unplugged, or
  another program holding one): where the keeper waits five seconds
  before it tries the hubs again, the card is looked at in that wait too,
  so it does not go on blowing until a hub answers. A keeper that goes on
  without a hub, with the card's lights, the board's light or the cooler's
  screen to light, looks at the card as it does with one (read in the
  code; no test of its own).
- **A keeper told to leave by Ctrl-C in the middle of telling the card to
  blow**: the card counts as one that may blow from before it is told, so
  it is given back.
- **A note that cannot be used** says nothing of what stood before, so the
  card's tuning is reset (the card as it came, Zero RPM as the maker has
  it), the note is set aside as `card-fans-before.json.unread`, and
  `card-fans.log` says so. The task at the next sign-in, or
  `tools\windows\card_fans.py --zero-rpm off`, switches Zero RPM off again.
- The note is on the disk before anything is set, so a power cut in those
  seconds cannot leave it empty; the card is asked for its most before a
  note is written; `card-fans.log` drops its older half past 200 kB.

And as they are:

- **Zero RPM is put back on if it stood on** when Tornado Mode began (AMD's
  program switches it on at some sign-ins, and the task switches it off
  within the minute, for ten minutes). A Tornado Mode that finds it on
  switches it off while it blows and on again after: what stood is what is
  put back.
- **Each word runs `orchestratorgb/devices/amdfans.py` as the folder has it at that
  moment**: an edit to that one file is live at the next Tornado Mode
  without the keeper being started again.
- **While the keeper does not follow** (no master, or the lights given way)
  the word to give back runs on the thread that serves the hubs: they get
  no word from the keeper for those six seconds, twenty if AMD's library
  were to hang. A hub takes itself back after thirty.

### The keeper's wait at the end

- The keeper's main thread waits for the word to give back: 6.2 s once at
  the end of each Tornado Mode. While it follows, the hubs' threads go on,
  and a test picture, a minute line or a stop come that much later.
- `test_when_it_ends_the_card_has_its_fans_back_within_seconds` asks that
  the card is given back within seconds of the master's word, since the
  keeper's own thread sometimes gets its turn later than one made-up second.

## The frame that is late once an hour

On one PC a hub answers one packet 80 to 90 ms late once an hour, at the
same second of every hour counted from when the PC was switched on: a
restart of Windows does not move that second, switching the PC off and on
does. The show time does not move, so it is one hub that is slow, and not
the keeper, Windows, the clock between the PCs or anything on the network:
it is something that gets its power with the PC, a hub or a thing plugged
into one. Which, is not known. It costs one frame a twelfth of a second
late on one hub once an hour; no beat, reading or fan speed is lost with
it, and the frame after is on time. If a late frame of this kind is ever
seen to matter (a light out of step after it, or more than one an hour),
that is a new question and this section is where to start.

To watch it, the keeper's log has:

- a line of its own for every frame a hub has more than 50 ms late: how
  late by the show time, how long the hub took over it by the PC's
  stopwatch, how far the show time moved meanwhile, and whether Time Warp
  was on (the first five a minute for each hub); and how long each of the
  frame's packets took to be answered;
- in the minute's line, how many such frames there were and how often the
  show time was found moved.

To look: search the log for "a frame was". The second of the hour is that
day's switching-on second; Windows' System record has when the PC came on.

**What this changes for the PC.** While the keeper follows, a slave listens
on the beat's port (TCP 27610, its one wired address). A firewall rule lets
in the master's address and no other ([setup.md](setup.md)); the listener
itself closes any other caller before a byte is read, and nobody without
the key gets past the handshake (`orchestratorgb/link/beatlink.py`).

## How it starts, stops and is looked at

It is started by Windows' own Task Scheduler when this user signs in: the
task "rgb-hardware keeper", for this user only, with no administrator
rights. No service, no driver, nothing installed. What the task runs, in the
checkout:

```
.venv\Scripts\pythonw.exe -m orchestratorgb.engine.keeper
```

Windows then lists two programs named `pythonw.exe` with that same line.
They are one keeper: the first is the checkout's small starter, the second
is Python itself, started by the first (seen: the second's parent is the
first).

| To | Do |
| --- | --- |
| stop it for now (it hands the hubs back) | `.venv\Scripts\python.exe -m orchestratorgb.engine.keeper --stop` |
| start it again | `schtasks /run /tn "rgb-hardware keeper"` |
| see what it is doing | `%LOCALAPPDATA%\rgb-hardware\keeper.log`: a line of readings every 10 seconds, one for every speed it sends, and while it follows the master a line a minute of what that did |
| make it stop following, and go back to the still colour | set this PC on its own again: `.venv\Scripts\python.exe -m orchestratorgb.link.role --single`. The keeper stops listening within five seconds. **To follow again the PC has to be paired again**, with the master's PIN: nothing sets it back to a slave with the pairing it holds. Proven on the made-up hubs, not tried on a real PC |
| see what the graphics card's fans are set to (it only reads) | `.venv\Scripts\python.exe -m orchestratorgb.devices.amdfans` |
| give the graphics card's fans back by hand, if they were ever left at their most | `.venv\Scripts\python.exe -m orchestratorgb.devices.amdfans rest` (it does nothing when there is no note of what stood before); `%LOCALAPPDATA%\rgb-hardware\card-fans.log` has a line for each time they were set |

**Any other program of ours that drives the hubs needs the keeper stopped
first.** While it runs the hubs answer it, and our tools then leave them
alone, as they should.

## After a restart, as seen

Nobody starts anything: at the sign-in Task Scheduler starts the keeper,
which takes the hubs within seconds, the pump first at 70 percent. Windows
ends the keeper outright at shutdown, so it writes no "handed back" then,
and from the shutdown until the keeper takes them again the hubs run
themselves, loud.

## Taking it out

When the app runs on this PC as a slave, or whenever the owner wants it gone:

```
.venv\Scripts\python.exe -m orchestratorgb.engine.keeper --stop
schtasks /delete /tn "rgb-hardware keeper" /f
rmdir /s /q "%LOCALAPPDATA%\rgb-hardware"
```

The first hands the hubs back, the second takes it out of Task Scheduler,
the third removes its log and its colour. (A second small task, "rgb-hardware
card fans", keeps the graphics card's fans turning and is not the keeper's:
[card.md](card.md), "The fans keep turning", says how that one is taken
out.) Nothing else was installed for it. Without it and without the app the
hubs run themselves again, loud.

**That folder is not the keeper's alone.** It also holds what the pairing
kept (the beat's key, the master's address, that this PC is a slave). The
third line above would take the pairing away with the log, and the PC would
have to be paired again with the master's PIN. To take out the keeper and
keep the pairing, delete only `keeper.log` and `keeper.json` there.

## The motherboard's own light

The keeper has one more thread while it follows the master: the board's own
light, one colour, lit by the plain picture for one light. It is not in the
map and no theme's own look lights it. What it is and how it is spoken to:
[board.md](board.md).
