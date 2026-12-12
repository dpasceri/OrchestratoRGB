"""Offline device-sync timing harness for orchestratorgb.engine.engine.run. Opens no hardware.

Runs the real frame loop, scenes, deck pipeline (backdrops, gauges, key icons, JPEG)
and the case-strip and RAM workers with fake transports that only timestamp:

  fans   -> a real loopback TCP socket into tools/synctest/sink.py (a separate
            process), each frame as the engine hands it over (three bytes a light)
            behind a 16-byte head: 1000 bytes
  mouse  -> same, 28-byte frames (its four lights, three bytes each), through the
            engine's own Output thread
  pad    -> through its own Output thread to the same devnum read as the mouse; the
            sink takes only the fans and the mouse, so the pad's frames end there
  towers -> the same as the pad (FakeTowers): nothing reaches the light towers' node
  deck   -> Deck.send runs for real; USB feature reports and 1024-byte JPEG pages
            become sleeps of the descriptor-derived wire time (--page-ms, --ctrl-ms)
  stand  -> Stand.send runs for real; each hidraw write is a sleep of its 8 ms
  strip, RAM -> their real loops; each HID feature / SMBus write is a sleep
  Time Warp -> timewarp.Link runs for real; the hub takes every request at once,
            and no door of a running program is asked

It records, per frame, the animation time t, when the loop woke versus when it
asked to, when each device's bytes were handed to the kernel / arrived at the sink,
and summarises frame pacing and the moment (t) each device shows.

    python3 tools/synctest/harness.py --seconds 20 [--variant baseline|spin|...]
"""
import argparse
import json
import os
from pathlib import Path
import socket
import statistics
import struct
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[2]
if '--root' in sys.argv:            # the orchestratorgb under test (e.g. an export of HEAD for A/B)
    ROOT = Path(sys.argv[sys.argv.index('--root') + 1]).resolve()
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True

from orchestratorgb.themes import anims
from orchestratorgb.devices.deck import shortcuts
from orchestratorgb.engine import engine
from orchestratorgb.devices import case_strip, nightsword, ram
from orchestratorgb.devices.deck import deck as deckmod  # noqa: E402
from orchestratorgb.devices import st100
from orchestratorgb.engine import timewarp  # noqa: E402
from orchestratorgb.engine.state import State  # noqa: E402
from orchestratorgb.engine.telemetry import Telemetry  # noqa: E402

mono = time.monotonic_ns
# The 16-byte head each frame travels behind on its way to the sink: four letters, which of the
# sink's connections it is for, a number for the kind of message, and the frame's length.
HEADER, FRAME = struct.Struct('<4sIII'), 1050
REC = {'render': [], 'wake': [], 'hub': [], 'mouse_submit': [], 'mouse_send': [],
       'deck_submit': [], 'deck_send': [], 'lcd': [], 'keys': [], 'pages': [],
       'deck_lcd': [], 'deck_lcd_submit': [],
       'headset-stand_submit': [], 'mousepad_submit': [], 'light-towers_submit': []}     # every device's submit is timed; not analysed


def usb_sleep(ms):
    if ms > 0:
        time.sleep(ms / 1000)


# -- fake transports ----------------------------------------------------------

class SinkLink:
    def __init__(self, port, device_id):
        self.sock = socket.create_connection(('127.0.0.1', port))
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.device_id = device_id

    def update(self, payload):
        self.sock.sendall(HEADER.pack(b'SINK', self.device_id, FRAME, len(payload)) + payload)


class FakeHub:
    """engine.Hub's interface; send() is the same single sendall on the frame thread."""
    port = None

    def __init__(self):
        self.client = SinkLink(self.port, 0)
        self.dev = 0
        self.opening = None
        self.reason = None
        self.connections = 0

    def poll(self, now):
        if self.connections == 0:
            self.connections = 1
        return True

    def send(self, payload):
        REC['hub'].append(mono())
        self.client.update(payload)

    def close(self, restore):
        self.client.sock.close()


class FakeTimeWarp(timewarp.Link):
    """engine.run's timewarp.Link with a hub that takes every request at once: nobody
    holds a hub here, so what a frame asks is answered as it is shown."""

    def show(self, warp, connection):
        super().show(warp, connection)
        due = self.due(self.wanted, connection, 0.0) if connection is not None else []
        if due:
            self.answered(due, connection, None, 0.0)


class FakeMouse:
    """nightsword.Nightsword writes the mouse's own USB node; here each frame goes to the
    sink instead, after the devnum read the real send makes first. A real one would
    take the mouse from the live app's hands, or be refused by its lock, and on exit
    would put the mouse on its own lighting under the live app."""
    port = None

    def __init__(self):
        self.client = SinkLink(self.port, 1)

    def send(self, payload):
        REC['mouse_send'].append(mono())
        try:                                   # the real send reads sysfs devnum first
            open('/proc/self/stat').read()
        except OSError:
            pass
        self.client.update(payload)

    def close(self, restore):
        self.client.sock.close()


class FakePad:
    """mm700.MM700 writes the pad's own USB node, and the sink takes only the fans and
    the mouse: each frame ends at the devnum read the real send makes first. A real
    one would take the pad from the live app's hands, or be refused by its lock, and
    on exit would put the pad on its own lighting under the live app."""

    def send(self, payload):
        try:
            open('/proc/self/stat').read()
        except OSError:
            pass

    def close(self, restore):
        pass


class FakeTowers(FakePad):
    """lt100.LT100 writes the light towers' own USB node, as the pad's file writes the pad's: a
    real one would take the towers from the live app's hands, or be refused by its lock, and on
    exit would put them on their own lighting under the live app. Nothing is written."""


SPLIT_DECK = hasattr(deckmod.Deck, '_write')     # the prototype: locks + LCD worker


class FakeDeckHW(deckmod.Deck):
    """deck.Deck with its hidraw fd replaced by sleeps of the USB wire time."""
    page_ms = 0.25
    ctrl_ms = 0.4

    def __init__(self, path=None):
        self.path = 'fake-deck'
        self.fd = None
        if SPLIT_DECK:
            self._locks()
        self.last_ping = 0.0
        self.keys_down = [False] * deckmod.KEYS
        self.enc_down = [False, False]
        self._sent = {}

    # the prototype's two primitives (its locks stay the real ones)
    def _ioctl(self, request, buf):
        usb_sleep(self.ctrl_ms)
        if buf[1] == 0x06:
            REC['keys'].append(mono())

    def _write(self, packet):
        usb_sleep(self.page_ms)
        REC['pages'].append(mono())

    # the original code's transports
    def _old_get_feature(self, rid, n=deckmod.FEATURE_LEN):
        usb_sleep(self.ctrl_ms)
        return bytes(n)

    def _old_set_feature(self, data):
        usb_sleep(self.ctrl_ms)
        if data[1] == 0x06:
            REC['keys'].append(mono())

    def _old_send_pages(self, header_fn, data, header_len):
        payload = deckmod.OUT_LEN - header_len
        part = 0
        for off in range(0, len(data), payload):
            chunk = data[off:off + payload]
            last = off + len(chunk) >= len(data)
            pkt = bytearray(deckmod.OUT_LEN)
            pkt[:header_len] = header_fn(part, last, len(chunk))
            pkt[header_len:header_len + len(chunk)] = chunk
            bytes(pkt)
            usb_sleep(self.page_ms)
            REC['pages'].append(mono())
            part += 1

    def lcd_jpeg(self, jpeg, x=0, y=0, w=deckmod.LCD_W, h=deckmod.LCD_H):
        start = mono()
        super().lcd_jpeg(jpeg, x, y, w, h)
        REC['lcd'].append((start, mono(), len(jpeg)))

    def read(self, timeout=0.0):
        time.sleep(timeout)
        return b''

    def close(self):
        pass


if not SPLIT_DECK:
    FakeDeckHW.get_feature = FakeDeckHW._old_get_feature
    FakeDeckHW.set_feature = FakeDeckHW._old_set_feature
    FakeDeckHW._send_pages = FakeDeckHW._old_send_pages


class FakeIT8297:
    """case_strip's IT8297: each feature report is one full-speed control transfer."""
    ctrl_ms = 1.0

    def __init__(self, *a, **k):
        pass

    def __getattr__(self, name):
        def call(*a, **k):
            usb_sleep(self.ctrl_ms)
        return call

    def strip_data(self, data_id, colors):
        for _ in range(0, len(colors), case_strip.PACKET_LEDS):
            usb_sleep(self.ctrl_ms)          # data packet
            usb_sleep(self.ctrl_ms)          # apply
            time.sleep(0.025)                # the real driver's EC pacing


class FakeENE:
    """ram's ENEDirect: shadow-delta register writes, each a ~0.4 ms SMBus pair."""
    reg_ms = 0.4

    def __init__(self):
        self.shadow = {d: [None] * ram.RAM_LEDS_PER for d in (0, 1)}

    def update_leds(self, dev, colors):
        dirty = False
        for i, (r, g, b) in enumerate(colors):
            c = (int(r) & 0xFF, int(g) & 0xFF, int(b) & 0xFF)
            if self.shadow[dev][i] == c:
                continue
            for _ in range(3):
                usb_sleep(self.reg_ms)
            self.shadow[dev][i] = c
            dirty = True
        if dirty:
            usb_sleep(self.reg_ms)

    def close(self):
        pass


class FakeStand(st100.Stand):
    """st100.Stand with its hidraw fd replaced by sleeps: the stand's LED driver is
    polled every 8 ms, so each write takes 8 ms."""
    write_ms = 8.0

    def __init__(self, path=None):
        self.path = 'fake-stand'
        self._write(st100.packet(*st100.CMD_SOFTWARE_MODE))
        self.last_sw = time.monotonic()

    def _write(self, data):
        usb_sleep(self.write_ms)

    def close(self, restore):
        if restore:
            self._write(st100.packet(*st100.CMD_HARDWARE_MODE))


# -- instrumentation ------------------------------------------------------------

class TimedStop(threading.Event):
    """The stop event engine.run waits on between frames: records how late each
    wait returned versus the deadline it was given (timer + scheduler + GIL)."""
    spin_ms = 0.0

    def __bool__(self):
        return self.is_set()

    def wait(self, timeout=None):
        if timeout is None or threading.current_thread().name != 'lighting':
            return super().wait(timeout)
        deadline = mono() + int(timeout * 1e9)
        if self.spin_ms > 0:
            coarse = timeout - self.spin_ms / 1000
            if coarse > 0:
                super().wait(coarse)
            while mono() < deadline and not self.is_set():
                time.sleep(0)
            woke = self.is_set()
        else:
            woke = super().wait(timeout)
        REC['wake'].append((deadline, mono()))
        return woke


def instrument_scene(name):
    base = anims.SCENES[name]

    class Timed(base):
        def render(self, frame, t, dt):
            REC['render'].append((t, mono()))
            return super().render(frame, t, dt)
    Timed.__name__ = base.__name__
    anims.SCENES[name] = Timed


def instrument_engine():
    orig_submit = engine.Peripheral.submit

    def submit(self, payload):
        REC[f'{self.name}_submit'].append(mono())
        orig_submit(self, payload)
    engine.Peripheral.submit = submit

    orig_send = engine.Deck.send

    def deck_send(self, payload):
        start = mono()
        orig_send(self, payload)
        if SPLIT_DECK:          # (keys, k, settings, scene, t): keys only
            REC['deck_send'].append((payload[4], False, start, mono()))
        else:                   # (keys, k, wash, settings, scene, t): keys, and the LCD when due
            REC['deck_send'].append((payload[5], payload[2] is not None, start, mono()))
    engine.Deck.send = deck_send
    if SPLIT_DECK:
        orig_lcd = engine.Deck.send_lcd

        def deck_lcd(self, payload):            # (t, palette, k, settings, scene)
            start = mono()
            orig_lcd(self, payload)
            REC['deck_lcd'].append((payload[0], True, start, mono()))
        engine.Deck.send_lcd = deck_lcd
        orig_submit_lcd = engine.Peripheral.submit_lcd

        def submit_lcd(self, payload):
            REC['deck_lcd_submit'].append(mono())
            orig_submit_lcd(self, payload)
        engine.Peripheral.submit_lcd = submit_lcd


# -- analysis -----------------------------------------------------------------

def pct(values, p):
    values = sorted(values)
    return values[min(len(values) - 1, int(round(p / 100 * (len(values) - 1))))]


def stats(values, unit='ms'):
    if not values:
        return 'none'
    return (f'n={len(values)} mean {statistics.mean(values):.3f} p50 {pct(values, 50):.3f} '
            f'p90 {pct(values, 90):.3f} p99 {pct(values, 99):.3f} max {max(values):.3f} {unit}')


def owner(times, at):
    """Index of the last entry in sorted `times` that is <= at (or -1)."""
    lo, hi = 0, len(times)
    while lo < hi:
        mid = (lo + hi) // 2
        if times[mid] <= at:
            lo = mid + 1
        else:
            hi = mid
    return lo - 1


def analyse(arrivals, t_from, t_to):
    rend = [(t, m) for t, m in REC['render'] if t_from <= m <= t_to]
    t0 = min(m - int(t * 1e9) for t, m in REC['render'])     # engine.run's t0
    hub = [m for m in REC['hub'] if t_from <= m <= t_to]
    hub_rx = [m for m in arrivals[0] if t_from <= m <= t_to]
    out = {}
    span = (t_to - t_from) / 1e9
    out['fan_fps'] = len(hub) / span
    iv = [(b - a) / 1e6 for a, b in zip(hub, hub[1:])]
    out['fan_interval'] = stats(iv)
    out['fan_interval_stdev_ms'] = statistics.pstdev(iv)
    out['fan_intervals_under_10ms'] = sum(1 for x in iv if x < 10.0) / len(iv)
    out['fan_intervals_over_15ms'] = sum(1 for x in iv if x > 15.0)
    wake = [(w - d) / 1e6 for d, w in REC['wake'] if t_from <= w <= t_to]
    out['wake_late'] = stats(wake)
    # compute -> socket: render entry of frame k to its hub.send, and to the sink
    rend_m = [m for _, m in REC['render']]
    lat_send, lat_rx = [], []
    for s in hub:
        k = owner(rend_m, s)
        lat_send.append((s - rend_m[k]) / 1e6)
    for r in hub_rx:
        k = owner(rend_m, r)
        lat_rx.append((r - rend_m[k]) / 1e6)
    out['fan_render_to_send'] = stats(lat_send)
    out['fan_render_to_sink'] = stats(lat_rx)
    # schedule drift: t of frame k vs the ideal grid t0 + k * period
    ts = [t for t, _ in rend]
    if len(ts) > 2:
        n = len(ts)
        period = (ts[-1] - ts[0]) / (n - 1)
        resid = [(t - (ts[0] + i * period)) * 1e3 for i, t in enumerate(ts)]
        out['grid_period_ms'] = period * 1e3
        out['grid_residual'] = stats([abs(r) for r in resid])
    # mouse: which frame each send carries, and its age when it reached the sink
    ms_sub = REC['mouse_submit']
    ms_rx = [m for m in arrivals[1] if t_from <= m <= t_to]
    out['mouse_hz'] = len(ms_rx) / span
    out['mouse_interval_ms_histogram'] = {}
    for a, b in zip(ms_rx, ms_rx[1:]):
        key = round((b - a) / 1e6)
        out['mouse_interval_ms_histogram'][key] = out['mouse_interval_ms_histogram'].get(key, 0) + 1
    ages = []
    for r in ms_rx:
        k = owner(ms_sub, r)
        if k >= 0:
            j = owner(rend_m, ms_sub[k])
            ages.append((r - rend_m[j]) / 1e6)
    out['mouse_render_to_sink'] = stats(ages)
    # deck: LCD and keys
    ds = [x for x in REC['deck_send'] if t_from <= x[2] <= t_to]
    out['deck_sends_per_s'] = len(ds) / span
    out['deck_send_duration'] = stats([(e - s) / 1e6 for _, _, s, e in ds])
    lcd = [x for x in ds if x[1]] + [x for x in REC['deck_lcd'] if t_from <= x[2] <= t_to]
    lcd.sort(key=lambda x: x[3])
    out['lcd_hz'] = len(lcd) / span
    lead = getattr(engine, 'LCD_LEAD_S', 0.0)
    out['lcd_frame_t_to_last_page'] = stats([(e - (t0 + int(t * 1e9))) / 1e6 for t, _, _, e in lcd])
    out['deck_payload_age_at_start'] = stats([(s - (t0 + int(t * 1e9))) / 1e6 for t, _, s, _ in ds])
    sub = [m for m in REC['deck_submit'] if t_from <= m <= t_to]
    out['deck_payloads_dropped'] = 1 - len(ds) / max(1, len(sub))
    sizes = [n for s, e, n in REC['lcd'] if t_from <= s <= t_to]
    out['lcd_jpeg_bytes'] = stats(sizes, 'B') if sizes else 'none'
    # what moment each device shows: sample every 1 ms, t of the frame on the wire
    fan_frames = sorted(hub_rx)
    fan_t = []
    for r in fan_frames:
        k = owner(rend_m, r)
        fan_t.append(REC['render'][k][0])
    ms_t = []
    for r in ms_rx:
        k = owner(ms_sub, r)
        j = owner(rend_m, ms_sub[k]) if k >= 0 else -1
        ms_t.append(REC['render'][j][0] if j >= 0 else None)
    lcd_end = [e for _, _, _, e in lcd]
    lcd_t = [t for t, _, _, _ in lcd]           # what the screen shows (lead included)
    if SPLIT_DECK:
        lcd_t = [t + lead for t in lcd_t]
    key_start = [s for _, _, s, _ in ds]        # keys are written at the start of a send
    key_t = [t for t, _, _, _ in ds]
    off_keys = []
    off_ms, off_lcd = [], []
    probe = t_from + int(0.5e9)
    while probe < t_to - int(0.1e9):
        f = owner(fan_frames, probe)
        m = owner(ms_rx, probe)
        c = owner(lcd_end, probe)
        if f >= 0 and m >= 0 and ms_t[m] is not None:
            off_ms.append((fan_t[f] - ms_t[m]) * 1e3)
        if f >= 0 and c >= 0:
            off_lcd.append((fan_t[f] - lcd_t[c]) * 1e3)
        q = owner(key_start, probe)
        if f >= 0 and q >= 0:
            off_keys.append((fan_t[f] - key_t[q]) * 1e3)
        probe += 1_000_000
    out['fans_ahead_of_mouse'] = stats(off_ms)
    out['fans_ahead_of_lcd'] = stats(off_lcd)
    out['fans_ahead_of_deck_keys'] = stats(off_keys)
    return out


# -- main -----------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seconds', type=float, default=20)
    ap.add_argument('--scene', default='beads')
    ap.add_argument('--switch-interval', type=float, default=None, help='sys.setswitchinterval (s)')
    ap.add_argument('--spin-ms', type=float, default=0.0, help='sleep-then-spin: spin the last N ms')
    ap.add_argument('--mouse-hz', type=float, default=None)
    ap.add_argument('--no-deck', action='store_true')
    ap.add_argument('--no-workers', action='store_true', help='skip strip/RAM/hwmon/psu-like threads')
    ap.add_argument('--page-ms', type=float, default=0.25)
    ap.add_argument('--ctrl-ms', type=float, default=0.4)
    ap.add_argument('--api-hz', type=float, default=0.0,
                    help='serve the real API in-process and GET /v1/lighting this often '
                         '(+ /v1/state 1 Hz) from another process, as an open case viewer does (8)')
    ap.add_argument('--root', type=Path, help='import orchestratorgb from here (default: this checkout)')
    ap.add_argument('--lcd-lead', type=float, default=None, help='engine.LCD_LEAD_S (prototype)')
    ap.add_argument('--out', type=Path)
    args = ap.parse_args()

    if args.switch_interval:
        sys.setswitchinterval(args.switch_interval)
    if args.mouse_hz:
        engine.MOUSE_HZ = args.mouse_hz
    if args.lcd_lead is not None:
        engine.LCD_LEAD_S = args.lcd_lead
    FakeDeckHW.page_ms, FakeDeckHW.ctrl_ms = args.page_ms, args.ctrl_ms
    TimedStop.spin_ms = args.spin_ms

    tmp = Path(tempfile.mkdtemp(prefix='synctest-'))
    portfile, sinkout = tmp / 'port', tmp / 'sink.json'
    sink = subprocess.Popen([sys.executable, str(Path(__file__).with_name('sink.py')),
                             str(portfile), str(sinkout),      # the size of a fans' frame, and of the mouse's
                             f'{HEADER.size + 3 * engine.STRAND_LEN},{HEADER.size + 3 * nightsword.LED_COUNT}'])
    while not portfile.exists() or not portfile.read_text():
        time.sleep(0.02)
    FakeHub.port = FakeMouse.port = int(portfile.read_text())

    # never launch anything from a fake deck key, never touch hardware
    shortcuts.Shortcuts.__init__.__defaults__ = (lambda *a, **k: None,)
    engine.Hub = FakeHub
    engine.timewarp.Link = FakeTimeWarp          # a hub that takes every request at once
    engine.Keyboard = None                       # the keyboard is in onboard mode live
    engine.nightsword.Nightsword = FakeMouse
    engine.mm700.MM700 = FakePad
    if hasattr(engine, 'lt100'):            # a tree with the light towers' driver
        engine.lt100.LT100 = FakeTowers
    engine.st100.Stand = FakeStand
    deckmod.Deck = FakeDeckHW
    if args.no_deck:
        engine.Deck.__init__ = lambda self, *a: (_ for _ in ()).throw(OSError('no deck'))
    case_strip.IT8297 = FakeIT8297
    ram.ENEDirect = FakeENE
    ram.word = lambda: None                      # the fake sticks are lit whatever this PC's config says of its own
    instrument_scene(args.scene)
    instrument_engine()

    state = State(tmp / 'settings.json')
    state.controls({'scene': args.scene, 'brightness_percent': 66})
    state.lighting({'keyboard': {'mode': 'onboard', 'brightness_percent': 100}})
    telemetry = Telemetry()
    telemetry.hub_frames = lambda: 95.0          # the hub acknowledges every frame
    stop = TimedStop()
    threads = [threading.Thread(target=engine.run, args=(state, telemetry, stop), name='lighting')]
    if not args.no_workers:
        threads += [threading.Thread(target=case_strip.run, args=(stop, state, telemetry), name='case-strip'),
                    threading.Thread(target=ram.run, args=(stop, state, telemetry), name='ram'),
                    threading.Thread(target=hwmon_like, args=(telemetry, stop), name='hwmon'),
                    threading.Thread(target=psu_like, args=(stop,), name='psu-listener')]
    client = None
    if args.api_hz:
        from orchestratorgb.engine.api import AppAPI, Server
        server = Server(('127.0.0.1', 0), AppAPI(state, telemetry, hardware=False), None)
        threads.append(threading.Thread(target=server.serve_forever, args=(0.25,), name='api'))
        client = subprocess.Popen([sys.executable, '-c', VIEWER_CLIENT, str(server.server_port),
                                   str(args.api_hz)])
    for t in threads:
        t.daemon = True
        t.start()
    # warm up: icon bank and backdrops built, pacing probe over
    t_start = time.monotonic()
    while time.monotonic() - t_start < 60:
        time.sleep(0.5)
        if time.monotonic() - t_start > 6 and (args.no_deck or _deck_ready()):
            break
    time.sleep(1.0)
    cpu_a = thread_cpu()
    t_from = mono()
    time.sleep(args.seconds)
    t_to = mono()
    cpu_b = thread_cpu()
    stop.set()
    if client is not None:
        client.terminate()
        server.shutdown()
    for t in threads:
        t.join(timeout=10)
    sink.wait(timeout=10)
    arrivals = json.loads(sinkout.read_text())
    result = analyse(arrivals, t_from, t_to)
    span = (t_to - t_from) / 1e9
    result['thread_cpu_pct'] = {name: round((cpu_b[name][0] - cpu_a.get(name, (0, 0))[0]) / span * 100, 1)
                                for name in cpu_b if cpu_b[name][0] - cpu_a.get(name, (0, 0))[0] > 0}
    result['thread_runqueue_wait_ms_per_s'] = {
        name: round((cpu_b[name][1] - cpu_a.get(name, (0, 0))[1]) / span * 1e3, 2)
        for name in ('lighting', 'deck', 'mouse') if name in cpu_b}
    result['loadavg'] = open('/proc/loadavg').read().split()[:3]
    result['deck_pages_per_s'] = sum(1 for m in REC['pages'] if t_from <= m <= t_to) / span
    result['variant'] = vars(args) | {'out': str(args.out) if args.out else None}
    for k, v in result.items():
        print(f'{k:30s} {v}')
    if args.out:
        args.out.write_text(json.dumps(result, indent=1, default=str))


VIEWER_CLIENT = '''
import sys, time, urllib.request
port, hz = int(sys.argv[1]), float(sys.argv[2])
base = f"http://127.0.0.1:{port}"
next_state = 0
while True:
    start = time.monotonic()
    urllib.request.urlopen(base + "/v1/lighting", timeout=2).read()
    if start >= next_state:
        urllib.request.urlopen(base + "/v1/state", timeout=2).read()
        next_state = start + 1
    time.sleep(max(0, 1 / hz - (time.monotonic() - start)))
'''


def thread_cpu():
    """utime+stime per thread name of this process, in seconds (/proc/self/task)."""
    hz = os.sysconf('SC_CLK_TCK')
    out = {}
    for tid in os.listdir('/proc/self/task'):
        try:
            name = open(f'/proc/self/task/{tid}/comm').read().strip()
            st = open(f'/proc/self/task/{tid}/stat').read().rsplit(')', 1)[1].split()
        except OSError:
            continue
        try:
            wait = int(open(f'/proc/self/task/{tid}/schedstat').read().split()[1]) / 1e9
        except (OSError, IndexError, ValueError):
            wait = 0.0
        cpu, rq = out.get(name, (0.0, 0.0))
        out[name] = (cpu + (int(st[11]) + int(st[12])) / hz, rq + wait)
    return out


def hwmon_like(telemetry, stop):
    """Stand-in for poll_hwmon's once-a-second sweep (~160 small reads). It reads
    /proc, not /sys/class/hwmon: the jc42 RAM sensors sit on the RAM's SMBus."""
    while not stop.is_set():
        rows = [open('/proc/self/stat').read() for _ in range(160)]
        telemetry.put('sensors', [{'id': str(i), 'value': len(r)} for i, r in enumerate(rows)])
        stop.wait(1)


def psu_like(stop):
    """The passive PSU listener wakes ~200 times a second (one per hub reply)."""
    while not stop.is_set():
        time.sleep(0.005)
        _ = sum(range(40))


def _deck_ready():
    for t in threading.enumerate():
        if t.name in ('deck-icons', 'deck-backdrops'):
            return False
    return any(t.name == 'deck' for t in threading.enumerate())


if __name__ == '__main__':
    main()
