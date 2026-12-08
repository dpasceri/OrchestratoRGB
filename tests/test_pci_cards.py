"""The graphics-card reading over a synthetic sysfs tree: ids only."""
from pathlib import Path
import sys
import tempfile
import unittest

from ledlab.pci_cards import read_gpus

ONLY_LINUX = ("what it reads is Linux's /sys, and its copy here names folders as Linux does "
              "(0000:12:00.0), with colons, which Windows allows in no name")


def tree(root, devices):
    for address, (cls, vendor, device, subvendor, subdevice) in devices.items():
        directory = root / address
        directory.mkdir(parents=True)
        for name, value in [('class', cls), ('vendor', vendor), ('device', device),
                            ('subsystem_vendor', subvendor), ('subsystem_device', subdevice)]:
            if value is not None:
                (directory / name).write_text(value + '\n')
        (directory / 'label').write_text('Synthetic slot label\n')


@unittest.skipUnless(sys.platform.startswith('linux'), ONLY_LINUX)
class PciCardTests(unittest.TestCase):
    def test_only_display_devices_ids_leave_in_id_order(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            tree(root, {'0000:12:00.0': ('0x030000', '0x1002', '0x7551', '0x1043', '0x0626'),
                        '0000:06:00.0': ('0x030000', '0x1002', '0x7551', '0x148c', '0x2443'),
                        '0000:0f:00.0': ('0x038000', '0x1002', '0x7551', '0x1043', '0x0626'),
                        '0000:06:00.1': ('0x040300', '0x1002', '0xab40', '0x148c', '0x2443'),
                        '0000:01:00.0': ('0x030000', '0x1002', 'not-an-id', '0x1043', '0x0626'),
                        '0000:02:00.0': ('0x030000', '0x1002', '0x7551', None, '0x0626')})
            card = lambda subvendor, subdevice: {'vendor': '1002', 'device': '7551', 'subsystem_vendor': subvendor, 'subsystem_device': subdevice}
            reading = read_gpus(root)
            self.assertEqual(reading, {'cards': [card('1043', '0626'), card('1043', '0626'), card('148c', '2443')]})
            self.assertNotIn('0000:', repr(reading))
            self.assertNotIn('synthetic', repr(reading).lower())
            self.assertEqual(read_gpus(root / 'missing'), {'cards': []})


if __name__ == '__main__':
    unittest.main()
