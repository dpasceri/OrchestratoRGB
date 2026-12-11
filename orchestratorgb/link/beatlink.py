"""The beat's line: one sealed TCP line between the leader and a player.

docs/MULTI_MACHINE.md ("The beat, as it is built", "What may cross the network")
has the design and its rules. The player listens and the leader calls; a player calls
no one, and it says nothing either: the leader's messages go one way, and whatever a
player sends on the line is thrown away by the leader unread. Only what beat.py
writes travels on it. (The seal's own handshake, and the receipts the network gives
for what arrives, still go both ways: they are the system's, below anything here, and
no part of them is ever a message.) Nothing here touches a light, a hub or the app,
and nothing listens unless someone starts it by hand, for a trial:

    python3 -m orchestratorgb.link.beatlink newkey FILE
    python3 -m orchestratorgb.link.beatlink takekey CARRIED FILE
    python3 -m orchestratorgb.link.beatlink listen --key FILE --bind ADDRESS --leader ADDRESS [--port N] [--seconds N]
    python3 -m orchestratorgb.link.beatlink call --key FILE --player ADDRESS [--port N] [--seconds N]

The seal
--------
TLS and a pre-shared key, through Python's own ssl and its callbacks for such keys
(SSLContext.set_psk_server_callback and set_psk_client_callback, there since 3.13; read
in the 3.14 documentation). No certificates, and no way in without the key.

- TLS 1.3 only, both ways. In TLS 1.3 a key from these callbacks is used with a fresh
  key exchange beside it: the leader offers the key for that way alone ("psk_dhe_ke"),
  and OpenSSL takes a key without one only under an option Python's ssl does not offer.
  So each line is sealed with keys made for it and thrown away after: whoever gets the
  key later cannot open a line recorded before. TLS 1.2 has such ciphers too (ECDHE-PSK
  and DHE-PSK) but the ones without as well, and it is refused.
- TLS 1.3's ciphers are TLS_AES_256_GCM_SHA384, TLS_CHACHA20_POLY1305_SHA256 and
  TLS_AES_128_GCM_SHA256. set_ciphers() does not reach them and this Python has no other
  way to choose. A key from these callbacks goes only with the two that use SHA-256, and
  with no certificate loaded OpenSSL picks among those. With Python 3.14.4 and
  OpenSSL 3.5.5 a line agrees on TLS_CHACHA20_POLY1305_SHA256 with the key exchange
  X25519MLKEM768; tests/test_beatlink.py reads what was agreed off the wire.
- In TLS 1.3 a key that is declined does not end a handshake by itself: the other side
  may go on with a certificate instead. So the player has none to go on with, the leader
  trusts none (CERT_REQUIRED, with nothing to check one against), and both close a line
  the key was not used on (session_reused). A caller with another key, or none, gets no
  further than the handshake.
- IDENTITY, sent with the key, is the same for everyone: it names this kind of line and
  its version, never a machine. No session tickets: every line has its own handshake.
- The two seals are made with ssl.SSLContext itself, never ssl.create_default_context,
  which writes every line's keys to the file SSLKEYLOGFILE names when that is set. The
  OpenSSL this was tried on reads no such setting of its own (no sslkeylog in its build).

The key is 32 random bytes from secrets (new_key), kept as 64 hexadecimal digits and a
newline in a file only its owner can read (write_key, read_key), and never printed: no
message, error or count here holds it or anything made from it. Those two functions are
the only ones that touch a key file. Windows keeps no such modes: there both go through
orchestratorgb/link/private.py, which makes the file with permissions that name its owner alone and
asks Windows who may read it. A key carried from the leader (on a stick, say) arrives as
a file anyone on the player may read; takekey reads it and keeps it as a key file of the
player's own, and the carried copy is then the owner's to delete.

The player's side: Listener
---------------------------
It listens on one address and one port (PORT unless told), never on every address, for
one leader's address and the key. What was decided, each proven in tests/test_beatlink.py:

- A caller from any other address is closed at once, before a byte is read.
- One line at a time. While a line is live, any other caller is closed at once: a second
  caller cannot take a live line over. A line is live while messages it takes keep coming
  (a beat out of order or twice is not one); QUIET (2 s, eight beats) without one ends it,
  and so does a message that is not whole by then. So a leader that restarted gets back in
  at once when its old line closed with it, and within QUIET and its own PAUSE (3 s) when
  the old line was left hanging (a PC that lost its power, a cable pulled).
- A caller has HANDSHAKE (2 s) from the moment it is taken to the end of the handshake,
  however it sends: one that says nothing, says it slowly or never finishes is dropped
  then. WAITING (4) callers may be in their handshake at once, each on its own thread, so
  one slow caller does not hold the door for the leader; more are closed at once. Callers
  that keep all four places full from the leader's own address can keep the leader out,
  and get no further: without the beat the player plays on by its own clock. They would
  be something running on the leader's PC, or a machine on the same network that has
  taken the leader's address for itself.
- A line that breaks any rule of beat.py is closed at once, as is one with more than
  MOST_A_SECOND (40) messages in a second (the leader sends 4).
- A caller can make it do four things and nothing else: take a beat (the player's clock
  and the settings it hands on), keep the percent the leader's dial says for its fans
  (fans(): whoever holds the hubs asks for it), keep the show time of the picture Time
  Warp holds the leader's fans on (it goes into the settings with the next beat, as
  `warp_picture`), and hand one of the map's orders to its mapper. It answers none, nor
  anything else: a Listener never writes a message. The settings stay as they were when
  no beat comes.

The leader's side: Caller
-------------------------
It calls one player and keeps the line: a beat every EVERY (a quarter of a second) with
the settings a function hands it, and a new call PAUSE (1 s) after the line is lost. Its
numbers can be asked for at any time and never wait for the line.

It believes a player in nothing, because it reads nothing: what a player sends is
taken off the line so that it cannot pile up, counted by its bytes, and thrown away
without being looked at. (A player on older code echoes each
beat; that goes the same way.) More than THROWN_MOST bytes in a second ends the line.

The fans: fans(), when given, says the percent the leader's dial wants of
this player's fans, and the caller sends it as a message of its own, again every
FANS_EVERY (a setting, never a press) and at once when it changes. A player on older
code does not know the message and ends the line over it, and nothing can say so
beforehand, since a player says nothing. So the caller goes by what the line itself
shows: it sends none to a player that still sends on the line (older code), and when a
line ends within FANS_GRACE of its first fans message the player
is taken not to know it and is sent none for FANS_BEHIND (ten minutes), or until a line
to it that was up ends for any other reason: its program may then have been started anew
on newer code, and the next line tells it again. takes_fans says whether this player's
fans are on the dial now.

The hold: when the settings say that Time Warp holds the leader's fans on
the theme's picture (`warp_picture`, the show time it was taken at; a beat's own fields
can say only a held colour), the caller says so in a message of its own (beat.hold),
which goes out just before a beat: when a picture is taken, again every HOLD_EVERY while
it stands, and once when it ends. The listener keeps it and puts it into the settings
with the beat that follows, so a player hears of the two as one change: from a held
colour to the picture, or from the picture to a colour, it never sees Time Warp off in
between. A hold that is no longer said ends by itself at the player, HOLD_QUIET after
its last message, so one whose end was lost with a line does not stand for ever. While
no picture is held nothing is sent, and a player that does not know the message is left
alone; one that ends the line over its first is taken not to know it and is sent none
for FANS_BEHIND or until its program may have been started anew, as with the fans'
(the beat then tells it Time Warp is off, and it goes on with the theme). The first of
the two kinds on a line never goes within
FANS_GRACE of the other's first, so the line's end says which one was not known.

Tornado Mode: tornado(), when given, says whether the leader's Tornado Mode
blows (every fan at its most: tornado.py). While it does the fans' message already says
100; the caller also says so in a message of its own (beat.tornado), for the fans a
player has that the dial never moves (its graphics card's): when it begins, again every
TORNADO_EVERY while it blows, and once when it ends. A player lets go by itself
TORNADO_QUIET after the last one (Listener.tornado), so one whose end was lost with a
line does not blow for ever. Only a player whose fans are on the dial is told (it knows
the fans' message, and its line outlived the first of them), and never within
FANS_GRACE of the hold's first, so the line's end still says which message a player did
not know: one that ends the line over its first tornado message is sent none for
FANS_BEHIND, or until its program may have been started anew, as with the other two.

Whether a player is there is told by the line alone. It is up while the player's
machine takes what is sent: when nothing sent has been received for DEAD (3 s), the
system gives the line up (the leader asks it to, where the system can: Linux's
TCP_USER_TIMEOUT; elsewhere the system's own, slower patience). So a PC that is off, or
unplugged, is seen within seconds. What cannot be seen any more: a player whose
program hangs while its PC stays up goes on counting as there until the system's
buffers are full, which at a beat's size is a minute or more. Such a player's lights
and fans are its own to look after, as they always were.

Everything that waits takes its stopwatch and its times as arguments, so the tests can run
a line in a fraction of the time.
"""
import collections
import contextlib
import errno
import ipaddress
import os
import re
import secrets
import select
import socket
import ssl
import stat
import statistics
import threading
import time

from .. import __version__
from . import beat

PORT = 27610                # the player's
IDENTITY = 'ledlab-beat-1'  # sent with the key: this kind of line, version 1
KEY_BYTES = 32

EVERY = 0.25                # seconds between two beats
PAUSE = 1.0                 # seconds the leader waits before it calls again
CONNECT = 2.0               # seconds a call may take to be answered
HANDSHAKE = 2.0             # seconds from a caller taken to its handshake done
QUIET = 2.0                 # seconds a line may go without a whole message
SEND = 1.0                  # seconds one message may take to go out
WAITING = 4                 # callers that may be in their handshake at once
MOST_A_SECOND = 40          # messages a player takes in a second
POLL = 0.1                  # seconds a waiting thread looks up to see whether it is stopped
BACKLOG = 8
ORDERS_WAITING = 8          # map orders that may wait for the line at once
FANS_EVERY = 1.0            # seconds between two fans messages when the dial stands still
FANS_SOON = 0.25            # ... and the least between two when it is turning
FANS_WAIT = 1.0             # seconds a line is up, with the player silent, before its first fans message
FANS_GRACE = 1.0            # a line that ends within this of its first fans message: the player does not know it
FANS_BEHIND = 600.0         # seconds such a player is then sent none
TORNADO_EVERY = 1.0         # seconds between two tornado messages while the leader's Tornado Mode blows
TORNADO_QUIET = 5.0         # a player lets go of it this long after the last one that said it blows
HOLD_EVERY = 1.0            # seconds between two hold messages while Time Warp holds the same picture
HOLD_QUIET = 3.0            # seconds after its last message that a hold still stands at the player
DEAD = 3.0                  # seconds what the leader sent may go unreceived before the line is given up
THROWN_MOST = 65536         # bytes a player may send in a second, all thrown away unread, before the leader hangs up


# The key ----------------------------------------------------------------------------------

class KeyFileError(ValueError):
    """A key file that cannot be used. The reason never holds anything read from it."""


def new_key():
    """A key for one player: 32 random bytes from secrets."""
    return secrets.token_bytes(KEY_BYTES)


def _key(key):
    if type(key) is not bytes or len(key) != KEY_BYTES:
        raise ValueError(f'a key is {KEY_BYTES} bytes')
    return key


WINDOWS = os.name == 'nt'   # no file modes there: a key file is kept and checked through private.py


def write_key(path, key):
    """Write `key` to a new file at `path` that only its owner can read and change: 64
    hexadecimal digits and a newline. A file that is there already is never written over."""
    key = _key(key)
    if WINDOWS:
        return _write_key_private(path, key.hex().encode('ascii') + b'\n')
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0)
    try:
        fd = os.open(path, flags, 0o600)
    except FileExistsError:
        raise KeyFileError(f'{path} is there already: a key is never written over') from None
    except OSError as error:
        raise KeyFileError(f'{path} cannot be made: {error.strerror}') from None
    written = False
    try:
        if os.name == 'posix':
            os.fchmod(fd, 0o600)            # whatever the umask was
        data = key.hex().encode('ascii') + b'\n'
        while data:
            data = data[os.write(fd, data):]
        os.fsync(fd)
        written = True
    finally:
        os.close(fd)
        if not written:
            with contextlib.suppress(OSError):
                os.unlink(path)


def _write_key_private(path, data):
    """write_key where a mode means nothing: through private.py, which makes the file with
    permissions of its own that name this user alone."""
    from . import private
    if os.path.lexists(path):
        raise KeyFileError(f'{path} is there already: a key is never written over')
    try:
        private.write_private(path, data)
    except OSError as error:
        raise KeyFileError(f'{path} cannot be made: {error.strerror or type(error).__name__}') from None


def _others_may_read(path):
    """read_key where a mode means nothing: ask through private.py who may read the file."""
    from . import private
    try:
        return not private.is_private(path)
    except OSError:
        raise KeyFileError(f'this machine would not say who may read {path}') from None


def take_key(carried, path):
    """Keep a key that was carried here: read it from the file at `carried`, which anyone
    may be able to read (a stick's file has no owner), and write it to a new key file at
    `path` that is its owner's alone. The carried file is left as it is: deleting it is
    for whoever carried it. Nothing of the key is given back or said."""
    flags = os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_BINARY', 0)
    try:
        fd = os.open(carried, flags)
    except OSError as error:
        raise KeyFileError(f'the carried key {carried} cannot be opened: {error.strerror}') from None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise KeyFileError(f'{carried} is not a plain file')
        data = os.read(fd, 128)
    finally:
        os.close(fd)
    digits = data.strip()
    if len(data) > 100 or not re.fullmatch(rb'[0-9A-Fa-f]{64}', digits):
        raise KeyFileError(f'{carried} does not hold a key (64 hexadecimal digits)')
    write_key(path, bytes.fromhex(digits.decode('ascii')))


def read_key(path):
    """The key in the file at `path`. Refused (KeyFileError) for anything but a plain file
    holding one key, and for a file that is not its reader's own or that others may read
    or change: by its mode on Linux (any POSIX system), by its permissions on Windows."""
    flags = os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_BINARY', 0)    # a pipe cannot hold it up
    try:
        fd = os.open(path, flags)
    except FileNotFoundError:
        raise KeyFileError(f'there is no key file at {path}') from None
    except OSError as error:
        raise KeyFileError(f'the key file {path} cannot be opened: {error.strerror}') from None
    try:
        held = os.fstat(fd)
        if not stat.S_ISREG(held.st_mode):
            raise KeyFileError(f'{path} is not a plain file')
        if WINDOWS:
            if _others_may_read(path):
                raise KeyFileError(f'others may read {path}, or it is not yours: a key file is its '
                                   "owner's alone (takekey keeps a carried key so)")
        elif os.name == 'posix':
            if held.st_uid != os.getuid():
                raise KeyFileError(f'{path} belongs to someone else')
            if held.st_mode & 0o077:
                raise KeyFileError(f'others may read or change {path} (its mode is '
                                   f'{stat.S_IMODE(held.st_mode):03o}): a key file is its owner\'s alone, mode 600')
        data = os.read(fd, 128)
    finally:
        os.close(fd)
    digits = data.strip()
    if len(data) > 100 or not re.fullmatch(rb'[0-9A-Fa-f]{64}', digits):
        raise KeyFileError(f'{path} does not hold a key (64 hexadecimal digits)')
    return bytes.fromhex(digits.decode('ascii'))


# The seal ---------------------------------------------------------------------------------

def _can_seal():
    if not (getattr(ssl, 'HAS_PSK', False) and ssl.HAS_TLSv1_3):
        raise RuntimeError("this Python's ssl cannot seal a line with TLS 1.3 and a pre-shared key")


def player_context(key):
    """The player's seal (the TLS server's side). It loads no certificate, so a caller
    whose key is declined has nothing else to go on with."""
    _can_seal()
    key = _key(key)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_3
    context.num_tickets = 0
    context.set_psk_server_callback(lambda identity: key if identity == IDENTITY else b'')
    return context


def leader_context(key):
    """The leader's seal (the TLS client's side). It trusts no certificate, so a player
    that declines the key and shows one instead is refused."""
    _can_seal()
    key = _key(key)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_3
    context.check_hostname = False          # no names: the key is what is checked
    context.verify_mode = ssl.CERT_REQUIRED  # with nothing loaded to check against
    context.set_psk_client_callback(lambda hint: (IDENTITY, key))
    return context


class _Ended(Exception):
    """A caller or a line came to an end; str() says why, in plain words."""


def finish_handshake(tls, deadline, stopwatch, stop):
    """Finish the handshake of a TLS socket in non-blocking mode by `deadline` (a stopwatch
    time) at the latest, however the other side sends. Ends (_Ended) when it fails, takes
    too long, is stopped, or ends without the key."""
    while True:
        try:
            tls.do_handshake()
            break
        except ssl.SSLWantReadError:
            wanted = ([tls], [])
        except ssl.SSLWantWriteError:
            wanted = ([], [tls])
        except OSError:                     # ssl.SSLError among them: another key, no key, not TLS
            raise _Ended('the handshake failed') from None
        left = deadline - stopwatch()
        if left <= 0:
            raise _Ended('the handshake took too long')
        if stop.is_set():
            raise _Ended('stopped')
        try:
            select.select(*wanted, [], min(left, POLL))
        except (OSError, ValueError):
            raise _Ended('the handshake failed') from None
    if tls.version() != 'TLSv1.3' or not tls.session_reused:
        raise _Ended('the key was not used')


# Lines ------------------------------------------------------------------------------------

class _Lines:
    """What comes on a line, cut into lines as beat.py reads them. Never more than one
    line's worth is held: one that runs past beat.MOST is refused before the rest comes."""

    def __init__(self):
        self.held = bytearray()

    def add(self, data):
        self.held += data
        while True:
            end = self.held.find(b'\n')
            if end < 0:
                break
            line = bytes(self.held[:end + 1])
            del self.held[:end + 1]
            yield line
        if len(self.held) >= beat.MOST:
            raise beat.Refused(f'longer than {beat.MOST} bytes')


def _address(text, what):
    """One IPv4 address, given as text (four numbers with dots) and never as a name: no
    name is looked up."""
    try:
        if type(text) is not str:
            raise TypeError
        address = ipaddress.IPv4Address(text)
    except (ValueError, TypeError):
        raise ValueError(f'{what} is not an IPv4 address (four numbers with dots)') from None
    if address.is_unspecified:
        raise ValueError(f'{what} must be one address, not every address')
    if address.is_multicast or address == ipaddress.IPv4Address('255.255.255.255'):
        raise ValueError(f"{what} must be one machine's address")
    return str(address)


def _port(value, pick=False):
    if type(value) is not int or not (0 if pick else 1) <= value <= 65535:
        raise ValueError(f'a port is a whole number from {0 if pick else 1} to 65535')
    return value


def _closed(sock):
    with contextlib.suppress(OSError):
        sock.close()


def _at_once(sock):
    """Every message goes out the moment it is written. Without this a small write waits
    for the other side to answer the one before (seen on a real line: the first beat after a
    hello was 40 ms late)."""
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)


# The player's side ------------------------------------------------------------------------

class Listener:
    """The player's side of the line (see the top of this file). start() binds and returns
    at once; the line is served on threads of its own until stop().

        with Listener(key, bind, leader, hand_on=lights.settings) as listener:
            ...                             # listener.clock.now() is the show time

    hand_on(settings), when given, is called with the settings (beat.settings, and
    `warp_picture`: the show time of the picture Time Warp holds the leader's fans on, as
    the leader's hold message last said, or None) whenever a beat brings new ones, on the
    line's thread: it must return at once.

    mapper, when given, is this machine's map for the leader's mapper (machine.Mapper):
    each of the leader's map orders (beat.MAP_ORDERS) is handed to its take(), on the
    line's thread. Without one the player has no map to change, and such a message ends
    the line like any it does not know.

    Nothing is ever answered: this class writes no message on the line."""

    def __init__(self, key, bind, leader, port=PORT, hand_on=None, stopwatch=time.monotonic,
                 handshake=HANDSHAKE, quiet=QUIET, waiting=WAITING, most_a_second=MOST_A_SECOND,
                 mapper=None, hold_quiet=HOLD_QUIET):
        self._context = player_context(key)
        self.bind = _address(bind, 'the address to listen on')
        self.leader = _address(leader, "the leader's address")
        self.port = _port(port, pick=True)
        self.hand_on = hand_on
        self.mapper = mapper
        self.stopwatch = stopwatch
        self.clock = beat.PlayerClock(stopwatch)
        self.handshake, self.quiet = handshake, quiet
        self.waiting, self.most_a_second = waiting, most_a_second
        self.hold_quiet = hold_quiet
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._socket = None
        self._accepting = None
        self._threads = set()
        self._live = False
        self._waiting = 0
        self._settings = None
        self._fans = None                       # (the percent the leader's dial last said, the stopwatch then)
        self._hold = None                       # (the show time of the picture Time Warp holds, or None: none; the stopwatch then)
        self._tornado = None                    # (whether the leader's Tornado Mode blows, as last said; the stopwatch then)
        self._numbers = {'lines': 0, 'beats': 0, 'stale': 0, 'missed': 0, 'longest': 0.0,
                         'hand_on_failed': 0, 'maps': 0, 'maps_failed': 0, 'fans': 0, 'holds': 0, 'tornadoes': 0}
        self._refused = collections.Counter()   # callers closed before they had a line, by why
        self._ended = collections.Counter()     # lines, by how they ended
        self._last_end = None
        self._last_number = self._last_at = None

    def __enter__(self):
        return self.start()

    def __exit__(self, *error):
        self.stop()

    def start(self):
        listening = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            if os.name == 'nt':             # no other program may take the port beside us
                listening.setsockopt(socket.SOL_SOCKET, getattr(socket, 'SO_EXCLUSIVEADDRUSE'), 1)
            else:                           # a stopped listener's port can be bound again at once
                listening.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listening.bind((self.bind, self.port))
            listening.listen(BACKLOG)
            listening.settimeout(POLL)
        except BaseException:
            listening.close()
            raise
        self._socket = listening
        self.port = listening.getsockname()[1]
        self._stop.clear()
        self._accepting = threading.Thread(target=self._accept, name='beat-listener', daemon=True)
        self._accepting.start()
        return self

    def stop(self):
        """Stop listening and close the line; the clock and the last settings stay."""
        self._stop.set()
        if self._accepting is not None:
            self._accepting.join()
        if self._socket is not None:
            _closed(self._socket)
        with self._lock:
            threads = list(self._threads)
        for thread in threads:
            thread.join()

    def numbers(self):
        """What it has heard, at once: never waits for the line."""
        with self._lock:
            out = dict(self._numbers)
            out.update(live=self._live, waiting=self._waiting, refused=dict(self._refused),
                       ended=dict(self._ended), last_end=self._last_end,
                       settings=None if self._settings is None else dict(self._settings))
        out.update(clock=self.clock.number, retaken=self.clock.retaken)
        return out

    @property
    def settings(self):
        """The settings of the last beat taken, or None before any; they stay without one."""
        with self._lock:
            return None if self._settings is None else dict(self._settings)

    def fans(self, within):
        """The percent the leader's dial says for this player's fans, when it was said
        within the last `within` seconds; else None: a leader that is gone, or one that
        has no dial for this player, says nothing, and the fans are the player's own."""
        with self._lock:
            held = self._fans
        if held is None or self.stopwatch() - held[1] > within:
            return None
        return held[0]

    def tornado(self, within=TORNADO_QUIET):
        """True while the leader's Tornado Mode blows: it said so within the last
        `within` seconds and has not said since that it ended. A leader that is gone
        says nothing, and the fans are the player's own again."""
        with self._lock:
            held = self._tornado
        return held is not None and held[0] and self.stopwatch() - held[1] <= within

    def _refuse(self, raw, why):
        _closed(raw)
        with self._lock:
            self._refused[why] += 1

    def _accept(self):
        while not self._stop.is_set():
            try:
                raw, (host, _) = self._socket.accept()
            except TimeoutError:
                continue
            except OSError:                 # too many files open, and such: look again shortly
                self._stop.wait(POLL)
                continue
            if host != self.leader:
                self._refuse(raw, "not the leader's address")
                continue
            with self._lock:
                why = ('a line is live' if self._live else
                       'too many callers waiting' if self._waiting >= self.waiting else None)
                if why is None:
                    self._waiting += 1
            if why is not None:
                self._refuse(raw, why)
                continue
            thread = threading.Thread(target=self._caller, args=(raw,), name='beat-line', daemon=True)
            with self._lock:
                self._threads.add(thread)
            thread.start()

    def _caller(self, raw):
        try:
            tls = None
            try:
                _at_once(raw)
                raw.setblocking(False)
                tls = self._context.wrap_socket(raw, server_side=True, do_handshake_on_connect=False)
                finish_handshake(tls, self.stopwatch() + self.handshake, self.stopwatch, self._stop)
            except (_Ended, OSError) as error:
                self._refuse(tls or raw, str(error) if isinstance(error, _Ended) else 'the handshake failed')
                return
            finally:
                with self._lock:
                    self._waiting -= 1
            with self._lock:
                taken = not self._live
                if taken:
                    self._live = True
                    self._numbers['lines'] += 1
            if not taken:
                self._refuse(tls, 'a line is live')
                return
            why = 'the line broke'
            try:
                why = self._serve(tls)
            finally:
                _closed(tls)
                with self._lock:
                    self._live = False
                    self._ended[why] += 1
                    self._last_end = why
        finally:
            with self._lock:
                self._threads.discard(threading.current_thread())

    def _serve(self, tls):
        """One line, until it ends: why it did."""
        stopwatch = self.stopwatch
        self.clock.begin_line()
        self._last_number = self._last_at = None
        lines = _Lines()
        heard = second = stopwatch()            # the last whole message, the start of this second
        count = 0
        while True:
            if self._stop.is_set():
                return 'stopped'
            left = heard + self.quiet - stopwatch()
            if left <= 0:
                return f'nothing whole came for {self.quiet:g} s'
            try:
                tls.settimeout(min(left, POLL))
                data = tls.recv(beat.MOST)
            except TimeoutError:
                continue
            except OSError:
                return 'the line broke'
            if not data:
                return 'the leader hung up'
            arrived = stopwatch()
            try:
                for line in lines.add(data):
                    message = beat.from_leader(line)
                    if arrived - second >= 1.0:
                        second, count = arrived, 0
                    count += 1
                    if count > self.most_a_second:
                        return f'more than {self.most_a_second} messages in a second'
                    if self._take(message, arrived):    # a beat out of order or twice does not even count as heard
                        heard = arrived
            except beat.Refused as refused:
                return f'broke a rule: {refused}'

    def _take(self, message, arrived):
        """A message the line believed: whether it counts as heard (a beat out of order
        or twice does not). Nothing is answered."""
        if message['name'] == 'fans':
            with self._lock:
                self._fans = (message['percent'], arrived)
                self._numbers['fans'] += 1
            return True
        if message['name'] == 'tornado':
            with self._lock:
                self._tornado = (message['on'], arrived)
                self._numbers['tornadoes'] += 1
            return True
        if message['name'] == 'hold':           # kept for the beat that follows it: the two are one change
            with self._lock:
                self._hold = (message['at'] if message['held'] else None, arrived)
                self._numbers['holds'] += 1
            return True
        if message['name'] in beat.MAP_ORDERS:
            if self.mapper is None:
                raise beat.Refused(f"{message['name']}: this player has no map")
            try:
                self.mapper.take(message)
            except Exception:               # the map's trouble, not the line's: it is counted
                with self._lock:
                    self._numbers['maps_failed'] += 1
            with self._lock:
                self._numbers['maps'] += 1
            return True
        number = message['number']
        if self.clock.heard(number, message['show'], message['trip'], arrived) == 'stale':
            with self._lock:
                self._numbers['stale'] += 1
            return False
        settings = beat.settings(message)
        with self._lock:
            hold = self._hold
            # The picture Time Warp holds, while the leader keeps saying so. A beat's own held
            # colour comes first: a leader holds one or the other.
            settings['warp_picture'] = (hold[0] if hold is not None and not settings['warp']
                                        and arrived - hold[1] <= self.hold_quiet else None)
            numbers = self._numbers
            numbers['beats'] += 1
            if self._last_number is not None and number > self._last_number + 1:
                numbers['missed'] += number - self._last_number - 1
            if self._last_at is not None:
                numbers['longest'] = max(numbers['longest'], arrived - self._last_at)
            changed = settings != self._settings
            self._settings = settings
        self._last_number, self._last_at = number, arrived
        if changed and self.hand_on is not None:
            try:
                self.hand_on(dict(settings))
            except Exception:               # the lights' trouble, not the line's: it is counted
                with self._lock:
                    self._numbers['hand_on_failed'] += 1
        return True


# The leader's side ------------------------------------------------------------------------

BEAT_SETTINGS = ('theme', 'theme_at', 'brightness', 'warp', 'warp_colour', 'warp_turn')


def _give_up_after(sock, seconds):
    """Ask the system to give a line up when what was sent on it has gone unreceived for
    `seconds`. A player says nothing whether all is well or its PC has lost its power, so
    this is the only thing that tells the two apart. Linux has it to the millisecond
    (TCP_USER_TIMEOUT); Windows has it in whole seconds (TCP_MAXRT); where neither is
    there, or the system will not take it, the system's own patience stands, which is
    longer. True when the system took it."""
    for option, value in (('TCP_USER_TIMEOUT', max(1, round(seconds * 1000))), ('TCP_MAXRT', max(1, round(seconds)))):
        if hasattr(socket, option):
            try:
                sock.setsockopt(socket.IPPROTO_TCP, getattr(socket, option), value)
                return True
            except OSError:
                pass
    return False


class Caller:
    """The leader's side of the line (see the top of this file), for one player. start()
    returns at once; the calls go on, on a thread of their own, until stop().

    settings() is asked on every beat for a dict of BEAT_SETTINGS (beat.FIELDS has their
    kinds and ranges), on the line's thread: it must answer at once. When it fails, or
    gives what a beat cannot carry, that beat is not sent and the line goes on.

    The map: order() sends one of the leader's map orders (beat.MAP_ORDERS) on the line
    that is live, between two beats. Nothing comes back for it: whoever orders keeps
    its own copy of the map (leading.Slaves).

    Nothing a player sends is read. It is taken off the line, counted by its bytes
    (`thrown`) and thrown away.

    fans(), when given, is asked for the percent the leader's dial says for this player's
    fans (a whole number, or None for none), on the line's thread: it must answer at
    once. See "The fans" at the top of this file.

    The settings may also hold `warp_picture`: the show time of the picture Time Warp
    holds the leader's fans on, or None (also when it is missing). It goes in a message
    of its own before a beat. See "The hold" at the top of this file."""

    def __init__(self, key, player, settings, port=PORT, version=__version__, wall=time.time,
                 stopwatch=time.monotonic, every=EVERY, pause=PAUSE, connect=CONNECT, handshake=HANDSHAKE,
                 dead=DEAD, send=SEND, show=None, fans=None, fans_wait=FANS_WAIT, fans_grace=FANS_GRACE,
                 fans_behind=FANS_BEHIND, hold_every=HOLD_EVERY, tornado=None, tornado_every=TORNADO_EVERY):
        self._context = leader_context(key)
        self.player = _address(player, 'the player')
        self.port = _port(port)
        self.settings = settings
        self.version = beat.VERSION('version', version)
        self.stopwatch = stopwatch
        self.show = show or beat.ShowClock(wall, stopwatch)     # a master with several slaves hands all one clock
        self.every, self.pause, self.connect, self.handshake = every, pause, connect, handshake
        self.dead, self.send = dead, send
        self.fans, self.fans_wait, self.fans_grace, self.fans_behind = fans, fans_wait, fans_grace, fans_behind
        self._fans_first = None                 # when this line's first fans message went (the stopwatch); None: none yet
        self._fans_refused = None               # when a line last ended right after its first fans message
        self.hold_every = hold_every
        self._hold_first = None                 # when this line's first hold message went; None: none yet
        self._hold_refused = None               # when a line last ended right after its first hold message
        self._hold_said = None                  # the picture this line last said is held (its show time); None: none stands by it
        self._hold_said_at = None               # ... and when it said so
        self.tornado, self.tornado_every = tornado, tornado_every
        self._storm_first = None                # when this line's first tornado message went; None: none yet
        self._storm_refused = None              # when a line last ended right after its first tornado message
        self._storm_said = False                # this line last said that Tornado Mode blows
        self._storm_said_at = None              # ... and when it said so
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread = None
        self._number = 0
        self._live = False
        self._numbers = {'lines': 0, 'beats': 0, 'unmade': 0, 'orders': 0, 'unsent': 0, 'thrown': 0, 'fans': 0, 'fans_refused': 0,
                         'holds': 0, 'hold_refused': 0, 'tornadoes': 0, 'tornado_refused': 0}
        self._orders = collections.deque()      # the map's orders waiting for the line: (the line's bytes, whom to tell)
        self._ended = collections.Counter()     # calls, by how they ended
        self._last_end = None

    def __enter__(self):
        return self.start()

    def __exit__(self, *error):
        self.stop()

    def start(self):
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name='beat-caller', daemon=True)
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join()

    def numbers(self):
        """What it has sent, at once: never waits for the line. `thrown`: the bytes the
        player sent, all thrown away unread. `unsent`: orders that were waiting when
        their line ended, and so never went."""
        with self._lock:
            out = dict(self._numbers)
            out.update(live=self._live, ended=dict(self._ended), last_end=self._last_end)
        return out

    @property
    def takes_fans(self):
        """True while this player's fans are on the leader's dial: a line is up, fans
        messages go out on it, and it outlived the first of them (a player that does
        not know the message ends the line over it at once)."""
        with self._lock:
            return self._live and self._fans_first is not None and self.stopwatch() - self._fans_first > self.fans_grace

    @property
    def takes_tornado(self):
        """True while this player is told when the leader's Tornado Mode blows: its fans
        are on the dial, and it has not ended a line over that message lately (one
        that does not know it yet is left alone with it for fans_behind)."""
        with self._lock:
            now = self.stopwatch()
            return (self._live and self._fans_first is not None and now - self._fans_first > self.fans_grace
                    and (self._storm_refused is None or now - self._storm_refused >= self.fans_behind))

    def order(self, name, *values, sent=None):
        """Send one of the map's orders (beat.test, entry, forget, air, by its name and
        its fields in their order). 'ok': it waits for the line and goes within a
        moment. 'refused': not such an order. 'offline': no line is live. 'busy': too
        many wait already. Never waits for the line.

        sent(), when given, is called on the line's thread once the order has gone out,
        and must return at once; it is not called for an order whose line ended first.
        Nothing ever says that the player took it: no player answers."""
        if name not in beat.MAP_ORDERS:
            return 'refused'
        try:
            line = getattr(beat, name)(*values)
        except (beat.Refused, TypeError):
            return 'refused'
        with self._lock:
            if not self._live:
                return 'offline'
            if len(self._orders) >= ORDERS_WAITING:
                return 'busy'
            self._orders.append((line, sent))
        return 'ok'

    def _run(self):
        while not self._stop.is_set():
            try:
                why = self._call()
            except Exception:                   # a fault of ours on one line must not end the calling
                why = 'the caller failed'
            with self._lock:
                self._ended[why] += 1
                self._last_end = why
            if not self._stop.is_set():
                self._stop.wait(self.pause)

    def _call(self):
        """One call, from dialling to the line's end: why it ended."""
        try:
            raw = socket.create_connection((self.player, self.port), timeout=self.connect)
        except ConnectionRefusedError:
            return 'nothing listens there'
        except TimeoutError:
            return 'no answer'
        except OSError:
            return 'the player cannot be reached'
        tls = raw
        try:
            _at_once(raw)
            _give_up_after(raw, self.dead)
            raw.setblocking(False)
            tls = self._context.wrap_socket(raw, server_side=False, do_handshake_on_connect=False)
            finish_handshake(tls, self.stopwatch() + self.handshake, self.stopwatch, self._stop)
            with self._lock:
                self._live = True
                self._numbers['lines'] += 1
            return self._serve(tls)
        except _Ended as ended:
            return str(ended)
        except TimeoutError as error:           # the system gave the line up, or a message would not go out in time
            return self._gone() if error.errno == errno.ETIMEDOUT else 'the line broke'
        except OSError:
            return 'the line broke'
        finally:
            with self._lock:
                was_up, self._live = self._live, False
                self._numbers['unsent'] += len(self._orders)
                self._orders.clear()            # an order is for the line it was given on, never for a later one
                # The line ended right after its first fans message: this player does not know the
                # message (it ends the line over any it does not know). Nothing else can say so.
                # The same for its first hold message; the two firsts are never that close together.
                ended = self.stopwatch()
                if self._fans_first is not None and ended - self._fans_first <= self.fans_grace:
                    self._fans_refused = ended
                    self._numbers['fans_refused'] += 1
                if self._hold_first is not None and ended - self._hold_first <= self.fans_grace:
                    self._hold_refused = ended
                    self._numbers['hold_refused'] += 1
                if self._storm_first is not None and ended - self._storm_first <= self.fans_grace:
                    self._storm_refused = ended
                    self._numbers['tornado_refused'] += 1
                # A line that was up and ended for any other reason: the player's program may have been
                # started anew, on newer code (it fetched). What it did not know it is told again on
                # the next line, not after the long wait.
                if was_up and ended not in (self._fans_refused, self._hold_refused, self._storm_refused):
                    self._fans_refused = self._hold_refused = self._storm_refused = None
                self._fans_first = self._hold_first = self._storm_first = None
            _closed(tls)

    def _gone(self):
        return f'nothing sent was received for {self.dead:g} s'

    def _serve(self, tls):
        """One line, until it ends: why it did. OSError when sending fails."""
        stopwatch = self.stopwatch
        next_at = second = began = stopwatch()  # the next beat; the start of this second; of this line
        thrown = 0                              # bytes the player sent in this second
        spoke = False                           # the player sent something on this line: it runs older code
        fans_at = fans_was = None               # the last fans message on this line: when, and what it said
        self._hold_said = self._hold_said_at = None
        self._storm_said, self._storm_said_at = False, None
        while True:
            if self._stop.is_set():
                return 'stopped'
            now = stopwatch()
            if now >= next_at:
                self._beat(tls, now, not spoke and now - began >= self.fans_wait)
                next_at += self.every
                if next_at <= now:              # late: the next beat goes in its turn, never a burst
                    next_at = now + self.every
            while True:                         # the map's orders that wait, between two beats
                with self._lock:
                    if not self._orders:
                        break
                    line, sent = self._orders.popleft()
                tls.settimeout(self.send)
                try:
                    tls.sendall(line)
                except OSError:                 # the line ended under it: it never went, and is counted so
                    with self._lock:
                        self._numbers['unsent'] += 1
                    raise
                with self._lock:
                    self._numbers['orders'] += 1
                if sent is not None:
                    try:
                        sent()
                    except Exception:           # the orderer's trouble, not the line's
                        pass
            if self.fans is not None and not spoke and now - began >= self.fans_wait and (
                    self._fans_refused is None or now - self._fans_refused >= self.fans_behind) and (
                    self._fans_first is not None or self._hold_first is None or now - self._hold_first > self.fans_grace):
                wanted = self._dialled()
                if wanted is not None and (fans_at is None or now - fans_at >= FANS_EVERY
                                           or (wanted != fans_was and now - fans_at >= FANS_SOON)):
                    tls.settimeout(self.send)
                    tls.sendall(wanted[1])
                    fans_at, fans_was = now, wanted
                    with self._lock:
                        self._numbers['fans'] += 1
                        if self._fans_first is None:
                            self._fans_first = now
            if self.tornado is not None and not spoke:
                stormed = self._stormed(now)
                if stormed:
                    tls.settimeout(self.send)
                    tls.sendall(stormed)
                    with self._lock:
                        self._numbers['tornadoes'] += 1
                        if self._storm_said and self._storm_first is None:
                            self._storm_first = now
            left = next_at - stopwatch()        # an order that comes now waits POLL at most
            if left <= 0:
                continue
            try:
                tls.settimeout(min(left, POLL))
                data = tls.recv(beat.MOST)
            except TimeoutError as error:
                if error.errno == errno.ETIMEDOUT:
                    return self._gone()
                continue
            if not data:
                return 'the player hung up'
            # What a player sends is never read: it is taken off the line here, so that it
            # cannot pile up, and thrown away. Only its size is counted.
            arrived = stopwatch()
            spoke = True
            if arrived - second >= 1.0:
                second, thrown = arrived, 0
            thrown += len(data)
            with self._lock:
                self._numbers['thrown'] += len(data)
            del data
            if thrown > THROWN_MOST:
                return f'the player sent more than {THROWN_MOST} bytes in a second'

    def _dialled(self):
        """(the percent the dial says for this player's fans, its line), or None when
        there is none to send: no dial, or one that fails or says what no line carries."""
        try:
            percent = self.fans()
            return None if percent is None else (percent, beat.fans(percent))
        except Exception:                       # the dial's trouble, not the line's: nothing is sent
            return None

    def _stormed(self, now):
        """The tornado's line that goes out now, or b'' for none (see "Tornado Mode" at
        the top of this file)."""
        try:
            blows = bool(self.tornado())
        except Exception:                       # its trouble, not the line's: nothing is said to blow
            blows = False
        if not blows:
            if not self._storm_said:
                return b''
            self._storm_said = False            # it ended: said once
            return beat.tornado(False)
        if not self._storm_said:                # nothing stands by this line: is this player to be told at all
            if self._fans_first is None or now - self._fans_first <= self.fans_grace:
                return b''                      # only one whose fans are on the dial, and past the fans' own first's grace
            if self._storm_refused is not None and now - self._storm_refused < self.fans_behind:
                return b''
            if self._storm_first is None and self._hold_first is not None and now - self._hold_first <= self.fans_grace:
                return b''                      # never a first within the hold's own first's grace
        elif now - self._storm_said_at < self.tornado_every:
            return b''
        self._storm_said, self._storm_said_at = True, now
        return beat.tornado(True)

    def _held(self, picture, now, may):
        """The hold's line that goes out before this beat, or b'' for none (see "The hold"
        at the top of this file). `picture`: the show time of the picture Time Warp holds
        the leader's fans on, or None; `may`: this line may begin to say one (it has been
        up for a moment and the player has sent nothing on it)."""
        if picture is None:
            if self._hold_said is None:
                return b''
            self._hold_said = None              # it ended: said once
            return beat.hold(False)
        if self._hold_said is None:             # nothing stands by this line: is this player to be told at all
            if not may or (self._hold_refused is not None and now - self._hold_refused < self.fans_behind):
                return b''
            if self._hold_first is None and self._fans_first is not None and now - self._fans_first <= self.fans_grace:
                return b''                      # never a first within the fans' own first's grace: the line's end must say which
            if self._hold_first is None and self._storm_first is not None and now - self._storm_first <= self.fans_grace:
                return b''                      # nor within the tornado's own first's
        elif picture == self._hold_said and now - self._hold_said_at < self.hold_every:
            return b''
        line = beat.hold(True, picture)
        self._hold_said, self._hold_said_at = picture, now
        return line

    def _beat(self, tls, now=None, may=False):
        """Send the next beat, with the show time stamped as late as can be; before it,
        when one is due, what Time Warp holds (_held)."""
        try:
            wanted = self.settings()
            values = tuple(wanted[field] for field in BEAT_SETTINGS)
            try:
                held = self._held(wanted.get('warp_picture'), self.stopwatch() if now is None else now, may)
            except Exception:                   # a picture's time no line carries: nothing is said of it
                held = b''
            number = self._number + 1
            show = self.show.now(self.stopwatch())
            line = beat.beat(number, show, 0.0, *values, self.version)
        except Exception:                       # its own settings' trouble: this beat is not sent
            with self._lock:
                self._numbers['unmade'] += 1
            return
        tls.settimeout(self.send)
        tls.sendall(held + line)
        self._number = number
        with self._lock:
            self._numbers['beats'] += 1
            if held:
                self._numbers['holds'] += 1
                if self._hold_first is None:
                    self._hold_first = self.stopwatch() if now is None else now


# By hand, for trials: python3 -m orchestratorgb.link.beatlink ------------------------------------------

def made_up(show):
    """Settings for a trial: ember, beads and firefly in turn, a quarter of a minute each,
    at 80 % and Time Warp off. `show`: the leader's ShowClock."""
    themes = ('ember', 'beads', 'firefly')

    def settings():
        turn = int(show.now() // 15)
        return {'theme': themes[turn % len(themes)], 'theme_at': turn * 15.0, 'brightness': 0.8,
                'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0}
    return settings


def _counted(counts):
    return ', '.join(f'{why} ({n})' for why, n in sorted(counts.items())) or 'none'


def _said(settings):
    if settings is None:
        return 'none came'
    turn = settings['warp_turn']
    way = 'standing still' if turn == 0 else f"{'clockwise' if turn > 0 else 'counterclockwise'} {abs(turn)}"
    return (f"theme {settings['theme']} (chosen at show time {settings['theme_at']:.3f}), brightness "
            f"{settings['brightness']:g}, Time Warp "
            f"{'on' if settings['warp'] else 'off' if settings.get('warp_picture') is None else 'on, the picture held'} "
            f"(colour {','.join(map(str, settings['warp_colour']))}, blades {way}), version {settings['version']}")


def _heard(numbers):
    return (f"{numbers['beats']} beats, {numbers['missed']} missed by their numbers, the longest wait "
            f"between two {numbers['longest']:.3f} s" + ('' if numbers['live'] else '; no line'))


def _listen(args, say):
    listener = Listener(read_key(args.key), args.bind, args.leader, args.port)
    began = time.monotonic()
    with listener:
        say(f'listening on {listener.bind} port {listener.port} for the leader at {listener.leader}'
            + ('' if args.seconds is None else f', for {args.seconds:g} s'))
        try:
            tick = 1
            while args.seconds is None or time.monotonic() - began < args.seconds:
                wait = min(began + tick - time.monotonic(),
                           float('inf') if args.seconds is None else began + args.seconds - time.monotonic())
                if wait > 0:
                    time.sleep(wait)
                if time.monotonic() - began >= tick:
                    say(f'{tick:4d} s: {_heard(listener.numbers())}')
                    tick += 1
        except KeyboardInterrupt:
            say('stopped')
    numbers = listener.numbers()
    say(f'heard in all: {_heard(dict(numbers, live=True))}; {numbers["stale"]} out of order or twice; '
        f'{numbers["lines"]} lines taken; the show time found moved {numbers["retaken"]} times')
    say(f'the last settings: {_said(numbers["settings"])}')
    say(f'callers refused: {_counted(numbers["refused"])}; lines ended: {_counted(numbers["ended"])}')
    return 0


def _call(args, say):
    caller = Caller(read_key(args.key), args.player, None, args.port)
    caller.settings = made_up(caller.show)
    began = time.monotonic()
    with caller:
        say(f'calling the player at {caller.player} port {caller.port}'
            + ('' if args.seconds is None else f', for {args.seconds:g} s'))
        try:
            tick = 1
            while args.seconds is None or time.monotonic() - began < args.seconds:
                wait = min(began + tick - time.monotonic(),
                           float('inf') if args.seconds is None else began + args.seconds - time.monotonic())
                if wait > 0:
                    time.sleep(wait)
                if time.monotonic() - began >= tick:
                    numbers = caller.numbers()
                    say(f"{tick:4d} s: {numbers['beats']} beats sent" + ('' if numbers['live'] else '; no line'))
                    tick += 1
        except KeyboardInterrupt:
            say('stopped')
    numbers = caller.numbers()
    say(f"sent in all: {numbers['beats']} beats; {numbers['thrown']} bytes came from the player and were thrown away unread")
    say(f"lines: {numbers['lines']}; calls ended: {_counted(numbers['ended'])}")
    return 0


def main(argv=None, say=print):
    """newkey: make a key for one player. takekey: keep a key that was carried here.
    listen: be a player for a while. call: be a leader for a while, with made-up
    settings. None of them touches a light, a hub or the app."""
    import argparse
    import signal

    parser = argparse.ArgumentParser(prog='python3 -m orchestratorgb.link.beatlink', description=main.__doc__)
    kinds = parser.add_subparsers(dest='what', required=True)
    newkey = kinds.add_parser('newkey', help='make a key for one player and write it to a new file only its owner can read')
    newkey.add_argument('file')
    takekey = kinds.add_parser('takekey', help="keep a key carried from the leader as this machine's own key file")
    takekey.add_argument('carried', help='the file the key was carried in')
    takekey.add_argument('file', help='the new key file, which only its owner can read')
    listen = kinds.add_parser('listen', help="be a player: take one leader's beats and say what came")
    listen.add_argument('--bind', required=True, help='the one address to listen on')
    listen.add_argument('--leader', required=True, help="the leader's address: no other is let in")
    call = kinds.add_parser('call', help='be a leader: send one player beats with made-up settings')
    call.add_argument('--player', required=True, help="the player's address")
    for kind in (listen, call):
        kind.add_argument('--key', required=True, help='the key file')
        kind.add_argument('--port', type=int, default=PORT, help=f'the port (the player\'s, {PORT} unless told)')
        kind.add_argument('--seconds', type=float, help='stop after this long (Ctrl-C stops it too)')
    args = parser.parse_args(argv)

    def leave(*_):
        raise KeyboardInterrupt
    for name in ('SIGTERM', 'SIGBREAK'):            # a kill that can be caught ends it the way Ctrl-C ends it
        with contextlib.suppress(AttributeError, ValueError):
            signal.signal(getattr(signal, name), leave)

    try:
        if args.what == 'newkey':
            write_key(args.file, new_key())
            say(f'a new key is in {args.file}, for one player; only its owner can read it. '
                'Carry it to the player by hand.')
            return 0
        if args.what == 'takekey':
            take_key(args.carried, args.file)
            say(f'the key is kept in {args.file}; only its owner can read it. '
                f'Now delete {args.carried}, and the copy on whatever carried it.')
            return 0
        return (_listen if args.what == 'listen' else _call)(args, say)
    except (KeyFileError, ValueError, RuntimeError, OSError) as error:
        say(str(error))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
