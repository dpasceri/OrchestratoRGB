"""Fans chained on the second D_LED plug of the board's light chip (orchestratorgb/devices/plug_fans.py).

However a device is plugged in, it is a device of this PC's own map like any other. What is held
here: the config's `chain` is checked like the config's other words, and the part is left out
without one and beside the twelve fans; each fan is a device of the map by the plug's letters
and its number along the chain, a plain fan of its size; the chip's one worker sends the
chain's frames on the plug's own pipe, a packet in a pass that sent nothing else, so what the
strip and the board are sent, and when, is what it is without the plug; and the keeper lights
the chain as it lights a hub's row, with no hub at all: written down with what it found, the
map's test pictures, and the theme's look on this PC's map, frame by frame.

Every device here is made up: the chip is tests/test_board.py's paced recorder, the hub the
hub file's own made-up hub (tests/test_linkhub.py), and the clock the keeper's tests' own
(tests/test_keeper.py). No real time passes in the keeper's runs and nothing is opened.
"""
import json
from pathlib import Path
import random
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from orchestratorgb.devices import board, case_strip, it8297, linkhub, parts, plug_fans
from orchestratorgb.engine import keeper, ownshow
from orchestratorgb.engine.state import State
from orchestratorgb.engine.telemetry import Telemetry
from orchestratorgb.link import beat, follow
from orchestratorgb.map import kinds, machine
from orchestratorgb.pc import config, found
from orchestratorgb.themes import rig
from tests.test_board import Clock, PacedChip, Until
from tests.test_keeper import SHOW, Wire
from tests.test_linkhub import PLAIN_B, PLAIN_B_SPEEDS, PLAIN_B_TEMPERATURES, SERIAL_A, SERIAL_B, MadeUpHub

CHAIN = [{'lights': 24, 'size': 120}, {'lights': 24, 'size': 140}, {'lights': 12, 'size': 120}]
FANS = ((24, 120), (24, 140), (12, 120))
ROWS = (('8297-1', 'fan120', 24), ('8297-2', 'fan140', 24), ('8297-3', 'fan120', 12))


class ConfigTests(unittest.TestCase):
    """The config's `chain`: the person's word on what is chained on the plug."""

    def test_a_chain_is_read_nearest_the_plug_first(self):
        said, faults = config.check({'parts': ['it8297-fans'], 'chain': CHAIN})
        self.assertEqual((said['parts'], said['chain'], faults), (('it8297-fans',), FANS, []))
        self.assertEqual(config.check({})[0]['chain'], None)

    def test_a_wrong_chain_is_no_word_and_the_part_is_left_out(self):
        for chain, why in (([], 'a list of the fans'), ({'lights': 24}, 'a list of the fans'),
                           ([{'lights': 24, 'size': 120}] * (plug_fans.FANS_MOST + 1), 'a list of the fans'),
                           ([{'lights': 0, 'size': 120}], 'fan 1 is'), ([{'lights': 24, 'size': 92}], 'fan 1 is'),
                           ([{'lights': 24.0, 'size': 120}], 'fan 1 is'), ([{'lights': True, 'size': 120}], 'fan 1 is'),
                           ([{'lights': 24, 'size': 120, 'name': 'x'}], 'fan 1 is'),
                           ([{'lights': 24, 'size': 120}, {'lights': 65, 'size': 120}], 'fan 2 is'),
                           ([{'lights': 64, 'size': 200}] * 5, '320 lights in all')):
            with self.subTest(chain=chain):
                said, faults = config.check({'parts': ['it8297-fans', 'nightsword-rgb'], 'chain': chain})
                self.assertEqual((said['chain'], said['parts']), (None, ('nightsword-rgb',)))
                self.assertTrue(faults[0].startswith('chain: ') and why in faults[0] and 'nothing is sent to that plug' in faults[0], faults)
                self.assertIn('it8297-fans is left out', faults[1])

    def test_the_part_without_a_chain_is_left_out_and_said(self):
        said, faults = config.check({'parts': ['it8297-fans']})
        self.assertEqual((said['parts'], len(faults)), ((), 1))
        self.assertIn('no chain', faults[0])

    def test_beside_the_twelve_fans_the_part_is_left_out_and_said(self):
        said, faults = config.check({'parts': ['twelve-fans', 'it8297-fans'], 'chain': CHAIN})
        self.assertEqual(said['parts'], ('twelve-fans',))
        self.assertEqual(len(faults), 1)
        self.assertTrue(faults[0].startswith('parts: it8297-fans and twelve-fans are both named'), faults)

    def test_the_plug_brings_devices_onto_this_pcs_map_as_a_hub_does(self):
        self.assertEqual(parts.MAPPED, ('icue-link-hub', 'it8297-fans'))
        self.assertTrue(parts.mapped(['it8297-fans']) and parts.mapped(['icue-link-hub', 'galleon-100-sd']))
        self.assertFalse(parts.mapped(['twelve-fans', 'it8297-strip']) or parts.mapped([]))
        self.assertEqual(parts.lights(['it8297-fans']), {})          # its lights are its map's, none of the shelf's


class ChainTests(unittest.TestCase):
    def test_each_fan_is_a_device_of_the_map_by_the_plugs_letters_and_its_number(self):
        chain = plug_fans.Chain(FANS)
        self.assertEqual((chain.rows, chain.lights, chain.led_class), (ROWS, 60, 1))
        for name, kind, lights in chain.rows:
            self.assertTrue(machine.NAME.fullmatch(name), name)
            self.assertEqual(kinds.rings(kind, lights), (kinds.Ring(lights, round(kinds.PLAIN_RING * kinds.PLAIN[kind], 1), 1),))
        self.assertEqual([plug_fans.led_class(n) for n in (1, 32, 33, 64, 65, 256)], [0, 0, 1, 1, 2, 2])
        self.assertEqual(plug_fans.names(2), ('8297-1', '8297-2'))

    def test_a_plain_fan_is_placed_turned_and_split_as_any_fan(self):
        held = {'case': 'plain', 'devices': {'8297-1': {'place': 'front-1', 'facing': 'out', 'turn': 30, 'layer': 'outer'}}}
        lights = machine.lights(ROWS, held)
        placed = [at for name, _, _, at in lights if name == '8297-1']
        self.assertEqual(len(placed), 24)
        middle = kinds.CASES['plain']['front-1'].at
        self.assertTrue(all(abs(sum((at[k] - middle[k]) ** 2 for k in range(3)) ** .5 - 55.4) < 0.01 for at in placed))
        self.assertEqual([at for name, _, _, at in lights if name != '8297-1'], [None] * 36)     # placed by nobody yet
        self.assertEqual(kinds.by_count(24), 'cap')                 # a count alone never says a plain fan
        split = machine.split_rings('fan120', 24, 30, 1)
        self.assertEqual(sum(colour == machine.SPLIT_START for colour in split[0]), 1)
        self.assertEqual(machine.step('fan140', 24), 15)

    def test_a_plain_fans_turn_comes_round_whole_and_moves_its_picture_one_light_a_press(self):
        """Sixteen lights do not divide 360: the step is exact (22.5) and a turn is rounded only as it is
        written, so sixteen presses come back to where they began, never to 352. Twenty-four do: 15."""
        upright = kinds.first_turn('fan120')
        mark, meet = kinds.mark('fan120')
        for count, step in ((16, 22.5), (24, 15)):
            self.assertEqual(machine.step('fan120', count), step)

            def white(turn, way):
                first, round_ = kinds.ring_turns('fan120', count, turn)[0]
                return [i for i in range(count) if machine.split_colour(i, count, first, way, round_, mark, meet) == machine.SPLIT_START]
            for way in (1, -1):
                for grows in (1, -1):
                    turns = [upright]
                    for _ in range(count):
                        turns.append(machine.turned(turns[-1], upright, step, grows, way))
                    self.assertEqual(turns[-1], upright, (count, way, grows))                   # a whole round, back where it began
                    self.assertEqual(len(set(turns[:-1])), count)                                # each light once on the way
                    lit = [white(turn, way) for turn in turns]
                    self.assertTrue(all(len(one) == 1 for one in lit))
                    moved = {(after[0] - before[0]) % count for before, after in zip(lit, lit[1:])}
                    self.assertEqual(len(moved), 1)                                              # the same way round every press ...
                    self.assertIn(moved.pop(), (1, count - 1))                                   # ... by one light
        self.assertEqual(machine.turned(359, 0, 22.5, 1), 0)        # a turn off the row comes onto it at the first press
        self.assertEqual(machine.turned(10, 0, 22.5, -1), 0)
        self.assertEqual(machine.turned(10, 0, 22.5, 1), 22)

    def test_the_worker_sends_a_frame_whole_a_packet_a_step_and_again_when_it_stands(self):
        chain, chip = plug_fans.Chain(FANS), PacedChip(Clock())
        sending = plug_fans.Sending(chain)
        self.assertFalse(sending.step(chip, it8297.PLUG_DATA, 0.0))         # nothing left yet: nothing sent
        first, second = bytes(range(180)), bytes(reversed(range(180)))
        chain.put(first)
        chain.put(second)                                                   # the newest wins
        self.assertTrue(all(sending.step(chip, it8297.PLUG_DATA, 0.1) for _ in range(3)))   # 60 lights: four packets of 19
        chain.put(first)
        self.assertTrue(sending.step(chip, it8297.PLUG_DATA, 0.1))         # the frame in hand goes whole first
        self.assertTrue(all(sending.step(chip, it8297.PLUG_DATA, 0.2) for _ in range(4)))   # then the newest, whole
        self.assertFalse(sending.step(chip, it8297.PLUG_DATA, 0.2 + plug_fans.AGAIN / 2))    # nothing new, and not yet again
        self.assertTrue(sending.step(chip, it8297.PLUG_DATA, 0.2 + plug_fans.AGAIN))         # the frame that stands, again
        packets = [args for name, args, _ in chip.calls if name == 'data_packet']
        self.assertEqual([(data_id, at) for data_id, at, _ in packets[:4]], [(0x59, 0), (0x59, 19), (0x59, 38), (0x59, 57)])
        self.assertEqual(b''.join(rgb for _, _, rgb in packets[:4]), second)
        self.assertEqual(b''.join(rgb for _, _, rgb in packets[4:8]), first)
        self.assertEqual(packets[8][1:], (0, first[:57]))
        sending.forget()                                                    # the chip opened again: what stands goes whole at once
        self.assertTrue(sending.step(chip, it8297.PLUG_DATA, 0.2 + plug_fans.AGAIN))
        self.assertEqual([args[1] for name, args, _ in chip.calls if name == 'data_packet'][-1], 0)
        with self.assertRaises(ValueError):
            chain.put(bytes(3))


class PacketTests(unittest.TestCase):
    def test_a_packet_on_the_plug_is_a_strip_packet_on_its_own_pipe(self):
        """The same header and GRB wire order as the strip's own packets (strip_data)."""
        class Written(it8297.IT8297):
            def __init__(self):
                self.sent = []

            def _feature(self, payload):
                self.sent.append(bytes(payload))
        colours = [(i, 2 * i, 3 * i) for i in range(1, 20)]
        strip, plug = Written(), Written()
        with patch.object(it8297.time, 'sleep'):
            strip.strip_data(it8297.PLUG_DATA, colours + colours[:5])
        plug.data_packet(it8297.PLUG_DATA, 0, bytes(part for colour in colours for part in colour))
        plug.data_packet(it8297.PLUG_DATA, 19, bytes(part for colour in colours[:5] for part in colour))
        self.assertEqual(plug.sent, strip.sent)
        self.assertEqual(plug.sent[0][:5], bytes((0xCC, 0x59, 0, 0, 57)))
        self.assertEqual(plug.sent[0][5:8], bytes((2, 1, 3)))           # green first
        for bad in (b'', bytes(3 * 20), bytes(4)):
            with self.assertRaises(ValueError):
                plug.data_packet(it8297.PLUG_DATA, 0, bad)


class Stamped(list):
    """A chip's calls, each with the made-up clock as it was made."""

    def __init__(self, clock):
        super().__init__()
        self.clock, self.at = clock, []

    def append(self, call):
        self.at.append(self.clock.now)
        super().append(call)


class TimedChip(PacedChip):
    """The paced recorder, whose packets on a plug's pipe take a made-up millisecond each, as a
    feature report does."""

    def data_packet(self, data_id, first, rgb):
        self.calls.append(('data_packet', (data_id, first, bytes(rgb)), {}))
        self.clock.sleep(0.001)


class WorkerTests(unittest.TestCase):
    """The chip's one worker with the plug: the strip and the board are sent what they are
    sent without it, at the same moments; the plug's packets go between, never back to back,
    each within the wait of a pass that sent nothing else."""

    def run_worker(self, names, plug, seconds=70.0, put=None):
        clock, chips = Clock(), []
        state = State(None, names)

        def chip(*_, **__):
            chips.append(TimedChip(clock))
            chips[-1].calls = Stamped(clock)
            return chips[-1]
        until = Until(clock, clock.now + seconds)
        if put is not None:                         # the keeper's frames, left on the chain as the clock moves on
            wait = until.wait

            def waiting(gap):
                put(clock.now)
                return wait(gap)
            until.wait = waiting
        with patch.object(case_strip, 'IT8297', chip), patch.object(case_strip, 'time', clock), \
                patch.object(board, 'time', clock), patch.object(case_strip, 'rng', random.Random(7)), patch('builtins.print') as said:
            case_strip.run(until, state, Telemetry(), *(() if plug is None else (plug,)))
        calls = [(at, call) for chip in chips for at, call in zip(chip.calls.at, chip.calls)]
        return calls, [line.args[0] for line in said.call_args_list]

    def test_the_strip_and_the_board_get_what_they_get_without_the_plug_and_when(self):
        names = ['it8297-strip', 'x570-aorus-xtreme']
        alone, _ = self.run_worker(names, None)
        chain = plug_fans.Chain(FANS)
        frames = iter(bytes((n % 256,)) * 180 for n in range(10 ** 6))
        beside, said = self.run_worker(names, chain, put=lambda now: chain.put(next(frames)))
        ours = [(at, call) for at, call in beside if call[0] == 'data_packet']
        self.assertGreater(len(ours), 300)
        self.assertTrue(all(call[1][0] == it8297.PLUG_DATA for _, call in ours))

        def without_the_plug(calls):                # the plug's own bit and class taken out of the one command each shares
            out = []
            for at, (name, args, kwargs) in calls:
                if name == 'data_packet':
                    continue
                if name == 'builtin_mask':
                    args = (args[0] & ~it8297.PLUG_MASK,)
                if name == 'set_led_counts':
                    kwargs = {key: value for key, value in kwargs.items() if key != 'd2'}
                out.append((at, name, args, kwargs))
            return out
        self.assertEqual(without_the_plug(beside), without_the_plug(alone))
        self.assertIn(((it8297.STRIP_MASK | it8297.PLUG_MASK,), {}), [call[1:] for _, call in beside if call[0] == 'builtin_mask'])
        self.assertIn(((), {'d1': 1, 'd2': chain.led_class}), [call[1:] for _, call in beside if call[0] == 'set_led_counts'])
        # a packet of the plug's in a pass of its own: the chip had nothing else for a pass's wait before it and after it
        times = [at for at, _ in beside]
        for at, _ in ours:
            here = times.index(at)
            self.assertGreaterEqual(at - times[here - 1], 0.03 - 1e-9)
            if here + 1 < len(times):
                self.assertGreaterEqual(times[here + 1] - at, 0.03 - 1e-9)      # the packet's own millisecond is within that wait
        self.assertIn("the second plug's 3 fans claimed", said[0])

    def test_a_pc_with_the_plug_alone_writes_neither_the_strip_nor_the_board_and_hands_the_plug_back(self):
        chain = plug_fans.Chain(FANS)
        chain.put(bytes(180))
        calls, said = self.run_worker(['it8297-fans'], chain, seconds=5.0)
        named = [call[0] for _, call in calls]
        self.assertNotIn('strip_data', named)
        self.assertFalse([call for _, call in calls if call[0] in ('effect', 'colorcycle', 'apply', 'clear_slots')])
        # claimed three times as the chip is opened and again at the first pass, as the strip is; handed back at the stop
        self.assertEqual([call[1:] for _, call in calls if call[0] == 'builtin_mask'], [((it8297.PLUG_MASK,), {})] * 4 + [((0,), {})])
        # every plug's class is set by one command: the plugs that are not the app's get the largest, so that
        # nothing the chip runs on them itself is cut (beside the app's strip they are as the strip has them)
        most = it8297.CLASS_MOST
        counts = [call[1:] for _, call in calls if call[0] == 'set_led_counts']
        self.assertEqual(counts, [((), {'d1': most, 'd2': chain.led_class, 'd3': most, 'd4': most})] * len(counts))
        self.assertTrue(counts)
        self.assertEqual((most, (32, 64, 256, 512, 1024)[most]), (4, 1024))   # it8297.IT8297.set_led_counts: 4 is 1024 lights
        self.assertEqual(named.count('data_packet') % 4, 0)                 # whole frames of 60 lights, four packets each
        self.assertIn("no strip is this PC's", said[0])
        self.assertIsNone(chain.fault)                                       # the chip was reached

    def test_a_chip_that_cannot_be_opened_leaves_its_fault_on_the_chain_until_it_is_reached(self):
        chain, tries = plug_fans.Chain(FANS), []
        clock = Clock()
        state = State(None, ['it8297-fans'])

        def chip(*_, **__):
            tries.append(clock.now)
            if len(tries) < 3:
                raise PermissionError(13, 'Permission denied', '/dev/hidraw7')
            made = TimedChip(clock)
            made.calls = Stamped(clock)
            return made
        until = Until(clock, clock.now + 14.0)
        faults, wait = [], until.wait
        until.wait = lambda gap: (faults.append(chain.fault), wait(gap))[1]
        with patch.object(case_strip, 'IT8297', chip), patch.object(case_strip, 'time', clock), \
                patch.object(board, 'time', clock), patch('builtins.print'):
            case_strip.run(until, state, Telemetry(), chain)
        self.assertEqual([round(later - sooner) for sooner, later in zip(tries[:3], tries[1:3])], [5, 5])     # tried again every five seconds
        self.assertEqual(faults[0], "[Errno 13] Permission denied: '/dev/hidraw7'")
        self.assertIsNone(faults[-1])                                       # and cleared once the chip was reached

    def test_without_the_plug_nothing_goes_to_its_pipe(self):
        calls, _ = self.run_worker(['it8297-strip', 'x570-aorus-xtreme'], None, seconds=5.0)
        self.assertNotIn('data_packet', [call[0] for _, call in calls])
        self.assertTrue(all(call[1][0] & it8297.PLUG_MASK == 0 for _, call in calls if call[0] == 'builtin_mask'))


class ViewerTests(unittest.TestCase):
    """The viewer draws the plug's fans as it draws a hub's: placed and posed by the same map,
    each a plain fan of its size, its lights a row of their own, lit by the same look."""

    def test_the_plugs_fans_are_drawn_and_lit_by_the_rows_the_keeper_lights(self):
        from orchestratorgb.page import fan_map
        found_rows = [('C0DE-1', 'qx', 34), *ROWS]
        entries = {'C0DE-1': ('front-1', 'out', 135), '8297-1': ('front-2', 'out', 0), '8297-2': ('top-1', 'in', 90)}
        told = {'case': 'plain', 'test': '', 'test_device': '', 'age': 0.0, 'devices': [
            {'name': name, 'kind': kind, 'lights': lights, 'place': entries.get(name, (None,))[0],
             'facing': entries[name][1] if name in entries else None, 'turn': entries[name][2] if name in entries else None,
             'layer': 'outer' if name in entries else None, 'air': None} for name, kind, lights in found_rows]}
        told = fan_map.told_of(told, {})
        self.assertEqual([device['size'] for device in told['devices']], [120, 120, 140, 120])     # a plain fan's is its kind's
        drawn = fan_map.drawn_map(told)
        self.assertEqual(sorted(drawn['devices']), ['8297-1', '8297-2', 'C0DE-1'])
        plug = drawn['devices']['8297-2']
        self.assertEqual((len(plug['rings']), len(plug['rings'][0]), plug['step'], plug['lit']), (1, 24, 15, [True]))
        self.assertNotIn('step', drawn['devices']['C0DE-1'])
        middle = kinds.CASES['plain']['top-1'].at
        self.assertTrue(all(abs(sum((at[k] - middle[k]) ** 2 for k in range(3)) ** .5 - 64.6) < 0.01 for at in plug['rings'][0]))
        shown = fan_map.shown_devices(told, drawn, every=True)
        self.assertEqual([(device['name'], device['place'], device['size']) for device in shown],
                         [('C0DE-1', 'front-1', 120), ('8297-1', 'front-2', 120), ('8297-2', 'top-1', 140), ('8297-3', None, None)])
        plan = fan_map.lights_plan(told['devices'], {device['name'] for device in shown})
        self.assertEqual((plan['hubs'], plan['held']), ({'C0DE': 34, '8297': 60}, {'C0DE': ((0, 34),)}))
        # the look the page draws the plug's row by is the one the keeper lights it by: the same lights, from the same map
        held = {'case': 'plain', 'devices': {name: {'place': place, 'facing': facing, 'turn': turn, 'layer': 'outer'}
                                             for name, (place, facing, turn) in entries.items()}}
        self.assertEqual(rig.told_lights(told), rig.lights_of(found_rows, held))
        self.assertEqual(fan_map.fan_size('8297-1', 'fan200', {'8297-1': 120}), 200)       # never the viewer's sizes file
        self.assertNotIn('fan120', fan_map.MAP_FANS)


class Look:
    """A made-up look that says in its colours where the map puts each light and when: red its
    height, green the show time, blue how far round it is."""

    def __init__(self, lights):
        self.lights = lights

    def frame(self, t, devices=None):
        return [((light.at[1] % 256.0) if light.at else 3.0, (40.0 * t) % 256.0, 5.0 * light.index)
                for light in self.lights if devices is None or light.device in devices]


class KeeperTests(unittest.TestCase):
    """The keeper with the plug's fans and no hub: as the app runs it on a PC whose config names
    it8297-fans and no icue-link-hub (it finds no hub and opens none)."""

    def setUp(self):
        self.where = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.wire = Wire((), None)
        self.show = beat.ShowClock(lambda: beat.EPOCH + SHOW + self.wire(), self.wire)
        self.playing = ('firefly', 3.0, 0.75, None, 0, None)
        self.enterContext(patch.object(rig, '_class', {'firefly': Look}.get))

    def chain(self):
        made, wire = plug_fans.Chain(FANS), self.wire
        made.sent = []
        put = made.put

        def putting(frame):
            made.sent.append((wire.now, bytes(frame)))
            put(frame)
        made.put = putting
        return made

    def keeper(self, chain, find=dict, open_door=None):
        def refused(*_):
            raise AssertionError('a hub was opened')
        subject = ownshow.keeper(self.where, lambda: self.playing, threading.Event(), self.show, every=None, find=find,
                                 open_door=open_door or refused, clock=self.wire, sleep=self.wire.sleep, listen=0, plug=chain)
        subject.pause, wire = self.wire.pause, self.wire

        def resting(stop, seconds):
            wire.on(seconds)
            time.sleep(0)
        subject.rest = resting
        return subject

    def test_with_no_hub_the_plugs_fans_are_written_down_and_lit_by_the_look_on_this_pcs_map(self):
        machine.set_case('plain', self.where)
        machine.put('8297-1', 'front-1', 'out', 0, folder=self.where)
        machine.put('8297-3', 'rear-1', 'in', 90, folder=self.where)
        chain = self.chain()
        subject = self.keeper(chain)
        subject.run(seconds=6.0)
        record = json.loads((self.where / 'found.json').read_text(encoding='utf-8'))
        self.assertEqual(record['hubs'], [{'hub': '8297', 'devices': [
            {'name': name, 'channel': number, 'the hub says': plug_fans.SAYS, "the hub's number for it": None, 'model': None,
             'kind': kind, 'lights': lights} for number, (name, kind, lights) in enumerate(ROWS, 1)]}])
        self.assertEqual(found.hub_record(self.where / 'found.json')[1], [])        # on no hub: no hub of the look's
        self.assertEqual(subject.mapper.report()['devices'][0], '8297-1 fan120 24 front-1 out 0 outer')
        # the still colour first, then each frame the look's picture of its own moment
        self.assertEqual(chain.sent[0][1], bytes(keeper.SOFT_WHITE) * 60)
        looks = rig.Machine(rig.lights_of(ROWS, machine.read(self.where)))
        row = rig.row_of(looks, [name for name, _, _ in ROWS])
        settings = dict(ownshow.leading.settings_of(self.playing, self.show), warp_picture=None)
        lit = [(at, frame) for at, frame in chain.sent if frame != chain.sent[0][1]]
        self.assertGreater(len(lit), 100)
        for at, frame in lit:
            self.assertEqual(frame, follow.picture(settings, None, SHOW + at, 60, settings['brightness'], row))
        self.assertGreater(len({frame[3 * i] for i in range(60)}), 2)      # red from where the map puts each light
        said = (self.where / 'keeper.log').read_text(encoding='utf-8')
        self.assertIn("the fans on the second plug of the board's light chip: 3, 60 lights in all", said)
        self.assertIn("the plug's fans a row of 60 lights", said)
        self.assertNotIn('taken:', said)
        self.assertNotIn('no hub is plugged in', said)

    def test_a_test_picture_stands_on_the_plugs_fans_as_on_a_hubs(self):
        machine.set_case('plain', self.where)
        machine.put('8297-2', 'top-1', 'out', 45, folder=self.where)
        machine.start_test('split', '8297-2', folder=self.where, wall=lambda: time.time())
        chain = self.chain()
        self.keeper(chain).run(seconds=4.0)
        order = machine.order(self.where)
        wanted = machine.picture(order, [(name, lights, kind) for name, kind, lights in ROWS], [name for name, _, _ in ROWS])
        self.assertEqual({frame for _, frame in chain.sent}, {wanted})
        self.assertEqual(wanted[:72], bytes(72))                            # 8297-1 dark, and 8297-2 split
        self.assertEqual(sum(wanted[72 + 3 * i:75 + 3 * i] == bytes(machine.SPLIT_START) for i in range(24)), 1)

    def test_the_keeper_run_by_itself_is_handed_no_plug_and_keeps_nothing_without_a_hub(self):
        """A Windows slave's keeper (`python -m orchestratorgb.engine.keeper`) is as it was: no plug among what
        it is handed, on either system, and a session with no hub and nothing else to light ends as ever."""
        for system in ('win32', 'linux'):
            self.assertNotIn('plug', keeper.ways(system))
        alone = keeper.Keeper(find=dict, where=self.where, clock=self.wire, sleep=self.wire.sleep, listen=0)
        self.assertIsNone(alone.plug)
        with self.assertRaises(OSError) as ended:
            alone.session(end=1.0)
        self.assertEqual(str(ended.exception), 'no hub is plugged in')

    def log(self):
        return (self.where / 'keeper.log').read_text(encoding='utf-8')

    @staticmethod
    def gap(chain, after, before=float('inf')):
        """The longest the plug's fans waited for a frame between `after` and `before`, in made-up
        seconds. (Only while no hub has threads: every packet a hub is sent moves the made-up clock too,
        by however many a hub's thread sends before the plug's has its turn.)"""
        times = [at for at, _ in chain.sent if after <= at < before]
        return max(later - sooner for sooner, later in zip(times, times[1:]))

    @staticmethod
    def frames(chain, after, before=float('inf')):
        return len([at for at, _ in chain.sent if after <= at < before])

    @staticmethod
    def holding(held, hub):
        """A way to a hub that another program holds while `held` says so, as the Linux door refuses one."""
        def door(serial, write=True):
            if held[0]:
                raise linkhub.Held(f"hub {linkhub.short(serial)} is another program's on this PC, and nothing of it was opened: "
                                   'a made-up program holds it')
            return hub
        return door

    def test_a_hub_plugged_in_later_is_taken_as_the_plugs_fans_go_on(self):
        hub = MadeUpHub(PLAIN_B, PLAIN_B_SPEEDS, PLAIN_B_TEMPERATURES)
        plugged, later = {}, keeper.RETRY + 3.0
        self.wire.then.append((later, lambda: plugged.update({SERIAL_B: 'a made-up hub'})))
        self.wire.time(hub)
        chain = self.chain()
        self.keeper(chain, find=lambda: dict(plugged), open_door=lambda serial, write=True: hub).run(seconds=later + keeper.RETRY + 8.0)
        said = self.log()
        self.assertIn('taken: B400', said)
        self.assertEqual(said.count("playing this PC's own settings:"), 1)     # taken as the session ran: no new start ...
        self.assertNotIn('the hubs were handed back', said)
        self.assertLess(self.gap(chain, 2.0, later), 0.2)                       # ... the plug's fans lit before it came, and since
        self.assertGreater(self.frames(chain, hub.drawn[0] + 1.0), 30)
        record = json.loads((self.where / 'found.json').read_text(encoding='utf-8'))['hubs']
        self.assertEqual([row['hub'] for row in record], ['B400', '8297'])      # the hub's devices, then the plug's
        self.assertTrue(hub.frames)
        self.assertEqual(hub.log[-1], 'hand back')

    def test_while_a_hub_is_held_the_plugs_fans_are_lit_and_it_is_taken_once_it_can_be_had(self):
        hub = MadeUpHub(PLAIN_B, PLAIN_B_SPEEDS, PLAIN_B_TEMPERATURES)
        self.wire.time(hub)
        held = [True]
        let_go = 2 * keeper.RETRY + 2.0                     # the other program lets go; the next asking finds the hub free
        self.wire.then.append((let_go, lambda: held.__setitem__(0, False)))
        chain = self.chain()
        subject = self.keeper(chain, find=lambda: {SERIAL_B: 'a made-up hub'}, open_door=self.holding(held, hub))
        subject.run(seconds=let_go + keeper.RETRY + 8.0)
        while_held = [frame for at, frame in chain.sent if at < let_go]
        self.assertGreater(len(set(while_held)), 50)        # the plug's fans lit by the look while the hub was held ...
        self.assertGreater(hub.drawn[0], let_go)            # ... and nothing sent to the hub until it could be had
        self.assertLess(self.gap(chain, 2.0, let_go), 0.2)
        self.assertGreater(self.frames(chain, let_go + keeper.RETRY + 1.0), 30)    # ... and lit since it was taken
        said = self.log()
        self.assertEqual(said.count('left alone: '), 1)     # said once, though asked again every RETRY seconds
        self.assertIn("left alone: hub B400...00D6 is another program's on this PC", said)
        self.assertIn('taken: B400', said)
        record = json.loads((self.where / 'found.json').read_text(encoding='utf-8'))['hubs']
        self.assertEqual([row['hub'] for row in record], ['B400', '8297'])
        self.assertEqual(hub.log[-1], 'hand back')

    def test_while_one_hub_is_held_no_hub_is_touched_and_the_plugs_fans_are_lit(self):
        quiet, other = MadeUpHub(PLAIN_B, PLAIN_B_SPEEDS, PLAIN_B_TEMPERATURES), MadeUpHub(PLAIN_B, PLAIN_B_SPEEDS, PLAIN_B_TEMPERATURES)
        other.chatter = 10 ** 6                             # another program drives it
        doors = {SERIAL_A: quiet, SERIAL_B: other}
        chain = self.chain()
        subject = self.keeper(chain, find=lambda: dict.fromkeys(doors), open_door=lambda serial, write=True: doors[serial])
        subject.listen = 0.05
        subject.run(seconds=12.0)
        self.assertEqual((quiet.log, other.log), ([], []))  # the quiet one too: listened to, let go, nothing sent
        self.assertTrue(quiet.closed)
        self.assertGreater(len({frame for _, frame in chain.sent}), 100)
        self.assertEqual(self.log().count('left alone: '), 1)

    def test_a_hub_whose_door_is_refused_leaves_the_plugs_fans_lit_from_the_start(self):
        asked = []

        def refused(serial, write=True):
            asked.append(self.wire.now)
            raise OSError(f'this user may not open hub {linkhub.short(serial)} (/dev/hidraw9): the rule that lets them is not in place')
        chain = self.chain()
        self.keeper(chain, find=lambda: {SERIAL_B: 'a made-up hub'}, open_door=refused).run(seconds=30.0)
        self.assertGreater(len(chain.sent), 800)            # about thirty frames a second, from the start
        self.assertLess(self.gap(chain, 2.0), 0.2)
        self.assertEqual(self.log().count('this user may not open hub B400...00D6'), 1)     # said once ...
        self.assertGreaterEqual(len(asked), 5)                                              # ... and asked again every RETRY seconds

    def test_a_hub_that_stops_answering_is_handed_back_and_taken_again_as_the_plugs_fans_go_on(self):
        hub = MadeUpHub(PLAIN_B, PLAIN_B_SPEEDS, PLAIN_B_TEMPERATURES)
        self.wire.time(hub)
        self.wire.then.append((6.0, lambda: hub.deaf.__setitem__('colours', 1)))
        chain = self.chain()
        with patch.object(linkhub.Hub, 'ANSWER', 0.01):
            self.keeper(chain, find=lambda: {SERIAL_B: 'a made-up hub'}, open_door=lambda serial, write=True: hub).run(seconds=20.0)
        said = self.log()
        self.assertEqual(said.count('the hubs were handed back'), 1)
        self.assertIn("it lights what is on no hub, the fans on the board's plug, and asks for the hubs again every 5 s", said)
        self.assertEqual(hub.log.count('take over'), 2)                         # taken again by the asking ...
        self.assertEqual(said.count("playing this PC's own settings:"), 1)     # ... as the session ran on
        self.assertLess(self.gap(chain, 6.5, 6.0 + keeper.RETRY), 0.2)          # the plug's fans lit while the hub was out
        self.assertGreater(self.frames(chain, 6.0 + keeper.RETRY + 1.0), 30)    # ... and since
        self.assertEqual(hub.log[-1], 'hand back')

    def test_a_hub_that_fails_while_the_still_colour_shows_leaves_the_plugs_fans_on_it(self):
        hub = MadeUpHub(PLAIN_B, PLAIN_B_SPEEDS, PLAIN_B_TEMPERATURES)
        self.wire.time(hub)
        self.wire.then.append((3.5, lambda: hub.deaf.__setitem__('colours', 1)))
        chain = self.chain()
        alone = keeper.Keeper(find=lambda: {SERIAL_B: 'a made-up hub'}, open_door=lambda serial, write=True: hub, where=self.where,
                              clock=self.wire, sleep=self.wire.sleep, listen=0, plug=chain)
        with patch.object(linkhub.Hub, 'ANSWER', 0.01):
            alone.run(seconds=14.0)
        self.assertEqual({frame for _, frame in chain.sent}, {bytes(keeper.SOFT_WHITE) * 60})  # the still colour, every second
        self.assertLess(self.gap(chain, 0.0), 2.5)          # put again every second, but in the second the hub failed
        said = self.log()
        self.assertIn("the hubs were handed back: Silent(", said)
        self.assertIn('and asks for the hubs again every 5 s', said)
        self.assertEqual(said.count('the keeper starts'), 1)
        self.assertEqual(hub.log.count('take over'), 2)
        self.assertEqual(hub.log[-1], 'hand back')

    def test_a_chip_that_cannot_be_reached_is_said_the_pc_is_not_live_and_the_record_says_why(self):
        chain = self.chain()
        shown = ownshow.Shown()
        subject = self.keeper(chain)
        shown.keeper = subject
        refused = "[Errno 13] Permission denied: '/dev/hidraw7'"
        live, records = [], []
        record = lambda: records.append(json.loads((self.where / 'found.json').read_text(encoding='utf-8'))['hubs'][-1].get('not lit'))
        self.wire.then = sorted(self.wire.then + [
            (2.5, lambda: live.append(shown.report()['live'])), (3.0, lambda: setattr(chain, 'fault', refused)),
            (5.0, lambda: (live.append(shown.report()['live']), record())), (7.0, lambda: setattr(chain, 'fault', None)),
            (9.0, lambda: (live.append(shown.report()['live']), record()))], key=lambda due: due[0])
        subject.run(seconds=10.0)
        self.assertEqual(live, [True, False, True])
        self.assertEqual(records, [refused, None])
        said = self.log()
        self.assertIn("the fans on the board's plug are not lit: the board's light chip cannot be reached "
                      f"({refused}); its worker tries again every 5 s", said)
        self.assertIn("the fans on the board's plug are lit again", said)


if __name__ == '__main__':
    unittest.main()
