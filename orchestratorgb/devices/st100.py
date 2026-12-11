"""Direct hidraw driver for the Corsair ST100 RGB headset stand's LED driver (1b1c:0a34).

The app writes the stand itself. The packets: 07 04 02 software mode, 07 04 01
back to the stand's own lighting, 07 22 14 00 + 9 x RGB colors. On a PC where a
hub service runs, that program is to leave the product alone (off in its
supported-devices list, its config.json "exclude", docs/HARDWARE.md). One that
still has the stand open sits idle on a static profile, and the software mode
is re-sent every REASSERT_S in case it hands the stand back to hardware mode
when it stops.

LED order (seen by eye one at a time on one stand, a bright red over dim
white; facing the logo): back, back-right corner, right side (over the side
USB-A port), front-right corner, the logo on the post, front, front-left
corner, left side, back-left corner. The band runs clockwise seen from above,
starting at the back, with the logo spliced in at index 4.

Frame budget: the LED driver is a full-speed device polled every 8 ms, so a
write takes 8 ms (measured) and it takes up to 125 frames a second. Stdlib only.
"""
import glob
import os
import time

VID, PID = 0x1B1C, 0x0A34
LED_COUNT = 9
BACK, BACK_RIGHT, RIGHT, FRONT_RIGHT, LOGO, FRONT, FRONT_LEFT, LEFT, BACK_LEFT = range(LED_COUNT)
LED_NAMES = ('back', 'back-right', 'right', 'front-right', 'logo', 'front', 'front-left', 'left', 'back-left')
# The band's LEDs in order round the base, clockwise seen from above from the
# back, and each one's angle there in turns (0 back, 0.25 right, 0.5 front).
BAND = (BACK, BACK_RIGHT, RIGHT, FRONT_RIGHT, FRONT, FRONT_LEFT, LEFT, BACK_LEFT)
ANGLE = {led: i / len(BAND) for i, led in enumerate(BAND)}

REPORT = 65                 # report id 0 + the 64-byte output report
CMD_SOFTWARE_MODE = (0x07, 0x04, 0x02)
CMD_HARDWARE_MODE = (0x07, 0x04, 0x01)
CMD_COLORS = (0x07, 0x22, 0x14, 0x00)
REASSERT_S = 5.0


def find_node():
    """hidraw numbering shuffles between boots: locate by HID id."""
    for path in glob.glob('/sys/class/hidraw/hidraw*/device/uevent'):
        with open(path) as stream:
            if f'{VID:08X}:{PID:08X}' in stream.read().upper():
                return '/dev/' + path.split('/')[4]
    raise OSError('ST100 RGB stand not plugged in')


def packet(*body):
    return bytes((0x00, *body)).ljust(REPORT, b'\x00')


class Stand:
    def __init__(self, path=None):
        self.path = path or find_node()
        self.fd = os.open(self.path, os.O_RDWR)
        try:
            self._write(packet(*CMD_SOFTWARE_MODE))
        except Exception:
            os.close(self.fd)
            raise
        self.last_sw = time.monotonic()
        print(f'headset stand: ST100 RGB on {self.path} ({LED_COUNT} LEDs)', flush=True)

    def _write(self, data):
        os.write(self.fd, data)

    def send(self, payload):
        """payload: 9 x (r, g, b) bytes, in LED order."""
        now = time.monotonic()
        if now - self.last_sw > REASSERT_S:
            self.last_sw = now
            self._write(packet(*CMD_SOFTWARE_MODE))
        self._write(packet(*CMD_COLORS, *payload))

    def close(self, restore):
        """restore = back to the stand's own (hardware) lighting."""
        try:
            if restore:
                self._write(packet(*CMD_HARDWARE_MODE))
        finally:
            os.close(self.fd)

