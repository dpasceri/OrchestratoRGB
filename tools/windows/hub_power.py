"""What the lights and the motors on the hubs really draw, read off the power supply.

    .venv\\Scripts\\python.exe tools\\windows\\hub_power.py --supply-hub 34CD --part lights --out C:\\somewhere\\lights.csv
    .venv\\Scripts\\python.exe tools\\windows\\hub_power.py --supply-hub 34CD --part fans --hub AB12
    .venv\\Scripts\\python.exe tools\\windows\\hub_power.py --supply-hub 34CD --part pump

The power supply behind one hub reports the amps it gives on each of its rails. This
takes every hub, sets every fan to its lowest and every light black, and then changes
one thing at a time and reads what the 12 V rail gives more:

  lights  each kind of device on each port full white against black, several times
          over, and each whole port the same way;
  fans    each kind of fan on each port at full speed against its lowest, once,
          waiting for the fans to get there (they change by about 45 rpm a second);
  pump    the pump at full speed against the lowest it may be set to.

So every number is a difference: what those lights or motors add. What a fan draws at
its lowest, or the pump at 50 percent, is in the resting figure and cannot be told
apart from the rest of the PC. The rail's amps are the whole PC's, so the PC should be
at rest; the spread of the repeats says how far a figure can be trusted. No port is lit
with more than 238 lights at once.

Nothing else may be driving the hubs. Every hub is handed back at the end, also on
Ctrl-C.
"""
import argparse
import contextlib
import csv
from pathlib import Path
import statistics
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))        # the repository
from orchestratorgb.devices import linkhub      # noqa: E402
from orchestratorgb.devices.psu import decode_report       # noqa: E402  (how the power supply's tables read)

AMPS, VOLTS = 0x29, 0x28            # the power supply's places
LOWEST, FULL = linkhub.FAN_FLOOR, 100
WHITE, BLACK = (255, 255, 255), (0, 0, 0)
MOST_LIGHTS = 238                   # never more than this lit on one port in this test


class Bench:
    def __init__(self, hubs, supply_serial, pause=0.05):
        self.hubs = hubs                    # {serial: (Hub, devices)}
        self.supply = hubs[supply_serial][0]
        self.rows = []
        self.began = time.monotonic()
        self.paint = {serial: BLACK for serial in hubs}      # what each hub shows now
        self.pause = pause                  # seconds between two readings

    def supply_table(self, place):
        first, _ = self.supply.read(place, to=linkhub.SUPPLY)
        decoded = decode_report(bytes((first.who, first.error, first.command, first.status)) + first.data)
        return decoded[1] if decoded else None

    def step(self, label):
        """Paint every hub once (which also keeps them ours) and read the amps once."""
        for serial, (hub, _) in self.hubs.items():
            hub.paint(self.paint[serial])
        try:
            amps = self.supply_table(AMPS)
        except ValueError:
            amps = None
        if amps:
            self.rows.append((round(time.monotonic() - self.began, 3), label, amps['12V'], amps['5V'], amps['3.3V']))
        return amps

    def hold(self, label, seconds, settle):
        """Stay `seconds` in the state as it is; the mean of the 12 V amps after `settle`."""
        started, readings = time.monotonic(), []
        while time.monotonic() - started < seconds:
            amps = self.step(label)
            if amps and time.monotonic() - started >= settle:
                readings.append(amps['12V'])
            time.sleep(self.pause)
        return statistics.mean(readings) if readings else float('nan')

    def speeds(self, serial):
        return {channel: value for channel, value in self.hubs[serial][0].table(linkhub.SPEEDS).items() if value is not None}

    def wait_for_speeds(self, serial, channels, label, longest=90):
        """Until the named channels' speeds stop changing (under 15 rpm in three seconds)."""
        history, end = [], time.monotonic() + longest
        while time.monotonic() < end:
            for _ in range(10):
                self.step(label)
                time.sleep(self.pause)
            now = self.speeds(serial)
            history.append([now.get(channel, 0) for channel in channels])
            if len(history) >= 4 and all(abs(a - b) < 15 for a, b in zip(history[-1], history[-4])):
                break
        return dict(zip(channels, history[-1]))


def groups(found, wanted):
    """A hub's devices that fit `wanted`, by port and kind: {(port, name): [devices]}.
    Channels 1 to 12 are one port, 13 to 24 the other."""
    by = {}
    for device in found:
        if wanted(device) and device.channel <= 24:
            by.setdefault((1 if device.channel <= 12 else 2, device.name), []).append(device)
    return by


def spread(values):
    return f'{min(values):.2f} to {max(values):.2f}' if len(values) > 1 else 'once'


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--supply-hub', required=True, help="the start of the serial of the hub the power supply is behind")
    parser.add_argument('--part', choices=('lights', 'fans', 'pump'), required=True)
    parser.add_argument('--hub', default='', help='for lights and fans: only the hub whose serial starts with this')
    parser.add_argument('--cycles', type=int, default=5, help='how often each light figure is taken')
    parser.add_argument('--out', help='keep every reading in this CSV file')
    parser.add_argument('--pump', type=float, default=linkhub.PUMP_USUAL)
    args = parser.parse_args()

    found_hubs = linkhub.hubs()
    supply_serial = linkhub.pick(found_hubs, args.supply_hub)
    order = sorted(found_hubs, key=lambda serial: serial == supply_serial)        # the hub without the supply first
    with contextlib.ExitStack() as stack:
        hubs = {}
        for serial in order:
            hub = stack.enter_context(linkhub.Hub(linkhub.door(serial), pump=args.pump))
            hubs[serial] = (hub, hub.start())
        bench = Bench(hubs, supply_serial)
        print(f'{time.strftime("%H:%M:%S")} every hub taken. The power supply gives {bench.supply_table(VOLTS)} volts', flush=True)

        fans = {serial: [device.channel for device in found if device.speed and not device.pump and not device.supply]
                for serial, (_, found) in hubs.items()}
        for serial, (hub, _) in hubs.items():
            hub.set_speeds(dict.fromkeys(fans[serial], LOWEST))
        for serial in hubs:
            bench.wait_for_speeds(serial, fans[serial], 'settling')
        rest = bench.hold('rest', 6, 1)
        print(f'{time.strftime("%H:%M:%S")} at rest, every light black and every fan at {LOWEST} %: {rest:.2f} A on 12 V', flush=True)
        chosen = [serial for serial in hubs if serial.upper().startswith(args.hub.upper())]

        if args.part == 'lights':
            for serial in chosen:
                hub, found = hubs[serial]
                by = groups(found, lambda device: device.lights)
                whole = {}
                for (port, _), devices in by.items():
                    whole.setdefault((port, 'the whole port'), []).extend(devices)
                for (port, name), devices in list(by.items()) + list(whole.items()):
                    count = sum(device.lights for device in devices)
                    if count > MOST_LIGHTS:
                        continue
                    adds = []
                    for _ in range(args.cycles):
                        bench.paint[serial] = BLACK
                        dark = bench.hold(f'{linkhub.short(serial)} port {port} {name} black', 2.5, 1.2)
                        bench.paint[serial] = {device.channel: WHITE for device in devices}
                        adds.append(bench.hold(f'{linkhub.short(serial)} port {port} {name} white', 2.5, 1.2) - dark)
                    bench.paint[serial] = BLACK
                    add = statistics.median(adds)       # the middle: one repeat the PC disturbed does not move it
                    print(f'{time.strftime("%H:%M:%S")} lights, hub {linkhub.short(serial)} port {port}, {name} (channels '
                          f'{", ".join(str(device.channel) for device in devices)}): {count} lights white add {add:.2f} A '
                          f'in the middle of {len(adds)} ({spread(adds)}): {add / len(devices):.2f} A a device, '
                          f'{1000 * add / count:.1f} mA a light', flush=True)

        if args.part == 'fans':
            for serial in chosen:
                hub, found = hubs[serial]
                for (port, name), devices in groups(found, lambda device: device.channel in fans[serial]).items():
                    channels = [device.channel for device in devices]
                    low = bench.hold(f'{linkhub.short(serial)} port {port} {name} lowest', 5, 1)
                    low_rpm = bench.speeds(serial)
                    hub.set_speeds(dict.fromkeys(channels, FULL))
                    full_rpm = bench.wait_for_speeds(serial, channels, f'{linkhub.short(serial)} port {port} {name} rising')
                    high = bench.hold(f'{linkhub.short(serial)} port {port} {name} full', 5, 1)
                    hub.set_speeds(dict.fromkeys(channels, LOWEST))
                    bench.wait_for_speeds(serial, channels, f'{linkhub.short(serial)} port {port} {name} falling')
                    after = bench.hold(f'{linkhub.short(serial)} port {port} {name} lowest again', 5, 1)
                    add = high - (low + after) / 2
                    print(f'{time.strftime("%H:%M:%S")} fans, hub {linkhub.short(serial)} port {port}, {name} (channels '
                          f'{", ".join(map(str, channels))}): from {[low_rpm.get(channel) for channel in channels]} to '
                          f'{list(full_rpm.values())} rpm add {add:.2f} A ({spread([high - low, high - after])}): '
                          f'{add / len(channels):.2f} A a fan', flush=True)

        if args.part == 'pump':
            supply_hub, supply_found = hubs[supply_serial]
            pumps = [device.channel for device in supply_found if device.pump]
            if pumps:
                supply_hub.pump = linkhub.PUMP_FLOOR
                supply_hub.set_speeds({})
                slow = bench.wait_for_speeds(supply_serial, pumps, 'pump falling')
                low = bench.hold('pump lowest', 6, 1)
                supply_hub.pump = FULL
                supply_hub.set_speeds({})
                fast = bench.wait_for_speeds(supply_serial, pumps, 'pump rising')
                high = bench.hold('pump full', 6, 1)
                supply_hub.pump = linkhub.PUMP_FLOOR
                supply_hub.set_speeds({})
                bench.wait_for_speeds(supply_serial, pumps, 'pump falling again')
                after = bench.hold('pump lowest again', 6, 1)
                supply_hub.pump = args.pump
                supply_hub.set_speeds({})
                bench.wait_for_speeds(supply_serial, pumps, 'pump back')
                add = high - (low + after) / 2
                print(f'{time.strftime("%H:%M:%S")} pump: from {slow} rpm at {linkhub.PUMP_FLOOR} % to {fast} rpm at {FULL} % adds '
                      f'{add:.2f} A ({spread([high - low, high - after])})', flush=True)

        end = bench.hold('rest again', 5, 1)
        print(f'{time.strftime("%H:%M:%S")} at rest again: {end:.2f} A on 12 V (it began at {rest:.2f})', flush=True)
        rows = bench.rows
    print(f'{time.strftime("%H:%M:%S")} every hub handed back')
    if args.out:
        with open(args.out, 'w', newline='') as file:
            csv.writer(file).writerows([('seconds', 'state', 'amps_12v', 'amps_5v', 'amps_3v3')] + rows)
        print(f'Every reading is in {args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
