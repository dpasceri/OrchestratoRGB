"""The monitor's sleep switch on the deck. Nothing here touches the real monitor:
every switch is given a stand-in for the command it runs."""
import threading
import time
import unittest
import zlib
from unittest.mock import Mock, patch

from PIL import Image, ImageChops, ImageEnhance, ImageStat

from ledlab import controls as controlsmod
from ledlab import deck_icons, engine, key_icons, monitor
from ledlab.controls import MONITOR_KEY, SCREEN_KEY, Controls
from ledlab.state import State


class MonitorSwitchTests(unittest.TestCase):
    def switch(self, connected=True, mode=0, refuse=False):
        """A switch whose desktop is a stand-in: it remembers the power mode it is
        set to, as the real one does."""
        desk = {'mode': mode, 'connected': connected, 'sets': []}
        acted = threading.Event()

        def run(cmd, **kw):
            if 'org.freedesktop.DBus.Properties.Get' in cmd:
                return Mock(returncode=0, stdout=f"(<{desk['mode']}>,)\n".encode(), stderr=b'')
            if refuse:
                acted.set()
                return Mock(returncode=1, stdout=b'', stderr=b'refused')
            desk['mode'] = int(cmd[-1].strip('<>').split()[-1])
            desk['sets'].append(desk['mode'])
            acted.set()
            return Mock(returncode=0, stdout=b'()\n', stderr=b'')
        return monitor.MonitorSwitch(run, lambda: desk['connected']), desk, acted

    def press(self, switch, acted, at):
        acted.clear()
        self.assertTrue(switch.press(now=at))
        self.assertTrue(acted.wait(2))
        time.sleep(0.05)                           # let the press's thread finish its bookkeeping

    def test_a_press_puts_a_lit_monitor_to_sleep_through_the_desktop(self):
        switch, desk, acted = self.switch()
        self.assertTrue(switch.on)
        self.press(switch, acted, 10.0)
        self.assertEqual(desk['sets'], [monitor.OFF])
        self.assertFalse(switch.on)                # the key sleeps at once

    def test_the_next_press_brings_it_back_while_it_is_still_on_its_socket(self):
        """A monitor can still be on its socket half a minute after the off, and
        three presses must not send "off" three times. The second press must
        send "on"."""
        switch, desk, acted = self.switch()
        self.press(switch, acted, 10.0)
        self.press(switch, acted, 20.0)
        self.press(switch, acted, 30.0)
        self.assertEqual(desk['sets'], [monitor.OFF, monitor.ON, monitor.OFF])

    def test_it_goes_by_the_desktop_s_mode_not_by_its_own_memory(self):
        switch, desk, acted = self.switch(mode=monitor.OFF)     # dark already, by other hands
        self.press(switch, acted, 10.0)
        self.assertEqual(desk['sets'], [monitor.ON])

    def test_a_monitor_that_dropped_off_its_socket_is_asked_back(self):
        switch, desk, acted = self.switch(connected=False)      # fully asleep; the mode reads "on"
        self.assertFalse(switch.on)
        self.press(switch, acted, 10.0)
        self.assertEqual(desk['sets'], [monitor.ON])

    def test_the_key_wakes_with_the_monitor_after_a_full_sleep(self):
        switch, desk, acted = self.switch()
        self.press(switch, acted, 10.0)
        desk['connected'] = False                   # it fell fully asleep...
        switch._checked = -1.0
        self.assertFalse(switch.on)
        desk['connected'], desk['mode'] = True, monitor.ON      # ...and woke by its own means
        switch._checked = -1.0
        self.assertTrue(switch.on)

    def test_a_double_press_is_one_press(self):
        switch, _, _ = self.switch()
        self.assertTrue(switch.press(now=10.0))
        self.assertFalse(switch.press(now=10.6))
        self.assertTrue(switch.press(now=11.3))

    def test_a_refused_switch_changes_nothing(self):
        switch, desk, acted = self.switch(refuse=True)
        self.press(switch, acted, 10.0)
        self.assertEqual(desk['sets'], [])
        self.assertTrue(switch.on)

    def test_connected_is_a_monitor_on_any_socket(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            names = []
            for name, text in (('a', 'disconnected\n'), ('b', 'disconnected\n')):
                path = os.path.join(folder, name)
                with open(path, 'w') as out:
                    out.write(text)
                names.append(path)
            with patch('glob.glob', return_value=names):
                self.assertFalse(monitor.connected())
                with open(names[1], 'w') as out:
                    out.write('connected\n')
                self.assertTrue(monitor.connected())


class ScreenRestTests(unittest.TestCase):
    """The monitor goes to sleep by itself after half an hour of screen saver."""

    def rest(self, after=1800.0):
        screensaver, switch = Mock(on=True), Mock(on=True)
        switch.sleep.return_value = True
        return monitor.ScreenRest(screensaver, switch, Mock(), after), screensaver, switch

    def test_it_sleeps_the_monitor_once_the_screen_saver_has_shown_for_the_time(self):
        rest, _, switch = self.rest()
        self.assertFalse(rest.tick(100.0))
        self.assertFalse(rest.tick(100.0 + 1799))
        switch.sleep.assert_not_called()
        self.assertTrue(rest.tick(100.0 + 1800))
        switch.sleep.assert_called_once()
        self.assertIn('30 minutes', switch.sleep.call_args.args[0])

    def test_the_count_starts_again_after_any_break(self):
        rest, screensaver, switch = self.rest()
        rest.tick(0.0)
        screensaver.on = False                      # closed at 20 minutes
        rest.tick(1200.0)
        screensaver.on = True
        rest.tick(1210.0)
        self.assertFalse(rest.tick(1900.0))         # 30 minutes since the first start: not yet
        switch.on = False                           # the owner slept the monitor themselves
        rest.tick(2000.0)
        switch.on = True
        rest.tick(2100.0)
        self.assertFalse(rest.tick(3800.0))
        self.assertTrue(rest.tick(3900.0))          # 30 minutes lit and showing
        self.assertEqual(switch.sleep.call_count, 1)

    def test_without_the_screen_saver_it_never_touches_the_monitor(self):
        rest, screensaver, switch = self.rest()
        screensaver.on = False
        for now in range(0, 7200, 60):
            self.assertFalse(rest.tick(float(now)))
        switch.sleep.assert_not_called()

    def test_sleep_only_ever_sends_off(self):
        sets = []

        def run(cmd, **kw):
            if 'org.freedesktop.DBus.Properties.Get' in cmd:
                return Mock(returncode=0, stdout=b'(<3>,)', stderr=b'')        # dark already
            sets.append(cmd[-1])
            return Mock(returncode=0, stdout=b'()', stderr=b'')
        switch = monitor.MonitorSwitch(run, lambda: True)
        self.assertFalse(switch.sleep())            # never an "on" from here
        self.assertEqual(sets, [])

    def test_the_engine_starts_the_watch_with_its_own_keys(self):
        from ledlab import engine as engine_module
        import inspect
        source = inspect.getsource(engine_module.run)
        self.assertIn('ScreenRest(ctl.screensaver, ctl.monitor, stop).start()', source)


class MonitorKeyTests(unittest.TestCase):
    PAGE = 1016

    def test_the_key_sits_left_of_the_screen_saver_key(self):
        from ledlab.shortcuts import KEYS as LAUNCHER_KEYS
        self.assertEqual((MONITOR_KEY, SCREEN_KEY), (6, 7))
        self.assertNotIn(MONITOR_KEY, LAUNCHER_KEYS)
        self.assertNotIn(MONITOR_KEY, controlsmod.THEME_KEYS)

    def test_controls_route_the_key_and_remember_it_for_the_squeeze(self):
        controls = Controls(State(None), Mock())
        controls.monitor = Mock()                  # a real press would black out the monitor
        controls.screensaver = Mock()
        controls.on_event(('key', MONITOR_KEY, True))
        controls.monitor.press.assert_called_once_with()
        self.assertIn(MONITOR_KEY, controls.pressed)
        controls.on_event(('key', MONITOR_KEY, False))
        self.assertEqual(controls.monitor.press.call_count, 1)
        controls.screensaver.press.assert_not_called()

    def test_its_picture_obeys_the_deck_s_rules(self):
        from ledlab.deck import Deck
        loop, render = key_icons.load(key_icons.MONITOR)
        self.assertAlmostEqual(loop * deck_icons.HZ, round(loop * deck_icons.HZ), 6)
        first = render(0.0)
        self.assertEqual((first.size, first.mode), ((160, 160), 'RGB'))
        self.assertEqual(first.tobytes(), render(0.0).tobytes())
        diff = ImageChops.difference(first, render(loop))
        self.assertLessEqual(max(hi for _, hi in diff.getextrema()), 4)
        sizes = [len(Deck.jpeg(render(i / deck_icons.HZ))) for i in range(round(loop * deck_icons.HZ))]
        self.assertLessEqual(max(sizes), 5 * self.PAGE)
        still = ImageEnhance.Color(render(key_icons.POSTER_S[key_icons.MONITOR])).enhance(deck_icons.IDLE_SATURATION)
        still = still.point(lambda v: int(v * deck_icons.IDLE_LEVEL))
        self.assertGreater(max(hi for _, hi in still.getextrema()), 60)
        self.assertGreater(sum(ImageStat.Stat(still).mean) / 3, 3.5)

    def test_the_deck_covers_the_key_and_shows_it_asleep_with_the_monitor(self):
        pictures = {}
        fake = Mock()
        fake.events.side_effect = lambda timeout: time.sleep(timeout) or ()
        fake.key_jpeg.side_effect = lambda k, jpeg: pictures.__setitem__(k, jpeg)
        state = State(None)
        controls = Controls(state, Mock())
        controls.screensaver = Mock(on=False)
        controls.monitor = Mock(on=True)
        bank = deck_icons.IconBank(start=False)
        bank.frames = {name: [zlib.compress(Image.new('RGB', (160, 160), (i * 5, 200, 90)).tobytes())
                              for i in range(36)] for name in key_icons.THEMES + (key_icons.MONITOR,)}
        bank.ready.set()
        with patch.object(engine.deckmod, 'Deck', return_value=fake):
            deck = engine.Deck(controls, bank)
        try:
            deck.send(([(10, 20, 30)] * 12, 1.0, state.view(), 'beads', 5.0))
            awake = pictures.get(MONITOR_KEY)
            self.assertIsNotNone(awake)
            fake.key_color.assert_any_call(SCREEN_KEY, 8, 20, 28)          # no picture ready: its colour
            self.assertNotIn(MONITOR_KEY, [call.args[0] for call in fake.key_color.call_args_list])
            controls.monitor.on = False
            with patch.object(engine.time, 'monotonic', return_value=time.monotonic() + 5):
                deck.send(([(10, 20, 30)] * 12, 1.0, state.view(), 'beads', 10.0))
            self.assertNotEqual(pictures[MONITOR_KEY], awake)              # the sleeping still
        finally:
            deck.close(restore=False)


if __name__ == '__main__':
    unittest.main()
