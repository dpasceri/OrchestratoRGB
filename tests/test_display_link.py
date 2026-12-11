"""The monitor's socket and glass over synthetic sysfs trees: kinds, places and ids only,
never pixels, names, paths or addresses, on a made-up PC (made_up_pc), whose synthetic
sysfs card() and plug() build.

No test reads this PC's connectors or the screen saver's real lock."""
from pathlib import Path
import tempfile
import unittest

from orchestratorgb.pc.display_link import connected_displays, lit, read_screen
from orchestratorgb.pc.pci_cards import IDS

REPO = Path(__file__).resolve().parent.parent
MODES = ('5120x2160', '3440x1440', '5120x2160')
OFF = ('disconnected', 'Off', ())
NO_CARD = {'card': None, 'nth': None, 'alike': None}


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


# A made-up PC for the rules that hold on anyone's: one card of made-up ids under a made-up
# bridge, the kernel numbering its DisplayPorts 5 to 7 (it counts across every card), a
# monitor on DP-6, the second of them, an HDMI socket and the driver's Writeback tap.
MADE_UP = dict(zip(IDS, ('1002', 'abcd', '1111', '0001')))


def made_up_pc(root, monitor=('connected', 'On', ('2560x1440', '1920x1080'))):
    """The made-up PC's connectors under `root`, the card linked to its made-up PCI path."""
    return card(root, 3, MADE_UP, {'DP-5': OFF, 'DP-6': monitor, 'DP-7': OFF, 'HDMI-A-2': OFF,
                                   'Writeback-4': ('unknown', 'On', ())},
                'pci0000:00/0000:00:07.1/0000:2a:00.0')


class AnyPCTests(unittest.TestCase):
    """The monitor's socket and glass on the made-up PC (made_up_pc)."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.root = made_up_pc(self.directory / 'drm')

    def test_a_monitor_is_known_by_its_kind_its_place_and_its_cards_ids_alone(self):
        self.assertEqual(connected_displays(self.root), [{'connector': 'DP', 'port': 2, 'ports': 3, 'connected': True,
                                                          'width': 2560, 'height': 1440, 'card': MADE_UP,
                                                          'nth': 1, 'alike': 1}])
        self.assertIs(lit(self.root), True)
        reading = repr(connected_displays(self.root))
        for private in ('card3', 'DP-6', '0000:', 'pci', '07.1', '/', 'Synthetic', 'EDID', 'label'):
            self.assertNotIn(private, reading)

    def test_every_branch_of_the_reading(self):
        for running in (True, False):
            self.assertEqual(read_screen('ember', lambda: running, self.root),
                             {'saver': running, 'scene': 'ember', 'lit': True})
        plug(self.root, 'card3-DP-6', 'connected', 'Off')           # put to sleep, still on its socket
        self.assertEqual(read_screen('beads', lambda: True, self.root), {'saver': True, 'scene': 'beads', 'lit': False})
        plug(self.root, 'card3-DP-6', *OFF)                          # fully asleep: off its socket
        self.assertEqual(read_screen(None, lambda: False, self.root), {'saver': False, 'scene': None, 'lit': False})
        self.assertEqual(read_screen('firefly', lambda: True, self.directory / 'missing'),
                         {'saver': True, 'scene': 'firefly', 'lit': None})


if __name__ == '__main__':
    unittest.main()
