"""This PC's devices as a list for a person: what each is, where it sits if that is known, and its colour in the "all" test picture.

    .venv\\Scripts\\python.exe tools\\windows\\devices.py
    .venv\\Scripts\\python.exe tools\\windows\\devices.py --markdown

No hub is touched and nothing is changed: it reads two files in this machine's own
folder. What is plugged in is what the keeper found the last time it took the hubs
(found.json, `orchestratorgb/engine/keeper.py`); where a device sits is this machine's map
(`orchestratorgb/map/machine.py`), which holds only what someone saw.

The list is what a photograph of the "all" picture is read against
(`python -m orchestratorgb.map.machine test all`). In that picture every device has a colour no other
has, at two fifths of its brightness; its first light is white and its second a dim
white, so the photograph also says how the device is turned. The colour's word here is
only a help for the eye: two neighbours in the list can look alike in a photograph, and
the numbers are what the keeper sends.
"""
import argparse
import colorsys
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))        # the repository
from orchestratorgb.engine import keeper
from orchestratorgb.map import kinds, machine      # noqa: E402

# Sixteen words round the colour wheel, a sixteenth of a turn apart, from red.
WORDS = ('red', 'orange', 'amber', 'yellow', 'lime', 'green', 'spring green', 'turquoise', 'cyan', 'sky blue', 'blue',
         'indigo', 'violet', 'purple', 'magenta', 'rose')


def word(colour):
    """A colour in a word: the nearest of sixteen round the wheel."""
    hue = colorsys.rgb_to_hsv(*(part / 255 for part in colour))[0]
    return WORDS[int(hue * len(WORDS) + 0.5) % len(WORDS)]


def listed(found, held):
    """The rows of the list: for every device the keeper found, in the hubs' order,
    {'name', 'the hub says', 'kind', 'lights', 'place', 'colour', 'word'}. `found`: what
    found.json holds; `held`: this machine's map (machine.read)."""
    everyone = [device['name'] for hub in found['hubs'] for device in hub['devices'] if device['lights']]
    rows = []
    for hub in found['hubs']:
        for device in hub['devices']:
            entry = held['devices'].get(device['name'])
            colour = machine.colour_of(device['name'], everyone) if device['lights'] else None
            rows.append({'name': device['name'], 'the hub says': device['the hub says'], 'kind': device['kind'], 'lights': device['lights'],
                         'place': None if entry is None else
                         f"{entry['place']}{' (inner)' if entry['layer'] == 'inner' else ''}, facing {entry['facing']}, first light at {entry['turn']} degrees",
                         'colour': colour, 'word': None if colour is None else word(colour)})
    return rows


def main(argv=None, say=print):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--folder', help="this machine's own folder, when it is not the usual one")
    parser.add_argument('--markdown', action='store_true', help='as a table for a page')
    args = parser.parse_args(argv)
    path = Path(args.folder or keeper.folder()) / 'found.json'
    try:
        found = json.loads(path.read_text(encoding='utf-8'))
        held = machine.read(args.folder)
        rows = listed(found, held)
    except FileNotFoundError:
        say(f'{path} is not there: the keeper writes it each time it takes the hubs. Has it run on this PC yet?')
        return 2
    except (OSError, ValueError, KeyError, TypeError) as error:
        say(f'the list cannot be made: {error}')
        return 2
    lit = sum(1 for row in rows if row['lights'])
    head = ('Device', 'The hub says', 'Kind', 'Lights', 'Where it sits', 'Its colour in "all"')
    table = [(row['name'], row['the hub says'], row['kind'] + ('' if row['kind'] == 'other' or kinds.KINDS[row['kind']].sure else ' (its rings not seen yet)'),
              str(row['lights']), row['place'] or 'not known yet',
              f"{row['word']} ({','.join(map(str, row['colour']))})" if row['colour'] else 'no lights')
             for row in rows]
    if args.markdown:
        say('| ' + ' | '.join(head) + ' |')
        say('| ' + ' | '.join('---' for _ in head) + ' |')
        for line in table:
            say('| ' + ' | '.join(line) + ' |')
    else:
        say(f"As the keeper found it at {found.get('found at', 'a time it did not write down')}: {len(rows)} devices, {lit} with lights, "
            f"{sum(row['lights'] for row in rows)} lights. The case: {held['case'] or 'not said yet'}.")
        widths = [max(len(head[at]), *(len(line[at]) for line in table)) for at in range(len(head))]
        for line in (head, *table):
            say('  '.join(cell.ljust(width) for cell, width in zip(line, widths)).rstrip())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
