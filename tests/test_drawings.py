"""The page draws what a PC has: the shelf of drawings (ledlab/drawings.py), a config's `drawn`
(ledlab/config.py), and what the viewer tells the page of it (ledlab/fan_map.py, `desk`).

docs/MULTI_MACHINE.md, "For anyone's PC": every drawing ships, and each shows on the page of a
PC that has the thing. A part of `parts` brings its own drawing; a thing the app lights nothing
of is drawn where the config's `drawn` names it; a drawing that stands in another is drawn only
where that other stands. A PC that names nothing has nothing drawn.

Every viewer here is told its PC by the test or is told of none, in a folder of the test's own:
no config of this PC is read and no app is asked."""
import ast
import http.client
import json
from pathlib import Path
import re
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.request import urlopen

from ledlab import beatlink, config, drawings, fan_map, leading, pair, parts
from tests import sample

ROOT = Path(__file__).resolve().parents[1]
# The four made-up PCs the page's own tests build (tests/test_case_desk.mjs), as a config says them.
EVERYTHING = {'parts': sample.PARTS, 'drawn': sample.DRAWN, 'second': True}
NOTHING = {'parts': [], 'drawn': [], 'second': False}
KEYS_AND_MOUSE = {'parts': ['keyboard', 'mouse'], 'drawn': [], 'second': False}
TWELVE_FANS = {'parts': ['twelve-fans'], 'drawn': [], 'second': False}
# And a PC whose own hubs the app drives, with nothing else: it has itself drawn, in the case its map names.
OWN_HUBS = {'parts': ['hubs'], 'drawn': [], 'second': False}
# The sample PC's whole page (tests/sample.py: every part but `hubs`): every drawing but `own-pc`, which a
# PC's own hubs bring and that PC has not.
SAMPLE_PAGE = tuple(name for name in drawings.PAGE if name != 'own-pc')
# A slave's map as it tells it (tests/test_leading.py has the rules it is read back by).
TOLD = {'case': '7000d', 'devices': [('AB12-1', 'lx', 18, 'front-1', 'out', 0, 'outer', 'intake')]}


def sample_config(tool):
    """SAMPLE_CONFIG as a checks' file writes it, read from its text: the file is not loaded."""
    tree = ast.parse((ROOT / 'tools' / 'verify' / tool).read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(target, 'id', None) == 'SAMPLE_CONFIG' for target in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f'{tool} has no SAMPLE_CONFIG')


def js_list(source, name):
    """The names in `const <name> = Object.freeze([...])` of a page module, as its text has them."""
    body = re.search(rf'export const {name} = Object\.freeze\(\[(.*?)\]\)', source, re.S).group(1)
    return re.findall(r"'([^']+)'", body)


class ShelfTests(unittest.TestCase):
    def test_every_drawing_says_what_it_is_in_a_line(self):
        for name, drawing in (*drawings.BROUGHT.items(), *drawings.SHELF.items()):
            self.assertTrue(drawing.says and '\n' not in drawing.says and not drawing.says.endswith('.'), name)

    def test_a_card_drawing_says_the_card_the_build_names_for_its_slot(self):
        """Which card is in which slot is one PC's own (build.py, `cards`). With the sample build the three
        lines are the ones the shelf always had."""
        from ledlab import build
        self.assertEqual({name: drawings.SHELF[name] for name in drawings.CARD_SLOTS}, drawings.card_drawings(build.get()['cards']))
        self.assertEqual([(name, drawing.says, drawing.needs) for name, drawing in drawings.card_drawings(build.sample()['cards']).items()], [
            ('card-top', "an ASUS Turbo Radeon AI PRO R9700 graphics card in that board's top slot (PCIEX16)", ('board',)),
            ('card-middle', "a second ASUS Turbo Radeon AI PRO R9700 in that board's middle slot (PCIEX8)", ('board',)),
            ('card-bottom', "a PowerColor Radeon AI PRO R9700 graphics card in that board's bottom slot (PCIEX4)", ('board',))])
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
                                          'palm-rest', 'antenna'))

    def test_a_part_brings_its_own_drawing_and_every_part_named_is_on_the_parts_shelf(self):
        for name, drawing in drawings.BROUGHT.items():
            self.assertTrue(drawing.parts, name)
            for part in drawing.parts:
                self.assertIn(part, parts.NAMES, name)
        self.assertEqual(drawings.brought([]), ())
        self.assertEqual(drawings.brought(['mouse', 'keyboard']), ('keyboard', 'mouse'))
        self.assertEqual(drawings.brought(['deck']), ('keyboard',))             # the deck is in the keyboard
        self.assertEqual(drawings.brought(['keyboard', 'deck']), ('keyboard',))
        self.assertEqual(drawings.brought(parts.NAMES), tuple(drawings.BROUGHT))
        # the parts that bring no drawing of their own: they show in another's, or are only read
        self.assertEqual(drawings.brought(['case-strip', 'ram', 'board', 'power-supply', 'card-fans']), ())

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
        self.assertEqual(drawings.named(['monitor', 'board', 'monitor', 'a-toaster', 'keyboard']), ('board', 'monitor'))
        self.assertEqual(drawings.named('board'), ('board',))
        self.assertEqual(drawings.named(iter(['antenna', 'memory'])), ('memory', 'antenna'))
        self.assertEqual(drawings.named([]), ())

    def test_the_made_up_pcs_of_the_tests_and_the_checks_name_every_drawing(self):
        self.assertEqual(sample.DRAWN, list(drawings.NAMES))
        for tool in ('regress.py', 'fakes.py'):
            self.assertEqual(sample_config(tool)['drawn'], list(drawings.NAMES), tool)
            self.assertEqual(config.check(sample_config(tool))[1], [], tool)       # and their whole config is right


class StandsTests(unittest.TestCase):
    def test_every_part_and_every_drawing_is_the_whole_page(self):
        # the sample PC's whole page: every drawing but the one a PC's own hubs bring, which it has not (SAMPLE_PAGE)
        self.assertEqual(drawings.stands(sample.PARTS, sample.DRAWN, second=True), SAMPLE_PAGE)
        self.assertEqual(drawings.stands(), drawings.PAGE)                      # told of no PC: all of it
        self.assertEqual(drawings.stands(sample.PARTS, sample.DRAWN), SAMPLE_PAGE[:-1])

    def test_a_pc_whose_own_hubs_the_app_drives_has_itself_drawn(self):
        self.assertEqual(drawings.BROUGHT['own-pc'].parts, ('hubs',))
        self.assertEqual(drawings.stands(['hubs'], []), ('own-pc',))
        self.assertEqual(drawings.stands(['keyboard', 'hubs'], ['monitor']), ('own-pc', 'keyboard', 'monitor'))
        self.assertEqual(drawings.stands(['hubs'], [], second=True), ('own-pc', 'second-pc'))        # and its slave beside it
        # nothing of the FRAME 5000D's stands in it: the board, its sticks and its cards are that case's
        self.assertEqual(drawings.stands(['hubs'], ['board', 'memory', 'card-top', 'power-supply']), ('own-pc',))
        self.assertEqual(drawings.lacks(['hubs'], ['board']), [('board', 'frame-5000d')])
        self.assertEqual(drawings.how('own-pc'), 'own-pc, which "hubs" in "parts" brings')

    def test_nothing_named_is_nothing_drawn(self):
        self.assertEqual(drawings.stands([], []), ())
        self.assertEqual(drawings.stands((), None), ())
        self.assertEqual(drawings.stands(None, ()), ())
        self.assertEqual(drawings.stands([], [], second=True), ('second-pc',))

    def test_a_keyboard_and_a_mouse_and_the_twelve_fans_alone(self):
        self.assertEqual(drawings.stands(['keyboard', 'mouse'], []), ('keyboard', 'mouse'))
        self.assertEqual(drawings.stands(['twelve-fans'], []), ('frame-5000d',))

    def test_a_drawing_stands_only_where_what_it_stands_in_does(self):
        self.assertEqual(drawings.stands([], ['board', 'memory', 'card-top', 'power-supply', 'palm-rest']), ())
        self.assertEqual(drawings.stands(['twelve-fans'], ['memory', 'card-top', 'processor']), ('frame-5000d',))     # no board: none of them
        self.assertEqual(drawings.stands(['twelve-fans'], ['card-top', 'board', 'power-supply']), ('frame-5000d', 'board', 'card-top', 'power-supply'))
        self.assertEqual(drawings.stands(['deck'], ['palm-rest']), ('keyboard', 'palm-rest'))
        self.assertEqual(drawings.stands(['mouse'], ['palm-rest', 'monitor', 'antenna']), ('mouse', 'monitor', 'antenna'))
        # what is in the way is said, for the config's check
        self.assertEqual(drawings.lacks(['twelve-fans'], ['memory', 'card-top', 'board']), [])
        self.assertEqual(drawings.lacks([], ['card-top', 'board', 'monitor', 'palm-rest']),
                         [('board', 'frame-5000d'), ('card-top', 'board'), ('palm-rest', 'keyboard')])
        self.assertEqual(drawings.how('frame-5000d'), 'frame-5000d, which "twelve-fans" in "parts" brings')
        self.assertEqual(drawings.how('keyboard'), 'keyboard, which "keyboard" or "deck" in "parts" brings')
        self.assertEqual(drawings.how('board'), '"board" in "drawn"')

    def test_a_name_no_shelf_has_brings_nothing(self):
        self.assertEqual(drawings.stands(['a-toaster', 'mouse'], ['a-kettle', 'frame-5000d', 'second-pc', 'keyboard', 'monitor']), ('mouse', 'monitor'))


class ConfigTests(unittest.TestCase):
    """`drawn` in a PC's config.json: checked like every part of that file."""

    def test_none_named_is_none(self):
        for nothing in ({}, {'drawn': []}):
            said, faults = config.check(nothing)
            self.assertEqual((said['drawn'], faults), ((), []))

    def test_every_drawing_may_be_named_with_every_part_and_comes_back_in_the_shelfs_order(self):
        said, faults = config.check({'parts': sample.PARTS, 'drawn': list(reversed(drawings.NAMES))})
        self.assertEqual((said['drawn'], faults), (drawings.NAMES, []))
        said, faults = config.check({'drawn': ['antenna', 'monitor']})
        self.assertEqual((said['drawn'], faults), (('monitor', 'antenna'), []))

    def test_a_name_the_shelf_has_not_is_said_and_left_out_and_the_others_stand(self):
        for wrong in ('keyboard', 'frame-5000d', 'second-pc', 'Monitor', '', 5, None, True, ['monitor'], {'monitor': True}, 'moni\ntor'):
            said, faults = config.check({'drawn': ['monitor', wrong, 'antenna']})
            self.assertEqual(said['drawn'], ('monitor', 'antenna'), wrong)
            self.assertEqual(len(faults), 1, wrong)
            self.assertTrue(faults[0].startswith('drawn: ') and 'left out' in faults[0], faults)
            self.assertNotIn('\n', faults[0])

    def test_a_name_twice_is_taken_once_and_said(self):
        said, faults = config.check({'drawn': ['monitor', 'monitor']})
        self.assertEqual((said['drawn'], faults), (('monitor',), ['drawn: monitor is named twice; it is taken once']))

    def test_what_is_no_list_names_none(self):
        for wrong in ('monitor', {'monitor': True}, 3, True, None):
            said, faults = config.check({'drawn': wrong})
            self.assertEqual(said['drawn'], (), wrong)
            self.assertEqual(len(faults), 1, wrong)
            self.assertTrue(faults[0].startswith('drawn: a list of names'), faults)

    def test_a_drawing_with_nothing_to_stand_in_is_said_and_left_out(self):
        said, faults = config.check({'parts': ['keyboard'], 'drawn': ['card-top', 'board', 'monitor', 'palm-rest']})
        self.assertEqual(said['drawn'], ('monitor', 'palm-rest'))
        self.assertEqual(faults, ['drawn: board is drawn only with frame-5000d, which "twelve-fans" in "parts" brings; this config has not that, so it is left out',
                                  'drawn: card-top is drawn only with "board" in "drawn"; this config has not that, so it is left out'])
        said, faults = config.check({'parts': ['twelve-fans'], 'drawn': ['card-top', 'board']})
        self.assertEqual((said['drawn'], faults), (('board', 'card-top'), []))

    def test_a_wrong_drawn_changes_no_other_part_and_wrong_parts_are_not_counted_as_had(self):
        said, faults = config.check({'parts': ['keyboard', 'mouse'], 'drawn': 'everything', 'night': False})
        self.assertEqual((said['parts'], said['night'], said['drawn']), (('keyboard', 'mouse'), None, ()))
        self.assertEqual(len(faults), 1)
        said, faults = config.check({'parts': 'twelve-fans', 'drawn': ['board']})      # no list of parts: none is had, so no case
        self.assertEqual((said['parts'], said['drawn']), ((), ()))
        self.assertEqual(len(faults), 2)

    def test_the_command_says_the_drawings(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, 'config.json').write_text(json.dumps({'parts': ['mouse'], 'drawn': ['monitor', 'board']}))
            config.use(folder)
            self.addCleanup(config.use, None)
            lines = []
            self.assertEqual(config.main([], lines.append), 0)
            self.assertIn('drawn: monitor', lines)
            self.assertTrue(any(line.startswith('wrong: drawn: board is drawn only with frame-5000d') for line in lines), lines)
            lines.clear()
            self.assertEqual(config.main(['check'], lines.append), 1)
            Path(folder, 'config.json').write_text(json.dumps({'parts': ['mouse']}))
            lines.clear()
            self.assertEqual(config.main([], lines.append), 0)
            self.assertTrue(any(line.startswith('drawn: none besides what the parts bring') for line in lines), lines)


class DeskTests(unittest.TestCase):
    """What the viewer tells the page: `desk` in GET /api/topology."""

    def test_the_four_made_up_pcs(self):
        # the sample PC: every part it has, which is every part but `hubs` (its fans are the hub service's, and one
        # hub is never driven two ways: parts.py)
        self.assertEqual(sample.PARTS, [name for name in parts.NAMES if name != 'hubs'])
        self.assertEqual(fan_map.desk_of(EVERYTHING), {'parts': sample.PARTS, 'draws': list(SAMPLE_PAGE)})
        self.assertEqual(fan_map.desk_of(NOTHING), {'parts': [], 'draws': []})
        self.assertEqual(fan_map.desk_of(KEYS_AND_MOUSE), {'parts': ['keyboard', 'mouse'], 'draws': ['keyboard', 'mouse']})
        self.assertEqual(fan_map.desk_of(TWELVE_FANS), {'parts': ['twelve-fans'], 'draws': ['frame-5000d']})
        self.assertEqual(fan_map.desk_of(OWN_HUBS), {'parts': ['hubs'], 'draws': ['own-pc']})
        # told of no PC, a viewer has all of both shelves: what a test's or a tool's viewer shows. The page makes
        # the sample PC's page of it: the one part more on the shelf, `hubs`, brings the PC's own case, which has
        # the FRAME 5000D's place and stands only where that does not (tests/test_case_desk.mjs)
        self.assertEqual(fan_map.desk_of(None), {'parts': list(parts.NAMES), 'draws': list(drawings.PAGE)})
        self.assertEqual([name for name in drawings.PAGE if name not in SAMPLE_PAGE], ['own-pc'])

    def test_the_pages_own_tests_build_the_same_four(self):
        text = (ROOT / 'tests' / 'test_case_desk.mjs').read_text()
        page = (ROOT / 'ledlab' / 'case-desk.js').read_text()
        self.assertEqual(js_list(page, 'DRAWS'), list(drawings.PAGE))          # the page knows every name the viewer may say, and no other
        self.assertEqual(re.search(r"const PARTS = \[(.*?)\];", text).group(1).replace("'", '').split(', '), sample.PARTS)
        self.assertIn('const EVERYTHING = {parts: PARTS, draws: [...DRAWS]};', text)
        for name, made_up in (('NOTHING', NOTHING), ('KEYS_AND_MOUSE', KEYS_AND_MOUSE), ('TWELVE_FANS', TWELVE_FANS)):
            said = re.search(rf'const {name} = \{{parts: \[(.*?)\], draws: \[(.*?)\]\}};', text)
            lists = [[word.strip("'") for word in group.split(', ') if word] for group in said.groups()]
            self.assertEqual({'parts': lists[0], 'draws': lists[1]}, fan_map.desk_of(made_up), name)

    def test_names_are_put_in_the_shelves_order_and_what_is_on_no_shelf_is_left_out(self):
        said = fan_map.desk_of({'parts': ['mouse', 'a-toaster', 'keyboard'], 'drawn': ['antenna', 'a-kettle', 'monitor'], 'second': False})
        self.assertEqual(said, {'parts': ['keyboard', 'mouse'], 'draws': ['keyboard', 'mouse', 'monitor', 'antenna']})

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

    def test_the_topology_keeps_its_twelve_fans_and_gains_the_desk(self):
        answer = self.topology(self.serve())
        self.assertEqual(sorted(answer), ['desk', 'fans'])
        self.assertEqual(len(answer['fans']), 12)                               # as ever, whatever the PC has: the layout's own
        self.assertEqual(sorted(answer['fans'][0]), ['channel', 'id', 'led_count', 'model', 'name'])
        self.assertEqual(answer['desk'], {'parts': list(parts.NAMES), 'draws': list(drawings.PAGE)})
        for made_up in (NOTHING, KEYS_AND_MOUSE, TWELVE_FANS):
            answer = self.topology(self.serve(has=made_up))
            self.assertEqual(len(answer['fans']), 12)
            self.assertEqual(answer['desk'], fan_map.desk_of(made_up))

    def test_it_is_asked_anew_at_every_load_so_a_changed_config_shows_without_a_restart(self):
        now = dict(KEYS_AND_MOUSE)
        server = self.serve(has=lambda: now)
        self.assertEqual(self.topology(server)['desk']['draws'], ['keyboard', 'mouse'])
        now = {'parts': ['keyboard', 'mouse'], 'drawn': ['monitor'], 'second': True}
        self.assertEqual(self.topology(server)['desk']['draws'], ['keyboard', 'mouse', 'monitor', 'second-pc'])

    def test_a_viewer_that_cannot_say_answers_no_desk_and_never_everything(self):
        def broken():
            raise OSError('the folder is gone')
        for has in (broken, {'parts': None}, 'everything', lambda: 5):
            answer = self.topology(self.serve(has=has))
            self.assertNotIn('desk', answer, has)                               # the page then builds nothing and asks again
            self.assertEqual(len(answer['fans']), 12)

    def test_the_running_viewer_goes_by_this_pcs_config_and_its_kept_maps(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        Path(folder, 'config.json').write_text(json.dumps({'parts': ['mouse', 'keyboard'], 'drawn': ['monitor', 'card-top']}))
        config.use(folder)
        self.addCleanup(config.use, None)
        with patch.object(fan_map, 'leads_a_mapped_pc', lambda: False):
            self.assertEqual(fan_map.has_now(), {'parts': ['keyboard', 'mouse'], 'drawn': ['monitor'], 'second': False})
        with patch.object(fan_map, 'leads_a_mapped_pc', lambda: True):
            self.assertEqual(fan_map.desk_of(fan_map.has_now())['draws'], ['keyboard', 'mouse', 'monitor', 'second-pc'])
        # the file as it is at each asking: a change shows without a restart
        Path(folder, 'config.json').write_text(json.dumps({'parts': ['mouse'], 'drawn': ['antenna']}))
        with patch.object(fan_map, 'leads_a_mapped_pc', lambda: False):
            self.assertEqual(fan_map.has_now(), {'parts': ['mouse'], 'drawn': ['antenna'], 'second': False})

    def test_a_config_that_cannot_be_read_is_cannot_say_and_never_a_pc_with_nothing(self):
        """A file cut short while it is saved, or one that is no config at all: the page
        that loads then must wait and ask again, not show an empty desk and say this PC's
        config names nothing. No file at all is a PC that names nothing, as everywhere."""
        folder = self.enterContext(tempfile.TemporaryDirectory())
        config.use(folder)
        self.addCleanup(config.use, None)
        server = self.serve(has=fan_map.has_now)
        with patch.object(fan_map, 'leads_a_mapped_pc', lambda: False):
            self.assertEqual(self.topology(server)['desk'], {'parts': [], 'draws': []})            # no file
            for broken in ('', '{"parts": ["mouse"', '["mouse"]', 'parts: mouse'):
                Path(folder, 'config.json').write_text(broken)
                with self.assertRaises(OSError, msg=broken):
                    fan_map.has_now()
                answer = self.topology(server)
                self.assertNotIn('desk', answer, broken)
                self.assertEqual(len(answer['fans']), 12)
            # a file that reads and has a wrong part is a config: that part has its usual value
            Path(folder, 'config.json').write_text(json.dumps({'parts': ['mouse', 'a-toaster'], 'drawn': 'monitor'}))
            self.assertEqual(self.topology(server)['desk'], {'parts': ['mouse'], 'draws': ['mouse']})
            Path(folder, 'config.json').write_text(json.dumps({'parts': ['mouse'], 'drawn': ['monitor']}))
            self.assertEqual(self.topology(server)['desk'], {'parts': ['mouse'], 'draws': ['mouse', 'monitor']})

    def test_the_other_pc_is_drawn_only_where_this_pc_holds_a_copy_of_a_slaves_map(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.assertFalse(fan_map.leads_a_mapped_pc(folder))                     # nobody paired
        pair.keep(pair.player_key_file('127.0.0.1', folder), beatlink.new_key(), '127.0.0.1')
        self.assertFalse(fan_map.leads_a_mapped_pc(folder))                     # paired, and no map told yet
        leading.keep_map('127.0.0.1', TOLD, folder, wall=lambda: 1000.0)
        self.assertTrue(fan_map.leads_a_mapped_pc(folder))                      # the copy is on this PC: that PC may be off, the app down
        leading.map_file('127.0.0.1', folder).write_text('not a map')
        self.assertFalse(fan_map.leads_a_mapped_pc(folder))
        self.assertFalse(fan_map.leads_a_mapped_pc(Path(folder) / 'gone'))

    def test_the_page_module_is_served_before_any_page_asks_for_it(self):
        self.assertEqual(fan_map.ASSETS['/assets/case-desk.js'], 'case-desk.js')
        self.assertTrue((ROOT / 'ledlab' / 'case-desk.js').is_file())


class PageToolTests(unittest.TestCase):
    """tools/verify/page.py stands a made-up PC up for pictures (a world's `desk`): this
    tree's viewer is told it, and what the app would say holds that PC's lights alone."""

    def test_the_page_tools_canvas_is_the_made_up_pc_the_world_names(self):
        sys.path.insert(0, str(ROOT / 'tools' / 'verify'))
        self.addCleanup(sys.path.remove, str(ROOT / 'tools' / 'verify'))
        import page
        work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        lights = dict(parts.lights())
        told = {'case': '7000d', 'test': '', 'test_device': '', 'age': 0.0, 'devices': []}
        world = {'version': 1, 'lights': lights, 'second': told, 'second_lights': {}, 'layout': None, 'sizes': {},
                 'desk': {'parts': ['keyboard', 'mouse'], 'drawn': ['monitor', 'card-top'], 'second': False}}
        (work / 'world.json').write_text(json.dumps(world))
        (work / 'paint.json').write_text(json.dumps(page.every_light(lights)))
        viewer = page.Viewer(ROOT, range(0, 1), work / 'paint.json', work / 'world.json')     # any free port
        try:
            base = viewer.url.rsplit('/', 1)[0]
            with urlopen(base + '/api/topology', timeout=10) as answer:
                topology = json.load(answer)
            # a card with no board to stand in is not drawn, and no slave's map is this PC's to lead
            self.assertEqual(topology['desk'], {'parts': ['keyboard', 'mouse'], 'draws': ['keyboard', 'mouse', 'monitor']})
            self.assertEqual(len(topology['fans']), 12)
            with urlopen(base + '/api/lighting', timeout=10) as answer:
                lighting = json.load(answer)
            self.assertEqual([device['id'] for device in lighting['layout']['devices']], ['keyboard', 'mouse'])
            self.assertTrue(all(lighting['devices'][name]['colors'] for name in ('keyboard', 'mouse')))       # each painted in its own colours
            with urlopen(base + '/api/motion', timeout=10) as answer:
                self.assertEqual(json.load(answer), {'fans': []})                                  # no fans, no supply
            with urlopen(base + '/api/machines', timeout=10) as answer:
                self.assertEqual(json.load(answer), {'machines': []})
        finally:
            viewer.stop()


if __name__ == '__main__':
    unittest.main()
