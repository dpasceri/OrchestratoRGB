"""The beat test: this PC's hubs lit from the show time it shares with the master, and how late every frame is.

    .venv\\Scripts\\python.exe tools\\windows\\beat_test.py --out <a file outside the repository> --frames <another>

It proves by a log, not by eye, that the two PCs' lights are together. The two PCs keep one
clock, the show time (orchestratorgb/link/beat.py; docs/MULTI_MACHINE.md, "How machines stay in step"). This
lights the hubs from that clock and from nothing else, and writes down for every frame
the show time it was drawn for and the show time at which the hub had acknowledged it.
The difference is how late that frame's light is.

**The look** is the same for the same show time on any PC: every light one colour, the
colour the keeper shows, in full at each whole second of the show time and fading evenly
to dark over half a second (`look`). No theme and no map.

**The line** is the one the pairing made: the key file and the master's address are what
`orchestratorgb/link/pair.py` kept in this machine's own folder, and this PC listens on its one wired
address (`--bind` when it has more than one). A `beatlink.Listener` is started first and
the first beat is waited for, thirty seconds at most. Until a beat has come no hub is
touched and the keeper is left running; with no beat this ends there and says what the
listener counted.

**Each hub draws its own frames.** A hub's thread reads the show time, makes the frame
for it and sends it, and reads the show time again when the hub has acknowledged the
frame's last packet (`linkhub.Hub.light`). So no frame waits for a hub: the lateness is
what the hub takes to be given a frame. A theme drawn once for both hubs would add the
wait for the slower one; that is not what this measures.

Then, like the frame test beside it (`frame_test.py`, whose parts this is built from): it
stops the keeper and does the keeper's work itself, the pump at 70 percent before
anything else, the fans set from the coolant on the keeper's own curves; a reading's
questions go one behind each frame. `--speeds-every` reads the speeds less often than the
temperatures. Every hub is handed back at the end, also on Ctrl-C. The keeper is not
started again by this: `schtasks /run /tn "rgb-hardware keeper"` does.

It sends nothing to the master: a listener answers no message (beatlink.py).
"""
import argparse
import contextlib
import json
import math
from pathlib import Path
import statistics
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))        # the repository
sys.path.insert(0, str(Path(__file__).resolve().parent))            # the tools beside this one
from orchestratorgb.link import beatlink, pair
from orchestratorgb.engine import keeper
from orchestratorgb.devices import linkhub     # noqa: E402
import frame_test                                       # noqa: E402  (the hub's thread, the waits, the keeper's work)

FADE = 0.5                      # seconds a flash takes to fade to dark
FIRST_BEAT = 30.0               # seconds the first beat is waited for


def look(show, colour, fade=FADE):
    """One light's three bytes at a show time: `colour` in full at each whole second,
    fading evenly to dark over `fade` seconds, dark until the next."""
    share = max(0.0, 1.0 - (show - math.floor(show)) / fade)
    return bytes(round(part * share) for part in colour)


def late(found):
    """Of lateness in seconds: the usual one, the one that 99 in 100 are under and the
    largest, in ms."""
    if not found:
        return None
    ordered = sorted(found)
    return {'usual ms': round(1000 * statistics.median(ordered), 3),
            '99 in 100 under ms': round(1000 * ordered[min(len(ordered) - 1, int(0.99 * len(ordered)))], 3),
            'largest ms': round(1000 * ordered[-1], 3)}


def line(folder=None, bind=None):
    """Where the beat's line is, from what the pairing kept: the key file, the address
    this PC listens on, the master's address."""
    key_file = pair.leader_key_file(folder)
    leader = pair.kept(key_file)
    if leader is None:
        raise pair.Wrong(f'this PC holds no pairing (nothing kept beside {key_file}): python -m orchestratorgb.link.role')
    if bind is None:
        found = pair.wired_networks()
        if len(found) != 1:
            raise pair.Wrong('this PC has more than one network, or none: say which address to listen on with --bind')
        bind = found[0][0]
    return key_file, bind, leader


def hear(key_file, bind, leader, port):
    """The player's side of the beat's line, not yet started."""
    return beatlink.Listener(beatlink.read_key(key_file), bind, leader, port)


class Lit(frame_test.Fed):
    """One hub lit from the show time, and the thread that does it and keeps its fans."""

    def __init__(self, serial, hub, found, shared, show, colour, every=1.0, speeds_every=1.0, stopwatch=time.monotonic):
        super().__init__(serial, hub, found, threading.Event(), shared, every, clock=stopwatch)
        self.show, self.colour, self.speeds_every = show, colour, speeds_every
        self.frames = []                # (drawn for, acknowledged at, a flash's first light, acknowledged), the first two in show time
        self.rpm = {}                   # the speeds as last read

    def keep(self, now):
        """The keeper's work at the take-over, the two tables read in a row, as the frame
        test does it; the speeds are kept for the readings that do not ask for them."""
        degrees = self.hub.table(linkhub.TEMPERATURES)
        self.rpm = self.hub.table(linkhub.SPEEDS)
        self.decide(now, degrees, self.rpm)

    def feed(self, stop, end):
        """Until `end` by the stopwatch: draw for the show time, send, write both times down."""
        try:
            now = self.clock()
            next_keep, next_speeds, reading, second = now + self.every, now + self.speeds_every, None, None
            while not stop.is_set():
                at = self.clock()
                if at >= end:
                    break
                drawn = self.show(at)
                acknowledged = self.hub.light(look(drawn, self.colour) * self.lights)
                now = self.clock()
                self.frames.append((drawn, self.show(now), second is not None and math.floor(drawn) > second, acknowledged))
                second = math.floor(drawn)
                self.count.frame(now, acknowledged, self.hub.dimmed)
                if reading is not None:
                    if reading.step():              # one question behind the frame, and never more
                        self.rpm = reading.tables.get(linkhub.SPEEDS, self.rpm)
                        self.decide(self.clock(), reading.tables[linkhub.TEMPERATURES], self.rpm)
                        reading = None
                elif now >= next_keep:
                    next_keep, places = now + self.every, (linkhub.TEMPERATURES,)
                    if now >= next_speeds:
                        next_speeds, places = now + self.speeds_every, places + (linkhub.SPEEDS,)
                    reading = self.hub.reading(places)
        except Exception as error:      # said at the end; the hubs have been handed back by then
            self.error = error
            stop.set()


def counted(fed, lasted):
    """What one hub did, for the file and the table."""
    whole = [(drawn, taken, first) for drawn, taken, first, acknowledged in fed.frames if acknowledged]
    firsts = [(drawn, taken) for drawn, taken, first in whole if first]
    return {'lights': fed.lights, 'frames acknowledged': fed.count.acknowledged,
            'acknowledged a second': round(fed.count.acknowledged / lasted, 1) if lasted else None,
            'refused': fed.count.refused, 'dimmed': fed.count.dimmed,
            'between two frames': frame_test.waits(fed.count.waits), 'between two frames, by ms': frame_test.spread(fed.count.waits),
            'late': late([taken - drawn for drawn, taken, _ in whole]),
            'late, by ms': frame_test.spread([taken - drawn for drawn, taken, _ in whole]),
            'flashes': len(firsts),
            "late, a flash's first light": late([taken - drawn for drawn, taken in firsts]),
            "a flash's first light after its whole second": late([taken - math.floor(drawn) for drawn, taken in firsts])}


def heard(numbers):
    """What the listener counted, without the settings and the clock's own number."""
    return {'beats': numbers['beats'], 'beats missed by their numbers': numbers['missed'],
            'the show time found moved': numbers['retaken'], 'out of order or twice': numbers['stale'],
            'lines taken': numbers['lines'], 'the longest wait between two beats s': round(numbers['longest'], 3),
            'a line was live at the end': numbers['live'], 'callers refused': numbers['refused'], 'lines ended': numbers['ended']}


def write_frames(path, hubs):
    """Every frame of every hub, one line each. The show times are written whole, so the
    lateness can be worked out again from them."""
    with open(path, 'w', encoding='utf-8', newline='\n') as file:
        file.write("hub,drawn for (show time s),acknowledged at (show time s),late ms,a flash's first light,acknowledged\n")
        for fed in hubs:
            short = linkhub.short(fed.serial)
            for drawn, taken, first, acknowledged in fed.frames:
                file.write(f'{short},{drawn!r},{taken!r},{1000 * (taken - drawn):.3f},{int(first)},{int(acknowledged)}\n')


def stamp():
    return time.strftime('%H:%M:%S')


def main(argv=None, find=linkhub.hubs, open_door=linkhub.door, say=print, stop_keeper=True, listen=2.0, sleep=time.sleep,
         hear=hear, stopwatch=time.monotonic):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--seconds', type=float, default=300, help='how long the hubs are lit')
    parser.add_argument('--keep-every', type=float, default=1.0,
                        help="seconds between two readings of a hub's temperatures (the keeper reads every second; "
                             f'more than {keeper.LATE / 2:g} is refused, so that a coolant not read is never taken for late)')
    parser.add_argument('--speeds-every', type=float,
                        help=f"seconds between two readings of a hub's speeds: with every reading unless told, {keeper.LATE / 2:g} at most")
    parser.add_argument('--hub', action='append', help="the start of a hub's serial; may be given more than once. Without it: every hub")
    parser.add_argument('--folder', help="this machine's own folder, when it is not the usual one: where the pairing and the keeper's colour are kept")
    parser.add_argument('--bind', help='the one address to listen on, when this PC has more than one network')
    parser.add_argument('--port', type=int, default=beatlink.PORT, help=f"the port to listen on ({beatlink.PORT} unless told)")
    parser.add_argument('--first-beat', type=float, default=FIRST_BEAT, help='seconds the first beat is waited for before anything is touched')
    parser.add_argument('--out', help='keep what was counted in this JSON file')
    parser.add_argument('--frames', help='keep every frame, one line each, in this file')
    args = parser.parse_args(argv)
    if not 0 < args.keep_every <= keeper.LATE / 2:
        parser.error(f'--keep-every is from just over 0 to {keeper.LATE / 2:g} seconds')
    speeds_every = args.keep_every if args.speeds_every is None else args.speeds_every
    if not args.keep_every <= speeds_every <= keeper.LATE / 2:
        parser.error(f'--speeds-every is from --keep-every to {keeper.LATE / 2:g} seconds')
    try:
        key_file, bind, leader = line(args.folder, args.bind)
        listener = hear(key_file, bind, leader, args.port)
    except (pair.Wrong, ValueError, OSError) as error:      # no pairing, or a key file that cannot be used
        say(str(error))
        return 5
    colour = keeper.Keeper(where=args.folder).colour()
    found = find()
    serials = sorted({linkhub.pick(found, start) for start in args.hub} if args.hub else found)

    results = {'began': time.strftime('%Y-%m-%d %H:%M:%S'), 'seconds': args.seconds, 'the colour': list(colour),
               'a flash fades over s': FADE, 'seconds between readings of the temperatures': args.keep_every,
               'seconds between readings of the speeds': speeds_every, 'a reading': 'one question behind each frame'}

    def ended(code):
        results['ended'] = time.strftime('%Y-%m-%d %H:%M:%S')
        if args.out:
            Path(args.out).write_text(json.dumps(results, indent=1), encoding='utf-8')
        return code

    stop, shared, failed, hubs = threading.Event(), {'coolant': None, 'at': None}, 0, []
    with listener:
        say(f'{stamp()} listening for the master, for its first beat ({args.first_beat:g} s at most) ...')
        began = stopwatch()
        try:
            while listener.clock.now() is None and stopwatch() - began < args.first_beat:
                time.sleep(0.01)
        except KeyboardInterrupt:
            say(f'{stamp()} stopped by hand before any hub was touched')
            return ended(130)
        if listener.clock.now() is None:
            results['the listener'] = heard(listener.numbers())
            say(f'{stamp()} no beat came in {args.first_beat:g} s. No hub was touched and the keeper was left as it was. '
                f'The listener: {results["the listener"]}')
            return ended(4)
        say(f'{stamp()} the first beat came after {stopwatch() - began:.1f} s')
        if stop_keeper:
            say(f'{stamp()} stopping the keeper, if it runs ...')
            stopped = keeper.main(['--stop']) if stop_keeper is True else stop_keeper()
            results['the keeper'] = 'was running and stopped' if stopped == 0 else 'was not running'
            say(f'{stamp()} the keeper {results["the keeper"]}')
        try:
            with contextlib.ExitStack() as held:
                # Listen to every hub before taking any: if one answers another program, none is touched.
                quiet = [(serial, held.enter_context(linkhub.Hub(open_door(serial), pump=linkhub.PUMP_USUAL, listen=listen, sleep=sleep)))
                         for serial in serials]
                if not quiet:
                    say('No hub is plugged in.')
                    return ended(1)
                hubs = [Lit(serial, hub, hub.start(), shared, listener.clock.now, colour, args.keep_every, speeds_every, stopwatch)
                        for serial, hub in quiet]
                for fed in sorted(hubs, key=lambda fed: not fed.pumps):         # the coolant is read before any fan is set from it
                    fed.keep(stopwatch())
                say(f'{stamp()} taken: ' + '; '.join(
                    f'{linkhub.short(fed.serial)} with {fed.lights} lights, {len(fed.fans)} fans at {fed.sent} %'
                    + (f' and the pump at {linkhub.PUMP_USUAL} %' if fed.pumps else '') for fed in hubs)
                    + f'; the coolant at {shared["coolant"]} C')
                say(f'{stamp()} lit from the show time for {args.seconds:g} s: a flash at each whole second, colour '
                    f'{",".join(map(str, colour))}; the temperatures read every {args.keep_every:g} s and the speeds every {speeds_every:g} s')
                processor, started = time.process_time(), stopwatch()
                threads = [threading.Thread(target=fed.feed, args=(stop, started + args.seconds)) for fed in hubs]
                for thread in threads:
                    thread.start()
                try:
                    while any(thread.is_alive() for thread in threads):
                        threads[0].join(0.05)
                        time.sleep(0.01)
                except KeyboardInterrupt:
                    say(f'{stamp()} stopped by hand')
                    failed = 130
                finally:
                    stop.set()
                    for thread in threads:
                        thread.join()
                lasted = stopwatch() - started
                results['lasted s'] = round(lasted, 2)
                results['percent of one core'] = round(100 * (time.process_time() - processor) / lasted, 1) if lasted else None
        except linkhub.Busy as error:
            say(f'left alone: {error}')
            return ended(3)
        results['the listener'] = heard(listener.numbers())
    say(f'{stamp()} every hub handed back. The keeper is not running: schtasks /run /tn "rgb-hardware keeper" starts it again')
    results['hubs'], results['fans'] = {}, {}
    for fed in hubs:
        short = linkhub.short(fed.serial)
        if fed.error:
            say(f'{short} stopped: {fed.error!r}')
            failed = 2
        found = results['hubs'][short] = counted(fed, lasted)
        say(f'   {short}: acknowledged {found["frames acknowledged"]}, {found["acknowledged a second"]} a second; refused {found["refused"]}; '
            f'between two: {found["between two frames"]}')
        first, after = found["late, a flash's first light"], found["a flash's first light after its whole second"]
        say(f'   {short}: late: {found["late"]}; of {found["flashes"]} flashes the first light late: {first}, after its whole second: {after}')
        if fed.readings:
            coolants = [coolant for _, coolant, _, _ in fed.readings if coolant is not None]
            percents = [percent for _, _, percent, _ in fed.readings if percent is not None]
            results['fans'][short] = {
                'readings': len(fed.readings), 'coolant C, lowest and highest': [min(coolants), max(coolants)] if coolants else None,
                'fans percent, lowest and highest': [min(percents), max(percents)] if percents else None,
                'rpm at the start': fed.readings[0][3], 'rpm at the end': fed.readings[-1][3]}
            say(f'   {short}: {results["fans"][short]}')
    say(f'   the listener: {results["the listener"]}; {results["percent of one core"]} % of one core')
    if args.frames:
        write_frames(args.frames, hubs)
    return ended(failed)


if __name__ == '__main__':
    raise SystemExit(main())
