"""The monitor's sleep switch on the deck. Nothing here touches the real monitor:
every switch is given a stand-in for the command it runs."""
import threading
import time
import unittest
from unittest.mock import Mock

from orchestratorgb.devices import monitor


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


if __name__ == '__main__':
    unittest.main()
