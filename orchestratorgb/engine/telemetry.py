"""Timestamped observations. No API read ever opens or polls USB hardware."""
from copy import deepcopy
from fnmatch import fnmatchcase
import hashlib
import os
from pathlib import Path
import re
import threading
import time

from ..pc import build
from ..devices import mm700
from ..devices import nightsword
from ..devices import parts as shelf
from ..devices import st100
from ..devices import linkhub
from ..devices.deck.deck_view import DeckView
from ..map.linkmap import FANS
from .sync_probe import HubLatency
from ..pc.sysfs import names as listing, read_text


class Telemetry:
    def __init__(self, parts=None):
        # Which parts of the shelf this PC has (parts.py), as state.State has them: its
        # lights, and whether a power supply's readings are among its devices (devices).
        # Not told (None), every part.
        self.lights = shelf.lights(parts)
        self.psu = parts is None or 'icue-link-psu' in parts
        self.lock = threading.RLock()
        self.hub_latency = HubLatency()     # engine sends + the hub's answers (sync_probe.py)
        # What the engine is playing, set whole once a frame: (the theme, the stopwatch time it
        # was chosen at, the brightness the lights are at, Time Warp's choice, the blades' way).
        # The beat to the slaves reads it (leading.py), and the RAM's worker takes its brightness
        # from it (ram.py); None until the engine's first frame.
        self.playing = None
        # One complete optional picture for the slower case workers. Like
        # playing, this is replaced whole and never edited by a reader.
        self.case_lights = None
        self.data = {'hub': {}, 'psu': {}, 'sensors': [], 'outputs': {},
                     'link_sensors': {}, 'engine': {}, 'fan_control': {}, 'hub_frames': {}}
        # The engine's newest frame, exactly as sent: (number, monotonic time, payloads).
        self.frame_ready = threading.Condition()
        self.latest_frame = None
        self.frame_waits = []           # the number each next_frame() waits to see passed
        # Stills of the deck's own key pictures and screen, while a deck is open (deck_view.py).
        self.deck = DeckView()

    def publish_frame(self, number, t, payloads):
        """Called once per engine frame with objects the frame already built
        (never mutated afterwards), so it costs the frame loop one lock, and a
        notify only once a reader's frame has come: a reader of every third
        frame is woken for those, not for all 95 a second."""
        with self.frame_ready:
            self.latest_frame = (number, t, payloads)
            if self.frame_waits and number > min(self.frame_waits):
                self.frame_ready.notify_all()

    def next_frame(self, after, timeout=1.0):
        """The newest frame numbered above `after`, or None after `timeout`."""
        with self.frame_ready:
            self.frame_waits.append(after)
            try:
                self.frame_ready.wait_for(lambda: self.latest_frame is not None and self.latest_frame[0] > after, timeout)
            finally:
                self.frame_waits.remove(after)
            frame = self.latest_frame
        return frame if frame is not None and frame[0] > after else None

    def light_outputs(self, devices):
        """(status ok?, rendered colors) per device from the recorded outputs, by
        reference (output() replaces entries, never edits them), with snapshot()'s
        five-second staleness rule; no deep copy, so it is cheap at frame rate."""
        now = time.time()
        with self.lock:
            outputs = self.data['outputs']
            items = [outputs.get(device) for device in devices]
        return [(bool(item) and item['status'] == 'ok' and 0 <= now - item['updated_unix'] <= 5,
                 item.get('rendered_colors') if item else None) for item in items]

    def outputs(self):
        """snapshot()['outputs'] alone, with the same staleness rule, for GET
        /v1/lighting, which the viewer reads about eight times a second: a whole
        snapshot deep-copies every sensor as well (0.8 ms against 7 us, as measured on
        one PC). Each entry is a copy; its colour list is shared, since output()
        replaces entries whole and never edits them or their lists."""
        with self.lock:
            items = list(self.data['outputs'].items())
        now = time.time()
        result = {}
        for device, item in items:
            item = dict(item)
            if not 0 <= now - item['updated_unix'] <= 5:
                item.update(status='unavailable', reason='Output worker is stale')
            if item['status'] != 'ok':
                item['rendered_colors'] = None
            result[device] = item
        return result

    def put(self, key, value):
        with self.lock:
            self.data[key] = deepcopy(value)

    def hub_frames(self):
        """Color frames a second the hub acknowledged over the last second; None if unknown or stale."""
        with self.lock:
            item = self.data['hub_frames']
        if not 0 <= time.time() - item.get('updated_unix', 0) <= 2:
            return None
        return item.get('per_s')

    def output(self, device, available, colors=None, reason=None):
        with self.lock:
            previous = self.data['outputs'].get(device, {})
            self.data['outputs'][device] = {
                'status': 'ok' if available else 'unavailable',
                'updated_unix': time.time(), 'reason': reason,
                'rendered_colors': ([list(map(int, c)) for c in colors] if colors is not None
                                    else previous.get('rendered_colors'))}

    def engine(self, frames, stalls, fps, scene):
        self.put('engine', {'frames': frames, 'stalls': stalls, 'target_fps': fps,
                            'scene': scene, 'hub_latency_ms': self.hub_latency.summary(),
                            'updated_unix': time.time()})

    def fan_error(self):
        with self.lock:
            return self.data['fan_control'].get('reason') or ''

    def link_mean(self, kind, channels):
        """Mean of one LINK sensor kind ('rpm', 'temperature_c') over those channels
        reporting a fresh reading, else None. Cheap (no snapshot copy): the deck
        reads it for its gauge."""
        with self.lock:
            sensors = self.data['link_sensors']
            if not 0 <= time.time() - sensors.get('updated_unix', 0) <= 5:
                return None
            values = [c[kind]['value'] for ch, c in sensors.get('channels', {}).items()
                      if ch in channels and c.get(kind, {}).get('status') == 'ok'
                      and c[kind].get('value') is not None]
        return sum(values) / len(values) if values else None

    def fan_speeds(self, channels):
        """(how many, their speeds added up) of the LINK fans on those channels that give
        a fresh speed, and of the graphics cards' own fans as the kernel reads them
        (written by nobody here): ((fans, rpm), (cards, rpm)). Cheap, like link_mean:
        Tornado Mode's screen asks (controls.Controls.wind)."""
        with self.lock:
            sensors = self.data['link_sensors']
            fresh = 0 <= time.time() - sensors.get('updated_unix', 0) <= 5
            fans = [c['rpm']['value'] for ch, c in sensors.get('channels', {}).items()
                    if ch in channels and c.get('rpm', {}).get('status') == 'ok'
                    and c['rpm'].get('value') is not None] if fresh else []
            cards = [s['value'] for s in self.data['sensors']
                     if s['chip'] == 'amdgpu' and s['unit'] == 'rpm' and s['value'] is not None]
        return (len(fans), sum(fans)), (len(cards), sum(cards))

    def snapshot(self):
        with self.lock:
            data = deepcopy(self.data)
        now = time.time()
        for key in ('hub', 'psu', 'link_sensors', 'engine', 'fan_control', 'hub_frames'):
            item = data[key]
            if not 0 <= now - item.get('updated_unix', 0) <= 5:
                data[key] = {'status': 'unavailable', 'reason': f'{key} observations are stale or not yet available'}
        if data['psu'].get('status') != 'ok':
            data['psu']['output_watts'] = None
        elif (data['psu'].get('oldest_sample_age_seconds', 6)
              + now - data['psu']['updated_unix'] > 5):
            data['psu'] = {'status': 'unavailable', 'output_watts': None, 'input_watts': None,
                           'reason': 'PSU sensor replies are stale'}
        publication_age = now - data['link_sensors'].get('updated_unix', now)
        for channel in data['link_sensors'].get('channels', {}).values():
            for sample in channel.values():
                sample['sample_age_seconds'] += publication_age
                if sample['sample_age_seconds'] > 5:
                    sample.update(status='unavailable', value=None)
        for item in data['outputs'].values():
            if not 0 <= now - item['updated_unix'] <= 5:
                item.update(status='unavailable', reason='Output worker is stale')
            if item['status'] != 'ok':
                item['rendered_colors'] = None
        for item in data['sensors']:
            if not 0 <= now - item['updated_unix'] <= 5:
                item.update(status='unavailable', value=None)
        data['deck'] = self.deck.summary()       # {revision, page}: GET /v1/deck when it changes
        return data

    def devices(self, desired):
        data = self.snapshot()
        hub = data['hub'].get('device', {})
        sensors = data['link_sensors'].get('channels', {})
        devices = []
        for device_id, count in self.lights.items():
            item = {'id': device_id, 'name': device_id, 'led_count': count,
                    'capabilities': ['lighting'],
                    'output': data['outputs'].get(device_id, {'status': 'unavailable', 'rendered_colors': None}),
                    'lighting': desired['lighting'].get(device_id, {'mode': 'scene', 'brightness_percent': 100})}
            if device_id.startswith('fan-'):
                ch = int(device_id.split('-')[1])
                physical = hub.get('devices', {}).get(str(ch), {})
                raw = sensors.get(str(ch), {})
                item.update(name=FANS[ch][0], channel=ch, hardware_id=physical.get('deviceId'),
                            capabilities=['lighting', 'fan_speed', 'rpm', 'temperature'],
                            rpm=raw.get('rpm', {}).get('value'),
                            temperature_c=raw.get('temperature_c', {}).get('value'),
                            sensor_samples=raw, profile=physical.get('profile'),
                            speed=desired['fans'].get(device_id, {'percent': desired['fan_percent']}))
            if device_id == 'mouse':
                item.update(name='NIGHTSWORD RGB mouse', led_names=list(nightsword.LED_NAMES),
                            notes='Front, scroll wheel, palm logo, back')
            if device_id == 'headset-stand':
                item.update(name='ST100 RGB headset stand', led_names=list(st100.LED_NAMES),
                            notes='The base band clockwise from the back, the post\'s logo at index 4')
            if device_id == 'mousepad':
                item.update(name='MM700 RGB mousepad', led_names=list(mm700.LED_NAMES),
                            notes='The long edge run, the right end, the hub logo')
            if device_id == 'light-towers':
                item.update(name='LT100 Smart Lighting Towers',
                            notes="Each tower's foot band, then its strip from the bottom up; the first tower's 27 first")
            if device_id == 'deck-lcd':
                item.update(name='Stream Deck LCD background', width=720, height=384,
                            notes='Solid/background control; gauges remain visible except in off mode')
            devices.append(item)
        if self.psu:
            # Its name is this PC's own (build.py). The channel it is read from is no PC's: it is the one a
            # hub is asked for a power supply by (linkhub.SUPPLY), and stays here.
            devices.append({'id': 'psu', 'name': build.get()['names']['icue-link-psu'], 'capabilities': ['power', 'rpm', 'temperature'],
                            'telemetry': data['psu'], 'rpm': sensors.get('25', {}).get('rpm', {}).get('value'),
                            'temperature_c': sensors.get('25', {}).get('temperature_c', {}).get('value')})
        gpus = {}
        for sensor in data['sensors']:
            if sensor['chip'] == 'amdgpu':
                gpus.setdefault(sensor['device_path'], []).append(sensor)
        for location, readings in sorted(gpus.items()):
            address = location.rsplit('/', 1)[-1]
            rpm = next((s['value'] for s in readings if s['unit'] == 'rpm'), None)
            temperature = next((s['value'] for s in readings if s['unit'] == '°C' and s['name'] == 'edge'), None)
            devices.append({'id': 'gpu-' + address, 'name': 'AMD GPU ' + address,
                            'capabilities': ['rpm', 'temperature', 'power'],
                            'rpm': rpm, 'temperature_c': temperature, 'sensors': readings})
        return devices


_HWMON_UNITS = {'temp': ('°C', 1000), 'fan': ('rpm', 1), 'in': ('V', 1000),
                'power': ('W', 1_000_000), 'freq': ('Hz', 1)}
_HWMON_LINK = re.compile(r'/(?:hwmon/)?hwmon\d+$')
_HWMON_INPUT = re.compile(r'(temp|fan|in|power|freq)(\d+)_(input|average)')


def hwmon_sensors(root=Path('/sys/class/hwmon')):
    """Read kernel-exported values only; no bus scans, no sysfs writes.

    IDs use the physical device path (without transient hwmonN), chip and input.
    The same files as through pathlib, read with plain system calls (sysfs.py):
    a pass costs about half the CPU.
    """
    result = []
    units = _HWMON_UNITS
    try:
        found = [name for name in listing(root) if fnmatchcase(name, 'hwmon*')]   # sorted(root.glob('hwmon*'))
    except OSError:
        found = []
    for name in found:
        directory = root / name
        where = os.fspath(directory)
        try:
            chip = read_text(f'{where}/name').strip()
        except OSError:
            continue
        location = _HWMON_LINK.sub('', str(directory.resolve()))
        identity = hashlib.sha256(location.encode()).hexdigest()[:12]
        try:
            entries = listing(where)
        except OSError:
            continue
        for entry in entries:
            match = _HWMON_INPUT.fullmatch(entry)
            if not match:
                continue
            unit, divisor = units[match[1]]
            source = f'{where}/{entry}'
            try:
                label = read_text(f'{where}/{match[1]}{match[2]}_label').strip()
            except OSError:
                label = entry                       # its stem: these names have no suffix
            try:
                value = int(read_text(source).strip()) / divisor
                if match[1] != 'temp' and value < 0:
                    raise ValueError('negative measurement')
                status = 'ok'
            except (OSError, ValueError):
                value, status = None, 'unavailable'
            result.append({'id': f'{chip}-{identity}-{entry}', 'chip': chip, 'name': label,
                           'source': source, 'device_path': location, 'unit': unit,
                           'value': value, 'status': status, 'updated_unix': time.time(),
                           'writable': False})
    return result


def poll_hub(state, telemetry, stop, stage):
    """Tell the API of the twelve fans' hub and of their speeds, once a second and at
    once when the settings change. Nothing is sent from here: the keeper holds the hub
    and sets each fan's speed from the same settings (state.State.fan_numbers), and the
    stage says what the hub is and which speeds it took (stage.Stage).

    `hub`: the hub by its serial's two ends, its firmware and what is plugged in by
    channel, while it is held. `fan_control`: `ok` with the command the hub's speeds
    stand for (`acknowledged`: until the hub has taken a new command's speeds it is the
    one before, and the API calls that pending); `unavailable` with the reason while no
    hub is held, or while the keeper holds every fan up because a reading is missing."""
    acknowledged = None
    while not stop.is_set():
        state.changed.clear()
        desired = state.fans_wanted()       # the settings, or every fan at its most (Tornado Mode)
        command = {key: desired[key] for key in ('fan_percent', 'fans')}
        numbers = {ch: max(linkhub.FAN_FLOOR, percent) for ch, percent in state.fan_numbers().items()}
        name, sent, loud = stage.client, stage.sent, stage.loud
        if name is None:
            acknowledged = None
            telemetry.put('fan_control', {'status': 'unavailable', 'reason': stage.reason or 'the hub is not held',
                                          'updated_unix': time.time()})
        else:
            telemetry.put('hub', {'status': 'ok', 'updated_unix': time.time(),
                                  'device': {'serial': name, 'firmware': stage.firmware,
                                             'devices': {str(device.channel): {'deviceId': linkhub.short(device.id), 'name': device.name,
                                                                               'profile': None}
                                                         for device in stage.devices}}})
            if loud is not None:
                telemetry.put('fan_control', {'status': 'unavailable', 'reason': loud, 'updated_unix': time.time()})
            else:
                if sent == numbers:
                    acknowledged = command
                if acknowledged is None:
                    telemetry.put('fan_control', {'status': 'unavailable', 'updated_unix': time.time(),
                                                  'reason': "the hub has not taken the fans' speeds yet"})
                else:
                    telemetry.put('fan_control', {'status': 'ok', 'acknowledged': acknowledged, 'updated_unix': time.time(),
                                                  **({'tornado': True} if state.blast else {})})
        state.changed.wait(1 if acknowledged == command or name is None else 0.1)


def poll_hwmon(telemetry, stop):
    while not stop.is_set():
        telemetry.put('sensors', hwmon_sensors())
        stop.wait(1)
