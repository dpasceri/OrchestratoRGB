"""What one PC is put together of, as the code holds it today, written out once more.

Some tables in the code say how one PC is put together, not how a part is spoken to: which
fan is on which channel of the hub, what it is called and where it stands in the themes'
sketch (ledlab/linkmap.py), where the fans and the things on the desk are in case
millimetres (ledlab/looks.py), what the power supply is called and which channel it is read
from (ledlab/telemetry.py, ledlab/fan_map.py), what the case strip is called and how long it
is (ledlab/lighting_layout.py, ledlab/case_strip.py, ledlab/parts.py).

Each is copied here as a literal, and the code must give exactly that: the same values, of
the same kinds, in the same order. So whoever moves one of these tables to another place
proves with this file that nothing changed on the way, and a number that changes by
accident fails here by its name. A value that is meant to change is changed here in the
same commit, and the commit says so.

Nothing here opens a file or a device, and no reading grows old while a test runs: the
telemetry's clock is a number that stands still."""
from types import SimpleNamespace
import unittest
from unittest import mock

from ledlab import case_strip, fan_map, lighting_layout, linkmap, looks, parts, telemetry
from ledlab.state import State

# -- the twelve fans' stage (ledlab/linkmap.py) ------------------------------------------------

# channel: (what the fan is called, its kind, its middle in the sketch: x from the front to the
# rear, y from the top down), in the order the lights are listed and streamed in
FANS = {
    1: ('Rear Exhaust', 'qx', 0.93, 0.20),
    2: ('Cold Intake Front', 'qx', 0.24, 0.96),
    3: ('Floor Intake PSU', 'lx', 0.72, 1.00),
    4: ('Cold Intake Middle', 'qx', 0.47, 0.96),
    5: ('Floor Intake Front', 'lx', 0.34, 1.00),
    6: ('Cold Intake Rear', 'qx', 0.70, 0.96),
    15: ('Side Top Intake', 'qx', 0.55, 0.18),
    18: ('Side Middle Intake', 'qx', 0.55, 0.50),
    13: ('Side Bottom Intake', 'qx', 0.55, 0.82),
    14: ('Front Top Intake', 'lx', 0.12, 0.18),
    16: ('Front Middle Intake', 'lx', 0.12, 0.50),
    17: ('Front Bottom Intake', 'lx', 0.12, 0.82),
}
# which way a fan's face is turned, where it is not edge-on
ORIENT = {2: 'face', 4: 'face', 6: 'face', 3: 'floor', 5: 'floor'}
# the columns, each from its top fan down, and the rows, each from its front fan back
COLUMNS = {'front': [14, 16, 17], 'side': [15, 18, 13], 'rear': [1]}
ROWS = {'cold': [2, 4, 6], 'floor': [5, 3]}
# the order the hub takes the fans' lights in, and how many lights a fan of each kind has
STRAND_ORDER = [1, 2, 3, 4, 5, 6, 13, 14, 15, 16, 17, 18]
LIGHTS = {'qx': 34, 'lx': 18}

# -- the desk in case millimetres (ledlab/looks.py) --------------------------------------------

# a fan's middle, by its channel: x toward the case front, y up, z toward the glass
FAN_MM = {
    1: (-261.0, 392.0, 45.0),
    2: (131.0, 117.0, 100.0),
    3: (0.0, 55.5, 0.0),
    4: (-9.0, 117.0, 100.0),
    5: (120.0, 55.5, 0.0),
    6: (-149.0, 117.0, 100.0),
    13: (156.0, 162.0, -58.5),
    14: (239.5, 442.0, 0.0),
    15: (156.0, 442.0, -58.5),
    16: (239.5, 302.0, 0.0),
    17: (239.5, 162.0, 0.0),
    18: (156.0, 302.0, -58.5),
}
PLACES = {
    'stand': (510.0, 15.0, 80.0),
    'stand-logo': (510.0, 184.0, 27.0),
    'mouse': (-611.0, 20.0, 312.0),
    'pad-right': (-502.0, 0.0, 252.0),
    'pad-logo': (-1085.0, 22.0, 245.0),
    'pad-edge': (-878.0, 0.0, 1413.0),
    'keys': (-684.0, 30.0, 461.0),
    'rings': (-774.0, 35.0, 453.0),
}

# -- the power supply and the case strip ---------------------------------------------------------

SUPPLY_NAME, SUPPLY_CHANNEL = 'HX1500i SHIFT', 25
STRIP_NAME = 'FRAME 5000D front ARGB strip'
STRIP_LEN, STRIP_CLOCKED = 13, 64      # the strip's own lights, and the positions the board's chip clocks
STRIP_TAIL = 'After the strip: positions 13 and 14 show at the left end of the front light line, the rest are not seen'

NOW = 5000.0        # what the telemetry's clock reads in these tests, all test long


def readings():
    """A speed and a temperature on each channel from 1 to 40, every one its channel's own."""
    return {str(ch): {'rpm': {'value': 1000 + ch, 'status': 'ok', 'sample_age_seconds': 0.0},
                      'temperature_c': {'value': 20.0 + ch, 'status': 'ok', 'sample_age_seconds': 0.0}}
            for ch in range(1, 41)}


def devices(names):
    """What the app lists (GET /v1/devices) on a PC that has the parts `names`, its hub read as readings()."""
    told = telemetry.Telemetry(names)
    with mock.patch.object(telemetry, 'time', SimpleNamespace(time=lambda: NOW)):
        told.put('link_sensors', {'updated_unix': NOW, 'channels': readings()})
        return told.devices(State(None, names).snapshot())


class Exactly(unittest.TestCase):
    def same(self, held, written):
        """`held`, a table of the code's, is `written`: the values, and then their kinds and their
        order too (1 is not 1.0, a list is not a tuple, and a table read in another order is another
        table to whoever walks it)."""
        self.assertEqual(held, written)
        self.assertEqual(repr(held), repr(written), 'the same values, of another kind or in another order')


class StageTests(Exactly):
    def test_the_twelve_fans_their_names_kinds_and_places_in_their_order(self):
        self.same(linkmap.FANS, FANS)

    def test_which_way_each_fans_face_is_turned(self):
        self.same(linkmap.ORIENT, ORIENT)

    def test_the_columns_and_the_rows(self):
        self.same(linkmap.COLUMNS, COLUMNS)
        self.same(linkmap.ROWS, ROWS)

    def test_the_strand_is_the_fans_by_channel_and_holds_every_light_once(self):
        self.same(linkmap.STRAND_ORDER, STRAND_ORDER)
        self.assertEqual(STRAND_ORDER, sorted(FANS))
        self.same(linkmap.LED_COUNT, LIGHTS)
        self.assertEqual(linkmap.STRAND_LEN, sum(LIGHTS[kind] for _, kind, _, _ in FANS.values()))
        self.assertEqual([(led.i, led.ch) for led in linkmap.LEDS],
                         [(i, ch) for i, ch in enumerate(ch for ch in STRAND_ORDER for _ in range(LIGHTS[FANS[ch][1]]))])

    def test_the_lights_are_listed_in_the_tables_own_order(self):
        listed = [(f'fan-{ch}', LIGHTS[kind]) for ch, (_, kind, _, _) in FANS.items()]
        self.assertEqual(list(parts.SHELF['twelve-fans'].lights.items()), listed)
        self.assertEqual(list(State(None, ['twelve-fans']).lights.items()), listed)

    def test_the_app_names_each_fan_and_reads_it_from_its_own_channel(self):
        said = devices(['twelve-fans'])
        self.assertEqual([(fan['id'], fan['name'], fan['channel'], fan['rpm'], fan['temperature_c']) for fan in said],
                         [(f'fan-{ch}', name, ch, 1000 + ch, 20.0 + ch) for ch, (name, _, _, _) in FANS.items()])

    def test_the_viewer_lists_the_fans_by_channel_under_the_same_names(self):
        self.assertEqual([(fan['id'], fan['channel'], fan['name'], fan['model'], fan['led_count'])
                          for fan in fan_map.fan_snapshot({})['fans']],
                         [(f'fan-{ch}', ch, FANS[ch][0], FANS[ch][1].upper(), LIGHTS[FANS[ch][1]]) for ch in STRAND_ORDER])
        self.assertEqual([(fan['id'], fan['kind'], fan['name'], fan['channel'], fan['model'], fan['first_led'])
                          for fan in lighting_layout.layout(tuple(parts.SHELF['twelve-fans'].lights.items()))['devices']],
                         [(f'fan-{ch}', 'fan', name, ch, kind.upper(), sum(LIGHTS[FANS[c][1]] for c in list(FANS)[:n]))
                          for n, (ch, (name, kind, _, _)) in enumerate(FANS.items())])


class DeskTests(Exactly):
    def test_where_each_fans_middle_is(self):
        self.same(looks.FAN_MM, FAN_MM)
        self.assertEqual(sorted(FAN_MM), sorted(FANS))

    def test_where_the_things_on_the_desk_are(self):
        self.same(looks.PLACES, PLACES)

    def test_a_place_is_asked_by_its_name_and_a_fan_by_its_channel(self):
        self.assertEqual([looks.where(ch) for ch in FAN_MM], list(FAN_MM.values()))
        self.assertEqual([looks.where(name) for name in PLACES], list(PLACES.values()))


class SupplyTests(unittest.TestCase):
    def test_the_app_names_the_supply_and_reads_it_from_its_channel(self):
        *lights, supply = devices(['keyboard', 'power-supply'])
        self.assertEqual([light['id'] for light in lights], ['keyboard'])
        self.assertEqual({key: supply[key] for key in ('id', 'name', 'capabilities', 'rpm', 'temperature_c')},
                         {'id': 'psu', 'name': SUPPLY_NAME, 'capabilities': ['power', 'rpm', 'temperature'],
                          'rpm': 1000 + SUPPLY_CHANNEL, 'temperature_c': 20.0 + SUPPLY_CHANNEL})

    def test_the_viewer_reads_the_supply_from_the_same_channel_after_the_fans(self):
        said = fan_map.motion_snapshot({'observed': {'link_sensors': {'channels': readings()}}})['fans']
        self.assertEqual([(one['id'], one['rpm']) for one in said],
                         [(f'fan-{ch}', 1000 + ch) for ch in STRAND_ORDER] + [('psu', 1000 + SUPPLY_CHANNEL)])
        self.assertNotIn(SUPPLY_CHANNEL, FANS)


class StripTests(unittest.TestCase):
    def test_the_strips_name_and_its_lengths(self):
        self.assertEqual((case_strip.STRIP_LEN, case_strip.CLOCKED_LEN), (STRIP_LEN, STRIP_CLOCKED))
        self.assertEqual(parts.SHELF['case-strip'].lights, {'case-strip': STRIP_CLOCKED})
        self.assertEqual(lighting_layout.describe('case-strip', STRIP_CLOCKED), {
            'id': 'case-strip', 'kind': 'strip', 'name': STRIP_NAME, 'led_count': STRIP_CLOCKED,
            'zones': [{'name': 'strip', 'start': 0, 'count': STRIP_LEN},
                      {'name': 'downstream', 'start': STRIP_LEN, 'count': STRIP_CLOCKED - STRIP_LEN, 'mapped': False,
                       'note': STRIP_TAIL}]})
        self.assertEqual(fan_map.case_strip_snapshot({})['led_count'], STRIP_LEN)


if __name__ == '__main__':
    unittest.main()
