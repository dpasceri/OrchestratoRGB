"""The keeper against two made-up hubs: no hub, no Windows, and no waiting (its clock is made up too).

The made-up hubs are the hub file's own tests' (tests/test_linkhub.py): hub A with four
fans, the cooler's pump on channel 13 and the power supply on 25; hub B with eleven fans.
"""
import json
import os
from pathlib import Path
import re
import signal
import socket
import struct
import tempfile
import threading
import time
import unittest
from unittest import mock

from ledlab import (amdfans, beat, beatlink, boardlight, cardlights, coolerscreen, follow, keeper, leading, linkhub, machine, pair,
                    rig, role)
import test_boardlight
from test_linkhub import (A_SPEEDS, B_SPEEDS, B_TEMPERATURES, COLOUR_PACKET, COLOUR_WORDS, HUB_A, HUB_B, QUESTION, MadeUpHub,
                          questions_between_frames)

SERIAL_A, SERIAL_B = '7A00MADEUPSERIALOFHUBA0000000041', 'B400MADEUPSERIALOFHUBB00000000D6'
A_FANS, B_FANS = [1, 2, 3, 4], [1, 2, 3, 4, 5, 6, 7, 13, 14, 15, 16]


def degrees(coolant, places=52):
    """Hub A's table of temperatures with the coolant (channel 13) at `coolant`, or not answering."""
    table = bytes((0, 0, 8, 0, 0x10, 0, places))
    for channel in range(places):
        table += struct.pack('<Bh', 0, round(coolant * 10)) if channel == 13 and coolant is not None else bytes((1, 0, 0))
    return table


class Clock:
    """A clock that only moves when someone sleeps, and changes the coolant on a timetable."""

    def __init__(self, door, timetable=()):
        self.now, self.door, self.timetable, self.then = 0.0, door, list(timetable), []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds
        while self.timetable and self.timetable[0][0] <= self.now:
            self.door.temperatures = degrees(self.timetable.pop(0)[1])
        while self.then and self.then[0][0] <= self.now:
            self.then.pop(0)[1]()


class KeeperTests(unittest.TestCase):
    def setUp(self):
        self.a = MadeUpHub(HUB_A, A_SPEEDS, degrees(27.0))
        self.b = MadeUpHub(HUB_B, B_SPEEDS, B_TEMPERATURES)
        self.doors = {SERIAL_A: self.a, SERIAL_B: self.b}
        self.where = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def keeper(self, timetable=(), listen=0):
        self.clock = Clock(self.a, timetable)
        return keeper.Keeper(find=lambda: dict.fromkeys(self.doors), open_door=lambda serial, write=True: self.doors[serial],
                             where=self.where, clock=self.clock, sleep=self.clock.sleep, listen=listen)

    def log(self):
        return (self.where / 'keeper.log').read_text(encoding='utf-8')

    def fans(self, door, channels):
        """The fans' percent as the made-up hub last took it."""
        return {door.speed_writes[-1][channel] for channel in channels}

    def test_the_curves(self):
        cooler, case = keeper.COOLER_CURVE, keeper.CASE_CURVE
        self.assertEqual([keeper.at(cooler, at) for at in (20, 30, 31, 34, 37, 42, 45, 60)], [20, 20, 25, 42.5, 60, 80, 100, 100])
        self.assertEqual([keeper.at(case, at) for at in (20, 27, 28.5, 29, 31, 34, 55)], [55, 55, 66, 70, 84, 100, 100])

    def test_the_cooler_s_curve_starts_as_the_lighting_program_ran_it(self):
        self.assertEqual(keeper.COOLER_CURVE[:7], ((30, 20), (31, 25), (32, 30), (33, 35), (35, 50), (37, 60), (42, 80)))

    def test_at_rest_the_cooler_s_fans_are_at_their_lowest_and_the_others_at_55(self):
        self.keeper().run(seconds=4)
        self.assertEqual(self.a.speed_writes[-1], {1: 20, 2: 20, 3: 20, 4: 20, 13: 70})
        self.assertEqual(self.b.speed_writes[-1], dict.fromkeys(B_FANS, 55))

    def test_the_pump_is_set_first_and_is_in_every_speed_write(self):
        self.keeper([(3, 36.0)]).run(seconds=12)
        self.assertEqual(self.a.speed_writes[0], {13: 70})
        self.assertGreater(len(self.a.speed_writes), 2)
        self.assertTrue(all(write[13] == 70 for write in self.a.speed_writes))
        self.assertLess(self.a.log.index('speeds'), self.a.log.index('colours'))

    def test_the_power_supply_s_own_fan_is_never_written(self):
        self.keeper([(3, 40.0)]).run(seconds=12)
        self.assertTrue(all(25 not in write for write in self.a.speed_writes))

    def test_a_warmer_coolant_speeds_both_hubs_up(self):
        self.keeper([(3, 35.0)]).run(seconds=14)
        self.assertEqual(self.fans(self.a, A_FANS), {50})
        self.assertEqual(self.fans(self.b, B_FANS), {100})

    def test_it_cools_down_again(self):
        self.keeper([(3, 35.0), (20, 27.0)]).run(seconds=60)
        self.assertEqual(self.fans(self.a, A_FANS), {20})
        self.assertEqual(self.fans(self.b, B_FANS), {55})

    def test_a_small_wobble_sends_nothing_new_until_it_has_stayed(self):
        self.keeper([(3, 27.1)]).run(seconds=20)            # 55.7 percent: one off, under the step
        self.assertEqual(len(self.b.speed_writes), 1)
        self.keeper([(3, 27.1)]).run(seconds=45)            # still there after half a minute: sent
        self.assertEqual(self.fans(self.b, B_FANS), {56})

    def test_a_coolant_that_cannot_be_read_makes_every_fan_loud_after_ten_seconds(self):
        subject = self.keeper([(3, None)])
        subject.run(seconds=11)
        self.assertEqual(self.fans(self.a, A_FANS), {20})   # not yet: ten seconds have not passed
        self.keeper([(3, None)]).run(seconds=16)
        self.assertEqual(self.fans(self.a, A_FANS), {70})
        self.assertEqual(self.fans(self.b, B_FANS), {70})
        self.assertIn('because a reading is missing', self.log())

    def test_loud_is_never_slower_than_the_fans_already_were(self):
        self.keeper([(2, 40.0), (12, None)]).run(seconds=30)
        self.assertEqual(self.fans(self.b, B_FANS), {100})  # the curve had them at 100: they stay
        self.assertEqual(self.fans(self.a, A_FANS), {72})   # the cooler's were at 72: louder than 70 already

    def test_speeds_that_stop_coming_make_every_fan_loud_too(self):
        subject = self.keeper()
        self.clock.then = [(3, lambda: setattr(self.b, 'speeds', bytes((0, 0, 8, 3))))]     # the hub refuses its speeds
        subject.run(seconds=18)
        self.assertEqual(self.fans(self.a, A_FANS), {70})
        self.assertEqual(self.fans(self.b, B_FANS), {70})

    def test_when_a_speed_cannot_be_sent_every_hub_is_handed_back(self):
        self.b.deaf = {'speeds': 99}
        with mock.patch.object(linkhub.Hub, 'ANSWER', 0.01):
            self.keeper().run(seconds=3)
        self.assertEqual((self.a.log[-1], self.a.mode), ('hand back', 'hardware'))
        self.assertEqual((self.b.log[-1], self.b.mode), ('hand back', 'hardware'))
        self.assertIn('the hubs were handed back', self.log())

    def test_it_tries_again_after_handing_back(self):
        self.b.deaf = {'speeds': 1}
        with mock.patch.object(linkhub.Hub, 'ANSWER', 0.01):
            self.keeper().run(seconds=20)
        self.assertEqual(self.a.log.count('take over'), 2)
        self.assertEqual(self.b.speed_writes[-1], dict.fromkeys(B_FANS, 55))

    def test_the_light_is_a_soft_white_until_a_colour_is_chosen(self):
        self.keeper().run(seconds=3)
        self.assertEqual(set(self.a.frames), {bytes(keeper.SOFT_WHITE) * 180})
        self.assertEqual(set(self.b.frames), {bytes(keeper.SOFT_WHITE) * 184})

    def test_the_owner_s_colour_is_read_from_the_settings_file(self):
        (self.where / 'keeper.json').write_text(json.dumps({'colour': [0, 0, 255]}))
        self.keeper().run(seconds=3)
        self.assertEqual(set(self.b.frames), {bytes((0, 0, 255)) * 184})

    def test_a_settings_file_that_makes_no_sense_gives_the_soft_white(self):
        for nonsense in ('{', '{"colour": [1, 2]}', '{"colour": [0, 0, 999]}', '{"color": "blue"}'):
            (self.where / 'keeper.json').write_text(nonsense)
            self.assertEqual(self.keeper().colour(), keeper.SOFT_WHITE)

    def test_the_stop_file_ends_it_and_every_hub_is_handed_back(self):
        subject = self.keeper()
        self.clock.then = [(4, lambda: (self.where / 'keeper.stop').write_text('stop'))]
        subject.run()                                        # no end given: only the file stops it
        self.assertLess(self.clock.now, 10)
        self.assertEqual((self.a.log[-1], self.b.log[-1]), ('hand back', 'hand back'))
        self.assertTrue(self.a.closed and self.b.closed)
        self.assertFalse((self.where / 'keeper.stop').exists())
        self.assertIn('the keeper has stopped', self.log())

    def test_an_error_nobody_foresaw_still_hands_back(self):
        subject = self.keeper()
        self.clock.then = [(3, lambda: 1 / 0)]
        with self.assertRaises(ZeroDivisionError):
            subject.run(seconds=20)
        self.assertEqual((self.a.log[-1], self.b.log[-1]), ('hand back', 'hand back'))

    def test_when_one_hub_answers_another_program_none_is_touched(self):
        self.b.chatter = 10 ** 6
        self.keeper(listen=0.05).run(seconds=1)
        self.assertEqual((self.a.log, self.b.log), ([], []))
        self.assertTrue(self.a.closed)
        self.assertIn('left alone', self.log())

    def test_with_no_hub_it_waits_and_sends_nothing(self):
        self.doors.clear()
        self.keeper().run(seconds=6)
        self.assertIn('no hub is plugged in', self.log())

    def test_it_can_say_how_much_memory_it_holds(self):
        self.assertGreater(keeper.memory(), 1)


# Following the master (docs/windows/keeper.md, "Following the master") ----------------------

SHOW = 27_451_590.0             # a show time as large as the real one is in 2026
EMBER = {'theme': 'ember', 'theme_at': SHOW - 100.0, 'brightness': 0.8, 'warp': False, 'warp_colour': (0, 0, 0),
         'warp_turn': 0, 'version': '1.0.0'}


class Wire:
    """The made-up hubs' own clock, for when each hub has a thread of its own: every
    packet a hub is sent moves it on (a colour packet by COLOUR_PACKET, anything else by
    QUESTION), and so does a sleep. No real time passes. On a timetable it changes the
    coolant, and does whatever else it was told to (`then`)."""

    def __init__(self, doors, coolant, timetable=()):
        self.now, self.coolant, self.timetable, self.then = 0.0, coolant, list(timetable), []
        self.lock = threading.Lock()
        self.alarm, self.rang = None, threading.Event()     # the keeper's main thread, waiting for this clock to move on (pause)
        for door in doors:
            self.time(door)

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.on(seconds)

    def on(self, seconds):
        with self.lock:                             # what is due is done before the clock moves again, for any thread
            self.now += seconds
            while self.timetable and self.timetable[0][0] <= self.now:
                self.coolant.temperatures = degrees(self.timetable.pop(0)[1])
            while self.then and self.then[0][0] <= self.now:
                self.then.pop(0)[1]()
            if self.alarm is not None and self.now >= self.alarm:
                self.alarm = None
                self.rang.set()

    def pause(self, stop, seconds):
        """How the keeper's main thread waits while the hubs' threads run: until this
        clock has moved on by `seconds`, as a real keeper waits by the real one. (Looking
        as often as it could would ask the file system thousands of times a real second and
        take the hubs' threads' turns: a test of 70 made-up seconds took 40 real ones so.)"""
        with self.lock:
            self.rang.clear()
            self.alarm = self.now + seconds
        while not self.rang.wait(0.02) and not stop.is_set():
            pass

    def time(self, door):
        door.drawn, send = [], door.send            # drawn: the clock as each frame's first packet left

        def sending(sent):
            before = self.now
            send(sent)
            if door.log[-1] == 'colours':
                door.drawn.append(before)
            self.on(COLOUR_PACKET if door.log[-1] in COLOUR_WORDS else QUESTION)
            time.sleep(0)                           # let the other hub's thread have its turn
        door.send = sending


class Master:
    """A made-up line from the master. Its clock is a player's real one (beat.PlayerClock);
    a beat is whatever a test says came: the clock hears it, and settings that changed are
    handed on, as beatlink.Listener does. The show time is SHOW plus the stopwatch."""

    def __init__(self, stopwatch):
        self.stopwatch, self.clock = stopwatch, beat.PlayerClock(stopwatch)
        self.hand_on, self.settings = None, None
        self.started = self.stopped = self.live = False
        self.beats, self.came = 0, []               # came: the stopwatch as each beat arrived
        self.dial = None                            # (the percent the master's dial last said, the stopwatch then)
        self.storm = None                           # (whether the master's Tornado Mode blows, as last said; the stopwatch then)

    def stormed(self, on):
        """The master says its Tornado Mode blows, or that it ended (a `tornado` message came)."""
        self.storm = (on, self.stopwatch())

    def tornado(self, within=beatlink.TORNADO_QUIET):
        """As beatlink.Listener.tornado."""
        return self.storm is not None and self.storm[0] and self.stopwatch() - self.storm[1] <= within

    def dialled(self, percent):
        """The master's dial says its percent for this PC's fans (a `fans` message came)."""
        self.dial = (percent, self.stopwatch())

    def fans(self, within):
        """As beatlink.Listener.fans: what the dial said, when that was within `within` seconds."""
        return None if self.dial is None or self.stopwatch() - self.dial[1] > within else self.dial[0]

    def start(self):
        self.started = True
        return self

    def stop(self):
        self.stopped = True

    def beat(self, settings):
        at = self.stopwatch()
        self.beats, self.live = self.beats + 1, True
        self.came.append(at)
        self.clock.heard(self.beats, SHOW + at, 0.0, at)
        if settings != self.settings:
            self.settings = dict(settings)
            self.hand_on(dict(settings))

    def numbers(self):
        return {'beats': self.beats, 'missed': 0, 'stale': 0, 'lines': 1, 'longest': 0.25, 'live': self.live,
                'retaken': self.clock.retaken, 'refused': {}, 'ended': {}}


class CardLine:
    """A made-up I2C line with the graphics card's light controller on it, at 0x73: it
    keeps every word it took, and refuses the next `refuse` of them. `shown`: what
    the card's lights were told to show, fifteen bytes a time (Card)."""

    def __init__(self):
        self.written, self.refuse, self.shown = [], 0, []

    def write(self, address, data):
        if address != 0x73:
            raise OSError('nobody there')
        if self.refuse:
            self.refuse -= 1
            raise OSError('the library said -1')
        self.written.append(bytes(data))

    def read(self, address, count):
        return b'\xab\x10\x01\x00'[:count]


class Card(cardlights.Lights):
    """The card's lights over a made-up line, as the keeper opens them: asked whether they are there, as the real
    ones are. What it is told to show is kept with the line, so that it outlasts a card that is opened anew."""

    def colour(self, colours):
        self.line.shown.append(bytes(part for colour in colours for part in colour))
        super().colour(colours)


class MadeUpScreen:
    """A made-up cooler's screen: it keeps what was done to it, in order."""

    def __init__(self):
        self.did, self.deaf = [], 0

    def show(self, jpeg):
        if self.deaf:
            self.deaf -= 1
            raise OSError('the screen did not take a report')
        self.did.append(('show', bytes(jpeg)))
        return len(coolerscreen.packets(jpeg))

    def tell(self, report):
        self.did.append(('tell', bytes(report)))

    def close(self, ours_stays=False):
        self.did.append(('close', ours_stays))


class FollowTests(unittest.TestCase):
    def setUp(self):
        self.where = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.networks = self.enterContext(mock.patch.object(pair, 'wired_networks', return_value=[('127.0.0.1', None)]))
        self.key = beatlink.new_key()
        # No theme has a look here unless a test hands one in: these are tests of following, with the plain picture
        # (follow.py), whatever looks the repository holds (ledlab/rig_<theme>.py).
        self.enterContext(mock.patch.object(rig, '_class', lambda theme: None))
        self.enterContext(mock.patch.object(coolerscreen, 'theme_loop', lambda theme: None))     # nor a moving picture for the screen (with_screen)
        self.doors_made(both=True)

    def doors_made(self, both):
        self.a = MadeUpHub(HUB_A, A_SPEEDS, degrees(27.0))
        self.b = MadeUpHub(HUB_B, B_SPEEDS, B_TEMPERATURES)
        self.doors = {SERIAL_A: self.a, SERIAL_B: self.b} if both else {SERIAL_A: self.a}

    def pair_now(self, key=None):
        """Make this PC a slave that holds a pairing, as a pairing leaves it."""
        pair.keep(pair.leader_key_file(self.where), key or self.key, '127.0.0.1')
        role.write('slave', self.where)

    def keeper(self, timetable=(), beats=(), then=(), hear=None, **more):
        """A keeper on the made-up hubs' own clock. `beats`: (when, the settings) of each
        beat that comes, to whichever made-up master is listened to then."""
        self.wire = Wire(self.doors.values(), self.a, timetable)
        self.masters, self.asked = [], []

        def made_up(key, bind, leader, port, mapper=None):
            self.asked.append((key, bind, leader, port))
            self.masters.append(Master(self.wire))
            self.masters[-1].mapper = mapper            # this machine's map, as the keeper hands it to its listener
            return self.masters[-1]
        self.wire.then = sorted([(when, lambda settings=settings: self.masters and self.masters[-1].beat(settings))
                                 for when, settings in beats] + list(then), key=lambda due: due[0])
        subject = keeper.Keeper(find=lambda: dict.fromkeys(self.doors), open_door=lambda serial, write=True: self.doors[serial],
                                where=self.where, clock=self.wire, sleep=self.wire.sleep, listen=0, hear=hear or made_up, **more)
        subject.pause = self.wire.pause         # the main thread looks every quarter of a made-up second, as a real one does of a real one
        return subject

    def log(self):
        return (self.where / 'keeper.log').read_text(encoding='utf-8')

    def fans(self, door, channels):
        return {door.speed_writes[-1][channel] for channel in channels}

    @staticmethod
    def beating(start, end, settings=EMBER, every=0.25):
        return [(start + step * every, settings) for step in range(int((end - start) / every))]

    def still(self, door):
        return bytes(keeper.SOFT_WHITE) * (180 if door is self.a else 184)

    def followed_from(self, door):
        """The first frame that is not the still colour: where following began."""
        return next(at for at, frame in enumerate(door.frames) if frame != self.still(door))

    # Who listens at all.

    def test_a_pc_on_its_own_starts_no_listener_and_asks_no_network(self):
        self.keeper(beats=self.beating(2, 8)).run(seconds=8)
        self.assertEqual((self.masters, self.asked), ([], []))
        self.networks.assert_not_called()
        self.assertEqual(set(self.a.frames), {self.still(self.a)})
        self.assertNotIn('master', self.log())

    def test_a_slave_that_holds_no_pairing_and_a_master_start_none_either(self):
        role.write('slave', self.where)
        self.keeper().run(seconds=7)
        role.write('master', self.where)
        pair.keep(pair.leader_key_file(self.where), self.key, '127.0.0.1')     # a key of another time, left lying
        self.keeper().run(seconds=7)
        self.assertEqual(self.masters, [])
        self.networks.assert_not_called()
        self.assertEqual(set(self.b.frames), {self.still(self.b)})

    def test_a_slave_listens_with_what_the_pairing_kept(self):
        self.pair_now()
        self.keeper(port=45678).run(seconds=12)
        self.assertEqual(self.asked, [(self.key, '127.0.0.1', '127.0.0.1', 45678)])     # once, though it looks every five seconds
        self.assertTrue(self.masters[0].started and self.masters[0].stopped)
        self.assertIn("listening for its master's beat", self.log())
        self.assertNotIn(self.key.hex()[:16], self.log())
        self.pair_now()
        self.keeper().run(seconds=2)
        self.assertEqual(self.asked[0][3], beatlink.PORT)                                # the beat's own port unless told

    # Before any beat.

    def test_before_any_beat_it_is_the_keeper_as_it_was_packet_for_packet(self):
        self.keeper([(3, 35.0)]).run(seconds=9)                 # on its own
        alone = (list(self.a.log), list(self.b.log), list(self.a.frames), list(self.b.speed_writes))
        self.doors_made(both=True)
        self.pair_now()
        self.keeper([(3, 35.0)]).run(seconds=9)                 # a slave whose master is off
        self.assertEqual(len(self.masters), 1)
        self.assertEqual((self.a.log, self.b.log, self.a.frames, self.b.speed_writes), alone)
        self.assertEqual(set(self.b.frames), {self.still(self.b)})

    # From the first beat on.

    def test_from_the_first_beat_a_hub_is_lit_from_the_show_time_at_its_own_pace(self):
        self.doors_made(both=False)                             # one hub: its clock is then the one stopwatch
        self.pair_now()
        self.keeper(beats=self.beating(3.5, 9)).run(seconds=9)
        first = self.followed_from(self.a)
        self.assertEqual(set(self.a.frames[:first]), {self.still(self.a)})
        self.assertLess(self.a.drawn[first] - self.masters[0].came[0], 1.0)             # within a second of the first beat
        mirror = follow.Following()
        mirror.take(EMBER, SHOW + self.masters[0].came[0])
        self.assertGreater(len(self.a.frames) - first, 300)                             # some five seconds at the hub's pace
        for frame, at in zip(self.a.frames[first:], self.a.drawn[first:]):
            self.assertEqual(frame, mirror.frame(SHOW + at, 180))                       # the picture of that show time, and nothing else
        self.assertGreater(len(set(self.a.frames[first:])), 50)                         # and it moves
        self.assertIn('following the master: 7A00...0041 a row of 180 lights', self.log())

    def test_each_hub_is_its_own_row(self):
        self.pair_now()
        self.keeper(beats=self.beating(2.5, 8)).run(seconds=8)
        for door, lights in ((self.a, 180), (self.b, 184)):
            first = self.followed_from(door)
            self.assertGreater(len(door.frames) - first, 100)
            self.assertTrue(all(len(frame) == 3 * lights and frame != self.still(door) for frame in door.frames[first:]))
        mirror = follow.Following()
        mirror.take(EMBER, SHOW)
        self.assertEqual(mirror.frame(SHOW + 5, 184)[:3], mirror.frame(SHOW + 5, 180)[:3])     # each row begins at its own first light
        self.assertIn('B400...00D6 a row of 184 lights', self.log())

    def test_what_the_master_changes_is_shown(self):
        self.doors_made(both=False)
        self.pair_now()
        warp = dict(EMBER, warp=True, warp_colour=(0, 110, 255))
        self.keeper(beats=self.beating(2.5, 6) + self.beating(6, 10, warp)).run(seconds=10)
        self.assertEqual(self.a.frames[-1], bytes((0, 110, 255)) * 180)                 # Time Warp: the master's colour, still
        self.assertNotEqual(self.a.frames[self.followed_from(self.a)], self.a.frames[-1])

    # A look of this machine's own for a theme (ledlab/rig.py).

    def test_a_theme_with_a_look_lights_a_hub_through_it_and_a_faulty_look_is_the_plain_picture(self):
        class Blue:
            """A look: every light the same blue, so a frame says plainly whose colours it holds."""

            def __init__(self, lights):
                self.lights = lights

            def frame(self, t, devices=None):
                return [(0.0, 0.0, 200.0) for light in self.lights if devices is None or light.device in devices]

        class Broken(Blue):
            def frame(self, t, devices=None):
                raise RuntimeError('a look that cannot draw')

        self.doors_made(both=False)
        self.pair_now()
        with mock.patch.object(rig, '_class', lambda theme: Blue if theme == 'ember' else None):
            self.keeper(beats=self.beating(2.5, 6)).run(seconds=6)
        first = self.followed_from(self.a)
        self.assertGreater(len(self.a.frames) - first, 100)
        blue = bytes((0, 0, follow._byte(200.0 * EMBER['brightness']))) * 180
        self.assertEqual(set(self.a.frames[first:]), {blue})                            # the look's colours, at the master's brightness
        self.assertNotIn('the look for', self.log())
        self.doors_made(both=False)
        with mock.patch.object(rig, '_class', lambda theme: Broken):
            self.keeper(beats=self.beating(2.5, 6)).run(seconds=6)
        first = self.followed_from(self.a)
        mirror = follow.Following()
        mirror.take(EMBER, SHOW + self.masters[0].came[0])
        self.assertGreater(len(self.a.frames) - first, 100)
        for frame, at in zip(self.a.frames[first:], self.a.drawn[first:]):
            self.assertEqual(frame, mirror.frame(SHOW + at, 180))                       # the plain picture, as with no look
        self.assertEqual(self.log().count('the look for ember is not used in a frame it cannot give, the plain picture instead'), 1)
        self.assertIn('a look that cannot draw', self.log())

    def test_a_frame_a_look_cannot_give_is_the_plain_picture_and_the_look_comes_back_after(self):
        """Every colour of every frame is checked (rig.Machine.row): the half second of
        show time in which the look gives a NaN is the plain picture, and then the look
        again. Were only the first frames checked, the NaN would reach follow.py, the
        picture could not be drawn, and the hub would go back to the still colour until
        the pairing changed."""
        class Spoiled:
            def __init__(self, lights):
                self.lights = lights

            def frame(self, t, devices=None):
                row = [(0.0, 0.0, 200.0) for light in self.lights if devices is None or light.device in devices]
                if SHOW + 4.0 <= t < SHOW + 4.5:
                    row[0] = (float('nan'), 0.0, 200.0)
                return row

        self.doors_made(both=False)
        self.pair_now()
        with mock.patch.object(rig, '_class', lambda theme: Spoiled if theme == 'ember' else None):
            self.keeper(beats=self.beating(2.5, 7)).run(seconds=7)
        first = self.followed_from(self.a)
        mirror = follow.Following()
        mirror.take(EMBER, SHOW + self.masters[0].came[0])
        blue = bytes((0, 0, follow._byte(200.0 * EMBER['brightness']))) * 180
        self.assertNotIn('the lights give way', self.log())
        self.assertNotIn(self.still(self.a), self.a.frames[first:])                     # never the still colour once it follows
        drawn = list(zip(self.a.frames[first:], self.a.drawn[first:]))
        edge = lambda at: min(abs(at - 4.0), abs(at - 4.5)) < 0.01      # a frame at the edge may fall either way by a last digit
        gap = [(frame, at) for frame, at in drawn if 4.0 <= at < 4.5 and not edge(at)]
        rest = [frame for frame, at in drawn if not 4.0 <= at < 4.5 and not edge(at)]
        self.assertGreater(len(gap), 20)
        self.assertGreater(len([at for _, at in drawn if at >= 4.5]), 100)
        for frame, at in gap:
            self.assertEqual(frame, mirror.frame(SHOW + at, 180), at)                  # the plain picture where the look cannot draw
        self.assertEqual(set(rest), {blue})                                             # the look before and after
        self.assertEqual(self.log().count('the look for ember is not used in a frame it cannot give, the plain picture instead'), 1)
        self.assertIn('(nan, 0.0, 200.0)', self.log())                                 # and which colour it was

    # When the beat stops.

    def test_when_the_beat_stops_the_lights_go_on_by_this_pcs_own_clock(self):
        self.doors_made(both=False)
        self.pair_now()
        subject = self.keeper(beats=self.beating(2.5, 5), then=[(5.5, lambda: setattr(self.masters[0], 'live', False))])
        subject.run(seconds=75)
        first = self.followed_from(self.a)
        self.assertLess(self.masters[0].came[-1], 5.0)
        mirror = follow.Following()
        mirror.take(EMBER, SHOW + self.masters[0].came[0])
        late = [(frame, at) for frame, at in zip(self.a.frames[first:], self.a.drawn[first:]) if at > 60]
        self.assertGreater(len(late), 500)
        for frame, at in late:                                                          # a minute after the last beat
            self.assertEqual(frame, mirror.frame(SHOW + at, 180))
        self.assertNotIn(self.still(self.a), self.a.frames[first:])                     # never back to the still colour
        self.assertIn("no line: going on by this PC's own clock", self.log())
        self.assertEqual(self.fans(self.a, A_FANS), {20})                               # and the fans are kept all the while

    def test_hubs_lost_and_taken_again_after_the_beat_stopped_are_lit_from_the_last_settings_still(self):
        self.pair_now()
        quiet = lambda: setattr(self.masters[0], 'live', False)
        deaf = lambda: setattr(self.b, 'deaf', {'colours': 1})
        with mock.patch.object(linkhub.Hub, 'ANSWER', 0.01):
            self.keeper(beats=self.beating(2.5, 5), then=[(5.5, quiet), (12, deaf)]).run(seconds=30)
        self.assertEqual(self.a.log.count('take over'), 2)
        self.assertEqual(self.log().count('following the master'), 2)
        after = [frame for frame, at in zip(self.a.frames, self.a.drawn) if at > 25]
        self.assertGreater(len(after), 100)
        self.assertNotIn(self.still(self.a), after)             # no beat for twenty seconds, new hubs' hold, and still the master's theme

    def test_hubs_taken_again_while_the_master_is_known_go_straight_on_with_its_picture(self):
        self.pair_now()
        deaf = lambda: setattr(self.b, 'deaf', {'colours': 1})
        with mock.patch.object(linkhub.Hub, 'ANSWER', 0.01):
            self.keeper(beats=self.beating(2.5, 30), then=[(12, deaf)]).run(seconds=30)
        self.assertEqual(self.a.log.count('take over'), 2)
        for door in (self.a, self.b):
            again = self.frames_before(door, 'take over', 1)    # the frames it had been sent before it was taken the second time
            self.assertGreater(len(door.frames) - again, 300)
            self.assertNotIn(self.still(door), door.frames[again:])     # never a second of the still colour first: a slave knows what its master plays

    # The fans and the pump, which come first.

    def test_the_fans_work_is_the_same_with_and_without_a_beat(self):
        timetable = [(8, 35.0), (30, 27.0)]
        self.keeper(timetable).run(seconds=70)                  # on its own
        alone = (list(self.a.speed_writes), list(self.b.speed_writes))
        self.assertEqual(alone[0][-1], {1: 20, 2: 20, 3: 20, 4: 20, 13: 70})
        self.assertIn(dict.fromkeys(B_FANS, 100), alone[1])
        self.doors_made(both=True)
        self.pair_now()
        self.keeper(timetable, beats=self.beating(2.5, 70)).run(seconds=70)
        self.assertGreater(len(self.a.frames) - self.followed_from(self.a), 1000)
        self.assertEqual((self.a.speed_writes, self.b.speed_writes), alone)

    def test_the_pump_is_set_first_and_is_in_every_speed_write_while_following_too(self):
        self.pair_now()
        self.keeper([(6, 36.0)], beats=self.beating(2.5, 20)).run(seconds=20)
        self.assertEqual(self.a.speed_writes[0], {13: 70})
        self.assertGreater(len(self.a.speed_writes), 3)
        self.assertTrue(all(write[13] == 70 for write in self.a.speed_writes))
        self.assertTrue(all(25 not in write for write in self.a.speed_writes))          # the power supply's own fan is never written
        self.assertLess(self.a.log.index('speeds'), self.a.log.index('colours'))

    # The master's fan dial (docs/windows/keeper.md, "A slave's fans on the master's dial").

    def dialling(self, start, end, percent):
        """The master's dial saying `percent` once a second from `start` to `end`."""
        return [(start + step, lambda: self.masters and self.masters[-1].dialled(percent)) for step in range(int(end - start))]

    def test_while_the_masters_dial_keeps_saying_a_percent_every_fan_turns_at_it(self):
        self.pair_now()
        self.keeper(beats=self.beating(2.5, 20), then=self.dialling(4, 20, 36)).run(seconds=20)
        self.assertEqual(self.fans(self.a, A_FANS), {36})           # where this PC's own curves would have them at 20 ...
        self.assertEqual(self.fans(self.b, B_FANS), {36})           # ... and at 55
        self.assertIn("fans to 36 % by the master's dial", self.log())
        self.assertEqual(self.a.speed_writes[-1][13], linkhub.PUMP_USUAL)       # the pump is no fan: it is where it always is

    def test_the_dial_is_followed_within_a_second_or_so_when_it_moves(self):
        self.pair_now()
        subject = self.keeper(beats=self.beating(2.5, 30), then=self.dialling(4, 12, 36) + self.dialling(12, 30, 60))
        seen = []
        self.wire.then = sorted(self.wire.then + [(14.5, lambda: seen.append(self.fans(self.b, B_FANS)))], key=lambda due: due[0])
        subject.run(seconds=20)
        self.assertEqual(seen, [{60}])                              # two and a half seconds after it moved, long done
        self.assertEqual(self.fans(self.a, A_FANS), {60})

    def test_under_forty_degrees_the_dial_rules_even_below_this_pcs_own_curves(self):
        self.pair_now()
        self.keeper([(3, 35.0)], beats=self.beating(2.5, 30), then=self.dialling(4, 30, 30)).run(seconds=30)
        self.assertEqual(self.fans(self.a, A_FANS), {30})           # its own curves would say 50 ...
        self.assertEqual(self.fans(self.b, B_FANS), {30})           # ... and 100

    def test_a_hot_coolant_holds_the_fans_up_whatever_the_dial_says_and_lets_go_when_it_has_cooled(self):
        self.assertEqual(keeper.NET, ((40, 0), (42, 80), (45, 100)))
        self.assertEqual([round(keeper.at(keeper.NET, degrees)) for degrees in (30, 40, 41, 42, 43.5, 45, 60)], [0, 0, 40, 80, 90, 100, 100])
        self.pair_now()
        self.keeper([(3, 44.0)], beats=self.beating(2.5, 30), then=self.dialling(4, 30, 30)).run(seconds=30)
        self.assertEqual(self.fans(self.a, A_FANS), {93})           # 44 C: between 80 % at 42 and 100 % at 45
        self.assertEqual(self.fans(self.b, B_FANS), {93})
        self.assertIn("for a coolant of 44.0 C, though the master's dial says 30 %", self.log())
        self.doors_made(both=True)
        self.keeper([(3, 44.0), (20, 30.0)], beats=self.beating(2.5, 70), then=self.dialling(4, 70, 30)).run(seconds=70)
        self.assertEqual(self.fans(self.a, A_FANS), {30})           # cooled: the dial rules again
        self.assertEqual(self.fans(self.b, B_FANS), {30})

    def test_a_dial_above_what_the_coolant_asks_stands(self):
        self.pair_now()
        self.keeper([(3, 41.0)], beats=self.beating(2.5, 30), then=self.dialling(4, 30, 90)).run(seconds=30)
        self.assertEqual(self.fans(self.b, B_FANS), {90})           # 41 C asks for 40 at the least: the dial says more

    def test_when_the_dial_has_said_nothing_for_ten_seconds_the_fans_are_this_pcs_own_again(self):
        self.assertEqual(keeper.DIAL_QUIET, 10.0)
        self.pair_now()
        self.keeper(beats=self.beating(2.5, 60), then=self.dialling(4, 12, 80)).run(seconds=19)
        self.assertEqual(self.fans(self.b, B_FANS), {80})           # the last word was at 11 s: not ten seconds ago yet
        self.doors_made(both=True)
        self.keeper(beats=self.beating(2.5, 60), then=self.dialling(4, 12, 80)).run(seconds=60)
        self.assertEqual(self.fans(self.a, A_FANS), {20})           # its own curves, as if there had never been a dial
        self.assertEqual(self.fans(self.b, B_FANS), {55})
        self.assertIn('fans to 55 % at a coolant of 27.0 C', self.log())

    def test_a_reading_that_is_missing_still_means_louder_with_the_dial_on(self):
        self.pair_now()
        self.keeper([(8, None)], beats=self.beating(2.5, 30), then=self.dialling(4, 30, 30)).run(seconds=24)
        self.assertEqual(self.fans(self.a, A_FANS), {70})
        self.assertEqual(self.fans(self.b, B_FANS), {70})

    # The master's Tornado Mode (docs/windows/keeper.md, "The master's Tornado Mode: a slave's graphics card's fans").

    def storming(self, start, end, on=True):
        """The master saying once a second from `start` to `end` that its Tornado Mode blows, and its dial 100."""
        return [(start + step, lambda: self.masters and (self.masters[-1].stormed(on), self.masters[-1].dialled(100)))
                for step in range(int(end - start))]

    def card_fans(self, fail=0):
        """A made-up way to the graphics card's fans: what it was told, in order; the first `fail` times it fails."""
        told, left = [], [fail]

        def blow(on):
            if left[0] > 0:
                left[0] -= 1
                raise OSError('the card did not answer')
            told.append(on)
        return told, lambda: blow

    def test_in_the_masters_tornado_mode_every_fan_is_at_its_most_the_graphics_cards_too(self):
        told, opener = self.card_fans()
        self.pair_now()
        self.keeper(beats=self.beating(2.5, 30), then=self.storming(4, 30), open_card_fans=opener).run(seconds=20)
        self.assertEqual(self.fans(self.a, A_FANS), {100})          # the hubs' fans by the dial, which says 100 ...
        self.assertEqual(self.fans(self.b, B_FANS), {100})
        self.assertEqual(told, [True, False])                       # ... the card's by the message; given back as the keeper left
        self.assertIn("the graphics card's fans to their most: the master's Tornado Mode blows", self.log())
        self.assertEqual(self.a.speed_writes[-1][13], linkhub.PUMP_USUAL)       # the pump is no fan

    def test_when_it_ends_the_card_has_its_fans_back_within_seconds(self):
        told, opener = self.card_fans()
        self.pair_now()
        ended = [(12, lambda: self.masters[-1].stormed(False))]
        seen = []
        subject = self.keeper(beats=self.beating(2.5, 30), then=self.storming(4, 12) + ended, open_card_fans=opener)
        # looked at three made-up seconds after the master's word. One second fails now and then on a busy PC
        # ([[True]]): the keeper's own threads are real ones, and the
        # made-up clock can run a second on before its main thread has looked once more
        self.wire.then = sorted(self.wire.then + [(15, lambda: seen.append(list(told)))], key=lambda due: due[0])
        subject.run(seconds=20)
        self.assertEqual(seen, [[True, False]])                     # within seconds of the master's word
        self.assertEqual(told, [True, False])                       # and nothing more as the keeper left
        self.assertIn("the graphics card's fans are the card's own again", self.log())

    def test_a_master_that_goes_in_the_middle_of_it_leaves_no_card_blowing(self):
        told, opener = self.card_fans()
        self.pair_now()
        seen = []
        subject = self.keeper(beats=self.beating(2.5, 30), then=self.storming(4, 8), open_card_fans=opener)
        self.wire.then = sorted(self.wire.then + [(7.5 + beatlink.TORNADO_QUIET + 1.5, lambda: seen.append(list(told)))],
                                key=lambda due: due[0])
        subject.run(seconds=20)
        self.assertEqual(seen, [[True, False]])                     # the last word was at 7 s: let go by itself

    def test_a_card_that_does_not_answer_is_asked_again_and_never_troubles_the_hubs(self):
        told, opener = self.card_fans(fail=2)
        self.pair_now()
        self.keeper(beats=self.beating(2.5, 40), then=self.storming(4, 40), open_card_fans=opener).run(seconds=30)
        self.assertEqual(told, [True, False])
        self.assertEqual(self.log().count("the graphics card's fans could not be put to their most"), 1)   # said once
        self.assertEqual(self.fans(self.b, B_FANS), {100})
        self.assertEqual(keeper.CARD_FANS_AGAIN, 5.0)

    def test_a_card_that_failed_while_it_was_told_to_blow_is_given_back_when_it_ends(self):
        told = []

        def blow(on):                                               # the real way sets a curve and reads it back: it can
            told.append(on)                                         # fail with the fans already at their most
            if on:
                raise OSError('the card holds something else')
        self.pair_now()
        ended = [(12, lambda: self.masters[-1].stormed(False))]
        self.keeper(beats=self.beating(2.5, 30), then=self.storming(4, 12) + ended, open_card_fans=lambda: blow).run(seconds=24)
        self.assertGreaterEqual(told.count(True), 2)                # asked again while it blew ...
        self.assertEqual((told[-1], told.count(False)), (False, 1))     # ... and given back once, though it never said it blew
        self.assertNotIn("the graphics card's fans to their most", self.log())
        self.assertIn("the graphics card's fans are the card's own again", self.log())

    def test_a_try_that_took_long_is_not_made_again_at_once(self):
        tries = []

        def blow(on):                                               # as a program that did not end, and was waited for
            tries.append(self.wire())
            self.wire.sleep(8)
            raise OSError('the program for it did not end in time')
        subject = self.keeper(open_card_fans=lambda: blow)
        subject.listener = mock.Mock(tornado=lambda: True)          # the master's Tornado Mode blows
        for _ in range(160):                                        # the keeper's own look, four times a second
            subject.blow_card(self.wire())
            self.wire.sleep(0.25)
        waits = [later - (earlier + 8) for earlier, later in zip(tries, tries[1:])]
        self.assertGreaterEqual(len(tries), 3)
        self.assertTrue(all(wait >= keeper.CARD_FANS_AGAIN for wait in waits), waits)     # counted from when a try ended

    def test_when_it_ends_while_no_hub_can_be_kept_the_card_has_its_fans_back_all_the_same(self):
        told, opener = self.card_fans()
        self.pair_now()
        seen = []

        def gone():                                                 # hub B stops answering, and no hub is found from then on
            self.b.deaf = {'colours': 1}
            self.doors.clear()
        then = self.storming(4, 14) + [(8, gone), (14, lambda: self.masters[-1].stormed(False)), (16, lambda: seen.append(list(told)))]
        with mock.patch.object(linkhub.Hub, 'ANSWER', 0.01):
            self.keeper(beats=self.beating(2.5, 30), then=then, open_card_fans=opener).run(seconds=24)
        self.assertIn('no hub is plugged in', self.log())
        self.assertEqual(seen, [[True, False]])                     # while the keeper still waited for a hub

    def test_a_keeper_told_to_leave_in_the_middle_of_the_telling_gives_the_card_back(self):
        told = []

        def blow(on):
            told.append(on)
            if on:
                raise KeyboardInterrupt                             # Ctrl-C, as the card was being told
        self.pair_now()
        with self.assertRaises(KeyboardInterrupt):
            self.keeper(beats=self.beating(2.5, 30), then=self.storming(4, 30), open_card_fans=lambda: blow).run(seconds=20)
        self.assertEqual(told, [True, False])

    def test_a_pc_with_no_such_card_is_never_asked_to_give_anything_back(self):
        opened = []

        def no_way():
            opened.append(self.wire())
            raise OSError('no such card here')
        self.pair_now()
        ended = [(12, lambda: self.masters[-1].stormed(False))]
        subject = self.keeper(beats=self.beating(2.5, 30), then=self.storming(4, 12) + ended, open_card_fans=no_way)
        subject.run(seconds=24)
        self.assertTrue(opened and max(opened) < 13)                # looked for only while it blew
        self.assertIs(subject.card_blows, False)
        self.assertNotIn('given back', self.log())
        self.assertTrue(any({write[channel] for channel in B_FANS} == {100} for write in self.b.speed_writes))     # the hubs' fans went by the dial all the same

    def test_a_keeper_that_finds_the_cards_fans_left_at_their_most_gives_them_back_before_anything_else(self):
        told, opener = self.card_fans()
        (self.where / amdfans.NOTE).write_text('{"curve": [[30, 20]], "zero_rpm": false}', encoding='utf-8')
        subject = self.keeper(open_card_fans=opener)                # on its own: a keeper before it was killed in the middle
        keeper.card_fans_left(subject)
        self.assertEqual(told, [False])                             # before a hub is taken
        self.assertNotIn('the keeper starts', self.log())
        subject.run(seconds=6)
        self.assertEqual(told, [False])                             # once
        log = self.log()
        self.assertLess(log.index('left at their most by a keeper that did not get to give them back'),
                        log.index("the graphics card's fans are the card's own again"))
        self.assertLess(log.index("the graphics card's fans are the card's own again"), log.index('taken:'))

    def test_a_card_left_at_its_most_that_does_not_answer_at_the_start_is_asked_again(self):
        told, opener = self.card_fans(fail=2)
        (self.where / amdfans.NOTE).write_text('{"curve": [[30, 20]], "zero_rpm": false}', encoding='utf-8')
        subject = self.keeper(open_card_fans=opener)
        keeper.card_fans_left(subject)
        self.assertEqual(told, [])
        subject.run(seconds=16)
        self.assertEqual(told, [False])
        self.assertEqual(self.log().count("the graphics card's fans could not be given back to the card"), 1)   # said once
        self.assertEqual(self.fans(self.b, B_FANS), {55})           # and the hubs' fans were kept all the while

    def test_a_keeper_that_finds_no_note_or_has_no_way_to_the_card_touches_nothing_at_its_start(self):
        told, opener = self.card_fans()
        subject = self.keeper(open_card_fans=opener)
        keeper.card_fans_left(subject)                              # no note: the card's fans are its own
        (self.where / amdfans.NOTE).write_text('{"curve": [[30, 20]], "zero_rpm": false}', encoding='utf-8')
        keeper.card_fans_left(self.keeper())                        # a note, and a keeper that was handed no way to the card
        self.assertEqual(told, [])
        self.assertFalse((self.where / 'keeper.log').exists())

    def test_a_keeper_with_no_way_to_the_cards_fans_leaves_them_alone(self):
        self.pair_now()
        self.keeper(beats=self.beating(2.5, 30), then=self.storming(4, 30)).run(seconds=12)
        self.assertEqual(self.fans(self.b, B_FANS), {100})          # the hubs' fans still go by the dial
        self.assertNotIn("graphics card's fans", self.log())

    def test_a_pc_that_follows_no_master_has_no_tornado_mode(self):
        told, opener = self.card_fans()
        subject = self.keeper(open_card_fans=opener)                # on its own: no listener at all
        self.assertFalse(subject.stormed())
        subject.run(seconds=8)
        self.assertEqual(told, [])

    def test_the_keeper_run_by_itself_is_told_no_fan_number_and_goes_by_the_coolant_and_its_masters_dial_as_before(self):
        """The app's keeper turns the fans of hubs with no cooler at its PC's own fan number
        (number(); tests/test_ownshow.py has that, on a hub of fans alone). This keeper is
        handed none, and these hubs have the cooler: it goes by the coolant and its master's
        dial."""
        subject, asked = self.keeper(), []
        self.assertEqual((subject.own, subject.own_fans, subject.number()), (None, None, None))
        subject.run(seconds=8)                                      # on its own: no listener, and nothing to ask
        self.assertEqual((subject.cooled, subject.number()), (True, None))
        self.assertEqual(self.fans(self.b, B_FANS), {55})
        self.doors_made(both=True)
        self.pair_now()
        subject = self.keeper(beats=self.beating(2.5, 12), then=[(4.0, lambda: self.masters[-1].dialled(40)),
                                                                 (6.0, lambda: asked.append((subject.dialled(), subject.number())))])
        subject.run(seconds=12)
        self.assertEqual(asked, [(40, None)])                       # the dial says 40, and that is the master's word, not a number of this PC's
        self.assertEqual(self.fans(self.b, B_FANS), {40})           # which the fans go by as they did
        self.assertNotIn('own fan number', self.log())

    def test_a_pc_that_follows_no_master_has_no_dial(self):
        subject = self.keeper()                                     # on its own: no listener at all
        self.assertIsNone(subject.dialled())
        subject.run(seconds=8)
        self.assertEqual(self.fans(self.b, B_FANS), {55})

    def test_a_coolant_that_cannot_be_read_makes_every_fan_loud_after_ten_seconds_while_following(self):
        self.pair_now()
        self.keeper([(8, None)], beats=self.beating(2.5, 16)).run(seconds=16)
        self.assertEqual(self.fans(self.a, A_FANS), {20})       # not yet: ten seconds have not passed
        self.doors_made(both=True)
        self.keeper([(8, None)], beats=self.beating(2.5, 24)).run(seconds=24)
        self.assertEqual(self.fans(self.a, A_FANS), {70})
        self.assertEqual(self.fans(self.b, B_FANS), {70})
        self.assertIn('because a reading is missing', self.log())
        self.assertNotEqual(self.a.frames[-1], self.still(self.a))                      # the lights go on following meanwhile

    def test_speeds_that_stop_coming_make_every_fan_loud_while_following_too(self):
        self.pair_now()
        refuse = lambda: setattr(self.b, 'speeds', bytes((0, 0, 8, 3)))                 # the hub refuses its speeds
        self.keeper(beats=self.beating(2.5, 30), then=[(4, refuse)]).run(seconds=30)
        self.assertEqual(self.fans(self.a, A_FANS), {70})
        self.assertEqual(self.fans(self.b, B_FANS), {70})

    def test_when_a_speed_cannot_be_sent_while_following_every_hub_is_handed_back(self):
        self.pair_now()
        deaf = lambda: setattr(self.b, 'deaf', {'speeds': 99})
        with mock.patch.object(linkhub.Hub, 'ANSWER', 0.01):
            self.keeper([(8, 35.0)], beats=self.beating(2.5, 12), then=[(6, deaf)]).run(seconds=12)
        self.assertIn('the hubs were handed back', self.log())
        self.assertEqual((self.a.log[-1], self.a.mode), ('hand back', 'hardware'))
        self.assertEqual((self.b.log[-1], self.b.mode), ('hand back', 'hardware'))

    def test_a_hub_that_stops_answering_while_following_hands_every_hub_back_and_it_tries_again(self):
        self.pair_now()
        deaf = lambda: setattr(self.b, 'deaf', {'colours': 1})
        with mock.patch.object(linkhub.Hub, 'ANSWER', 0.01):
            self.keeper(beats=self.beating(2.5, 20), then=[(6, deaf)]).run(seconds=20)
        self.assertIn('the hubs were handed back', self.log())
        self.assertEqual(self.a.log.count('take over'), 2)
        self.assertEqual(self.log().count('following the master'), 2)                   # and follows again once it holds them
        self.assertEqual(self.b.speed_writes[-1], dict.fromkeys(B_FANS, 55))

    def test_a_readings_questions_go_one_behind_a_frame_the_coolant_every_second_and_the_speeds_every_fifth(self):
        self.pair_now()
        began = {}
        mark = lambda: began.update(a=len(self.a.log), b=len(self.b.log))
        # The keeper's patience is the next test's. Here it must not run out by the made-up
        # clock alone: both hubs' packets move that one clock on, so a thread Windows holds
        # for 8 real ms sees half a made-up second go by, and the keeper then rightly asks
        # the rest in a row (seen: 2 runs in 150 failed so, each with the patience run out;
        # none in 150 with it held).
        with mock.patch.object(keeper, 'PATIENCE', 60.0):
            self.keeper(beats=self.beating(2.5, 25), then=[(2.4, mark)]).run(seconds=25)  # followed from 3 s on: 22 seconds
        a, b = self.a.log[began['a']:], self.b.log[began['b']:]
        self.assertIn(a.count('read 21'), (20, 21, 22))         # the coolant's hub: its temperatures every second
        self.assertEqual(a.count('read 17'), 4)                 # its speeds every fifth
        self.assertEqual(b.count('read 21'), 0)                 # a hub without a pump is not asked for temperatures
        self.assertEqual(b.count('read 17'), 4)
        for log in (a, b):
            self.assertEqual(max(questions_between_frames(log)), 1)
        self.assertEqual(len(self.a.speed_writes), 2)           # the pump, then the fans, and nothing since: the coolant did not move

    def test_when_drawing_cannot_keep_up_the_lights_wait_and_the_fans_do_not(self):
        self.doors_made(both=False)
        self.pair_now()
        began, drawn = {}, follow.Following.frame

        def slow(following, show, count):
            self.wire.on(0.4)                                   # a picture that takes 0.4 s to draw: two and a half frames a second
            return drawn(following, show, count)
        with mock.patch.object(follow.Following, 'frame', slow):
            self.keeper([(8, 35.0)], beats=self.beating(2.5, 26), then=[(2.4, lambda: began.update(a=len(self.a.log)))]).run(seconds=26)
        log = self.a.log[began['a']:]
        self.assertLess(log.count('colours'), 70)
        self.assertGreaterEqual(log.count('read 21'), 14)       # the coolant was still read about every second and a half
        self.assertGreater(max(questions_between_frames(log)), 1)       # by asking in a row: the lights waited
        self.assertEqual(self.fans(self.a, A_FANS), {50})       # and the fans followed the coolant up

    def test_a_picture_that_cannot_be_drawn_gives_way_to_the_still_colour_and_the_fans_go_on(self):
        self.pair_now()
        calls, drawn = [], follow.Following.frame

        def broken(following, show, count):
            calls.append(show)
            if len(calls) > 40:
                raise ZeroDivisionError('a picture nobody foresaw')
            return drawn(following, show, count)
        with mock.patch.object(follow.Following, 'frame', broken):
            self.keeper([(8, 35.0)], beats=self.beating(2.5, 20)).run(seconds=20)
        self.assertIn('the lights give way', self.log())
        self.assertEqual(self.log().count('following the master'), 1)                   # it does not try that picture again and again
        self.assertEqual((self.a.frames[-1], self.b.frames[-1]), (self.still(self.a), self.still(self.b)))
        self.assertEqual(self.fans(self.a, A_FANS), {50})
        self.assertEqual(self.fans(self.b, B_FANS), {100})
        self.assertEqual((self.a.log[-1], self.b.log[-1]), ('hand back', 'hand back'))  # at the end, as ever

    # What it writes down.

    def test_once_a_minute_the_log_says_what_following_did_and_what_it_was_told_when_that_changes(self):
        self.pair_now()
        beads = dict(EMBER, theme='beads', theme_at=SHOW + 40.0)
        dial = [(50 + step * 0.25, dict(beads, brightness=round(0.8 - step / 100, 2))) for step in range(1, 21)]
        beats = self.beating(2.5, 40) + self.beating(40, 50, beads) + dial + self.beating(55.25, 130, dict(beads, brightness=0.6))
        self.keeper(beats=beats).run(seconds=130)
        log = self.log()
        minutes = [line for line in log.splitlines() if 'following for' in line]
        self.assertIn(len(minutes), (1, 2))
        # (How late a frame is says nothing here: with two made-up hubs on one made-up clock, each
        # hub's packets move the other's time on. The tests with one hub hold the lateness.)
        for word in ('7A00...0041', 'B400...00D6', 'frames a second', 'ms late as usual', 'at the most', 'frames over 50 ms late: ',
                     'beats: ', ' heard, 0 missed', 'the show time found moved 0 times', 'a line is live', '% of one core'):
            self.assertIn(word, minutes[0])
        asked = re.search(r'a test picture was asked for (\d+) times, which took \d+ ms in all', minutes[0])     # what four times a second costs
        self.assertTrue(asked and int(asked[1]) > 60, minutes[0])
        self.assertNotIn("the master's mapper sent", minutes[0])                        # it sent nothing, so nothing is said of it
        self.assertIn(f'told by the master: theme ember (chosen at show time {SHOW - 100:.3f}), brightness 0.80, Time Warp off', log)
        self.assertIn(f'told by the master: theme beads (chosen at show time {SHOW + 40:.3f}), brightness 0.80', log)
        self.assertIn('brightness 0.60', log)                                            # where the dial came to rest
        told = [line for line in log.splitlines() if 'told by the master' in line]
        self.assertLessEqual(len(told), 8)                                               # not a line for every step of the dial
        self.assertIn('coolant 27.0 C; 7A00...0041 fans at 20 %', log.split('following the master')[1])    # the readings' line goes on
        read = re.search(r'read: the coolant (\d+) times and 0 times it did not come, the speeds (\d+) times, 0 of them with a fan left out',
                         minutes[0])
        self.assertTrue(read, minutes[0])
        self.assertTrue(55 <= int(read[1]) <= 62 and 20 <= int(read[2]) <= 26, minutes[0])      # every second, and every fifth from both hubs

    def test_a_frame_a_hub_is_slow_over_is_said_by_itself_and_laid_to_the_hub(self):
        self.doors_made(both=False)
        self.pair_now()
        subject = self.keeper(beats=self.beating(2.5, 70))
        send, slowed = self.a.send, []

        def slow(sent):
            if sent[3:5] == linkhub.WRITE_COLOURS and self.wire.now > 6 and not slowed:
                slowed.append(self.wire.now)
                self.wire.on(0.078)                             # once, the hub takes 78 ms longer over a frame
            send(sent)
        self.a.send = slow
        subject.run(seconds=70)
        said = [line for line in self.log().splitlines() if 'a frame was' in line]
        self.assertEqual(len(said), 1, said)
        self.assertRegex(said[0], r'7A00\.\.\.0041: a frame was 86\.0 ms late: by the stopwatch the hub took 86\.0 ms over it, '
                                  r'and the show time moved [+-]0\.0 ms meanwhile; its packets were answered after \d+\.\d and \d+\.\d ms; '
                                  r'Time Warp off, \d+\.\d s after its last change$')
        minute = next(line for line in self.log().splitlines() if 'following for' in line)
        self.assertIn('86.0 at the most; frames over 50 ms late: 1; beats: ', minute)

    def test_a_move_of_the_show_time_is_told_apart_from_a_slow_hub(self):
        self.doors_made(both=False)                             # one hub: its clock is then the one stopwatch
        self.pair_now()
        move = lambda: setattr(self.masters[0].clock, 'number', self.masters[0].clock.number + 0.078)
        self.keeper(beats=self.beating(2.5, 5), then=[(8.2, move)]).run(seconds=70)       # no beat after it to say otherwise
        said = [line for line in self.log().splitlines() if 'a frame was' in line]
        self.assertEqual(len(said), 1, said)                    # the one frame on its way at that instant
        self.assertRegex(said[0], r'a frame was 8\d\.\d ms late: by the stopwatch the hub took \d\.\d ms over it, '
                                  r'and the show time moved \+78\.0 ms meanwhile')
        minute = next(line for line in self.log().splitlines() if 'following for' in line)
        self.assertIn('frames over 50 ms late: 1; beats: ', minute)

    def test_no_more_than_a_few_late_frames_a_minute_get_a_line_of_their_own(self):
        self.doors_made(both=False)
        self.pair_now()
        subject = self.keeper(beats=self.beating(2.5, 70))
        send = self.a.send

        def slow(sent):
            if sent[3:5] == linkhub.WRITE_COLOURS and 6 < self.wire.now < 9:
                self.wire.on(0.06)                              # three seconds of a hub that is slow over every frame
            send(sent)
        self.a.send = slow
        subject.run(seconds=70)
        said = [line for line in self.log().splitlines() if 'a frame was' in line]
        self.assertEqual(len(said), keeper.LATE_SAID)
        minute = next(line for line in self.log().splitlines() if 'following for' in line)
        self.assertGreater(int(re.search(r'frames over 50 ms late: (\d+)', minute)[1]), 30)     # and every one is counted
        self.assertEqual(self.fans(self.a, A_FANS), {20})

    def test_the_log_counts_the_readings_that_did_not_come(self):
        self.pair_now()
        whole = self.b.speeds
        refuse = lambda: setattr(self.b, 'speeds', bytes((0, 0, 8, 3)))                 # for a moment hub B gives no speeds
        mend = lambda: setattr(self.b, 'speeds', whole)
        self.keeper([(20, None), (25.5, 27.0)], beats=self.beating(2.5, 70), then=[(7.5, refuse), (9.4, mend)]).run(seconds=70)     # its speeds are due at 8 or a little after
        minute = next(line for line in self.log().splitlines() if 'following for' in line)
        read = re.search(r'read: the coolant (\d+) times and (\d+) times it did not come, the speeds (\d+) times, (\d+) of them with a fan left out',
                         minute)
        self.assertTrue(read, minute)
        self.assertIn(int(read[2]), (4, 5, 6, 7))               # the five seconds and a half the coolant was not said
        self.assertGreaterEqual(int(read[4]), 1)
        self.assertEqual(self.fans(self.b, B_FANS), {55})       # neither was long enough to mean anything was wrong
        self.assertNotIn('because a reading is missing', self.log())

    # Pairings that come and go while it runs.

    def test_a_pc_paired_while_the_keeper_runs_follows_without_a_restart(self):
        subject = self.keeper(beats=self.beating(12, 20), then=[(4, self.surely(self.pair_now))])
        subject.run(seconds=20)
        self.assertEqual(len(self.masters), 1)
        self.assertGreater(len(self.a.frames) - self.followed_from(self.a), 300)

    def test_a_new_pairing_takes_a_new_listener_and_a_pc_set_on_its_own_again_stops_following(self):
        self.pair_now()
        again = self.surely(lambda: self.pair_now(beatlink.new_key()))
        alone = self.surely(lambda: role.write('single', self.where))
        subject = self.keeper(beats=self.beating(2.5, 9) + self.beating(22, 40), then=[(9.5, again), (30.5, alone)])
        subject.run(seconds=50)
        self.assertEqual(len(self.masters), 2)
        self.assertNotEqual(self.asked[0][0], self.asked[1][0])                          # the new pairing's key
        self.assertTrue(all(master.stopped for master in self.masters))
        log = self.log()
        self.assertIn('no longer listening for the master: the pairing is a new one', log)
        self.assertIn('no longer listening for the master: this PC is no longer a slave with that pairing', log)
        self.assertEqual(log.count('following the master'), 2)
        # In turn: the still colour, the first master's theme, the still colour (the new master had
        # not said a word yet), the new master's theme, and on its own the still colour again.
        turns = []
        for frame, at in zip(self.a.frames, self.a.drawn):
            still = frame == self.still(self.a)
            if not turns or turns[-1][0] != still:
                turns.append((still, at))
        self.assertEqual([still for still, _ in turns], [True, False, True, False, True])
        self.assertGreaterEqual(turns[3][1], self.masters[1].came[0])                    # not before the new master's first beat
        self.assertGreater(turns[2][1], 9.5)                                             # not before the pairing was a new one
        self.assertGreater(turns[4][1], 30.5)
        self.assertEqual(self.fans(self.b, B_FANS), {55})

    def test_a_listener_that_cannot_be_started_is_said_once_and_tried_again_and_the_fans_are_kept(self):
        self.pair_now()
        tries = []

        def not_yet(key, bind, leader, port, mapper=None):
            tries.append(port)
            if len(tries) < 3:
                raise OSError('the network is not up yet')
            self.masters.append(Master(self.wire))
            return self.masters[-1]
        self.keeper([(3, 35.0)], beats=self.beating(14, 22), hear=not_yet).run(seconds=22)
        self.assertEqual(len(tries), 3)
        self.assertEqual(self.log().count('not listening for the master: the network is not up yet'), 1)
        self.assertEqual(self.fans(self.b, B_FANS), {100})
        self.assertGreater(len(self.a.frames) - self.followed_from(self.a), 100)

    def test_a_key_file_others_may_read_is_refused_said_without_the_key_and_the_keeper_keeps_on(self):
        key_file = pair.leader_key_file(self.where)
        key_file.write_bytes(self.key.hex().encode('ascii') + b'\n')                    # the usual way: with its folder's permissions
        if os.name == 'posix':
            os.chmod(key_file, 0o644)
        pair.peer_file(key_file).write_text(json.dumps({'address': '127.0.0.1'}), encoding='utf-8')
        role.write('slave', self.where)
        self.keeper(beats=self.beating(2.5, 12)).run(seconds=12)
        self.assertEqual(self.masters, [])
        self.assertEqual(self.log().count('not listening for the master: others may read'), 1)
        self.assertNotIn(self.key.hex()[:16], self.log())
        self.assertEqual(self.a.frames[-1], self.still(self.a))
        self.assertEqual(self.fans(self.b, B_FANS), {55})

    def test_the_stop_file_ends_following_and_every_hub_is_handed_back(self):
        self.pair_now()
        subject = self.keeper(beats=self.beating(2.5, 60), then=[(10, lambda: (self.where / 'keeper.stop').write_text('stop'))])
        subject.run()                                           # no end given: only the file stops it
        self.assertLess(self.wire.now, 30)
        self.assertGreater(len(self.a.frames) - self.followed_from(self.a), 100)
        self.assertEqual((self.a.log[-1], self.b.log[-1]), ('hand back', 'hand back'))
        self.assertTrue(self.a.closed and self.b.closed)
        self.assertTrue(self.masters[0].stopped)
        self.assertFalse((self.where / 'keeper.stop').exists())
        self.assertIn('the keeper has stopped', self.log())

    # Time Warp (docs/windows/keeper.md, "Time Warp").

    WARP = dict(EMBER, warp=True, warp_colour=(0, 110, 255), warp_turn=0)
    FROZEN = (linkhub.WARP_FROZEN, linkhub.WARP_MEDIUM, False)
    A_WARPS, B_WARPS = [1, 2, 3, 4], [1, 3, 5, 6, 13, 14, 15, 16]      # the QX and the LX: the fans that can

    def blue(self, door):
        return bytes((0, 110, 255)) * (180 if door is self.a else 184)

    @staticmethod
    def frames_before(door, word, which):
        """How many frames the hub had been sent before the `which`-th packet `word`."""
        frames = seen = 0
        for sent in door.log:
            if sent == 'colours':
                frames += 1
            elif sent == word:
                if seen == which:
                    return frames
                seen += 1
        raise AssertionError(f'no {word!r} number {which} in the log')

    def test_time_warp_puts_every_fan_that_can_into_it_and_never_an_rx_or_the_cooler(self):
        self.pair_now()
        self.keeper(beats=self.beating(2.5, 6) + self.beating(6, 12, self.WARP)).run(seconds=12)
        for door, able in ((self.a, self.A_WARPS), (self.b, self.B_WARPS)):
            self.assertEqual(door.warp_writes[0], dict.fromkeys(able, linkhub.WARP_OUT))      # at the take-over: out, whatever was
            self.assertEqual(door.warp_writes[1], dict.fromkeys(able, self.FROZEN))           # the beat says on, the blades standing still
            self.assertEqual(door.warp_writes[2:], [dict.fromkeys(able, linkhub.WARP_OUT)])   # and out again as the keeper stops
            self.assertEqual((door.warp, door.log[-2:]), ({}, ['apply', 'hand back']))
        self.assertNotIn('DID NOT', self.log())
        self.assertIn('B400...00D6: Time Warp on, the blades standing still, for its fans on 1, 3, 5, 6, 13, 14, 15, 16: the hub took it', self.log())
        self.assertIn('told by the master: theme ember (chosen at show time 27451490.000), brightness 0.80, Time Warp on, colour 0,110,255, '
                      'the blades standing still', self.log())

    def test_the_light_is_still_before_a_fan_goes_in_and_byte_for_byte_the_same_while_it_is(self):
        self.pair_now()
        self.keeper([(8, 35.0)], beats=self.beating(2.5, 6) + self.beating(6, 20, self.WARP)).run(seconds=20)
        for door in (self.a, self.b):
            first = door.frames.index(self.blue(door))
            self.assertEqual(set(door.frames[first:]), {self.blue(door)})                   # every light, the cooler's and the RX's too
            self.assertGreater(len(door.frames) - first, 500)
            self.assertGreater(self.frames_before(door, 'warp', 1), first)                  # the still colour was on them first
            self.assertLessEqual(self.frames_before(door, 'warp', 1), first + 2)            # and they went in at once after it
        self.assertEqual(self.fans(self.a, A_FANS), {50})                                   # the fans' speeds are the keeper's all the while
        self.assertEqual(self.fans(self.b, B_FANS), {100})

    def test_a_turn_of_the_masters_dial_is_one_new_setting_and_no_change_of_light(self):
        self.pair_now()
        beats = self.beating(2.5, 6) + self.beating(6, 9, self.WARP) + self.beating(9, 12, dict(self.WARP, warp_turn=2)) \
            + self.beating(12, 15, dict(self.WARP, warp_turn=-1))
        self.keeper(beats=beats).run(seconds=15)
        wanted = [self.FROZEN, (linkhub.WARP_CLOCKWISE, linkhub.WARP_MEDIUM, False), (linkhub.WARP_COUNTER, linkhub.WARP_SLOW, False)]
        self.assertEqual(self.b.warp_writes[1:4], [dict.fromkeys(self.B_WARPS, setting) for setting in wanted])
        self.assertEqual(len(self.b.warp_writes), 5)                                        # the take-over, those three, and out at the end
        first = self.b.frames.index(self.blue(self.b))
        self.assertEqual(set(self.b.frames[first:]), {self.blue(self.b)})
        self.assertIn('Time Warp on, the blades clockwise medium', self.log())
        self.assertIn('Time Warp on, colour 0,110,255, the blades counterclockwise slow', self.log())

    def test_when_the_beat_says_off_the_fans_come_out_before_the_light_moves_again(self):
        self.pair_now()
        self.keeper(beats=self.beating(2.5, 6) + self.beating(6, 9, self.WARP) + self.beating(9, 14)).run(seconds=14)
        for door, able in ((self.a, self.A_WARPS), (self.b, self.B_WARPS)):
            first = door.frames.index(self.blue(door))
            moved = next(at for at in range(first, len(door.frames)) if door.frames[at] != self.blue(door))
            self.assertEqual(door.warp_writes[2], dict.fromkeys(able, linkhub.WARP_OUT))
            self.assertEqual(self.frames_before(door, 'warp', 2), moved)                    # out, and the very next frame is the theme's
            self.assertGreater(len(set(door.frames[moved:])), 50)
            self.assertEqual(len(door.warp_writes), 3)                                      # nothing left to take out at the end
        self.assertIn('7A00...0041: Time Warp off, for its fans on 1, 2, 3, 4: the hub took it', self.log())

    def test_another_colour_while_it_is_on_is_one_step_of_the_light_and_no_new_setting(self):
        self.pair_now()
        green = dict(self.WARP, warp_colour=(0, 255, 0))
        self.keeper(beats=self.beating(2.5, 6) + self.beating(6, 9, self.WARP) + self.beating(9, 12, green)).run(seconds=12)
        first = self.b.frames.index(self.blue(self.b))
        self.assertEqual(sorted(set(self.b.frames[first:])), sorted({self.blue(self.b), bytes((0, 255, 0)) * 184}))
        self.assertEqual(len(self.b.warp_writes), 3)                                        # in once; the colour is the light's alone

    # Time Warp on the theme's picture (docs/windows/keeper.md, "Time Warp on the theme's picture").

    PICTURE = dict(EMBER, brightness=1.0, warp_picture=SHOW + 5.9)      # taken a moment before its first beat here
    A_HELD = ((0, 34), (34, 34), (68, 34), (102, 34))                   # hub A's four QX; its cooler and cap come after
    B_HELD = ((0, 34), (42, 18), (68, 18), (86, 18), (112, 18), (130, 18), (148, 18), (166, 18))    # hub B's QX and seven LX, three RX between

    @staticmethod
    def cut(frame, runs):
        """(the lights of `runs` in a frame, all its other lights)."""
        held = b''.join(frame[3 * first:3 * (first + lights)] for first, lights in runs)
        rest, at = b'', 0
        for first, lights in runs:
            rest, at = rest + frame[3 * at:3 * first], first + lights
        return held, rest + frame[3 * at:]

    def picture_of(self, door, settings, made_up):
        runs = self.A_HELD if door is self.a else self.B_HELD
        return b''.join(colours for _, colours in follow.still(settings, 180 if door is self.a else 184, follow.plain, runs, made_up))

    def test_where_a_hubs_time_warp_fans_are_in_its_row(self):
        row_b = [('B400-1', 34, 'qx'), ('B400-2', 8, 'rx'), ('B400-3', 18, 'lx')]
        self.assertEqual(keeper.held_runs(row_b, [1, 3], 60), ((0, 34), (42, 18)))
        self.assertEqual(keeper.held_runs(row_b, [1, 3], 61), ())           # the row does not add up to the hub's lights
        self.assertEqual(keeper.held_runs(row_b, [1, 3, 5], 60), ())        # a fan Time Warp takes is not in the row
        self.assertEqual(keeper.held_runs(None, [1, 3], 60), ())            # the row is not known
        self.assertEqual(keeper.held_runs(row_b[1:2], [], 8), ())           # no fan that can
        self.assertEqual(keeper.held_runs([('7A00-13', 20, 'titan'), ('7A00-14', 24, 'cap')], [], 44), ())

    def test_the_themes_picture_holds_every_fan_that_can_on_it_and_every_other_light_goes_on(self):
        self.pair_now()
        self.keeper(beats=self.beating(2.5, 6) + self.beating(6, 14, self.PICTURE)).run(seconds=14)
        for door, able, runs in ((self.a, self.A_WARPS, self.A_HELD), (self.b, self.B_WARPS, self.B_HELD)):
            self.assertEqual(door.warp_writes[1], dict.fromkeys(able, self.FROZEN))           # the same fans as for a colour
            self.assertEqual(door.warp_writes[2:], [dict.fromkeys(able, linkhub.WARP_OUT)])   # and out as the keeper stops
            went_in = self.frames_before(door, 'warp', 1)
            plain, made_up = self.picture_of(door, self.PICTURE, False), self.picture_of(door, self.PICTURE, True)
            self.assertNotEqual(plain, made_up)
            self.assertEqual(self.cut(door.frames[went_in - 1], runs)[0], plain)              # this PC's own picture of that show time was on them first
            held = [self.cut(frame, runs) for frame in door.frames[went_in:]]
            self.assertGreater(len(held), 300)
            self.assertEqual({fans for fans, _ in held}, {made_up})                           # then made up once, and byte for byte the same
            self.assertGreater(len({rest for _, rest in held}), 100)                          # the RX, the cooler and its cap go on with the theme
            live = follow.picture(dict(self.PICTURE, warp_picture=None), None, SHOW + door.drawn[-1], len(door.frames[-1]) // 3)
            self.assertEqual(self.cut(door.frames[-1], runs)[1], self.cut(live, runs)[1])
        self.assertNotIn('DID NOT', self.log())
        self.assertIn("Time Warp on the theme's picture of show time 27451595.900, the blades standing still", self.log())

    def test_when_the_picture_is_let_go_the_fans_come_out_before_their_light_moves_again(self):
        self.pair_now()
        self.keeper(beats=self.beating(2.5, 6) + self.beating(6, 9, self.PICTURE) + self.beating(9, 14)).run(seconds=14)
        for door, able, runs in ((self.a, self.A_WARPS, self.A_HELD), (self.b, self.B_WARPS, self.B_HELD)):
            made_up = self.picture_of(door, self.PICTURE, True)
            went_in = self.frames_before(door, 'warp', 1)
            moved = next(at for at in range(went_in, len(door.frames)) if self.cut(door.frames[at], runs)[0] != made_up)
            self.assertEqual(door.warp_writes[2], dict.fromkeys(able, linkhub.WARP_OUT))
            self.assertEqual(self.frames_before(door, 'warp', 2), moved)                    # out, and the very next frame is the moving theme's
            self.assertGreater(len({self.cut(frame, runs)[0] for frame in door.frames[moved:]}), 50)
            self.assertEqual(len(door.warp_writes), 3)

    def test_from_a_colour_to_the_picture_and_back_is_a_step_of_the_light_and_no_new_setting(self):
        self.pair_now()
        beats = self.beating(2.5, 6) + self.beating(6, 9, self.WARP) + self.beating(9, 12, dict(self.PICTURE, warp_picture=SHOW + 8.9)) \
            + self.beating(12, 15, self.WARP)
        self.keeper(beats=beats).run(seconds=15)
        made_up = self.picture_of(self.b, dict(self.PICTURE, warp_picture=SHOW + 8.9), True)
        first = self.b.frames.index(self.blue(self.b))
        fans = [self.cut(frame, self.B_HELD)[0] for frame in self.b.frames[first:]]
        blue = self.cut(self.blue(self.b), self.B_HELD)[0]
        self.assertEqual(set(fans), {blue, made_up})                                        # never the moving theme, never the picture before its make-up
        steps = [at for at in range(1, len(fans)) if fans[at] != fans[at - 1]]
        self.assertEqual(len(steps), 2)                                                     # into the picture, and back into the colour
        self.assertEqual(len(self.b.warp_writes), 3)                                        # in once, out at the end: the fans never left Time Warp

    def test_the_masters_dial_turns_the_blades_of_fans_held_on_the_picture_too(self):
        self.pair_now()
        beats = self.beating(2.5, 6) + self.beating(6, 9, self.PICTURE) + self.beating(9, 12, dict(self.PICTURE, warp_turn=-3))
        self.keeper(beats=beats).run(seconds=12)
        wanted = [self.FROZEN, (linkhub.WARP_COUNTER, linkhub.WARP_FAST, False)]
        self.assertEqual(self.b.warp_writes[1:3], [dict.fromkeys(self.B_WARPS, setting) for setting in wanted])
        went_in = self.frames_before(self.b, 'warp', 1)
        self.assertEqual({self.cut(frame, self.B_HELD)[0] for frame in self.b.frames[went_in:]}, {self.picture_of(self.b, self.PICTURE, True)})
        self.assertIn("Time Warp on the theme's picture of show time 27451595.900, the blades counterclockwise fast", self.log())

    def test_a_hub_whose_row_is_not_known_holds_no_picture_and_goes_on_with_the_theme(self):
        self.pair_now()
        with mock.patch.object(keeper, 'held_runs', lambda row, warps, lights: ()):
            self.keeper(beats=self.beating(2.5, 6) + self.beating(6, 12, self.PICTURE)).run(seconds=12)
        for door in (self.a, self.b):
            self.assertEqual(len(door.warp_writes), 1)                                      # the take-over's, and never in
            self.assertGreater(len(set(door.frames[self.followed_from(door):])), 500)

    def test_a_master_on_older_code_says_no_picture_and_nothing_is_held(self):
        self.pair_now()
        self.keeper(beats=self.beating(2.5, 12)).run(seconds=12)       # its settings have no `warp_picture` at all
        self.assertEqual(len(self.b.warp_writes), 1)

    def test_when_it_stops_following_every_fan_comes_out_before_the_still_colour(self):
        self.pair_now()
        alone = self.surely(lambda: role.write('single', self.where))
        self.keeper(beats=self.beating(2.5, 6) + self.beating(6, 30, self.WARP), then=[(9.5, alone)]).run(seconds=22)
        for door in (self.a, self.b):
            first = door.frames.index(self.blue(door))
            back = next(at for at in range(first, len(door.frames)) if door.frames[at] == self.still(door))
            self.assertEqual(set(door.frames[first:back]), {self.blue(door)})
            self.assertEqual(self.frames_before(door, 'warp', 2), back)                     # out, then the still colour
            self.assertEqual((door.warp, len(door.warp_writes)), ({}, 3))
        self.assertIn('Time Warp off as it stops following: the hub took it', self.log())

    def test_the_beat_stopping_leaves_them_in_it_and_the_stop_file_takes_them_out(self):
        self.pair_now()
        stop = lambda: (self.where / 'keeper.stop').write_text('stop')
        self.keeper(beats=self.beating(2.5, 6) + self.beating(6, 8, self.WARP), then=[(20, stop)]).run()
        first = self.b.frames.index(self.blue(self.b))
        self.assertEqual(set(self.b.frames[first:]), {self.blue(self.b)})                   # twelve seconds without a beat, and still held
        self.assertGreater(self.frames_before(self.b, 'warp', 2), first + 500)              # taken out only as the keeper stopped
        self.assertEqual((self.b.warp, self.b.log[-2:], self.b.mode), ({}, ['apply', 'hand back'], 'hardware'))

    def test_time_warp_on_as_the_first_thing_it_is_told(self):
        self.pair_now()
        self.keeper(beats=self.beating(2.5, 8, self.WARP)).run(seconds=8)
        self.assertEqual(self.a.warp_writes[1], dict.fromkeys(self.A_WARPS, self.FROZEN))
        first = self.a.frames.index(self.blue(self.a))
        self.assertEqual(set(self.a.frames[:first]), {self.still(self.a)})
        self.assertEqual(set(self.a.frames[first:]), {self.blue(self.a)})

    def test_a_hub_that_will_not_take_it_is_asked_once_and_the_lights_and_the_fans_go_on(self):
        self.pair_now()
        refuse = lambda: setattr(self.b, 'refuse_apply', 10 ** 6)
        beats = self.beating(2.5, 6) + self.beating(6, 12, self.WARP) + self.beating(12, 16, dict(self.WARP, warp_turn=1))
        self.keeper([(8, 35.0)], beats=beats, then=[(5, refuse)]).run(seconds=16)
        asked = [write for write in self.b.warp_writes[1:] if write[1] != linkhub.WARP_OUT]
        self.assertEqual(asked, [dict.fromkeys(self.B_WARPS, self.FROZEN),                  # once for each setting wanted, not once a frame
                                 dict.fromkeys(self.B_WARPS, (linkhub.WARP_CLOCKWISE, linkhub.WARP_SLOW, False))])
        self.assertEqual(self.log().count('B400...00D6: Time Warp on, the blades standing still, for its fans on 1, 3, 5, 6, 13, 14, 15, 16: '
                                          'THE HUB DID NOT TAKE IT (open status 0, write status 0, apply status 3)'), 1)
        self.assertEqual(self.b.log.count('take over'), 1)                                  # no hub was handed back for it
        self.assertEqual(self.b.frames[-1], self.blue(self.b))
        self.assertEqual(self.fans(self.b, B_FANS), {100})
        self.assertEqual(self.a.warp, {})
        self.assertEqual(self.a.warp_writes[1], dict.fromkeys(self.A_WARPS, self.FROZEN))   # the other hub took it as ever

    def test_at_the_take_over_a_fan_a_dead_program_left_in_it_is_taken_out_on_any_pc(self):
        self.b.warp = {1: self.FROZEN, 5: self.FROZEN}          # as a program that was killed would leave them
        self.keeper().run(seconds=4)                            # a PC on its own
        self.assertEqual(self.b.warp, {})
        self.assertEqual(self.b.warp_writes, [dict.fromkeys(self.B_WARPS, linkhub.WARP_OUT)])       # that once, and Time Warp never again
        self.assertEqual(self.a.warp_writes, [dict.fromkeys(self.A_WARPS, linkhub.WARP_OUT)])
        self.assertNotIn('Time Warp', self.log())               # taken, so nothing to say

    # What is plugged in, and the map's test pictures (docs/windows/keeper.md, "The map's test pictures").

    # (the cooler's screen cap is a device of its own with its own 24 lights: kinds.apart)
    A_ROW = [('7A00-1', 34, 'qx'), ('7A00-2', 34, 'qx'), ('7A00-3', 34, 'qx'), ('7A00-4', 34, 'qx'), ('7A00-13', 20, 'titan'), ('7A00-14', 24, 'cap')]
    B_ROW = [('B400-1', 34, 'qx'), ('B400-2', 8, 'rx'), ('B400-3', 18, 'lx'), ('B400-4', 8, 'rx'), ('B400-5', 18, 'lx'),
             ('B400-6', 18, 'lx'), ('B400-7', 8, 'rx'), ('B400-13', 18, 'lx'), ('B400-14', 18, 'lx'), ('B400-15', 18, 'lx'),
             ('B400-16', 18, 'lx')]
    WALL = 1_800_000_000.0          # a wall clock that moves with the made-up hubs' own

    def wall(self):
        return self.WALL + self.wire.now

    @staticmethod
    def surely(act):
        """`act`, a change to a file the keeper may be reading at that very instant. Windows
        will not replace or delete a file another thread has open, so it is tried again. (With
        a made-up clock the keeper reads the order hundreds of times a real second; a real
        keeper reads it once.)"""
        def doing():
            for _ in range(500):
                try:
                    return act()
                except PermissionError:
                    time.sleep(0.001)
            return act()
        return doing

    def order_for(self, what, device=None, minutes=10):
        return self.surely(lambda: machine.start_test(what, device, minutes=minutes, folder=self.where, wall=self.wall))

    def order_off(self):
        return self.surely(lambda: machine.end_test(self.where))

    def pictured(self, door, what='all', device=None, sits=()):
        """The test picture a hub is to show, as machine.py makes it. `sits`: what
        the map says of the devices a split shows (machine.sits); none has a place when
        it is not given."""
        order = {'picture': what, 'device': device, 'colour': (255, 255, 255), 'until': 0.0, 'sits': sits}
        return machine.picture(order, self.A_ROW if door is self.a else self.B_ROW, [name for name, _, _ in self.A_ROW + self.B_ROW])

    # The split picture (docs/windows/keeper.md, "The split picture").

    TAIL, DARK = bytes((0, 110, 0)), bytes(3)                               # machine.SPLIT_TAIL, and every other light
    WHITE_START = bytes((255, 255, 255))                                    # machine.SPLIT_START: the light at the bottom, at full

    @classmethod
    def spell(cls, letters):
        return b''.join({'W': cls.WHITE_START, 'g': cls.TAIL, '.': cls.DARK}[letter] for letter in letters.replace(' ', ''))

    @classmethod
    def split_ring(cls, count, mark=180):
        """The outer ring of a device that has no place yet, in the split picture: counted from
        the top, the light at the mark white, the two or more before it green (its tail), the
        rest dark.
        The mark is straight down for a fan and for the cooler's cap; the cooler's own white
        light is the first one past half way up its side, 108 degrees on its ring of 20, so
        that white and green meet there (kinds.mark). (A device with a place is lit by where
        its entry says its lights are: machine.split_colour.)"""
        tail, head = max(2, count // 6), count * mark // 360
        return cls.spell('.' * (head - tail) + 'g' * tail + 'W' + '.' * (count - head - 1))

    @classmethod
    def split_qx(cls):
        """A QX that has no place yet, in the split picture: lit as one screwed on upright
        with its lit face seen, its first light at half past four on its own face, and its
        back ring counted the other way round (kinds.ring_turns: the back rings mirror the
        front ones, seen on a real QX). The white light and its tail
        are at the same place on both outer rings; the two hub rings are dark."""
        return cls.spell('gW.........g ..Wgg....... ...... ....')

    def test_the_split_picture_puts_every_device_in_two_halves_ring_by_ring_as_its_kind_has_them(self):
        self.pair_now()
        subject = self.keeper([(8, 35.0)], beats=self.beating(2.5, 20),
                              then=[(6.5, self.order_for('split')), (13.5, self.order_off())], wall=self.wall)
        subject.run(seconds=20)
        ring = self.split_ring
        qx = self.split_qx()
        lx = ring(12) + bytes(3 * 6)                            # its outer ring, and its inner one dark
        rx = ring(8)
        titan = ring(20, 108) + ring(24)                        # the cooler's 20 (green and white meeting half way up its side), and its cap's 24
        self.assertEqual(self.pictured(self.a, 'split'), qx * 4 + titan)
        self.assertEqual(self.pictured(self.b, 'split'), qx + rx + lx + rx + lx + lx + rx + lx * 4)
        for door in (self.a, self.b):
            kinds_of = lambda frame: 'still' if frame == self.still(door) else 'split' if frame == self.pictured(door, 'split') else 'master'
            self.assertEqual(self.turns(door.frames, kinds_of), ['still', 'master', 'split', 'master'])
            self.assertGreater(door.frames.count(self.pictured(door, 'split')), 150)       # held still, at the hub's own pace
        self.assertEqual(self.fans(self.a, A_FANS), {50})       # the fans and the pump as always
        self.assertEqual(self.fans(self.b, B_FANS), {100})
        self.assertTrue(all(write[13] == 70 for write in self.a.speed_writes))
        self.assertIn('a test picture stands: split, until ', self.log())
        self.assertIn('the test picture has ended: back to what was shown', self.log())

    def test_split_for_one_device_leaves_every_other_dark_on_both_hubs(self):
        self.keeper(then=[(3.5, self.order_for('split', 'B400-3')), (8.5, self.order_off())], wall=self.wall).run(seconds=12)
        one = bytes(3 * (34 + 8)) + (self.split_ring(12) + bytes(3 * 6)) + bytes(3 * (184 - 34 - 8 - 18))
        self.assertEqual(self.pictured(self.b, 'split', 'B400-3'), one)
        kinds_b = lambda frame: 'still' if frame == self.still(self.b) else 'one' if frame == one else 'other'
        kinds_a = lambda frame: 'still' if frame == self.still(self.a) else 'dark' if frame == bytes(540) else 'other'
        self.assertEqual(self.turns(self.b.frames, kinds_b), ['still', 'one', 'still'])
        self.assertEqual(self.turns(self.a.frames, kinds_a), ['still', 'dark', 'still'])
        self.assertIn('a test picture stands: split B400-3, until ', self.log())

    def test_the_row_says_each_devices_kind_so_a_device_is_cut_into_the_rings_its_hub_says(self):
        rows = []
        made = machine.picture
        with mock.patch.object(machine, 'picture', side_effect=lambda order, row, everyone: rows.append(list(row)) or made(order, row, everyone)):
            self.keeper(then=[(3.5, self.order_for('split'))], wall=self.wall).run(seconds=7)
        self.assertIn(self.A_ROW, rows)                         # (name, lights, kind) for every lit device, in the hub's order
        self.assertIn(self.B_ROW, rows)
        # where a count of lights could be two kinds' the kind decides: the same 18 lights as one ring, were it no LX
        other = machine.picture({'picture': 'split', 'device': None, 'colour': (255, 255, 255), 'until': 0.0}, [('B400-3', 18, 'other')], ['B400-3'])
        self.assertEqual(other, self.split_ring(18))

    def test_fans_in_time_warp_are_taken_out_for_the_split_picture_too(self):
        self.pair_now()
        subject = self.keeper(beats=self.beating(2.5, 5) + self.beating(5, 22, self.WARP),
                              then=[(9.5, self.order_for('split')), (14.5, self.order_off())], wall=self.wall)
        subject.run(seconds=22)
        out, into = dict.fromkeys(self.B_WARPS, linkhub.WARP_OUT), dict.fromkeys(self.B_WARPS, self.FROZEN)
        self.assertEqual(self.b.warp_writes, [out, into, out, into, out])
        first = self.b.frames.index(self.pictured(self.b, 'split'))
        self.assertEqual(self.frames_before(self.b, 'warp', 2), first)       # out, and then the split's first frame

    # The master's mapper reaches a slave (docs/windows/keeper.md, "The master's mapper reaches a slave").

    def test_the_listener_is_handed_the_keepers_one_mapper_and_it_knows_every_device_found(self):
        self.pair_now()
        again = self.surely(lambda: self.pair_now(beatlink.new_key()))
        subject = self.keeper(beats=self.beating(2.5, 6), then=[(6.5, again)])
        subject.run(seconds=14)
        self.assertEqual(len(self.masters), 2)                  # a new pairing, a new listener ...
        mapper = self.masters[0].mapper
        self.assertIsInstance(mapper, machine.Mapper)
        self.assertIs(self.masters[1].mapper, mapper)           # ... and the same mapper: one for the keeper's life
        self.assertIs(subject.mapper, mapper)
        told = mapper.report()
        self.assertEqual(len(told['devices']), 18)              # every device of both hubs, in the hubs' order, as found.json has them
        self.assertEqual(told['devices'][:5], ['7A00-1 qx 34', '7A00-2 qx 34', '7A00-3 qx 34', '7A00-4 qx 34', '7A00-13 titan 20'])
        self.assertEqual(told['devices'][5:9], ['7A00-14 cap 24', '7A00-25 other 0', 'B400-1 qx 34', 'B400-2 rx 8'])
        self.assertEqual(told['devices'][-1], 'B400-16 lx 18')
        self.assertEqual((told['case'], told['test'], told['test_device']), ('', '', ''))
        found = json.loads((self.where / 'found.json').read_text(encoding='utf-8'))
        self.assertEqual(told['devices'], [f"{device['name']} {device['kind']} {device['lights']}" for hub in found['hubs'] for device in hub['devices']])

    def test_a_pc_on_its_own_makes_the_mapper_too_but_no_master_can_reach_it(self):
        subject = self.keeper()
        subject.run(seconds=3)
        self.assertEqual(self.masters, [])                      # no listener: nothing is handed anything
        self.assertEqual(len(subject.mapper.report()['devices']), 18)

    def test_what_the_master_orders_through_the_mapper_shows_at_once_and_an_entry_is_written_as_if_typed_here(self):
        machine.set_case('7000d', self.where)
        self.pair_now()
        at = {}

        def says(what, *line):
            def doing():
                at[what] = self.wire.now
                self.masters[0].mapper.take(beat.from_leader(line[0]))      # as the listener hands on a message the line believed
            return self.surely(doing)
        subject = self.keeper([(8, 35.0)], beats=self.beating(2.5, 20), wall=self.wall,
                              then=[(6.4, says('test', beat.test('split', 'B400-3', 5))),
                                    (9.4, says('entry', beat.entry('B400-3', 'front-2', 'out', 90, 'outer'))),
                                    (13.4, says('off', beat.test('off')))])
        subject.run(seconds=20)
        one = self.pictured(self.b, 'split', 'B400-3')
        # Once it has an entry the picture is drawn from it: a quarter turned, and in the front
        # its lights run against the clock for someone with the glass on their right.
        turned = self.pictured(self.b, 'split', 'B400-3', sits=(('B400-3', 90, -1),))
        self.assertNotEqual(one, turned)
        self.assertEqual(machine.sits('B400-3', self.where), (('B400-3', 90, -1),))
        kinds_b = lambda frame: 'still' if frame == self.still(self.b) else 'one' if frame == one else 'turned' if frame == turned else 'master'
        kinds_a = lambda frame: 'still' if frame == self.still(self.a) else 'dark' if frame == bytes(540) else 'master'
        # the device alone, half lit; then, the entry written, the same picture turned as the entry says
        self.assertEqual(self.turns(self.b.frames, kinds_b), ['still', 'master', 'one', 'turned', 'master'])
        self.assertEqual(self.turns(self.a.frames, kinds_a), ['still', 'master', 'dark', 'master'])    # and the other hub dark
        shown = next(drawn for frame, drawn in zip(self.b.frames, self.b.drawn) if frame == turned)
        self.assertGreater(shown, at['entry'])
        # (How soon it shows is measured by a real clock, in the test with a real master below:
        # this made-up clock runs some sixty times faster than a real one, and the keeper's
        # main thread waits its turn among the hubs' threads by real time.)
        first = self.b.drawn[self.b.frames.index(one)]
        self.assertGreater(first, at['test'])
        back = next(drawn for frame, drawn in zip(self.b.frames, self.b.drawn) if drawn > at['off'] and frame not in (one, turned))
        self.assertLess(back - at['off'], 4.0)
        self.assertEqual(machine.read(self.where)['devices'], {'B400-3': {'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer'}})
        told = subject.mapper.report()
        self.assertEqual(len(told['devices']), 18)
        self.assertIn('B400-3 lx 18 front-2 out 90 outer', told['devices'])
        self.assertEqual(subject.mapper.refused, 0)
        self.assertIn('a test picture stands: split B400-3, until ', self.log())
        self.assertEqual(self.fans(self.b, B_FANS), {100})      # the fans and the pump as always
        self.assertTrue(all(write[13] == 70 for write in self.a.speed_writes))

    def test_while_it_follows_the_order_is_asked_for_four_times_a_second_and_once_a_second_before(self):
        self.pair_now()
        asked, order = [], machine.order

        def counted(folder=None, wall=time.time):
            asked.append(self.wire.now)
            return order(folder, wall)
        with mock.patch.object(machine, 'order', counted):
            self.keeper(beats=self.beating(10.5, 22)).run(seconds=22)
        before = [when for when in asked if 2 <= when < 10]
        while_following = [when for when in asked if 12 <= when < 20]
        self.assertEqual(len(before), 8)                        # eight seconds with the still colour: once a second
        # More often while following: every time the main thread looks. How often that is by a
        # real clock (four times a second) is counted in the test with a real master below; with
        # this made-up clock the main thread gets its turn less often than a real one does.
        self.assertGreater(len(while_following), len(before))
        gaps = [later - sooner for sooner, later in zip(while_following, while_following[1:])]
        self.assertGreaterEqual(min(gaps), 0.25 - 1e-9)         # and never more often than four times a second

    def test_a_real_master_orders_a_test_and_an_entry_over_a_real_line_through_the_keepers_mapper(self):
        machine.set_case('7000d', self.where)
        self.pair_now()
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as free:
            free.bind(('127.0.0.1', 0))
            port = free.getsockname()[1]
        caller = beatlink.Caller(self.key, '127.0.0.1', None, port, every=0.05, pause=0.05)
        beads = {'theme': 'beads', 'theme_at': caller.show.now() - 30.0, 'brightness': 0.7, 'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0}
        caller.settings = lambda: beads
        subject = keeper.Keeper(find=lambda: dict.fromkeys(self.doors), open_door=lambda serial, write=True: self.doors[serial],
                                where=self.where, listen=0, sleep=lambda seconds: time.sleep(min(seconds, 0.05)), port=port, look_every=0.2)
        said = {}

        def until(what, seconds):
            end = time.monotonic() + seconds
            while not what() and time.monotonic() < end:
                time.sleep(0.02)
            return what()

        self.a.slow = self.b.slow = 0.004                       # a hub that takes a frame in 8 ms, as the real ones do: the threads
        one, shown, send = self.pictured(self.b, 'split', 'B400-3'), [], self.b.send      # then wait on their hubs, not on each other

        def timed(sent):                                        # the real time each frame of hub B's went out at
            send(sent)
            if self.b.log[-1] == 'more colours' and self.b.frames and self.b.frames[-1] == one and not shown:
                shown.append(time.monotonic())
        self.b.send = timed
        asked, order = [], machine.order

        keepers = threading.current_thread()                    # the keeper's main thread is this one: it runs here

        def counted(folder=None, wall=time.time):               # and each time the keeper asks whether a test stands
            if threading.current_thread() is keepers:           # (the mapper asks too, on the line's thread, for its answer)
                asked.append(time.monotonic())
            return order(folder, wall)

        def master():                                           # what the master's mapper sends when a device is chosen, and placed
            said['live'] = until(lambda: caller.numbers()['live'], 4.0)
            time.sleep(0.6)
            said['ordered'] = time.monotonic()
            said['test'] = caller.order('test', 'split', 'B400-3', 5)
            time.sleep(0.9)
            said['entry'] = caller.order('entry', 'B400-3', 'front-2', 'out', 90, 'outer')
            until(lambda: caller.numbers()['orders'] >= 2, 2.0)
            time.sleep(0.3)                                     # nothing comes back for them: time for the second to be done there
            said['thrown'] = caller.numbers()['thrown']
        ordering = threading.Thread(target=master)
        with caller, mock.patch.object(machine, 'order', counted):
            ordering.start()
            subject.run(seconds=5)
            ordering.join()
        self.assertEqual((said['live'], said['test'], said['entry']), (True, 'ok', 'ok'))
        self.assertGreater(self.b.frames.count(one), 20)        # the hub shows that picture
        # ... within the half second by a real clock: the beat it rides behind (a twentieth of a
        # second here, a quarter from the real master), and the keeper's look four times a second
        self.assertLess(shown[0] - said['ordered'], 0.5)
        in_two_seconds = [when for when in asked if said['ordered'] <= when < said['ordered'] + 2.0]
        # Four times a second while it follows, by a real clock: eight in two seconds, and at the
        # least five when this PC is busy with other things (seen: 5 and 6 in two of forty runs).
        # Once a second would be two.
        self.assertIn(len(in_two_seconds), (5, 6, 7, 8, 9))
        self.assertGreater(self.a.frames.count(bytes(540)), 20)
        self.assertEqual(machine.read(self.where)['devices'], {'B400-3': {'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer'}})
        self.assertEqual(said['thrown'], 0)                     # the keeper answered neither order, nor any beat: not a byte went back
        told = subject.mapper.report()                          # its map, as this PC's own programs read it, has every device
        self.assertEqual(len(told['devices']), 18)
        self.assertIn('B400-3 lx 18 front-2 out 90 outer', told['devices'])
        self.assertIn('7A00-13 titan 20', told['devices'])
        self.assertIn('7A00-14 cap 24', told['devices'])
        self.assertEqual((told['case'], told['test'], told['test_device']), ('7000d', 'split', 'B400-3'))
        self.assertEqual(subject.mapper.refused, 0)
        self.assertIn('a test picture stands: split B400-3, until ', self.log())
        for door in (self.a, self.b):
            self.assertEqual(door.mode, 'hardware')

    def test_a_real_master_holds_the_themes_picture_over_a_real_line(self):
        """The whole way from what the master's engine says it plays to this PC's hubs: the
        hold's message on a real sealed line, the listener's settings, the keeper."""
        self.pair_now()
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as free:
            free.bind(('127.0.0.1', 0))
            port = free.getsockname()[1]
        caller = beatlink.Caller(self.key, '127.0.0.1', None, port, every=0.05, pause=0.05, fans_wait=0.2, hold_every=0.2)
        show = caller.show
        playing = [('ember', time.monotonic() - 30.0, 1.0, None, 0, None)]      # telemetry.playing, as engine.run sets it
        caller.settings = lambda: leading.settings_of(playing[0], show)
        subject = keeper.Keeper(find=lambda: dict.fromkeys(self.doors), open_door=lambda serial, write=True: self.doors[serial],
                                where=self.where, listen=0, sleep=lambda seconds: time.sleep(min(seconds, 0.05)), port=port, look_every=0.2)
        self.a.slow = self.b.slow = 0.004
        said = {}

        def until(what, seconds):
            end = time.monotonic() + seconds
            while not what() and time.monotonic() < end:
                time.sleep(0.02)
            return what()

        def master():
            said['live'] = until(lambda: caller.numbers()['live'], 4.0)
            time.sleep(0.8)
            taken = time.monotonic()                            # the owner presses the page's theme key
            said['taken'] = show.now(taken)
            playing[0] = ('ember', playing[0][1], 1.0, ('theme', 1), 0, taken)
            said['in'] = until(lambda: len(self.b.warp_writes) >= 2, 2.0)
            said['frames in'] = len(self.b.frames)
            time.sleep(1.0)
            said['frames held'] = len(self.b.frames)
            playing[0] = ('ember', playing[0][1], 1.0, None, 0, None)      # and Off
            said['out'] = until(lambda: len(self.b.warp_writes) >= 3, 2.0)
            time.sleep(0.3)
            said['numbers'] = caller.numbers()
        pressing = threading.Thread(target=master)
        with caller:
            pressing.start()
            subject.run(seconds=5)
            pressing.join()
        self.assertEqual((said['live'], said['in'], said['out']), (True, True, True))
        self.assertEqual(self.b.warp_writes[1:3], [dict.fromkeys(self.B_WARPS, self.FROZEN), dict.fromkeys(self.B_WARPS, linkhub.WARP_OUT)])
        settings = dict(leading.settings_of(('ember', 0.0, 1.0, ('theme', 1), 0, 0.0), show), warp_picture=said['taken'])
        held = {self.cut(frame, self.B_HELD)[0] for frame in self.b.frames[said['frames in'] + 2:said['frames held']]}
        self.assertEqual(held, {self.picture_of(self.b, settings, True)})      # its own picture of the very frame the master took, made up
        self.assertGreater(said['frames held'] - said['frames in'], 50)
        self.assertGreater(len({self.cut(frame, self.B_HELD)[1] for frame in self.b.frames[said['frames in']:said['frames held']]}), 50)
        self.assertEqual((said['numbers']['thrown'], said['numbers']['hold_refused'], said['numbers']['lines']), (0, 0, 1))
        self.assertIn("Time Warp on the theme's picture of show time", self.log())

    @staticmethod
    def turns(frames, kinds_of):
        """The kinds of frame a hub was sent, in turn, each kind once for as long as it lasted."""
        seen = []
        for frame in frames:
            kind = kinds_of(frame)
            if not seen or seen[-1] != kind:
                seen.append(kind)
        return seen

    def test_what_it_found_is_written_down_at_every_take_over(self):
        self.keeper().run(seconds=3)
        text = (self.where / 'found.json').read_text(encoding='utf-8')
        found = json.loads(text)
        self.assertEqual([hub['hub'] for hub in found['hubs']], ['7A00', 'B400'])
        a = {device['name']: (device['kind'], device['lights']) for device in found['hubs'][0]['devices']}
        b = {device['name']: (device['kind'], device['lights']) for device in found['hubs'][1]['devices']}
        self.assertEqual(a, {'7A00-1': ('qx', 34), '7A00-2': ('qx', 34), '7A00-3': ('qx', 34), '7A00-4': ('qx', 34),
                             '7A00-13': ('titan', 20),          # the cooler, with its own 20 lights
                             '7A00-14': ('cap', 24),            # its screen cap, given the 24 the hub counts with the cooler's
                             '7A00-25': ('other', 0)})          # the power supply
        self.assertEqual(b, {'B400-1': ('qx', 34), 'B400-2': ('rx', 8), 'B400-3': ('lx', 18), 'B400-4': ('rx', 8), 'B400-5': ('lx', 18),
                             'B400-6': ('lx', 18), 'B400-7': ('rx', 8), 'B400-13': ('lx', 18), 'B400-14': ('lx', 18),
                             'B400-15': ('lx', 18), 'B400-16': ('lx', 18)})
        cooler = next(device for device in found['hubs'][0]['devices'] if device['name'] == '7A00-13')
        self.assertEqual((cooler['the hub says'], cooler["the hub's number for it"], cooler['model']), ('iCUE LINK TITAN 360', 17, 2))
        self.assertNotIn(SERIAL_A[4:], text)                    # four letters of a hub and no more of its serial
        self.assertNotIn('MADEUP', text)                        # nor any device's own
        self.assertIn('found: 7A00-1 qx 34, 7A00-2 qx 34', self.log())
        self.assertIn('7A00-13 titan 20, 7A00-14 cap 24, 7A00-25 other 0; B400-1 qx 34, B400-2 rx 8', self.log())

    def test_a_test_picture_stands_in_place_of_the_still_colour_until_test_off(self):
        self.keeper([(5, 35.0)], then=[(3.5, self.order_for('all')), (9.5, self.order_off())],
                    wall=self.wall).run(seconds=14)             # a PC on its own
        for door in (self.a, self.b):
            kinds_of = lambda frame: 'still' if frame == self.still(door) else 'test' if frame == self.pictured(door) else 'other'
            self.assertEqual(self.turns(door.frames, kinds_of), ['still', 'test', 'still'])
            self.assertIn(door.frames.count(self.pictured(door)), (6, 7, 8))        # once a second, as the still colour is, and a second more
        self.assertEqual(self.pictured(self.b)[:9], bytes((255, 255, 255, 0x60, 0x60, 0x60)) + self.pictured(self.b)[6:9])
        self.assertIn('a test picture stands: all, until ', self.log())
        self.assertIn('the test picture has ended: back to what was shown', self.log())
        self.assertEqual(self.fans(self.b, B_FANS), {100})      # the fans were kept all the while

    def test_a_test_ends_by_itself_when_its_time_is_up_and_one_lights_one_device(self):
        self.keeper(then=[(3.5, self.order_for('one', 'B400-3', minutes=0.1))], wall=self.wall).run(seconds=16)
        one = bytes(3 * (34 + 8)) + bytes((255, 255, 255)) * 18 + bytes(3 * (184 - 34 - 8 - 18))
        self.assertEqual(self.pictured(self.b, 'one', 'B400-3'), one)
        kinds_b = lambda frame: 'still' if frame == self.still(self.b) else 'one' if frame == one else 'other'
        kinds_a = lambda frame: 'still' if frame == self.still(self.a) else 'dark' if frame == bytes(540) else 'other'
        self.assertEqual(self.turns(self.b.frames, kinds_b), ['still', 'one', 'still'])
        self.assertEqual(self.turns(self.a.frames, kinds_a), ['still', 'dark', 'still'])    # the other hub: every light dark
        self.assertIn(self.b.frames.count(one), (6, 7, 8))      # six seconds and one more, and nobody said off
        self.assertIn('a test picture stands: one B400-3, until ', self.log())
        self.assertIn('the test picture has ended', self.log())

    def test_while_following_a_test_takes_the_masters_place_held_still_and_gives_it_back(self):
        self.pair_now()
        subject = self.keeper([(8, 35.0)], beats=self.beating(2.5, 24),
                              then=[(7.5, self.order_for('all')), (14.5, self.order_off())], wall=self.wall)
        subject.run(seconds=24)
        for door in (self.a, self.b):
            kinds_of = lambda frame: 'still' if frame == self.still(door) else 'test' if frame == self.pictured(door) else 'master'
            self.assertEqual(self.turns(door.frames, kinds_of), ['still', 'master', 'test', 'master'])
            self.assertGreater(door.frames.count(self.pictured(door)), 150)         # at the hub's own pace, the same bytes
        self.assertEqual(self.fans(self.a, A_FANS), {50})
        self.assertEqual(self.fans(self.b, B_FANS), {100})
        self.assertIn('a test picture stands: all', self.log())

    def test_a_fan_in_time_warp_is_taken_out_for_a_test_and_put_back_after_it(self):
        self.pair_now()
        subject = self.keeper(beats=self.beating(2.5, 5) + self.beating(5, 26, self.WARP),
                              then=[(9.5, self.order_for('all')), (15.5, self.order_off())], wall=self.wall)
        subject.run(seconds=26)
        door = self.b
        out, into = dict.fromkeys(self.B_WARPS, linkhub.WARP_OUT), dict.fromkeys(self.B_WARPS, self.FROZEN)
        self.assertEqual(door.warp_writes, [out, into, out, into, out])          # the take-over; in; out for the test; in again; the end
        kinds_of = lambda frame: ('still' if frame == self.still(door) else 'test' if frame == self.pictured(door)
                                  else 'blue' if frame == self.blue(door) else 'master')
        self.assertEqual(self.turns(door.frames, kinds_of), ['still', 'master', 'blue', 'test', 'blue'])
        first_test = door.frames.index(self.pictured(door))
        blue_again = next(at for at in range(first_test, len(door.frames)) if door.frames[at] == self.blue(door))
        self.assertEqual(self.frames_before(door, 'warp', 2), first_test)        # out, and then the test's first frame
        self.assertGreater(self.frames_before(door, 'warp', 3), blue_again)      # the still colour again, and then in

    def test_no_fault_of_the_maps_reaches_the_lights_or_the_fans(self):
        self.pair_now()
        with mock.patch.object(machine, 'order', side_effect=RuntimeError('a map nobody foresaw')):
            self.keeper([(8, 35.0)], beats=self.beating(8.5, 16)).run(seconds=16)
        self.assertEqual(self.log().count('no test picture can be asked for'), 1)
        self.assertEqual(self.fans(self.b, B_FANS), {100})
        self.assertGreater(len(self.a.frames) - self.followed_from(self.a), 100)     # still colour, then the master, as ever
        self.doors_made(both=True)
        with mock.patch.object(machine, 'picture', side_effect=RuntimeError('a picture nobody foresaw')):
            self.keeper(then=[(3.5, self.order_for('all'))], wall=self.wall).run(seconds=8)
        self.assertIn('the test picture could not be made', self.log())
        self.assertEqual(set(self.b.frames), {self.still(self.b)})
        self.assertEqual(self.b.log.count('take over'), 1)

    # The graphics card and the cooler's screen, which are on no hub (docs/windows/keeper.md, "The graphics card and
    # the cooler's screen follow the master").

    def with_card(self, line=None, **more):
        """A keeper that was given a made-up card (and whatever else), which it opens as
        it would a real one: (the keeper, the card's line, which keeps what was written
        and what was shown). Its two extra threads look as often as they can: no real
        time is to pass."""
        line = line or CardLine()
        subject = self.keeper(open_card=more.pop('open_card', lambda: Card(line)), **more)
        subject.rest = lambda stop, seconds: time.sleep(0.0002)
        return subject, line

    @staticmethod
    def rows_of_five():
        """Every answer of the call a row is lit from (follow.Following.frame) when it was asked for five lights, kept."""
        real, kept = follow.Following.frame, []

        def frame(following, show, count, *look):          # `look`: the machine's own look for the row (rig.py), when it has one
            out = real(following, show, count, *look)
            if count == 5:
                kept.append(out)
            return out
        return mock.patch.object(follow.Following, 'frame', frame), kept

    def test_the_card_is_one_more_row_of_five_lights_lit_by_the_call_a_hubs_row_is_lit_from(self):
        self.pair_now()
        subject, line = self.with_card(beats=self.beating(2.5, 9))
        asked, rows = self.rows_of_five()
        with asked:
            subject.run(seconds=9)
        self.assertGreater(len(line.shown), 20)
        self.assertTrue(set(line.shown) <= set(rows))                           # nothing but what that call gave for five lights
        self.assertTrue(all(one != other for one, other in zip(line.shown, line.shown[1:])))     # handed on when it changed, and only then
        self.assertGreater(len(set(line.shown)), 10)                            # and it moves, as the fans' lights do
        self.assertEqual(line.written[0], cardlights.PROBE)                     # asked whether it is there, at the take-over
        first = [tuple(line.shown[0][at:at + 3]) for at in range(0, 15, 3)]
        self.assertEqual(line.written[1:11], cardlights.words(first))           # the still way of lighting once, with the first colours
        self.assertTrue(all(word[0] in (0xB0, 0xB1, 0x40) for word in line.written[11:]))       # then the colour words alone
        self.assertEqual(len(line.written[11:]), 4 * (len(line.shown) - 1))
        self.assertFalse(any(word[0] == 0xAA for word in line.written))         # never the word that saves into the card
        self.assertGreater(len(self.a.frames) - self.followed_from(self.a), 300)        # and the hubs at their own pace beside it
        self.assertIn("the graphics card's lights answer at 0x73: one more row, of 5 lights", self.log())

    def test_the_card_is_told_in_what_was_found_and_in_the_masters_map_after_the_hubs_devices(self):
        self.pair_now()
        subject, line = self.with_card(beats=self.beating(2.5, 5))
        subject.run(seconds=5)
        found = json.loads((self.where / 'found.json').read_text(encoding='utf-8'))
        self.assertEqual([hub['hub'] for hub in found['hubs']], ['7A00', 'B400', '7550'])
        self.assertEqual([(device['name'], device['kind'], device['lights']) for device in found['hubs'][2]['devices']], [cardlights.MAP_ROW])
        self.assertEqual(self.masters[0].mapper.report()['devices'][-2:], ['B400-16 lx 18', '7550-1 aorus 5'])
        self.assertIn('B400-16 lx 18; 7550-1 aorus 5', self.log())
        self.assertEqual(subject.everyone[-1], '7550-1')

    def test_time_warps_colour_and_the_dial_reach_the_card_with_the_fans(self):
        self.doors_made(both=False)
        self.pair_now()
        warp = dict(EMBER, warp=True, warp_colour=(0, 110, 255))
        subject, line = self.with_card(beats=self.beating(2.5, 6) + self.beating(6, 10, warp))
        subject.run(seconds=10)
        self.assertEqual(line.shown[-1], bytes((0, 110, 255)) * 5)              # Time Warp: the master's colour, still, as on the hub
        self.assertEqual(self.a.frames[-1], bytes((0, 110, 255)) * 180)
        self.assertNotEqual(line.shown[0], line.shown[-1])

    def test_a_test_picture_shows_on_the_card_as_on_a_hub(self):
        self.pair_now()
        subject, line = self.with_card(beats=self.beating(2.5, 24), wall=self.wall,
                                             then=[(6.5, self.order_for('one', '7550-1')), (10.5, self.order_for('one', 'B400-3')),
                                                   (14.5, self.order_off())])
        asked, rows = self.rows_of_five()
        with asked:
            subject.run(seconds=24)
        white, dark = bytes((255, 255, 255)) * 5, bytes(15)
        kinds_of = lambda shown: 'the card' if shown == white else 'another' if shown == dark else 'master' if shown in rows else 'other'
        self.assertEqual(self.turns(line.shown, kinds_of), ['master', 'the card', 'another', 'master'])
        self.assertIn(bytes(3 * 184), self.b.frames)                            # while the card was the one, every hub's light dark
        self.assertIn(bytes(3 * (34 + 8)) + bytes((255, 255, 255)) * 18 + bytes(3 * (184 - 34 - 8 - 18)), self.b.frames)
        self.assertIn('a test picture stands: one 7550-1, until ', self.log())

    def test_nothing_is_sent_to_the_card_while_no_master_is_followed_and_it_keeps_its_last_colour(self):
        subject, line = self.with_card()                                  # a PC on its own
        subject.run(seconds=8)
        self.assertEqual((line.written, line.shown), ([cardlights.PROBE], []))  # asked whether it is there, for what was found; no more
        self.doors_made(both=True)
        self.pair_now()
        subject, line = self.with_card()                                  # a slave whose master is off
        subject.run(seconds=8)
        self.assertEqual((line.written, line.shown), ([cardlights.PROBE], []))
        self.doors_made(both=True)
        subject, line = self.with_card(beats=self.beating(2.5, 7), then=[(7, lambda: (self.where / 'keeper.stop').write_text('stop'))])
        subject.run()                                                           # followed, and then told to stop
        self.assertEqual((self.a.log[-1], self.b.log[-1]), ('hand back', 'hand back'))
        self.assertNotEqual(line.shown[-1], bytes(15))                          # left on the colour it last had: not put out
        self.assertEqual(line.written[-1][0], 0x40)                             # the last word a colour's, like any other

    def test_a_card_that_does_not_answer_is_said_once_looked_for_again_and_stops_nothing(self):
        self.pair_now()
        line, tries = CardLine(), []

        def open_card():
            tries.append(self.wire.now)
            if len(tries) < 3:
                raise OSError("the card's light controller did not answer at 0x73 or 0x75")
            return Card(line)
        subject, _ = self.with_card(line, open_card=open_card, beats=self.beating(2.5, 22))
        subject.run(seconds=22)
        self.assertEqual(self.log().count("the graphics card's lights are left alone: the card's light controller did not answer"), 1)
        self.assertEqual(len(tries), 3)                                         # at the take-over, and twice more
        self.assertTrue(all(later - sooner >= 5.0 for sooner, later in zip(tries, tries[1:])), tries)    # no oftener than the keeper looks
        self.assertGreater(len(line.shown), 20)                                 # and from then on it follows
        self.assertEqual(self.masters[0].mapper.report()['devices'][-1], '7550-1 aorus 5')      # and is told in the map, late as it came
        self.assertEqual(self.log().count('found: '), 2)
        self.assertGreater(len(self.a.frames) - self.followed_from(self.a), 1000)       # the hubs never waited for any of it
        self.assertEqual(self.a.log.count('take over'), 1)

    def test_a_word_the_card_refuses_stops_no_hub_and_the_card_is_looked_for_again(self):
        self.pair_now()
        line = CardLine()
        subject, _ = self.with_card(line, beats=self.beating(2.5, 24),
                                          then=[(6, lambda: setattr(line, 'refuse', 10 ** 9)), (13, lambda: setattr(line, 'refuse', 0))])
        subject.run(seconds=24)
        self.assertEqual(self.log().count("the graphics card's lights are left alone: the library said -1"), 1)
        self.assertEqual(self.log().count("the graphics card's lights answer at 0x73"), 2)      # at the take-over, and when it took words again
        self.assertGreater(len(self.a.frames) - self.followed_from(self.a), 1000)
        self.assertEqual((self.a.log.count('take over'), self.b.log.count('take over')), (1, 1))
        self.assertEqual(self.fans(self.a, A_FANS), {20})
        probes = [at for at, word in enumerate(line.written) if word == cardlights.PROBE]
        self.assertEqual(len(probes), 2)
        self.assertEqual(line.written[probes[1] + 1][0], 0x88)                  # found again: the still way of lighting is set anew
        self.assertGreater(len(line.written) - probes[1], 50)

    # The motherboard's own light, on no hub either (ledlab/boardlight.py).

    def with_board(self, door=None, **more):
        """A keeper that was given a made-up board's light, which it opens as it would
        the real one: (the keeper, the door, which keeps every page it took)."""
        door = door or test_boardlight.Door()
        subject = self.keeper(open_board=more.pop('open_board', lambda: boardlight.Light(door)), **more)
        subject.rest = lambda stop, seconds: time.sleep(0.0002)
        return subject, door

    @staticmethod
    def colours_of(door):
        """The colours a made-up board's light was told to show, in order."""
        return [bytes(sent[75:78]) for sent in door.took]

    def test_the_boards_light_is_one_light_lit_by_the_call_a_hubs_row_is_lit_from_with_the_plain_picture(self):
        self.pair_now()
        subject, door = self.with_board(beats=self.beating(2.5, 9))
        real, asked = follow.Following.frame, []

        def frame(following, show, count, *look):
            out = real(following, show, count, *look)
            if count == 1:
                asked.append((out, look))
            return out
        with mock.patch.object(follow.Following, 'frame', frame):
            subject.run(seconds=9)
        shown = self.colours_of(door)
        self.assertGreater(len(shown), 20)
        self.assertTrue(set(shown) <= {bytes(out) for out, _ in asked})         # nothing but what that call gave for one light
        self.assertTrue(all(look == (follow.plain,) for _, look in asked))      # the plain picture: no look of the machine's lights it
        self.assertTrue(all(one != other for one, other in zip(shown, shown[1:])))      # handed on when it changed, and only then
        self.assertGreater(len(set(shown)), 10)                                 # and it moves, as the fans' lights do
        for sent in door.took:                                                  # every page: the one read, our colour, never saved
            self.assertEqual(sent, boardlight.settings(test_boardlight.READ, tuple(sent[75:78])))
            self.assertEqual(sent[184], 0)
        self.assertGreater(len(self.a.frames) - self.followed_from(self.a), 300)        # and the hubs at their own pace beside it
        self.assertEqual(self.log().count("the motherboard's own light is found: one more light, of one colour"), 1)
        self.assertNotIn('7c91', (self.where / 'found.json').read_text(encoding='utf-8'))       # not in what was found: not in the map

    def test_time_warps_colour_reaches_the_boards_light_with_the_fans(self):
        self.doors_made(both=False)
        self.pair_now()
        warp = dict(EMBER, warp=True, warp_colour=(0, 110, 255))
        subject, door = self.with_board(beats=self.beating(2.5, 6) + self.beating(6, 10, warp))
        subject.run(seconds=10)
        self.assertEqual(self.colours_of(door)[-1], bytes((0, 110, 255)))
        self.assertEqual(self.a.frames[-1], bytes((0, 110, 255)) * 180)

    def test_the_boards_light_is_not_touched_while_no_master_is_followed_and_keeps_its_last_colour(self):
        opened = []

        def open_board():
            opened.append(1)
            return boardlight.Light(test_boardlight.Door())
        subject, door = self.with_board(open_board=open_board)                 # a PC on its own
        subject.run(seconds=8)
        self.doors_made(both=True)
        self.pair_now()
        subject, door = self.with_board(open_board=open_board)                 # a slave whose master is off
        subject.run(seconds=8)
        self.assertEqual(opened, [])                                            # not so much as opened
        self.doors_made(both=True)
        subject, door = self.with_board(beats=self.beating(2.5, 7), then=[(7, lambda: (self.where / 'keeper.stop').write_text('stop'))])
        subject.run()                                                           # followed, and then told to stop
        self.assertEqual((self.a.log[-1], self.b.log[-1]), ('hand back', 'hand back'))
        self.assertNotEqual(door.took[-1], test_boardlight.READ)                # left on the colour it last had: not handed back, not put out
        self.assertNotEqual(self.colours_of(door)[-1], bytes(3))

    def test_a_boards_light_that_is_not_found_is_said_once_looked_for_again_and_stops_nothing(self):
        self.pair_now()
        door, tries = test_boardlight.Door(), []

        def open_board():
            tries.append(self.wire.now)
            if len(tries) < 3:
                raise OSError("the board's light controller was not found (HID devices that are it: 0)")
            return boardlight.Light(door)
        subject, _ = self.with_board(door, open_board=open_board, beats=self.beating(2.5, 22))
        subject.run(seconds=22)
        self.assertEqual(self.log().count("the motherboard's own light is left alone: the board's light controller was not found"), 1)
        self.assertEqual(len(tries), 3)
        self.assertTrue(all(later - sooner >= 5.0 for sooner, later in zip(tries, tries[1:])), tries)    # no oftener than the keeper looks
        self.assertGreater(len(door.took), 20)                                  # and from then on it follows
        self.assertGreater(len(self.a.frames) - self.followed_from(self.a), 1000)       # the hubs never waited for any of it
        self.assertEqual(self.a.log.count('take over'), 1)

    def test_a_page_the_board_refuses_or_a_board_of_another_shape_stops_no_hub(self):
        self.pair_now()
        door = test_boardlight.Door()
        subject, _ = self.with_board(door, beats=self.beating(2.5, 24),
                                     then=[(6, lambda: setattr(door, 'refuse', 10 ** 9)), (13, lambda: setattr(door, 'refuse', 0))])
        subject.run(seconds=24)
        self.assertEqual(self.log().count("the motherboard's own light is left alone: the board did not take the page"), 1)
        self.assertEqual(self.log().count("the motherboard's own light is found"), 2)   # at first, and when it took pages again
        self.assertGreater(door.closed, 0)                                      # the door that refused was let go
        self.assertEqual((self.a.log.count('take over'), self.b.log.count('take over')), (1, 1))
        self.assertEqual(self.fans(self.a, A_FANS), {20})
        self.doors_made(both=True)
        (self.where / 'keeper.log').unlink()
        other = test_boardlight.Door(test_boardlight.READ[:162])                # a board whose page is of another length
        subject, _ = self.with_board(other, beats=self.beating(2.5, 9))
        subject.run(seconds=9)
        self.assertEqual(other.took, [])                                        # is never sent anything
        self.assertIn("the motherboard's own light is left alone: not the board's page of settings: 162 bytes", self.log())
        self.assertGreater(len(self.a.frames) - self.followed_from(self.a), 300)

    def with_screen(self, loops=None, picks=None, **more):
        """A keeper that was given a made-up screen. `loops`: {theme: (frames a second,
        [a JPEG a frame])}, the themes' moving pictures; none unless said, whatever the
        repository holds, so these tests are of the stills. `picks`: {theme: its own
        screen_frame}; none unless said, so a moving picture is the plain loop."""
        screen, opened = MadeUpScreen(), []
        self.enterContext(mock.patch.object(coolerscreen, 'theme_loop', lambda theme: (loops or {}).get(theme)))
        self.enterContext(mock.patch.object(rig, 'screen_picker', lambda theme: (picks or {}).get(theme)))
        subject = self.keeper(open_screen=more.pop('open_screen', lambda: opened.append(self.wire.now) or screen), **more)
        subject.rest = lambda stop, seconds: time.sleep(0.0002)
        return subject, screen, opened

    @staticmethod
    def once_each(did):
        """What was done to a made-up screen with a picture's sendings-again left out: each
        picture once for as long as it stood, between whatever else was done."""
        seen, standing = [], None
        for what in did:
            if what[0] == 'show' and what == standing:
                continue
            standing = what if what[0] == 'show' else None if what[0] == 'close' else standing
            seen.append(what)
        return seen

    def test_the_screen_shows_the_themes_picture_at_the_masters_brightness_and_is_let_go_at_the_end(self):
        self.pair_now()
        firefly = dict(EMBER, theme='firefly', theme_at=SHOW + 8.0, brightness=0.5)
        subject, screen, opened = self.with_screen(beats=self.beating(2.5, 8) + self.beating(8, 14, firefly))
        subject.run(seconds=14)
        ember, fly = coolerscreen.theme_picture('ember'), coolerscreen.theme_picture('firefly')
        self.assertTrue(ember and fly and ember != fly)
        self.assertEqual(self.once_each(screen.did), [('show', ember), ('tell', coolerscreen.brightness(80)),
                                                      ('tell', coolerscreen.brightness(50)),    # the brightness is the master's at once
                                                      ('show', fly),                            # the picture anew when the lights are half turned to the theme
                                                      ('close', False)])                        # let go: back to its own picture
        self.assertEqual(len(opened), 1)
        for said in ("the cooler's screen shows the picture of ember", "the cooler's screen shows the picture of firefly",
                     "the cooler's screen is let go as the master is no longer followed"):
            self.assertIn(said, self.log())

    def test_a_themes_moving_picture_is_played_frame_by_frame_by_the_show_time(self):
        self.pair_now()
        still = coolerscreen.theme_picture('ember')
        frames = [still + bytes([number]) + b'\xff\xd9' for number in range(8)]       # eight JPEGs that differ, as far as packets() looks
        firefly = dict(EMBER, theme='firefly', theme_at=SHOW + 8.0)
        subject, screen, opened = self.with_screen(loops={'ember': (4, frames)}, beats=self.beating(2.5, 8) + self.beating(8, 11, firefly))
        # The screen's thread waits by a real clock between two looks, and the made-up one must not outrun it: on a
        # Windows PC eleven made-up seconds pass in a third of a real one, a frame of this loop in 8 ms, and the frame
        # after the first can be over before the thread has opened the screen, shown one and looked again. So here
        # every packet a hub is sent also takes half a real
        # millisecond, which makes a made-up second some hundreds of real milliseconds and a frame far longer than a look.
        for door in self.doors.values():
            door.send = lambda sent, send=door.send: (send(sent), time.sleep(0.0005))[0]
        subject.run(seconds=11)
        shows = [what[1] for what in self.once_each(screen.did) if what[0] == 'show']
        moving = [frames.index(jpeg) for jpeg in shows if jpeg in frames]
        self.assertGreater(len(moving), 16)                                         # some five seconds at four frames a second
        self.assertTrue(all((after - before) % 8 == 1 for before, after in zip(moving, moving[1:])))    # every frame in its turn, none twice
        self.assertEqual(shows[len(moving):], [coolerscreen.theme_picture('firefly')])     # a theme with a still only: its still
        self.assertNotIn(still, shows)
        # Which frame is the show time's and nothing else's: any other screen that plays it is at the same one.
        first = next(at for at, what in enumerate(screen.did) if what[0] == 'show')
        self.assertIn("the cooler's screen shows the picture of ember: it moves, 8 frames at 4 a second", self.log())
        self.assertEqual(screen.did[first][1], frames[moving[0]])
        self.assertEqual(len(opened), 1)

    def test_a_theme_that_picks_its_own_frames_is_shown_the_frame_it_picks(self):
        """rig.screen_frame: a theme's own screen_frame says which picture shows at a show
        time, told when the theme was chosen; one that fails is the plain loop."""
        self.pair_now()
        still = coolerscreen.theme_picture('ember')
        frames = [still + bytes([number]) + b'\xff\xd9' for number in range(8)]
        asked = []

        def pick(t, chosen, count, rate):                   # the first two seconds after it was chosen frame 7, then 5 and 6 by turns
            asked.append((chosen, count, rate))
            return 7 if t - chosen < 2.0 else 5 + int(t * rate) % 2

        def faulty(t, chosen, count, rate):
            raise ValueError('a picker that fails')
        again = dict(EMBER, theme='firefly', theme_at=SHOW + 9.0)
        subject, screen, opened = self.with_screen(loops={'ember': (4, frames), 'firefly': (4, frames)}, picks={'ember': pick, 'firefly': faulty},
                                                   beats=self.beating(2.5, 9) + self.beating(9, 14, again))
        for door in self.doors.values():
            door.send = lambda sent, send=door.send: (send(sent), time.sleep(0.0005))[0]
        subject.run(seconds=14)
        shows = [frames.index(what[1]) for what in self.once_each(screen.did) if what[0] == 'show']
        cut = next(at for at, (before, after) in enumerate(zip(shows, shows[1:])) if before in (5, 6) and after not in (5, 6)) + 1
        self.assertTrue(set(shows[:cut]) <= {7, 5, 6} and {5, 6} <= set(shows[:cut]), shows)     # ember: only what its picker named
        self.assertTrue(all(before != after for before, after in zip(shows[:cut], shows[1:cut])))
        self.assertEqual({(chosen, count, rate) for chosen, count, rate in asked}, {(EMBER['theme_at'], 8, 4)})
        self.assertGreater(len(shows) - cut, 8)                                 # firefly, whose picker fails: the plain loop, every frame in its turn
        self.assertTrue(all((after - before) % 8 == 1 for before, after in zip(shows[cut:], shows[cut + 1:])), shows)

    def test_a_theme_with_no_picture_lets_the_screen_go_and_the_next_one_takes_it_again(self):
        self.pair_now()
        beads = dict(EMBER, theme='beads', theme_at=SHOW + 6.0)
        again = dict(EMBER, theme_at=SHOW + 10.0)
        real = coolerscreen.theme_picture
        subject, screen, opened = self.with_screen(beats=self.beating(2.5, 6) + self.beating(6, 10, beads) + self.beating(10, 14, again))
        with mock.patch.object(coolerscreen, 'theme_picture', lambda theme: None if theme == 'beads' else real(theme)):
            subject.run(seconds=14)
        self.assertEqual([did[0] for did in self.once_each(screen.did)], ['show', 'tell', 'close', 'show', 'tell', 'close'])
        self.assertEqual([did[1] for did in screen.did if did[0] == 'close'], [False, False])       # let go both times
        self.assertEqual(len(opened), 2)
        self.assertIn("the cooler's screen is let go: the theme beads has no picture for it", self.log())

    def test_the_screens_brightness_is_sent_no_more_than_four_times_a_second(self):
        self.pair_now()
        dial = [(6 + step * 0.05, dict(EMBER, brightness=round(0.8 - step / 100, 2))) for step in range(1, 41)]      # forty steps in two seconds
        subject, screen, opened = self.with_screen(beats=self.beating(2.5, 6) + dial + self.beating(8.05, 12, dict(EMBER, brightness=0.4)))
        subject.run(seconds=12)
        told = [did[1] for did in screen.did if did[0] == 'tell']
        self.assertLessEqual(len(told), 11)                                     # eight in the two seconds of the dial, the first and the last
        self.assertEqual((told[0], told[-1]), (coolerscreen.brightness(80), coolerscreen.brightness(40)))      # and where it came to rest
        self.assertEqual([did[0] for did in self.once_each(screen.did)].count('show'), 1)      # the one picture stood through all of it

    def test_a_screen_that_cannot_be_opened_or_fails_is_said_once_looked_at_again_and_stops_nothing(self):
        self.pair_now()
        screen, tries = MadeUpScreen(), []
        screen.deaf = 1                                                         # and the first picture it is sent, it does not take

        def open_screen():
            tries.append(self.wire.now)
            if len(tries) < 2:
                raise OSError("the cooler's screen was not found (HID devices that are it: 0)")
            return screen
        subject, _, _ = self.with_screen(open_screen=open_screen, beats=self.beating(2.5, 22))
        subject.run(seconds=22)
        self.assertEqual(self.log().count("the cooler's screen is left alone: the cooler's screen was not found"), 1)
        self.assertEqual(self.log().count("the cooler's screen is left alone: the screen did not take a report"), 1)
        self.assertEqual(len(tries), 3)
        self.assertTrue(all(later - sooner >= 5.0 for sooner, later in zip(tries, tries[1:])), tries)
        self.assertEqual([did[0] for did in self.once_each(screen.did)], ['close', 'show', 'tell', 'close'])
        self.assertEqual(screen.did[0], ('close', True))                        # after it failed only its handle was closed: nothing more sent
        self.assertGreater(len(self.a.frames) - self.followed_from(self.a), 1000)
        self.assertEqual(self.a.log.count('take over'), 1)

    def test_a_picture_that_stands_is_sent_again_every_two_seconds_since_the_screen_does_not_keep_it(self):
        self.pair_now()
        subject, screen, opened = self.with_screen(beats=self.beating(2.5, 23))
        subject.run(seconds=23)                                                 # some twenty seconds of one theme
        shows = [did for did in screen.did if did[0] == 'show']
        self.assertEqual(set(shows), {('show', coolerscreen.theme_picture('ember'))})
        self.assertEqual(keeper.SCREEN_AGAIN, 2.0)
        self.assertIn(len(shows), (10, 11, 12))                                 # the first, and again every two seconds
        self.assertEqual([did[0] for did in screen.did].count('tell'), 1)       # the brightness did not change: said once
        self.assertEqual(self.log().count("the cooler's screen shows the picture of ember"), 1)    # and the log says it once
        with mock.patch.object(keeper, 'SCREEN_AGAIN', None):                   # a screen that kept its picture would be sent it once
            self.doors_made(both=True)
            subject, screen, opened = self.with_screen(beats=self.beating(2.5, 23))
            subject.run(seconds=23)
        self.assertEqual([did[0] for did in screen.did], ['show', 'tell', 'close'])

    def test_the_screen_is_never_opened_while_no_master_is_followed(self):
        subject, screen, opened = self.with_screen()                            # a PC on its own
        subject.run(seconds=8)
        self.doors_made(both=True)
        self.pair_now()
        subject, screen2, opened2 = self.with_screen()                          # a slave whose master is off
        subject.run(seconds=8)
        self.assertEqual((opened, screen.did, opened2, screen2.did), ([], [], [], []))

    def test_the_minute_line_tells_of_the_card_and_the_screen_only_when_the_keeper_has_them(self):
        self.pair_now()
        screen = MadeUpScreen()
        subject, line = self.with_card(beats=self.beating(2.5, 70), open_screen=lambda: screen,
                                       open_board=lambda: boardlight.Light(test_boardlight.Door()))
        subject.run(seconds=70)
        minute = next(line for line in self.log().splitlines() if 'following for' in line)
        changes = re.search(r"; the card changed colour (\d+\.\d) times a second; the cooler's screen was sent (\d+) pictures"
                            r"; the board's light changed colour (\d+\.\d) times a second; it took ", minute)
        self.assertTrue(changes and float(changes[1]) > 1 and 27 <= int(changes[2]) <= 32 and float(changes[3]) > 1, minute)
        self.doors_made(both=True)
        (self.where / 'keeper.log').unlink()
        self.keeper(beats=self.beating(2.5, 70)).run(seconds=70)                # a keeper that was given neither
        minute = next(line for line in self.log().splitlines() if 'following for' in line)
        self.assertNotIn('the card', minute)
        self.assertNotIn('screen', minute)
        self.assertNotIn('board', minute)

    def test_a_keeper_has_neither_unless_it_is_given_them_and_the_program_gives_it_both(self):
        plain = keeper.Keeper(where=self.where)
        self.assertEqual((plain.open_card, plain.open_screen, plain.open_board), (None, None, None))    # so no test reaches a real card or board
        self.assertIsNone(plain.open_card_fans)                     # nor the card's fans
        # On Windows, that is: the way to each of them is written for Windows alone (keeper.ways).
        with (mock.patch.object(keeper, 'Keeper') as made, mock.patch.object(keeper, 'folder', return_value=self.where),
              mock.patch.object(keeper, 'card_fans_left') as left, mock.patch.object(keeper.sys, 'platform', 'win32')):
            left.side_effect = lambda kept: self.assertFalse(made.return_value.run.called)      # looked at before anything is kept
            keeper.main(['--seconds', '0'])
            # What it is handed for the card's fans: the blow(on) of the way to them, on the keeper's own folder.
            with mock.patch.object(amdfans, 'Way') as way:
                self.assertIs(keeper.the_card_fans(), way.return_value.blow)
            way.assert_called_once_with(self.where)
        self.assertEqual((made.call_args.kwargs['open_card'], made.call_args.kwargs['open_screen']), (keeper.the_card, keeper.the_screen))
        self.assertEqual(made.call_args.kwargs['open_board'], keeper.the_board)
        self.assertEqual(made.call_args.kwargs['open_card_fans'], keeper.the_card_fans)
        left.assert_called_once_with(made.return_value)             # a keeper killed in the middle of Tornado Mode (card_fans_left)
        made.return_value.run.assert_called_once()

    def test_on_a_system_that_is_not_windows_the_program_gives_it_none_of_them_and_says_so_once(self):
        self.assertEqual(keeper.ways('linux'), {})
        self.assertEqual(keeper.ways('win32'), {'open_card': keeper.the_card, 'open_screen': keeper.the_screen,
                                                'open_board': keeper.the_board, 'open_card_fans': keeper.the_card_fans})
        for system, said in (('linux', True), ('win32', False)):
            with self.subTest(system=system):
                with (mock.patch.object(keeper, 'folder', return_value=self.where), mock.patch.object(keeper.sys, 'platform', system),
                      mock.patch.object(keeper.Keeper, 'run', autospec=True) as run):
                    self.assertEqual(keeper.main(['--seconds', '0']), 0)
                made = run.call_args.args[0]                # the keeper the program made
                given = (made.open_card, made.open_screen, made.open_board, made.open_card_fans)
                self.assertEqual(given, (None, None, None, None) if said else (keeper.the_card, keeper.the_screen, keeper.the_board,
                                                                              keeper.the_card_fans))
                self.assertEqual(self.log().count('this is not Windows: the keeper keeps the hubs'), 1)     # said by the first, once

    @unittest.skipUnless(hasattr(signal, 'SIGHUP'), 'a closed terminal ends a program this way on Linux, not on Windows')
    def test_a_closed_terminal_ends_it_as_a_kill_that_can_be_caught_does(self):
        before = {name: signal.getsignal(getattr(signal, name)) for name in ('SIGTERM', 'SIGHUP')}
        self.addCleanup(lambda: [signal.signal(getattr(signal, name), handler) for name, handler in before.items()])

        def hung_up(kept, seconds=None):
            signal.raise_signal(signal.SIGHUP)              # the terminal the keeper was started in is closed
            self.fail('the keeper went on')

        with (mock.patch.object(keeper, 'folder', return_value=self.where), mock.patch.object(keeper.Keeper, 'run', hung_up)):
            self.assertEqual(keeper.main([]), 130)          # out through what hands every hub back (run's own way out)
        self.assertIn('stopped from outside', self.log())

    # The real line, on this machine alone.

    def test_a_real_caller_is_followed_through_a_real_listener(self):
        self.pair_now()
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as free:
            free.bind(('127.0.0.1', 0))
            port = free.getsockname()[1]
        caller = beatlink.Caller(self.key, '127.0.0.1', None, port, every=0.05, pause=0.05)
        beads = {'theme': 'beads', 'theme_at': caller.show.now() - 30.0, 'brightness': 0.7, 'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0}
        caller.settings = lambda: beads
        subject = keeper.Keeper(find=lambda: dict.fromkeys(self.doors), open_door=lambda serial, write=True: self.doors[serial],
                                where=self.where, listen=0, sleep=lambda seconds: time.sleep(min(seconds, 0.05)), port=port, look_every=0.2)
        with caller:
            subject.run(seconds=3)
            numbers = caller.numbers()
        self.assertGreater(numbers['beats'], 5)
        self.assertEqual(numbers['thrown'], 0)                  # it followed, and said nothing
        for door in (self.a, self.b):
            self.assertGreater(len(door.frames) - self.followed_from(door), 50)
            self.assertEqual(door.mode, 'hardware')
        self.assertIn('told by the master: theme beads', self.log())
        self.assertIn('brightness 0.70', self.log())
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as knock:                # and when it has stopped nothing listens
            knock.settimeout(0.5)
            self.assertNotEqual(knock.connect_ex(('127.0.0.1', port)), 0)


if __name__ == '__main__':
    unittest.main()
