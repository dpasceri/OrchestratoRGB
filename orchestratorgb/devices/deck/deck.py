"""Built-in Stream Deck of the GALLEON 100 SD (enumerates as 1b1c:2b18 with
the placeholder name "K100 MK2"). Its protocol, as far as the app speaks it:

  layout    portrait 720x1280 LCD: row 0 = two dials (left=enc 0, right=enc 1),
            row 1 = 720x384 LCD segment, rows 2-5 = 3x4 keys of 160x160 px,
            key index = row*3 + col (left->right, top->bottom)
  feature   03 27            keep-alive ping, every 500 ms or the deck reverts
            03 08 pct        brightness 0-100
            03 02            reset to logo
            03 06 k r g b    fill key k with a solid color (no image needed)
            03 24 p r g b    dial ring pixel p (4 per ring; enc0 = 4..7, enc1 = 0..3),
                             paced RING_GAP_S apart
            05 / 06 / 14     firmware / serial (blank) / real serial
  output    02 07 k last len16 page16 + 1016 B    JPEG pages for key k (160x160, no flip)
            02 0c x16 y16 w16 h16 last page16 len16 00 + 1008 B   LCD region JPEG
  input     report 01: [01][type]...  type 00 = key states at 4+k,
            03 = encoder (sub at [4]: 00 press states at 5+e, 01 rotate int8 at 5+e),
            02 = LCD touch (sub [4]: 1 tap 2 long 3 swipe; x16 at 6, y16 at 8, to at 10/12),
            20 = periodic status (meaning unknown; logged only)
Needs the permissions in deploy/99-rgb-app.rules. PIL for JPEG; stdlib otherwise.
The app is the sole owner; lighting is controlled through its API."""
import glob
import io
import os
import select
import struct
import threading
import time

try:
    import fcntl                  # the feature reports are Linux ioctls
except ImportError:               # not Linux: this file still loads, and find_node finds no deck
    fcntl = None

# where ring_colors' four pixels sit, kept in looks.py so a theme can draw the
# rings without loading this file
from ...themes.looks import RING_ANGLE

VID, PID = 0x1B1C, 0x2B18
FEATURE_LEN = 32
IN_LEN = 512
OUT_LEN = 1024
HIDIOCGFEATURE = lambda n: 0xC0004807 | (n << 16)
HIDIOCSFEATURE = lambda n: 0xC0004806 | (n << 16)

KEYS, COLS = 12, 3                # 3 x 4 keys
KEY_PX = 160
LCD_W, LCD_H = 720, 384
PANEL_H = 1280                    # screen and keys are one 720x1280 panel (the library's
                                  # galleon-k100): keys are 160 px squares, 64 px apart
RING_STEPS = 4
# Ring pixels 0-7 as in the library ((1-enc)*4); 8-15 light nothing (seen on
# a photo). A burst of 20 feature writes is dropped by the deck, which can look
# like 0-7 doing nothing: hence the pacing in ring_pixel.
RING_BASE = {0: 4, 1: 0}          # encoder -> first ring pixel
RING_OFFSET = {0: 3, 1: 1}        # lcdRingOffset: rotation of the 4 pixels
RING_TURN = 40                    # rotate units in one full turn (measured on a real deck)
RING_GAP_S = 0.003
PING_S = 0.5


def find_node(iface=0):
    for p in glob.glob("/sys/class/hidraw/hidraw*/device/uevent"):
        u = open(p).read()
        if f"{VID:08X}:{PID:08X}" in u and f"/input{iface}\n" in u:
            return "/dev/" + p.split("/")[4]
    raise OSError("Stream Deck module (1b1c:2b18) not found")


def _what(kind, head):
    """A transfer in words, for Deck._io's failure message: kind is 'feature'
    (a feature write: 03, command, index), 'page' (an output report: 02, command,
    key) or 'read' (a feature read: report id)."""
    if kind == 'feature':
        names = {0x27: "the keep-alive", 0x08: "brightness", 0x02: "reset",
                 0x06: f"key {head[2]}'s color", 0x24: f"ring pixel {head[2]}"}
        return names.get(head[1], f"feature write {head.hex(' ')}")
    if kind == 'page':
        # Not which key's picture: on the number pad page the only picture written
        # is a pressed key's squeeze, and this text reaches the journal, the API and
        # the case viewer's stream (the deck's reason), where a pressed key must
        # never be named (numpad.py).
        names = {0x07: "a page of a key's picture", 0x0C: "a page of the screen"}
        return names.get(head[1], f"output report {head.hex(' ')}")
    return f"feature read {head.hex(' ')}"


class Deck:
    def __init__(self, path=None):
        self.path = path or find_node()
        self.fd = os.open(self.path, os.O_RDWR | os.O_NONBLOCK)
        self._locks()
        self.last_ping = 0.0
        self.keys_down = [False] * KEYS
        self.enc_down = [False, False]
        self._sent = {}          # (kind, idx) -> last (r, g, b); feature
                                 # reports are slow control transfers, so
                                 # only changed pixels are re-sent

    def _locks(self):
        """Three writers share the deck: the frame worker (key colors, key pictures),
        the LCD worker and the rings' worker. `io` is held for one USB write,
        so a key color can go between two pages of a screen; `image` for a whole
        picture, so two pictures' pages never interleave; `alive` while the
        keep-alive is looked at and sent, so two writers that find it due at once
        send one (ping)."""
        self.io = threading.Lock()
        self.image = threading.Lock()
        self.alive = threading.Lock()

    def _ioctl(self, request, buf):
        fcntl.ioctl(self.fd, request, buf)

    def _write(self, packet):
        os.write(self.fd, packet)

    _last = None    # the transfer before this one: (when it ended, kind, first bytes, thread)
    last_ping = 0.0     # when the keep-alive last went (ping): every page asks, so it is there before the first

    def _io(self, kind, head, call, *args):
        """One USB transfer, under `io`. A write the deck never answers comes
        back from Linux only after 5 s, as a bare "Connection timed out", with
        every other deck write waiting behind it; the deck is then dropped and
        reopened (seen about ten times a day on one deck, cause not known).
        So a failure says which transfer it was, from which worker, how long it
        blocked, and what went just before it and how long before: the journal
        then shows what the deck choked on."""
        with self.io:
            before, start = self._last, time.monotonic()
            try:
                call(*args)
            except OSError as error:
                said = (f"{error.strerror or error}: {_what(kind, head)} from "
                        f"{threading.current_thread().name} blocked {time.monotonic() - start:.1f} s")
                if before is not None:
                    said += (f"; {(start - before[0]) * 1000:.1f} ms after "
                             f"{_what(before[1], before[2])} from {before[3]}")
                raise OSError(error.errno, said) from error
            self._last = (time.monotonic(), kind, head, threading.current_thread().name)

    # -- feature reports ----------------------------------------------
    def get_feature(self, rid, n=FEATURE_LEN):
        buf = bytearray(n)
        buf[0] = rid
        self._io('read', bytes((rid,)), self._ioctl, HIDIOCGFEATURE(n), buf)
        return bytes(buf)

    def set_feature(self, data):
        """Only the rings space their writes (ring_pixel). Spacing every feature
        write 3 ms after the last, from any thread, was measured
        (tools/synctest, ember's rings, six keys changing through
        anims.KeyPainter): the rings fell from 30 to 25 passes a second. So a
        theme's render_deck keeps its key colors few instead, through
        anims.KeyPainter (the palette wash a scene without one gets is not
        limited), and engine.Deck re-sends one unchanged key color in turn."""
        buf = bytearray(FEATURE_LEN)
        buf[:len(data)] = data
        self._io('feature', bytes(buf[:3]), self._ioctl, HIDIOCSFEATURE(FEATURE_LEN), buf)

    def ping(self, force=False):
        """The keep-alive, once PING_S has passed since the last (force: now). It is the
        connection's own, not one worker's: engine.Deck asks on every pass of the keys'
        worker, and every page of a picture asks too (_send_pages), whichever worker
        writes it. So it goes on time while a pass is long (a page of keys rolling in,
        each write waiting its turn behind a screen's pages), where asking once a pass
        sent it as late as the pass was long."""
        now = time.monotonic()
        if force or now - self.last_ping >= PING_S:
            with self.alive:
                if force or now - self.last_ping >= PING_S:
                    self.set_feature(bytes((0x03, 0x27)))
                    self.last_ping = now

    def brightness(self, pct):
        self.set_feature(bytes((0x03, 0x08, max(0, min(100, int(pct))))))

    def reset(self):
        self.set_feature(bytes((0x03, 0x02)))

    def firmware(self):
        v = self.get_feature(0x05)
        return v[6:v[1] + 2].decode(errors="replace").rstrip("\x00")

    def key_color(self, k, r, g, b, force=False):
        """True when it was sent: changed, or forced."""
        c = (r & 0xFF, g & 0xFF, b & 0xFF)
        if force or self._sent.get(("k", k)) != c:
            self.set_feature(bytes((0x03, 0x06, k) + c))
            self._sent[("k", k)] = c
            return True
        return False

    def ring_pixel(self, p, r, g, b, force=False):
        c = (r & 0xFF, g & 0xFF, b & 0xFF)
        if force or self._sent.get(("p", p)) != c:
            self.set_feature(bytes((0x03, 0x24, p) + c))
            self._sent[("p", p)] = c
            time.sleep(RING_GAP_S)   # the deck drops feature writes sent back-to-back

    def ring_colors(self, enc, colors, heal=None):
        """colors: 4 x (r, g, b) in RING_ANGLE order; rotated like the library.
        Pixel `heal` (0-3) goes even when unchanged, so one the deck dropped is
        put right."""
        off = RING_OFFSET[enc]
        for i in range(RING_STEPS):
            j = (i + off) % RING_STEPS
            r, g, b = colors[j]
            self.ring_pixel(RING_BASE[enc] + i, r, g, b, force=j == heal)

    # -- images -------------------------------------------------------
    def _send_pages(self, header_fn, data, header_len):
        """data in OUT_LEN pages: each its header_len-byte header (header_fn:
        page number, last?, bytes of data in it) and its share of data, the last
        page filled up with zeros. One join a page, not a zeroed page copied twice.
        The keep-alive goes ahead of a page when it is due (ping): a feature write
        between two pages of a picture, as the key colors and the ring pixels are."""
        payload = OUT_LEN - header_len
        size = len(data)
        with self.image:
            for part, off in enumerate(range(0, size, payload)):
                chunk = data[off:off + payload]
                pkt = header_fn(part, off + len(chunk) >= size, len(chunk)) + chunk
                if len(pkt) < OUT_LEN:
                    pkt += bytes(OUT_LEN - len(pkt))
                self.ping()
                self._io('page', pkt[:3], self._write, pkt)

    def lcd_jpeg(self, jpeg, x=0, y=0, w=LCD_W, h=LCD_H):
        self._send_pages(lambda part, last, n: struct.pack("<BBHHHHBHHB", 2, 0x0C, x, y, w, h,
                                                           last, part, n, 0),
                         jpeg, 16)

    @staticmethod
    def jpeg(img, quality=90):
        buf = io.BytesIO()
        if img.mode != "RGB":
            img = img.convert("RGB")
        img.save(buf, "JPEG", quality=quality)
        return buf.getvalue()

    def lcd_image(self, img):
        self.lcd_jpeg(self.jpeg(img))

    def clear_below_screen(self):
        """Paint the panel under the screen black. Key pictures and fills cover only
        their squares, so the strips between them keep whatever was drawn there last
        (seen as a pink haze round the keys) until the deck loses power."""
        from PIL import Image
        h = PANEL_H - LCD_H
        self.lcd_jpeg(self.jpeg(Image.new("RGB", (LCD_W, h))), 0, LCD_H, LCD_W, h)
        self._sent = {k: v for k, v in self._sent.items() if k[0] != "k"}   # keys: draw again

    def key_jpeg(self, k, jpeg):
        """Picture on key k: a KEY_PX square JPEG (this model needs no flip)."""
        self._send_pages(lambda part, last, n: struct.pack("<BBBBHH", 2, 0x07, k, last, n, part),
                         jpeg, 8)
        self._sent.pop(("k", k), None)     # a solid fill after this must really be sent

    # -- input --------------------------------------------------------
    def read(self, timeout=0.0):
        try:
            if select.select([self.fd], [], [], timeout)[0]:
                return os.read(self.fd, IN_LEN)
        except OSError as error:        # told apart from a failed write in the journal (_io)
            raise OSError(error.errno, f"{error.strerror or error}: reading the deck's input") from error
        return b""

    def events(self, timeout=0.0):
        """Yield ('key'|'enc', index, down) / ('rotate', enc, delta) /
        ('touch', kind, x, y) / ('status', raw) for pending reports."""
        while True:
            r = self.read(timeout)
            timeout = 0.0
            if not r:
                return
            t = r[1]
            if t == 0x00:
                for k in range(KEYS):
                    d = bool(r[4 + k])
                    if d != self.keys_down[k]:
                        self.keys_down[k] = d
                        yield ("key", k, d)
            elif t == 0x03:
                if r[4] == 0:
                    for e in range(2):
                        d = bool(r[5 + e])
                        if d != self.enc_down[e]:
                            self.enc_down[e] = d
                            yield ("enc", e, d)
                elif r[4] == 1:
                    for e in range(2):
                        v = r[5 + e]
                        if v:
                            yield ("rotate", e, v - 256 if v > 127 else v)
            elif t == 0x02:
                x, y = struct.unpack_from("<HH", r, 6)
                yield ("touch", {1: "tap", 2: "long", 3: "swipe"}.get(r[4], r[4]), x, y)
            else:
                yield ("status", r[:16])

    def close(self):
        os.close(self.fd)
