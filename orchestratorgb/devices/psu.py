"""The power supply's watts and the fans' own readings, from what the hub answers the app.

The app holds the fans' hub itself (keeper.py) and asks it, once a second: the fans'
speeds, the hub's temperatures, and of the power supply behind the hub its rails' volts
and their amps. Every answer is checked here before a number is believed: the status
bytes, the kind of each rail, the units, how old a sample is. Missing, refused or stale
samples give null watts and a reason in words. Nothing here opens or writes to a device:
Heard is handed the hub's answers by the keeper, and run() tells the rest of the app and
keeps the file of the power supply's readings.
"""
import json
from pathlib import Path
import struct
import threading
import time

from . import linkhub
from ..engine.state import atomic_json

DEFAULT_OUTPUT = Path.home() / '.local/state/rgb-psu/telemetry.json'
RAILS = ('12V', '5V', '3.3V')
OFFLINE = ("The PSU's own sensors stopped answering its built-in hub; "
           'a full shutdown has cleared this before')


class SensorsOffline(ValueError):
    """The hub still answers, but flags the PSU's rails unavailable or lists none.

    The PSU's internal monitor has gone silent (its fan speed and temperature go
    with it). Seen again and again on one unit; only taking the PSU's main power
    away has cleared it. See docs/psu-telemetry/README.md.
    """


def decode_report(report):
    """Return (kind, values) only for successful, typed PSU sensor replies."""
    if len(report) < 8 or report[0] != 25 or report[2] != 8:
        return None
    if report[1] or report[3]:
        raise ValueError(f'PSU reply error: protocol={report[1]}, status={report[3]}')
    kind, count = struct.unpack_from('<HH', report, 4)
    if kind not in (0x23, 0x24):
        return None
    if count == 0:
        raise SensorsOffline(OFFLINE)
    if count > 15 or len(report) < 8 + count * 4:
        raise ValueError('Malformed PSU sensor table')
    result = {}
    flagged = False
    for i in range(count):
        # Each entry is the sensor type, its status (0 = valid) and the reading.
        sensor, status, raw = struct.unpack_from('<BBH', report, 8 + 4 * i)
        if status:
            flagged = True
            continue
        if kind == 0x23:
            if sensor > 2:
                raise ValueError(f'Unknown voltage unit/type: {sensor}')
            rail, divisor = sensor, 1000
        elif sensor <= 2:
            rail, divisor = sensor, 1000
        elif sensor <= 5:
            rail, divisor = sensor - 3, 100
        elif sensor <= 14:
            # Individual 12V OCP rails must not be added to the total 12V sensor.
            continue
        else:
            raise ValueError(f'Unknown current unit/type: {sensor}')
        if RAILS[rail] in result:
            raise ValueError('Duplicate main-rail sensor')
        result[RAILS[rail]] = raw / divisor
    if set(result) != set(RAILS):
        if flagged:
            raise SensorsOffline(OFFLINE)
        raise ValueError('PSU reply lacks all three main rails')
    if kind == 0x23:
        for rail, nominal in zip(RAILS, (12, 5, 3.3)):
            if not nominal * 0.75 <= result[rail] <= nominal * 1.25:
                raise ValueError('Implausible PSU voltage')
    elif any(value > 200 for value in result.values()):
        raise ValueError('Implausible PSU current')
    return ('voltage' if kind == 0x23 else 'current'), result


class Samples:
    def __init__(self):
        self.values = {}
        self.reason = 'Waiting for validated PSU sensor replies'
        self.offline_since = None       # wall clock of the first SensorsOffline reply

    def clear(self, reason):
        self.values.clear()
        self.reason = reason

    def feed(self, report, now):
        try:
            decoded = decode_report(report)
        except ValueError as error:
            if isinstance(error, SensorsOffline) and self.offline_since is None:
                self.offline_since = time.time()
            self.clear(str(error))
            return
        if decoded:
            kind, values = decoded
            self.values[kind] = (now, values)
            self.offline_since = None

    def snapshot(self, now):
        result = {'status': 'unavailable', 'output_watts': None, 'input_watts': None, 'reason': self.reason}
        if self.offline_since is not None:
            result['sensors_offline_since_unix'] = self.offline_since
        if set(self.values) != {'voltage', 'current'}:
            return result
        vt, volts = self.values['voltage']
        at, amps = self.values['current']
        if now - min(vt, at) > 5 or abs(vt - at) > 3:
            result['reason'] = 'PSU sensor replies are stale or not contemporaneous'
            return result
        rails = {rail: {'volts': volts[rail], 'amps': amps[rail],
                        'watts': round(volts[rail] * amps[rail], 4)} for rail in RAILS}
        watts = sum(volts[rail] * amps[rail] for rail in RAILS)
        if watts > 2250:
            result['reason'] = 'Implausible total PSU output power'
            return result
        return {'status': 'ok', 'output_watts': round(watts, 2), 'rails': rails,
                'oldest_sample_age_seconds': round(now - min(vt, at), 3),
                'method': 'Sum of measured voltage × current for 12V, 5V and 3.3V',
                'input_watts': None}


class SensorSamples:
    """The hub's own tables of the fans' speeds and its temperatures, as the hub file
    read them (linkhub.table).

    Each table replaces the previous table, including unavailable sensors. Never
    retain cached RPM when the next reply reports a channel error or a real zero.
    """

    def __init__(self):
        self.values = {}

    def clear(self):
        self.values.clear()

    def take(self, kind, table, now):
        """A table of `kind` ('rpm' or 'temperature_c'): {channel: value, or None
        where nothing answers}; an empty one when the hub gave none, and then what was
        kept of that kind goes. A value no fan or sensor could give is not believed."""
        if not table:
            self.values.pop(kind, None)
            return
        readings = {}
        for ch, value in table.items():
            valid = value is not None and (0 <= value <= 30000 if kind == 'rpm' else -40 <= value <= 150)
            readings[str(ch)] = value if valid else None
        self.values[kind] = (now, readings)

    def snapshot(self, now):
        result = {}
        for kind, (sampled, values) in self.values.items():
            age = now - sampled
            if 0 <= age <= 5:
                for ch, value in values.items():
                    result.setdefault(ch, {})[kind] = {
                        'value': value, 'sample_age_seconds': round(age, 3),
                        'status': 'ok' if value is not None else 'unavailable'}
        return result


NOT_HELD = "The app does not hold the fans' hub"
NOT_LISTED = 'Hub does not enumerate the internal PSU on channel 25'
NO_ANSWER = "The PSU did not answer the hub's question"


class Heard:
    """What the hub the app holds said of its fans and of its power supply, kept for
    run() to tell. The keeper's thread hands it everything (through stage.Stage): the
    hub taken, with what is plugged into it; each reading, as linkhub.Reading gives its
    tables; the hub lost, and why. Only what the hub itself answered is ever kept."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.lock = threading.Lock()
        self.samples, self.sensors = Samples(), SensorSamples()
        self.samples.clear(NOT_HELD)
        self.serial = None              # the hub by its serial's two ends, as last held: said with every reading
        self.held = False
        self.supply = False             # whether the hub lists a power supply
        self.count = None               # how many devices it lists

    def taken(self, serial, found):
        with self.lock:
            self.serial, self.held, self.count = serial, True, len(found)
            self.supply = any(device.supply for device in found)
            self.samples.clear('Waiting for validated PSU sensor replies' if self.supply else NOT_LISTED)
            self.sensors.clear()

    def lost(self, why):
        with self.lock:
            self.held = self.supply = False
            self.samples.clear(f'{NOT_HELD}: {why}')
            self.sensors.clear()

    def read(self, tables, now):
        with self.lock:
            if not self.held:
                return
            for place, kind in linkhub.PLACES.items():
                if place in tables:
                    self.sensors.take(kind, tables[place], now)
            for place in linkhub.SUPPLY_PLACES:
                if place in tables and self.supply:
                    if tables[place] is None:
                        self.samples.clear(NO_ANSWER)
                    else:
                        self.samples.feed(tables[place], now)

    def told(self, now):
        """(the power supply's readings as the API and the file have them, the fans'
        sensors by channel, whether the hub is held)."""
        with self.lock:
            result = self.samples.snapshot(now)
            result.update(updated_unix=time.time(), hub_serial=self.serial,
                          psu_enumerated=self.supply, enumerated_devices=self.count)
            return result, self.sensors.snapshot(now), self.held


def run(stop, heard, callback=None, sensor_callback=None, frames_callback=None, output=DEFAULT_OUTPUT, frames=None):
    """Once a second, tell what the hub said: the power supply's readings (callback, and
    the file `output`), the fans' validated speeds and temperatures (sensor_callback) and
    the colour frames a second the hub acknowledged (frames_callback, None while no hub
    is held; `frames()` gives how many since it was last asked: stage.Stage.frames).
    output: the file kept of the power supply's readings, or None on a PC that has no
    such power supply among its parts (parts.py): then no file is written and nothing
    is said of it, and the fans' sensors and the frames are told as ever."""
    previous_status = write_error = None
    window = heard.clock()
    while not stop.is_set():
        now = heard.clock()
        result, sensors, held = heard.told(now)
        if sensor_callback:
            sensor_callback(sensors)
        if frames_callback:
            count = frames() if frames is not None else 0
            frames_callback(count / (now - window) if held and now > window else None)
        window = now
        if callback:
            callback(result)
        if output is not None:
            # The readable file is a contract with local consumers (docs/psu-telemetry/INTEGRATION.md).
            try:
                atomic_json(output, result, mode=0o644)
                write_error = None
            except OSError as error:            # a full disk must not stop the app
                if write_error is None:
                    print(f'psu: cannot write {output}: {error}', flush=True)
                write_error = error
            state = (result['status'], result.get('reason'))
            if state != previous_status:
                print(json.dumps(result), flush=True)
                previous_status = state
        stop.wait(1)
