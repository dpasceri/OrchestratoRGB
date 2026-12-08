"""Property checks for what the viewer streams to the page, on the Python side:
the self-describing layout (ledlab/lighting_layout.py) and the frames packed with
it (ledlab/viewer_stream.py), for any set of lights, not only today's. The rules
are docs/VIEWER_API.md's, "Lighting stream (rgb8-lights-v1)": every device in
order with its first LED, optional maps only when they cover the device exactly,
a revision that changes with anything a reader decodes by, and frames of exactly
5 + ceil(devices / 8) + 3 x led_total bytes whose lights read back as rendered.
The page's own decoder reads the same frames in tests/test_prop_stream.mjs."""
import base64
import math
import unittest

from ledlab import lighting_layout
from ledlab.lighting_layout import FORMAT, layout
from ledlab.linkmap import FAN_LEDS, STRAND_ORDER
from ledlab.state import LIGHTS
from ledlab.viewer_stream import compact_colors, lighting_frame, lighting_state, pixel_bytes

from tests.props import Gen, forall

KNOWN = tuple(LIGHTS.items())
STRANGERS = ('cooler', 'widget-7', 'fan-99', 'fan-x', 'ram-2', 'ram-9', 'gpu-1', 'strip-2', 'board-2', 'Keyboard',
             'lcd', 'deck-dial', 'monitor', 'case strip', 'ключ', '')


def _lights(rnd):
    """A set of lights in an order: some of today's (their counts now and then not
    theirs), and lights this service does not know, in any order, each id once."""
    pool = list(KNOWN)
    rnd.shuffle(pool)
    chosen = []
    for device, count in pool[:rnd.choice((0, 1, len(pool), rnd.randint(0, len(pool))))]:
        if rnd.random() < 0.15:
            count = max(0, rnd.choice((0, 1, count - 1, count + 1, 13, 12, 146, rnd.randint(0, 200))))
        chosen.append((device, count))
    for device in rnd.sample(STRANGERS, rnd.choice((0, 0, 1, 3))):
        chosen.insert(rnd.randint(0, len(chosen)), (device, rnd.choice((0, 1, 8, rnd.randint(0, 64)))))
    if not rnd.randrange(10):
        chosen = list(KNOWN)                # today's lights, as the engine has them
    return tuple(chosen)


light_sets = Gen(_lights)


def _rendered(rnd, count):
    """What /v1/lighting may say a light shows: mostly every LED a colour, else a
    light that is not there, a count that is not its own, a channel that is not one."""
    colors = [[rnd.choice((0, 255, rnd.randint(0, 255))) for _ in range(3)] for _ in range(count)]
    roll = rnd.random()
    if roll < 0.12 and count:
        colors[rnd.randrange(count)][rnd.randrange(3)] = rnd.choice((256, -1, True, False, 1.0, 254.5, None, '7', 2**70))
    elif roll < 0.2:
        colors = colors[:-1] if count and rnd.random() < 0.5 else colors + [[1, 2, 3]]
    elif roll < 0.25 and count:
        colors[rnd.randrange(count)] = rnd.choice(((1, 2, 3), [1, 2], [1, 2, 3, 4], None, 'abc', {'r': 1}))
    elif roll < 0.3:
        colors = rnd.choice((None, 'nothing', 7, {'0': [1, 2, 3]}, tuple(colors)))
    return colors


def _lighting(rnd, lights):
    """/v1/lighting as the viewer reads it, for these lights, with what an engine may get wrong."""
    lighting = {}
    for device, count in lights:
        roll = rnd.random()
        if roll < 0.05:
            continue                        # not in the answer at all
        if roll < 0.08:
            lighting[device] = rnd.choice((5, None, 'x', []))
            continue
        observed = {'status': rnd.choice(('ok', 'ok', 'ok', 'unavailable', 'stale', None, 'OK')),
                    'rendered_colors': _rendered(rnd, count), 'reason': rnd.choice((None, 'no reply', 'dropped'))}
        if rnd.random() < 0.03:
            observed = rnd.choice(('ok', None, [observed]))
        lighting[device] = {'led_count': count, 'observed': observed,
                            'desired': {'mode': rnd.choice(('scene', 'solid', 'pixels', 'off', 'onboard'))}}
    return lighting


def _frame(rnd):
    lights = _lights(rnd)
    return lights, _lighting(rnd, lights)


frames = Gen(_frame)


def _colours_and_count(rnd):
    count = rnd.choice((0, 1, 3, 4, 34, rnd.randint(0, 60)))
    return _rendered(rnd, count), count


def plain_colours(colors, count):
    """docs/VIEWER_API.md: "Values are the engine's unsigned 8-bit colors": a light is
    lit when it gives every one of its LEDs as [r, g, b], each a whole number 0-255
    (never True, never 2.0), and as many LEDs as the layout says."""
    if not isinstance(colors, list) or len(colors) != count:
        return None
    if not all(isinstance(rgb, list) and len(rgb) == 3 and all(type(c) is int and 0 <= c <= 255 for c in rgb) for rgb in colors):
        return None
    return [list(rgb) for rgb in colors]


def live_colours(lighting, device, count):
    """What a light's slot must carry: its colours when its engine entry says ok and
    they are colours, else None (a cleared bit and zero bytes)."""
    entry = lighting.get(device)
    observed = entry.get('observed') if isinstance(entry, dict) else None
    if not isinstance(observed, dict) or observed.get('status') != 'ok':
        return None
    return plain_colours(observed.get('rendered_colors'), count)


def read_frame(encoded, described):
    """A `lighting` frame read as docs/VIEWER_API.md writes it: version byte 1, the
    layout's 4-byte revision, an availability bit per device (bit i % 8 of byte
    i // 8), then every device's LEDs as R, G, B. {id: [[r, g, b], ...] or None};
    a cleared bit must have zero bytes, and the frame must end where the layout does."""
    raw = base64.b64decode(encoded, validate=True)
    devices = described['devices']
    head = 5 + math.ceil(len(devices) / 8)
    assert raw[0] == 1 and raw[1:5].hex() == described['revision'], raw[:5]
    lights, at = {}, head
    for i, device in enumerate(devices):
        chunk = raw[at:at + 3 * device['led_count']]
        at += 3 * device['led_count']
        if raw[5 + i // 8] >> (i % 8) & 1:
            lights[device['id']] = [list(chunk[k:k + 3]) for k in range(0, len(chunk), 3)]
        else:
            assert chunk == bytes(len(chunk)), f"{device['id']}: an unavailable light has zero bytes"
            lights[device['id']] = None
    assert at == len(raw), (at, len(raw))
    spare = len(devices) % 8
    assert not spare or raw[head - 1] >> spare == 0, 'the mask bits after the last device are clear'
    return lights


class LayoutTests(unittest.TestCase):
    @forall(light_sets, runs=300)
    def test_a_layout_lists_every_light_in_order_with_its_first_led(self, lights):
        """"Every device has id, kind, name, led_count and first_led (its first LED's
        index across the frame)"; led_total is their sum; the revision is 8 hex."""
        described = layout(lights)
        self.assertEqual(described['format'], FORMAT)
        self.assertEqual([(d['id'], d['led_count']) for d in described['devices']], list(lights))
        first = 0
        for device in described['devices']:
            self.assertEqual(device['first_led'], first)
            self.assertTrue({'id', 'kind', 'name', 'led_count', 'first_led'} <= set(device))
            first += device['led_count']
        self.assertEqual(described['led_total'], first)
        self.assertRegex(described['revision'], r'\A[0-9a-f]{8}\Z')

    @forall(light_sets, runs=300)
    def test_every_map_a_layout_carries_covers_its_light_exactly(self, lights):
        """"Optional maps say where each LED sits and are present only when they cover
        the device's count exactly": zones run from 0 without gaps to its count, keys
        and led_names have one entry an LED, a grid is its count, the bar's slots are
        slots of the light; a light not known here is `unknown` with no map."""
        for device in layout(lights)['devices']:
            count = device['led_count']
            if 'zones' in device:
                start = 0
                for zone in device['zones']:
                    self.assertEqual(zone['start'], start, device['id'])
                    self.assertGreaterEqual(zone['count'], 0)
                    start += zone['count']
                self.assertEqual(start, count, device['id'])
            for key in ('keys', 'led_names'):
                if key in device:
                    self.assertEqual(len(device[key]), count, (device['id'], key))
            if 'grid' in device:
                self.assertEqual(device['grid']['columns'] * device['grid']['rows'], count)
            if 'bar' in device:
                self.assertTrue(all(0 <= slot < count for slot in device['bar']))
                self.assertTrue(all(device['keys'][slot] is None for slot in device['bar'] if 'keys' in device))
            if device['kind'] == 'unknown':
                self.assertFalse({'zones', 'keys', 'led_names', 'grid', 'bar'} & set(device), device['id'])
            if device['id'] not in LIGHTS and not device['id'].startswith('fan-'):
                self.assertEqual(device['kind'], 'unknown', device['id'])

    @forall(light_sets, Gen(lambda rnd: (rnd.randrange(5), rnd.random(), rnd.random())), runs=300)
    def test_the_revision_changes_when_anything_a_reader_decodes_by_changes(self, lights, change):
        """"The revision changes whenever anything a reader decodes by changes": one
        light more or less, one count, one id, two lights' order; and the same lights
        always give the same revision."""
        how, where, other = change
        changed = list(lights)
        if how == 0 or not changed:
            changed.insert(int(where * (len(changed) + 1)), ('new-light', int(other * 9)))
        else:
            at = int(where * len(changed))
            device, count = changed[at]
            if how == 1:
                changed.pop(at)
            elif how == 2:
                changed[at] = (device, count + 1 if other < 0.5 or not count else count - 1)
            elif how == 3:
                changed[at] = (device + '-renamed', count)
            elif len(changed) > 1 and changed[at] != changed[at - 1]:
                changed[at - 1], changed[at] = changed[at], changed[at - 1]
            else:
                changed.append(('new-light', 1))
        self.assertEqual(layout(tuple(lights))['revision'], layout(lights)['revision'])
        self.assertNotEqual(layout(tuple(changed))['revision'], layout(lights)['revision'], (lights, changed))


class FrameTests(unittest.TestCase):
    @forall(frames, runs=300)
    def test_a_frame_is_as_long_as_its_layout_says_and_carries_its_revision(self, made):
        """"Its size is always 5 + ceil(devices / 8) + 3 x led_total of the layout with
        the same revision", the version byte 1 first and the revision's 4 bytes next."""
        lights, lighting = made
        described = layout(lights)
        raw = base64.b64decode(lighting_frame(described, lighting), validate=True)
        self.assertEqual(len(raw), 5 + math.ceil(len(lights) / 8) + 3 * described['led_total'])
        self.assertEqual(raw[0], 1)
        self.assertEqual(raw[1:5], bytes.fromhex(described['revision']))

    @forall(frames, runs=300)
    def test_every_light_reads_back_as_rendered_or_as_not_there(self, made):
        """"An unavailable light has its bit cleared and zero bytes; a set bit with black
        is a real black. Values are the engine's unsigned 8-bit colors with no palette,
        quantization or smoothing": a light whose engine entry says ok and whose
        colours are colours, as many as its layout says, reads back exactly; any other
        is not there, whatever is wrong with it."""
        lights, lighting = made
        described = layout(lights)
        read = read_frame(lighting_frame(described, lighting), described)
        self.assertEqual(list(read), [device for device, _ in lights])
        for device, count in lights:
            self.assertEqual(read[device], live_colours(lighting, device, count), device)

    @forall(frames, runs=200)
    def test_the_state_of_every_light_is_said_once(self, made):
        """lighting-state: each light of the layout once, with its mode, status and
        reason; "reason is Engine unavailable while the engine cannot be read"."""
        lights, lighting = made
        described = layout(lights)
        said = lighting_state(described, lighting)
        self.assertEqual(said['revision'], described['revision'])
        self.assertEqual(list(said['devices']), [device for device, _ in lights])
        for device, _ in lights:
            entry = said['devices'][device]
            self.assertEqual(set(entry), {'mode', 'status', 'reason'})
            self.assertIsInstance(entry['status'], (str, type(None)))
        nobody = lighting_state(described, {})
        self.assertTrue(all(entry == {'mode': None, 'status': 'unavailable', 'reason': 'Engine unavailable'}
                            for entry in nobody['devices'].values()))


class PixelTests(unittest.TestCase):
    @forall(Gen(_colours_and_count), runs=1000)
    def test_the_quick_pixel_test_gives_the_plain_one(self, made):
        """viewer_stream.pixel_bytes: "The same test, made in C when every LED is a plain
        list ... Anything else gets the test channel by channel": the bytes of every
        LED's R, G, B when the colours are colours, else None, the same either way."""
        colors, count = made
        plain = plain_colours(colors, count)
        self.assertEqual(pixel_bytes(colors, count), None if plain is None else bytes(c for rgb in plain for c in rgb))

    @forall(Gen(lambda rnd: [[rnd.randint(0, 255) for _ in range(3)] for _ in range(rnd.randint(0, 40))]), runs=200)
    def test_a_list_of_its_own_kind_is_read_as_a_list(self, colors):
        class Row(list):
            pass
        self.assertEqual(pixel_bytes([Row(rgb) for rgb in colors], len(colors)), bytes(c for rgb in colors for c in rgb))
        self.assertEqual(pixel_bytes(Row(colors), len(colors)), bytes(c for rgb in colors for c in rgb))


def _fans_snapshot(rnd):
    """What the legacy frame is made from (fan_map.fan_snapshot): the twelve fans in
    channel order and the strip, each with a status and colours that may not be any."""
    fans = [{'status': rnd.choice(('ok', 'ok', 'unavailable')), 'colors': _rendered(rnd, len(FAN_LEDS[ch])), 'led_count': len(FAN_LEDS[ch])}
            for ch in STRAND_ORDER]
    tail = [rnd.randint(0, 255) for _ in range(3)] if rnd.random() < 0.8 else rnd.choice((None, [1, 2], [256, 0, 0]))
    strip = {'status': rnd.choice(('ok', 'ok', 'unavailable')), 'colors': _rendered(rnd, 13),
             'tail_status': rnd.choice(('ok', 'unavailable')), 'tail_color': tail}
    return {'fans': fans, 'case_strip': strip}


class LegacyFrameTests(unittest.TestCase):
    @forall(Gen(_fans_snapshot), runs=200)
    def test_the_legacy_frame_is_1028_bytes_its_mask_saying_which_groups_are_there(self, snapshot):
        """docs/VIEWER_API.md, "Legacy color frame": exactly 1,028 bytes, a two-byte
        little-endian mask (bits 0-11 the fans in channel order 1, 2, 3, 4, 5, 6, 13,
        14, 15, 16, 17, 18, bit 12 the strip, bit 13 the tail), the 328 fan RGBs, the
        13 of the strip and one for the tail; a group not there is zero-filled."""
        raw = base64.b64decode(compact_colors(snapshot), validate=True)
        self.assertEqual(len(raw), 1028)
        self.assertEqual(STRAND_ORDER, [1, 2, 3, 4, 5, 6, 13, 14, 15, 16, 17, 18])
        mask, at = int.from_bytes(raw[:2], 'little'), 2
        groups = [(fan['status'], fan['colors'], fan['led_count']) for fan in snapshot['fans']]
        strip = snapshot['case_strip']
        groups += [(strip['status'], strip['colors'], 13), (strip['tail_status'], [strip['tail_color']], 1)]
        for bit, (status, colors, count) in enumerate(groups):
            chunk = raw[at:at + 3 * count]
            at += 3 * count
            plain = plain_colours(colors, count) if status == 'ok' else None
            self.assertEqual(bool(mask >> bit & 1), plain is not None, bit)
            self.assertEqual(chunk, bytes(c for rgb in plain for c in rgb) if plain else bytes(3 * count), bit)
        self.assertEqual(mask >> 14, 0)
        self.assertEqual(at, len(raw))


class TodaysLightsTests(unittest.TestCase):
    def test_todays_layout_describes_every_light_the_engine_registers(self):
        """The lights the engine registers today, each described with its own kind."""
        described = layout(tuple(LIGHTS.items()))
        self.assertEqual({d['id']: d['led_count'] for d in described['devices']}, LIGHTS)
        self.assertEqual([d['kind'] for d in described['devices'] if d['kind'] == 'unknown'], [])
        self.assertIs(lighting_layout.layout(tuple(LIGHTS.items())), described)     # made once, kept


if __name__ == '__main__':
    unittest.main()
