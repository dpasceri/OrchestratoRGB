"""The monitor's socket and glass over synthetic sysfs trees: kinds, places and ids only.

No test reads this PC's connectors or the screen saver's real lock, and every
remembered-display file is the test's own, never the service's state directory."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from ledlab import display_link
from ledlab.display_link import Displays, connected_displays, lit, read_screen, saver_scene
from ledlab.pci_cards import IDS
from ledlab.screensaver import control
from ledlab.state import STATE_DIR

REPO = Path(__file__).resolve().parent.parent
ASUS = dict(zip(IDS, ('1002', '7551', '1043', '0626')))
POWERCOLOR = dict(zip(IDS, ('1002', '7551', '148c', '2443')))
MODES = ('5120x2160', '3440x1440', '5120x2160')
OFF = ('disconnected', 'Off', ())
# A monitor on card1-DP-4, the PowerColor's fourth DisplayPort, as a PC shows it.
MONITOR = {'connector': 'DP', 'port': 4, 'ports': 4, 'connected': True, 'width': 5120, 'height': 2160, 'card': POWERCOLOR,
           'nth': 1, 'alike': 1}
# The same on the second ASUS card (the middle slot): one of two cards with the same ids.
ON_ASUS = dict(MONITOR, port=2, card=ASUS, nth=2, alike=2)
NO_CARD = {'card': None, 'nth': None, 'alike': None}
# Where three cards hang on a board, as a PC showed them: the two
# ASUS cards under the processor's own bridges 03.1 (top slot) and 03.2 (middle).
TOP, MIDDLE, BOTTOM = ('pci0000:00/0000:00:03.1/0000:0d:00.0/0000:0e:00.0/0000:0f:00.0',
                       'pci0000:00/0000:00:03.2/0000:10:00.0/0000:11:00.0/0000:12:00.0',
                       'pci0000:00/0000:00:01.2/0000:02:00.0/0000:03:02.0/0000:04:00.0/0000:05:00.0/0000:06:00.0')


def plug(root, name, status, dpms, modes=MODES):
    """One connector's status, power and modes, as the kernel shows them."""
    directory = root / name
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'status').write_text(status + '\n')
    (directory / 'dpms').write_text(dpms + '\n')
    (directory / 'modes').write_text(''.join(mode + '\n' for mode in modes))
    (directory / 'edid').write_bytes(b'\x00\xff\xff\xff\xff\xff\xff\x00Synthetic EDID serial')


def card(root, number, ids, connectors, path=None):
    """cardN, its PCI ids (None: none) and its connectors {name: (status, dpms, modes)}.
    With `path`, cardN/device is a link to that PCI path under a devices tree beside
    `root`, as the kernel links it; without, a plain directory."""
    device = root / f'card{number}' / 'device'
    if path:
        device.parent.mkdir(parents=True)
        target = root.parent / 'devices' / path
        target.mkdir(parents=True)
        device.symlink_to(target, target_is_directory=True)
    else:
        device.mkdir(parents=True)
    for name, value in (ids or {}).items():
        (device / name).write_text(f'0x{value}\n')
    (device / 'label').write_text('Synthetic slot label\n')
    for name, connector in connectors.items():
        plug(root, f'card{number}-{name}', *connector)
    return root


def this_pc(root, monitor=('connected', 'On', MODES)):
    """Three R9700s as a PC numbers them: the ASUS cards'
    DisplayPorts are 5-8 and 9-12, the PowerColor's 1-4, the monitor on its DP-4.
    Each card also has a Writeback connector, which reads `unknown` and `On`."""
    writeback = ('unknown', 'On', ())
    card(root, 0, ASUS, {**{f'DP-{n}': OFF for n in range(5, 9)}, 'Writeback-2': writeback}, TOP)
    card(root, 1, POWERCOLOR, {**{f'DP-{n}': OFF for n in range(1, 4)}, 'DP-4': monitor, 'Writeback-1': writeback}, BOTTOM)
    card(root, 2, ASUS, {**{f'DP-{n}': OFF for n in range(9, 13)}, 'Writeback-3': writeback}, MIDDLE)
    (root / 'renderD128').mkdir()
    (root / 'version').write_text('drm 1.1.0 20060810\n')
    return root


class Tree(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.root = this_pc(self.directory / 'drm')


class ConnectorTests(Tree):
    def test_the_monitor_on_the_powercolors_fourth_displayport(self):
        self.assertEqual(connected_displays(self.root), [MONITOR])
        self.assertIs(lit(self.root), True)
        reading = repr(connected_displays(self.root))
        for private in ('card1', 'DP-4', '0000:', '/', 'Synthetic', 'EDID', 'label'):
            self.assertNotIn(private, reading)

    def test_a_socket_is_its_place_on_its_card_not_the_kernels_number(self):
        plug(self.root, 'card1-DP-4', *OFF)
        plug(self.root, 'card2-DP-10', 'connected', 'On')
        self.assertEqual(connected_displays(self.root), [ON_ASUS],
                         "DP-10 is the second of DP-9..12 by number, not the first by spelling")
        plug(self.root, 'card1-DP-4', 'connected', 'On')
        self.assertEqual(connected_displays(self.root), [ON_ASUS, MONITOR],
                         'In card id order (ASUS 1043 before PowerColor 148c), never by cardN')

    def test_two_cards_alike_are_told_apart_by_their_place_on_the_board(self):
        plug(self.root, 'card1-DP-4', *OFF)
        plug(self.root, 'card0-DP-7', 'connected', 'On')
        self.assertEqual(connected_displays(self.root), [dict(ON_ASUS, port=3, nth=1)], 'The top slot: first of the two')
        plug(self.root, 'card2-DP-10', 'connected', 'On')
        self.assertEqual(connected_displays(self.root), [dict(ON_ASUS, port=3, nth=1), ON_ASUS], 'In the order of their places')
        reading = repr(connected_displays(self.root))
        for private in ('0000:', 'pci', '03.1', '/', 'card0', 'card2'):
            self.assertNotIn(private, reading)
        # Another boot: the cards come up in another order and the buses are renumbered. The
        # bridges they hang on are the board's, so the top slot's card is still the first.
        writeback = ('unknown', 'On', ())
        root = self.directory / 'later' / 'drm'
        card(root, 0, ASUS, {**{f'DP-{n}': OFF for n in range(1, 5)}, 'Writeback-1': writeback},
             'pci0000:00/0000:00:03.2/0000:0e:00.0/0000:0f:00.0/0000:10:00.0')
        card(root, 1, ASUS, {**{f'DP-{n}': OFF for n in range(5, 9)}, 'Writeback-2': writeback},
             'pci0000:00/0000:00:03.1/0000:0b:00.0/0000:0c:00.0/0000:0d:00.0')
        plug(root, 'card1-DP-7', 'connected', 'On')
        self.assertEqual(connected_displays(root), [dict(ON_ASUS, port=3, nth=1)])
        plug(root, 'card1-DP-7', *OFF)
        plug(root, 'card0-DP-2', 'connected', 'On')
        self.assertEqual(connected_displays(root), [ON_ASUS])
        # One of the two gone: the one left is the only one of its kind the PC sees.
        (root / 'card1' / 'device' / 'vendor').unlink()
        self.assertEqual(connected_displays(root), [dict(ON_ASUS, nth=1, alike=1)])

    def test_asleep_on_its_socket_then_dropped_off_it(self):
        plug(self.root, 'card1-DP-4', 'connected', 'Off')           # the deck's key 6: still on its socket
        self.assertIs(lit(self.root), False)
        self.assertEqual(connected_displays(self.root), [MONITOR])
        plug(self.root, 'card1-DP-4', *OFF)                          # fully asleep: off its socket
        self.assertIs(lit(self.root), False)
        self.assertEqual(connected_displays(self.root), [])

    def test_writeback_is_never_a_socket_and_hdmi_has_its_own_places(self):
        for name in ('card0-Writeback-2', 'card1-Writeback-1'):
            plug(self.root, name, 'connected', 'On', ('1920x1080',))
        plug(self.root, 'card1-DP-4', *OFF)
        self.assertEqual(connected_displays(self.root), [])
        self.assertIs(lit(self.root), False)
        root = card(self.directory / 'hdmi', 0, POWERCOLOR, {
            'DP-1': OFF, 'DP-2': OFF, 'DP-3': OFF, 'HDMI-A-1': ('connected', 'On', ('3440x1440', '1920x1080i')),
            'Writeback-1': ('connected', 'On', ('1920x1080',))})
        self.assertEqual(connected_displays(root), [{'connector': 'HDMI-A', 'port': 1, 'ports': 1, 'connected': True,
                                                     'width': 3440, 'height': 1440, 'card': POWERCOLOR,
                                                     'nth': 1, 'alike': 1}])

    def test_unreadable_files_degrade_to_null_or_nothing(self):
        (self.root / 'card1-DP-4' / 'modes').write_bytes(b'\xff\xfe5120x2160\n')     # not text
        (self.root / 'card1' / 'device' / 'subsystem_vendor').unlink()             # a card without all its ids
        self.assertEqual(connected_displays(self.root), [dict(MONITOR, width=None, height=None, **NO_CARD)])
        for modes in [(), ('preferred',), ('0x2160',), ('5120x2160x60',)]:
            with self.subTest(modes=modes):
                plug(self.root, 'card1-DP-4', 'connected', 'On', modes)
                self.assertEqual(connected_displays(self.root)[0]['width'], None)
        (self.root / 'card1-DP-4' / 'dpms').unlink()
        (self.root / 'card1-DP-4' / 'dpms').mkdir()                                  # reads fail
        self.assertIs(lit(self.root), False, 'A power state that cannot be read is not lit')
        (self.root / 'card1-DP-4' / 'status').unlink()
        (self.root / 'card1-DP-4' / 'status').mkdir()
        self.assertEqual(connected_displays(self.root), [], 'A status that cannot be read is no monitor')
        missing = self.directory / 'missing'
        self.assertIsNone(lit(missing), 'No tree at all: not known')
        with self.assertRaises(OSError):
            connected_displays(missing)


class MemoryTests(Tree):
    def setUp(self):
        super().setUp()
        self.path = self.directory / 'state' / 'displays.json'
        self.writes = []
        write = display_link.atomic_json

        def spy(path, value, *args, **kwargs):
            # Every write goes to the file the test named, never the service's own directory.
            self.assertEqual(Path(path), self.path)
            self.assertNotEqual(Path(path).parent, STATE_DIR)
            self.writes.append(value)
            write(path, value, *args, **kwargs)
        patcher = patch('ledlab.display_link.atomic_json', spy)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_kept_through_sleep_and_a_restart_then_replaced_from_another_socket(self):
        displays = Displays(self.path, self.root)
        self.assertFalse(self.path.parent.exists(), 'Nothing is read or written before the first reading')
        self.assertEqual(displays.read(), {'displays': [MONITOR]})
        self.assertEqual(json.loads(self.path.read_text(encoding='utf-8')), {'displays': [MONITOR]})
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        plug(self.root, 'card1-DP-4', 'connected', 'Off')           # asleep, still on its socket
        self.assertEqual(displays.read(), {'displays': [MONITOR]})
        plug(self.root, 'card1-DP-4', *OFF)                          # dropped off: the cable has not moved
        asleep = {'displays': [dict(MONITOR, connected=False)]}
        self.assertEqual(displays.read(), asleep)
        self.assertEqual(displays.read(), asleep)
        self.assertEqual(Displays(self.path, self.root).read(), asleep, 'A restart while it sleeps still knows')
        self.assertEqual(len(self.writes), 1, 'Written only when it changes')
        plug(self.root, 'card2-DP-10', 'connected', 'On')            # woken on another socket
        moved = {'displays': [ON_ASUS]}
        self.assertEqual(displays.read(), moved)
        self.assertEqual(json.loads(self.path.read_text(encoding='utf-8')), moved)
        plug(self.root, 'card2-DP-10', *OFF)
        self.assertEqual(displays.read(), {'displays': [dict(ON_ASUS, connected=False)]})
        self.assertEqual(len(self.writes), 2)
        self.assertEqual(Displays(self.path, self.directory / 'missing').read(),
                         {'displays': [dict(ON_ASUS, connected=False)]},
                         'Connectors that cannot be read show nothing connected')

    def test_nothing_known_is_an_empty_list(self):
        plug(self.root, 'card1-DP-4', *OFF)
        self.assertEqual(Displays(self.path, self.root).read(), {'displays': []})
        self.assertEqual(Displays(self.path, self.directory / 'missing').read(), {'displays': []})
        self.assertEqual(self.writes, [])
        self.assertFalse(self.path.exists())

    def test_a_corrupt_or_foreign_file_is_nothing_remembered(self):
        plug(self.root, 'card1-DP-4', *OFF)
        self.path.parent.mkdir()
        entry = lambda **change: json.dumps({'displays': [{**MONITOR, **change}]})
        for text in ['{broken', '[' * 100000, '[]', '{"displays": {}}', '{"displays": [null]}', entry(serial='X'),
                     entry(port=5), entry(port=0), entry(port=True), entry(ports=4.0), entry(connected=False),
                     entry(connector='Writeback'), entry(connector='DP-4'), entry(connector=None),
                     entry(card={'vendor': '1002'}), entry(card={**POWERCOLOR, 'vendor': '0x1002'}), entry(card='148c'),
                     entry(width=None), entry(width=0), entry(height='2160'),
                     entry(nth=0), entry(nth=2), entry(nth=True), entry(nth=None), entry(alike=None), entry(alike=0),
                     entry(card=None), entry(**dict(NO_CARD, nth=1)),
                     json.dumps({'displays': [{k: v for k, v in MONITOR.items() if k not in ('nth', 'alike')}]})]:
            with self.subTest(text=text[:60]):
                self.path.write_text(text)
                self.assertEqual(Displays(self.path, self.root).read(), {'displays': []})
        self.path.write_bytes(b'\xff\xfe{}')
        self.assertEqual(Displays(self.path, self.root).read(), {'displays': []})
        self.assertEqual(self.writes, [], 'A bad file is not rewritten while nothing is seen')
        # One of ours in another order, and without the size or the card's ids: kept, in the event's own order.
        kept = {**MONITOR, 'width': None, 'height': None, **NO_CARD}
        self.path.write_text(json.dumps({'displays': [dict(reversed(kept.items()))]}))
        reading = Displays(self.path, self.root).read()
        self.assertEqual(reading, {'displays': [dict(kept, connected=False)]})
        self.assertEqual(list(reading['displays'][0]), list(MONITOR))
        # A corrupt file is replaced once a monitor is seen.
        self.path.write_text('{broken')
        plug(self.root, 'card1-DP-4', 'connected', 'On')
        self.assertEqual(Displays(self.path, self.root).read(), {'displays': [MONITOR]})
        self.assertEqual(json.loads(self.path.read_text(encoding='utf-8')), {'displays': [MONITOR]})

    def test_a_failed_write_still_sends_and_keeps_the_memory(self):
        with patch('ledlab.display_link.atomic_json', side_effect=OSError('read-only')) as write:
            displays = Displays(self.path, self.root)
            self.assertEqual(displays.read(), {'displays': [MONITOR]})
            self.assertEqual(displays.read(), {'displays': [MONITOR]})
            self.assertEqual(write.call_count, 2, 'Tried again, as it is still not saved')
            plug(self.root, 'card1-DP-4', *OFF)
            self.assertEqual(displays.read(), {'displays': [dict(MONITOR, connected=False)]})
        self.assertFalse(self.path.exists())


class ScreenTests(Tree):
    def test_every_branch_of_the_reading(self):
        for running in (True, False):
            self.assertEqual(read_screen('ember', lambda: running, self.root),
                             {'saver': running, 'scene': 'ember', 'lit': True})
        plug(self.root, 'card1-DP-4', 'connected', 'Off')
        self.assertEqual(read_screen('beads', lambda: True, self.root), {'saver': True, 'scene': 'beads', 'lit': False})
        plug(self.root, 'card1-DP-4', *OFF)
        self.assertEqual(read_screen(None, lambda: False, self.root), {'saver': False, 'scene': None, 'lit': False})
        self.assertEqual(read_screen('firefly', lambda: True, self.directory / 'missing'),
                         {'saver': True, 'scene': 'firefly', 'lit': None})

    def test_saver_is_the_lock_the_screen_saver_holds(self):
        with patch.dict(os.environ, {'XDG_RUNTIME_DIR': str(self.directory)}):
            self.assertFalse(read_screen('ember', root=self.root)['saver'])
            lock = control.hold_lock()
            try:
                self.assertTrue(read_screen('ember', root=self.root)['saver'])
            finally:
                os.close(lock)
            self.assertFalse(read_screen('ember', root=self.root)['saver'])

    def test_the_scene_is_the_lights_one_when_the_screen_saver_has_it(self):
        for state, scene in [({'desired': {'scene': 'ember'}}, 'ember'), ({'desired': {'scene': 'firefly'}}, 'firefly'),
                             ({'desired': {'scene': 'beads'}}, 'beads'), ({'desired': {'scene': 'candydrip'}}, 'beads'),
                             ({'desired': {'scene': ['ember']}}, 'beads'), ({'desired': {}}, 'beads'),
                             ({'desired': 'ember'}, 'beads'), ({}, 'beads'),
                             (None, None), ([], None), ('ember', None)]:
            with self.subTest(state=state):
                self.assertEqual(saver_scene(state), scene)

    def test_the_names_are_the_screen_savers_own(self):
        from ledlab.screensaver.engine import NAMES
        from ledlab.screensaver.show import STANDING
        self.assertEqual(display_link.SCENES, NAMES)
        self.assertEqual(display_link.STANDING, STANDING)

    def test_the_viewer_service_loads_no_drawing_code(self):
        # The screen saver's engine loads libEGL and libgbm: the viewer keeps its own copy of the names.
        code = 'import json, sys, ledlab.fan_map; print(json.dumps(sorted(m for m in sys.modules if m.startswith("ledlab.screensaver"))))'
        done = subprocess.run([sys.executable, '-c', code], cwd=REPO, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout), ['ledlab.screensaver', 'ledlab.screensaver.control'])


if __name__ == '__main__':
    unittest.main()
