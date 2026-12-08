"""The processor reading over a synthetic /proc and hwmon tree."""
from pathlib import Path
import tempfile
import unittest

from ledlab.cpu_sensor import read_cpu


class CpuSensorTests(unittest.TestCase):
    def test_model_and_control_temperature_to_the_degree(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root / 'cpuinfo').write_text('processor\t: 0\nvendor_id\t: AuthenticAMD\nmodel name\t: AMD Ryzen 9 5900XT 16-Core Processor\n'
                                          'processor\t: 1\nmodel name\t: AMD Ryzen 9 5900XT 16-Core Processor\n')
            for index, (chip, sensors) in enumerate([('amdgpu', {'edge': 44000}), ('k10temp', {'Tctl': 61625, 'Tccd1': 55000})]):
                directory = root / 'hwmon' / f'hwmon{index}'
                directory.mkdir(parents=True)
                (directory / 'name').write_text(chip + '\n')
                for i, (label, value) in enumerate(sensors.items(), 1):
                    (directory / f'temp{i}_label').write_text(label + '\n')
                    (directory / f'temp{i}_input').write_text(f'{value}\n')
            self.assertEqual(read_cpu(root / 'cpuinfo', root / 'hwmon'), {'model': 'AMD Ryzen 9 5900XT 16-Core Processor', 'temperature_c': 62})
            self.assertEqual(read_cpu(root / 'missing', root / 'missing'), {'model': None, 'temperature_c': None})


if __name__ == '__main__':
    unittest.main()
