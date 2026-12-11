"""The deck screen's gauges (orchestratorgb/devices/deck/gauges.py): every theme draws them at both ends of the
dials."""
import unittest
from unittest.mock import Mock

from PIL import Image

from orchestratorgb.devices.deck import gauges


class DashboardTests(unittest.TestCase):
    def test_every_theme_draws_at_both_ends_of_the_dials(self):
        telemetry = Mock()
        telemetry.link_mean.return_value = 21.5
        for scene in ('ember', 'beads', 'firefly', 'lavalamp'):
            dash = gauges.Dashboard(telemetry, warm=False)
            for brightness, fan in ((0, 10), (100, 100), (47, 63)):
                img = Image.new('RGB', (720, 384), (0, 120, 255))
                out = dash.draw(img, scene, brightness, fan, 'fan curve rejected')
                self.assertEqual(out.size, (720, 384))
                self.assertNotEqual(out.getpixel((180, 196)), (0, 120, 255))   # glass drawn


if __name__ == '__main__':
    unittest.main()
