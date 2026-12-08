"""This PC's build (ledlab/build.py): how one PC is put together, read from the PC's own folder.

What is held here: the sample build is today's values, written out once more as literals; a PC
with no file has the sample; a file that is right gives what it says and the sample where it
says nothing; a file that is wrong anywhere gives the whole sample, never a mix, says why, and
never raises; the limits of a number, of a label and of the file; what the command says, and
that it touches nothing; that the file loads nothing of the app; that its folder is the one
every other file of the PC's own is in; and that an app started on another folder reads that
folder's build.

Every file written here is in a folder made for the test."""
from contextlib import ExitStack
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from ledlab import build

ROOT = Path(__file__).resolve().parents[1]

# The sample build, as it stood when the tables it holds were taken out of the code: where each
# fan of the twelve fans' stage has its middle and where the things on the desk are, in case
# millimetres, and what the power supply and the case strip are called; and, taken out of the
# 3D page's files: its title, what its two PCs' groups of tabs are called, what two of its cards
# say, where the things on the desk stand and how each is turned, the lengths other places are
# worked out from, which graphics card is in which slot, and what stands in the other PC.
SAMPLE = {
    'fans': {
        '1': (-261.0, 392.0, 45.0), '2': (131.0, 117.0, 100.0), '3': (0.0, 55.5, 0.0), '4': (-9.0, 117.0, 100.0),
        '5': (120.0, 55.5, 0.0), '6': (-149.0, 117.0, 100.0), '13': (156.0, 162.0, -58.5), '14': (239.5, 442.0, 0.0),
        '15': (156.0, 442.0, -58.5), '16': (239.5, 302.0, 0.0), '17': (239.5, 162.0, 0.0), '18': (156.0, 302.0, -58.5)},
    'places': {
        'stand': (510.0, 15.0, 80.0), 'stand-logo': (510.0, 184.0, 27.0), 'mouse': (-611.0, 20.0, 312.0),
        'pad-right': (-502.0, 0.0, 252.0), 'pad-logo': (-1085.0, 22.0, 245.0), 'pad-edge': (-878.0, 0.0, 1413.0),
        'keys': (-684.0, 30.0, 461.0), 'rings': (-774.0, 35.0, 453.0)},
    'names': {'power-supply': 'HX1500i SHIFT', 'case-strip': 'FRAME 5000D front ARGB strip', 'page': 'FRAME 5000D · Live fans',
              'this-pc': 'This PC', 'other-pc': 'The other PC'},
    'about': {
        'antenna': "A Z-Wave radio on a USB cable. A home automation system reaches the home's Z-Wave devices through it.",
        'second-pc': 'The other PC on the desk, in a Corsair 7000D AIRFLOW full tower with an HX1200i SHIFT power supply.'},
    'poses': {'stand': (510.0, 80.0, 0.0), 'antenna': (561.0, -80.0, 0.0), 'pad': (-825.0, 805.0, 85.0), 'mouse': (-611.0, 312.0, 155.0)},
    'distances': {'keyboard': 94.0, 'eyes': 750.0, 'second-pc': 12.0},
    'cards': {'card-top': 'turbo', 'card-middle': 'turbo', 'card-bottom': 'powercolor'},
    'second-pc': {'supply': 'hx1200i', 'cable-cover': 'off', 'board': 'b550-tomahawk', 'memory': 'ripjaws-v', 'cooler': 'titan-360',
                  'head': 'rear', 'tubes': 'front', 'card': 'aorus-9070xt'},
}


class Folder(unittest.TestCase):
    """A PC's own folder, made for one test and empty."""

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.file = self.folder / 'build.json'

    def write(self, value):
        """Put `value` in the folder's build.json: text as it is, bytes as they are, anything else as JSON."""
        if isinstance(value, bytes):
            self.file.write_bytes(value)
        else:
            self.file.write_text(value if isinstance(value, str) else json.dumps(value), encoding='utf-8')

    def read(self, value):
        self.write(value)
        return build.read(self.folder)

    def wrong(self, value, *words):
        """The file `value` is not used at all: the whole sample stands, and what is said of it has each of `words`."""
        found = self.read(value)
        said = '\n'.join(found.problems)
        self.assertTrue(found.problems, 'nothing is said to be wrong')
        self.assertEqual((found.build, found.own, found.path), (SAMPLE, False, self.file), said)
        for word in words:
            self.assertIn(word, said)
        self.assertTrue(all(line.isprintable() for line in found.problems), 'a line a terminal or a log would act on')
        return said


class SampleTests(unittest.TestCase):
    def test_the_sample_is_the_values_the_code_held(self):
        held = build.sample()
        self.assertEqual(held, SAMPLE)
        self.assertEqual(repr(held), repr(SAMPLE), 'the same values, of another kind or in another order')
        self.assertEqual(tuple(held), build.PARTS)

    def test_the_file_in_the_repository_says_exactly_that(self):
        said = json.loads(build.SAMPLE.read_text(encoding='utf-8'))
        self.assertEqual(said, {part: {name: list(value) if isinstance(value, tuple) else value for name, value in names.items()}
                                for part, names in SAMPLE.items()})
        self.assertEqual(build.SAMPLE, ROOT / 'ledlab' / 'sample-build.json')

    def test_each_asking_gets_a_copy_of_its_own(self):
        first = build.sample()
        first['places']['mouse'] = (0.0, 0.0, 0.0)
        del first['names']['case-strip']
        self.assertEqual(build.sample(), SAMPLE)

    def test_its_names_are_the_projects_own_and_the_manual_says_what_each_is(self):
        from ledlab import linkmap, parts
        self.assertEqual(sorted(int(ch) for ch in SAMPLE['fans']), sorted(linkmap.FANS))
        self.assertEqual([str(int(ch)) for ch in SAMPLE['fans']], list(SAMPLE['fans']))       # each written as a plain number
        for name in SAMPLE['names']:
            self.assertIn(name, (*parts.NAMES, 'page', 'this-pc', 'other-pc'))      # a part of this PC, or a word of the 3D page's own
        for part in build.PARTS:
            self.assertRegex(build.__doc__, rf'\n    {part} ')
        for part in build.PARTS[1:]:                            # the fans go by their channels
            for name in SAMPLE[part]:
                self.assertRegex(build.__doc__, rf'\n {{16}}{name} ', f'the manual does not say what {name} of {part} is')

    def test_a_card_and_what_stands_in_the_other_pc_are_names_the_project_has(self):
        """The names a build may say are kept in this file, which loads nothing of the app: they are the
        ones the shelf of drawings has (tests/test_case_build.py holds them against the page's own files)."""
        from ledlab import drawings
        self.assertEqual(build.CARD_MODELS, tuple(drawings.CARDS))
        self.assertEqual(tuple(SAMPLE['cards']), tuple(drawings.CARD_SLOTS))
        for name, model in SAMPLE['cards'].items():
            self.assertIn(name, drawings.SHELF)
            self.assertIn(model, build.CARD_MODELS)
        self.assertEqual(tuple(SAMPLE['second-pc']), tuple(build.SECOND_PC))
        for place, names in build.SECOND_PC.items():
            self.assertIn(SAMPLE['second-pc'][place], names)
            self.assertEqual(len(names), len(set(names)))
            self.assertTrue(all(type(name) is str and name == name.strip() and name for name in names), place)

    def test_the_tables_are_made_of_the_build_this_program_holds(self):
        """Whatever this test's own PC says (in the checks' sandbox, nothing: the sample)."""
        from ledlab import lighting_layout, looks, telemetry
        from ledlab.state import State
        held = build.held()
        self.assertIs(build.get(), held.build)
        self.assertEqual(build.problems(), list(held.problems))
        self.assertEqual(looks.FAN_MM, {int(ch): at for ch, at in held.build['fans'].items()})
        self.assertEqual(looks.PLACES, held.build['places'])
        self.assertIsNot(looks.PLACES, held.build['places'])
        self.assertEqual(lighting_layout.describe('case-strip', 64)['name'], held.build['names']['case-strip'])
        supply = telemetry.Telemetry(['power-supply']).devices(State(None, ['power-supply']).snapshot())[-1]
        self.assertEqual((supply['id'], supply['name']), ('psu', held.build['names']['power-supply']))


class ReadTests(Folder):
    def test_no_file_is_the_sample_and_nothing_is_wrong(self):
        self.assertEqual(build.read(self.folder), build.Read(SAMPLE, (), self.file, False))
        self.assertEqual(build.read(self.folder / 'no' / 'such' / 'folder').problems, ())
        self.assertEqual(os.listdir(self.folder), [], 'reading makes nothing')

    def test_a_right_file_gives_what_it_says_and_the_sample_for_the_rest(self):
        found = self.read({'places': {'mouse': [-600, 20.5, 300]}})
        self.assertEqual((found.problems, found.own, found.path), ((), True, self.file))
        self.assertEqual(found.build, {**SAMPLE, 'places': {**SAMPLE['places'], 'mouse': (-600.0, 20.5, 300.0)}})
        self.assertEqual(repr(found.build['places']['mouse']), '(-600.0, 20.5, 300.0)', 'a whole number is a float there too')
        self.assertEqual(list(found.build['places']), list(SAMPLE['places']), "the sample's order, whatever the file's")
        self.assertEqual(build.sample(), SAMPLE, 'the sample itself is as it was')

    def test_every_part_may_be_said_whole_or_left_out(self):
        whole = build.SAMPLE.read_text(encoding='utf-8')
        self.assertEqual(self.read(whole), build.Read(SAMPLE, (), self.file, True))
        self.assertEqual(self.read('﻿' + whole).build, SAMPLE)            # with the mark Windows' tools put first
        self.assertEqual(self.read({}), build.Read(SAMPLE, (), self.file, True))
        self.assertEqual(self.read({'fans': {}, 'names': {}}).build, SAMPLE)
        found = self.read({'names': {'case-strip': 'A strip'}, 'fans': {'18': [1, 2, 3], '1': [0.5, 0, -0.5]}})
        self.assertEqual(found.build, {**SAMPLE, 'fans': {**SAMPLE['fans'], '1': (0.5, 0.0, -0.5), '18': (1.0, 2.0, 3.0)},
                                       'names': {**SAMPLE['names'], 'case-strip': 'A strip'}})
        self.assertEqual(self.read({part: {} for part in build.PARTS}).build, SAMPLE)
        self.assertEqual(list(found.build['fans']), list(SAMPLE['fans']))

    def test_a_file_that_is_no_build_at_all(self):
        self.wrong('{', 'cannot be read as JSON')
        self.wrong('', 'cannot be read as JSON')
        self.wrong('{"places": {"mouse": [1, 2, 3]}} and more', 'cannot be read as JSON')
        self.wrong(b'\xff\xfe{}', 'not text in UTF-8')
        for value in ([], 'build', 7, None, [{'places': {}}]):
            with self.subTest(value=value):
                self.wrong(json.dumps(value), 'one object')

    def test_a_part_or_a_name_the_project_has_not(self):
        self.wrong({'programs': ['a-program']}, '"programs": no such part', 'fans, places, names')
        self.wrong({'places': {'sofa': [1, 2, 3]}}, 'places: "sofa" is none of stand, stand-logo, mouse')
        self.wrong({'fans': {'7': [1, 2, 3]}}, 'fans: "7" is none of 1, 2, 3, 4, 5, 6, 13')
        for spelled in ('01', ' 1', '1.0', '+1', 'fan-1', ''):
            with self.subTest(fan=spelled):
                self.wrong({'fans': {spelled: [1, 2, 3]}}, 'fans: ')
        self.wrong({'names': {'board': 'A board'}}, 'names: "board" is none of power-supply, case-strip')
        self.wrong({'names': {'__proto__': 'x'}}, 'names: "__proto__" is none of')
        self.wrong({'fans': [], 'places': 'here', 'names': None}, 'fans: an object', 'places: an object', 'names: an object')

    def test_a_number_of_the_wrong_kind(self):
        for value in ('here', [1, 2], [1, 2, 3, 4], [1, 2, True], ['1', 2, 3], [1, 2, None], [[1], 2, 3], {'x': 1, 'y': 2, 'z': 3}, 7, None):
            with self.subTest(value=value):
                self.wrong({'places': {'mouse': value}}, 'places: "mouse" is [x, y, z] in millimetres')
                self.wrong({'fans': {'1': value}}, 'fans: "1" is [x, y, z] in millimetres')

    def test_a_number_out_of_range(self):
        for part, name, reach in (('places', 'mouse', build.DESK_REACH), ('fans', '1', build.FAN_REACH)):
            for at in ([reach, -reach, 0], [-reach, 0.0, reach]):
                self.assertEqual(self.read({part: {name: at}}).build[part][name], tuple(float(n) for n in at))     # as far as it may be
            for far in (reach + 0.5, -reach - 0.5, 1e300, 10 ** 400, -10 ** 400):
                with self.subTest(part=part, far=str(far)[:12]):
                    self.wrong({part: {name: [0, far, 0]}}, f'none past {reach:g} either way')
        self.assertEqual((build.FAN_REACH, build.DESK_REACH), (1000.0, 5000.0))
        # the three words JSON readers take for numbers that are none, and a number too large to be one
        for word in ('NaN', 'Infinity', '-Infinity'):
            self.wrong('{"places": {"mouse": [0, %s, 0]}}' % word, 'cannot be read as JSON', 'no number a build holds')
        self.wrong('{"places": {"mouse": [0, 1e999, 0]}}', 'none past 5000 either way')

    def test_a_label_too_long_or_with_what_does_not_print(self):
        most = 'n' * build.LABEL
        self.assertEqual(self.read({'names': {'case-strip': most}}).build['names']['case-strip'], most)
        self.assertEqual(build.LABEL, 64)
        for label in ('Größe 電源 №7', 'a "quoted" <b>name</b> & more', "it's 100% \\ fine", 'x'):
            with self.subTest(label=label):
                self.assertEqual(self.read({'names': {'power-supply': label}}).build['names']['power-supply'], label)
                written_out = json.dumps({'names': {'power-supply': label}}, ensure_ascii=False)        # in its own letters, not as escapes
                self.assertEqual(self.read(written_out).build['names']['power-supply'], label)
        for label in (most + 'n', '', ' ', ' a strip', 'a strip ', 'a\tstrip', 'a\nstrip', 'a\x00strip', 'a\x1b[31mstrip', 'a\x7fstrip',
                      'a\x85strip', 'a‮strip', 'a​strip', 'a strip', 'a strip', 'astrip', 'a\ud800strip',
                      'a﻿strip', 7, None, True, ['a strip'], {'name': 'a strip'}):
            with self.subTest(label=label):
                said = self.wrong({'names': {'case-strip': label}}, 'names: "case-strip" is a label: 1 to 64 characters that all print')
                self.assertTrue(said.isascii(), 'what a file holds is said in plain letters')

    def test_a_cards_line_is_checked_as_a_label_and_may_be_longer(self):
        most = 'n' * build.LINE
        self.assertEqual(self.read({'about': {'antenna': most}}).build['about']['antenna'], most)
        self.assertEqual((build.LINE, len(SAMPLE['about']['antenna']) <= build.LINE), (200, True))
        for line in ('The radio of this home, <b>bold</b> & "quoted".', 'Größe 電源 №7', 'x'):
            with self.subTest(line=line):
                self.assertEqual(self.read({'about': {'second-pc': line}}).build['about']['second-pc'], line)
        for line in (most + 'n', '', ' ', ' a line', 'a line ', 'a\nline', 'a\tline', 'a\x00line', 'a\x1b[31mline', 'a\u2028line', 7, None, ['a line']):
            with self.subTest(line=line):
                self.wrong({'about': {'antenna': line}}, 'about: "antenna" is a line: 1 to 200 characters that all print')
        self.wrong({'about': {'stand': 'A stand'}}, 'about: "stand" is none of antenna, second-pc')
        # a name is still held to a label's length, the page's own too
        self.wrong({'names': {'page': 'n' * (build.LABEL + 1)}}, 'names: "page" is a label: 1 to 64 characters')
        self.assertEqual(self.read({'names': {'page': 'This PC · its fans'}}).build['names']['page'], 'This PC · its fans')

    def test_a_pose_is_a_spot_on_the_desk_and_a_turn(self):
        found = self.read({'poses': {'pad': [-900, 700.5, -90]}})
        self.assertEqual((found.problems, found.build['poses']), ((), {**SAMPLE['poses'], 'pad': (-900.0, 700.5, -90.0)}))
        self.assertEqual(repr(found.build['poses']['pad']), '(-900.0, 700.5, -90.0)', 'a whole number is a float there too')
        for at in ([build.DESK_REACH, -build.DESK_REACH, build.TURN], [0, 0.0, -build.TURN]):
            self.assertEqual(self.read({'poses': {'stand': at}}).build['poses']['stand'], tuple(float(n) for n in at))     # as far as it may be
        self.assertEqual(build.TURN, 360.0)
        far = build.DESK_REACH + 0.5
        for value in ('here', [1, 2], [1, 2, 3, 4], [1, 2, True], ['1', 2, 3], [1, None, 3], [[1], 2, 3], {'x': 1, 'z': 2, 'turn': 3}, 7, None,
                      [far, 0, 0], [0, -far, 0], [0, 0, build.TURN + 0.5], [0, 0, -build.TURN - 0.5], [0, 0, 1e300], [10 ** 400, 0, 0]):
            with self.subTest(value=str(value)[:24]):
                self.wrong({'poses': {'stand': value}}, 'poses: "stand" is [x, z, turn]', 'neither past 5000 either way', 'not past 360 either way')
        self.wrong({'poses': {'keyboard': [1, 2, 3]}}, 'poses: "keyboard" is none of stand, antenna, pad, mouse')
        self.wrong('{"poses": {"mouse": [0, 0, NaN]}}', 'cannot be read as JSON', 'no number a build holds')

    def test_a_distance_is_a_length_from_nothing_to_the_desks_reach(self):
        found = self.read({'distances': {'keyboard': 55, 'eyes': 0, 'second-pc': build.DESK_REACH}})
        self.assertEqual((found.problems, found.build['distances']), ((), {'keyboard': 55.0, 'eyes': 0.0, 'second-pc': build.DESK_REACH}))
        self.assertEqual(repr(found.build['distances']['keyboard']), '55.0')
        for value in (-1, -0.001, build.DESK_REACH + 0.5, True, '94', [94], {'mm': 94}, None, 1e300, 10 ** 400):
            with self.subTest(value=str(value)[:24]):
                self.wrong({'distances': {'keyboard': value}}, 'distances: "keyboard" is a length in millimetres: a number from 0 to 5000')
        self.wrong({'distances': {'monitor': 5}}, 'distances: "monitor" is none of keyboard, eyes, second-pc')
        self.wrong('{"distances": {"eyes": Infinity}}', 'cannot be read as JSON')

    def test_a_card_is_one_the_page_has_a_model_of(self):
        found = self.read({'cards': {'card-top': 'powercolor', 'card-bottom': 'turbo'}})
        self.assertEqual((found.problems, found.build['cards']), ((), {'card-top': 'powercolor', 'card-middle': 'turbo', 'card-bottom': 'turbo'}))
        self.assertEqual(list(found.build['cards']), list(SAMPLE['cards']), 'top to bottom, whatever the order said')
        for value in ('Turbo', 'turbo ', 'a card nobody has drawn', 'none', '', '__proto__', 'constructor', 7, None, True, ['turbo'], {'model': 'turbo'}):
            with self.subTest(value=value):
                self.wrong({'cards': {'card-top': value}}, 'cards: "card-top" is one of turbo, powercolor')
        self.wrong({'cards': {'card-fourth': 'turbo'}}, 'cards: "card-fourth" is none of card-top, card-middle, card-bottom')
        self.wrong({'cards': {'PCIEX16': 'turbo'}}, 'cards: "PCIEX16" is none of')

    def test_what_stands_in_the_other_pc_is_a_name_its_place_has(self):
        found = self.read({'second-pc': {'cooler': 'none', 'cable-cover': 'on', 'head': 'front'}})
        self.assertEqual((found.problems, found.build['second-pc']),
                         ((), {**SAMPLE['second-pc'], 'cooler': 'none', 'cable-cover': 'on', 'head': 'front'}))
        nothing = {place: names[-1] for place, names in build.SECOND_PC.items()}
        self.assertEqual(self.read({'second-pc': nothing}).build['second-pc'], nothing)
        self.assertEqual({place: nothing[place] for place in ('supply', 'cable-cover', 'board', 'memory', 'cooler', 'card')},
                         {'supply': 'none', 'cable-cover': 'off', 'board': 'none', 'memory': 'none', 'cooler': 'none', 'card': 'none'})
        self.wrong({'second-pc': {'cooler': 'off'}}, 'second-pc: "cooler" is one of titan-360, none')
        self.wrong({'second-pc': {'head': 'none'}}, 'second-pc: "head" is one of front, rear')
        self.wrong({'second-pc': {'board': 'titan-360'}}, 'second-pc: "board" is one of b550-tomahawk, none')         # another place's name
        self.wrong({'second-pc': {'screen': 'none'}}, 'second-pc: "screen" is none of supply, cable-cover, board')
        for value in (True, False, None, 0, ['none'], {'stands': 'none'}, 'None', ' none', ''):
            with self.subTest(value=value):
                self.wrong({'second-pc': {'memory': value}}, 'second-pc: "memory" is one of ripjaws-v, none')

    def test_a_name_said_twice(self):
        self.wrong('{"names": {"case-strip": "one", "case-strip": "another"}}', '"case-strip" is said twice')
        self.wrong('{"places": {}, "places": {}}', '"places" is said twice')

    def test_one_wrong_value_and_nothing_of_the_file_is_used(self):
        """Never a mix: the place that is right in this file is not taken either."""
        said = self.wrong({'places': {'mouse': [1, 2, 3], 'stand': 'beside it'}, 'names': {'power-supply': 'Another'}}, 'places: "stand"')
        self.assertNotIn('mouse', said)

    def test_many_faults_are_counted_not_listed(self):
        found = self.read({'places': {f'place-{n}': [0, 0, 0] for n in range(50)}})
        self.assertEqual((len(found.problems), found.problems[-1]), (build.MOST + 1, f'and {50 - build.MOST} more'))
        self.assertEqual(found.build, SAMPLE)

    def test_a_file_too_large_is_not_read(self):
        whole = json.dumps({'places': {'mouse': [1, 2, 3]}})
        self.assertEqual(self.read(whole + ' ' * (build.LIMIT - len(whole))).build['places']['mouse'], (1.0, 2.0, 3.0))
        self.wrong(whole + ' ' * (build.LIMIT + 1 - len(whole)), f'larger than {build.LIMIT} bytes')
        self.wrong(b'[' * (4 * build.LIMIT), 'larger than')

    def test_lists_nested_deep_never_raise(self):
        for depth in (100, 2000, 30000):
            with self.subTest(depth=depth):
                self.wrong('[' * depth + ']' * depth)
                self.wrong('{"names": {"case-strip": %s}}' % ('[' * depth + ']' * depth))

    def test_what_is_not_a_plain_file_is_not_opened(self):
        refused = build.Read(SAMPLE, ('it is not a plain file',), self.file, False)
        self.file.mkdir()
        with patch('os.open', side_effect=AssertionError('it was opened')):
            self.assertEqual(build.read(self.folder), refused)
        self.file.rmdir()
        if hasattr(os, 'mkfifo'):               # a pipe in the file's place, with nobody writing to it
            os.mkfifo(self.file)
            with patch('os.open', side_effect=AssertionError('it was opened')):
                self.assertEqual(build.read(self.folder), refused)
            # ... and one put there between the look and the opening: opened without waiting for a writer, and not read
            look = os.stat
            with patch('os.stat', lambda path, *args, **kwargs: look(build.SAMPLE)), patch('os.read', side_effect=AssertionError('it was read')):
                self.assertEqual(build.read(self.folder), refused)

    def test_what_is_said_of_a_file_never_carries_its_text(self):
        mark = 'A-MARK-OF-THE-FILE-' * 6
        for value in ({mark: 1}, {'places': {mark: [1, 2, 3]}}, {'names': {'case-strip': mark}}, {'places': {'mouse': [mark, 2, 3]}}):
            with self.subTest(value=str(value)[:30]):
                said = self.wrong(value)
                self.assertNotIn(mark[:60], said, 'no more than a short beginning of anything the file holds')


class FolderRuleTests(unittest.TestCase):
    """The build is in the PC's one folder: build.state_dir() is state.state_dir()'s and
    pair.state_dir()'s rule, which this file writes out once more to load nothing of the app."""

    class Made(PurePosixPath):
        """A path that can be made whatever system the test says this is, with a made-up home."""

        @classmethod
        def home(cls):
            return cls('made-up-home')

    def folders(self, system, **said):
        from ledlab import pair, state
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ))
            for module in (build, state, pair):
                stack.enter_context(patch.object(module, 'Path', self.Made))
            for name in ('XDG_STATE_HOME', 'LOCALAPPDATA'):
                os.environ.pop(name, None)
            os.environ.update(said)
            stack.enter_context(patch.object(os, 'name', system))
            return str(build.state_dir()), str(state.state_dir()), str(pair.state_dir())

    def test_it_is_the_folder_of_everything_else_that_is_the_pcs_own(self):
        cases = (('posix', {'XDG_STATE_HOME': 'made-up-state'}, 'made-up-state/rgb'),
                 ('posix', {}, 'made-up-home/.local/state/rgb'),
                 ('posix', {'XDG_STATE_HOME': ''}, 'made-up-home/.local/state/rgb'),
                 ('posix', {'LOCALAPPDATA': 'made-up-data'}, 'made-up-home/.local/state/rgb'),
                 ('nt', {'LOCALAPPDATA': 'made-up-data'}, 'made-up-data/rgb-hardware'),
                 ('nt', {'XDG_STATE_HOME': 'made-up-state'}, 'made-up-home/rgb-hardware'))
        for system, said, folder in cases:
            with self.subTest(system=system, said=said):
                self.assertEqual(self.folders(system, **said), (folder,) * 3)

    def test_the_file_is_build_json_in_it_or_in_the_folder_that_is_named(self):
        self.addCleanup(build.use, None)
        build.use(None)
        self.assertEqual(build.build_file(), build.state_dir() / 'build.json')
        build.use('a-folder')
        self.assertEqual(build.build_file(), Path('a-folder') / 'build.json')
        self.assertEqual(build.build_file('another'), Path('another') / 'build.json')

    def test_a_folder_named_after_the_build_was_read_changes_nothing_of_what_is_held(self):
        self.addCleanup(build.use, None)
        held = build.held()
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, 'build.json').write_text(json.dumps({'places': {'mouse': [1, 2, 3]}}))
            build.use(folder)
            self.assertIs(build.held(), held)
            self.assertEqual(build.read().build['places']['mouse'], (1.0, 2.0, 3.0))      # a reading of its own is the named folder's


class CommandTests(Folder):
    """python3 -m ledlab.build: what it says, and that it only reads."""

    def setUp(self):
        super().setUp()
        self.addCleanup(build.use, None)
        build.use(self.folder)

    def run_it(self, *words):
        """(what the command returned, its lines) with only its own file and the sample opened, and nothing listed."""
        said, opened, real = [], [], os.open

        def watched(path, *args, **kwargs):
            opened.append(os.fspath(path))
            return real(path, *args, **kwargs)
        before = {path.name: path.read_bytes() for path in self.folder.iterdir() if path.is_file()}
        with patch('os.open', watched), patch('os.listdir', side_effect=AssertionError('the folder was listed')), \
                patch('os.scandir', side_effect=AssertionError('the folder was listed')):
            code = build.main(list(words), say=said.append)
        self.assertLessEqual(set(opened), {str(self.file), str(build.SAMPLE)})
        self.assertEqual({path.name: path.read_bytes() for path in self.folder.iterdir() if path.is_file()}, before, 'it changed a file')
        return code, said

    def test_no_file_says_the_sample_stands_and_shows_it(self):
        for words in ((), ('check',)):
            code, said = self.run_it(*words)
            self.assertEqual(code, 0)
            self.assertTrue(said[0].startswith(f'{self.file}: no file, which is fine: the sample build stands'), said[0])
            self.assertIn('python3 -m ledlab.build sample', said[0])
            self.assertIn('  fan 1: -261, 392, 45', said)
            self.assertIn('  pad-edge: -878, 0, 1413', said)
            self.assertIn('  power-supply: HX1500i SHIFT', said)
            self.assertIn('  case-strip: FRAME 5000D front ARGB strip', said)
            self.assertIn('  page: FRAME 5000D · Live fans', said)
            self.assertIn('  this-pc: This PC', said)
            self.assertIn('  other-pc: The other PC', said)
            self.assertIn('  second-pc: The other PC on the desk, in a Corsair 7000D AIRFLOW full tower with an HX1200i SHIFT power supply.', said)
            self.assertIn('  pad: at -825, 805, turned 85', said)
            self.assertIn('  keyboard: 94', said)
            self.assertIn('  card-bottom: powercolor', said)
            self.assertIn('  cable-cover: off', said)
            self.assertEqual(len(said), 1 + len(build.PARTS) + sum(len(names) for names in SAMPLE.values()))
            self.assertEqual(len(said), 1 + 8 + 12 + 8 + 5 + 2 + 4 + 3 + 3 + 8)
        self.assertFalse(self.file.exists(), 'it made the file')

    def test_a_right_file_is_said_whole_with_what_it_says(self):
        self.write({'places': {'mouse': [-600, 20.5, 300]}, 'names': {'power-supply': 'A made-up supply'},
                    'poses': {'mouse': [-600, 300, 90]}, 'distances': {'eyes': 600.5}, 'cards': {'card-middle': 'powercolor'},
                    'second-pc': {'card': 'none'}, 'about': {'antenna': 'A radio.'}})
        code, said = self.run_it()
        self.assertEqual(code, 0)
        self.assertTrue(said[0].startswith(f'{self.file}: whole.'), said[0])
        self.assertIn('  mouse: -600, 20.5, 300', said)
        self.assertIn('  power-supply: A made-up supply', said)
        for line in ('  mouse: at -600, 300, turned 90', '  eyes: 600.5', '  card-middle: powercolor', '  card: none', '  antenna: A radio.',
                     '  card-top: turbo', '  cooler: titan-360'):
            self.assertIn(line, said)
        self.assertIn('  stand: 510, 15, 80', said)                 # where the file says nothing, the sample's

    def test_a_wrong_file_is_said_wrong_with_why_and_ends_1(self):
        self.write({'places': {'mouse': [1, 2, 3], 'sofa': [1, 2, 3]}})
        for words in ((), ('check',)):
            code, said = self.run_it(*words)
            self.assertEqual(code, 1)
            self.assertTrue(said[0].startswith(f'{self.file}: wrong, so nothing of it is used and the whole sample build stands'), said[0])
            self.assertIn('  places: "sofa" is none of stand, stand-logo, mouse, pad-right, pad-logo, pad-edge, keys, rings', said)
            self.assertIn('  mouse: -611, 20, 312', said)           # the sample's, not the file's

    def test_sample_prints_the_sample_as_a_file_a_pc_can_start_from(self):
        code, said = self.run_it('sample')
        self.assertEqual(code, 0)
        self.assertEqual('\n'.join(said) + '\n', build.SAMPLE.read_text(encoding='utf-8'))
        self.assertEqual(self.read('\n'.join(said)), build.Read(SAMPLE, (), self.file, True))

    def test_any_other_word_gets_the_manual(self):
        code, said = self.run_it('write')
        self.assertEqual((code, said), (2, [build.__doc__.strip()]))
        self.assertIn('python3 -m ledlab.build sample', said[0])
        self.assertIn('Data only', said[0])

    def test_it_says_nothing_of_what_else_the_folder_holds(self):
        """Keys are kept in this folder. The command names its own file and no other, and reads no other."""
        for name in ('beat.key', 'role.json', 'settings.json'):
            (self.folder / name).write_text('A-MARK-IN-ANOTHER-FILE')
        (self.folder / 'players').mkdir()
        for value in (None, {'places': {'mouse': [1, 2, 3]}}, {'places': {'sofa': 1}}, '{'):
            if value is not None:
                self.write(value)
            for words in ((), ('check',), ('sample',), ('write',)):
                with self.subTest(value=value, words=words):
                    said = '\n'.join(self.run_it(*words)[1])
                    for other in ('beat.key', 'role.json', 'settings.json', 'players', 'A-MARK-IN-ANOTHER-FILE'):
                        self.assertNotIn(other, said)
                    self.assertEqual(said.count(str(self.folder)), said.count(str(self.file)), 'a path in the folder that is not its own file')


def fresh(code, *words, **env):
    """`code` in a Python of its own, with the checkout to load from and `env` set: what it printed last."""
    done = subprocess.run([sys.executable, '-c', code, *words], env={**os.environ, 'PYTHONPATH': str(ROOT), **env},
                          capture_output=True, text=True, timeout=180)
    if done.returncode:
        raise AssertionError(f'it ended {done.returncode}:\n{done.stderr[-2000:]}')
    return done.stdout.strip().splitlines()[-1]


class LoadTests(Folder):
    """What only a Python of its own can show: what loading brings with it, and which folder is read."""

    # As `python3 -m ledlab WORDS --help` starts: the app's files are loaded and its command line read,
    # and it ends at its own help before anything is started. Then what the tables hold is said.
    STARTED = ('import json, runpy, sys\n'
               "sys.argv = ['ledlab', *sys.argv[1:], '--help']\n"
               'try:\n'
               "    runpy.run_module('ledlab', run_name='__main__')\n"
               'except SystemExit:\n'
               '    pass\n'
               'from ledlab import build, looks\n'
               'held = build.held()\n'
               "print('\\n' + json.dumps([looks.PLACES['mouse'], str(held.path), held.own, list(held.problems)]))\n")

    def own_folder(self, value):
        """A made-up PC's own folder, by the name each system gives it, with `value` as its build.json:
        (the words that make a Python's PC that one, the folder)."""
        top = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in ('rgb', 'rgb-hardware'):
            (top / name).mkdir()
            (top / name / 'build.json').write_text(json.dumps(value))
        return {'XDG_STATE_HOME': str(top), 'LOCALAPPDATA': str(top)}, top / ('rgb-hardware' if os.name == 'nt' else 'rgb')

    def test_the_file_loads_nothing_of_the_app(self):
        said = fresh('import sys; import ledlab.build\n'
                     'print(sorted(name for name in sys.modules if name.split(".")[0] == "ledlab"), ledlab.build._HELD)')
        self.assertEqual(said, "['ledlab', 'ledlab.build'] None", 'and nothing is read before it is asked for')

    def test_an_app_started_on_a_folder_reads_that_folders_build(self):
        own, _ = self.own_folder({'places': {'mouse': [4, 5, 6]}})
        self.write({'places': {'mouse': [7, 8, 9]}})
        for words in (('--state-dir', str(self.folder)), (f'--state-dir={self.folder}',), ('--port', '0', '--state-d', str(self.folder))):
            with self.subTest(words=words):
                self.assertEqual(json.loads(fresh(self.STARTED, *words, **own)), [[7.0, 8.0, 9.0], str(self.file), True, []])

    def test_an_app_started_on_no_folder_reads_this_pcs_own(self):
        own, folder = self.own_folder({'places': {'mouse': [4, 5, 6]}})
        self.write({'places': {'mouse': [7, 8, 9]}})
        self.assertEqual(json.loads(fresh(self.STARTED, **own)), [[4.0, 5.0, 6.0], str(folder / 'build.json'), True, []])
        self.assertEqual(json.loads(fresh(self.STARTED, '--port', '0', **own))[0], [4.0, 5.0, 6.0])

    def test_a_wrong_build_stops_no_file_from_loading_and_the_tables_are_the_samples(self):
        own, folder = self.own_folder({'places': {'mouse': [4, 5, 6], 'sofa': [1, 2, 3]}})
        mouse, path, is_own, problems = json.loads(fresh(self.STARTED, **own))
        self.assertEqual((mouse, path, is_own), (list(SAMPLE['places']['mouse']), str(folder / 'build.json'), False))
        self.assertEqual(len(problems), 1)
        self.assertIn('places: "sofa" is none of', problems[0])
        (folder / 'build.json').write_bytes(b'\x00\xff not a build at all')
        self.assertEqual(json.loads(fresh(self.STARTED, **own))[:3], [list(SAMPLE['places']['mouse']), str(folder / 'build.json'), False])


if __name__ == '__main__':
    unittest.main()
