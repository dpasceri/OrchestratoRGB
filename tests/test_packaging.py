"""What the app loads from its own folder goes into the package too.

pyproject.toml names the packages and the data files each one carries. A file the
code reads by path that is not named there is missing from an installed copy (the
packaging goal: the same app on any machine), while the services here, which run
from the checkout, never notice. That happened once: ledlab/case-antenna.js (now in
orchestratorgb/page/) was served by the page but not packaged (fixed in 81a3e2b; one of the past bugs in
tools/verify/review_eval). So every file under orchestratorgb/ is either a module of a
listed package, a data file a pattern of its package names, a folder's note for people
(its README.md, read nowhere), or in LEFT_OUT below with the reason it is not needed in a
copy.
"""
import fnmatch
from pathlib import Path
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
LEFT_OUT = {}


def files():
    for path in sorted((ROOT / 'orchestratorgb').rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts and path.suffix not in ('.pyc',):
            yield path.relative_to(ROOT).as_posix()


class Packaging(unittest.TestCase):
    def setUp(self):
        tool = tomllib.loads((ROOT / 'pyproject.toml').read_text())['tool']['setuptools']
        self.packages = set(tool['packages'])
        self.data = {name: patterns for name, patterns in tool.get('package-data', {}).items()}

    def owner(self, path):
        """The listed package a file belongs to: its own folder's, or the nearest above."""
        parts = path.split('/')[:-1]
        while parts:
            name = '.'.join(parts)
            if name in self.packages:
                return name, '/'.join(path.split('/')[len(parts):])
            parts.pop()
        return None, path

    def test_every_folder_of_code_is_a_listed_package(self):
        folders = sorted({str(Path(p).parent).replace('/', '.') for p in files() if p.endswith('.py')})
        self.assertEqual([f for f in folders if f not in self.packages], [],
                         'add these to [tool.setuptools] packages in pyproject.toml')

    def test_every_data_file_is_named_by_its_package(self):
        missing = []
        for path in files():
            if path.endswith('.py') or path in LEFT_OUT or path.endswith('/README.md'):
                continue
            package, inside = self.owner(path)
            patterns = self.data.get(package, [])
            if not any(fnmatch.fnmatchcase(inside, pattern) and inside.count('/') == pattern.count('/')
                       for pattern in patterns):
                missing.append(path)
        shown = sorted({str(Path(p).parent) + '/*' + Path(p).suffix for p in missing})
        self.assertEqual(shown, [], 'not in pyproject.toml\'s package-data (or LEFT_OUT, with a reason)')

    def test_what_is_left_out_is_still_there(self):
        for path in LEFT_OUT:
            self.assertTrue((ROOT / path).is_file(), f'{path} is gone: take it out of LEFT_OUT')


if __name__ == '__main__':
    unittest.main()
