"""The keeper: quiet fans and one plain light on a PC, by itself, until the app runs there.

    python -m orchestratorgb.engine.keeper              keep both hubs until told to stop
    python -m orchestratorgb.engine.keeper --stop       tell a running keeper to stop, and wait for it

A stand-in, for a Windows PC whose lighting program was removed and where the
real app cannot load: a hub left to itself runs its fans loud. The
keeper takes every hub through the hub file (`orchestratorgb/devices/linkhub.py`) and each second:

  - reads the speeds and the temperatures;
  - sets the fans from the coolant's temperature: the hub with the cooler on COOLER_CURVE,
    any other hub on CASE_CURVE. The pump was given its speed at the take-over and is in
    every speed write, as the hub file insists;
  - shows one still colour.

When something is wrong it gets louder, never hotter. If the coolant's temperature or a
hub's speeds cannot be read for LATE seconds, every fan goes to LOUD percent, or stays
where it was if that was faster. If that cannot be sent, or a hub stops answering, every
hub is handed back and runs itself; the keeper then tries again every few seconds. It
hands back whenever it stops. Killed outright it cannot, and the hub takes itself back
half a minute later.

It listens to every hub before it takes any: if one of them answers another program, or
the PC says it is another program's (linkhub.Busy), none is touched. The hubs are kept
together: one that cannot be opened, listened to or taken, or that stops answering
later, has every hub handed back, as above.

A keeper needs no hub, and what it lights on no hub never waits for one: the fans on the
board's plug, and the graphics card's lights, the board's own light and the cooler's
screen while settings stand (`beside`). Where it has any of those, its session goes on
whatever the hubs do (none plugged in, one another program holds, one that fails): the
hubs are left out, all of them, the log says why and what it lights, and every RETRY
seconds they are asked for again as a session asks, on a thread of its own so that
nothing lit waits for the listening (`knock`). Once every one can be had they are taken
as the session runs, and a hub's fault later leaves them out again the same way: what
is on no hub is lit throughout. Where there is nothing on no hub to light, a session
ends instead, saying why ("no hub is plugged in", "left alone" with the held hub's own
words, or the hub's fault), and the keeper tries again every RETRY seconds, as ever.

Following the master (docs/windows/keeper.md, "Following the master")
---------------------------------------------------------------------
On a PC that is set up as a slave and holds a pairing (`role.py`, `pair.py`) the keeper
also listens for its master's beat (`beatlink.Listener`), and from the first beat on it
shows what the master plays instead of the still colour: `follow.Following`'s plain
picture of the master's theme, drawn from the show time the two PCs share. Each hub is
its own row of lights and has a thread of its own, which draws a frame for the show time,
sends it and draws the next: the hub's own pace, no frame waiting for a hub.

- Before any beat has come it is the keeper as above, the still colour once a second. A
  PC that is on its own starts no listener and opens nothing. It looks every LOOK seconds
  whether that has changed, so a PC paired while the keeper runs follows without a
  restart.
- When the beat stops after it had come, the lights go on by this PC's own clock with
  the last settings. They do not fall back to the still colour.
- A theme may have a look of this machine's own (`rig.py`: a `Look`
  that is handed every light with its place in this machine's map). `see_map` makes
  the looks on the map as it stands, and again whenever the map's file changes; each
  hub's thread and the card's then ask the look for their own devices' colours, through
  the same `following.frame` call, which keeps the fade, the brightness and Time Warp.
  A theme without a look, a map that cannot be read: the plain row. A look
  that fails: the plain row in each frame it cannot give, and the look again in the next
  one it can; every colour of every frame is checked (`rig.Machine.row`), so no colour of
  a look's can stop the lights. A map that cannot be read and a look's first fault are
  said once in the log. The master draws this PC through the same code, and what a frame
  shows comes from that frame's own asking alone, so its page falls back at the same show
  times as this PC.
- The fans and the pump come first and are decided exactly as above (`set_fans` is the
  one rule for both ways). Their readings go one question behind a frame so the lights do
  not wait: the coolant's temperature every second, the speeds every SPEEDS_EVERY. A
  hub without a pump is not asked for its temperatures while following, since nothing is
  done with them. If drawing cannot keep up, a reading that has taken PATIENCE seconds is
  asked to its end in a row and the lights wait; if the picture cannot be drawn at all,
  the lights go back to the still colour. A hub that stops answering hands every hub
  back, as before.
- Once a minute while it follows it writes to its log what it did: each hub's frames a
  second and how late a frame was, the beats heard and missed, and what it cost; and
  what it was told, when that changes.

The master's fan dial (docs/windows/keeper.md, "A slave's fans on the master's dial")
-------------------------------------------------------------------------------------
The master's deck has a dial for this PC's fans (controls.py: its ways PC 2 and SYNC),
and the line carries what it says, a percent, in a message of its own (beat.fans; the
listener keeps the last one: beatlink.Listener.fans). While that message keeps coming,
every fan of every hub here turns at it, and the two curves above rest. Three things
stay this PC's own, because nothing goes back to the master and it cannot look after
them:

- its floors and the pump, as ever: the hub file never sets a fan under 20, and the
  pump is not a fan;
- a hot coolant: under 40 C the dial's number rules; above that the fans turn at least
  as NET says (80 % at 42 C, 100 % at 45 C), whatever the dial says;
- a master that is gone: when the dial has said nothing for DIAL_QUIET (10 s), the fans
  are on this PC's own curves again, as if there had never been a dial. A reading that
  is missing still means louder, exactly as before.

The master's Tornado Mode (docs/windows/keeper.md, "The master's Tornado Mode: a slave's
graphics card's fans")
---------------------------------------------------------------------------------------------
The master's deck has one easter egg that puts every fan at its most (tornado.py). For
the fans on the hubs nothing new is needed: while it blows the dial says 100, and they
follow the dial. The graphics card's
own fans are on no hub and follow no dial, so the line also says, in a message of its
own, that Tornado Mode blows (beat.tornado; the listener keeps it: beatlink.Listener.
tornado, which lets go by itself when the master has said nothing of it for
TORNADO_QUIET). While it does, the card's fans are put to their most, and they are
given back to the card as soon as it ends, the master goes, or this keeper stops
(blow_card; through amdfans.py the giving back takes about six seconds, amdfans.SETTLE).
How a card's fans are moved is this PC's own to know: a keeper is handed it
(open_card_fans), and one that is handed nothing leaves the card alone. On Windows `main`
hands it AMD's way (the_card_fans: amdfans.py, AMD's own library, each word in a
program of its own, so that no fault in that library is ever the keeper's). That way
writes down what stood before, in the keeper's folder, before it sets anything; a
keeper that is killed in the middle leaves that note behind, and the next one to start
finds it and gives the fans back before it takes a hub (card_fans_left). A card that
failed while it was being put to its most is given back when Tornado Mode ends all the
same, since it may have taken some of it.

Time Warp (docs/windows/keeper.md, "Time Warp")
-----------------------------------------------
When the beat says Time Warp is on, every fan that can do it (a QX or an LX; never an
RX, which the hub refuses, and never the cooler) is put into it with the blades' way the
beat carries, by the switch in the hub file (`linkhub.Hub.set_warp`). The light of a fan
in Time Warp must not change at all, so a hub's fans go in only after the master's still
colour is on them, and that colour is then sent byte for byte the same; when the beat
says off they come out first, and only then does the theme's light move again. They are
also taken out whenever the keeper stops following, and once at every take-over, since a
program that died may have left one in. A hub that will not take a setting is not asked
the same again, and the lights and the fans go on. The fans' speeds are the keeper's
throughout and are not held for it.

The theme's picture (docs/windows/keeper.md, "Time Warp on the theme's
picture"): the master's Time Warp page can also hold its fans on the picture the theme
showed, and the line then says the show time of that picture (the settings'
`warp_picture`, from the leader's hold message). The same fans go into Time Warp here,
each standing on this PC's own picture of that show time (`follow.still`), sent byte for
byte the same, and every other light (the RX fans, the cooler and its cap, the card, the
board) goes on with the theme, as the master's other lights do. Where a hub's Time Warp
fans are in its row is `Kept.held` (`held_runs`); a hub whose row is not known holds no
picture, and its fans go on with the theme. Once the hub has taken the fans in, each is
lit up to five times its picture's numbers, since a fan in Time Warp looks about a fifth
as bright: one step, as on the master's fans.

What is plugged in, and the map's test pictures (docs/windows/keeper.md, "The map's test
pictures")
-------------------------------------------------------------------------------------------
Each time it takes the hubs the keeper writes what it found into its folder (found.json):
for each hub in order every device's name (`machine.name`: four letters of the hub and
the channel), its kind (`kinds.kind_of`) and its lights. And once a second it asks whether
a test picture stands (`machine.order`: `python -m orchestratorgb.map.machine test split`, `test split
AB12-3`, `test one AB12-3`, `test all`, `test off`). While one does, every hub shows it
(`machine.picture`, given each device's name, lights and kind), the same bytes again and
again, in place of the master's picture or the still colour, and a fan in Time Warp is
taken out of it first; when the test ends, by its time or by `test off`, the keeper goes
back to what it showed. The fans and the pump are kept all the while. Which device sits
where is never written by the keeper: that is `machine set`, by whoever saw the lights.

The master's mapper (docs/windows/keeper.md, "The master's mapper reaches a
slave"): the keeper makes one `machine.Mapper` on the map's folder, tells it at every
take-over what was found, and hands it to the listener. Through it the owner, at the
master's page, can have one of this PC's devices shown alone and say where it sits; the
mapper writes the test's order and the entry as if they had been typed here, and the
keeper shows the order as it shows any. While it follows it asks for the order four times
a second, so a click at the master shows here at once.

The graphics card and the cooler's screen (docs/windows/keeper.md, "The graphics card and
the cooler's screen follow the master")
-------------------------------------------------------------------------------------------
Two things that are on no hub follow the master too, each on a thread
of its own, and only while the master is followed:

- The card's lights (`cardlights.py`) are one more row of lights, five of them: its
  thread asks `following.frame(show, 5)` about thirty times a second, the call each hub's
  row is lit from with its own count, and hands the card the five colours when they
  changed. So the card fades, dims and takes Time Warp's colour with the fans. While a
  test picture stands it shows its own part of that. It is told in what the keeper found
  (`cardlights.MAP_ROW`, after the hubs' devices) once it has answered.
- The cooler's screen (`coolerscreen.py`) shows the picture of the theme that plays
  (`theme_picture`), anew when the theme changes (as the lights are half turned to it:
  `follow.Following.shown`), at the master's brightness; a theme's
  moving picture (`theme_loop`) is played frame by frame by the show time, the frame
  picked by `rig.screen_frame` (a theme may pick for itself; the master draws this
  screen on its 3D page by the same call). A theme with no picture, or the keeper no
  longer following: the screen is let go, back to its own.

Neither is ever touched while the master is not followed: the card stays on the colour
it last had, and nothing is ever saved into it. Nothing of either reaches the fans or
the hubs' lights: a library that is missing, a card that does not answer, a screen that
is unplugged or a word refused is said in the log once, and looked at again every LOOK
seconds. A keeper is given the two by whoever starts it (`main` does, on Windows); one that
is given neither, as in the tests, has no such thread at all.

The motherboard's own light
---------------------------
A third thing on no hub: the board's own light (`boardlight.py`), one
colour. Its thread asks `following.frame(show, 1)` about thirty times a second, the call
a hub's row is lit from, for one light and with the plain picture, and hands the board
the colour when it changed. So it takes the theme's colours, fades, dims and takes Time
Warp's colour with the fans. **It is not in the machine's map and no theme's own look
lights it** (`boardlight.MAP_ROW` is the row it
would be). As with the card: never touched while the master is not followed, left on the
colour it last had, nothing ever saved into the board, a fault said once and looked at
again every LOOK seconds, and no fault of it reaches the fans.

Fans on a plug of the board's light chip (docs/MULTI_MACHINE.md "For anyone's PC")
-----------------------------------------------------------------------------------
However a device is plugged in, it is a device of this PC's map like any other. A keeper
may be handed the fans chained on the second plug of the board's light chip (`plug`: a
plug_fans.Chain, made from the config's `chain`; the app hands one on a PC with the part
`it8297-fans`). They are one row of lights in the chain's order, as a hub's devices are,
and the keeper lights that row as it lights a hub's: the still colour or a test picture
once a second (tick), and while settings stand, about thirty frames a second on a thread
of its own (`plug_feed`), from the same `following.frame` through the same looks on the
same map (see_map), the same fade and brightness, and a test picture in place of the
theme while one stands. A picture that cannot be drawn gives way to the still colour, as
a hub's does. What the keeper found lists them, in a row of their own after the hubs'
devices and before the card's (found.json, `say_found`), and the master's mapper is told
them with the rest. The keeper never opens the chip: it leaves each frame on the Chain,
and the chip's one worker sends it (case_strip.run). The plug carries their lights alone,
so no fan rule here reaches them.

A keeper with a plug needs no hub (the top of this file): where none is plugged in, and
always where the app hands it nothing to find (on a PC whose config names no
`icue-link-hub`), its session lights the plug alone. While the chip's worker cannot reach
the chip (plug_fans.Chain.fault) the fans are not lit, and that is seen: the log says it,
`live` is false where they are all the keeper lights, and what was found says it
(`look_at_plug`). Where hubs are found, all the rest of this file is as it is without a
plug.

This PC's own settings (docs/MULTI_MACHINE.md "For anyone's PC")
---------------------------------------------------------------
A PC that follows no master (it is on its own, it is a master, or it is a slave that
holds no pairing) can play its own settings on its hubs in place of the still colour.
Whoever starts the keeper hands it how (`own`: a call that gives ownshow.Own), and then
this PC's own settings stand where the master's listener stands: the keeper asks them
for what it asks a listener (the settings as they change, the show time) and lights
every hub from them by `follow`, exactly as above: the same looks on this machine's
map, the same plain picture, fade and ease, the same threads.

- A slave that holds a pairing follows its master, and that comes first: `look` asks
  for a pairing before anything else, and a PC paired while it plays its own settings
  gives them up for its master's within LOOK seconds, as one whose pairing goes takes
  them up again.
- Nothing listens and nothing is called for it, and no key is read: there is no line.
- The fans and the pump are on this PC's own curves, as for a slave whose master's dial
  says nothing: where a hub has a cooler, the coolant decides, and nothing of this PC's
  settings reaches the fans. Where no hub this keeper holds has a cooler there is no
  coolant to read, and a keeper that another program runs is told this PC's own fan
  number (`own_fans`, and what stands in the listener's place says
  it too, ownshow.Own.fans): every fan then turns at that number (`number`), never
  under the hub file's floor, sent by the one rule for when a new speed is sent (STEP,
  SETTLED). A reading that does not exist is not one that is missing, so nothing is
  made loud for it; a hub's speeds that stop coming still are (`amiss`). Not so where
  a hub has something of a kind the hub file has never heard of (`unsure`): that is
  given no speed and may be a cooler, so "no hub has a cooler" is not known there, the
  fans are held at LOUD, as a keeper told no number holds them, and the log says why. The number is
  this PC's whatever lights its hubs just now: its own settings, a master's beat (whose
  dial goes with the coolant, and so never reached fans that have none), or the still
  colour while neither can be had (a wall clock that is not set, a line that cannot be
  started). A keeper that is told no number, as the keeper run by itself is told none,
  holds such fans at LOUD.
  There is no Time Warp on this way, and no Tornado Mode of a master's. What the
  app does to its own number reaches the fans that go by it, and no other.
  Each time it begins to play them the hubs are kept for one second with the still
  colour first: the coolant and the speeds are read and the fans are set before the
  theme shows.
- The graphics card's lights, the cooler's screen and the board's own light, where a
  keeper is handed them, are lit from this PC's own settings as from a master's.
- A keeper that is handed nothing, as `python -m orchestratorgb.engine.keeper` hands it nothing, does
  none of this: a slave follows, and anything else shows the still colour.
- A keeper that another program runs (the app: ownshow.keeper) is handed that program's
  own stop (`stop`) and goes by it alone. The stop file and `--stop` are for the keeper
  run by itself: on Windows, where the two share a folder, stopping that one never stops
  the app's, and the app's never takes that one's stop file away.

The engine's picture (docs/MULTI_MACHINE.md "One app")
------------------------------------------------------
On a PC whose twelve fans are the stage the kept themes were written for (the part
`twelve-fans`, linkmap.py) the engine draws every frame of the fans' lights, and the keeper
is how those frames reach the hub: it is handed the stage (`stage`: stage.Stage, the one
object the engine leaves its frames with). Such a keeper holds the hub as it holds any,
and where the one hub it found is that stage (the same lit devices, channel for channel),
it plays the engine's picture on it (`play`), on the one thread that writes to that hub:

- The light is the engine's newest frame, as the engine packed it, byte for byte. The
  newest wins and none waits in a queue. There is no still colour here and no test
  picture: before the engine's first frame nothing is sent.
- Time Warp is the engine's too (timewarp.Link): behind each frame the hub has taken,
  the fans whose setting that frame changed are set on the hub, and the engine is told
  how the hub answered. So a fan goes in only once a frame with its still light is on
  it. Every fan was taken out as the hub was taken, and comes out when the keeper stops.
  A fan the hub refused to take in may be in all the same: once no frame asks for Time
  Warp it is taken out too.
- The fans turn each at its own number, by this PC's settings (`own_each`: the
  settings' fan_percent, what was set for one fan alone, 100 in Tornado Mode), never
  under the hub file's floor, and a number that changed is sent as it is once it has
  stood for BURST seconds. The rule for trouble is the one rule: a hub's speeds that
  stop coming for LATE seconds make every fan at least LOUD, and so does something on
  the hub of a kind the hub file has never heard of.
- Once a second it reads the hub's speeds and temperatures and, where the hub lists a
  power supply and the stage asks for it, that supply's volts and amps, one question
  behind a frame. What it read is handed to the stage, for the API. A power supply
  that does not answer is asked again SUPPLY_AGAIN seconds later, then after twice as
  long each time it stays quiet (SUPPLY_LONGEST at the most): the lights wait a tenth of
  a second for it each time it is asked, and for nothing else of it.
- Once a minute its log says what it did: frames a second, how long a frame took from
  the engine to the hub, what was read.

Such a keeper follows no master with those fans and plays no settings of its own. Where
what it found is not the stage (another hub, a fan missing, two hubs), it keeps what is
there as the keeper run by itself does, with the still colour and the fans at this PC's
own number, says why in its log and to the stage, and asks every RELOOK seconds whether
what is plugged in has changed: then the hubs are taken anew.

Nothing of the beat is loaded until it is asked whether this PC is a slave, and no fault
of the beat's can stop the fans: it is said in the log and the keeper goes on as it was.
Its settings, its log and the file that tells it to stop are in one folder outside the
repository (`folder()`).

On Linux
--------
The keeper keeps a Linux PC's hubs the same way: the hub file picks the Linux way to a
hub by itself (`linkhub.LinuxDoor`), and that way refuses a hub another program holds, so
on a PC where the hub service runs the keeper's log says "left alone" and nothing of a
hub is opened; the fans on the board's plug are kept all the same. The graphics card's
lights and fans, the board's own light and the cooler's screen each have a way written
for Windows only, so there `main` hands the keeper none of them (`ways`) and its log says
so once. Ctrl-C, a kill that can be caught and a closed terminal all leave through the
hand-back. Not tried on a real hub (docs/windows/hub.md, "The Linux way to a hub").
"""
import contextlib
import json
import os
from pathlib import Path
import re
import signal
import statistics
import sys
import threading
import time

from ..devices import linkhub

# The coolant's temperature in C, then the fans' percent; straight lines between, flat outside.
# The first seven points are the curve the lighting program ran for the cooler's fans
# (docs/windows/baseline.md, part 3). It ended at 80 percent; the last point is ours.
COOLER_CURVE = ((30, 20), (31, 25), (32, 30), (33, 35), (35, 50), (37, 60), (42, 80), (45, 100))
# A stand-in for the other hub's fans. Under the lighting program they followed the processor's
# temperature, which a program cannot read on Windows without a driver. Chosen from two things
# measured on one PC (docs/windows/keeper.md, "The two curves"): at rest the coolant is at 26 to 27 and 55
# percent turns these fans as the processor's curve did; with every core busy for eight minutes the
# coolant levels at 29, where that curve had these fans at its top, 70 percent. Past that
# this goes on up, which that curve did not: when in doubt, faster.
CASE_CURVE = ((27, 55), (28, 62), (29, 70), (30, 78), (32, 90), (34, 100))
# The master's dial (the top of this file): the least every fan turns at for a coolant
# this hot, whatever the dial says, and how long the dial may say nothing before the
# fans are this PC's own again.
NET = ((40, 0), (42, 80), (45, 100))
DIAL_QUIET = 10.0
CARD_FANS_AGAIN = 5.0       # seconds before a graphics card that would not take Tornado Mode's word is asked again
LOUD = 70                   # every fan, when something is wrong
LATE = 10.0                 # seconds a reading may be missing before something is wrong
STEP = 2                    # a new speed is sent when it differs by this many percent ...
SETTLED = 30.0              # ... or by any, once this many seconds have passed
SOFT_WHITE = (128, 112, 96)     # the light until the owner names a colour: a soft white at half
RETRY = 5.0                 # seconds between tries when the hubs could not be kept
LOOK = 5.0                  # seconds between two looks at whether this PC is a slave that holds a pairing
SPEEDS_EVERY = 5.0          # while following: seconds between two readings of a hub's speeds
PATIENCE = 0.5              # while following: seconds a reading may take behind the frames before the lights wait for it
MINUTE = 60.0               # while following: seconds between two lines in the log of what it did
LATE_FRAME = 0.05           # while following: a frame the hub has this many seconds late is said in the log by itself ...
LATE_SAID = 5               # ... the first few of a minute, each hub; the rest are only counted
TOLD_EVERY = 2.0            # ... and the least between two lines of what it was told, while only the brightness moves
CARD_EVERY = 1 / 30         # while following: seconds between two looks at what the graphics card should show
BOARD_EVERY = 1 / 30        # ... and at what the motherboard's own light should show
SCREEN_EVERY = 0.25         # ... and at what the cooler's screen should show; its brightness is sent no oftener than this
# ... and seconds after which a picture that stands is sent again (None: never). The screen does not keep a picture:
# sent one once, it was seen showing the liquid's temperature again three minutes later; in
# the trial of docs/windows/screen.md, "Our pictures, tried", a picture stood for the six seconds until the next one
# came. So it is sent again well inside those six.
SCREEN_AGAIN = 2.0
PLUG_EVERY = 1 / 30         # while following: seconds between two frames of the fans on a plug of the board's light chip
OWN = 'its own settings'    # in a pairing's place (Keeper.line) while this PC's own settings stand in the listener's
BURST = 0.15                # the engine's picture: seconds a fan's own number must have stood before it is sent
SUPPLY_AGAIN = 30.0         # ... seconds before a power supply that did not answer is asked again,
SUPPLY_LONGEST = 600.0      # ... twice as long after each time it stays quiet, and never longer than this
RELOOK = 10.0               # ... seconds between two looks at what is plugged in, while what was found is not the stage
WAIT = 0.05                 # ... and the longest it waits for a frame of the engine's before it looks at the fans again


# What a hub's trouble raises, as run() takes it: another program holds it (linkhub.Busy), its node is refused, it
# does not answer (linkhub.Silent), or a value it will not take. As the hubs are taken, also that one went between
# being found and being opened (linkhub.pick).
HUB_FAULTS = (OSError, ValueError)
TAKE_FAULTS = HUB_FAULTS + (LookupError,)


def gist(error):
    """What an error says but for its numbers (how many replies were heard, a program's
    process): one that says the same again is not said again."""
    return re.sub(r'\d+', '#', f'{type(error).__name__}: {error}')


class Waking(threading.Event):
    """An event that sets `wake` too as it is set: one thread can wait for either of two."""

    def __init__(self, wake):
        super().__init__()
        self.wake = wake

    def set(self):
        super().set()
        self.wake.set()


def whose(listener, master, own):
    """The log's words for whose settings the lights are from: `master` for a line to
    a master, `own` when this PC's own settings stand in its place (ownshow.Own)."""
    return own if getattr(listener, 'own', False) is True else master


def the_card():
    """The graphics card's lights, asked whether they are there (cardlights.Lights over
    AMD's library). Whatever it raises means: not here, or not now."""
    from ..devices import cardlights
    return cardlights.Lights(cardlights.Line())


def the_board():
    """The motherboard's own light, found and its page of settings read (boardlight.Light
    over the Windows way to it). Whatever it raises means: not here, or not now."""
    from ..devices import boardlight
    return boardlight.Light(boardlight.Door())


def the_screen():
    """The cooler's screen, found and opened (coolerscreen.Screen)."""
    from ..devices import coolerscreen
    return coolerscreen.Screen()


def the_card_fans():
    """The way to the graphics card's own fans, for the master's Tornado Mode: the
    blow(on) of amdfans.Way, which notes what stood before in the keeper's folder.
    Whatever it raises means: no such card here."""
    from ..devices import amdfans
    return amdfans.Way(folder()).blow


def ways(system=None):
    """What `main` hands a keeper besides its hubs, on the system this runs on: how the
    graphics card's lights, the cooler's screen, the board's own light and the card's
    fans are opened. Each of the four is written for Windows alone (cardlights.Line,
    coolerscreen.Screen, boardlight.Door, amdfans.Way), so on any other system a keeper
    is handed none of them: it has no thread for one, looks for none, and its log says so
    once as it starts. The hubs are kept the same on both (linkhub.py picks the door)."""
    if (sys.platform if system is None else system) != 'win32':
        return {}
    return {'open_card': the_card, 'open_screen': the_screen, 'open_board': the_board, 'open_card_fans': the_card_fans}


def card_fans_left(keeper):
    """A keeper that was killed while the master's Tornado Mode blew could give nothing
    back: the card's fans are still at their most, and the note of what stood before
    is still in its folder (amdfans.left). The keeper that starts next and finds it
    takes the card for one that blows and gives it back before anything else; a card
    that will not take it is asked again like any other (blow_card). Never raises."""
    try:
        from ..devices import amdfans
        if keeper.open_card_fans is None or not amdfans.left(keeper.where):
            return
        keeper.card_blows = True
        keeper.log("the graphics card's fans were left at their most by a keeper that did not get to give them back")
        keeper.blow_card(keeper.clock())
    except Exception as error:
        keeper.log(f"the graphics card's fans could not be looked at as the keeper started: {error!r}")


def folder():
    """Where the keeper's settings, log and stop file are: outside the repository."""
    return Path(os.environ.get('LOCALAPPDATA') or Path.home() / '.local' / 'state') / 'rgb-hardware'


def at(curve, degrees):
    """The percent a curve gives at a temperature."""
    if degrees <= curve[0][0]:
        return curve[0][1]
    for (cool, low), (warm, high) in zip(curve, curve[1:]):
        if degrees <= warm:
            return low + (high - low) * (degrees - cool) / (warm - cool)
    return curve[-1][1]


class Kept:
    """One hub the keeper holds."""

    def __init__(self, serial, hub, found):
        self.serial, self.hub = serial, hub
        self.found = sorted(found, key=lambda device: device.channel)     # everything plugged in, in the hub's order
        self.row = None                             # its lit devices as (name, lights, kind), for a test picture; None: not known
        self.held = ()                              # where its Time Warp fans are in its row of lights (held_runs); (): not known
        self.test_key = self.test_picture = None    # the test picture last made for this hub, and for which order
        self.fans = [device.channel for device in found if device.speed and not device.pump and not device.supply]
        self.pumps = [device.channel for device in found if device.pump]
        self.lights = linkhub.lights(found)
        self.lit = bool(self.lights)
        self.sent, self.sent_at = None, None        # the fans' percent as last sent, and when
        self.plan = None                            # ... fan by fan, {channel: percent}; None before any
        self.supply = any(device.supply for device in found)       # whether a power supply is behind this hub
        self.read_at = None                         # when its speeds last came
        self.rpm, self.degrees = {}, {}
        self.lates = []                             # while following: how late each frame was, since the log's last line
        self.error = None                           # ... and what ended this hub's thread, if anything did
        self.warps = [device.channel for device in found if device.warps]     # the fans a hub applies Time Warp for
        self.warp = None                            # the Time Warp its fans are in, as the hub last took it; None: out of it
        self.warp_refused = None                    # a setting the hub would not take: not asked again until another is wanted
        self.warp_again = 0.0                       # when a taking-out the hub would not do is tried again
        self.warp_changed = None                    # when its fans' Time Warp was last changed
        self.warp_out = False                       # whether the hub took the taking-out of every fan at the take-over
        self.late_frames = 0                        # frames over LATE_FRAME late, since the log's last line


def held_runs(row, warps, lights):
    """Where the fans a hub puts into Time Warp are in its row of lights, for the
    theme's picture they stand on while the master holds its own on one
    (follow.picture's `held`): ((a fan's first light, how many it has), ...). `row`:
    the hub's lit devices in its order, (name, lights, kind); `warps`: the channels of
    its fans that Time Warp takes; `lights`: how many lights the hub has in all. ()
    when the row is not known, does not add up to the hub's lights or lacks one of
    those fans: a fan in Time Warp whose light cannot be kept still must not go in."""
    runs, first, seen = [], 0, set()
    for name, count, _ in row or ():
        channel = int(name.rsplit('-', 1)[1])
        if channel in warps:
            runs.append((first, count))
            seen.add(channel)
        first += count
    return tuple(runs) if runs and first == lights and seen == set(warps) else ()


def turned(turn):
    """A fan's Time Warp setting for the blades' way a beat carries (`warp_turn`): 0
    standing still, 1 to 3 clockwise slow, medium and fast, -1 to -3 counterclockwise.
    The same seven places as the master's left dial has (warp_page.TURNS), which this
    file cannot load: it needs the deck. tests/test_keeper.py holds the two together."""
    if turn == 0:
        return (linkhub.WARP_FROZEN, linkhub.WARP_MEDIUM, False)
    return (linkhub.WARP_CLOCKWISE if turn > 0 else linkhub.WARP_COUNTER, min(abs(turn), 3) - 1, False)


def way(turn):
    """The blades' way in words, for the log."""
    if turn == 0:
        return 'standing still'
    return f"{'clockwise' if turn > 0 else 'counterclockwise'} {('slow', 'medium', 'fast')[min(abs(turn), 3) - 1]}"


def warp_way(setting):
    """A fan's Time Warp setting (mode, speed, double) in words, for the log."""
    mode, speed, double = setting
    if mode == linkhub.WARP_FROZEN:
        said = 'standing still'
    else:
        said = f"{'clockwise' if mode == linkhub.WARP_CLOCKWISE else 'counterclockwise'} {('slow', 'medium', 'fast')[min(speed, 2)]}"
    return said + (', double blades' if double else '')


def hear(key, bind, leader, port, mapper=None):
    """The player's side of the beat's line, not yet started (beatlink.Listener), with
    this machine's map for the master's mapper to reach (machine.Mapper)."""
    from ..link import beatlink
    return beatlink.Listener(key, bind, leader, port, mapper=mapper)


def memory():
    """This program's memory in MB as the system counts it (the working set on Windows,
    the resident set on Linux), or None when it will not say."""
    try:
        if os.name == 'nt':
            import ctypes
            from ctypes import wintypes

            class Counters(ctypes.Structure):       # PROCESS_MEMORY_COUNTERS
                _fields_ = [('size', wintypes.DWORD), ('faults', wintypes.DWORD)] + [
                    (name, ctypes.c_size_t) for name in ('peak', 'working_set', 'peak_paged', 'paged', 'peak_not_paged',
                                                         'not_paged', 'page_file', 'peak_page_file')]
            kernel32 = ctypes.WinDLL('kernel32')
            kernel32.GetCurrentProcess.restype = wintypes.HANDLE
            kernel32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
            counters = Counters()
            counters.size = ctypes.sizeof(Counters)
            if not kernel32.K32GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.size):
                return None
            return counters.working_set / 2 ** 20
        with open('/proc/self/statm', encoding='ascii') as file:
            return int(file.read().split()[1]) * os.sysconf('SC_PAGE_SIZE') / 2 ** 20
    except Exception:           # only a number for the log: never worth a fault
        return None


class Keeper:
    def __init__(self, find=linkhub.hubs, open_door=linkhub.door, where=None, clock=time.monotonic, sleep=time.sleep,
                 listen=2.0, log_every=10.0, pairing=None, hear=hear, port=None, look_every=LOOK, wall=time.time,
                 open_card=None, open_screen=None, open_board=None, open_card_fans=None, own=None, stop=None, own_fans=None,
                 stage=None, own_each=None, plug=None):
        self.find, self.open_door = find, open_door
        # The fans chained on a plug of the board's light chip, where this PC has them (plug_fans.Chain): devices of its map on
        # no hub, one more row, lit through the chip's own worker. None, as `main` leaves it: a keeper with no hub keeps nothing.
        self.plug = plug
        self.plug_key = self.plug_picture = None    # the test picture last made for the plug, and for which order
        self.plug_row_of, self.plug_changes = None, 0   # what gives the plug's row its colours (see_map); its frames since the log's last line
        # How it is told to stop. None, as `main` leaves it: by the stop file in its folder (`--stop`). A keeper that
        # another program runs is handed that program's own stop (an event: is_set()) and goes by it alone: it reads
        # no stop file, none stops it, and it takes none away as it leaves.
        self.stop = stop
        # This PC's own settings, for when it follows no master: own() gives what stands in the listener's place
        # then (ownshow.Own). None, as `main` leaves it: the still colour.
        self.own = own
        # ... and what says this PC's own fan number (a call that answers at once), asked directly while nothing stands
        # in the listener's place; what stands there says it itself (ownshow.Own.fans). None, as `main` leaves it.
        self.own_fans = own_fans
        # The engine's picture, on a PC whose twelve fans are a stage: the stage the engine leaves its frames with
        # (stage.Stage), and what says each of those fans' own number by its channel ({channel: percent}; it answers at
        # once). None, as `main` leaves them. `staged` is the hub it plays that picture on, while it holds it.
        self.stage, self.own_each, self.staged = stage, own_each, None
        self.wait = WAIT                            # the longest play() waits for a frame
        self.plugged_at = None                      # when what is plugged in was last asked again (relook)
        self.unanswered = self.warp_sets = 0        # play(): frames the hub did not acknowledge and Time Warp requests, since the log's last line
        self.last_frame = self.gap = None           # ... when the hub last had a frame, and the longest between two
        # The graphics card's lights and the cooler's screen: how each is opened (the_card, the_screen), or None for a
        # keeper that has none. Both only while the master is followed, each on a thread of its own.
        self.open_card, self.open_screen = open_card, open_screen
        self.card = None                            # the card's lights, once they answered (cardlights.Lights)
        self.card_tried = self.card_trouble = None  # when the card was last looked for, and what the log last said of it
        self.card_listed = False                    # whether what was found (say_found) has the card in it
        self.card_key = self.card_picture = None    # the test picture last made for the card, and for which order
        self.card_changes = self.screen_sent = 0    # the card's changes of colour and the screen's pictures, since the log's last line
        # The motherboard's own light: how it is opened (the_board), or None. As the card: only while the master is followed.
        self.open_board = open_board
        self.board = None                           # the board's light, once it was found (boardlight.Light)
        self.board_tried = self.board_trouble = None    # when it was last looked for, and what the log last said of it
        self.board_changes = 0                      # its changes of colour, since the log's last line
        # The graphics card's own fans, for the master's Tornado Mode: open_card_fans() gives blow(on), which puts
        # them to their most (True) or gives them back to the card (False); None for a keeper that has no way to them.
        self.open_card_fans = open_card_fans
        self.card_blow = None                       # that blow(on), once it was made
        self.card_blows = False                     # what the card's fans were last told, and took; None: told to blow, and it failed
        self.card_blow_tried = self.card_blow_trouble = None    # when it last would not take it, and what the log last said
        self.rest = lambda stop, seconds: stop.wait(seconds)       # how those threads wait between two looks
        self.where = Path(where) if where else folder()
        self.clock, self.sleep, self.listen, self.log_every = clock, sleep, listen, log_every
        self.coolant, self.coolant_at = None, None
        self.recent = []                            # the last few coolant readings, to smooth them
        self.coolant_no = 0                         # how many coolant readings there have been: the hubs' threads watch it
        self.logged_at = None
        self.lock = threading.Lock()                # the readings, while each hub has a thread of its own
        self.writing = threading.Lock()             # the log
        # Following the master. `pairing` is the folder role.py and pair.py keep this PC's
        # role and pairing in: their own usual one, unless the keeper was given a folder.
        self.pairing = pairing if pairing is not None else (self.where if where else None)
        self.hear, self.port, self.look_every = hear, port, look_every
        self.line = self.listener = self.following = None      # which pairing is listened for, its listener, what it shows
        self.looked_at = self.trouble = self.gave_way = None
        self.told = self.told_at = None             # what the log last said the master told, and when
        self.read = {'coolant': 0, 'no coolant': 0, 'speeds': 0, 'speeds short': 0}     # readings while following, since the log's last line
        self.poll = 0.25                            # seconds between two looks of the main thread while the hubs' threads run
        self.mapper = None                          # this machine's map for the master's mapper (machine.Mapper), once made
        # This machine's looks (rig.Machine) on its map as it stands, the map's stamp they were made from, what gives the
        # card's row its colours, and the looks' faults already said in the log. Each hub's own is on it (row_of).
        self.looks = self.looks_from = self.card_row_of = None
        self.faults_said = {}
        self.asks = [0, 0.0]                        # how often a test picture was asked for since the log's last line, and the seconds it took
        self.pause = lambda stop, seconds: stop.wait(seconds)      # ... and how it waits them out (the tests wait by a made-up clock)
        # A test picture for the map (machine.py): the order that stands, when it was last asked for, and every lit device's name.
        self.wall = wall
        self.order = self.order_at = self.map_trouble = None
        self.order_missed = False
        self.everyone = []
        self.holds = 0                              # how many hubs it holds now: for whoever asks from another thread (ownshow.Shown)
        self.live = False                           # ... and whether it lights anything now: hubs it holds, or the plug
        self.cooled = False                         # ... and whether one of them has a cooler, at whose pump the coolant is read
        self.unsure = ()                            # ... and what on them is of a kind the hub file has never heard of: (serial, channel, kind)
        # While a session lights what is on no hub and has left the hubs out: what they last said (its gist, so
        # that it is said once), the hubs the asking found that can be had, with the stack their doors are in,
        # when they were last asked for and the thread that asks (knock). And what the log last said of the plug.
        self.left = self.waiting = None
        self.knocked_at = self.knocking = None
        self.plug_said = None
        self.where.mkdir(parents=True, exist_ok=True)

    # The folder: a log, a setting, and the file that says stop.

    def log(self, text):
        path = self.where / 'keeper.log'
        with self.writing, contextlib.suppress(OSError):
            if path.exists() and path.stat().st_size > 2_000_000:       # keep the newer half
                kept = path.read_text(encoding='utf-8', errors='replace')
                path.write_text(kept[len(kept) // 2:], encoding='utf-8')
            with open(path, 'a', encoding='utf-8') as file:
                file.write(f'{time.strftime("%Y-%m-%d %H:%M:%S")} {text}\n')

    def colour(self):
        """The still colour: the owner's, from keeper.json ({"colour": [r, g, b]}), or a soft white."""
        try:
            chosen = tuple(int(part) for part in json.loads((self.where / 'keeper.json').read_text())['colour'])
            if len(chosen) == 3 and all(0 <= part <= 255 for part in chosen):
                return chosen
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return SOFT_WHITE

    def stopping(self):
        if self.stop is not None:
            return self.stop.is_set()
        return (self.where / 'keeper.stop').exists()

    # Keeping.

    def run(self, seconds=None):
        """Keep the hubs until the stop file appears, or the stop it was handed is set (or
        for `seconds`). Whatever ends a session, every hub has been handed back when it has
        ended."""
        end = None if seconds is None else self.clock() + seconds
        self.log('the keeper starts')
        try:
            while not self.stopping() and (end is None or self.clock() < end):
                try:
                    self.session(end)
                except linkhub.Busy as error:
                    self.log(f'left alone: {error}')
                    self.off_stage(f'{error} (the keeper asks again every {RETRY:g} s)')
                except (OSError, ValueError) as error:
                    self.log(f'the hubs were handed back: {error!r}')
                    self.off_stage(f'{error} (the keeper tries again every {RETRY:g} s)')
                waited = 0.0
                while waited < RETRY and not self.stopping() and (end is None or self.clock() < end):
                    self.sleep(0.5)
                    waited += 0.5
                    self.blow_card(self.clock())    # Tornado Mode may end while no hub can be kept: the card's fans back all the same
        finally:
            self.hang_up()
            self.blow_card(self.clock(), over=True)     # the graphics card's fans are never left blowing by a keeper that left
            if self.stop is None:
                with contextlib.suppress(OSError):
                    (self.where / 'keeper.stop').unlink()
            self.log('the keeper has stopped; every hub it held was handed back')

    def off_stage(self, why):
        """Tell the stage, where this keeper was handed one, that its hub is not held, and why."""
        if self.stage is not None:
            self.stage.lost(why)

    def session(self, end=None):
        with contextlib.ExitStack() as held:
            held.callback(self.knocked)             # last of all, once every hub is handed back
            group = held.enter_context(contextlib.ExitStack())     # the hubs it holds, handed back together
            hubs = []
            held.callback(setattr, self, 'holds', 0)
            held.callback(setattr, self, 'live', False)
            self.knocked_at = self.clock()
            try:
                hubs += self.take(sorted(self.find()), group)
            except TAKE_FAULTS as error:
                if not self.beside():
                    raise                           # nothing on no hub to light: the session ends here, and run() says why
                self.hubs_out(group, hubs, error)
            if not hubs and self.left is None and not self.beside():
                raise OSError('no hub is plugged in')       # and nothing else to light
            self.live = True
            if self.plug is not None:
                self.log(f"the fans on the second plug of the board's light chip: {len(self.plug.rows)}, {self.plug.lights} lights "
                         'in all, lit through the chip\'s own worker')
            if not hubs and self.left is None:
                self.log('no hub is held: it lights what is on no hub, ' + '; '.join(self.beside()))
            self.look_for_card(self.clock(), again=True)        # asked whether it is there, so that what was found can tell of it
            self.say_found(hubs)
            staged = self.on_stage(hubs, held)                  # the hub the engine paints, where this keeper was handed a stage
            # This PC's own settings are known as soon as they are asked for, a master's beat only later: so before
            # they are played the hubs are kept for one second first, each time, in which the coolant and the speeds
            # are read and the fans are set. (A hub's thread decides the fans one second in, before its own first
            # reading has come, and asks for the speeds five seconds in, whenever they were last read.)
            ticked = False
            while not self.stopping() and (end is None or self.clock() < end):
                began = self.clock()
                if staged is not None:
                    self.play(staged, hubs, end)    # the engine's picture, until the keeper stops
                    continue
                self.look(began)
                if not hubs and self.knock(began):
                    self.take_in(group, hubs)       # every hub can be had now: taken as the session runs
                if self.ready() and (ticked or self.line != OWN):
                    self.follow(hubs, end, group)   # until it stops, or there is no longer a master to follow
                    ticked = False
                    continue
                try:
                    self.tick(hubs)
                except HUB_FAULTS as error:
                    if not hubs or not self.beside():
                        raise                       # every hub handed back as the session ends, as ever
                    self.hubs_out(group, hubs, error)
                ticked = True
                self.relook(hubs, began)
                self.look_at_plug(hubs)
                self.sleep(max(0.0, 1.0 - (self.clock() - began)))

    def take(self, serials, group):
        """The hubs of `serials`, taken: each is listened to before any is taken, so that if
        one of them answers another program (linkhub.Busy) none is touched. [Kept], their
        doors in `group`, which hands every one back. Raises what a hub raised."""
        quiet = [(serial, group.enter_context(linkhub.Hub(self.open_door(serial), pump=linkhub.PUMP_USUAL,
                                                          listen=self.listen, sleep=self.sleep)))
                 for serial in serials]
        return self.taken([Kept(serial, hub, hub.start()) for serial, hub in quiet])

    def taken(self, hubs):
        """What the keeper holds of the hubs it has just taken, said in the log: the fans'
        rule (whether one of them has a cooler, or something of a kind the hub file has
        never heard of), the coolant read anew, and every fan out of Time Warp. `hubs`
        itself. Raises what a hub raised."""
        self.cooled = any(kept.pumps for kept in hubs)
        self.unsure = tuple((kept.serial, device.channel, device.kind) for kept in hubs for device in kept.found
                            if device.kind not in linkhub.KINDS)
        self.holds, self.left = len(hubs), None
        if hubs:
            self.log('taken: ' + '; '.join(f'{linkhub.short(kept.serial)} with {len(kept.fans)} fans'
                                           + (f' and the pump on channel {kept.pumps[0]} at {linkhub.PUMP_USUAL} %' if kept.pumps else '')
                                           for kept in hubs))
        if self.unsure and not self.cooled:
            # Something the hub file has never heard of is given no speed and may be a cooler: "no hub has a
            # cooler" is then not known, and this PC's own fan number is not taken for what the fans turn at.
            self.log('; '.join(f'{linkhub.short(serial)}: channel {channel} has a kind this program has never heard of ({kind})'
                               for serial, channel, kind in self.unsure)
                     + f": it may be a liquid cooler, so this PC's own fan number is not used and the fans are held at {LOUD} %")
        self.coolant = self.coolant_at = None
        self.recent = []
        for kept in hubs:
            kept.read_at = self.clock()
            kept.warp_out = self.set_warp(kept, None, 'off at the take-over', quiet=True)   # a program that died may have left a fan in it
        return hubs

    # The engine's picture (the top of this file).

    def on_stage(self, hubs, held):
        """The hub among `hubs` that is the stage this keeper was handed, once the stage
        has been told that it is held; None for a keeper that was handed no stage, and
        where what was found is not that stage: then the log and the stage are told
        what differs, and the hubs are kept as the keeper run by itself keeps them.
        `held`: the session's own stack, so that the stage is told the moment the
        session ends, before any hub is handed back."""
        stage = self.stage
        if stage is None:
            return None
        self.plugged_at = self.clock()
        why = (f'{len(hubs)} hubs are plugged in, and the twelve fans are on one' if len(hubs) != 1
               else stage.fits(hubs[0].found))
        if why is not None:
            why = f'what is plugged in is not the twelve fans the themes were written for: {why}'
            self.log(f"{why}. The engine's picture is not shown: the still colour instead, and the fans by the keeper's own rule; "
                     f'what is plugged in is asked again every {RELOOK:g} s')
            stage.lost(why)
            return None
        kept = hubs[0]
        firmware = kept.hub.firmware()
        held.callback(setattr, self, 'staged', None)
        held.callback(stage.lost, 'the keeper has let the hub go')
        self.staged = kept
        stage.taken(kept.serial, kept.found, firmware, warp_out=kept.warp_out and bool(kept.warps))
        self.log(f"{linkhub.short(kept.serial)} (firmware {firmware}) is the engine's stage: its {kept.lights} lights are the engine's frames"
                 + (', and its power supply is asked for its volts and amps' if kept.supply and stage.watts else ''))
        return kept

    def relook(self, hubs, now):
        """Where this keeper was handed a stage and what it found is not that stage:
        every RELOOK seconds each hub is asked again what is plugged in. A list that
        is no longer the one found ends the session (OSError: every hub is handed
        back), and the keeper takes them anew with what is there now. (A session that
        holds no hub asks for the hubs by itself: knock.)"""
        if self.stage is None or (self.plugged_at is not None and now - self.plugged_at < RELOOK):
            return
        self.plugged_at = now
        for kept in hubs:
            if sorted(kept.hub.plugged(), key=lambda device: device.channel) != kept.found:
                raise OSError(f'what is plugged into hub {linkhub.short(kept.serial)} has changed: it is taken anew')

    # What is on no hub, and the hubs that are left out meanwhile (the top of this file).

    def beside(self):
        """What this keeper lights that is on no hub, in words for its log: the fans on
        the board's plug, and the graphics card's lights, the board's own light and the
        cooler's screen where it is handed a way to them. Empty where it has none: then
        a session that holds no hub has nothing to light."""
        ways = [words for way, words in ((self.open_card, "the graphics card's lights"), (self.open_board, "the board's own light"),
                                         (self.open_screen, "the cooler's screen")) if way is not None]
        said = [] if self.plug is None else ["the fans on the board's plug"]
        if ways:
            said.append(' and '.join([', '.join(ways[:-1]), ways[-1]] if len(ways) > 1 else ways) + ', while settings stand')
        return said

    def hubs_out(self, group, hubs, error):
        """Every hub handed back, as far as each answers, and left out, while the session
        lights what is on no hub on (`beside`): said as run() says it where nothing else is
        lit, and once; written down without them (found.json); asked for again every
        RETRY seconds (knock). `hubs`: the session's own list, emptied."""
        with contextlib.suppress(Exception):        # a hub that does not answer its hand-back has its door closed all the same
            group.close()
        hubs.clear()
        self.holds, self.cooled, self.unsure = 0, False, ()
        self.left, self.knocked_at = gist(error), self.clock()
        self.log((f'left alone: {error}' if isinstance(error, linkhub.Busy) else f'the hubs were handed back: {error!r}')
                 + f'; it lights what is on no hub, {"; ".join(self.beside())}, and asks for the hubs again every {RETRY:g} s')
        self.say_found(hubs)

    def knock(self, now):
        """While the session holds no hub and lights what is on no hub: every RETRY seconds
        the hubs are asked for again (ask_again), on a thread of its own, so that nothing
        lit waits for the listening. Whether hubs that can be had wait to be taken
        (take_in)."""
        if self.waiting is not None:
            return True
        if (self.knocking is None or not self.knocking.is_alive()) and now - self.knocked_at >= RETRY:
            self.knocked_at = now
            self.knocking = threading.Thread(target=self.ask_again, name='keeper-knock', daemon=True)
            self.knocking.start()
        return False

    def ask_again(self):
        """The hubs asked for as a session asks for them (take): every one plugged in now
        listened to before any is taken. Where every one is quiet they wait, listened to
        and not taken, for the session's own thread to take them (`waiting`); otherwise
        none is touched, every door is closed with nothing sent, and why is said where it
        is not what was said last (`left`). Never raises."""
        stack = contextlib.ExitStack()
        try:
            quiet = [(serial, stack.enter_context(linkhub.Hub(self.open_door(serial), pump=linkhub.PUMP_USUAL,
                                                              listen=self.listen, sleep=self.sleep)))
                     for serial in sorted(self.find())]
        except Exception as error:                  # still held, refused, gone: asked for again all the same
            with contextlib.suppress(Exception):
                stack.close()
            if gist(error) != self.left:
                self.left = gist(error)
                self.log(f'left alone: {error}' if isinstance(error, linkhub.Busy) else f'the hubs cannot be kept: {error!r}')
            return
        if quiet:
            self.waiting = (quiet, stack)
        else:
            stack.close()

    def take_in(self, group, hubs):
        """The hubs the asking found can be had (ask_again), taken as the session runs,
        and written down with the rest (found.json). A hub's fault on the way leaves them
        all out again (hubs_out). `hubs`: the session's own list, filled."""
        quiet, stack = self.waiting
        self.waiting = None
        group.enter_context(stack)
        try:
            hubs += self.taken([Kept(serial, hub, hub.start()) for serial, hub in quiet])
        except HUB_FAULTS as error:
            self.hubs_out(group, hubs, error)
            return
        self.say_found(hubs)

    def knocked(self):
        """As a session ends, once every hub is handed back: the asking for the hubs is
        waited for, and hubs it found waiting are let go with nothing sent."""
        if self.knocking is not None:
            self.knocking.join()
        if self.waiting is not None:
            with contextlib.suppress(Exception):
                self.waiting[1].close()
        self.left = self.waiting = self.knocking = None

    def each(self, kept):
        """{channel: percent} for the fans of `kept` that each turn at a number of their
        own, never under the hub file's floor; None where none does: only the stage's
        hub has such fans, and only where the keeper was handed what says their
        numbers (`own_each`). Never raises."""
        if kept is not self.staged or self.own_each is None:
            return None
        try:
            said = self.own_each()
            numbers = {channel: max(linkhub.FAN_FLOOR, int(round(said[channel]))) for channel in kept.fans
                       if type(said.get(channel)) in (int, float) and 0 <= said[channel] <= 100}
        except Exception:
            return None
        return numbers or None

    def play(self, kept, hubs, end):
        """The stage's hub, lit from the engine's frames until the keeper stops (the top
        of this file): its fans first, then the engine's newest frame, then the Time
        Warp that frame asked, then one question of a reading in hand. All of it on
        this one thread: nothing else writes to this hub."""
        stage, hub, name = self.stage, kept.hub, linkhub.short(kept.serial)
        watts = kept.supply and stage.watts
        now = self.clock()
        next_read = next_decide = next_look = next_supply = now
        supply_wait = SUPPLY_AGAIN
        reading = began = seen = moved = None
        kept.lates, kept.late_frames = [], 0
        self.minute_at, self.spent = now, time.process_time()
        self.read, self.unanswered, self.warp_sets = dict.fromkeys(self.read, 0), 0, 0
        self.last_frame, self.gap, overtaken = None, 0.0, stage.overtaken
        self.log(f"{name}: playing the engine's frames")
        try:
            while end is None or self.clock() < end:
                now = self.clock()
                if now >= next_look:
                    next_look = now + self.poll
                    if self.stopping():
                        break
                    overtaken = self.say_playing(kept, now, overtaken)
                    self.say_readings(hubs, now)
                # The fans come first.
                if reading is not None and not reading.done and now - began > PATIENCE:
                    reading.finish()                # no frame comes to ask behind: the reading does not wait for one
                if reading is not None and reading.done:
                    if any(reading.tables.get(place, b'') is None for place in linkhub.SUPPLY_PLACES):
                        # the power supply did not answer: not asked again for a while, and longer each time
                        next_supply, supply_wait = now + supply_wait, min(2 * supply_wait, SUPPLY_LONGEST)
                    elif any(place in reading.tables for place in linkhub.SUPPLY_PLACES):
                        supply_wait = SUPPLY_AGAIN
                    self.take_reading(kept, reading.tables, now)
                    stage.read(reading.tables, now)
                    reading = None
                numbers = self.each(kept)
                if numbers != seen:
                    seen, moved = numbers, now
                if (moved is not None and now - moved >= BURST) or now >= next_decide:
                    moved, next_decide = None, now + 1.0
                    with self.lock:
                        wrong = self.amiss(hubs, now, self.number())
                    self.set_fans(kept, now, wrong, False)
                if reading is None and now >= next_read:
                    next_read = now + 1.0
                    places = (linkhub.SPEEDS, linkhub.TEMPERATURES) + (linkhub.SUPPLY_PLACES if watts and now >= next_supply else ())
                    reading, began = hub.reading(places), now
                # Then the engine's newest frame, and behind it the Time Warp it was asked with: a fan goes in
                # only once a frame with its still light is on it.
                frame = stage.take(self.wait)
                if frame is not None:
                    colours, asked, left = frame
                    sent = self.clock()
                    acknowledged = hub.light(colours)
                    taken = self.clock()
                    stage.lit(left, acknowledged, taken)
                    self.unanswered += not acknowledged
                    if self.last_frame is not None:
                        self.gap = max(self.gap, taken - self.last_frame)
                    self.last_frame = taken
                    kept.lates.append(taken - left)
                    if taken - left > LATE_FRAME:
                        self.say_slow(kept, taken - left, sent - left, taken - sent, taken)
                    due = stage.due(asked, taken) if acknowledged else []       # only behind a frame the hub took
                    if due:
                        self.stage_warp(kept, due)
                    elif not asked and hub.warped and taken >= kept.warp_again:
                        # Nothing asks for Time Warp, and the hub may hold a fan in it all the same: one it refused
                        # to take in may be in, and one it refused to let go is. Out, and again later if it will not.
                        if not self.stage_warp(kept, [(channel, None) for channel in sorted(hub.warped)]):
                            kept.warp_again = self.clock() + RETRY
                if reading is not None:
                    reading.step()                  # one question behind the frame, and never more
        finally:
            if hub.warped:                          # whenever it stops, every fan comes out of Time Warp
                out = hub.unwarp()
                self.log(f'{name}: Time Warp off as the keeper stops: '
                         + ('the hub took it' if out else 'THE HUB DID NOT TAKE IT; it is tried once more at the hand-back'))

    def stage_warp(self, kept, due):
        """Set on the stage's hub the Time Warp a frame of the engine's asked (`due`:
        [(fan, (mode, speed, double) or None for out)], only the fans that changed),
        and tell the stage how the hub answered. A hub that will not take it is no
        fault of the fans' or the lights': it is said, and asked again later. Whether
        the hub took it."""
        began = self.clock()
        taken = kept.hub.set_warp(dict(due))
        kept.warp_changed = self.clock()
        self.warp_sets += 1
        self.stage.answered(due, None if taken else 'the hub refused it', kept.warp_changed)
        ways = {}
        for channel, setting in due:
            ways.setdefault('out' if setting is None else warp_way(setting), []).append(str(channel))
        answers = ', '.join(f'{which} status {reply.status}' if reply is not None else f'{which} not sent'
                            for which, reply in (kept.hub.warp_said or {}).items())
        self.log(f'{linkhub.short(kept.serial)}: Time Warp for the engine, '
                 + '; '.join(f'fans {", ".join(channels)} {how}' for how, channels in ways.items()) + ': '
                 + (f'the hub took it in {1000 * (kept.warp_changed - began):.0f} ms' if taken else f'THE HUB DID NOT TAKE IT ({answers})'))
        return taken

    def say_slow(self, kept, late, waited, took, now):
        """A frame of the engine's that the hub had far later than any usual one: said
        in the log by itself, the first few of a minute, with what tells its two
        causes apart: how long it waited for the hub's thread, and how long the hub
        took over it."""
        kept.late_frames += 1
        if kept.late_frames <= LATE_SAID:
            packets = ' and '.join(f'{1000 * each:.1f}' for each in kept.hub.light_took)
            self.log(f'{linkhub.short(kept.serial)}: the hub had a frame {1000 * late:.1f} ms after the engine left it: it waited '
                     f'{1000 * waited:.1f} ms for its turn and the hub took {1000 * took:.1f} ms over it; its packets were answered '
                     f'after {packets} ms; Time Warp ' + ('on' if kept.hub.warped else 'off')
                     + (f', {now - kept.warp_changed:.1f} s after its last change' if kept.warp_changed is not None else ''))

    def say_playing(self, kept, now, overtaken):
        """Once a minute, into the log: what playing the engine's picture did and what
        it cost. Gives the stage's count of overtaken frames as it now stands."""
        lasted = now - self.minute_at
        if lasted < MINUTE:
            return overtaken
        lates, kept.lates = kept.lates, []
        late, kept.late_frames = kept.late_frames, 0
        spent, held, stands = time.process_time(), memory(), self.stage.overtaken
        with self.lock:
            read, self.read = self.read, dict.fromkeys(self.read, 0)
        self.log(f"playing the engine's frames for {lasted:.0f} s: {linkhub.short(kept.serial)} {len(lates) / lasted:.1f} frames a second"
                 + (f', a frame {1000 * statistics.median(lates):.1f} ms from the engine to the hub as usual and {1000 * max(lates):.1f} at the most'
                    if lates else '')
                 + f'; frames over {1000 * LATE_FRAME:.0f} ms late: {late}; frames the hub did not acknowledge: {self.unanswered}'
                 + f'; frames a newer one took the place of: {stands - overtaken}; the longest between two frames {1000 * (self.gap or 0.0):.0f} ms'
                 + f'; Time Warp set {self.warp_sets} times'
                 + f'; read: the speeds {read["speeds"]} times, {read["speeds short"]} of them with a fan left out'
                 + f'; it took {100 * (spent - self.spent) / lasted:.1f} % of one core'
                 + (f' and holds {held:.0f} MB' if held is not None else ''))
        self.minute_at, self.spent, self.unanswered, self.warp_sets, self.gap = now, spent, 0, 0, 0.0
        return stands

    def tick(self, hubs):
        """One second's work: read, decide, set what changed, show the colour."""
        now = self.clock()
        for kept in hubs:
            kept.degrees = kept.hub.table(linkhub.TEMPERATURES)
            kept.rpm = kept.hub.table(linkhub.SPEEDS)
            if kept.rpm:
                kept.read_at = now
            read = kept.degrees.get(kept.pumps[0]) if kept.pumps else None
            if read is not None:
                self.recent = (self.recent + [read])[-5:]
                self.coolant, self.coolant_at = sum(self.recent) / len(self.recent), now
        wrong = self.amiss(hubs, now, self.number())
        order = self.standing(now)
        self.blow_card(now)
        for kept in hubs:
            self.set_fans(kept, now, wrong, self.coolant_at == now)
            if kept.lit:
                test = self.test_frame(kept, order)
                if test is not None:
                    kept.hub.show(test)             # a test picture for the map stands: that, and not the colour
                else:
                    kept.hub.paint(self.colour())
        if self.plug is not None:                   # the plug's row, as a hub's: a test picture, or the still colour
            test = self.plug_test(order)
            self.plug.put(test if test is not None else bytes(self.colour()) * self.plug.lights)
        self.say_readings(hubs, now)

    # What is plugged in, and the test pictures a person tells the devices apart by (machine.py).

    def say_found(self, hubs):
        """Write what this take-over found into the keeper's folder (found.json): for each
        hub in order every device's name, its kind and its lights. A person's list and
        the map are read against it (tools/windows/devices.py). It also gives each hub
        its row for a test picture. No fault here reaches the fans: it is said in the
        log, and no test picture is shown."""
        try:
            from ..map import kinds, machine
            listed, everyone = [], []
            for kept in hubs:
                devices = [{'name': machine.name(kept.serial, device.channel), 'channel': device.channel,
                            'the hub says': device.name, "the hub's number for it": device.kind, 'model': device.model,
                            'kind': kinds.kind_of(device.kind, device.lights), 'lights': device.lights}
                           for device in kept.found]
                # The hub counts a cooler's screen cap's lights with the cooler's and lists the cap after it
                # with none. For the map and its pictures they are two devices, each with its own
                # (kinds.apart): the lights stay in the hub's order, the cooler's and then the cap's.
                told = kinds.apart([(device['name'], device['kind'], device['lights']) for device in devices])
                for device, (_, kind, lights) in zip(devices, told):
                    device['kind'], device['lights'] = kind, lights
                # with its kind, so a picture cuts a device into the rings its hub says it has
                kept.row = [(device['name'], device['lights'], device['kind']) for device in devices if device['lights']]
                kept.held = held_runs(kept.row, kept.warps, kept.lights)
                everyone += [name for name, _, _ in kept.row]
                listed.append({'hub': str(kept.serial)[:4].upper(), 'devices': devices})
            if self.plug is not None:               # the fans on a plug of the board's light chip, on no hub: their own row
                from ..devices import plug_fans
                everyone += [name for name, _, _ in self.plug.rows]
                listed.append({'hub': plug_fans.PLUG, 'devices': [{
                    'name': name, 'channel': int(name[5:]), 'the hub says': plug_fans.SAYS, "the hub's number for it": None,
                    'model': None, 'kind': kind, 'lights': lights} for name, kind, lights in self.plug.rows],
                    **({'not lit': self.plug.fault} if self.plug.fault else {})})     # why the chip cannot be reached, while it cannot
            if self.card is not None:               # the graphics card, on no hub: one more row, after the hubs' devices
                from ..devices import cardlights
                name, kind, lights = cardlights.MAP_ROW
                everyone.append(name)
                listed.append({'hub': name[:4], 'devices': [{
                    'name': name, 'channel': int(name[5:]), 'the hub says': 'the graphics card (on no hub)',
                    "the hub's number for it": None, 'model': None, 'kind': kind, 'lights': lights}]})
            self.card_listed = self.card is not None
            self.everyone = everyone
            mapper = self.the_mapper()              # the master's mapper is told the same: every device, in the hubs' order
            if mapper is not None:
                mapper.found([(device['name'], device['kind'], device['lights']) for hub in listed for device in hub['devices']])
            path = self.where / 'found.json'
            new = path.with_name(path.name + '.new')
            new.write_text(json.dumps({'found at': time.strftime('%Y-%m-%d %H:%M:%S'), 'hubs': listed}, indent=1) + '\n', encoding='utf-8')
            os.replace(new, path)
            self.log('found: ' + '; '.join(', '.join(f"{device['name']} {device['kind']} {device['lights']}" for device in hub['devices'])
                                           for hub in listed))
        except Exception as error:
            for kept in hubs:
                kept.row, kept.held = None, ()
            self.log(f'what was found could not be written down, and no test picture can be shown: {error!r}')

    def the_mapper(self):
        """This machine's map for the master's mapper, one for the keeper's life
        (machine.Mapper), on the folder the map and the test's order are in. A master
        can order a test picture and write where a device sits through it, as if it had
        been typed here, and nothing else. None when it cannot be made."""
        if self.mapper is None:
            try:
                from ..map import machine
                self.mapper = machine.Mapper(self.pairing, self.wall)
            except Exception as error:
                self.log(f"this machine's map cannot be handed to the master: {error!r}")
        return self.mapper

    def standing(self, now, every=1.0):
        """The test picture that stands (machine.order), asked once a second (`every`):
        the order, or None. Said in the log when one begins and when it ends. A fault in
        the asking is no test."""
        if self.order_at is not None and now - self.order_at < every:
            return self.order
        self.order_at = now
        try:
            from ..map import machine
            began = time.perf_counter()
            order = machine.order(self.pairing, self.wall)
            self.asks = [self.asks[0] + 1, self.asks[1] + time.perf_counter() - began]
            self.map_trouble = None
        except Exception as error:
            order = None
            if repr(error) != self.map_trouble:
                self.map_trouble = repr(error)
                self.log(f'no test picture can be asked for: {error!r}')
        if order is None and self.order is not None and not self.order_missed:
            self.order_missed = True                # not there once: a file being written anew cannot be read for an instant
            return self.order                       # (Windows); so a test ends when it is not there twice running
        self.order_missed = False
        was = None if self.order is None else (self.order['picture'], self.order['device'], self.order['colour'])
        now_is = None if order is None else (order['picture'], order['device'], order['colour'])
        if now_is != was:
            self.log('the test picture has ended: back to what was shown' if order is None else
                     f"a test picture stands: {order['picture']}" + (f" {order['device']}" if order['device'] else '')
                     + f", until {time.strftime('%H:%M:%S', time.localtime(order['until']))}")
        self.order = order
        return order

    def test_frame(self, kept, order):
        """One hub's lights for the test that stands (machine.picture), the same bytes for
        as long as it does and the map says the same of the devices it shows (the order's
        `sits`: the "split" picture follows an entry as the master's mapper turns it);
        None when no test stands or this hub's row is not known."""
        if order is None or kept.row is None:
            return None
        key = (order['picture'], order['device'], order['colour'], order.get('sits'))
        if kept.test_key != key:
            kept.test_key, kept.test_picture = key, None
            try:
                from ..map import machine
                picture = machine.picture(order, kept.row, self.everyone)
                if len(picture) == 3 * kept.lights:
                    kept.test_picture = picture
            except Exception as error:
                self.log(f'{linkhub.short(kept.serial)}: the test picture could not be made: {error!r}')
        return kept.test_picture

    def look_at_plug(self, hubs):
        """The fans on the board's plug as the chip's worker last found the chip
        (plug_fans.Chain.fault): while it cannot be reached they are not lit, and what
        this keeper lights is said by `live`, which is false where they are all it lights
        (no hub held, and no way to anything else on no hub). A change is said in the log
        and written down with what was found (found.json, for orchestratorgb.pc.found).
        Asked at every look of the thread that runs the session; nothing where there is
        no plug."""
        if self.plug is None:
            return
        fault = self.plug.fault
        self.live = bool(hubs) or fault is None or any(way is not None for way in (self.open_card, self.open_board, self.open_screen))
        if fault != self.plug_said:
            self.plug_said = fault
            self.log(f"the fans on the board's plug are not lit: the board's light chip cannot be reached ({fault}); its worker "
                     'tries again every 5 s' if fault else "the fans on the board's plug are lit again: the chip is reached")
            self.say_found(hubs)

    def plug_test(self, order):
        """The plug's row for the test that stands (machine.picture, as a hub's row gets its
        own), the same bytes for as long as it stands and the map says the same of the
        devices it shows; None when none does."""
        if order is None:
            return None
        key = (order['picture'], order['device'], order['colour'], order.get('sits'))
        if self.plug_key != key:
            self.plug_key, self.plug_picture = key, None
            try:
                from ..map import machine
                picture = machine.picture(order, [(name, lights, kind) for name, kind, lights in self.plug.rows], self.everyone)
                if len(picture) == 3 * self.plug.lights:
                    self.plug_picture = picture
            except Exception as error:
                self.log(f'the plug: the test picture could not be made: {error!r}')
        return self.plug_picture

    def dialled(self, listener=False):
        """The percent the master's dial says for this PC's fans, or None: no master
        listened for, or its dial has said nothing for DIAL_QUIET. `listener`: the one
        to ask, for a caller that has read it already (set_fans: one read, so that what
        it asks and whose word it takes it for are the same listener's). Never raises."""
        listener = self.listener if listener is False else listener
        try:
            return None if listener is None else listener.fans(DIAL_QUIET)
        except Exception:
            return None

    def number(self):
        """This PC's own fan number, where it is what the fans turn at, as the percent
        they are sent: never under the hub file's floor. None wherever something else
        decides them: a hub this keeper holds has a cooler (the coolant does, and a
        master's dial with it), or has something of a kind the hub file has never
        heard of, which may be a cooler (`unsure`: the fans are held at LOUD), or
        nothing says a number, as nothing does to
        the keeper run by itself. This PC's own settings say it where they stand in the listener's
        place (ownshow.Own.fans); otherwise what the keeper was handed for it is asked
        (`own_fans`): while a master is followed, whose dial is no number of this PC's,
        and while nothing stands there at all. Never raises."""
        listener = self.listener
        if self.cooled or self.unsure:
            return None
        try:
            if getattr(listener, 'own', False) is True:
                said = listener.fans(DIAL_QUIET)
            elif self.own_fans is not None:
                said = self.own_fans()
            else:
                return None
        except Exception:
            return None
        if type(said) not in (int, float) or not 0 <= said <= 100:
            return None
        return max(linkhub.FAN_FLOOR, int(round(said)))

    def amiss(self, hubs, now, number):
        """Whether a reading that should come has not come for LATE seconds: a hub's
        speeds; and the coolant, wherever the fans go by it. They do everywhere but
        where this PC's own number decides them (`number`: number()'s): there no hub
        has a cooler, and a coolant that does not exist is not one that is missing."""
        return ((number is None and (self.coolant_at is None or now - self.coolant_at > LATE))
                or any(now - kept.read_at > LATE for kept in hubs))

    def stormed(self):
        """Whether the master's Tornado Mode blows now (beatlink.Listener.tornado: it said
        so within the last few seconds and has not said that it ended). Never raises."""
        try:
            return bool(self.listener is not None and self.listener.tornado())
        except Exception:
            return False

    def blow_card(self, now, over=False):
        """The graphics card's own fans in the master's Tornado Mode: to their most when
        it begins, the card's own again when it ends (`over`: whatever the master
        says, because this keeper is leaving). Asked often; it acts only when what is
        wanted is not what the card last took, and a card that would not take it is
        asked again every CARD_FANS_AGAIN. A card that failed while it was being put to
        its most is given back when this ends all the same: it may have taken some of
        it. Never raises: this is never the hubs' trouble."""
        wanted = not over and self.stormed()
        if self.open_card_fans is None or wanted == self.card_blows:
            return
        if not over and self.card_blow_tried is not None and now - self.card_blow_tried < CARD_FANS_AGAIN:
            return
        try:
            if self.card_blow is None:
                self.card_blow = self.open_card_fans()
            if wanted:
                # Told to blow, and not yet known to have taken it: neither blowing nor not from here on, so that it
                # is given back when this ends, whatever cuts the telling short (a fault, a keeper told to leave).
                self.card_blows = None
            self.card_blow(wanted)
        except Exception as error:
            self.card_blow_tried = self.clock()     # from when the try ended: one that took long is not asked again at once
            said =f"the graphics card's fans could not be {'put to their most' if wanted else 'given back to the card'}: {error!r}"
            if said != self.card_blow_trouble:
                self.card_blow_trouble = said
                self.log(said)
            return
        self.card_blows, self.card_blow_tried, self.card_blow_trouble = wanted, None, None
        self.log("the graphics card's fans to their most: the master's Tornado Mode blows" if wanted
                 else "the graphics card's fans are the card's own again")

    def set_fans(self, kept, now, wrong, fresh):
        """Decide one hub's fans and send the speed when it has changed enough. `wrong`:
        the coolant or a hub's speeds have not come for LATE seconds. `fresh`: the
        coolant was read just now. The one rule, whether or not the master is followed:
        its dial's percent while that keeps coming (and never less than a hot coolant
        asks: NET), else this PC's own curves; and where no hub has a cooler and this
        PC's own fan number is known, that number (number()). On the stage's hub a fan
        may have a number of its own beside it (each()): that fan turns at its own,
        and a number that changed is sent as it is, not only once it differs by STEP."""
        listener = self.listener
        number = self.number()
        dial = self.dialled(listener) if whose(listener, True, False) else None    # a master's dial: this PC's own number is none
        each = None
        if wrong:
            wanted = max(LOUD, kept.sent or 0)              # louder, never slower than it was
        elif number is not None:
            wanted = number                                  # no coolant to go by on any hub: this PC's own number
            each = self.each(kept)
        elif dial is not None and self.coolant is not None:
            wanted = max(dial, round(at(NET, self.coolant)))
        elif not fresh:
            wanted = kept.sent                               # one reading missing: stay as it is
        else:
            wanted = round(at(COOLER_CURVE if kept.pumps else CASE_CURVE, self.coolant))
        if not kept.fans or wanted is None:
            return
        if wrong:                                            # fan by fan: louder, never slower than that fan was
            plan = {channel: max(LOUD, (kept.plan or {}).get(channel, 0)) for channel in kept.fans}
        else:
            plan = {**dict.fromkeys(kept.fans, wanted), **(each or {})}
        if (kept.plan is None or abs(wanted - kept.sent) >= STEP
                or (wanted != kept.sent and now - kept.sent_at >= SETTLED)
                or ((wrong or each is not None) and plan != kept.plan)):
            kept.hub.set_speeds(plan)
            own = {channel: percent for channel, percent in plan.items() if percent != wanted}
            self.log(f'{linkhub.short(kept.serial)}: fans to {wanted} %'
                     + (' because a reading is missing' if wrong else
                        " by this PC's own fan number: no hub has a cooler, so there is no coolant to go by" if number is not None else
                        f' at a coolant of {self.coolant:.1f} C' if dial is None else
                        f" by the master's dial" if wanted == dial else
                        f" for a coolant of {self.coolant:.1f} C, though the master's dial says {dial} %")
                     + ('; at a number of its own: ' + ', '.join(f'channel {channel} at {percent} %' for channel, percent in own.items())
                        if own else ''))
            kept.sent, kept.sent_at, kept.plan = wanted, now, plan
            if kept is self.staged:
                self.stage.fans(plan, 'a reading of the hub is missing, so every fan is held at '
                                      f'{LOUD} % or more' if wrong else None)

    def say_readings(self, hubs, now):
        """Every `log_every` seconds: the coolant, the fans' percent and their speeds.
        Nothing where no hub is held: there is nothing to read."""
        if not hubs:
            return
        if self.logged_at is None or now - self.logged_at >= self.log_every:
            self.logged_at = now
            self.log('coolant ' + ('not read' if self.coolant is None else f'{self.coolant:.1f} C') + '; ' + '; '.join(
                f'{linkhub.short(kept.serial)} fans at {kept.sent} %: '
                + ' '.join(str(kept.rpm.get(channel)) for channel in kept.fans)
                + (f', pump {kept.rpm.get(kept.pumps[0])}' if kept.pumps else '') + ' rpm' for kept in hubs))

    # Following the master.

    def paired(self):
        """(the key file, when it was written, the master's address) when this PC is a
        slave that holds a pairing; None when it is on its own, a master, or not paired."""
        from ..link import pair, role
        if role.read(self.pairing) != 'slave':
            return None
        key_file = pair.leader_key_file(self.pairing)
        leader = pair.kept(key_file)
        if leader is None:
            return None
        return key_file, os.stat(key_file).st_mtime_ns, leader

    def look(self, now):
        """Every `look_every` seconds: is this PC a slave that holds a pairing? The
        listener is started, stopped or started anew to match. A PC that is not, and
        whose keeper was handed its own settings (`own`), has those put in the
        listener's place instead (OWN). Nothing that goes wrong here reaches the fans:
        it is said in the log, once, and looked at again."""
        if self.stage is not None:                  # the engine's fans follow no master, and play no settings but the engine's
            return
        if self.looked_at is not None and now - self.looked_at < self.look_every:
            return
        self.looked_at = now
        trying = 'not listening for the master'
        try:
            paired = self.paired()
            wanted = paired
            if paired is None and self.own is not None:     # no master to follow: this PC's own settings
                wanted, trying = OWN, "this PC's own settings are not played"
            if self.listener is not None and wanted != self.line:
                self.hang_up('this PC is a slave that holds a pairing, and its master comes first' if self.line == OWN else
                             'this PC is no longer a slave with that pairing' if paired is None else 'the pairing is a new one')
            if wanted is not None and self.listener is None:
                self.listen_for(wanted)
            self.trouble = None
        except Exception as error:                  # the network not up yet, a key file that cannot be used, anything
            if repr(error) != self.trouble:
                self.trouble = repr(error)
                self.log(f'{trying}: {error}')

    def play_own(self):
        """Put this PC's own settings where a master's listener stands (`own`; the top
        of this file): from their first word on, `follow` lights the hubs from them.
        Nothing listens and nothing is called for it."""
        from ..link import follow
        following = follow.Following()
        own = self.own()
        own.hand_on = lambda settings: following.take(settings, own.clock.now())
        own.start()
        self.line, self.listener, self.following, self.gave_way = OWN, own, following, None
        self.log('no master to follow: this PC plays its own settings. The still colour first, until they are known and the fans are set')

    def listen_for(self, wanted):
        """Start the beat's listener for the pairing `wanted` (see paired()). The key is
        read by the beat's own file and by nothing here."""
        if wanted == OWN:
            return self.play_own()
        from ..link import beatlink, follow, pair
        key_file, _, leader = wanted
        found = pair.wired_networks()
        if len(found) != 1:
            raise OSError('this PC has more than one network, or none: it cannot tell which to listen on')
        following = follow.Following()
        listener = self.hear(beatlink.read_key(key_file), found[0][0], leader, beatlink.PORT if self.port is None else self.port,
                             mapper=self.the_mapper())
        listener.hand_on = lambda settings: following.take(settings, listener.clock.now())
        listener.start()
        self.line, self.listener, self.following, self.gave_way = wanted, listener, following, None
        self.log("this PC is a slave: listening for its master's beat. The still colour until the first beat")

    def hang_up(self, why=None):
        """Stop listening, if it listens."""
        listener, self.line, self.listener, self.following = self.listener, None, None, None
        if listener is not None:
            with contextlib.suppress(Exception):
                listener.stop()
            self.log(whose(listener, 'no longer listening for the master', "this PC's own settings are no longer played")
                     + (f': {why}' if why else ''))

    def ready(self):
        """Whether there is a show time and settings to light from: a beat has come."""
        if self.listener is None or self.gave_way is not None:
            return False
        return self.listener.clock.now() is not None and self.following.settings is not None

    def follow(self, hubs, end, group=None):
        """Light every hub from the master's beat, each on a thread of its own, until the
        keeper stops or there is no longer this master to follow; and what is on no hub,
        each on a thread of its own too. A hub that stopped answering ends it with that
        error, and the session hands every hub back. Where something on no hub is lit
        (`beside`; `group`: the session's hubs, handed back together), it is not ended for
        that: the hubs' threads stop, every hub is handed back and left out (hubs_out)
        while what is on no hub goes on, and hubs that can be had again are taken in and
        given threads of their own (take_in), all as it runs."""
        apart = group is not None and bool(self.beside())
        # What stops every thread, and what stops the hubs' threads: one and the same where nothing on no hub is lit.
        # Where something is, either wakes the thread that looks (`wake`), so that it sees at once which it was.
        wake = threading.Event()
        stop = Waking(wake) if apart else wake
        rows = Waking(wake) if apart else stop
        listener, following = self.listener, self.following
        now = self.clock()
        self.minute_at, self.spent, self.counted = now, time.process_time(), listener.numbers()
        self.told, self.read, self.asks = None, dict.fromkeys(self.read, 0), [0, 0.0]
        self.log(whose(listener, 'following the master: ', "playing this PC's own settings: ")
                 + ('; '.join([f'{linkhub.short(kept.serial)} a row of {kept.lights} lights' for kept in hubs]
                              + ([] if self.plug is None else [f"the plug's fans a row of {self.plug.lights} lights"]))
                    or 'no hub is held, only what is on no hub'))
        self.looks_from = None
        self.see_map(hubs)
        feeding = self.feeding(hubs, listener, following, rows, end)
        threads = list(feeding)
        if self.plug is not None:                   # the fans on the board's plug: a row of their own, on a thread of its own
            threads.append(threading.Thread(target=self.plug_feed, args=(listener, following, stop), name='keeper-plug', daemon=True))
        # The graphics card and the cooler's screen, when this keeper was given them: a thread each, which no hub waits for.
        if self.open_card is not None:
            threads.append(threading.Thread(target=self.card_feed, args=(listener, following, stop), name='keeper-card', daemon=True))
        if self.open_screen is not None:
            threads.append(threading.Thread(target=self.screen_feed, args=(following, stop, listener), name='keeper-screen', daemon=True))
        if self.open_board is not None:
            threads.append(threading.Thread(target=self.board_feed, args=(listener, following, stop), name='keeper-board', daemon=True))
        self.card_changes = self.screen_sent = self.board_changes = self.plug_changes = 0
        for thread in threads:
            thread.start()
        try:
            while not stop.is_set() and not self.stopping() and (end is None or self.clock() < end) and self.listener is listener:
                if apart and rows.is_set():         # the hubs' threads have stopped: a hub's fault leaves the hubs out, and the rest goes on
                    for thread in feeding:
                        thread.join()
                    error = next((kept.error for kept in hubs if kept.error is not None), None)
                    if error is None or not isinstance(error, HUB_FAULTS) or self.gave_way is not None:
                        break
                    self.hubs_out(group, hubs, error)
                    rows, feeding = Waking(wake), []
                    wake.clear()
                    if stop.is_set():               # set as this cleared it: seen at the next look
                        wake.set()
                self.pause(wake, self.poll)
                now = self.clock()
                self.look(now)
                self.blow_card(now)                 # the master's Tornado Mode: the graphics card's own fans too
                if self.card is not None and not self.card_listed:
                    self.say_found(hubs)            # the card answered only now: what was found, and the master's map, tell of it
                # A test picture for the map: the hubs' threads show it while it stands. Asked at
                # every look here, four times a second: the owner clicks a device on the master
                # and looks at this PC, and a second's wait is felt.
                self.standing(now, self.poll)
                self.see_map(hubs)
                self.say_following(hubs, listener, following, now)
                self.say_readings(hubs, now)
                self.look_at_plug(hubs)
                if apart and not hubs and self.knock(now):
                    self.take_in(group, hubs)       # every hub can be had now: taken, each with a thread of its own
                    feeding = self.feeding(hubs, listener, following, rows, end)
                    for thread in feeding:
                        thread.start()
        finally:
            stop.set()
            rows.set()
            for thread in threads + feeding:
                thread.join()
        if self.gave_way is not None:
            self.log(f'the lights give way and show the still colour again: the picture could not be drawn ({self.gave_way})')
        for kept in hubs:
            if kept.error is not None:
                raise kept.error

    def feeding(self, hubs, listener, following, stop, end):
        """A thread for each hub of `hubs` (feed), not started; `stop` ends them."""
        for kept in hubs:
            kept.lates, kept.error, kept.late_frames = [], None, 0
        return [threading.Thread(target=self.feed, args=(kept, hubs, listener, following, stop, end),
                                 name=f'keeper-{linkhub.short(kept.serial)}', daemon=True) for kept in hubs]

    def see_map(self, hubs):
        """This machine's looks for the themes (rig.py), made on its map as it stands:
        made when following begins and again whenever the map's file or what was found
        changed (the owner turns a fan on the master's page, the card answers late), so
        every light is lit from where it now is. Each hub's row and the card's are then
        coloured by the theme's look for this machine; a theme that has none, a map that
        cannot be read: the plain picture; a look that fails:
        the plain picture in each frame it cannot give (rig.Machine.row). Asked at every
        look of the main thread; a fault here is said once and never reaches the fans."""
        try:
            from ..devices import cardlights
            from ..themes import rig
            from ..map import machine
            try:
                stamp = machine.map_file(self.pairing).stat().st_mtime_ns
            except OSError:
                stamp = None
            rows = [[(name, kind, lights) for name, lights, kind in getattr(kept, 'row', None) or ()] for kept in hubs]
            plug = list(self.plug.rows) if self.plug is not None else []
            card = [cardlights.MAP_ROW] if self.card is not None else []
            seen = (stamp, tuple(map(tuple, rows)), bool(card)) if not plug else (stamp, tuple(map(tuple, rows)), bool(card), tuple(plug))
            if seen != self.looks_from:
                self.looks_from = seen
                try:
                    held = machine.read(self.pairing)
                except machine.Wrong:
                    held = {'case': None, 'devices': {}}
                looks = rig.Machine(rig.lights_of([device for row in rows for device in row] + plug + card, held))
                for kept, row in zip(hubs, rows):
                    kept.row_of = rig.row_of(looks, [name for name, _, _ in row])
                self.plug_row_of = rig.row_of(looks, [name for name, _, _ in plug]) if plug else None
                self.card_row_of = rig.row_of(looks, [name for name, _, _ in card]) if card else None
                self.looks, self.faults_said = looks, {}
            # a copy: the hubs' threads add a theme's first fault while this reads it
            faults = dict(self.looks.faults) if self.looks is not None else None
            if faults is not None and faults != self.faults_said:
                for theme, why in faults.items():
                    if self.faults_said.get(theme) != why:
                        self.log(f'the look for {theme} is not used in a frame it cannot give, the plain picture instead: {why}')
                self.faults_said = faults
        except Exception as error:
            if self.looks_from != ('fault', repr(error)):
                self.looks_from = ('fault', repr(error))
                self.log(f"this machine's looks could not be made, the plain picture instead: {error!r}")
            for kept in hubs:
                kept.row_of = None
            self.looks = self.card_row_of = self.plug_row_of = None

    def feed(self, kept, hubs, listener, following, stop, end):
        """One hub while the master is followed, on a thread of its own: its fans first,
        then a frame for the show time, then one question of a reading in hand."""
        from ..link import follow
        try:
            now = self.clock()
            next_read, next_speeds, next_decide = now + 1.0, now + SPEEDS_EVERY, now + 1.0
            reading = began = None
            # what a change of is decided on at once: a master's dial, and this PC's own number where it is what the fans turn at
            said = (lambda: (self.dialled(listener), self.number())) if whose(listener, True, False) else self.number
            seen, dial_seen = self.coolant_no, said()
            while not stop.is_set():
                now = self.clock()
                if end is not None and now >= end:
                    break
                # The fans come first.
                if reading is not None and not reading.done and now - began > PATIENCE:
                    reading.finish()                # drawing does not keep up: the lights wait, the reading does not
                if reading is not None and reading.done:
                    if not self.take_reading(kept, reading.tables, now):
                        next_speeds = now           # the speeds did not come: ask again with the next reading
                    reading = None
                number, dial = self.coolant_no, said()
                if number != seen or dial != dial_seen or now >= next_decide:   # a new coolant reading, the dial or the number moved, or a second without either
                    fresh, seen, dial_seen, next_decide = number != seen, number, dial, now + 1.0
                    own_number = self.number()
                    with self.lock:
                        wrong = self.amiss(hubs, now, own_number)
                    self.set_fans(kept, now, wrong, fresh)
                if reading is None and now >= next_read:
                    next_read = now + 1.0
                    places = (linkhub.TEMPERATURES,) if kept.pumps else ()     # only the coolant's hub is asked for temperatures
                    if now >= next_speeds:
                        next_speeds, places = now + SPEEDS_EVERY, places + (linkhub.SPEEDS,)
                    if places:
                        reading, began = kept.hub.reading(places), now
                # Then Time Warp and the light. The light of a fan in Time Warp must not change
                # at all, so a fan goes in only once the master's still colour is on it, or its
                # own part of the theme's picture the master holds, and comes out before the
                # theme's light moves on it again.
                # A test picture that stands takes the place of the master's, held still, and
                # a fan is taken out of Time Warp for it.
                settings = following.settings
                test = self.test_frame(kept, self.order)
                # the runs of this hub's row that stand on the theme's picture: its Time Warp fans
                held = kept.held if settings is not None and not settings['warp'] and settings.get('warp_picture') is not None else ()
                on = test is None and settings is not None and bool(kept.warps) and (settings['warp'] or bool(held))
                if not on:
                    kept.warp_refused = None
                    if (kept.warp is not None or kept.hub.warped) and now >= kept.warp_again:    # in it, or maybe in it
                        if self.set_warp(kept, None, 'off'):
                            kept.warp = None
                        else:
                            kept.warp_again = now + RETRY
                colours = None
                if kept.lit:
                    drawn = self.clock()
                    show = listener.clock.now(drawn)
                    if test is not None:
                        colours = test
                    else:
                        try:
                            # a held fan's picture is made up for Time Warp's dimness once the hub has it in
                            colours = following.frame(show, kept.lights, getattr(kept, 'row_of', None) or follow.plain,
                                                      held, kept.warp is not None)
                        except Exception as error:  # the picture's fault, not the hub's: the lights give way
                            self.gave_way = repr(error)
                            break
                if colours is not None:
                    kept.hub.light(colours)
                    taken = self.clock()
                    late = listener.clock.now(taken) - show
                    kept.lates.append(late)
                    if late > LATE_FRAME:
                        self.say_late(kept, late, taken - drawn, taken)
                    if on and following.settings is settings:       # the frame just sent had this still colour, or picture, on them
                        wanted = turned(settings['warp_turn'])
                        if wanted != kept.warp and wanted != kept.warp_refused:
                            if self.set_warp(kept, wanted, f"on, the blades {way(settings['warp_turn'])}"):
                                kept.warp, kept.warp_refused = wanted, None
                            else:
                                kept.warp_refused = wanted
                    if reading is not None:
                        reading.step()              # one question behind the frame, and never more
                elif reading is not None:
                    reading.step()                  # nothing to light: ask on all the same
                else:
                    stop.wait(0.05)
        except Exception as error:                  # a hub that stopped answering, a speed it would not take: handed back
            kept.error = error
        finally:
            if kept.hub.warped:                     # whenever it stops following, every fan comes out of Time Warp
                out = kept.hub.unwarp()
                kept.warp = None
                self.log(f'{linkhub.short(kept.serial)}: Time Warp off as it stops following: '
                         + ('the hub took it' if out else 'THE HUB DID NOT TAKE IT; it is tried once more at the hand-back'))
            stop.set()

    def plug_feed(self, listener, following, stop):
        """The fans on the board's plug while settings stand, on a thread of their own: about
        thirty times a second the row's colours for the show time, by the call a hub's row
        is lit from (a test picture in its place while one stands), left on the Chain for
        the chip's worker when they changed. A picture that cannot be drawn gives way to
        the still colour, as a hub's does: it ends following. Whatever else goes wrong is
        the chip worker's, and nothing here waits for the chip."""
        from ..link import follow
        sent = None
        try:
            while not stop.is_set():
                now = self.clock()
                colours = self.plug_test(self.order)
                if colours is None:
                    try:
                        colours = following.frame(listener.clock.now(now), self.plug.lights, self.plug_row_of or follow.plain)
                    except Exception as error:      # the picture's fault: the lights give way
                        self.gave_way = repr(error)
                        break
                if colours is not None and colours != sent:
                    self.plug.put(colours)
                    sent = colours
                    self.plug_changes += 1
                self.rest(stop, PLUG_EVERY)
        finally:
            stop.set()

    # The graphics card and the cooler's screen, which are on no hub (cardlights.py, coolerscreen.py).

    def look_for_card(self, now, again=False):
        """The card's lights: the ones that answered, or, when there are none, asked for
        once more if `look_every` seconds have passed since the last asking (`again`: at
        once). None when this keeper has no card or it does not answer. What it said is
        in the log once, and again only when it says something else."""
        if self.open_card is None or self.card is not None:
            return self.card
        if not again and self.card_tried is not None and now - self.card_tried < self.look_every:
            return None
        self.card_tried = now
        try:
            card = self.open_card()
            self.card, self.card_trouble = card, None
            self.log(f"the graphics card's lights answer at 0x{card.address:02X}: one more row, of {card.zones} lights")
        except Exception as error:                  # no such library, no such card, a controller that is silent: anything
            if repr(error) != self.card_trouble:
                self.card_trouble = repr(error)
                self.log(f"the graphics card's lights are left alone: {error}")
        return self.card

    def card_test(self, order, row):
        """The card's five colours for the test that stands (machine.picture, as a hub's
        row gets its own), the same bytes for as long as it stands; None when none does."""
        if order is None:
            return None
        key = (order['picture'], order['device'], order['colour'], order.get('sits'))
        if self.card_key != key:
            self.card_key, self.card_picture = key, None
            try:
                from ..map import machine
                picture = machine.picture(order, [row], self.everyone)
                if len(picture) == 3 * row[1]:
                    self.card_picture = picture
            except Exception as error:
                self.log(f'the card: the test picture could not be made: {error!r}')
        return self.card_picture

    def card_feed(self, listener, following, stop):
        """The graphics card while the master is followed, on a thread of its own: about
        thirty times a second the row's colours for the show time, by the call a hub's
        row is lit from, and to the card when they changed. Whatever goes wrong with the
        card is said once, the card is let be and looked for again; it ends no hub's
        thread. When this ends, the card keeps the colour it last had."""
        from ..link import follow
        sent = None
        while not stop.is_set():
            try:
                now = self.clock()
                card = self.look_for_card(now)
                if card is not None:
                    from ..devices import cardlights
                    name, kind, _ = cardlights.MAP_ROW
                    colours = self.card_test(self.order, (name, card.zones, kind))
                    if colours is None:
                        colours = following.frame(listener.clock.now(now), card.zones, self.card_row_of or follow.plain)
                    if colours != sent:
                        card.colour([tuple(colours[at:at + 3]) for at in range(0, len(colours), 3)])
                        sent = colours
                        self.card_changes += 1
            except Exception as error:              # a word refused past its waits, the library gone, a picture that cannot be drawn
                self.card, sent, self.card_tried = None, None, self.clock()
                if repr(error) != self.card_trouble:
                    self.card_trouble = repr(error)
                    self.log(f"the graphics card's lights are left alone: {error}")
            self.rest(stop, CARD_EVERY)

    def board_feed(self, listener, following, stop):
        """The motherboard's own light while the master is followed, on a thread of its
        own: about thirty times a second the plain picture's colour for one light at the
        show time, by the call a hub's row is lit from, and to the board when it changed.
        Whatever goes wrong is said once, the board is let be (its door closed, nothing
        more sent) and looked for again every `look_every` seconds; it ends no hub's
        thread. When this ends, the board keeps the colour it last had."""
        from ..link import follow
        fresh = self.board is not None
        while not stop.is_set():
            try:
                now = self.clock()
                if self.board is None and (self.board_tried is None or now - self.board_tried >= self.look_every):
                    self.board_tried = now
                    self.board, fresh = self.open_board(), True
                if self.board is not None:
                    colour = tuple(following.frame(listener.clock.now(now), 1, follow.plain))
                    if self.board.colour(colour):
                        self.board_changes += 1
                        if fresh:                   # said when it took a page, not when it was opened: opening sends nothing
                            fresh, self.board_trouble = False, None
                            self.log("the motherboard's own light is found: one more light, of one colour")
            except Exception as error:              # no such device, a page of the wrong length, a page refused: anything
                board, self.board, self.board_tried = self.board, None, self.clock()
                with contextlib.suppress(Exception):
                    close = getattr(getattr(board, 'door', None), 'close', None)
                    if close:
                        close()
                if repr(error) != self.board_trouble:
                    self.board_trouble = repr(error)
                    self.log(f"the motherboard's own light is left alone: {error}")
            self.rest(stop, BOARD_EVERY)

    def screen_feed(self, following, stop, listener=None):
        """The cooler's screen while the master is followed, on a thread of its own: the
        picture of the theme that plays, sent when the theme changes (a screen cannot
        fade, so when the lights are half turned to the new theme; and again every
        SCREEN_AGAIN seconds, if a picture does not stay by itself), at the master's
        brightness. A theme that has a moving picture (coolerscreen.theme_loop) shows
        the frame the show time names (rig.screen_frame: the theme's own pick when it has
        one, else the plain loop), so this screen is at the same frame as any other that
        plays it, and as the master draws it on the 3D page; it is looked at twice a
        frame. A theme with no picture: the screen is let go, back to its own. So it is
        when this ends. Whatever goes wrong is said once and looked at again."""
        from ..devices import coolerscreen
        from ..themes import rig
        screen = shown = shown_at = bright = bright_at = tried = trouble = None
        pictures, rest = {}, SCREEN_EVERY
        try:
            while not stop.is_set():
                try:
                    now, settings = self.clock(), following.settings
                    show = listener.clock.now(now) if listener is not None and settings is not None else None
                    # a screen cannot fade: it takes a new theme's picture when the lights are half turned
                    theme, chosen = (None, None) if settings is None else (settings['theme'], None) if show is None else following.shown(show)
                    if theme not in pictures:
                        pictures[theme] = (coolerscreen.theme_picture(theme), coolerscreen.theme_loop(theme) if listener is not None else None)
                    jpeg, loop = pictures[theme]
                    frame, rest = None, SCREEN_EVERY
                    if loop is not None and show is not None:    # its moving picture: the frame of this show time, by the one rule every machine picks it by
                        frame = rig.screen_frame(theme, show, chosen, len(loop[1]), loop[0])
                        jpeg, rest = loop[1][frame], min(SCREEN_EVERY, 0.5 / loop[0])
                    if jpeg is None:
                        if screen is not None:      # this theme has no picture for it: back to its own
                            held, screen, shown = screen, None, None
                            held.close()
                            self.log(f"the cooler's screen is let go: the theme {theme} has no picture for it")
                    else:
                        if screen is None and (tried is None or now - tried >= self.look_every):
                            tried = now
                            screen, shown, bright, bright_at = self.open_screen(), None, None, None
                        if screen is not None:
                            if shown != (theme, frame) or (SCREEN_AGAIN is not None and now - shown_at >= SCREEN_AGAIN):
                                screen.show(jpeg)
                                if shown is None or shown[0] != theme:
                                    self.log(f"the cooler's screen shows the picture of {theme}" + (
                                        '' if frame is None else f': it moves, {len(loop[1])} frames at {loop[0]} a second'))
                                shown, shown_at, trouble = (theme, frame), now, None
                                self.screen_sent += 1
                            percent = max(0, min(100, round(100 * settings['brightness'])))
                            if percent != bright and (bright_at is None or now - bright_at >= SCREEN_EVERY):
                                screen.tell(coolerscreen.brightness(percent))
                                bright, bright_at = percent, now
                except Exception as error:          # unplugged, held by another, a report it did not take: anything
                    if repr(error) != trouble:
                        trouble = repr(error)
                        self.log(f"the cooler's screen is left alone: {error}")
                    held, screen, shown, tried = screen, None, None, self.clock()
                    if held is not None:
                        with contextlib.suppress(Exception):
                            held.close(ours_stays=True)     # only its handle: nothing more is sent to a screen that just failed
                    rest = SCREEN_EVERY
                self.rest(stop, rest)
        finally:
            if screen is not None:
                with contextlib.suppress(Exception):
                    screen.close()                  # let go: back to its own picture
                self.log("the cooler's screen is let go as " + whose(listener, 'the master is no longer followed',
                                                                    "this PC's own settings are no longer played"))

    def set_warp(self, kept, wanted, words, quiet=False):
        """Put the fans of one hub that can into Time Warp (`wanted`: a setting, see
        turned()) or take them out (None). True when the hub took it; what it answered
        goes into the log (`quiet`: only when it did not). A hub that will not take it is
        no fault of the fans' and the keeper goes on; a hub that does not answer at all
        is a hub that stopped answering, as ever."""
        if not kept.warps:
            return True
        began = self.clock()
        taken = kept.hub.set_warp(dict.fromkeys(kept.warps, wanted))
        kept.warp_changed = self.clock()
        took, said = 1000 * (kept.warp_changed - began), kept.hub.warp_said
        if not taken or not quiet:
            answers = ', '.join(f'{which} status {reply.status}' if reply is not None else f'{which} not sent' for which, reply in said.items())
            self.log(f'{linkhub.short(kept.serial)}: Time Warp {words}, for its fans on {", ".join(map(str, kept.warps))}: '
                     + (f'the hub took it in {took:.0f} ms' if taken else f'THE HUB DID NOT TAKE IT ({answers})'))
        return taken

    def say_late(self, kept, late, took, now):
        """A frame the hub had far later than any usual one: said in the log by itself,
        with what tells its two causes apart. `late` is by the show time, `took` what the
        hub took over the frame by this PC's stopwatch. When the two agree the hub (or
        this PC) was slow; when they do not, the show time itself moved by the
        difference while the frame was on its way, and no light was late by it."""
        with self.lock:
            kept.late_frames += 1
            count = kept.late_frames
        if count <= LATE_SAID:
            packets = ' and '.join(f'{1000 * each:.1f}' for each in kept.hub.light_took)
            self.log(f'{linkhub.short(kept.serial)}: a frame was {1000 * late:.1f} ms late: by the stopwatch the hub took '
                     f'{1000 * took:.1f} ms over it, and the show time moved {1000 * (late - took):+.1f} ms meanwhile; '
                     f'its packets were answered after {packets} ms; Time Warp '
                     + ('on' if kept.warp is not None else 'off')
                     + (f', {now - kept.warp_changed:.1f} s after its last change' if kept.warp_changed is not None else ''))

    def take_reading(self, kept, tables, now):
        """Keep what a reading brought: {place: {channel: value}}. False when the speeds
        were asked for and did not come."""
        came = True
        with self.lock:
            if linkhub.SPEEDS in tables:
                kept.rpm = tables[linkhub.SPEEDS]
                if kept.rpm:
                    kept.read_at = now
                came = bool(kept.rpm)
                self.read['speeds'] += 1
                if any(kept.rpm.get(channel) is None for channel in kept.fans + kept.pumps):
                    self.read['speeds short'] += 1      # the hub left a fan out, or gave no table at all
            if linkhub.TEMPERATURES in tables:
                kept.degrees = tables[linkhub.TEMPERATURES]
                read = kept.degrees.get(kept.pumps[0]) if kept.pumps else None
                if read is not None:
                    self.recent = (self.recent + [read])[-5:]
                    self.coolant, self.coolant_at = sum(self.recent) / len(self.recent), now
                    self.coolant_no += 1
                if kept.pumps:
                    self.read['coolant' if read is not None else 'no coolant'] += 1
        return came

    def say_following(self, hubs, listener, following, now):
        """Into the log: what the master told, when it changes; and once a minute what
        following did and what it cost."""
        settings = following.settings
        if settings is not None:
            told = (settings['theme'], settings['theme_at'], round(settings['brightness'], 2), settings['warp'],
                    tuple(settings['warp_colour']), settings['warp_turn'], settings.get('warp_picture'))
            dial_only = self.told is not None and told[:2] == self.told[:2] and told[3:] == self.told[3:]
            if told != self.told and not (dial_only and now - self.told_at < TOLD_EVERY):
                self.told, self.told_at = told, now
                self.log(whose(listener, 'told by the master', "this PC's own settings say")
                         + f': theme {told[0]} (chosen at show time {told[1]:.3f}), brightness {told[2]:.2f}, '
                         + (f'Time Warp on, colour {",".join(map(str, told[4]))}, the blades {way(told[5])}' if told[3]
                            else f"Time Warp on the theme's picture of show time {told[6]:.3f}, the blades {way(told[5])}" if told[6] is not None
                            else 'Time Warp off')
                         + f'; the show time is {listener.clock.now():.3f}')
        lasted = now - self.minute_at
        if lasted < MINUTE:
            return
        numbers, spent = listener.numbers(), time.process_time()
        parts = []
        for kept in hubs:
            lates, kept.lates = kept.lates, []
            parts.append(f'{linkhub.short(kept.serial)} {len(lates) / lasted:.1f} frames a second'
                         + (f', a frame {1000 * statistics.median(lates):.1f} ms late as usual and {1000 * max(lates):.1f} at the most'
                            if lates else ''))
        if self.plug is not None:                   # the plug's fans: the frames they were given
            plug, self.plug_changes = self.plug_changes, 0
            parts.append(f"the plug's fans {plug / lasted:.1f} frames a second")
        held = memory()
        with self.lock:
            read, self.read = self.read, dict.fromkeys(self.read, 0)
            late = sum(kept.late_frames for kept in hubs)
            for kept in hubs:
                kept.late_frames = 0
        asks, self.asks = self.asks, [0, 0.0]
        changes, pictures, self.card_changes, self.screen_sent = self.card_changes, self.screen_sent, 0, 0
        board, self.board_changes = self.board_changes, 0
        maps = numbers.get('maps', 0) - self.counted.get('maps', 0)
        self.log(f'following for {lasted:.0f} s: ' + '; '.join(parts)
                 + f'; frames over {1000 * LATE_FRAME:.0f} ms late: {late}'
                 + (f"; its own settings were looked at {numbers['looks'] - self.counted['looks']} times "
                    f"and had changed {numbers['changes'] - self.counted['changes']} times" if whose(listener, False, True) else
                    f'; beats: {numbers["beats"] - self.counted["beats"]} heard, {numbers["missed"] - self.counted["missed"]} missed, '
                    + f'the show time found moved {numbers["retaken"] - self.counted["retaken"]} times, '
                    + ('a line is live' if numbers['live'] else "no line: going on by this PC's own clock"))
                 + f'; read: the coolant {read["coolant"]} times and {read["no coolant"]} times it did not come, '
                   f'the speeds {read["speeds"]} times, {read["speeds short"]} of them with a fan left out'
                 + f'; a test picture was asked for {asks[0]} times, which took {1000 * asks[1]:.0f} ms in all'
                 + (f"; the master's mapper sent {maps} messages" + (f', {self.mapper.refused} refused since the keeper started'
                                                                      if self.mapper is not None and self.mapper.refused else '') if maps else '')
                 + ('' if self.open_card is None else
                    f'; the card changed colour {changes / lasted:.1f} times a second' if self.card is not None else '; the card does not answer')
                 + ('' if self.open_screen is None else f"; the cooler's screen was sent {pictures} pictures")
                 + ('' if self.open_board is None else
                    f"; the board's light changed colour {board / lasted:.1f} times a second" if self.board is not None
                    else "; the board's light is not found")
                 + f'; it took {100 * (spent - self.spent) / lasted:.1f} % of one core'
                 + (f' and holds {held:.0f} MB' if held is not None else ''))
        self.minute_at, self.spent, self.counted = now, spent, numbers


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(prog='python -m orchestratorgb.engine.keeper', description=__doc__.split('\n')[0])
    parser.add_argument('--stop', action='store_true', help='tell a running keeper to stop, and wait until it has')
    parser.add_argument('--seconds', type=float, help='keep for this long and stop (for trying it)')
    parser.add_argument('--log-every', type=float, default=10.0, help='seconds between two lines of readings in the log')
    args = parser.parse_args(argv)
    where = folder()
    if args.stop:
        where.mkdir(parents=True, exist_ok=True)
        (where / 'keeper.stop').write_text('stop')
        for _ in range(40):                         # a running keeper removes the file as it leaves
            if not (where / 'keeper.stop').exists():
                return 0
            time.sleep(0.5)
        (where / 'keeper.stop').unlink()            # none was running: do not stop the next one
        return 1

    def leave(*_):
        raise KeyboardInterrupt
    # a kill that can be caught leaves through the hand-back too; so does a closed terminal, which on Linux ends a program (SIGHUP)
    for name in ('SIGTERM', 'SIGBREAK', 'SIGHUP'):
        with contextlib.suppress(AttributeError, ValueError):
            signal.signal(getattr(signal, name), leave)
    handed = ways()
    keeper = Keeper(log_every=args.log_every, **handed)
    if not handed:
        keeper.log("this is not Windows: the keeper keeps the hubs, and leaves the graphics card, the board's own light and "
                   "the cooler's screen alone (the way to each is written for Windows only)")
    with contextlib.suppress(OSError):
        (keeper.where / 'keeper.stop').unlink()     # a stop left over from before is not for this run
    card_fans_left(keeper)                          # a keeper killed in the middle of Tornado Mode: the card's fans back first
    try:
        keeper.run(args.seconds)
    except KeyboardInterrupt:
        keeper.log('stopped from outside; every hub it held was handed back')
        return 130
    return 0


if __name__ == '__main__':
    sys.exit(main())
