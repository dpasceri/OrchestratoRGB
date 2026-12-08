"""Device sync: the mouse's even share of fan frames, the deck's two writers and its panel."""
import errno
import os
import threading
import time
import unittest
from unittest.mock import patch

from ledlab import deck as deckmod, engine


class MousePacingTests(unittest.TestCase):
    def test_an_even_share_never_lowers_the_mouse_rate(self):
        # the mouse takes every Nth fan frame always, as the app lights it itself:
        # no mouse worker of a hub service is asked how it is built
        self.assertEqual(engine.mouse_every(95), 2)                        # 47.5 a second
        self.assertEqual(engine.mouse_every(36), 1)
        for fps in (20, 30, 36, 50, 60, 79, 80, 84, 95, 100, 119, 120):
            period, due, sent = 1 / fps, 0.0, 0
            for n in range(fps * 10):                                      # ten seconds
                want, due = engine.rate_tick(n * period, due, period, engine.MOUSE_HZ)
                sent += want
            self.assertGreaterEqual(fps / engine.mouse_every(fps), sent / 10 - 0.5, fps)


class FakeDeck(deckmod.Deck):
    def __init__(self, page_s):
        self._locks()
        self.page_s = page_s
        self.log = []
        self._sent = {}

    def _ioctl(self, request, buf):
        self.log.append(('feature', buf[1]))

    def _write(self, packet):
        time.sleep(self.page_s)
        self.log.append(('page', packet[1]))


class RingDeck(FakeDeck):
    def _ioctl(self, request, buf):
        self.log.append(tuple(buf[1:6]))


class DeckRingTests(unittest.TestCase):
    def test_ring_pixels_land_where_each_dial_has_them_and_one_is_healed(self):
        dev = RingDeck(0)
        colors = [(1, 0, 0), (2, 0, 0), (3, 0, 0), (4, 0, 0)]      # top, left, bottom, right
        dev.ring_colors(0, colors)
        # left dial: pixels 4-7, rotated by its offset of 3 like the library
        self.assertEqual(dev.log, [(0x24, 4, 4, 0, 0), (0x24, 5, 1, 0, 0),
                                   (0x24, 6, 2, 0, 0), (0x24, 7, 3, 0, 0)])
        dev.log.clear()
        dev.ring_colors(0, colors)
        self.assertEqual(dev.log, [])                           # nothing changed
        dev.ring_colors(0, colors, heal=2)
        self.assertEqual(dev.log, [(0x24, 7, 3, 0, 0)])         # but the healed one goes again
        dev.log.clear()
        dev.ring_colors(1, colors)                              # right dial: 0-3, offset 1
        self.assertEqual([entry[1] for entry in dev.log], [0, 1, 2, 3])
        self.assertEqual([entry[2] for entry in dev.log], [2, 3, 4, 1])

    def test_ring_writes_are_paced(self):
        dev = RingDeck(0)
        start = time.monotonic()
        dev.ring_colors(1, [(9, 9, 9)] * 4)
        self.assertGreaterEqual(time.monotonic() - start, 4 * deckmod.RING_GAP_S)


class DeckWritersTests(unittest.TestCase):
    def test_key_colors_go_between_screen_pages_but_pictures_never_interleave(self):
        dev = FakeDeck(0.002)
        screen = threading.Thread(target=dev.lcd_jpeg, args=(bytes(1008 * 20),))   # 20 pages
        screen.start()
        while len(dev.log) < 2:
            time.sleep(0.0005)
        dev.key_color(0, 10, 20, 30)
        dev.key_jpeg(9, bytes(1016 * 3))                                    # 3 pages
        screen.join()
        kinds = [entry for entry in dev.log]
        key = kinds.index(('feature', 0x06))
        lcd_pages = [i for i, e in enumerate(kinds) if e == ('page', 0x0C)]
        key_pages = [i for i, e in enumerate(kinds) if e == ('page', 0x07)]
        self.assertLess(key, lcd_pages[-1])          # the color did not wait for the screen
        self.assertGreater(min(key_pages), lcd_pages[-1])   # the picture did
        self.assertEqual(len(lcd_pages), 20)
        self.assertEqual(key_pages, list(range(key_pages[0], key_pages[0] + 3)))

    def test_the_strips_between_keys_are_painted_and_keys_drawn_again(self):
        import struct
        dev = FakeDeck(0)
        dev._sent = {('k', 0): (10, 20, 30), ('p', 4): (1, 2, 3)}
        written = []
        dev._write = written.append
        dev.clear_below_screen()
        regions = {struct.unpack('<BBHHHHBHHB', page[:16])[2:6] for page in written}
        self.assertEqual(regions, {(0, deckmod.LCD_H, deckmod.LCD_W, deckmod.PANEL_H - deckmod.LCD_H)})
        self.assertEqual(dev._sent, {('p', 4): (1, 2, 3)})                  # ring cache kept

    def hang(self, *args):
        raise OSError(errno.ETIMEDOUT, 'Connection timed out')

    def test_a_write_the_deck_never_answers_names_itself_and_the_write_before(self):
        dev = FakeDeck(0)
        dev.key_color(4, 10, 20, 30)                    # the first transfer has nothing before it
        ring = threading.Thread(target=dev.ring_pixel, args=(6, 1, 2, 3), name='deck-rings')
        ring.start()
        ring.join()
        dev._ioctl = self.hang
        with self.assertRaises(OSError) as caught:
            dev.key_color(4, 40, 50, 60)
        self.assertEqual(caught.exception.errno, errno.ETIMEDOUT)   # still the error Linux gave
        self.assertRegex(str(caught.exception),
                         r"^\[Errno 110\] Connection timed out: key 4's color from MainThread "
                         r"blocked \d+\.\d s; \d+\.\d ms after ring pixel 6 from deck-rings$")
        self.assertEqual(dev._sent[('k', 4)], (10, 20, 30))         # the lost color is not counted as shown
        with self.assertRaises(OSError) as caught:
            dev.ping(force=True)
        self.assertIn('the keep-alive from MainThread', str(caught.exception))
        self.assertIn('after ring pixel 6 from deck-rings', str(caught.exception))  # a failed write is not "before"

    def test_a_failed_page_and_a_failed_read_say_which_they_were(self):
        dev = FakeDeck(0)
        dev._write = self.hang
        with self.assertRaises(OSError) as caught:
            dev.lcd_jpeg(bytes(3000))
        self.assertIn('Connection timed out: a page of the screen from MainThread blocked', str(caught.exception))
        self.assertNotIn(' after ', str(caught.exception))          # nothing went before it
        with self.assertRaises(OSError) as caught:
            dev.key_jpeg(9, bytes(100))
        self.assertIn("a page of a key's picture", str(caught.exception))
        self.assertNotIn('9', str(caught.exception).split('blocked')[0])     # never which key: on the number pad it is a pressed digit
        dev.fd = 99
        gone = OSError(errno.ENODEV, 'No such device')              # unplugged
        with patch.object(deckmod.select, 'select', side_effect=gone), self.assertRaises(OSError) as caught:
            dev.read(0)
        self.assertEqual(caught.exception.errno, errno.ENODEV)
        self.assertEqual(str(caught.exception), "[Errno 19] No such device: reading the deck's input")


class HubLatencyTests(unittest.TestCase):
    def test_each_answer_is_timed_from_the_frame_the_hub_was_sent(self):
        from ledlab.sync_probe import HubLatency
        probe = HubLatency()
        self.assertIsNone(probe.summary())
        period = 1 / 95
        left = [n * period + 0.0004 for n in range(10)]     # computed at n*period, left for the hub's holder 0.4 ms on,
        for n in range(10):                                 # and noted as sent just after that
            probe.sent(n * period, left[n] + 0.0001)
        # the holder took frame 3 at once: the hub had all of it 4.5 ms after it was computed
        probe.answered(left[3], 3 * period + 0.0045)
        # a reading held the hub: frames 4 to 6 were replaced, and frame 7 went next, 12 ms after it was computed
        probe.answered(left[7], 7 * period + 0.012)
        self.assertEqual(probe.summary(), {'n': 2, 'p50': 12.0, 'p90': 12.0, 'max': 12.0})
        probe.answered(left[9] + 1.0, 20 * period)          # a frame nobody noted as sent: no sample
        self.assertEqual(probe.summary()['n'], 2)


if __name__ == '__main__':
    unittest.main()
