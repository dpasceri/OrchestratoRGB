"""Time Warp on one hub's fans, by hand: what the hub takes, what it answers, and a fan held in it for a look.

    .venv\\Scripts\\python.exe tools\\windows\\warp_try.py --hub AB12 --fan 1
    .venv\\Scripts\\python.exe tools\\windows\\warp_try.py --hub AB12 --each
    .venv\\Scripts\\python.exe tools\\windows\\warp_try.py --hub AB12 --all --seconds 60 --turn 1

Time Warp is a switch in each fan: its own controller flashes its lights in step with its
blades, so they look frozen or slowly turning (docs/TIMEWARP.md). What a hub takes and
answers, and which of the fans can do it, is in docs/windows/hub.md,
"Time Warp: what the hubs take and what they answer". This asks and says; whether the blades look frozen only an
eye can say, and `--seconds` holds them for one.

What it does, in this order, and every answer of the hub's is said and kept (`--out`):

- stops the keeper, takes the one hub named, the pump first if it has one, and keeps its
  fans as the keeper would, once a second, until it ends;
- asks the hub what Time Warp it holds now;
- lights everything in one still colour (`--colour`; the keeper's unless told). The
  light of a fan in Time Warp must not change at all, so the same bytes are sent again
  and again and nothing else;
- `--fan N` (may be given more than once): puts those fans into Time Warp, asks the hub
  what it holds, holds them `--seconds`, takes them out, asks again;
- `--each`: the same for every fan of the hub that can, one after the other, two seconds
  each;
- `--all`: every fan of the hub that can, at once, for `--seconds`.

"That can" is a QX or an LX (`linkhub.WARP_KINDS`). An RX is never named: both ways were
tried on a real hub and it refused each of its RX fans, and every request with one of
them in it (docs/windows/hub.md). `--fan` with an RX's channel is refused here before
anything is sent.

`--turn` is the blades' way as the beat carries it: 0 standing still, 1 to 3 clockwise
slow to fast, -1 to -3 counterclockwise. Every fan is taken out of Time Warp before the
hub is handed back, also on Ctrl-C and on an error: the hub file sees to that. The keeper
is not started again by this: `schtasks /run /tn "rgb-hardware keeper"` does.
"""
import argparse
import contextlib
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))        # the repository
from orchestratorgb.engine import keeper
from orchestratorgb.devices import linkhub      # noqa: E402

EACH = 2.0                      # seconds a fan is held with --each


def said(reply):
    """A hub's answer in a few words, for the page: the error and the status (0 and 0 is
    yes), and the first bytes of what came with it."""
    if reply is None:
        return None
    return {'error': reply.error, 'status': reply.status, 'data': bytes(reply.data[:12]).hex(' ')}


def stamp():
    return time.strftime('%H:%M:%S')


class Kept:
    """The hub's fans, kept as the keeper keeps them while this runs: read once a second,
    set from the coolant, loud when there is none to read."""

    def __init__(self, hub, found, clock):
        self.hub, self.clock = hub, clock
        self.fans = [device.channel for device in found if device.speed and not device.pump and not device.supply]
        self.pumps = [device.channel for device in found if device.pump]
        self.curve = keeper.COOLER_CURVE if self.pumps else keeper.CASE_CURVE
        self.sent, self.rpm, self.coolant, self.next = None, {}, None, 0.0

    def keep(self):
        now = self.clock()
        if now < self.next:
            return
        self.next = now + 1.0
        degrees, self.rpm = self.hub.table(linkhub.TEMPERATURES), self.hub.table(linkhub.SPEEDS)
        self.coolant = degrees.get(self.pumps[0]) if self.pumps else None
        wanted = round(keeper.at(self.curve, self.coolant)) if self.coolant is not None else max(keeper.LOUD, self.sent or 0)
        if self.fans and (self.sent is None or abs(wanted - self.sent) >= keeper.STEP):
            self.hub.set_speeds(dict.fromkeys(self.fans, wanted))
            self.sent = wanted


def main(argv=None, find=linkhub.hubs, open_door=linkhub.door, say=print, stop_keeper=True, listen=2.0, sleep=time.sleep,
         clock=time.monotonic):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--hub', required=True, help="the start of the hub's serial: one hub at a time")
    parser.add_argument('--fan', type=int, action='append', help='a channel to put into Time Warp; may be given more than once')
    parser.add_argument('--each', action='store_true', help=f'every fan of the hub that can, one after the other, {EACH:g} s each')
    parser.add_argument('--all', action='store_true', help='every fan of the hub that can, at once')
    parser.add_argument('--turn', type=int, default=0, choices=range(-3, 4), metavar='-3..3',
                        help="the blades' way: 0 standing still, 1 to 3 clockwise slow to fast, -1 to -3 counterclockwise")
    parser.add_argument('--seconds', type=float, default=5.0, help='how long --fan and --all hold the fans in it')
    parser.add_argument('--colour', help='the still colour as r,g,b; the keeper\'s unless told')
    parser.add_argument('--out', help='keep what the hub answered in this JSON file')
    args = parser.parse_args(argv)
    if not (args.fan or args.each or args.all):
        parser.error('say what to try: --fan N, --each or --all')
    colour = tuple(int(part) for part in args.colour.split(',')) if args.colour else keeper.Keeper().colour()
    if len(colour) != 3 or not all(0 <= part <= 255 for part in colour):
        parser.error('--colour is three numbers from 0 to 255, as r,g,b')
    setting = keeper.turned(args.turn)
    serial = linkhub.pick(find(), args.hub)
    results = {'began': time.strftime('%Y-%m-%d %H:%M:%S'), 'hub': linkhub.short(serial), 'the colour': list(colour),
               'the setting': list(setting), 'changes': []}

    def ended(code):
        results['ended'] = time.strftime('%Y-%m-%d %H:%M:%S')
        if args.out:
            Path(args.out).write_text(json.dumps(results, indent=1), encoding='utf-8')
        return code

    if stop_keeper:
        say(f'{stamp()} stopping the keeper, if it runs ...')
        stopped = keeper.main(['--stop']) if stop_keeper is True else stop_keeper()
        say(f'{stamp()} the keeper ' + ('was running and stopped' if stopped == 0 else 'was not running'))
    failed = 0
    try:
        with linkhub.Hub(open_door(serial), pump=linkhub.PUMP_USUAL, listen=listen, sleep=sleep) as hub:
            found = hub.start()
            kept = Kept(hub, found, clock)
            kept.keep()
            every = [device for device in found if device.role == 'fan']
            fans = [device for device in every if device.warps]         # the ones a hub applies it for: never an RX
            names = {device.channel: device.name for device in every}
            results['fans'] = {device.channel: {'name': device.name, 'kind': device.kind, 'lights': device.lights, 'can': device.warps}
                               for device in every}
            say(f'{stamp()} taken: {linkhub.short(serial)}, fans on ' + ', '.join(f'{device.channel} ({device.name.split()[-2]})' for device in every)
                + f'; kept at {kept.sent} %' + (f', the pump at {linkhub.PUMP_USUAL} %' if kept.pumps else ''))
            wrong = [channel for channel in args.fan or () if channel not in names]
            if wrong:
                say(f'no fan on channel {wrong[0]} of this hub. Nothing was changed.')
                return ended(2)
            unable = [channel for channel in args.fan or () if channel not in {device.channel for device in fans}]
            if unable:
                say(f'channel {unable[0]} is an {names[unable[0]]}: that fan cannot do Time Warp and the hub refuses it. '
                    'Nothing was changed.')
                return ended(2)

            def asked(when):
                first, _ = hub.read(linkhub.WARP)
                holds = linkhub.warps(first)
                results[f'the hub holds, {when}'] = {'answer': said(first), 'fans': None if holds is None else {channel: list(value) for channel, value in holds.items()}}
                say(f'{stamp()} the hub holds, {when}: ' + ('it does not say: ' + str(said(first)) if holds is None else
                                                             'no fan in Time Warp' if not holds else
                                                             ', '.join(f'{channel}: {list(value)}' for channel, value in sorted(holds.items()))))
                return holds

            def still(seconds):
                """Hold what is there: the fans kept, and the same colour sent again."""
                end = clock() + seconds
                while True:
                    kept.keep()
                    hub.paint(colour)
                    if clock() >= end:
                        return
                    sleep(min(0.25, max(0.0, end - clock())))

            def change(wanted, why):
                began = clock()
                taken = hub.set_warp(wanted)
                took = 1000 * (clock() - began)
                answers = {which: said(reply) for which, reply in hub.warp_said.items()}
                results['changes'].append({'why': why, 'fans': sorted(wanted), 'taken': taken, 'ms': round(took, 1), 'answers': answers})
                say(f'{stamp()} {why}: ' + ('the hub took it' if taken else 'THE HUB DID NOT TAKE IT') + f' in {took:.0f} ms; '
                    + '; '.join(f'{which} {answer}' for which, answer in answers.items()))
                return taken

            try:
                asked('before anything')
                still(0.5)                                      # the still colour first: a fan goes into Time Warp under light that stands
                if args.fan:
                    change({channel: setting for channel in args.fan}, f'channel {", ".join(map(str, args.fan))} into Time Warp {list(setting)}')
                    asked('with it in')
                    still(args.seconds)
                    change(dict.fromkeys(args.fan), 'out again')
                    asked('with it out')
                if args.each:
                    results['each'] = {}
                    for device in fans:
                        taken = change({device.channel: setting}, f'channel {device.channel} ({device.name}) into Time Warp')
                        holds = asked(f'with channel {device.channel} in')
                        still(EACH)
                        out = change({device.channel: None}, f'channel {device.channel} out again')
                        results['each'][device.channel] = {'name': device.name, 'taken': taken, 'listed': bool(holds) and device.channel in holds,
                                                           'taken out': out}
                    asked('after each')
                if args.all:
                    change({device.channel: setting for device in fans}, f'all {len(fans)} fans into Time Warp {list(setting)}')
                    asked('with all in')
                    still(args.seconds)
                    change({device.channel: None for device in fans}, f'all {len(fans)} out again')
                    asked('with all out')
            except KeyboardInterrupt:
                say(f'{stamp()} stopped by hand')
                failed = 130
            results['the fans were kept at percent'] = kept.sent
    except linkhub.Busy as error:
        say(f'left alone: {error}')
        return ended(3)
    say(f'{stamp()} every fan out of Time Warp and the hub handed back. The keeper is not running: '
        'schtasks /run /tn "rgb-hardware keeper" starts it again')
    return ended(failed)


if __name__ == '__main__':
    raise SystemExit(main())
