"""Property checks for the bytes the app sends to its fast lights: the engine's frames
(and the viewer's copy of them), the fans' frame as their hub takes it and the speeds
they are set to. Each rule is tried on many made-up inputs (tests/props.py). Every
transport here is a made-up one that keeps what it is handed and answers as the
device's layout says: no device node and no port is opened. Beside each rule is where
it is written down.

The keyboard and the headset stand are in test_prop_wire_desk.py; the mousepad's own
reports in test_mm700.py and the mouse's in test_nightsword.py; the board chip,
the RAM and the deck in test_prop_wire_chips.py; the power supply's and the fans'
readings in test_prop_wire_sensors.py; the LINK hubs, the cooler screen, the card and
the board's own light in test_prop_wire_second.py."""
import struct
import unittest

from ledlab import engine, galleon, linkhub, mm700, nightsword, st100
from ledlab.linkmap import FAN_LEDS, STRAND_LEN, STRAND_ORDER
from ledlab.state import LIGHTS, State
from tests.props import Gen, booleans, bytes_, dicts, floats, forall, ints, lists, one_of, sampled, tuples

# -- made-up inputs -------------------------------------------------------------------

def channels():
    """One channel of a colour as a scene hands it to the engine: in range, past either
    end (Time Warp's make-up and a crossfade go over 255), and the edges where the
    limit or the whole part turns."""
    return one_of(floats(0, 255), floats(-300, 1200),
                  sampled((0.0, -0.0, 255.0, 255.00000000001, 254.99999999999, 256.0, 1e-12, 0.5, 1e6)))


def float_colours():
    channel = channels()
    return tuples(channel, channel, channel)


def strand(count=STRAND_LEN):
    """A whole row of colours at once (the strand, the keyboard): in range, overdriven,
    or both."""
    def draw(rnd):
        top = rnd.choice((255.0, 255.0, 400.0, 1275.0))
        return [(rnd.uniform(-5, top), rnd.uniform(-5, top), rnd.uniform(-5, top)) for _ in range(count)]
    return Gen(draw)


def levels():
    """A brightness k the engine packs at: full (every light while Time Warp is on), off,
    the edges and anything between."""
    return one_of(sampled((1.0, 0.0, 0.5, 1e-9, 0.999999999)), floats(0, 1))


def plain_pack(colours, k, stride=3, prefix=b''):
    """engine.pack_colors as its docstring has it: each channel times k; when the
    brightest of the three is over 255, all three times 255 over it, one factor for
    the light, so its hue stays; then the whole part, nothing under 0; `stride` bytes
    a light after `prefix`, the bytes past the third left 0."""
    out = bytearray(prefix)
    for colour in colours:
        r, g, b = (c * k for c in colour)
        top = max(r, g, b)
        if top > 255.0:
            s = 255.0 / top
            r, g, b = r * s, g * s, b * s
        out += bytes(int(c) if c > 0.0 else 0 for c in (r, g, b)) + bytes(stride - 3)
    return bytes(out)


class Clock:
    """A made-up time.monotonic that moves only when told."""

    def __init__(self, now=1000.0):
        self.now = now

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class Recorded:
    """The workers' recorded outputs, as Telemetry.light_outputs answers: (up?, colours)."""

    def __init__(self, outputs):
        self.outputs = outputs

    def light_outputs(self, devices):
        return [self.outputs[device] for device in devices]


# -- the engine's frames ------------------------------------------------------------------

class PackTests(unittest.TestCase):
    @forall(lists(float_colours(), max_size=40), levels(), sampled((3, 4)),
            one_of(sampled((b'', struct.pack('<IH', 22, 4))), bytes_(0, 12)))
    def test_the_packer_gives_the_plain_ways_bytes_at_every_brightness(self, lights, k, stride, prefix):
        # engine.pack_colors: at full brightness it skips the multiply and looks at the
        # limit only for an overdriven light, "the same bytes, about a fifth sooner"
        self.assertEqual(engine.pack_colors(lights, k, stride, prefix), plain_pack(lights, k, stride, prefix))

    @forall(float_colours(), levels())
    def test_an_overdriven_light_is_scaled_down_as_one_and_keeps_its_hue(self, colour, k):
        """The limit's own words: an overdriven colour "scales down instead of clipping
        per channel, which would bleach it toward white". So its brightest channel lands
        on 255 and each channel on its share of that. 255 / top * top can fall an ulp
        short of 255, and the whole part then makes it 254 (about one overdriven light
        in eight), so each channel is held to within one step of its share."""
        r, g, b = (c * k for c in colour)
        top = max(r, g, b)
        sent = engine.pack_colors([colour], k)
        if top <= 255.0:                            # under the limit nothing is scaled
            self.assertEqual(sent, bytes(int(c) if c > 0 else 0 for c in (r, g, b)))
            return
        self.assertIn(max(sent), (254, 255))
        for byte, c in zip(sent, (r, g, b)):
            share = max(0.0, c * 255.0 / top)
            self.assertLessEqual(byte, share + 1e-9)
            self.assertGreater(byte, share - 1 - 1e-9)

    @forall(lists(float_colours(), max_size=24), levels())
    def test_the_decks_keys_get_the_same_limit_as_whole_numbers(self, lights, k):
        # engine.clamp_colors: "Same limit as pack_colors, as int tuples"
        packed = engine.pack_colors(lights, k)
        self.assertEqual(engine.clamp_colors(lights, k), [tuple(packed[i:i + 3]) for i in range(0, len(packed), 3)])


class StrandTests(unittest.TestCase):
    def test_every_fan_is_one_run(self):
        # what light_frame's fast path stands on: each fan is one run of the hub's frame, three bytes a light
        for ch, leds in FAN_LEDS.items():
            self.assertEqual(engine._FAN_BYTES[f'fan-{ch}'], (3 * leds[0].i, 3 * (leds[-1].i + 1)), ch)
            self.assertEqual([led.i for led in leds], list(range(leds[0].i, leds[-1].i + 1)), ch)
        self.assertEqual(sorted(engine._FAN_BYTES.values())[-1][1], 3 * STRAND_LEN)
        # nothing the engine sends has a fourth byte a light
        for gone in ('_strand_bytes', '_rgbx_run', '_rgb', '_MOUSE_OFFSETS', '_MOUSE_RUN'):
            self.assertFalse(hasattr(engine, gone), gone)


def plain_light_frame(lights, payloads, outputs):
    """A frame of /v1/lighting/frames as docs/API.md has it: one bit a light (bit i % 8 of
    byte i // 8), set when the light is up and its colours are whole, then each light's
    RGB in that order, zeros for a light that is not; the fans, keyboard, deck keys,
    mouse, stand and pad as the engine sent them, the rest as their workers recorded."""
    hub_payload, keyboard, deck_keys, mouse, stand, pad = payloads
    mask, pixels = bytearray((len(lights) + 7) // 8), bytearray()
    for i, ((device, count), (up, recorded)) in enumerate(zip(lights, outputs)):
        if device.startswith('fan-'):       # the fans' frame is three bytes a light, as their hub takes it
            data = bytes(hub_payload[3 * led.i + c] for led in FAN_LEDS[int(device[4:])] for c in range(3)) if hub_payload else None
        elif device == 'keyboard':
            data = keyboard
        elif device == 'deck-keys':
            data = bytes(c for colour in deck_keys for c in colour) if deck_keys else None
        elif device == 'mouse':
            data = mouse
        elif device == 'headset-stand':
            data = stand
        elif device == 'mousepad':
            data = pad
        else:
            data = bytes(c for colour in recorded for c in colour) if recorded is not None and len(recorded) == count else None
        if up and data is not None and len(data) == 3 * count:
            mask[i // 8] |= 1 << i % 8
            pixels += data
        else:
            pixels += bytes(3 * count)
    return bytes(mask), bytes(pixels)


def frames():
    """What one engine frame sent each fast light (or nothing: that light is not there),
    and what every light's worker last recorded, a light up or not, its colours whole,
    missing or of another count."""
    def draw(rnd):
        def sent(size):
            return rnd.randbytes(size) if rnd.random() < 0.8 else None
        payloads = engine.FramePayloads(
            sent(3 * STRAND_LEN), sent(3 * galleon.LED_COUNT),
            [tuple(rnd.randbytes(3)) for _ in range(12)] if rnd.random() < 0.8 else None,
            sent(3 * nightsword.LED_COUNT), sent(3 * st100.LED_COUNT),
            sent(3 * mm700.LED_COUNT))
        outputs = {}
        for device, count in LIGHTS.items():
            n = rnd.choice((count, count, count, 0, count + 1))
            recorded = None if rnd.random() < 0.2 else [list(rnd.randbytes(3)) for _ in range(n)]
            outputs[device] = (rnd.random() < 0.8, recorded)
        return payloads, outputs
    return Gen(draw)


def held_fans():
    """The fans Time Warp holds, each at the brightness it went in at, let go or not
    (engine.warp_still)."""
    def draw(rnd):
        return {ch: [rnd.choice((rnd.random(), 1.0, 0.0, 0.5)), rnd.choice((None, rnd.uniform(0, 100)))]
                for ch in sorted(FAN_LEDS) if rnd.random() < 0.4}
    return Gen(draw)


FAN_OF = {led.i: ch for ch, leds in FAN_LEDS.items() for led in leds}


class FrameTests(unittest.TestCase):
    @forall(frames(), runs=120)
    def test_the_viewers_frame_is_each_light_as_sent_in_the_documented_layout(self, frame):
        payloads, outputs = frame
        lights = tuple(LIGHTS.items())
        got = engine.light_frame(lights, payloads, Recorded(outputs))
        self.assertEqual(got, plain_light_frame(lights, payloads, [outputs[device] for device, _ in lights]))
        mask, pixels = got
        self.assertEqual((len(mask), len(pixels)), ((len(lights) + 7) // 8, 3 * sum(count for _, count in lights)))

    @forall(strand(), levels(), held_fans(), runs=60)
    def test_a_held_fan_is_packed_at_its_own_brightness_and_every_other_at_the_frames(self, buf, k, held):
        # engine.warp_pack: "every held fan (warp_still) packed at the brightness it is held at instead of k"
        got = engine.warp_pack(engine.pack_colors(buf, k), buf, held, k)
        plain = b''.join(plain_pack([buf[i]], held[FAN_OF[i]][0] if FAN_OF[i] in held else k) for i in range(STRAND_LEN))
        self.assertEqual(got, plain)

    @forall(strand(), levels(), runs=60)
    def test_the_fans_frame_goes_to_their_hub_as_it_was_packed_every_light_in_its_place(self, buf, k):
        # engine.run leaves stage.Stage the packed strand, three bytes a light, and the hub file sends it on as
        # the hub's colour frame (linkhub.colour_packets): the write's length and type, then the bytes, cut at
        # what a packet holds; and no picture of these fans is dimmed by a port's budget (172 and 156 lights)
        payload = engine.pack_colors(buf, k)
        self.assertEqual(payload, b''.join(plain_pack([buf[i]], k) for i in range(STRAND_LEN)))
        first, second = linkhub.colour_packets(payload)
        self.assertEqual((first[:5], second[:5]), (bytes((0, 0, 1)) + linkhub.WRITE_COLOURS, bytes((0, 0, 1)) + linkhub.MORE_COLOURS))
        self.assertEqual(first[5:11], struct.pack('<HHH', len(payload) + 2, 0, linkhub.COLOURS_TYPE))
        self.assertEqual(first[11:] + second[5:5 + len(payload) - 502], payload)
        fans = [linkhub.Device(ch, 1 if len(leds) == 34 else 2, 0, 'made-up', 'a fan', len(leds), 'fan', True)
                for ch, leds in FAN_LEDS.items()]
        self.assertEqual(linkhub.budgeted(fans, payload), (payload, {}))


# -- the fans' speeds -----------------------------------------------------------------------

class FanSpeedTests(unittest.TestCase):
    @forall(dicts(sampled(STRAND_ORDER), one_of(ints(10, 100).map(lambda p: {'percent': p}),
                                                sampled(('Quiet', 'Loud')).map(lambda name: {'profile': name})), max_size=6),
            ints(10, 100), booleans())
    def test_fan_speeds_go_to_every_fan_at_its_own_number_and_never_to_the_supply(self, fans, percent, blast):
        """state.State.fan_numbers is what the keeper of the fans' hub sets each fan to: what was set for that
        fan alone, else fan_percent; every fan 100 in Tornado Mode; a fan a settings file still has on a fan
        profile, of which there are none, at fan_percent. The hub file writes it with its floor (a fan is never set
        under 20) and never names the power supply (docs/HARDWARE.md: "Case-fan duty commands exclude the PSU")."""
        state = State(None)
        state.controls({'fan_percent': percent})
        for ch, setting in fans.items():
            state.fan(f'fan-{ch}', setting)
        state.blow(blast)
        numbers = state.fan_numbers()
        self.assertEqual(sorted(numbers), sorted(STRAND_ORDER))
        for ch in STRAND_ORDER:
            self.assertEqual(numbers[ch], 100 if blast else fans.get(ch, {}).get('percent', percent))
        wanted = state.fans_wanted()                # the same rule, as the API says it
        self.assertEqual(numbers, {ch: wanted['fans'].get(f'fan-{ch}', {}).get('percent', wanted['fan_percent']) for ch in STRAND_ORDER})
        found = [linkhub.Device(ch, 1, 0, 'made-up', 'a fan', 34, 'fan', True) for ch in STRAND_ORDER]
        found.append(linkhub.Device(25, 11, 2, 'made-up', 'HX1500i', 0, 'supply', True))
        written = linkhub.speeds(found, numbers)
        self.assertEqual(written, {ch: max(20, numbers[ch]) for ch in sorted(STRAND_ORDER)})
        self.assertNotIn(25, written)


if __name__ == '__main__':
    unittest.main()
