"""The frame test: the app's own themes, drawn frame by frame, sent to every hub at the hubs' pace.

    .venv\\Scripts\\python.exe tools\\windows\\frame_test.py --out <a file outside the repository>

A moving test picture through the hub file does not say what the app's own engine gets
on the hubs. This draws the real
themes. For each of ember, beads and firefly the scene is made as the engine makes it
(`anims.SCENES[name]()`, `engine.Frame()`), drawn with `scene.render(frame, t, dt)` and the
time that really passed, and packed as the engine packs it at full brightness
(`engine.pack_colors`). Each frame goes to every hub through the hub file
(`orchestratorgb/devices/linkhub.py`): the newest frame wins and none is queued. Then the test picture of
`hub_drive.py` goes the same way, so the two can be set side by side from one sitting.

**It measures time, not the picture.** The themes draw for the twelve-fan stage, 328
lights, not for this PC's own. So each frame's 328 lights are laid onto the
hubs' lights in order, as far as they go and round again. The picture on the fans is
scrambled, and that is expected.

The pace is the hubs' own: the next frame is drawn as soon as any hub has taken the one
before, so a hub always finds a frame waiting (`--rate` draws by the clock instead). For
each theme and each hub it counts the frames the hub acknowledged, the waits between two
of them, and what a frame took to draw; and for the theme, how much of one core of the
processor this program took.

It stops the keeper first, and while it runs it does the keeper's work itself: the pump
at 70 percent, set before anything else; once a second the speeds and the temperatures
are read and the fans set from the coolant on the keeper's own curves. The reading does
not hold the lights: one question of it goes behind each frame (`linkhub.Hub.reading`).
`--at-once` reads both tables at once, eight questions in a row, to compare. Every hub is
handed back at the end, also on Ctrl-C. The keeper is not started again by this:
`schtasks /run /tn "rgb-hardware keeper"` does.
"""
import argparse
import contextlib
import json
from pathlib import Path
import statistics
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))        # the repository
sys.path.insert(0, str(Path(__file__).resolve().parent))            # the tools beside this one
from orchestratorgb.engine import keeper
from orchestratorgb.devices import linkhub      # noqa: E402
from hub_drive import picture           # noqa: E402  (the moving test picture)

THEMES = ('ember', 'beads', 'firefly')
PICTURE = 'picture'             # not a theme: hub_drive.py's wheel of colours, through the same loop
LONG = 0.020                    # a wait between two frames longer than this many seconds is counted


def drawer(name):
    """What draws one frame of `name`: a function of (t, dt), the seconds since the theme
    began and since the frame before, that gives the strand's colours, three bytes a light.
    The app's files are loaded here and not at the top, so that a theme that cannot be
    drawn on this PC says so when it is asked for."""
    if name == PICTURE:
        from orchestratorgb.map.linkmap import STRAND_LEN
        return lambda t, dt: picture(STRAND_LEN, t)
    from orchestratorgb.themes import anims
    from orchestratorgb.engine import engine
    scene, frame = anims.SCENES[name](), engine.Frame()

    def draw(t, dt):
        frame.clear()
        scene.render(frame, t, dt)
        return engine.pack_colors(frame.buf, 1.0)
    return draw


def lay(colours, counts):
    """One strand's colours laid onto hubs of `counts` lights, in order, as far as they go
    and round again: the bytes for each hub."""
    whole = colours * (3 * sum(counts) // len(colours) + 1)
    parts, at = [], 0
    for count in counts:
        parts.append(whole[at:at + 3 * count])
        at += 3 * count
    return parts


def waits(found):
    """The waits between two acknowledged frames, in ms: the usual one, the one that 99 in
    100 are under, the longest, and how many were over LONG."""
    if not found:
        return None
    ordered = sorted(found)
    return {'usual ms': round(1000 * statistics.median(ordered), 2),
            '99 in 100 under ms': round(1000 * ordered[min(len(ordered) - 1, int(0.99 * len(ordered)))], 2),
            'longest ms': round(1000 * ordered[-1], 2),
            f'over {1000 * LONG:.0f} ms': sum(1 for wait in ordered if wait > LONG)}


def spread(found):
    """How many waits were of each length, to the nearest ms: {ms: how many}."""
    counted = {}
    for wait in found:
        counted[round(1000 * wait)] = counted.get(round(1000 * wait), 0) + 1
    return dict(sorted(counted.items()))


class Taken(linkhub.Newest):
    """The newest frame, saying so when a hub takes it."""

    def __init__(self, took):
        super().__init__()
        self.took = took

    def take(self, timeout=None):
        colours = super().take(timeout)
        if colours is not None:
            self.took.set()
        return colours


class Count:
    """What one hub did with one theme."""

    def __init__(self):
        self.acknowledged = self.refused = self.dimmed = 0
        self.last, self.waits = None, []

    def frame(self, now, acknowledged, dimmed):
        if not acknowledged:
            self.refused += 1
            return
        self.acknowledged += 1
        self.dimmed += bool(dimmed)
        if self.last is not None:
            self.waits.append(now - self.last)
        self.last = now


class Fed:
    """One hub, and the thread that feeds it and keeps its fans."""

    def __init__(self, serial, hub, found, took, shared, every=1.0, at_once=False, clock=time.monotonic):
        self.serial, self.hub, self.shared, self.every, self.at_once, self.clock = serial, hub, shared, every, at_once, clock
        self.lights = linkhub.lights(found)
        self.fans = [device.channel for device in found if device.speed and not device.pump and not device.supply]
        self.pumps = [device.channel for device in found if device.pump]
        self.curve = keeper.COOLER_CURVE if self.pumps else keeper.CASE_CURVE
        self.newest, self.count = Taken(took), Count()
        self.sent = None                # the fans' percent as last sent
        self.readings = []              # (when, the coolant, the fans' percent, rpm by channel)
        self.error = None

    def keep(self, now):
        """The keeper's work for one second, with the two tables read in a row: the way
        at the take-over, and all the way through with --at-once."""
        self.decide(now, self.hub.table(linkhub.TEMPERATURES), self.hub.table(linkhub.SPEEDS))

    def decide(self, now, degrees, rpm):
        """Set the fans from the coolant, as the keeper does. A coolant not read for
        keeper.LATE seconds means louder, as it does for the keeper. A speed is set at
        once: it is never put off for a frame."""
        if self.pumps and degrees.get(self.pumps[0]) is not None:
            self.shared['coolant'], self.shared['at'] = degrees[self.pumps[0]], now
        fresh = self.shared['at'] is not None and now - self.shared['at'] <= keeper.LATE
        wanted = round(keeper.at(self.curve, self.shared['coolant'])) if fresh else max(keeper.LOUD, self.sent or 0)
        if self.fans and (self.sent is None or abs(wanted - self.sent) >= keeper.STEP or (not fresh and wanted != self.sent)):
            self.hub.set_speeds(dict.fromkeys(self.fans, wanted))
            self.sent = wanted
        self.readings.append((now, self.shared['coolant'], self.sent, {channel: value for channel, value in rpm.items() if value is not None}))

    def feed(self, stop):
        try:
            next_keep, reading = self.clock() + self.every, None
            while not stop.is_set():
                colours = self.newest.take(0.05)
                if colours is not None:
                    acknowledged = self.hub.show(colours)       # one question of a reading in hand goes behind it
                    self.count.frame(self.clock(), acknowledged, self.hub.dimmed)
                elif reading is not None:
                    reading.step()                              # no frame came: ask on all the same
                now = self.clock()
                if reading is not None and reading.done:
                    self.decide(now, reading.tables[linkhub.TEMPERATURES], reading.tables[linkhub.SPEEDS])
                    reading = None
                if now >= next_keep and reading is None:
                    next_keep = now + self.every
                    if self.at_once:
                        self.keep(now)
                    else:
                        reading = self.hub.reading((linkhub.TEMPERATURES, linkhub.SPEEDS))
        except Exception as error:      # said at the end; the hubs have been handed back by then
            self.error = error
            stop.set()


def play(name, hubs, seconds, rate, stop, took, clock=time.monotonic):
    """One theme for `seconds`: draw, lay, hand to every hub. What was counted."""
    draw = drawer(name)
    counts = [fed.lights for fed in hubs]
    overtaken = [fed.newest.overtaken for fed in hubs]
    for fed in hubs:
        fed.count = Count()
    draws, drawn, processor = [], 0, time.process_time()
    began = before = clock()
    while not stop.is_set():
        now = clock()
        if now - began >= seconds:
            break
        colours = draw(now - began, now - before)
        before = now
        parts = lay(colours, counts)
        draws.append(clock() - now)
        took.clear()
        for fed, part in zip(hubs, parts):
            fed.newest.put(part)
        drawn += 1
        if rate:
            wait = began + drawn / rate - clock()
            if wait > 0:
                time.sleep(wait)
        else:
            took.wait(0.1)
    # A frame still waiting or on its way when the time is up belongs to this theme: every
    # frame drawn ends as acknowledged, refused or overtaken, on every hub, before the count.
    settled = clock() + 1.0
    while not stop.is_set() and clock() < settled and any(
            fed.count.acknowledged + fed.count.refused + fed.newest.overtaken - was < drawn
            for fed, was in zip(hubs, overtaken)):
        time.sleep(0.001)
    lasted = clock() - began
    found = [fed.count for fed in hubs]
    return {'seconds': round(lasted, 2), 'drawn': drawn, 'drawn a second': round(drawn / lasted, 1),
            'a draw, usual ms': round(1000 * statistics.median(draws), 3) if draws else None,
            'a draw, longest ms': round(1000 * max(draws), 3) if draws else None,
            'percent of one core': round(100 * (time.process_time() - processor) / lasted, 1),
            'hubs': {linkhub.short(fed.serial): {
                'lights': fed.lights, 'acknowledged': count.acknowledged,
                'acknowledged a second': round(count.acknowledged / lasted, 1),
                'refused': count.refused, 'dimmed': count.dimmed,
                'overtaken': fed.newest.overtaken - was, 'waits': waits(count.waits), 'waits by ms': spread(count.waits)}
                for fed, count, was in zip(hubs, found, overtaken)}}


def stamp():
    return time.strftime('%H:%M:%S')


def main(argv=None, find=linkhub.hubs, open_door=linkhub.door, say=print, stop_keeper=True, listen=2.0, sleep=time.sleep):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--theme', action='append', help=f"one to draw; may be given more than once. Without it: {', '.join(THEMES)}, then the test picture ('{PICTURE}')")
    parser.add_argument('--seconds', type=float, default=300, help='for each theme')
    parser.add_argument('--rate', type=float, default=0, help="frames drawn a second by the clock; 0 is the hubs' own pace")
    parser.add_argument('--keep-every', type=float, default=1.0,
                        help="seconds between two readings of a hub's speeds and temperatures (the keeper reads every second; "
                             f'more than {keeper.LATE / 2:g} is refused, so that a coolant not read is never taken for late)')
    parser.add_argument('--at-once', action='store_true',
                        help='read the speeds and the temperatures the older way: eight questions in a row, '
                             'the lights waiting meanwhile. For setting before beside after')
    parser.add_argument('--hub', action='append', help="the start of a hub's serial; may be given more than once. Without it: every hub")
    parser.add_argument('--out', help='keep what was counted in this JSON file')
    args = parser.parse_args(argv)
    if not 0 < args.keep_every <= keeper.LATE / 2:
        parser.error(f'--keep-every is from just over 0 to {keeper.LATE / 2:g} seconds')
    themes = args.theme or [*THEMES, PICTURE]
    found = find()
    serials = sorted({linkhub.pick(found, start) for start in args.hub} if args.hub else found)

    results = {'began': time.strftime('%Y-%m-%d %H:%M:%S'), 'seconds a theme': args.seconds, 'rate': args.rate,
               'seconds between readings': args.keep_every,
               'a reading': 'eight questions in a row' if args.at_once else 'one question behind each frame', 'themes': {}}
    if stop_keeper:
        say(f'{stamp()} stopping the keeper, if it runs ...')
        results['the keeper'] = 'was running and stopped' if keeper.main(['--stop']) == 0 else 'was not running'
        say(f'{stamp()} the keeper {results["the keeper"]}')
    stop, took, shared, failed = threading.Event(), threading.Event(), {'coolant': None, 'at': None}, 0
    try:
        with contextlib.ExitStack() as held:
            # Listen to every hub before taking any: if one answers another program, none is touched.
            quiet = [(serial, held.enter_context(linkhub.Hub(open_door(serial), pump=linkhub.PUMP_USUAL, listen=listen, sleep=sleep)))
                     for serial in serials]
            if not quiet:
                say('No hub is plugged in.')
                return 1
            hubs = [Fed(serial, hub, hub.start(), took, shared, args.keep_every, args.at_once) for serial, hub in quiet]
            for fed in sorted(hubs, key=lambda fed: not fed.pumps):         # the coolant is read before any fan is set from it
                fed.keep(time.monotonic())
            say(f'{stamp()} taken: ' + '; '.join(
                f'{linkhub.short(fed.serial)} with {fed.lights} lights, {len(fed.fans)} fans at {fed.sent} %'
                + (f' and the pump at {linkhub.PUMP_USUAL} %' if fed.pumps else '') for fed in hubs)
                + f'; the coolant at {shared["coolant"]} C')
            threads = [threading.Thread(target=fed.feed, args=(stop,)) for fed in hubs]
            for thread in threads:
                thread.start()
            try:
                for name in themes:
                    say(f'{stamp()} {name}: {args.seconds:g} s, '
                        + (f'{args.rate:g} frames a second by the clock' if args.rate else "at the hubs' own pace")
                        + f', the speeds and temperatures read every {args.keep_every:g} s, '
                        + ('all at once' if args.at_once else 'one question behind each frame'))
                    result = play(name, hubs, args.seconds, args.rate, stop, took)
                    if stop.is_set():
                        break
                    results['themes'][name] = result
                    say(f'   drawn {result["drawn"]} frames, {result["drawn a second"]} a second; a draw takes '
                        f'{result["a draw, usual ms"]} ms, the longest {result["a draw, longest ms"]}; '
                        f'{result["percent of one core"]} % of one core')
                    for short, hub in result['hubs'].items():
                        gaps = hub['waits'] or {}
                        say(f'   {short}: acknowledged {hub["acknowledged"]}, {hub["acknowledged a second"]} a second; '
                            f'refused {hub["refused"]}, dimmed {hub["dimmed"]}, overtaken {hub["overtaken"]}; between two: '
                            + ', '.join(f'{what} {value}' for what, value in gaps.items()))
            except KeyboardInterrupt:
                say(f'{stamp()} stopped by hand')
                failed = 130
            finally:
                stop.set()
                for thread in threads:
                    thread.join()
            results['fans'] = {}
            for fed in hubs:
                if fed.error:
                    say(f'{linkhub.short(fed.serial)} stopped: {fed.error!r}')
                    failed = 2
                if fed.readings:
                    coolants = [coolant for _, coolant, _, _ in fed.readings if coolant is not None]
                    percents = [percent for _, _, percent, _ in fed.readings if percent is not None]
                    results['fans'][linkhub.short(fed.serial)] = {
                        'readings': len(fed.readings), 'coolant C, lowest and highest': [min(coolants), max(coolants)] if coolants else None,
                        'fans percent, lowest and highest': [min(percents), max(percents)] if percents else None,
                        'rpm at the start': fed.readings[0][3], 'rpm at the end': fed.readings[-1][3]}
                    say(f'   {linkhub.short(fed.serial)}: {results["fans"][linkhub.short(fed.serial)]}')
    except linkhub.Busy as error:
        say(f'left alone: {error}')
        return 3
    say(f'{stamp()} every hub handed back. The keeper is not running: schtasks /run /tn "rgb-hardware keeper" starts it again')
    results['ended'] = time.strftime('%Y-%m-%d %H:%M:%S')
    if args.out:
        Path(args.out).write_text(json.dumps(results, indent=1))
    return failed


if __name__ == '__main__':
    raise SystemExit(main())
