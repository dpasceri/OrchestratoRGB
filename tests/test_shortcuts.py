import threading
import time
import unittest
import zlib
from unittest.mock import Mock, patch

from PIL import Image

from ledlab import deck_icons, engine, key_icons
from ledlab.controls import Controls
from ledlab import shortcuts as shortcutsmod
from ledlab.shortcuts import Shortcuts, launch_keys, paint_shortcut_keys
from ledlab.state import State
from tests.sample import LAUNCHERS


def launcher(run):
    """A Shortcuts that knows the made-up PC's three keys, as the controls hand them over."""
    made = Shortcuts(run)
    made.launchers = dict(LAUNCHERS)
    return made


class ShortcutTests(unittest.TestCase):
    def tearDown(self):
        # each press launches on a thread of its own that prints as it ends; one still printing
        # as the run ends aborts the interpreter (seen: exit 134, "could not acquire lock for
        # <stdout> at interpreter shutdown", 1 run in 12 at once)
        for thread in threading.enumerate():
            if thread.name.startswith('open-'):
                thread.join(5)

    def test_a_press_starts_the_app_in_its_own_user_unit(self):
        done = threading.Event()
        calls = []

        def run(cmd, **kw):
            calls.append(cmd)
            done.set()
            return Mock(returncode=0)
        launcher(run).press(4, now=10.0)
        self.assertTrue(done.wait(2))
        cmd = calls[0]
        self.assertEqual(cmd[:2], ['systemd-run', '--user'])     # outlives this service
        self.assertIn('ExitType=cgroup', cmd)
        self.assertEqual(cmd[cmd.index('--') + 1:], ['ptyxis', '--new-window'])

    def test_a_double_press_opens_it_once(self):
        shortcuts = launcher(Mock(return_value=Mock(returncode=0)))
        self.assertTrue(shortcuts.press(3, now=10.0))
        self.assertFalse(shortcuts.press(3, now=10.4))
        self.assertTrue(shortcuts.press(4, now=10.4))           # other keys are their own
        self.assertTrue(shortcuts.press(3, now=11.2))
        self.assertFalse(shortcuts.press(0, now=20.0))          # not a shortcut key

    def test_a_pc_whose_config_names_no_launcher_has_three_empty_keys(self):
        # nothing about one PC is in the code: with no launchers said, no key opens anything
        run = Mock(return_value=Mock(returncode=0))
        self.assertFalse(any(Shortcuts(run).press(key, now=10.0) for key in range(12)))
        controls = Controls(State(None), Mock())           # the sandbox's PC has no config
        self.assertEqual(controls.launchers, {})
        controls.shortcuts = Mock()
        for key in shortcutsmod.KEYS:
            controls.on_event(('key', key, True))
        controls.shortcuts.press.assert_not_called()
        keys = [(0, 0, 0)] * 12
        paint_shortcut_keys(keys, controls.launchers)
        self.assertEqual(keys, [(0, 0, 0)] * 12)
        run.assert_not_called()

    def test_the_keys_are_the_second_row_left_to_right_and_an_empty_one_is_left_out(self):
        row = (('claude', ('a',)), None, ('terminal', ('b', 'c')))
        self.assertEqual(launch_keys(row), {3: ('claude', ('a',)), 5: ('terminal', ('b', 'c'))})
        self.assertEqual(launch_keys((None, None, None)), {})
        self.assertEqual(set(shortcutsmod.KEY_COLORS), set(key_icons.NAMES))      # a colour for every picture a key can wear

    def test_the_controls_hand_their_launchers_to_what_opens_them(self):
        controls = Controls(State(None), Mock(), launchers=LAUNCHERS)
        self.assertEqual(controls.shortcuts.launchers, LAUNCHERS)

    def test_controls_route_the_press_and_remember_it_for_the_squeeze(self):
        controls = Controls(State(None), Mock(), launchers=LAUNCHERS)
        controls.shortcuts = Mock()
        controls.on_event(('key', 4, True))
        controls.shortcuts.press.assert_called_once_with(4)
        self.assertIn(4, controls.pressed)
        controls.on_event(('key', 4, False))                    # release: nothing more
        self.assertEqual(controls.shortcuts.press.call_count, 1)

    def test_fallback_colors_until_the_icons_are_ready(self):
        keys = [(0, 0, 0)] * 12
        paint_shortcut_keys(keys, LAUNCHERS)
        self.assertTrue(all(keys[k] != (0, 0, 0) for k in LAUNCHERS))
        self.assertEqual(keys[0], (0, 0, 0))


class ShortcutPictureTests(unittest.TestCase):
    def bank(self, names):
        bank = deck_icons.IconBank(start=False)
        bank.frames = {name: [zlib.compress(Image.new('RGB', (160, 160), (i, 50, 90)).tobytes())
                              for i in range(36)] for name in names}
        bank.ready.set()
        return bank

    def test_ready_icons_cover_their_keys_others_keep_colors(self):
        calls = []
        fake = Mock()
        fake.events.side_effect = lambda timeout: time.sleep(timeout) or ()   # no dial input
        # True as the real deck says when it sent (deck.Deck.key_color): a None counted every key as
        # unchanged, and the pass's heal then sent key 1 again whenever the pass took 0.1 s (under load)
        fake.key_color.side_effect = lambda k, *rgb, force=False: calls.append(('color', k)) or True
        fake.key_jpeg.side_effect = lambda k, jpeg: calls.append(('picture', k))
        state = State(None)
        controls = Controls(state, Mock(), launchers=LAUNCHERS)
        bank = self.bank(list(key_icons.THEMES) + ['claude', 'terminal'])   # chatgpt not ready
        with patch.object(engine.deckmod, 'Deck', return_value=fake):
            deck = engine.Deck(controls, bank)
        try:
            deck.send(([(10, 20, 30)] * 12, 1.0, state.view(), 'beads', 0.0))
            pictures = sorted(k for kind, k in calls if kind == 'picture')
            colors = sorted(k for kind, k in calls if kind == 'color')
            self.assertEqual(pictures, [0, 3, 4, 8, 9, 10, 11])      # 0 and 8: the number pad and Time Warp keys, always drawn
            self.assertEqual(colors, [1, 2, 5, 6, 7])
        finally:
            deck.close(restore=False)

    def test_a_pressed_shortcut_flashes_then_settles(self):
        keys = deck_icons.ShortcutKeys(self.bank(['claude']), {3: 'claude'})
        self.assertEqual(set(keys.pictures(0.0, 1.0, 100.0, {})), {3})
        self.assertEqual(keys.pictures(0.0, 1.0, 100.01, {}), {})       # same frame: nothing new
        flashing = keys.pictures(0.0, 1.0, 100.1, {3: 100.0})
        self.assertEqual(set(flashing), {3})                            # live while pressed
        self.assertEqual(set(keys.pictures(0.0, 1.0, 101.0, {3: 100.0})), {3})   # back to steady


if __name__ == '__main__':
    unittest.main()
