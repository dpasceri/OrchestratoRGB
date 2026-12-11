"""The graphics card's lights set from our own code, for the owner to look at (docs/windows/card.md, "Its lights, tried").

    .venv\\Scripts\\python.exe tools\\windows\\card_lights_try.py
    .venv\\Scripts\\python.exe tools\\windows\\card_lights_try.py --zones 5 --seconds 5 --leave 255,255,255

It asks the card's light controller whether it is there (at the two addresses it is known
to be at on this model, and no other), then: every lit part red, then green, then blue,
each for --seconds; then each part alone in white with the others dark, so the owner can
say which part of the card is which; then colours going round for ten seconds, to see how
many changes a second the card takes. It ends on --leave (white unless said).

It never tells the card to keep anything: the colour the owner saved in the card's own
memory is not written over, and should be back at the card's next power-on (not seen yet).
How the card is spoken to is in orchestratorgb/devices/cardlights.py.
"""
import argparse
import colorsys
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))        # the repository
from orchestratorgb.devices import cardlights      # noqa: E402


def main(argv=None, say=print, open_line=cardlights.Line, wait=time.sleep, clock=time.perf_counter):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--zones', type=int, default=cardlights.ZONES, help='how many lit parts to set (the card has 5: say --zones 5)')
    parser.add_argument('--seconds', type=float, default=4.0, help='how long each colour stands')
    parser.add_argument('--leave', default='255,255,255', help='the colour it ends on, as r,g,b')
    args = parser.parse_args(argv)
    leave = tuple(int(part) for part in args.leave.split(','))
    lights = cardlights.Lights(open_line(), zones=args.zones)
    say(f"the card's light controller answers at 0x{lights.address:02X}; {args.zones} lit parts are set")
    for name, colour in (('red', (255, 0, 0)), ('green', (0, 255, 0)), ('blue', (0, 0, 255))):
        lights.set(colour)
        say(f'every part {name}')
        wait(args.seconds)
    for zone in range(args.zones):
        lights.set([(255, 255, 255) if other == zone else (0, 0, 0) for other in range(args.zones)])
        say(f'part {zone + 1} alone in white, the others dark')
        wait(args.seconds)
    changes, began = 0, clock()
    while clock() - began < 10.0:
        r, g, b = colorsys.hsv_to_rgb((clock() - began) / 5.0 % 1.0, 1.0, 1.0)
        lights.set((int(r * 255), int(g * 255), int(b * 255)))
        changes += 1
    say(f'colours went round: {changes} changes in {clock() - began:.1f} s, {changes / (clock() - began):.1f} a second')
    lights.set(leave)
    say(f'left on {leave}; nothing was saved into the card')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
