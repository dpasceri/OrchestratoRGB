"""The deck's two writers: a key's colour goes between the screen's pages, and pictures
never interleave; and a write the deck never answers says what it was without naming which
key's picture it was, since on the number pad that is a pressed digit (numpad.py: nothing
of what is typed is said, kept or sent). FakeDeck and RingDeck are shared with other files."""
import errno
import threading
import time
import unittest
from unittest.mock import patch

from orchestratorgb.devices.deck import deck as deckmod


class FakeDeck(deckmod.Deck):
    def __init__(self, page_s):
        self._locks()
        self.page_s = page_s
        self.log = []
        self._sent = {}
        self.last_ping = time.monotonic()       # the keep-alive just went: what a test writes is all that goes

    def _ioctl(self, request, buf):
        self.log.append(('feature', buf[1]))

    def _write(self, packet):
        time.sleep(self.page_s)
        self.log.append(('page', packet[1]))


class RingDeck(FakeDeck):
    def _ioctl(self, request, buf):
        self.log.append(tuple(buf[1:6]))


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

    def hang(self, *args):
        raise OSError(errno.ETIMEDOUT, 'Connection timed out')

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


if __name__ == '__main__':
    unittest.main()
