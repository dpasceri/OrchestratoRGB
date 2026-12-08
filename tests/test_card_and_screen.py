"""The graphics card's lights (ledlab/cardlights.py) and the cooler's screen
(ledlab/coolerscreen.py): what goes to each, byte for byte, with made-up devices. Runs on
any PC; the two Windows ways (Line, Screen) are not opened here."""
from pathlib import Path
import struct
import sys
import unittest

from ledlab import cardlights, coolerscreen

TOOLS = Path(__file__).resolve().parents[1] / 'tools' / 'windows'
sys.path.insert(0, str(TOOLS))
import card_lights_try      # noqa: E402
import screen_try      # noqa: E402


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
    def test_a_still_colour_for_every_zone_is_two_words_a_zone(self):
        got = cardlights.words([(1, 2, 3), (4, 5, 6), (7, 8, 9), (10, 11, 12)])
        self.assertEqual([word.hex(' ') for word in got], [
            '88 01 00 63 00 01 00 00', 'b0 01 01 02 03 04 05 06',
            '88 01 00 63 00 02 00 00', 'b0 01 01 02 03 04 05 06',
            '88 01 00 63 00 03 00 00', 'b1 01 07 08 09 00 00 00',
            '88 01 00 63 00 04 00 00', '40 0a 0b 0c 04 00 00 00'])
        self.assertEqual(cardlights.words([(0, 0, 0)] * 5)[-1].hex(' '), '40 00 00 00 05 00 00 00')      # a fifth zone, like the fourth
        # The card has five parts (seen by eye on a real one), and is one more row of lights in a machine's map.
        self.assertEqual((cardlights.ZONES, len(cardlights.PARTS), cardlights.MAP_ROW), (5, 5, ('7550-1', 'aorus', 5)))
        from ledlab import beat
        self.assertEqual(beat.device(' '.join(str(part) for part in cardlights.MAP_ROW))[:3], cardlights.MAP_ROW)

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

    def test_the_trial_walks_the_colours_and_the_parts(self):
        wire, said = Wire(), []
        now = [0.0]

        def clock():
            now[0] += 0.5
            return now[0]
        self.assertEqual(card_lights_try.main(['--seconds', '0', '--leave', '1,2,3'], say=said.append, open_line=lambda: wire,
                                              wait=lambda seconds: None, clock=clock), 0)
        self.assertIn('answers at 0x73', said[0])
        self.assertEqual([line for line in said if 'alone' in line], [f'part {n} alone in white, the others dark' for n in (1, 2, 3, 4, 5)])
        self.assertEqual(wire.written[-1][1].hex(' '), '40 01 02 03 05 00 00 00')
        self.assertIn('nothing was saved', said[-1])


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

    def test_the_settings_and_letting_go(self):
        self.assertEqual(coolerscreen.brightness(40), bytes((0x03, 0x0B, 40, 0x01)) + bytes(28))
        self.assertEqual(coolerscreen.brightness(900)[2], 100)
        self.assertEqual([report[:4].hex(' ') for report in coolerscreen.letting_go()], ['03 1e 01 01', '03 1d 00 01', '03 0b 64 01'])
        self.assertTrue(all(len(report) == 32 for report in coolerscreen.letting_go()))
        with self.assertRaises(ValueError):
            coolerscreen.feature(0x19, 0)                            # not one it is known to take from us

    def test_a_theme_has_a_picture_for_the_screen_or_none(self):
        for theme in ('ember', 'beads', 'firefly'):
            picture = coolerscreen.theme_picture(theme)
            self.assertEqual(jpeg_size(picture), (480, 480), theme)
            self.assertLess(len(coolerscreen.packets(picture)), 40, theme)
        for none in ('nosuchtheme', '', None, '../ember', 'Ember', 'ember.jpg', 7):
            self.assertIsNone(coolerscreen.theme_picture(none), none)

    def test_a_themes_moving_picture_is_its_folder_of_frames_whole_or_not_at_all(self):
        import json
        import tempfile
        from pathlib import Path
        still = coolerscreen.theme_picture('ember')
        with tempfile.TemporaryDirectory() as folder:
            where = Path(folder) / 'ember'
            where.mkdir()
            self.assertIsNone(coolerscreen.theme_loop('ember', folder))                 # no frames, no rate
            for number in range(3):
                (where / f'{number:03d}.jpg').write_bytes(still + bytes([number]) + b'\xff\xd9')
            self.assertIsNone(coolerscreen.theme_loop('ember', folder))                 # frames but no rate
            (where / 'loop.json').write_text(json.dumps({'frames_a_second': 12}))
            rate, frames = coolerscreen.theme_loop('ember', folder)
            self.assertEqual((rate, len(frames), frames[2][-3]), (12, 3, 2))
            (where / 'notes.txt').write_text('anything else in the folder is not a frame')
            self.assertEqual(len(coolerscreen.theme_loop('ember', folder)[1]), 3)
            for rate in (0, 31, 12.5, '12', None):
                (where / 'loop.json').write_text(json.dumps({'frames_a_second': rate}))
                self.assertIsNone(coolerscreen.theme_loop('ember', folder), rate)
            (where / 'loop.json').write_text(json.dumps({'frames_a_second': 12}))
            (where / '004.jpg').write_bytes(still)                                      # a frame missing from the row
            self.assertIsNone(coolerscreen.theme_loop('ember', folder))
            (where / '004.jpg').unlink()
            (where / '001.jpg').write_bytes(b'not a picture')
            self.assertIsNone(coolerscreen.theme_loop('ember', folder))
            for none in ('nosuchtheme', '', None, '../ember', 'Ember', 7):
                self.assertIsNone(coolerscreen.theme_loop(none, folder), none)

    def test_the_proof_pictures_are_whole_and_fit_the_screen(self):
        pictures = sorted((TOOLS / 'screen-proof').glob('*.jpg'))
        self.assertEqual([path.name for path in pictures][:3], ['still-beads.jpg', 'still-ember.jpg', 'still-firefly.jpg'])
        self.assertEqual(len(pictures), 27)
        for path in pictures:
            data = path.read_bytes()
            self.assertEqual(jpeg_size(data), (480, 480), path.name)
            self.assertLess(len(coolerscreen.packets(data)), 40, path.name)

    def test_the_trial_shows_the_stills_then_the_turn_and_lets_go(self):
        shown, said = Shown(), []
        now = [0.0]

        def clock():
            now[0] += 0.25
            return now[0]
        self.assertEqual(screen_try.main(['--seconds', '0', '--turn', '3'], say=said.append, open_screen=lambda: shown,
                                         wait=lambda seconds: None, clock=clock), 0)
        self.assertEqual([jpeg_size(picture) for picture in shown.pictures[:3]], [(480, 480)] * 3)
        self.assertGreater(len(shown.pictures), 4)
        self.assertEqual(shown.closed, False)                        # let go: its own picture again
        self.assertIn('a second', said[-2])
        shown = Shown()
        screen_try.main(['--seconds', '0', '--turn', '0', '--stay'], say=said.append, open_screen=lambda: shown, wait=lambda seconds: None)
        self.assertEqual(shown.closed, True)


if __name__ == '__main__':
    unittest.main()
