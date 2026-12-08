"""tools/verify/sweep.py: what a sweep for the personal looks for on a whole tree, in a
repository made for each test, and this checkout itself held to it.

Every sample here that the sweep must catch is put together from parts, so that this
file holds none and passes the sweep it tests."""
import io
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools' / 'verify'))
import rules  # noqa: E402
import sweep  # noqa: E402

ENV = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't',
       'GIT_COMMITTER_EMAIL': 't@t', 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}


def dotted(*parts):
    return '.'.join(str(part) for part in parts)


AT_HOME = dotted(192, 168, 7, 20)                       # the kind of address a home router hands out
ON_THE_INTERNET = dotted(9, 9, 9, 9)
CARD = ':'.join(('3c', '52', '82', '1a', '2b', '3c'))   # a network card's hardware address
SOMEONE = 'someone' + '@' + 'mail.somewhere.org'
JFIF = b'\xff\xe0' + struct.pack('>H', 16) + b'JFIF\0' + bytes(9)
END = b'\xff\xda' + struct.pack('>H', 2) + b'\x00\x11\x22' + b'\xff\xd9'       # the picture itself, and its end mark


def block(marker, body):
    return bytes((0xff, marker)) + struct.pack('>H', len(body) + 2) + body


def chunk(kind, body=b''):
    return struct.pack('>I', len(body)) + kind + body + bytes(4)


class Sweep(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='sweep-test-'))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.git('init', '-q', '-b', 'main')

    def git(self, *args):
        subprocess.run(['git', '-C', str(self.root), *args], env=ENV, check=True, capture_output=True)

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            target.write_bytes(text)
        else:
            target.write_text(text)

    def found(self, names=None):
        return [(f['rule'], f['level'], f['path'], f['line']) for f in sweep.check(self.root, names)]

    def test_a_home_networks_address_stops_everywhere_and_a_public_one_is_asked_only_in_a_doc(self):
        self.write('tests/test_x.py', f'FAKE = "{AT_HOME}"\nNAMES = "{ON_THE_INTERNET}"\n')
        self.write('ledlab/net.py', f'# the player is at {AT_HOME}.\n')
        self.write('docs/x.md', f'Drivers {ON_THE_INTERNET} are installed.\nThe router is {AT_HOME}\n')
        self.write('notes.txt', f'version {ON_THE_INTERNET}\n')
        self.assertEqual(self.found(), [('real-address', 'ask', 'docs/x.md', 1), ('real-address', 'stop', 'docs/x.md', 2),
                                        ('real-address', 'stop', 'ledlab/net.py', 1), ('real-address', 'ask', 'notes.txt', 1),
                                        ('real-address', 'stop', 'tests/test_x.py', 1),
                                        ('real-address', 'stop', 'tests/test_x.py', 2)])
        said = sweep.check(self.root)
        self.assertIn(f"the address {AT_HOME}, a home or office network's by its range", said[1]['message'])
        self.assertIn(f'the address {ON_THE_INTERNET}, a public one by its range', said[0]['message'])

    def test_no_machines_addresses_and_the_ranges_kept_for_examples_pass(self):
        self.write('tests/test_x.py', '\n'.join((
            'A = "127.0.0.9"', 'B = "0.0.0.0"', 'C = "255.255.255.255"', 'D = "224.0.0.1"', 'E = "192.0.2.7"',
            'F = "198.51.100.20"', 'G = "203.0.113.1"', 'H = "198.18.0.20"', 'I = "198.19.255.1"', 'J = "::1"',
            'K = "2001:db8::7"', 'L = "[::1]:27004"', 'M = "::"', 'N = "1.2.3.4.5"', 'O = "v2.3.88.1x"',
            'P = rows[1::3] + rows[::2] + rows[10::2]', 'Q = "12:30:45"', 'R = "0000:12:00.0"', '')))
        self.assertEqual(self.found(), [])

    def test_an_ipv6_address_of_the_internet_or_of_a_network_of_ones_own_stops(self):
        internet = ':'.join(('2a00', '1450', '', '200e'))
        own = ':'.join(('fd12', '3456', '', '1'))
        card = ':'.join(('fe80', '', '1c2d', '3eff', 'fe4a', '5b6c'))
        long = ':'.join(('2a00', '1450', '4001', '81b', '0', '0', '0', '200e'))
        self.write('tests/test_x.py', f'A = "{internet}"\nB = "[{own}]:27610"\nC = "{card}"\nD = "{long}"\n')
        self.assertEqual(self.found(), [('real-address', 'stop', 'tests/test_x.py', n) for n in (1, 2, 3, 4)])

    def test_a_network_cards_address_stops_and_an_examples_does_not(self):
        dashed = CARD.replace(':', '-').upper()
        seven = CARD + ':4d'
        self.write('docs/x.md', f'Its card is {CARD}.\nWindows writes {dashed}\n'
                                f'00:00:5E:00:53:1A is an example, 00:00:00:00:00:00 and ff:ff:ff:ff:ff:ff are nobody\'s, '
                                f'{seven} is no address, nor is 12:30:45.\n')
        self.assertEqual(self.found(), [('hardware-address', 'stop', 'docs/x.md', 1), ('hardware-address', 'stop', 'docs/x.md', 2)])

    def test_an_e_mail_address_stops_unless_it_is_an_examples(self):
        self.write('tests/test_x.py', f'A = "{SOMEONE}"\nB = "t@example.invalid"\nC = "me@example.com"\n'
                                      'D = "import unittest\\n\\n\\n@unittest.skip(\'why\')\\n"\nE = "client <client@localhost>"\n'
                                      'F = "a@sub.example.org b@x.test"\n')
        self.assertEqual(self.found(), [('mail-address', 'stop', 'tests/test_x.py', 1)])

    def test_a_home_folder_with_a_name_in_it_stops_and_the_made_up_one_does_not(self):
        linux, windows, mac = '/home/' + 'alex/Desktop/RGB', 'C:\\Users\\' + 'alex\\rgb', '/Users/' + 'alex'
        self.write('tests/test_x.py', f'A = "{linux}"\nB = r"{windows}"\nC = "{mac}"\n'
                                      'D = "/home/owner/RGB/ledlab/anims.py"\nE = "C:\\\\Users\\\\owner"\n'
                                      'F = "/tmp/t-1/home/x.json"\nG = "C:/Users/..."\nH = "/home/$USER/x"\nI = "~/home/thing"\n')
        self.assertEqual(self.found(), [('home-folder', 'stop', 'tests/test_x.py', n) for n in (1, 2, 3)])

    def test_a_token_stops_and_an_id_is_asked(self):
        token = 'gh' + 'p_' + 'a1B2' * 9
        web = 'ey' + 'J' + 'hbGciOiJIUzI1NiIsInR5cCI6' + '.' + 'ey' + 'J' + 'zdWIiOiIxMjM0NTY3ODkw' + '.' + 'abcdefghijk'
        an_id = '-'.join(('01234567', '89ab', '4def', '8123', '456789abcdef'))
        self.write('ledlab/x.py', f'A = "{token}"\nB = "{web}"\nC = "{an_id}"\nD = "ghp_short"\n')
        self.assertEqual(self.found(), [('token', 'stop', 'ledlab/x.py', 1), ('token', 'stop', 'ledlab/x.py', 2),
                                        ('an-id', 'ask', 'ledlab/x.py', 3)])

    def test_a_picture_with_notes_of_its_own_stops(self):
        self.write('plain.jpg', b'\xff\xd8' + JFIF + END)
        self.write('camera.jpg', b'\xff\xd8' + JFIF + block(0xe1, b'Exif\0\0' + bytes(40)) + END)
        self.write('program.jpg', b'\xff\xd8' + JFIF + block(0xe1, b'http://ns.adobe.com/xap/1.0/\0<x/>') + block(0xfe, b'made by x') + END)
        self.write('more.jpg', b'\xff\xd8' + JFIF + END + b'a note after the end')
        self.write('cut.jpg', b'\xff\xd8' + JFIF + b'\xff\xda' + struct.pack('>H', 2) + b'\x00\x11')
        self.write('plain.png', b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', bytes(13)) + chunk(b'IDAT', b'x') + chunk(b'IEND'))
        self.write('said.png', b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', bytes(13)) + chunk(b'tEXt', b'Author\0x')
                   + chunk(b'eXIf', bytes(8)) + chunk(b'IDAT', b'x') + chunk(b'IEND'))
        found = sweep.check(self.root)
        self.assertEqual([(f['rule'], f['level'], f['path']) for f in found],
                         [('picture-notes', 'stop', 'camera.jpg'), ('not-read', 'ask', 'cut.jpg'),
                          ('picture-notes', 'stop', 'more.jpg'), ('picture-notes', 'stop', 'program.jpg'),
                          ('picture-notes', 'stop', 'program.jpg'), ('picture-notes', 'stop', 'said.png'),
                          ('picture-notes', 'stop', 'said.png')])
        self.assertIn("APP1 'Exif'", found[0]['message'])
        self.assertIn('20 bytes after the end', found[2]['message'])
        self.assertIn('a comment (9 bytes)', found[4]['message'])
        self.assertIn("'tEXt'", found[5]['message'])

    def test_a_picture_as_pillow_writes_it_passes_and_one_with_a_cameras_notes_does_not(self):
        try:
            from PIL import Image
        except ImportError as missing:
            self.skipTest(f'no Pillow here: {missing}')
        picture = Image.new('RGB', (8, 8), (200, 40, 10))
        plain, noted, png = io.BytesIO(), io.BytesIO(), io.BytesIO()
        picture.save(plain, 'JPEG', quality=90)
        notes = Image.Exif()
        notes[0x010f] = 'a camera'
        picture.save(noted, 'JPEG', quality=90, exif=notes)
        picture.save(png, 'PNG')
        self.assertEqual(sweep.picture(plain.getvalue()), [])
        self.assertEqual(sweep.picture(png.getvalue()), [])
        self.assertEqual(len(sweep.picture(noted.getvalue())), 1)
        self.assertIsNone(sweep.picture(b'not a picture'))

    def test_a_file_that_is_no_text_is_asked_about_and_three_js_and_a_keys_file_are_passed_over(self):
        self.write('tools/blob.bin', b'\xff\xfe\x00\x01' + AT_HOME.encode())
        self.write('ledlab/vendor/three/x.js', f'const A = "{AT_HOME}";\n')
        self.write('state/beat.key', AT_HOME + '\n')            # by its name alone: never opened here
        self.assertEqual(self.found(), [('not-read', 'ask', 'tools/blob.bin', None)])

    def test_new_files_are_read_and_ignored_ones_are_not(self):
        self.write('.gitignore', 'build/\n')
        self.write('kept.py', 'A = 1\n')
        self.git('add', '-A')
        self.git('commit', '-qm', 'base')
        self.write('new.py', f'A = "{AT_HOME}"\n')              # not yet added
        self.write('build/made.py', f'A = "{AT_HOME}"\n')
        self.assertEqual(self.found(), [('real-address', 'stop', 'new.py', 1)])
        (self.root / 'kept.py').unlink()                         # taken away and not yet committed: nothing to read
        self.assertEqual(self.found(), [('real-address', 'stop', 'new.py', 1)])

    def test_the_names_of_the_pc_it_runs_on_are_looked_for_only_when_handed_in(self):
        names = {'user': 'alexandra', 'home': '/srv/people/' + 'alexandra', 'host': 'Tower'}
        self.write('docs/x.md', f"It runs from {names['home']}/RGB.\nThe tower stands on the desk; towering, it is.\n"
                                'Alexandra set it up.\n')
        self.assertEqual(self.found(), [])
        self.assertEqual(self.found(names), [('this-pc', 'stop', 'docs/x.md', 1), ('this-pc', 'ask', 'docs/x.md', 1),
                                             ('this-pc', 'ask', 'docs/x.md', 2), ('this-pc', 'ask', 'docs/x.md', 3)])
        self.assertEqual(self.found({'user': 'al', 'home': '', 'host': ''}), [])     # too short to be told from a word

    def test_the_findings_are_told_stops_one_by_one_and_asks_by_what_they_ask(self):
        self.write('tests/test_x.py', f'FAKE = "{AT_HOME}"\n')
        self.write('docs/x.md', ''.join(f'Drivers {dotted(9, 9, 9, n)} are installed.\n' for n in range(1, 10)))
        lines = []
        self.assertEqual(sweep.tell(sweep.check(self.root), out=lines.append), 1)
        self.assertTrue(lines[0].startswith(f'STOP real-address: tests/test_x.py:1: the address {AT_HOME}'), lines[0])
        self.assertIn('ASK  real-address: 9 place(s) in 1 file(s)', lines[1])
        self.assertIn('docs/x.md:6 ...', lines[1])
        self.assertEqual(lines[-1], '1 to fix, 9 to answer')


class ThisCheckout(unittest.TestCase):
    def setUp(self):
        inside = subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '--is-inside-work-tree'], capture_output=True, text=True)
        if inside.returncode or inside.stdout.strip() != 'true':
            self.skipTest('not a checkout: git has no list of its files')

    def test_no_file_of_the_project_holds_what_the_sweep_stops(self):
        stops = [(f['rule'], f['path'], f['line'], f['message']) for f in sweep.check(ROOT) if f['level'] == 'stop']
        self.assertEqual(stops, [])

    def test_no_file_of_the_project_breaks_a_rule_when_the_whole_tree_is_held_to_them(self):
        stops = [(f['rule'], f['path'], f['line'], f['message']) for f in rules.whole(ROOT) if f['level'] == 'stop']
        self.assertEqual(stops, [])

    def test_the_pc_this_runs_on_has_names_to_look_for(self):
        names = sweep.this_pc()
        self.assertEqual(set(names), {'user', 'home', 'host'})
        self.assertTrue(all(isinstance(value, str) for value in names.values()))


if __name__ == '__main__':
    unittest.main()
