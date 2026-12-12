"""What a kind of device is, and what places a kind of case has: the same for everyone
who owns one.

docs/MULTI_MACHINE.md, "The map", keeps two things apart. What a kind of device is (a QX
fan has 34 lights in four rings, and which comes first) lives in the project: here. Where
this one sits is the machine's own (machine.py, a file that is never in git).

A kind of device is its rings of lights, in the order the hub counts them: how many, how
far from the middle in millimeters, and on which face (1 the lit face, the one with the
hub's cap on a fan that is not a reverse one; -1 the other). Within a ring on the lit
face the lights run clockwise seen from that face, starting where the machine's own
entry says (its `turn`).

**A ring on the other face runs clockwise seen on its own face, from the same place on
its own face**: so seen from the lit face it runs the other way, mirrored across the
fan's own upright. To say where that upright is, a kind with lights on both faces has a
`datum`: where a ring's first light is on its own face, in degrees clockwise from the
fan's own top (ring_turns). The QX's is 135, half past four: measured on real fans (the
first light of each outer ring at the 4 o'clock position, 30 degrees a light, clockwise
on the viewed face: linkmap.py, which puts a light's middle half a step on). That the
two faces mirror was seen on a real QX with half of each ring lit: the
front ring's half and the back ring's were each other's mirror, their two white lights
side by side at the bottom. A fan is screwed on
square, so a QX's true turn is its datum or a quarter, a half or three quarters more.

What is known and what is not:
- QX and LX: the rings and their order were seen on real fans
  (linkmap.py, case-fans.js). The radii are traced from Corsair's pictures of the 120 mm
  fans (FAN_KINDS in case-fans.js). Seen for the QX's two outer rings: where the first
  light is and that the two faces mirror. Not seen: where the first light of each of its
  hub rings is (taken to be as the outer rings'), and the LX's datum (its lights are
  all on one face, so nothing here needs it).
- RX: eight lights round the hub that light the blades. Which is first and which way they
  run has been seen by nobody.
- TITAN: the hub counts 20 lights for the cooler and 24 more for its screen cap, and
  lists the cap after it as a device of its own that has none (seen on one hub). Here
  they are two kinds, `titan` with its 20 and
  `cap` with its 24, and apart() gives the cap its own lights back, so that each is
  lit, placed and turned by itself. Which ring is the outer one, where each
  one's first light is and which way it runs has been seen by nobody; both are drawn as
  rings round the head until someone has.
- A plain fan (PLAIN: `fan120`, `fan140`, `fan200`, one kind for each size): any fan whose
  lights are a chain of their own, as the fans on a plug of a board's light chip are
  (plug_fans.py). Nothing on a plug says what is chained there, so how many lights each
  has is its owner's word, and its kind is its size: one ring of as many lights as it has,
  as far from the middle as an LX's outer ring is on a 120 and as far again for a bigger
  one, its first light where the entry's turn says and the rest clockwise from there seen
  from the lit face. Where on a real fan the lights are (round its frame, or in its hub
  lighting the blades) and which way they run is not known here: the person turns the
  entry until the real lights match the "split" picture (machine.py), so a ring that runs
  the other way is put right by the facing, as on any fan.

A kind of case is its places for a fan: where the middle of a 120 mm fan is, in the case's
own millimeters (+X front, +Y up, +Z the glass side, the floor's middle under the case at
0, as the 3D models have it), and which way is out of the case there. A case has more
room than its maker's table has places: the 7000D's table has twelve, and one can hold
fifteen fans, because a place can hold two fans with a radiator between them
(STACK).

Two kinds of case are here (CASES, and ABOUT for what each is in words). `7000d` is a
real one, its places where its maker's table puts a fan. `plain` is for every case nobody
has drawn: a box with places on every side a fan can sit. **A place of the plain case is
on the right side and in the right order, and not at the real millimetres of anyone's
case.** That is enough for a map and for a look: a look is drawn from where the lights
are, so it lights the right fans in the right order along each side; how far apart two
fans really are, and how big the case is, it does not know there. A person whose case is
not drawn says `plain` (python3 -m orchestratorgb.map.machine case plain) and puts each fan into the
place on its own side that has its turn in the row.
"""
from collections import namedtuple

Ring = namedtuple('Ring', 'count radius face')
# sure: the rings' order was seen on a real one. datum: where a ring's first light is on its
# own face, degrees clockwise from the fan's own top; None where nobody has measured it.
# mark: where the "split" picture is read when the entry is right, in degrees clockwise from
# the place's up toward its side: 180, the bottom, for a fan and for the cooler's cap (the
# cap has an LED right in the middle there); 90, half way up the side, for
# the cooler, whose light shows there and nowhere else through the glass (seen on a photo
# of one: by far the strongest spot for its lights).
# meet: False where the white light itself is at the mark (a fan's lights are seen one by
# one). True where the white light and its green tail MEET at the mark: the cooler's lights
# shine through its side wall and run together into two glows, green above and white below
# (on that photo, about half white and half green on that side).
BOTTOM, SIDE = 180, 90
Kind = namedtuple('Kind', 'name rings sure datum mark meet', defaults=(None, BOTTOM, False))

# A plain fan's kind by its size in millimetres (the top of this file), and how far from its middle its one ring of
# lights is, for each millimetre of its size: an LX's outer ring on a 120.
PLAIN = {'fan120': 120, 'fan140': 140, 'fan200': 200}
PLAIN_RING = 55.4 / 120

KINDS = {
    'qx': Kind('iCUE LINK QX RGB', (Ring(12, 54.0, 1), Ring(12, 54.0, -1), Ring(6, 18.3, 1), Ring(4, 18.3, -1)), True, 135),
    'lx': Kind('iCUE LINK LX RGB', (Ring(12, 55.4, 1), Ring(6, 18.3, 1)), True),
    'rx': Kind('iCUE LINK RX RGB', (Ring(8, 21.5, 1),), False),
    'titan': Kind('iCUE LINK TITAN', (Ring(20, 36.0, 1),), False, None, SIDE, True),
    'cap': Kind("iCUE LINK TITAN's screen cap", (Ring(24, 29.2, 1),), False),
    # A plain fan's ring has as many lights as the fan has (rings()): 0 here stands for that.
    **{key: Kind(f'a plain fan of {size} mm', (Ring(0, round(PLAIN_RING * size, 1), 1),), False) for key, size in PLAIN.items()},
}

# The hub's own number for a kind of device (linkhub.KINDS) to the kind here.
OF_HUB = {1: 'qx', 2: 'lx', 3: 'rx', 6: 'cap', 15: 'rx', 17: 'titan'}
# The kinds a hub puts into Time Warp: the QX and the LX (linkhub.WARP_KINDS, by the hub's own
# numbers; tests/test_machine.py holds the two alike). An RX is refused by its hub, and the
# cooler is never asked.
WARPS = ('qx', 'lx')
# A device whose hub counts another's lights with its own: the cooler, its screen cap's.
CARRIES = {'titan': 'cap'}

# A kind of lit memory stick: its maker's name for it, and the places on a board's memory bus
# one may stand at. Every stick of the family wakes at one shared place, 0x77, and is moved
# from there to a place of its own (ram.py, which speaks to them). Which two places a PC's
# sticks stand at is that PC's own, since what else answers on a memory bus differs from
# board to board: its config names them (config.py, `ram`), and may name only these. They
# are the seven beside the shared one, clear of what a memory bus carries for the sticks
# themselves: their own data and its locks (0x30 to 0x37, 0x50 to 0x57) and their
# thermometers (0x18 to 0x1f). Tried: 0x73 and 0x74, on one PC, and no other.
Stick = namedtuple('Stick', 'name places')
STICKS = {'trident-z-rgb-ddr4': Stick('G.Skill Trident Z RGB (DDR4)', tuple(range(0x70, 0x77)))}


def _own(kind):
    return sum(ring.count for ring in KINDS[kind].rings)


def kind_of(hub_kind, lights):
    """The kind for what a hub reports: one known here, or 'other' for a device whose
    lights are only counted. A cooler is one with its own lights or with its cap's
    counted in; a cap is one whatever the hub counts for it (it counts none)."""
    key = OF_HUB.get(hub_kind)
    if key is None:
        return 'other'
    if key in CARRIES.values() or lights == _own(key) or (key in CARRIES and lights == _own(key) + _own(CARRIES[key])):
        return key
    return 'other'


def rings(kind, lights):
    """A kind's rings; for a kind not known here, its lights as one ring with no size.
    A cooler that still has its cap's lights counted in (apart() has not been asked) has
    the cap's ring after its own. A plain fan's one ring has all its lights."""
    if kind in PLAIN:
        return (KINDS[kind].rings[0]._replace(count=lights),) if lights else ()
    if kind in KINDS:
        if kind in CARRIES and lights == _own(kind) + _own(CARRIES[kind]):
            return KINDS[kind].rings + KINDS[CARRIES[kind]].rings
        return KINDS[kind].rings
    return (Ring(lights, 0.0, 1),) if lights else ()


def apart(rows):
    """A hub's devices with every screen cap's lights given back to the cap: `rows` is
    (name, kind, how many lights) in the hub's order, and so is what comes back. A
    cooler that counts 44 followed by a cap that counts none becomes a cooler of 20 and
    a cap of 24. The lights are in the same order on the hub before and after: the
    cooler's, then the cap's. Anything else is left as it is."""
    rows = [tuple(row) for row in rows]
    for at in range(len(rows) - 1):
        (name, kind, count), (after, other, none) = rows[at], rows[at + 1]
        if kind in CARRIES and other == CARRIES[kind] and none == 0 and count == _own(kind) + _own(other):
            rows[at], rows[at + 1] = (name, kind, _own(kind)), (after, other, _own(other))
    return rows


def lit_rings(kind, lights):
    """Which of a device's rings the "split" picture lights: the ones furthest from the
    middle (a QX's two outer rings, an LX's outer ring; a kind with one ring, that one)."""
    shape = rings(kind, lights)
    most = max((ring.radius for ring in shape), default=0.0)
    return [ring.radius == most for ring in shape]


def by_count(lights):
    """The kind of a device of which only the count of lights is known: a known kind
    when exactly one has that many (34 a QX, 18 an LX, 8 an RX, 20 the TITAN or 44 with
    its cap's counted in, 24 the cap: no two alike), else 'other'. Enough to cut a test picture into rings; a device's kind is
    what its hub says (kind_of), and this is never taken for that."""
    alike = [key for key in KINDS if key not in PLAIN and (lights == _own(key) or (key in CARRIES and lights == _own(key) + _own(CARRIES[key])))]
    return alike[0] if len(alike) == 1 else 'other'


def rings_by_count(lights):
    """The rings of a device of which only the count of lights is known (by_count)."""
    return rings(by_count(lights), lights)


def mark(kind):
    """Where the "split" picture is read for a device of this kind, and how: (degrees
    clockwise from the place's up toward its side, whether the white light and its tail
    meet there or the white light itself is there): Kind.mark and Kind.meet. The white
    light at the bottom for a kind not known here."""
    return (KINDS[kind].mark, KINDS[kind].meet) if kind in KINDS else (BOTTOM, False)


def first_turn(kind):
    """The turn of a device of this kind that is screwed on upright with its lit face
    seen: its datum, and 0 for a kind whose datum is not known. A device that has no
    place yet is lit as if it sat so, and a turn is stepped from here."""
    return KINDS[kind].datum or 0 if kind in KINDS else 0


def ring_turns(kind, lights, turn):
    """For each ring of a device whose entry says `turn`: (first, way round). `first` is
    where that ring's own first light is, in degrees clockwise from up seen from the lit
    face; way round is 1 when its lights run clockwise from there seen from the lit
    face, -1 when they run the other way. A ring on the lit face: (turn, 1). A ring on
    the other face of a kind with a datum: mirrored across the fan's own upright, which
    is `datum` back from the first light, so (turn - 2 * datum, -1). Whole degrees."""
    datum = KINDS[kind].datum if kind in KINDS else None
    return [((turn - 2 * datum) % 360, -1) if ring.face < 0 and datum is not None else (turn % 360, 1)
            for ring in rings(kind, lights)]


Place = namedtuple('Place', 'at out')               # the middle of the fan, and the way out of the case there

# A place can hold two fans with a radiator between them (push and pull). The outer one
# is at the place; the inner one is a fan and a radiator further into the case: 25 mm
# and the TITAN's 27. That is one radiator's depth, used for every machine: a machine's map
# has no word for how deep its own radiator is (docs/MULTI_MACHINE.md, "A second
# ring only where the radiator is").
STACK = 52.0


def _row(names, places, out):
    return {name: Place(tuple(float(n) for n in at), out) for name, at in zip(names, places)}


# The Corsair 7000D AIRFLOW's places for a 120 mm fan, from Corsair's own table as
# case-7000d.js has it (CASE_7000D_MOUNTS; tests/test_machine.py holds the two alike).
# front-1 is the top one, top-1 the one nearest the front, tray-1 (behind the board's
# tray, on the cable side) the top one. 'cpu' is the cooler's head on the board and
# 'cpu-cap' its screen cap on that, each at the middle of its lit part as the 3D model
# stands the cooler with its default arguments (case-second-cooler.js; tests/test_machine.py
# holds the two alike): the cap's lit side and the ring of light round its screen. Which
# way round the head is turned there was seen on a photo: its hoses leave toward the case's back.
CASES = {
    '7000d': {
        **_row(('front-1', 'front-2', 'front-3', 'front-4'), [(204.5, y, 0) for y in (480, 360, 240, 120)], (1, 0, 0)),
        **_row(('top-1', 'top-2', 'top-3'), [(x, 556.0, 0) for x in (105, -15, -135)], (0, 1, 0)),
        **_row(('rear-1',), [(-251.0, 420.3, 40.8)], (-1, 0, 0)),
        **_row(('tray-1', 'tray-2', 'tray-3', 'tray-4'), [(153.2, y, -98.5) for y in (490.5, 370.5, 250.5, 130.5)], (0, 0, -1)),
        'cpu': Place((-109.95, 390.5, -10.77), (0, 0, 1)),
        'cpu-cap': Place((-109.95, 390.5, 3.98), (0, 0, 1)),       # the cooler's screen cap, on the head: toward the glass
    },
    # The plain case: a box as big as a big tower, 550 long, 248 wide and 600 high on its
    # feet (the size of the 7000D, the one case drawn for a mapped PC so far, so that the box
    # fits the spot the 3D page has for a mapped PC and its tabs), with a place on every side
    # a fan can sit, each on one 120 mm step. A fan's middle is 20 mm in from the outside of
    # its side. Four in a row is the most real towers offer on a side (a 480 mm radiator's
    # fans), two at the back; so the front, the top, the floor, the glass side and the
    # board's side have four each and the back two: twenty-two, with room for a second fan
    # behind each (STACK). The numbers are case-plain.js' own (CASE_PLAIN_MOUNTS,
    # CASE_PLAIN_COOLER; tests/test_machine.py holds the two alike). front-1 is the top one;
    # top-1 and bottom-1 the ones nearest the front; rear-1 the top one, the back's two
    # beside the board a little toward the glass; glass-1 the one nearest the front of a row
    # low on the glass side; tray-1 the top one of a column beside the board at its front
    # end, behind the tray's plane on the far side, as the 7000D's. 'cpu' and 'cpu-cap' are
    # a cooler's head on the board and its screen cap on that. None of it is any real
    # case's millimetres.
    'plain': {
        **_row(('front-1', 'front-2', 'front-3', 'front-4'), [(255, y, 0) for y in (490, 370, 250, 130)], (1, 0, 0)),
        **_row(('top-1', 'top-2', 'top-3', 'top-4'), [(x, 580, 0) for x in (180, 60, -60, -180)], (0, 1, 0)),
        **_row(('rear-1', 'rear-2'), [(-255, y, 30) for y in (430, 310)], (-1, 0, 0)),
        **_row(('bottom-1', 'bottom-2', 'bottom-3', 'bottom-4'), [(x, 40, 0) for x in (180, 60, -60, -180)], (0, -1, 0)),
        **_row(('glass-1', 'glass-2', 'glass-3', 'glass-4'), [(x, 130, 104) for x in (180, 60, -60, -180)], (0, 0, 1)),
        **_row(('tray-1', 'tray-2', 'tray-3', 'tray-4'), [(150, y, -104) for y in (490, 370, 250, 130)], (0, 0, -1)),
        'cpu': Place((-110.0, 390.0, -11.0), (0, 0, 1)),
        'cpu-cap': Place((-110.0, 390.0, 4.0), (0, 0, 1)),
    },
}

# What each kind of case is, in words, for the person or the agent who says which one a
# machine has (python3 -m orchestratorgb.map.machine cases, case, places).
ABOUT = {
    '7000d': "the Corsair 7000D AIRFLOW: its places are where its maker's own table puts a fan",
    'plain': 'a plain box, for a case nobody has drawn: each place is on the right side and in the right order, '
             "and not at the real millimetres of that case",
}

# What a place's name says, by the word before its number: the same in every kind of case
# here (python3 -m orchestratorgb.map.machine places prints it over each row).
SIDES = {
    'front': 'the front, 1 the top one',
    'top': 'the top, 1 the one nearest the front',
    'rear': 'the back, 1 the top one',
    'bottom': 'the floor, 1 the one nearest the front',
    'glass': 'the glass side, 1 the one nearest the front',
    'tray': "beside the board at its front end, behind the tray's plane on the far side, 1 the top one",
    'cpu': "the cooler: cpu its head on the board, cpu-cap its screen cap on that",
}


def side_of(place):
    """The word a place's name begins with: its side of the case (SIDES), `cpu` for the
    cooler's two."""
    return place.split('-')[0]
