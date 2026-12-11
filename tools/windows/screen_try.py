"""Our own pictures on the cooler's round screen, for the owner to look at (docs/windows/screen.md, "Our pictures, tried").

    .venv\\Scripts\\python.exe tools\\windows\\screen_try.py
    .venv\\Scripts\\python.exe tools\\windows\\screen_try.py --seconds 8 --turn 20 --stay

It shows three stills, one in each theme's colours with its name on it, each for
--seconds; then a light going round and round for --turn seconds, as fast as the screen
takes pictures, and says how many a second that was. Then it lets the screen go, and the
screen should show its own picture again (the liquid's temperature); with --stay the last
picture is left standing instead. The pictures are the files in tools/windows/screen-proof,
drawn by tools/make_screen_proof.py. How the screen is spoken to is in
orchestratorgb/devices/coolerscreen.py. Nothing else is touched: not the hubs, not the keeper.
"""
import argparse
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))        # the repository
from orchestratorgb.devices import coolerscreen      # noqa: E402

PICTURES = Path(__file__).with_name('screen-proof')


def main(argv=None, say=print, open_screen=coolerscreen.Screen, wait=time.sleep, clock=time.perf_counter):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--seconds', type=float, default=6.0, help='how long each still stands')
    parser.add_argument('--turn', type=float, default=15.0, help='how long the light goes round')
    parser.add_argument('--stay', action='store_true', help='leave our last picture on the screen')
    args = parser.parse_args(argv)
    stills = sorted(PICTURES.glob('still-*.jpg'))
    turn = [path.read_bytes() for path in sorted(PICTURES.glob('turn-*.jpg'))]
    screen = open_screen()
    try:
        say('the screen is open')
        for path in stills:
            began = clock()
            reports = screen.show(path.read_bytes())
            say(f'{path.name}: sent in {reports} reports, {(clock() - began) * 1000:.0f} ms')
            wait(args.seconds)
        shown, began = 0, clock()
        while turn and clock() - began < args.turn:
            screen.show(turn[shown % len(turn)])
            shown += 1
        if shown:
            say(f'the light went round: {shown} pictures in {clock() - began:.1f} s, {shown / (clock() - began):.1f} a second')
    finally:
        screen.close(ours_stays=args.stay)
        say('our last picture is left standing' if args.stay else 'the screen is let go: it should show its own picture again')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
