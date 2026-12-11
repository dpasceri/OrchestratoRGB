"""Drive the hubs ourselves for a while, so that ours can be measured as iCUE was.

    .venv\\Scripts\\python.exe tools\\windows\\hub_drive.py --seconds 300 --rate 60 --fans 34CD=20,AB12=45

Every hub named (or every hub plugged in) is taken with the hub file
(`orchestratorgb/devices/linkhub.py`), given a moving test picture at `--rate` frames a second,
asked for its speeds and temperatures once a second as iCUE asks, and handed
back at the end, also on Ctrl-C. The pump gets `--pump` percent, the fans what
`--fans` says, or stay as the hub had them.

The picture is not a theme: a wheel of colours going round each hub's lights,
worked out from the time and a light's place in the frame alone, the same on
every hub at the same instant.

While it runs, the same two tools that measured iCUE measure this:
`tools/windows/hub_listen.py` hears what the hubs answer, and
`tools/windows/program-load.ps1 -Match python` weighs the program.
"""
import argparse
import colorsys
from pathlib import Path
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))        # the repository, for the hub file
from orchestratorgb.devices import linkhub      # noqa: E402

WHEEL = [bytes(int(round(255 * part)) for part in colorsys.hsv_to_rgb(step / 360, 1.0, 1.0)) for step in range(360)]
TURN = 5.0                      # seconds for the wheel to go once round


def picture(count, seconds):
    """`count` lights at `seconds`: the wheel spread once over the lights, turning."""
    turned = seconds / TURN
    return b''.join(WHEEL[int(360 * (light / count + turned)) % 360] for light in range(count))


def fans_wanted(text, serial):
    """--fans as one number for every hub, or START=PERCENT pairs with commas between."""
    if not text:
        return None
    if '=' not in text:
        return float(text)
    for pair in text.split(','):
        start, percent = pair.split('=')
        if serial.upper().startswith(start.strip().upper()):
            return float(percent)
    return None


class Driven:
    def __init__(self, serial):
        self.serial = serial
        self.sent = self.taken = 0
        self.readings = []              # (seconds, rpm by channel, temperatures by channel)
        self.said = []
        self.error = None

    def drive(self, args, together, stop, clock):
        try:
            with linkhub.Hub(linkhub.door(self.serial), pump=args.pump) as hub:
                found = hub.start()
                count = linkhub.lights(found)
                percent = fans_wanted(args.fans, self.serial)
                if percent is not None:
                    fans = [device.channel for device in found if device.speed and not device.pump and not device.supply]
                    self.said.append(f'speeds set: {hub.set_speeds(dict.fromkeys(fans, percent))}')
                elif any(device.pump for device in found):
                    self.said.append(f'pump set: {linkhub.speeds(found, {}, args.pump)}')
                together.wait(30)                       # every hub begins its picture at the same instant
                began, frames, next_tables = clock['began'], 0, 0.0
                while not stop.is_set():
                    now = time.monotonic() - began
                    if now >= args.seconds:
                        break
                    self.taken += hub.show(picture(count, now))
                    self.sent += 1
                    frames += 1
                    if now >= next_tables:
                        next_tables += 1.0
                        self.readings.append((now, hub.table(linkhub.SPEEDS), hub.table(linkhub.TEMPERATURES)))
                    if args.rate:
                        wait = frames / args.rate - (time.monotonic() - began)
                        if wait > 0:
                            time.sleep(wait)
                self.lasted = time.monotonic() - began
        except Exception as error:      # said at the end; the hub has been handed back by then
            self.error = error
            together.abort()


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--hub', action='append', help="the start of a hub's serial; may be given more than once")
    parser.add_argument('--seconds', type=float, default=60)
    parser.add_argument('--rate', type=float, default=60, help='frames a second; 0 is as fast as the hub takes them')
    parser.add_argument('--pump', type=float, default=linkhub.PUMP_USUAL)
    parser.add_argument('--fans', default='', help='percent for every fan, or START=PERCENT,START=PERCENT by hub')
    args = parser.parse_args()

    found = linkhub.hubs()
    serials = [linkhub.pick(found, start) for start in args.hub] if args.hub else sorted(found)
    if not serials:
        print('No hub is plugged in.')
        return 1
    hubs = [Driven(serial) for serial in serials]
    clock, stop = {}, threading.Event()
    together = threading.Barrier(len(hubs), action=lambda: clock.update(began=time.monotonic()))
    threads = [threading.Thread(target=hub.drive, args=(args, together, stop, clock)) for hub in hubs]
    print(f'{time.strftime("%H:%M:%S")} driving {len(hubs)} hub(s) for {args.seconds:g} s at '
          + (f'{args.rate:g} frames a second' if args.rate else "the hub's own pace"), flush=True)
    for thread in threads:
        thread.start()
    try:
        while any(thread.is_alive() for thread in threads):
            time.sleep(0.2)
    except KeyboardInterrupt:
        stop.set()
    for thread in threads:
        thread.join()
    failed = 0
    for hub in hubs:
        print(f'=== hub {linkhub.short(hub.serial)} ===')
        for line in hub.said:
            print('  ', line)
        if hub.error:
            print(f'   stopped: {hub.error!r}')
            failed = 2
        if hub.sent:
            lasted = getattr(hub, 'lasted', args.seconds)
            print(f'   {hub.sent} frames sent in {lasted:.1f} s; the hub acknowledged {hub.taken}: {hub.taken / lasted:.1f} a second')
        if hub.readings:
            _, rpm, degrees = hub.readings[-1]
            print('   speeds at the end:', {channel: value for channel, value in rpm.items() if value is not None})
            print('   temperatures at the end:', {channel: value for channel, value in degrees.items() if value is not None})
    print(f'{time.strftime("%H:%M:%S")} every hub handed back')
    return failed


if __name__ == '__main__':
    raise SystemExit(main())
