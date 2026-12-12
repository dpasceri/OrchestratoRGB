"""What every light physically is, for clients that draw the PC (the 3D viewer, Home Assistant).

The engine's /v1/lighting says which lights exist, how many LEDs each has and
what they show. This adds what each LED means (fan rings, key names and the keyboard's top
bar, mouse, headset stand and mousepad zones, the strip's mapped part) from the same sources the engine uses, so a
client can place every LED. A light without an entry here is still described
generically, so new hardware shows up instead of being dropped. Read-only.
"""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re

from ..devices import board
from ..pc import build
from ..devices import galleon
from ..devices import lt100
from ..devices import mm700
from ..devices import nightsword
from ..devices import st100
from .linkmap import FANS

FORMAT = 'rgb8-lights-v1'
# linkmap.py: each fan's rings, in protocol order.
FAN_ZONES = {'qx': [('front outer ring', 12), ('back outer ring', 12), ('front inner ring', 6), ('back inner ring', 4)],
             'lx': [('outer ring', 12), ('inner ring', 6)]}
# The firmware's memory table as udev keeps it (readable without root), and
# G.Skill's series by part-number suffix: its name, and whether its sticks
# carry the ENE lighting the engine drives.
DMI_TABLE = Path('/run/udev/data/+dmi:id')
RAM_SERIES = {'GTZR': ('Trident Z RGB', True), 'GVKA': ('Ripjaws V', False)}
_DMI_FIELD = re.compile(r'E:MEMORY_DEVICE_(\d+)_(PART_NUMBER|LOCATOR|BANK_LOCATOR|SIZE)=(.*)')


@lru_cache(maxsize=4)
def ram_modules(table):
    """Every installed stick in SPD order: ({'slot', 'model', 'part', 'lit'}, ...).

    SPD order on the X570 AORUS XTREME runs DIMM 0 of channels A and B, then
    DIMM 1 (sticks that answer at SPD 0x52/0x53 are put by the table in each
    channel's DIMM 1). Slots take the board's names: channel A's DIMM 1 is
    DDR4_A2. A series not known here is named by its part number and unlit.
    Empty when the table cannot be read.
    """
    try:
        text = Path(table).read_text()
    except OSError:
        return ()
    devices = {}
    for line in text.splitlines():
        if match := _DMI_FIELD.fullmatch(line.strip()):
            devices.setdefault(int(match[1]), {})[match[2]] = match[3].strip()
    sticks = []
    for fields in devices.values():
        part = fields.get('PART_NUMBER', '')
        model, lit = next((series for suffix, series in RAM_SERIES.items() if part.endswith(suffix)), (part, False))
        channel = re.fullmatch(r'P\d+ CHANNEL ([A-H])', fields.get('BANK_LOCATOR', ''))
        dimm = re.fullmatch(r'DIMM (\d)', fields.get('LOCATOR', ''))
        if part and fields.get('SIZE', '0').isdigit() and int(fields.get('SIZE', '0')) > 0 and channel and dimm:
            sticks.append(((int(dimm[1]), channel[1]), {'slot': f'DDR4_{channel[1]}{int(dimm[1]) + 1}', 'model': model, 'part': part, 'lit': lit}))
    return tuple(stick for _, stick in sorted(sticks, key=lambda s: s[0]))


def lit_ram(table):
    """The lit sticks in the engine's order: ({'slot', 'model', 'part'}, ...).

    The engine's cold-boot remap (ram.py) hands the ENE controllers 0x73, then
    0x74, in SPD order, so ram-N is the N-th lit stick.
    """
    return tuple({key: value for key, value in stick.items() if key != 'lit'} for stick in ram_modules(table) if stick['lit'])


def memory_snapshot():
    """The stream's `memory` event: every stick on the board and its slot."""
    return {'modules': [dict(stick) for stick in ram_modules(DMI_TABLE)]}


@lru_cache(maxsize=1)
def keyboard_keys():
    """Key name per protocol slot from galleon-keymap.json; None where no key sits."""
    keymap = json.loads((Path(__file__).resolve().parent.parent / 'devices' / 'galleon-keymap.json').read_text())
    return tuple(None if keymap[str(slot)] == 'none' else keymap[str(slot)] for slot in range(len(keymap)))


def zones(parts):
    result, start = [], 0
    for name, count, *extra in parts:
        result.append({'name': name, 'start': start, 'count': count, **(extra[0] if extra else {})})
        start += count
    return result


def describe(device_id, led_count):
    """Static meaning of one light's LEDs; anything unknown or miscounted stays generic."""
    item = {'id': device_id, 'kind': 'unknown', 'name': device_id, 'led_count': led_count}
    channel = int(device_id[4:]) if device_id.startswith('fan-') and device_id[4:].isdigit() else None
    if channel in FANS:
        label, model, *_ = FANS[channel]
        item.update(kind='fan', name=label, channel=channel, model=model.upper(), zones=zones(FAN_ZONES[model]))
    elif device_id == 'keyboard':
        item.update(kind='keyboard', name='GALLEON 100 SD keyboard', keys=list(keyboard_keys()))
        # The light bar along its top edge: the slots of its blocks, left to
        # right as seen from the seat (galleon.BAR_SLOTS, from a photo of a test
        # frame on a real one). They are slots with no key, so `keys` leaves them null.
        if led_count == galleon.LED_COUNT:
            item['bar'] = list(galleon.BAR_SLOTS)
    elif device_id == 'deck-keys':
        item.update(kind='keypad', name='Stream Deck keys', grid={'columns': 3, 'rows': 4, 'order': 'row-major'})
    elif device_id == 'deck-rings':
        item.update(kind='dial-rings', name='Stream Deck dial rings', zones=zones([('left dial', 4), ('right dial', 4)]),
                    led_names=[f'{dial} dial {side}' for dial in ('left', 'right')
                               for side in ('top', 'left', 'bottom', 'right')])
    elif device_id == 'deck-lcd':
        item.update(kind='lcd', name='Stream Deck LCD background', width=720, height=384,
                    note='No per-pixel colors are reported; its slot stays dark. lighting-state carries its mode.')
    elif device_id == 'mouse':
        item.update(kind='mouse', name='NIGHTSWORD RGB mouse',
                    zones=zones([(name, 1) for name in ('front windows', 'scroll wheel', 'palm logo', 'rear bar')]),
                    led_names=list(nightsword.LED_NAMES))
    elif device_id == 'headset-stand':
        item.update(kind='headset-stand', name='ST100 RGB headset stand', led_names=list(st100.LED_NAMES))
    elif device_id == 'light-towers':
        item.update(kind='light-towers', name='LT100 Smart Lighting Towers',
                    zones=zones([(f'Tower {n} {area}', count) for n in range(1, lt100.TOWERS + 1)
                                 for area, count in (('base', 1), ('strip, bottom to top', len(lt100.STRIP)))]))
    elif device_id == 'mousepad':
        item.update(kind='mousepad', name='MM700 RGB mousepad', led_names=list(mm700.LED_NAMES))
    elif device_id == 'case-strip':
        # its name is this PC's own (build.py); its lengths are not: they are what the chip is sent (case_strip.py)
        item.update(kind='strip', name=build.get()['names']['it8297-strip'], zones=zones(
            [('strip', 13), ('downstream', led_count - 13,
                             {'mapped': False, 'note': 'After the strip: positions 13 and 14 show at the left end of the front light line, the rest are not seen'})]))
    elif device_id == 'board':
        item.update(kind='board', name='X570 AORUS XTREME board lights', led_names=list(board.LED_NAMES))
    elif device_id in ('ram-0', 'ram-1'):
        stick = 'near' if device_id == 'ram-0' else 'far'
        item.update(kind='ram', name=f'RAM stick ({stick})', position=stick)
        # Its slot and model from the firmware, so a client can stand it in its slot.
        sticks = lit_ram(DMI_TABLE)
        if int(device_id[4:]) < len(sticks):
            found = sticks[int(device_id[4:])]
            item.update(name=f"{found['model']} in {found['slot']}", **found)
    # A map that does not cover the engine's count would place LEDs wrongly: drop it.
    if 'zones' in item and (sum(z['count'] for z in item['zones']) != led_count or min(z['count'] for z in item['zones']) < 0):
        del item['zones']
    if 'led_names' in item and len(item['led_names']) != led_count:
        del item['led_names']
    if 'keys' in item and len(item['keys']) != led_count:
        del item['keys']
    if item.get('grid') and item['grid']['columns'] * item['grid']['rows'] != led_count:
        del item['grid']
    return item


@lru_cache(maxsize=8)
def layout(lights):
    """Ordered light descriptions (lights: ((id, led_count), ...) in engine order).

    The revision changes whenever anything a reader decodes by changes, so a frame
    can always be matched to the description it was packed with.
    """
    devices, first = [], 0
    for device_id, count in lights:
        item = describe(device_id, count)
        item['first_led'] = first
        first += count
        devices.append(item)
    body = {'format': FORMAT, 'led_total': first, 'devices': devices}
    revision = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':')).encode()).hexdigest()[:8]
    return {**body, 'revision': revision}
