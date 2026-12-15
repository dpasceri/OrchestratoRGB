"""A PC's own themes (orchestratorgb/themes/own.py): a whole theme kept in the PC's own
folder is found by its theme.toml, stands on the deck's list in its place once it is live,
plays behind the engine's guard, and a faulty one gives way to a plain picture instead of
stopping the app or leaving a light dark. The keys of the deck that wear a theme with no
file of the theme's (the number pad's, the dictation's, the screen saver's, the Time Warp
page's theme key) wear such a theme's two colours, never another theme's. And the starter a
new one is made from (tools/theme_starter/, tools/theme.py new) is a theme that keeps every
rule its check holds (tools/theme.py check)."""
import ast
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from orchestratorgb.devices.deck import pad_keys, theme_menu
from orchestratorgb.engine import engine
from orchestratorgb.themes import anims, own, own_scene, stage
from tests import own_deck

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

    def test_a_theme_s_second_colour_is_the_one_it_names_or_a_lighter_tint_of_its_key(self):
        named = own.read(self.theme('amber', 'key = [0, 70, 190]\naccent = [200, 16, 46]\n'))
        self.assertEqual(own.two(named), ((0, 70, 190), (200, 16, 46)))
        tinted = own.read(self.theme('plum', 'key = [0, 70, 190]\n'))
        self.assertEqual(tinted.accent, tuple(round(c) for c in own_scene.wash_of(tinted.key)(1.0)))    # its wash's lightest
        self.assertTrue(all(a >= k for a, k in zip(tinted.accent, tinted.key)) and tinted.accent != tinted.key)

    def test_what_is_wrong_is_said_in_words(self):
        for name, toml, word in (
                ('Amber', GOOD, 'no name'), ('a', GOOD, 'no name'), ('thirteenchars', GOOD, 'no name'), ('am-ber', GOOD, 'no name'),
                ('beads', GOOD, 'the project has'), ('fade', GOOD, 'the project has'), ('anims', GOOD, 'the project has'),
                ('amber', None, 'cannot be read'), ('amber', 'key = [', 'not TOML'),
                ('amber', 'place = 1\n', '`key`'), ('amber', 'key = [1, 2]\n', '`key`'), ('amber', 'key = [1, 2, 300]\n', '`key`'),
                ('amber', 'key = [1.0, 2, 3]\n', '`key`'), ('amber', 'key = [20, 30, 40]\n', 'too dark'),
                ('amber', 'key = [0, 200, 255]\naccent = [1, 2]\n', '`accent`'), ('amber', 'key = [0, 200, 255]\naccent = "red"\n', '`accent`'),
                ('amber', 'key = [0, 200, 255]\naccent = [20, 30, 40]\n', 'too dark'),
                ('amber', 'key = [0, 200, 255]\nplace = -1\n', '`place`'), ('amber', 'key = [0, 200, 255]\nplace = "1"\n', '`place`'),
                ('amber', 'key = [0, 200, 255]\nlive = 1\n', '`live`'),
                ('amber', 'key = [0, 200, 255]\ninstead_of = 3\n', '`instead_of`'),
                ('amber', 'key = [0, 200, 255]\ninstead_of = "Fire Fly"\n', '`instead_of`')):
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


OURS = (('ember', (255, 64, 0)), ('beads', (138, 34, 224)), ('firefly', (150, 255, 10)))


class CoolerScreenTests(Folder):
    """A live theme of this PC's own may bring pictures for the cooler's round screen, in its own
    folder as the project's themes have them (coolerscreen.theme_picture, theme_loop), and its
    own pick of the frame (cooler_screen.py: rig.screen_picker). The screen, its drawn copy on
    the 3D page and the picker all find them there."""

    def jpeg(self, colour):
        import io
        from PIL import Image
        out = io.BytesIO()
        Image.new('RGB', (480, 480), colour).save(out, 'JPEG', quality=80)
        return out.getvalue()

    def test_its_still_and_its_loop_are_found_in_its_own_folder_and_only_while_it_is_live(self):
        import json
        from orchestratorgb.devices import coolerscreen
        from orchestratorgb.page import screen_sheet
        home = self.theme('amber')
        (home / 'cooler_still.jpg').write_bytes(self.jpeg((200, 90, 0)))
        frames = home / 'cooler_pictures'
        frames.mkdir()
        for n in range(3):
            (frames / f'{n:03d}.jpg').write_bytes(self.jpeg((60 * n, 0, 0)))
        (frames / 'loop.json').write_text(json.dumps({'frames_a_second': 10}))
        with mock.patch.dict(os.environ, {own.FOLDER: str(self.folder)}):
            self.assertEqual(coolerscreen.theme_folder('amber'), home)
            self.assertEqual(coolerscreen.theme_picture('amber'), (home / 'cooler_still.jpg').read_bytes())
            rate, got = coolerscreen.theme_loop('amber')
            self.assertEqual((rate, len(got)), (10, 3))
            self.assertIn('amber', screen_sheet.themes())
            held = screen_sheet.Sheets()                                # what the viewer makes the 3D page's sheets with
            self.assertIn('amber', screen_sheet.themes(held.folder))
            self.assertIn('amber', [theme for theme, *_ in screen_sheet.stamp(held.folder)])
            self.assertEqual(screen_sheet.sheet('amber')['count'], 3)
            self.assertIsNone(coolerscreen.theme_picture('nosuch'))
            self.assertTrue(coolerscreen.theme_loop('ember'))           # the project's own are where they were
        with mock.patch.dict(os.environ, {own.FOLDER: ''}):           # not live, on a PC whose app takes only live ones
            (home / own.FILE).write_text('key = [237, 28, 36]\nplace = 2\nlive = false\n')
            with mock.patch.object(own, 'root', lambda folder=None: self.folder):
                self.assertIsNone(coolerscreen.theme_picture('amber'))
                self.assertNotIn('amber', screen_sheet.themes())

    def test_its_own_pick_of_the_frame_is_taken(self):
        code = ('import json\n'
                'from orchestratorgb.themes import rig\n'
                'print(json.dumps([rig.screen_frame("amber", 10.0, None, 8, 4), rig.screen_frame("other", 10.0, None, 8, 4)]))\n')
        home = self.theme('amber')
        (home / 'cooler_screen.py').write_text('def screen_frame(t, chosen, count, rate):\n    return count - 1\n')
        done = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, cwd=ROOT,
                              env={**os.environ, own.FOLDER: str(self.folder)})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout.strip().splitlines()[-1]), [7, 0])    # its own pick; the plain loop for any other


class PageTests(Folder):
    def page(self):
        return own.on_page(OURS, self.folder, self.said.append)

    def test_a_pc_s_own_themes_stand_after_the_project_s_each_in_its_place(self):
        self.theme('zeta', 'key = [0, 200, 255]\nplace = 1\nlive = true\n')
        self.theme('alpha', 'key = [9, 200, 255]\nplace = 5\nlive = true\n')
        self.assertEqual(self.page(), OURS + (('zeta', (0, 200, 255)), ('alpha', (9, 200, 255))))
        self.assertEqual(own.read(self.folder / 'zeta').instead_of, None)
        self.assertEqual(self.said, [])

    def test_a_theme_that_names_one_of_the_project_s_stands_where_that_one_stood_and_that_one_is_off_the_page(self):
        self.theme('zeta', 'key = [0, 200, 255]\nplace = 1\nlive = true\n')
        self.theme('glow', 'key = [150, 255, 10]\nplace = 8\nlive = true\ninstead_of = "firefly"\n')
        self.assertEqual(self.page(), (OURS[0], OURS[1], ('glow', (150, 255, 10)), ('zeta', (0, 200, 255))))
        self.assertEqual(self.said, [])

    def test_the_named_theme_is_back_on_the_page_when_the_one_in_its_place_is_not_live(self):
        self.theme('glow', 'key = [150, 255, 10]\nlive = false\ninstead_of = "firefly"\n')
        self.assertEqual(self.page(), OURS)
        self.assertEqual(self.said, [])

    def test_a_theme_that_names_what_the_project_has_not_is_said_and_stands_in_its_own_place(self):
        self.theme('glow', 'key = [150, 255, 10]\nlive = true\ninstead_of = "nosuch"\n')
        self.assertEqual(self.page(), OURS + (('glow', (150, 255, 10)),))
        self.assertEqual(len(self.said), 1)
        self.assertIn('nosuch', self.said[0])

    def test_of_two_that_name_the_same_theme_the_first_takes_its_place_and_the_other_is_said(self):
        self.theme('glow', 'key = [150, 255, 10]\nplace = 2\nlive = true\ninstead_of = "firefly"\n')
        self.theme('gleam', 'key = [90, 255, 10]\nplace = 4\nlive = true\ninstead_of = "firefly"\n')
        self.assertEqual(self.page(), (OURS[0], OURS[1], ('glow', (150, 255, 10)), ('gleam', (90, 255, 10))))
        self.assertEqual(len(self.said), 1)
        self.assertIn('gleam', self.said[0])

    def test_a_theme_not_live_yet_keeps_its_place_dark_and_none_is_kept_after_the_last_live_one(self):
        self.theme('bills', 'key = [0, 51, 141]\nplace = 1\nlive = true\n')
        self.theme('rockets', 'key = [206, 17, 65]\nplace = 3\n')             # still being made
        self.theme('yankees', 'key = [0, 80, 225]\nplace = 2\nlive = true\n')
        self.theme('amd', 'key = [237, 28, 36]\nplace = 4\nlive = true\n')
        self.theme('exuvia', 'key = [0, 226, 209]\nplace = 7\n')              # not live, and after the last live one
        page = self.page()
        self.assertEqual(page, OURS + (('bills', (0, 51, 141)), ('yankees', (0, 80, 225)), None, ('amd', (237, 28, 36))))
        self.assertEqual(theme_menu.on(0, page), {3: OURS[0], 4: OURS[1], 5: OURS[2], 6: page[3], 7: page[4], 9: page[6]})
        self.assertEqual((theme_menu.sheets(page), theme_menu.sheet_of('amd', page), theme_menu.color('amd', page)),
                         (1, 0, (237, 28, 36)))
        self.assertIsNone(theme_menu.color('rockets', page))
        self.assertEqual(self.said, [])

    def test_one_of_a_pc_s_own_is_not_a_place_to_take(self):
        self.theme('glow', 'key = [150, 255, 10]\nplace = 2\nlive = true\n')
        self.theme('gleam', 'key = [90, 255, 10]\nplace = 4\nlive = true\ninstead_of = "glow"\n')
        self.assertEqual(self.page(), OURS + (('glow', (150, 255, 10)), ('gleam', (90, 255, 10))))
        self.assertEqual(len(self.said), 1)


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

    def test_the_wash_ends_in_the_second_colour_a_theme_names(self):
        """What shows a theme by a wash (the gauges on the deck's screen, the strip, its plain
        picture) ends in the theme's own second colour, not in its key's made paler: a red's
        paler tint is pink, and a theme that names an orange is not to be shown in pink."""
        red, orange = (237, 28, 36), (242, 101, 34)
        self.assertEqual(own_scene.wash_of(red, orange)(1.0), (242.0, 101.0, 34.0))
        self.assertEqual(own_scene.wash_of(red, orange)(0.62), (237.0, 28.0, 36.0))
        named = own.read(self.theme('amber', 'key = [237, 28, 36]\naccent = [242, 101, 34]\n'))
        self.assertEqual(tuple(own_scene.scene(named).palette(1.0)), (242.0, 101.0, 34.0))     # what anims.scene_palette hands the gauges
        tinted = own.read(self.theme('plum', 'key = [237, 28, 36]\n'))
        self.assertEqual(tuple(round(c) for c in own_scene.scene(tinted).palette(1.0)), tinted.accent)     # none named: the tint, as before


OWN_PAD = '''
from PIL import Image
from ...devices.deck import pad_keys as pad


def sign(label):
    return pad.tinted_sign(label)


def picture(label):
    return Image.new('RGB', (160, 160), (1, 2, 3))
'''
OWN_SCREEN = '''
from PIL import Image
LOOP_S = 2.0


def render(t):
    return Image.new('RGB', (160, 160), (9, 8, 7))
'''


class DeckKeysTests(Folder):
    """Four keys of the deck wear a theme with no file of the theme's. Measured on the pictures the
    deck's own code makes, in a program told the folder as the app is told the PC's (tests/own_deck.py)."""

    def near(self, got, want, by, what):
        self.assertLessEqual(max(abs(g - w) for g, w in zip(got, want)), by, f'{what}: {got}, not {want}')

    def test_the_deck_s_keys_wear_a_theme_s_two_colours_and_never_another_theme_s(self):
        self.theme('amber', 'key = [255, 140, 0]\naccent = [255, 240, 120]\nlive = true\n')
        self.theme('plum', 'key = [150, 40, 200]\nlive = true\n')        # it names no second colour
        got = own_deck.facts(self.folder)
        for name, key, accent in (('amber', (255, 140, 0), (255, 240, 120)), ('plum', (150, 40, 200), own.read(self.folder / 'plum').accent)):
            row = got[name]
            with self.subTest(name=name):
                self.assertEqual(row['two'], [list(key), list(accent)])
                self.assertEqual(row['said'], '')                               # nothing failed, nothing was told
                # the number pad: its key on the main page and every key of its page are the theme's family,
                self.assertEqual((row['pad'], row['pad door'], row['pad page']), (name, ['pad', name, 'door', True], [name]))
                self.assertEqual(row['pad sizes'], [[160, 160]] * len(pad_keys.LABELS))
                self.assertFalse(row['pad failed'])
                self.near(row['pad top'], accent, 12, 'a sign\'s top')        # lit from its second colour down to its key's
                self.near(row['pad foot'], key, 12, 'a sign\'s foot')
                # the dictation: its key, and the bars of its page from their foot to their top,
                self.assertEqual((row['talk'], row['talk door'], row['talk failed']), (name, ['talk', name, True], []))
                self.assertEqual(row['talk foot'], list(key))
                self.near(row['talk top'], accent, 2, 'a bar\'s top')
                self.assertEqual(row['talk key'], list(accent))
                # the screen saver's key: a picture of its own, made from the two colours and lit in them,
                self.assertEqual((row['screen'], row['screen made']), (f'screen_{name}', [list(key), list(accent)]))
                self.assertEqual(row['screen key'], ['icon', f'screen_{name}', False])     # the deck's bank has it and plays it
                most = max(range(3), key=lambda c: key[c])
                self.assertEqual(max(range(3), key=lambda c: row['screen light'][c]), most)
                # and the Time Warp page's theme key: a fan lit in them, not the plain one
                self.assertEqual(max(range(3), key=lambda c: row['warp'][c]), most)
                self.assertGreater(max(row['warp']) - min(row['warp']), 2 * (max(row['warp plain']) - min(row['warp plain'])))
                self.assertEqual(max(range(3), key=lambda c: row['warp door'][c]), most)   # and the Time Warp key while the fans hold the theme
                self.assertGreater(max(row['warp door']) - min(row['warp door']), 2 * (max(row['warp plain']) - min(row['warp plain'])))
        for what in ('pad seven', 'screen light'):                              # and it is not the standing theme's
            self.assertGreater(max(abs(a - b) for a, b in zip(got['amber'][what], got['beads'][what])), 12, what)
        self.assertNotEqual(got['amber']['screen print'], got['plum']['screen print'])     # other colours, drawn again

    def test_a_theme_may_bring_its_own_number_pad_and_screen_saver_key_and_a_failing_one_keeps_its_colours(self):
        key = 'key = [255, 140, 0]\naccent = [255, 240, 120]\nlive = true\n'
        (self.theme('padown', key) / 'pad_keys.py').write_text(OWN_PAD)
        (self.theme('padbad', key) / 'pad_keys.py').write_text('def picture(label):\n    raise RuntimeError("a broken family")\n')
        (self.theme('scrown', key) / 'screensaver_key.py').write_text(OWN_SCREEN)
        (self.theme('scrbad', key) / 'screensaver_key.py').write_text('raise RuntimeError("it does not load")\n')
        (self.theme('scrbroke', key) / 'screensaver_key.py').write_text(
            OWN_SCREEN.replace("return Image.new('RGB', (160, 160), (9, 8, 7))", "raise RuntimeError('a broken key')"))
        got = own_deck.facts(self.folder)
        self.assertEqual((got['padown']['pad'], got['padown']['pad seven'], got['padown']['pad failed']), ('padown', [1, 2, 3], False))
        bad = got['padbad']                     # its family failed: said once, and its pad is the one made from its two colours
        self.assertEqual((bad['pad'], bad['pad failed'], bad['said'].count('RuntimeError: a broken family')), ('padbad', True, 1))
        self.near(bad['pad top'], (255, 240, 120), 12, 'a sign\'s top')
        self.assertEqual(bad['pad sizes'], [[160, 160]] * len(pad_keys.LABELS))
        self.assertEqual((got['scrown']['screen'], got['scrown']['screen made'], got['scrown']['screen light']),
                         ('screen_scrown', None, [9, 8, 7]))
        for name, word in (('scrbad', 'RuntimeError: it does not load'), ('scrbroke', 'RuntimeError: a broken key')):
            row = got[name]                 # its own key does not load, or fails as it draws: said, and the key made
            with self.subTest(name=name):   # from its two colours shows, never the standing theme's
                self.assertEqual((row['screen'], row['screen made'], row['said'].count(word)), (f'screen_{name}', None, 1))
                self.assertEqual(max(range(3), key=lambda c: row['screen light'][c]), 0)       # orange: red the most
                self.assertGreater(max(abs(a - b) for a, b in zip(row['screen light'], got['beads']['screen light'])), 12)

    def test_a_theme_toml_that_is_no_text_is_said_and_passed_over(self):
        (self.theme('amber', None) / own.FILE).write_bytes(b'key = [255, 140, 0]\n\xff\xfe')
        with self.assertRaises(own.Wrong) as raised:
            own.read(self.folder / 'amber')
        self.assertIn('not TOML', str(raised.exception))
        self.assertEqual(own.found(self.folder, self.said.append), ())
        self.assertEqual(len(self.said), 1)

    def test_the_family_made_from_two_colours_has_every_sign_at_the_sizes_every_family_has(self):
        """As tests/test_numpad.py measures each theme's own family."""
        def box(img):
            return img.point(lambda v: 255 if v > 127 else 0).getbbox()
        for label in '147':                                                     # flat-topped, standing on the line
            _, top, _, bottom = box(pad_keys.tinted_sign(label))
            self.assertAlmostEqual(bottom - top, pad_keys.DIGIT_H, delta=2.5, msg=label)
        left, top, right, bottom = box(pad_keys.tinted_sign('door'))
        self.assertGreaterEqual(bottom - top, pad_keys.DOOR_H)
        self.assertLessEqual(bottom - top, pad_keys.DOOR_H * 1.06)
        self.assertGreaterEqual(right - left, pad_keys.DOOR_W[0])
        self.assertLessEqual(right - left, pad_keys.DOOR_W[1])
        self.assertAlmostEqual((top + bottom) / 2, pad_keys.DOOR_Y, delta=1.5)
        self.assertAlmostEqual((left + right) / 2, pad_keys.SIZE / 2, delta=1.5)
        seen = set()
        for label in pad_keys.LABELS:
            img = pad_keys.tinted(label, (255, 140, 0), (255, 240, 120))
            self.assertEqual((img.size, img.mode), ((160, 160), 'RGB'))
            self.assertEqual(img.tobytes(), pad_keys.tinted(label, (255, 140, 0), (255, 240, 120)).tobytes())
            self.assertGreater(max(img.convert('L').tobytes()), 150)            # a bright sign on a dark key
            self.assertLess(sum(img.getpixel((3, 3))), 60)
            seen.add(img.tobytes())
        self.assertEqual(len(seen), len(pad_keys.LABELS))                       # no two signs alike
        with self.assertRaises(KeyError):
            pad_keys.tinted_sign('enter')

    def test_a_scene_that_is_no_theme_still_gets_the_standing_family(self):
        self.assertEqual([pad_keys.style(scene) for scene in ('ember', 'cycle', None)], ['ember', pad_keys.DEFAULT, pad_keys.DEFAULT])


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


def fence_of(path):
    """Every module a file loads, by name (a relative one with its dots), sorted."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            found.add('.' * node.level + (node.module or ''))
    return sorted(found)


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
                '    "old": "theme:firefly" in deck_press.KEYS, "old key": "firefly" in key_icons.THEMES, "old scene": "firefly" in anims.SCENES,\n'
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
        self.assertTrue(got['old'] and got['old key'] and got['old scene'])

    def test_a_theme_in_the_place_of_one_of_the_project_s_is_what_the_deck_offers_there_and_the_old_one_keeps_its_scene(self):
        self.run_tool('new', 'amber', '--key', '255,140,0', '--place', '3')
        toml = self.folder / 'amber' / own.FILE
        toml.write_text(toml.read_text() + 'instead_of = "firefly"\n')
        got = self.lists()
        self.assertEqual(got['themes'], [[name, list(colour)] for name, colour in theme_menu.OURS[:2]] + [['amber', [255, 140, 0]]])
        self.assertTrue(got['press'] and got['scene'] and got['old scene'])
        self.assertFalse(got['old'] or got['old key'])
        self.assertIn('in the place of firefly', self.run_tool('list'))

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
        said = self.run_tool('check', 'amber', 'lights', 'key', 'screen', 'glass', 'pad')
        for part in ('lights', 'key', 'screen', 'glass', 'pad'):
            self.assertRegex(said, rf'{part}\s+PASS')
        self.assertIn('made from the theme\'s two colours', said)              # the starter brings no number pad of its own

    def test_the_tool_plays_the_light_towers_and_holds_them_to_the_rules_where_a_theme_paints_them(self):
        """The towers are lights of the desk like the stand's: what a theme paints on them is in
        what the tool plays (so in its pictures of the points and of the 3D copy, and in its
        strips), and a theme that paints none is told so and is not failed for the engine's wash."""
        self.run_tool('new', 'amber', '--key', '255,140,0')
        code = ('import importlib.util, json\n'
                f'spec = importlib.util.spec_from_file_location("theme_tool", {str(TOOL)!r})\n'
                'tool = importlib.util.module_from_spec(spec)\n'
                'spec.loader.exec_module(tool)\n'
                'own, folder = tool.project()\n'
                'theme = tool.theme_of(own, folder, "amber")\n'
                'look, field = own.load(theme, "look"), own.load(theme, "field")\n'
                'player = tool.Player(look.Scene)\n'
                'a, b = player.at(5.0)["towers"], player.at(5.0 + field.WAVE_S / 2)["towers"]\n'
                'scene = look.Scene()\n'
                'print(json.dumps({"painted": player.towers, "count": len(a), "moves": a != b,\n'
                '                  "its": [list(c) for c in a] == [list(look.palette(0.3 + 0.55 * look.wave(5.0, far))) for far in scene.towers]}))\n')
        done = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, cwd=ROOT,
                              env={**os.environ, own.FOLDER: str(self.folder)})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout), {'painted': True, 'count': 54, 'moves': True, 'its': True})
        self.assertNotIn('render_towers', self.run_tool('check', 'amber', 'lights'))        # painted: nothing to say
        look = self.folder / 'amber' / 'look.py'
        look.write_text(look.read_text().replace('    def render_towers(self, frame, t, dt):', '    def no_towers(self, frame, t, dt):'))
        said = self.run_tool('check', 'amber', 'lights')
        self.assertIn('Scene has no render_towers', said)
        self.assertRegex(said, r'lights\s+PASS')

    def test_the_starter_is_one_thing_on_its_lights_its_glass_and_its_wallpaper(self):
        """What a new theme is drawn over: one function of place and show time, in one file,
        which the lights, the deck's glass and the monitor's wallpaper each ask."""
        self.run_tool('new', 'amber', '--key', '255,140,0')
        home = self.folder / 'amber'
        code = ('import json\n'
                'from orchestratorgb.devices.deck import wallpaper\n'
                'from orchestratorgb.themes.amber import deck_wallpaper, field, look\n'
                'show = 31_536_000.0\n'
                'def glass(at):\n'
                '    return wallpaper.drawn(deck_wallpaper, 5.0, at).tobytes()\n'
                'print(json.dumps({"one": look.wave is field.wave and deck_wallpaper.wave is field.wave and look.along is field.along,\n'
                '                  "shown": wallpaper.takes_show(deck_wallpaper), "same": glass(show + 1.0) == glass(show + 1.0),\n'
                '                  "rides": glass(show + 1.0) != glass(show + 1.0 + field.WAVE_S / 2),\n'
                '                  "wave": [field.wave(show + s, 0.0) for s in (0.0, field.WAVE_S / 4, field.WAVE_S / 2)],\n'
                '                  "along": field.along([field.WAVE_MM * v for v in field.WAVE_WAY])}))\n')
        done = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, cwd=ROOT,
                              env={**os.environ, own.FOLDER: str(self.folder)})
        self.assertEqual(done.returncode, 0, done.stderr)
        said = json.loads(done.stdout)
        self.assertEqual((said['one'], said['shown'], said['same'], said['rides']), (True, True, True, True), said)
        for got, wanted in zip(said['wave'], (0.5, 1.0, 0.5)):         # a round of the show is a round of the wave, a year in
            self.assertAlmostEqual(got, wanted, places=6)
        self.assertAlmostEqual(said['along'], 1.0, places=9)           # one wave length along its way is one
        # the wallpaper's scene takes the same numbers, and its shader asks where each pixel is in the room
        scene, shader = (home / 'screensaver' / '__init__.py').read_text(), (home / 'screensaver' / 'field.frag').read_text()
        self.assertIn('from ..field import WAVE_MM, WAVE_S, WAVE_WAY', scene)
        self.assertIn('kit.room(', scene)
        self.assertIn('frame.turn(WAVE_S)', scene)
        self.assertIn('#include "lib/room.glsl"', shader)
        self.assertIn('roomAt(uv)', shader)
        self.assertEqual(fence_of(home / 'field.py'), ['math'], 'The one file loads nothing but math, so every other can load it')

    def test_what_a_theme_s_screens_show_is_stood_on_the_bare_points_at_each_moment(self):
        """tools/theme.py screens_of, with the card's work made up (a scene cut down to dots, all one
        colour): the monitor's dots on the monitor's glass and the deck's picture on each window of
        the deck's glass, where the table has them; and nothing where it has no screens."""
        self.run_tool('new', 'amber', '--key', '255,140,0')
        code = ('import importlib.util, json, os, sys, types\n'
                'from pathlib import Path\n'
                f'spec = importlib.util.spec_from_file_location("theme_tool", {str(TOOL)!r})\n'
                'tool = importlib.util.module_from_spec(spec)\n'
                'spec.loader.exec_module(tool)\n'
                'own, folder = tool.project()\n'
                'sys.path.insert(0, str(tool.ROOT / "tools"))\n'
                'from orchestratorgb.devices.deck import panel\n'
                'from orchestratorgb.themes import room\n'
                'theme = tool.theme_of(own, folder, "amber")\n'
                'def flat(x0, z0, x1, z1, y):\n'
                '    return [[[x0, y, z0], [x0, y, z1]], [[x1, y, z0], [x1, y, z1]]]\n'
                'def on(box):\n'
                '    return flat(-700 + box[1] / 10, 660 - box[0] / 10, -700 + box[3] / 10, 660 - box[2] / 10, 30.0)\n'
                'boxes = {"screen": list(panel.SCREEN), **{f"key-{k}": list(panel.key_box(k)) for k in range(12)}}\n'
                'table = {"version": 1, "frame": "", "lights": [], "cases": {}, "screens": [\n'
                '    {"pc": "this", "name": "monitor", "shape": "rect", "pixels": [5120, 2160], "grid": [[[-950.0, 500.0, 1200.0], [-950.0, 500.0, 300.0]], [[-950.0, 120.0, 1200.0], [-950.0, 120.0, 300.0]]]},\n'
                '    {"pc": "this", "name": "deck", "shape": "rect", "pixels": [panel.W, panel.H], "grid": on([0, 0, panel.W, panel.H]),\n'
                '     "windows": [{"part": part, "box": box, "grid": on(box)} for part, box in boxes.items()]}]}\n'
                'asked = []\n'
                'def heavy(command, kind=None, wait=None):\n'
                '    asked.append((command[2:4], kind, command[command.index("--at") + 1]))\n'
                '    cols, rows = (int(n) for n in command[command.index("--dots") + 1].split("x"))\n'
                '    moments = len(command[command.index("--at") + 1].split(","))\n'
                '    Path(command[command.index("--out") + 1]).write_bytes(bytes([7, 8, 9]) * (cols * rows * moments))\n'
                '    return types.SimpleNamespace(returncode=0, stdout="", stderr="")\n'
                'tool.heavy = heavy\n'
                'glass, shown = tool.screens_of(theme, own, table, [1.0, 2.5])\n'
                'monitor, deck = room.screens(table)["monitor"], room.screens(table)["deck"]\n'
                'first = glass[1.0]\n'
                'on_monitor = [p for p, c in first if c == (7, 8, 9)]\n'
                'on_deck = [p for p, c in first if c != (7, 8, 9)]\n'
                'none, nothing = tool.screens_of(theme, own, {**table, "screens": []}, [1.0])\n'
                'print(json.dumps({"shown": shown, "asked": asked, "moments": sorted(glass), "monitor": len(on_monitor), "deck": len(on_deck),\n'
                '    "monitor in": all(abs(p[0] + 950) < 1e-6 and 120 <= p[1] <= 500 and 300 <= p[2] <= 1200 for p in on_monitor),\n'
                '    "deck in": all(abs(p[1] - 30) < 1e-6 and -700 <= p[0] <= -572 and 588 <= p[2] <= 660 for p in on_deck),\n'
                '    "none": [none, nothing]}))\n')
        done = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, cwd=ROOT,
                              env={**os.environ, own.FOLDER: str(self.folder)})
        self.assertEqual(done.returncode, 0, done.stderr[-3000:])
        said = json.loads(done.stdout.strip().splitlines()[-1])
        self.assertEqual(said['shown'], ["the monitor's glass", "the deck's glass"])
        self.assertEqual(said['asked'], [[['samples', 'amber'], 'saver', '1.0,2.5']])      # one drawing for every moment, queued as a wallpaper's
        self.assertEqual(said['moments'], [1.0, 2.5])
        self.assertEqual(said['monitor'], 64 * 27)                                         # 900 x 380 mm, cut to its shape
        self.assertEqual(said['deck'], 12 * 6 + 12 * 3 * 3)                                # the screen and each key's window
        self.assertTrue(said['monitor in'] and said['deck in'], said)
        self.assertEqual(said['none'], [{'1.0': []}, []])                                  # a table with no screens: nothing, and no card asked

    def test_the_room_command_keeps_the_map_s_lights_and_screens_as_the_pc_s_table_and_says_when_it_is_old(self):
        """tools/theme.py room, with the map made up (no page is stood up): the table is written
        in the PC's folder of themes with its lights and its screens, the line says both, and
        a table made of another map is said to be older."""
        code = ('import importlib.util, io, json, contextlib, sys, types\n'
                f'spec = importlib.util.spec_from_file_location("theme_tool", {str(TOOL)!r})\n'
                'tool = importlib.util.module_from_spec(spec)\n'
                'spec.loader.exec_module(tool)\n'
                'own, folder = tool.project()\n'
                'from orchestratorgb.themes import room\n'
                'flat = {"grid": [[[0.0, 100.0, 50.0], [0.0, 100.0, -50.0]], [[0.0, 0.0, 50.0], [0.0, 0.0, -50.0]]], "round": False, "pixels": [1920, 1080]}\n'
                'page = {"this": {"keyboard": [[[-600.0, 30.0, 400.0]], []]}, "own": None, "slaves": [],\n'
                '        "screens": {"what": "words", "this": {"monitor": flat}, "second": {"cooler": {**flat, "round": True}}}}\n'
                'tool.heavy = lambda command, kind=None, wait=None: types.SimpleNamespace(returncode=0, stderr="", stdout=json.dumps({room.PAGE: page}))\n'
                'tool.room_print = lambda: "made-up-map-1"\n'
                'said = io.StringIO()\n'
                'with contextlib.redirect_stdout(said):\n'
                '    code = tool.room_table(types.SimpleNamespace(out=None))\n'
                'table = room.read()\n'
                'fresh = tool.room_moved(table)\n'
                'tool.room_print = lambda: "made-up-map-2"\n'
                'print(json.dumps({"code": code, "said": said.getvalue(), "where": str(room.path()), "lights": len(table["lights"]),\n'
                '    "screens": [[s["pc"], s["name"], s["shape"]] for s in table["screens"]], "made": table["made"], "fresh": fresh,\n'
                '    "moved": tool.room_moved(table)}))\n')
        done = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, cwd=ROOT,
                              env={**os.environ, own.FOLDER: str(self.folder)})
        self.assertEqual(done.returncode, 0, done.stderr[-3000:])
        said = json.loads(done.stdout.strip().splitlines()[-1])
        self.assertEqual((said['code'], said['where']), (0, str(self.folder / 'room.json')))
        self.assertTrue((self.folder / 'room.json').is_file())
        self.assertEqual(said['screens'], [['this', 'monitor', 'rect'], ['second', 'cooler', 'round']])
        self.assertEqual(said['made'], {'from': 'made-up-map-1'})
        for words in ('the room,', f'{said["lights"]} lights', "and 2 screens: monitor, second's cooler", 'millimetres'):
            self.assertIn(words, said['said'])
        self.assertIsNone(said['fresh'])                                       # made of the map as it stands: nothing to say
        self.assertIn('python3 tools/theme.py room makes it again', said['moved'])  # the map has changed since: it says so

    def test_the_check_and_the_view_know_the_keys_that_wear_the_theme_s_two_colours(self):
        self.run_tool('new', 'amber', '--key', '255,140,0')
        tint = own.read(self.folder / 'amber').accent                           # the starter's line names what it is without it
        self.assertIn(f'# accent = [{tint[0]}, {tint[1]}, {tint[2]}]', (self.folder / 'amber' / own.FILE).read_text())
        with tempfile.TemporaryDirectory() as out:
            self.run_tool('view', 'amber', 'pad', '--out', out)
            self.assertEqual(sorted(os.listdir(out)), ['keys.png', 'pad-page.png', 'voice-page.png'])
        family = self.folder / 'amber' / 'pad_keys.py'                          # a family of the theme's own is held to the sizes
        good = ('from ...devices.deck import pad_keys as pad\n\n\ndef sign(label):\n    return pad.tinted_sign(label)\n\n\n'
                'def picture(label):\n    return pad.tinted(label, (255, 140, 0), (255, 240, 120))\n')
        family.write_text(good)
        self.assertIn('its own number pad family', self.run_tool('check', 'amber', 'pad'))
        family.write_text(good.replace('return pad.tinted_sign(label)', 'return pad.tinted_sign(label).resize((120, 120)).crop((-20, -20, 140, 140))'))
        said = self.run_tool('check', 'amber', 'pad', code=1)
        self.assertIn('px tall', said)
        self.assertRegex(said, r'pad\s+FAIL')

    def test_the_check_says_what_a_broken_part_breaks(self):
        self.run_tool('new', 'amber', '--key', '255,140,0')
        look = self.folder / 'amber' / 'look.py'
        text = look.read_text()
        for change, word in (
                (('import math\n', 'import math\nimport random\n'), 'loads `random`'),
                (("            buf[i] = (r * k, g * k, b * k)",
                  "            buf[i] = (0.0, 0.0, 0.0) if i == 7 else (r * k, g * k, b * k)"), 'put out'),
                (("            frame.mouse[led] = palette(0.25 + 0.6 * wave(s, self.mouse[led]))",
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
