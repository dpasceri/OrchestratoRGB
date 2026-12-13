"""The deck's whole glass as one picture (orchestratorgb/devices/deck/panel.py): where the
keys' windows are, and that what is sent of a picture is all of what changed, in parts on
the grid a JPEG is made of, none across the screen's edge.

No deck: the parts go to a list.
"""
import io
import unittest

from PIL import Image, ImageChops, ImageDraw

from orchestratorgb.devices.deck import deck as deckmod, panel


def picture(*boxes, colour=(200, 120, 40)):
    img = Image.new('RGB', (panel.W, panel.H), (4, 6, 8))
    draw = ImageDraw.Draw(img)
    for box in boxes:
        draw.rectangle(box, fill=colour)
    return img


class Sent:
    def __init__(self, fail_at=None):
        self.parts, self.fail_at = [], fail_at

    def lcd_jpeg(self, jpeg, x, y, w, h):
        if self.fail_at is not None and len(self.parts) == self.fail_at:
            raise OSError('the deck did not answer')
        self.parts.append(((x, y, x + w, y + h), jpeg))


class GlassTests(unittest.TestCase):
    def test_the_glass_is_the_decks_panel_and_the_screen_its_top(self):
        self.assertEqual((panel.W, panel.H, panel.SCREEN), (deckmod.LCD_W, deckmod.PANEL_H, (0, 0, 720, 384)))
        self.assertEqual((panel.W % panel.TILE, panel.H % panel.TILE, deckmod.LCD_H % panel.TILE), (0, 0, 0))

    def test_the_twelve_windows_are_key_sized_a_strip_apart_under_the_screen(self):
        boxes = [panel.key_box(key) for key in range(deckmod.KEYS)]
        for key, (left, top, right, bottom) in enumerate(boxes):
            self.assertEqual((right - left, bottom - top), (deckmod.KEY_PX, deckmod.KEY_PX))
            self.assertTrue(0 < left and right < panel.W and deckmod.LCD_H < top and bottom < panel.H, key)
            if key % deckmod.COLS:
                self.assertEqual(left - boxes[key - 1][2], 64)          # a strip of 64 px between two keys
            if key >= deckmod.COLS:
                self.assertEqual(top - boxes[key - deckmod.COLS][3], 64)
        self.assertEqual(boxes[0][0], panel.W - boxes[2][2])            # the three columns stand in the middle
        self.assertEqual(boxes[0][1] - deckmod.LCD_H, panel.H - boxes[11][3])
        for wrong in (-1, 12):
            with self.assertRaises(ValueError):
                panel.key_box(wrong)


class PartsTests(unittest.TestCase):
    def covered(self, boxes):
        mask = Image.new('L', (panel.W, panel.H))
        draw = ImageDraw.Draw(mask)
        for left, top, right, bottom in boxes:
            draw.rectangle((left, top, right - 1, bottom - 1), fill=255)
        return mask

    def test_the_first_picture_goes_whole_the_screen_and_what_is_under_it(self):
        self.assertEqual(panel.Panel().parts(picture()), [(0, 0, 720, 384), (0, 384, 720, 1280)])

    def test_a_picture_that_did_not_change_sends_nothing(self):
        glass = panel.Panel()
        glass.shown = picture((100, 100, 300, 900))
        self.assertEqual(glass.parts(picture((100, 100, 300, 900))), [])

    def test_the_parts_hold_every_changed_pixel_on_the_grid_and_none_crosses_the_screens_edge(self):
        cases = ([(10, 10, 12, 12)], [(0, 0, 719, 1279)], [(300, 370, 310, 400)], [(719, 1279, 719, 1279)],
                 [(60, 1000, 90, 1240), (100, 700, 130, 1240), (140, 300, 170, 1240), (600, 20, 640, 60)],
                 [(5, 500, 715, 510), (5, 900, 715, 905)], [(47, 0, 48, 1279)])
        for case in cases:
            with self.subTest(case=case):
                glass = panel.Panel()
                old, new = picture(), picture(*case)
                glass.shown = old
                boxes = glass.parts(new)
                self.assertTrue(boxes)
                for left, top, right, bottom in boxes:
                    self.assertEqual((left % 16, top % 16, right % 16, bottom % 16), (0, 0, 0, 0))
                    self.assertTrue(0 <= left < right <= panel.W and 0 <= top < bottom <= panel.H)
                    self.assertFalse(top < 384 < bottom)
                changed = ImageChops.difference(new, old).convert('L').point([0] + [255] * 255)
                outside = ImageChops.subtract(changed, self.covered(boxes))
                self.assertIsNone(outside.getbbox())            # nothing changed is left out

    def test_a_small_change_is_a_small_part(self):
        glass = panel.Panel()
        glass.shown = picture()
        (left, top, right, bottom), = glass.parts(picture((200, 600, 210, 610)))
        self.assertLessEqual((right - left) * (bottom - top), 48 * 32)

    def test_bars_that_move_alike_go_as_one_part(self):
        glass = panel.Panel()
        glass.shown = picture(*[(x, 800, x + 40, 1240) for x in range(60, 400, 48)])
        boxes = glass.parts(picture(*[(x, 700, x + 40, 1240) for x in range(60, 400, 48)]))
        self.assertEqual(len(boxes), 1)

    def test_a_part_sent_alone_has_the_pixels_it_has_in_the_whole_picture(self):
        img = picture((60, 500, 130, 1240), (300, 100, 420, 380), colour=(250, 60, 180))
        whole = Image.open(io.BytesIO(deckmod.Deck.jpeg(img))).convert('RGB')
        for box in ((48, 384, 144, 1248), (288, 96, 432, 384)):
            alone = Image.open(io.BytesIO(deckmod.Deck.jpeg(img.crop(box)))).convert('RGB')
            inner = (2, 2, alone.width - 2, alone.height - 2)    # but for the colour's smoothing at its very edge
            self.assertIsNone(ImageChops.difference(alone.crop(inner), whole.crop(box).crop(inner)).getbbox())

    def test_only_a_whole_rgb_panel_is_taken(self):
        for wrong in (Image.new('RGB', (720, 384)), Image.new('L', (panel.W, panel.H)), Image.new('RGBA', (panel.W, panel.H))):
            with self.assertRaises(ValueError):
                panel.Panel().parts(wrong)


class SendTests(unittest.TestCase):
    def test_each_part_is_one_write_at_its_own_place_and_the_picture_is_then_what_shows(self):
        glass, deck = panel.Panel(), Sent()
        first = picture()
        self.assertGreater(glass.send(deck, first), 0)
        self.assertEqual([box for box, _ in deck.parts], [(0, 0, 720, 384), (0, 384, 720, 1280)])
        self.assertIs(glass.shown, first)
        deck.parts.clear()
        second = picture((200, 600, 230, 900))
        sent = glass.send(deck, second)
        (box, jpeg), = deck.parts
        self.assertEqual(sent, len(jpeg))
        self.assertEqual(Image.open(io.BytesIO(jpeg)).size, (box[2] - box[0], box[3] - box[1]))
        self.assertEqual(glass.send(deck, picture((200, 600, 230, 900))), 0)

    def test_a_write_that_fails_raises_and_the_next_picture_goes_whole(self):
        glass = panel.Panel()
        glass.send(Sent(), picture())
        with self.assertRaises(OSError):
            glass.send(Sent(fail_at=0), picture((200, 600, 230, 900)))
        self.assertIsNone(glass.shown)
        deck = Sent()
        glass.send(deck, picture((200, 600, 230, 900)))
        self.assertEqual([box for box, _ in deck.parts], [(0, 0, 720, 384), (0, 384, 720, 1280)])

    def test_forgetting_sends_the_next_one_whole(self):
        glass = panel.Panel()
        glass.send(Sent(), picture())
        glass.forget()
        self.assertEqual(len(glass.parts(picture())), 2)


if __name__ == '__main__':
    unittest.main()
