"""An MSI MAG B550 TOMAHAWK MAX WIFI's own light (orchestratorgb/devices/boardlight.py), with a made-up door
and a made-up page: our colour goes on the board's own lights and every other byte goes back
as it was read; and what keeps such a board safe: nothing ever tells it to keep what it was
sent, a page of another shape is refused before anything is sent, and closing puts back what
was read. READ and Door are shared with other files."""
import unittest

from orchestratorgb.devices import boardlight

# The page as a real board gave it, before anything was sent to it (docs/windows/board.md).
READ = bytes.fromhex(
    '52'
    '01ff000028 00ff00 80 00' '01ff000028 00ff00 80 00' '01ff000028 00ff00 80 00'
    '01ff000028 00ff00 80 00 14' '01ff000028 00ff00 80 00 14' '01ff000028 00ff00 82 50 0a'
    '01ff000028 00ff00 80 00'
    '1aff0000a8 00ff00 87 00' + '01ff000028 00ff00 80 00' * 9 +
    '01ff000028 00ff00 80 00'
    '00')


# A page of the board's shape made up for the rules that hold for any such board: the page's
# number, then a byte of its own at every place (so that a byte moved or changed shows), and
# the saving byte 0, as a page is read before anything was sent to it.
ANY_PAGE = bytes((boardlight.PAGE,)) + bytes((7 * n + 3) % 256 for n in range(1, boardlight.LENGTH - 1)) + b'\x00'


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
    def test_our_colour_goes_on_the_boards_own_lights_and_every_other_byte_goes_back_as_it_was_read(self):
        sent = boardlight.settings(ANY_PAGE, (10, 20, 30))
        self.assertEqual(len(sent), 185)
        self.assertEqual(sent[74:84], bytes((0x01, 10, 20, 30, 0x28, 10, 20, 30, 0x81, 0x00)))      # still, full, ours, and it leads
        for thing in range(1, 7):
            self.assertEqual(sent[74 + 10 * thing:84 + 10 * thing], bytes((0x01, 10, 20, 30, 0x28, 10, 20, 30, 0x80, 0x00)))
        self.assertEqual((sent[:74], sent[144:]), (ANY_PAGE[:74], ANY_PAGE[144:]))      # the board's plugs, and all the rest: untouched

    def test_the_byte_that_saves_into_the_board_is_always_sent_as_nought(self):
        saving = ANY_PAGE[:184] + b'\x01'
        self.assertEqual(boardlight.settings(saving, (1, 2, 3))[184], 0)
        self.assertEqual(boardlight.handed_back(saving)[184], 0)
        self.assertEqual(boardlight.handed_back(saving)[:184], ANY_PAGE[:184])

    def test_a_page_of_another_length_or_another_number_is_refused(self):
        for wrong in (ANY_PAGE[:162], ANY_PAGE + b'\x00', b'', b'\x53' + ANY_PAGE[1:]):
            with self.assertRaises(ValueError):
                boardlight.settings(wrong, (1, 2, 3))
            with self.assertRaises(ValueError):
                boardlight.handed_back(wrong)


class TheLight(unittest.TestCase):
    def test_closing_puts_back_what_was_read_and_lets_the_door_go(self):
        door = Door(ANY_PAGE)
        light = boardlight.Light(door)
        light.colour((9, 9, 9))
        light.close()
        self.assertEqual((door.took[-1], door.closed), (ANY_PAGE, 1))
        door = Door(ANY_PAGE)
        boardlight.Light(door).close()                                  # nothing was sent: nothing is put back
        self.assertEqual((door.took, door.closed), ([], 1))


if __name__ == '__main__':
    unittest.main()
