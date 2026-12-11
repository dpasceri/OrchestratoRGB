"""The USB socket reading over a synthetic sysfs tree: ids and location codes only."""
from pathlib import Path
import sys
import tempfile
import unittest

from orchestratorgb.pc.usb_ports import read_usb

ONLY_LINUX = ("what it reads is Linux's /sys, and its copy here names folders as Linux does "
              "(1-0:1.0), with colons, which Windows allows in no name")


def tree(root, devices, ports):
    for name, (vendor, product) in devices.items():
        (root / name).mkdir(parents=True)
        (root / name / 'idVendor').write_text(vendor + '\n')
        (root / name / 'idProduct').write_text(product + '\n')
        (root / name / 'serial').write_text('synthetic-serial-that-must-not-leave\n')
        (root / name / 'product').write_text('Synthetic product name\n')
    for (bus, port), location in ports.items():
        directory = root / f'{bus}-0:1.0' / f'usb{bus}-port{port}'
        directory.mkdir(parents=True, exist_ok=True)
        (directory / 'location').write_text(location + '\n')


@unittest.skipUnless(sys.platform.startswith('linux'), ONLY_LINUX)
class UsbPortTests(unittest.TestCase):
    def test_only_ids_root_port_locations_and_hub_ports_leave(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            # made-up devices on made-up sockets: three of one maker (one behind a hub's port 2), one of
            # another on a socket with no location code, the system's own root hub and an id that is none
            tree(root, {'1-4': ('abcd', '0004'), '1-3': ('abcd', '0003'), '1-3.2': ('abcd', '0032'),
                        '3-1': ('dcba', '0031'), 'usb1': ('1d6b', '0002'), '2-1': ('zzzz', '0001')},
                 {(1, 4): '0x80000a04', (1, 3): '0x80000a03', (3, 1): 'not-a-location'})
            (root / '1-4:1.0').mkdir()
            reading = read_usb(root)
            self.assertEqual(reading, {'devices': [
                {'vendor': 'abcd', 'product': '0003', 'location': '0x80000a03', 'hubs': []},
                {'vendor': 'abcd', 'product': '0032', 'location': '0x80000a03', 'hubs': [2]},
                {'vendor': 'abcd', 'product': '0004', 'location': '0x80000a04', 'hubs': []},
                {'vendor': 'dcba', 'product': '0031', 'location': None, 'hubs': []}]})
            self.assertNotIn('synthetic', repr(reading).lower())
            self.assertEqual(read_usb(root / 'missing'), {'devices': []})


if __name__ == '__main__':
    unittest.main()
