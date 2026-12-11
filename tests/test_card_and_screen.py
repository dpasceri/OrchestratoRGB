"""The graphics card's lights (orchestratorgb/devices/cardlights.py) and the cooler's screen
(orchestratorgb/devices/coolerscreen.py), byte for byte, with made-up devices: the card's colours go by
their words, and what keeps a card safe: never a word that makes it keep a colour, and its
controller looked for only where it is known to be; a picture cut into the screen's
reports. Runs on any PC; the two Windows ways (Line, Screen) are not opened here.
jpeg_size, Wire, Shown and TOOLS are shared with other files."""
from pathlib import Path
import struct
import unittest

from orchestratorgb.devices import cardlights, coolerscreen

TOOLS = Path(__file__).resolve().parents[1] / 'tools' / 'windows'


def jpeg_size(data):
    """(width, height) of a JPEG, from its own frame header."""
    at = 2
    while at < len(data):
        marker, length = data[at + 1], struct.unpack('>H', data[at + 2:at + 4])[0]
        if 0xC0 <= marker <= 0xC2:
            height, width = struct.unpack('>HH', data[at + 5:at + 9])
            return width, height
        at += 2 + length
    return None


class Wire:
    """A made-up I2C line: it keeps what was written, and answers a probe at one address."""

    def __init__(self, at=0x73, answer=b'\xab\x10\x01\x00'):
        self.at, self.answer, self.written = at, answer, []

    def write(self, address, data):
        if address != self.at:
            raise OSError('nobody there')
        self.written.append((address, bytes(data)))

    def read(self, address, count):
        return self.answer[:count]


class CardLightsTests(unittest.TestCase):
    def test_colours_alone_change_by_the_colour_words(self):
        colours = [(1, 2, 3), (4, 5, 6), (7, 8, 9), (10, 11, 12), (13, 14, 15)]
        self.assertEqual([word.hex(' ') for word in cardlights.colour_words(colours)], [
            'b0 01 01 02 03 04 05 06', 'b1 01 07 08 09 00 00 00', '40 0a 0b 0c 04 00 00 00', '40 0d 0e 0f 05 00 00 00'])
        self.assertTrue(set(cardlights.colour_words(colours)) <= set(cardlights.words(colours)))     # no word that words() does not have
        wire = Wire()
        lights = cardlights.Lights(wire)
        lights.colour(colours)                                      # the first time: the still way of lighting as well
        lights.colour((9, 9, 9))                                    # after that the colours alone
        sent = [word for _, word in wire.written[1:]]
        self.assertEqual((sent[:10], sent[10:]), (cardlights.words(colours), cardlights.colour_words([(9, 9, 9)] * 5)))
        with self.assertRaises(ValueError):
            lights.colour([(1, 2, 3)] * 4)
        for bad in ([(1, 2, 3)] * 2, [(1, 2, 3)] * 9, [(1, 2)] * 4, [(1, 2, 256)] * 4, [(1, 2, 3.0)] * 4):
            with self.assertRaises(ValueError):
                cardlights.words(bad)

    def test_the_controller_is_asked_for_only_where_it_is_known_to_be(self):
        wire = Wire(at=0x75)
        lights = cardlights.Lights(wire)
        self.assertEqual((lights.address, wire.written), (0x75, [(0x75, cardlights.PROBE)]))       # 0x73 did not answer; 0x75 did
        with self.assertRaises(OSError):
            cardlights.Lights(Wire(at=0x40))                         # somewhere else: never tried
        with self.assertRaises(OSError):
            cardlights.Lights(Wire(answer=b'\xab\xab\xab\xab'))      # a line that only says back what it was told
        with self.assertRaises(OSError):
            cardlights.Lights(Wire(answer=b'\x00\x00\x00\x00'))
        self.assertTrue(cardlights.answers(b'\xab\x00\x00\x00'))
        self.assertFalse(cardlights.answers(b'\xab\x00\x00'))

    def test_setting_colours_writes_those_words_and_never_tells_the_card_to_keep_them(self):
        wire = Wire()
        lights = cardlights.Lights(wire)
        lights.set((255, 0, 0))                                     # one colour for all
        lights.set([(0, 0, 0), (9, 9, 9), (0, 0, 0), (0, 0, 0), (0, 0, 0)])     # one each
        sent = [word for _, word in wire.written[1:]]
        self.assertEqual(sent[:10], cardlights.words([(255, 0, 0)] * 5))
        self.assertEqual(sent[10:], cardlights.words([(0, 0, 0), (9, 9, 9), (0, 0, 0), (0, 0, 0), (0, 0, 0)]))
        self.assertTrue(all(len(word) == 8 and word[0] in (0x88, 0xB0, 0xB1, 0x40) for word in sent))
        with self.assertRaises(ValueError):
            lights.set([(1, 2, 3)] * 3)
        # The word that makes the card keep a colour in its own memory begins 0xAA. It is nowhere in the file.
        code = (Path(cardlights.__file__).read_text() + (TOOLS / 'card_lights_try.py').read_text()).lower()
        self.assertNotIn('0xaa', code)


class Shown:
    def __init__(self):
        self.pictures, self.closed = [], None

    def show(self, jpeg):
        self.pictures.append(jpeg)
        return len(coolerscreen.packets(jpeg))

    def close(self, ours_stays=False):
        self.closed = ours_stays


class CoolerScreenTests(unittest.TestCase):
    def test_a_picture_is_cut_into_reports_and_the_last_one_is_marked(self):
        jpeg = b'\xff\xd8' + bytes(range(256)) * 9 + b'\xff\xd9'       # 2,308 bytes: three reports
        reports = coolerscreen.packets(jpeg)
        self.assertEqual([len(report) for report in reports], [1024] * 3)
        self.assertEqual([report[:8].hex(' ') for report in reports],
                         ['02 05 01 00 00 00 f8 03', '02 05 01 00 01 00 f8 03', '02 05 01 01 02 00 14 01'])
        self.assertEqual(b''.join(report[8:8 + struct.unpack('<H', report[6:8])[0]] for report in reports), jpeg)
        self.assertEqual(reports[2][8 + 276:], bytes(1016 - 276))    # the rest of the last report is nothing
        # A picture that fills its last report exactly gets one byte more, so the last one is short, as the screen knows it by.
        exact = b'\xff\xd8' + bytes(1016 * 2 - 4) + b'\xff\xd9'
        reports = coolerscreen.packets(exact)
        self.assertEqual([(report[3], struct.unpack('<H', report[6:8])[0]) for report in reports], [(0, 1016), (0, 1016), (1, 1)])
        for bad in (b'', b'not a picture', b'\xff\xd8 cut short', b'\xff\xd8' + bytes(256 * 1016) + b'\xff\xd9'):
            with self.assertRaises(ValueError):
                coolerscreen.packets(bad)


if __name__ == '__main__':
    unittest.main()
