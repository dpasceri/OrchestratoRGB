"""Direct HID driver for the IT8297 RGB controller (X570 AORUS XTREME).

Talks straight to /dev/hidraw* with feature reports; no other RGB program
is involved. The chip carries the case's front strip, the board's own
three light sections (docs/HARDWARE.md, "The board's light chip") and, on
its second D_LED plug, fans chained there (plug_fans.py).

The verified map is below. Stdlib only."""
import glob
import struct
import time

try:
    import fcntl                  # the feature reports are Linux ioctls
except ImportError:               # not Linux: this file still loads, and find_node finds no chip
    fcntl = None

REPORT_ID = 0xCC
BUF = 64
HIDIOCSFEATURE = 0xC0404806
HIDIOCGFEATURE = 0xC0404807

EFFECT_NONE, EFFECT_STATIC, EFFECT_PULSE, EFFECT_COLORCYCLE = 0, 1, 2, 4

# The chip's effect slots on the X570 AORUS XTREME. Slots 2, 3 and 6 were seen
# by eye (red, pink and green sent, each seen where expected); slot 7 is from a
# colour test and blink sweep.
#   2 = bottom-left light, 3 = bottom-right light, 6 = top-left cover by the
#       rear ports: each takes one colour, as a steady effect in its slot,
#   7 = case ARGB strip (engine) — data pipe 0x58, builtin mask bit 0x01,
#   LED chain is GRB wire order (the board's sections are plain RGB).
# The cover is six lights, but nothing found sets them one by one
# (docs/HARDWARE.md, "The board's light chip"); do not try again without
# reading that.
HDR_STRIP = 7
HDR_STRIP_DATA = 0x58
STRIP_MASK = 0x01
STRIP_BO = (1, 0, 2)         # GRB chain: write R into byte 1, G into byte 0
# The second D_LED plug (D_LED2): its data pipe and its bit of the builtin-engine
# mask, as the chip's own command layout names them (builtin_mask, strip_data).
# Nothing has been seen on it: its chain is taken to be in the strip's wire order,
# GRB, the order such lights usually take (plug_fans.py).
PLUG_DATA = 0x59
PLUG_MASK = 0x02
PACKET_LEDS = 19             # lights in one data packet
CLASS_MOST = 4               # the largest class of lights the chip clocks on a plug (set_led_counts): 1024
SLOT_COVER, SLOT_LEFT, SLOT_RIGHT = 6, 2, 3
BOARD_SLOTS = (SLOT_COVER, SLOT_LEFT, SLOT_RIGHT)


class IT8297:
    @staticmethod
    def find_node():
        """hidraw numbering shuffles between boots — locate by HID id."""
        for p in glob.glob("/sys/class/hidraw/hidraw*/device/uevent"):
            if "048D:00008297" in open(p).read():
                return "/dev/" + p.split("/")[4]
        raise OSError("IT8297 hidraw node not found")

    def __init__(self, path=None, byte_order=(0, 1, 2)):
        self.fd = open(path or self.find_node(), "rb+", buffering=0)
        try:
            self.product = "IT8297"
            self.bo = byte_order
            # wake handshake: a cold-booted chip ignores every 0xCC command
            # until it receives report [0xCC, 0x60, 0x00]
            self._feature(bytes((REPORT_ID, 0x60, 0x00)))
            time.sleep(0.05)
            # this chip STALLs feature GETs over hidraw (SETs work fine), so the
            # info/calibration report is best-effort only
            try:
                info = bytearray(BUF)
                info[0] = REPORT_ID
                fcntl.ioctl(self.fd, HIDIOCGFEATURE, info, True)
                self.product = bytes(info[12:40]).rstrip(b"\x00").decode(errors="replace")
                cal = struct.unpack_from("<I", info, 44)[0]  # cal_strip0 (D_LED1)
                bo = ((cal >> 16) & 0xFF, (cal >> 8) & 0xFF, cal & 0xFF)
                if sorted(bo) == [0, 1, 2]:
                    self.bo = bo
            except OSError:
                pass
        except Exception:
            self.fd.close()
            raise

    def _feature(self, payload):
        buf = bytes(payload) + b"\x00" * (BUF - len(payload))
        fcntl.ioctl(self.fd, HIDIOCSFEATURE, buf)

    def cmd(self, a, b=0, c=0):
        self._feature(bytes((REPORT_ID, a, b, c)))

    def effect(self, hdr, etype, color=(0, 0, 0), brightness=255,
               p0=0, p1=0, p2=0, p3=0, par0=0, par1=0, par2=0, par3=0, floor=0):
        """One effect slot: its type, its colour and, for a fade (EFFECT_PULSE),
        the milliseconds up, down and held (`p0`, `p1`, `p2`).

        Seen on the board's sections (docs/HARDWARE.md, "The board's light
        chip"): a steady colour sent with `brightness` 255 shows as sent once
        an apply names its slot; fades of 1,200 to 1,600 ms, the rise as long
        as the fall, 200 held and `floor` 0, run smoothly. Only believed, and
        kept there as open questions:
        - `brightness` (byte 12) is the effect's top level and `floor` (byte
          13) its bottom one, what a fade comes down to: those are the two
          bytes' names in the chip's published packet layout;
        - a fade starts over from its bottom whenever it is sent (its packet,
          then an apply naming its slot): that would explain the try that
          showed all black, whose cause is not known;
        - an apply that names one slot leaves the other slots' effects
          running where they are."""
        r, g, b = color
        color0 = (int(b) & 0xFF) | (int(g) & 0xFF) << 8 | (int(r) & 0xFF) << 16
        hdr_byte = 0x20 + hdr if hdr < 8 else 0x90 + (hdr - 8)
        self._feature(struct.pack(
            "<BBIIBBBBIIHHHHBBBB",
            REPORT_ID, hdr_byte, 1 << hdr, 0,
            0, etype, brightness, floor,
            color0, 0, p0, p1, p2, p3, par0, par1, par2, par3))

    def colorcycle(self, hdr, speed=5):
        """The factory effect. Beyond the colorcycle parameters, the legacy
        defaults (hold/delay periods, effect_param2) are required or the
        engine lights the first color and never advances."""
        p0 = speed * 100 + 300 + (1300 * (speed - 8) if speed > 8 else 0)
        self.effect(hdr, EFFECT_COLORCYCLE, p0=p0, p1=p0 - 200,
                    p2=200, p3=200, par0=7, par2=1)

    def apply(self, mask=None):
        if mask is None:
            self.cmd(0x28, 0xFF, 0x00)                   # fast apply, all zones
        else:
            self._feature(struct.pack("<BBII", REPORT_ID, 0x28, mask, 0))

    def set_led_counts(self, d1=0, d2=0, d3=0, d4=0):
        """Length class per D_LED slot: 0=32, 1=64, 2=256, 3=512, 4=1024."""
        self.cmd(0x34, (d2 << 4) | d1, (d4 << 4) | d3)

    def builtin_mask(self, mask):
        """Builtin-engine DISABLE mask: 0x01=D_LED1, 0x02=D_LED2,
        0x08=D_LED3, 0x10=D_LED4. 0x00 = all engines enabled."""
        self.cmd(0x32, mask)
        time.sleep(0.05)

    def clear_slots(self, slots, gap=0.03):
        """Empty effect slots. Until its slots have been emptied once, the
        chip runs its own colour cycle over whatever a slot is sent: steady
        colours sent to the board's sections were seen to change nothing,
        and showed at once after this."""
        for slot in slots:
            self.cmd(0x20 + slot)
            time.sleep(gap)

    def beat(self, on):
        """The chip's sound-beat mode; off whenever the app takes a section."""
        self.cmd(0x31, 1 if on else 0)

    def strip_data(self, data_id, colors):
        """Stream per-LED colors on an ARGB data pipe (0x58/0x59/0x62/0x63),
        19 LEDs per packet, paced, in the case strip's GRB wire order. No
        apply follows: the lights take the data as it arrives (white against
        off showed the same step in the 5 V current with and without one),
        and an apply-everything 8 times a second is 8 packets
        the board's sections' own effects are better off without."""
        bo_r, bo_g, bo_b = STRIP_BO
        sent = 0
        k = 0
        while k < len(colors):
            chunk = colors[k:k + 19]
            data = bytearray(19 * 3)
            for i, (r, g, b) in enumerate(chunk):
                data[i * 3 + bo_r] = int(r) & 0xFF
                data[i * 3 + bo_g] = int(g) & 0xFF
                data[i * 3 + bo_b] = int(b) & 0xFF
            self._feature(struct.pack("<BBHB", REPORT_ID, data_id,
                                      sent, len(chunk) * 3) + bytes(data))
            sent += len(chunk) * 3
            k += 19
            time.sleep(0.025)            # EC drops back-to-back data packets

    def data_packet(self, data_id, first, rgb):
        """One packet of per-light colours on an ARGB data pipe, in the GRB wire
        order strip_data sends: up to PACKET_LEDS lights from light `first` on,
        `rgb` three bytes a light (red, green, blue). Nothing waits here: the
        chip drops packets sent back to back, so whoever sends paces them
        (case_strip.run sends one a pass, in a pass that sent nothing else)."""
        count = len(rgb) // 3
        if not 0 < count <= PACKET_LEDS or len(rgb) != 3 * count:
            raise ValueError(f'a packet is 1 to {PACKET_LEDS} lights, three bytes each')
        bo_r, bo_g, bo_b = STRIP_BO
        data = bytearray(PACKET_LEDS * 3)
        for i in range(count):
            data[i * 3 + bo_r], data[i * 3 + bo_g], data[i * 3 + bo_b] = rgb[3 * i:3 * i + 3]
        self._feature(struct.pack("<BBHB", REPORT_ID, data_id, 3 * first, 3 * count) + bytes(data))

    def close(self):
        try:
            self.fd.close()
        except OSError:
            pass
