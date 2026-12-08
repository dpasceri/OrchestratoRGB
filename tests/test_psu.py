"""Protocol validity and unit conversion checks; no hardware access."""
import struct
import types
import unittest
from ledlab import linkhub, psu
from ledlab.psu import decode_report, Samples, SensorsOffline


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

    def test_milliamps(self):
        self.assertEqual(decode_report(packet(0x24, [(0, 10000), (1, 2000), (2, 1000)])),
                         decode_report(AMPS))

    def test_busy_or_hardware_error_is_not_zero(self):
        for protocol, status in ((1, 0), (0, 6), (0, 7)):
            samples = Samples()
            samples.feed(VOLTS, 100)
            samples.feed(AMPS, 100)
            samples.feed(packet(0x23, [(0, 12000)], protocol, status), 101)
            self.assertIsNone(samples.snapshot(101)['output_watts'])

    def test_hub_is_not_psu(self):
        self.assertIsNone(decode_report(packet(0x23, [(0, 12244)], route=0)))

    def test_subrails_are_not_double_counted(self):
        self.assertEqual(decode_report(packet(0x24, [(3, 1000), (4, 200), (5, 100), (6, 800)])),
                         decode_report(AMPS))

    def test_reject_partial_duplicate_unknown_or_truncated(self):
        for report in (packet(0x23, [(0, 12000)]), VOLTS[:-1],
                       packet(0x24, [(3, 1000), (3, 200), (5, 100)]),
                       packet(0x24, [(3, 1000), (4, 200), (15, 100)])):
            with self.assertRaises(ValueError):
                decode_report(report)

    def test_offline_psu_sensors_are_named_and_timed(self):
        for report in (VOLTS_OFFLINE, AMPS_OFFLINE):
            with self.assertRaises(SensorsOffline):
                decode_report(report)
        samples = Samples()
        samples.feed(VOLTS, 100)
        samples.feed(VOLTS_OFFLINE, 101)
        since = samples.offline_since
        samples.feed(AMPS_OFFLINE, 102)
        offline = samples.snapshot(102)
        self.assertIsNone(offline['output_watts'])
        self.assertIn("PSU's own sensors", offline['reason'])
        self.assertEqual(offline['sensors_offline_since_unix'], since)
        samples.feed(VOLTS, 103)
        samples.feed(AMPS, 103)
        back = samples.snapshot(103)
        self.assertEqual((back['status'], back['output_watts']), ('ok', 133.3))
        self.assertNotIn('sensors_offline_since_unix', back)

    def test_reject_stale_or_mismatched_samples(self):
        samples = Samples()
        samples.feed(VOLTS, 100)
        samples.feed(AMPS, 100)
        self.assertIsNone(samples.snapshot(106)['output_watts'])
        samples.feed(AMPS, 104)
        self.assertIsNone(samples.snapshot(104)['output_watts'])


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
