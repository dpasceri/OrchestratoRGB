"""Lossless viewer frames and a shared, demand-driven read-only publisher."""
import base64
from copy import deepcopy
from itertools import chain
import json
import math
import re
import threading
import time

from ..devices.deck import deck_press


def _valid(colors, count):
    return (isinstance(colors, list) and len(colors) == count
            and all(isinstance(rgb, list) and len(rgb) == 3
                    and all(type(c) is int and 0 <= c <= 255 for c in rgb) for rgb in colors))


_LISTS, _TRIPLES, _INTS = {list}, {3}, {int}


def pixel_bytes(colors, count):
    """The colours as bytes (R, G, B per LED) when valid_pixels holds, else None.
    The same test, made in C when every LED is a plain list (always so in the
    engine's JSON): a sampled frame of 585 LEDs takes 0.11 ms instead of 0.34.
    Anything else gets the test channel by channel."""
    if type(colors) is list and len(colors) == count and set(map(type, colors)) <= _LISTS:
        if colors and set(map(len, colors)) != _TRIPLES:
            return None
        flat = list(chain.from_iterable(colors))
        if flat and set(map(type, flat)) != _INTS:      # whole numbers only, never True or 2.0
            return None
        try:
            return bytes(flat)
        except ValueError:                              # a channel outside 0-255
            return None
    return bytes(c for rgb in colors for c in rgb) if _valid(colors, count) else None


def valid_pixels(colors, count):
    return pixel_bytes(colors, count) is not None


def compact_colors(snapshot):
    """Little-endian availability mask, 328 fan RGBs, 13 strip RGBs, one tail RGB."""
    pixels, mask = bytearray(), 0
    groups = [(fan['status'] == 'ok', fan['colors'], fan['led_count']) for fan in snapshot['fans']]
    strip = snapshot['case_strip']
    groups += [(strip['status'] == 'ok', strip['colors'], 13),
               (strip['tail_status'] == 'ok', [strip['tail_color']], 1)]
    for bit, (available, colors, count) in enumerate(groups):
        data = pixel_bytes(colors, count) if available else None
        if data is not None:
            mask |= 1 << bit
            pixels += data
        else:
            pixels.extend(bytes(count * 3))
    return base64.b64encode(mask.to_bytes(2, 'little') + pixels).decode('ascii')


def light_fields(lighting, device_id):
    """(observed, desired) dicts for one light; malformed engine entries read as empty."""
    entry = lighting.get(device_id)
    entry = entry if isinstance(entry, dict) else {}
    return tuple(entry.get(key) if isinstance(entry.get(key), dict) else {} for key in ('observed', 'desired'))


def lighting_frame(layout, lighting):
    """Every light's LEDs, sized and ordered by the layout with the same revision.

    Version byte 1, the layout's 4-byte revision, an availability bit per light
    (bit i of byte i//8), then each light's RGBs; unavailable lights are zero-filled.
    """
    devices = layout['devices']
    mask, pixels = bytearray((len(devices) + 7) // 8), bytearray()
    for i, device in enumerate(devices):
        observed, _ = light_fields(lighting, device['id'])
        colors = observed.get('rendered_colors')
        data = pixel_bytes(colors, device['led_count']) if observed.get('status') == 'ok' else None
        if data is not None:
            mask[i // 8] |= 1 << (i % 8)
            pixels += data
        else:
            pixels.extend(bytes(device['led_count'] * 3))
    return base64.b64encode(bytes([1]) + bytes.fromhex(layout['revision']) + mask + pixels).decode('ascii')


def lighting_state(layout, lighting):
    """Why each light is or is not lit: its mode and the engine's status and reason."""
    devices = {}
    for device in layout['devices']:
        observed, desired = light_fields(lighting, device['id'])
        devices[device['id']] = {'mode': desired.get('mode'),
                                 'status': observed.get('status', 'unavailable'),
                                 'reason': observed.get('reason') if lighting else 'Engine unavailable'}
    return {'revision': layout['revision'], 'devices': devices}


# The deck's stills (the engine's GET /v1/deck and /v1/deck/screen, deck_view.py):
# pictures the app drew for its keys and screen, never anything read back from
# the deck, never a press. Passed on only in this shape, anything else as none.
DECK_KEYS = 12
DECK_PAGES = ('main', 'themes', 'time-warp', 'number-pad')   # the number pad's page is drawn; nothing on it has a name
DIAL_SETS = ('brightness', 'blades', 'fans')
NO_DECK = {'revision': None, 'present': False, 'page': None, 'level': None, 'keys': [None] * DECK_KEYS,
           'names': [None] * DECK_KEYS, 'dials': {}}
NO_DECK_SCREEN = {'revision': None, 'jpeg': None, 'width': None, 'height': None}
STILL_MAX = 32768          # base64 characters a key's still may have (an 80 px JPEG: 1 to 5 K)
SCREEN_MAX = 131072        # and the screen's (240 x 128: about 10 K)
_BASE64 = re.compile(r'[A-Za-z0-9+/]+={0,2}')


def _revision(value):
    return value if isinstance(value, str) and len(value) <= 64 else None


def _press_names(names):
    """The app's name for each key a press may name (deck_press.KEYS), null for any other."""
    if not isinstance(names, list) or len(names) != DECK_KEYS:
        return [None] * DECK_KEYS
    return [name if type(name) is str and name in deck_press.KEYS else None for name in names]


def _press_dials(dials):
    """The dials a press may turn (deck_press.DIALS) and what each sets now, in words."""
    if not isinstance(dials, dict):
        return {}
    return {dial: {'sets': entry['sets'], 'value': entry['value']} for dial, entry in dials.items()
            if dial in deck_press.DIALS and isinstance(entry, dict) and entry.get('sets') in DIAL_SETS
            and isinstance(entry.get('value'), str) and 0 < len(entry['value']) <= 40}


def deck_event(value):
    """GET /v1/deck's answer as the `deck` event: {revision, present, page,
    level, keys: twelve nulls or base64 JPEG stills, names: what a press calls
    each key (null for one that cannot be pressed), dials: what the dials a
    press may turn set}; not present when the deck is missing or the answer is
    not that shape."""
    if not isinstance(value, dict):
        return NO_DECK
    revision, keys, level, page = _revision(value.get('revision')), value.get('keys'), value.get('level'), value.get('page')
    if (value.get('present') is not True or page not in DECK_PAGES or type(level) not in (int, float)
            or not math.isfinite(level) or not isinstance(keys, list) or len(keys) != DECK_KEYS
            or not all(key is None or (isinstance(key, str) and len(key) <= STILL_MAX and _BASE64.fullmatch(key))
                       for key in keys)):
        return {**NO_DECK, 'revision': revision}
    return {'revision': revision, 'present': True, 'page': page, 'level': min(1.0, max(0.0, float(level))), 'keys': keys,
            'names': _press_names(value.get('names')), 'dials': _press_dials(value.get('dials'))}


def deck_screen_event(value):
    """GET /v1/deck/screen's answer as the `deck-screen` event: {revision, jpeg,
    width, height}, every field null when there is no picture."""
    if not isinstance(value, dict):
        return NO_DECK_SCREEN
    jpeg, width, height = value.get('jpeg'), value.get('width'), value.get('height')
    if not (isinstance(jpeg, str) and len(jpeg) <= SCREEN_MAX and _BASE64.fullmatch(jpeg)
            and type(width) is int and type(height) is int and 0 < width <= 720 and 0 < height <= 384):
        return NO_DECK_SCREEN
    return {'revision': _revision(value.get('revision')), 'jpeg': jpeg, 'width': width, 'height': height}


def remaining_motion(value, elapsed_ms):
    value = deepcopy(value)
    for fan in value['fans']:
        for sample, key in [(fan, 'rpm'), (fan.get('temperature_c'), 'value')]:
            if sample is None:
                continue
            sample['valid_for_ms'] = max(0, sample['valid_for_ms'] - elapsed_ms)
            if not sample['valid_for_ms']:
                sample[key], sample['status'] = None, 'unavailable'
    return value


class LiveFeed:
    """One sampler per topic, independent of viewer count; no queued frames.

    With `push_frames`, lighting frames come from the engine as it makes them
    (see Server.push_frames) and the colour sampler stops sending `lighting`
    while they do; it falls back to sampling when the push stream is gone.
    `color_delay(interval)` may set when the next colour sample is taken. A
    sampled value may come as a function that makes it, called only if it is
    sent (Server.stream_colors' `lighting`)."""
    def __init__(self, read_colors, read_motion, read_layout, read_usb, read_memory=None, read_gpus=None, read_cpu=None,
                 push_frames=None, color_delay=None, read_screen=None, read_display=None, read_deck=None, read_deck_screen=None,
                 read_machines=None, read_screen_pictures=None):
        self.read_colors, self.read_motion, self.read_layout = read_colors, read_motion, read_layout
        self.read_usb, self.read_memory, self.read_gpus, self.read_cpu = read_usb, read_memory, read_gpus, read_cpu
        self.read_screen, self.read_display = read_screen, read_display
        self.read_deck, self.read_deck_screen = read_deck, read_deck_screen
        self.read_machines, self.read_screen_pictures = read_machines, read_screen_pictures
        self.push_frames, self.color_delay = push_frames, color_delay
        self.condition = threading.Condition()
        self.clients = self.revision = self.epoch = 0
        self.latest, self.checked = {}, {}
        self.closed, self.started = False, False
        self.pushed = 0.0          # monotonic time of the last pushed frame

    def subscribe(self):
        with self.condition:
            if self.closed:
                raise RuntimeError('Viewer feed is closed')
            if not self.clients:
                self.epoch += 1
                self.latest.clear()
                self.checked.clear()
            self.clients += 1
            if not self.started:
                self.started = True
                for name, interval in [('colors', .125), ('motion', 1.0)]:
                    threading.Thread(target=self._run, args=(name, interval), daemon=True,
                                     name='viewer-' + name).start()
                if self.push_frames:
                    threading.Thread(target=self._push, daemon=True, name='viewer-push').start()
            self.condition.notify_all()

    def pushing(self):
        return time.monotonic() - self.pushed < 0.5

    def publish_frame(self, layout, clock, frame):
        """One pushed frame: its layout when new, then `lighting-clock` and
        `lighting` together, so a reader always gets the clock of its frame."""
        now = time.monotonic()
        with self.condition:
            if self.closed or not self.clients:
                return False
            self.pushed = self.checked['lighting'] = now
            old = self.latest.get('lighting-layout')
            if old is None or old[1] != layout:
                self.revision += 1
                self.latest['lighting-layout'] = (self.revision, layout, now)
            old = self.latest.get('lighting')
            if old is None or old[1] != frame:
                self.revision += 1
                self.latest['lighting-clock'] = (self.revision, clock, now)
                self.revision += 1
                self.latest['lighting'] = (self.revision, frame, now)
                self.condition.notify_all()
            return True

    def _push(self):
        while True:
            with self.condition:
                self.condition.wait_for(lambda: self.closed or self.clients > 0)
                if self.closed:
                    return
            try:
                self.push_frames(self.publish_frame)
            except Exception:     # an engine without the push stream, or a restart
                pass
            with self.condition:
                self.condition.wait_for(lambda: self.closed or not self.clients, timeout=5)

    def unsubscribe(self):
        with self.condition:
            self.clients -= 1
            self.condition.notify_all()

    def close(self):
        with self.condition:
            self.closed = True
            self.condition.notify_all()

    def _publish(self, name, value, sampled, epoch):
        with self.condition:
            if self.closed or not self.clients or epoch != self.epoch:
                return
            self.checked[name] = sampled
            old = self.latest.get(name)
            # Motion carries relative expiry, so renew it even at constant RPM.
            if name == 'motion' or old is None or old[1] != value:
                self.revision += 1
                self.latest[name] = (self.revision, value, sampled)
                self.condition.notify_all()

    def publish_now(self, name, value):
        """A topic's value from outside the samplers (the push relay learning of new
        deck stills), for the readers there are now: sent on only when it changed."""
        with self.condition:
            epoch = self.epoch
        self._publish(name, value, time.monotonic(), epoch)

    def _run(self, name, interval):
        while True:
            with self.condition:
                self.condition.wait_for(lambda: self.closed or self.clients > 0)
                if self.closed:
                    return
                epoch = self.epoch
            start = time.monotonic()
            if name == 'colors':
                # One lighting read feeds the legacy frame and the self-describing lighting events.
                for topic, value in self.read_colors().items():
                    # Pushed frames are newer than any sample: never send an older one after them.
                    if topic == 'lighting' and self.pushing():
                        continue
                    if callable(value):
                        value = value()
                    self._publish(topic, value, start, epoch)
                if self.color_delay:     # seconds from now until the next sample
                    interval = self.color_delay(.125) + (time.monotonic() - start)
            else:
                self._publish('motion', self.read_motion(), start, epoch)
                self._publish('layout', self.read_layout(), time.monotonic(), epoch)
                # Which USB socket each device is in: sent again only when it changes.
                self._publish('usb', self.read_usb(), time.monotonic(), epoch)
                # Which stick is in which DIMM slot: fixed while the PC runs, so sent once a connection.
                if self.read_memory:
                    self._publish('memory', self.read_memory(), time.monotonic(), epoch)
                # Which graphics cards the PC sees: sent again only when it changes.
                if self.read_gpus:
                    self._publish('gpus', self.read_gpus(), time.monotonic(), epoch)
                # The processor's temperature, to the degree: sent again only when it changes.
                if self.read_cpu:
                    self._publish('cpu', self.read_cpu(), time.monotonic(), epoch)
                # What the monitor's glass shows as far as the app knows (after motion,
                # whose engine read gives it the scene): sent again only when it changes.
                if self.read_screen:
                    self._publish('screen', self.read_screen(), time.monotonic(), epoch)
                # Which card socket each monitor is on: sent again only when it changes.
                if self.read_display:
                    self._publish('display', self.read_display(), time.monotonic(), epoch)
                # The deck's key stills (after motion, whose engine read names their
                # revision) and its screen's still: each sent again only when it changes.
                if self.read_deck:
                    self._publish('deck', self.read_deck(), time.monotonic(), epoch)
                if self.read_deck_screen:
                    self._publish('deck-screen', self.read_deck_screen(), time.monotonic(), epoch)
                # The paired slaves' placed devices, for the 3D view: sent again only when a map changes.
                if self.read_machines:
                    self._publish('machines', self.read_machines(), time.monotonic(), epoch)
                # The pictures a slave's cooler screen shows, small, a sheet a theme (after machines, which
                # says whether any slave has such a screen): sent again only when the pictures change.
                if self.read_screen_pictures:
                    self._publish('machine-screen-pictures', self.read_screen_pictures(), time.monotonic(), epoch)
            with self.condition:
                self.condition.wait_for(lambda: self.closed or not self.clients or self.epoch != epoch,
                                        timeout=max(0, interval - (time.monotonic() - start)))

    def wait(self, cursor, timeout=1):
        with self.condition:
            self.condition.wait_for(lambda: self.closed or any(item[0] > cursor for item in self.latest.values()), timeout)
            now = time.monotonic()
            updates = []
            for name, (revision, value, sampled) in self.latest.items():
                if revision <= cursor:
                    continue
                if name == 'motion':
                    value = remaining_motion(value, max(0, int((now - sampled) * 1000)))
                updates.append((revision, name, value))
            age = now - self.checked['lighting'] if 'lighting' in self.checked else None
            return sorted(updates), None if age is None else max(0, int(age * 1000)), self.closed


# Binary frames travel as bare base64; everything else as JSON.
RAW_EVENTS = ('colors', 'lighting')


def event_bytes(name, value):
    data = value if name in RAW_EVENTS else json.dumps(value, allow_nan=False, separators=(',', ':'))
    return f'event: {name}\nid: {int(time.monotonic() * 1000)}\ndata: {data}\n\n'.encode()
