"""The single-part picture tool takes a local drawing and keeps the pictures outside the checkout."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import part    # noqa: E402


class PartTest(unittest.TestCase):
    def test_drawing_and_cameras(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            setup = {'cameras': {'side-2': {'eye': [0, 0, 200], 'target': [0, 0, 0], 'fov': 39, 'size': [640, 480]}}}
            job = json.loads(part.request('case-towers', 'createTower', out, setup))
            self.assertEqual((job['module'], job['builder'], job['setup']), ('case-towers', 'createTower', setup))
            for module, dest, cameras in [('../case-stand', out, {}), ('case-stand', part.ROOT, {}),
                                         ('case-stand', out, {'../escape': setup['cameras']['side-2']}),
                                         ('case-stand', out, {'side': {'eye': [0, 0, 200]}})]:
                with self.assertRaises(ValueError):
                    part.request(module, 'createCaseStand', dest, {'cameras': cameras})


if __name__ == '__main__':
    unittest.main()
