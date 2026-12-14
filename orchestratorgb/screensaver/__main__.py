"""python3 -m orchestratorgb.screensaver <show | shots | strip | bench | cards> ..."""
import argparse
import sys

from .engine import NAMES, PREVIEW_HEADROOM


def main(argv=None):
    parser = argparse.ArgumentParser(prog='python3 -m orchestratorgb.screensaver', description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)

    show = commands.add_parser('show', help='run full screen on the monitor (Esc ends it)')
    show.add_argument('--scene', help=f"show this scene; without it, follow the lights' theme {NAMES}")
    show.add_argument('--seconds', type=float, help='end by itself after this long')
    show.add_argument('--sdr', action='store_true', help='plain 8-bit picture even on an HDR desktop')
    show.add_argument('--headroom', type=float, help='how many times white the brightest light is '
                      '(default: what the monitor reports, about 3)')
    show.add_argument('--report', type=float, default=60.0, help='seconds between frame-rate lines (0 = none)')
    show.add_argument('--hold', action='store_true', help="hold the keyboard and the pointer: the desktop's "
                      "shortcuts and Esc do nothing while the picture has the keyboard, and the mouse moves "
                      "nothing (the deck's key passes this; the desktop asks once, Allow or Deny, and Super+Esc "
                      "always gives both back)")
    show.add_argument('--compare', action='store_true', help='beside each scene build its reworked version '
                      '(themes/<name>/screensaver_next) when there is one: key 1 shows it as it runs, key 2 reworked')

    def offscreen(name, text):
        sub = commands.add_parser(name, help=text)
        sub.add_argument('scene')
        sub.add_argument('--size', default='2560x1080', help="picture size, or 'full' for 5120x2160")
        sub.add_argument('--card', default='auto', help="'auto' (the monitor's card, waiting while the screen saver shows), "
                         "'screen', 'spare', a PCI address or a render node")
        sub.add_argument('--headroom', type=float, default=PREVIEW_HEADROOM)
        sub.add_argument('--seed', type=int, default=1)
        sub.add_argument('--set', default='', help="the scene's named switches, other than as it runs: name=value,name=value "
                         "(a name the scene does not read is refused)")
        sub.add_argument('--showing', type=float, help="start as a showing on the monitor that was given this moment "
                         "(seconds, show.moment); without it, the scene's one fixed start")
        sub.add_argument('--show', type=float, help="the show time as the scene starts, in seconds on the lights' clock: "
                         "each frame's is that plus the scene's own time (engine.Frame.show); without it, the scene's own time")
        return sub

    def pictures(sub):
        sub.add_argument('--out', default='.', help='folder for the PNG files')
        sub.add_argument('--crop', help='X,Y,W,H in picture pixels from the top left: saved 1:1, not shrunk')
        sub.add_argument('--fit', type=int, default=1920, help='widest a saved picture may be (bigger ones are shrunk)')
        sub.add_argument('--step-hz', type=float, default=165.0, help='frames per second the scene is stepped at')

    shots = offscreen('shots', 'stills at given seconds')
    shots.add_argument('--at', required=True, help='seconds, comma separated: 2,10,30')
    shots.add_argument('--view', default='sdr', help="sdr (default), zones, clip; several: sdr,zones")
    shots.add_argument('--keep-full', action='store_true', help='save at full size instead of shrinking to --fit')
    pictures(shots)

    strip = offscreen('strip', 'consecutive frames and a long exposure, to judge motion')
    strip.add_argument('--at', type=float, required=True, help='second the strip starts at')
    strip.add_argument('--frames', type=int, default=6)
    strip.add_argument('--every', type=int, default=4, help='keep every N-th frame (4 = 24 ms apart)')
    pictures(strip)

    bench = offscreen('bench', 'milliseconds per frame at the monitor size')
    bench.set_defaults(size='full')
    bench.add_argument('--seconds', type=float, default=4.0)
    bench.add_argument('--warm', type=float, default=3.0, help='seconds of scene time before measuring')

    commands.add_parser('cards', help='list the graphics cards')
    args = parser.parse_args(argv)

    if args.command == 'show':
        from .show import show as run
        return run(args)
    if args.command == 'cards':
        from .gl import cards
        for node, pci, screen in cards():
            print(node, pci, 'drives a monitor' if screen else 'spare')
        return 0
    from . import tools
    try:
        result = getattr(tools, args.command)(args)
    except tools.NotASwitch as why:                     # said plainly, before a frame is stepped or timed
        print(f"{parser.prog} {args.command}: {why}", file=sys.stderr)
        return 2
    return 0 if result in (None, True) else 1


if __name__ == '__main__':
    sys.exit(main())
