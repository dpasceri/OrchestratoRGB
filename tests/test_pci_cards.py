"""The graphics-card reading over a synthetic sysfs tree: ids only."""
from pathlib import Path
import sys
import tempfile
import unittest

from orchestratorgb.pc.pci_cards import read_gpus

ONLY_LINUX = ("what it reads is Linux's /sys, and its copy here names folders as Linux does "
              "(0000:31:00.0), with colons, which Windows allows in no name")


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
            # made-up cards at made-up addresses: two alike, and one whose maker's ids sort after theirs
            # at the lowest address (so id order is not bus order), its sound, and two that do not read whole
            tree(root, {'0000:31:00.0': ('0x030000', '0x1002', '0xabcd', '0x1111', '0x0001'),
                        '0000:0c:00.0': ('0x030000', '0x1002', '0xabcd', '0x2222', '0x0002'),
                        '0000:2a:00.0': ('0x038000', '0x1002', '0xabcd', '0x1111', '0x0001'),
                        '0000:0c:00.1': ('0x040300', '0x1002', '0xabce', '0x2222', '0x0002'),
                        '0000:01:00.0': ('0x030000', '0x1002', 'not-an-id', '0x1111', '0x0001'),
                        '0000:02:00.0': ('0x030000', '0x1002', '0xabcd', None, '0x0001')})
            card = lambda subvendor, subdevice: {'vendor': '1002', 'device': 'abcd', 'subsystem_vendor': subvendor, 'subsystem_device': subdevice}
            reading = read_gpus(root)
            self.assertEqual(reading, {'cards': [card('1111', '0001'), card('1111', '0001'), card('2222', '0002')]})
            self.assertNotIn('0000:', repr(reading))
            self.assertNotIn('synthetic', repr(reading).lower())
            self.assertEqual(read_gpus(root / 'missing'), {'cards': []})


if __name__ == '__main__':
    unittest.main()
