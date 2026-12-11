"""What sets a frame's time on a hub: every write timed to its answer, packet by packet.

    .venv\\Scripts\\python.exe tools\\windows\\hub_frames.py --out C:\\somewhere\\frames.csv

For each hub in turn (the one without a pump first), with the hub taken by the hub file:

  1. frames back to back: how long each packet waits for its answer, and how long a
     frame takes from its first write to the next frame's first write;
  2. the same with a wait of 1, 2, 3 and 4 ms after a frame's last answer;
  3. frames of other sizes: fewer lights than the hub has (one packet), and padded as if
     it carried 238, 300 and 364 lights (364 needs a third packet). The padding is black,
     so nothing more is lit and no port draws more;
  4. both hubs at once, each from its own thread, beside each alone.

The lights it does light are dim. Every hub is handed back at the end, also on Ctrl-C.
"""
import argparse
import contextlib
import csv
from pathlib import Path
import statistics
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))        # the repository
from orchestratorgb.devices import linkhub      # noqa: E402

DIM = (24, 24, 24)


def wait_exactly(seconds):
    """Windows' sleep is too coarse for a millisecond: spin until the time has passed."""
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        pass


def frames(hub, lights, own, seconds, wait=0.0, stop=None):
    """Send frames of `lights` lights for `seconds`. The hub's own `own` lights are dim, any
    beyond them black. Gives [(first write, [seconds each packet waited for its answer], all taken)]."""
    lit = min(lights, own)
    colours = bytes(DIM) * lit + bytes(3 * (lights - lit))
    packets = linkhub.colour_packets(colours)
    timed, end = [], time.perf_counter() + seconds
    while time.perf_counter() < end and not (stop and stop.is_set()):
        began, waits, taken = time.perf_counter(), [], True
        for sent in packets:
            before = time.perf_counter()
            taken &= hub.exchange(sent).ok
            waits.append(time.perf_counter() - before)
        timed.append((began, waits, taken))
        if wait:
            wait_exactly(wait)
    return timed


def summary(timed):
    """(frames, frames all taken, a frame's time in ms: middle, each packet's wait in ms: middle, the rest)"""
    periods = [(b[0] - a[0]) * 1000 for a, b in zip(timed, timed[1:])]
    packets = len(timed[0][1])
    waits = [statistics.median(frame[1][index] * 1000 for frame in timed) for index in range(packets)]
    period = statistics.median(periods)
    return len(timed), sum(1 for frame in timed if frame[2]), period, waits, period - sum(waits), max(periods)


def say(label, timed, rows):
    count, taken, period, waits, rest, longest = summary(timed)
    rows.append((label, count, taken, round(period, 3), ' + '.join(f'{wait:.2f}' for wait in waits), round(rest, 3),
                 round(1000 / period, 1), round(longest, 1)))
    print(f'   {label}: {count} frames, {taken} taken whole; a frame every {period:.2f} ms ({1000 / period:.1f} a second); '
          f'its packets waited {" + ".join(f"{wait:.2f}" for wait in waits)} ms for their answers, '
          f'{rest:.2f} ms between; longest frame {longest:.1f} ms', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--seconds', type=float, default=4, help='how long each line is measured')
    parser.add_argument('--pump', type=float, default=linkhub.PUMP_USUAL)
    parser.add_argument('--out', help='keep the table in this CSV file')
    args = parser.parse_args()

    rows = []
    with contextlib.ExitStack() as stack:
        hubs = {}
        for serial in sorted(linkhub.hubs()):
            hub = stack.enter_context(linkhub.Hub(linkhub.door(serial), pump=args.pump))
            found = hub.start()
            hubs[serial] = (hub, linkhub.lights(found), any(device.pump for device in found))
        order = sorted(hubs, key=lambda serial: hubs[serial][2])              # the hub without a pump first
        keep_alive = lambda: [hub.paint(DIM) for hub, _, _ in hubs.values()]      # a hub hears from us within 28 s
        for serial in order:
            hub, own, _ = hubs[serial]
            name = linkhub.short(serial)
            print(f'=== hub {name}: {own} lights of its own ===', flush=True)
            say(f'{name} alone, {own} lights, back to back', frames(hub, own, own, args.seconds), rows)
            for wait in (1, 2, 3, 4):
                say(f'{name} alone, {own} lights, {wait} ms after each frame', frames(hub, own, own, args.seconds, wait / 1000), rows)
            keep_alive()
            for lights in (160, 238, 300, 364):
                say(f'{name} alone, a frame of {lights} lights', frames(hub, lights, own, args.seconds), rows)
            say(f'{name} alone, {own} lights again', frames(hub, own, own, args.seconds), rows)
            keep_alive()
        if len(hubs) > 1:
            print('=== every hub at once, each from its own thread ===', flush=True)
            results, stop = {}, threading.Event()
            threads = [threading.Thread(target=lambda serial=serial: results.update(
                {serial: frames(hubs[serial][0], hubs[serial][1], hubs[serial][1], args.seconds, stop=stop)})) for serial in order]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            for serial in order:
                say(f'{linkhub.short(serial)} with the other, {hubs[serial][1]} lights, back to back', results[serial], rows)
    print('every hub handed back')
    if args.out:
        with open(args.out, 'w', newline='') as file:
            csv.writer(file).writerows([('what', 'frames', 'taken whole', 'ms a frame', 'ms each packet waited', 'ms between',
                                         'frames a second', 'longest frame ms')] + rows)
        print(f'The table is in {args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
