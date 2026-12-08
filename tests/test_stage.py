"""The twelve fans' hub between the engine and the keeper: the stage (ledlab/stage.py), and the
keeper playing the engine's picture on a made-up hub (keeper.py, "The engine's picture").

No hub, no hub service, and no waiting: the made-up hub is the hub file's tests' own
(tests/test_linkhub.py), a hub of twelve fans and the power supply it is built
into; its clock is the keeper tests' (Wire), which every packet moves on. The engine is made
up too (Painter): whenever the keeper asks for a frame, one has just been left for it.
"""
from pathlib import Path
import tempfile
import threading
import unittest
from unittest import mock

from ledlab import keeper, linkhub, linkmap, psu, stage, timewarp
from test_keeper import Wire
from test_linkhub import HUB_B, B_SPEEDS, B_TEMPERATURES, LX, QX, TWELVE, MadeUpHub, made_up_twelve, questions_between_frames

SERIAL = '7A00MADEUPSERIALOFHUBA0000000041'
FANS = [channel for channel, plugged in TWELVE.items() if plugged in (QX, LX)]
FROZEN = timewarp.frozen()
OUT = (linkhub.WARP_OFF, linkhub.WARP_SLOW, False)


def a_frame(n):
    """A frame of 328 lights no two of which are alike, and no two frames either."""
    return bytes((n * 7 + at * 13 + at // 256) % 256 for at in range(3 * linkmap.STRAND_LEN))


class Painter(stage.Stage):
    """The stage with a made-up engine behind it. Whenever the keeper asks for a frame and
    holds the hub, the engine has just left its next one (`paint(n, now)`: the colours and
    the Time Warp that frame asks), as engine.run leaves one: the Time Warp shown to the
    link first, then the frame."""

    def __init__(self, wire, paint=None):
        super().__init__(clock=wire)
        self.warp = timewarp.Link()
        self.paint = paint or (lambda n, now: (a_frame(n), {}))
        self.left = []

    def take(self, seconds):
        if self.client is not None:
            colours, asked = self.paint(len(self.left), self.clock())
            self.warp.show(asked, self.connections)
            self.send(colours)
            self.left.append(colours)
        return super().take(0)


class StageTests(unittest.TestCase):
    def setUp(self):
        self.said = self.enterContext(mock.patch.object(stage, 'LOG'))       # the stage's own lines for the app's log, kept here

    def test_the_stage_is_the_hubs_own_order_light_for_light(self):
        """linkmap's strand is what the hub file sends a hub's row in: its lit devices by rising channel, each
        device's lights as the hub counts them. So frame.buf[led.i] is the hub's light number led.i."""
        door = made_up_twelve()
        with linkhub.Hub(door, listen=0, sleep=lambda seconds: None) as hub:
            found = hub.start()
            places = linkhub.layout(found)
            self.assertEqual([(channel, count) for channel, _, count in places], list(stage.LIGHTS))
            self.assertEqual([channel for channel, _, _ in places], linkmap.STRAND_ORDER)
            for channel, first, count in places:
                leds = linkmap.FAN_LEDS[channel]
                self.assertEqual([led.i for led in leds], list(range(first, first + count)))
                self.assertEqual([led.idx for led in leds], list(range(count)))     # each fan's lights in the hub's own order
            self.assertEqual(linkhub.lights(found), linkmap.STRAND_LEN)
            frame = a_frame(3)
            self.assertTrue(hub.light(frame))
        self.assertEqual(door.frames, [frame])                                      # as it was packed, byte for byte
        self.assertEqual(door.log.count('colours') + door.log.count('more colours'), 2)

    def test_no_picture_of_the_twelve_fans_is_ever_dimmed_by_a_ports_budget(self):
        """The hub file dims a port that would draw more than 238 lights at full white. The twelve fans are 172
        lights on one port and 156 on the other: every light at full white goes out as it is."""
        door = made_up_twelve()
        with linkhub.Hub(door, listen=0, sleep=lambda seconds: None) as hub:
            found = hub.start()
            by_port = {}
            for device in found:
                by_port[linkhub.port(device.channel)] = by_port.get(linkhub.port(device.channel), 0) + device.lights
            self.assertEqual(by_port, {1: 172, 2: 156})
            self.assertLess(max(by_port.values()), linkhub.PORT_BUDGET)
            white = bytes((255,)) * (3 * linkmap.STRAND_LEN)
            self.assertEqual(linkhub.budgeted(found, white), (white, {}))
            hub.light(white)
            self.assertEqual((door.frames[-1], hub.dimmed), (white, {}))

    def test_what_a_hub_lists_is_the_stage_or_it_is_said_what_differs(self):
        door = made_up_twelve()
        with linkhub.Hub(door, listen=0, sleep=lambda seconds: None) as hub:
            twelve = hub.start()
        one = stage.Stage()
        self.assertIsNone(one.fits(twelve))
        self.assertIsNone(one.fits(list(reversed(twelve))))
        without = [device for device in twelve if device.channel != 17]
        self.assertIn('channel 17 has nothing lit where the stage has 18 lights', one.fits(without))
        other = [device._replace(lights=34) if device.channel == 3 else device for device in twelve]
        self.assertIn('channel 3 has 34 lights where the stage has 18', one.fits(other))
        more = twelve + [twelve[0]._replace(channel=7)]
        self.assertIn('channel 7 has 34 lights and the stage has none there', one.fits(more))
        self.assertIn('and 9 more', one.fits([]))

    def test_the_newest_frame_wins_and_goes_with_the_time_warp_it_was_asked_with(self):
        ticks = iter(range(100))
        one = stage.Stage(clock=lambda: next(ticks))
        one.warp = timewarp.Link()
        self.assertFalse(one.poll())
        self.assertEqual(one.reason, stage.NOT_YET)
        one.taken(SERIAL, [], '4.1.656')
        self.assertTrue(one.poll())
        self.assertEqual((one.client, one.connections, one.reason, one.firmware), ('7A00...0041', 1, None, '4.1.656'))
        self.assertIsNone(one.take(0))
        one.warp.show({13: FROZEN}, 1)
        one.send(b'first')
        one.warp.show({}, 1)
        one.send(b'second')
        self.assertEqual(one.take(0), (b'second', {}, 1))                # the newer one, with what it asked, and when it was left
        self.assertIsNone(one.take(0))
        self.assertEqual(one.overtaken, 1)
        one.warp.show({13: FROZEN}, 1)
        one.send(b'third')
        self.assertEqual(one.take(0)[:2], (b'third', {13: FROZEN}))

    def test_a_frame_left_for_a_hub_that_went_is_not_sent_to_the_one_that_came(self):
        one = stage.Stage()
        one.taken(SERIAL, [])
        one.send(b'for the hub that went')
        one.lost('unplugged')
        self.assertEqual((one.poll(), one.client, one.reason), (False, None, 'unplugged'))
        one.taken(SERIAL, [])
        self.assertIsNone(one.take(0))
        self.assertEqual(one.connections, 2)

    def test_it_counts_the_frames_the_hub_acknowledged_and_times_them(self):
        timed = []
        one = stage.Stage(timed=lambda left, at: timed.append((left, at)))
        one.taken(SERIAL, [])
        one.lit(1.0, True, 1.009)
        one.lit(1.01, False, 1.02)                                      # not acknowledged: not counted, not timed
        one.lit(1.02, True, 1.03)
        self.assertEqual((one.frames(), one.frames(), timed), (2, 0, [(1.0, 1.009), (1.02, 1.03)]))

    def test_the_apps_own_log_says_once_that_the_fans_are_lit_and_once_each_reason_they_are_not(self):
        one = stage.Stage()
        one.lost('the hub service runs here')
        one.lost('the hub service runs here')
        one.taken(SERIAL, [])
        one.lost('unplugged')
        said = [(call[0], call[1][0] % call[1][1:]) for call in self.said.method_calls]     # (the level, the line)
        self.assertEqual([name for name, _ in said], ['warning', 'info', 'warning'])
        self.assertIn('the twelve fans are not lit: the hub service runs here', said[0][1])
        self.assertIn('7A00...0041 is held by the app', said[1][1])
        self.assertIn('the twelve fans are not lit: unplugged', said[2][1])
        self.assertNotIn(SERIAL, ' '.join(text for _, text in said))

    def test_the_engines_end_never_waits_for_the_keepers(self):
        one = stage.Stage()
        one.taken(SERIAL, [])
        for n in range(1000):
            one.send(bytes(984))                                        # nobody takes them: the newest stands, none queues
        self.assertEqual(one.overtaken, 999)
        one.close(restore=True)
        self.assertTrue(one.closed)


class Settings:
    """What says this PC's fan numbers, as state.State does: fan_number() and fan_numbers()."""

    def __init__(self, usual=50, own=None):
        self.usual, self.own, self.blast = usual, dict(own or {}), False

    def fan_number(self):
        return 100 if self.blast else self.usual

    def fan_numbers(self):
        return dict.fromkeys(FANS, 100) if self.blast else {**dict.fromkeys(FANS, self.usual), **self.own}


class PlayTests(unittest.TestCase):
    """The keeper with the engine's stage, on a hub of twelve fans in a power supply."""

    def setUp(self):
        self.where = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.door = made_up_twelve()
        self.doors = {SERIAL: self.door}
        self.settings = Settings()
        self.said = self.enterContext(mock.patch.object(stage, 'LOG'))       # the stage's own lines for the app's log, kept here

    def keeper(self, paint=None, then=(), watts=True, find=None, open_door=None):
        self.wire = Wire(self.doors.values(), self.door)
        self.wire.then = sorted(then, key=lambda due: due[0])
        self.stage = Painter(self.wire, paint)
        self.heard = self.stage.heard = psu.Heard(clock=self.wire)
        self.stage.watts = watts
        return keeper.Keeper(find=find or (lambda: dict.fromkeys(self.doors)),
                             open_door=open_door or (lambda serial, write=True: self.doors[serial]),
                             where=self.where, clock=self.wire, sleep=self.wire.sleep, listen=0, stage=self.stage,
                             own_fans=self.settings.fan_number, own_each=self.settings.fan_numbers)

    def log(self):
        return (self.where / 'keeper.log').read_text(encoding='utf-8')

    # The lights.

    def test_the_hubs_lights_are_the_engines_frames_byte_for_byte_and_nothing_else(self):
        self.keeper().run(seconds=3)
        self.assertGreater(len(self.door.frames), 200)
        self.assertEqual(self.door.frames, self.stage.left[:len(self.door.frames)])
        self.assertNotIn(bytes(keeper.SOFT_WHITE) * linkmap.STRAND_LEN, self.door.frames)    # never the keeper's still colour
        self.assertIn("is the engine's stage: its 328 lights are the engine's frames", self.log())
        self.assertEqual(self.door.mode, 'hardware')                    # handed back as it stopped
        self.assertIn('every hub it held was handed back', self.log())
        self.assertNotIn(SERIAL, self.log())

    def test_the_engine_is_told_the_hub_is_held_only_while_it_is(self):
        held = []
        self.keeper(then=[(1.0, lambda: held.append((self.stage.client, self.stage.connections, self.stage.reason)))]).run(seconds=2)
        self.assertEqual(held, [('7A00...0041', 1, None)])
        self.assertEqual((self.stage.client, self.stage.reason), (None, 'the keeper has let the hub go'))
        self.assertEqual(self.stage.firmware, '4.1.656')

    def test_it_follows_no_master_and_plays_no_settings_of_its_own(self):
        from ledlab import pair, role
        role.write('slave', self.where)
        made = self.keeper()
        with mock.patch.object(made, 'paired', side_effect=AssertionError('a pairing was looked for')):
            made.run(seconds=6)
        self.assertIsNone(made.listener)
        self.assertNotIn('master', self.log())

    # The fans.

    def test_every_fan_turns_at_this_pcs_number_and_one_at_a_number_of_its_own(self):
        self.settings.own = {13: 85}
        self.keeper().run(seconds=2)
        self.assertEqual(self.door.speed_writes, [{**dict.fromkeys(FANS, 50), 13: 85}])     # once, and the power supply's fan never
        self.assertIn("fans to 50 % by this PC's own fan number", self.log())
        self.assertIn('at a number of its own: channel 13 at 85 %', self.log())
        self.assertEqual((self.stage.sent, self.stage.loud), ({**dict.fromkeys(FANS, 50), 13: 85}, None))

    def test_a_number_under_the_hub_files_floor_is_sent_as_the_floor(self):
        self.settings.usual, self.settings.own = 10, {2: 15, 4: 25}
        self.keeper().run(seconds=2)
        self.assertEqual(self.door.speed_writes, [{**dict.fromkeys(FANS, 20), 4: 25}])

    def test_a_number_that_changes_is_sent_as_it_is_once_it_has_stood_a_moment(self):
        def turn(to):
            return lambda: setattr(self.settings, 'usual', to)
        self.keeper(then=[(2.0, turn(51)), (4.00, turn(60)), (4.05, turn(70)), (4.10, turn(80))]).run(seconds=6)
        self.assertEqual([write[1] for write in self.door.speed_writes], [50, 51, 80])      # one percent goes; a knob's burst is one write
        at = [n for n, word in enumerate(self.door.log) if word == 'speeds']
        self.assertEqual(len(at), 3)

    def test_tornado_mode_puts_every_fan_at_its_most_and_back(self):
        self.settings.own = {13: 85}
        self.keeper(then=[(2.0, lambda: setattr(self.settings, 'blast', True)),
                          (4.0, lambda: setattr(self.settings, 'blast', False))]).run(seconds=6)
        usual = {**dict.fromkeys(FANS, 50), 13: 85}
        self.assertEqual(self.door.speed_writes, [usual, dict.fromkeys(FANS, 100), usual])

    def test_speeds_that_stop_coming_make_every_fan_loud_and_none_slower_than_it_was(self):
        self.settings.own = {13: 85, 14: 30}
        quiet = lambda: setattr(self.door, 'speeds', bytes((0, 0, 8, 3)))               # the hub refuses its table of speeds
        back = lambda: setattr(self.door, 'speeds', made_up_twelve().speeds)
        self.keeper(then=[(3.0, quiet), (20.0, back)]).run(seconds=24)
        usual = {**dict.fromkeys(FANS, 50), 13: 85, 14: 30}
        self.assertEqual(self.door.speed_writes, [usual, {**dict.fromkeys(FANS, 70), 13: 85}, usual])
        self.assertIn('fans to 70 % because a reading is missing', self.log())
        loud = self.log().index('because a reading is missing')
        self.assertGreater(len(self.door.frames), 1500)                                 # and the lights went on all the while

    def test_while_the_fans_are_held_loud_the_stage_says_why(self):
        said = []
        self.keeper(then=[(1.0, lambda: setattr(self.door, 'speeds', bytes((0, 0, 8, 3)))),
                          (15.0, lambda: said.append((self.stage.sent, self.stage.loud)))]).run(seconds=16)
        self.assertEqual(said[0][0], dict.fromkeys(FANS, 70))
        self.assertIn('a reading of the hub is missing', said[0][1])

    def test_something_the_hub_file_has_never_heard_of_holds_the_fans_at_seventy(self):
        self.door.plugged = {**TWELVE, 20: (99, 0)}
        self.keeper().run(seconds=3)
        self.assertEqual(self.door.speed_writes, [dict.fromkeys(FANS, 70)])
        self.assertIn('channel 20 has a kind this program has never heard of (99)', self.log())
        self.assertGreater(len(self.door.frames), 100)                                  # its lights are the engine's all the same

    # The readings.

    def test_once_a_second_it_asks_the_speeds_the_temperatures_and_the_power_supplys_volts_and_amps(self):
        self.keeper().run(seconds=5.5)
        for word in ('read 17', 'read 21', 'read 28', 'read 29'):
            self.assertIn(self.door.log.count(word), (5, 6), word)
        self.assertLessEqual(max(questions_between_frames(self.door.log)[1:]), 4)       # a speed write is four packets; a reading one behind a frame
        counts = questions_between_frames(self.door.log)
        self.assertGreater(counts.count(0), counts.count(1) * 3)                        # most frames have no question behind them

    def test_a_readings_questions_go_one_behind_a_frame(self):
        self.keeper().run(seconds=4)
        log = self.door.log
        first = log.index('read 17')
        counts = questions_between_frames(log[log.index('colours', log.index('speeds')):])
        self.assertEqual(set(counts), {0, 1})

    def test_what_the_hub_said_is_kept_for_the_api(self):
        told = []
        self.keeper(then=[(3.0, lambda: told.append(self.heard.told(self.wire())))]).run(seconds=4)
        result, sensors, held = told[0]
        self.assertTrue(held)
        self.assertEqual((result['status'], result['hub_serial'], result['psu_enumerated'], result['enumerated_devices']),
                         ('ok', '7A00...0041', True, 13))
        self.assertEqual(result['output_watts'], round(12.0 * 9.0 + 5.046 * 5.18 + 3.312 * 1.75, 2))     # 139.93
        self.assertEqual(sensors['13']['rpm']['value'], 900)
        self.assertEqual(sensors['13']['temperature_c']['value'], 30.5)
        self.assertEqual(sensors['25']['rpm'], {'value': 0, 'sample_age_seconds': sensors['25']['rpm']['sample_age_seconds'], 'status': 'ok'})
        self.assertEqual(sensors['14']['temperature_c']['status'], 'unavailable')       # an LX fan has no sensor
        self.assertEqual(sensors['7']['rpm']['value'], None)                            # nothing is plugged in there
        after, _, held = self.heard.told(self.wire())
        self.assertFalse(held)
        self.assertEqual((after['status'], after['output_watts']), ('unavailable', None))
        self.assertIn("The app does not hold the fans' hub", after['reason'])

    def test_a_power_supply_that_does_not_answer_troubles_no_light_and_is_asked_again_later(self):
        self.door.deaf['read 28'] = 99
        told = []
        self.keeper(then=[(3.0, lambda: told.append(self.heard.told(self.wire())[0]))]).run(seconds=40)
        self.assertEqual(self.door.mode, 'hardware')
        self.assertNotIn('handed back:', self.log())                                    # no session ended over it
        self.assertEqual(told[0]['reason'], psu.NO_ANSWER)
        self.assertEqual(self.door.log.count('read 28'), 2)                             # at the start, and thirty seconds on
        self.assertGreater(self.door.log.count('read 17'), 30)                          # the fans' own readings every second all the while
        self.assertGreater(len(self.door.frames), 2000)

    def test_a_pc_without_the_part_never_asks_the_power_supply(self):
        self.keeper(watts=False).run(seconds=3)
        self.assertEqual([word for word in self.door.log if word.endswith((' 28', ' 29'))], [])
        self.assertIn('read 17', self.door.log)

    def test_a_hub_with_no_power_supply_says_so(self):
        self.door.plugged = {channel: plugged for channel, plugged in TWELVE.items() if channel != 25}
        told = []
        self.keeper(then=[(2.0, lambda: told.append(self.heard.told(self.wire())[0]))]).run(seconds=3)
        self.assertEqual((told[0]['status'], told[0]['reason'], told[0]['psu_enumerated']), ('unavailable', psu.NOT_LISTED, False))
        self.assertEqual([word for word in self.door.log if word.endswith((' 28', ' 29'))], [])

    def test_once_a_minute_the_log_says_what_playing_did(self):
        self.keeper().run(seconds=62)
        said = [line for line in self.log().splitlines() if "playing the engine's frames for" in line]
        self.assertEqual(len(said), 1)
        for words in ('frames a second', 'from the engine to the hub as usual', 'frames over 50 ms late: 0',
                      'frames the hub did not acknowledge: 0', 'read: the speeds 6', 'Time Warp set 0 times'):
            self.assertIn(words, said[0])

    # Time Warp.

    def warp_run(self, asks, seconds, **more):
        """Run with the engine asking `asks(now)` for each frame it leaves, a still frame from second 1 on."""
        still = a_frame(0)
        made = self.keeper(paint=lambda n, now: (still if now >= 1.0 else a_frame(n), asks(now)), **more)
        made.run(seconds=seconds)
        return made

    def test_at_the_take_over_every_fan_is_taken_out_and_the_engine_knows_the_hub_holds_none(self):
        self.warp_run(lambda now: {}, 2)
        self.assertEqual(self.door.warp_writes, [dict.fromkeys(FANS, OUT)])
        self.assertEqual((self.stage.warp.sent, self.stage.warp.sent_for), ({}, 1))

    def test_only_the_fans_that_changed_are_named_and_only_behind_a_frame_that_asked(self):
        asks = lambda now: {13: FROZEN, 15: FROZEN} if 2.0 <= now < 4.0 else {13: FROZEN} if 4.0 <= now < 5.0 else {}
        self.warp_run(asks, 7)
        self.assertEqual(self.door.warp_writes[1:], [{13: FROZEN, 15: FROZEN}, {15: OUT}, {13: OUT}])
        log = self.door.log
        first = [n for n, word in enumerate(log) if word == 'warp'][1]
        self.assertEqual(log[first - 4:first], ['colours', 'more colours', 'close 37', 'open 37'])     # a frame, then the setting
        self.assertIn('Time Warp for the engine, fans 13, 15 standing still: the hub took it', self.log())
        self.assertIn('Time Warp for the engine, fans 15 out', self.log())

    def test_a_fans_light_is_byte_still_from_before_it_goes_in_until_after_it_comes_out(self):
        self.warp_run(lambda now: {13: FROZEN} if 2.0 <= now < 4.0 else {}, 6)
        log, frames = self.door.log, self.door.frames
        in_at, out_at = [n for n, word in enumerate(log) if word == 'apply'][1:3]
        before_in, before_out = log[:in_at].count('colours'), log[:out_at].count('colours')
        self.assertEqual(set(frames[before_in - 1:before_out + 1]), {a_frame(0)})       # the frame before it went in, to the one after it came out

    def test_the_engine_knows_which_fans_the_hub_holds_from_its_answers(self):
        seen = []
        def asks(now):
            seen.append((round(now, 1), tuple(self.stage.warp.holding([13, 15]))))
            return {13: FROZEN} if 2.0 <= now < 4.0 else {}
        self.warp_run(asks, 6)
        held = [fans for _, fans in seen]
        self.assertEqual(sorted(set(held)), [(), (13,)])
        first = held.index((13,))
        self.assertGreaterEqual(seen[first][0], 2.0)                                    # only once the hub had answered
        self.assertLess(seen[first][0], 2.2)
        last = len(held) - 1 - held[::-1].index((13,))
        self.assertGreaterEqual(seen[last][0], 4.0)                                     # and until it had answered the taking out
        self.assertLess(seen[last][0], 4.2)

    def test_a_hub_that_will_not_take_it_is_asked_again_later_and_the_lights_and_the_fans_go_on(self):
        self.door.refuse_apply = 0
        refuse = lambda: setattr(self.door, 'refuse_apply', 1)
        self.warp_run(lambda now: {13: FROZEN} if now >= 2.0 else {}, 12, then=[(1.5, refuse)])
        self.assertEqual(self.door.warp_writes[1:], [{13: FROZEN}, {13: FROZEN}, {13: OUT}])    # refused once, asked again five seconds on;
        self.assertIn('THE HUB DID NOT TAKE IT', self.log())
        self.assertEqual(self.door.speed_writes, [dict.fromkeys(FANS, 50)])
        self.assertGreater(len(self.door.frames), 800)
        self.assertEqual(self.door.warp, {})                                            # ... and out as the keeper stopped

    def test_a_fan_the_hub_refused_to_take_in_is_taken_out_once_nothing_asks_for_it(self):
        """A hub that answers no to an apply may hold the fans all the same (the hub file counts them in). The
        engine believes they are out; when its frames ask for none any more, the keeper takes them out, long
        before it stops."""
        refuse = lambda: setattr(self.door, 'refuse_apply', 1)
        self.warp_run(lambda now: {13: FROZEN, 15: FROZEN} if 2.0 <= now < 3.0 else {}, 9, then=[(1.5, refuse)])
        self.assertEqual(self.door.warp_writes[1:], [{13: FROZEN, 15: FROZEN}, {13: OUT, 15: OUT}])
        log = self.door.log
        out_at = [n for n, word in enumerate(log) if word == 'warp'][2]
        self.assertLess(log[:out_at].count('colours'), 400)                             # some three seconds in, not at the stop
        self.assertEqual(list(self.stage.warp.holding([13, 15])), [])
        self.assertIn('Time Warp for the engine, fans 13, 15 out: the hub took it', self.log())

    def test_every_fan_comes_out_when_the_keeper_stops(self):
        self.warp_run(lambda now: dict.fromkeys(FANS, FROZEN) if now >= 2.0 else {}, 5)
        self.assertEqual(self.door.warp_writes[-2:], [dict.fromkeys(FANS, FROZEN), dict.fromkeys(FANS, OUT)])
        self.assertEqual(self.door.warp, {})
        self.assertIn('Time Warp off as the keeper stops: the hub took it', self.log())
        self.assertLess(self.door.log.index('apply', self.door.log.index('warp', 40)), self.door.log.index('hand back'))

    def test_after_the_hub_came_back_every_fan_is_named_again(self):
        """A hub that stopped answering is handed back, every fan taken out on the way, and taken again: at the new
        take-over every fan is taken out, and a fan the engine still asks for goes in again behind a frame."""
        def deaf():
            self.door.deaf['colours'] = 1
        self.warp_run(lambda now: {13: FROZEN} if now >= 2.0 else {}, 14, then=[(4.0, deaf)])
        self.assertIn('the hubs were handed back', self.log())
        self.assertEqual(self.door.warp_writes, [dict.fromkeys(FANS, OUT), {13: FROZEN}, {13: OUT},
                                                 dict.fromkeys(FANS, OUT), {13: FROZEN}, {13: OUT}])
        self.assertEqual(self.stage.connections, 2)

    # A hub that is not the app's to take, and one that is not the stage.

    def test_while_a_hub_service_holds_the_hub_nothing_is_opened_no_fan_is_lit_and_it_is_said_plainly(self):
        why = ("hub 7A00...0041 is another program's on this PC, and nothing of it was opened: the hub service runs here "
               '(OpenLinkHub, process 1963); the hub service is set to start with this PC (OpenLinkHub.service)')
        def refused(serial, write=True):
            raise linkhub.Held(why)
        self.keeper(open_door=refused).run(seconds=12)
        self.assertEqual((self.door.log, self.door.frames, self.stage.left), ([], [], []))
        self.assertEqual(self.stage.client, None)
        self.assertIn('the hub service runs here', self.stage.reason)
        lines = [told.args[0] % told.args[1:] for told in self.said.warning.call_args_list]
        self.assertEqual(len([line for line in lines if 'the twelve fans are not lit' in line and 'the hub service runs here' in line]), 1)
        self.assertEqual(self.log().count('left alone: ' + why), 3)                     # asked again every five seconds, and left alone
        self.assertIn("The app does not hold the fans' hub", self.heard.told(self.wire())[0]['reason'])

    def test_no_hub_plugged_in_is_said_too(self):
        self.keeper(find=lambda: {}).run(seconds=3)
        self.assertIn('no hub is plugged in', self.stage.reason)
        self.assertEqual(self.door.log, [])

    def test_a_hub_that_is_not_the_twelve_fans_is_kept_the_keepers_own_way_and_it_is_said_what_differs(self):
        self.door = MadeUpHub(HUB_B, B_SPEEDS, B_TEMPERATURES)
        self.doors = {SERIAL: self.door}
        self.keeper().run(seconds=4)
        self.assertEqual(set(self.door.frames), {bytes(keeper.SOFT_WHITE) * 184})       # the still colour, never a frame of the engine's
        self.assertEqual(self.stage.left, [])
        self.assertIn('what is plugged in is not the twelve fans the themes were written for: channel 2 has 8 lights', self.stage.reason)
        self.assertIn('what is plugged in is not the twelve fans', self.log())
        self.assertEqual(self.door.speed_writes[-1], dict.fromkeys([1, 2, 3, 4, 5, 6, 7, 13, 14, 15, 16], 50))     # this PC's own number
        self.assertEqual(self.door.mode, 'hardware')

    def test_two_hubs_are_not_the_stage_either(self):
        other = MadeUpHub(HUB_B, B_SPEEDS, B_TEMPERATURES)
        self.doors = {SERIAL: self.door, 'B400MADEUPSERIALOFHUBB00000000D6': other}
        self.keeper().run(seconds=3)
        self.assertIn('2 hubs are plugged in, and the twelve fans are on one', self.stage.reason)
        self.assertEqual(set(self.door.frames), {bytes(keeper.SOFT_WHITE) * 328})
        self.assertEqual((self.door.mode, other.mode), ('hardware', 'hardware'))

    def test_when_what_is_plugged_in_changes_the_hub_is_taken_anew_and_then_it_is_the_stage(self):
        missing = {channel: plugged for channel, plugged in TWELVE.items() if channel != 17}
        self.door.plugged = missing
        self.keeper(then=[(4.0, lambda: setattr(self.door, 'plugged', TWELVE))]).run(seconds=25)
        self.assertIn('channel 17 has nothing lit where the stage has 18 lights', self.log())
        self.assertIn('has changed: it is taken anew', self.log())
        self.assertEqual(self.door.log.count('take over'), 2)
        self.assertEqual(self.door.frames[-1], self.stage.left[len(self.stage.left) - 1])    # the engine's frames, once it was the stage
        self.assertEqual(self.stage.connections, 1)

    def test_a_hub_that_stops_answering_is_handed_back_taken_again_and_played_on(self):
        self.keeper(then=[(3.0, lambda: self.door.deaf.__setitem__('colours', 1))]).run(seconds=12)
        self.assertIn('the hubs were handed back', self.log())
        self.assertEqual(self.door.log.count('take over'), 2)
        self.assertEqual(self.stage.connections, 2)
        self.assertEqual(self.door.frames[-1], self.stage.left[-1])
        self.assertEqual(self.door.speed_writes, [dict.fromkeys(FANS, 50)] * 2)         # set again at the new take-over


class ThreadsTests(unittest.TestCase):
    def test_a_real_engines_thread_and_a_real_keepers_meet_on_the_stage(self):
        """The two ends on two threads, by the real clock, for a moment: every frame the hub took is one the
        engine left, in the engine's order, and the engine never waited."""
        where = Path(self.enterContext(tempfile.TemporaryDirectory()))
        door = made_up_twelve()
        one = stage.Stage()
        one.warp = timewarp.Link()
        stop = threading.Event()
        made = keeper.Keeper(find=lambda: {SERIAL: None}, open_door=lambda serial, write=True: door, where=where, listen=0,
                             sleep=lambda seconds: None, stage=one, stop=stop, own_fans=lambda: 50)
        self.enterContext(mock.patch.object(stage, 'LOG'))
        holder = threading.Thread(target=made.run)
        holder.start()
        left = []
        try:
            for n in range(100000):
                if one.poll():
                    left.append(a_frame(n))
                    one.send(left[-1])
                if len(door.frames) >= 50:
                    break
                stop.wait(0.0005)
        finally:
            stop.set()
            holder.join(10)
        self.assertFalse(holder.is_alive())
        self.assertGreaterEqual(len(door.frames), 50)
        order = [left.index(frame) for frame in door.frames]
        self.assertEqual(order, sorted(order))
        self.assertEqual(door.mode, 'hardware')


if __name__ == '__main__':
    unittest.main()
