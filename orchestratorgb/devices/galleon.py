"""Direct hidraw driver for the Corsair GALLEON 100 SD keyboard (1b1c:2b0c).

We speak Corsair's HID protocol ourselves, on the keyboard's command
interface and nothing else. Only what lighting needs of its command set is
here.

This is the firmware 2.x form, read on 2.3.88. Firmware 2 put three bytes in
front of every command where firmware 1 had
the single byte 0x08, moved every reply two bytes along with it, and added a
login. It does not answer the firmware 1 form at all.

Write layout (129 bytes: report-id 0x00 + 128):
    [0x00][0x00 0x01 0x00][command bytes...][payload...]
Every write is answered by one 128-byte input report:
    [0x00 0x00 0x00][command byte][status][data...]

Color stream: one 0x06 0x01 packet carrying
    u16 len(data) | 0x00 0x00 | 0x12 0x00 | data(R,G,B per LED)
followed by 0x07 0x01 continuation packets, 123 payload bytes per packet.

Keystrokes. The keyboard is five USB interfaces: 0 is the one the PC types
through, 1 takes commands and answers them (lights, and also settings), 2
only sends events, 3 is a mouse for macros, 4 has no endpoint. In software
mode the keyboard reports which keys are held on interface 2: Corsair's own
software and other drivers read that for macros. This module opens interface 1
only, and find_node refuses a node whose descriptor is not that interface's.
Never open 0, 2 or 3 from this project: it must never have access to
keystrokes.

Stdlib only."""
import glob
import os
import select
import struct
import time

VID, PID = 0x1B1C, 0x2B0C
IFACE = 1                    # vendor page 0xff42 usage 1, 128-byte IN/OUT
COMMAND_DOOR = bytes((0x06, 0x42, 0xFF, 0x09, 0x01))   # how that interface's descriptor starts
PKT = 128
WRITE_LEN = PKT + 1          # leading report-id byte (descriptor has none)
HEADER = bytes((0x00, 0x01, 0x00))      # in front of every command (firmware 2.x)
REPLY_CMD = len(HEADER)      # a reply repeats the command's first byte here
MAX_CHUNK = PKT - len(HEADER) - 2       # header + [cmd][cmd] + chunk == 128
# The colour frame. Firmware 1 hung on anything long: frames
# of 492 B, 504 B and 600 B stopped the vendor endpoint, the keyboard stopped
# typing, and even USBDEVFS_RESET just dropped it off the bus; only a physical
# re-plug brought it back. 426 B was its proven size. On firmware 2.3.88 the
# keyboard acknowledged 426 B and 440 B and kept answering; 440 B
# is the size of a whole frame. That is the hard cap here: nothing longer has
# been tried on this firmware, and a hang costs the owner their typing.
MAX_DATA = 440

# 146 slots. Slot index == USB HID usage code of the key (A=4 ... Esc=41 ...
# F1=58 ... Up=82, modifiers at 105-112) plus Corsair's extras: Menu 101,
# Fn 122, the AI key right of Menu 129. The numpad slots 83-104 are empty (the
# Stream Deck sits there). Map: galleon-keymap.json.
#
# The light bar along the top edge is seven blocks at slots 139-145, left to
# right across the keyboard's whole width, each glowing into its neighbours,
# the CORSAIR logo in the middle one's stretch. Measured on a photo
# of a test frame (red, green, yellow, pink, white, red, green
# sent; the bar showed them in that order from the Esc end to the Pause end in
# seven even stretches, and none of it stayed on the stored lighting). With
# every slot sent black the keyboard was seen all black, and with the same
# seven colours sent by the app the logo was seen pink. So the
# logo is slot 142's, the middle block's, and has no light of its own (a
# phone's photo can show it white). The bar is only all ours with
# the whole 440-byte frame (see write_raw). On firmware 1
# the bar was wired differently (slots 128 and 130-141 lit only its left
# quarter).
LED_COUNT = 146
BAR_SLOTS = tuple(range(139, 146))              # left -> right
_MAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "galleon-keymap.json")
try:
    import json as _json
    KEY_INDEX = {v: int(k) for k, v in _json.load(open(_MAP)).items() if v != "none"}
except OSError:
    KEY_INDEX = {}

# Physical layout (ANSI 87-key TKL block; the Stream Deck lives to the right).
# Key centres in units of one key pitch: x rightwards from the Esc column,
# y downwards from the F row. Standard ANSI geometry, not measured.
_ROWS = [
    (0.0, [("Esc", 1), (None, 1), ("F1", 1), ("F2", 1), ("F3", 1), ("F4", 1), (None, 0.5),
           ("F5", 1), ("F6", 1), ("F7", 1), ("F8", 1), (None, 0.5), ("F9", 1), ("F10", 1),
           ("F11", 1), ("F12", 1), (None, 0.25), ("PrintScreen", 1), ("ScrollLock", 1), ("Pause", 1)]),
    (1.5, [("`", 1), ("1", 1), ("2", 1), ("3", 1), ("4", 1), ("5", 1), ("6", 1), ("7", 1),
           ("8", 1), ("9", 1), ("0", 1), ("-", 1), ("=", 1), ("Backspace", 2), (None, 0.25),
           ("Insert", 1), ("Home", 1), ("PageUp", 1)]),
    (2.5, [("Tab", 1.5), ("Q", 1), ("W", 1), ("E", 1), ("R", 1), ("T", 1), ("Y", 1), ("U", 1),
           ("I", 1), ("O", 1), ("P", 1), ("[", 1), ("]", 1), ("\\", 1.5), (None, 0.25),
           ("Delete", 1), ("End", 1), ("PageDown", 1)]),
    (3.5, [("CapsLock", 1.75), ("A", 1), ("S", 1), ("D", 1), ("F", 1), ("G", 1), ("H", 1),
           ("J", 1), ("K", 1), ("L", 1), (";", 1), ("'", 1), ("Enter", 2.25)]),
    (4.5, [("LShift", 2.25), ("Z", 1), ("X", 1), ("C", 1), ("V", 1), ("B", 1), ("N", 1),
           ("M", 1), (",", 1), (".", 1), ("/", 1), ("RShift", 2.75), (None, 1.25), ("Up", 1)]),
    (5.5, [("LCtrl", 1.25), ("LWin", 1.25), ("LAlt", 1.25), ("Space", 6.25), ("RAlt", 1.25),
           ("Fn", 1.25), ("Menu", 1.25), ("Super", 1.25), (None, 0.25), ("Left", 1),
           ("Down", 1), ("Right", 1)]),
]
KEY_POS = {}
for _y, _row in _ROWS:
    _x = 0.0
    for _name, _w in _row:
        if _name:
            KEY_POS[_name] = (_x + _w / 2, _y + 0.5)
        _x += _w
KB_WIDTH, KB_HEIGHT = 18.25, 6.5

CMD_LOGIN = bytes((0x1B, 0x01))          # + 4 random bytes; first thing after opening
CMD_SOFTWARE_MODE = bytes((0x01, 0x03, 0x00, 0x02))
CMD_HARDWARE_MODE = bytes((0x01, 0x03, 0x00, 0x01))
CMD_ACTIVATE_LED = bytes((0x0D, 0x01, 0x22))
CMD_GET_FIRMWARE = bytes((0x02, 0x13))
CMD_BRIGHTNESS = bytes((0x01, 0x02, 0x00))
CMD_KEEPALIVE = bytes((0x12,))
CMD_WRITE_COLOR = bytes((0x06, 0x01))
CMD_SUB_COLOR = bytes((0x07, 0x01))
DATA_SET_COLOR = bytes((0x12, 0x00))

KEEPALIVE_S = 15.0           # a ping every 20 s is known to hold software mode; 15 leaves room


def find_node():
    """hidraw numbering shuffles between boots — locate by HID id + interface.
    Only the command interface is ever returned: a node that does not describe
    itself as that one is refused, so a renumbered keyboard can never hand
    this module the interface the PC types through."""
    for p in glob.glob("/sys/class/hidraw/hidraw*/device/uevent"):
        with open(p) as f:
            u = f.read()
        if f"{VID:08X}:{PID:08X}" in u and f"/input{IFACE}\n" in u:
            with open(os.path.join(os.path.dirname(p), "report_descriptor"), "rb") as f:
                if not f.read(len(COMMAND_DOOR)) == COMMAND_DOOR:
                    raise OSError("GALLEON 100 SD interface 1 is not its command interface; "
                                  "not opening it")
            return "/dev/" + p.split("/")[4]
    raise OSError("GALLEON 100 SD vendor interface not found (unplugged?)")


class Galleon:
    def __init__(self, path=None, timeout=0.5):
        self.path = path or find_node()
        self.fd = os.open(self.path, os.O_RDWR)
        self.timeout = timeout
        self.last_ka = time.monotonic()
        self.firmware = None
        try:
            self._drain()
        except Exception:
            os.close(self.fd)
            raise

    # -- transport -----------------------------------------------------
    def _drain(self):
        while select.select([self.fd], [], [], 0)[0]:
            if not os.read(self.fd, PKT):
                raise OSError('Keyboard disconnected')

    def transfer(self, endpoint, payload=b""):
        self._drain()            # a late reply from the previous command
                                 # must not be mistaken for this one's
        buf = bytearray(WRITE_LEN)
        at = 1 + len(HEADER)
        buf[1:at] = HEADER
        buf[at:at + len(endpoint)] = endpoint
        if payload:
            buf[at + len(endpoint):at + len(endpoint) + len(payload)] = payload
        os.write(self.fd, bytes(buf))
        # Replies echo the command byte after the header; skip anything else (a
        # late answer to an earlier command) until ours arrives or we time out.
        reply = b""
        deadline = time.monotonic() + self.timeout
        while True:
            left = deadline - time.monotonic()
            if left <= 0 or not select.select([self.fd], [], [], left)[0]:
                break
            r = os.read(self.fd, PKT)
            if len(r) > REPLY_CMD and r[REPLY_CMD] == endpoint[0]:
                reply = r
                break
        if not reply:
            raise TimeoutError('Keyboard did not acknowledge the command')
        return reply

    # -- commands ------------------------------------------------------
    def login(self):
        return self.transfer(CMD_LOGIN, os.urandom(4))

    def software_mode(self):
        return self.transfer(CMD_SOFTWARE_MODE)

    def hardware_mode(self):
        return self.transfer(CMD_HARDWARE_MODE)

    def get_firmware(self):
        r = self.transfer(CMD_GET_FIRMWARE)
        if len(r) >= 9:
            self.firmware = f"{r[5]}.{r[6]}.{struct.unpack_from('<H', r, 7)[0]}"
        return self.firmware

    def activate_led(self):
        r = self.transfer(CMD_ACTIVATE_LED)
        time.sleep(0.5)
        return r

    def brightness(self, level=1000):
        return self.transfer(CMD_BRIGHTNESS, struct.pack("<H", level))

    def keepalive(self):
        self.last_ka = time.monotonic()
        return self.transfer(CMD_KEEPALIVE)

    def begin(self, brightness=1000):
        """Full init: login, software mode, firmware, LED ports, brightness."""
        self.login()
        self.software_mode()
        self.get_firmware()
        self.activate_led()
        self.brightness(brightness)

    REASSERT_S = 30.0        # re-send software mode now and then: another
                             # process (a test scene exiting) may have put
                             # the board back into hardware mode

    def write_raw(self, data):
        if len(data) > MAX_DATA:
            raise ValueError(f"{len(data)}B color payload > {MAX_DATA}B device buffer "
                             "(oversize payloads hang the keyboard until re-plug)")
        # Always the whole 440-byte frame, never just the slots in use. That is
        # the size of the test frame the whole bar was photographed taking.
        # With 438 bytes, the 146 slots and no more, the far right end of the
        # bar was seen to stay on the stored lighting; with 440, the same black
        # frame, all of it went black.
        data = bytes(data) + bytes(MAX_DATA - len(data))
        buf = struct.pack("<H", len(data)) + b"\x00\x00" + DATA_SET_COLOR + data
        for i in range(0, len(buf), MAX_CHUNK):
            self.transfer(CMD_WRITE_COLOR if i == 0 else CMD_SUB_COLOR,
                          buf[i:i + MAX_CHUNK])
        now = time.monotonic()
        if now - self.last_ka > KEEPALIVE_S:
            self.keepalive()
        if now - getattr(self, "last_sw", 0.0) > self.REASSERT_S:
            self.last_sw = now
            self.software_mode()

    def close(self, restore=True):
        try:
            if restore:
                self.hardware_mode()
        finally:
            os.close(self.fd)
