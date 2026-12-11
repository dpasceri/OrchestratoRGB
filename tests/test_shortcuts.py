import threading
import unittest
from unittest.mock import Mock

from orchestratorgb.devices.deck import key_icons
from orchestratorgb.devices.deck.controls import Controls
from orchestratorgb.devices.deck import shortcuts as shortcutsmod
from orchestratorgb.devices.deck.shortcuts import Shortcuts, launch_keys, paint_shortcut_keys
from orchestratorgb.engine.state import State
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
        self.assertEqual(cmd[cmd.index('--') + 1:], ['made-up-launcher', 'second', '--new-window'])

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


if __name__ == '__main__':
    unittest.main()
