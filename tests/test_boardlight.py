"""An MSI MAG B550 TOMAHAWK MAX WIFI's own light (ledlab/boardlight.py), with a made-up door."""
import unittest

from ledlab import boardlight

# The page as a real board gave it, before anything was sent to it (docs/windows/board.md).
READ = bytes.fromhex(
    '52'
    '01ff000028 00ff00 80 00' '01ff000028 00ff00 80 00' '01ff000028 00ff00 80 00'
    '01ff000028 00ff00 80 00 14' '01ff000028 00ff00 80 00 14' '01ff000028 00ff00 82 50 0a'
    '01ff000028 00ff00 80 00'
    '1aff0000a8 00ff00 87 00' + '01ff000028 00ff00 80 00' * 9 +
    '01ff000028 00ff00 80 00'
    '00')


class Door:
    """A made-up door: it gives the page it holds, keeps every page it took, and refuses the next `refuse` of them."""

    def __init__(self, held=READ):
        self.held, self.took, self.refuse, self.closed = held, [], 0, 0

    def get(self):
        return self.held

    def set(self, sent):
        if self.refuse:
            self.refuse -= 1
            raise OSError('the board did not take the page')
        self.took.append(bytes(sent))

    def close(self):
        self.closed += 1


class ThePage(unittest.TestCase):
    def test_the_page_read_from_the_real_board_is_185_bytes_and_begins_with_its_number(self):
        self.assertEqual((len(READ), READ[0], boardlight.LENGTH, boardlight.PAGE), (185, 0x52, 185, 0x52))
        self.assertEqual(READ[boardlight.ONBOARD], 0x1A)                # what the board showed by itself: a way of its own

    def test_our_colour_goes_on_the_boards_own_lights_and_every_other_byte_goes_back_as_it_was_read(self):
        sent = boardlight.settings(READ, (10, 20, 30))
        self.assertEqual(len(sent), 185)
        self.assertEqual(sent[74:84], bytes((0x01, 10, 20, 30, 0x28, 10, 20, 30, 0x81, 0x00)))      # still, full, ours, and it leads
        for thing in range(1, 7):
            self.assertEqual(sent[74 + 10 * thing:84 + 10 * thing], bytes((0x01, 10, 20, 30, 0x28, 10, 20, 30, 0x80, 0x00)))
        self.assertEqual((sent[:74], sent[144:]), (READ[:74], READ[144:]))      # the board's plugs, and all the rest: untouched

    def test_the_byte_that_saves_into_the_board_is_always_sent_as_nought(self):
        saving = READ[:184] + b'\x01'
        self.assertEqual(boardlight.settings(saving, (1, 2, 3))[184], 0)
        self.assertEqual(boardlight.handed_back(saving)[184], 0)
        self.assertEqual(boardlight.handed_back(saving)[:184], READ[:184])

    def test_a_page_of_another_length_or_another_number_is_refused(self):
        for wrong in (READ[:162], READ + b'\x00', b'', b'\x53' + READ[1:]):
            with self.assertRaises(ValueError):
                boardlight.settings(wrong, (1, 2, 3))
            with self.assertRaises(ValueError):
                boardlight.handed_back(wrong)

    def test_a_colour_is_three_whole_numbers_to_255(self):
        for wrong in ((1, 2), (1, 2, 256), (1, 2, -1), (1.0, 2, 3), (1, 2, 3, 4)):
            with self.assertRaises(ValueError):
                boardlight.settings(READ, wrong)

    def test_the_row_it_would_be_in_a_machines_map(self):
        self.assertEqual(boardlight.MAP_ROW, ('7c91-1', 'tomahawk', 1))


class TheLight(unittest.TestCase):
    def test_it_reads_the_page_once_and_sends_nothing_until_it_is_given_a_colour(self):
        door = Door()
        light = boardlight.Light(door)
        self.assertEqual((light.was, door.took), (READ, []))

    def test_a_colour_is_sent_when_it_changed_and_only_then(self):
        door = Door()
        light = boardlight.Light(door)
        self.assertEqual([light.colour((1, 2, 3)), light.colour((1, 2, 3)), light.colour((4, 5, 6))], [True, False, True])
        self.assertEqual(door.took, [boardlight.settings(READ, (1, 2, 3)), boardlight.settings(READ, (4, 5, 6))])
        self.assertTrue(all(sent[184] == 0 for sent in door.took))

    def test_a_board_whose_page_is_of_another_shape_is_never_sent_anything(self):
        door = Door(READ[:162])
        with self.assertRaises(ValueError):
            boardlight.Light(door)
        self.assertEqual(door.took, [])

    def test_closing_puts_back_what_was_read_and_lets_the_door_go(self):
        door = Door()
        light = boardlight.Light(door)
        light.colour((9, 9, 9))
        light.close()
        self.assertEqual((door.took[-1], door.closed), (READ, 1))
        door = Door()
        boardlight.Light(door).close()                                  # nothing was sent: nothing is put back
        self.assertEqual((door.took, door.closed), ([], 1))

    def test_a_page_that_was_refused_is_offered_again_at_the_next_colour(self):
        door = Door()
        light = boardlight.Light(door)
        door.refuse = 1
        with self.assertRaises(OSError):
            light.colour((1, 2, 3))
        self.assertTrue(light.colour((1, 2, 3)))
        self.assertEqual(door.took, [boardlight.settings(READ, (1, 2, 3))])


if __name__ == '__main__':
    unittest.main()
