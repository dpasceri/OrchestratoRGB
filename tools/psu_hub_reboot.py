#!/usr/bin/env python3
"""Restart the HX1500i SHIFT's built-in LINK hub chip without restarting the PC.

A test for the PSU sensor dropout (docs/psu-telemetry/README.md): does a restart
of the hub chip bring the PSU's own sensors back? Run it with sudo while the
dropout is live. It pauses the app, which holds the hub, saves the hub's own log,
sends Corsair's Bragi DeviceControl/RebootDevice (0x1c 0x01, from iCUE 5.49.34
BragiProtocols) to the hub's own route 0, waits for the hub to come back on USB,
starts the app again and reports the meter. Nothing is flashed and nothing is
sent to the PSU's route. `--check` only finds the hub, without root.

It has not been run in this form, which pauses the app that holds the hub and asks
the app what it holds.

The hub is the one LINK hub on USB, found by its USB ids, and the app is that of
whoever ran sudo: no serial, user or home folder is written here.
"""
import json
import os
from pathlib import Path
import pwd
import select
import signal
import subprocess
import sys
import time
import urllib.request

STATE_API = 'http://127.0.0.1:27600/v1/state'          # the app's word on the hub it holds: `observed`, `hub`
PSU_API = 'http://127.0.0.1:27600/v1/psu'
LOG_FILE = 0x27                     # the hub's own text log
REBOOT = bytes([0x1c, 0x01])        # DeviceControl, RebootDevice
# Whose app it is: whoever ran sudo, or with --check whoever runs this.
OWNER = pwd.getpwnam(os.environ.get('SUDO_USER') or pwd.getpwuid(os.getuid()).pw_name)
EVIDENCE = Path(OWNER.pw_dir) / '.local/state/rgb'
USER_ENV = ['/usr/sbin/runuser', '-u', OWNER.pw_name, '--', '/usr/bin/env',
            f'XDG_RUNTIME_DIR=/run/user/{OWNER.pw_uid}',
            f'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{OWNER.pw_uid}/bus']


def usb_hub():
    """(USB device number, serial) of the one LINK hub on USB, or (None, None) when there is
    none or more than one. The number changes when the hub re-enumerates."""
    found = []
    for usb in Path('/sys/bus/usb/devices').iterdir():
        try:
            if ((usb / 'idVendor').read_text().strip(), (usb / 'idProduct').read_text().strip()) == ('1b1c', '0c3f'):
                found.append(((usb / 'devnum').read_text().strip(), (usb / 'serial').read_text().strip()))
        except OSError:
            pass
    return found[0] if len(found) == 1 else (None, None)


def usb_devnum():
    return usb_hub()[0]


def control_paths():
    paths = []
    for uevent in Path('/sys/class/hidraw').glob('*/device/uevent'):
        try:
            info = uevent.read_text()
        except OSError:
            continue
        if '00001B1C:00000C3F' in info and '/input0' in info:
            paths.append('/dev/' + uevent.parent.parent.name)
    return paths


def fetch(url):
    try:
        return json.load(urllib.request.urlopen(url, timeout=3))
    except (OSError, ValueError):
        return None


def app(action):
    subprocess.run([*USER_ENV, 'systemctl', '--user', action, 'rgb-app'], check=False, timeout=60)


def xfer(fd, route, cmd, wait=0.6):
    """Send one command and return the hub's reply to it, or None."""
    while select.select([fd], [], [], 0)[0]:
        os.read(fd, 512)
    report = bytearray(513)
    report[1:3] = bytes([route, 1])
    report[3:3 + len(cmd)] = cmd
    os.write(fd, report)
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        if not select.select([fd], [], [], max(0, deadline - time.monotonic()))[0]:
            break
        reply = os.read(fd, 512)
        if len(reply) >= 4 and reply[0] == route and reply[2] == cmd[0]:
            return reply
    return None


def read_hub_log(fd):
    unbind = bytes([5, 1, 1, LOG_FILE])
    chunks = []
    xfer(fd, 0, unbind)
    try:
        opened = xfer(fd, 0, bytes([13, 1, LOG_FILE]))
        if not opened or opened[1] or opened[3]:
            return chunks
        previous = None
        for _ in range(64):
            chunk = xfer(fd, 0, bytes([8, 1, LOG_FILE]))
            if not chunk or chunk[1] or chunk[3] or not any(chunk[4:]) or chunk == previous:
                break
            chunks.append(chunk)
            previous = chunk
    finally:
        xfer(fd, 0, unbind)
    return chunks


def main():
    check_only = sys.argv[1:] == ['--check']
    if not check_only and os.geteuid() != 0:
        raise SystemExit("Run it with sudo: it pauses the app and opens the hub's own node.")
    if not check_only and not OWNER.pw_uid:
        raise SystemExit('Run it with sudo from the account the app runs under, not as root itself.')
    paths, (devnum, serial) = control_paths(), usb_hub()
    if len(paths) != 1 or devnum is None:
        raise SystemExit('Expected exactly one LINK hub on USB')
    hub = ((fetch(STATE_API) or {}).get('observed') or {}).get('hub') or {}
    if (hub.get('device') or {}).get('firmware') != '4.1.656':
        raise SystemExit('The app must be running and hold the hub on firmware 4.1.656')
    before = fetch(PSU_API)
    print('Hub found at', paths[0], '- meter now:', (before or {}).get('status'), flush=True)
    if check_only:
        return

    stamp = time.strftime('%Y%m%d-%H%M%S')
    record = {'started_unix': time.time(),
              'boot_id': Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
              'psu_before': before, 'psu_device_before': hub['device'].get('devices', {}).get('25')}
    # Brings the app back even if this script is killed part way.
    watchdog = subprocess.Popen([sys.executable, '-c',
        'import subprocess, time; time.sleep(150); '
        f"subprocess.run({USER_ENV + ['systemctl', '--user', 'start', 'rgb-app']!r})"],
        start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def interrupted(signum, frame):
        raise KeyboardInterrupt(f'signal {signum}')

    signal.signal(signal.SIGTERM, interrupted)
    fd = None
    try:
        print('Pausing the app (fans and lights hold for about a minute)...', flush=True)
        app('stop')
        time.sleep(1)
        fd = os.open(paths[0], os.O_RDWR | os.O_NONBLOCK)
        log = read_hub_log(fd)
        record['hub_log'] = [chunk.hex() for chunk in log]
        text = ''.join(chr(c) for chunk in log for c in chunk[4:] if c == 10 or 32 <= c < 127)
        print(f'Saved the hub log ({len(log)} pieces).', flush=True)
        reply = xfer(fd, 0, REBOOT, wait=2)
        record['reboot_reply'] = reply.hex() if reply else None
        os.close(fd)
        fd = None
        if reply and (reply[1] or reply[3]):
            print('The hub refused the restart command:', reply[:8].hex(), flush=True)
            record['hub_restarted'] = False
        else:
            print('Restart sent; waiting for the hub to come back...', flush=True)
            gone = back = False
            deadline = time.monotonic() + 45
            while time.monotonic() < deadline:
                current = usb_devnum()
                gone = gone or current != devnum
                if gone and current not in (None, devnum) and len(control_paths()) == 1:
                    back = True
                    break
                time.sleep(0.2)
            record['hub_restarted'] = back
            print('The hub restarted.' if back else
                  'The hub left USB and has not come back yet.' if gone else
                  'The hub did not drop off USB, so it did not restart.', flush=True)
            time.sleep(2)
    finally:
        if fd is not None:
            os.close(fd)
        app('start')
        watchdog.terminate()
        print('The app is running again.', flush=True)

    after = None
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        after = fetch(PSU_API)
        if after and after.get('status') == 'ok':
            break
        time.sleep(2)
    hub_after = ((fetch(STATE_API) or {}).get('observed') or {}).get('hub') or {}
    record.update(psu_after=after, finished_unix=time.time(),
                  psu_listed_after='25' in (hub_after.get('device') or {}).get('devices', {}))
    out = EVIDENCE / f'psu-hub-reboot-{stamp}.json'
    out.write_text(json.dumps(record, indent=2) + '\n')
    out.with_suffix('.log.txt').write_text(text)
    for path in (out, out.with_suffix('.log.txt')):
        os.chown(path, OWNER.pw_uid, OWNER.pw_gid)
    print('Evidence:', out, flush=True)
    if after and after.get('status') == 'ok':
        print(f"\nThe meter is BACK: {after['output_watts']} W. A hub restart clears the dropout.")
    else:
        print('\nThe meter is still out:', (after or {}).get('reason'))


if __name__ == '__main__':
    main()
