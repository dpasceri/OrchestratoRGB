"""The keeper against two made-up hubs: no hub, no Windows, and no waiting (its clock is made up too).

The made-up hubs are the hub file's own tests' plain ones (tests/test_linkhub.py, PLAIN_A and
PLAIN_B): hub A with three fans, the cooler's pump on channel 13 and the power supply on 25;
hub B with six fans, on both its ports.
"""
import json
import os
from pathlib import Path
import signal
import socket
import struct
import tempfile
import threading
import time
import unittest
from unittest import mock

from orchestratorgb.devices import amdfans, boardlight, cardlights, coolerscreen, linkhub
from orchestratorgb.engine import keeper
from orchestratorgb.themes import rig
from orchestratorgb.link import beat, beatlink, follow, pair, role
from orchestratorgb.map import machine
import test_boardlight
from test_linkhub import (COLOUR_PACKET, COLOUR_WORDS, PLAIN_A, PLAIN_A_FANS, PLAIN_A_SPEEDS, PLAIN_B, PLAIN_B_FANS, PLAIN_B_SPEEDS,
                          PLAIN_B_TEMPERATURES, QUESTION, MadeUpHub)

SERIAL_A, SERIAL_B = '7A00MADEUPSERIALOFHUBA0000000041', 'B400MADEUPSERIALOFHUBB00000000D6'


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
        self.a = MadeUpHub(PLAIN_A, PLAIN_A_SPEEDS, degrees(27.0))
        self.b = MadeUpHub(PLAIN_B, PLAIN_B_SPEEDS, PLAIN_B_TEMPERATURES)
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

    def test_at_rest_the_cooler_s_fans_are_at_their_lowest_and_the_others_at_55(self):
        self.keeper().run(seconds=4)
        self.assertEqual(self.a.speed_writes[-1], {1: 20, 2: 20, 3: 20, 13: 70})
        self.assertEqual(self.b.speed_writes[-1], dict.fromkeys(PLAIN_B_FANS, 55))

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
        self.assertEqual(self.fans(self.a, PLAIN_A_FANS), {50})
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {100})

    def test_a_coolant_that_cannot_be_read_makes_every_fan_loud_after_ten_seconds(self):
        subject = self.keeper([(3, None)])
        subject.run(seconds=11)
        self.assertEqual(self.fans(self.a, PLAIN_A_FANS), {20})   # not yet: ten seconds have not passed
        self.keeper([(3, None)]).run(seconds=16)
        self.assertEqual(self.fans(self.a, PLAIN_A_FANS), {70})
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {70})
        self.assertIn('because a reading is missing', self.log())

    def test_loud_is_never_slower_than_the_fans_already_were(self):
        self.keeper([(2, 40.0), (12, None)]).run(seconds=30)
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {100})  # the curve had them at 100: they stay
        self.assertEqual(self.fans(self.a, PLAIN_A_FANS), {72})   # the cooler's were at 72: louder than 70 already

    def test_speeds_that_stop_coming_make_every_fan_loud_too(self):
        subject = self.keeper()
        self.clock.then = [(3, lambda: setattr(self.b, 'speeds', bytes((0, 0, 8, 3))))]     # the hub refuses its speeds
        subject.run(seconds=18)
        self.assertEqual(self.fans(self.a, PLAIN_A_FANS), {70})
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {70})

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
        self.assertEqual(self.b.speed_writes[-1], dict.fromkeys(PLAIN_B_FANS, 55))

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

    def test_with_no_hub_and_nothing_else_to_light_it_stops_and_says_so_as_ever(self):
        self.doors.clear()
        self.keeper().run(seconds=12)
        self.assertEqual(self.log().count("the hubs were handed back: OSError('no hub is plugged in')"), 3)  # and again every five seconds
        self.assertNotIn('no hub is held', self.log())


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
        # (follow.py), whatever looks the repository holds (orchestratorgb/themes/<theme>/look.py).
        self.enterContext(mock.patch.object(rig, '_class', lambda theme: None))
        self.enterContext(mock.patch.object(coolerscreen, 'theme_loop', lambda theme: None))     # nor a moving picture for the screen (with_screen)
        self.doors_made(both=True)

    def doors_made(self, both):
        self.a = MadeUpHub(PLAIN_A, PLAIN_A_SPEEDS, degrees(27.0))
        self.b = MadeUpHub(PLAIN_B, PLAIN_B_SPEEDS, PLAIN_B_TEMPERATURES)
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
        return bytes(keeper.SOFT_WHITE) * (106 if door is self.a else 120)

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

    # The fans and the pump, which come first.

    def test_the_fans_work_is_the_same_with_and_without_a_beat(self):
        timetable = [(8, 35.0), (30, 27.0)]
        self.keeper(timetable).run(seconds=70)                  # on its own
        alone = (list(self.a.speed_writes), list(self.b.speed_writes))
        self.assertEqual(alone[0][-1], {1: 20, 2: 20, 3: 20, 13: 70})
        self.assertIn(dict.fromkeys(PLAIN_B_FANS, 100), alone[1])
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

    def test_a_hot_coolant_holds_the_fans_up_whatever_the_dial_says_and_lets_go_when_it_has_cooled(self):
        self.assertEqual(keeper.NET, ((40, 0), (42, 80), (45, 100)))
        self.assertEqual([round(keeper.at(keeper.NET, degrees)) for degrees in (30, 40, 41, 42, 43.5, 45, 60)], [0, 0, 40, 80, 90, 100, 100])
        self.pair_now()
        self.keeper([(3, 44.0)], beats=self.beating(2.5, 30), then=self.dialling(4, 30, 30)).run(seconds=30)
        self.assertEqual(self.fans(self.a, PLAIN_A_FANS), {93})           # 44 C: between 80 % at 42 and 100 % at 45
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {93})
        self.assertIn("for a coolant of 44.0 C, though the master's dial says 30 %", self.log())
        self.doors_made(both=True)
        self.keeper([(3, 44.0), (20, 30.0)], beats=self.beating(2.5, 70), then=self.dialling(4, 70, 30)).run(seconds=70)
        self.assertEqual(self.fans(self.a, PLAIN_A_FANS), {30})           # cooled: the dial rules again
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {30})

    def test_when_the_dial_has_said_nothing_for_ten_seconds_the_fans_are_this_pcs_own_again(self):
        self.assertEqual(keeper.DIAL_QUIET, 10.0)
        self.pair_now()
        self.keeper(beats=self.beating(2.5, 60), then=self.dialling(4, 12, 80)).run(seconds=19)
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {80})           # the last word was at 11 s: not ten seconds ago yet
        self.doors_made(both=True)
        self.keeper(beats=self.beating(2.5, 60), then=self.dialling(4, 12, 80)).run(seconds=60)
        self.assertEqual(self.fans(self.a, PLAIN_A_FANS), {20})           # its own curves, as if there had never been a dial
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {55})
        self.assertIn('fans to 55 % at a coolant of 27.0 C', self.log())

    def test_a_reading_that_is_missing_still_means_louder_with_the_dial_on(self):
        self.pair_now()
        self.keeper([(8, None)], beats=self.beating(2.5, 30), then=self.dialling(4, 30, 30)).run(seconds=24)
        self.assertEqual(self.fans(self.a, PLAIN_A_FANS), {70})
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {70})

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
        self.assertEqual(self.fans(self.a, PLAIN_A_FANS), {100})          # the hubs' fans by the dial, which says 100 ...
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {100})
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
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {100})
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
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {55})           # and the hubs' fans were kept all the while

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
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {100})          # the hubs' fans still go by the dial
        self.assertNotIn("graphics card's fans", self.log())

    def test_a_pc_that_follows_no_master_has_no_tornado_mode(self):
        told, opener = self.card_fans()
        subject = self.keeper(open_card_fans=opener)                # on its own: no listener at all
        self.assertFalse(subject.stormed())
        subject.run(seconds=8)
        self.assertEqual(told, [])

    def test_a_coolant_that_cannot_be_read_makes_every_fan_loud_after_ten_seconds_while_following(self):
        self.pair_now()
        self.keeper([(8, None)], beats=self.beating(2.5, 16)).run(seconds=16)
        self.assertEqual(self.fans(self.a, PLAIN_A_FANS), {20})       # not yet: ten seconds have not passed
        self.doors_made(both=True)
        self.keeper([(8, None)], beats=self.beating(2.5, 24)).run(seconds=24)
        self.assertEqual(self.fans(self.a, PLAIN_A_FANS), {70})
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {70})
        self.assertIn('because a reading is missing', self.log())
        self.assertNotEqual(self.a.frames[-1], self.still(self.a))                      # the lights go on following meanwhile

    def test_speeds_that_stop_coming_make_every_fan_loud_while_following_too(self):
        self.pair_now()
        refuse = lambda: setattr(self.b, 'speeds', bytes((0, 0, 8, 3)))                 # the hub refuses its speeds
        self.keeper(beats=self.beating(2.5, 30), then=[(4, refuse)]).run(seconds=30)
        self.assertEqual(self.fans(self.a, PLAIN_A_FANS), {70})
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {70})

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
        self.assertEqual(self.b.speed_writes[-1], dict.fromkeys(PLAIN_B_FANS, 55))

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
        self.assertEqual(self.fans(self.a, PLAIN_A_FANS), {50})
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {100})
        self.assertEqual((self.a.log[-1], self.b.log[-1]), ('hand back', 'hand back'))  # at the end, as ever

    # Pairings that come and go while it runs.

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
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {55})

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
    A_WARPS, B_WARPS = [1, 2, 3], [1, 3, 4, 13]                        # the QX and the LX: the fans that can

    def blue(self, door):
        return bytes((0, 110, 255)) * (106 if door is self.a else 120)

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
        self.assertIn('B400...00D6: Time Warp on, the blades standing still, for its fans on 1, 3, 4, 13: the hub took it', self.log())
        self.assertIn('told by the master: theme ember (chosen at show time 27451490.000), brightness 0.80, Time Warp on, colour 0,110,255, '
                      'the blades standing still', self.log())

    # Time Warp on the theme's picture (docs/windows/keeper.md, "Time Warp on the theme's picture").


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

    def test_at_the_take_over_a_fan_a_dead_program_left_in_it_is_taken_out_on_any_pc(self):
        self.b.warp = {1: self.FROZEN, 4: self.FROZEN}          # as a program that was killed would leave them
        self.keeper().run(seconds=4)                            # a PC on its own
        self.assertEqual(self.b.warp, {})
        self.assertEqual(self.b.warp_writes, [dict.fromkeys(self.B_WARPS, linkhub.WARP_OUT)])       # that once, and Time Warp never again
        self.assertEqual(self.a.warp_writes, [dict.fromkeys(self.A_WARPS, linkhub.WARP_OUT)])
        self.assertNotIn('Time Warp', self.log())               # taken, so nothing to say

    # What is plugged in, and the map's test pictures (docs/windows/keeper.md, "The map's test pictures").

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



    # The split picture (docs/windows/keeper.md, "The split picture").





    # The master's mapper reaches a slave (docs/windows/keeper.md, "The master's mapper reaches a slave").


    def test_no_fault_of_the_maps_reaches_the_lights_or_the_fans(self):
        self.pair_now()
        with mock.patch.object(machine, 'order', side_effect=RuntimeError('a map nobody foresaw')):
            self.keeper([(8, 35.0)], beats=self.beating(8.5, 16)).run(seconds=16)
        self.assertEqual(self.log().count('no test picture can be asked for'), 1)
        self.assertEqual(self.fans(self.b, PLAIN_B_FANS), {100})
        self.assertGreater(len(self.a.frames) - self.followed_from(self.a), 100)     # still colour, then the master, as ever
        self.doors_made(both=True)
        with mock.patch.object(machine, 'picture', side_effect=RuntimeError('a picture nobody foresaw')):
            self.keeper(then=[(3.5, self.order_for('all'))], wall=self.wall).run(seconds=8)
        self.assertIn('the test picture could not be made', self.log())
        self.assertEqual(set(self.b.frames), {self.still(self.b)})
        self.assertEqual(self.b.log.count('take over'), 1)

    # The graphics card and the cooler's screen, which are on no hub (docs/windows/keeper.md, "The graphics card and
    # the cooler's screen follow the master").



    # The motherboard's own light, on no hub either (orchestratorgb/devices/boardlight.py).





    # What is on no hub never waits for the hubs (the top of keeper.py): a slave's card and board's light.

    def test_a_slave_whose_hub_another_program_holds_still_lights_its_card_and_its_boards_light(self):
        self.doors_made(both=False)                                 # hub A alone, and another program holds it
        self.pair_now()
        line, board = CardLine(), test_boardlight.Door()
        subject = self.keeper(beats=self.beating(2.5, 12), open_card=lambda: Card(line), open_board=lambda: boardlight.Light(board))
        asked, wire = [], self.wire

        def held(serial, write=True):
            asked.append(serial)
            raise linkhub.Held(f"hub {linkhub.short(serial)} is another program's on this PC, and nothing of it was opened: "
                               'a made-up program holds it')

        def resting(stop, seconds):                                 # no hub's packets move the made-up clock: the card's
            wire.on(seconds)                                        # and the board's own waits do
            time.sleep(0)
        subject.open_door, subject.rest = held, resting
        subject.run(seconds=12)
        self.assertEqual((self.a.log, self.a.frames), ([], []))     # the held hub's own devices get nothing
        self.assertGreaterEqual(asked.count(SERIAL_A), 2)           # it is asked again while it is held
        self.assertGreater(len(line.shown), 20)                     # the card follows the master ...
        self.assertGreater(len(set(line.shown)), 5)
        self.assertGreater(len(board.took), 20)                     # ... and so does the board's light
        self.assertGreater(len({bytes(sent[75:78]) for sent in board.took}), 5)
        said = self.log()
        self.assertEqual(said.count('left alone: '), 1)
        self.assertIn("left alone: hub 7A00...0041 is another program's on this PC, and nothing of it was opened", said)
        self.assertIn('following the master: no hub is held, only what is on no hub', said)
        self.assertNotIn('taken', said)
        self.assertNotIn('no hub is plugged in', said)

    def test_a_slave_with_no_hub_lights_its_card_on_the_masters_beat_and_takes_a_hub_plugged_in_later(self):
        self.doors_made(both=False)
        plugged, self.doors = dict(self.doors), {}                  # no hub plugged in, until hub A is
        later = 14.0
        self.pair_now()
        line = CardLine()
        subject = self.keeper(beats=self.beating(2.5, 40), then=[(later, lambda: setattr(self, 'doors', dict(plugged)))],
                              open_card=lambda: Card(line))
        wire = self.wire
        wire.time(self.a)                                           # once it is there, its packets move the made-up clock too

        def resting(stop, seconds):                                 # until then, the card's own waits do
            wire.on(seconds)
            time.sleep(0)
        subject.rest = resting
        subject.run(seconds=later + keeper.RETRY + 8.0)
        said = self.log()
        self.assertIn("no hub is held: it lights what is on no hub, the graphics card's lights, while settings stand", said)
        self.assertNotIn('no hub is plugged in', said)
        alone = said[:said.index('taken: 7A00...0041')]                 # the hub plugged in later is taken as the card goes on ...
        self.assertIn('following the master: no hub is held, only what is on no hub', alone)
        self.assertGreater(len(set(line.shown)), 20)
        self.assertEqual(said.count('following the master'), 1)        # ... with no new start of following, and no hand-back
        self.assertNotIn('the hubs were handed back', said)
        self.assertGreater(len(self.a.frames), 100)                     # the hub follows the master from its first frame
        self.assertEqual((self.a.log[-1], self.a.mode), ('hand back', 'hardware'))

    def test_while_one_hub_answers_another_program_no_hub_is_touched_and_the_card_goes_on(self):
        self.pair_now()
        self.b.chatter = 10 ** 6
        line = CardLine()
        subject = self.keeper(beats=self.beating(2.5, 12), open_card=lambda: Card(line))
        subject.listen, wire = 0.05, self.wire

        def resting(stop, seconds):                                 # no hub's packets move the made-up clock: the card's own waits do
            wire.on(seconds)
            time.sleep(0)
        subject.rest = resting
        subject.run(seconds=12)
        self.assertEqual((self.a.log, self.b.log), ([], []))       # the quiet hub too: if one answers another program, none is touched
        self.assertTrue(self.a.closed)
        self.assertGreater(len(set(line.shown)), 20)                # what is on no hub goes on
        self.assertIn('left alone: ', self.log())
        self.assertEqual(self.log().count('left alone: '), 1)      # said once, though asked again every five seconds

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
