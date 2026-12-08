"""A slave's graphics card's fans for the master's Tornado Mode (ledlab/amdfans.py):
to their most, and back to exactly what stood before, also after a keeper that was killed.

No card is touched and no program is started: Fans runs against a made-up card that
holds a curve and Zero RPM as the real one does, Way against a made-up way of starting a
program, and the Windows way (Card) is not opened here. Runs on any PC."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from ledlab import amdfans

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools' / 'windows'))
import card_blow_try      # noqa: E402

CURVE =[(30, 20), (50, 36), (56, 52), (63, 68), (70, 100)]     # as the real card holds it (docs/windows/card.md)
BLOWN = [(30, 100), (50, 100), (56, 100), (63, 100), (70, 100)]


class MadeUpCard:
    """A card that holds a fan curve and Zero RPM, as a real one was seen to:
    a curve that is set stays one set by hand (`by_hand`) until its tuning is reset, which
    puts the maker's curve back and switches Zero RPM on. `did`: every setting it was told,
    in order. `refuse`: how many of the next settings it refuses. `deaf`: it says it took
    a curve and holds what it held. `no_reset`: it refuses a reset. `tops`: the most it
    allows its fans."""

    def __init__(self, curve=CURVE, zero=False, has_zero=True, tops=100, by_hand=False):
        self.points, self.zero, self.has_zero, self.tops, self.by_hand = list(curve), zero, has_zero, tops, by_hand
        self.did, self.refuse, self.deaf, self.no_reset, self.closed = [], 0, False, False, 0

    def told(self, what):
        if self.refuse:
            self.refuse -= 1
            raise OSError('ADLX would not set it (it said 3)')
        self.did.append(what)

    def curve(self):
        return list(self.points)

    def set_curve(self, points):
        if len(points) != len(self.points):
            raise OSError(f'the card has a curve of {len(self.points)} points')
        self.told(('curve', [tuple(point) for point in points]))
        if not self.deaf:
            self.points, self.by_hand = [tuple(point) for point in points], True

    def reset(self):
        if self.no_reset:
            raise OSError("ADLX would not reset the card's tuning (it said 3)")
        self.told(('reset',))
        self.points, self.by_hand = list(CURVE), False
        if self.has_zero:
            self.zero = True

    def most(self):
        if self.tops is None:
            raise OSError('ADLX would not say how fast the fans may turn (it said 3)')
        return self.tops

    def zero_rpm(self):
        return self.has_zero, (self.zero if self.has_zero else None)

    def set_zero_rpm(self, on):
        self.told(('zero rpm', on))
        self.zero = on

    def at_factory(self):
        return self.points == CURVE

    def close(self):
        self.closed += 1


class FansTests(unittest.TestCase):
    def setUp(self):
        self.where = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.said, self.slept = [], []

    def fans(self, card, **more):
        return amdfans.Fans(card, self.where, say=self.said.append, sleep=self.slept.append, **more)

    def note(self):
        return json.loads((self.where / amdfans.NOTE).read_text(encoding='utf-8'))

    def test_blow_puts_every_point_at_the_cards_most_and_rest_puts_back_exactly_what_stood(self):
        card = MadeUpCard()
        fans = self.fans(card)
        fans.blow()
        self.assertEqual((card.points, card.zero), (BLOWN, False))
        self.assertEqual(card.did, [('curve', BLOWN)])              # Zero RPM was off: not touched
        self.assertTrue(amdfans.left(self.where))
        self.assertEqual(self.slept, [])                            # nothing is waited for as they go up
        fans.rest()
        self.assertEqual((card.points, card.zero, card.by_hand), (CURVE, False, False))     # its own curve again, not one set by hand
        # By hand first, which brings the fans down at once; then the reset, which switches Zero RPM on: off again, as it was.
        self.assertEqual(card.did[1:], [('curve', CURVE), ('reset',), ('zero rpm', False)])
        self.assertEqual(self.slept, [amdfans.SETTLE])              # between the two, while the fans come down
        self.assertFalse(amdfans.left(self.where))                  # nothing left to give back
        self.assertEqual(self.said, ['the fans to their most, 100 % at every point; before: 20 % at 30 C, 36 % at 50 C, '
                                     '52 % at 56 C, 68 % at 63 C, 100 % at 70 C, Zero RPM off',
                                     "put back and its tuning then reset to the maker's: 20 % at 30 C, 36 % at 50 C, 52 % at 56 C, "
                                     '68 % at 63 C, 100 % at 70 C, Zero RPM off'])

    def test_the_reset_comes_only_after_the_fans_had_their_seconds_to_come_down(self):
        card, order = MadeUpCard(), []
        told = card.told
        card.told = lambda what: (order.append(what[0]), told(what))
        fans = amdfans.Fans(card, self.where, sleep=lambda seconds: order.append(seconds))
        fans.blow()
        fans.rest()
        self.assertEqual(order, ['curve', 'curve', 6.0, 'reset', 'zero rpm'])
        self.assertGreater(amdfans.PATIENCE, 2 * amdfans.SETTLE)    # the keeper waits for the program longer than the program waits

    def test_a_curve_of_the_owners_own_is_set_by_hand_again_after_the_reset(self):
        own = [(30, 30), (50, 45), (56, 60), (63, 80), (70, 100)]
        card = MadeUpCard(curve=own, by_hand=True)
        fans = self.fans(card)
        fans.blow()
        fans.rest()
        self.assertEqual((card.points, card.zero, card.by_hand), (own, False, True))
        self.assertEqual(card.did[1:], [('curve', own), ('reset',), ('curve', own), ('zero rpm', False)])

    def test_a_reset_the_card_refuses_is_said_and_the_points_stay_as_put_back_by_hand(self):
        card = MadeUpCard()
        fans = self.fans(card)
        fans.blow()
        card.no_reset = True
        fans.rest()                                                 # no longer at their most: that much is given back
        self.assertEqual((card.points, card.zero, card.by_hand), (CURVE, False, True))
        self.assertEqual(card.did[1:], [('curve', CURVE)])
        self.assertFalse(amdfans.left(self.where))
        self.assertIn("put back by hand, since its tuning could not be reset (ADLX would not reset the card's tuning (it said 3)): 20 % at 30 C",
                      self.said[-1])

    def test_on_a_pc_whose_owner_tunes_the_card_nothing_is_reset_and_nothing_waited_for(self):
        card = MadeUpCard(zero=True)
        fans = self.fans(card, reset=False)
        fans.blow()
        fans.rest()
        self.assertEqual(card.did, [('curve', BLOWN), ('zero rpm', False), ('curve', CURVE), ('zero rpm', True)])
        self.assertEqual((card.points, card.zero, self.slept), (CURVE, True, []))
        self.assertIn('put back by hand: 20 % at 30 C', self.said[-1])

    def test_what_stood_before_is_written_down_before_anything_is_set(self):
        card, seen = MadeUpCard(), []
        told = card.told
        card.told = lambda what: (seen.append(self.note()), told(what))
        self.fans(card).blow()
        self.assertEqual(seen[0]['curve'], [list(point) for point in CURVE])       # the note was there as the first setting went
        self.assertIs(seen[0]['zero_rpm'], False)
        self.assertEqual(list((self.where).iterdir()), [self.where / amdfans.NOTE])     # whole, and nothing beside it

    def test_the_most_is_the_cards_own_when_that_is_not_a_hundred(self):
        card = MadeUpCard(tops=85)
        self.fans(card).blow()
        self.assertEqual(card.points, [(degrees, 85) for degrees, _ in CURVE])
        self.assertIn('85 % at every point', self.said[0])

    def test_fans_that_may_stand_still_are_not_at_their_most_so_zero_rpm_goes_off_and_comes_back(self):
        card = MadeUpCard(zero=True)
        fans = self.fans(card)
        fans.blow()
        self.assertEqual((card.points, card.zero), (BLOWN, False))
        fans.rest()
        self.assertEqual((card.points, card.zero), (CURVE, True))   # as it stood, whatever that was
        card = MadeUpCard(has_zero=False)                           # a card with no such thing: never asked to switch it
        fans = self.fans(card)
        fans.blow()
        fans.rest()
        self.assertEqual(card.did, [('curve', BLOWN), ('curve', CURVE), ('reset',)])
        self.assertEqual(card.points, CURVE)

    def test_either_word_may_be_said_again_and_the_note_stays_the_first_ones(self):
        card = MadeUpCard()
        fans = self.fans(card)
        fans.blow()
        first = (self.where / amdfans.NOTE).read_bytes()
        fans.blow()                                                 # what the card holds now is its most: that is not noted
        self.assertEqual((self.where / amdfans.NOTE).read_bytes(), first)
        self.assertEqual(card.points, BLOWN)
        fans.rest()
        told = len(card.did)
        fans.rest()                                                 # no note: nothing is touched
        self.assertEqual((card.points, len(card.did)), (CURVE, told))

    def test_after_a_keeper_that_was_killed_the_note_is_what_another_program_puts_back(self):
        card = MadeUpCard()
        self.fans(card).blow()                                      # ... and the program that did it is gone
        self.said.clear()
        self.assertTrue(amdfans.left(self.where))
        self.fans(card).rest()                                      # the next one, knowing nothing but the note
        self.assertEqual((card.points, card.zero), (CURVE, False))
        self.assertFalse(amdfans.left(self.where))

    def test_a_card_that_refuses_to_blow_is_left_as_it_was_and_it_raises(self):
        card = MadeUpCard()
        card.refuse = 1
        with self.assertRaises(OSError):
            self.fans(card).blow()
        self.assertEqual((card.points, card.zero), (CURVE, False))
        self.assertFalse(amdfans.left(self.where))                  # as it was: no note stays behind
        self.assertIn('could not be put to their most', self.said[-1])
        self.fans(card).blow()                                      # asked again, it takes it
        self.assertEqual(card.points, BLOWN)

    def test_a_card_that_says_yes_and_holds_something_else_did_not_take_it(self):
        card = MadeUpCard()
        card.deaf = True
        with self.assertRaises(OSError) as refused:
            self.fans(card).blow()
        self.assertIn('holds 20 % at 30 C', str(refused.exception))
        card = MadeUpCard()
        fans = self.fans(card)
        fans.blow()
        card.deaf = card.no_reset = True                            # neither a reset nor a curve gets through
        with self.assertRaises(OSError):
            fans.rest()
        self.assertEqual(card.points, BLOWN)
        self.assertTrue(amdfans.left(self.where))                   # not put back: the note stays for the next try
        card.deaf = card.no_reset = False
        fans.rest()
        self.assertEqual((card.points, card.by_hand), (CURVE, False))
        self.assertFalse(amdfans.left(self.where))

    def test_a_card_that_took_the_curve_and_then_refuses_everything_keeps_its_note(self):
        card = MadeUpCard(zero=True)
        fans = self.fans(card)
        told = card.told

        def after_the_curve(what):                                  # the curve is taken; every setting after it is refused
            told(what)
            card.refuse = 99
        card.told = after_the_curve
        with self.assertRaises(OSError):
            fans.blow()
        self.assertEqual(card.points, BLOWN)                        # it blows, and could not be put back ...
        self.assertTrue(amdfans.left(self.where))                   # ... so the note is still there
        card.told, card.refuse = told, 0
        fans.rest()
        self.assertEqual((card.points, card.zero), (CURVE, True))

    # Notes that say nothing usable of what stood before: not a note, not a fan curve, and (the last) not of this card.
    NO_NOTES = ('', 'not json', '{}', '{"curve": [], "zero_rpm": false}', '{"curve": [[30, "20"]], "zero_rpm": false}',
                '{"curve": [[30, 20, 1]], "zero_rpm": false}', '{"curve": [[30, 20]], "zero_rpm": "off"}',
                '{"curve": [[30, 20]]}', '{"curve": [[30, 20.5]], "zero_rpm": null}', '{"curve": [[30, -1]], "zero_rpm": null}',
                json.dumps({'curve': [[30, 20]] * 17, 'zero_rpm': False}), '{"curve": [[30, 20], [70, 100]], "zero_rpm": false}')

    def test_a_note_that_cannot_be_used_ends_in_the_card_as_it_came_and_is_set_aside(self):
        for text in self.NO_NOTES:
            with self.subTest(text=text):
                card = MadeUpCard(curve=BLOWN, by_hand=True)        # at its most, for all anyone knows
                (self.where / amdfans.NOTE).write_text(text, encoding='utf-8')
                self.fans(card).rest()                              # it does not raise: nothing would ever end the asking
                self.assertEqual(card.did, [('reset',)])            # nothing is set from such a note
                self.assertEqual((card.points, card.by_hand, card.zero), (CURVE, False, True))
                self.assertFalse(amdfans.left(self.where))
                self.assertEqual((self.where / amdfans.LOST).read_text(encoding='utf-8'), text)
                self.assertIn("What stood before is not known: the card's tuning was reset to the maker's", self.said[-1])
                self.fans(card).rest()                              # asked again: no note, nothing touched
                self.assertEqual(card.did, [('reset',)])

    def test_told_to_blow_over_a_note_that_cannot_be_used_it_starts_from_the_card_as_it_came(self):
        card = MadeUpCard(curve=BLOWN, by_hand=True)
        (self.where / amdfans.NOTE).write_text('not json', encoding='utf-8')
        fans = self.fans(card)
        fans.blow()
        self.assertEqual(card.did, [('reset',), ('curve', BLOWN), ('zero rpm', False)])
        self.assertEqual((self.note()['curve'], self.note()['zero_rpm']), ([list(point) for point in CURVE], True))
        fans.rest()
        self.assertEqual((card.points, card.by_hand, card.zero), (CURVE, False, True))

    def test_where_nothing_may_be_reset_a_note_that_cannot_be_used_is_refused_and_left_where_it_is(self):
        for text in self.NO_NOTES:
            with self.subTest(text=text):
                card = MadeUpCard()
                (self.where / amdfans.NOTE).write_text(text, encoding='utf-8')
                for word in ('blow', 'rest'):
                    with self.assertRaises(ValueError):
                        getattr(self.fans(card, reset=False), word)()
                self.assertEqual((card.did, self.said), ([], []))   # nothing is set, and nothing written each time it is asked
                self.assertEqual((self.where / amdfans.NOTE).read_text(encoding='utf-8'), text)

    def test_a_card_that_will_not_say_its_most_leaves_no_note_behind(self):
        card = MadeUpCard(tops=None)
        with self.assertRaises(OSError):
            self.fans(card).blow()
        self.assertEqual(card.did, [])
        self.assertFalse(amdfans.left(self.where))                  # the card was never touched: nothing to give back later

    def test_the_small_log_drops_its_older_half_when_it_has_grown(self):
        (self.where / amdfans.LOG).write_text('an old line\n' * 20_000, encoding='utf-8')       # a card that failed for a day
        with contextlib.redirect_stdout(io.StringIO()):
            amdfans.note(self.where, 'the newest line')
        text = (self.where / amdfans.LOG).read_text(encoding='utf-8')
        self.assertLess(len(text), amdfans.LOG_MOST)
        self.assertTrue(text.endswith(' the newest line\n'))


class ProgramTests(unittest.TestCase):
    """The program a keeper's blow(on) starts, and the starting of it."""

    def setUp(self):
        self.where = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.card = MadeUpCard()

    def main(self, *words, open_card=None):
        self.out, self.err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(self.out), contextlib.redirect_stderr(self.err):
            return amdfans.main([*words, '--where', str(self.where)], open_card=open_card or (lambda: self.card),
                                sleep=lambda seconds: None)

    def test_blow_and_rest_end_well_close_the_card_and_keep_a_line_each(self):
        self.assertEqual(self.main('blow'), 0)
        self.assertEqual(self.card.points, BLOWN)
        self.assertEqual(self.main('rest'), 0)
        self.assertEqual((self.card.points, self.card.closed), (CURVE, 2))
        lines = (self.where / amdfans.LOG).read_text(encoding='utf-8').splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn('the fans to their most, 100 % at every point', lines[0])
        self.assertIn("put back and its tuning then reset to the maker's: 20 % at 30 C", lines[1])

    def test_without_a_word_it_only_reads(self):
        self.assertEqual(self.main(), 0)
        self.assertEqual((self.card.did, self.card.closed), ([], 1))
        self.assertEqual(list(self.where.iterdir()), [])
        self.assertEqual(self.out.getvalue().splitlines(), [
            "the card's tuning is as it came from the maker", 'Zero RPM: off (the fans keep turning)',
            'the fan curve it holds: 20 % at 30 C, 36 % at 50 C, 52 % at 56 C, 68 % at 63 C, 100 % at 70 C',
            'the most it allows its fans: 100 %', 'a note of what stood before the fans were put to their most: none'])

    def test_a_card_that_does_not_take_it_or_is_not_there_ends_badly_and_says_why_in_its_last_line(self):
        self.card.refuse = 99
        self.assertEqual(self.main('blow'), 1)
        self.assertEqual(self.card.closed, 1)
        self.assertEqual(self.err.getvalue().splitlines()[-1], 'ADLX would not set it (it said 3)')    # what Way.blow raises with

        def none():
            raise OSError('ADLXInitialize said 3')
        self.assertEqual(self.main('blow', open_card=none), 1)
        self.assertEqual(self.err.getvalue().strip(), 'ADLXInitialize said 3')

    def started(self, code=0, said=b''):
        calls = []

        def run(command, **how):
            calls.append((command, how))
            return subprocess.CompletedProcess(command, code, b'', said)
        return calls, run

    def test_the_keepers_blow_starts_one_program_for_each_word_and_waits_for_it(self):
        calls, run = self.started()
        way = amdfans.Way(self.where, library=__file__, run=run, python='the-python')
        way.blow(True)
        way.blow(False)
        self.assertEqual([command for command, _ in calls], [
            ['the-python', '-m', 'ledlab.amdfans', 'blow', '--where', str(self.where)],
            ['the-python', '-m', 'ledlab.amdfans', 'rest', '--where', str(self.where)]])
        how = calls[0][1]
        self.assertEqual(Path(how['cwd']), Path(amdfans.__file__).resolve().parent.parent)     # where `ledlab` is found from
        self.assertEqual((how['timeout'], how['capture_output']), (amdfans.PATIENCE, True))
        self.assertEqual(amdfans.Way(self.where, library=__file__, run=run).python, sys.executable)

    def test_a_program_that_did_not_end_well_raises_with_what_it_said(self):
        calls, run = self.started(code=1, said=b'something before\nADLX would not set the fan curve (it said 3)\n')
        with self.assertRaises(OSError) as refused:
            amdfans.Way(self.where, library=__file__, run=run).blow(True)
        self.assertEqual(str(refused.exception), 'ADLX would not set the fan curve (it said 3)')
        calls, run = self.started(code=0xC0000005)                  # it died inside AMD's library: the keeper's own program did not
        with self.assertRaises(OSError) as refused:
            amdfans.Way(self.where, library=__file__, run=run).blow(False)
        self.assertIn('3221225477', str(refused.exception))

        def never(command, **how):
            raise subprocess.TimeoutExpired(command, how['timeout'])
        with self.assertRaises(OSError) as refused:
            amdfans.Way(self.where, library=__file__, run=never).blow(True)
        self.assertIn('did not end', str(refused.exception))

    def test_on_a_pc_without_amds_library_there_is_no_way_and_nothing_is_started(self):
        calls, run = self.started()
        with self.assertRaises(OSError):
            amdfans.Way(self.where, library=str(self.where / 'no-such-library.dll'), run=run)
        self.assertEqual(calls, [])

    def test_the_places_that_set_something_are_amds_and_the_library_is_named_whole(self):
        self.assertEqual(amdfans.LIBRARY, r'C:\Windows\System32\amdadlx64.dll')
        # By AMD's headers: a point's speed (4) and temperature (6), the curve (7), Zero RPM (10), and the reset of the
        # card's tuning (5 of the tuning services). A wrong place in these tables would call something else.
        self.assertEqual((amdfans.STATE_SET_SPEED, amdfans.STATE_SET_TEMPERATURE, amdfans.FAN_SET_STATES, amdfans.FAN_ZERO_SET,
                          amdfans.TUNING_RESET), (4, 6, 7, 10, 5))
        self.assertEqual((amdfans.FAN_RANGES, amdfans.FAN_GET_STATES, amdfans.FAN_EMPTY_STATES, amdfans.FAN_VALID,
                          amdfans.FAN_ZERO_SUPPORTED, amdfans.FAN_ZERO_GET), (3, 4, 5, 6, 8, 9))
        self.assertEqual((amdfans.TUNING_AT_FACTORY, amdfans.TUNING_FAN_SUPPORTED, amdfans.TUNING_GET_FAN), (4, 10, 16))


class TrialTests(unittest.TestCase):
    """The trial on the real card (tools/windows/card_blow_try.py), here with a made-up card and a made-up clock."""

    def trial(self, *words, slow=600, comes_back=True, breaks_at=None, breaks_with=OSError, told=None):
        """Fans that move `slow` rpm a reading toward where they were told; (how it ended, what it said, what it told)."""
        now, rpm, aim, said = [0.0], [970], [970], []
        told = [] if told is None else told

        class MadeUpWay:
            def blow(self, on):
                told.append(on)
                if on or comes_back:
                    aim[0] = 3900 if on else 970

        def read():
            if breaks_at is not None and now[0] >= breaks_at:
                raise breaks_with('the card does not answer')
            rpm[0] += max(-slow, min(slow, aim[0] - rpm[0]))
            return rpm[0], round(rpm[0] / 39), 30

        def sleep(seconds):
            now[0] += seconds
        code = card_blow_try.main(list(words), say=said.append, read=read, way=MadeUpWay(), held=lambda: ['the fan curve it holds: (made up)'],
                                  clock=lambda: now[0], sleep=sleep)
        return code, said, told

    def test_it_reads_at_rest_blows_gives_back_and_says_how_long_the_fans_took(self):
        code, said, told = self.trial('--rest', '6', '--blow', '20', '--every', '2', '--back', '60')
        self.assertEqual((code, told), (0, [True, False]))
        self.assertEqual(sum('at rest:' in line for line in said), 3)
        self.assertEqual(sum('at their most:' in line for line in said), 10)
        self.assertEqual([line for line in said if 'the fan curve' in line],
                         ['before: the fan curve it holds: (made up)', 'while they blow: the fan curve it holds: (made up)',
                          'after: the fan curve it holds: (made up)'])
        self.assertIn('at rest 970 rpm; at their most 3900 rpm, within 2 % of it 8 s after the first reading there', said[-2])
        self.assertEqual(said[-1], 'back within 3 % of the speed at rest 8 s after the word to give them back (the word itself takes '
                                   'its seconds: the first reading came 0 s after it)')

    def test_fans_that_do_not_come_back_are_said_so_and_it_ends_badly(self):
        code, said, told = self.trial('--rest', '4', '--blow', '10', '--every', '2', '--back', '20', comes_back=False)
        self.assertEqual((code, told), (1, [True, False]))
        self.assertEqual(said[-1], 'NOT back after 20 s: 3900 rpm, where they rested at 970')

    def test_however_it_ends_the_fans_are_given_back(self):
        for ending in (OSError, KeyboardInterrupt):                 # a card that stops answering, and Ctrl-C
            with self.subTest(ending=ending):
                told = []
                with self.assertRaises(ending):
                    self.trial('--rest', '4', '--blow', '10', '--every', '2', breaks_at=8, breaks_with=ending, told=told)
                self.assertEqual(told, [True, False])               # in the middle of the blowing: given back all the same


if __name__ == '__main__':
    unittest.main()
