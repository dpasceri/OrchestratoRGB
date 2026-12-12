"""The twelve fans' hub between the engine and the keeper: the stage (orchestratorgb/engine/stage.py), and the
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

from orchestratorgb.engine import keeper, stage, timewarp
from orchestratorgb.devices import linkhub, psu
from orchestratorgb.map import linkmap
from test_keeper import Wire
from test_linkhub import LX, PLAIN_B_FANS, QX, TWELVE, made_up_plain_b, made_up_twelve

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

    def test_it_follows_no_master_and_plays_no_settings_of_its_own(self):
        from orchestratorgb.link import pair, role
        role.write('slave', self.where)
        made = self.keeper()
        with mock.patch.object(made, 'paired', side_effect=AssertionError('a pairing was looked for')):
            made.run(seconds=6)
        self.assertIsNone(made.listener)
        self.assertNotIn('master', self.log())

    # The fans.

    def test_a_number_under_the_hub_files_floor_is_sent_as_the_floor(self):
        self.settings.usual, self.settings.own = 10, {2: 15, 4: 25}
        self.keeper().run(seconds=2)
        self.assertEqual(self.door.speed_writes, [{**dict.fromkeys(FANS, 20), 4: 25}])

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

    def test_something_the_hub_file_has_never_heard_of_holds_the_fans_at_seventy(self):
        self.door.plugged = {**TWELVE, 20: (99, 0)}
        self.keeper().run(seconds=3)
        self.assertEqual(self.door.speed_writes, [dict.fromkeys(FANS, 70)])
        self.assertIn('channel 20 has a kind this program has never heard of (99)', self.log())
        self.assertGreater(len(self.door.frames), 100)                                  # its lights are the engine's all the same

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

    def test_a_hub_that_is_not_the_twelve_fans_is_kept_the_keepers_own_way_and_it_is_said_what_differs(self):
        self.door = made_up_plain_b()
        self.doors = {SERIAL: self.door}
        self.keeper().run(seconds=4)
        self.assertEqual(set(self.door.frames), {bytes(keeper.SOFT_WHITE) * 120})       # the still colour, never a frame of the engine's
        self.assertEqual(self.stage.left, [])
        self.assertIn('what is plugged in is not the twelve fans the themes were written for: channel 2 has 8 lights', self.stage.reason)
        self.assertIn('what is plugged in is not the twelve fans', self.log())
        self.assertEqual(self.door.speed_writes[-1], dict.fromkeys(PLAIN_B_FANS, 50))     # this PC's own number
        self.assertEqual(self.door.mode, 'hardware')

    def test_two_hubs_are_not_the_stage_either(self):
        other = made_up_plain_b()
        self.doors = {SERIAL: self.door, 'B400MADEUPSERIALOFHUBB00000000D6': other}
        self.keeper().run(seconds=3)
        self.assertIn('2 hubs are plugged in, and the twelve fans are on one', self.stage.reason)
        self.assertEqual(set(self.door.frames), {bytes(keeper.SOFT_WHITE) * 328})
        self.assertEqual((self.door.mode, other.mode), ('hardware', 'hardware'))

    @staticmethod
    def holding(doors, serial):
        """A way to the hubs on which another program holds the hub `serial`, as the Linux door refuses one."""
        def door(asked, write=True):
            if asked == serial:
                raise linkhub.Held(f"hub {linkhub.short(serial)} is another program's on this PC, and nothing of it was opened: "
                                   'a made-up program holds it')
            return doors[asked]
        return door

    def test_a_hub_another_program_holds_beside_the_twelve_fans_keeps_both_untouched_and_the_stage_is_told(self):
        other = made_up_plain_b()
        self.doors = {SERIAL: self.door, 'B400MADEUPSERIALOFHUBB00000000D6': other}
        self.keeper(open_door=self.holding(self.doors, 'B400MADEUPSERIALOFHUBB00000000D6')).run(seconds=3)
        self.assertEqual((self.door.log, other.log, self.stage.left), ([], [], []))    # if one answers another program, none is touched
        self.assertTrue(self.door.closed)
        self.assertIn("hub B400...00D6 is another program's on this PC", self.stage.reason)
        self.assertIn("left alone: hub B400...00D6 is another program's on this PC", self.log())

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
