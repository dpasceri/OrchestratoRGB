"""A PC's own themes (orchestratorgb/themes/own.py): a whole theme kept in the PC's own
folder is found by its theme.toml, stands on the deck's list in its place once it is live,
plays behind the engine's guard, and a faulty one gives way to a plain picture instead of
stopping the app or leaving a light dark. And the starter a new one is made from
(tools/theme_starter/, tools/theme.py new) is a theme that keeps every rule its check
holds (tools/theme.py check)."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from orchestratorgb.devices.deck import theme_menu
from orchestratorgb.engine import engine
from orchestratorgb.themes import anims, own, own_scene, stage

ROOT = Path(__file__).resolve().parents[1]
STARTER = ROOT / 'tools' / 'theme_starter'
TOOL = ROOT / 'tools' / 'theme.py'
GOOD = 'key = [237, 28, 36]\nplace = 2\nlive = true\n'


class Folder(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        self.said = []

    def theme(self, name, toml=GOOD, look=None):
        home = self.folder / name
        home.mkdir()
        if toml is not None:
            (home / own.FILE).write_text(toml)
        if look is not None:
            (home / 'look.py').write_text(look)
        return home


class ReadTests(Folder):
    def test_a_folder_with_a_good_theme_toml_is_a_theme(self):
        theme = own.read(self.theme('amber'))
        self.assertEqual((theme.name, theme.key, theme.place, theme.live), ('amber', (237, 28, 36), 2, True))
        self.assertEqual(theme.folder, self.folder / 'amber')

    def test_place_and_live_have_their_defaults(self):
        theme = own.read(self.theme('amber', 'key = [0, 200, 255]\n'))
        self.assertEqual((theme.place, theme.live), (own.LAST, False))

    def test_what_is_wrong_is_said_in_words(self):
        for name, toml, word in (
                ('Amber', GOOD, 'no name'), ('a', GOOD, 'no name'), ('thirteenchars', GOOD, 'no name'), ('am-ber', GOOD, 'no name'),
                ('beads', GOOD, 'the project has'), ('fade', GOOD, 'the project has'), ('anims', GOOD, 'the project has'),
                ('amber', None, 'cannot be read'), ('amber', 'key = [', 'not TOML'),
                ('amber', 'place = 1\n', '`key`'), ('amber', 'key = [1, 2]\n', '`key`'), ('amber', 'key = [1, 2, 300]\n', '`key`'),
                ('amber', 'key = [1.0, 2, 3]\n', '`key`'), ('amber', 'key = [20, 30, 40]\n', 'too dark'),
                ('amber', 'key = [0, 200, 255]\nplace = -1\n', '`place`'), ('amber', 'key = [0, 200, 255]\nplace = "1"\n', '`place`'),
                ('amber', 'key = [0, 200, 255]\nlive = 1\n', '`live`')):
            with self.subTest(name=name, toml=toml):
                shutil.rmtree(self.folder / name, ignore_errors=True)
                with self.assertRaises(own.Wrong) as raised:
                    own.read(self.theme(name, toml))
                self.assertIn(word, str(raised.exception))

    def test_a_theme_s_name_is_what_a_press_from_the_drawn_deck_may_carry(self):
        self.assertEqual(own.NAME.pattern, theme_menu.NAME.pattern)

    def test_no_theme_of_a_pc_s_own_takes_a_name_the_project_has(self):
        for name in anims.SCENES:
            if not hasattr(anims.SCENES[name], 'own'):
                self.assertTrue(own.taken(name), name)
        for name, _ in theme_menu.OURS:
            self.assertTrue(own.taken(name), name)
        self.assertFalse(own.taken('amber'))


class FoundTests(Folder):
    def test_themes_come_in_the_deck_s_order_by_place_then_name(self):
        self.theme('zeta', 'key = [0, 200, 255]\nplace = 1\n')
        self.theme('beta', 'key = [0, 200, 255]\nplace = 5\nlive = true\n')
        self.theme('alpha', 'key = [0, 200, 255]\nplace = 5\nlive = true\n')
        self.assertEqual([theme.name for theme in own.found(self.folder, self.said.append)], ['zeta', 'alpha', 'beta'])
        self.assertEqual([theme.name for theme in own.live(self.folder, self.said.append)], ['alpha', 'beta'])
        self.assertEqual(self.said, [])

    def test_a_folder_without_a_theme_toml_is_passed_over_without_a_word(self):
        self.theme('beads', None)           # a PC's own picture for one of the project's themes is kept here too
        (self.folder / 'beads' / 'deck_wallpaper.py').write_text('')
        (self.folder / 'notes.txt').write_text('')
        self.assertEqual(own.found(self.folder, self.said.append), ())
        self.assertEqual(self.said, [])

    def test_a_wrong_theme_is_said_and_passed_over(self):
        self.theme('amber')
        self.theme('broken', 'key = "red"\n')
        self.assertEqual([theme.name for theme in own.found(self.folder, self.said.append)], ['amber'])
        self.assertEqual(len(self.said), 1)
        self.assertIn('broken', self.said[0])

    def test_no_folder_is_no_themes(self):
        self.assertEqual(own.found(self.folder / 'none', self.said.append), ())

    def test_the_app_takes_only_live_themes_and_a_tool_told_a_folder_takes_every_one(self):
        self.theme('amber', 'key = [0, 200, 255]\n')
        with mock.patch.dict(os.environ, {own.FOLDER: ''}):
            self.assertEqual(own.live(self.folder), ())
        with mock.patch.dict(os.environ, {own.FOLDER: str(self.folder)}):
            self.assertEqual([theme.name for theme in own.live()], ['amber'])
            self.assertEqual(own.root(), self.folder)

    def test_in_a_test_s_own_pc_there_are_none_and_the_deck_s_list_is_the_project_s(self):
        self.assertEqual(theme_menu.THEMES, theme_menu.OURS)


LOOK = '''
from ..looks import make_palette
palette = make_palette([(0.0, (20.0, 0.0, 0.0)), (1.0, (255.0, 80.0, 0.0))])


class Scene:
    palette = staticmethod(palette)

    def render(self, frame, t, dt):
        if frame.show >= 100.0:
            raise RuntimeError('it broke as it played')
        frame.buf[:] = [palette(0.5)] * len(frame.buf)
'''


class SceneTests(Folder):
    # each test's themes have names of their own: a theme's folder stands as a package for as long as the program runs

    def frame(self, scene, show):
        frame = engine.Frame()
        frame.show = show
        scene.render(frame, show, 0.01)
        return frame

    def test_a_live_theme_s_scene_plays_behind_the_engine_s_guard(self):
        self.theme('owna', look=LOOK)
        scenes = {}
        self.assertEqual(own_scene.register(scenes, self.folder, self.said.append), ('owna',))
        self.assertEqual(scenes['owna'].own.key, (237, 28, 36))
        scene = scenes['owna']()
        self.assertIsInstance(scene, engine.Guarded)
        self.assertIsNone(scene.failed)
        frame = self.frame(scene, 1.0)
        self.assertEqual(frame.buf[0], (137.5, 40.0, 0.0))
        self.assertEqual(scene.palette(1.0), (255.0, 80.0, 0.0))
        self.assertEqual(type(scene.scene).__module__, 'orchestratorgb.themes.owna.look')

    def test_a_look_that_breaks_as_it_plays_gives_way_to_the_plain_picture_in_that_frame(self):
        self.theme('ownb', look=LOOK)
        scenes = {}
        own_scene.register(scenes, self.folder, self.said.append)
        scene = scenes['ownb']()
        with mock.patch('builtins.print'):
            frame = self.frame(scene, 100.0)
        self.assertIn('it broke as it played', scene.failed)
        self.assertIsInstance(scene.scene, own_scene.Plain)
        self.assertTrue(engine.lights_sound(frame.buf, engine.STRAND_LEN))
        self.assertGreater(min(max(colour) for colour in frame.buf), 20.0)        # the theme's key colour, never dark

    def test_a_look_that_does_not_load_or_has_no_scene_is_the_plain_picture_from_the_start(self):
        self.theme('ownc', look='this is not Python')
        self.theme('ownd', look='x = 1\n')
        self.theme('owne')                  # no look.py at all
        scenes = {}
        own_scene.register(scenes, self.folder, self.said.append)
        for name in ('ownc', 'ownd', 'owne'):
            with self.subTest(name=name), mock.patch('builtins.print'):
                scene = scenes[name]()
                self.assertIsNotNone(scene.failed)
                frame = self.frame(scene, 5.0)
                self.assertTrue(engine.lights_sound(frame.buf, engine.STRAND_LEN))
                self.assertGreater(min(max(colour) for colour in frame.buf), 20.0)

    def test_a_theme_that_is_not_live_and_a_name_the_engine_has_are_left_out(self):
        self.theme('ownf', 'key = [0, 200, 255]\n', look=LOOK)
        self.theme('owng', look=LOOK)
        scenes = {'owng': object}
        self.assertEqual(own_scene.register(scenes, self.folder, self.said.append), ())
        self.assertIs(scenes['owng'], object)
        self.assertEqual(len(self.said), 1)
        self.assertIn('owng', self.said[0])

    def test_the_wash_of_a_key_s_colour_is_never_dark_and_ends_lighter_than_the_colour(self):
        wash = own_scene.wash_of((0, 70, 190))
        self.assertEqual(wash(0.62), (0.0, 70.0, 190.0))
        self.assertGreater(max(wash(0.0)), 20.0)
        self.assertGreater(min(wash(1.0)), 60.0)


class StageTests(unittest.TestCase):
    def test_every_light_of_the_twelve_fans_is_there_in_the_order_it_is_sent(self):
        lights = stage.fan_lights()
        self.assertEqual(len(lights), engine.STRAND_LEN)
        self.assertEqual([light.i for light in lights], list(range(engine.STRAND_LEN)))
        for light in lights:
            self.assertEqual(len(light.at), 3)
            self.assertIn(light.kind, ('qx', 'lx'))
            self.assertFalse(light.back and light.kind != 'qx')
        self.assertEqual(sum(len(fan) for fan in stage.fans().values()), engine.STRAND_LEN)
        self.assertEqual(len(stage.fans()), 12)


@unittest.skipUnless(os.name == 'posix', 'the theme tool queues its heavy pictures with a POSIX lock')
class ToolTests(Folder):
    def run_tool(self, *words, code=0):
        done = subprocess.run([sys.executable, str(TOOL), *words], capture_output=True, text=True, cwd=ROOT,
                              env={**os.environ, own.FOLDER: str(self.folder)})
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return done.stdout

    def lists(self):
        """The app's lists as a process told this folder loads them."""
        code = ('import json\n'
                'from orchestratorgb.devices.deck import backdrops, deck_press, key_icons, theme_menu, wallpaper\n'
                'from orchestratorgb.pc import display_link\n'
                'from orchestratorgb.themes import anims, rig\n'
                'icon = key_icons.load("amber")\n'
                'print(json.dumps({"themes": theme_menu.THEMES, "press": "theme:amber" in deck_press.KEYS, "screens": backdrops.NAMES,\n'
                '    "glass": wallpaper.THEMES, "saver": display_link.SCENES, "looks": rig.OWN, "scene": "amber" in anims.SCENES,\n'
                '    "key": icon is not None and icon[0], "look": rig._class("amber") is not None, "screen": backdrops.create("amber") is not None}))\n')
        done = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, cwd=ROOT,
                              env={**os.environ, own.FOLDER: str(self.folder)})
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout.strip().splitlines()[-1])

    def test_a_new_theme_is_the_starter_under_its_name_not_live_and_every_list_takes_it(self):
        said = self.run_tool('new', 'amber', '--key', '255,140,0', '--place', '3')
        self.assertIn('not live', said)
        theme = own.read(self.folder / 'amber')
        self.assertEqual((theme.key, theme.place, theme.live), ((255, 140, 0), 3, False))
        self.assertEqual(sorted(path.name for path in (self.folder / 'amber').iterdir()),
                         sorted(path.name for path in STARTER.iterdir() if path.name != '__pycache__'))
        self.assertNotIn('THEME', (self.folder / 'amber' / 'look.py').read_text())
        self.assertIn('amber', self.run_tool('list'))
        got = self.lists()
        self.assertEqual(got['themes'], [[name, list(colour)] for name, colour in theme_menu.OURS]
                         + [['amber', [255, 140, 0]]])
        for name in ('screens', 'glass', 'saver'):
            self.assertEqual(got[name][-1], 'amber', name)
        self.assertEqual(got['looks'], ['amber'])
        self.assertTrue(got['press'] and got['scene'] and got['look'] and got['screen'])
        self.assertEqual(got['key'], 4.0)

    def test_a_key_s_picture_is_drawn_again_when_the_theme_s_artwork_changes(self):
        self.run_tool('new', 'amber', '--key', '255,140,0')
        code = 'from orchestratorgb.devices.deck import deck_icons\nprint(deck_icons.fingerprint("amber"))\n'

        def fingerprint():
            done = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, cwd=ROOT,
                                  env={**os.environ, own.FOLDER: str(self.folder)})
            self.assertEqual(done.returncode, 0, done.stderr)
            return done.stdout.strip()
        first = fingerprint()
        self.assertEqual(fingerprint(), first)
        art = self.folder / 'amber' / 'art'
        art.mkdir()
        (art / 'mark.png').write_bytes(b'one')
        second = fingerprint()
        (art / 'mark.png').write_bytes(b'two')
        self.assertEqual(len({first, second, fingerprint()}), 3)

    def test_the_tool_refuses_a_name_the_project_has_and_a_folder_that_is_there(self):
        self.assertIn('small letters', self.run_tool('new', 'beads', '--key', '255,140,0', code=1) + 'small letters')
        self.run_tool('new', 'amber', '--key', '255,140,0')
        done = subprocess.run([sys.executable, str(TOOL), 'new', 'amber', '--key', '255,140,0'], capture_output=True, text=True,
                              cwd=ROOT, env={**os.environ, own.FOLDER: str(self.folder)})
        self.assertNotEqual(done.returncode, 0)
        self.assertIn('there already', done.stderr)

    def test_the_starter_keeps_every_rule_its_check_holds(self):
        self.run_tool('new', 'amber', '--key', '255,140,0')
        said = self.run_tool('check', 'amber', 'lights', 'key', 'screen', 'glass')
        for part in ('lights', 'key', 'screen', 'glass'):
            self.assertRegex(said, rf'{part}\s+PASS')

    def test_the_check_says_what_a_broken_part_breaks(self):
        self.run_tool('new', 'amber', '--key', '255,140,0')
        look = self.folder / 'amber' / 'look.py'
        text = look.read_text()
        for change, word in (
                (('import math\n', 'import math\nimport random\n'), 'loads `random`'),
                (("r, g, b = palette(0.25 + 0.6 * wave(s, x))\n            k = self.fan_level[i]",
                  "r, g, b = palette(0.25 + 0.6 * wave(s, x))\n            k = self.fan_level[i] * (0.0 if i == 7 else 1.0)"), 'put out'),
                (("            frame.mouse[led] = palette(0.25 + 0.6 * wave(s, x))",
                  "            frame.mouse[led] = palette(0.9 if int(s * 3.0) % 2 else 0.1)"), 'jumps'),
                (("        frame.pad[mm700.LOGO] = logo(s)", "        frame.pad[mm700.LOGO] = palette(0.05)"), 'one voice')):
            with self.subTest(word=word):
                self.assertEqual(text.count(change[0]), 1, change[0])
                look.write_text(text.replace(*change))
                said = self.run_tool('check', 'amber', 'lights', code=1)
                self.assertIn(word, said)
                self.assertRegex(said, r'lights\s+FAIL')
        look.write_text(text.replace("        s = frame.show\n        buf = frame.buf",
                                     "        self.seen = getattr(self, 'seen', 0.0) + 1.0\n        s = frame.show + 0.01 * self.seen\n        buf = frame.buf"))
        said = self.run_tool('check', 'amber', 'lights', code=1)
        self.assertIn('The show time is the only clock', said)


if __name__ == '__main__':
    unittest.main()
