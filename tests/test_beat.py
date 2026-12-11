"""The beat's messages and clocks (orchestratorgb/link/beat.py), with made-up stopwatches: no network,
no device, the same on both PCs.

The checker is the door a player opens to its leader, so most of this file throws lines
at it (a leader opens none: a player says nothing, and a leader reads
nothing a player sends): a long list of bad ones, each refused for its own reason,
then a few thousand made up at random (seeded), each of which must end in a clean refusal
or a clean message. The clocks are run on a made-up network: a leader and a player, each
with its own stopwatch, a trip of 0.3 ms with a little jitter, and the troubles the
player's clock was built to ride out. No beat says its trip (nothing comes back
to measure it by), so the player runs behind the leader by the trip and no more.
"""
from datetime import datetime, timezone
import json
import random
import time
import tracemalloc
import unittest

from orchestratorgb.link import beat

GOOD_BEAT = dict(name='beat', number=7, show=1000.5, trip=0.0003, theme='ember', theme_at=990.0,
                 brightness=0.8, warp=False, warp_colour=[0, 0, 0], warp_turn=0, version='1.0.0')
GONE = object()


def written(fields, **changes):
    """A message's line as the builders write it, with some fields changed (GONE: left out)."""
    fields = dict(fields, **changes)
    fields = {key: value for key, value in fields.items() if value is not GONE}
    return (json.dumps(fields, separators=(',', ':')) + '\n').encode()


def a_beat(**changes):
    return written(GOOD_BEAT, **changes)


def raw_beat(text):
    """A beat whose one field is written by hand: `text` takes the place of the brightness."""
    return a_beat(brightness=0.25).replace(b'"brightness":0.25', b'"brightness":' + text.encode())


class ShowTimeTests(unittest.TestCase):
    def test_the_show_time_counts_from_2026_01_01_utc(self):
        self.assertEqual(beat.EPOCH, datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp())

    def test_the_leaders_clock_reads_the_wall_clock_once_and_then_counts_with_its_stopwatch(self):
        reads, wall = [], [beat.EPOCH + 1000.0]
        stopwatch = [50.0]

        def read_wall():
            reads.append(1)
            return wall[0]
        clock = beat.ShowClock(read_wall, lambda: stopwatch[0])
        self.assertEqual(clock.now(), 1000.0)
        last = clock.now()
        for step in range(1, 2001):
            wall[0] += 3600.0 * (-1) ** step        # the wall clock set back and forth, an hour each time
            stopwatch[0] += 0.01
            now = clock.now()
            self.assertAlmostEqual(now - last, 0.01, delta=1e-9)    # never jumps: only the stopwatch counts
            last = now
        self.assertAlmostEqual(last, 1020.0, delta=1e-6)
        self.assertEqual(len(reads), 1)
        self.assertEqual(clock.now(at=60.0), 1010.0)    # or at a stopwatch reading handed in

    def test_a_leader_whose_wall_clock_is_before_2026_leads_nothing(self):
        with self.assertRaises(ValueError):
            beat.ShowClock(lambda: beat.EPOCH - 1.0, lambda: 0.0)
        with self.assertRaises(ValueError):
            beat.ShowClock(lambda: beat.EPOCH + beat.SHOW_MOST + 1.0, lambda: 0.0)
        with self.assertRaises(ValueError):
            beat.ShowClock(lambda: float('nan'), lambda: 0.0)


class BuilderTests(unittest.TestCase):
    def test_each_message_reads_back_as_it_was_written(self):
        line = beat.beat(7, 1000.5, 0.0003, 'ember', 990.0, 0.8, False, (0, 0, 0), 0, '1.0.0')
        self.assertEqual(line, a_beat())
        self.assertEqual(beat.from_leader(line), dict(GOOD_BEAT, warp_colour=(0, 0, 0)))

    def test_a_line_is_one_compact_line_well_under_the_size(self):
        for line in (a_beat(), beat.test('split', 'AB12-3', 10), beat.entry('AB12-3', 'front-2', 'out', 90, 'outer'),
                     beat.forget('AB12-3'), beat.air('AB12-3', 'intake')):
            self.assertTrue(line.endswith(b'\n'))
            self.assertEqual(line.count(b'\n'), 1)
            self.assertNotIn(b' ', line)
            self.assertLess(len(line), 300)

    def test_the_largest_beat_there_can_be_is_well_under_the_size_too(self):
        line = beat.beat(beat.COUNT_MOST, beat.SHOW_MOST - 0.123456789, 0.987654321, 'a' * 32,
                         beat.SHOW_MOST - 1e-6, 0.123456789, True, (255, 255, 255), -3, 'v' * 40)
        self.assertLess(len(line), 400)

    def test_the_show_time_goes_through_to_the_last_bit(self):
        for show in (0.0, 27_500_000.123456789, 1e9 + 1 / 3, beat.SHOW_MOST):
            self.assertEqual(beat.from_leader(a_beat(show=show))['show'], show)

    def test_a_builder_refuses_what_the_other_side_would(self):
        good = (7, 1000.5, 0.0003, 'ember', 990.0, 0.8, False, (0, 0, 0), 0, '1.0.0')
        for at, bad in ((0, -1), (1, float('nan')), (2, 1.5), (3, 'Ember'), (5, 2), (6, 1), (7, (0, 0, 256)),
                        (8, 4), (9, 'a b')):
            with self.subTest(field=beat.FIELDS['beat'][at][0]), self.assertRaises(beat.Refused):
                beat.beat(*good[:at], bad, *good[at + 1:])

    def test_the_settings_are_the_beats_and_nothing_of_the_time(self):
        self.assertEqual(beat.settings(beat.from_leader(a_beat())),
                         {'theme': 'ember', 'theme_at': 990.0, 'brightness': 0.8, 'warp': False,
                          'warp_colour': (0, 0, 0), 'warp_turn': 0, 'version': '1.0.0'})

    def test_every_theme_of_the_app_is_a_name_a_beat_can_carry(self):
        from orchestratorgb.themes.anims import SCENES
        for name in SCENES:
            with self.subTest(theme=name):
                self.assertEqual(beat.from_leader(a_beat(theme=name))['theme'], name)

    def test_the_blades_way_has_the_places_the_app_holds(self):
        try:
            from orchestratorgb.devices.deck import warp_page
        except ModuleNotFoundError as missing:  # the deck's pictures need Pillow: anything else fails
            if (missing.name or '').split('.')[0] != 'PIL':
                raise
            self.skipTest(f'warp_page does not load here: {missing}')
        self.assertEqual(beat.TURN_MOST, warp_page.MOST)
        for turn in range(-warp_page.MOST, warp_page.MOST + 1):
            self.assertEqual(beat.from_leader(a_beat(warp_turn=turn))['warp_turn'], turn)

    def test_the_colours_of_the_time_warp_page_go_through(self):
        try:
            from orchestratorgb.devices.deck import warp_menu
        except ModuleNotFoundError as missing:  # Pillow, as above: anything else fails
            if (missing.name or '').split('.')[0] != 'PIL':
                raise
            self.skipTest(f'warp_menu does not load here: {missing}')
        for name, rgb in warp_menu.COLORS.values():
            with self.subTest(colour=name):
                self.assertEqual(beat.from_leader(a_beat(warp=True, warp_colour=list(rgb)))['warp_colour'], rgb)

    def test_a_line_of_exactly_the_size_is_taken_and_one_byte_more_is_not(self):
        line = a_beat()
        whole = line[:-2] + b' ' * (beat.MOST - len(line)) + b'}\n'
        self.assertEqual(len(whole), beat.MOST)
        self.assertEqual(beat.from_leader(whole)['theme'], 'ember')
        with self.assertRaisesRegex(beat.Refused, 'longer than 4096 bytes'):
            beat.from_leader(whole[:-2] + b' }\n')


# Every bad line and the reason it must be refused for, as a player reads it (nothing else
# reads a line: a leader reads nothing a player sends).
BAD = [
    # the line itself
    ('a line over the size', a_beat()[:-2] + b' ' * beat.MOST + b'}\n', 'longer than 4096 bytes'),
    ('no newline at the end', a_beat()[:-1], 'not one line ending in a newline'),
    ('two lines in one', a_beat() + a_beat(), 'not one line ending in a newline'),
    ('an empty line', b'\n', 'not JSON'),
    ('nothing at all', b'', 'not one line ending in a newline'),
    ('a string, not bytes', a_beat().decode(), 'not bytes'),
    ('None', None, 'not bytes'),
    ('bytes that are not UTF-8', b'{"name":"hello"}\xff\n', 'not UTF-8'),
    ('a surrogate written as UTF-8', b'{"name":"he\xed\xa0\x80llo"}\n', 'not UTF-8'),
    ('a bracket written the long way', b'\xc1\xbb"name":"hello"}\n', 'not UTF-8'),
    ('UTF-16', '{"name":"hello"}'.encode('utf-16-be') + b'\n', 'not JSON'),
    ('a byte order mark first', '\ufeff{"name":"hello"}\n'.encode(), 'not JSON'),
    ('words, not JSON', b'beat please\n', 'not JSON'),
    ('half an object', b'{"name":"hello"\n', 'not JSON'),
    ('something after the object', b'{"name":"hello"} 7\n', 'not JSON'),
    ('a control character in a string', b'{"name":"hel\x01lo"}\n', 'not JSON'),
    ('JSON with single quotes', b"{'name':'hello'}\n", 'not JSON'),
    # one JSON object, and nothing nested where nothing belongs
    ('a list', b'[]\n', 'not one JSON object'),
    ('a string', b'"beat"\n', 'not one JSON object'),
    ('a number', b'7\n', 'not one JSON object'),
    ('null', b'null\n', 'not one JSON object'),
    ('two objects', b'{"name":"hello"}{"name":"hello"}\n', 'nesting where none belongs'),
    ('an object in a field', a_beat(warp={'on': True}), 'nesting where none belongs'),
    ('a list in a field beside the colour', a_beat(brightness=[1]), 'nesting where none belongs'),
    ('a list in the colour', a_beat(warp_colour=[[0], 0, 0]), 'nesting where none belongs'),
    ('lists two thousand deep', b'[' * 2000 + b']' * 2000 + b'\n', 'nesting where none belongs'),
    ('lists four thousand deep, never closed', b'[' * 4000 + b'\n', 'nesting where none belongs'),
    ('objects deep', b'{"a":' * 600 + b'1' + b'}' * 600 + b'\n', 'nesting where none belongs'),
    ('a field twice', b'{"name":"hello","name":"hello"}\n', 'a field twice'),
    ('the number twice', b'{"name":"echo","number":1,"number":2,"show":3}\n', 'a field twice'),
    # the name
    ('no name', b'{"number":1,"show":2}\n', 'no name'),
    ('a name that is a number', b'{"name":7}\n', 'an unknown name'),
    ('a name that is a list', b'{"name":["beat"]}\n', 'an unknown name'),
    ('a name never heard of', b'{"name":"poke"}\n', 'an unknown name'),
    ('a command for a name', b'{"name":"run"}\n', 'an unknown name'),
    ('a name in capitals', b'{"name":"BEAT"}\n', 'an unknown name'),
    ('colours, once kept for the map and never made a message', b'{"name":"colours"}\n', 'an unknown name'),
    # the map: what the leader may say
    ('an entry with nothing in it', b'{"name":"entry"}\n', 'device missing'),
    ('a test picture nobody made', b'{"name":"test","picture":"fire","device":"","minutes":5}\n', 'picture: not a test picture'),
    ('a test picture that is a colour', b'{"name":"test","picture":[255,0,0],"device":"","minutes":5}\n', 'picture: not a string'),
    ('a test for a device that is a path', b'{"name":"test","picture":"one","device":"../x","minutes":5}\n', "device: not a device's name, or nothing"),
    ('a test with no end', b'{"name":"test","picture":"all","device":"","minutes":0}\n', 'minutes: out of its range'),
    ('a test for a day', b'{"name":"test","picture":"all","device":"","minutes":1440}\n', 'minutes: out of its range'),
    ('a test for half a minute', b'{"name":"test","picture":"all","device":"","minutes":0.5}\n', 'minutes: not a whole number'),
    ('an entry for a device in small letters', b'{"name":"entry","device":"ab12-3","place":"front-2","facing":"out","turn":0,"layer":"outer"}\n', "device: not a device's name"),
    ('an entry for no device', b'{"name":"entry","device":"","place":"front-2","facing":"out","turn":0,"layer":"outer"}\n', "device: not a device's name"),
    ('an entry whose place is a path', b'{"name":"entry","device":"AB12-3","place":"../../x","facing":"out","turn":0,"layer":"outer"}\n', 'place: not a place by its name'),
    ('an entry whose place is long', b'{"name":"entry","device":"AB12-3","place":"front-2-and-more","facing":"out","turn":0,"layer":"outer"}\n', 'place: not a place by its name'),
    ('an entry facing sideways', b'{"name":"entry","device":"AB12-3","place":"front-2","facing":"up","turn":0,"layer":"outer"}\n', 'facing: not out or in'),
    ('an entry turned a whole turn', b'{"name":"entry","device":"AB12-3","place":"front-2","facing":"out","turn":360,"layer":"outer"}\n', 'turn: out of its range'),
    ('an entry turned half a degree', b'{"name":"entry","device":"AB12-3","place":"front-2","facing":"out","turn":0.5,"layer":"outer"}\n', 'turn: not a whole number'),
    ('an entry in a third layer', b'{"name":"entry","device":"AB12-3","place":"front-2","facing":"out","turn":0,"layer":"middle"}\n', 'layer: not outer or inner'),
    ('an entry with a field more', b'{"name":"entry","device":"AB12-3","place":"front-2","facing":"out","turn":0,"layer":"outer","file":"x"}\n', 'a field too many'),
    ('a forget for everything', b'{"name":"forget","device":"*"}\n', "device: not a device's name"),
    # the map: what the player may answer
    ('a map whose devices are lists', b'{"name":"map","case":"","test":"","test_device":"","devices":[["AB12-3","lx",18]]}\n', 'nesting where none belongs'),
    ('a beat without its trip', a_beat(trip=GONE), 'trip missing'),
    ('a beat without its version', a_beat(version=GONE), 'version missing'),
    ('a beat with a field too many', a_beat(extra=1), 'a field too many'),
    ('a beat with a key press', a_beat(key='a'), 'a field too many'),
    ('a beat with a file', a_beat(file='theme.py'), 'a field too many'),
    ('a beat with a place to fetch from', a_beat(fetch='https'), 'a field too many'),
    ('a beat with a word typed in it', a_beat(typed='1234'), 'a field too many'),
    ('the number true', a_beat(number=True), 'number: not a whole number'),
    ('the number 7.0', a_beat(number=7.0), 'number: not a whole number'),
    ('the number as a string', a_beat(number='7'), 'number: not a whole number'),
    ('the number null', a_beat(number=None), 'number: not a whole number'),
    ('the brightness true', a_beat(brightness=True), 'brightness: not a number'),
    ('the brightness as a string', a_beat(brightness='1'), 'brightness: not a number'),
    ('Time Warp as 1', a_beat(warp=1), 'warp: not true or false'),
    ('Time Warp as a string', a_beat(warp='false'), 'warp: not true or false'),
    ('a theme that is a number', a_beat(theme=3), 'theme: not a string'),
    ('a version that is a number', a_beat(version=1.0), 'version: not a string'),
    # no NaN, no infinity, nothing past its range
    ('NaN', raw_beat('NaN'), 'NaN or infinity'),
    ('infinity', b'{"name":"echo","number":1,"show":Infinity}\n', 'NaN or infinity'),
    ('minus infinity', raw_beat('-Infinity'), 'NaN or infinity'),
    ('a number past what a float holds', raw_beat('1e400'), 'a number too large to be finite'),
    ('a number written too long', raw_beat('0.' + '0' * 40 + '1'), 'more than 32 characters'),
    ('a whole number written too long', a_beat(number=10 ** 40), 'more than 32 characters'),
    ('four thousand digits', b'{"name":"echo","number":' + b'9' * 4000 + b',"show":1}\n',
     'more than 32 characters'),
    ('a brightness past 1', a_beat(brightness=1.0000001), 'brightness: out of its range, 0 to 1'),
    ('a brightness under 0', a_beat(brightness=-0.0001), 'brightness: out of its range'),
    ('a trip of more than a second', a_beat(trip=1.5), 'trip: out of its range, 0 to 1'),
    ('a trip under 0', a_beat(trip=-1e-9), 'trip: out of its range'),
    ('a show time before 2026', a_beat(show=-1.0), 'show: out of its range'),
    ('a show time past 2126', a_beat(show=beat.SHOW_MOST + 1), 'show: out of its range'),
    ('a theme chosen before 2026', a_beat(theme_at=-0.5), 'theme_at: out of its range'),
    ('a number under 0', a_beat(number=-1), 'number: out of its range'),
    ('a number past 2**53 - 1', a_beat(number=2 ** 53), 'number: out of its range'),
    ('the blades past their fastest', a_beat(warp_turn=4), 'warp_turn: out of its range, -3 to 3'),
    ('the blades past their fastest the other way', a_beat(warp_turn=-4), 'warp_turn: out of its range'),
    ('the blades half a place', a_beat(warp_turn=0.5), 'warp_turn: not a whole number'),
    # the colour
    ('a colour of two', a_beat(warp_colour=[0, 0]), 'warp_colour: not a colour of three numbers'),
    ('a colour of four', a_beat(warp_colour=[0, 0, 0, 0]), 'not a colour of three numbers'),
    ('a colour by name', a_beat(warp_colour='red'), 'not a colour of three numbers'),
    ('a colour past 255', a_beat(warp_colour=[0, 0, 256]), 'three whole numbers from 0 to 255'),
    ('a colour under 0', a_beat(warp_colour=[-1, 0, 0]), 'three whole numbers from 0 to 255'),
    ('a colour with true in it', a_beat(warp_colour=[True, 0, 0]), 'three whole numbers from 0 to 255'),
    ('a colour with 1.0 in it', a_beat(warp_colour=[1.0, 0, 0]), 'three whole numbers from 0 to 255'),
    # the theme: a short name, never a file's name
    ('a theme in capitals', a_beat(theme='Ember'), 'theme: not a short name of small letters'),
    ('a theme that is a path', a_beat(theme='../ember'), 'theme: not a short name'),
    ('a theme with a slash', a_beat(theme='ember/x'), 'theme: not a short name'),
    ('a theme with a dot', a_beat(theme='ember.py'), 'theme: not a short name'),
    ('an empty theme', a_beat(theme=''), 'theme: not a short name'),
    ('a theme too long', a_beat(theme='a' * 33), 'theme: not a short name'),
    ('a theme that starts like an option', a_beat(theme='-ember'), 'theme: not a short name'),
    ('a theme with a letter from far away', a_beat(theme='\u00e9mber'), 'theme: not a short name'),
    ('a theme with a surrogate', a_beat(theme='\ud800'), 'theme: not a short name'),
    ('a theme with a space', a_beat(theme='ember '), 'theme: not a short name'),
    ('a theme with a NUL', a_beat(theme='ember\u0000'), 'theme: not a short name'),
    # the version: a short string of safe letters
    ('a version with a space', a_beat(version='1.0 .0'), 'version: not a short version'),
    ('a version with a command in it', a_beat(version='1;rm'), 'version: not a short version'),
    ('an empty version', a_beat(version=''), 'version: not a short version'),
    ('a version too long', a_beat(version='v' * 41), 'version: not a short version'),
    ('a version that starts with a dot', a_beat(version='.1'), 'version: not a short version'),
    # devices: an empty list, as it once was
    ('devices that are an object', b'{"name":"devices","devices":{}}\n', 'nesting where none belongs'),
    # what older code has a player say, and a leader ask to have said: no line has them
    ('an echo', b'{"name":"echo","number":7,"show":1000.5003}\n', 'an unknown name'),
    ('devices', b'{"name":"devices","devices":[]}\n', 'an unknown name'),
    ('a map', b'{"name":"map","case":"7000d","test":"","test_device":"","devices":["AB12-3 lx 18"]}\n', 'an unknown name'),
    ('a hello', b'{"name":"hello"}\n', 'an unknown name'),
    ('an ask', b'{"name":"ask"}\n', 'an unknown name'),
]


class CheckerTests(unittest.TestCase):
    def test_each_bad_line_is_refused_for_its_own_reason(self):
        for what, line, reason in BAD:
            with self.subTest(what):
                with self.assertRaises(beat.Refused) as refused:
                    beat.from_leader(line)
                self.assertIn(reason, str(refused.exception))

    def test_the_list_is_long_and_its_reasons_many(self):
        self.assertGreaterEqual(len(BAD), 100)
        self.assertGreaterEqual(len({reason for _, _, reason in BAD}), 45)

    def test_a_refusal_never_repeats_what_arrived(self):
        secret = 'Sekrit-Words-1234'
        for line in (a_beat(theme=secret), a_beat(**{secret: 1}), b'{"name":"' + secret.encode() + b'"}\n',
                     a_beat(version=secret + ' x'), b'{"' + secret.encode() + b'":1}\n'):
            with self.assertRaises(beat.Refused) as refused:
                beat.from_leader(line)
            self.assertNotIn(secret, str(refused.exception))

    def test_a_refusal_is_a_value_error_and_nothing_else_comes_out(self):
        self.assertTrue(issubclass(beat.Refused, ValueError))
        for what, line, _ in BAD:
            with self.subTest(what):
                try:
                    beat.from_leader(line)
                except beat.Refused:
                    pass

    def test_the_good_lines_round_them_are_taken(self):
        taken = [a_beat(), a_beat(warp=True, warp_colour=[255, 64, 0], warp_turn=-3), a_beat(brightness=0),
                 a_beat(brightness=1), a_beat(trip=0), a_beat(trip=1), a_beat(show=0), a_beat(theme='a'),
                 a_beat(theme='a' * 32), a_beat(theme='candy-drip_2'), a_beat(version='v' * 40),
                 a_beat(version='1.0.0+4ccf81a'), a_beat(number=0), a_beat(number=2 ** 53 - 1),
                 b' ' + a_beat()[:-1] + b' \r\n',               # space round it: still one object on one line
                 b'{"name":"\\u0066orget","device":"AB12-3"}\n']    # a name written with an escape is the name
        for line in taken:
            with self.subTest(line=line[:60]):
                self.assertIn(beat.from_leader(line)['name'], ('beat', 'forget'))
        self.assertEqual(type(beat.from_leader(a_beat(brightness=1))['brightness']), float)

    def test_the_worst_lines_are_read_quickly_and_in_little_memory(self):
        worst = [b'[' * 4095 + b'\n', b'{' * 4095 + b'\n', b'"' + b'\\"' * 2046 + b'"\n',
                 b'{"name":"beat","show":' + b'9' * 4060 + b'}\n',
                 b'{"name":"echo","number":1,"show":' + b'1' * 30 + b'.' + b'0' * 4000 + b'}\n',
                 b'{"name":"devices","devices":[' + b'0,' * 2030 + b'0]}\n',
                 b'{"name":"beat","theme":"' + b'a' * 4060 + b'"}\n',
                 b'{"name":"hello",' + b'"a":0,' * 670 + b'"b":0}\n',
                 b' ' * 4094 + b'{\n', b'\xff' * 4095 + b'\n', bytes(4095) + b'\n']
        for line in worst:
            self.assertLessEqual(len(line), beat.MOST)
            tracemalloc.start()
            began = time.thread_time()          # this thread's processor time: a busy PC stretches the clock, not the work
            with self.assertRaises(beat.Refused):
                beat.from_leader(line)
            took = time.thread_time() - began
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            with self.subTest(line=line[:30]):
                self.assertLess(took, 0.05)
                self.assertLess(peak, 512 * 1024)


class MadeUpLinesTests(unittest.TestCase):
    """Lines made up at random, from a seed, so a failure can be had again."""

    SEED = 20261114
    GOOD = [a_beat(), a_beat(warp=True, warp_colour=[1, 2, 3]), beat.fans(44), beat.hold(True, 27451590.25), beat.hold(False),
            beat.test('split', 'AB12-3', 10), beat.test('off'),
            beat.entry('AB12-3', 'front-2', 'out', 90, 'outer'), beat.forget('AB12-3'), beat.air('AB12-3', 'intake'),
            # what older code has a player say: no line has these, whatever is done to them
            b'{"name":"echo","number":7,"show":1000.5003}\n', b'{"name":"devices","devices":[]}\n',
            b'{"name":"map","case":"7000d","test":"one","test_device":"AB12-3","devices":["AB12-3 lx 18 front-2 out 90 outer","34CD-13 titan 44"]}\n']
    PIECES = ['{', '}', '[', ']', ',', ':', '"', '\\', 'name', 'beat', 'echo', 'hello', 'devices', 'true', 'false',
              'null', 'NaN', '-', '0', '1', '9' * 17, '1e308', '1e999', '.5', '-0', '\\u0000', '\\ud800', ' ', '\n',
              '\u00e9', 'number', 'show', 'trip', 'theme', 'theme_at', 'brightness', 'warp', 'warp_colour',
              'warp_turn', 'version', 'colours', 'entry', 'ask', 'test', 'forget', 'map', 'device', 'place', 'facing',
              'turn', 'layer', 'picture', 'minutes', 'case', 'test_device', 'AB12-3', 'front-2', 'out', 'outer', 'split',
              'AB12-3 lx 18', 'AB12-3 lx 18 front-2 out 90 outer']

    def made_up(self, rng):
        kind = rng.randrange(6)
        if kind == 0:                           # bytes of any kind
            line = bytes(rng.randrange(256) for _ in range(rng.choice((0, 1, 5, 40, 300, 4200))))
        elif kind == 1:                         # a good line with bytes changed
            line = bytearray(rng.choice(self.GOOD))
            for _ in range(rng.randrange(1, 6)):
                line[rng.randrange(len(line))] = rng.randrange(256)
            line = bytes(line)
        elif kind == 2:                         # a good line with a piece cut out or put in
            line = rng.choice(self.GOOD)
            at = rng.randrange(len(line))
            if rng.random() < 0.5:
                line = line[:at] + line[at + rng.randrange(1, 12):]
            else:
                line = line[:at] + rng.choice(self.PIECES).encode() + line[at:]
        elif kind == 3:                         # a good line with one field's value made up
            fields = dict(rng.choice([GOOD_BEAT, {'name': 'entry', 'device': 'AB12-3', 'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer'}]))
            fields[rng.choice(list(fields))] = self.value(rng, 2)
            line = written(fields)
        elif kind == 4:                         # pieces of JSON thrown together
            line = ''.join(rng.choice(self.PIECES) for _ in range(rng.randrange(1, 40))).encode('utf-8', 'surrogatepass')
        else:                                   # an object of made-up fields
            fields = {rng.choice(self.PIECES + ['x', '']): self.value(rng, 2) for _ in range(rng.randrange(0, 12))}
            if rng.random() < 0.7:
                fields['name'] = rng.choice(['beat', 'echo', 'hello', 'devices', 'colours', 'poke', 'ask', 'test', 'entry', 'forget', 'map'])
            line = written(fields)
        if rng.random() < 0.8 and not line.endswith(b'\n'):
            line += b'\n'
        return line

    def value(self, rng, depth):
        kind = rng.randrange(12 if depth else 9)
        return [lambda: rng.randrange(-5, 300), lambda: rng.random() * rng.choice((1, 1e3, 1e9, 1e300)),
                lambda: rng.choice((True, False, None)), lambda: 2 ** rng.randrange(0, 80),
                lambda: rng.choice(('', 'ember', 'a' * 50, '../x', '\u00e9', 'BEAT', '1.0.0')),
                lambda: float('inf') if rng.random() < 0.5 else float('nan'), lambda: -rng.random(),
                lambda: rng.randrange(0, 4) - 3, lambda: 1.0,
                lambda: [self.value(rng, depth - 1) for _ in range(rng.randrange(0, 5))],
                lambda: {rng.choice(self.PIECES): self.value(rng, depth - 1)},
                lambda: [rng.randrange(-1, 257) for _ in range(3)]][kind]()

    def test_every_made_up_line_ends_in_a_clean_refusal_or_a_clean_message(self):
        rng = random.Random(self.SEED)
        taken = refused = 0
        slowest = 0.0
        began = time.thread_time()              # this thread's processor time: a busy PC stretches the clock, not the work
        for _ in range(4000):
            line = self.made_up(rng)
            start = time.thread_time()
            try:
                message = beat.from_leader(line)
            except beat.Refused as refusal:
                self.assertNotEqual(str(refusal), 'a line that could not be read')  # the last guard never had to
                refused += 1
            else:
                self.assertIn(message['name'], beat.LEADER)
                self.assertEqual(self.written_again(message), beat.from_leader(line))
                taken += 1
            slowest = max(slowest, time.thread_time() - start)
        self.assertGreater(taken, 26)            # some of the made-up lines are good ones
        self.assertGreater(refused, 3000)
        self.assertLess(slowest, 0.05)
        self.assertLess(time.thread_time() - began, 5.0)

    def written_again(self, message):
        """A message taken is one the builders could have written: built again from its
        fields, it reads back the same."""
        builder = getattr(beat, message['name'])
        return beat.from_leader(builder(*(message[field] for field, _ in beat.FIELDS[message['name']])))


class MapMessagesTests(unittest.TestCase):
    """The map over the line: what a master may order of a slave. None is answered; the
    map itself crosses no line, and is read by the same strict rules where it is written
    down (told: the copy a master keeps of a slave's map)."""

    def test_each_order_reads_back_as_it_was_written(self):
        self.assertEqual(beat.from_leader(beat.test('split', 'AB12-3', 10)), {'name': 'test', 'picture': 'split', 'device': 'AB12-3', 'minutes': 10})
        self.assertEqual(beat.from_leader(beat.test('off')), {'name': 'test', 'picture': 'off', 'device': '', 'minutes': 10})
        self.assertEqual(beat.from_leader(beat.entry('34CD-13', 'cpu', 'in', 359, 'inner')),
                         {'name': 'entry', 'device': '34CD-13', 'place': 'cpu', 'facing': 'in', 'turn': 359, 'layer': 'inner'})
        self.assertEqual(beat.from_leader(beat.forget('AB12-16')), {'name': 'forget', 'device': 'AB12-16'})
        self.assertEqual(beat.from_leader(beat.air('AB12-3', 'intake')), {'name': 'air', 'device': 'AB12-3', 'air': 'intake'})
        self.assertEqual(beat.from_leader(beat.air('AB12-3', ''))['air'], '')                  # the word taken back
        for bad in ((('AB12-3', 'in')), ('AB12-3', 'Intake'), ('', 'intake'), ('AB12-3', None)):
            with self.assertRaises(beat.Refused):
                beat.air(*bad)

    def test_tornado_mode_is_one_flag_and_nothing_else(self):
        """Every fan at its most: a state, never a press, and no number."""
        self.assertEqual(beat.FIELDS['tornado'], (('on', beat._flag),))
        self.assertEqual(beat.tornado(True), b'{"name":"tornado","on":true}\n')
        self.assertEqual(beat.from_leader(beat.tornado(True)), {'name': 'tornado', 'on': True})
        self.assertEqual(beat.from_leader(beat.tornado(False)), {'name': 'tornado', 'on': False})
        for bad in (1, 0, 'on', None, 100, [True]):
            with self.assertRaises(beat.Refused):
                beat.tornado(bad)
        for line in (b'{"name":"tornado"}\n', b'{"name":"tornado","on":true,"percent":100}\n',
                     b'{"name":"tornado","on":1}\n', b'{"name":"tornado","on":"true"}\n'):
            with self.assertRaises(beat.Refused):
                beat.from_leader(line)

    def test_a_player_says_nothing_and_a_leader_can_ask_for_nothing(self):
        self.assertEqual(beat.MAP_ORDERS, ('test', 'entry', 'forget', 'air'))
        self.assertEqual(beat.LEADER, ('beat', 'fans', 'hold', 'tornado') + beat.MAP_ORDERS)
        self.assertEqual(set(beat.FIELDS), set(beat.LEADER))        # every message there is, is the leader's
        for gone in ('PLAYER', 'from_player', 'echo', 'devices', 'map_', 'hello', 'ask', 'Echoes'):
            self.assertFalse(hasattr(beat, gone), gone)     # no player's message can be written or read, nor asked for
        for line in (b'{"name":"echo","number":7,"show":1000.5}\n', b'{"name":"devices","devices":[]}\n', b'{"name":"hello"}\n',
                     b'{"name":"ask"}\n', b'{"name":"map","case":"","test":"","test_device":"","devices":[]}\n'):
            with self.assertRaisesRegex(beat.Refused, 'an unknown name'):
                beat.check(line)

    def test_the_fans_message_is_one_whole_percent_and_nothing_else(self):
        self.assertEqual(beat.fans(44), b'{"name":"fans","percent":44}\n')
        self.assertEqual(beat.from_leader(beat.fans(100)), {'name': 'fans', 'percent': 100})
        self.assertEqual(beat.from_leader(beat.fans(beat.FAN_LEAST))['percent'], 10)
        for bad in (9, 101, -1, 44.0, True, '44', None, [44]):
            with self.subTest(bad), self.assertRaises(beat.Refused):
                beat.fans(bad)
        for line, why in ((b'{"name":"fans"}\n', 'percent missing'), (b'{"name":"fans","percent":44,"rpm":900}\n', 'a field too many'),
                          (b'{"name":"fans","percent":"fast"}\n', 'percent: not a whole number'),
                          (b'{"name":"fans","percent":44,"percent":45}\n', 'a field twice')):
            with self.assertRaisesRegex(beat.Refused, why):
                beat.from_leader(line)
        # the beat keeps the shape it had before the fans had a message: a player that has not fetched still takes it
        self.assertEqual([field for field, _ in beat.FIELDS['beat']],
                         ['number', 'show', 'trip', 'theme', 'theme_at', 'brightness', 'warp', 'warp_colour', 'warp_turn', 'version'])

    def test_the_hold_message_is_whether_a_picture_is_held_and_its_show_time_and_nothing_else(self):
        self.assertEqual(beat.hold(True, 27451590.25), b'{"name":"hold","held":true,"at":27451590.25}\n')
        self.assertEqual(beat.from_leader(beat.hold(True, 1000)), {'name': 'hold', 'held': True, 'at': 1000.0})
        self.assertEqual(beat.hold(False), b'{"name":"hold","held":false,"at":0.0}\n')
        self.assertEqual(beat.hold(False, 1234.5), beat.hold(False))        # no picture, no time of one
        for bad in ((True, -1.0), (True, beat.SHOW_MOST + 1), (True, float('nan')), (True, '1000'), (True, None), (True, True),
                    (1, 1000.0), ('yes', 1000.0), (None, 1000.0)):
            with self.subTest(bad), self.assertRaises(beat.Refused):
                beat.hold(*bad)
        for line, why in ((b'{"name":"hold","held":true}\n', 'at missing'), (b'{"name":"hold","at":1000.0}\n', 'held missing'),
                          (b'{"name":"hold","held":1,"at":1000.0}\n', 'held: not true or false'),
                          (b'{"name":"hold","held":true,"at":"now"}\n', 'at: not a number'),
                          (b'{"name":"hold","held":true,"at":1000.0,"theme":"ember"}\n', 'a field too many'),
                          (b'{"name":"hold","held":true,"at":1000.0,"colours":[1,2,3]}\n', 'a field too many'),
                          (b'{"name":"hold","held":true,"at":1000.0,"at":2000.0}\n', 'a field twice')):
            with self.assertRaisesRegex(beat.Refused, why):
                beat.from_leader(line)
        # no picture crosses for it, and the beat keeps its shape: a player that has not fetched still takes the beat
        self.assertEqual([field for field, _ in beat.FIELDS['hold']], ['held', 'at'])
        self.assertEqual(beat.SETTINGS, ('theme', 'theme_at', 'brightness', 'warp', 'warp_colour', 'warp_turn', 'version'))

    def test_a_map_written_down_is_read_by_the_same_strict_rules(self):
        rows = ['AB12-3 lx 18 front-2 out 90 outer', '34CD-13 titan 44', '34CD-14 other 0']
        self.assertEqual(beat.told('7000d', rows), {'case': '7000d', 'devices': [
            ('AB12-3', 'lx', 18, 'front-2', 'out', 90, 'outer', None), ('34CD-13', 'titan', 44, None, None, None, None, None),
            ('34CD-14', 'other', 0, None, None, None, None, None)]})
        self.assertEqual(beat.told('', []), {'case': '', 'devices': []})
        # Which way a fan blows, when its owner has said it: one more word on its row.
        self.assertEqual(beat.device('AB12-3 lx 18 front-2 out 90 outer intake'), ('AB12-3', 'lx', 18, 'front-2', 'out', 90, 'outer', 'intake'))
        self.assertEqual(beat.device('AB12-3 lx 18 front-2 in 0 inner exhaust')[-1], 'exhaust')
        for bad in ('AB12-3 lx 18 intake', 'AB12-3 lx 18 front-2 out 90 outer both', 'AB12-3 lx 18 front-2 out 90 outer intake exhaust',
                    'AB12-3 lx 18 front-2 out 90 outer '):
            with self.assertRaises(beat.Refused):
                beat.device(bad)
        for what, case, devices, reason in (
                ('a device that is a list', '', [['AB12-3', 'lx', 18]], 'devices: not a device'),
                ('a device that is a number', '', [7], 'devices: not a device'),
                ('a device with free text', '', ['AB12-3 lx 18 <script>'], 'devices: not a device'),
                ('a device with half a place', '', ['AB12-3 lx 18 front-2 out'], 'devices: not a device'),
                ('two spaces in a device', '', ['AB12-3  lx 18'], 'devices: not a device'),
                ('a device of 999 lights', '', ['AB12-3 lx 999'], 'devices: a count of lights or a turn out of its range'),
                ('a device turned 400', '', ['AB12-3 lx 18 front-2 out 400 outer'], 'devices: a count of lights or a turn out of its range'),
                ('a device twice', '', ['AB12-3 lx 18', 'AB12-3 qx 34'], 'devices: a device twice'),
                ('65 devices', '', [f'A4{n:02X}-1 lx 18' for n in range(65)], 'devices: more than 64'),
                ('devices that are not a list', '', 'AB12-3 lx 18', 'devices: not a list'),
                ('a case that is a path', '../x', [], 'case: not a kind of case by its name'),
                ('a case that is a number', 7, [], 'case: not')):
            with self.subTest(what), self.assertRaises(beat.Refused) as refused:
                beat.told(case, devices)
            self.assertIn(reason, str(refused.exception))

    def test_the_fullest_map_there_can_be_is_read(self):
        rows = [f'{n:04X}-16 abcdefgh 512 abcdefghijkl out 359 outer exhaust' for n in range(beat.DEVICES_MOST)]
        self.assertEqual(len(beat.told('abcdefghijkl', rows)['devices']), beat.DEVICES_MOST)

    def test_nothing_in_a_map_order_or_a_map_can_be_free_text(self):
        # Every string a map order holds, and every one in a map written down, is matched
        # whole against a short pattern of small letters, digits and dashes (capitals and
        # digits for a device's hub).
        for build in (lambda text: beat.test(text), lambda text: beat.test('one', text), lambda text: beat.entry(text, 'cpu', 'out', 0, 'outer'),
                      lambda text: beat.entry('AB12-3', text, 'out', 0, 'outer'), lambda text: beat.entry('AB12-3', 'cpu', text, 0, 'outer'),
                      lambda text: beat.entry('AB12-3', 'cpu', 'out', 0, text), lambda text: beat.forget(text),
                      lambda text: beat.air(text, 'intake'), lambda text: beat.air('AB12-3', text),
                      lambda text: beat.told(text, []), lambda text: beat.told('', [text]),
                      lambda text: beat.told('', [f'AB12-3 {text} 18']), lambda text: beat.told('', [f'AB12-3 lx 18 {text} out 0 outer'])):
            for text in ('rm -rf /', '/etc/passwd', 'C:\\Windows', 'http://x', '192.0.2.1', '$(id)', 'a b', 'A' * 40, '\u00e9', '\n', '\x00'):
                with self.assertRaises(beat.Refused):
                    build(text)

    def test_its_names_are_the_maps_own(self):
        from orchestratorgb.map import kinds, machine
        for name in ('AB12-3', '34CD-13', '0000-1', 'FFFF-99'):
            self.assertTrue(machine.NAME.fullmatch(name))
            self.assertEqual(beat.DEVICE('device', name), name)
        for name in ('ab12-3', 'AB12-', 'AB12-100', 'AB123', ''):
            self.assertFalse(machine.NAME.fullmatch(name))
            with self.assertRaises(beat.Refused):
                beat.DEVICE('device', name)
        for case, places in kinds.CASES.items():            # every case and place the project knows can be said
            self.assertEqual(beat.CASE('case', case), case)
            for place in places:
                self.assertEqual(beat.PLACE('place', place), place)
        for kind in (*kinds.KINDS, 'other'):
            beat.device(f'AB12-3 {kind} 18')
        self.assertEqual({'all', 'one', 'split'}, set(machine.PICTURES))
        for picture in machine.PICTURES:
            beat.test(picture, 'AB12-3', 1)
        self.assertEqual((beat.MINUTES_MOST, beat.LIGHTS_MOST), (machine.TEST_MOST, 512))
        self.assertEqual((machine.FACINGS, machine.LAYERS), (('out', 'in'), ('outer', 'inner')))
        self.assertGreaterEqual(beat.LIGHTS_MOST, max(sum(ring.count for ring in kind.rings) for kind in kinds.KINDS.values()))


class MadeUpNetwork:
    """A leader and a player, each with its own stopwatch, on a made-up network. Time is
    `true`; the leader's stopwatch is the true time, the player's runs from its own start,
    fast or slow by `drift`. A beat takes `one_way` and up to `jitter` more. Nothing comes
    back, so no beat says its trip (it says 0), and the player's show time is behind the
    leader's by about the trip. Everything is decided by the seed."""

    EVERY = 0.25

    def __init__(self, seed=1, one_way=0.0003, jitter=0.00005, drift=0.0, wall=1_000_000.0):
        self.rng = random.Random(seed)
        self.one_way, self.jitter, self.drift = one_way, jitter, drift
        self.true = 0.0
        self.number = 0
        self.leader = beat.ShowClock(lambda: beat.EPOCH + wall, lambda: self.true)
        self.player_at = 0.0
        self.clock = beat.PlayerClock(lambda: self.player_at)

    def player_stopwatch(self, true):
        return 4321.0 + true * (1.0 + self.drift)

    def restart_leader(self, wall):
        """The leader starts again, with its wall clock where it is now; the player sees a new line."""
        self.leader = beat.ShowClock(lambda: beat.EPOCH + wall, lambda: self.true)
        self.number = 0
        self.clock.begin_line()

    def beat(self, late=0.0, early_stamp=0.0, out=None):
        """One beat; then a quarter of a second passes. late: the player reads it this much
        late (a busy player). early_stamp: the leader's show time on it is this much ahead
        of the truth (a broken leader). Gives what the player's clock did and how far off
        the player's show time is, as it reads the beat, from the leader's at that same
        moment, with the trip put back (`one_way`: what no beat can take away any more),
        so 0 is a player as near as it can be."""
        self.number += 1
        left = self.true
        show = self.leader.now(left)
        out = self.one_way + self.rng.uniform(0, self.jitter) if out is None else out
        read = left + out + late
        self.player_at = self.player_stopwatch(read)
        did = self.clock.heard(self.number, show + early_stamp, 0.0, self.player_at)
        off = self.clock.now() - self.leader.now(read) + self.one_way
        self.true = left + self.EVERY
        return did, off

    def run(self, beats, **kind):
        return [self.beat(**kind) for _ in range(beats)]


class PlayerClockTests(unittest.TestCase):
    def test_before_any_beat_there_is_no_show_time(self):
        self.assertIsNone(beat.PlayerClock(lambda: 5.0).now())

    def test_the_first_reading_is_taken_whole(self):
        clock = beat.PlayerClock(lambda: 7.0)
        self.assertEqual(clock.heard(1, show=1000.0, trip=0.0003, arrived=7.0), 'first')
        self.assertAlmostEqual(clock.number, 993.0003)
        self.assertAlmostEqual(clock.now(), 1000.0003)

    def test_it_follows_a_steady_leader_to_well_under_a_millisecond(self):
        net = MadeUpNetwork(seed=2, drift=20e-6)        # this PC's stopwatch is 20 ppm off
        net.run(40)                                     # ten seconds to settle
        offs = [off for _, off in net.run(2400)]        # then ten minutes
        self.assertLess(max(abs(off) for off in offs), 0.0001)

    def test_with_no_trip_said_it_runs_behind_by_the_trip_and_no_more(self):
        """What turning the echoes off costs: the player's lights are behind the leader's by
        the time a beat takes to arrive, 0.3 ms on this made-up network, where a frame of
        light is about 10 ms."""
        net = MadeUpNetwork(seed=12, one_way=0.0003)
        net.run(40)
        behind = [net.one_way - off for _, off in net.run(400)]     # the true gap, the trip not put back
        self.assertGreater(min(behind), 0.0003 - 1e-9)
        self.assertLess(max(behind), 0.0004)

    def test_it_never_jumps(self):
        net = MadeUpNetwork(seed=3, drift=-50e-6, jitter=0.0002)
        net.beat()
        before = net.clock.number
        for _ in range(800):
            did, _ = net.beat()
            self.assertEqual(did, 'eased')
            self.assertLessEqual(abs(net.clock.number - before), beat.PlayerClock.STEP + 1e-12)
            before = net.clock.number

    def test_one_wild_reading_changes_nothing(self):
        # read 50 or 200 ms late (a busy player), or stamped 50 ms or an hour ahead (a broken leader)
        for late, early in ((0.050, 0.0), (0.200, 0.0), (0.0, 0.050), (0.0, 3600.0)):
            with self.subTest(late=late, early=early):
                net = MadeUpNetwork(seed=4)
                net.run(40)
                before = net.clock.number
                did, _ = net.beat(late=late, early_stamp=early)
                self.assertEqual(did, 'set aside')
                self.assertEqual(net.clock.number, before)
                self.assertLess(max(abs(off) for _, off in net.run(40)), 0.0001)

    def test_late_beats_do_not_pull_it_behind(self):
        """Three beats in ten read up to 4 ms late: each such reading is up to 4 ms low and
        near enough to be kept, yet the number stays with the beats that came on time."""
        net = MadeUpNetwork(seed=5)
        net.run(40)
        rng = random.Random(55)
        offs = [net.beat(late=rng.uniform(0, 0.004) if rng.random() < 0.3 else 0.0)[1] for _ in range(800)]
        self.assertLess(max(abs(off) for off in offs), 0.0001)

    def test_when_every_reading_has_moved_it_is_taken_whole_once(self):
        for moved in (3.0, -3.0, 0.020, 3600.0):
            with self.subTest(moved=moved):
                net = MadeUpNetwork(seed=6)
                net.run(40)
                net.restart_leader(wall=1_000_000.0 + net.true + moved)     # its wall clock was set meanwhile
                did = [d for d, _ in net.run(beat.PlayerClock.RUN)]
                self.assertEqual(did, ['set aside'] * (beat.PlayerClock.RUN - 1) + ['retaken'])
                offs = [off for _, off in net.run(40)]
                self.assertLess(max(abs(off) for off in offs), 0.0001)
                self.assertEqual(net.clock.retaken, 1)

    def test_within_a_line_late_beats_however_many_never_move_it_back(self):
        net = MadeUpNetwork(seed=7)
        net.run(40)
        before = net.clock.number
        did = [d for d, _ in net.run(40, late=0.020)]       # ten seconds of beats read 20 ms late
        self.assertEqual(set(did), {'set aside'})
        self.assertEqual(net.clock.number, before)
        self.assertLess(max(abs(off) for _, off in net.run(10)), 0.0001)

    def test_a_late_first_reading_is_put_right_by_the_beats_after_it(self):
        """The first beat read 20 ms late is taken whole, so the number starts 20 ms behind;
        every reading after it is 20 ms above, which lateness cannot do, so two seconds on it
        is taken whole again."""
        net = MadeUpNetwork(seed=8)
        did, off = net.beat(late=0.020)
        self.assertEqual(did, 'first')
        self.assertLess(off, -0.019)
        dids = [d for d, _ in net.run(beat.PlayerClock.RUN)]
        self.assertEqual(dids, ['set aside'] * (beat.PlayerClock.RUN - 1) + ['retaken'])
        self.assertLess(max(abs(off) for _, off in net.run(20)), 0.0001)

    def test_a_small_move_is_eased_in_and_never_jumped(self):
        net = MadeUpNetwork(seed=9)
        net.run(40)
        net.restart_leader(wall=1_000_000.0 + net.true + 0.003)    # 3 ms: within WILD
        before = net.clock.number
        for _ in range(20):
            did, _ = net.beat()
            self.assertEqual(did, 'eased')
            self.assertLessEqual(abs(net.clock.number - before), beat.PlayerClock.STEP + 1e-12)
            before = net.clock.number
        self.assertLess(max(abs(off) for _, off in net.run(20)), 0.0001)

    def test_with_no_beat_it_stays_and_plays_on_by_its_stopwatch(self):
        net = MadeUpNetwork(seed=10)
        net.run(40)
        number = net.clock.number
        for gap in (1.0, 60.0, 3600.0):
            net.player_at += gap
            self.assertEqual(net.clock.number, number)
            self.assertAlmostEqual(net.clock.now(), net.player_at + number, places=6)

    def test_a_beat_out_of_order_or_twice_changes_nothing(self):
        clock = beat.PlayerClock(lambda: 0.0)
        self.assertEqual(clock.heard(5, 1000.0, 0.0, 10.0), 'first')
        number = clock.number
        for again in (5, 4, 1, 0):
            self.assertEqual(clock.heard(again, 5000.0, 0.0, 10.0), 'stale')
        self.assertEqual(clock.number, number)
        self.assertEqual(clock.heard(6, 1000.25, 0.0, 10.25), 'eased')
        clock.begin_line()                              # a leader that restarted counts from 1 again
        self.assertEqual(clock.heard(1, 1000.5, 0.0, 10.5), 'eased')

    def test_a_stopwatch_running_fast_leaves_it_a_little_ahead_as_its_header_says(self):
        net = MadeUpNetwork(seed=11, drift=50e-6)
        net.run(80)
        offs = [off for _, off in net.run(400)]
        self.assertGreater(min(offs), 0.0)
        self.assertLess(max(offs), 0.0002)


if __name__ == '__main__':
    unittest.main()
