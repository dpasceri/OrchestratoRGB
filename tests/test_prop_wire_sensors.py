"""Property checks for what the app makes of the hub's replies to its questions: the
power supply's rails (the PSU's watts) and the hub's tables of fan speeds and
temperatures (psu.py). Each rule is tried on many made-up
replies (tests/props.py), laid out as docs/HARDWARE.md and docs/psu-telemetry have
them; nothing is opened. Beside each rule is where it is written down."""
import math
import struct
import unittest

from ledlab import linkhub, psu
from tests.props import Gen, floats, forall, lists, sampled, tuples


# -- the power supply, through the hub's replies ---------------------------------------------

VOLTS, AMPS = 0x23, 0x24
NOMINAL = {'12V': 12, '5V': 5, '3.3V': 3.3}


def supply_reply(kind, entries, error=0, status=0, route=25):
    """A reply as tests/test_psu.py builds one, from the layout of docs/psu-telemetry:
    route 25, an error byte, command 8, a status, then the table's u16 type and u16
    count and a type byte, a status byte (0 = valid) and a u16 reading an entry."""
    return bytes((route, error, 8, status)) + struct.pack('<HH', kind, len(entries)) + b''.join(
        struct.pack('<BBH', *entry) for entry in entries)


def rail_tables(kinds=(VOLTS, AMPS)):
    """A valid voltage or current table, and the numbers it carries: millivolts within
    a quarter of each rail's nominal; currents in milliamps (types 0-2) or centiamps
    (3-5) up to 200 A, with the 12 V OCP subrails (6-14) beside them; in any order."""
    def draw(rnd):
        kind = rnd.choice(kinds)
        entries, values = [], {}
        for rail, name in enumerate(psu.RAILS):
            if kind == VOLTS:
                raw = rnd.randint(math.ceil(NOMINAL[name] * 750), math.floor(NOMINAL[name] * 1250))
                entries.append((rail, 0, raw))
                values[name] = raw / 1000
            elif rnd.random() < 0.5:
                raw = rnd.randint(0, 65535)
                entries.append((rail, 0, raw))
                values[name] = raw / 1000
            else:
                raw = rnd.randint(0, 20000)
                entries.append((rail + 3, 0, raw))
                values[name] = raw / 100
        if kind == AMPS:
            entries += [(rnd.randint(6, 14), rnd.randint(0, 1), rnd.randint(0, 65535)) for _ in range(rnd.randint(0, 6))]
        entries += [(rnd.randint(0, 2), rnd.randint(1, 255), rnd.randint(0, 65535)) for _ in range(rnd.randint(0, 2))]
        rnd.shuffle(entries)
        return kind, entries, values                      # at most 11 entries: the table holds 15
    return Gen(draw)


def spoiled(report, rnd):
    """A reply cut short, with a byte changed, or with bytes after it."""
    how = rnd.randrange(3)
    if how == 0:
        return report[:rnd.randrange(len(report) + 1)]
    if how == 1:
        at = rnd.randrange(len(report))
        return report[:at] + bytes((rnd.randrange(256),)) + report[at + 1:]
    return report + rnd.randbytes(rnd.randint(1, 20))


def reports():
    tables = rail_tables()
    return Gen(lambda rnd: spoiled(supply_reply(*tables(rnd)[:2]), rnd) if rnd.random() < 0.7 else rnd.randbytes(rnd.randint(0, 80)))


class SupplyTests(unittest.TestCase):
    @forall(rail_tables())
    def test_a_table_reads_back_as_the_numbers_it_was_made_of(self, table):
        # docs/psu-telemetry/README.md: "Voltage is in millivolts; main current sensor types
        # 3–5 are in centiamps. Extra OCP subrails are excluded from the main 12 V total."
        kind, entries, values = table
        self.assertEqual(psu.decode_report(supply_reply(kind, entries)), ('voltage' if kind == VOLTS else 'current', values))

    @forall(reports())
    def test_any_reply_is_a_table_nothing_or_a_refusal_and_never_another_error(self, report):
        """psu.Samples.feed handles ValueError (SensorsOffline is one); any other error
        would end the thread that feeds it, and with it the PSU reading, the fans' speeds
        and the count of frames the hub took."""
        try:
            decoded = psu.decode_report(report)
        except ValueError:
            return
        if decoded is not None:
            kind, values = decoded
            self.assertIn(kind, ('voltage', 'current'))
            self.assertEqual(set(values), set(psu.RAILS))

    @forall(lists(tuples(sampled(('volts', 'amps', 'volts', 'amps', 'error', 'offline', 'other', 'spoiled')), floats(0, 4),
                         rail_tables((VOLTS,)), rail_tables((AMPS,))), min_size=1, max_size=12))
    def test_the_power_is_volts_times_amps_while_both_are_fresh_and_null_otherwise(self, events):
        """psu.py: "Missing/error/stale samples produce null watts"; docs/psu-telemetry/
        INTEGRATION.md: "Missing data is unavailable, not zero". Watts are the sum of each
        main rail's volts times its amps while both tables are under 5 s old and were taken
        within 3 s of each other, and no more than 2250 (Samples.snapshot); an error, an
        offline table or one short of a rail forgets both."""
        samples, held, now = psu.Samples(), {}, 100.0
        for what, step, (_, volts, volt_values), (_, amps, amp_values) in events:
            now += step
            if what == 'volts':
                report, held['voltage'] = supply_reply(VOLTS, volts), (now, volt_values)
            elif what == 'amps':
                report, held['current'] = supply_reply(AMPS, amps), (now, amp_values)
            elif what == 'error':
                report = supply_reply(VOLTS, volts, error=int(step) % 2, status=1 + int(step * 10) % 7)
                held.clear()
            elif what == 'offline':
                report = supply_reply(AMPS, [])
                held.clear()
            elif what == 'other':
                report = supply_reply(VOLTS, volts, route=0)                # the hub's own, not the supply's
            else:
                report = supply_reply(VOLTS, [(0, 0, 12000)])                 # two rails missing: refused
                held.clear()
            samples.feed(report, now)
            got = samples.snapshot(now)['output_watts']
            fresh = set(held) == {'voltage', 'current'} and now - min(held['voltage'][0], held['current'][0]) <= 5 \
                and abs(held['voltage'][0] - held['current'][0]) <= 3
            watts = sum(held['voltage'][1][rail] * held['current'][1][rail] for rail in psu.RAILS) if fresh else None
            if fresh and watts <= 2250:
                self.assertEqual(got, round(watts, 2))
            else:
                self.assertIsNone(got)


def fan_table(kind, readings, who=0, error=0, command=8, status=0, size=512):
    """A hub's table of speeds or temperatures (docs/HARDWARE.md, "Fan sensor replies"):
    route 0, command 8, the type's u16, a u8 count, then a status u8 and an i16 a channel."""
    body = bytes((who, error, command, status)) + struct.pack('<HB', kind, len(readings)) + b''.join(
        struct.pack('<Bh', *reading) for reading in readings)
    return body.ljust(size, b'\0')[:max(size, len(body))]


def fan_tables():
    """A table as a hub gives one (26 speeds, 52 temperatures, or any count), each
    channel answering or not, readings anywhere an i16 goes; now and then cut short,
    sent by someone else, with its error or status set, or of another type."""
    def draw(rnd):
        kind = rnd.choice((0x25, 0x10, 0x25, 0x10, 0x24, 0x21))
        count = rnd.choice((26, 52, rnd.randint(0, 130)))
        readings = [(rnd.choice((0, 0, 0, 1, 2, 255)), rnd.choice((rnd.randint(-32768, 32767), rnd.randint(0, 3000),
                                                                    rnd.randint(-400, 1500), 0)))
                    for _ in range(count)]
        head = {'who': rnd.choice((0, 0, 0, 0, 25)), 'error': rnd.choice((0, 0, 0, 0, 1)),
                'command': rnd.choice((8, 8, 8, 8, 6)), 'status': rnd.choice((0, 0, 0, 0, 3))}
        report = fan_table(kind, readings, **head)
        if rnd.random() < 0.15:
            report = report[:rnd.randint(0, 7 + 3 * count)]
        return report
    return Gen(draw)


KINDS = {0x25: 'rpm', 0x10: 'temperature_c'}
BOUNDS = {'rpm': (0, 30000), 'temperature_c': (-40, 150)}       # what is believed of a table (psu.SensorSamples.take)


def plain_table(report):
    """A table read as docs/HARDWARE.md has it, "Fan sensor replies": route 0, command 8,
    the error and status bytes 0, types 0x25 (rpm) and 0x10 (tenths of a degree); then
    a u8 count (both readers take 1 to 128; the live tables have 26 and 52) and a status
    u8 and an i16 for each channel, None where the status is not 0. None for a reply
    that is not one, or one too short for its count."""
    if len(report) < 7 or report[0] != 0 or report[2] != 8 or report[1] or report[3]:
        return None
    kind, count = KINDS.get(report[4] | report[5] << 8), report[6]
    if kind is None or not 1 <= count <= 128 or len(report) < 7 + 3 * count:
        return None
    values = {}
    for channel in range(count):
        status, raw = report[7 + 3 * channel], int.from_bytes(report[8 + 3 * channel:10 + 3 * channel], 'little', signed=True)
        values[channel] = None if status else raw if kind == 'rpm' else raw / 10
    return kind, values


def bounded(kind, values):
    low, high = BOUNDS[kind]
    return {str(channel): value if value is not None and low <= value <= high else None for channel, value in values.items()}


def kind_of(report):
    """The kind a reply of the hub's own is about, or None (another's, or no table)."""
    if len(report) < 6 or report[0] != 0 or report[2] != 8:
        return None
    return KINDS.get(report[4] | report[5] << 8)


class FanSensorTests(unittest.TestCase):
    @forall(fan_tables())
    def test_a_table_is_read_by_the_documented_layout_and_believed_within_its_bounds(self, report):
        """One reader of the layout on both PCs, linkhub.table: it takes and refuses what
        the plain reader does and reads the same numbers. What this PC keeps of a table
        for the API (psu.SensorSamples.take) adds only its bounds (0 to 30000 rpm, -40 to
        150 degrees), outside which it says nothing. Neither may raise: both run on the
        thread that holds the hub."""
        plain = plain_table(report)
        self.assertEqual(linkhub.table(report), plain)
        kept = psu.SensorSamples()
        if plain is not None:
            kept.take(plain[0], linkhub.table(report)[1], 50.0)
            self.assertEqual(kept.values, {plain[0]: (50.0, bounded(*plain))})

    @forall(lists(fan_tables(), min_size=1, max_size=6), floats(0, 6))
    def test_each_table_replaces_the_one_before_whole_and_a_broken_one_forgets_it(self, sent, late):
        """docs/HARDWARE.md: "Validate outer and per-sensor statuses. Invalid entries
        replace previous values, including channels that have disappeared." So what the
        listener says is the last table of each kind as it read it, while under 5 s old:
        never a channel kept from an earlier one, nor one from a table that was refused."""
        listener, last = psu.SensorSamples(), {}
        for n, report in enumerate(sent):
            kind = kind_of(report)
            if kind is None:
                continue                            # not a table of the hub's: nothing changes
            read = linkhub.table(report)            # as the hub's keeper hands a reading on: no table read is an empty one
            listener.take(kind, read[1] if read else {}, 10.0 + n)
            plain = plain_table(report)
            if plain is None:
                last.pop(kind, None)
            else:
                last[kind] = (10.0 + n, bounded(*plain))
        now = 10.0 + len(sent) - 1 + late
        expected = {}
        for kind, (at, readings) in last.items():
            if now - at <= 5:
                for channel, value in readings.items():
                    expected.setdefault(channel, {})[kind] = value
        self.assertEqual({channel: {kind: entry['value'] for kind, entry in kinds.items()}
                          for channel, kinds in listener.snapshot(now).items()}, expected)

if __name__ == '__main__':
    unittest.main()
