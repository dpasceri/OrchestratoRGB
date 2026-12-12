"""The page draws what a PC has: the shelf of drawings (orchestratorgb/page/drawings.py), a build's `drawn`
(orchestratorgb/pc/build.py), and what the viewer tells the page of it (orchestratorgb/page/fan_map.py, `desk`).

docs/MULTI_MACHINE.md, "For anyone's PC": every drawing ships, and each shows on the page of a
PC that has the thing. A part of the config's `parts` brings its own drawing; a thing the app
lights nothing of is drawn where the build's `drawn` names it; a drawing that stands in another
is drawn only where that other stands, with the config's parts as they are when a page asks. A
PC that names nothing has nothing drawn.

Every viewer here is told its PC by the test or is told of none, in a folder of the test's own:
no config or build of this PC is read and no app is asked."""
import ast
import http.client
import json
from pathlib import Path
import re
import tempfile
import threading
import unittest
from unittest.mock import patch

from orchestratorgb.pc import build, config
from orchestratorgb.page import drawings, fan_map
from orchestratorgb.devices import parts
from tests import sample

ROOT = Path(__file__).resolve().parents[1]
# Four made-up PCs, as its config and its build say them (tests/test_case_desk.mjs builds the page of the first two).
EVERYTHING = {'parts': sample.PARTS, 'drawn': sample.DRAWN, 'second': True}
NOTHING = {'parts': [], 'drawn': [], 'second': False}
KEYS_AND_MOUSE = {'parts': ['galleon-100-sd', 'nightsword-rgb'], 'drawn': [], 'second': False}
TWELVE_FANS = {'parts': ['twelve-fans'], 'drawn': [], 'second': False}
# And a PC whose own hubs the app drives, with nothing else: it has itself drawn, in the case its map names.
OWN_HUBS = {'parts': ['icue-link-hub'], 'drawn': [], 'second': False}
# The sample PC's whole page (tests/sample.py: every part but `icue-link-hub`): every drawing but `own-pc`, which a
# PC's own hubs bring and that PC has not.
SAMPLE_PAGE = tuple(name for name in drawings.PAGE if name != 'own-pc')
# A slave's map as it tells it (tests/test_leading.py has the rules it is read back by).
TOLD = {'case': '7000d', 'devices': [('AB12-1', 'lx', 18, 'front-1', 'out', 0, 'outer', 'intake')]}


def sample_of(tool, name):
    """SAMPLE_CONFIG or SAMPLE_BUILD as a checks' file writes it, read from its text: the file is not loaded."""
    tree = ast.parse((ROOT / 'tools' / 'verify' / tool).read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(target, 'id', None) == name for target in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f'{tool} has no {name}')


def js_list(source, name):
    """The names in `const <name> = Object.freeze([...])` of a page module, as its text has them."""
    body = re.search(rf'export const {name} = Object\.freeze\(\[(.*?)\]\)', source, re.S).group(1)
    return re.findall(r"'([^']+)'", body)


class ShelfTests(unittest.TestCase):
    def test_every_drawing_says_what_it_is_in_a_line(self):
        for name, drawing in (*drawings.BROUGHT.items(), *drawings.SHELF.items()):
            self.assertTrue(drawing.says and '\n' not in drawing.says and not drawing.says.endswith('.'), name)

    def test_a_card_drawing_says_the_card_the_build_names_for_its_slot(self):
        """Which card is in which slot is one PC's own (build.py, `cards`): the shelf's three are the ones the
        program's build names, and each line says the card named for its slot, top to bottom."""
        from orchestratorgb.pc import build
        self.assertEqual({name: drawings.SHELF[name] for name in drawings.CARD_SLOTS}, drawings.card_drawings(build.get()['cards']))
        made_up = drawings.card_drawings({'card-top': 'turbo', 'card-middle': 'powercolor', 'card-bottom': 'turbo'})
        self.assertEqual([(name, drawing.says, drawing.needs) for name, drawing in made_up.items()], [
            ('card-top', "an ASUS Turbo Radeon AI PRO R9700 graphics card in that board's top slot (PCIEX16)", ('board',)),
            ('card-middle', "a PowerColor Radeon AI PRO R9700 graphics card in that board's middle slot (PCIEX8)", ('board',)),
            ('card-bottom', "a second ASUS Turbo Radeon AI PRO R9700 in that board's bottom slot (PCIEX4)", ('board',))])
        other = drawings.card_drawings({'card-top': 'powercolor', 'card-middle': 'turbo', 'card-bottom': 'powercolor'})
        self.assertEqual([drawing.says for drawing in other.values()], [
            "a PowerColor Radeon AI PRO R9700 graphics card in that board's top slot (PCIEX16)",
            "an ASUS Turbo Radeon AI PRO R9700 graphics card in that board's middle slot (PCIEX8)",
            "a second PowerColor Radeon AI PRO R9700 in that board's bottom slot (PCIEX4)"])
        alike = drawings.card_places(dict.fromkeys(drawings.CARD_SLOTS, 'turbo'))
        self.assertEqual(list(alike.values()), [('turbo', 1, 'top', 'PCIEX16'), ('turbo', 2, 'middle', 'PCIEX8'), ('turbo', 3, 'bottom', 'PCIEX4')])
        self.assertTrue(drawings.card_drawings(dict.fromkeys(drawings.CARD_SLOTS, 'turbo'))['card-bottom'].says.startswith('a third ASUS Turbo'))
        # the cards a build may name are the ones this shelf has, and the three stand where they always did in its order
        self.assertEqual(tuple(drawings.CARDS), build.CARD_MODELS)
        self.assertEqual(drawings.NAMES, ('board', 'memory', 'processor', 'card-top', 'card-middle', 'card-bottom', 'power-supply', 'monitor',
                                          'palm-rest', 'antenna', 'light-towers'))
        # and the drawings a build may name in `drawn` are this shelf's, in its order (build.py loads nothing of the app)
        self.assertEqual(build.DRAWINGS, drawings.NAMES)

    def test_a_part_brings_its_own_drawing_and_every_part_named_is_on_the_parts_shelf(self):
        for name, drawing in drawings.BROUGHT.items():
            self.assertTrue(drawing.parts, name)
            for part in drawing.parts:
                self.assertIn(part, parts.NAMES, name)
        self.assertEqual(drawings.brought([]), ())
        self.assertEqual(drawings.brought(['nightsword-rgb', 'galleon-100-sd']), ('keyboard', 'mouse'))
        self.assertEqual(drawings.brought(['galleon-100-sd-deck']), ('keyboard',))             # the deck is in the keyboard
        self.assertEqual(drawings.brought(['galleon-100-sd', 'galleon-100-sd-deck']), ('keyboard',))
        self.assertEqual(drawings.brought(parts.NAMES), tuple(drawings.BROUGHT))
        # a drawing's name is the page's, never a part's: the parts that bring one are named by their products
        self.assertEqual(drawings.brought(['keyboard', 'mouse', 'mousepad', 'headset-stand', 'hubs']), ())
        # the parts that bring no drawing of their own: they show in another's, or are only read
        self.assertEqual(drawings.brought(['it8297-strip', 'trident-z-rgb-ddr4', 'x570-aorus-xtreme', 'icue-link-psu', 'card-fans']), ())

    def test_what_a_drawing_needs_is_a_drawing_and_comes_before_it(self):
        seen = list(drawings.BROUGHT)
        for name, drawing in drawings.SHELF.items():
            for need in drawing.needs:
                self.assertIn(need, seen, f'{name} needs {need}')
            seen.append(name)
        self.assertEqual(drawings.NAMES, tuple(drawings.SHELF))
        self.assertFalse(set(drawings.BROUGHT) & set(drawings.SHELF))       # no name means two things to the page
        self.assertEqual(drawings.PAGE, (*drawings.BROUGHT, *drawings.SHELF, drawings.SECOND_PC))
        self.assertEqual(len(set(drawings.PAGE)), len(drawings.PAGE))

    def test_named_keeps_the_shelfs_own_each_once_in_its_order(self):
        self.assertEqual(drawings.named(['monitor', 'board', 'monitor', 'a-toaster', 'keyboard', 'x570-aorus-xtreme']), ('board', 'monitor'))
        self.assertEqual(drawings.named('board'), ('board',))
        self.assertEqual(drawings.named(iter(['antenna', 'memory'])), ('memory', 'antenna'))
        self.assertEqual(drawings.named([]), ())

    def test_the_made_up_pcs_of_the_tests_and_the_checks_name_every_drawing(self):
        self.assertEqual(sample.DRAWN, list(drawings.NAMES))
        for tool in ('regress.py', 'fakes.py'):
            self.assertEqual(sample_of(tool, 'SAMPLE_BUILD')['drawn'], list(drawings.NAMES), tool)
            self.assertEqual(build.check(sample_of(tool, 'SAMPLE_BUILD'), build.sample())[1], [], tool)     # their build is right,
            self.assertEqual(config.check(sample_of(tool, 'SAMPLE_CONFIG'))[1], [], tool)                  # and their config


class StandsTests(unittest.TestCase):
    def test_a_drawing_stands_only_where_what_it_stands_in_does(self):
        self.assertEqual(drawings.stands([], ['board', 'memory', 'card-top', 'power-supply', 'palm-rest']), ())
        self.assertEqual(drawings.stands(['twelve-fans'], ['memory', 'card-top', 'processor']), ('frame-5000d',))     # no board: none of them
        self.assertEqual(drawings.stands(['twelve-fans'], ['card-top', 'board', 'power-supply']), ('frame-5000d', 'board', 'card-top', 'power-supply'))
        self.assertEqual(drawings.stands(['galleon-100-sd-deck'], ['palm-rest']), ('keyboard', 'palm-rest'))
        self.assertEqual(drawings.stands(['nightsword-rgb'], ['palm-rest', 'monitor', 'antenna']), ('mouse', 'monitor', 'antenna'))
        # how a drawing comes to stand, in words: by a part of the config, or by its name in the build
        self.assertEqual(drawings.how('frame-5000d'), 'frame-5000d, which "twelve-fans" in the config\'s "parts" brings')
        self.assertEqual(drawings.how('keyboard'), 'keyboard, which "galleon-100-sd" or "galleon-100-sd-deck" in the config\'s "parts" brings')
        self.assertEqual(drawings.how('board'), '"board" in the build\'s "drawn"')


class BuildTests(unittest.TestCase):
    """`drawn` in a PC's build.json: checked as every part of that file is, by build.py's own rule: a file
    that is wrong anywhere is not used at all, and the whole sample stands, whose `drawn` names none."""

    def read(self, value):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (folder / 'build.json').write_text(json.dumps(value), encoding='utf-8')
        return build.read(folder)

    def test_the_sample_names_none_and_a_file_that_says_none_names_none(self):
        self.assertEqual(build.sample()['drawn'], ())
        for nothing in ({}, {'drawn': []}):
            found = self.read(nothing)
            self.assertEqual((found.build['drawn'], found.problems, found.own), ((), (), True))

    def test_every_drawing_may_be_named_and_comes_back_in_the_shelfs_order(self):
        self.assertEqual(self.read({'drawn': list(reversed(drawings.NAMES))}).build['drawn'], drawings.NAMES)
        self.assertEqual(self.read({'drawn': ['antenna', 'monitor']}).build['drawn'], ('monitor', 'antenna'))

    def test_a_drawing_that_stands_in_a_part_the_config_has_not_is_no_fault_of_the_build(self):
        """What a drawing stands in may be a part, and the parts are the config's, read anew at every asking: the
        build names it, and the page draws it only while what it stands in stands (drawings.stands)."""
        found = self.read({'drawn': ['card-top', 'palm-rest']})
        self.assertEqual((found.build['drawn'], found.problems), (('card-top', 'palm-rest'), ()))
        self.assertEqual(drawings.stands([], found.build['drawn']), ())
        self.assertEqual(drawings.stands(['galleon-100-sd'], found.build['drawn']), ('keyboard', 'palm-rest'))

    def test_a_wrong_drawn_is_a_wrong_file_and_the_whole_sample_stands(self):
        for wrong, words in ((['monitor', 'keyboard'], '"keyboard" is none of board, memory'),
                             (['monitor', 'frame-5000d'], '"frame-5000d" is none of'), (['second-pc'], '"second-pc" is none of'),
                             (['Monitor'], '"Monitor" is none of'), ([5], '5 is none of'), ([None], 'null is none of'),
                             ([['monitor']], '["monitor"] is none of'), (['moni\ntor'], '"moni\\ntor" is none of'),
                             (['monitor', 'monitor'], '"monitor" is said twice'),
                             ('monitor', 'drawn: a list of names'), ({'monitor': True}, 'drawn: a list of names'),
                             (3, 'drawn: a list of names'), (None, 'drawn: a list of names')):
            with self.subTest(wrong=wrong):
                found = self.read({'drawn': wrong, 'places': {'mouse': [1, 2, 3]}})
                self.assertEqual((found.build, found.own), (build.sample(), False))
                said = '\n'.join(found.problems)
                self.assertIn(words, said)
                self.assertTrue(said.startswith('drawn: '), said)
                self.assertTrue(all(line.isprintable() for line in found.problems), found.problems)

    def test_a_config_that_still_names_drawn_is_told_it_is_no_part(self):
        said, faults = config.check({'parts': ['nightsword-rgb'], 'drawn': ['monitor']})
        self.assertEqual(said, {'launchers': (None, None, None), 'ram': None, 'chain': None, 'parts': ('nightsword-rgb',)})
        self.assertEqual(faults, ['drawn: no such part (the parts: chain, launchers, parts, ram)'])

    def test_the_command_says_the_drawings(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        lines = []
        (folder / 'build.json').write_text(json.dumps({'drawn': ['monitor', 'board']}))
        with patch.object(build, '_FOLDER', folder):
            self.assertEqual(build.main([], lines.append), 0)
            self.assertEqual(lines[-2:], ['  board', '  monitor'])
            (folder / 'build.json').write_text(json.dumps({'drawn': ['a-toaster']}))
            lines.clear()
            self.assertEqual(build.main(['check'], lines.append), 1)
            self.assertIn('  drawn: "a-toaster" is none of board, memory, processor, card-top, card-middle, card-bottom, power-supply, '
                          'monitor, palm-rest, antenna, light-towers', lines)
            self.assertEqual(lines[-1], "  none: the page draws what the config's parts bring, and nothing more")    # the sample's


class DeskTests(unittest.TestCase):
    """What the viewer tells the page: `desk` in GET /api/topology."""

    def test_the_four_made_up_pcs(self):
        # the sample PC: every part it has, which is every part but those that bring devices onto a PC's own map (its
        # fans are the twelve fans' hub's, and a PC is lit by the one or the other: parts.py)
        self.assertEqual(sample.PARTS, [name for name in parts.NAMES if name not in parts.MAPPED])
        self.assertEqual(fan_map.desk_of(EVERYTHING), {'parts': sample.PARTS, 'draws': list(SAMPLE_PAGE)})
        self.assertEqual(fan_map.desk_of(NOTHING), {'parts': [], 'draws': []})
        self.assertEqual(fan_map.desk_of(KEYS_AND_MOUSE), {'parts': ['galleon-100-sd', 'nightsword-rgb'], 'draws': ['keyboard', 'mouse']})
        self.assertEqual(fan_map.desk_of(TWELVE_FANS), {'parts': ['twelve-fans'], 'draws': ['frame-5000d']})
        self.assertEqual(fan_map.desk_of(OWN_HUBS), {'parts': ['icue-link-hub'], 'draws': ['own-pc']})
        self.assertEqual(fan_map.desk_of({**OWN_HUBS, 'parts': ['it8297-fans']}), {'parts': ['it8297-fans'], 'draws': ['own-pc']})
        # a build that names a drawing whose stand-in the parts do not bring: the viewer leaves it out
        self.assertEqual(fan_map.desk_of({**KEYS_AND_MOUSE, 'drawn': ['board', 'card-top', 'monitor', 'palm-rest']})['draws'],
                         ['keyboard', 'mouse', 'monitor', 'palm-rest'])
        # told of no PC, a viewer has all of both shelves: what a test's or a tool's viewer shows. The page makes
        # the sample PC's page of it: the parts more on the shelf, those of parts.MAPPED, bring the PC's own case, which has
        # the FRAME 5000D's place and stands only where that does not (tests/test_case_desk.mjs)
        self.assertEqual(fan_map.desk_of(None), {'parts': list(parts.NAMES), 'draws': list(drawings.PAGE)})
        self.assertEqual([name for name in drawings.PAGE if name not in SAMPLE_PAGE], ['own-pc'])

    def serve(self, **given):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        server = fan_map.Server(('127.0.0.1', 0), 'http://127.0.0.1:9', layout_path=Path(folder) / 'fan-layout.json',
                                display_path=Path(folder) / 'displays.json', sizes_path=Path(folder) / 'fan-sizes.json', **given)
        thread = threading.Thread(target=server.serve_forever, args=(.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server

    def topology(self, server):
        connection = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=3)
        self.addCleanup(connection.close)
        connection.request('GET', '/api/topology')
        response = connection.getresponse()
        self.assertEqual(response.status, 200)
        return json.loads(response.read())

    def test_a_viewer_that_cannot_say_answers_no_desk_and_never_everything(self):
        def broken():
            raise OSError('the folder is gone')
        for has in (broken, {'parts': None}, 'everything', lambda: 5):
            answer = self.topology(self.serve(has=has))
            self.assertNotIn('desk', answer, has)                               # the page then builds nothing and asks again
            self.assertEqual(len(answer['fans']), 12)

    def test_the_running_viewer_goes_by_this_pcs_config_its_build_and_its_kept_maps(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        Path(folder, 'config.json').write_text(json.dumps({'parts': ['nightsword-rgb', 'galleon-100-sd']}))
        Path(folder, 'build.json').write_text(json.dumps({'drawn': ['monitor', 'card-top']}))
        config.use(folder)
        self.addCleanup(config.use, None)
        built = build.read(folder).build
        with patch.object(fan_map, 'leads_a_mapped_pc', lambda: False):
            self.assertEqual(fan_map.has_now(built), {'parts': ['galleon-100-sd', 'nightsword-rgb'], 'drawn': ['card-top', 'monitor'],
                                                      'second': False})
        with patch.object(fan_map, 'leads_a_mapped_pc', lambda: True):
            self.assertEqual(fan_map.desk_of(fan_map.has_now(built))['draws'], ['keyboard', 'mouse', 'monitor', 'second-pc'])
        # the config as it is at each asking: a change of parts shows without a restart
        Path(folder, 'config.json').write_text(json.dumps({'parts': ['nightsword-rgb', 'twelve-fans']}))
        with patch.object(fan_map, 'leads_a_mapped_pc', lambda: False):
            self.assertEqual(fan_map.desk_of(fan_map.has_now(built))['draws'], ['frame-5000d', 'mouse', 'monitor'])
        # and the build as this program read it: no build handed in is this program's own
        with patch.object(fan_map, 'leads_a_mapped_pc', lambda: False), patch.object(build, 'get', lambda: built):
            self.assertEqual(fan_map.has_now()['drawn'], ['card-top', 'monitor'])


if __name__ == '__main__':
    unittest.main()
