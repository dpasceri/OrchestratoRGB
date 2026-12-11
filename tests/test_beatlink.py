"""The beat's sealed line (orchestratorgb/link/beatlink.py), on this machine alone: 127.0.0.1 and ports
the system picks. No other address is opened, and nothing of the app runs.

The line goes one way: a player says nothing, and a leader throws away
unread whatever one sends. Much of this file holds that: no test here may read a
player's line as a message, because nothing in the project can.

Each test makes keys of its own, which live in memory or in a file of a folder that is
gone after it. A test that reads the handshake off the wire keeps the bytes in memory and
says only numbers: the kinds of what was offered and agreed, never the bytes.
"""
import contextlib
import json
import os
import shutil
import socket
import ssl
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
import unittest.mock
from unittest import mock

from orchestratorgb.link import beat, beatlink

LOOP = '127.0.0.1'
NOWHERE = '127.0.0.2'       # a loopback address only compared, never opened: "the leader" no caller here is
QUICK = dict(handshake=0.4, quiet=0.5)                                           # a listener's, for tests
CALLS = dict(every=0.05, pause=0.1, connect=0.5, handshake=0.4, dead=0.5, send=0.5)      # a caller's
SHA256_SUITES = ('TLS_CHACHA20_POLY1305_SHA256', 'TLS_AES_128_GCM_SHA256')
# The groups TLS 1.3 makes a fresh key exchange with (IANA's numbers): any of them is one.
FRESH_GROUPS = {0x0017: 'secp256r1', 0x0018: 'secp384r1', 0x0019: 'secp521r1', 0x001D: 'X25519', 0x001E: 'X448',
                0x0100: 'ffdhe2048', 0x0101: 'ffdhe3072', 0x0102: 'ffdhe4096', 0x11EB: 'SecP256r1MLKEM768',
                0x11EC: 'X25519MLKEM768', 0x11ED: 'SecP384r1MLKEM1024'}
WANTED = {'theme': 'firefly', 'theme_at': 1234.5, 'brightness': 0.5, 'warp': True, 'warp_colour': (255, 0, 130),
          'warp_turn': -2}


def settings():
    return dict(WANTED)


def handed_on():
    return dict(WANTED, version=beatlink.__version__, warp_picture=None)


def wait_for(condition, seconds=3.0):
    """True as soon as condition() is, False when `seconds` pass first."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.01)
    return bool(condition())


class OwnedLock:
    """A lock that knows which thread holds it (threading.Lock does not say)."""

    def __init__(self):
        self._lock, self.owner = threading.Lock(), None

    def acquire(self, blocking=True, timeout=-1):
        taken = self._lock.acquire(blocking, timeout)
        if taken:
            self.owner = threading.get_ident()
        return taken

    def release(self):
        self.owner = None
        self._lock.release()

    def locked(self):
        return self._lock.locked()

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *exc):
        self.release()


def sealed(port, key, timeout=2.0):
    """A leader by hand: a line to the listener at `port`, sealed with `key`."""
    raw = socket.create_connection((LOOP, port), timeout=timeout)
    try:
        return beatlink.leader_context(key).wrap_socket(raw)
    except BaseException:
        raw.close()
        raise


def closed(sock, seconds=2.0):
    """True when the other side closes `sock` within `seconds`, whatever it sent before."""
    sock.settimeout(seconds)
    end = time.monotonic() + seconds
    try:
        while time.monotonic() < end:
            if not sock.recv(4096):
                return True
    except TimeoutError:
        return False
    except OSError:                         # reset, or the seal's own ending
        return True
    return False


def says_nothing(sock, seconds=0.3):
    """True when not one byte comes from the other side for `seconds`. A line that is
    closed says so by ending, which is not nothing."""
    sock.settimeout(seconds)
    try:
        sock.recv(4096)
        return False
    except TimeoutError:
        return True
    except OSError:
        return False


def read_lines(tls, count, seconds=2.0):
    """The next `count` lines from a sealed line."""
    tls.settimeout(seconds)
    held = b''
    while held.count(b'\n') < count:
        data = tls.recv(4096)
        if not data:
            break
        held += data
    return [line + b'\n' for line in held.split(b'\n')[:count]]


def a_beat(number, show=1000.0):
    return beat.beat(number, show, 0.0, 'ember', 990.0, 1.0, False, (0, 0, 0), 0, '1.0.0')


def client_hello(key):
    """The first bytes a leader sends, made without a network."""
    incoming, outgoing = ssl.MemoryBIO(), ssl.MemoryBIO()
    tls = beatlink.leader_context(key).wrap_bio(incoming, outgoing)
    with contextlib.suppress(ssl.SSLWantReadError):
        tls.do_handshake()
    return outgoing.read()


def hello_parts(data):
    """(handshake kind, {extension number: its bytes}) of the first handshake message in
    `data`: kind 1 is the caller's hello, 2 the answer to it."""
    if len(data) < 9 or data[0] != 22:
        raise AssertionError('not a handshake record')
    length = struct.unpack('>H', data[3:5])[0]
    message = data[5:5 + length]
    kind, size = message[0], int.from_bytes(message[1:4], 'big')
    body = message[4:4 + size]
    at = 2 + 32                                         # its version and its random bytes
    at += 1 + body[at]                                  # the session id
    if kind == 1:
        at += 2 + struct.unpack('>H', body[at:at + 2])[0]       # the ciphers offered
        at += 1 + body[at]                                      # the compressions
    else:
        at += 2 + 1                                             # the cipher and the compression chosen
    end = at + 2 + struct.unpack('>H', body[at:at + 2])[0]
    at += 2
    parts = {}
    while at < end:
        number, size = struct.unpack('>HH', body[at:at + 4])
        parts[number] = body[at + 4:at + 4 + size]
        at += 4 + size
    return kind, parts


class Relay:
    """Passes bytes both ways between one caller and the listener at `port`, on this
    machine, and keeps the first few thousand each way in memory."""

    def __init__(self, port):
        self.server = socket.create_server((LOOP, 0))
        self.port = self.server.getsockname()[1]
        self.up, self.down = bytearray(), bytearray()
        self.target = port
        self.ends, self.passing = [], []
        self.taking = threading.Thread(target=self._take, daemon=True)
        self.taking.start()

    def _take(self):
        caller, _ = self.server.accept()
        listener = socket.create_connection((LOOP, self.target))
        self.ends += [caller, listener]
        for args in ((caller, listener, self.up), (listener, caller, self.down)):
            self.passing.append(threading.Thread(target=self._pass, args=args, daemon=True))
            self.passing[-1].start()

    @staticmethod
    def _pass(source, sink, kept):
        try:
            while True:
                data = source.recv(65536)
                if not data:
                    break
                if len(kept) < 16384:
                    kept += data
                sink.sendall(data)
        except OSError:
            pass
        finally:
            with contextlib.suppress(OSError):
                sink.shutdown(socket.SHUT_WR)

    def close(self):
        self.taking.join(2.0)
        for thread in self.passing:
            thread.join(2.0)
        for sock in self.ends + [self.server]:
            sock.close()


class FakePlayer:
    """A player by hand, on this machine: takes callers with the key (or with `context`)
    and plays `script(tls)` on each line, then closes it."""

    def __init__(self, key, script, context=None, seal=True):
        self.server = socket.create_server((LOOP, 0))
        self.server.settimeout(0.1)
        self.port = self.server.getsockname()[1]
        self.context = context or beatlink.player_context(key)
        self.script, self.seal = script, seal
        self.lines, self.failed = 0, 0
        self.held = []
        self.stopping = threading.Event()
        self.thread = threading.Thread(target=self._take, daemon=True)
        self.thread.start()

    def _take(self):
        while not self.stopping.is_set():
            try:
                raw, _ = self.server.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            raw.settimeout(2.0)
            if not self.seal:
                self.held.append(raw)           # takes the call and says nothing, ever
                continue
            try:
                tls = self.context.wrap_socket(raw, server_side=True)
            except OSError:
                self.failed += 1
                raw.close()
                continue
            self.lines += 1
            try:
                self.script(tls)
            except OSError:
                pass
            finally:
                tls.close()

    def close(self):
        self.stopping.set()
        self.thread.join()
        self.server.close()
        for raw in self.held:
            raw.close()


# The key ----------------------------------------------------------------------------------

class KeyFileTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.folder.name, 'player.key')

    def tearDown(self):
        self.folder.cleanup()

    def test_a_key_is_32_random_bytes_and_no_two_are_alike(self):
        keys = {beatlink.new_key() for _ in range(100)}
        self.assertEqual(len(keys), 100)
        self.assertEqual({len(key) for key in keys}, {32})

    def test_a_key_file_reads_back_and_is_its_owners_alone(self):
        key = beatlink.new_key()
        beatlink.write_key(self.path, key)
        self.assertEqual(beatlink.read_key(self.path), key)
        with open(self.path, 'rb') as file:
            held = file.read()
        self.assertEqual(len(held), 65)
        self.assertTrue(held.endswith(b'\n'))
        if os.name == 'posix':
            self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o600)

    def test_a_key_file_is_its_owners_alone_whatever_the_umask(self):
        if os.name != 'posix':
            self.skipTest('a file mode is POSIX')
        was = os.umask(0o000)
        try:
            beatlink.write_key(self.path, beatlink.new_key())
        finally:
            os.umask(was)
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o600)

    def test_a_key_file_is_never_written_over(self):
        key = beatlink.new_key()
        beatlink.write_key(self.path, key)
        with self.assertRaisesRegex(beatlink.KeyFileError, 'never written over'):
            beatlink.write_key(self.path, beatlink.new_key())
        self.assertEqual(beatlink.read_key(self.path), key)

    def test_a_key_file_others_may_read_or_change_is_refused(self):
        if os.name != 'posix':
            self.skipTest('Windows keeps no such modes: orchestratorgb/link/private.py is to see to it there')
        beatlink.write_key(self.path, beatlink.new_key())
        for mode in (0o640, 0o604, 0o620, 0o602, 0o644, 0o666):
            with self.subTest(mode=f'{mode:o}'):
                os.chmod(self.path, mode)
                with self.assertRaisesRegex(beatlink.KeyFileError, f'others may read or change .*{mode:03o}'):
                    beatlink.read_key(self.path)
        os.chmod(self.path, 0o400)                       # its owner's alone, and only for reading: fine
        self.assertEqual(len(beatlink.read_key(self.path)), 32)

    def test_a_file_that_holds_no_key_is_refused_without_saying_what_it_holds(self):
        for held in (b'', b'\n', b'ab' * 31 + b'\n', b'ab' * 33 + b'\n', b'zz' * 32 + b'\n',
                     b'ab' * 32 + b'\nmore', b'ab' * 32 + b' ' * 200, bytes(range(32))):
            with self.subTest(size=len(held)):
                with contextlib.suppress(FileNotFoundError):
                    os.unlink(self.path)
                descriptor = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                os.write(descriptor, held)
                os.close(descriptor)
                with self.assertRaisesRegex(beatlink.KeyFileError, 'does not hold a key') as refused:
                    beatlink.read_key(self.path)
                if held.strip():
                    self.assertNotIn(held.strip()[:8].decode('latin-1'), str(refused.exception))

    def test_a_pipe_is_refused_at_once(self):
        if not hasattr(os, 'mkfifo'):
            self.skipTest('no pipes made by name here')
        os.mkfifo(self.path, 0o600)
        began = time.monotonic()
        with self.assertRaisesRegex(beatlink.KeyFileError, 'not a plain file'):
            beatlink.read_key(self.path)
        self.assertLess(time.monotonic() - began, 1.0)

    def test_no_file_is_refused(self):
        with self.assertRaisesRegex(beatlink.KeyFileError, 'there is no key file'):
            beatlink.read_key(self.path)

    def test_newkey_says_where_the_key_is_and_never_the_key(self):
        said = []
        self.assertEqual(beatlink.main(['newkey', self.path], say=said.append), 0)
        key = beatlink.read_key(self.path)
        self.assertIn(self.path, said[0])
        for word in said:
            self.assertNotIn(key.hex()[:16], word)
            self.assertNotIn(key.hex()[:16].upper(), word)
        said.clear()
        self.assertEqual(beatlink.main(['newkey', self.path], say=said.append), 2)       # never written over
        self.assertIn('never written over', said[0])
        self.assertEqual(beatlink.read_key(self.path), key)

    def test_a_carried_key_is_kept_as_a_key_file_and_never_said(self):
        key = beatlink.new_key()
        carried = os.path.join(self.folder.name, 'carried.txt')
        with open(carried, 'wb') as file:           # as a stick's file is: anyone may read it
            file.write(key.hex().upper().encode('ascii') + b'\r\n')
        os.chmod(carried, 0o644)
        said = []
        self.assertEqual(beatlink.main(['takekey', carried, self.path], say=said.append), 0)
        self.assertEqual(beatlink.read_key(self.path), key)
        self.assertTrue(os.path.exists(carried))    # deleting it is the owner's
        self.assertIn('delete', said[0])
        for word in said:
            self.assertNotIn(key.hex()[:16], word.lower())
        said.clear()
        self.assertEqual(beatlink.main(['takekey', carried, self.path], say=said.append), 2)     # never written over
        self.assertIn('never written over', said[0])
        for held in (b'', b'not a key\n', b'ab' * 31 + b'\n', b'ab' * 33 + b'\n', b'x' * 5000):
            with open(carried, 'wb') as file:
                file.write(held)
            other = os.path.join(self.folder.name, 'other.key')
            with self.assertRaisesRegex(beatlink.KeyFileError, 'does not hold a key') as refused:
                beatlink.take_key(carried, other)
            self.assertNotIn('not a key', str(refused.exception).replace('does not hold a key', ''))
            self.assertFalse(os.path.exists(other))
        with self.assertRaisesRegex(beatlink.KeyFileError, 'not a plain file'):
            beatlink.take_key(self.folder.name, os.path.join(self.folder.name, 'other.key'))

    def test_where_a_mode_means_nothing_the_key_file_goes_through_private(self):
        # Windows' way through the code, walked here with private.py's own Linux half:
        # the file is made by write_private and read only when is_private says so.
        from orchestratorgb.link import private
        key = beatlink.new_key()
        with mock.patch.object(beatlink, 'WINDOWS', True):
            beatlink.write_key(self.path, key)
            self.assertTrue(private.is_private(self.path))
            self.assertEqual(beatlink.read_key(self.path), key)
            with self.assertRaisesRegex(beatlink.KeyFileError, 'never written over'):
                beatlink.write_key(self.path, beatlink.new_key())
            self.assertEqual(beatlink.read_key(self.path), key)
            if os.name == 'posix':
                os.chmod(self.path, 0o640)
                with self.assertRaisesRegex(beatlink.KeyFileError, 'others may read') as refused:
                    beatlink.read_key(self.path)
                self.assertNotIn(key.hex()[:16], str(refused.exception))
            with mock.patch.object(private, 'is_private', side_effect=OSError('no')):
                with self.assertRaisesRegex(beatlink.KeyFileError, 'would not say who may read'):
                    beatlink.read_key(self.path)

    def test_the_leader_goes_on_calling_when_one_call_fails_in_a_way_nobody_foresaw(self):
        calls = []
        caller = beatlink.Caller(beatlink.new_key(), '127.0.0.1', lambda: {}, port=1, pause=0.01)

        def call():
            calls.append(1)
            if len(calls) == 1:
                raise RuntimeError('a fault of ours')
            return 'nothing listens there'
        caller._call = call
        with caller:
            deadline = time.monotonic() + 2
            while len(calls) < 3 and time.monotonic() < deadline:
                time.sleep(0.01)
        self.assertGreaterEqual(len(calls), 3)
        self.assertEqual(caller.numbers()['ended'].get('the caller failed'), 1)

    def test_a_key_is_32_bytes_and_nothing_else_seals(self):
        for wrong in (b'', b'x' * 31, b'x' * 33, 'x' * 32, None, bytearray(32)):
            for context in (beatlink.player_context, beatlink.leader_context):
                with self.subTest(context=context.__name__, wrong=type(wrong).__name__), self.assertRaises(ValueError):
                    context(wrong)


# Addresses -----------------------------------------------------------------------------------

class AddressTests(unittest.TestCase):
    def test_one_address_must_be_given_and_never_every_address(self):
        key = beatlink.new_key()
        for wrong in ('0.0.0.0', '', ' ', 'localhost', '::1', '::', '224.0.0.1', '255.255.255.255', None, 7,
                      '127.0.0.1 ', '127.1', 'http://127.0.0.1'):
            with self.subTest(address=wrong):
                with self.assertRaises(ValueError):
                    beatlink.Listener(key, wrong, LOOP)
                with self.assertRaises(ValueError):
                    beatlink.Listener(key, LOOP, wrong)
                with self.assertRaises(ValueError):
                    beatlink.Caller(key, wrong, settings)

    def test_ports(self):
        key = beatlink.new_key()
        self.assertEqual(beatlink.Listener(key, LOOP, LOOP).port, 27610)
        self.assertEqual(beatlink.Caller(key, LOOP, settings).port, 27610)
        for wrong in (-1, 65536, '27610', 1.0, True):
            with self.subTest(port=wrong), self.assertRaises(ValueError):
                beatlink.Listener(key, LOOP, LOOP, port=wrong)
        with self.assertRaises(ValueError):
            beatlink.Caller(key, LOOP, settings, port=0)     # a leader calls a port, it picks none

    def test_the_command_refuses_every_address_too(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, 'player.key')
        beatlink.write_key(path, beatlink.new_key())
        said = []
        self.assertEqual(beatlink.main(['listen', '--key', path, '--bind', '0.0.0.0', '--leader', LOOP],
                                       say=said.append), 2)
        self.assertIn('not every address', said[-1])
        self.assertEqual(beatlink.main(['call', '--key', path, '--player', '0.0.0.0'], say=said.append), 2)


# The seal -----------------------------------------------------------------------------------

class SealTests(unittest.TestCase):
    def setUp(self):
        self.key = beatlink.new_key()
        self.listener = beatlink.Listener(self.key, LOOP, LOOP, port=0, **QUICK).start()
        self.addCleanup(self.listener.stop)

    def refused(self, why):
        return self.listener.numbers()['refused'].get(why, 0)

    def test_the_two_sides_agree_on_tls_1_3_the_key_and_a_fresh_key_exchange(self):
        tls = sealed(self.listener.port, self.key)
        version, cipher, used = tls.version(), tls.cipher(), tls.session_reused
        tls.close()
        self.assertEqual(version, 'TLSv1.3')
        self.assertIn(cipher[0], SHA256_SUITES)
        self.assertEqual(cipher[1], 'TLSv1.3')
        self.assertTrue(used)                           # the key was what opened it
        # The same off the wire, between a real leader and the listener.
        relay = Relay(self.listener.port)
        self.addCleanup(relay.close)
        with beatlink.Caller(self.key, LOOP, settings, port=relay.port, **CALLS) as caller:
            self.assertTrue(wait_for(lambda: self.listener.numbers()['beats'] >= 2))
        kind, offered = hello_parts(bytes(relay.up))
        self.assertEqual(kind, 1)
        self.assertIn(41, offered)                      # the key ...
        self.assertEqual(list(offered[45][1:]), [1])    # ... offered with a fresh exchange (psk_dhe_ke) and no other way
        self.assertIn(51, offered)
        kind, agreed = hello_parts(bytes(relay.down))
        self.assertEqual(kind, 2)
        self.assertEqual(struct.unpack('>H', agreed[43])[0], 0x0304)        # TLS 1.3
        self.assertEqual(struct.unpack('>H', agreed[41])[0], 0)             # the key taken ...
        group = struct.unpack('>H', agreed[51][:2])[0]                      # ... with a fresh exchange beside it
        self.assertIn(group, FRESH_GROUPS)
        self.assertGreater(len(agreed[51]), 4 + 32)                         # and the player's half of it there

    def test_no_key_of_a_line_is_written_out_even_when_the_environment_asks_for_it(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        log = os.path.join(folder.name, 'keys.log')
        with unittest.mock.patch.dict(os.environ, {'SSLKEYLOGFILE': log}):
            self.assertIsNone(beatlink.player_context(self.key).keylog_filename)
            with beatlink.Listener(self.key, LOOP, LOOP, port=0, **QUICK) as listener:
                tls = sealed(listener.port, self.key)
                self.assertTrue(tls.session_reused)
                tls.close()
        self.assertFalse(os.path.exists(log))

    def test_another_key_gets_no_further_than_the_handshake(self):
        with beatlink.Caller(beatlink.new_key(), LOOP, settings, port=self.listener.port, **CALLS) as caller:
            self.assertTrue(wait_for(lambda: self.refused('the handshake failed') >= 2))
            numbers = caller.numbers()
        self.assertEqual((numbers['lines'], numbers['beats'], numbers['thrown']), (0, 0, 0))
        self.assertIn('the handshake failed', numbers['ended'])
        heard = self.listener.numbers()
        self.assertEqual((heard['lines'], heard['beats'], heard['settings']), (0, 0, None))

    def test_a_caller_with_no_key_gets_no_further(self):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        raw = socket.create_connection((LOOP, self.listener.port), timeout=2)
        with self.assertRaises(OSError):
            context.wrap_socket(raw)
        raw.close()
        self.assertTrue(wait_for(lambda: self.refused('the handshake failed') == 1))
        self.assertEqual(self.listener.numbers()['lines'], 0)

    def test_tls_1_2_is_refused_even_with_the_key(self):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        context.maximum_version = ssl.TLSVersion.TLSv1_2
        context.set_ciphers('PSK')
        context.set_psk_client_callback(lambda hint: (beatlink.IDENTITY, self.key))
        raw = socket.create_connection((LOOP, self.listener.port), timeout=2)
        with self.assertRaises(OSError):
            context.wrap_socket(raw)
        raw.close()
        self.assertTrue(wait_for(lambda: self.refused('the handshake failed') == 1))
        self.assertEqual(self.listener.numbers()['lines'], 0)

    def test_a_caller_in_plain_text_gets_nothing(self):
        raw = socket.create_connection((LOOP, self.listener.port), timeout=2)
        raw.sendall(a_beat(1) + a_beat(2))
        raw.settimeout(2)
        answer = b''
        with contextlib.suppress(OSError):
            while chunk := raw.recv(4096):
                answer += chunk
        raw.close()
        self.assertNotIn(b'{', answer)                  # at most the seal's own alert, never a message
        self.assertTrue(wait_for(lambda: self.refused('the handshake failed') == 1))
        self.assertEqual(self.listener.numbers()['beats'], 0)

    def test_a_caller_from_another_address_is_closed_before_a_byte_is_read(self):
        with beatlink.Listener(self.key, LOOP, NOWHERE, port=0, **QUICK) as listener:
            raw = socket.create_connection((LOOP, listener.port), timeout=2)
            with contextlib.suppress(OSError):          # it may be closed before this is even sent
                raw.sendall(client_hello(self.key))
            self.assertTrue(closed(raw))
            raw.close()
            with beatlink.Caller(self.key, LOOP, settings, port=listener.port, **CALLS) as caller:
                self.assertTrue(wait_for(lambda: caller.numbers()['ended'].get('the handshake failed', 0) >= 2))
            numbers = listener.numbers()
        self.assertGreaterEqual(numbers['refused']["not the leader's address"], 3)
        self.assertEqual(set(numbers['refused']), {"not the leader's address"})
        self.assertEqual(numbers['lines'], 0)

    def test_the_leader_refuses_a_player_that_shows_a_certificate_instead_of_the_key(self):
        if not shutil.which('openssl'):
            self.skipTest('no openssl here to make a certificate with')
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        made = os.path.join(folder.name, 'made.key'), os.path.join(folder.name, 'made.pem')
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:P-256',
                        '-nodes', '-subj', '/CN=not-the-player', '-days', '1', '-keyout', made[0], '-out', made[1]],
                       check=True, capture_output=True, timeout=30)
        for knows_the_key in (False, True):
            with self.subTest(knows_the_key=knows_the_key):
                context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                context.minimum_version = ssl.TLSVersion.TLSv1_3
                context.load_cert_chain(made[1], made[0])
                if knows_the_key:       # a certificate beside the key: OpenSSL then declines the key itself
                    context.set_psk_server_callback(lambda identity: self.key)
                heard = []
                impostor = FakePlayer(self.key, lambda tls: heard.append(tls.recv(4096)), context=context)
                self.addCleanup(impostor.close)
                with beatlink.Caller(self.key, LOOP, settings, port=impostor.port, **CALLS) as caller:
                    self.assertTrue(wait_for(lambda: caller.numbers()['ended'].get('the handshake failed', 0) >= 2))
                    numbers = caller.numbers()
                self.assertEqual((numbers['lines'], numbers['beats']), (0, 0))
                self.assertEqual((impostor.lines, heard), (0, []))


# The line -----------------------------------------------------------------------------------

class LineTests(unittest.TestCase):
    def setUp(self):
        self.key = beatlink.new_key()
        self.handed = []
        self.listener = beatlink.Listener(self.key, LOOP, LOOP, port=0, hand_on=self.handed.append, **QUICK).start()
        self.addCleanup(self.listener.stop)

    def caller(self, **more):
        caller = beatlink.Caller(self.key, LOOP, settings, port=self.listener.port, **dict(CALLS, **more))
        self.addCleanup(caller.stop)
        return caller.start()

    def ended(self, why):
        return self.listener.numbers()['ended'].get(why, 0)

    def beats(self):
        return self.listener.numbers()['beats']

    def test_beats_are_taken_the_settings_handed_on_the_players_clock_follows_and_nothing_comes_back(self):
        caller = self.caller()
        self.assertTrue(wait_for(lambda: self.beats() >= 30))
        numbers, heard = caller.numbers(), self.listener.numbers()
        # one machine, one stopwatch: the player's number is the leader's own offset, less the
        # beat's way here, which nothing takes away (no beat says its trip)
        error = self.listener.clock.number - (caller.show.began - caller.show.started)
        self.assertLessEqual(error, 1e-9)
        self.assertLess(abs(error), 0.002)
        self.assertEqual(numbers['thrown'], 0)          # the player said nothing: not one byte came from it
        self.assertTrue(numbers['live'])
        self.assertGreaterEqual(heard['beats'], 30)
        self.assertEqual((heard['missed'], heard['stale'], heard['lines']), (0, 0, 1))
        self.assertTrue(heard['live'])
        self.assertEqual(heard['settings'], handed_on())
        self.assertEqual(self.handed, [handed_on()])    # handed on once: they did not change
        self.assertEqual(heard['refused'], {})

    def test_a_player_never_says_a_word_whatever_it_is_sent(self):
        tls = sealed(self.listener.port, self.key)
        tls.sendall(a_beat(1) + a_beat(2) + a_beat(2) + a_beat(1))      # good beats, one twice, one out of order
        self.assertTrue(wait_for(lambda: self.beats() == 2 and self.listener.numbers()['stale'] == 2))
        self.assertTrue(says_nothing(tls))
        tls.sendall(b'{"name":"hello"}\n')                              # what older code answers ends the line, unanswered
        tls.settimeout(2.0)
        self.assertEqual(tls.recv(4096), b'')                           # the end, and not a byte before it
        tls.close()

    def test_a_message_the_rules_refuse_closes_the_line_at_once(self):
        seen = {}
        for what, sent, why in (
                ('an unknown name', b'{"name":"poke"}\n', 'broke a rule: an unknown name'),
                ('a field too many', b'{"name":"forget","device":"AB12-3","file":"x"}\n', 'broke a rule: a field too many'),
                ("an echo, which was the player's and is nobody's now", b'{"name":"echo","number":1,"show":2.0}\n', 'broke a rule: an unknown name'),
                ('a hello, which used to be answered', b'{"name":"hello"}\n', 'broke a rule: an unknown name'),
                ('a question for its map, which used to be answered', b'{"name":"ask"}\n', 'broke a rule: an unknown name'),
                ('an order for a map it was given none of', beat.entry('AB12-3', 'front-2', 'out', 0, 'outer'),
                 'broke a rule: entry: this player has no map'),
                ('a line too long', b'{"name":"beat","x":"' + b'a' * 5000, 'broke a rule: longer than 4096 bytes')):
            with self.subTest(what):
                seen[why] = seen.get(why, 0) + 1
                tls = sealed(self.listener.port, self.key)
                began = time.monotonic()
                tls.sendall(sent)
                self.assertTrue(closed(tls))
                self.assertLess(time.monotonic() - began, 0.3)          # at once, not when it went quiet
                tls.close()
                self.assertTrue(wait_for(lambda: self.ended(why) == seen[why]))
        self.assertIsNone(self.listener.settings)

    def test_more_than_forty_messages_in_a_second_close_the_line(self):
        tls = sealed(self.listener.port, self.key)
        tls.sendall(b''.join(a_beat(number) for number in range(1, 42)))
        self.assertTrue(closed(tls))
        tls.close()
        self.assertTrue(wait_for(lambda: self.ended('more than 40 messages in a second') == 1))
        self.assertEqual(self.beats(), 40)

    def test_callers_that_say_nothing_say_it_slowly_or_never_finish_are_dropped_and_hold_no_one_up(self):
        hello = client_hello(self.key)
        silent = socket.create_connection((LOOP, self.listener.port))
        stuck = socket.create_connection((LOOP, self.listener.port))
        stuck.sendall(hello)                                    # all of its hello, then nothing more
        slow = socket.create_connection((LOOP, self.listener.port))
        dripping = threading.Event()

        def drip():
            with contextlib.suppress(OSError):
                for byte in hello:
                    slow.sendall(bytes((byte,)))
                    if dripping.wait(0.03):
                        return
        threading.Thread(target=drip, daemon=True).start()
        self.assertTrue(wait_for(lambda: self.listener.numbers()['waiting'] == 3))
        began = time.monotonic()
        caller = self.caller()                                  # the leader comes in beside the three
        self.assertTrue(wait_for(lambda: self.beats() >= 3, seconds=1.0))
        self.assertLess(time.monotonic() - began, 0.35)
        for sock in (silent, stuck, slow):
            self.assertTrue(closed(sock))
            sock.close()
        dripping.set()
        # A refusal is counted just after its line is closed, and the waiting room let go of
        # just after that: read the count once all three have left the room. Read as soon
        # as the last line closed, it can be one short under load.
        self.assertTrue(wait_for(lambda: self.listener.numbers()['waiting'] == 0))
        self.assertEqual(self.listener.numbers()['refused'], {'the handshake took too long': 3})
        self.assertTrue(caller.numbers()['live'])

    def test_more_callers_than_the_waiting_room_holds_are_closed_at_once(self):
        waiting = [socket.create_connection((LOOP, self.listener.port)) for _ in range(beatlink.WAITING)]
        self.assertTrue(wait_for(lambda: self.listener.numbers()['waiting'] == beatlink.WAITING))
        one_more = socket.create_connection((LOOP, self.listener.port))
        began = time.monotonic()
        self.assertTrue(closed(one_more))
        self.assertLess(time.monotonic() - began, 0.3)
        for sock in waiting + [one_more]:
            sock.close()
        self.assertTrue(wait_for(lambda: self.listener.numbers()['refused'].get('too many callers waiting') == 1))

    def test_a_sealed_caller_that_says_a_line_slowly_is_dropped(self):
        tls = sealed(self.listener.port, self.key)
        began = time.monotonic()
        done = threading.Event()

        def drip():
            with contextlib.suppress(OSError):
                for byte in a_beat(1):                          # a byte every tenth of a second
                    tls.sendall(bytes((byte,)))
                    if done.wait(0.1):
                        return
        dripping = threading.Thread(target=drip, daemon=True)
        dripping.start()
        self.assertTrue(wait_for(lambda: self.ended('nothing whole came for 0.5 s') == 1))
        self.assertLess(time.monotonic() - began, 0.8)
        done.set()
        dripping.join()
        tls.close()
        self.assertEqual(self.beats(), 0)

    def test_a_second_caller_cannot_take_a_live_line_over(self):
        first = self.caller()
        self.assertTrue(wait_for(lambda: self.beats() >= 3))
        second = self.caller()
        self.assertTrue(wait_for(lambda: self.listener.numbers()['refused'].get('a line is live', 0) >= 3))
        beats = self.beats()
        time.sleep(0.2)
        self.assertGreater(self.beats(), beats)                 # the first line goes on, untouched
        self.assertEqual((first.numbers()['lines'], second.numbers()['lines'], second.numbers()['beats']), (1, 0, 0))
        self.assertEqual(self.listener.numbers()['lines'], 1)

    def test_a_leader_that_restarted_gets_back_in_at_once(self):
        first = self.caller()
        self.assertTrue(wait_for(lambda: self.beats() >= 3))
        first.stop()
        began, beats = time.monotonic(), self.beats()
        self.caller()
        self.assertTrue(wait_for(lambda: self.listener.numbers()['lines'] == 2 and self.beats() > beats))
        self.assertLess(time.monotonic() - began, 0.3)
        self.assertEqual(self.ended('the leader hung up') + self.ended('the line broke'), 1)     # its old line ended with it

    def test_a_leader_whose_line_was_left_hanging_gets_back_in_within_a_few_seconds(self):
        """With the times the line really runs with: QUIET 2 s, PAUSE 1 s."""
        with beatlink.Listener(self.key, LOOP, LOOP, port=0) as listener:
            hanging = sealed(listener.port, self.key)           # a leader that will go dark, line and all
            hanging.sendall(a_beat(1))
            self.assertTrue(wait_for(lambda: listener.numbers()['beats'] == 1))
            began = time.monotonic()
            with beatlink.Caller(self.key, LOOP, settings, port=listener.port):
                self.assertTrue(wait_for(lambda: listener.numbers()['lines'] == 2, seconds=6.0))
                took = time.monotonic() - began
            numbers = listener.numbers()
            hanging.close()
        self.assertLess(took, beatlink.QUIET + beatlink.PAUSE + 0.5)
        self.assertEqual(numbers['ended'].get('nothing whole came for 2 s'), 1)
        self.assertGreaterEqual(numbers['refused'].get('a line is live', 0), 1)
        self.assertEqual(numbers['lines'], 2)

    def test_the_leader_calls_again_after_the_listener_was_stopped_and_started(self):
        # Made-up clocks for the beats: the leader's show time and the player's stopwatch both
        # stand still, so every beat reads the same number however late a busy machine hands
        # it over (on the real clocks a 1 ms bound can fail so: a reading 1.4 ms off was seen).
        # No second goes by on that stopwatch, so the most messages a second is put out of reach.
        self.listener.stop()
        self.listener = beatlink.Listener(self.key, LOOP, LOOP, port=0, hand_on=self.handed.append,
                                          stopwatch=lambda: 100.0, most_a_second=10 ** 6, **QUICK).start()
        self.addCleanup(self.listener.stop)
        caller = self.caller(show=types.SimpleNamespace(now=lambda at=None: 5000.0))
        self.assertTrue(wait_for(lambda: self.beats() >= 3))
        self.listener.stop()
        self.assertTrue(wait_for(lambda: not caller.numbers()['live']))     # a player that hangs up is seen at once
        self.assertEqual(caller.numbers()['last_end'], 'the player hung up')
        number = self.listener.clock.number
        self.assertEqual(self.listener.settings, handed_on())  # with no line the settings stay ...
        self.listener.start()                                   # ... on the same port
        heard = self.beats()
        self.assertTrue(wait_for(lambda: self.beats() > heard + 3))
        self.assertEqual(caller.numbers()['lines'], 2)
        self.assertEqual(self.listener.clock.number, number)   # and the clock went on
        self.assertEqual(self.ended('stopped'), 1)

    def test_with_no_beat_the_clock_and_the_settings_stay(self):
        caller = self.caller()
        self.assertTrue(wait_for(lambda: self.beats() >= 3))
        caller.stop()
        self.assertTrue(wait_for(lambda: not self.listener.numbers()['live']))
        number = self.listener.clock.number
        time.sleep(0.2)
        self.assertEqual(self.listener.clock.number, number)
        at = time.monotonic()
        self.assertEqual(self.listener.clock.now(at), at + number)     # it plays on by its own stopwatch
        self.assertEqual(self.listener.settings, handed_on())

    def test_a_beat_out_of_order_or_twice_changes_nothing(self):
        tls = sealed(self.listener.port, self.key)
        tls.sendall(a_beat(5))
        self.assertTrue(wait_for(lambda: self.beats() == 1))
        number, settings_then = self.listener.clock.number, self.listener.settings
        again = beat.beat(5, 5000.0, 0.0, 'beads', 4990.0, 0.1, True, (255, 0, 0), 3, '9.9.9')
        tls.sendall(again + a_beat(3, show=9000.0))
        self.assertTrue(wait_for(lambda: self.listener.numbers()['stale'] == 2))
        self.assertEqual((self.listener.clock.number, self.listener.settings), (number, settings_then))
        tls.sendall(a_beat(6, show=1000.0))
        self.assertTrue(wait_for(lambda: self.beats() == 2))
        tls.close()
        numbers = self.listener.numbers()
        self.assertEqual((numbers['beats'], numbers['stale'], numbers['missed']), (2, 2, 0))

    def test_beats_out_of_order_do_not_keep_a_line_alive(self):
        tls = sealed(self.listener.port, self.key)
        tls.sendall(a_beat(9))
        self.assertTrue(wait_for(lambda: self.beats() == 1))
        began = time.monotonic()
        with contextlib.suppress(OSError):
            while time.monotonic() - began < 1.5 and not self.ended('nothing whole came for 0.5 s'):
                tls.sendall(a_beat(9))                          # the same beat again and again
                time.sleep(0.05)
        tls.close()
        self.assertTrue(wait_for(lambda: self.ended('nothing whole came for 0.5 s') == 1))
        self.assertLess(time.monotonic() - began, 0.9)
        self.assertEqual(self.beats(), 1)

    def test_beats_missed_by_their_numbers_and_the_longest_wait_are_counted(self):
        tls = sealed(self.listener.port, self.key)
        tls.sendall(a_beat(1))
        self.assertTrue(wait_for(lambda: self.beats() == 1))
        time.sleep(0.3)
        tls.sendall(a_beat(4, show=1000.3))
        self.assertTrue(wait_for(lambda: self.beats() == 2))
        tls.close()
        numbers = self.listener.numbers()
        self.assertEqual((numbers['beats'], numbers['missed']), (2, 2))
        self.assertGreaterEqual(numbers['longest'], 0.3)


# The leader's side ----------------------------------------------------------------------

def saying(*lines, then=None, said=None):
    """A player's script: read a beat, say `lines` (counted into `said`), then do `then`
    or stay on the line for a second."""
    def script(tls):
        read_lines(tls, 1)
        for line in lines:
            tls.sendall(line)
            if said is not None:
                said.append(len(line))
        if then:
            then(tls)
        else:
            closed(tls, 1.0)
    return script


# One PC's wire cut under a live line, in a network of its own that is gone with the
# process (unshare): the leader must take the line for lost by itself, for no player says
# anything, alive or not.
CUT = r"""
import subprocess, sys, time
sys.path.insert(0, sys.argv[1])
from orchestratorgb.link import beatlink
subprocess.run(['ip', 'link', 'set', 'lo', 'up'], check=True)
key = beatlink.new_key()
settings = lambda: {'theme': 'beads', 'theme_at': 1.0, 'brightness': 0.8, 'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0}
with beatlink.Listener(key, '127.0.0.1', '127.0.0.1', port=0) as listener:
    with beatlink.Caller(key, '127.0.0.1', settings, port=listener.port, dead=1.0) as caller:
        end = time.monotonic() + 5
        while not caller.numbers()['live'] and time.monotonic() < end:
            time.sleep(0.02)
        time.sleep(0.6)
        assert caller.numbers()['live'] and caller.numbers()['thrown'] == 0
        subprocess.run(['ip', 'link', 'set', 'lo', 'down'], check=True)
        cut = time.monotonic()
        while caller.numbers()['live'] and time.monotonic() - cut < 15:
            time.sleep(0.02)
        took = time.monotonic() - cut
        time.sleep(0.2)
        print(f"{took:.2f}|{caller.numbers()['last_end']}")
"""


class LeaderTests(unittest.TestCase):
    def setUp(self):
        self.key = beatlink.new_key()

    def player(self, script, **more):
        player = FakePlayer(self.key, script, **more)
        self.addCleanup(player.close)
        return player

    def test_whatever_a_player_sends_is_thrown_away_unread_and_the_line_goes_on(self):
        """None of these is read: each is so many bytes, taken off the line and dropped."""
        for what, lines in (
                ('an echo of a beat not sent', (b'{"name":"echo","number":999,"show":1.0}\n',)),
                ('an echo twice', (b'{"name":"echo","number":1,"show":1.0}\n',) * 2),
                ('devices', (b'{"name":"devices","devices":[]}\n',)),
                ('a map nobody asked for', (b'{"name":"map","case":"7000d","test":"","test_device":"","devices":["AB12-3 lx 18"]}\n',)),
                ('a map with a script in it', (b'{"name":"map","case":"7000d","test":"","test_device":"","devices":["AB12-3 lx 18 <b>"]}\n',)),
                ('a beat from the player', (a_beat(1),)),
                ('a command', (b'{"name":"run","what":"x"}\n',)),
                ('a line too long', (b'{"name":"echo","x":"' + b'a' * 5000,)),
                ('not JSON', (b'yes\n',)),
                ('bytes of any kind', (bytes(range(256)) * 8,)),
                ('lists four thousand deep', (b'[' * 4000 + b'\n',))):
            with self.subTest(what):
                said = []
                player = self.player(saying(*lines, said=said))
                with beatlink.Caller(self.key, LOOP, settings, port=player.port, **CALLS) as caller:
                    self.assertTrue(wait_for(lambda: said and caller.numbers()['thrown'] == sum(said) and len(said) == len(lines)))
                    beats = caller.numbers()['beats']
                    self.assertTrue(wait_for(lambda: caller.numbers()['beats'] >= beats + 4))      # the beat goes on
                    numbers = caller.numbers()
                self.assertEqual((numbers['lines'], numbers['live'], numbers['ended']), (1, True, {}))
                player.close()

    def test_nothing_in_the_leader_can_read_a_players_line(self):
        self.assertFalse(hasattr(beat, 'from_player'))
        with open(beatlink.__file__, encoding='utf-8') as file:
            source = file.read()
        leader = source[source.index('class Caller:'):source.index('# By hand, for trials')]
        for reader in ('_Lines', 'beat.check', 'beat.from_', 'json', '.decode('):
            self.assertNotIn(reader, leader, reader)        # what arrives is counted by its size and dropped: no reading of it
        self.assertEqual(leader.count('tls.recv('), 1)
        self.assertIn('del data', leader)

    def test_a_player_that_sends_too_much_is_hung_up_on_and_called_again(self):
        player = self.player(saying(b'x' * (beatlink.THROWN_MOST + 4096), then=lambda tls: closed(tls, 1.0)))
        with beatlink.Caller(self.key, LOOP, settings, port=player.port, **CALLS) as caller:
            why = f'the player sent more than {beatlink.THROWN_MOST} bytes in a second'
            self.assertTrue(wait_for(lambda: caller.numbers()['ended'].get(why, 0) >= 1))
            self.assertTrue(wait_for(lambda: caller.numbers()['lines'] >= 2))

    def test_a_player_that_says_nothing_is_there_all_the_same(self):
        player = self.player(lambda tls: closed(tls, 3.0))      # takes what comes and never says a word
        with beatlink.Caller(self.key, LOOP, settings, port=player.port, **CALLS) as caller:
            self.assertTrue(wait_for(lambda: caller.numbers()['beats'] >= 30))     # a second and a half: three times `dead`
            numbers = caller.numbers()
        self.assertEqual((numbers['lines'], numbers['live'], numbers['thrown'], numbers['ended']), (1, True, 0, {}))

    def test_a_player_that_hangs_up_is_seen_at_once(self):
        player = self.player(lambda tls: read_lines(tls, 2))    # two beats, and it closes the line
        with beatlink.Caller(self.key, LOOP, settings, port=player.port, **CALLS) as caller:
            self.assertTrue(wait_for(lambda: caller.numbers()['ended'].get('the player hung up', 0) >= 1, seconds=1.0))

    def test_the_system_is_asked_to_give_a_dead_line_up(self):
        raw = socket.socket()
        self.addCleanup(raw.close)
        took = beatlink._give_up_after(raw, 3.0)
        if hasattr(socket, 'TCP_USER_TIMEOUT'):
            self.assertTrue(took)
            self.assertEqual(raw.getsockopt(socket.IPPROTO_TCP, socket.TCP_USER_TIMEOUT), 3000)

        class Refusing:
            def setsockopt(self, *args):
                raise OSError('not on this system')
        self.assertFalse(beatlink._give_up_after(Refusing(), 3.0))     # the system's own patience stands, and nothing fails

    def test_a_player_whose_wire_is_cut_is_given_up_within_seconds(self):
        if not (sys.platform.startswith('linux') and shutil.which('unshare') and shutil.which('ip')):
            self.skipTest('needs Linux, unshare and ip: a network of its own to cut the wire in')
        repository = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        ran = subprocess.run(['unshare', '-Urn', sys.executable, '-c', CUT, repository], capture_output=True, text=True, timeout=60)
        if ran.returncode and ('unshare' in ran.stderr or 'not permitted' in ran.stderr or 'RTNETLINK' in ran.stderr):
            self.skipTest('this system does not let a test have a network of its own')
        self.assertEqual(ran.returncode, 0, ran.stderr[-600:])
        took, why = ran.stdout.strip().split('|')
        self.assertEqual(why, 'nothing sent was received for 1 s')
        self.assertLess(float(took), 3.0)

    def test_its_numbers_never_wait_for_the_line(self):
        """numbers() takes the caller's lock, so it waits for the line exactly when the line's
        thread holds that lock while it waits on the line. So each wait of the line's thread
        is looked at, against a lock that knows who holds it, and none may hold it. A
        stopwatch could not tell: 10 ms failed on a busy PC, and 1 s let a hold of one 0.1 s
        wait of the handshake through."""
        player = self.player(None, seal=False)                 # takes the call, never answers the handshake
        caller = beatlink.Caller(self.key, LOOP, settings, port=player.port, **dict(CALLS, handshake=2.0))
        caller._lock = OwnedLock()
        held, wait = [], beatlink.select.select

        def waiting(*args):
            held.append(caller._lock.owner == threading.get_ident())
            return wait(*args)
        self.enterContext(mock.patch.object(beatlink, 'select', types.SimpleNamespace(select=waiting)))
        caller.start()
        self.addCleanup(caller.stop)
        self.assertTrue(wait_for(lambda: len(player.held) == 1))
        self.assertTrue(wait_for(lambda: len(held) >= 3))      # the handshake waits on the line, again and again
        for _ in range(200):
            numbers = caller.numbers()
        self.assertNotIn(True, held)                            # never with the lock numbers() takes
        self.assertEqual(numbers['ended'], {})                  # all while the handshake still hung
        self.assertFalse(numbers['live'])

    def test_settings_that_fail_or_that_a_beat_cannot_carry_send_no_beat(self):
        def broken():
            raise RuntimeError('the engine is busy')
        def kept(heard):
            def script(tls):
                tls.settimeout(0.4)
                with contextlib.suppress(OSError):
                    while data := tls.recv(4096):
                        heard.extend(line + b'\n' for line in data.split(b'\n') if line)
            return script
        for what, wanted in (('a failure', broken), ('a theme in capitals', lambda: dict(WANTED, theme='Ember')),
                             ('a field short', lambda: {'theme': 'ember'})):
            with self.subTest(what):
                heard = []
                player = self.player(kept(heard))
                with beatlink.Caller(self.key, LOOP, wanted, port=player.port, **CALLS) as caller:
                    self.assertTrue(wait_for(lambda: caller.numbers()['unmade'] >= 5))
                    self.assertEqual(caller.numbers()['beats'], 0)
                self.assertEqual(heard, [])                     # nothing at all went out: there is no hello


# The fans' dial on the line -------------------------------------------------------------------

class FansTests(unittest.TestCase):
    """The percent the leader's dial says for a player's fans: a message of its own, one
    way like all the rest."""

    FAST = dict(fans_wait=0.2, fans_grace=0.3, fans_behind=1.5)

    def setUp(self):
        self.key = beatlink.new_key()
        self.dial = 44

    def line(self, **more):
        listener = beatlink.Listener(self.key, LOOP, LOOP, port=0, **QUICK).start()
        self.addCleanup(listener.stop)
        caller = beatlink.Caller(self.key, LOOP, settings, port=listener.port, fans=lambda: self.dial, **dict(CALLS, **self.FAST, **more))
        self.addCleanup(caller.stop)
        caller.start()
        return listener, caller

    def test_the_player_keeps_what_the_dial_last_said_and_the_leader_knows_its_fans_are_on_it(self):
        listener, caller = self.line()
        self.assertIsNone(listener.fans(10.0))                      # nothing said yet
        self.assertFalse(caller.takes_fans)
        self.assertTrue(wait_for(lambda: listener.fans(10.0) == 44))
        self.assertTrue(wait_for(lambda: caller.takes_fans))        # the line outlived its first fans message
        self.dial = 36
        began = time.monotonic()
        self.assertTrue(wait_for(lambda: listener.fans(10.0) == 36))
        self.assertLess(time.monotonic() - began, 0.6)              # a change goes at once, not with the next second
        self.assertEqual((caller.numbers()['thrown'], caller.numbers()['fans_refused'], listener.numbers()['ended']), (0, 0, {}))

    def test_it_is_said_again_every_second_and_when_it_stops_the_player_has_no_dial(self):
        listener, caller = self.line()
        self.assertTrue(wait_for(lambda: listener.numbers()['fans'] >= 3, seconds=4.0))     # a setting, never a press
        self.assertLessEqual(listener.numbers()['fans'], 5)
        caller.stop()
        self.assertEqual(listener.fans(10.0), 44)                   # for a while it still stands ...
        time.sleep(0.4)
        self.assertIsNone(listener.fans(0.3))                       # ... and then it is the player's own fans again

    def test_a_dial_that_says_nothing_or_fails_or_says_what_no_line_carries_sends_nothing(self):
        for dial in (None, 5, 101, 44.5, 'fast'):
            with self.subTest(dial=dial):
                self.dial = dial
                listener, caller = self.line()
                self.assertTrue(wait_for(lambda: listener.numbers()['beats'] >= 12))
                self.assertEqual((listener.numbers()['fans'], caller.numbers()['fans'], listener.numbers()['ended']), (0, 0, {}))
                caller.stop()
                listener.stop()
        listener = beatlink.Listener(self.key, LOOP, LOOP, port=0, **QUICK).start()
        self.addCleanup(listener.stop)

        def broken():
            raise RuntimeError('the settings are being written')
        with beatlink.Caller(self.key, LOOP, settings, port=listener.port, fans=broken, **dict(CALLS, **self.FAST)) as caller:
            self.assertTrue(wait_for(lambda: listener.numbers()['beats'] >= 12))
            self.assertEqual((caller.numbers()['fans'], caller.numbers()['live']), (0, True))

    def test_a_leader_with_no_dial_sends_none(self):
        listener = beatlink.Listener(self.key, LOOP, LOOP, port=0, **QUICK).start()
        self.addCleanup(listener.stop)
        with beatlink.Caller(self.key, LOOP, settings, port=listener.port, **dict(CALLS, **self.FAST)) as caller:
            self.assertTrue(wait_for(lambda: listener.numbers()['beats'] >= 12))
            self.assertEqual((listener.numbers()['fans'], caller.takes_fans), (0, False))

    def test_a_player_that_still_sends_on_the_line_is_sent_no_fans_message(self):
        """Older code echoes each beat and knows nothing of the fans' message: it would end
        the line over it. It is never sent one."""
        heard = []

        def before(tls):
            tls.settimeout(0.1)
            end = time.monotonic() + 1.2
            while time.monotonic() < end:
                try:
                    data = tls.recv(4096)
                except TimeoutError:
                    continue
                if not data:
                    return
                heard.append(data)
                tls.sendall(b'{"name":"echo","number":1,"show":1000.5}\n')
        player = FakePlayer(self.key, before)
        self.addCleanup(player.close)
        with beatlink.Caller(self.key, LOOP, settings, port=player.port, fans=lambda: 44, **dict(CALLS, **self.FAST)) as caller:
            self.assertTrue(wait_for(lambda: caller.numbers()['beats'] >= 16))
            numbers = caller.numbers()
        self.assertEqual((numbers['fans'], numbers['fans_refused'], numbers['lines'], caller.takes_fans), (0, 0, 1, False))
        self.assertNotIn(b'fans', b''.join(heard))

    def test_a_player_that_ends_the_line_over_the_message_is_left_alone_with_it_for_a_while(self):
        """A player that says nothing but does not know the message yet (it has to fetch).
        Nothing can say so beforehand; the line ending right after says it."""
        calls = []

        def unknowing(tls):                                         # takes beats, hangs up at the first fans message
            calls.append(time.monotonic())
            tls.settimeout(0.1)
            held, end = b'', time.monotonic() + 3.0
            while time.monotonic() < end:
                try:
                    data = tls.recv(4096)
                except TimeoutError:
                    continue
                if not data or b'"fans"' in held + data:
                    return
                held = (held + data)[-64:]
        player = FakePlayer(self.key, unknowing)
        self.addCleanup(player.close)
        with beatlink.Caller(self.key, LOOP, settings, port=player.port, fans=lambda: 44, **dict(CALLS, **self.FAST)) as caller:
            self.assertTrue(wait_for(lambda: caller.numbers()['fans_refused'] == 1))
            first = time.monotonic()
            self.assertFalse(caller.takes_fans)
            self.assertTrue(wait_for(lambda: caller.numbers()['lines'] == 2 and caller.numbers()['live']))     # its line comes back by itself
            sent = caller.numbers()['fans']
            time.sleep(0.8)                                         # well past the wait before a first message: none goes
            self.assertEqual((caller.numbers()['fans'], caller.numbers()['lines'], caller.takes_fans), (sent, 2, False))
            self.assertTrue(wait_for(lambda: caller.numbers()['fans_refused'] == 2, seconds=4.0))               # after a while it is tried once more
            self.assertGreaterEqual(time.monotonic() - first, 1.4)  # and not before: `fans_behind` here is a second and a half
        self.assertGreaterEqual(len(calls), 2)

    def test_a_player_switched_off_long_after_its_first_fans_message_is_not_taken_for_one_that_does_not_know_it(self):
        listener, caller = self.line()
        self.assertTrue(wait_for(lambda: caller.takes_fans))
        listener.stop()                                             # the slave is switched off
        self.assertTrue(wait_for(lambda: not caller.numbers()['live']))
        self.assertEqual(caller.numbers()['fans_refused'], 0)
        self.assertFalse(caller.takes_fans)
        listener.start()                                            # and on again: its fans are on the dial again by themselves
        self.assertTrue(wait_for(lambda: caller.takes_fans, seconds=4.0))

    def test_the_fans_message_goes_one_way_like_the_rest(self):
        tls = sealed(beatlink.Listener(self.key, LOOP, LOOP, port=0, **QUICK).start().port, self.key)
        tls.sendall(a_beat(1) + beat.fans(44) + beat.fans(60))
        self.assertTrue(says_nothing(tls))
        tls.close()


class TornadoTests(unittest.TestCase):
    """That the leader's Tornado Mode blows: a message of its own for the fans a player's
    dial never moves, one way like all the rest."""

    FAST = dict(fans_wait=0.2, fans_grace=0.3, fans_behind=1.5, tornado_every=0.2)

    def setUp(self):
        self.key = beatlink.new_key()
        self.blows = False

    def line(self, **more):
        listener = beatlink.Listener(self.key, LOOP, LOOP, port=0, **QUICK).start()
        self.addCleanup(listener.stop)
        caller = beatlink.Caller(self.key, LOOP, settings, port=listener.port, fans=lambda: 100 if self.blows else 44,
                                 tornado=lambda: self.blows, **dict(CALLS, **self.FAST, **more))
        self.addCleanup(caller.stop)
        caller.start()
        return listener, caller

    def unknowing(self, calls, word):
        """A player that takes everything but hangs up at the first message with `word` in it."""
        def script(tls):
            calls.append(time.monotonic())
            tls.settimeout(0.1)
            held, end = b'', time.monotonic() + 3.0
            while time.monotonic() < end:
                try:
                    data = tls.recv(4096)
                except TimeoutError:
                    continue
                if not data or word in held + data:
                    return
                held = (held + data)[-64:]
        player = FakePlayer(self.key, script)
        self.addCleanup(player.close)
        return player

    def test_nothing_is_said_of_it_while_it_does_not_blow(self):
        listener, caller = self.line()
        self.assertTrue(wait_for(lambda: caller.takes_fans))
        time.sleep(0.5)
        self.assertEqual((listener.numbers()['tornadoes'], caller.numbers()['tornadoes'], listener.tornado()), (0, 0, False))

    def test_the_player_hears_that_it_blows_again_and_again_and_once_that_it_ended(self):
        listener, caller = self.line()
        self.assertTrue(wait_for(lambda: caller.takes_fans))
        self.blows = True
        began = time.monotonic()
        self.assertTrue(wait_for(lambda: listener.tornado()))
        self.assertLess(time.monotonic() - began, 0.5)              # at once, not with the next second
        self.assertEqual(listener.fans(10.0), 100)                  # and its dial's fans are told their most
        self.assertTrue(wait_for(lambda: listener.numbers()['tornadoes'] >= 4, seconds=4.0))    # a state, never a press
        self.blows = False
        self.assertTrue(wait_for(lambda: not listener.tornado()))
        said = listener.numbers()['tornadoes']
        time.sleep(0.6)
        self.assertEqual(listener.numbers()['tornadoes'], said)     # its end is said once
        self.assertEqual((caller.numbers()['tornado_refused'], caller.numbers()['thrown'], listener.numbers()['ended']), (0, 0, {}))
        self.assertTrue(caller.takes_tornado)                       # a player that is told of it

    def test_a_leader_that_goes_in_the_middle_of_it_leaves_no_player_blowing(self):
        listener, caller = self.line()
        self.blows = True
        self.assertTrue(wait_for(lambda: listener.tornado()))
        caller.stop()                                               # the master is switched off, or its app ends
        self.assertTrue(listener.tornado(10.0))                     # for a moment it still stands ...
        time.sleep(0.4)
        self.assertFalse(listener.tornado(0.3))                     # ... and then the fans are the player's own again
        self.assertEqual(beatlink.TORNADO_QUIET, 5.0)
        self.assertGreater(beatlink.TORNADO_QUIET, 3 * beatlink.TORNADO_EVERY)     # a few may be lost first

    def test_a_line_made_in_the_middle_of_it_is_told(self):
        self.blows = True
        listener, caller = self.line()
        self.assertTrue(wait_for(lambda: listener.tornado(), seconds=4.0))
        self.assertGreaterEqual(listener.numbers()['fans'], 1)      # the fans' message went first, and its line outlived it

    def test_a_player_that_does_not_know_it_is_left_alone_with_it_and_keeps_its_dial(self):
        """One that has not fetched yet ends the line over the message. Its dial's fans
        still go to their most; only the fans its dial never moves stay its own."""
        calls = []
        player = self.unknowing(calls, b'"tornado"')
        with beatlink.Caller(self.key, LOOP, settings, port=player.port, fans=lambda: 100 if self.blows else 44,
                             tornado=lambda: self.blows, **dict(CALLS, **self.FAST)) as caller:
            self.assertTrue(wait_for(lambda: caller.takes_fans))
            self.blows = True
            self.assertTrue(wait_for(lambda: caller.numbers()['tornado_refused'] == 1))
            self.assertEqual(caller.numbers()['fans_refused'], 0)   # the line's end says which message it was
            self.assertTrue(wait_for(lambda: caller.takes_fans, seconds=4.0))      # its line comes back, its fans on the dial
            self.assertFalse(caller.takes_tornado)                  # but it is not one that is told of Tornado Mode
            said = caller.numbers()['tornadoes']
            time.sleep(0.6)
            self.assertEqual((caller.numbers()['tornadoes'], caller.numbers()['lines']), (said, 2))    # and no more is said of it
            self.assertTrue(wait_for(lambda: caller.numbers()['tornado_refused'] == 2, seconds=4.0))    # after a while, once more

    def test_a_player_whose_fans_are_not_on_the_dial_is_told_nothing_of_it(self):
        calls = []
        player = self.unknowing(calls, b'"fans"')                   # code older than the fans' dial
        self.blows = True
        with beatlink.Caller(self.key, LOOP, settings, port=player.port, fans=lambda: 100, tornado=lambda: self.blows,
                             **dict(CALLS, **self.FAST)) as caller:
            self.assertTrue(wait_for(lambda: caller.numbers()['fans_refused'] == 1))
            self.assertTrue(wait_for(lambda: caller.numbers()['lines'] == 2 and caller.numbers()['live']))
            time.sleep(0.8)
            self.assertEqual((caller.numbers()['tornadoes'], caller.numbers()['tornado_refused']), (0, 0))
        listener = beatlink.Listener(self.key, LOOP, LOOP, port=0, **QUICK).start()
        self.addCleanup(listener.stop)
        with beatlink.Caller(self.key, LOOP, settings, port=listener.port, tornado=lambda: True, **dict(CALLS, **self.FAST)) as caller:
            self.assertTrue(wait_for(lambda: listener.numbers()['beats'] >= 16))       # a leader with no dial says none either
            self.assertEqual((listener.numbers()['tornadoes'], listener.numbers()['ended']), (0, {}))

    def test_a_tornado_that_fails_to_say_is_taken_not_to_blow(self):
        listener = beatlink.Listener(self.key, LOOP, LOOP, port=0, **QUICK).start()
        self.addCleanup(listener.stop)

        def broken():
            raise RuntimeError('the state is being written')
        with beatlink.Caller(self.key, LOOP, settings, port=listener.port, fans=lambda: 44, tornado=broken,
                             **dict(CALLS, **self.FAST)) as caller:
            self.assertTrue(wait_for(lambda: caller.takes_fans))
            time.sleep(0.4)
            self.assertEqual((caller.numbers()['tornadoes'], caller.numbers()['live']), (0, True))

    def test_the_tornado_message_goes_one_way_like_the_rest(self):
        tls = sealed(beatlink.Listener(self.key, LOOP, LOOP, port=0, **QUICK).start().port, self.key)
        tls.sendall(a_beat(1) + beat.tornado(True) + beat.tornado(False))
        self.assertTrue(says_nothing(tls))
        tls.close()


class HoldTests(unittest.TestCase):
    """That Time Warp holds the leader's fans on the theme's picture, and the show time it
    was taken at: a message of its own before a beat, one way like all the rest."""

    FAST = dict(fans_wait=0.2, fans_grace=0.3, fans_behind=1.5, hold_every=0.2)
    MOVING = {'theme': 'ember', 'theme_at': 900.0, 'brightness': 1.0, 'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0,
              'warp_picture': None}
    PICTURE = dict(MOVING, warp_turn=2, warp_picture=1234.5)
    COLOUR = dict(MOVING, warp=True, warp_colour=(0, 110, 255))

    def setUp(self):
        self.key = beatlink.new_key()
        self.wanted = dict(self.MOVING)
        self.handed = []

    def line(self, quiet=None, **more):
        listener = beatlink.Listener(self.key, LOOP, LOOP, port=0, hand_on=self.handed.append, **QUICK,
                                     **({} if quiet is None else {'hold_quiet': quiet})).start()
        self.addCleanup(listener.stop)
        caller = beatlink.Caller(self.key, LOOP, lambda: dict(self.wanted), port=listener.port, **{**CALLS, **self.FAST, **more})
        self.addCleanup(caller.stop)
        caller.start()
        return listener, caller

    def told(self):
        return [(settings['warp'], settings['warp_picture']) for settings in self.handed]

    def test_while_no_picture_is_held_nothing_is_said_of_one(self):
        listener, caller = self.line()
        self.assertTrue(wait_for(lambda: listener.numbers()['beats'] >= 16))
        self.assertEqual((caller.numbers()['holds'], listener.numbers()['holds'], listener.settings['warp_picture']), (0, 0, None))
        self.assertEqual(self.told(), [(False, None)])

    def test_the_player_hears_of_a_picture_with_the_beat_that_follows_and_of_its_end(self):
        listener, caller = self.line()
        self.assertTrue(wait_for(lambda: listener.numbers()['beats'] >= 6))     # past the wait before a first message
        self.wanted = dict(self.PICTURE)
        began = time.monotonic()
        self.assertTrue(wait_for(lambda: listener.settings['warp_picture'] == 1234.5))
        self.assertLess(time.monotonic() - began, 0.3)                          # with the next beat, not with the next second
        self.assertEqual((listener.settings['warp'], listener.settings['warp_turn']), (False, 2))
        said = listener.numbers()['holds']
        self.assertTrue(wait_for(lambda: listener.numbers()['holds'] >= said + 3))      # said again and again while it stands
        self.wanted = dict(self.PICTURE, warp_picture=1300.25)                  # the theme key again: a new picture
        self.assertTrue(wait_for(lambda: listener.settings['warp_picture'] == 1300.25))
        self.wanted = dict(self.MOVING)
        began = time.monotonic()
        self.assertTrue(wait_for(lambda: listener.settings['warp_picture'] is None))
        self.assertLess(time.monotonic() - began, 0.3)                          # its end is said, not waited out
        # The caller counts a hold just after it has sent it, so its count is read once it has
        # counted every beat the listener has heard, the one that carried the end among them
        # (read at once, it can be one short under load); then ten beats more.
        heard = listener.numbers()['beats']
        self.assertTrue(wait_for(lambda: caller.numbers()['beats'] >= heard))
        ended, beats = caller.numbers()['holds'], caller.numbers()['beats']
        self.assertTrue(wait_for(lambda: caller.numbers()['beats'] >= beats + 10))
        self.assertEqual(caller.numbers()['holds'], ended)                      # and then nothing more
        self.assertEqual(self.told(), [(False, None), (False, 1234.5), (False, 1300.25), (False, None)])
        self.assertEqual((caller.numbers()['thrown'], caller.numbers()['hold_refused'], listener.numbers()['ended']), (0, 0, {}))

    def test_from_a_colour_to_the_picture_and_back_the_player_never_sees_time_warp_off(self):
        self.wanted = dict(self.COLOUR)
        listener, caller = self.line()
        self.assertTrue(wait_for(lambda: listener.numbers()['beats'] >= 6))
        for wanted in (self.PICTURE, self.COLOUR, self.PICTURE, self.COLOUR):
            self.wanted = dict(wanted)
            self.assertTrue(wait_for(lambda: (listener.settings['warp'], listener.settings['warp_picture']) == (wanted['warp'], wanted['warp_picture'])))
            time.sleep(0.12)
        self.assertEqual(self.told(), [(True, None), (False, 1234.5), (True, None), (False, 1234.5), (True, None)])

    def test_a_picture_held_as_the_line_begins_is_said_once_the_line_has_stood_a_moment(self):
        self.wanted = dict(self.PICTURE)
        listener, caller = self.line(fans_wait=0.4)
        self.assertTrue(wait_for(lambda: listener.numbers()['beats'] >= 3))
        self.assertEqual((caller.numbers()['holds'], listener.settings['warp_picture']), (0, None))
        self.assertTrue(wait_for(lambda: listener.settings['warp_picture'] == 1234.5))

    def test_a_hold_that_is_no_longer_said_ends_by_itself_at_the_player(self):
        """A leader that fell back to older code, an end lost with a line: beats go on and
        nothing says the picture any more."""
        listener = beatlink.Listener(self.key, LOOP, LOOP, port=0, hold_quiet=0.4, **QUICK).start()
        self.addCleanup(listener.stop)
        tls = sealed(listener.port, self.key)
        self.addCleanup(tls.close)
        tls.sendall(beat.hold(True, 1234.5) + a_beat(1))
        self.assertTrue(wait_for(lambda: listener.settings is not None))
        self.assertEqual(listener.settings['warp_picture'], 1234.5)
        for number in range(2, 5):                                              # it stands while it is fresh ...
            time.sleep(0.1)
            tls.sendall(a_beat(number))
        self.assertTrue(wait_for(lambda: listener.numbers()['beats'] == 4))
        self.assertEqual(listener.settings['warp_picture'], 1234.5)
        time.sleep(0.2)
        tls.sendall(a_beat(5))                                                  # ... and is gone with the first beat after `hold_quiet`
        self.assertTrue(wait_for(lambda: listener.numbers()['beats'] == 5))
        self.assertIsNone(listener.settings['warp_picture'])
        tls.sendall(beat.hold(True, 1300.0) + beat.hold(False) + a_beat(6))     # an end said outright is taken at once
        self.assertTrue(wait_for(lambda: listener.numbers()['beats'] == 6))
        self.assertIsNone(listener.settings['warp_picture'])
        self.assertTrue(says_nothing(tls))                                      # and none of it is answered

    def test_with_no_beat_a_held_picture_stays_like_the_other_settings(self):
        self.wanted = dict(self.PICTURE)
        listener, caller = self.line(quiet=0.3)
        self.assertTrue(wait_for(lambda: listener.settings is not None and listener.settings['warp_picture'] == 1234.5))
        caller.stop()
        time.sleep(0.6)
        self.assertEqual(listener.settings['warp_picture'], 1234.5)

    def unknowing(self, calls, word=b'"hold"'):
        def player(tls):                                                        # takes beats, hangs up at the first message it does not know
            calls.append(time.monotonic())
            tls.settimeout(0.1)
            held, end = b'', time.monotonic() + 3.0
            while time.monotonic() < end:
                try:
                    data = tls.recv(4096)
                except TimeoutError:
                    continue
                if not data or word in held + data:
                    return
                held = (held + data)[-64:]
        player = FakePlayer(self.key, player)
        self.addCleanup(player.close)
        return player

    def test_a_player_that_ends_the_line_over_the_message_is_left_alone_with_it_for_a_while(self):
        """A player that has not fetched yet. The beat tells it Time Warp is off, so it
        goes on with the theme; its line comes back and is not ended again and again."""
        calls = []
        player = self.unknowing(calls)
        self.wanted = dict(self.PICTURE)
        with beatlink.Caller(self.key, LOOP, lambda: dict(self.wanted), port=player.port, **dict(CALLS, **self.FAST)) as caller:
            self.assertTrue(wait_for(lambda: caller.numbers()['hold_refused'] == 1))
            first = time.monotonic()
            self.assertTrue(wait_for(lambda: caller.numbers()['lines'] == 2 and caller.numbers()['live']))
            sent = caller.numbers()['holds']
            time.sleep(0.8)                                                     # well past the wait before a first message: none goes
            self.assertEqual((caller.numbers()['holds'], caller.numbers()['lines']), (sent, 2))
            self.assertTrue(wait_for(lambda: caller.numbers()['hold_refused'] == 2, seconds=4.0))      # after a while it is told once more
            self.assertGreaterEqual(time.monotonic() - first, 1.4)
        self.assertGreaterEqual(len(calls), 2)

    def test_such_a_player_keeps_its_fans_on_the_dial_and_is_never_bothered_while_no_picture_is_held(self):
        """A slave between two fetches: it knows the fans' message and not this one.
        Which of the two a line ended over is told apart, and its fans stay on the dial."""
        calls = []
        player = self.unknowing(calls)
        with beatlink.Caller(self.key, LOOP, lambda: dict(self.wanted), port=player.port, fans=lambda: 44, **dict(CALLS, **self.FAST)) as caller:
            self.assertTrue(wait_for(lambda: caller.takes_fans))
            time.sleep(0.6)
            self.assertEqual((caller.numbers()['lines'], caller.numbers()['holds'], len(calls)), (1, 0, 1))    # nothing held: its line stands
            self.wanted = dict(self.PICTURE)
            self.assertTrue(wait_for(lambda: caller.numbers()['hold_refused'] == 1))
            self.assertTrue(wait_for(lambda: caller.takes_fans))                # its line is back, its fans on the dial again
            self.assertEqual((caller.numbers()['fans_refused'], caller.numbers()['lines']), (0, 2))
        # ... and with a picture held from the line's first moment, the two first messages are never close together
        calls = []
        player = self.unknowing(calls)
        self.wanted = dict(self.PICTURE)
        with beatlink.Caller(self.key, LOOP, lambda: dict(self.wanted), port=player.port, fans=lambda: 44, **dict(CALLS, **self.FAST)) as caller:
            self.assertTrue(wait_for(lambda: caller.numbers()['hold_refused'] == 1))
            self.assertEqual(caller.numbers()['fans_refused'], 0)
            self.assertTrue(wait_for(lambda: caller.takes_fans))

    def anew(self, word, heard):
        """A player that does not know `word` on its first line, is stopped on its second
        (it fetched, and its program is started anew) and knows it from its third on."""
        calls = []

        def player(tls):
            calls.append(time.monotonic())
            line = len(calls)
            tls.settimeout(0.1)
            held, end = b'', time.monotonic() + (0.5 if line == 2 else 4.0)
            while time.monotonic() < end:
                try:
                    data = tls.recv(4096)
                except TimeoutError:
                    continue
                if not data or (line == 1 and word in held + data):
                    return
                if line >= 3:
                    heard.append(data)
                held = (held + data)[-64:]
        player = FakePlayer(self.key, player)
        self.addCleanup(player.close)
        return player

    def test_a_player_started_anew_is_told_of_the_picture_at_once_not_after_the_long_wait(self):
        """A slave fetches and its keeper is restarted while the master still holds
        the picture: its fans freeze with the new line, not ten minutes later."""
        heard = []
        player = self.anew(b'"hold"', heard)
        self.wanted = dict(self.PICTURE)
        with beatlink.Caller(self.key, LOOP, lambda: dict(self.wanted), port=player.port,
                             **{**CALLS, **self.FAST, 'fans_behind': 60.0}) as caller:
            self.assertTrue(wait_for(lambda: caller.numbers()['hold_refused'] == 1))
            self.assertTrue(wait_for(lambda: caller.numbers()['lines'] == 2 and caller.numbers()['live']))
            sent = caller.numbers()['holds']
            time.sleep(0.3)
            self.assertEqual(caller.numbers()['holds'], sent)                   # left alone with it on the line after ...
            self.assertTrue(wait_for(lambda: b'"hold"' in b''.join(heard), seconds=4.0))      # ... and told again once it came back anew
            self.assertEqual((caller.numbers()['hold_refused'], caller.numbers()['lines']), (1, 3))

    def test_a_player_started_anew_has_its_fans_on_the_dial_at_once_too(self):
        heard = []
        player = self.anew(b'"fans"', heard)
        with beatlink.Caller(self.key, LOOP, lambda: dict(self.wanted), port=player.port, fans=lambda: 44,
                             **{**CALLS, **self.FAST, 'fans_behind': 60.0}) as caller:
            self.assertTrue(wait_for(lambda: caller.numbers()['fans_refused'] == 1))
            self.assertTrue(wait_for(lambda: caller.takes_fans, seconds=4.0))
            self.assertEqual((caller.numbers()['fans_refused'], caller.numbers()['lines']), (1, 3))
            self.assertIn(b'"fans"', b''.join(heard))

    def test_a_player_that_does_not_know_the_fans_message_is_not_taken_to_refuse_the_hold(self):
        calls = []
        player = self.unknowing(calls, b'"fans"')
        self.wanted = dict(self.PICTURE)
        with beatlink.Caller(self.key, LOOP, lambda: dict(self.wanted), port=player.port, fans=lambda: 44, **dict(CALLS, **self.FAST)) as caller:
            self.assertTrue(wait_for(lambda: caller.numbers()['fans_refused'] == 1))
            self.assertEqual(caller.numbers()['hold_refused'], 0)

    def test_a_player_that_still_sends_on_the_line_is_sent_no_hold_message(self):
        heard = []

        def before(tls):
            tls.settimeout(0.1)
            end = time.monotonic() + 1.2
            while time.monotonic() < end:
                try:
                    data = tls.recv(4096)
                except TimeoutError:
                    continue
                if not data:
                    return
                heard.append(data)
                tls.sendall(b'{"name":"echo","number":1,"show":1000.5}\n')
        player = FakePlayer(self.key, before)
        self.addCleanup(player.close)
        self.wanted = dict(self.PICTURE)
        with beatlink.Caller(self.key, LOOP, lambda: dict(self.wanted), port=player.port, **dict(CALLS, **self.FAST)) as caller:
            self.assertTrue(wait_for(lambda: caller.numbers()['beats'] >= 16))
            numbers = caller.numbers()
        self.assertEqual((numbers['holds'], numbers['hold_refused'], numbers['lines']), (0, 0, 1))
        self.assertNotIn(b'hold', b''.join(heard))

    def test_settings_without_a_picture_or_with_one_no_line_carries_say_nothing_and_the_beats_go_on(self):
        for picture in ('missing', -5.0, 'soon', float('nan'), True):
            with self.subTest(picture=picture):
                self.wanted = {key: value for key, value in self.MOVING.items() if key != 'warp_picture'}
                if picture != 'missing':
                    self.wanted['warp_picture'] = picture
                listener, caller = self.line()
                self.assertTrue(wait_for(lambda: listener.numbers()['beats'] >= 12))
                self.assertEqual((listener.numbers()['holds'], caller.numbers()['holds'], caller.numbers()['unmade'], listener.numbers()['ended']),
                                 (0, 0, 0, {}))
                caller.stop()
                listener.stop()


# By hand --------------------------------------------------------------------------------------

class CommandTests(unittest.TestCase):
    def test_listen_and_call_by_hand_say_what_they_heard_and_never_the_key(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, 'player.key')
        self.assertEqual(beatlink.main(['newkey', path], say=lambda words: None), 0)
        listened, called, codes = [], [], []
        listening = threading.Thread(target=lambda: codes.append(beatlink.main(
            ['listen', '--key', path, '--bind', LOOP, '--leader', LOOP, '--port', '0', '--seconds', '2.2'],
            say=listened.append)))
        listening.start()
        self.assertTrue(wait_for(lambda: bool(listened)))
        port = int(listened[0].split(' port ')[1].split()[0])
        codes.append(beatlink.main(['call', '--key', path, '--player', LOOP, '--port', str(port), '--seconds', '1.6'],
                                   say=called.append))
        listening.join()
        self.assertEqual(codes, [0, 0])
        self.assertIn('beats sent', called[1])
        self.assertTrue(called[-2].startswith('sent in all: '))
        self.assertIn('; 0 bytes came from the player and were thrown away unread', called[-2])
        self.assertTrue(any(line.startswith('heard in all: ') and ' 0 missed by their numbers' in line
                            for line in listened))
        self.assertTrue(any(line.startswith('the last settings: theme ') for line in listened))
        key = beatlink.read_key(path).hex()
        for line in listened + called:
            self.assertNotIn(key[:12], line.lower())


# The map over the line --------------------------------------------------------------------

class MapOverTheLineTests(unittest.TestCase):
    """A master's orders for a slave's map, over a real sealed line on this machine. They
    go one way: the slave does them and answers nothing."""

    def setUp(self):
        from orchestratorgb.map import machine
        self.machine = machine
        self.key = beatlink.new_key()
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        machine.set_case('7000d', self.folder.name)
        self.mapper = machine.Mapper(self.folder.name)
        self.mapper.found([('AB12-1', 'qx', 34), ('AB12-3', 'lx', 18), ('34CD-13', 'titan', 44)])

    def line(self, mapper='ours', **more):
        listener = beatlink.Listener(self.key, LOOP, LOOP, port=0, mapper=self.mapper if mapper == 'ours' else mapper, **QUICK).start()
        self.addCleanup(listener.stop)
        caller = beatlink.Caller(self.key, LOOP, settings, port=listener.port, **dict(CALLS, **more))
        self.addCleanup(caller.stop)
        caller.start()
        self.assertTrue(wait_for(lambda: caller.numbers()['live']))
        return listener, caller

    def test_nothing_of_the_map_is_sent_unless_someone_orders(self):
        listener, caller = self.line()
        self.assertTrue(wait_for(lambda: listener.numbers()['beats'] >= 4))
        self.assertEqual((caller.numbers()['orders'], listener.numbers()['maps'], caller.numbers()['thrown']), (0, 0, 0))

    def test_an_order_goes_between_two_beats_is_done_there_and_nothing_is_answered(self):
        listener, caller = self.line()
        went = []
        began = time.monotonic()
        self.assertEqual(caller.order('entry', 'AB12-3', 'front-2', 'out', 90, 'outer', sent=lambda: went.append('entry')), 'ok')
        self.assertEqual(caller.order('test', 'split', 'AB12-3', 5, sent=lambda: went.append('test')), 'ok')
        self.assertTrue(wait_for(lambda: listener.numbers()['maps'] == 2))
        self.assertLess(time.monotonic() - began, 0.5)
        self.assertEqual(went, ['entry', 'test'])                   # whoever ordered is told when each went out, in their order
        # It was done on the slave as if typed there: its own two files.
        self.assertEqual(self.machine.read(self.folder.name)['devices']['AB12-3']['turn'], 90)
        self.assertEqual(self.machine.order(self.folder.name)['picture'], 'split')
        self.assertEqual(caller.order('test', 'off'), 'ok')
        self.assertEqual(caller.order('air', 'AB12-3', 'intake'), 'ok')
        self.assertTrue(wait_for(lambda: listener.numbers()['maps'] == 4))
        self.assertIsNone(self.machine.order(self.folder.name))
        self.assertEqual(self.machine.read(self.folder.name)['devices']['AB12-3']['air'], 'intake')
        self.assertEqual(caller.order('forget', 'AB12-3'), 'ok')
        self.assertTrue(wait_for(lambda: listener.numbers()['maps'] == 5))
        self.assertNotIn('AB12-3', self.machine.read(self.folder.name)['devices'])
        # The beat went on through it all, nothing was refused, and the slave said not a word.
        self.assertEqual((listener.numbers()['missed'], self.mapper.refused, listener.numbers()['ended']), (0, 0, {}))
        self.assertEqual((caller.numbers()['thrown'], caller.numbers()['orders'], caller.numbers()['unsent']), (0, 5, 0))

    def test_an_orderer_whose_own_note_fails_does_not_stop_the_line(self):
        listener, caller = self.line()

        def broken():
            raise RuntimeError('the disk is gone')
        self.assertEqual(caller.order('test', 'all', '', 5, sent=broken), 'ok')
        self.assertTrue(wait_for(lambda: listener.numbers()['maps'] == 1))
        beats = listener.numbers()['beats']
        self.assertTrue(wait_for(lambda: listener.numbers()['beats'] >= beats + 3))
        self.assertEqual((caller.numbers()['lines'], caller.numbers()['ended']), (1, {}))

    def test_what_is_not_one_of_the_maps_orders_never_reaches_the_line(self):
        listener, caller = self.line()
        for name, values in (('beat', ()), ('hello', ()), ('ask', ()), ('colours', ()), ('map', ('7000d', '', '', [])), ('test', ('fire', '', 5)),
                             ('test', ('all', '', 61)), ('entry', ('AB12-3', '../x', 'out', 0, 'outer')), ('entry', ('AB12-3',)),
                             ('forget', ('nonsense',)), ('forget', ('AB12-3', 'more')), ('told', ('7000d', []))):
            self.assertEqual(caller.order(name, *values), 'refused', name)
        time.sleep(0.2)
        self.assertEqual((caller.numbers()['orders'], listener.numbers()['maps'], listener.numbers()['ended']), (0, 0, {}))

    def test_an_order_with_no_line_is_not_kept_for_a_later_one(self):
        caller = beatlink.Caller(self.key, LOOP, settings, port=1, **CALLS).start()     # nothing listens there
        self.addCleanup(caller.stop)
        self.assertEqual(caller.order('forget', 'AB12-3'), 'offline')
        listener, caller = self.line()
        went = []
        taken = [caller.order('forget', 'AB12-3', sent=lambda: went.append(1)) for _ in range(beatlink.ORDERS_WAITING + 4)].count('ok')
        listener.stop()                                             # the line ends with whatever still waited
        self.assertTrue(wait_for(lambda: not caller.numbers()['live']))
        self.assertEqual(caller.order('forget', 'AB12-3'), 'offline')
        self.assertEqual(len(caller._orders), 0)
        # Every order that was taken either went out, and its orderer was told, or is counted as never sent.
        self.assertEqual(len(went) + caller.numbers()['unsent'], taken)
        self.assertEqual(caller.numbers()['orders'], len(went))

    def test_no_more_than_a_few_orders_wait_at_once(self):
        listener, caller = self.line(every=5.0)                     # a caller with long between its beats
        time.sleep(0.15)
        said = [caller.order('forget', 'AB12-3') for _ in range(beatlink.ORDERS_WAITING + 3)]
        self.assertEqual(said.count('busy'), said.count('busy') and len(said) - said.index('busy'))     # once busy, busy
        self.assertLessEqual(said.count('ok'), beatlink.ORDERS_WAITING + 3)
        self.assertIn('ok', said)

    def test_a_player_with_no_map_ends_the_line_over_an_order_and_is_called_again(self):
        listener, caller = self.line(mapper=None)                   # a player that was handed no mapper
        self.assertEqual(caller.order('forget', 'AB12-3'), 'ok')
        self.assertTrue(wait_for(lambda: listener.numbers()['ended'] == {'broke a rule: forget: this player has no map': 1}))
        self.assertTrue(wait_for(lambda: caller.numbers()['live'] and caller.numbers()['lines'] >= 2))     # its line comes back by itself

    def test_a_map_that_cannot_be_changed_is_counted_and_the_line_goes_on(self):
        class Broken:
            def take(self, message):
                raise RuntimeError('the disk is gone')
        listener, caller = self.line(mapper=Broken())
        self.assertEqual(caller.order('forget', 'AB12-3'), 'ok')
        self.assertTrue(wait_for(lambda: listener.numbers()['maps_failed'] == 1))
        beats = listener.numbers()['beats']
        self.assertTrue(wait_for(lambda: listener.numbers()['beats'] >= beats + 3))
        self.assertEqual((listener.numbers()['ended'], caller.numbers()['lines']), ({}, 1))

    def test_a_player_on_the_code_before_still_answers_and_every_byte_of_it_is_thrown_away(self):
        """A slave until it has fetched: it echoes each beat and answers an order
        with its whole map. The line stays up, and none of it is read."""
        said = []

        def before(tls):
            tls.settimeout(0.1)
            held, end = b'', time.monotonic() + 1.5
            while time.monotonic() < end:
                try:
                    data = tls.recv(4096)
                except TimeoutError:
                    continue
                if not data:
                    return
                held += data
                while b'\n' in held:
                    line, held = held.split(b'\n', 1)
                    message = json.loads(line)
                    answer = (b'{"name":"echo","number":%d,"show":1000.5}\n' % message['number'] if message['name'] == 'beat' else
                              b'{"name":"map","case":"7000d","test":"","test_device":"","devices":["AB12-3 lx 18","34CD-13 titan 44"]}\n')
                    tls.sendall(answer)
                    said.append(len(answer))
        player = FakePlayer(self.key, before)
        self.addCleanup(player.close)
        with beatlink.Caller(self.key, LOOP, settings, port=player.port, **CALLS) as caller:
            self.assertTrue(wait_for(lambda: caller.numbers()['live']))
            self.assertEqual(caller.order('forget', 'AB12-3'), 'ok')
            self.assertTrue(wait_for(lambda: len(said) >= 12))
            self.assertTrue(wait_for(lambda: caller.numbers()['thrown'] >= sum(said[:12])))
            numbers = caller.numbers()
        self.assertEqual((numbers['lines'], numbers['live'], numbers['ended'], numbers['orders']), (1, True, {}, 1))
        self.assertGreater(numbers['thrown'], 12 * 30)


if __name__ == '__main__':
    unittest.main()
