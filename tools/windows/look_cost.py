"""What a theme's look costs in Python on the PC it is run on, away from the hubs (docs/windows/keeper.md, "What a look costs in Python").

    .venv\\Scripts\\python.exe tools\\windows\\look_cost.py
    .venv\\Scripts\\python.exe tools\\windows\\look_cost.py --calls 2000 --folder FOLDER

For each theme that may have a look (rig.THEMES) it makes this machine's looks as the
keeper does (rig.Machine on rig.lights_of, from what the keeper found and this machine's
map) and times `row(theme, t)`: for the whole machine, for each hub's devices alone and
for the graphics card alone, the show time moving on a thirtieth of a second a call. It
says the middle of the calls, and the plain picture's beside it. Nothing is sent
anywhere: it reads two files (found.json, the map) and works numbers out.
"""
import argparse
import json
from pathlib import Path
import statistics
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))        # the repository
from orchestratorgb.link import follow
from orchestratorgb.engine import keeper
from orchestratorgb.themes import rig
from orchestratorgb.map import machine      # noqa: E402


def timed(call, calls, start=27_600_000.0):
    """(the middle, the slowest twentieth's edge, the slowest) of `calls` calls of call(t), in ms."""
    took = []
    for number in range(calls):
        t = start + number / 30.0
        began = time.perf_counter_ns()
        call(t)
        took.append((time.perf_counter_ns() - began) / 1e6)
    took.sort()
    return statistics.median(took), took[int(0.95 * len(took))], took[-1]


def main(argv=None, say=print):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--calls', type=int, default=2000)
    parser.add_argument('--folder', help="the keeper's folder, if not its usual one")
    args = parser.parse_args(argv)
    folder = Path(args.folder) if args.folder else keeper.folder()
    found = json.loads((folder / 'found.json').read_text(encoding='utf-8'))
    groups = [(hub['hub'], [(device['name'], device['kind'], device['lights']) for device in hub['devices'] if device['lights']])
              for hub in found['hubs']]
    held = machine.read(args.folder)
    lights = rig.lights_of([device for _, row in groups for device in row], held)
    placed = sum(1 for light in lights if light.at is not None)
    say(f'{len(lights)} lights of {sum(len(row) for _, row in groups)} devices, {placed} of them with a place in the map '
        f'(found at {found.get("found at")}); the middle of {args.calls} calls, in ms (then the slowest twentieth, and the slowest)')
    looks = rig.Machine(lights)
    for theme in rig.THEMES:
        has = looks.look(theme) is not None
        say(f'{theme}: ' + ('its own look' if has else f'NO LOOK, the plain picture ({looks.faults.get(theme, "it has none")})'))
        parts = [('the whole machine', None, len(lights))] + [
            (f'{name} alone', frozenset(device for device, _, _ in row), sum(count for _, _, count in row)) for name, row in groups]
        for name, devices, count in parts:
            middle, high, most = timed(lambda t: looks.row(theme, t, devices), args.calls)
            plain = timed(lambda t: follow.plain(theme, t, count), args.calls)[0]
            say(f'   {name} ({count} lights): {middle:.3f} ({high:.3f}, {most:.3f}); the plain picture {plain:.3f}')
    if looks.faults:
        say(f'faults: {looks.faults}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
