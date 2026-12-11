"""The fun facts page (tools/funfacts.py, funfacts_page.py, funfacts_art.py): measured from a
made-up app, the whole page is built without an error. No app, git or device is asked: every
answer measure() gets is made up here."""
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
import funfacts_page as page   # noqa: E402

LARGE_WINDOW = (320, 80)       # a large terminal, made up: the page stands on one screen in it
THEMES = ('ember', 'beads', 'firefly')


def shown(panel):
    return [line.show(False) for line in panel.lines()]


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


class Clock:
    def __init__(self):
        self.now = 100.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def measure(states, machines=(), devices=DEVICES, more=None, rpms=()):
    """measure() with every answer made up: the app's (`states`: its two /v1/state
    answers; `more`: other paths' answers), git's, the files' and the clock's."""
    states = list(states)
    answers = {'/v1/devices': devices, '/v1/machines': {'machines': list(machines)}, '/v1/sensors': None, **(more or {})}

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
                             launchers=lambda: None, own_rpms=lambda path=None: list(rpms)):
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

    def test_a_pc_whose_own_hubs_the_app_drives(self):
        parts = {'parts': ['icue-link-hub', 'galleon-100-sd']}
        own = {'case': 'plain', 'devices': [{'name': 'C0DE-1', 'kind': 'qx', 'lights': 34, 'place': 'front-1'},
                                            {'name': 'C0DE-2', 'kind': 'lx', 'lights': 18, 'place': None}]}
        more = {'/v1/machines': {'machines': [], 'own': {'map': own}},
                '/v1/own': {'own': {'live': True, 'fans': {'by': 'number', 'percent': 50}}},
                '/v1/sensors': {'sensors': [{'chip': 'coretemp', 'name': 'Package id 0', 'value': 41.0}]}}
        def hubless(frames):                                # no twelve-fan hub's sensors on such a PC
            made = state(frames)
            return {**made, 'observed': {k: v for k, v in made['observed'].items() if k != 'link_sensors'}, **parts}
        m = self.built(measure([hubless(1000), hubless(1036)],
                               devices={'devices': [{'id': 'keyboard', 'led_count': 146}]}, more=more, rpms=[1000, 1020]))
        self.assertEqual((m.own_live, m.own_fans, m.own_placed, m.tctl),
                         (True, {'by': 'number', 'percent': 50}, (1, 2), 41.0))     # Intel's heat as well as AMD's
        speed = '\n'.join(shown(funfacts.speed(m)))
        self.assertIn('frames drawn', speed)                # the engine's frames do not go to these fans
        self.assertNotIn('frames to the fans', speed)
        self.assertIn('50 %', speed)
        self.assertEqual(m.rpms, [1000, 1020])              # the hubs' own speeds, from the app's log
        self.assertIn('RPM', speed)
        self.assertIn('1 of 2', '\n'.join(shown(funfacts.twin(m))))
        self.assertNotIn('TIME WARP', [panel.title for panel in funfacts.panels(m)])

    def test_the_hubs_own_speeds_are_read_from_the_apps_log(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / 'keeper.log'
            log.write_text('12:00:00 taken: C0DE...B099 with 3 fans\n'
                           '12:00:10 coolant not read; C0DE fans at 50 %: 1000 None 990 rpm; AB12 fans at 40 %: 870 rpm\n'
                           '12:00:11 playing this PC\'s own settings\n')
            self.assertEqual(funfacts.own_rpms(log), [1000, 990, 870])
            log.write_text('12:00:10 coolant 31.5 C; C0DE fans at 30 %: 1100 1150, pump 2400 rpm\n')
            self.assertEqual(funfacts.own_rpms(log), [1100, 1150])      # the pump's is not a fan's
            self.assertEqual(funfacts.own_rpms(Path(folder) / 'none.log'), [])


if __name__ == '__main__':
    unittest.main()
