"""The graphics card's fans to their most and back, tried on the real card (docs/windows/keeper.md, "The master's Tornado Mode: a slave's graphics card's fans").

    .venv\\Scripts\\python.exe tools\\windows\\card_blow_try.py
    .venv\\Scripts\\python.exe tools\\windows\\card_blow_try.py --rest 10 --blow 30 --every 2 --back 300

**It is loud for as long as it blows: whoever is near the PC is told first.** The keeper
may run all the while; nothing here touches a hub. It uses the keeper's own note, so a
keeper that starts in the middle of a trial, or the master's Tornado Mode beginning and
ending in it, gives the fans back early: run it when neither is about to happen.

It reads the fans' speed and the card's temperature at rest, puts the fans to their most
by the way the keeper is handed (orchestratorgb/devices/amdfans.py: Way.blow, with its note in the
keeper's folder), reads both every few seconds while they blow, says what the card
holds then, gives the fans back, and says how long they take to come back to where they
were. However it ends, by itself, by an error or by Ctrl-C, the fans are given back.
Nothing is read while the fans are being given back: that word takes about six seconds
(amdfans.SETTLE), and the first reading after it is of fans that are already down.

The speed and the temperature are read through AMD's older library (card_numbers.Adl:
the card's own sensors, of that instant); the fans are set through the newer one, each
time in a program of its own.
"""
import argparse
from pathlib import Path
import statistics
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))        # the repository
sys.path.insert(0, str(Path(__file__).resolve().parent))
from orchestratorgb.devices import amdfans
from orchestratorgb.engine import keeper      # noqa: E402

NEAR = 1.03                 # back where they were: within this of the speed at rest ...
STEADY = 3                  # ... for this many readings in a row


def the_sensors():
    """() -> (the fans' rpm, their percent, the card's temperature in C), of this instant."""
    import card_numbers
    adl = card_numbers.Adl()

    def read():
        got = adl.read()
        return got.get('fan rpm'), got.get('fan %'), got.get('temperature C')
    return read


def held():
    """What the card holds now, as `python -m orchestratorgb.devices.amdfans` says it: a program of its own."""
    done = subprocess.run([sys.executable, '-m', 'orchestratorgb.devices.amdfans'], cwd=str(Path(__file__).resolve().parents[2]),
                          capture_output=True, timeout=amdfans.PATIENCE)
    return (done.stdout or done.stderr).decode('utf-8', 'replace').strip().splitlines()


def main(argv=None, say=print, read=None, way=None, held=held, clock=time.perf_counter, sleep=time.sleep):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--rest', type=float, default=10.0, help='seconds of readings before anything is set')
    parser.add_argument('--blow', type=float, default=30.0, help='seconds the fans are at their most')
    parser.add_argument('--every', type=float, default=2.0, help='seconds between two readings')
    parser.add_argument('--back', type=float, default=300.0, help='the longest it waits for the fans to come back')
    args = parser.parse_args(argv)
    read = read or the_sensors()
    way = way or amdfans.Way(keeper.folder())
    began = clock()

    def readings(seconds, word, until=None):
        """A reading every --every for `seconds`, each said; the list of them. `until`: stop when it says so."""
        got, end = [], clock() + seconds
        while clock() < end:
            rpm, percent, degrees = read()
            got.append((clock() - began, rpm, percent, degrees))
            say(f'{time.strftime("%H:%M:%S")} {clock() - began:6.1f} s  {word}: {rpm} rpm, {percent} %, {degrees} C')
            if until is not None and until(got):
                break
            sleep(args.every)
        return got

    for line in held():
        say(f'before: {line}')
    at_rest = readings(args.rest, 'at rest')
    rest = statistics.median(rpm for _, rpm, _, _ in at_rest)
    blown = False
    try:
        told = clock()
        blown = True                                # from here on they may blow, whatever it says
        way.blow(True)
        say(f'{time.strftime("%H:%M:%S")} told to blow: it took {clock() - told:.2f} s')
        blowing = readings(args.blow, 'at their most')
        for line in held():
            say(f'while they blow: {line}')
        given = clock()
        way.blow(False)
        blown = False
        say(f'{time.strftime("%H:%M:%S")} given back: it took {clock() - given:.2f} s')

        def is_back(got):
            return len(got) >= STEADY and all(rpm <= rest * NEAR for _, rpm, _, _ in got[-STEADY:])
        after = readings(args.back, 'coming back', until=is_back)
        back = is_back(after)
        for line in held():
            say(f'after: {line}')
    finally:
        if blown:
            way.blow(False)
            say('given back as it ended')
    most = max(rpm for _, rpm, _, _ in blowing)
    reached = next(at for at, rpm, _, _ in blowing if rpm >= 0.98 * most) - blowing[0][0]
    say(f'at rest {rest:.0f} rpm; at their most {most} rpm, within 2 % of it {reached:.0f} s after the first reading there; '
        f'the card {at_rest[-1][3]} C at rest and {min(degrees for _, _, _, degrees in blowing)} C at the least while they blew')
    if back:
        say(f'back within {100 * (NEAR - 1):.0f} % of the speed at rest {after[-STEADY][0] - (given - began):.0f} s after the word to give '
            f'them back (the word itself takes its seconds: the first reading came {after[0][0] - (given - began):.0f} s after it)')
    else:
        say(f'NOT back after {args.back:.0f} s: {after[-1][1]} rpm, where they rested at {rest:.0f}')
    return 0 if back else 1


if __name__ == '__main__':
    sys.exit(main())
