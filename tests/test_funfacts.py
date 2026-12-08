"""The fun facts page (tools/funfacts.py, funfacts_page.py, funfacts_art.py): its grid
holds, no fact runs over its line, the bill adds up, the measuring survives an app that
is down, restarting or silent, and the numbers it keeps for a checkout that does not
load are the code's own. No app, git or device is asked: the page is built from made-up
measurements, and where measure() itself runs, every answer it gets is made up here."""
import contextlib
import datetime
import io
import os
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import funfacts            # noqa: E402
import funfacts_art        # noqa: E402
import funfacts_page as page   # noqa: E402

LARGE_WINDOW = (382, 66)       # a terminal maximised on a large screen: the page must fit it
THEMES = ('ember', 'beads', 'firefly')
# A made-up PC that has every part but `hubs` (tests/sample.py), and the drawings its page
# shows (GET /api/topology, desk.draws); `second-pc` is added where it leads another PC.
PARTS = ('twelve-fans', 'keyboard', 'deck', 'mouse', 'case-strip', 'ram', 'headset-stand', 'mousepad', 'board',
         'power-supply', 'card-fans')
DRAWS = ('frame-5000d', 'keyboard', 'mouse', 'mousepad', 'headset-stand', 'board', 'memory', 'processor', 'card-top',
         'card-middle', 'card-bottom', 'power-supply', 'monitor', 'palm-rest', 'antenna')
# The other PC as a build stands it (/assets/case-build.js, `second-pc`), and what its map says.
OTHER = {'supply': 'hx1200i', 'board': 'b550-tomahawk', 'memory': 'ripjaws-v', 'cooler': 'titan-360',
         'card': 'aorus-9070xt', 'case': '7000d', 'cooler_lit': True, 'screen': True}


def measured(paired=True, live=True, linked=True, new=THEMES):
    """What measure() gives, made up: two PCs, or this one alone, the app
    answering or not, the slave on the line or not, the themes' new looks on or off."""
    places = [('this PC', [('12 fans', 328), ('case strip', 13), ('RAM', 10), ('board', 8)]),
              ('the desk', [('keyboard', 146), ('deck', 20), ('headset stand', 9), ('mouse', 4), ('mousepad', 3)])]
    if paired:
        places.append(('the other PC', [('15 fans', 320), ('cooler and its cap', 44), ('graphics card', 5), ('board', 1)]))
    if not live:
        places, paired = [], False
    machines = [('this PC', None, {'QX140': 7, 'LX140': 3, 'LXR120': 2})]       # (place, its map's case, its fans by model)
    if paired:
        machines.append(('the other PC', '7000d', {'QX120': 4, 'QX140': 1, 'LX120': 7, 'RX120': 3}))
    return SimpleNamespace(
        code=SimpleNamespace(**funfacts.CODE), live=live, fps=95.6 if live else None,
        frames=1234567 if live else None, late={'p50': 8.1, 'max': 24.6} if live else {},
        rpms=[1020.0] * 12 if live else [], tctl=39.0 if live else None,
        scene='beads' if live else None, new_looks=set(new),
        hub_fps=88.4 if live else None, watts=561.2 if live else None,
        paired=paired, pcs=2 if paired else 1, linked=paired and linked, places=places,
        total_lights=sum(n for _, parts in places for _, n in parts),
        fans_there=15 if paired else 0, warp_there=12 if paired else 0, placed_there=17 if paired else 0,
        memory={'engine': 249e6, '3D view': 69e6}, cpu=52.0,
        app_bytes=121.6e6,
        lines={'Python': 113352, 'JavaScript': 41230, 'HTML': 32661, 'GLSL': 6415, 'CSS': 3923, 'Shell': 882},
        tests=(2325, 322), commits=443, first=datetime.date(2026, 10, 24), days=25, added=194455,
        rules=2145, parts=PARTS, draws=DRAWS + (('second-pc',) if paired else ()), machines=machines,
        other=dict(OTHER) if paired else {}, fans_here=12 if live else 0,
        order=['deck', 'keyboard', 'mouse', 'pad', 'the fans nearest first', 'the headset stand'],
        launchers=['claude', 'terminal', 'chatgpt'])          # the deck's second row, by picture (tests/sample.py)


EVERY_WAY = [measured(), measured(paired=False), measured(live=False), measured(linked=False), measured(new=())]


def shown(panel):
    return [line.show(False) for line in panel.lines()]


class PanelTests(unittest.TestCase):
    def test_no_line_is_wider_than_its_panel(self):
        for m in EVERY_WAY:
            for panel in funfacts.panels(m):
                for line in panel.lines():
                    self.assertLessEqual(line.width, page.PANEL, (panel.title, line.show(False)))

    def test_no_fact_runs_over_onto_a_second_line(self):
        """A row that folds leaves a word or two alone under it: the words are cut to fit instead."""
        for m in EVERY_WAY:
            for panel in funfacts.panels(m):
                rows = sum(item[0] == 'row' for item in panel.items)
                others = sum(item[0] == 'line' for item in panel.items)
                self.assertEqual(len(panel.lines()), 2 + rows + others, panel.title)   # the heading and one line of lede

    def test_values_start_under_one_another(self):
        panel = page.Panel('T', 'lede')
        panel.row('a', '1', 'one')
        panel.row('longer', '22', 'two')
        lines = shown(panel)[2:]
        self.assertEqual([s.index(v) for s, v in zip(lines, ('1', '22'))], [8, 8])
        self.assertEqual([s.index(n) for s, n in zip(lines, ('one', 'two'))], [12, 12])

    def test_a_long_note_goes_on_under_itself(self):
        panel = page.Panel('T')
        panel.row('label', 'value', 'word ' * 40)
        lines = shown(panel)[1:]
        self.assertGreater(len(lines), 1)
        self.assertEqual({len(s) - len(s.lstrip()) for s in lines[1:]}, {lines[0].index('word')})
        self.assertTrue(all(len(s) <= page.PANEL for s in lines))

    def test_plain_output_carries_no_escape(self):
        for panel in funfacts.panels(measured()):
            for line in panel.lines():
                self.assertNotIn('\033', line.show(False))


class SayTests(unittest.TestCase):
    """What the page says in the states that are not the usual one."""

    def text(self, m):
        return '\n'.join(s for panel in funfacts.panels(m) for s in shown(panel))

    def test_a_slave_that_is_off_is_said_to_be_off(self):
        on, off = self.text(measured()), self.text(measured(linked=False))
        self.assertIn('linked         and following every beat', on)
        self.assertIn('a double tap steps PC 1, PC 2, SYNC', on)
        self.assertIn('not linked', off)
        self.assertNotIn('a double tap steps', off)       # with that PC off the knob is the one it always was

    def test_a_theme_whose_new_look_is_off_here_does_not_claim_both_towers(self):
        both, kept = self.text(measured()), self.text(measured(new=('beads',)))
        self.assertIn('both towers breathe and roar as one', both)
        self.assertNotIn('both towers breathe and roar as one', kept)
        self.assertIn('a heavy one lands on both PCs at once', kept)
        self.assertEqual(kept.count('plays the look you kept'), 2)

    def test_alone_it_speaks_of_one_pc(self):
        m = measured(paired=False)
        alone = self.text(m)
        self.assertNotIn('TWO TOWERS', alone)
        self.assertIn('The whole PC and the desk in live 3D', alone)
        self.assertIn('all 12, side by side', alone)
        for panel in (funfacts.corsair_way(m), funfacts.apps_panel(m), funfacts.one_app(m), funfacts.lights(m),
                      funfacts.reach(m), funfacts.time_warp(m), funfacts.deck(m), funfacts.twin(m), funfacts.cannot(m)):
            for words in ('other PC', 'second PC', 'both PCs', 'PC 2', 'that PC'):
                self.assertNotIn(words, '\n'.join(shown(panel)), (panel.title, words))

    def test_an_app_that_does_not_answer_and_an_engine_that_does_not_draw(self):
        self.assertIn('no answer', self.text(measured(live=False)))
        silent = measured()
        silent.fps = silent.frames = None
        self.assertIn('no frames', self.text(silent))

    def test_the_decks_second_row_is_what_this_pcs_launchers_open(self):
        self.assertIn('Claude · a terminal · ChatGPT', self.text(measured()))
        m = measured()
        m.launchers = [None, 'terminal', None]
        self.assertIn('an empty key · a terminal · an empty key', self.text(m))
        for none in (None, [None, None, None]):            # no config read, or three empty keys: no row
            m.launchers = none
            self.assertNotIn('second row', self.text(m))

    def test_the_engine_and_not_the_wallpaper_is_what_sees_no_key(self):
        """While it holds the keyboard the wallpaper is handed every key and drops it
        (ledlab/screensaver/README.md, "The hold"): only the engine is kept from them."""
        said = self.text(measured())
        self.assertIn('the engine      sees no key', said)
        self.assertNotIn('read a key', said)

    def test_the_words_follow_the_numbers_beside_them(self):
        m = measured()
        stats = {s.title: s for s in funfacts.masthead(m)}
        self.assertIn(funfacts.word(len(funfacts.makers_apps(m))), stats['APP'].words[-1])
        self.assertIn(f'{funfacts.word(m.code.beat_hz)} beats a second', stats['PCS, ONE BEAT'].words[-1])


class BillTests(unittest.TestCase):
    def test_the_total_is_the_sum_of_the_lines(self):
        lines = shown(funfacts.corsair_way(measured()))

        def dollars(s):
            return float(s.rsplit('$', 1)[1].replace(',', ''))
        items = [dollars(s) for s in lines
                 if re.search(r'\$[\d,.]+$', s) and not s.startswith(('TOTAL', 'THIS', 'THE '))]
        total = dollars(next(s for s in lines if s.startswith('TOTAL')))
        self.assertAlmostEqual(sum(items), total, places=2)
        self.assertAlmostEqual(sum(dollars(s) for s in lines if s.startswith(('THIS', 'THE '))), total, places=2)

    def test_a_fan_that_comes_in_another_box_is_not_charged_twice(self):
        """The TITAN cooler ships with its three RX120 fans and a System Hub (SOURCES)."""
        m = measured()
        said = '\n'.join(shown(funfacts.corsair_way(m)))
        self.assertNotIn('RX120 RGB fan', said)
        self.assertNotIn('System Hub', said)
        self.assertIn('27 fans', said)
        self.assertEqual(sum(many for _, _, models in m.machines for many in models.values()), 27)
        self.assertEqual(funfacts.corsair_pieces(m)[1], 3)                 # the three that came in the cooler's box


class LogoTests(unittest.TestCase):
    """The project's name as the logo: OrchestratoRGB, the last three letters lit."""

    def test_it_spells_the_name_and_lights_r_g_and_b(self):
        made = funfacts_art.letters()
        self.assertEqual(''.join(ch for ch, _, _ in made), 'ORCHESTRATORGB')
        self.assertEqual(''.join(ch for ch, _, lit in made if lit), 'RGB')
        self.assertEqual(sorted(funfacts_art.letter_centres()), ['B', 'G', 'R'])
        plain = funfacts_art.logo_lines(False)
        self.assertEqual(len(plain), 6)
        self.assertEqual(max(map(len, plain)), funfacts_art.INDENT + funfacts_art.LOGO_W)
        self.assertEqual(funfacts.one_app(measured()).lines()[2].show(False).split()[-1], funfacts_art.WORD)

    def test_every_letter_is_six_rows_of_one_width(self):
        for letter, rows in funfacts_art.LOGO.items():
            self.assertEqual(len(rows), 6, letter)
            self.assertEqual(len({len(row) for row in rows}), 1, letter)

    def test_a_window_too_narrow_for_it_gets_the_name_in_one_line(self):
        self.assertEqual(funfacts_art.logo_lines(False, 80), ['  ORCHESTRATORGB'])
        self.assertEqual(len(funfacts_art.logo_lines(False, 200)), 6)
        self.assertEqual(funfacts_art.ANSI.sub('', funfacts_art.logo_lines(True, 80)[0]), '  ORCHESTRATORGB')

    def test_only_the_art_s_top_line_goes_past_its_column(self):
        """The logo's R, G and B stand past the art's right edge, so the bolts cross
        the top line to reach the sails. The page's panels start right of W on every
        line below it: nothing may be drawn there, whatever a frame holds."""
        art = funfacts_art
        self.assertGreater(art.REACH, art.W)
        for seed in (7, 8, 9):
            for grid, _, _ in art.frames(seed):
                self.assertTrue(all(len(row) == art.REACH for row in grid))
                self.assertEqual([(x, y) for y in range(art.TOP, art.H) for x in range(art.W, art.REACH)
                                  if grid[y][x] is not None], [])
        full = [[(255, 255, 255)] * art.REACH for _ in range(art.H)]      # a frame with every pixel lit
        lines = [art.visible(line) for line in art.render(full)]
        self.assertEqual(lines[0], art.INDENT + art.REACH)
        self.assertEqual(set(lines[1:]), {art.INDENT + art.W})

    def test_each_bolt_leaves_from_under_its_own_letter(self):
        art = funfacts_art
        spans = {ch: (x, x + len(art.LOGO[ch][0]) - 1) for ch, x, lit in art.letters() if lit}
        colours = {art.RED: 'R', art.GREEN: 'G', art.BLUE: 'B'}
        seen = {}
        for grid, _, _ in art.frames():
            for x in range(art.REACH):
                if grid[0][x] in colours:
                    seen.setdefault(colours[grid[0][x]], set()).add(x)
        for ch, (first, last) in spans.items():
            self.assertTrue(seen[ch] and all(first <= x <= last for x in seen[ch]), (ch, seen.get(ch)))

    def test_the_masthead_stands_clear_of_the_logo(self):
        xs, _, _ = page.arrange(funfacts.panels(measured()), *LARGE_WINDOW)
        places = page.mast_places(xs)
        self.assertGreaterEqual(len(places), 5)
        self.assertGreater(min(places), funfacts_art.INDENT + funfacts_art.LOGO_W + 2)
        self.assertLessEqual(max(places) + page.CELL - 1, LARGE_WINDOW[0])


class MastheadTests(unittest.TestCase):
    def test_a_number_and_its_words_keep_to_their_cell(self):
        for number in (0, 1, 96, 165, 541, 905, 911, 1000, 88888, -41235):
            lines = page.Stat(number, 'FRAMES A SECOND', 'on two PCs and a desk,', 'all on one clock').lines()
            self.assertEqual(len(lines), page.MAST_ROWS)
            self.assertEqual({line.width for line in lines}, {page.CELL}, number)

    def test_the_digits_are_the_logo_s_height(self):
        for digit, rows in funfacts_art.DIGITS.items():
            self.assertEqual(len(rows), len(funfacts_art.LOGO['C']), digit)
            self.assertEqual(len({len(row) for row in rows}), 1, digit)

    def test_the_first_numbers_come_first(self):
        self.assertEqual([s.number for s in funfacts.masthead(measured())], ['911', '1', '2', '0', '96', '165'])
        self.assertEqual([s.number for s in funfacts.masthead(measured(live=False))], ['1', '0', '165'])


def played(text, cols, rows):
    """What a terminal of that size holds after `text`: its rows as strings, whether the
    cursor is shown, where it rests (row, column from 1), and whatever went wrong on the
    way (a character past an edge, a scroll, one piece of writing over another)."""
    grid = [[' '] * cols for _ in range(rows)]
    y = x = 0
    cursor, wrong, i = True, [], 0
    code = re.compile(r'\033\[([0-9;?]*)([A-Za-z])')
    while i < len(text):
        ch = text[i]
        if ch == '\033':
            found = code.match(text, i)
            args, final = found.group(1), found.group(2)
            i = found.end()
            if final == 'H':
                numbers = [int(n) for n in args.split(';')] if args else [1, 1]
                y, x = numbers[0] - 1, numbers[1] - 1
            elif final == 'J':
                grid = [[' '] * cols for _ in range(rows)]
            elif final in 'hl' and args == '?25':
                cursor = final == 'h'
            continue
        i += 1
        if ch == '\n':
            y, x = y + 1, 0
            if y >= rows:
                wrong.append('scrolled')
                y = rows - 1
            continue
        if not (0 <= y < rows and 0 <= x < cols):
            wrong.append(f'{ch!r} written at row {y + 1}, column {x + 1}')
        else:
            if ch != ' ' and grid[y][x] not in (' ', ch):
                wrong.append(f'{ch!r} over {grid[y][x]!r} at row {y + 1}, column {x + 1}')
            grid[y][x] = ch
        x += 1
    return [''.join(row).rstrip() for row in grid], cursor, (y + 1, x + 1), wrong


def presented(m, cols, rows, color=True):
    out = io.StringIO()
    with mock.patch('shutil.get_terminal_size', return_value=os.terminal_size((cols, rows))), \
            contextlib.redirect_stdout(out):
        page.present(funfacts.masthead(m), funfacts.panels(m), 'the footer', color, True)
    return out.getvalue()


class GridTests(unittest.TestCase):
    def test_flow_keeps_the_order_and_each_column_s_room(self):
        self.assertEqual(page.flow([3, 3, 3], [7, 7]), [[0, 1], [2]])
        self.assertEqual(page.flow([3, 3, 3], [3, 7]), [[0], [1, 2]])
        self.assertEqual(page.flow([5, 3], [4, 9]), [[], [0, 1]])
        self.assertIsNone(page.flow([3, 3, 3], [7, 2]))

    def test_the_whole_page_fits_a_large_window(self):
        cols, rows = LARGE_WINDOW
        for m in EVERY_WAY:
            made = funfacts.panels(m)
            xs, tops, columns = page.arrange(made, cols, rows)
            self.assertEqual([i for column in columns for i in column], list(range(len(made))))
            self.assertLessEqual(xs[-1] + page.PANEL - 1, cols)
            self.assertGreater(xs[1], funfacts_art.ART_COLS)                # clear of the art
            for top, column in zip(tops, columns):
                used = sum(len(made[i].lines()) for i in column) + max(0, len(column) - 1)
                self.assertLessEqual(top + used - 1, rows - 4)                # a clear row above the footer

    def test_a_window_too_small_scrolls_instead(self):
        made = funfacts.panels(measured())
        self.assertIsNone(page.arrange(made, 120, 40))
        self.assertIsNone(page.arrange(made, 382, 30))

    def test_the_one_screen_page_stays_inside_the_window_and_gives_the_cursor_back(self):
        for m in EVERY_WAY:
            for cols, rows in (LARGE_WINDOW, (290, 110), (194, 170)):
                self.assertIsNotNone(page.arrange(funfacts.panels(m), cols, rows), (cols, rows))
                grid, cursor, (y, x), wrong = played(presented(m, cols, rows), cols, rows)
                self.assertEqual(wrong, [], (cols, rows))
                self.assertTrue(cursor)
                self.assertEqual((y, x), (rows, 1))                 # the prompt lands on the last row: nothing scrolls
                self.assertEqual(grid[rows - 1], '')
                self.assertEqual(grid[rows - 2], '')                # where the cursor waited, and ^C echoes
                self.assertEqual(grid[rows - 3].strip(), 'the footer')
                self.assertEqual(grid[rows - 4], '')
                for panel in funfacts.panels(m):
                    self.assertTrue(any(f' {panel.title} ━' in row for row in grid), panel.title)

    def test_printed_top_to_bottom_everything_is_there_and_plain(self):
        m = measured()
        for cols, rows, color in ((120, 40, False), (60, 20, False), (382, 66, False), (120, 40, True)):
            said = presented(m, cols, rows, color)
            self.assertEqual('\033' in said, color)
            plain = funfacts_art.ANSI.sub('', said)
            for panel in funfacts.panels(m):
                self.assertIn(panel.title, plain)
            self.assertIn('the footer', plain)
            if color:
                self.assertTrue(said.rstrip('\n').endswith('\033[0m'))
            for line in plain.splitlines():
                if '█' not in line and '═' not in line and '▀' not in line and '▄' not in line:    # not the logo, not the art
                    self.assertLessEqual(len(line), page.MARGIN + page.PANEL, line)

    def test_the_colours_run_red_to_pink(self):
        first, last = page.spectrum(0, 14), page.spectrum(13, 14)
        self.assertEqual(max(first), first[0])
        self.assertGreater(last[2], last[1])
        self.assertEqual(page.spectrum(0, 1), first)


STATE = {'desired': {'scene': 'ember'},
         'observed': {'engine': {'frames': 1000, 'hub_latency_ms': {'p50': 8.0, 'max': 20.0}},
                      'hub_frames': {'per_s': 88.0}, 'psu': {'output_watts': 230.0},
                      'link_sensors': {'channels': {'1': {'rpm': {'status': 'ok', 'value': 1000}},
                                                    '2': {'rpm': {'status': 'stale', 'value': 900}},
                                                    '25': {'rpm': {'status': 'ok', 'value': 400}}}}}}
DEVICES = {'devices': [{'id': 'fan-1', 'led_count': 34}, {'id': 'fan-3', 'led_count': 18},
                       {'id': 'case-strip', 'led_count': 64}, {'id': 'ram-0', 'led_count': 5},
                       {'id': 'board', 'led_count': 3}, {'id': 'keyboard', 'led_count': 146},
                       {'id': 'deck-keys', 'led_count': 12}, {'id': 'deck-rings', 'led_count': 8},
                       {'id': 'deck-lcd', 'led_count': 1}, {'id': 'psu'}]}
THERE = {'case': '7000d', 'devices': [
    {'name': 'A-1', 'kind': 'qx', 'lights': 34, 'place': 'rear-1'}, {'name': 'A-2', 'kind': 'rx', 'lights': 8, 'place': 'top-1'},
    {'name': 'A-3', 'kind': 'lx', 'lights': 18, 'place': 'top-1'}, {'name': 'A-13', 'kind': 'titan', 'lights': 20, 'place': 'cpu'},
    {'name': 'A-14', 'kind': 'cap', 'lights': 24, 'place': 'cpu-cap'}, {'name': 'A-25', 'kind': 'other', 'lights': 0, 'place': None},
    {'name': 'C-1', 'kind': 'aorus', 'lights': 5, 'place': None}]}


class Clock:
    def __init__(self):
        self.now = 100.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def measure(states, machines=(), devices=DEVICES):
    """measure() with every answer made up: the app's (`states`: its two /v1/state
    answers), git's, the files' and the clock's."""
    states = list(states)
    answers = {'/v1/devices': devices, '/v1/machines': {'machines': list(machines)}, '/v1/sensors': None}

    def get(path):                          # a path not answered here (the 3D page's server's) gives None
        return states.pop(0) if path == '/v1/state' else answers.get(path)

    def git(*args):
        return {'rev-list': '443\n', 'log': '2026-10-24\n 3 files changed, 10 insertions(+)\n'}[args[0]]
    gone = Path(__file__).with_name('a file deleted but not yet committed.py')
    with mock.patch.multiple(funfacts, get=get, git=git, time=Clock(), CGROUPS={'engine': '/nowhere/{uid}'},
                             tracked_files=lambda: [Path(__file__), gone],
                             new_looks=lambda: set(THEMES),
                             from_the_code=lambda: SimpleNamespace(**funfacts.CODE),
                             stage_fans=lambda: {'QX140': 7, 'LX140': 3, 'LXR120': 2}, switch_order=lambda parts: None,
                             launchers=lambda: None):
        return funfacts.measure()


def state(frames):
    return {**STATE, 'observed': {**STATE['observed'], 'engine': {**STATE['observed']['engine'], 'frames': frames}}}


class MeasureTests(unittest.TestCase):
    def built(self, m):
        """The whole page is made from it without an error."""
        presented(m, *LARGE_WINDOW)
        presented(m, 100, 30, color=False)
        return m

    def test_a_second_of_frames(self):
        m = self.built(measure([state(1000), state(1096)]))
        self.assertEqual((m.fps, m.frames, m.live, m.paired, m.scene), (96.0, 1096, True, False, 'ember'))
        self.assertEqual(m.rpms, [1000])                    # not the stale one, not the power supply's own fan
        self.assertEqual(m.tests[0], len(re.findall(r'^\s*def test_', Path(__file__).read_text(), re.M)))
        self.assertEqual((m.commits, m.added, m.days > 0), (443, 10, True))
        self.assertIsNone(m.memory)

    def test_an_app_that_restarted_between_the_two_looks_has_no_rate(self):
        m = self.built(measure([state(5_000_000), state(40)]))
        self.assertIsNone(m.fps)
        self.assertNotIn('FRAMES A SECOND', [s.title for s in funfacts.masthead(m)])

    def test_an_engine_that_has_not_drawn_lately_has_no_frames(self):
        silent = {**STATE, 'observed': {**STATE['observed'], 'engine': {'status': 'unavailable'}}}
        m = self.built(measure([silent, silent]))
        self.assertEqual((m.fps, m.frames, m.live), (None, None, True))

    def test_an_app_that_does_not_answer(self):
        m = self.built(measure([None, None], devices=None))
        self.assertEqual((m.live, m.fps, m.places, m.total_lights), (False, None, [], 0))

    def test_a_slave_on_the_line_or_off_it(self):
        for live in (True, False):
            m = self.built(measure([state(1), state(96)], [{'machine': '1', 'live': live, 'map': THERE}]))
            self.assertEqual((m.paired, m.pcs, m.linked), (True, 2, live))
            self.assertEqual((m.fans_there, m.warp_there, m.placed_there), (3, 2, 5))

    def test_three_pcs_are_counted_as_three(self):
        m = self.built(measure([state(1), state(96)], [{'machine': '1', 'live': True, 'map': THERE},
                                                       {'machine': '2', 'live': True, 'map': THERE}]))
        self.assertEqual(m.pcs, 3)
        self.assertEqual([place for place, _ in m.places], ['this PC', 'the desk', 'PC 2', 'PC 3'])
        stats = {s.title: s for s in funfacts.masthead(m)}
        self.assertEqual(stats['PCS, ONE BEAT'].number, '3')
        self.assertIn('three PCs', stats['LIGHTS'].words[0])
        self.assertIn('all three PCs', '\n'.join(shown(funfacts.lights(m))))

    def test_a_pc_only_paired_and_never_mapped_is_not_counted(self):
        m = measure([state(1), state(96)], [{'machine': '1', 'live': True, 'map': None}])
        self.assertEqual((m.paired, m.pcs), (False, 1))


class LightsTests(unittest.TestCase):
    def test_this_pc_s_lights_as_the_real_ones(self):
        pc, desk = funfacts.lights_here(DEVICES['devices'], SimpleNamespace(**funfacts.CODE))
        self.assertEqual(pc, [('2 fans', 52), ('case strip', 13), ('board', 8), ('RAM', 5)])    # 13 of the strip's 64 places, the cover's six
        self.assertEqual(desk, [('keyboard', 146), ('deck', 20)])                               # the deck's screen is no light

    def test_no_fans_is_no_fans_line(self):
        pc, _ = funfacts.lights_here([{'id': 'keyboard', 'led_count': 146}], SimpleNamespace(**funfacts.CODE))
        self.assertEqual(pc, [])

    def test_a_slaves_lights_from_its_map(self):
        self.assertEqual(funfacts.lights_there({'map': THERE}), [('3 fans', 60), ('cooler and its cap', 44), ('graphics card', 5)])
        stands = {'board': 'b550-tomahawk'}             # a board the build stands there, whose light its map does not list
        self.assertEqual(funfacts.lights_there({'map': THERE}, stands),
                         [('3 fans', 60), ('cooler and its cap', 44), ('graphics card', 5), ('board', 1)])
        mapped = {'case': '7000d', 'devices': THERE['devices'] + [{'name': 'B-1', 'kind': 'board', 'lights': 2, 'place': None}]}
        self.assertIn(('board', 2), funfacts.lights_there({'map': mapped}, stands))           # its own count once it is in the map


class CodeTests(unittest.TestCase):
    def test_the_numbers_kept_for_a_checkout_that_does_not_load_are_the_code_s_own(self):
        now = vars(funfacts.from_the_code(strict=True))       # strict: a name that is gone fails here, not silently
        for name, kept in funfacts.CODE.items():
            read = round(now[name], 1) if name == 'switch_s' else now[name]
            self.assertEqual(read, kept, name)

    def test_a_name_that_is_gone_is_an_error_only_when_asked(self):
        from ledlab import tornado
        with mock.patch.object(tornado, 'ARM_S', new=None):
            self.assertEqual(vars(funfacts.from_the_code()), funfacts.CODE)
            with self.assertRaises(TypeError):
                funfacts.from_the_code(strict=True)

    def test_reading_the_code_leaves_the_path_as_it_was(self):
        before = list(sys.path)
        funfacts.from_the_code()
        self.assertEqual(sys.path, before)


if __name__ == '__main__':
    unittest.main()
