"""A PC that plays its own settings on its own hubs (ledlab/ownshow.py, and the keeper handed it).

The hubs are made up, and so is their clock: both are the keeper's own tests' (tests/test_keeper.py,
tests/test_linkhub.py), and no real time passes. What a keeper on its own shows is held against two
things: the same keeper standing as a slave that is told the same settings by a made-up line, byte
for byte what each made-up hub was sent, and the picture worked out here from follow.py and the
looks. One hub at a time where bytes are compared: its clock is then the one stopwatch, so both
runs draw at the same moments.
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

from ledlab import (__version__, beat, beatlink, boardlight, coolerscreen, follow, keeper, leading, linkhub, machine, ownshow, pair,
                    rig, role)
from ledlab.api import APIError, AppAPI
import test_boardlight
import test_keeper
from test_keeper import A_FANS, B_FANS, SERIAL_A, SERIAL_B, SHOW, Card, CardLine, MadeUpScreen, Master, Wire, degrees
from test_linkhub import A_SPEEDS, B_SPEEDS, B_TEMPERATURES, HUB_A, HUB_B, MadeUpHub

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

    def test_it_hands_on_at_the_start_and_after_that_only_what_changed(self):
        own = self.own().start()
        self.assertEqual(len(self.handed), 1)                                   # known at once, before any look of its thread's
        self.assertEqual([own.look() for _ in range(5)], [False] * 5)
        self.plays = playing('ember', 12.5, 0.6)                                # the brightness
        self.assertTrue(own.look())
        self.plays = playing('beads', 40.0, 0.6)                                # the theme
        self.assertTrue(own.look())
        self.plays = playing('beads', 55.0, 0.6)                                # the same theme, chosen again
        self.assertTrue(own.look())
        self.assertFalse(own.look())
        self.assertEqual([(told['theme'], told['theme_at'], told['brightness']) for told in self.handed],
                         [('ember', SHOW + 12.5, 0.8), ('ember', SHOW + 12.5, 0.6), ('beads', SHOW + 40.0, 0.6), ('beads', SHOW + 55.0, 0.6)])
        self.assertEqual(own.settings, self.handed[-1])
        self.assertEqual({name: own.numbers()[name] for name in ('looks', 'changes', 'unplayed')}, {'looks': 10, 'changes': 4, 'unplayed': 0})

    def test_while_nothing_is_played_nothing_is_handed_on(self):
        self.plays = None                                                       # telemetry.playing before anything plays
        own = self.own().start()
        self.assertFalse(own.look())
        self.assertEqual((self.handed, own.settings, self.said), ([], None, []))
        self.plays = playing('firefly', 3.0, 1.0)
        self.assertTrue(own.look())
        self.assertEqual(self.handed[0]['theme'], 'firefly')

    def test_settings_that_cannot_be_read_or_that_no_beat_could_carry_are_not_played_and_the_ones_before_stand(self):
        own = self.own().start()
        stood = dict(self.handed[0])
        for wrong in (playing('No Such Theme!', 12.5, 0.8),                    # a name no beat carries
                      playing(5, 12.5, 0.8), playing('ember', None, 0.8), playing('ember', 12.5, None),
                      playing('ember', 12.5, 'bright'), playing('ember', 1e300, 0.8), ('ember',), 'ember', 7):
            self.plays = wrong
            self.assertFalse(own.look(), wrong)
            self.assertEqual((self.handed, own.settings), ([stood], stood), wrong)

        def broken():
            raise OSError('the settings cannot be read')
        own.playing = broken
        self.assertFalse(own.look())
        self.assertEqual(own.settings, stood)
        self.assertEqual(own.numbers()['unplayed'], 10)
        own.playing = lambda: playing('beads', 20.0, 0.5)                       # and the next good ones are played
        self.assertTrue(own.look())
        self.assertEqual(self.handed[-1]['theme'], 'beads')

    def test_what_cannot_be_played_is_said_once_and_again_only_when_it_is_another_trouble(self):
        own = self.own().start()
        self.plays = playing('No Such Theme!', 12.5, 0.8)
        for _ in range(4):
            own.look()
        self.assertEqual(len(self.said), 1)
        self.assertIn("this PC's own settings cannot be played, and the ones before stand: ", self.said[0])
        self.plays = playing('ember', 12.5, 'bright')
        own.look()
        own.look()
        self.assertEqual(len(self.said), 2)
        self.plays = playing('ember', 12.5, 0.8)                                # mended
        own.look()
        self.plays = playing('ember', 12.5, 'bright')                           # and wrong in the same way again: said again
        own.look()
        self.assertEqual(len(self.said), 3)
        silent = ownshow.Own(lambda: playing('No Such Theme!', 1.0, 1.0), self.show, every=None)       # with nobody to tell
        self.assertFalse(silent.start().look())

    def test_time_warp_is_off_whatever_the_playing_says_of_it(self):
        self.plays = ('ember', 12.5, 0.8, ('color', (0, 110, 255)), 2, 30.0)   # the Time Warp page holding this PC's fans in a colour
        own = self.own().start()
        self.plays = ('ember', 12.5, 0.8, ('theme', ()), -3, 30.0)             # ... and on the theme's picture
        own.look()
        self.assertEqual(len(self.handed), 1)                                   # neither is a change here
        self.assertEqual({name: self.handed[0][name] for name in ('warp', 'warp_colour', 'warp_turn', 'warp_picture')},
                         {'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0, 'warp_picture': None})

    def test_it_says_this_pcs_own_fan_number_as_it_was_last_asked_and_nothing_where_none_is_said(self):
        said = {'fans': 50}
        own = self.own(fans=lambda: said['fans']).start()
        self.assertEqual(own.fans(keeper.DIAL_QUIET), 50)                       # known as it starts, as its settings are
        said['fans'] = 80
        self.assertEqual(own.fans(keeper.DIAL_QUIET), 50)                       # asked with a look, never on the keeper's own thread
        own.look()
        self.assertEqual(own.fans(keeper.DIAL_QUIET), 80)
        for number, kept in ((0, 0), (100, 100), (62.4, 62), (10, 10), (101, None), (-1, None), (float('nan'), None),
                             (float('inf'), None), (True, None), ('50', None), (None, None), ([50], None)):
            said['fans'] = number
            own.look()
            self.assertEqual(own.fans(keeper.DIAL_QUIET), kept, number)
        own.fan_number = lambda: 1 / 0                                          # what cannot be asked says nothing, and the looking goes on
        self.assertIs(own.look(), False)
        self.assertIsNone(own.fans(keeper.DIAL_QUIET))
        self.assertEqual(self.handed[-1]['theme'], 'ember')                     # the settings were handed on all the while
        self.assertEqual(self.said, [])

    def test_handed_no_fan_number_it_says_none_and_it_has_no_tornado_mode_and_no_line(self):
        own = self.own().start()
        self.assertIsNone(own.fans(keeper.DIAL_QUIET))                          # so the keeper does with the fans what it does by itself
        self.assertIs(own.tornado(), False)
        self.assertEqual(set(own.numbers()), {'looks', 'changes', 'unplayed', 'hand_on_failed'})       # and counts no beat: there is no line
        self.assertIs(own.own, True)
        self.assertFalse(hasattr(beatlink.Listener, 'own'))                     # which is how the keeper's log tells the two apart

    def test_a_hand_on_that_fails_is_counted_and_the_looking_goes_on(self):
        own = self.own()
        own.hand_on = mock.Mock(side_effect=ZeroDivisionError)
        own.start()
        self.plays = playing('beads', 20.0, 0.5)
        self.assertTrue(own.look())
        self.assertEqual(own.numbers()['hand_on_failed'], 2)
        self.assertEqual(own.settings['theme'], 'beads')

    def test_the_show_time_is_the_clock_it_was_handed_or_one_it_makes_at_the_start(self):
        own = self.own().start()
        self.assertIs(own.clock, self.show)
        self.now = 4.25
        self.assertEqual((own.clock.now(), own.clock.now(1.5)), (SHOW + 4.25, SHOW + 1.5))
        made = ownshow.Own(lambda: None, every=None, wall=lambda: beat.EPOCH + 1000.0, stopwatch=lambda: self.now)
        self.assertIsNone(made.clock)                                           # the wall clock is not read before the start
        made.start()
        self.now = 6.25
        self.assertEqual(made.clock.now(), 1002.0)

    def test_with_a_wall_clock_that_is_not_set_it_does_not_start(self):
        own = ownshow.Own(lambda: self.plays, every=0.001, wall=lambda: 0.0, stopwatch=lambda: self.now)
        own.hand_on = self.handed.append
        with self.assertRaises(ValueError) as refused:
            own.start()
        self.assertIn('wall clock is not between 2026 and 2126', str(refused.exception))
        self.assertEqual(self.handed, [])
        self.assertNotIn('own-settings', [thread.name for thread in threading.enumerate()])

    def test_it_looks_as_often_as_a_beat_brings_a_slave_its_masters_settings(self):
        self.assertEqual(ownshow.EVERY, beatlink.EVERY)

    def test_on_a_thread_of_its_own_it_looks_again_and_again_until_it_is_stopped(self):
        looked, changed = threading.Semaphore(0), threading.Event()

        def asked():
            looked.release()
            return self.plays
        own = ownshow.Own(asked, self.show, every=0.001)
        own.hand_on = lambda settings: (self.handed.append(settings), settings['theme'] == 'beads' and changed.set())
        with own:
            for _ in range(4):                                                  # the start's own look, and three of its thread's
                self.assertTrue(looked.acquire(timeout=30))
            self.assertIn('own-settings', [thread.name for thread in threading.enumerate()])
            self.plays = playing('beads', 20.0, 0.5)
            self.assertTrue(changed.wait(30))                                   # and a change is handed on from there
        self.assertNotIn('own-settings', [thread.name for thread in threading.enumerate()])
        after = own.numbers()['looks']
        self.assertEqual([told['theme'] for told in self.handed], ['ember', 'beads'])
        own.start().stop()                                                      # and it can be started again
        self.assertGreater(own.numbers()['looks'], after)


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
    hub A (four fans, the cooler and its cap: 180 lights), hub B (eleven fans: 184), or both."""

    def __init__(self, where, which='ab', timetable=()):
        self.where = Path(where)
        self.where.mkdir(parents=True, exist_ok=True)
        self.a = MadeUpHub(HUB_A, A_SPEEDS, degrees(27.0))
        self.b = MadeUpHub(HUB_B, B_SPEEDS, B_TEMPERATURES)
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
        return self.colour * (180 if door is self.a else 184)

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


MAP = {'case': '7000d', 'devices': {                # a map of the made-up hubs; B400-16 is left without a place
    '7A00-1': ('front-1', 'out', 0, 'outer'), '7A00-2': ('front-2', 'out', 90, 'outer'), '7A00-3': ('front-3', 'in', 180, 'outer'),
    '7A00-4': ('front-4', 'out', 270, 'outer'), '7A00-13': ('cpu', 'out', 0, 'outer'), '7A00-14': ('cpu-cap', 'out', 0, 'outer'),
    'B400-1': ('rear-1', 'out', 135, 'outer'), 'B400-2': ('top-1', 'out', 0, 'outer'), 'B400-3': ('top-2', 'in', 30, 'outer'),
    'B400-4': ('top-3', 'out', 0, 'outer'), 'B400-5': ('tray-1', 'out', 0, 'outer'), 'B400-6': ('tray-2', 'out', 45, 'outer'),
    'B400-7': ('tray-3', 'in', 0, 'outer'), 'B400-13': ('tray-4', 'out', 0, 'outer'), 'B400-14': ('top-1', 'in', 0, 'inner'),
    'B400-15': ('top-2', 'in', 0, 'inner')}}


def mapped(where):
    machine.write({'case': MAP['case'], 'devices': {name: dict(zip(('place', 'facing', 'turn', 'layer'), entry))
                                                    for name, entry in MAP['devices'].items()}}, where)


class OnItsOwnTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.where, self.paired = folder / 'own', folder / 'slave'
        self.key = beatlink.new_key()
        self.networks = self.enterContext(mock.patch.object(pair, 'wired_networks', return_value=[('127.0.0.1', None)]))

    def looks(self, classes):
        """Only these themes have a look, whatever the repository holds (ledlab/rig_<theme>.py)."""
        self.enterContext(mock.patch.object(rig, '_class', lambda theme: classes.get(theme)))
        return classes

    def both(self, plays, end, which='a', with_map=True):
        """The same settings played twice on fresh made-up hubs: by a keeper on its own that is
        handed them, with every way to a network refused, and by a slave that is told them."""
        alone, slave = Stand(self.where, which), Stand(self.paired, which)
        if with_map:
            mapped(alone.where)
            mapped(slave.where)
        with no_network() as tried:
            alone.alone(plays, end).run(seconds=end)
        self.assertEqual(tried, [])
        slave.slave(plays, end, self.key).run(seconds=end)
        self.assertEqual((len(alone.owns), len(slave.lines)), (1, 1))
        return alone, slave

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

    # What it shows.

    def test_a_theme_is_shown_by_its_look_on_this_pcs_map_frame_for_frame_as_a_slave_told_the_same_shows_it(self):
        classes = self.looks({'ember': Placed})
        alone, slave = self.both([(2.5, 'ember', -100.0, 0.8)], end=8)
        self.same_bytes(alone, slave)
        first = alone.followed_from(alone.a)
        self.assertEqual(set(alone.a.frames[:first]), {alone.still(alone.a)})   # the still colour until its settings are known
        drawn = self.as_pictured(alone, alone.a, alone.row_of(alone.a, classes))
        self.assertGreater(len({frame for _, frame, _ in drawn}), 50)           # and it moves
        # the look's own colours for this map, at this PC's brightness: red is where the map puts each light
        lights = rig.lights_of([('7A00-1', 'qx', 34)], machine.read(alone.where))
        at, frame, _ = drawn[100]
        self.assertEqual(frame[0:3 * 34:3], bytes(follow._byte(light.at[1] % 256.0 * 0.8) for light in lights))
        self.assertEqual(frame[1], follow._byte((40.0 * (SHOW + at)) % 256.0 * 0.8))          # green: the show time
        self.assertEqual(frame[2], follow._byte((10.0 * ((SHOW + at) - (SHOW - 100.0))) % 256.0 * 0.8))    # blue: since the theme was chosen
        self.assertNotEqual(frame, follow.Following((alone.took[0][1], None, 0.8, SHOW)).frame(SHOW + at, 180))    # not the plain picture
        log = alone.log()
        self.assertIn('no master to follow: this PC plays its own settings. The still colour first, until they are known and the fans are set', log)
        self.assertIn("playing this PC's own settings: 7A00...0041 a row of 180 lights", log)
        self.assertIn(f"this PC's own settings say: theme ember (chosen at show time {SHOW - 100:.3f}), brightness 0.80, Time Warp off", log)
        for word in ('following the master', 'told by the master', 'listening', 'slave'):
            self.assertNotIn(word, log)
        self.assertEqual(alone.said, [])
        self.assertIn('following the master: 7A00...0041 a row of 180 lights', slave.log())     # and the slave's words are as they were
        self.assertIn('told by the master: theme ember', slave.log())

    def test_the_repositorys_own_looks_light_a_mapped_pc_on_its_own_as_they_light_a_slave(self):
        for theme in rig.THEMES:
            self.assertIsNotNone(rig._class(theme), theme)                      # the three looks are there (ledlab/rig_<theme>.py)
        plays = [(2.5, 'ember', -100.0, 1.0), (4.5, 'beads', 4.5, 0.7), (7.0, 'firefly', 7.0, 0.9)]
        alone, slave = self.both(plays, end=10)
        self.same_bytes(alone, slave)
        drawn = self.as_pictured(alone, alone.a, alone.row_of(alone.a))
        plain = alone.pictured(alone.a)                                         # the plain picture, with no look
        self.assertGreater(sum(frame != picture for _, frame, picture in plain), 0.9 * len(drawn))
        self.assertNotIn('the look for', alone.log())                           # no look failed

    def test_a_change_of_theme_fades_as_a_slaves_does(self):
        classes = self.looks({'ember': Placed})                                 # ember by its look, beads by the plain picture
        alone, slave = self.both([(2.5, 'ember', -100.0, 1.0), (6.0, 'beads', 6.0, 1.0)], end=10)
        self.same_bytes(alone, slave)
        row_of = alone.row_of(alone.a, classes)
        drawn = self.as_pictured(alone, alone.a, row_of)
        ember, beads = alone.took[0][1], alone.took[1][1]
        self.assertEqual((beads['theme'], beads['theme_at']), ('beads', SHOW + 6.0))
        begins, ends = 6.0 + follow.ROLL, 6.0 + follow.ROLL + follow.FADE      # when a slave's fade begins and ends
        counted = {'before': 0, 'fading': 0, 'after': 0}
        for at, frame, _ in drawn:
            old = follow.picture(ember, None, SHOW + at, 180, row_of=row_of)
            new = follow.picture(beads, None, SHOW + at, 180, row_of=row_of)
            if at < begins - 0.01:
                self.assertEqual(frame, old, at)                                # the theme that stood, also once the next is known
                counted['before'] += 1
            elif at > ends + 0.01:
                self.assertEqual(frame, new, at)
                counted['after'] += 1
            elif begins + 0.05 < at < ends - 0.05:
                self.assertNotIn(frame, (old, new), at)                         # neither: each light on its way from one to the other
                counted['fading'] += 1
        self.assertTrue(all(count > 50 for count in counted.values()), counted)

    def test_a_change_of_brightness_eases_as_a_slaves_does(self):
        self.looks({})
        alone, slave = self.both([(2.5, 'ember', -100.0, 0.9), (6.0, 'ember', -100.0, 0.3)], end=8, with_map=False)
        self.same_bytes(alone, slave)
        drawn = self.as_pictured(alone, alone.a)
        (_, bright), (taken, dim) = alone.took
        easing = 0
        for at, frame, _ in drawn:
            at_most = follow.picture(bright, None, SHOW + at, 180)
            at_least = follow.picture(dim, None, SHOW + at, 180)
            if at < taken:
                self.assertEqual(frame, at_most, at)
            elif at >= taken + follow.EASE + 0.01:
                self.assertEqual(frame, at_least, at)
            elif taken + 0.02 < at < taken + follow.EASE - 0.02:
                self.assertNotIn(frame, (at_most, at_least), at)                # on its way down, never in one step
                self.assertTrue(all(low <= part <= high for low, part, high in zip(at_least, frame, at_most)), at)
                easing += 1
        self.assertGreater(easing, 10)

    def test_with_no_map_a_theme_without_a_look_is_the_plain_picture(self):
        self.looks({})
        alone, slave = self.both([(2.5, 'ember', -100.0, 0.8), (5.0, 'cycle', 5.0, 0.8)], end=8, which='b', with_map=False)
        self.assertFalse(machine.map_file(alone.where).exists())
        self.same_bytes(alone, slave)
        drawn = self.as_pictured(alone, alone.b)                                # follow.plain, each theme in its own colours
        self.assertEqual(len(drawn[0][1]), 3 * 184)
        self.assertIn("playing this PC's own settings: B400...00D6 a row of 184 lights", alone.log())

    def test_with_no_map_a_look_lights_what_nobody_placed_as_on_a_slave_with_no_map(self):
        classes = self.looks({'ember': Placed})
        alone, slave = self.both([(2.5, 'ember', -100.0, 1.0)], end=6, which='b', with_map=False)
        self.same_bytes(alone, slave)
        drawn = self.as_pictured(alone, alone.b, alone.row_of(alone.b, classes))
        self.assertEqual(set(drawn[0][1][0::3]), {3})                           # every light: one nobody placed

    def test_each_hub_is_its_own_row_and_the_log_says_whose_settings_they_are(self):
        self.looks({})
        alone = Stand(self.where)
        with no_network() as tried:
            alone.alone([(2.5, 'ember', -100.0, 0.8)], end=8).run(seconds=8)
        self.assertEqual(tried, [])
        for door, lights in ((alone.a, 180), (alone.b, 184)):
            first = alone.followed_from(door)
            self.assertGreater(len(door.frames) - first, 100)
            self.assertTrue(all(len(frame) == 3 * lights and frame != alone.still(door) for frame in door.frames[first:]))
        self.assertIn("playing this PC's own settings: 7A00...0041 a row of 180 lights; B400...00D6 a row of 184 lights", alone.log())
        self.assertEqual((alone.a.log[-1], alone.b.log[-1]), ('hand back', 'hand back'))
        self.assertEqual((alone.a.mode, alone.b.mode), ('hardware', 'hardware'))

    def test_the_card_the_coolers_screen_and_the_boards_light_follow_its_own_settings_where_a_keeper_is_handed_them(self):
        self.looks({})
        self.enterContext(mock.patch.object(coolerscreen, 'theme_loop', lambda theme: None))    # the themes' still pictures
        stand, screen, line, board = Stand(self.where, 'a'), MadeUpScreen(), CardLine(), test_boardlight.Door()
        subject = stand.alone([(2.5, 'ember', -100.0, 0.8)], end=8, open_screen=lambda: screen, open_card=lambda: Card(line),
                              open_board=lambda: boardlight.Light(board))
        subject.rest = lambda stop, seconds: time.sleep(0.0002)                 # their threads look as often as they can: no real time is to pass
        with no_network() as tried:
            subject.run(seconds=8)
        self.assertEqual(tried, [])
        self.assertEqual(screen.did[:2], [('show', coolerscreen.theme_picture('ember')), ('tell', coolerscreen.brightness(80))])
        self.assertEqual(screen.did[-1], ('close', False))                      # let go at the end: back to its own picture
        self.assertGreater(len(set(line.shown)), 10)                            # the card's five lights move with the theme
        self.assertGreater(len({bytes(sent[75:78]) for sent in board.took}), 10)        # and so does the board's one
        self.assertGreater(len(stand.a.frames) - stand.followed_from(stand.a), 300)     # and the hub at its own pace beside them
        log = stand.log()
        self.assertIn("the cooler's screen shows the picture of ember", log)
        self.assertIn("the cooler's screen is let go as this PC's own settings are no longer played", log)
        self.assertNotIn('the master', log)

    # The fans and the pump.

    def test_the_fans_and_the_pump_are_on_this_pcs_own_curves_exactly_as_when_it_plays_nothing(self):
        self.looks({})
        timetable = [(8, 35.0), (30, 27.0)]
        still = Stand(self.paired, timetable=timetable)
        still.keeper().run(seconds=70)                                          # handed nothing: the still colour
        self.assertIn(dict.fromkeys(B_FANS, 100), still.b.speed_writes)
        # its settings known as it starts, as an app's are, and known only a little later, as a master's beat is
        for known_at, where in ((0.0, self.where), (2.5, self.where.with_name('later'))):
            alone, asked = Stand(where, timetable=timetable), []
            subject = alone.alone([(known_at, 'ember', -100.0, 0.8)], end=70)
            alone.wire.then = sorted(alone.wire.then + [(20, lambda: asked.append((subject.dialled(), subject.stormed())))], key=lambda due: due[0])
            subject.run(seconds=70)
            self.assertGreater(len(alone.a.frames) - alone.followed_from(alone.a), 1000)
            self.assertEqual((alone.a.speed_writes, alone.b.speed_writes), (still.a.speed_writes, still.b.speed_writes), known_at)
            self.assertEqual(alone.a.speed_writes[:2], [{13: 70}, {1: 20, 2: 20, 3: 20, 4: 20, 13: 70}])     # the pump, then the fans from the coolant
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
        stand, said, sent = Stand(self.where, 'b'), {'fans': 50}, {}            # eleven fans, no cooler
        count = lambda at: (at, lambda: sent.update({at: len(stand.b.speed_writes)}))
        stand.then += [(6.0, lambda: said.update(fans=80)), count(9.0), (12.0, lambda: said.update(fans=10)), count(15.0),
                       (18.0, lambda: said.update(fans=21)), count(40.0), count(47.0)]
        subject = stand.alone([(0.0, 'ember', -100.0, 0.8)], end=60, fans=lambda: said['fans'])
        subject.run(seconds=60)
        every = lambda percent: dict.fromkeys(B_FANS, percent)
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
        alone.keeper().run(seconds=20)                                          # handed nothing: `python -m ledlab.keeper`
        self.assertEqual(stand.b.speed_writes, alone.b.speed_writes)
        self.assertEqual(stand.b.speed_writes, [dict.fromkeys(B_FANS, 70)])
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
        self.assertEqual(stand.b.speed_writes, [dict.fromkeys(B_FANS, 70)])     # channel 20 is in no write: nothing of it is set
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
                       (30.0, lambda: setattr(stand.b, 'speeds', B_SPEEDS))]
        stand.alone([(0.0, 'ember', -100.0, 0.8)], end=60, fans=lambda: 40).run(seconds=60)
        every = lambda percent: dict.fromkeys(B_FANS, percent)
        self.assertEqual(sent[9.0], [every(40)])                                # not yet: ten seconds without them have not passed
        self.assertEqual(stand.b.speed_writes, [every(40), every(70), every(40)])
        self.assertEqual(stand.log().count('because a reading is missing'), 1)

    def test_such_fans_turn_at_the_number_too_while_this_pcs_settings_cannot_be_played(self):
        """A wall clock that is not set: nothing stands in the listener's place, the hubs show
        the still colour, and the keeper asks what says the number directly. A number is
        this PC's whether or not a theme can be shown, and that no theme can is no reading
        that is missing (otherwise such fans would be at 70 until the clock is set)."""
        self.looks({})
        stand, said = Stand(self.where, 'b'), {'fans': 50}
        wall = lambda: 0.0 if stand.wire.now < 11 else beat.EPOCH + SHOW + stand.wire.now       # set right eleven seconds in
        stand.then += [(6.0, lambda: said.update(fans=64))]
        stand.alone([(0.5, 'ember', -100.0, 0.8)], end=24, wall=wall, fans=lambda: said['fans']).run(seconds=24)
        self.assertEqual(stand.b.speed_writes, [dict.fromkeys(B_FANS, 50), dict.fromkeys(B_FANS, 64)])
        log = stand.log()
        self.assertEqual(log.count("this PC's own settings are not played: this machine's wall clock is not between 2026 and 2126"), 1)
        self.assertNotIn('because a reading is missing', log)
        first = stand.followed_from(stand.b)
        self.assertGreater(stand.b.drawn[first], 11.0)                          # the still colour until the clock was set, then the theme
        self.assertGreater(len(stand.b.frames) - first, 300)
        # and a keeper that was handed no way to ask, as one made by hand may be, holds 70 until its settings stand
        other = Stand(self.paired, 'b')
        subject = other.alone([(0.5, 'ember', -100.0, 0.8)], end=8, wall=lambda: 0.0, fans=lambda: 50)
        subject.own_fans = None
        subject.run(seconds=8)
        self.assertEqual(other.b.speed_writes, [dict.fromkeys(B_FANS, 70)])

    def test_a_pc_that_follows_a_master_on_hubs_with_no_cooler_turns_its_fans_at_its_own_number_too(self):
        """The number is this PC's whoever's settings light its hubs. A master's dial goes with
        the coolant (it is never let under what a hot coolant asks), so it never reaches fans
        that have none. The app's keeper turns them at this PC's own number there as well;
        the keeper run by itself, which is told none, holds them at 70."""
        self.looks({})
        every = lambda percent: dict.fromkeys(B_FANS, percent)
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

    def test_the_number_is_the_same_before_a_masters_line_can_be_started_and_after(self):
        """The app starts before the network is up: a paired slave whose line cannot be started
        yet shows the still colour, and its fans (no cooler) are at this PC's own number.
        When the line comes they stay there: nothing is sent, and nothing is made loud
        (they never step to 70, or stay at 100, by when the line comes up)."""
        self.looks({})
        stand, up = Stand(self.where, 'b'), {'yet': False}

        def hear(key, bind, leader, port, mapper=None):
            if not up['yet']:
                raise OSError('the network is not up yet')
            return stand.hear(key, bind, leader, port, mapper)
        stand.pair_now(self.key)
        stand.then += [(7.0, lambda: up.update(yet=True))] + stand.beats([(12.0, 'ember', -100.0, 0.8)], 24)
        subject = stand.keeper(hear=hear, own=lambda: None, own_fans=lambda: 100)
        subject.run(seconds=24)
        self.assertEqual(stand.b.speed_writes, [dict.fromkeys(B_FANS, 100)])    # once, before the line and after
        self.assertEqual(len(stand.lines), 1)
        self.assertIn('not listening for the master: the network is not up yet', stand.log())
        self.assertNotIn('because a reading is missing', stand.log())
        self.assertGreater(len(stand.b.frames) - stand.followed_from(stand.b), 300)     # and the master was followed once it could be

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
        self.assertIn(dict.fromkeys(B_FANS, 100), with_number.b.speed_writes)    # the coolant's own word for the other hub's fans, at 35 degrees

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
        self.assertIn('following the master: 7A00...0041 a row of 180 lights', log)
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
            whose = ('the still colour' if frame == stand.still(stand.a) else 'its own' if frame == own.frame(SHOW + at, 180) else
                     "its master's" if frame == theirs.frame(SHOW + at, 180) else f'neither, at {at}')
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
        self.assertEqual(stand.a.speed_writes[-1], {1: 20, 2: 20, 3: 20, 4: 20, 13: 70})       # and the fans were kept all the while
        self.assertNotIn('because a reading is missing', log)                   # no fan was made loud at a turn

    def test_a_master_and_a_slave_that_holds_no_pairing_play_their_own_too(self):
        self.looks({})
        for at, (set_up, where) in enumerate(((lambda where: role.write('master', where), self.where),
                                              (lambda where: role.write('slave', where), self.paired))):
            stand = Stand(where, 'a')
            set_up(stand.where)
            with no_network() as tried:
                stand.alone([(2.5, 'ember', -100.0, 0.8)], end=6).run(seconds=6)
            self.assertEqual(tried, [], at)
            self.as_pictured(stand, stand.a, least=200)
            self.assertEqual(len(stand.owns), 1, at)

    def test_until_its_settings_are_known_it_is_the_keeper_as_it_was_packet_for_packet(self):
        plain = Stand(self.paired, timetable=[(3, 35.0)])
        plain.keeper().run(seconds=9)                                           # handed nothing
        waiting = Stand(self.where, timetable=[(3, 35.0)])
        subject = waiting.keeper(own=lambda: waiting.owns.append(ownshow.Own(lambda: None, waiting.show, every=None)) or waiting.owns[-1])
        subject.run(seconds=9)                                                  # handed settings that say nothing yet
        self.assertEqual(len(waiting.owns), 1)
        self.assertGreater(waiting.owns[0].numbers()['looks'], 0)
        self.assertEqual((waiting.a.log, waiting.b.log, waiting.a.frames, waiting.b.frames, waiting.a.speed_writes, waiting.b.speed_writes),
                         (plain.a.log, plain.b.log, plain.a.frames, plain.b.frames, plain.a.speed_writes, plain.b.speed_writes))
        self.assertEqual(set(waiting.b.frames), {waiting.still(waiting.b)})

    def test_a_wall_clock_that_is_not_set_is_said_once_the_fans_are_kept_and_it_plays_once_the_clock_is_set(self):
        self.looks({})
        stand = Stand(self.where, 'a', timetable=[(3, 35.0)])
        wall = lambda: 0.0 if stand.wire.now < 11 else beat.EPOCH + SHOW + stand.wire.now       # set right eleven seconds in
        with no_network() as tried:
            stand.alone([(0.5, 'ember', -100.0, 0.8)], end=24, wall=wall).run(seconds=24)
        self.assertEqual(tried, [])
        log = stand.log()
        self.assertEqual(log.count("this PC's own settings are not played: this machine's wall clock is not between 2026 and 2126"), 1)
        first = stand.followed_from(stand.a)
        self.assertGreater(stand.a.drawn[first], 11.0)                          # the still colour until then ...
        self.assertLess(stand.a.drawn[first], 17.0)                             # ... and its own settings at the next look, with no restart
        self.assertGreater(len(stand.a.frames) - first, 300)
        self.assertEqual({stand.a.speed_writes[-1][channel] for channel in A_FANS}, {50})       # the fans followed the coolant all the while
        self.assertGreater(len(stand.owns), 2)                                  # one tried at every look until one could start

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

    def test_settings_that_cannot_be_played_leave_the_still_colour_or_the_theme_before_and_the_fans_are_kept(self):
        self.looks({})
        stand = Stand(self.where, 'a')
        plays = [(0.0, 'No Such Theme!', -100.0, 0.8), (3.0, 'ember', -100.0, 0.8), (6.0, 'No Such Theme!', 6.0, 0.8)]
        stand.alone(plays, end=9).run(seconds=9)
        first = stand.followed_from(stand.a)
        self.assertGreaterEqual(stand.a.drawn[first], 3.0)                      # the still colour while nothing it says can be played
        self.as_pictured(stand, stand.a, least=500)                             # then ember, and on to the end under what cannot be
        self.assertEqual(len(stand.took), 1)
        self.assertEqual(len(stand.said), 2)                                    # each said once, though it was looked at every quarter second
        self.assertRegex(stand.said[0], r"^this PC's own settings cannot be played: ")     # with none before to stand
        self.assertRegex(stand.said[1], r"^this PC's own settings cannot be played, and the ones before stand: ")
        self.assertEqual({stand.a.speed_writes[-1][channel] for channel in A_FANS}, {20})      # and the fans were kept all the while

    # The keeper run by itself, and the folder.

    def test_the_keeper_run_by_itself_is_handed_nothing_and_shows_the_still_colour_as_it_did(self):
        with (mock.patch.object(keeper, 'Keeper') as made, mock.patch.object(keeper, 'folder', return_value=self.where),
              mock.patch.object(keeper, 'card_fans_left')):
            keeper.main(['--seconds', '0'])                                     # as a slave's Task Scheduler runs it
        self.assertNotIn('own', made.call_args.kwargs)
        self.assertNotIn('where', made.call_args.kwargs)                        # and in its own folder, keeper.folder()
        self.assertEqual(made.call_args.args, ())
        self.assertIsNone(keeper.Keeper(where=self.where).own)
        for part in ('single', 'master'):                                       # a slave's following is tests/test_keeper.py's
            stand = Stand(self.where)
            role.write(part, stand.where)
            with no_network() as tried:
                stand.keeper().run(seconds=7)
            self.assertEqual(tried, [])
            self.assertEqual((set(stand.a.frames), set(stand.b.frames)), ({stand.still(stand.a)}, {stand.still(stand.b)}))
            self.assertNotIn('own settings', stand.log())

    def test_the_keeper_the_app_starts_keeps_all_it_has_in_the_one_folder_it_is_given(self):
        classes = self.looks({'ember': Placed})
        stand = Stand(self.where, 'a')
        mapped(stand.where)
        (stand.where / 'keeper.json').write_text(json.dumps({'colour': [0, 0, 255]}))
        stand.colour = bytes((0, 0, 255))
        role.write('master', stand.where)
        (stand.where / 'keeper.stop').write_text('stop')                        # the keeper run by itself is told to stop, in the same folder
        now = {'playing': None}
        with mock.patch.object(keeper, 'folder', side_effect=AssertionError("the keeper's own folder was asked for")):
            subject = stand.app(now)
            self.assertEqual((subject.where, subject.pairing), (stand.where, stand.where))
            said = lambda: (now.update(playing=playing('ember', -100.0, 1.0)), stand.owns[-1].look())
            stand.wire.then = [(2.5, said), (6.0, stand.stop.set)]
            subject.run()                                                       # ended by the app's own stop, and by nothing else
        self.assertGreater(stand.wire.now, 6.0)                                 # the stop file there did not stop it ...
        self.assertLess(stand.wire.now, 30)
        self.assertEqual((stand.where / 'keeper.stop').read_text(), 'stop')     # ... and it did not take the other keeper's away
        self.assertEqual((stand.a.log[-1], stand.a.mode), ('hand back', 'hardware'))
        self.assertEqual(sorted(path.name for path in stand.where.iterdir()),
                         ['devices.json', 'found.json', 'keeper.json', 'keeper.log', 'keeper.stop', 'role.json'])
        self.assertGreater(stand.followed_from(stand.a), 1)                     # first the still colour of that folder's file ...
        self.as_pictured(stand, stand.a, stand.row_of(stand.a, classes), least=100)     # ... then the look on that folder's map
        self.assertEqual(subject.the_mapper().folder, stand.where)
        for no_folder in (None, ''):                                            # and it is never left to find a folder for itself,
            with self.assertRaises(ValueError):
                ownshow.keeper(no_folder, lambda: None, threading.Event())
        with self.assertRaises(ValueError):                                     # nor to go by a stop file
            ownshow.keeper(stand.where, lambda: None, None)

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

    def test_what_the_apps_keeper_cannot_play_is_said_in_its_log_and_the_theme_before_goes_on(self):
        self.looks({})
        stand = Stand(self.where, 'a')
        now = {'playing': playing('ember', -100.0, 0.8)}
        subject = stand.app(now)
        stand.wire.then = [(4.0, lambda: (now.update(playing=playing('No Such Theme!', 4.0, 0.8)), stand.owns[-1].look()))]
        subject.run(seconds=8)
        self.assertEqual(stand.log().count("this PC's own settings cannot be played, and the ones before stand: "), 1)
        self.assertEqual(stand.owns[0].settings['theme'], 'ember')
        self.as_pictured(stand, stand.a, least=500)                             # ember from its first second to its end

    def test_the_keeper_keeps_its_folder_where_it_was(self):
        home = self.where / 'home'
        with mock.patch.dict(os.environ, {'LOCALAPPDATA': str(self.where / 'data')}):
            self.assertEqual(keeper.folder(), self.where / 'data' / 'rgb-hardware')             # on Windows
        with mock.patch.dict(os.environ), mock.patch.object(Path, 'home', return_value=home):
            os.environ.pop('LOCALAPPDATA', None)
            self.assertEqual(keeper.folder(), home / '.local' / 'state' / 'rgb-hardware')       # anywhere else
            with mock.patch.object(Path, 'mkdir'):
                self.assertEqual(keeper.Keeper().where, keeper.folder())                         # a keeper that is given no folder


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

    def test_before_a_keeper_is_made_it_says_that_nothing_is_held(self):
        nothing = {'live': False, 'follows': None, 'map': None, 'standing': None, 'fans': None}
        self.assertEqual((self.shown.report(), self.shown.standing()), (nothing, None))
        number = self.shown.standing_number()
        self.assertEqual(self.shown.standing_number(), number)
        stand = Stand(self.where, 'a')
        self.shown.keeper = stand.app({'playing': playing('ember', -100.0, 0.8)})          # made, and not yet run
        self.assertEqual((self.shown.report(), self.shown.standing_number()), (nothing, number))

    def test_while_the_keeper_plays_this_pcs_own_settings_it_gives_the_map_and_what_the_lights_stand_on(self):
        stand = Stand(self.where, 'a')
        mapped(stand.where)
        now = {'playing': playing('ember', -100.0, 0.8)}
        subject = self.shown.keeper = stand.app(now)
        change = lambda: (now.update(playing=playing('beads', 6.0, 0.5)), stand.owns[-1].look())
        stand.wire.then = [(3.0, self.ask(stand)), (5.0, self.ask(stand)), (6.0, change), (6.05, self.ask(stand)),
                           (12.0, self.ask(stand)), (14.0, stand.stop.set)]
        subject.run()
        first, same, changed, later = self.asked
        after = {'report': self.shown.report(), 'number': self.shown.standing_number()}
        # the hubs: held while it ran, lit by this PC's own settings
        for asked in self.asked:
            self.assertEqual((asked['report']['live'], asked['report']['follows']), (True, 'own'), asked['at'])
            self.assertEqual(asked['report']['fans'], {'by': 'coolant'})        # this hub has the cooler: no number reaches its fans
            self.assertEqual(asked['report']['standing'], asked['standing'])
            self.assertEqual(asked['number'], asked['again'])                   # asked twice with nothing changed: the same number
        # the map: this PC's own file and what the keeper found, a device nobody placed with no place
        told = first['report']['map']
        self.assertEqual((told['case'], told['test'], told['test_device'], told['age']), ('7000d', '', '', 0.0))
        self.assertEqual([list(device) for device in told['devices']], [list(ownshow.DEVICE)] * len(told['devices']))
        self.assertEqual([(device['name'], device['kind'], device['lights']) for device in told['devices']],
                         [('7A00-1', 'qx', 34), ('7A00-2', 'qx', 34), ('7A00-3', 'qx', 34), ('7A00-4', 'qx', 34),
                          ('7A00-13', 'titan', 20), ('7A00-14', 'cap', 24), ('7A00-25', 'other', 0)])
        for device in told['devices']:
            entry = MAP['devices'].get(device['name'])
            self.assertEqual((device['place'], device['facing'], device['turn'], device['layer'], device['air']),
                             (*entry, None) if entry else (None,) * 5, device['name'])
        self.assertTrue(json.dumps(first['report'], allow_nan=False))           # nothing in it that the API cannot send
        # what the lights stand on: the keeper's own memory, in a master's words for a slave's
        self.assertEqual(list(first['standing']), ['ahead', 'settings', 'before', 'came_from', 'since'])
        self.assertEqual(first['standing']['ahead'], SHOW)                      # the show time less the stopwatch
        self.assertEqual((first['standing']['settings']['theme'], first['standing']['settings']['brightness'], first['standing']['before']),
                         ('ember', 0.8, None))
        made = leading.settings_of(playing('ember', -100.0, 0.8), stand.show)
        self.assertEqual(first['standing']['settings'], made)                   # a master's names for them, and no other:
        self.assertEqual(dict(made, version=__version__), stand.took[0][1])     # not the version a beat carries beside them
        self.assertLessEqual(set(made), set(changed['standing']['before']))
        self.assertNotIn('version', changed['standing']['before'])
        self.assertEqual((same['standing'], same['number']), (first['standing'], first['number']))
        self.assertEqual((changed['standing']['settings']['theme'], changed['standing']['before']['theme']), ('beads', 'ember'))
        self.assertNotEqual(changed['number'], first['number'])                 # a reader of the stream is told again
        self.assertEqual((later['standing'], later['number']), (changed['standing'], changed['number']))
        # ... and with the map it draws what the hub was sent: before the change, through its fade, and after
        self.frames_are(stand, first, until=6.0)
        self.frames_are(stand, changed, until=14.0)
        # once the app has stopped: nothing is held, the map as it was found stays
        self.assertEqual((after['report']['live'], after['report']['follows'], after['report']['standing']), (False, None, None))
        self.assertIsNone(after['report']['fans'])
        self.assertEqual(after['report']['map'], told)
        self.assertNotEqual(after['number'], later['number'])

    def test_a_pc_paired_as_a_slave_is_said_to_follow_its_master_and_what_it_says_draws_its_frames(self):
        stand = Stand(self.where, 'a')
        mapped(stand.where)
        subject = self.shown.keeper = stand.slave([(2.5, 'ember', -100.0, 0.8)], 12, self.key, own=lambda: self.fail('its own settings were asked for'))
        stand.wire.then = sorted(stand.then + [(1.0, self.ask(stand)), (5.0, self.ask(stand)), (9.0, self.ask(stand))], key=lambda due: due[0])
        stand.then = []
        subject.run(seconds=12)
        before, first, later = self.asked
        self.assertEqual((before['report']['live'], before['report']['follows'], before['standing']), (True, None, None))   # no beat yet
        self.assertEqual((first['report']['follows'], first['standing']['ahead']), ('master', SHOW))
        self.assertEqual((later['standing'], later['number']), (first['standing'], first['number']))
        self.assertNotEqual(first['number'], before['number'])
        self.frames_are(stand, first, until=12.0)

    def test_lights_that_gave_way_to_the_still_colour_are_not_said_to_stand_on_their_settings(self):
        """A picture that cannot be drawn: the keeper shows the still colour from then on
        (keeper.Keeper.gave_way), and the API must not go on saying the theme."""
        calls, drawn = [], follow.Following.frame

        def broken(following, show, *more):
            calls.append(show)
            if len(calls) > 40:
                raise ZeroDivisionError('a picture nobody foresaw')
            return drawn(following, show, *more)
        stand = Stand(self.where, 'a')
        mapped(stand.where)
        subject = self.shown.keeper = stand.app({'playing': playing('ember', -100.0, 0.8)})
        stand.wire.then = [(5.0, self.ask(stand)), (6.0, stand.stop.set)]
        with mock.patch.object(follow.Following, 'frame', broken):
            subject.run()
        later, = self.asked
        self.assertEqual(stand.took[0][1]['theme'], 'ember')                    # its settings were known and taken ...
        self.assertIsNotNone(subject.gave_way)                                  # ... and their picture could not be drawn
        self.assertIn('the lights give way and show the still colour again', stand.log())
        self.assertEqual((later['report']['live'], later['report']['follows'], later['standing']), (True, None, None))
        self.assertEqual(stand.a.frames[-1], stand.still(stand.a))

    def test_it_says_what_the_fans_go_by(self):
        """A hub of fans alone: by this PC's own number, as the percent the fans are sent;
        with no number known, by nothing, held at the keeper's 70. (A hub with the cooler:
        by the coolant, in the test of the map above.)"""
        stand = Stand(self.where, 'b')
        now = {'playing': playing('ember', -100.0, 0.8), 'fans': 50}
        subject = self.shown.keeper = stand.app(now)
        look = lambda: stand.owns[-1].look()
        stand.wire.then = [(3.0, self.ask(stand)), (4.0, lambda: (now.update(fans=10), look())), (6.0, self.ask(stand)),
                           (7.0, lambda: (now.update(fans=None), look())), (9.0, self.ask(stand)), (10.0, stand.stop.set)]
        subject.run()
        self.assertEqual([asked['report']['fans'] for asked in self.asked],
                         [{'by': 'number', 'percent': 50}, {'by': 'number', 'percent': 20}, {'by': 'nothing', 'percent': 70}])
        self.assertEqual([asked['report']['follows'] for asked in self.asked], ['own'] * 3)
        self.assertIsNone(self.shown.report()['fans'])                          # stopped: no hub is held
        self.assertTrue(json.dumps(self.asked[0]['report'], allow_nan=False))

    def test_on_a_pc_that_follows_a_master_it_says_that_masters_dial_while_it_keeps_coming(self):
        stand = Stand(self.where, 'a')                                          # the hub with the cooler
        stand.then += [(5.0, lambda: stand.lines[-1].dialled(40)), (6.0, self.ask(stand))]
        own_asked = []
        subject = self.shown.keeper = stand.slave([(2.5, 'ember', -100.0, 0.8)], 10, self.key, own=lambda: own_asked.append('asked'),
                                                  own_fans=lambda: 64)
        stand.wire.then = sorted(stand.wire.then + [(3.5, self.ask(stand))], key=lambda due: due[0])
        subject.run(seconds=10)
        before, during = self.asked
        self.assertEqual((before['report']['follows'], before['report']['fans']), ('master', {'by': 'coolant'}))
        self.assertEqual(during['report']['fans'], {'by': 'dial', 'percent': 40})
        self.assertIn({1: 40, 2: 40, 3: 40, 4: 40, 13: 70}, stand.a.speed_writes)       # as the fans were told, the pump with them
        self.assertNotIn(64, {percent for write in stand.a.speed_writes for percent in write.values()})   # never this PC's own number
        self.assertEqual(own_asked, [])                                         # and its own settings were never asked for

    def test_a_device_of_the_map_has_the_names_a_master_gives_a_slaves(self):
        slaves = leading.Slaves()
        copy = mock.Mock()
        copy.told.return_value = {'case': '7000d', 'test': '', 'test_device': '', 'age': 2.0,
                                  'devices': [beat.device('7A00-1 qx 34 front-1 out 0 outer intake')]}
        slaves.update({'192.0.2.7': mock.Mock(**{'numbers.return_value': {'live': True}})}, {'192.0.2.7': copy})
        self.assertEqual(list(slaves.report()[0]['map']['devices'][0]), list(ownshow.DEVICE))

    def test_a_show_clock_that_only_creeps_is_told_again_once_it_has_moved_a_millisecond(self):
        """A slave's clock eases toward its master's by half a millisecond a beat: a reader of
        the stream is not told four times a second for that."""
        class Listener:
            clock = mock.Mock()
        following = follow.Following()
        following.take(dict(leading.settings_of(playing('ember', 0.0, 1.0), clock(lambda: 0.0)), warp_picture=None), SHOW)
        self.shown.keeper = mock.Mock(holds=1, listener=Listener, following=following, mapper=None, gave_way=None, cooled=True,
                                      **{'number.return_value': None})
        Listener.clock.now.return_value = SHOW
        number = self.shown.standing_number()
        for creep in (0.0004, 0.0009, -0.0009):
            Listener.clock.now.return_value = SHOW + creep
            self.assertEqual(self.shown.standing_number(), number, creep)
            self.assertEqual(self.shown.standing()['ahead'], SHOW + creep)      # asked for, it is always as it stands
        Listener.clock.now.return_value = SHOW + 0.0011
        moved = self.shown.standing_number()
        self.assertNotEqual(moved, number)
        self.assertEqual(self.shown.standing_number(), moved)
        Listener.clock.now.assert_called_with(0.0)
        Listener.clock.now.return_value = None                                  # a line that has heard no beat: no show time
        self.assertEqual((self.shown.standing(), self.shown.report()['follows']), (None, None))
        self.assertNotEqual(self.shown.standing_number(), moved)

    def test_the_apps_worker_hands_the_keeper_to_what_the_api_asks(self):
        made, stop = mock.Mock(), threading.Event()
        with mock.patch.object(ownshow, 'keeper', return_value=made) as making:
            ownshow.run(stop, self.where, 'what plays', 'the clock', self.shown, 'the fan number', listen=0)
            ownshow.run(stop, self.where, 'what plays')                         # and without one it runs all the same
        self.assertIs(self.shown.keeper, made)
        self.assertEqual(making.call_args_list, [mock.call(self.where, 'what plays', stop, 'the clock', fans='the fan number', listen=0),
                                                 mock.call(self.where, 'what plays', stop, None, fans=None)])
        self.assertEqual(made.run.call_count, 2)                                # a keeper that ends by itself is not started again

    def test_a_fault_the_keeper_does_not_know_ends_neither_the_worker_nor_the_app_and_the_keeper_starts_again(self):
        """A hub unplugged between being found and being opened: the hub file refuses the
        serial with an error which, were the keeper not to take it, would end the worker and,
        through app.py's rule for a worker that ends, the whole app."""
        stand = Stand(self.where, 'a')
        mapped(stand.where)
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
                self.assertLogs('ledlab.ownshow', level='WARNING') as journal:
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

    def test_a_fault_that_comes_again_and_again_is_written_each_time_and_said_in_the_apps_log_once(self):
        made, stop = mock.Mock(), threading.Event()
        made.where = self.where

        def fails():
            if made.run.call_count == 4:
                stop.set()
            raise RuntimeError('a fault of its own, at 7A00MADEUPSERIALOFHUBA0000000041 and AttributeError')
        made.run.side_effect = fails
        with mock.patch.object(ownshow, 'keeper', return_value=made), mock.patch.object(keeper, 'RETRY', 0.001), \
                self.assertLogs('ledlab.ownshow', level='WARNING') as journal:
            ownshow.run(stop, self.where, 'what plays')                         # and it ends when the app stops
        self.assertEqual((made.run.call_count, made.log.call_count, len(journal.output)), (4, 4, 1))
        written = made.log.call_args.args[0]
        self.assertIn("RuntimeError('a fault of its own, at 7A00...0041 and AttributeError')", written)   # only a serial is cut short
        self.assertNotIn(SERIAL_A, written)
        self.assertIn('raise RuntimeError', written)                            # where it was raised

    def test_the_api_answers_with_it_and_says_null_on_a_pc_that_has_no_such_hubs(self):
        state, telemetry = mock.Mock(), mock.Mock()
        self.assertEqual(AppAPI(state, telemetry).dispatch('GET', '/v1/own'), (200, {'own': None}))
        self.assertEqual(AppAPI(state, telemetry, own=self.shown).dispatch('GET', '/v1/own'),
                         (200, {'own': {'live': False, 'follows': None, 'map': None, 'standing': None, 'fans': None}}))
        self.assertIn('/v1/own', AppAPI(state, telemetry).dispatch('GET', '/v1')[1]['endpoints'])
        with self.assertRaises(APIError) as refused:
            AppAPI(state, telemetry, own=self.shown).dispatch('PUT', '/v1/own', {'live': True})     # nothing here sets anything
        self.assertEqual(refused.exception.status, 404)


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
from ledlab import keeper
from test_linkhub import A_SPEEDS, A_TEMPERATURES, HUB_A, MadeUpHub
door = MadeUpHub(HUB_A, A_SPEEDS, A_TEMPERATURES)
door.slow = 0.004                                   # as long over a colour packet as a real hub: some 120 frames a second
how = dict(find=lambda: ['7A00MADEUPSERIALOFHUBA0000000041'], open_door=lambda serial, write=True: door, listen=0,
           sleep=lambda wait: time.sleep(min(wait, 0.02)))
ended = threading.Event()
if mode == 'own':
    from ledlab import ownshow
    began = time.monotonic()
    subject = ownshow.keeper(folder, lambda: ('cycle', began, 0.5, None, 0, None), ended, **how)
else:
    subject = keeper.Keeper(where=folder, **how)
still = bytes(keeper.SOFT_WHITE) * 180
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
OURS = {'logging.handlers', 'ledlab.beatlink', 'ledlab.pair', 'ledlab.api', 'ledlab.app', 'ledlab.engine',
        'ledlab.fan_map', 'ledlab.timewarp', 'ledlab.telemetry', 'ledlab.psu', 'ledlab.viewer_stream'}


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
        self.assertLessEqual({'ledlab.ownshow', 'ledlab.leading', 'ledlab.follow'}, added)
        self.assertEqual(sorted(name for name in added if name.split('.')[0] in NETWORK or name in OURS), [],
                         sorted(name for name in added if name.startswith('ledlab')))
        # The module `socket` itself is no part of that claim: a keeper that plays nothing has it loaded
        # already, with the beat's files, because the map's file asks pair.py for this PC's folder
        # (machine.py). Loaded is not opened: the audit above is what says no socket was made.
        self.assertLessEqual({'socket', 'ledlab.pair', 'ledlab.beatlink'}, set(still['modules']))


if __name__ == '__main__':
    unittest.main()
