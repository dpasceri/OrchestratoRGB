"""Validated desired state. The API and physical dials use the same setters.

The fans' dial has three ways: `fan_dial` is {'way': 'pc1' | 'pc2' | 'sync', 'pc1': n,
'pc2': n, 'sync': n}. 'pc1' is this PC's own number and 'pc2' the slaves'. SYNC has one
for both, and it is not kept from one time to the next: the dial coming into the way
sync puts that number at SYNC_STARTS (50), and the dial leaving it leaves both PCs' own
numbers at what it then was. This PC's fans turn at `fan_percent`, which is always the
number of the way that stands for them: 'sync' in the way sync, 'pc1' in the other two.
So whatever reads `fan_percent` reads the number that stands for them, and a write to
it sets that number. A slave's fans are told second_percent(): 'sync' in the way sync,
else 'pc2'.
The dial is kept in a file of its own beside the settings (fan-dial.json), so the
settings file keeps its shape."""
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import tempfile
import threading

from ..devices import parts as shelf
from ..map.linkmap import FANS

def state_dir():
    """Where this machine keeps what is its own and never in git: its settings, its config,
    its role, its pairing and its map, all in the one folder. The rule is pair.state_dir()'s,
    written out here so that this file loads nothing of the line between the PCs
    (tests/test_app.py holds the two alike): on Linux $XDG_STATE_HOME/rgb, or
    ~/.local/state/rgb where that is not set; on Windows the folder the pairing, the map and
    the keeper use, %LOCALAPPDATA%\\rgb-hardware."""
    if os.name == 'nt':
        return Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'rgb-hardware'
    return Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local' / 'state') / 'rgb'


STATE_DIR = state_dir()         # as this program was started; the app takes another with --state-dir
# Every light the project knows, of every part on its shelf (parts.py), in the order they are
# listed and streamed. Which of them a PC has is that PC's own: State.lights.
LIGHTS = shelf.lights()
ONBOARD = ('keyboard', 'mouse', 'headset-stand', 'mousepad', 'light-towers', 'board')     # lights with their own lighting to hand back to


def atomic_json(path, value, mode=0o600):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + '.', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            os.fchmod(stream.fileno(), mode)
            json.dump(value, stream, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'{name} must be an integer from {low} to {high}')
    return value


def fields(value, allowed, required=()):
    if not isinstance(value, dict) or set(value) - set(allowed) or not set(required) <= set(value):
        raise ValueError(f'Expected an object with fields: {", ".join(allowed)}')


def rgb(value):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError('Each color must be [red, green, blue]')
    return [integer(v, 0, 255, 'color channel') for v in value]


def fan_setting(value):
    fields(value, ('percent', 'profile'))
    if set(value) == {'percent'}:
        return {'percent': integer(value['percent'], 10, 100, 'percent')}
    if set(value) == {'profile'} and isinstance(value['profile'], str):
        if re.fullmatch(r'[A-Za-z0-9]{1,64}', value['profile']):
            return dict(value)
    raise ValueError('Supply either percent (10–100) or an existing profile name')


FAN_WAYS = ('pc1', 'pc2', 'sync')      # the fans' dial: this PC's own number, the slaves', one for both
FAN_LEAST = 10                          # the least any of the three numbers may be
SYNC_STARTS = 50                        # what the one number for both is whenever the dial comes into the way sync


def fan_dial(value):
    """A fans' dial as it is kept: its way and its three numbers, or ValueError."""
    fields(value, ('way', *FAN_WAYS), ('way', *FAN_WAYS))
    if value['way'] not in FAN_WAYS:
        raise ValueError('way must be pc1, pc2 or sync')
    return {'way': value['way'], **{way: integer(value[way], FAN_LEAST, 100, way) for way in FAN_WAYS}}


def own_way(dial):
    """Which of the dial's numbers this PC's own fans turn at."""
    return 'sync' if dial['way'] == 'sync' else 'pc1'


def light_setting(device, value):
    if device not in LIGHTS:
        raise KeyError(device)
    fields(value, ('mode', 'color', 'pixels', 'brightness_percent'), ('mode',))
    mode = value['mode']
    result = {'mode': mode, 'brightness_percent': integer(value.get('brightness_percent', 100), 0, 100, 'brightness_percent')}
    if mode == 'solid' and 'color' in value and 'pixels' not in value:
        result['color'] = rgb(value['color'])
    elif mode == 'pixels' and 'pixels' in value and 'color' not in value and device != 'deck-lcd':
        pixels = value['pixels']
        if not isinstance(pixels, list) or len(pixels) != LIGHTS[device]:
            raise ValueError(f'{device} needs exactly {LIGHTS[device]} pixels')
        result['pixels'] = [rgb(c) for c in pixels]
    elif mode in ('scene', 'off', 'onboard') and not ({'color', 'pixels'} & value.keys()):
        # onboard: the app stops driving it and leaves its own lighting (the keyboard's, the
        # headset stand's, the mouse's, the mousepad's and the light towers' stored hardware
        # mode, the board chip's own colour cycle)
        if mode == 'onboard' and device not in ONBOARD:
            raise ValueError('Only the keyboard, mouse, headset stand, mousepad, light towers and motherboard have their own lighting to hand back to')
    else:
        raise ValueError('Use scene, off, solid + color, or pixels + a complete pixel array '
                         '(the keyboard, mouse, headset stand, mousepad, light towers and motherboard also accept onboard)')
    return result


class State:
    def __init__(self, path=STATE_DIR / 'settings.json', parts=None):
        self.path = Path(path) if path is not None else None
        # Which parts of the shelf this PC has (parts.py), and so which lights. app.py says
        # (its config's `parts`); not told (None) it is every part, the shelf whole, as a
        # test or a tool has it. A light of a part this PC has not is one it does not know:
        # nothing is set for it here and none of it is told (told), and what the settings
        # file holds for it from before is read as ever and stays in the file as it is.
        self.parts = shelf.NAMES if parts is None else shelf.named(parts)
        self.lights = shelf.lights(self.parts)
        self.lock = threading.RLock()
        self.changed = threading.Event()
        # Tornado Mode (tornado.py): every fan at its most while this is set (blow).
        # Never kept: it is off after a restart, and no setting is changed by it, so
        # every fan is back where it stood the moment it is cleared.
        self.blast = False
        self.dial_path = self.path.with_name('fan-dial.json') if self.path else None
        self.data = {'scene': 'beads', 'brightness_percent': 100, 'fan_percent': 50,
                     'fans': {}, 'lighting': {}}
        if self.path and self.path.exists():
            saved = json.loads(self.path.read_text())
            fields(saved, self.data, self.data)
            from ..themes.anims import SCENES
            if isinstance(saved['scene'], str) and saved['scene'] not in SCENES:
                # The theme the lights were on is one this PC no longer has: a theme of its own taken out of
                # its folder or made not live (themes/own.py), or one a newer version of the project has not.
                # The standing theme, said once, and kept in the file like any setting: never a PC whose app
                # cannot start for it.
                print(f"settings: the lights were on {saved['scene']!r}, which is no theme here now: they are on "
                      f"{self.data['scene']} instead", flush=True)
                saved['scene'] = self.data['scene']
            self.validate_controls({k: saved[k] for k in ('scene', 'brightness_percent', 'fan_percent')})
            if not isinstance(saved['fans'], dict) or not isinstance(saved['lighting'], dict):
                raise ValueError('Invalid saved fan or lighting settings')
            for key, value in saved['fans'].items():
                self.validate_fan_id(key)
                fan_setting(value)
            for key, value in saved['lighting'].items():
                light_setting(key, value)
            self.data = saved
        # The dial: as it was kept, or every number where the fans stand. Whatever the
        # file says, this PC's fans go on at the settings' fan_percent: that number
        # is put into the dial, never the other way round.
        dial = {'way': 'pc1', 'pc1': self.data['fan_percent'], 'pc2': 50, 'sync': self.data['fan_percent']}
        if self.dial_path and self.dial_path.exists():
            try:
                dial = fan_dial(json.loads(self.dial_path.read_text()))
            except (OSError, ValueError, TypeError, KeyError):
                pass                            # a dial file that is not one: the dial starts anew
        dial[own_way(dial)] = self.data['fan_percent']
        self.data['fan_dial'] = dial
        if self.path:
            atomic_json(self.path, self.kept(self.data))
            atomic_json(self.dial_path, dial)

    @staticmethod
    def validate_controls(value):
        from ..themes.anims import SCENES
        fields(value, ('scene', 'brightness_percent', 'fan_percent'))
        if not value:
            raise ValueError('Supply at least one control')
        if 'scene' in value and (not isinstance(value['scene'], str) or value['scene'] not in SCENES):
            raise ValueError('Unknown scene')
        for key, low in (('brightness_percent', 0), ('fan_percent', 10)):
            if key in value:
                integer(value[key], low, 100, key)

    @staticmethod
    def validate_fan_id(device):
        if device not in {f'fan-{ch}' for ch in FANS}:
            raise KeyError(device)

    def told(self, data):
        """`data`, a copy of the state, as it is told to whoever asks: without what is kept
        for a light or a fan this PC has not. With every part it is `data` as it came."""
        if len(self.lights) != len(LIGHTS):
            for kept in ('lighting', 'fans'):
                data[kept] = {device: value for device, value in data[kept].items() if device in self.lights}
        return data

    def snapshot(self):
        with self.lock:
            return self.told(deepcopy(self.data))

    def view(self):
        """Read-only frame view. Commits replace the entire tree, never edit it,
        so no lock: the frame loop never waits on a settings write's fsync."""
        return self.data

    @staticmethod
    def kept(data):
        """What the settings file holds of the state: all but the fans' dial."""
        return {key: value for key, value in data.items() if key != 'fan_dial'}

    def commit(self, new):
        # Hold lock through persistence: an HTTP 202 always means durable acceptance.
        # The dial's file first. When the settings then cannot be written, the dial's
        # file is put back as it was, so what was not accepted is not there after a
        # restart either: the next start would put back the settings' fan_percent
        # (__init__), but not the dial's way.
        if self.path:
            moved = new['fan_dial'] != self.data['fan_dial']
            if moved:
                atomic_json(self.dial_path, new['fan_dial'])
            if self.kept(new) != self.kept(self.data):
                try:
                    atomic_json(self.path, self.kept(new))
                except BaseException:
                    if moved:
                        atomic_json(self.dial_path, self.data['fan_dial'])
                    raise
        self.data = new
        self.changed.set()
        return self.told(deepcopy(new))

    def _others_fans(self, fans):
        """What `fans` keeps for fans this PC has not: it stays through a command for all
        of this PC's. Nothing, with every part."""
        return {device: setting for device, setting in fans.items() if device not in self.lights}

    def _own_fans(self, new, percent):
        """This PC's fans to `percent`, as one command for all of them: the number of
        the dial's way that stands for them, and no fan keeps a setting of its own."""
        new['fan_percent'] = percent
        new['fan_dial'][own_way(new['fan_dial'])] = percent
        new['fans'] = self._others_fans(new['fans'])  # global fan command / right dial resets individual overrides

    def controls(self, value):
        self.validate_controls(value)
        with self.lock:
            new = deepcopy(self.data)
            new.update(value)
            if 'fan_percent' in value:
                self._own_fans(new, value['fan_percent'])
            return self.commit(new)

    def dial(self, way=None, number=None, of=None):
        """The fans' dial moved: `way`, the way it now stands in, and/or `number`, the
        new number of the way `of` (the way that stands when not said). Coming into
        the way sync, both PCs go to SYNC_STARTS; leaving it, both keep what it stood
        at as their own. This PC's fans follow when theirs is the number that
        changed, or when the way's change gave them another. ValueError for a way or
        a number that is not one."""
        with self.lock:
            new = deepcopy(self.data)
            dial = new['fan_dial']
            if way is not None:
                if way not in FAN_WAYS:
                    raise ValueError('way must be pc1, pc2 or sync')
                if way == 'sync' and dial['way'] != 'sync':
                    dial['sync'] = SYNC_STARTS                  # into sync: both go to 50, every time
                elif way != 'sync' and dial['way'] == 'sync':
                    dial['pc1'] = dial['pc2'] = dial['sync']    # out of sync: each keeps what it left at
                dial['way'] = way
            if number is not None:
                of = dial['way'] if of is None else of
                if of not in FAN_WAYS:
                    raise ValueError('way must be pc1, pc2 or sync')
                dial[of] = integer(number, FAN_LEAST, 100, of)
            if dial[own_way(dial)] != new['fan_percent']:
                self._own_fans(new, dial[own_way(dial)])
            if new == self.data:
                return self.told(deepcopy(new))
            return self.commit(new)

    def blow(self, on):
        """Tornado Mode goes on or off (controls.Controls._storm): while it is on, this
        PC's fans are sent 100 % whatever is set for them (fans_wanted), a slave's are
        told 100 (second_percent), and the graphics cards' are driven to their most
        (cardfans.run). Nothing that is kept changes."""
        with self.lock:
            if self.blast != bool(on):
                self.blast = bool(on)
                self.changed.set()

    def fan_number(self):
        """This PC's own fan number as its fans are to be sent it now: the settings'
        fan_percent, or 100 while Tornado Mode blows. fans_wanted()'s rule for that one
        number, with nothing copied and no lock (commits replace the whole tree), for
        whoever asks often (the keeper of a PC's own hubs: ownshow.py)."""
        return 100 if self.blast else self.data['fan_percent']

    def fan_numbers(self):
        """Each of this PC's twelve fans' own number as it is to be sent it now, by its
        channel: what was set for that fan alone, else the settings' fan_percent; every
        fan 100 while Tornado Mode blows. fans_wanted()'s rule fan by fan, with no lock
        and nothing of the settings copied, for whoever asks often (the keeper of the
        fans' hub). A fan whose setting has no percent of its own (a fan curve, which the
        app does not keep) turns at fan_percent."""
        data = self.data
        if self.blast:
            return dict.fromkeys(FANS, 100)
        fans, usual = data['fans'], data['fan_percent']
        return {ch: fans.get(f'fan-{ch}', {}).get('percent', usual) for ch in FANS}

    def fans_wanted(self):
        """What this PC's fans on the hub are to be sent now: the settings, or, while
        Tornado Mode blows, every one of them at 100 % and none on a setting of its own."""
        with self.lock:
            wanted = deepcopy(self.data)
            if self.blast:
                wanted['fan_percent'], wanted['fans'] = 100, {}
            return wanted

    def second_percent(self, least=20):
        """What a slave's fans are told: the dial's number for them, and never under
        `least` (a slave runs no fan slower); 100 while Tornado Mode blows."""
        if self.blast:
            return 100
        dial = self.data['fan_dial']
        return max(least, dial['sync' if dial['way'] == 'sync' else 'pc2'])

    def known(self, device):
        """`device`, a light this PC has; KeyError for one of a part it has not, as for one
        nobody knows."""
        if device not in self.lights:
            raise KeyError(device)
        return device

    def fan(self, device, value):
        if device is not None:
            self.validate_fan_id(device)
            self.known(device)
        setting = fan_setting(value)
        with self.lock:
            new = deepcopy(self.data)
            if device is None:
                if 'percent' in setting:
                    self._own_fans(new, setting['percent'])
                else:
                    new['fans'] = {**self._others_fans(new['fans']),
                                   **{f'fan-{ch}': setting for ch in FANS if f'fan-{ch}' in self.lights}}
            else:
                new['fans'][device] = setting
            return self.commit(new)

    def lighting(self, changes):
        if not isinstance(changes, dict) or not changes:
            raise ValueError('Supply an object keyed by lighting device ID')
        checked = {self.known(device): light_setting(device, value) for device, value in changes.items()}
        with self.lock:
            new = deepcopy(self.data)
            new['lighting'].update(checked)
            return self.commit(new)

    def colors(self, device, default, settings=None):
        # Engine can pass one immutable frame snapshot to avoid locks/deepcopies per LED.
        settings = settings if settings is not None else self.view()
        setting = settings['lighting'].get(device, {'mode': 'scene'})
        mode = setting['mode']
        if mode == 'solid':
            colors = [setting['color']] * LIGHTS[device]
        elif mode == 'pixels':
            colors = setting['pixels']
        elif mode == 'off':
            colors = [(0, 0, 0)] * LIGHTS[device]
        else:
            colors = default
        k = setting.get('brightness_percent', 100) / 100
        return list(colors) if k == 1 else [tuple(c * k for c in color) for color in colors]
