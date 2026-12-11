"""Pairing by a PIN (orchestratorgb/link/pair.py): the agreement against RFC 5054's own numbers, the
four lines of a try against everything that is not one, and a leader and a player on
this machine alone (127.0.0.1) agreeing on a key, or not."""
import ipaddress
import os
import socket
import stat
import tempfile
import threading
import time
import unittest
from pathlib import Path

from orchestratorgb.link import beatlink, pair, role


def number(text):
    return int(text.replace(' ', '').replace('\n', ''), 16)


# RFC 5054, Appendix A (the 1024-bit group) and Appendix B (the test vectors), as printed.
RFC = pair.Group('''
    EEAF0AB9 ADB38DD6 9C33F80A FA8FC5E8 60726187 75FF3C0B 9EA2314C
    9C256576 D674DF74 96EA81D3 383B4813 D692C6E0 E0D5D8E2 50B98BE4
    8E495C1D 6089DAD1 5DC7D7B4 6154D6B6 CE8EF4AD 69B15D49 82559B29
    7BCF1885 C529F566 660E57EC 68EDBC3C 05726CC0 2FD4CBF4 976EAA9A
    FD5138FE 8376435B 9FC61D2F C0EB06E3''', 2, 'sha1')
RFC_SALT = bytes.fromhex('BEB25379D1A8581EB5A727673A2441EE')
RFC_K = number('7556AA04 5AEF2CDD 07ABAF0F 665C3E81 8913186F')
RFC_X = number('94B7555A ABE9127C C58CCF49 93DB6CF8 4D16C124')
RFC_V = number('''
    7E273DE8 696FFC4F 4E337D05 B4B375BE B0DDE156 9E8FA00A 9886D812
    9BADA1F1 822223CA 1A605B53 0E379BA4 729FDC59 F105B478 7E5186F5
    C671085A 1447B52A 48CF1970 B4FB6F84 00BBF4CE BFBB1681 52E08AB5
    EA53D15C 1AFF87B2 B9DA6E04 E058AD51 CC72BFC9 033B564E 26480D78
    E955A5E2 9E7AB245 DB2BE315 E2099AFB''')
RFC_A_PRIVATE = number('60975527 035CF2AD 1989806F 0407210B C81EDC04 E2762A56 AFD529DD DA2D4393')
RFC_B_PRIVATE = number('E487CB59 D31AC550 471E81F0 0F6928E0 1DDA08E9 74A004F4 9E61F5D1 05284D20')
RFC_A = number('''
    61D5E490 F6F1B795 47B0704C 436F523D D0E560F0 C64115BB 72557EC4
    4352E890 3211C046 92272D8B 2D1A5358 A2CF1B6E 0BFCF99F 921530EC
    8E393561 79EAE45E 42BA92AE ACED8251 71E1E8B9 AF6D9C03 E1327F44
    BE087EF0 6530E69F 66615261 EEF54073 CA11CF58 58F0EDFD FE15EFEA
    B349EF5D 76988A36 72FAC47B 0769447B''')
RFC_B = number('''
    BD0C6151 2C692C0C B6D041FA 01BB152D 4916A1E7 7AF46AE1 05393011
    BAF38964 DC46A067 0DD125B9 5A981652 236F99D9 B681CBF8 7837EC99
    6C6DA044 53728610 D0C6DDB5 8B318885 D7D82C7F 8DEB75CE 7BD4FBAA
    37089E6F 9C6059F3 88838E7A 00030B33 1EB76840 910440B1 B27AAEAE
    EB4012B7 D7665238 A8E3FB00 4B117B58''')
RFC_U = number('CE38B959 3487DA98 554ED47D 70A7AE5F 462EF019')
RFC_SECRET = number('''
    B0DC82BA BCF30674 AE450C02 87745E79 90A3381F 63B387AA F271A10D
    233861E3 59B48220 F7C4693C 9AE12B0A 6F67809F 0876E2D0 13800D6C
    41BB59B6 D5979B5C 00A172B4 A2A5903A 0BDCAF8A 709585EB 2AFAFA8F
    3499B200 210DCC1F 10EB3394 3CD67FC8 8A2F39A4 BE5BEC4E C0A3212D
    C346D7E4 74B29EDE 8A469FFE CA686E5A''')


def is_prime(n, witnesses=(2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)):
    """Miller and Rabin's test: no composite of this size passes twelve witnesses by luck."""
    if n < 2 or n % 2 == 0:
        return n == 2
    d, r = n - 1, 0
    while d % 2 == 0:
        d, r = d // 2, r + 1
    for a in witnesses:
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(r - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


class AgreementTests(unittest.TestCase):
    def test_every_number_of_rfc_5054s_test_vectors_comes_out(self):
        self.assertEqual(RFC.k, RFC_K)
        x = pair.private_number(RFC, RFC_SALT, b'alice', b'password123')
        self.assertEqual(x, RFC_X)
        v = pair.verifier(RFC, x)
        self.assertEqual(v, RFC_V)
        self.assertEqual(pair.leader_public(RFC, RFC_A_PRIVATE), RFC_A)
        self.assertEqual(pair.player_public(RFC, v, RFC_B_PRIVATE), RFC_B)
        self.assertEqual(pair.scramble(RFC, RFC_A, RFC_B), RFC_U)
        self.assertEqual(pair.leader_secret(RFC, RFC_A_PRIVATE, RFC_B, x), RFC_SECRET)
        self.assertEqual(pair.player_secret(RFC, RFC_A, RFC_B_PRIVATE, v), RFC_SECRET)

    def test_the_group_in_use_is_rfc_5054s_3072_bit_one_and_truly_a_safe_prime(self):
        group = pair.GROUP
        self.assertEqual(group.N.bit_length(), 3072)
        self.assertEqual((group.g, group.hash_name, group.size), (5, 'sha256', 384))
        # The prime as its formula gives its two ends (RFC 3526): sixty-four ones at the top and the bottom.
        self.assertEqual(group.N >> 3008, 2 ** 64 - 1)
        self.assertEqual(group.N % 2 ** 64, 2 ** 64 - 1)
        self.assertTrue(is_prime(group.N))
        self.assertTrue(is_prime((group.N - 1) // 2))

    def test_a_number_that_would_give_the_secret_away_is_refused(self):
        group, x = pair.GROUP, 12345
        v = pair.verifier(group, x)
        for bad in (0, group.N, 2 * group.N, -1):
            with self.assertRaises(pair.Wrong):
                pair.player_secret(group, bad, 99, v)
            with self.assertRaises(pair.Wrong):
                pair.leader_secret(group, 99, bad, x)

    def test_the_two_sides_agree_only_with_the_same_pin(self):
        group, salt = pair.GROUP, b's' * 16
        x = pair.private_number(group, salt, pair.IDENTITY, b'123456')
        v, a, b = pair.verifier(group, x), 2 ** 255 + 7, 2 ** 255 + 9
        A, B = pair.leader_public(group, a), pair.player_public(group, v, b)
        right = pair.leader_secret(group, a, B, x)
        self.assertEqual(right, pair.player_secret(group, A, b, v))
        other = pair.private_number(group, salt, pair.IDENTITY, b'123457')
        self.assertNotEqual(pair.leader_secret(group, a, B, other), right)

    def test_the_proofs_and_the_key_hang_on_everything_that_was_said(self):
        group = pair.GROUP
        first = pair._proofs(group, 5, 6, 7, b'192.0.2.2:27610')
        self.assertEqual({len(part) for part in first}, {32})
        self.assertEqual(len(set(first)), 3)
        for other in ((4, 6, 7, b'192.0.2.2:27610'), (5, 8, 7, b'192.0.2.2:27610'), (5, 6, 9, b'192.0.2.2:27610'),
                      (5, 6, 7, b'192.0.2.3:27610'), (5, 6, 7, b'192.0.2.2:27611')):
            for mine, theirs in zip(first, pair._proofs(group, *other)):
                self.assertNotEqual(mine, theirs)

    def test_a_pin_is_six_digits_and_nothing_else(self):
        pins = {pair.new_pin() for _ in range(300)}
        self.assertTrue(all(len(pin) == 6 and pin.isascii() and pin.isdigit() and not pair.easy(pin) for pin in pins))
        self.assertGreater(len(pins), 290)
        for wrong in ('', '12345', '1234567', '12345a', '12 456', ' 123456', '１２３４５６', 123456, None, b'123456'):
            with self.assertRaises(ValueError):
                pair._pin(wrong)


class TryTests(unittest.TestCase):
    """One try, on a pair of connected sockets."""

    WHERE = b'192.0.2.7:27610'

    def setUp(self):
        self.leader, self.player = socket.socketpair()
        self.addCleanup(self.leader.close)
        self.addCleanup(self.player.close)

    def both(self, leader_pin, player_pin, leader_where=WHERE, player_where=WHERE):
        out = {}

        def player():
            try:
                out['player'] = pair.player_try(self.player, player_pin, player_where, attempt=5)
            except pair.Wrong as wrong:
                out['player'] = wrong
            finally:
                self.player.close()
        thread = threading.Thread(target=player)
        thread.start()
        try:
            out['leader'] = pair.leader_try(self.leader, leader_pin, leader_where, attempt=5)
        except pair.Wrong as wrong:
            out['leader'] = wrong
        thread.join()
        return out['leader'], out['player']

    def test_the_same_pin_gives_both_the_same_key_of_32_bytes(self):
        leader, player = self.both('048213', '048213')
        self.assertIsInstance(leader, bytes)
        self.assertEqual(leader, player)
        self.assertEqual(len(leader), 32)

    def test_two_pairings_with_one_pin_give_two_keys(self):
        first, _ = self.both('048213', '048213')
        self.leader, self.player = socket.socketpair()
        self.addCleanup(self.leader.close)
        self.addCleanup(self.player.close)
        second, _ = self.both('048213', '048213')
        self.assertNotEqual(first, second)

    def test_another_pin_is_a_counted_try_on_both_sides_and_no_key(self):
        leader, player = self.both('048213', '048214')
        self.assertIsInstance(leader, pair.WrongPin)
        self.assertIsInstance(player, pair.WrongPin)
        for wrong in (leader, player):
            self.assertNotIn('0482', str(wrong))

    def test_a_machine_in_between_makes_the_pairing_fail(self):
        # The leader called one address and the player listens on another: someone passes the lines on.
        leader, player = self.both('048213', '048213', leader_where=b'192.0.2.9:27610')
        self.assertIsInstance(leader, pair.WrongPin)
        self.assertIsInstance(player, pair.WrongPin)

    def lines_to_player(self, *lines, attempt=1.0):
        """Send the player's try these lines, each after the answer to the one before:
        how its try ended, and everything it said."""
        out = {}

        def player():
            try:
                out['player'] = pair.player_try(self.player, '048213', self.WHERE, attempt=attempt)
            except pair.Wrong as wrong:
                out['player'] = wrong
            finally:
                self.player.close()
        thread = threading.Thread(target=player)
        thread.start()
        got = b''
        self.leader.settimeout(attempt + 2)
        try:
            for i, line in enumerate(lines):
                self.leader.sendall(line)
                while i + 1 < len(lines) and got.count(b'\n') <= i:       # its answer, before the next line goes
                    more = self.leader.recv(4096)
                    if not more:
                        break
                    got += more
            while True:
                more = self.leader.recv(4096)
                if not more:
                    break
                got += more
        except OSError:
            pass
        thread.join(attempt + 3)
        return out.get('player'), got

    def test_what_is_not_a_first_line_gets_nothing_back_and_is_no_counted_try(self):
        big = pair.GROUP.size * 2
        good = pair._write('A', pair.GROUP.pad(pair.leader_public(pair.GROUP, 77)))
        for what, line in (('plain text', b'GET / HTTP/1.0\r\n\r\n'),
                           ('a beat', b'{"name":"hello"}\n'),
                           ('zero', pair._write('A', pair.GROUP.pad(0))),
                           ('the prime itself', pair._write('A', pair.GROUP.pad(pair.GROUP.N))),
                           ('capital letters', good.upper().replace(b'LEDLAB-PAIR-1 A', b'ledlab-pair-1 A')),
                           ('too short', b'ledlab-pair-1 A ' + b'0' * (big - 2) + b'\n'),
                           ('too long', b'ledlab-pair-1 A ' + b'0' * (big + 2) + b'\n'),
                           ('far too long', b'x' * 5000),
                           ('another kind', pair._write('M', b'm' * 32)),
                           ('two lines at once', good + good),
                           ('a word more', good[:-1] + b' x\n'),
                           ('no newline', good[:-1])):
            with self.subTest(what):
                self.leader, self.player = socket.socketpair()
                self.addCleanup(self.leader.close)
                self.addCleanup(self.player.close)
                wrong, got = self.lines_to_player(line, attempt=0.4)
                self.assertIsInstance(wrong, pair.Wrong)
                self.assertNotIsInstance(wrong, pair.WrongPin)
                self.assertEqual(got, b'')

    def test_a_wrong_proof_is_a_counted_try_and_gets_no_proof_back(self):
        good = pair._write('A', pair.GROUP.pad(pair.leader_public(pair.GROUP, 77)))
        wrong, got = self.lines_to_player(good, pair._write('M', b'm' * 32))
        self.assertIsInstance(wrong, pair.WrongPin)
        self.assertEqual(got.count(b'\n'), 1)               # its B line, and no K line after it
        self.assertTrue(got.startswith(b'ledlab-pair-1 B '))

    def test_a_caller_that_stops_after_its_first_line_had_no_guess(self):
        good = pair._write('A', pair.GROUP.pad(pair.leader_public(pair.GROUP, 77)))
        wrong, got = self.lines_to_player(good, attempt=0.4)
        self.assertIsInstance(wrong, pair.Wrong)
        self.assertNotIsInstance(wrong, pair.WrongPin)

    def to_leader(self, answer):
        """The leader's try against something that answers its first line with `answer`."""
        def other():
            try:
                self.player.settimeout(2)
                self.player.recv(4096)
                self.player.sendall(answer)
                self.player.recv(4096)
            except OSError:
                pass
            self.player.close()
        thread = threading.Thread(target=other)
        thread.start()
        try:
            return pair.leader_try(self.leader, '048213', self.WHERE, attempt=1.0)
        except pair.Wrong as wrong:
            return wrong
        finally:
            thread.join()

    def test_the_leader_sends_no_proof_to_what_does_not_answer_as_a_player(self):
        salt = b's' * 16
        for what, line in (('plain text', b'HTTP/1.0 400 Bad Request\r\n\r\n'),
                           ('zero', pair._write('B', salt, pair.GROUP.pad(0))),
                           ('the prime itself', pair._write('B', salt, pair.GROUP.pad(pair.GROUP.N))),
                           ('no salt', pair._write('B', pair.GROUP.pad(5))),
                           ('nothing', b'')):
            with self.subTest(what):
                self.leader, self.player = socket.socketpair()
                self.addCleanup(self.leader.close)
                self.addCleanup(self.player.close)
                wrong = self.to_leader(line)
                self.assertIsInstance(wrong, pair.Wrong)
                self.assertNotIsInstance(wrong, pair.WrongPin)

    def test_a_player_that_answers_and_then_cannot_prove_the_pin_is_a_counted_try(self):
        wrong = self.to_leader(pair._write('B', b's' * 16, pair.GROUP.pad(123456789)))
        self.assertIsInstance(wrong, pair.WrongPin)


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


class PinTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def test_the_first_pins_anyone_would_try_are_refused(self):
        for pin in ('000000', '111111', '999999', '123456', '012345', '456789', '890123', '987654', '654321', '210987'):
            self.assertTrue(pair.easy(pin), pin)
            with self.assertRaisesRegex(ValueError, 'first anyone would try'):
                pair.set_pin(pin, self.folder.name)
        for pin in ('048213', '112233', '121212', '100000', '135790', '123457'):
            self.assertFalse(pair.easy(pin), pin)
        self.assertIsNone(pair.own_pin(self.folder.name))

    def test_the_master_keeps_its_pin_in_a_file_of_its_own_and_reads_it_back(self):
        self.assertIsNone(pair.own_pin(self.folder.name))
        pair.set_pin('048213', self.folder.name)
        self.assertEqual(pair.own_pin(self.folder.name), '048213')
        path = pair.pin_file(self.folder.name)
        if os.name == 'posix':
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        pair.set_pin('771204', self.folder.name)            # a new one takes its place
        self.assertEqual(pair.own_pin(self.folder.name), '771204')
        if os.name == 'posix':
            os.chmod(path, 0o644)
            with self.assertRaisesRegex(pair.Wrong, 'others may read') as refused:
                pair.own_pin(self.folder.name)
            self.assertNotIn('771204', str(refused.exception))
            os.chmod(path, 0o600)
        path.write_bytes(b'not a pin\n')
        with self.assertRaisesRegex(pair.Wrong, 'does not hold a PIN'):
            pair.own_pin(self.folder.name)


class LockTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.now = 1_800_000_000.0
        self.lock = pair.Lock(os.path.join(self.folder.name, 'beat-pairing.json'), wall=lambda: self.now)

    def test_five_wrong_tries_lock_for_ten_minutes_and_the_wait_doubles_up_to_a_day(self):
        waits = []
        for _ in range(10):
            for n in range(pair.TRIES - 1):
                self.assertEqual(self.lock.wrong(), 0.0)
                self.assertEqual(self.lock.left(), 0.0)
            waits.append(self.lock.wrong())
            self.assertEqual(self.lock.left(), waits[-1])
            with self.assertRaisesRegex(pair.Locked, 'pair mode stays closed'):
                self.lock.check()
            self.now += waits[-1] - 1
            self.assertEqual(self.lock.left(), 1.0)
            self.now += 1
            self.lock.check()
        self.assertEqual(waits, [600, 1200, 2400, 4800, 9600, 19200, 38400, 76800, 86400, 86400])

    def test_the_count_lasts_across_a_restart_and_is_not_cleared_by_waiting(self):
        for _ in range(pair.TRIES - 1):
            self.lock.wrong()
        again = pair.Lock(self.lock.path, wall=lambda: self.now + 10 * 86400)    # a new program, ten days on
        self.assertEqual(again.wrong(), 600)

    def test_a_right_pairing_or_the_owner_clears_it(self):
        for _ in range(pair.TRIES):
            self.lock.wrong()
        self.assertGreater(self.lock.left(), 0)
        self.lock.right()
        self.assertEqual(self.lock.left(), 0)
        for _ in range(pair.TRIES - 1):
            self.assertEqual(self.lock.wrong(), 0.0)
        self.assertEqual(self.lock.wrong(), 600)             # and it counts from the start again

    def test_a_file_that_cannot_be_read_is_no_way_round_the_count(self):
        for held in ('', 'not json', '{"wrong": -1, "locks": 0, "until": 0}', '{"wrong": 0}', '[1, 2, 3]',
                     '{"wrong": 0, "locks": 0, "until": "never"}'):
            self.lock.path.write_text(held, encoding='utf-8')
            self.assertEqual(self.lock.left(), 600, held)
            self.lock.right()


class PairingTests(unittest.TestCase):
    """A master and a slave on this machine alone."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.master = os.path.join(self.folder.name, 'master')
        self.slave = os.path.join(self.folder.name, 'slave')
        os.mkdir(self.master)
        os.mkdir(self.slave)
        self.slave_key = str(pair.leader_key_file(self.slave))
        self.lock = pair.Lock(os.path.join(self.master, 'beat-pairing.json'))
        self.port = free_port()
        self.said = []

    def join(self, pin, **how):
        out = {}

        def run():
            try:
                out['leader'] = pair.join(pin, self.slave_key, '127.0.0.1', self.port, say=self.said.append,
                                          **{'window': 8, **how})
            except (pair.Wrong, ValueError) as wrong:
                out['wrong'] = wrong
        thread = threading.Thread(target=run)
        thread.start()
        return thread, out

    def lead(self, pin, **how):
        try:
            return pair.lead(pin, self.master, self.port, '127.0.0.1', say=self.said.append,
                             **{'window': 8, 'between': 0.05, 'lock': self.lock, **how})
        except pair.Wrong as wrong:
            return wrong

    def test_the_masters_pin_typed_on_the_slave_pairs_the_two(self):
        thread, out = self.join('048213')
        slave = self.lead('048213')
        thread.join()
        self.assertEqual(slave, '127.0.0.1')
        self.assertEqual(out.get('leader'), '127.0.0.1')
        master_key = pair.player_key_file('127.0.0.1', self.master)
        key = beatlink.read_key(master_key)
        self.assertEqual(key, beatlink.read_key(self.slave_key))
        self.assertEqual(len(key), 32)
        if os.name == 'posix':
            for path in (master_key, self.slave_key):
                self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        self.assertEqual(pair.players(self.master), ['127.0.0.1'])
        self.assertEqual(pair.kept(self.slave_key), '127.0.0.1')
        for words in self.said:                     # neither the key nor the PIN is said while pairing
            self.assertNotIn(key.hex()[:16], words.lower())
            self.assertNotIn('048213', words.replace(' ', ''))

    def test_the_key_a_pairing_made_seals_a_line_of_the_beat(self):
        thread, out = self.join('048213')
        self.lead('048213')
        thread.join()
        settings = lambda: {'theme': 'ember', 'theme_at': 1.0, 'brightness': 1.0, 'warp': False,
                            'warp_colour': (0, 0, 0), 'warp_turn': 0}
        with beatlink.Listener(beatlink.read_key(self.slave_key), '127.0.0.1', '127.0.0.1', 0) as listener:
            caller = beatlink.Caller(beatlink.read_key(pair.player_key_file('127.0.0.1', self.master)), '127.0.0.1',
                                     settings, port=listener.port, every=0.05)
            with caller:
                deadline = time.monotonic() + 5
                while listener.numbers()['beats'] < 3 and time.monotonic() < deadline:
                    time.sleep(0.02)
                self.assertEqual(caller.numbers()['thrown'], 0)     # the slave took them and said nothing
            self.assertGreaterEqual(listener.numbers()['beats'], 3)

    def test_a_pin_typed_wrong_pairs_nothing_and_the_fifth_wrong_try_locks_the_master(self):
        for n in range(pair.TRIES):
            thread, out = self.join('048214', tries=1)
            master = self.lead('048213', window=1.2)
            thread.join()
            self.assertIn('did not hold this PIN', str(out.get('wrong')))
            if n < pair.TRIES - 1:
                self.assertNotIsInstance(master, pair.Locked)
            self.assertEqual(pair.players(self.master), [])
            self.assertFalse(os.path.exists(self.slave_key))
        self.assertIsInstance(master, pair.Locked)
        self.assertGreater(self.lock.left(), 590)
        began = time.monotonic()                    # locked: it does not even look
        thread, out = self.join('048213', window=0.5)
        self.assertIsInstance(self.lead('048213'), pair.Locked)
        self.assertLess(time.monotonic() - began, 0.4)
        thread.join()
        self.lock.right()                           # the owner clears it, and the right PIN pairs
        thread, out = self.join('048213')
        self.assertEqual(self.lead('048213'), '127.0.0.1')
        thread.join()

    def test_a_right_pairing_clears_the_wrong_tries_before_it(self):
        thread, out = self.join('048214', tries=1)
        self.lead('048213', window=1.2)
        thread.join()
        self.assertTrue(self.lock.path.exists())
        thread, out = self.join('048213')
        self.assertEqual(self.lead('048213'), '127.0.0.1')
        thread.join()
        self.assertFalse(self.lock.path.exists())

    def test_a_slave_nobody_comes_for_stops_waiting_and_a_master_that_finds_none_stops_looking(self):
        began = time.monotonic()
        thread, out = self.join('048213', window=0.4)
        thread.join()
        self.assertIn('did not come in time', str(out.get('wrong')))
        self.assertIn('pair mode closed', str(self.lead('048213', window=0.4)))
        self.assertLess(time.monotonic() - began, 4)
        self.assertFalse(os.path.exists(self.slave_key))
        self.assertFalse(self.lock.path.exists())           # nobody guessed: nothing is counted

    def test_a_slave_set_up_again_takes_a_new_key_in_place_of_its_old_one(self):
        thread, out = self.join('048213')
        self.lead('048213')
        thread.join()
        old = beatlink.read_key(self.slave_key)
        thread, out = self.join('048213')
        self.assertEqual(self.lead('048213'), '127.0.0.1')
        thread.join()
        new = beatlink.read_key(self.slave_key)
        self.assertNotEqual(new, old)
        self.assertEqual(new, beatlink.read_key(pair.player_key_file('127.0.0.1', self.master)))
        self.assertEqual(pair.players(self.master), ['127.0.0.1'])

    def test_the_slave_never_listens_on_every_address_and_takes_only_six_digits(self):
        for bind in ('0.0.0.0', 'localhost', '', '255.255.255.255'):
            with self.assertRaises(ValueError):
                pair.join('048213', self.slave_key, bind, self.port, window=0.1)
        for pin in ('04821', '0482134', 'abcdef', ''):
            with self.assertRaises(ValueError):
                pair.join(pin, self.slave_key, '127.0.0.1', self.port, window=0.1)

    @unittest.skipUnless(os.name == 'posix', 'other loopback addresses to call from')
    def test_with_the_master_named_no_other_caller_gets_a_try(self):
        thread, out = self.join('048213', leader='127.0.0.9', window=1.0)
        time.sleep(0.2)
        with socket.socket() as other:
            other.settimeout(2)
            other.connect(('127.0.0.1', self.port))
            other.sendall(pair._write('A', pair.GROUP.pad(pair.leader_public(pair.GROUP, 77))))
            try:
                self.assertEqual(other.recv(4096), b'')     # closed: no B line for it
            except ConnectionError:
                pass
        thread.join()
        self.assertIn('did not come in time', str(out.get('wrong')))
        self.assertFalse(any('did not hold' in words for words in self.said))

    def test_something_else_on_the_port_is_left_alone_and_is_no_counted_try(self):
        with socket.socket() as other:
            other.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            other.bind(('127.0.0.1', self.port))
            other.listen(4)
            calls = []

            def serve():
                other.settimeout(0.2)
                end = time.monotonic() + 1.2
                while time.monotonic() < end:
                    try:
                        caller, _ = other.accept()
                    except OSError:
                        continue
                    with caller:
                        caller.settimeout(0.5)
                        try:
                            if caller.recv(4096):
                                calls.append(1)
                                caller.sendall(b'220 some other service\r\n')
                        except OSError:
                            pass
            thread = threading.Thread(target=serve)
            thread.start()
            master = self.lead('048213', window=1.0)
            thread.join()
        self.assertIn('no slave waited', str(master))
        self.assertEqual(len(calls), 1)                     # tried once, then left alone
        self.assertFalse(self.lock.path.exists())

    @unittest.skipUnless(os.name == 'posix', 'other loopback addresses to listen on')
    def test_the_master_finds_the_slave_on_its_network_by_itself(self):
        out = {}

        def run():
            try:
                out['leader'] = pair.join('048213', self.slave_key, '127.0.0.3', self.port, window=8)
            except pair.Wrong as wrong:
                out['wrong'] = wrong
        thread = threading.Thread(target=run)
        thread.start()
        networks = lambda: [('127.0.0.1', ipaddress.IPv4Network('127.0.0.0/29'))]
        slave = pair.lead('048213', self.master, self.port, window=8, between=0.05, lock=self.lock, networks=networks)
        thread.join()
        self.assertEqual(slave, '127.0.0.3')
        self.assertEqual(beatlink.read_key(pair.player_key_file('127.0.0.3', self.master)), beatlink.read_key(self.slave_key))
        self.assertEqual(pair.players(self.master), ['127.0.0.3'])

    def test_a_network_too_large_is_not_looked_through(self):
        networks = lambda: [('198.18.0.1', ipaddress.IPv4Network('198.18.0.0/16'))]
        with self.assertRaisesRegex(pair.Wrong, 'too large'):
            pair.lead('048213', self.master, self.port, window=0.2, lock=self.lock, networks=networks)


class RoleTests(unittest.TestCase):
    """The questions of the install (orchestratorgb/link/role.py), each PC with a folder of its own."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.master = os.path.join(self.folder.name, 'master')
        self.slave = os.path.join(self.folder.name, 'slave')
        self.port = free_port()
        self.said = []

    def run_role(self, folder, *words, answers=()):
        answers = list(answers)
        return role.main([*words, '--folder', folder], say=self.said.append, ask=lambda _: answers.pop(0))

    def test_a_pc_nobody_set_up_is_on_its_own(self):
        self.assertEqual(role.read(self.master), 'single')
        self.assertEqual(self.run_role(self.master, 'show'), 0)
        self.assertIn('on its own', self.said[-1])
        for what in ('pin', 'pair'):
            self.assertEqual(self.run_role(self.master, what), 2)

    def test_the_questions_single(self):
        self.assertEqual(self.run_role(self.master, answers=['x', '1']), 0)
        self.assertEqual(role.read(self.master), 'single')
        self.assertIsNone(pair.own_pin(self.master))

    def test_the_questions_master_who_sets_their_own_pin_and_may_see_it_again(self):
        answers = ['2', 'm', '123456', '04821', '048213', '048214', '048 213', '048-213']
        self.assertEqual(self.run_role(self.master, answers=answers), 0)
        self.assertEqual(role.read(self.master), 'master')
        self.assertEqual(pair.own_pin(self.master), '048213')
        self.assertTrue(any('first anyone would try' in words for words in self.said))
        self.assertTrue(any('Six digits' in words for words in self.said))
        self.assertTrue(any('not the same' in words for words in self.said))
        self.said.clear()
        self.assertEqual(self.run_role(self.master, 'pin'), 0)
        self.assertIn('048 213', self.said[-1])
        self.assertEqual(self.run_role(self.master, 'show'), 0)
        self.assertIn('no slave paired yet', self.said[-1])

    def test_a_master_may_have_a_pin_made_for_it_and_change_it(self):
        self.assertEqual(self.run_role(self.master, answers=['2', 'M', '']), 0)
        first = pair.own_pin(self.master)
        self.assertRegex(first, r'^[0-9]{6}$')
        self.assertEqual(self.run_role(self.master, 'pin', '--new', '--pin', '771204'), 0)
        self.assertEqual(pair.own_pin(self.master), '771204')
        self.assertEqual(self.run_role(self.master, 'pin', '--new', '--pin', '111111'), 2)
        self.assertEqual(pair.own_pin(self.master), '771204')

    def test_master_and_slave_set_up_without_the_questions_and_paired(self):
        self.assertEqual(self.run_role(self.master, '--master', '--pin', '048213'), 0)
        result = {}
        slave = threading.Thread(target=lambda: result.setdefault('slave', self.run_role(
            self.slave, '--slave', '--pin', '048 213', '--bind', '127.0.0.1', '--port', str(self.port))))
        slave.start()
        deadline = time.monotonic() + 5
        while not any('waiting for the master' in words for words in self.said) and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertEqual(self.run_role(self.master, 'pair', '--slave-address', '127.0.0.1', '--port', str(self.port)), 0)
        slave.join(10)
        self.assertEqual(result.get('slave'), 0)
        self.assertEqual(role.read(self.slave), 'slave')
        key = beatlink.read_key(pair.leader_key_file(self.slave))
        self.assertEqual(key, beatlink.read_key(pair.player_key_file('127.0.0.1', self.master)))
        for words in self.said:
            self.assertNotIn(key.hex()[:16], words.lower())
        self.said.clear()
        self.run_role(self.master, 'show')
        self.assertIn('1 slave: 127.0.0.1', self.said[-1])
        self.run_role(self.slave, 'show')
        self.assertIn('slave of the master at 127.0.0.1', self.said[-1])

    def test_a_slave_that_is_not_paired_stays_what_it_was(self):
        self.assertEqual(role.be_single(self.slave, say=self.said.append), None)
        with self.assertRaises(pair.Wrong):
            role.be_slave('048213', self.slave, bind='127.0.0.1', port=self.port, window=0.3, say=self.said.append)
        self.assertEqual(role.read(self.slave), 'single')

    def test_the_wait_after_wrong_tries_is_said_and_can_be_cleared_on_the_master(self):
        self.run_role(self.master, '--master', '--pin', '048213')
        lock = pair.Lock(os.path.join(self.master, 'beat-pairing.json'))
        for _ in range(pair.TRIES):
            lock.wrong()
        self.assertEqual(self.run_role(self.master, 'pair', '--slave-address', '127.0.0.1', '--port', str(self.port)), 2)
        self.assertIn('pair mode stays closed for another 10 minutes', self.said[-1])
        self.run_role(self.master, 'show')
        self.assertIn('unlock', self.said[-1])
        self.assertEqual(self.run_role(self.master, 'unlock'), 0)
        self.assertEqual(lock.left(), 0)


if __name__ == '__main__':
    unittest.main()
