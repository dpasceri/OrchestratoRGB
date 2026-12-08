"""Property checks for where lights are: a mapped machine's lights in its case
(ledlab/machine.py, from the kinds of device in ledlab/kinds.py) and this PC's
twelve fans on the hub's strand (ledlab/linkmap.py). The rules are the files'
own words: an entry's `turn` is where the first light is, clockwise from up seen
from the lit face; a ring on a fan's other face mirrors the lit face's across
the fan's own upright; the "split" picture lights one white light at the mark
and a green tail before it, wherever the turn puts them, by where the map says
each light is; the strand is the fans in channel order, each fan one run of it.
Machines, devices and entries are made up, in every kind of case the project knows (the
7000D and the plain case, which has places on the floor and on the glass side too); no file
and no device is touched."""
import math
import unittest

from ledlab import kinds, machine
from ledlab.lighting_layout import FAN_ZONES
from ledlab.linkmap import FAN_INNER, FAN_LEDS, FAN_OUTER, FANS, LED_COUNT, LEDS, STRAND_LEN, STRAND_ORDER, column_leds
from ledlab.machine import DARK, SPLIT_START, SPLIT_TAIL, split_colour, split_rings, tail
from ledlab.state import LIGHTS

from tests.props import Gen, booleans, floats, forall, ints, lists, sampled

CASES = sorted(kinds.CASES)             # every kind of case: a machine below is in one of them


def own(kind):
    return sum(ring.count for ring in kinds.KINDS[kind].rings)


def _device(rnd, name):
    """(name, kind, how many lights), as a hub reports one and kinds.kind_of names it:
    a known kind with its own count (the cooler now and then with its cap's counted
    in), a graphics card or a kind not known here with any count."""
    kind = rnd.choice(('qx', 'qx', 'lx', 'lx', 'rx', 'titan', 'cap', 'other', 'aorus'))
    if kind in kinds.KINDS:
        count = own(kind) + (own('cap') if kind == 'titan' and rnd.random() < 0.3 else 0)
    else:
        count = rnd.choice((0, 1, 7, 34, rnd.randint(0, 80)))
    return name, kind, count


def _entry(rnd, case):
    place = rnd.choice(sorted(kinds.CASES[case]))
    layer = 'inner' if place not in ('cpu', 'cpu-cap') and rnd.random() < 0.3 else 'outer'
    return {'place': place, 'facing': rnd.choice(('out', 'in')), 'turn': rnd.choice((0, 90, 135, 359, rnd.randint(0, 359))), 'layer': layer}


def _machine(rnd):
    """A row of devices in a hub's order and a map, in one of the kinds of case, with entries for some."""
    names = rnd.sample([f'{hub}-{channel}' for hub in ('AB12', '0F3C') for channel in range(1, 20)], rnd.randint(1, 8))
    found = [_device(rnd, name) for name in names]
    case = rnd.choice(CASES)
    held = {'case': case, 'devices': {name: _entry(rnd, case) for name, kind, _ in found if rnd.random() < 0.8}}
    return found, held


machines = Gen(_machine)


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def degrees(y, x):
    return math.degrees(math.atan2(y, x)) % 360


def off_by(a, b):
    """How far apart two angles are, in degrees, the short way round."""
    return abs((a - b + 180) % 360 - 180)


def middle_of(places, entry):
    spot = places[entry['place']]
    return spot.at if entry['layer'] == 'outer' else tuple(spot.at[k] - kinds.STACK * spot.out[k] for k in range(3))


def rows_by_device(found, held):
    placed = {}
    for name, ring, index, at in machine.lights(found, held):
        placed.setdefault(name, []).append((ring, index, at))
    return placed


class LightsTests(unittest.TestCase):
    @forall(machines, runs=300)
    def test_every_light_of_the_row_is_listed_once_in_the_hubs_order(self, made):
        """machine.lights: "for each light (device, ring, the light's number in its
        ring, (x, y, z) or None)": the devices in the row's order, each ring by ring
        and light by light, as many as its kind's rings hold; a device without an
        entry, or of a kind not known here, has None for where its lights are."""
        found, held = made
        listed = machine.lights(found, held)
        expected = [(name, r, i) for name, kind, count in found
                    for r, ring in enumerate(kinds.rings(kind, count)) for i in range(ring.count)]
        self.assertEqual([(name, r, i) for name, r, i, _ in listed], expected)
        for name, kind, count in found:
            if name not in held['devices'] or kind not in kinds.KINDS:
                self.assertTrue(all(at is None for who, _, _, at in listed if who == name), name)
            self.assertEqual(sum(1 for who, *_ in listed if who == name), count, name)     # a kind's count, as kind_of names it

    @forall(machines, runs=300)
    def test_a_placed_light_sits_on_its_ring_where_its_turn_puts_it(self, made):
        """kinds.py and machine.py: a light sits on its ring, round the middle of the
        device's place (a radiator further in for the inner of two), in the plane
        across the way out there; the first light is `turn` degrees clockwise from
        up seen from the lit face, and each ring runs as kinds.ring_turns says."""
        found, held = made
        placed = rows_by_device(found, held)
        for name, kind, count in found:
            entry = held['devices'].get(name)
            if entry is None or kind not in kinds.KINDS:
                continue
            places = kinds.CASES[held['case']]
            spot, middle = places[entry['place']], middle_of(places, entry)
            lit = spot.out if entry['facing'] == 'out' else tuple(-n for n in spot.out)
            up = machine.frame(spot.out)[0]
            right = cross(up, lit)                      # the right hand of someone who faces the lit face
            shape, turns = kinds.rings(kind, count), kinds.ring_turns(kind, count, entry['turn'])
            for ring, index, at in placed[name]:
                q = sub(at, middle)
                self.assertAlmostEqual(math.dist(at, middle), shape[ring].radius, delta=0.002)
                self.assertAlmostEqual(dot(q, spot.out), 0.0, delta=0.002)
                first, way = turns[ring]
                self.assertLess(off_by(degrees(dot(q, right), dot(q, up)), first + way * 360 * index / shape[ring].count), 0.01,
                                (name, kind, ring, index, entry))


class SplitTests(unittest.TestCase):
    @forall(machines, runs=300)
    def test_the_white_light_is_where_the_map_says_the_mark_is(self, made):
        """machine.py, the "split" picture: "The picture is drawn from where the map
        says each light is ... when a device's entry is right, its white light is at
        the bottom and its tail on the side every device's is". For someone with the
        place's up above and its side on their right: on each lit ring, the one white
        light is the last at or before the mark going clockwise (for the cooler, the
        first past it: the two meet there), the tail's lights the ones before it, and
        every other light dark; a ring that is not lit is dark."""
        found, held = made
        placed = rows_by_device(found, held)
        for name, kind, count in found:
            entry = held['devices'].get(name)
            if entry is None or kind not in kinds.KINDS:
                continue
            places = kinds.CASES[held['case']]
            spot, middle = places[entry['place']], middle_of(places, entry)
            up, side = machine.frame(spot.out)
            pictured = split_rings(kind, count, entry['turn'], machine.runs(spot.out, entry['facing']))
            mark, meet = kinds.mark(kind)
            shape, lit = kinds.rings(kind, count), kinds.lit_rings(kind, count)
            for ring, index, at in placed[name]:
                colour = pictured[ring][index]
                if not lit[ring]:
                    self.assertEqual(colour, DARK)
                    continue
                n = shape[ring].count
                step = 360 // n                         # every ring here has a whole number of degrees a light
                q = sub(at, middle)
                seen = round(degrees(dot(q, side), dot(q, up))) % 360
                before = (mark + (step if meet else 0) - seen) % 360
                expect = SPLIT_START if before < step else SPLIT_TAIL if before < step * (1 + tail(n)) else DARK
                self.assertEqual(colour, expect, (name, kind, ring, index, entry, seen))

    @forall(ints(1, 60), ints(-1000, 1000), sampled((1, -1)), sampled((1, -1)), ints(0, 359), booleans(), runs=1000)
    def test_one_light_white_its_tail_green_the_rest_dark_whatever_the_turn(self, count, turn, way, round_, mark, meet):
        """split_colour: "So one light of a ring is white, wherever the turn puts it":
        exactly one white light, a tail of tail(count) green (as many as the ring has
        beside it), every other light dark; whole numbers only."""
        colours = [split_colour(i, count, turn, way, round_, mark, meet) for i in range(count)]
        self.assertEqual(colours.count(SPLIT_START), 1)
        self.assertEqual(colours.count(SPLIT_TAIL), min(tail(count), count - 1))
        self.assertEqual(colours.count(DARK), count - 1 - min(tail(count), count - 1))

    @forall(sampled(sorted(kinds.KINDS)), ints(0, 359), sampled((1, -1)), runs=400)
    def test_turning_by_one_step_moves_the_picture_by_one_light(self, kind, turn, way):
        """machine.step: "How far a device is turned to move its "split" picture by one
        light": on every lit ring the white light moves to a neighbour."""
        count = own(kind)
        step = machine.step(kind, count)
        now, then = split_rings(kind, count, turn, way), split_rings(kind, count, turn + step, way)
        for ring, (a, b) in enumerate(zip(now, then)):
            if SPLIT_START in a:
                moved = (b.index(SPLIT_START) - a.index(SPLIT_START)) % len(a)
                self.assertIn(moved, (1, len(a) - 1), (kind, ring))


def _order(rnd, names):
    picture = rnd.choice(('all', 'one', 'split', 'split'))
    device = rnd.choice(names) if picture == 'one' or (picture == 'split' and rnd.random() < 0.5) else None
    colour = rnd.choice(((255, 255, 255), (0, 0, 0), (rnd.randint(0, 255), rnd.randint(0, 255), rnd.randint(0, 255))))
    sits = tuple((name, rnd.randint(0, 359), rnd.choice((1, -1))) for name in names if rnd.random() < 0.5)
    return {'picture': picture, 'device': device, 'colour': colour, 'sits': sits}


def _test_picture(rnd):
    names = rnd.sample([f'C0DE-{channel}' for channel in range(1, 30)], rnd.randint(1, 7))
    row = []
    for name in names:
        _, kind, count = _device(rnd, name)
        row.append((name, count, kind) if rnd.random() < 0.7 else (name, count))
    return _order(rnd, names), row, names


class PictureTests(unittest.TestCase):
    @forall(Gen(_test_picture), runs=400)
    def test_a_test_picture_gives_every_light_of_the_hub_three_bytes_and_only_whom_it_names(self, made):
        """machine.picture: "One hub's lights for a test, as bytes, three a light";
        "one" lights one device and leaves the rest dark, "split" with a device named
        only that one, "all" every device its own colour with its first light white
        and its second dim white."""
        order, row, names = made
        out = machine.picture(order, row, names)
        self.assertEqual(len(out), 3 * sum(device[1] for device in row))
        at = 0
        for name, count, *_ in row:
            part = out[at:at + 3 * count]
            at += 3 * count
            if order['picture'] in ('one', 'split') and order['device'] not in (None, name):
                self.assertEqual(part, bytes(3 * count), name)
            elif order['picture'] == 'one':
                self.assertEqual(part, bytes(order['colour']) * count)
            elif order['picture'] == 'all' and count:
                self.assertEqual(part[:3], b'\xff\xff\xff')
                self.assertEqual(part[3:6], b'\x60\x60\x60' if count > 1 else b'')
            elif order['picture'] == 'split':
                lights = [part[k:k + 3] for k in range(0, len(part), 3)]
                if count:
                    self.assertGreaterEqual(lights.count(bytes(SPLIT_START)), 1, name)

    @forall(lists(Gen(lambda rnd: f'{rnd.choice("0123456789ABCDEF") * 4}-{rnd.randint(0, 99)}'), min_size=1, max_size=64), runs=300)
    def test_in_the_all_picture_no_two_devices_share_a_colour(self, names):
        """machine.picture: `everyone` is there "so "all" gives each a colour no other has"."""
        names = sorted(set(names))
        colours = [machine.colour_of(name, names) for name in names]
        self.assertEqual(len(set(colours)), len(names))


def _hub_row(rnd):
    """A hub's devices as it reports them (its own number for each kind and a count of
    lights), named by kinds.kind_of as the keeper does, the cooler now and then with
    its cap's lights counted in and the cap after it with none."""
    rows = []
    for channel in range(1, rnd.randint(1, 9)):
        hub_kind = rnd.choice(sorted(kinds.OF_HUB) + [4, 99])
        key = kinds.OF_HUB.get(hub_kind)
        if key == 'titan' and rnd.random() < 0.6:
            rows += [(f'AB12-{channel}', kinds.kind_of(17, 44), 44), (f'AB12-{channel + 20}', kinds.kind_of(6, 0), 0)]
            continue
        if key == 'cap':
            count = rnd.choice((0, 24))               # the hub counts none for it, or its own 24
        elif key is not None and rnd.random() < 0.85:
            count = own(key)
        else:
            count = rnd.choice((0, 1, 7, 20, 34, rnd.randint(0, 80)))
        rows.append((f'AB12-{channel}', kinds.kind_of(hub_kind, count), count))
    return rows


class KindsTests(unittest.TestCase):
    @forall(Gen(_hub_row), runs=400)
    def test_a_cap_given_its_lights_back_keeps_every_light_in_its_place(self, rows):
        """kinds.apart: "The lights are in the same order on the hub before and after:
        the cooler's, then the cap's. Anything else is left as it is"; asked again it
        changes nothing; and every device keeps exactly as many lights in the row
        machine.lights makes as the hub counts for it (keeper.py leaves out a device
        with none)."""
        parted = kinds.apart(rows)
        self.assertEqual([(name, kind) for name, kind, _ in parted], [(name, kind) for name, kind, _ in rows])
        self.assertEqual(sum(count for *_, count in parted), sum(count for *_, count in rows))
        self.assertEqual(kinds.apart(parted), parted)
        for before, after in zip(rows, parted):
            if before != after:
                self.assertIn((before[1], before[2], after[2]), (('titan', 44, 20), ('cap', 0, 24)))
        kept = [row for row in parted if row[2]]
        listed = machine.lights(kept, {'case': None, 'devices': {}})
        for name, _, count in kept:
            self.assertEqual(sum(1 for who, *_ in listed if who == name), count, (name, parted))

    @forall(ints(0, 600), runs=400)
    def test_the_rings_of_a_device_known_only_by_its_count_hold_that_count(self, count):
        """kinds.rings_by_count: enough to cut a test picture into rings, so its rings
        hold exactly the lights there are; by_count names a known kind only when
        exactly one has that many."""
        self.assertEqual(sum(ring.count for ring in kinds.rings_by_count(count)), count)
        alike = [key for key in kinds.KINDS if count == own(key) or (key in kinds.CARRIES and count == own(key) + own(kinds.CARRIES[key]))]
        self.assertEqual(kinds.by_count(count), alike[0] if len(alike) == 1 else 'other')

    @forall(sampled(sorted(kinds.KINDS) + ['other']), ints(-720, 720), runs=500)
    def test_every_ring_starts_from_the_same_place_on_its_own_face(self, kind, turn):
        """kinds.py: "A ring on the other face runs clockwise seen on its own face, from
        the same place on its own face": seen from its own face (left and right swap
        for the other face), every ring's first light is `datum` degrees clockwise
        from the fan's own top, which is `datum` back from the entry's turn, and its
        lights run clockwise; a kind with no datum has every ring at the turn."""
        count = own(kind) if kind in kinds.KINDS else 9
        datum = kinds.KINDS[kind].datum if kind in kinds.KINDS else None
        for ring, (first, way) in zip(kinds.rings(kind, count), kinds.ring_turns(kind, count, turn)):
            self.assertIn(way, (1, -1))
            self.assertTrue(type(first) is int and 0 <= first < 360)
            if datum is None or ring.face > 0:
                self.assertEqual((first, way), (turn % 360, 1))
                continue
            top = turn - datum                                  # the fan's own top, seen from the lit face
            seen_first, seen_top, seen_way = -first, -top, -way   # the same, seen from the ring's own face
            self.assertEqual((seen_first - seen_top) % 360, datum)
            self.assertEqual(seen_way, 1)


class StrandTests(unittest.TestCase):
    def test_the_strand_is_the_fans_in_channel_order_each_one_run(self):
        """linkmap.py: "Strand order (what the hub receives = sorted channel ids)", 328
        LEDs; LEDS[i].i == i; each fan's LEDs one run in its protocol order, as many as
        its type has, split into outer and inner rings as lighting_layout's zones say."""
        self.assertEqual(STRAND_ORDER, sorted(FANS))
        self.assertEqual(STRAND_LEN, sum(LED_COUNT[FANS[ch][1]] for ch in FANS))
        self.assertEqual(STRAND_LEN, 328)
        self.assertEqual([led.i for led in LEDS], list(range(STRAND_LEN)))
        at = 0
        for ch in STRAND_ORDER:
            leds = FAN_LEDS[ch]
            self.assertEqual([(led.i, led.idx, led.ch) for led in leds], [(at + k, k, ch) for k in range(len(leds))])
            self.assertEqual(len(leds), LED_COUNT[FANS[ch][1]])
            self.assertEqual(LIGHTS[f'fan-{ch}'], len(leds))
            self.assertEqual(sorted(FAN_OUTER[ch] + FAN_INNER[ch], key=lambda led: led.i), leds)
            outer = [led.idx for led in FAN_OUTER[ch]]
            zones = FAN_ZONES[FANS[ch][1]]
            self.assertEqual(sum(count for _, count in zones), len(leds))
            self.assertEqual(outer, list(range(sum(count for name, count in zones if 'outer' in name))))
            at += len(leds)

    @forall(lists(Gen(lambda rnd: (rnd.choice(STRAND_ORDER), (rnd.randint(0, 255), rnd.randint(0, 255), rnd.randint(0, 255)))), max_size=12),
            runs=300)
    def test_a_fan_painted_through_its_leds_touches_only_that_fan(self, paints):
        """linkmap.py: "so an object painted on one fan only touches that fan's LEDs"."""
        buf = [None] * STRAND_LEN
        painted = {}
        for ch, colour in paints:
            for led in FAN_LEDS[ch]:
                buf[led.i] = colour
            painted[ch] = colour
        for ch in STRAND_ORDER:
            self.assertEqual({buf[led.i] for led in FAN_LEDS[ch]}, {painted.get(ch)})

    @forall(floats(-0.2, 1.2), runs=500)
    def test_a_column_is_the_fans_whose_middle_is_within_a_hundredth(self, x):
        """linkmap.column_leds: "LEDs of the fans whose center x is within 0.01 of x"."""
        for at in (x, round(x, 2), *(FANS[ch][2] + d for ch in FANS for d in (0.0, 0.0099, -0.0101))):
            self.assertEqual(column_leds(at), [led for led in LEDS if abs(FANS[led.ch][2] - at) <= 0.01])


if __name__ == '__main__':
    unittest.main()
