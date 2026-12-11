"""Measure how fast each fan turns at each percent, for the master's gauge (docs/windows/keeper.md, "A slave's fans on the master's dial").

    .venv\\Scripts\\python.exe tools\\windows\\fan_speeds_measure.py --out measured.json

**The keeper must be stopped first** (`python -m orchestratorgb.engine.keeper --stop`): a hub that
another program drives is refused here, as everywhere. It is loud for a few minutes.

Both hubs are taken with the hub file (`orchestratorgb/devices/linkhub.py`), the pump at `--pump`
percent first (70, as the keeper has it), a still soft white on every light. Then every
fan of both hubs is told one percent after another (`--percents`), `--seconds` at each.
Once a second each hub is asked its speeds and its temperatures. A fan's speed at a
percent is the mean of what it read in the last `--settled` seconds of that percent;
how far it still moved in those seconds is kept beside it.

The coolant is watched all the way: a reading over `--stop-at` (40 C), or none for ten
seconds, ends the run at once and the hubs are handed back, as they are at the end and
on Ctrl-C. The floors are the hub file's own and cannot be switched off here: no fan
under 20 percent, no pump under 50.

What it prints: each fan's speed at each percent, and the mean for each kind and size.
A fan's kind is what its hub says it is (`orchestratorgb/map/kinds.py`); its size is 120 unless
`--size NAME=140` says otherwise (the hubs do not tell a 140 from a 120).
"""
import argparse
import json
from pathlib import Path
import statistics
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))        # the repository, for the hub file
from orchestratorgb.map import kinds, machine
from orchestratorgb.devices import linkhub      # noqa: E402

SOFT_WHITE = (128, 112, 96)     # the keeper's still colour
NO_COOLANT = 10.0               # seconds without a coolant reading before the run ends


def settled(readings, seconds):
    """(the mean, the widest it moved) of one fan's readings in the last `seconds`:
    `readings` is [(seconds into the step, rpm or None), ...]. (None, None) when it gave
    none there."""
    if not readings:
        return None, None
    end = readings[-1][0]
    last = [rpm for at, rpm in readings if at > end - seconds and rpm is not None]
    if not last:
        return None, None
    return statistics.fmean(last), max(last) - min(last)


def by_kind(fans, steps):
    """{(kind, size): [(percent, mean rpm, how many fans), ...]} from `fans`,
    {name: (kind, size)}, and `steps`, [(percent, {name: rpm or None}), ...]."""
    out = {}
    for percent, speeds in steps:
        groups = {}
        for name, key in fans.items():
            if speeds.get(name) is not None:
                groups.setdefault(key, []).append(speeds[name])
        for key, values in groups.items():
            out.setdefault(key, []).append((percent, statistics.fmean(values), len(values)))
    return out


def main(argv=None, find=linkhub.hubs, open_door=linkhub.door, say=print, sleep=time.sleep, clock=time.monotonic, listen=2.0):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--percents', default='20,30,40,50,60,70,80,90,100')
    parser.add_argument('--seconds', type=float, default=30.0, help='at each percent')
    parser.add_argument('--settled', type=float, default=10.0, help="the last seconds of a percent, whose readings are the fan's speed")
    parser.add_argument('--pump', type=float, default=linkhub.PUMP_USUAL)
    parser.add_argument('--stop-at', type=float, default=40.0, help='the coolant, in C, over which the run ends')
    parser.add_argument('--size', action='append', default=[], help='NAME=140 for a fan that is not a 120; may be given more than once')
    parser.add_argument('--out', help='keep every reading in this JSON file')
    parser.add_argument('--hub', action='append', help="the start of a hub's serial, to take that hub alone; may be given more than once")
    args = parser.parse_args(argv)
    percents = [int(part) for part in args.percents.split(',')]
    sizes = {name: int(size) for name, size in (pair.split('=') for pair in args.size)}

    serials = sorted(serial for serial in find()
                     if not args.hub or any(str(serial).upper().startswith(start.upper()) for start in args.hub))
    if not serials:
        say('no hub is plugged in')
        return 1
    opened, record, why = [], {'began': time.strftime('%Y-%m-%d %H:%M:%S'), 'pump': args.pump, 'steps': []}, None
    fans, pump_at = {}, None
    try:
        for serial in serials:
            hub = linkhub.Hub(open_door(serial), pump=args.pump, listen=listen)
            hub.__enter__()                             # listens first: Busy when another program drives it
            opened.append((serial, hub))
        for serial, hub in opened:
            found = hub.start()                         # the pump's speed is the first thing written
            hub.paint(SOFT_WHITE)
            for device in found:
                name = machine.name(serial, device.channel)
                if device.pump:
                    pump_at = (serial, device.channel, name)
                elif device.role == 'fan':
                    fans[name] = (serial, device.channel, kinds.kind_of(device.kind, device.lights), sizes.get(name, 120))
            say(f"{linkhub.short(serial)} taken: fans on {[device.channel for device in found if device.role == 'fan']}"
                f"; pump on {[device.channel for device in found if device.pump]} at {args.pump:.0f} %")
        record['fans'] = {name: {'kind': kind, 'size': size} for name, (_, _, kind, size) in fans.items()}
        coolant_seen = clock()
        for percent in percents:
            for serial, hub in opened:
                channels = [channel for name, (of, channel, _, _) in fans.items() if of == serial]
                hub.set_speeds(dict.fromkeys(channels, percent))
            began, readings, coolants, pumps = clock(), {name: [] for name in fans}, [], []
            tick = 0
            while clock() - began < args.seconds and why is None:
                tick += 1
                at = clock() - began
                for serial, hub in opened:
                    hub.paint(SOFT_WHITE)
                    rpm, warm = hub.table(linkhub.SPEEDS), hub.table(linkhub.TEMPERATURES)
                    for name, (of, channel, _, _) in fans.items():
                        if of == serial:
                            readings[name].append((at, rpm.get(channel)))
                    if pump_at is not None and pump_at[0] == serial:
                        pumps.append(rpm.get(pump_at[1]))
                        coolant = warm.get(pump_at[1])
                        if coolant is not None:
                            coolants.append(coolant)
                            coolant_seen = clock()
                            if coolant > args.stop_at:
                                why = f'the coolant is at {coolant:.1f} C, over {args.stop_at:.0f}'
                if pump_at is not None and clock() - coolant_seen > NO_COOLANT:
                    why = f'no coolant reading for {NO_COOLANT:.0f} s'
                wait = began + tick - clock()
                if wait > 0:
                    sleep(wait)
            step = {'percent': percent, 'lasted': round(clock() - began, 1),
                    'coolant': [min(coolants), max(coolants)] if coolants else None,
                    'pump': [min(p for p in pumps if p is not None), max(p for p in pumps if p is not None)] if any(pumps) else None,
                    'fans': {}, 'readings': {name: [[round(at, 1), rpm] for at, rpm in values] for name, values in readings.items()}}
            for name, values in readings.items():
                mean, moved = settled(values, args.settled)
                step['fans'][name] = {'rpm': None if mean is None else round(mean, 1), 'moved': moved,
                                      'missing': sum(1 for _, rpm in values if rpm is None)}
            record['steps'].append(step)
            say(f"{percent:3d} %: coolant {step['coolant']}, pump {step['pump']} rpm; "
                + ' '.join(f"{name}={step['fans'][name]['rpm']}" for name in fans))
            if why is not None:
                break
    except KeyboardInterrupt:
        why = 'stopped from the keyboard'
    except Exception as error:                          # a hub that is busy, silent or refuses: said, and the hubs handed back
        why = f'{type(error).__name__}: {error}'
    finally:
        for serial, hub in opened:
            try:
                hub.stop()                              # the hand-back, always
                say(f'{linkhub.short(serial)} handed back')
            except Exception as error:
                say(f'{linkhub.short(serial)}: the hand-back said {error!r}')
    record['ended'] = time.strftime('%Y-%m-%d %H:%M:%S')
    record['stopped early'] = why
    if why is not None:
        say(f'ENDED EARLY: {why}')
    kind_of = {name: (kind, size) for name, (_, _, kind, size) in fans.items()}
    steps = [(step['percent'], {name: fan['rpm'] for name, fan in step['fans'].items()}) for step in record['steps']
             if step['lasted'] >= args.seconds - 1]
    means = by_kind(kind_of, steps)
    record['means'] = {f'{kind} {size}': [[percent, round(mean), count] for percent, mean, count in rows] for (kind, size), rows in means.items()}
    for (kind, size), rows in sorted(means.items()):
        names = sorted(name for name, key in kind_of.items() if key == (kind, size))
        say(f"('{kind}', {size}): ({', '.join(f'({percent}, {round(mean)})' for percent, mean, _ in rows)}{',' if len(rows) == 1 else ''}),"
            f"    # {' '.join(names)}")
    if args.out:
        Path(args.out).write_text(json.dumps(record, indent=1), encoding='utf-8')
        say(f'kept in {args.out}')
    return 0 if why is None else 2


if __name__ == '__main__':
    sys.exit(main())
