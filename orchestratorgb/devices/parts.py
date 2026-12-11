"""The project's shelf of parts: everything it can drive, by name, and what each one brings.

docs/MULTI_MACHINE.md, "For anyone's PC". How a part is spoken to is the same on every PC
and is in this folder. Which of them a PC has is that PC's own: the
`parts` of its config (config.py), a list of the names below. A part that list does not name
is not that PC's: the app starts no worker for it, opens no device of it, sends it nothing
and lists none of its lights, and the API knows no light of it.

    python3 -m orchestratorgb.pc.found     which of these can be seen on this PC, touching none of them

What the app does only where a PC has the part (app.py starts the workers; the engine and
the board chip's worker go by the lights the state holds, state.State.lights):

    twelve-fans    the keeper of the fans' hub (ownshow.run with the engine's stage: the app
                   takes the hub itself and sends it the engine's frames, each fan's speed
                   by this PC's settings and the Time Warp the frames ask; keeper.py, "The
                   engine's picture"), and what the API says of it (telemetry.poll_hub)
    keyboard       its lights (engine.Keyboard)
    deck           its keys, rings and screen (engine.Deck), and their pictures drawn and
                   kept (deck_icons.IconBank)
    mouse          its lights, written by the app itself (nightsword.py); left alone while
                   a hub service runs on the PC or is set to start with it. While the app
                   lights it, its DPI and sniper buttons rest
    case-strip     the strip's share of the board chip's worker (case_strip.run)
    ram            the sticks' worker (ram.run)
    headset-stand  its lights (st100.py)
    mousepad       its lights, written by the app itself (mm700.py); left alone while a hub
                   service runs on the PC or is set to start with it
    board          the board's own sections, the other share of case_strip.run
    power-supply   the power supply's volts and amps among what that keeper asks the fans'
                   hub once a second, the file kept of them, and `psu` among the API's
                   devices. Asked only where the PC has twelve-fans too: on any other PC
                   the readings say that the app does not hold the fans' hub
    card-fans      the messages to the graphics cards' helper while Tornado Mode blows
                   (cardfans.run)
    hubs           the keeper beside the engine (ownshow.run): every iCUE LINK hub plugged
                   into this PC is taken by the app itself.
                   What is on them is lit by this PC's own map (machine.py) from the theme
                   and the brightness the app plays, and their fans and pump are set by
                   the keeper (keeper.py): the fans by the coolant of a liquid cooler on a
                   hub, where this PC's fan number does not reach them; where no hub has
                   one, at this PC's own fan number (the settings' fan_percent, 50 on a
                   fresh PC, never under 20); a pump at 70 %

What the hub said is told to the API once a second (psu.run): the fans' sensors, the
frames the hub took and the power supply's readings, where a PC has twelve-fans or
power-supply.

One hub cannot be lit two ways, so a PC has `hubs` or `twelve-fans`, never both: a config
that names both is told so, and `hubs` is left out of it (config.check). On Linux the app
takes no hub at all while a hub service runs or is set to start (linkhub.LinuxDoor.held),
so there neither `hubs` nor `twelve-fans` lights a fan for as long as that service stands:
the app says so in its log and in the fans' health, and never stops that service itself.
The mouse and the mousepad go by the same account of the PC: while a hub service stands
the app leaves both to it.

The lights on such hubs are none of the shelf's: which devices a hub has, and how many
lights each, is read from the hub when it is taken, and where each sits is in this PC's map.
The API lists none of them among its lights (GET /v1/lighting).

The shelf's order is the order the lights are listed and streamed in (state.LIGHTS): a new
part goes after the last one that brings lights, never in between.

Stdlib only. Nothing here reads a file, a device or which PC this is.
"""
from collections import namedtuple

from ..map.linkmap import FAN_LEDS, FANS

# lights: {a light's name: how many it has}, in the order they are listed. says: the part in
# a line, for the person who is asked whether they have it.
Part = namedtuple('Part', 'lights says')

SHELF = {
    'twelve-fans': Part({f'fan-{ch}': len(FAN_LEDS[ch]) for ch in FANS},
                        'twelve iCUE LINK fans on one hub, in the layout the themes were written for (linkmap.py): '
                        'the app takes that hub itself'),
    'keyboard': Part({'keyboard': 146}, "the GALLEON 100 SD keyboard's lights"),
    'deck': Part({'deck-keys': 12, 'deck-rings': 8, 'deck-lcd': 1},
                 "that keyboard's built-in Stream Deck: its keys, the rings of its two dials and its screen"),
    'mouse': Part({'mouse': 4}, "the NIGHTSWORD RGB mouse's lights"),
    'case-strip': Part({'case-strip': 64}, "a light strip on the first D_LED header of the board's light chip (IT8297)"),
    'ram': Part({'ram-0': 5, 'ram-1': 5},
                "two lit memory sticks, written over the board's memory bus (ram.py): by the person's word only"),
    'headset-stand': Part({'headset-stand': 9}, 'the ST100 RGB headset stand'),
    'mousepad': Part({'mousepad': 3}, "the MM700 RGB mousepad's lights"),
    'board': Part({'board': 3}, "the X570 AORUS XTREME's own three light sections, on its light chip (board.py)"),
    'power-supply': Part({}, "a power supply on the twelve fans' hub: its watts, asked of the hub by the app"),
    'card-fans': Part({}, "the graphics cards' fans in Tornado Mode, through the helper deploy/install-cardfans.sh installs"),
    'hubs': Part({}, "this PC's iCUE LINK hubs, driven by the app itself, directly: their lights by this PC's own map, and "
                     "their fans and pump by the app's own rule (by a liquid cooler's coolant; with no such cooler, at "
                     "this PC's own fan number). Never together with twelve-fans"),
}
NAMES = tuple(SHELF)


def named(names):
    """Those of `names` that are on the shelf, each once, in the shelf's order. One name by
    itself is that one part."""
    names = (names,) if isinstance(names, str) else tuple(names)
    return tuple(name for name in NAMES if name in names)


def lights(names=None):
    """{a light's name: how many it has} of the parts named, in the shelf's order; of every
    part when none are named (None: the whole shelf, which is no PC's)."""
    names = NAMES if names is None else named(names)
    return {light: count for name, part in SHELF.items() if name in names for light, count in part.lights.items()}
