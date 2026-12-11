"""A PC that plays its own settings on its own hubs (orchestratorgb/engine/ownshow.py, and the keeper handed it).

The hubs are made up, and so is their clock: both are the keeper's own tests' (tests/test_keeper.py,
and the plain made-up hubs of tests/test_linkhub.py), and no real time passes. What is held here is
what keeps such a PC safe: its fans and pump on its own curves, at its own fan number where no hub
has a cooler, at 70 when that is not known, loud when their speeds stop; a master that comes first;
every hub handed back at its stop; its hubs opened only by the hub file; a fault that ends neither
the worker nor the app; no socket made and no key read while it plays; and one test of the stand-in
itself. Where bytes are compared it is one hub at a time: its clock is then the one stopwatch, so
both runs draw at the same moments.
"""
import contextlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from orchestratorgb import __version__
from orchestratorgb.themes import rig
from orchestratorgb.engine import keeper, ownshow
from orchestratorgb.devices import linkhub
from orchestratorgb.link import beat, beatlink, follow, leading, pair, role
from orchestratorgb.map import machine
import test_keeper
from test_keeper import SERIAL_A, SERIAL_B, SHOW, Master, Wire, degrees
from test_linkhub import PLAIN_A, PLAIN_A_SPEEDS, PLAIN_B, PLAIN_B_FANS, PLAIN_B_SPEEDS, PLAIN_B_TEMPERATURES, MadeUpHub

ROOT = Path(__file__).resolve().parents[1]
STILL = bytes(keeper.SOFT_WHITE)


def playing(theme, chosen, brightness):
    """What the engine says it plays (telemetry.playing), with Time Warp off: the theme, the
    stopwatch time it was chosen at, the brightness."""
    return (theme, chosen, brightness, None, 0, None)


def clock(stopwatch):
    """A show clock exactly SHOW ahead of a stopwatch that stands at nought as this is made."""
    return beat.ShowClock(lambda: beat.EPOCH + SHOW + stopwatch(), stopwatch)


# The stand-in by itself ---------------------------------------------------------------------

class OwnTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.show = clock(lambda: self.now)
        self.plays = playing('ember', 12.5, 0.8)
        self.handed, self.said = [], []

    def own(self, **more):
        made = ownshow.Own(lambda: self.plays, self.show, every=None, say=self.said.append, **more)
        made.hand_on = self.handed.append
        return made

    def test_what_it_hands_on_is_what_a_master_puts_on_its_beat_for_the_same_playing(self):
        self.own().start()
        made = leading.settings_of(self.plays, self.show)                       # the one function a master makes them with
        self.assertEqual(self.handed, [dict(made, version=__version__)])
        self.assertEqual(self.handed[0]['theme_at'], SHOW + 12.5)               # the show time the theme was chosen at
        # ... and what a slave's listener hands on when that beat has crossed a line
        line = beat.beat(7, self.show.now(), 0.0, *(made[field] for field in beatlink.BEAT_SETTINGS), __version__)
        self.assertEqual(self.handed[0], dict(beat.settings(beat.from_leader(line)), warp_picture=None))
        self.assertEqual(set(self.handed[0]), set(beat.SETTINGS) | {'warp_picture'})


# In the keeper, on made-up hubs --------------------------------------------------------------

class Line(Master):
    """The keeper's tests' made-up line from a master, with its clock set once and exactly: SHOW
    ahead of the stopwatch. (As a beat is heard, (SHOW + at) - at is not always SHOW to the last
    bit, and these tests compare bytes: both runs must ask for the same show times. How a
    player's clock finds the show time is tests/test_beat.py's.)"""

    def __init__(self, stopwatch):
        super().__init__(stopwatch)
        self.clock.number = SHOW

    def beat(self, settings):
        self.beats, self.live = self.beats + 1, True
        self.came.append(self.stopwatch())
        if settings != self.settings:
            self.settings = dict(settings)
            self.hand_on(dict(settings))


def spoken(plays, end, every=0.25):
    """[(when, what is played then)]: a quarter of a second apart from the first word to `end`,
    as a master's beats come. `plays`: (from when, the theme, the stopwatch time it was chosen
    at, the brightness), in order."""
    first = plays[0][0]
    out = []
    for step in range(int((end - first) / every)):
        at = first + step * every
        _, theme, chosen, brightness = [play for play in plays if play[0] <= at][-1]
        out.append((at, playing(theme, chosen, brightness)))
    return out


@contextlib.contextmanager
def no_network():
    """Everything a line to a master begins with, refused and written down: a socket made, a
    call, a name looked up, this PC's networks asked for, a key read, a listener or a caller
    made. Yields the list of what was tried."""
    tried = []

    def refused(what):
        def refuse(*args, **kwargs):
            tried.append(what)
            raise AssertionError(f'{what}, on a PC that plays its own settings')
        return refuse
    with contextlib.ExitStack() as stack:
        for owner, name, what in ((socket, 'socket', 'a socket was made'), (socket, 'create_connection', 'a call was made'),
                                  (socket, 'getaddrinfo', 'a name was looked up'), (pair, 'wired_networks', "this PC's networks were asked for"),
                                  (beatlink, 'read_key', 'a key was read'), (beatlink, 'Listener', 'a listener was made'),
                                  (beatlink, 'Caller', 'a caller was made')):
            stack.enter_context(mock.patch.object(owner, name, refused(what)))
        yield tried


class Stand:
    """One keeper on made-up hubs and their made-up clock, as tests/test_keeper.py stands them up:
    hub A (three fans and the cooler: 106 lights), hub B (six fans: 120), or both: the plain made-up hubs."""

    def __init__(self, where, which='ab', timetable=()):
        self.where = Path(where)
        self.where.mkdir(parents=True, exist_ok=True)
        self.a = MadeUpHub(PLAIN_A, PLAIN_A_SPEEDS, degrees(27.0))
        self.b = MadeUpHub(PLAIN_B, PLAIN_B_SPEEDS, PLAIN_B_TEMPERATURES)
        self.doors = {serial: door for letter, serial, door in (('a', SERIAL_A, self.a), ('b', SERIAL_B, self.b)) if letter in which}
        self.wire = Wire(self.doors.values(), self.a, timetable)
        self.show = clock(self.wire)
        self.then = []
        self.owns, self.lines = [], []
        self.took = []                  # (the stopwatch, the settings) of every change that was handed on
        self.said = []                  # what an Own told its `say`
        self.colour = STILL             # the still colour, until a test puts another in the folder's keeper.json

    def keeper(self, **more):
        self.wire.then = sorted(self.then, key=lambda due: due[0])
        subject = keeper.Keeper(find=lambda: dict.fromkeys(self.doors), open_door=lambda serial, write=True: self.doors[serial],
                                where=self.where, clock=self.wire, sleep=self.wire.sleep, listen=0, **more)
        subject.pause = self.wire.pause
        return subject

    def alone(self, plays, end, wall=None, fans=None, **more):
        """A keeper handed this PC's own settings: `plays` (see spoken) is what they say, looked
        at a quarter of a second apart as the made-up clock passes each moment. With a first
        word at nought they are known as the keeper starts, as an app's settings are. `fans`:
        what says this PC's own fan number, asked at each of those looks."""
        now = {'playing': playing(*plays[0][1:]) if plays[0][0] <= 0 else None}

        def own():
            show = self.show if wall is None else None
            return self.watched(ownshow.Own(lambda: now['playing'], show, every=None, say=self.said.append, fans=fans,
                                            **({} if wall is None else {'wall': wall, 'stopwatch': self.wire})))

        def word(plays_now):
            now['playing'] = plays_now
            if self.owns and self.owns[-1].clock is not None:
                self.owns[-1].look()
        self.then += [(when, lambda plays_now=plays_now: word(plays_now)) for when, plays_now in spoken(plays, end)]
        return self.keeper(own=own, own_fans=fans, **more)

    def app(self, now):
        """The keeper as the app starts it (ownshow.keeper) in this folder, on these made-up hubs
        and their clock, with a stop of its own (stop). `now`: {'playing': what this PC plays},
        for a test to change, which then has owns[-1] look."""
        self.stop = threading.Event()                   # the app's own stop: what ends this keeper, and nothing else does
        subject = ownshow.keeper(self.where, lambda: now['playing'], self.stop, self.show, every=None, fans=lambda: now.get('fans'),
                                 find=lambda: dict.fromkeys(self.doors), open_door=lambda serial, write=True: self.doors[serial],
                                 clock=self.wire, sleep=self.wire.sleep, listen=0)
        made, subject.pause = subject.own, self.wire.pause
        subject.own = lambda: self.watched(made())
        return subject

    def watched(self, own):
        """An Own the keeper is about to be handed, kept (owns), with every change it hands on
        from here written down with the stopwatch then (took)."""
        look = own.look

        def looking():
            changed = look()
            if changed:
                self.took.append((self.wire.now, own.settings))
            return changed
        own.look = looking
        self.owns.append(own)
        return own

    def slave(self, plays, end, key, **more):
        """The same keeper as a slave that holds a pairing, told the same by a made-up line."""
        self.pair_now(key)
        self.then += self.beats(plays, end)
        return self.keeper(hear=self.hear, **more)

    def pair_now(self, key):
        pair.keep(pair.leader_key_file(self.where), key, '127.0.0.1')
        role.write('slave', self.where)

    def hear(self, key, bind, leader, port, mapper=None):
        self.lines.append(Line(self.wire))
        return self.lines[-1]

    def beats(self, plays, end):
        def come(settings):
            if self.lines:
                stood = self.lines[-1].settings
                self.lines[-1].beat(settings)
                if self.lines[-1].settings != stood:
                    self.took.append((self.wire.now, settings))
        return [(when, lambda settings=dict(leading.settings_of(plays_now, self.show), version='1.0.0'): come(settings))
                for when, plays_now in spoken(plays, end)]

    def log(self):
        return (self.where / 'keeper.log').read_text(encoding='utf-8')

    def still(self, door):
        return self.colour * (106 if door is self.a else 120)

    def followed_from(self, door):
        """The first frame that is not the still colour."""
        return next(at for at, frame in enumerate(door.frames) if frame != self.still(door))

    def row_of(self, door, classes=None):
        """What gives one hub's row its colours (rig.row_of), worked out here from what the
        keeper wrote down that it found and from the map in its folder. `classes`: the looks,
        {theme: a Look}; None for the repository's own."""
        found = json.loads((self.where / 'found.json').read_text(encoding='utf-8'))['hubs']
        rows = [[(device['name'], device['kind'], device['lights']) for device in hub['devices'] if device['lights']] for hub in found]
        looks = rig.Machine(rig.lights_of([device for row in rows for device in row], machine.read(self.where)), classes)
        serial = next(serial for serial, mine in self.doors.items() if mine is door)
        return rig.row_of(looks, [name for name, _, _ in rows[sorted(self.doors).index(serial)]])

    def pictured(self, door, row_of=follow.plain):
        """Every frame the hub was sent from the first that followed, each with the picture
        follow.py gives for the moment it was drawn at: [(the stopwatch then, the frame, the
        picture)]. The settings are taken as and when they were handed on (took)."""
        lights, mirror, took = len(self.still(door)) // 3, follow.Following(), list(self.took)
        out = []
        for frame, at in list(zip(door.frames, door.drawn))[self.followed_from(door):]:
            while took and took[0][0] <= at:
                mirror.take(took[0][1], SHOW + took.pop(0)[0])
            out.append((at, frame, mirror.frame(SHOW + at, lights, row_of)))
        return out


class Placed:
    """A made-up look that says in its colours what it was handed: red from where the map puts a
    light (its height in the case; 3 for a light nobody placed), green from the show time, blue
    from how long ago the theme was chosen."""

    def __init__(self, lights):
        self.lights = lights

    def frame(self, t, devices=None, chosen=None):
        return [((light.at[1] if light.at else 3.0) % 256.0, (40.0 * t) % 256.0, (10.0 * (t - chosen)) % 256.0)
                for light in self.lights if devices is None or light.device in devices]


class OnItsOwnTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.where, self.paired = folder / 'own', folder / 'slave'
        self.key = beatlink.new_key()
        self.networks = self.enterContext(mock.patch.object(pair, 'wired_networks', return_value=[('127.0.0.1', None)]))

    def looks(self, classes):
        """Only these themes have a look, whatever the repository holds (orchestratorgb/themes/<theme>/look.py)."""
        self.enterContext(mock.patch.object(rig, '_class', lambda theme: classes.get(theme)))
        return classes

    def same_bytes(self, alone, slave):
        """Every packet, every frame and the moment it was drawn at, every speed and Time Warp
        write: what the two runs' made-up hubs were sent is the same."""
        self.assertEqual(sorted(alone.doors), sorted(slave.doors))
        for serial, mine in alone.doors.items():
            theirs = slave.doors[serial]
            self.assertGreater(len(mine.frames), 300)
            for what in ('log', 'drawn', 'frames', 'speed_writes', 'warp_writes'):
                one, other = getattr(mine, what), getattr(theirs, what)
                differ = next((at for at, (x, y) in enumerate(zip(one, other)) if x != y), None)
                self.assertIsNone(differ, f'{what}: the two differ first at {differ}')
                self.assertEqual(len(one), len(other), what)

    def as_pictured(self, stand, door, row_of=follow.plain, least=300):
        """Every frame from the first that followed is follow.py's picture of its moment."""
        drawn = stand.pictured(door, row_of)
        self.assertGreater(len(drawn), least)
        wrong = next((at for at, frame, picture in drawn if frame != picture), None)
        self.assertIsNone(wrong, f'the frame drawn at {wrong} is not the picture of that show time')
        return drawn

    # The fans and the pump.

    def test_the_fans_and_the_pump_are_on_this_pcs_own_curves_exactly_as_when_it_plays_nothing(self):
        self.looks({})
        timetable = [(8, 35.0), (30, 27.0)]
        still = Stand(self.paired, timetable=timetable)
        still.keeper().run(seconds=70)                                          # handed nothing: the still colour
        self.assertIn(dict.fromkeys(PLAIN_B_FANS, 100), still.b.speed_writes)
        # its settings known as it starts, as an app's are, and known only a little later, as a master's beat is
        for known_at, where in ((0.0, self.where), (2.5, self.where.with_name('later'))):
            alone, asked = Stand(where, timetable=timetable), []
            subject = alone.alone([(known_at, 'ember', -100.0, 0.8)], end=70)
            alone.wire.then = sorted(alone.wire.then + [(20, lambda: asked.append((subject.dialled(), subject.stormed())))], key=lambda due: due[0])
            subject.run(seconds=70)
            self.assertGreater(len(alone.a.frames) - alone.followed_from(alone.a), 1000)
            self.assertEqual((alone.a.speed_writes, alone.b.speed_writes), (still.a.speed_writes, still.b.speed_writes), known_at)
            self.assertEqual(alone.a.speed_writes[:2], [{13: 70}, {1: 20, 2: 20, 3: 20, 13: 70}])     # the pump, then the fans from the coolant
            self.assertTrue(all(write[13] == 70 for write in alone.a.speed_writes))         # the pump in every write, where it always is
            self.assertEqual((alone.a.warp_writes, alone.b.warp_writes), (still.a.warp_writes, still.b.warp_writes))   # and no Time Warp
            self.assertEqual(asked, [(None, False)])                            # while it played: no dial, no Tornado Mode
            log = alone.log()
            self.assertNotIn('because a reading is missing', log)               # no fan was ever made loud for a reading not yet asked for
            self.assertNotIn("the master's dial", log)
            minute = next(line for line in log.splitlines() if 'following for' in line)
            self.assertRegex(minute, r'; frames over 50 ms late: \d+; its own settings were looked at \d+ times and had changed 0 times; read: the coolant ')
            self.assertNotIn('beats', minute)                                   # the words of a line to a master are not its words
            first = alone.followed_from(alone.a)
            self.assertGreaterEqual(first, 1)                                   # kept for a second with the still colour first, however early they are known
            self.assertGreaterEqual(alone.a.drawn[first], max(known_at, alone.a.drawn[0] + 0.8))
            if not known_at:
                self.assertEqual(first, 1)                                      # ... and for no longer: one look of the still colour, then the theme

    def test_on_hubs_with_no_cooler_the_fans_turn_at_this_pcs_own_fan_number_and_are_never_made_loud(self):
        """Most people's PC: a hub and some fans, no liquid cooler. There is no coolant to read
        there, and a reading that does not exist is not one that is missing: every fan turns
        at this PC's own number, from the first second, and a change of the number is sent
        by the keeper's own rule for a new speed (at once from two percent, else when it
        has stayed half a minute)."""
        self.looks({})
        stand, said, sent = Stand(self.where, 'b'), {'fans': 50}, {}            # six fans, no cooler
        count = lambda at: (at, lambda: sent.update({at: len(stand.b.speed_writes)}))
        stand.then += [(6.0, lambda: said.update(fans=80)), count(9.0), (12.0, lambda: said.update(fans=10)), count(15.0),
                       (18.0, lambda: said.update(fans=21)), count(40.0), count(47.0)]
        subject = stand.alone([(0.0, 'ember', -100.0, 0.8)], end=60, fans=lambda: said['fans'])
        subject.run(seconds=60)
        every = lambda percent: dict.fromkeys(PLAIN_B_FANS, percent)
        self.assertEqual(stand.b.speed_writes, [every(50), every(80), every(20), every(21)])    # never under the hub file's floor, 20
        self.assertEqual((linkhub.FAN_FLOOR, keeper.LOUD), (20, 70))
        self.assertEqual(sent, {9.0: 2, 15.0: 3, 40.0: 3, 47.0: 4})             # 80 and 20 at once; the one percent more when it had stayed
        self.assertLess(stand.b.log.index('speeds'), stand.b.log.index('colours'))      # the fans first, in the one second of still colour
        self.assertEqual(stand.b.frames[0], stand.still(stand.b))
        log = stand.log()
        self.assertIn("fans to 50 % by this PC's own fan number: no hub has a cooler, so there is no coolant to go by", log)
        self.assertNotIn('because a reading is missing', log)
        self.assertNotIn('at a coolant of', log)
        self.assertEqual(subject.cooled, False)
        self.as_pictured(stand, stand.b, least=1500)                            # and its lights play the theme all the while

    def test_a_keeper_that_is_told_no_number_holds_such_fans_at_70_as_the_keeper_run_by_itself_does(self):
        """Hubs with no cooler and nothing that says a fan number: the keeper's rule for a
        reading that is missing holds from its first second, as it does for the keeper
        run by itself, which is handed nothing at all. What the hub is told of its fans
        is the same in both."""
        self.looks({})
        stand, alone = Stand(self.where, 'b'), Stand(self.paired, 'b')
        stand.alone([(0.0, 'ember', -100.0, 0.8)], end=20).run(seconds=20)      # its own settings, and no number
        alone.keeper().run(seconds=20)                                          # handed nothing: `python -m orchestratorgb.engine.keeper`
        self.assertEqual(stand.b.speed_writes, alone.b.speed_writes)
        self.assertEqual(stand.b.speed_writes, [dict.fromkeys(PLAIN_B_FANS, 70)])
        for one in (stand, alone):
            self.assertIn('fans to 70 % because a reading is missing', one.log())
            self.assertNotIn('own fan number', one.log())
        self.as_pictured(stand, stand.b, least=500)                             # the lights play the theme all the same

    def test_a_hub_with_something_of_a_kind_nobody_has_heard_of_keeps_its_fans_at_70_whatever_the_number_says(self):
        """A kind the hub file has never heard of is given no speed and no role: it may be a
        liquid cooler. "No hub has a cooler" is then not known, so this PC's own fan
        number is not taken for what the fans turn at: they are held at 70 %, and the
        log says which channel it is."""
        self.looks({})
        stand = Stand(self.where, 'b')
        stand.b.plugged = {**stand.b.plugged, 20: (200, 0)}                     # a kind no table has
        self.assertNotIn(200, linkhub.KINDS)
        asked, shown = [], ownshow.Shown()
        stand.then += [(10.0, lambda: asked.append((shown.keeper.number(), shown.fans())))]
        subject = shown.keeper = stand.alone([(0.0, 'ember', -100.0, 0.8)], end=20, fans=lambda: 30)
        subject.run(seconds=20)
        self.assertEqual(stand.b.speed_writes, [dict.fromkeys(PLAIN_B_FANS, 70)])     # channel 20 is in no write: nothing of it is set
        self.assertEqual(asked, [(None, {'by': 'nothing', 'percent': 70})])     # and GET /v1/own says so
        self.assertEqual((subject.cooled, subject.unsure), (False, ((SERIAL_B, 20, 200),)))
        log = stand.log()
        self.assertIn('B400...00D6: channel 20 has a kind this program has never heard of (200): it may be a liquid cooler, '
                      "so this PC's own fan number is not used and the fans are held at 70 %", log)
        self.assertNotIn('own fan number: no hub has a cooler', log)
        self.as_pictured(stand, stand.b, least=500)                             # the lights play the theme all the same

    def test_such_fans_are_still_made_loud_when_their_speeds_stop_coming_and_go_back_to_the_number_when_they_come(self):
        """The loud rule is for a reading that should come and does not: the speeds are one."""
        self.looks({})
        stand, sent = Stand(self.where, 'b'), {}
        count = lambda at: (at, lambda: sent.update({at: [dict(write) for write in stand.b.speed_writes]}))
        stand.then += [(5.0, lambda: setattr(stand.b, 'speeds', bytes((0, 0, 8, 3)))), count(9.0),       # the hub refuses its speeds
                       (30.0, lambda: setattr(stand.b, 'speeds', PLAIN_B_SPEEDS))]
        stand.alone([(0.0, 'ember', -100.0, 0.8)], end=60, fans=lambda: 40).run(seconds=60)
        every = lambda percent: dict.fromkeys(PLAIN_B_FANS, percent)
        self.assertEqual(sent[9.0], [every(40)])                                # not yet: ten seconds without them have not passed
        self.assertEqual(stand.b.speed_writes, [every(40), every(70), every(40)])
        self.assertEqual(stand.log().count('because a reading is missing'), 1)

    def test_a_pc_that_follows_a_master_on_hubs_with_no_cooler_turns_its_fans_at_its_own_number_too(self):
        """The number is this PC's whoever's settings light its hubs. A master's dial goes with
        the coolant (it is never let under what a hot coolant asks), so it never reaches fans
        that have none. The app's keeper turns them at this PC's own number there as well;
        the keeper run by itself, which is told none, holds them at 70."""
        self.looks({})
        every = lambda percent: dict.fromkeys(PLAIN_B_FANS, percent)
        for told, wanted in ((True, [every(45), every(60)]), (False, [every(70)])):
            stand, said, own_asked = Stand(self.where.with_name(f'told-{told}'), 'b'), {'fans': 45}, []
            stand.then += [(4.0, lambda: stand.lines[-1].dialled(40)), (8.0, lambda: stand.lines[-1].dialled(40)),
                           (12.0, lambda: said.update(fans=60))]
            subject = stand.slave([(2.5, 'ember', -100.0, 0.8)], 20, self.key, own=lambda: own_asked.append('asked'),
                                  **({'own_fans': lambda: said['fans']} if told else {}))
            subject.run(seconds=20)
            self.assertEqual(stand.b.speed_writes, wanted, told)        # never the master's 40: that dial has no coolant to go with
            self.assertEqual((subject.cooled, len(stand.lines), own_asked), (False, 1, []))    # a master was followed all the while
            self.assertEqual('because a reading is missing' in stand.log(), not told)
            self.assertEqual("fans to 45 % by this PC's own fan number" in stand.log(), told)
            self.as_pictured(stand, stand.b, least=500)                 # and its lights are its master's, as ever

    def test_where_a_hub_has_a_cooler_this_pcs_fan_number_reaches_no_fan(self):
        """A hub with the cooler: the coolant decides, as ever. With a fan number handed, and
        changed on the way, and with none, every packet the hub is sent is the same, and
        sent at the same moment. With a second hub of fans alone beside it the coolant
        decides for that one too, and no fan of either is ever sent the number."""
        self.looks({})
        timetable = [(8, 35.0), (30, 27.0)]
        for which, where in (('a', 'one'), ('ab', 'two')):
            with_number = Stand(self.where.with_name('with-' + where), which, timetable=timetable)
            said, asked = {'fans': 81}, []
            with_number.then += [(20.0, lambda: said.update(fans=31)),
                                 (25.0, lambda: asked.append((subject.cooled, subject.number(), with_number.owns[-1].fans(None))))]
            subject = with_number.alone([(0.0, 'ember', -100.0, 0.8)], end=60, fans=lambda: said['fans'])
            subject.run(seconds=60)
            self.assertEqual(asked, [(True, None, 31)], which)          # the number is said, and it is not what these fans turn at
            for mine in with_number.doors.values():
                self.assertGreater(len(mine.frames), 1000)
                self.assertFalse({81, 31} & {percent for write in mine.speed_writes for percent in write.values()})
            self.assertNotIn('own fan number', with_number.log())
            if which == 'a':            # one hub: its clock is the one stopwatch, so two runs can be held packet for packet
                without = Stand(self.paired.with_name('without-' + where), which, timetable=timetable)
                without.alone([(0.0, 'ember', -100.0, 0.8)], end=60).run(seconds=60)
                for what in ('log', 'drawn', 'frames', 'speed_writes', 'warp_writes'):
                    self.assertEqual(getattr(with_number.a, what), getattr(without.a, what), what)
        self.assertIn(dict.fromkeys(PLAIN_B_FANS, 100), with_number.b.speed_writes)    # the coolant's own word for the other hub's fans, at 35 degrees

    # Who plays what.

    def test_a_slave_that_holds_a_pairing_follows_its_master_and_its_own_settings_are_never_looked_at(self):
        self.looks({})
        stand = Stand(self.where, 'a')
        stand.pair_now(self.key)
        asked = []
        stand.then += stand.beats([(2.5, 'beads', -50.0, 0.5)], end=12)
        subject = stand.keeper(hear=stand.hear, own=lambda: asked.append(stand.wire.now) or ownshow.Own(lambda: playing('ember', -100.0, 1.0), stand.show))
        subject.run(seconds=12)
        self.assertEqual(asked, [])                                             # though it looked for a pairing three times
        self.assertEqual(len(stand.lines), 1)
        self.as_pictured(stand, stand.a)                                        # its master's beads, at its master's brightness
        self.assertEqual(stand.took[0][1]['theme'], 'beads')
        plain = Stand(self.paired, 'a')                                         # and a slave whose keeper was handed nothing ...
        plain.slave([(2.5, 'beads', -50.0, 0.5)], 12, self.key).run(seconds=12)
        self.same_bytes(stand, plain)                                           # ... was sent the same, byte for byte
        log = stand.log()
        self.assertIn("this PC is a slave: listening for its master's beat", log)
        self.assertIn('following the master: 7A00...0041 a row of 106 lights', log)
        self.assertNotIn('own settings', log)
        self.assertNotIn('own-settings', [thread.name for thread in threading.enumerate()])

    def test_a_pc_paired_while_it_plays_its_own_gives_way_to_its_master_and_takes_its_own_up_again_when_the_pairing_goes(self):
        self.looks({})
        stand = Stand(self.where, 'a')
        surely = test_keeper.FollowTests.surely
        stand.then += [(6.0, surely(lambda: stand.pair_now(self.key))), (24.0, surely(lambda: role.write('single', stand.where)))]
        stand.then += stand.beats([(14.0, 'beads', 14.0, 0.5)], end=24)
        subject = stand.alone([(2.5, 'ember', -100.0, 1.0)], end=40, hear=stand.hear)
        subject.run(seconds=40)
        self.assertEqual((len(stand.owns), len(stand.lines)), (2, 1))
        self.assertTrue(stand.lines[0].stopped)
        log = stand.log()
        marks = [log.index(words) for words in (
            "playing this PC's own settings: 7A00...0041",
            "this PC's own settings are no longer played: this PC is a slave that holds a pairing, and its master comes first",
            "this PC is a slave: listening for its master's beat",
            'following the master: 7A00...0041',
            'told by the master: theme beads',
            'no longer listening for the master: this PC is no longer a slave with that pairing',
            'no master to follow: this PC plays its own settings')]
        self.assertEqual(marks[:6], sorted(marks[:6]))
        self.assertGreater(log.rindex('no master to follow: this PC plays its own settings'), marks[5])
        self.assertEqual((log.count("playing this PC's own settings"), log.count('following the master')), (2, 1))
        # Every frame is one of three: the still colour, its own ember, or its master's beads at half.
        own, theirs = follow.Following(), follow.Following()
        own.take(leading.settings_of(playing('ember', -100.0, 1.0), stand.show), SHOW)
        theirs.take(leading.settings_of(playing('beads', 14.0, 0.5), stand.show), SHOW)
        turns = []
        for frame, at in zip(stand.a.frames, stand.a.drawn):
            whose = ('the still colour' if frame == stand.still(stand.a) else 'its own' if frame == own.frame(SHOW + at, 106) else
                     "its master's" if frame == theirs.frame(SHOW + at, 106) else f'neither, at {at}')
            if not turns or turns[-1][0] != whose:
                turns.append([whose, at, 0])
            turns[-1][2] += 1
        # In turn: the still colour until its settings are known, its own, the still colour again (its
        # master had not said a word yet), its master's, one look of the still colour (the second in
        # which the fans are read and set before its own are played), and its own again.
        self.assertEqual([whose for whose, _, _ in turns],
                         ['the still colour', 'its own', 'the still colour', "its master's", 'the still colour', 'its own'])
        self.assertTrue(all(frames > 100 for _, _, frames in turns[1::2]), turns)
        self.assertEqual(turns[4][2], 1)
        self.assertGreater(turns[2][1], 6.0)                                    # not before it was paired
        self.assertGreaterEqual(turns[3][1], stand.lines[0].came[0])            # not before its master's first beat
        self.assertGreater(turns[4][1], 24.0)                                   # not before the pairing went
        self.assertEqual(stand.a.speed_writes[-1], {1: 20, 2: 20, 3: 20, 13: 70})       # and the fans were kept all the while
        self.assertNotIn('because a reading is missing', log)                   # no fan was made loud at a turn

    def test_the_stop_file_ends_it_every_hub_is_handed_back_and_nothing_of_it_is_left_running(self):
        self.looks({})
        stand = Stand(self.where)
        stand.then.append((10, lambda: (stand.where / 'keeper.stop').write_text('stop')))
        subject = stand.keeper(own=lambda: stand.owns.append(ownshow.Own(lambda: playing('ember', -100.0, 0.8), stand.show, every=0.01)) or stand.owns[-1])
        subject.run()                                                           # no end given: only the file stops it
        self.assertLess(stand.wire.now, 30)
        self.assertGreater(len(stand.a.frames) - stand.followed_from(stand.a), 100)
        self.assertEqual((stand.a.log[-1], stand.b.log[-1]), ('hand back', 'hand back'))
        self.assertTrue(stand.a.closed and stand.b.closed)
        self.assertNotIn('own-settings', [thread.name for thread in threading.enumerate()])     # its own thread has ended
        self.assertFalse((stand.where / 'keeper.stop').exists())
        self.assertIn("this PC's own settings are no longer played", stand.log())
        self.assertIn('the keeper has stopped; every hub it held was handed back', stand.log())

    def test_a_keeper_handed_a_stop_goes_by_it_alone_and_no_stop_file_stops_it_or_is_taken_away(self):
        self.looks({})
        stand, stop = Stand(self.where), threading.Event()
        stand.then += [(3.0, lambda: (stand.where / 'keeper.stop').write_text('stop')), (9.0, stop.set)]
        subject = stand.alone([(0.0, 'ember', -100.0, 0.8)], end=40, stop=stop)
        subject.run()                                                           # no end given
        self.assertGreater(stand.wire.now, 9.0)                                 # the stop file at three seconds did not end it
        self.assertLess(stand.wire.now, 30)
        self.assertTrue((stand.where / 'keeper.stop').exists())                 # and is still there for whom it was written
        self.assertEqual((stand.a.log[-1], stand.b.log[-1]), ('hand back', 'hand back'))
        self.assertTrue(stand.a.closed and stand.b.closed)
        self.assertIn('the keeper has stopped; every hub it held was handed back', stand.log())
        plain = Stand(self.paired)                                              # and with no hub to keep it still ends by its stop
        plain.doors.clear()
        stop.clear()
        plain.then.append((7.0, stop.set))
        plain.keeper(stop=stop).run()
        self.assertGreaterEqual(plain.wire.now, 7.0)
        self.assertLess(plain.wire.now, 30)
        self.assertIn('no hub is plugged in', plain.log())

    # The keeper run by itself, and the folder.

    def test_the_apps_keeper_finds_and_opens_its_hubs_by_the_hub_file_as_it_stands_when_each_is_asked_for(self):
        self.looks({})
        stand = Stand(self.where, 'a')
        subject = ownshow.keeper(stand.where, lambda: playing('ember', -100.0, 0.8), threading.Event(), stand.show, every=None,
                                 clock=stand.wire, sleep=stand.wire.sleep, listen=0)
        subject.pause = stand.wire.pause
        asked = []
        # stood behind the hub file only now, after the keeper was made, as the checks' made-up hub is
        with mock.patch.object(linkhub, 'hubs', lambda: asked.append('hubs') or dict.fromkeys(stand.doors)), \
                mock.patch.object(linkhub, 'door', lambda serial, write=True: asked.append(('door', write)) or stand.doors[serial]):
            subject.run(seconds=4)
        self.assertEqual(asked, ['hubs', ('door', True)])
        self.assertGreater(len(stand.a.frames) - stand.followed_from(stand.a), 100)
        self.assertEqual((stand.a.log[-1], stand.a.mode), ('hand back', 'hardware'))


# What the app's API says of them -------------------------------------------------------------

class ShownTests(unittest.TestCase):
    """ownshow.Shown, asked as the API's threads ask it, at made-up moments of a keeper's run."""

    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.where = folder / 'own'
        self.key = beatlink.new_key()
        self.enterContext(mock.patch.object(pair, 'wired_networks', return_value=[('127.0.0.1', None)]))
        self.classes = {'ember': Placed, 'beads': Placed}
        self.enterContext(mock.patch.object(rig, '_class', lambda theme: self.classes.get(theme)))
        self.shown = ownshow.Shown()
        self.asked = []

    def ask(self, stand, *more):
        """At a moment of the keeper's run: what Shown says then, and how far the hub's frames had come."""
        def asking():
            number = self.shown.standing_number()
            self.asked.append({'at': stand.wire.now, 'report': self.shown.report(), 'standing': self.shown.standing(),
                               'number': number, 'again': self.shown.standing_number(), 'frames': len(stand.a.frames)})
            for each in more:
                each()
        return asking

    def frames_are(self, stand, asked, until):
        """Every frame the hub was sent from the moment of an asking to `until` is the picture
        follow.py makes of what Shown said then, for the show time `ahead` gives: the settings,
        the ones before, the brightness it came from and when, on this PC's map."""
        said = asked['standing']
        mirror = follow.Following((said['settings'], said['before'], said['came_from'], said['since']))
        row_of, lights = stand.row_of(stand.a, self.classes), len(stand.still(stand.a)) // 3
        drawn = [(at, frame) for frame, at in list(zip(stand.a.frames, stand.a.drawn))[asked['frames']:] if at < until]
        self.assertGreater(len(drawn), 50)
        wrong = next((at for at, frame in drawn if frame != mirror.frame(said['ahead'] + at, lights, row_of)), None)
        self.assertIsNone(wrong, f'the frame drawn at {wrong} is not the picture of what the API said')

    def test_a_fault_the_keeper_does_not_know_ends_neither_the_worker_nor_the_app_and_the_keeper_starts_again(self):
        """A hub unplugged between being found and being opened: the hub file refuses the
        serial with an error which, were the keeper not to take it, would end the worker and,
        through app.py's rule for a worker that ends, the whole app."""
        stand = Stand(self.where, 'a')
        stop, opened, real = threading.Event(), [], ownshow.keeper

        def open_door(serial, write=True):
            opened.append(serial)
            if len(opened) > 4:                             # asked for again and again: this run ends here, whatever went wrong
                stop.set()
            if len(opened) == 1:
                linkhub.pick({}, serial)                    # the hub file's own refusal: no hub has that serial any more
            return stand.a

        def on_the_made_up_clock(*args, **more):
            subject = real(*args, **more)
            subject.pause = stand.wire.pause
            return subject
        stand.wire.then = [(6.0, stop.set)]
        with mock.patch.object(ownshow, 'keeper', on_the_made_up_clock), mock.patch.object(keeper, 'RETRY', 0.001), \
                self.assertLogs('orchestratorgb.engine.ownshow', level='WARNING') as journal:
            ownshow.run(stop, stand.where, lambda: playing('ember', -100.0, 0.8), stand.show, self.shown, every=None,
                        find=lambda: dict.fromkeys(stand.doors), open_door=open_door, clock=stand.wire, sleep=stand.wire.sleep,
                        listen=0)
        self.assertEqual(opened, [SERIAL_A, SERIAL_A])                          # asked for again, and then it was there
        self.assertGreater(len(stand.a.frames) - stand.followed_from(stand.a), 100)     # taken and lit from this PC's settings
        self.assertEqual((stand.a.log[-1], stand.a.mode), ('hand back', 'hardware'))
        said = [line for line in stand.log().splitlines() if 'the keeper ended on a fault and starts again' in line]
        self.assertEqual(len(said), 1, stand.log())
        self.assertIn('LookupError', said[0])
        self.assertIn(linkhub.short(SERIAL_A), said[0])
        self.assertIn('Traceback', stand.log())                                 # and where it was raised, under that line
        self.assertIn('in pick', stand.log())
        for words in (stand.log(), *journal.output):
            self.assertNotIn(SERIAL_A, words)                                   # no serial is written whole
        self.assertEqual(len(journal.output), 1)
        self.assertIn('ended on a fault (LookupError) and starts again', journal.output[0])
        self.assertIn(str(stand.where / 'keeper.log'), journal.output[0])


# In a Python of its own: what is loaded, and what is opened ----------------------------------

# Run in a fresh Python: a keeper on one made-up hub, by the real clocks, either handed nothing
# ('still') or as the app starts it, handed this PC's own settings ('own'). It runs until the hub
# has been sent the frames asked for (of the theme, for 'own'), then it is stopped: by its stop
# file, or, as the app starts it, by the stop it was handed.
# While it runs every socket event and every opening of a key or PIN file is written down
# (Python's own audit events). It prints what it saw, as JSON.
ALONE = r'''
import json, os, sys, threading, time
sys.path[:0] = {paths!r}
mode, folder, wanted = sys.argv[1], sys.argv[2], int(sys.argv[3])
tried, armed = [], [False]


def watch(event, args):
    if not armed[0]:
        return
    if event.startswith('socket.'):
        tried.append(event)
    elif event == 'open' and isinstance(args[0], (str, bytes)):
        name = os.path.basename(os.fsdecode(args[0]))
        if name.endswith('.key') or name == 'beat-pin':
            tried.append('opened ' + name)


sys.addaudithook(watch)
from orchestratorgb.engine import keeper
from test_linkhub import made_up_plain_a
door = made_up_plain_a()
door.slow = 0.004                                   # as long over a colour packet as a real hub: a frame of one packet each
how = dict(find=lambda: ['7A00MADEUPSERIALOFHUBA0000000041'], open_door=lambda serial, write=True: door, listen=0,
           sleep=lambda wait: time.sleep(min(wait, 0.02)))
ended = threading.Event()
if mode == 'own':
    from orchestratorgb.engine import ownshow
    began = time.monotonic()
    subject = ownshow.keeper(folder, lambda: ('cycle', began, 0.5, None, 0, None), ended, **how)
else:
    subject = keeper.Keeper(where=folder, **how)
still = bytes(keeper.SOFT_WHITE) * 106
send, counted = door.send, [0, 0, False]            # the frames counted, those of them that are not the still colour, stopped


def sending(sent):
    send(sent)
    for frame in door.frames:
        counted[0], counted[1] = counted[0] + 1, counted[1] + (frame != still)
    del door.frames[:], door.log[:]                 # counted, and not kept: nothing here grows with the run
    if counted[1 if mode == 'own' else 0] >= wanted and not counted[2]:
        counted[2] = True
        if mode == 'own':
            ended.set()
        else:
            with open(os.path.join(folder, 'keeper.stop'), 'w') as stop:
                stop.write('stop')


door.send = sending
armed[0] = True
subject.run(seconds=240)                            # ended by the frames sent, long before
armed[0] = False
print(json.dumps({{'tried': tried, 'modules': sorted(sys.modules), 'frames': counted[0], 'lit': counted[1],
                  'stopped': counted[2], 'handed back': door.mode == 'hardware',
                  'threads': sorted(thread.name for thread in threading.enumerate())}}))
'''

# What speaks over a network: Python's own, by the first part of a module's name, and this project's.
NETWORK = {'socket', '_socket', 'ssl', '_ssl', 'select', 'selectors', 'socketserver', 'asyncio', '_asyncio', 'http', 'urllib',
           'xmlrpc', 'ftplib', 'smtplib', 'poplib', 'imaplib', 'multiprocessing'}
OURS = {'logging.handlers', 'orchestratorgb.link.beatlink', 'orchestratorgb.link.pair', 'orchestratorgb.engine.api', 'orchestratorgb.engine.app', 'orchestratorgb.engine.engine',
        'orchestratorgb.page.fan_map', 'orchestratorgb.engine.timewarp', 'orchestratorgb.engine.telemetry', 'orchestratorgb.devices.psu', 'orchestratorgb.page.viewer_stream'}


class NoNetworkTests(unittest.TestCase):
    def run_alone(self, mode, folder, frames):
        done = subprocess.run([sys.executable, '-c', ALONE.format(paths=[str(ROOT / 'tests'), str(ROOT)]), mode, str(folder), str(frames)],
                              cwd=ROOT, capture_output=True, text=True, errors='replace', timeout=300)
        self.assertEqual(done.returncode, 0, done.stderr[-3000:])
        return json.loads(done.stdout.strip().splitlines()[-1])

    def test_playing_its_own_settings_opens_no_socket_reads_no_key_and_loads_no_network_code_the_keeper_had_not(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in ('still', 'own'):
            where = folder / name
            # a master with a slave paired, a PIN and a key of another time lying about: all made up here,
            # so that there is something to open that must not be
            role.write('master', where)
            pair.keep(pair.player_key_file('127.0.0.1', where), beatlink.new_key(), '127.0.0.1')
            pair.keep(pair.leader_key_file(where), beatlink.new_key(), '127.0.0.1')
            (where / 'beat-pin').write_text('made up\n', encoding='utf-8')
        still, own = self.run_alone('still', folder / 'still', 5), self.run_alone('own', folder / 'own', 200)
        self.assertEqual((still['lit'], still['stopped'], still['handed back']), (0, True, True))       # handed nothing: the still colour, as ever
        self.assertGreaterEqual(still['frames'], 5)
        self.assertGreaterEqual(own['lit'], 200)                                # handed its own settings: the theme
        self.assertGreater(own['frames'], own['lit'])                           # after the still colour of its first second
        self.assertEqual((own['stopped'], own['handed back']), (True, True))
        self.assertEqual(own['tried'], [])                                      # no socket made, bound or called; no key or PIN opened
        self.assertEqual(still['tried'], [])
        self.assertEqual([name for name in own['threads'] if name.startswith(('own-', 'keeper-', 'beat-'))], [])   # nothing of it left running
        added = set(own['modules']) - set(still['modules'])
        self.assertLessEqual({'orchestratorgb.engine.ownshow', 'orchestratorgb.link.leading', 'orchestratorgb.link.follow'}, added)
        self.assertEqual(sorted(name for name in added if name.split('.')[0] in NETWORK or name in OURS), [],
                         sorted(name for name in added if name.startswith('orchestratorgb')))
        # The module `socket` itself is no part of that claim: a keeper that plays nothing has it loaded
        # already, with the beat's files, because the map's file asks pair.py for this PC's folder
        # (machine.py). Loaded is not opened: the audit above is what says no socket was made.
        self.assertLessEqual({'socket', 'orchestratorgb.link.pair', 'orchestratorgb.link.beatlink'}, set(still['modules']))


if __name__ == '__main__':
    unittest.main()
