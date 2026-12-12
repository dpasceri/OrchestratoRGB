"""The 3D page reads one PC's composition from its build: the module ./case-build.js, which the
viewer writes from the PC's checked build (fan_map.build_module; orchestratorgb/pc/build.py checks it).

The side that checks a build is Python and may not load the page's files, so the names a build
may say are written twice: in build.py and drawings.py (the shelf found.py goes by), and in the
page's own files. What is held here, by reading the page's files as text:

- the two lists are alike: the graphics cards a build may name and the slots they are drawn in,
  and what may stand in the other PC on the desk;
- every name a page file takes from the build is one the sample build has, and every pose,
  length and line of the sample build has a file that reads it;
- what a build says in words reaches the page as text, never as markup.

tests/test_case_build.mjs loads the page's files and holds what they make of the sample build
and of a build that says otherwise; tests/test_fan_map.py holds what the viewer answers."""
from pathlib import Path
import re
import unittest

from orchestratorgb.pc import build
from orchestratorgb.page import drawings, fan_map

LEDLAB = Path(__file__).resolve().parents[1] / 'orchestratorgb' / 'page'
MODULE = 'case-build.js'
# How a page file takes the build: this line, word for word.
IMPORT = "import { BUILD } from './case-build.js';"
# A reading of the build in a page file: BUILD, then what it is asked for, a name at a time.
READING = re.compile(r"\bBUILD((?:\.\w+|\['[\w-]+'\]|\[\w+\])+)")
STEP = re.compile(r"\.(\w+)|\['([\w-]+)'\]|\[(\w+)\]")


def source(name):
    return (LEDLAB / name).read_text(encoding='utf-8')


def code(name):
    """A page file's text without its comments."""
    return re.sub(r'/\*.*?\*/|(?<![:\'"`\\])//[^\n]*', '', source(name), flags=re.S)


def page_files():
    """The page's own files, by name: every one but the build's."""
    return sorted(path.name for path in LEDLAB.glob('case-*.js') if path.name != MODULE)


def readings(name):
    """[(part, name or None)] for each reading of the build in a page file that takes it in: None
    where the name is worked out as the page runs (BUILD.cards[draws]). A file that does not take
    the build in reads none of it, whatever it calls a thing of its own."""
    found = []
    if IMPORT not in source(name):
        return found
    for steps in READING.findall(code(name)):
        (part, quoted, worked), *rest = STEP.findall(steps)
        said = None
        if rest:
            plain, quoted_name, worked_name = rest[0]
            said = plain or quoted_name or None
        found.append((part or quoted or worked, said))
    return found


class NamesAlikeTests(unittest.TestCase):
    def test_the_cards_a_build_may_name_are_the_pages_models(self):
        models = re.search(r'export const GPU_MODELS = Object\.freeze\(\{(.*?)\n\}\);', source('case-gpus.js'), re.S).group(1)
        said = re.findall(r"\n  (\w+): \{name: '([^']+)', short: '[^']+', kind: '[^']+', maker: '(\w+)', build: \w+\},", models)
        self.assertEqual(tuple(name for name, _, _ in said), build.CARD_MODELS)
        self.assertEqual(tuple(name for name, _, _ in said), tuple(drawings.CARDS))
        for name, full, maker in said:
            self.assertTrue(full.startswith(drawings.CARDS[name].says), f'{name}: the page calls it {full}')
            self.assertEqual(maker, drawings.CARDS[name].maker[0], name)

    def test_the_slots_a_card_is_drawn_in_are_the_same_three(self):
        cards = source('case-gpus.js')
        slots = re.findall(r"\n  \{id: '(gpu-\d)', draws: '([\w-]+)', slot: '(\w+)', covers: \[\d, \d\]\},", cards)
        self.assertEqual([(draws, slot) for _, draws, slot in slots], [(name, printed) for name, (_, printed) in drawings.CARD_SLOTS.items()])
        self.assertEqual([number for number, _, _ in slots], ['gpu-1', 'gpu-2', 'gpu-3'])
        self.assertEqual([draws for _, draws, _ in slots], list(build.sample()['cards']))
        for word, printed in drawings.CARD_SLOTS.values():
            self.assertIn(f"{printed}: 'the {word} slot ({printed})'", cards)
        # the page takes the card of each slot from the build by its drawing's name, and leaves out one it has no model of
        self.assertIn('CARD_SLOTS.filter(({draws}) => Object.hasOwn(GPU_MODELS, BUILD.cards[draws]))', cards)
        # and its plan names a card's drawing by the same table (case-desk.js hands it on)
        self.assertIn("import { GPUS, CARD_DRAWS } from './case-gpus.js';", source('case-desk.js'))

    def test_what_may_stand_in_the_other_pc_is_what_the_page_can_stand_there(self):
        fits = re.search(r'export const SECOND_PC_FITS = Object\.freeze\(\{(.*?)\n\}\);', source('case-second-pc.js'), re.S).group(1)
        said = {place.strip("'"): tuple(re.findall(r"'([\w-]+)'", names))
                for place, names in re.findall(r"\n  ('[\w-]+'|\w+): Object\.freeze\(\[([^\]]*)\]\),", fits)}
        self.assertEqual(said, build.SECOND_PC)
        self.assertEqual(list(said), list(build.SECOND_PC), 'in the same order')
        self.assertEqual(list(said), list(build.sample()['second-pc']))
        # each name the page asks the build for there is one of its place's
        second = code('case-second-pc.js')
        asked = re.findall(r"(?:fitted|onBoard)\('([\w-]+)', '([\w-]+)'\)", second)
        self.assertEqual({place for place, _ in asked}, {'supply', 'cable-cover', 'board', 'memory', 'cooler', 'card'})
        for place, name in asked:
            self.assertIn(name, build.SECOND_PC[place], place)
            self.assertEqual(name, build.SECOND_PC[place][0], f'{place}: the page asks whether the thing stands, by its name')
        # the cooler's two said facts are the names its own file lays a head and a radiator by
        cooler = source('case-second-cooler.js')
        self.assertEqual(tuple(re.findall(r'(\w+): \{x: \[', re.search(r'const HEADS = Object\.freeze\(\{(.*?)\}\);', cooler).group(1))),
                         build.SECOND_PC['head'])
        for end in build.SECOND_PC['tubes']:
            self.assertIn(f"tubesAt === '{end}'", cooler)


class ReadingsTests(unittest.TestCase):
    def test_every_name_a_page_file_takes_from_the_build_is_one_the_sample_has(self):
        sample = build.sample()
        read = {name: readings(name) for name in page_files()}
        for name, found in read.items():
            for part, said in found:
                with self.subTest(file=name, part=part, name=said):
                    self.assertIn(part, build.PARTS)
                    if said is not None:
                        self.assertIn(said, sample[part])
        every = {reading for found in read.values() for reading in found}
        # what the page draws by: every pose, length and line of the sample has a reader, and so have the page's own names (its
        # title, and what its two PCs' groups of tabs are called)
        for part in ('about', 'poses', 'tower-posts', 'distances'):
            self.assertEqual({said for of, said in every if of == part}, set(sample[part]), part)
        self.assertEqual({said for of, said in every if of == 'names'}, {'page', 'this-pc', 'other-pc', 'tower-1', 'tower-2'})
        self.assertEqual({said for of, said in every if of == 'cards'}, {None}, 'by the drawing of each slot')
        self.assertEqual({said for of, said in every if of == 'second-pc'}, {None, 'head', 'tubes'})
        # where the fans are and where the themes time the desk by are the lights' side's, not the page's; and what the
        # page draws comes to it as the viewer's `desk` (fan_map.desk_of: the build's `drawn` with the config's parts)
        self.assertEqual({part for part, _ in every}, set(build.PARTS) - {'fans', 'places', 'drawn'})

    def test_a_file_that_reads_the_build_takes_it_by_the_one_address_the_viewer_answers(self):
        readers = [name for name in page_files() if IMPORT in source(name)]
        self.assertEqual(readers, ['case-antenna.js', 'case-gpus.js', 'case-keyboard.js', 'case-mouse.js', 'case-mousepad.js',
                                   'case-second-cooler.js', 'case-second-pc.js', 'case-stand.js', 'case-towers.js', 'case-view.js', 'case-views.js'])
        for name in page_files():
            text = source(name)
            with self.subTest(file=name):
                self.assertEqual(text.count(IMPORT), 1 if name in readers else 0)
                self.assertEqual(len(re.findall(r'case-build\.js[\'"]', text)), text.count(IMPORT), 'no other way to it')
                self.assertEqual(bool(readings(name)), name in readers, 'a file takes the build in to read it')
        self.assertIs(fan_map.ASSETS['/assets/' + MODULE], fan_map.build_module)
        self.assertIn(f'<link rel="modulepreload" href="./assets/{MODULE}">', source('case-view.html'))
        # the build's own module is data and nothing else: it takes nothing in and names no address
        built = source(MODULE)
        self.assertEqual(re.findall(r'\bimport\b|\bfetch\b|https?:', built.split('\n', 1)[1]), [])

    def test_the_layout_editor_and_the_mapper_read_no_build(self):
        for name in ('fan-map.js', 'fan-layout.js', 'machine-map.js', 'case-fans.js', 'case-model.js', 'case-7000d.js', 'case-plain.js'):
            self.assertNotIn('BUILD', source(name), name)
            self.assertNotIn(MODULE, source(name), name)


class WordsAsTextTests(unittest.TestCase):
    """A label or a line of a build is a person's own words, or their agent's. The page shows them as
    text: the tab's title, the line of a card, and what its two PCs' groups of tabs are called (an
    attribute's value). None is ever made part of the page's markup."""

    def test_the_words_of_a_build_go_only_to_their_labels_and_cards(self):
        words = {name: [line.strip() for line in code(name).splitlines() if re.search(r"BUILD(\.|\[')(names|about)\b", line)] for name in page_files()}
        self.assertEqual({name: lines for name, lines in words.items() if lines}, {
            'case-view.js': ['if (plan.pc) document.title = BUILD.names.page;'],
            'case-towers.js': ["const LABELS = [BUILD.names['tower-1'], BUILD.names['tower-2']];"],
            'case-antenna.js': ['about: BUILD.about.antenna,'],
            'case-second-pc.js': ["about: BUILD.about['second-pc'],"],
            'case-views.js': ["export const GROUPS = Object.freeze([{id: 'pc', label: BUILD.names['this-pc']}, {id: 'second', label: BUILD.names['other-pc']}, "
                              "{id: 'desk', label: 'The desk'}]"]})

    def test_what_the_groups_of_tabs_are_called_is_set_as_an_attribute(self):
        # case-views.js hands its GROUPS to the page's plan (case-desk.js), and the page sets each group's name as the value
        # of its aria-label, where a viewer started before its build had the names says none and the page's own stand
        self.assertIn('groups: Object.freeze(GROUPS.filter(group => views.some(view => view.group === group.id))),', code('case-desk.js'))
        view = code('case-view.js')
        self.assertIn('const label = plan.groups.find(group => group.id === view.group).label;', view)
        self.assertIn("if (typeof label === 'string') document.querySelector(`[data-view=\"${view.id}\"]`)?.parentElement?.setAttribute('aria-label', label);",
                      view)
        self.assertEqual(len(re.findall(r'\bplan\.groups\b', view)), 1, 'and nowhere else')

    def test_a_cards_line_is_written_as_text(self):
        view = code('case-view.js')
        self.assertIn("$('device-model').textContent = info.model; $('device-kind').textContent = info.kind; $('device-about').textContent = info.about;", view)
        self.assertEqual(len(re.findall(r'\binfo\.about\b', view)), 1)
        self.assertEqual(len(re.findall(r'\bBUILD\b', view)), 2, 'its import and the title, and nothing else')

    def test_the_page_makes_markup_of_fixed_text_only(self):
        """Every place a page file writes markup: a text with nothing put into it, or the status pill's,
        which takes two counts and one of three fixed words."""
        written = {name: re.findall(r'\.innerHTML\s*=\s*([^;\n]+);', code(name)) for name in page_files()}
        self.assertEqual([name for name, places in written.items() if places], ['case-view.js'])
        fixed = [place for place in written['case-view.js'] if re.fullmatch(r"'[^']*'|`[^`$]*`", place)]
        self.assertEqual(sorted(set(written['case-view.js']) - set(fixed)), ['words'])
        self.assertEqual(len(fixed), 4)
        pill = re.search(r"const words = state === 'connecting' \?(.*?);\n  if \(statusShown", code('case-view.js'), re.S).group(1)
        self.assertEqual(re.findall(r'\$\{(.*?)\}', pill), ['on', 'all', "fans ? 'fans' : all === 1 ? 'light' : 'lights'"])
        for name in page_files():
            for other in ('insertAdjacentHTML', 'outerHTML', 'document.write', 'DOMParser', 'srcdoc', 'eval(', 'new Function'):
                self.assertNotIn(other, code(name), f'{name}: {other}')


if __name__ == '__main__':
    unittest.main()
