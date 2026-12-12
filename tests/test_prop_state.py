"""Property checks for what the app keeps (orchestratorgb/engine/state.py) and the contract it
serves for it (orchestratorgb/engine/schema.py): settings made up many times over, leaning on
the edges, against the rules docs/API.md and the two files' own words state.

Each property says what must hold for every input: a setting the API takes is
kept in one shape, and taking that shape again changes nothing; what is saved
loads back as it was; a change to one setting leaves every other where it
stood; a refused or failed save leaves the old files whole; the OpenAPI
document takes what the validators take, integers written as JSON integers (50,
never 50.0: the one gap, pinned below). No hardware and no network: the
files go to a temporary folder. The makers of settings (light_settings,
operations, json_values) are shared with tests/test_prop_api.py."""
from contextlib import contextmanager
from copy import deepcopy
import json
import math
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from orchestratorgb.engine import schema, state as statemod
from orchestratorgb.themes.anims import SCENES
from orchestratorgb.engine.state import FAN_WAYS, LIGHTS, ONBOARD, State, atomic_json, fan_dial, fan_setting, light_setting, own_way

from tests.props import Gen, booleans, dicts, floats, forall, ints, just, lists, one_of, sampled, text

DEVICES = tuple(LIGHTS)
FAN_IDS = tuple(device for device in LIGHTS if device.startswith('fan-'))
# docs/API.md, "Lighting": the keyboard, the mouse, the mousepad, the headset stand
# and the board also accept {"mode":"onboard"}.
ONBOARD_DOC = ('keyboard', 'mouse', 'mousepad', 'headset-stand', 'light-towers', 'board')
NOT_LIGHTS = ('fan-7', 'fan-25', 'fan-01', 'FAN-1', 'fan-1 ', 'ram-2', 'psu', 'deck', 'lcd', 'keyboard/', '', 'fan-',
              'case_strip', 'gpu-0000:2a:00.0', 'ключ')
WORDS = ('scene', 'off', 'onboard', 'solid', 'pixels', 'mode', 'color', 'colour', 'brightness_percent',
         'percent', 'profile', 'Solid', 'SCENE', ' scene', 'scene\n', '', 'shell', 'beads', 'Dial')
ODD_NUMBERS = (-1, 101, 256, -2**63, 2**63, 10**30, True, False, 50.0, 1.5, math.nan, math.inf, '50', None)


def json_values(depth=2):
    """Any JSON value, small, with the words and numbers settings are made of:
    what a client might send where a setting goes (NaN and the infinities too,
    which JSON cannot carry and the API refuses)."""
    leaf = one_of(just(None), booleans(), ints(-300, 300), ints(), sampled(ODD_NUMBERS),
                  floats(-300, 300), sampled(WORDS), text(max_size=6))
    if depth == 0:
        return leaf
    inner = json_values(depth - 1)
    return one_of(leaf, leaf, lists(inner, max_size=4), dicts(one_of(sampled(WORDS), text(max_size=5)), inner, max_size=4))


ANYTHING = json_values()


def _rgb(rnd, bent=False):
    rgb = [rnd.choice((0, 255, rnd.randint(0, 255))) for _ in range(3)]
    if bent:
        how = rnd.randrange(4)
        if how == 0:
            rgb[rnd.randrange(3)] = rnd.choice((-1, 256, True, False, 1.0, 254.5, None, '7', [1], 2**64))
        elif how == 1:
            rgb = rgb[:rnd.choice((0, 1, 2))]
        elif how == 2:
            rgb.append(rnd.randint(0, 255))
        else:
            rgb = tuple(rgb) if rnd.random() < 0.5 else {'r': rgb[0], 'g': rgb[1], 'b': rgb[2]}
    return rgb


def _setting_of(rnd, device, mode):
    count = LIGHTS[device]
    body = {'mode': mode}
    if mode == 'solid':
        body['color'] = _rgb(rnd)
    if mode == 'pixels':
        body['pixels'] = [_rgb(rnd) for _ in range(count)]
    if rnd.random() < 0.5:
        body['brightness_percent'] = rnd.choice((0, 100, rnd.randint(0, 100)))
    return body


def _one_past_an_edge(rnd, device):
    """A setting `device` takes (docs/API.md, "Lighting"), stepped just past one of its
    edges and right in every other way: brightness -1 or 101, a colour of two or four
    channels or a channel of -1 or 256, one pixel so, or the pixels one short or one
    long. Edges hide behind a single step, so they are drawn on purpose."""
    modes = ['scene', 'off', 'solid', 'solid'] + (['onboard'] if device in ONBOARD_DOC else [])
    modes += ['pixels', 'pixels'] if device != 'deck-lcd' and LIGHTS[device] else []
    body = _setting_of(rnd, device, rnd.choice(modes))
    edges = ['brightness']
    edges += ['colour'] if body['mode'] == 'solid' else []
    edges += ['pixel', 'pixel', 'count'] if body['mode'] == 'pixels' else []
    edge = rnd.choice(edges)
    if edge == 'brightness':
        body['brightness_percent'] = rnd.choice((-1, 101))
    else:
        rgb = body['color'] if edge == 'colour' else body['pixels'][rnd.randrange(LIGHTS[device])]
        how = rnd.randrange(4) if edge != 'count' else 4
        if how == 0:
            rgb.pop()                                   # two channels
        elif how == 1:
            rgb.append(rnd.randint(0, 255))             # four
        elif how in (2, 3):
            rgb[rnd.randrange(3)] = -1 if how == 2 else 256
        elif rnd.random() < 0.5:
            body['pixels'].pop()                        # one short
        else:
            body['pixels'].append(_rgb(rnd))            # one long
    return body


def _light_body(rnd, device):
    """One of the documented settings for `device` (docs/API.md, "Lighting"), or one of
    them just past one edge (_one_past_an_edge), or bent at one place: a field gone or
    one too many, a value of the wrong kind or out of range, a pixel too few or too
    many; now and then anything at all. The mode is any of the five, for any light:
    onboard for a light without its own lighting, or pixels for the deck's LCD, is
    one rule wrong too."""
    count = LIGHTS[device]
    body = _setting_of(rnd, device, rnd.choice(('scene', 'off', 'onboard', 'solid', 'solid', 'pixels', 'pixels')))
    roll = rnd.random()
    if roll < 0.43:
        return body
    if roll < 0.68:
        return _one_past_an_edge(rnd, device)
    if roll < 0.75:
        return ANYTHING(rnd)
    how = rnd.randrange(9)
    if how == 0:
        body.pop(rnd.choice(sorted(body)))
    elif how == 1:
        body[rnd.choice(('color', 'pixels', 'brightness_percent', 'command', 'Mode', 'colour'))] = ANYTHING(rnd)
    elif how == 2:
        body['mode'] = rnd.choice(WORDS + (1, None, ['scene'], True))
    elif how == 3:
        body['brightness_percent'] = rnd.choice(ODD_NUMBERS)
    elif how == 4:
        body['color'] = _rgb(rnd, bent=rnd.random() < 0.7)
    elif how == 5:
        body['pixels'] = [_rgb(rnd) for _ in range(max(0, count + rnd.choice((-1, 1, -count, 146))))]
    elif how == 6:
        body['pixels'] = [_rgb(rnd) for _ in range(count)]
        if count:
            body['pixels'][rnd.randrange(count)] = _rgb(rnd, bent=True)
    elif how == 7:
        body['pixels'] = _rgb(rnd) if rnd.random() < 0.5 else ANYTHING(rnd)
    else:
        body = rnd.choice(([body], json.dumps(body), None, 5))
    return body


def light_settings(devices=DEVICES):
    """(a light's id, a setting for it), the setting mostly near the documented ones."""
    def draw(rnd):
        device = rnd.choice(devices)
        return device, _light_body(rnd, device)
    return Gen(draw)


def _dial_value(rnd):
    """A dial as fan-dial.json may hold it: a right one, or one bent at one place."""
    value = {'way': rnd.choice(FAN_WAYS), **{way: rnd.choice((10, 100, rnd.randint(10, 100))) for way in FAN_WAYS}}
    how = rnd.randrange(6)
    if how == 0:
        value.pop(rnd.choice(sorted(value)))
    elif how == 1:
        value[rnd.choice(('more', 'PC1', 'fans'))] = rnd.randint(10, 100)
    elif how == 2:
        value['way'] = rnd.choice(('both', 'PC1', 'pc1 ', '', 1, None, ['pc1']))
    elif how == 3:
        value[rnd.choice(FAN_WAYS)] = rnd.choice(ODD_NUMBERS + (9, 0))
    return value


def _controls(rnd):
    if rnd.random() < 0.15:
        return ANYTHING(rnd)
    makers = {'scene': lambda: rnd.choice(sorted(SCENES)), 'brightness_percent': lambda: rnd.choice((0, 100, rnd.randint(0, 100))),
              'fan_percent': lambda: rnd.choice((10, 100, rnd.randint(10, 100)))}
    keys = rnd.sample(sorted(makers), rnd.randint(1, 3))
    value = {key: makers[key]() for key in keys}
    if rnd.random() < 0.3:
        key = rnd.choice(keys + ['speed', 'fans', 'lighting'])
        value[key] = rnd.choice(ODD_NUMBERS + ('Beads', 'beads ', 'nope', 9, 10, 100))
    if rnd.random() < 0.05:
        value = {}
    return value


def _fan_value(rnd):
    roll = rnd.random()
    if roll < 0.45:
        return {'percent': rnd.choice((10, 100, rnd.randint(10, 100)))}
    if roll < 0.6:
        return {'profile': rnd.choice(('Normal', 'Quiet', 'Dial', 'RGBFan1', 'a' * 64, 'a' * 65, 'Nor mal', 'Normal\n', ''))}
    if roll < 0.85:
        return rnd.choice(({'percent': rnd.choice(ODD_NUMBERS + (9, 0))}, {'percent': 50, 'profile': 'Normal'},
                           {'profile': rnd.choice((5, None, ['Normal']))}, {}, {'speed': 50}))
    return ANYTHING(rnd)


def _operation(rnd):
    """One thing the API or the knob asks of the state: ('controls', value),
    ('fan', id or None, value), ('lighting', {id: setting}) or ('dial', way, number, of)."""
    kind = rnd.choice(('controls', 'fan', 'lighting', 'lighting', 'dial'))
    if kind == 'controls':
        return ('controls', _controls(rnd))
    if kind == 'fan':
        device = rnd.choice((None, None) + FAN_IDS + (rnd.choice(NOT_LIGHTS), rnd.choice(DEVICES)))
        return ('fan', device, _fan_value(rnd))
    if kind == 'lighting':
        if rnd.random() < 0.05:
            return ('lighting', rnd.choice(({}, [], None, 'keyboard')))
        changes = {}
        for _ in range(rnd.randint(1, 4)):
            device = rnd.choice(DEVICES) if rnd.random() < 0.95 else rnd.choice(NOT_LIGHTS)
            changes[device] = _light_body(rnd, device) if device in LIGHTS else {'mode': 'off'}
        return ('lighting', changes)
    way = rnd.choice((None, None) + FAN_WAYS + (rnd.choice(('both', 'PC1', 1, None)),))
    number = rnd.choice((None, 10, 100, rnd.randint(10, 100), rnd.randint(10, 100), rnd.choice(ODD_NUMBERS + (9,))))
    of = rnd.choice((None, None, None) + FAN_WAYS + ('pc3',))
    return ('dial', way, number, of)


operations = Gen(_operation)


def apply(state, operation):
    """Do one operation; ('kept', what the state answered) or ('refused', the error).
    Only ValueError and KeyError are refusals (state.py, and the API's 422 and 404)."""
    try:
        if operation[0] == 'controls':
            return 'kept', state.controls(operation[1])
        if operation[0] == 'fan':
            return 'kept', state.fan(operation[1], operation[2])
        if operation[0] == 'lighting':
            return 'kept', state.lighting(operation[1])
        _, way, number, of = operation
        return 'kept', state.dial(way=way, number=number, of=of)
    except (ValueError, KeyError) as error:
        return 'refused', error


# -- the rules as docs/API.md writes them, plainly ----------------------------------------

def whole(value, low, high):
    """An integer from low to high as JSON brings it: never True, never 50.0."""
    return type(value) is int and low <= value <= high


def is_rgb(value):
    return isinstance(value, list) and len(value) == 3 and all(whole(c, 0, 255) for c in value)


def documented(device, body):
    """docs/API.md, "Lighting": "Every light accepts one of these complete settings"
    (scene, off, solid with a colour, pixels), brightness an integer 0-100, a pixel
    array of exactly the device's count of [r, g, b] integers 0-255, onboard for the
    keyboard, mouse, mousepad, headset stand, light towers and board, and no pixel mode for the
    deck's LCD ("no pixel-array mode")."""
    if not isinstance(body, dict) or not isinstance(body.get('mode'), str):
        return False
    own = {'scene': (), 'off': (), 'onboard': (), 'solid': ('color',), 'pixels': ('pixels',)}.get(body['mode'])
    if own is None or set(body) - {'mode', 'brightness_percent', *own} or not set(own) <= set(body):
        return False
    if 'brightness_percent' in body and not whole(body['brightness_percent'], 0, 100):
        return False
    if body['mode'] == 'onboard':
        return device in ONBOARD_DOC
    if body['mode'] == 'solid':
        return is_rgb(body['color'])
    if body['mode'] == 'pixels':
        pixels = body['pixels']
        return (device != 'deck-lcd' and isinstance(pixels, list) and len(pixels) == LIGHTS[device]
                and all(is_rgb(c) for c in pixels))
    return True


def kept_shape(body):
    """How an accepted setting is kept: its mode, its brightness (100 when not said:
    "defaults to 100 when replacing a setting"), and its colour or pixels."""
    kept = {'mode': body['mode'], 'brightness_percent': body.get('brightness_percent', 100)}
    if body['mode'] == 'solid':
        kept['color'] = list(body['color'])
    if body['mode'] == 'pixels':
        kept['pixels'] = [list(c) for c in body['pixels']]
    return kept


def fan_documented(value):
    """docs/API.md, "Controls": a duty is an integer from 10 to 100, or a profile by
    name (schema.py: letters and digits, 1 to 64 of them); one or the other."""
    if not isinstance(value, dict):
        return False
    if set(value) == {'percent'}:
        return whole(value['percent'], 10, 100)
    return (set(value) == {'profile'} and isinstance(value['profile'], str)
            and re.fullmatch(r'[A-Za-z0-9]{1,64}', value['profile'], re.ASCII) is not None)


def controls_documented(value):
    """PUT /v1/controls: at least one of scene (a scene's name), brightness_percent
    (0-100) and fan_percent (10-100), and nothing else."""
    return (isinstance(value, dict) and bool(value) and set(value) <= {'scene', 'brightness_percent', 'fan_percent'}
            and ('scene' not in value or (isinstance(value['scene'], str) and value['scene'] in SCENES))
            and ('brightness_percent' not in value or whole(value['brightness_percent'], 0, 100))
            and ('fan_percent' not in value or whole(value['fan_percent'], 10, 100)))


# -- a small reader for the JSON Schema the OpenAPI document is written in -----------------

def conforms(value, rule, whole_floats=False):
    """Whether `value` meets `rule`, for the part of JSON Schema schema.py uses. An
    integer is an int as JSON reaches Python (never True: 50.0 arrives as a float,
    which the API refuses on purpose, tests/test_app.py); with whole_floats, as JSON
    Schema 2020-12 (OpenAPI 3.1's) reads it: any number with no fraction, 50.0 too,
    never a bool. A pattern is read as JSON Schema reads it, `$` the very end
    (Python's `$` would let a newline pass)."""
    def meets(item, inner):
        return conforms(item, inner, whole_floats)
    if 'oneOf' in rule and sum(meets(value, one) for one in rule['oneOf']) != 1:
        return False
    if 'not' in rule and meets(value, rule['not']):
        return False
    if 'const' in rule and not _same(value, rule['const']):
        return False
    if 'enum' in rule and not any(_same(value, choice) for choice in rule['enum']):
        return False
    kind = rule.get('type')
    if kind == 'object':
        if not isinstance(value, dict) or not set(rule.get('required', ())) <= set(value):
            return False
        if len(value) < rule.get('minProperties', 0):
            return False
        named, extra = rule.get('properties', {}), rule.get('additionalProperties', True)
        for key, item in value.items():
            if 'propertyNames' in rule and not meets(key, rule['propertyNames']):
                return False
            if key in named:
                if not meets(item, named[key]):
                    return False
            elif extra is False or (isinstance(extra, dict) and not meets(item, extra)):
                return False
    elif kind == 'array':
        if not isinstance(value, list) or not rule.get('minItems', 0) <= len(value) <= rule.get('maxItems', math.inf):
            return False
        if 'items' in rule and not all(meets(item, rule['items']) for item in value):
            return False
    elif kind == 'integer':
        whole = type(value) is int or (whole_floats and type(value) is float and math.isfinite(value) and value == int(value))
        if not whole or not rule.get('minimum', -math.inf) <= value <= rule.get('maximum', math.inf):
            return False
    elif kind == 'string':
        if not isinstance(value, str):
            return False
        if 'pattern' in rule and re.search(re.sub(r'\$$', r'\\Z', rule['pattern']), value) is None:
            return False
    return True


def _same(a, b):
    """JSON equality: True is not 1, and 1 is not 1.0 for a const or an enum of strings."""
    return type(a) is type(b) and a == b if isinstance(a, (bool, int, float, str)) or a is None else a == b


def paths(snapshot):
    """Every setting the state holds, by where it is: ('scene',), ('fans', 'fan-1'),
    ('lighting', 'keyboard'), ('fan_dial', 'pc2'), ..."""
    flat = {}
    for key, value in snapshot.items():
        if key in ('fans', 'lighting', 'fan_dial'):
            flat.update({(key, inner): item for inner, item in value.items()})
        else:
            flat[(key,)] = value
    return flat


def footprint(operation, before):
    """What one accepted operation may change (docs/API.md: "Concurrent clients use
    last accepted setting per control/device; unrelated settings are preserved"; an
    all-fan command "replaces individual fan settings"; state.py for the dial)."""
    own = ('fan_dial', own_way(before['fan_dial']))
    reset = {('fans', device) for device in before['fans']}
    if operation[0] == 'controls':
        allowed = {(key,) for key in operation[1]}
        return allowed | ({own} | reset if 'fan_percent' in operation[1] else set())
    if operation[0] == 'fan':
        if operation[1] is not None:
            return {('fans', operation[1])}
        if 'percent' in operation[2]:
            return {('fan_percent',), own} | reset
        return {('fans', device) for device in FAN_IDS} | reset
    if operation[0] == 'lighting':
        return {('lighting', device) for device in operation[1]}
    return {('fan_dial', key) for key in ('way', *FAN_WAYS)} | {('fan_percent',)} | reset


def half_saved(before, operation):
    """The one known way a restart after a failed save comes up wrong (state.py,
    State.commit writes the dial's file first): a change that moves the dial's way and
    has the settings' file to write as well (this PC's number moved with it, as on a
    step into SYNC) comes back after a restart in its new way, with this PC's number put
    back from the settings, everything else as it stood. None for any other change: a
    restart must load exactly what stood before."""
    alone = State(None)
    alone.data = deepcopy(before)
    apply(alone, operation)
    after = alone.snapshot()
    new = after['fan_dial']
    if new['way'] == before['fan_dial']['way'] or State.kept(after) == State.kept(before):
        return None
    return {**before, 'fan_dial': {**new, own_way(new): before['fan_percent']}}


def files_of(folder):
    folder = Path(folder)
    return {path.name: path.read_bytes() for path in sorted(folder.iterdir())}


@contextmanager
def folder():
    with tempfile.TemporaryDirectory(prefix='prop-state-') as name:
        yield Path(name)


def failing_writes(fail_at, count=None):
    """atomic_json as it is, but its write number `fail_at` (from 1) raises OSError
    before it touches anything: a full disk, say. `count`, a list of one number, is
    told how many writes were asked for, so a test knows whether the failure came."""
    real, count = atomic_json, count if count is not None else [0]

    def write(target, value, *more, **named):
        count[0] += 1
        if count[0] == fail_at:
            raise OSError('disk full (made up by the test)')
        return real(target, value, *more, **named)
    return patch.object(statemod, 'atomic_json', side_effect=write)


def holds_its_rules(test, state):
    """What must stand after anything at all was asked, by the rules written out here
    (never the app's own checks, which a change could loosen with what they check):
    every number in its range, this PC's fans on the number of the dial's way that
    stands for them (state.py), a fan setting only for a fan, every light's setting a
    documented one in its kept shape, and both files saying the same."""
    data = state.snapshot()
    dial = data['fan_dial']
    test.assertEqual(set(dial), {'way', *FAN_WAYS})
    test.assertIn(dial['way'], FAN_WAYS)
    test.assertTrue(all(whole(dial[way], 10, 100) for way in FAN_WAYS), dial)
    test.assertEqual(dial[own_way(dial)], data['fan_percent'])
    test.assertTrue(controls_documented({key: data[key] for key in ('scene', 'brightness_percent', 'fan_percent')}))
    for device, setting in data['fans'].items():
        test.assertIn(device, FAN_IDS)
        test.assertTrue(fan_documented(setting), setting)
    for device, setting in data['lighting'].items():
        test.assertTrue(device in LIGHTS and documented(device, setting), (device, setting))
        test.assertEqual(setting, kept_shape(setting))
    if state.path is not None:
        test.assertEqual(json.loads(state.path.read_text()), State.kept(data))
        test.assertEqual(json.loads(state.dial_path.read_text()), data['fan_dial'])


class ValidatorTests(unittest.TestCase):
    """The validators alone: what they take, the one shape they keep it in, and that
    taking that shape again is taking nothing new."""

    @forall(light_settings(), runs=600)
    def test_a_light_takes_exactly_the_settings_docs_api_lists(self, made):
        device, body = made
        try:
            kept = light_setting(device, body)
        except ValueError:
            kept = None
        self.assertEqual(kept is not None, documented(device, body))
        if kept is not None:
            self.assertEqual(kept, kept_shape(body))

    @forall(light_settings())
    def test_keeping_a_light_setting_twice_is_keeping_it_once(self, made):
        device, body = made
        try:
            kept = light_setting(device, body)
        except ValueError:
            return
        self.assertEqual(light_setting(device, kept), kept)
        self.assertEqual(light_setting(device, deepcopy(kept)), kept)

    @forall(light_settings())
    def test_a_kept_light_setting_shares_nothing_with_what_was_sent(self, made):
        device, body = made
        try:
            kept = light_setting(device, body)
        except ValueError:
            return
        before = deepcopy(kept)
        for key in ('color', 'pixels'):         # the client's lists, changed after the call
            if key in body:
                if key == 'color':
                    body[key][0] = -7
                elif body[key]:
                    body[key][0][0] = -7
                    body[key].append([1, 2, 3])
        self.assertEqual(kept, before)

    @forall(Gen(lambda rnd: rnd.choice(DEVICES + NOT_LIGHTS)), Gen(_fan_value), runs=300)
    def test_a_fan_setting_is_taken_for_a_fan_and_nothing_else(self, device, value):
        """docs/API.md: unknown ids are 404 (a KeyError here), and schema.py lists only
        the fans for /v1/fans/{id}: a light that is not a fan, or an id that is no
        light, is refused whatever the setting, and nothing is kept; a fan takes what
        a fan takes."""
        state = State(None)
        if device not in FAN_IDS:
            with self.assertRaises(KeyError):
                state.fan(device, value)
            self.assertEqual(state.snapshot()['fans'], {})
            return
        try:
            state.fan(device, value)
            taken = True
        except ValueError:
            taken = False
        self.assertEqual(taken, fan_documented(value))
        self.assertEqual(state.snapshot()['fans'], {device: value} if taken else {})

    @forall(Gen(lambda rnd: rnd.choice(NOT_LIGHTS)), light_settings())
    def test_a_light_that_is_not_one_is_never_taken(self, device, made):
        with self.assertRaises(KeyError):
            light_setting(device, made[1])

    @forall(Gen(_fan_value), runs=400)
    def test_a_fan_takes_a_duty_from_ten_to_a_hundred_or_a_profile_name(self, value):
        try:
            kept = fan_setting(value)
        except ValueError:
            kept = None
        self.assertEqual(kept is not None, fan_documented(value))
        if kept is not None:
            self.assertEqual(kept, value)
            self.assertEqual(fan_setting(kept), kept)
            self.assertIsNot(kept, value)

    @forall(Gen(_controls), runs=400)
    def test_the_controls_take_a_known_scene_and_whole_percents_in_range(self, value):
        try:
            State.validate_controls(value)
            taken = True
        except ValueError:
            taken = False
        self.assertEqual(taken, controls_documented(value))

    @forall(Gen(_dial_value), runs=400)
    def test_a_dial_is_its_way_and_three_numbers_from_ten_to_a_hundred(self, value):
        try:
            kept = fan_dial(value)
        except ValueError:
            kept = None
        plain = (set(value) == {'way', *FAN_WAYS} and isinstance(value['way'], str) and value['way'] in FAN_WAYS
                 and all(whole(value[way], 10, 100) for way in FAN_WAYS))
        self.assertEqual(kept is not None, plain)
        if kept is not None:
            self.assertEqual(kept, value)
            self.assertEqual(fan_dial(kept), kept)


class KeptTests(unittest.TestCase):
    """The state with its two files: whatever is asked, in any order."""

    @forall(lists(operations, min_size=1, max_size=12), runs=150)
    def test_what_is_saved_loads_back_as_it_was(self, asked):
        with folder() as where:
            state = State(where / 'settings.json')
            for operation in asked:
                apply(state, operation)
                holds_its_rules(self, state)
            again = State(where / 'settings.json')
            self.assertEqual(again.snapshot(), state.snapshot())
            self.assertEqual(State(where / 'settings.json').snapshot(), state.snapshot())     # and loading it is no change

    @forall(lists(operations, max_size=8), operations, runs=300)
    def test_a_change_to_one_setting_leaves_every_other_as_it_was(self, history, operation):
        state = State(None)
        for done in history:
            apply(state, done)
        before = state.snapshot()
        said, answer = apply(state, operation)
        after = state.snapshot()
        if said == 'refused':
            self.assertEqual(after, before)
            return
        self.assertEqual(answer, after)                 # the answer is what is kept ...
        answer['lighting']['made-up'] = {'mode': 'off'}
        self.assertEqual(state.snapshot(), after)       # ... and a copy of it
        old, new = paths(before), paths(after)
        moved = {path for path in old.keys() | new.keys() if old.get(path) != new.get(path)}
        self.assertLessEqual(moved, footprint(operation, before))
        if operation[0] == 'dial' and after['fan_percent'] == before['fan_percent']:
            self.assertEqual(after['fans'], before['fans'])     # a fan keeps its own setting unless this PC's number moved
        if operation[0] == 'lighting':
            for device, body in operation[1].items():
                self.assertEqual(after['lighting'][device], kept_shape(body))

    @forall(lists(operations, max_size=6), operations, runs=300)
    def test_a_refused_change_writes_nothing(self, history, operation):
        with folder() as where:
            state = State(where / 'settings.json')
            for done in history:
                apply(state, done)
            before, files = state.snapshot(), files_of(where)
            with patch.object(statemod, 'atomic_json', side_effect=atomic_json) as write:
                state_said = apply(state, operation)[0]
            if state_said == 'refused':
                self.assertEqual(write.call_count, 0)
                self.assertEqual(state.snapshot(), before)
                self.assertEqual(files_of(where), files)

    @forall(lists(operations, max_size=6), operations, sampled((1, 2)), runs=300)
    def test_a_failed_save_keeps_the_state_and_each_file_whole(self, history, operation, fail_at):
        """state.py, State.commit: "an HTTP 202 always means durable acceptance": a
        change whose write fails is refused (an OSError comes out exactly when the
        made-up failure was reached), the state stays as it was, and each file is
        either as it was or as the change had it, whole, with no stray copy. A change
        that is taken is durable: a restart loads what is kept."""
        with folder() as where:
            state = State(where / 'settings.json')
            for done in history:
                apply(state, done)
            before, files, writes = state.snapshot(), files_of(where), [0]
            with failing_writes(fail_at, writes):
                try:
                    apply(state, operation)
                    failed = False
                except OSError:
                    failed = True
            self.assertEqual(failed, writes[0] >= fail_at, 'the made-up failure was reached, and only then refused')
            if not failed:
                self.assertEqual(State(where / 'settings.json').snapshot(), state.snapshot())
                return
            self.assertEqual(state.snapshot(), before)
            now = files_of(where)
            self.assertEqual(sorted(now), ['fan-dial.json', 'settings.json'])
            if fail_at == 1:
                self.assertEqual(now, files)                    # the first write failed: nothing was touched
                return
            self.assertEqual(now['settings.json'], files['settings.json'])
            # the dial's went first and is put back when the settings' write fails
            self.assertEqual(json.loads(now['fan-dial.json']), before['fan_dial'])

    @forall(lists(operations, max_size=6), operations, sampled((1, 2)), runs=300)
    def test_after_a_failed_save_a_restart_loads_what_stood_before(self, history, operation, fail_at):
        """state.py, State.commit: "when the settings then cannot be written, the next
        start puts the settings' fan_percent back into the dial (__init__), so what
        was not accepted is not there after a restart either". Every operation, the
        dial's way included: a restart loads exactly what stood before."""
        with folder() as where:
            state = State(where / 'settings.json')
            for done in history:
                apply(state, done)
            before, writes = state.snapshot(), [0]
            with failing_writes(fail_at, writes):
                try:
                    apply(state, operation)
                except OSError:
                    pass
                else:
                    self.assertLess(writes[0], fail_at, 'the made-up failure was reached and nothing came out')
                    return
            self.assertEqual(State(where / 'settings.json').snapshot(), before)

    @forall(lists(operations, max_size=6), sampled(('pc1', 'pc2')), ints(10, 100).filter(lambda n: n != 50), runs=100)
    def test_after_a_failed_step_into_sync_a_restart_is_not_half_of_it(self, history, solo, number):
        """Coming into SYNC from a solo way whose number is not 50, with the settings'
        file failing to be written: the step is refused, and a restart does not come up
        half in it (the dial's way new, this PC's number put back: half_saved). A finding
        of this file, fixed in orchestratorgb/engine/state.py: the dial's file is put back as it was."""
        with folder() as where:
            state = State(where / 'settings.json')
            for done in history:
                apply(state, done)
            state.dial(way=solo)
            state.dial(number=number, of='pc1')
            before, step = state.snapshot(), ('dial', 'sync', None, None)
            with failing_writes(2):
                try:
                    apply(state, step)
                except OSError:
                    pass
            self.assertNotEqual(State(where / 'settings.json').snapshot(), half_saved(before, step))


class AtomicFileTests(unittest.TestCase):
    """atomic_json: a file is replaced whole or not at all."""

    @forall(json_values(), sampled((None, 'dump', 'fsync', 'replace')), sampled((0o600, 0o644)))
    def test_a_file_is_replaced_whole_or_left_as_it_was(self, value, failure, mode):
        with folder() as where:
            path = where / 'settings.json'
            atomic_json(path, {'old': True})
            old = path.read_bytes()
            if failure == 'dump':
                value = [value, {1, 2}]                 # a set: json cannot write it, half way through
            breaks = {'fsync': patch.object(statemod.os, 'fsync', side_effect=OSError('made up')),
                      'replace': patch.object(statemod.os, 'replace', side_effect=OSError('made up'))}.get(failure)
            try:
                if breaks:
                    with breaks:
                        atomic_json(path, value, mode)
                else:
                    atomic_json(path, value, mode)
                written = True
            except (OSError, ValueError, TypeError):
                written = False
            self.assertEqual(sorted(p.name for p in where.iterdir()), ['settings.json'])   # no stray copy
            plain = failure is None and not _unwritable(value)
            self.assertEqual(written, plain)
            if written:
                self.assertEqual(json.loads(path.read_text()), json.loads(json.dumps(value)))
                if os.name == 'posix':          # a mode Windows cannot keep (docs/windows/setup.md: "want mode 600 and find 666")
                    self.assertEqual(path.stat().st_mode & 0o777, mode)
            else:
                self.assertEqual(path.read_bytes(), old)


def _whole_float_body(rnd):
    """(the route, the API's own check for it, a setting it takes, the same setting
    with one of its whole numbers written with a point): a light's brightness or one
    of its channels, a fan's percent, or one of the controls' numbers."""
    roll = rnd.random()
    if roll < 0.6:
        device = rnd.choice(DEVICES)
        modes = ['scene', 'off', 'solid'] + (['onboard'] if device in ONBOARD_DOC else []) + (['pixels'] if device != 'deck-lcd' else [])
        body = _setting_of(rnd, device, rnd.choice(modes))
        slots = [('brightness_percent',)] if 'brightness_percent' in body else []
        slots += [('color', k) for k in range(3)] if 'color' in body else []
        slots += [('pixels', rnd.randrange(LIGHTS[device]), k) for k in range(3)] if 'pixels' in body else []
        if not slots:
            body['brightness_percent'] = rnd.randint(0, 100)
            slots = [('brightness_percent',)]
        path, take = '/v1/lighting/{id}', (lambda value, device=device: light_setting(device, value))
    elif roll < 0.8:
        body, slots = {'percent': rnd.randint(10, 100)}, [('percent',)]
        path, take = '/v1/fans', fan_setting
    else:
        body = {'brightness_percent': rnd.randint(0, 100), 'fan_percent': rnd.randint(10, 100)}
        slots = [(key,) for key in body]
        path, take = '/v1/controls', State.validate_controls
    pointed = deepcopy(body)
    *on, last = rnd.choice(slots)
    holder = pointed
    for key in on:
        holder = holder[key]
    holder[last] = float(holder[last])
    return path, take, body, pointed


def _unwritable(value):
    """What json cannot write without NaN or infinities: atomic_json writes neither."""
    try:
        json.dumps(value, allow_nan=False)
        return False
    except (ValueError, TypeError):
        return True


class ContractTests(unittest.TestCase):
    """The OpenAPI document (schema.py, served at /openapi.json) against the
    validators: a client that checks its body by the document, writing its whole
    numbers as JSON integers (50, never 50.0), is never refused, and is never told
    yes to what the API then refuses. A whole number written with a point is the
    one gap: JSON Schema 2020-12, which OpenAPI 3.1 uses, reads 50.0 as an integer,
    the API refuses it on purpose (tests/test_app.py), and neither schema.py nor
    docs/API.md says so. The last property pins that gap exactly, so that a change
    on either side shows."""

    @classmethod
    def setUpClass(cls):
        cls.document = schema.document()
        cls.paths = cls.document['paths']

    def body_rule(self, path, method='put'):
        return self.paths[path][method]['requestBody']['content']['application/json']['schema']

    @forall(light_settings(), runs=600)
    def test_the_document_takes_a_light_setting_when_the_api_does(self, made):
        """The document's light rule, with the three rules its own description
        states in words: exactly the device's count of pixels, no pixels for the
        deck's LCD, onboard only for the lights that have their own lighting."""
        device, body = made
        rule = self.body_rule('/v1/lighting/{id}')
        said = (conforms(body, rule)
                and not (isinstance(body, dict) and body.get('mode') == 'pixels' and
                         (device == 'deck-lcd' or len(body['pixels']) != LIGHTS[device]))
                and not (isinstance(body, dict) and body.get('mode') == 'onboard' and device not in ONBOARD_DOC))
        try:
            light_setting(device, body)
            taken = True
        except ValueError:
            taken = False
        self.assertEqual(taken, said)

    @forall(lists(light_settings(), min_size=0, max_size=4), runs=300)
    def test_the_document_takes_a_lighting_batch_when_the_api_does(self, members):
        rule = self.body_rule('/v1/lighting')
        batch = dict(members)
        light = rule['additionalProperties']
        said = conforms(batch, rule) and all(
            not (isinstance(body, dict) and body.get('mode') == 'pixels' and (device == 'deck-lcd' or len(body['pixels']) != LIGHTS[device]))
            and not (isinstance(body, dict) and body.get('mode') == 'onboard' and device not in ONBOARD_DOC)
            for device, body in batch.items() if conforms(body, light))
        try:
            State(None).lighting(batch)
            taken = True
        except ValueError:
            taken = False
        self.assertEqual(taken, said)

    @forall(Gen(_fan_value), runs=400)
    def test_the_document_takes_a_fan_setting_when_the_api_does(self, value):
        for path in ('/v1/fans', '/v1/fans/{id}'):
            try:
                # the API takes a percent alone (api.AppAPI.dispatch refuses a profile, of which there are none);
                # the state still reads one from a settings file of before, and such a fan turns at fan_percent
                taken = 'profile' not in fan_setting(value)
            except ValueError:
                taken = False
            self.assertEqual(taken, conforms(value, self.body_rule(path)), path)

    @forall(Gen(_controls), runs=400)
    def test_the_document_takes_the_controls_when_the_api_does(self, value):
        try:
            State.validate_controls(value)
            taken = True
        except ValueError:
            taken = False
        self.assertEqual(taken, conforms(value, self.body_rule('/v1/controls')))

    def test_the_document_names_every_light_and_every_fan_by_its_id(self):
        self.assertEqual(self.paths['/v1/lighting/{id}']['put']['parameters'][0]['schema']['enum'], list(LIGHTS))
        self.assertEqual(self.paths['/v1/fans/{id}']['put']['parameters'][0]['schema']['enum'], list(FAN_IDS))
        self.assertEqual(self.body_rule('/v1/lighting')['propertyNames']['enum'], list(LIGHTS))
        self.assertEqual(schema.document(), self.document)                    # made the same way each time
        json.dumps(self.document, allow_nan=False)

    def test_the_document_names_every_light_that_takes_onboard(self):
        """The light rule's description names the lights that take onboard: every one
        of state.ONBOARD (docs/API.md: the keyboard, mouse, mousepad, headset stand,
        "And so does `board`"), and no other."""
        words = self.body_rule('/v1/lighting/{id}')['description']
        listed = set(re.findall(r'[a-z-]+', re.search(r'onboard \(([^)]*)\)', words)[1])) - {'and'}
        self.assertEqual(listed, set(ONBOARD))

    @forall(Gen(lambda rnd: _whole_float_body(rnd)), runs=300)
    def test_a_whole_number_written_with_a_point_passes_the_document_and_is_refused(self, made):
        """The one gap, pinned (a finding for docs/API.md and schema.py, which say only
        "integer"): a setting right in every way, one of its whole numbers written as
        50.0, is a right body for JSON Schema 2020-12's reading of the served rule, and
        the API refuses it (422 for a client). The same setting written with 50 is a
        right body by either reading, and the API takes it."""
        path, take, body, pointed = made
        rule = self.body_rule(path)
        self.assertTrue(conforms(body, rule) and conforms(body, rule, whole_floats=True), body)
        take(body)
        self.assertTrue(conforms(pointed, rule, whole_floats=True), pointed)
        self.assertFalse(conforms(pointed, rule), pointed)
        with self.assertRaises(ValueError):
            take(pointed)


if __name__ == '__main__':
    unittest.main()
