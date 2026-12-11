"""Protocol validity and unit conversion checks; no hardware access."""
import struct
import types
import unittest
from orchestratorgb.devices import linkhub, psu
from orchestratorgb.devices.psu import Samples


def packet(kind, rows, protocol_error=0, status=0, route=25):
    return bytes([route, protocol_error, 8, status]) + struct.pack('<HH', kind, len(rows)) + b''.join(
        struct.pack('<HH', *row) for row in rows)


VOLTS = packet(0x23, [(2, 3300), (0, 12000), (1, 5000)])
AMPS = packet(0x24, [(4, 200), (5, 100), (3, 1000)])
# Captured live while a PSU's own sensors were offline: every
# voltage entry flagged (status byte 1, reading 0) and an empty current table.
VOLTS_OFFLINE = bytes.fromhex('19000800 23000300 00010000 01010000 02010000')
AMPS_OFFLINE = bytes.fromhex('19000800 24000000')


class TelemetryTests(unittest.TestCase):
    def test_rail_ids_and_units(self):
        samples = Samples()
        samples.feed(VOLTS, 100)
        samples.feed(AMPS, 100.5)
        self.assertEqual(samples.snapshot(101)['output_watts'], 133.3)


class HeardTests(unittest.TestCase):
    """What the keeper of the fans' hub hands on, kept for the API: only what the hub itself answered."""

    FANS = [types.SimpleNamespace(supply=False)] * 12
    SUPPLY = [types.SimpleNamespace(supply=True)]

    def heard(self):
        clock = [100.0]
        return psu.Heard(clock=lambda: clock[0])

    def test_before_any_hub_is_held_there_are_no_watts_and_it_is_said_why(self):
        result, sensors, held = self.heard().told(100.0)
        self.assertEqual((result['status'], result['output_watts'], result['hub_serial'], sensors, held),
                         ('unavailable', None, None, {}, False))
        self.assertEqual(result['reason'], psu.NOT_HELD)

    def test_the_supplys_volts_and_amps_as_the_hub_answered_them_make_the_watts(self):
        heard = self.heard()
        heard.taken('7A00...0041', self.FANS + self.SUPPLY)
        waiting, _, held = heard.told(100.0)
        self.assertEqual((waiting['status'], waiting['psu_enumerated'], waiting['enumerated_devices'], held), ('unavailable', True, 13, True))
        heard.read({linkhub.SUPPLY_VOLTS: VOLTS, linkhub.SUPPLY_AMPS: AMPS, linkhub.SPEEDS: {1: 900, 25: 0},
                    linkhub.TEMPERATURES: {1: 30.5, 2: None}}, 100.0)
        result, sensors, _ = heard.told(100.5)
        self.assertEqual((result['status'], result['output_watts'], result['hub_serial']), ('ok', 133.3, '7A00...0041'))
        self.assertEqual(result['rails']['12V'], {'volts': 12.0, 'amps': 10.0, 'watts': 120.0})
        self.assertEqual(sensors['1'], {'rpm': {'value': 900, 'sample_age_seconds': 0.5, 'status': 'ok'},
                                        'temperature_c': {'value': 30.5, 'sample_age_seconds': 0.5, 'status': 'ok'}})
        self.assertEqual(sensors['25']['rpm']['value'], 0)                  # the supply's own fan standing still is a real zero
        self.assertEqual(sensors['2']['temperature_c']['status'], 'unavailable')
        self.assertIsNone(heard.told(106.0)[0]['output_watts'])             # and no reading outlives five seconds
        self.assertEqual(heard.told(106.0)[1], {})

    def test_a_supply_that_does_not_answer_or_refuses_gives_no_watts_and_the_reason(self):
        heard = self.heard()
        heard.taken('7A00...0041', self.SUPPLY)
        heard.read({linkhub.SUPPLY_VOLTS: VOLTS, linkhub.SUPPLY_AMPS: AMPS}, 100.0)
        heard.read({linkhub.SUPPLY_VOLTS: None}, 101.0)
        self.assertEqual((heard.told(101.0)[0]['status'], heard.told(101.0)[0]['reason']), ('unavailable', psu.NO_ANSWER))
        heard.read({linkhub.SUPPLY_VOLTS: VOLTS, linkhub.SUPPLY_AMPS: AMPS}, 102.0)
        self.assertEqual(heard.told(102.0)[0]['status'], 'ok')
        heard.read({linkhub.SUPPLY_VOLTS: packet(0x23, [(0, 12000)], status=3)}, 103.0)        # the read refused
        self.assertIn('status=3', heard.told(103.0)[0]['reason'])
        heard.read({linkhub.SUPPLY_VOLTS: VOLTS_OFFLINE, linkhub.SUPPLY_AMPS: AMPS_OFFLINE}, 104.0)
        self.assertIn("PSU's own sensors", heard.told(104.0)[0]['reason'])

    def test_a_hub_with_no_supply_says_so_and_a_supplys_answer_is_not_believed_of_it(self):
        heard = self.heard()
        heard.taken('7A00...0041', self.FANS)
        heard.read({linkhub.SUPPLY_VOLTS: VOLTS, linkhub.SUPPLY_AMPS: AMPS}, 100.0)
        result, _, _ = heard.told(100.0)
        self.assertEqual((result['status'], result['reason'], result['psu_enumerated']), ('unavailable', psu.NOT_LISTED, False))

    def test_a_hub_that_went_takes_every_reading_with_it(self):
        heard = self.heard()
        heard.taken('7A00...0041', self.FANS + self.SUPPLY)
        heard.read({linkhub.SUPPLY_VOLTS: VOLTS, linkhub.SUPPLY_AMPS: AMPS, linkhub.SPEEDS: {1: 900}}, 100.0)
        heard.lost('no answer to command 0x06')
        result, sensors, held = heard.told(100.1)
        self.assertEqual((result['status'], sensors, held), ('unavailable', {}, False))
        self.assertEqual(result['reason'], psu.NOT_HELD + ': no answer to command 0x06')
        heard.read({linkhub.SPEEDS: {1: 900}}, 100.2)                       # a reading that comes after it went is not kept
        self.assertEqual(heard.told(100.3)[1], {})


if __name__ == '__main__':
    unittest.main()
