"""The deck's theme page (orchestratorgb/devices/deck/theme_menu.py, theme_page.py, theme_keys.py):
the list of themes and what a name on it needs, the sheets of nine and their arrows, the page
as a value, and through a real Controls (its shortcuts, monitor and screen saver mocked, as
docs/DECK.md asks) the theme key opening it, each key doing what the layout says and no key
of it doing its own job. Then the page on a deck that remembers what it was sent
(engine.Deck against FakeDeck, a bank whose every frame is a plain colour of its own): every
key a picture, a flip rolling in, the theme key following the lights, and what the case
viewer's drawn deck is told. Paging is tried on made-up lists: the project's own is one sheet."""
import base64
import functools
import io
import json
import time
import unittest
import zlib
from unittest.mock import Mock, patch

from PIL import Image, ImageChops, ImageFilter

from orchestratorgb.devices.deck import controls as controlsmod, deck_icons, deck_press, deck_view, gauges, key_icons
from orchestratorgb.devices.deck import numpad, shortcuts, theme_keys, theme_menu, theme_page, warp_menu
from orchestratorgb.devices.deck.controls import Controls
from orchestratorgb.devices.deck.deck_icons import HZ, IconBank
from orchestratorgb.devices.deck.theme_page import Picker
from orchestratorgb.engine import engine
from orchestratorgb.engine.state import State
from orchestratorgb.engine.telemetry import Telemetry
from orchestratorgb.themes import anims
from tests.sample import LAUNCHERS

PREV, BACK, NEXT, KEY = theme_menu.PREV, theme_menu.BACK, theme_menu.NEXT, theme_menu.KEY
FRAMES = 40


def made_up(count):
    """A list of `count` themes nobody wrote: two letters each, a colour of its own."""
    return tuple((f'{chr(97 + n // 26)}{chr(97 + n % 26)}', (10 + n, 200 - n, 5 * n % 256)) for n in range(count))


def setUpModule():
    # every Controls starts the gauges' warm-up, which these tests never look at
    patcher = patch.object(controlsmod, 'Dashboard', functools.partial(gauges.Dashboard, warm=False))
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


def controls(state=None, telemetry=None):
    ctl = Controls(state or State(None), telemetry or Mock(), launchers=LAUNCHERS)
    ctl.shortcuts = Mock()                  # key 3, 4 or 5 would open a real app,
    ctl.monitor = Mock(on=True)             # key 6 would black out the monitor,
    ctl.screensaver = Mock(on=False)        # key 7 would start the screen saver
    return ctl


class ListTests(unittest.TestCase):
    def test_every_theme_on_the_page_can_be_chosen_from_every_remote(self):
        self.assertEqual(len(set(theme_menu.NAMES)), len(theme_menu.NAMES), 'A theme is on the page once')
        for name, rgb in theme_menu.THEMES:
            with self.subTest(theme=name):
                self.assertIn(name, anims.SCENES, 'The engine has a scene of that name: its key would choose nothing')
                self.assertTrue(theme_menu.NAME.fullmatch(name), 'Two to twelve small letters: what a press may name')
                self.assertIn(f'theme:{name}', deck_press.KEYS)
                self.assertNotIn(name, deck_press.PAGE, 'theme:<name> and themes:<word> must never be taken for each other')
                self.assertEqual(len(rgb), 3)
                self.assertTrue(all(type(c) is int and 0 <= c <= 255 for c in rgb) and max(rgb) >= 128, 'A colour to see')
        self.assertEqual(key_icons.THEMES, theme_menu.NAMES, 'The pictures made ready are the list\'s')

    def test_the_layout_is_three_keys_over_nine_and_the_theme_key_is_no_other_key(self):
        self.assertEqual((PREV, BACK, NEXT), (0, 1, 2))
        self.assertEqual(theme_menu.SLOTS, tuple(range(3, 12)))
        taken = set(shortcuts.KEYS) | {controlsmod.MONITOR_KEY, controlsmod.SCREEN_KEY, controlsmod.WARP_KEY,
                                       controlsmod.PAD_KEY, controlsmod.TALK_KEY}
        self.assertNotIn(KEY, taken)
        empty = controlsmod.EMPTY_KEYS
        self.assertEqual(set(range(12)) - taken - {KEY}, set(empty), 'The keys with no picture and no job')
        self.assertEqual(set(empty), {9, 10, 11}, 'The bottom row')
        self.assertEqual(empty, {key: key - 3 for key in empty}, 'Each shows the colour of the key above it,')
        self.assertLessEqual(set(empty.values()), set(anims.DECK_KEYS), 'which is a key a scene colours,')
        self.assertFalse(set(empty) & set(anims.DECK_KEYS), 'as it does not colour an empty one itself')
        self.assertIn(numpad.BACK, empty, 'Nothing of the main page is under the other pages\' Back')

    def test_nine_themes_a_sheet_in_the_lists_order(self):
        for count, sheets in ((0, 1), (1, 1), (9, 1), (10, 2), (18, 2), (19, 3), (40, 5)):
            themes = made_up(count)
            self.assertEqual(theme_menu.sheets(themes), sheets, count)
            shown = [theme for sheet in range(sheets) for theme in theme_menu.on(sheet, themes).values()]
            self.assertEqual(tuple(shown), themes, 'Every theme once, in order')
            for sheet in range(sheets):
                self.assertEqual(list(theme_menu.on(sheet, themes)), list(theme_menu.SLOTS[:len(theme_menu.on(sheet, themes))]))
                self.assertEqual(theme_menu.arrows(sheet, themes), (sheet > 0, sheet < sheets - 1))
            self.assertEqual(theme_menu.on(sheets, themes), {})
        themes = made_up(21)
        self.assertEqual([theme_menu.sheet_of(name, themes) for name in ('aa', 'ai', 'aj', 'as', 'au', 'nobody')], [0, 0, 1, 2, 2, 0])
        self.assertEqual(theme_menu.arrows(0), (False, False), 'The project\'s own list is one sheet: no arrow')
        self.assertEqual(theme_menu.color('aj', themes), themes[9][1])
        self.assertIsNone(theme_menu.color('cycle'))


class PickerTests(unittest.TestCase):
    def test_it_opens_on_the_sheet_the_lights_theme_is_on(self):
        themes = made_up(21)
        self.assertEqual(Picker().page, False)
        for scene, sheet in (('aa', 0), ('ak', 1), ('au', 2), ('cycle', 0)):
            picker = Picker().opened(scene, 5.0, themes)
            self.assertEqual((picker.page, picker.sheet, picker.since), (True, sheet, 5.0))

    def test_each_key_does_what_the_layout_says_and_only_back_closes(self):
        themes = made_up(21)
        picker = Picker().opened('aa', 0.0, themes)
        same, chosen = picker.press(PREV, 1.0, themes)
        self.assertIs(same, picker, 'No sheet before the first')
        picker, chosen = picker.press(NEXT, 1.0, themes)
        self.assertEqual((picker.sheet, chosen, dict(picker.pressed)), (1, None, {NEXT: 1.0}))
        picker, chosen = picker.press(4, 2.0, themes)
        self.assertEqual((picker.page, picker.sheet, chosen), (True, 1, 'ak'))      # the second of the second nine
        self.assertEqual(dict(picker.pressed)[4], 2.0)
        picker, _ = picker.press(NEXT, 3.0, themes)
        last, chosen = picker.press(NEXT, 4.0, themes)
        self.assertIs(last, picker, 'No sheet after the last')
        self.assertEqual(picker.press(5, 4.0, themes), (picker.squeezed(5, 4.0), 'au'))
        same, chosen = picker.press(6, 4.0, themes)                                 # the last sheet holds three
        self.assertEqual((same, chosen), (picker, None))
        picker, _ = picker.press(PREV, 5.0, themes)
        self.assertEqual(picker.sheet, 1)
        closed, chosen = picker.press(BACK, 6.0, themes)
        self.assertEqual((closed, chosen), (Picker(), None))
        self.assertTrue(picker.page)                                                # a value is never changed, only replaced

    def test_the_key_that_opened_the_page_pressed_again_chooses_nothing_and_no_other_key_waits(self):
        themes = made_up(12)
        under = themes[theme_menu.SLOTS.index(KEY)][0]                              # the theme standing where the theme key is
        picker = Picker().opened('aa', 10.0, themes)
        step = theme_menu.GUARD_S * 0.8
        now, held = 10.0, picker
        for _ in range(4):                          # pressed again and again: each press held back starts the wait anew
            now += step
            held, chosen = held.press(KEY, now, themes)
            self.assertEqual((chosen, held.page, held.since, dict(held.pressed)), (None, True, now, {}))
        self.assertEqual(held.press(KEY, now + theme_menu.GUARD_S + 0.01, themes)[1], under)    # a press of its own
        early = 10.0 + theme_menu.GUARD_S / 10
        self.assertEqual(picker.press(3, early, themes), (picker.squeezed(3, early), 'aa'))     # any other theme: at once
        self.assertEqual(picker.press(11, early, themes)[1], 'ai')
        self.assertEqual(picker.press(NEXT, early, themes)[0].sheet, 1)
        self.assertEqual(picker.press(BACK, early, themes)[0], Picker())

    def test_only_the_presses_whose_squeeze_still_shows_are_kept(self):
        picker = Picker().opened('ember', 0.0)
        for n, key in enumerate((3, 4, 5, 3, 4)):
            picker, _ = picker.press(key, 1.0 + n)
        self.assertEqual(dict(picker.pressed), {4: 5.0})
        self.assertEqual(picker.key_of('firefly'), 5)
        self.assertIsNone(Picker().key_of('firefly'), 'No key while the page is shut')


class ControlsTests(unittest.TestCase):
    def setUp(self):
        self.now = [100.0]
        for patcher in (patch.object(time, 'monotonic', lambda: self.now[0]), patch('builtins.print')):
            self.said = patcher.start()
            self.addCleanup(patcher.stop)
        self.state = State(None)
        self.state.controls({'scene': 'beads'})
        self.ctl = controls(self.state)

    def key(self, k, wait=1.0):
        self.now[0] += wait
        self.ctl.on_event(('key', k, True))
        self.ctl.on_event(('key', k, False))

    def lines(self):
        return [call.args[0] for call in self.said.call_args_list]

    def test_the_theme_key_opens_the_page_a_theme_is_chosen_and_the_page_stays_until_back(self):
        self.assertFalse(self.ctl.picker.page)                          # the main page after a start
        self.key(KEY)
        self.assertTrue(self.ctl.picker.page)
        self.assertIn(KEY, self.ctl.pressed)                            # the theme key's own squeeze
        where = {name: key for key, (name, _) in theme_menu.on(0).items()}
        self.key(where['firefly'])
        self.assertEqual((self.state.snapshot()['scene'], self.ctl.picker.page), ('firefly', True))
        self.key(where['firefly'])                                      # the chosen one again: nothing new, nothing said
        self.key(where['ember'])
        self.assertEqual((self.state.snapshot()['scene'], self.ctl.picker.page), ('ember', True))
        self.key(BACK)
        self.assertEqual((self.state.snapshot()['scene'], self.ctl.picker.page), ('ember', False))
        self.assertEqual(self.lines(), ['deck: theme -> firefly', 'deck: theme -> ember'])

    def test_on_the_page_no_key_does_its_own_job(self):
        self.key(KEY)
        for k in (0, 2, 6, 7, 8, 9, 10, 11):                            # the arrows that lead nowhere and the empty places
            self.key(k)
        self.assertEqual(self.state.snapshot()['scene'], 'beads')
        self.assertTrue(self.ctl.picker.page)
        self.assertFalse(self.ctl.warp.page or self.ctl.pad.page or self.ctl.talk.page or self.ctl.wall.page)
        self.ctl.shortcuts.press.assert_not_called()                    # 3, 4 and 5 are themes here
        self.ctl.monitor.press.assert_not_called()
        self.ctl.screensaver.press.assert_not_called()
        self.assertEqual(set(self.ctl.pressed), {KEY})                  # their squeeze belongs to the page
        self.key(BACK)
        self.key(4)                                                     # the main page again: the terminal key
        self.ctl.shortcuts.press.assert_called_once_with(4)

    def test_the_theme_key_pressed_again_and_again_chooses_nothing(self):
        self.ctl.themes = made_up(9)                                    # a full sheet: a theme stands where the theme key is
        with patch.object(self.state, 'controls') as chosen:
            self.key(KEY)
            for _ in range(5):
                self.key(KEY, wait=theme_menu.GUARD_S * 0.8)
            chosen.assert_not_called()
            self.key(KEY, wait=theme_menu.GUARD_S + 0.01)               # after a pause: a press of its own
            chosen.assert_called_once_with({'scene': self.ctl.themes[theme_menu.SLOTS.index(KEY)][0]})

    def test_a_tap_on_a_theme_right_after_the_theme_key_chooses_it(self):
        self.key(KEY)
        self.key(3, wait=0.05)
        self.assertEqual(self.state.snapshot()['scene'], 'ember')

    def test_back_pressed_again_and_again_is_not_the_key_under_it_and_no_other_key_waits(self):
        """Back is where the dictation key is on the main page: Back pressed twice, or three times, starts no
        dictation. The line here is a stand-in: no service and no microphone is anywhere near it."""
        self.ctl.line = Mock(wired=True)
        self.assertEqual(BACK, controlsmod.TALK_KEY)
        self.key(KEY)
        self.key(BACK)
        for _ in range(5):                                              # each press held back starts the wait again
            self.key(BACK, wait=theme_menu.GUARD_S * 0.8)
        self.ctl.line.begin.assert_not_called()
        self.assertFalse(self.ctl.talk.page or self.ctl.picker.page)
        self.key(BACK, wait=theme_menu.GUARD_S + 0.01)                  # after a pause: the dictation key's own press
        self.ctl.line.begin.assert_called_once_with()
        self.ctl.talk = type(self.ctl.talk)()                           # that page shut again, as its Back leaves it
        self.key(KEY, wait=5.0)
        self.key(BACK)
        self.key(controlsmod.WARP_KEY, wait=0.05)                       # any other key of the main page: at once
        self.assertTrue(self.ctl.warp.page)

    def test_the_arrows_turn_the_sheet_and_a_theme_is_the_one_its_sheet_shows(self):
        self.ctl.themes = themes = made_up(21)
        with patch.object(self.state, 'controls') as chosen:
            self.key(KEY)
            self.key(NEXT)
            self.key(NEXT)
            self.key(NEXT)                                              # no fourth sheet
            self.assertEqual(self.ctl.picker.sheet, 2)
            self.key(3)
            chosen.assert_called_once_with({'scene': themes[18][0]})
            self.key(6)                                                 # no theme stands there
            self.assertEqual(chosen.call_count, 1)
            self.key(PREV)
            self.key(11)
            chosen.assert_called_with({'scene': themes[17][0]})

    def test_a_theme_listed_before_the_engine_has_its_scene_chooses_nothing_and_is_said(self):
        self.ctl.themes = made_up(3)
        self.key(KEY)
        self.key(3)
        self.assertEqual(self.state.snapshot()['scene'], 'beads')
        self.assertTrue(self.ctl.picker.page)
        self.assertEqual(self.lines(), ['deck: theme aa is on the theme page and the engine has no scene of that name'])

    def test_the_dials_work_on_the_page_and_tornado_mode_is_not_armed_from_it(self):
        self.state.controls({'brightness_percent': 60})
        self.key(KEY)
        self.ctl.on_event(('rotate', 0, 5))
        self.ctl.on_event(('rotate', 1, -5))
        self.assertEqual((self.state.snapshot()['brightness_percent'], self.state.snapshot()['fan_percent']), (70, 40))
        self.ctl.on_event(('enc', 0, True))
        self.ctl.on_event(('enc', 1, True))
        self.assertEqual(self.ctl.storm.stage, 'off')
        self.assertTrue(self.ctl.picker.page)

    def test_it_opens_on_the_chosen_themes_sheet_and_nothing_is_kept_but_in_memory(self):
        self.ctl.themes = themes = made_up(21)
        self.state.data['scene'] = themes[12][0]                        # as if the engine had that scene and showed it
        self.key(KEY)
        self.assertEqual(self.ctl.picker.sheet, 1)
        self.state.data['scene'] = 'beads'
        self.assertNotIn('picker', json.dumps(self.state.snapshot()))
        self.assertNotIn('sheet', json.dumps(self.state.snapshot()))

    def test_the_key_colour_under_the_theme_keys_picture(self):
        keys = [(1, 1, 1)] * 12
        controlsmod.paint_theme_key(keys, 'firefly', 0.0)
        self.assertEqual(keys[KEY], tuple(float(c) for c in theme_menu.color('firefly')))      # the top of its breath
        self.assertEqual([k for k, rgb in enumerate(keys) if rgb != (1, 1, 1)], [KEY], 'No other key is painted')
        controlsmod.paint_theme_key(keys, 'cycle', 0.0)                 # a scene the page does not offer: the first, dim
        self.assertEqual(keys[KEY], tuple(c * controlsmod.THEME_KEY_IDLE for c in theme_menu.THEMES[0][1]))
        controlsmod.paint_theme_key(keys, 'cycle', 0.0, ())
        self.assertEqual(keys[KEY], tuple(c * controlsmod.THEME_KEY_IDLE for c in theme_menu.THEMES[0][1]))

    def test_the_empty_keys_show_what_the_scene_painted_for_the_keys_above_them(self):
        keys = [(float(k), 2.0 * k, 3.0 * k) for k in range(12)]       # as a scene left them: each key its own colour
        before = list(keys)
        controlsmod.paint_empty_keys(keys)
        self.assertEqual(keys[9:], before[6:9])
        self.assertEqual(keys[:9], before[:9], 'No other key is painted')
        controlsmod.paint_theme_key(keys, 'ember', 0.0)                 # the theme key's own colour goes over it after,
        self.assertEqual(keys[9], before[6])                            # and the empty key under it keeps the scene's

    def test_the_screen_saver_key_wears_beads_for_a_theme_that_brings_no_picture_for_it(self):
        self.assertEqual(controlsmod.screen_icon('ember'), 'screen_ember')
        self.assertEqual(controlsmod.screen_icon('cycle'), 'screen_beads')
        bank = IconBank(start=False)
        self.assertEqual(controlsmod.screen_icon('ember', bank.missing), 'screen_ember')       # not looked for yet: its own
        bank.looked.add('screen_ember')
        self.assertEqual(controlsmod.screen_icon('ember', bank.missing), 'screen_beads')       # looked for, and none
        bank.frames['screen_ember'] = [b'']
        self.assertEqual(controlsmod.screen_icon('ember', bank.missing), 'screen_ember')


# -- the page on a deck ------------------------------------------------------------------

def icon(name, i):
    """The fake bank's frame i of an icon: a colour naming both."""
    n = sum(ord(ch) * (k + 3) for k, ch in enumerate(name))
    return 40 + n * 37 % 180, 40 + n * 59 % 180, 3 * i


def bank(names):
    icons = IconBank(start=False)
    icons.frames = {name: [zlib.compress(Image.new('RGB', (160, 160), icon(name, i)).tobytes()) for i in range(FRAMES)]
                    for name in names}
    icons.looked = set(names)
    icons.ready.set()
    return icons


def middle(jpeg):
    return Image.open(io.BytesIO(jpeg)).convert('RGB').getpixel((80, 80))


def near(a, b, by=4):
    return max(abs(x - y) for x, y in zip(a, b)) <= by


class FakeDeck:
    """deck.Deck as engine.Deck uses it: what each key was last sent, and each pass's writes."""

    def __init__(self):
        self.colours, self.shown, self.sent = {}, {}, []

    def events(self, timeout):
        time.sleep(timeout)
        return ()

    def key_color(self, k, r, g, b, force=False):
        if not force and self.colours.get(k) == (r, g, b):
            return False
        self.colours[k] = (r, g, b)
        self.shown.pop(k, None)
        self.sent.append(('color', k))
        return True

    def key_jpeg(self, k, jpeg):
        self.shown[k] = jpeg
        self.colours.pop(k, None)
        self.sent.append(('picture', k))

    def __getattr__(self, name):                # ping, brightness, firmware, close, ...
        return Mock()


class DeckTests(unittest.TestCase):
    KEYS = [(40, 80, 120)] * 12
    THEMES = made_up(21)
    DRAWN = tuple(name for name, _ in THEMES if name != 'ab')           # ab brings no picture of its own

    def setUp(self):
        self.now = [5000.0]
        for patcher in (patch.object(time, 'monotonic', lambda: self.now[0]),
                        patch.dict(key_icons.POSTER_S, {}, clear=True), patch('builtins.print')):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.state = State(None)
        self.state.controls({'scene': 'beads'})
        self.ctl = controls(self.state, Telemetry())
        self.ctl.themes = self.THEMES
        self.scene = 'aa'                       # what the lights are on, as the frame thread hands it to the deck
        self.fake = FakeDeck()
        self.view = deck_view.DeckView()
        icons = bank(self.DRAWN + key_icons.NAMES + key_icons.SCREENS + (key_icons.MONITOR,))
        with patch.object(engine.deckmod, 'Deck', return_value=self.fake):
            self.deck = engine.Deck(self.ctl, icons, None, self.view)
        self.addCleanup(self.deck.close, restore=False)

    def send(self, t=0.5 / HZ, wait=0.0):
        """One pass: (the keys sent a picture, the keys sent a colour)."""
        self.now[0] += wait
        self.fake.sent = []
        self.deck.send((self.KEYS, 1.0, self.state.view(), self.scene, t))
        return (sorted(k for kind, k in self.fake.sent if kind == 'picture'),
                sorted(k for kind, k in self.fake.sent if kind == 'color'))

    def settle(self, **kw):
        """Passes until a flip has rolled in and every wake-up is over; then the answer once it has stood."""
        for _ in range(6):
            self.send(**kw)
        self.now[0] += max(deck_view.STAND_S, deck_icons.IGNITE_S, deck_icons.SLEEP_S) + 0.1
        for _ in range(6):
            self.send(**kw)
        return self.view.answer()

    def press(self, *keys):
        for key in keys:
            self.now[0] += 1.0
            self.ctl.on_event(('key', key, True))
            self.ctl.on_event(('key', key, False))

    def look(self, key, name, asleep):
        frame = Image.new('RGB', (160, 160), icon(name, int(0.5) % FRAMES))
        want = (deck_icons._asleep(frame) if asleep else frame).getpixel((80, 80))
        self.assertTrue(near(middle(self.fake.shown[key]), want), (key, name, asleep, middle(self.fake.shown[key]), want))

    def test_the_theme_key_shows_the_lights_theme_and_the_keys_beside_it_are_colours(self):
        self.settle()
        self.look(KEY, 'aa', False)
        self.assertEqual(self.ctl.main_shown, True)
        for key in controlsmod.EMPTY_KEYS:
            self.assertIn(key, self.fake.colours)
        self.scene = 'ad'                                               # another theme, by any remote
        self.settle()
        self.look(KEY, 'ad', False)
        self.scene = 'cycle'                                            # a scene the page does not offer: the last, asleep
        self.settle()
        self.look(KEY, 'ad', True)
        self.scene = 'ab'                                               # a theme with no picture: the key keeps its colour
        self.settle()
        self.assertNotIn(KEY, self.fake.shown)
        self.assertIn(KEY, self.fake.colours)

    def test_the_page_rolls_in_three_keys_a_pass_and_every_key_is_a_picture(self):
        self.settle()
        self.press(KEY)
        passes = [self.send() for _ in range(5)]
        self.assertEqual([sent for sent, _ in passes], [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11], []])
        self.assertEqual([colours for _, colours in passes], [[]] * 5, 'No key of the page shows a colour')
        self.assertEqual(self.fake.colours, {})
        self.settle()
        self.look(3, 'aa', False)                                       # the lights' theme plays, the others sleep
        for key, name in ((5, 'ac'), (6, 'ad'), (11, 'ai')):
            self.look(key, name, True)
        plain = theme_keys.plain('ab', self.THEMES[1][1], False)        # and one that brings no picture is its name and colour
        self.assertTrue(near(middle(self.fake.shown[4]), plain.getpixel((80, 80)), 12))
        back, later, empty = (middle(self.fake.shown[k]) for k in (BACK, NEXT, PREV))
        self.assertTrue(near(empty, theme_keys.empty().getpixel((80, 80))), 'No sheet before the first: a dark key')
        self.assertTrue(near(back, theme_keys.back().getpixel((80, 80)), 12))
        self.assertTrue(near(later, theme_keys.later().getpixel((80, 80)), 12))

    def test_choosing_wakes_one_key_and_puts_the_other_to_sleep_and_resends_no_other(self):
        self.settle()
        self.press(KEY)
        self.settle()
        self.scene = 'ad'                                               # its key was pressed; the frame thread follows
        self.fake.sent = []
        sent = set()
        for _ in range(8):
            sent.update(self.send(wait=0.05)[0])
        self.assertEqual(sent, {3, 6})
        self.settle()
        self.look(3, 'aa', True)
        self.look(6, 'ad', False)

    def test_another_sheet_rolls_in_and_back_brings_the_main_page(self):
        self.settle()
        self.press(KEY)
        self.settle()
        self.press(NEXT)
        self.now[0] += deck_icons.PRESS_S                               # the arrow's squeeze over: it is sent once
        passes = [self.send()[0] for _ in range(5)]
        self.assertEqual(passes, [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11], []])
        self.settle()
        self.look(3, 'aj', True)                                        # the tenth theme, asleep: the lights are on the first
        self.assertTrue(near(middle(self.fake.shown[PREV]), theme_keys.earlier().getpixel((80, 80)), 12))
        self.press(NEXT)
        self.settle()
        self.look(5, 'au', True)
        for key in (6, 11, NEXT):                                       # three themes on the last sheet, and no sheet after it
            self.assertTrue(near(middle(self.fake.shown[key]), theme_keys.empty().getpixel((80, 80))), key)
        self.press(BACK)
        self.assertFalse(self.ctl.picker.page)
        sent, colours = self.send()
        self.assertEqual(sent, [0, 2, 3])                               # the main page, three a pass
        self.assertEqual(colours, [1, 9, 10, 11])                       # and its keys with no picture, their colours at once
        self.settle()
        self.look(KEY, 'aa', False)

    def test_a_key_whose_picture_plays_keeps_no_other_key_waiting_for_its_first(self):
        """The main page rolling in while five of its keys play (the monitor's, the three app
        keys and the theme key have a new picture every pass): every key has its first picture
        before any has a second, so the page is in after three passes of three, and what played
        meanwhile and found no room goes on the pass after."""
        self.settle()
        self.press(KEY)
        self.settle()
        self.press(BACK)
        self.ctl.main_shown = False                                     # as after a page whose closing makes the main page's keys wait
        passes = [self.send(t=(10 * n + 0.5) / HZ)[0] for n in range(3)]        # each pass ten frames of every loop on
        self.assertEqual(passes[:2], [[0, 2, 3], [4, 5, 6]])
        self.assertEqual(passes[2], [2, 7, 8], 'The last two firsts, and the room left for the lowest key that played on')
        self.assertFalse(self.deck.rolling)
        self.assertTrue(self.ctl.main_shown, 'The main page is on the keys: they may act')
        rest = self.send(t=20.5 / HZ)[0]                                # no loop has moved on: only what waited goes
        self.assertEqual(rest, [3, 4, 5, 6])
        for key in (2, 3, 4, 5, 6):                                     # each its newest: frame 20 of its loop
            self.assertTrue(abs(middle(self.fake.shown[key])[2] - 3 * 20) <= 4, (key, middle(self.fake.shown[key])))
        self.assertEqual(self.send(t=20.5 / HZ)[0], [])

    def test_the_drawn_deck_is_told_the_page_its_names_and_a_still_for_every_key(self):
        self.settle()
        main = self.view.answer()
        self.assertEqual((main['page'], main['names'][KEY]), ('main', 'themes:open'))
        self.press(KEY)
        answer = self.settle()
        self.assertEqual(answer['page'], 'themes')
        self.assertEqual(self.view.summary()['page'], 'themes')
        self.assertTrue(all(answer['keys']), 'Every key of the page has a still')
        self.assertEqual(answer['names'], [None, 'themes:back', 'themes:next'] + [None] * 9,
                         'Made-up themes no press may name have no name; Back and the arrow that leads somewhere do')
        self.press(NEXT)
        self.assertEqual(self.settle()['names'][:3], ['themes:prev', 'themes:back', 'themes:next'])
        self.ctl.themes = theme_menu.THEMES                             # the project's own: each theme by its name
        self.press(BACK, KEY)
        answer = self.settle()
        self.assertEqual(answer['names'], list(controlsmod.remote_names('themes')))
        self.assertEqual(answer['names'][3:6], [f'theme:{name}' for name in theme_menu.NAMES[:3]])
        still = Image.open(io.BytesIO(base64.b64decode(answer['keys'][BACK])))
        self.assertEqual(still.size, (deck_view.STILL_PX, deck_view.STILL_PX))

    def test_a_press_alone_changes_nothing_the_drawn_deck_is_told(self):
        self.settle()
        self.press(KEY)
        self.settle()
        before = json.dumps(self.view.answer())
        self.press(3, 9, PREV)                                          # the chosen theme again, an empty place, no arrow
        for i in range(40):
            self.send(t=i / HZ, wait=0.02)
        self.assertEqual(json.dumps(self.view.answer()), before)
        self.assertNotIn('press', before.lower())


class PictureTests(unittest.TestCase):
    def test_the_plain_pictures_are_key_sized_and_tell_each_other_apart(self):
        pictures = {'back': theme_keys.back(), 'earlier': theme_keys.earlier(), 'later': theme_keys.later(),
                    'empty': theme_keys.empty(), 'plain': theme_keys.plain('ember', (255, 64, 0), False),
                    'chosen': theme_keys.plain('ember', (255, 64, 0), True),
                    'long': theme_keys.plain('abcdefghijkl', (20, 200, 255), False)}
        for name, img in pictures.items():
            self.assertEqual((img.size, img.mode), ((160, 160), 'RGB'), name)
        self.assertEqual(len({img.tobytes() for img in pictures.values()}), len(pictures))
        flipped = pictures['earlier'].transpose(Image.FLIP_LEFT_RIGHT)
        apart = ImageChops.difference(flipped, pictures['later']).convert('L')
        self.assertLess(apart.filter(ImageFilter.BoxBlur(2)).getextrema()[1], 24, 'The two arrows mirror each other')
        self.assertGreater(ImageChops.difference(pictures['earlier'], pictures['later']).convert('L').getextrema()[1], 128)
        self.assertIsNone(pictures['empty'].point(lambda v: 255 if v > 24 else 0).getbbox(), 'An empty key is dark')
        lit = pictures['long'].crop((0, 120, 160, 160)).convert('L').point(lambda v: 255 if v > 96 else 0).getbbox()
        self.assertTrue(lit and lit[0] >= 8 and lit[2] <= 152, 'The longest name a theme may have fits the key')
        a, b = theme_keys.later(), theme_keys.later()
        a.putpixel((0, 0), (255, 0, 0))
        self.assertNotEqual(a.tobytes(), b.tobytes(), 'Each call hands out a picture of the caller\'s own')


if __name__ == '__main__':
    unittest.main()
