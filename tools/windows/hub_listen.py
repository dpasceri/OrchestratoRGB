"""Listen to what the iCUE LINK System Hubs answer, without sending them anything.

    .venv\\Scripts\\python.exe tools\\windows\\hub_listen.py --seconds 60 --out C:\\somewhere\\replies.csv

Another program (iCUE, or our own) asks the hub things and paints its lights.
Windows hands every reply the hub gives to each program that has the hub open
for reading, so a second listener hears the same replies and takes nothing away
from the first. That is all this does: it opens each hub's control interface
for listening only, shared, and reads. No write, no feature report, no setting.

It prints, for each hub:
  - how many replies a second, by the command each one answers;
  - the replies to the first packet of a write, a second: each a colour frame
    the hub took;
  - the hub's own tables of fan speeds and temperatures, by channel.

The way to a hub and the reading of its tables are the hub file's
(`orchestratorgb/devices/linkhub.py`); nothing is installed.
"""
import argparse
import collections
import csv
from pathlib import Path
import statistics
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))        # the repository, for the hub file
from orchestratorgb.devices.linkhub import WindowsDoor, short, table        # noqa: E402

COMMANDS = {0x01: 'set', 0x02: 'get', 0x05: 'close', 0x06: 'write, first packet', 0x07: 'write, next packet',
            0x08: 'read', 0x09: 'how much there is to read', 0x0d: 'open'}


class Heard:
    """One hub and what it was heard to say."""

    def __init__(self, serial):
        self.serial = serial
        self.replies = []               # (seconds since the start, the reply)
        self.error = None
        self.length = None

    def listen(self, start, seconds):
        try:
            way = WindowsDoor(self.serial, write=False)
        except (OSError, LookupError) as error:
            self.error = str(error)
            return
        self.length = way.length
        try:
            while time.perf_counter() - start < seconds:
                reply = way.receive(0.1)
                if reply is not None:
                    self.replies.append((time.perf_counter() - start, reply))
        except OSError as error:
            self.error = str(error)
        finally:
            way.close()


def a_second(times, seconds):
    """How many of these times fall in each whole second watched."""
    counts = collections.Counter(int(t) for t in times)
    return [counts.get(second, 0) for second in range(int(seconds))]


def report(hub, seconds):
    print(f'=== hub {short(hub.serial)} ===')
    if hub.error:
        print('  ', hub.error)
    if not hub.replies:
        print('   no reply heard')
        return
    print(f'   {len(hub.replies)} replies in {seconds:.0f} s; each is {hub.length - 1} bytes')
    kinds = collections.Counter((reply[0], reply[2]) for _, reply in hub.replies if len(reply) > 3)
    print('   replies by who answers and what is answered:')
    for (who, command), count in sorted(kinds.items(), key=lambda item: -item[1]):
        name = COMMANDS.get(command, 'not known')
        print(f'      from {who:3}, command 0x{command:02x} ({name}): {count}, {count / seconds:.1f} a second')
    firsts = [t for t, reply in hub.replies if len(reply) > 4 and reply[0] == 0 and reply[2] == 0x06]
    each = a_second(firsts, seconds)
    if each:
        print(f'   replies to the first packet of a write, a second: middle {statistics.median(each):.0f}, '
              f'lowest {min(each)}, highest {max(each)}, mean {len(firsts) / seconds:.1f}')
        gaps = [(b - a) * 1000 for a, b in zip(firsts, firsts[1:])]
        if gaps:
            print(f'   time between two of them: middle {statistics.median(gaps):.1f} ms, longest {max(gaps):.1f} ms')
    latest, seen = {}, collections.Counter()
    for _, reply in hub.replies:
        found = table(reply)
        if found:
            latest[found[0]] = found[1]
            seen[found[0]] += 1
    for kind in ('rpm', 'temperature_c'):
        if kind in latest:
            present = {channel: value for channel, value in latest[kind].items() if value is not None}
            print(f'   {kind}, the newest of {seen[kind]} tables ({len(latest[kind])} channels, {len(present)} answering):')
            print('      ' + ', '.join(f'channel {channel}: {value}' for channel, value in present.items()))
        else:
            print(f'   {kind}: no table heard')


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--seconds', type=float, default=20)
    parser.add_argument('--hub', default='', help='only the hub whose serial starts with this')
    parser.add_argument('--out', help='keep every reply (its time and its first bytes) in this CSV file')
    parser.add_argument('--bytes', type=int, default=64, help='how many bytes of each reply --out keeps (512 is all)')
    args = parser.parse_args()

    hubs = [Heard(serial) for serial in sorted(WindowsDoor.find()) if serial.upper().startswith(args.hub.upper())]
    if not hubs:
        print('No hub found.')
        return 1
    print(f'Listening to {len(hubs)} hub(s) for {args.seconds:.0f} s. Nothing is sent to them.')
    start = time.perf_counter()
    threads = [threading.Thread(target=hub.listen, args=(start, args.seconds)) for hub in hubs]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    for hub in hubs:
        report(hub, args.seconds)
    if args.out:
        with open(args.out, 'w', newline='') as file:
            writer = csv.writer(file)
            writer.writerow(['seconds', 'hub', 'first_bytes'])
            for hub in hubs:
                for t, reply in hub.replies:
                    writer.writerow([f'{t:.4f}', short(hub.serial), reply[:args.bytes].hex()])
        print(f'Every reply is in {args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
