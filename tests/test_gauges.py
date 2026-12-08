import time
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from ledlab import gauges
from ledlab.telemetry import Telemetry


class LinkMeanTests(unittest.TestCase):
    def test_mean_of_fresh_fan_channels_only(self):
        telemetry = Telemetry()
        telemetry.put('link_sensors', {'updated_unix': time.time(), 'channels': {
            '1': {'rpm': {'value': 1000, 'status': 'ok'}},
            '2': {'rpm': {'value': 1400, 'status': 'ok'}},
            '3': {'rpm': {'value': None, 'status': 'unavailable'}},
            '25': {'rpm': {'value': 9000, 'status': 'ok'}}}})       # not a case fan
        self.assertEqual(telemetry.link_mean('rpm', {'1', '2', '3'}), 1200)

    def test_stale_or_missing_readings_give_none(self):
        telemetry = Telemetry()
        self.assertIsNone(telemetry.link_mean('rpm', {'1'}))
        telemetry.put('link_sensors', {'updated_unix': time.time() - 60, 'channels': {
            '1': {'rpm': {'value': 1000, 'status': 'ok'}}}})
        self.assertIsNone(telemetry.link_mean('rpm', {'1'}))


class DashboardTests(unittest.TestCase):
    def test_hundred_percent_fits_inside_the_ring(self):
        number, _ = gauges.text_mask('100', 104, 82, 800)
        percent, _ = gauges.text_mask('%', 38, 90, 700)
        inner = 2 * (gauges.R - gauges.W)
        self.assertLess(number.width + percent.width - 18, inner)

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

    def test_number_glides_to_a_turned_dial(self):
        clock = [100.0]
        gauge = gauges.Gauge('bright')
        with patch.object(gauges.time, 'monotonic', lambda: clock[0]):
            gauge.update(40, clock[0], 0.0)
            seen = []
            for _ in range(30):
                clock[0] += 1 / 18
                gauge.update(80, clock[0], 1 / 18)
                seen.append(gauge.shown)
        self.assertTrue(40 < seen[0] < 80)                 # moving, not jumped
        self.assertEqual(seen[-1], 80.0)                   # and landed
        self.assertGreater(gauge.woke, 100.0)              # the turn woke the gauge

    def test_air_line_shows_intake_and_exhaust(self):
        telemetry = Mock()
        telemetry.link_mean.side_effect = lambda kind, chans: 23.3 if chans == gauges.AIR['out'] else 21.5
        dash = gauges.Dashboard(telemetry, warm=False)
        self.assertEqual([text for text, _, _ in dash.air()], ['IN', '21.5°', 'OUT', '23.3°'])
        telemetry.link_mean.side_effect = lambda kind, chans: None
        self.assertEqual(dash.air(), [])



class WarmTests(unittest.TestCase):
    def test_one_warm_up_serves_every_dashboard_of_a_process(self):
        """The warm-up fills caches of the whole process; a test that made dozens of dashboards had
        each start its own, 54 threads still drawing at the end of one run."""
        import threading
        for _ in range(5):
            gauges.Dashboard(Telemetry())
        self.assertEqual(len(gauges._warming), 1)
        self.assertLessEqual(sum(1 for t in threading.enumerate() if t.name == 'gauges-warm'), 1)


class WarpGaugeTests(unittest.TestCase):
    """The left gauge while Time Warp is on (gauges.WarpGauge): the left dial's
    place, -3 counterclockwise fast .. 0 standing still .. 3 clockwise fast."""

    def dashboard(self):
        telemetry = Mock()
        telemetry.link_mean.return_value = 21.5
        return gauges.Dashboard(telemetry, warm=False)

    def test_its_places_are_the_dials(self):
        from ledlab import warp_page
        self.assertEqual(gauges.PLACES, warp_page.MOST)
        for row in (gauges.WARP_WORDS, gauges.WARP_SPIN, gauges.WARP_FLOW):
            self.assertEqual(len(row), gauges.PLACES + 1)
        self.assertEqual(gauges.WARP_WORDS, ('STILL', 'SLOW', 'MEDIUM', 'FAST'))
        self.assertEqual(gauges.TOP, 270)               # standing still at twelve o'clock
        self.assertEqual(gauges.TOP + gauges.PLACES * gauges.PLACE_DEG, gauges.START + gauges.SWEEP)

    def test_its_words_fit_where_the_brightness_number_was(self):
        inner = 2 * (gauges.R - gauges.W)
        for word in gauges.WARP_WORDS:                  # swollen as far as a turn swells it
            mask, _ = gauges.text_mask(word, gauges.WARP_SIZE + 4, 82, 800)
            self.assertLess(mask.width - 20, inner, word)
        way, _ = gauges.text_mask('COUNTERCLOCKWISE', 19, gauges.WARP_WAY_WIDTH, 700, spacing=1)
        temps = [gauges.text_mask(t, 19, 100, 700 if hot else 600, spacing=1)[0].width - 20 + gap
                 for t, hot, gap in (('IN', False, 6), ('21.5°', True, 18), ('OUT', False, 6), ('23.3°', True, 0))]
        self.assertLessEqual(way.width - 20, sum(temps) + 2)     # no wider than the fans' line beside it

    def test_every_theme_draws_every_place_and_each_looks_its_own(self):
        clock = [100.0]
        with patch.object(gauges.time, 'monotonic', lambda: clock[0]):
            for scene in ('ember', 'beads', 'firefly', 'lavalamp'):
                dash, looks = self.dashboard(), set()
                for turn in range(-3, 4):
                    for _ in range(20):                 # settled on the place
                        clock[0] += 1 / 18
                        img = dash.draw(Image.new('RGB', (720, 384), (0, 120, 255)), scene, 47, 63, '', turn)
                    self.assertEqual(img.size, (720, 384))
                    self.assertEqual(dash.warp.shown, float(turn))
                    looks.add(img.crop((10, 26, 350, 366)).tobytes())
                self.assertEqual(len(looks), 7, scene)

    def test_the_left_gauge_is_the_warp_one_only_while_a_place_is_handed_in(self):
        dash, drawn = self.dashboard(), []
        with patch.object(gauges.Gauge, 'draw', lambda g, img, center, *a: drawn.append((g.kind, center))), \
                patch.object(gauges.WarpGauge, 'draw', lambda g, img, center, *a: drawn.append(('warp', center))):
            for turn in (None, 0, 2, None):
                drawn.clear()
                dash.draw(Image.new('RGB', (720, 384)), 'beads', 40, 60, '', turn)
                self.assertEqual(drawn, [('bright' if turn is None else 'warp', gauges.CENTERS[0]),
                                         ('fan', gauges.CENTERS[1])])

    def test_it_glides_between_places_and_starts_still_each_time(self):
        clock = [100.0]
        dash = self.dashboard()
        blank = lambda: Image.new('RGB', (720, 384))
        with patch.object(gauges.time, 'monotonic', lambda: clock[0]):
            dash.draw(blank(), 'ember', 40, 60, '', 0)
            for n in range(30):
                clock[0] += 1 / 18
                dash.draw(blank(), 'ember', 40, 60, '', 3)
                if n == 0:
                    self.assertTrue(0.0 < dash.warp.shown < 3.0)    # moving, not jumped
                    self.assertEqual(dash.warp.woke, clock[0])      # the turn woke it
            self.assertEqual(dash.warp.shown, 3.0)
            clock[0] += 1 / 18
            dash.draw(blank(), 'ember', 40, 60, '')                 # Time Warp off
            clock[0] += 1 / 18
            dash.draw(blank(), 'ember', 40, 60, '', 0)              # and on again: still, at once
            self.assertEqual(dash.warp.shown, 0.0)

    def test_the_fan_above_turns_the_blades_way(self):
        clock = [100.0]
        with patch.object(gauges.time, 'monotonic', lambda: clock[0]):
            for turn, want in ((2, 70 / 18), (-1, -30 / 18), (-3, -120 / 18), (0, 0.0)):
                gauge = gauges.WarpGauge()
                gauge.update(turn, clock[0], 0.0)
                spins = []
                for _ in range(5):
                    clock[0] += 1 / 18
                    gauge.update(turn, clock[0], 1 / 18)
                    gauge.draw(Image.new('RGB', (720, 384)), gauges.CENTERS[0], 'beads', clock[0], 1 / 18)
                    spins.append(gauge.spin)
                for a, b in zip(spins, spins[1:]):      # degrees a frame, clockwise positive
                    self.assertAlmostEqual((b - a + 36) % 72 - 36, want, places=6)


class BackdropSlotTests(unittest.TestCase):
    def test_a_theme_without_a_backdrop_is_quietly_none(self):
        from ledlab import backdrops
        self.assertIsNone(backdrops.create('no-such-theme'))

    def test_a_failing_backdrop_falls_back_to_the_wash_for_good(self):
        from ledlab import engine
        deck = engine.Deck.__new__(engine.Deck)
        broken = Mock()
        broken.render.side_effect = RuntimeError('boom')
        deck.backdrops = {'ember': broken}
        self.assertIsNone(deck._backdrop('ember', 1.0))
        self.assertIsNone(deck.backdrops['ember'])
        self.assertIsNone(deck._backdrop('beads', 1.0))         # not built (yet)
        working = Mock()
        working.render.return_value = 'frame'
        deck.backdrops['firefly'] = working
        self.assertEqual(deck._backdrop('firefly', 2.0), 'frame')

    def test_the_screens_are_built_once_and_a_reopened_deck_finds_them_ready(self):
        import contextlib
        import io
        import time
        from unittest.mock import patch
        from ledlab import backdrops, engine
        from ledlab.controls import Controls
        from ledlab.deck_icons import IconBank
        from ledlab.state import State
        built = []
        fake = Mock()
        fake.events.side_effect = lambda timeout: time.sleep(timeout) or ()     # no dial input
        with patch.object(backdrops, 'create', side_effect=lambda name: built.append(name) or f'{name} screen'):
            screens = backdrops.Bank()
            self.assertEqual((built, screens.ready), ([], {}))      # nothing until a deck asks
            controls = Controls(State(None), Mock())
            icons = IconBank(start=False)
            with patch.object(engine.deckmod, 'Deck', return_value=fake), \
                    contextlib.redirect_stdout(io.StringIO()):
                first = engine.Deck(controls, icons, screens)
                screens._builder.join()
                first.close(restore=False)                          # the deck dropped
                second = engine.Deck(controls, icons, screens)      # and came back
                second.close(restore=False)
                alone = engine.Deck(controls, icons)                # no screens: the wash
                alone.close(restore=False)
        self.assertEqual(built, list(backdrops.NAMES))              # once each, not once a deck
        self.assertIs(second.backdrops, first.backdrops)
        self.assertEqual(second.backdrops, {name: f'{name} screen' for name in backdrops.NAMES})
        self.assertEqual(alone.backdrops, {})


if __name__ == '__main__':
    unittest.main()
