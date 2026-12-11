"""Pairing: how a master and a slave come to share the beat's key, by the master's PIN.

The beat's line (beatlink.py) is sealed with a key both machines hold. How they come by
it, and when the master may do anything about it:

- The master keeps a PIN of six digits its owner chose (set_pin; own_pin reads it back
  for them).
- The PIN is typed once on a new slave, which then waits ten minutes to be found (join).
- Pair mode (lead) is opened on the master by its owner, for ten minutes: only then does
  the master look for a waiting slave, and agree a key with it. Outside pair mode the
  master does nothing about pairing at all. Which of the two is started first does not
  matter.
- Both then hold the same new key, each in a file only its owner can read
  (beatlink.write_key). The key never crosses the network and is never said.

One might picture the master sending out a signal in pair mode and the slaves calling
it. It is built the other way round, for one reason: a call in to the master is what a
PC's own firewall stops, and the master would have to be opened by hand for it. So in
pair mode the master calls out, to each address of its own wired network, and a waiting
slave is the one that answers; the master takes no call, ever.

(In the code the master is the leader and a slave a player, as in beat.py and
beatlink.py; orchestratorgb/link/role.py asks the questions.)

Why a PIN is safe here, and what it is not
------------------------------------------
Six digits are a million guesses, so the PIN is never used as a key and nothing made
from it alone ever crosses the network: anyone listening could then try all million at
home. The two machines instead run SRP-6a, a published way for two sides who share a
small secret to agree on a large one (Tom Wu's Secure Remote Password, as RFC 5054
gives it: its formulas, its 3072-bit group, its checks). What it gives:

- Someone who only listens learns nothing they can test a guess against.
- Someone who takes part, posing as the master to a slave or as a slave to the master,
  gets exactly one guess for each try, and is told only "wrong".
- A machine that sits between the two and only passes their lines on learns nothing
  either, and the pairing fails: both proofs hang on the slave's address and port as
  each side sees them.
- So the tries are counted, and because this PIN lasts, they are counted for good (Lock,
  kept in a file): after TRIES (5) wrong ones pair mode closes and cannot be opened for
  ten minutes, then twenty, forty, and so on up to a day, until a pairing goes right
  or the owner clears it at the master. And a guess against the master can only be made
  while its owner holds pair mode open. A slave counts for itself while it waits: five
  wrong callers and it stops waiting.

What the PIN is worth to someone who did guess it, from inside the same network: they
could join as one more slave and be told the show time and the settings, or pose as the
master to a slave that is being set up at that moment and set its lights. Nothing more:
the beat carries no command (beat.py).

The master proves first that it knows the PIN, the slave second. That order is SRP's own
and must not be turned round: a side that proved first to a caller who chose its number
freely would hand that caller something to test every PIN against.

Python's bigint arithmetic takes a time that depends on the numbers. Reading a PIN out
of that would take many thousands of timed tries; the lock allows a handful a day.

The rules of the network hold (docs/MULTI_MACHINE.md): a slave listens, on one address
and the beat's port, only while it waits to be paired (ten minutes); the master calls
and listens on nothing. To find the slave the master, in pair mode, tries the beat's
port on each address of its own wired network, or the one address it is told. Every
line read from the other side is one of four fixed shapes of bounded length, and
anything else ends the try.
"""
import contextlib
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import socket
import threading
import time
from pathlib import Path

from . import beatlink, private

PIN_DIGITS = 6
WINDOW = 600.0              # seconds a slave waits to be paired, and pair mode stays open on the master
TRIES = 5                   # wrong proofs before a side stops
LOCK_FIRST = 600.0          # seconds the master pairs with nobody after TRIES wrong ones ...
LOCK_MOST = 86400.0         # ... doubling each time it happens again, up to this
ATTEMPT = 10.0              # seconds one try may take from its first byte to its last
KNOCK = 0.35                # seconds the master waits for an address to answer its knock
ROUND = 3.0                 # seconds between two rounds of the master's looking
MOST_HOSTS = 4094           # the largest network the master looks through by itself (a /20)
LINE_MOST = 1024            # bytes in one line of a try
SALT_BYTES = 16
IDENTITY = b'ledlab-pair-1'             # this kind of pairing, version 1: the name SRP hashes with the PIN
KEY_LABEL = b'ledlab-beat-1 key'        # what the beat's key is made from the agreed secret with


# The agreement (SRP-6a) -------------------------------------------------------------------

class Group:
    """A prime N and a generator g to work in, and the hash that goes with them."""

    def __init__(self, prime_hex, generator, hash_name):
        self.N = int(prime_hex.replace(' ', '').replace('\n', ''), 16)
        self.g = generator
        self.hash_name = hash_name
        self.size = (self.N.bit_length() + 7) // 8

    def pad(self, number):
        """A number as bytes, as long as N: RFC 5054's PAD()."""
        return number.to_bytes(self.size, 'big')

    def hash(self, *parts):
        return hashlib.new(self.hash_name, b''.join(parts)).digest()

    def number(self, *parts):
        return int.from_bytes(self.hash(*parts), 'big')

    @property
    def k(self):
        """RFC 5054: k = H(N | PAD(g))."""
        return self.number(self.pad(self.N), self.pad(self.g))


# RFC 5054, Appendix A, the 3072-bit group (the prime of RFC 3526's group 15; the
# generator 5 is RFC 5054's, a primitive root). tests/test_pair.py proves that N and
# (N - 1) / 2 are prime, so a slip in copying it could not pass.
GROUP = Group('''
    FFFFFFFF FFFFFFFF C90FDAA2 2168C234 C4C6628B 80DC1CD1 29024E08
    8A67CC74 020BBEA6 3B139B22 514A0879 8E3404DD EF9519B3 CD3A431B
    302B0A6D F25F1437 4FE1356D 6D51C245 E485B576 625E7EC6 F44C42E9
    A637ED6B 0BFF5CB6 F406B7ED EE386BFB 5A899FA5 AE9F2411 7C4B1FE6
    49286651 ECE45B3D C2007CB8 A163BF05 98DA4836 1C55D39A 69163FA8
    FD24CF5F 83655D23 DCA3AD96 1C62F356 208552BB 9ED52907 7096966D
    670C354E 4ABC9804 F1746C08 CA18217C 32905E46 2E36CE3B E39E772C
    180E8603 9B2783A2 EC07A28F B5C55DF0 6F4C52C9 DE2BCBF6 95581718
    3995497C EA956AE5 15D22618 98FA0510 15728E5A 8AAAC42D AD33170D
    04507A33 A85521AB DF1CBA64 ECFB8504 58DBEF0A 8AEA7157 5D060C7D
    B3970F85 A6E1E4C7 ABF5AE8C DB0933D7 1E8C94E0 4A25619D CEE3D226
    1AD2EE6B F12FFA06 D98A0864 D8760273 3EC86A64 521F2B18 177B200C
    BBE11757 7A615D6C 770988C0 BAD946E2 08E24FA0 74E5AB31 43DB5BFC
    E0FD108E 4B82D120 A93AD2CA FFFFFFFF FFFFFFFF''', 5, 'sha256')


class Wrong(Exception):
    """A try that did not end in a key; str() says why, in plain words, and never says
    anything of a PIN or a key."""


class WrongPin(Wrong):
    """The other side showed that it does not hold this PIN: one of the counted tries."""


class Locked(Wrong):
    """The master pairs with nobody for now, after too many wrong tries."""


def private_number(group, salt, identity, secret):
    """RFC 5054: x = H(s | H(I | ":" | P))."""
    return group.number(salt, group.hash(identity, b':', secret))


def verifier(group, x):
    """RFC 5054: v = g^x % N."""
    return pow(group.g, x, group.N)


def leader_public(group, a):
    """RFC 5054: A = g^a % N."""
    return pow(group.g, a, group.N)


def player_public(group, v, b):
    """RFC 5054: B = k*v + g^b % N."""
    return (group.k * v + pow(group.g, b, group.N)) % group.N


def scramble(group, A, B):
    """RFC 5054: u = H(PAD(A) | PAD(B)). Refused when it is 0."""
    u = group.number(group.pad(A), group.pad(B))
    if u == 0:
        raise Wrong('the two numbers do not go together')
    return u


def leader_secret(group, a, B, x):
    """RFC 5054: (B - (k * g^x)) ^ (a + (u * x)) % N. Refused when B % N is 0."""
    if not 0 < B < group.N:
        raise Wrong("the other side's number is out of range")
    u = scramble(group, leader_public(group, a), B)
    return pow((B - group.k * pow(group.g, x, group.N)) % group.N, a + u * x, group.N)


def player_secret(group, A, b, v):
    """RFC 5054: (A * v^u) ^ b % N. Refused when A % N is 0."""
    if not 0 < A < group.N:
        raise Wrong("the other side's number is out of range")
    u = scramble(group, A, player_public(group, v, b))
    return pow(A * pow(v, u, group.N) % group.N, b, group.N)


def _proofs(group, S, A, B, where):
    """From the agreed number: what the leader shows, what the player shows back, and the
    beat's key. All three hang on every byte of both public numbers, and on `where`: the
    player's address and port as each side sees them (the one the leader called, the
    one the player listens on). So a machine that sits between the two and passes their
    lines on makes the proofs differ, and no key comes of it."""
    agreed = group.hash(group.pad(S))
    said = group.pad(A) + group.pad(B) + where
    from_leader = hmac.new(agreed, b'leader' + said, hashlib.sha256).digest()
    from_player = hmac.new(agreed, b'player' + said + from_leader, hashlib.sha256).digest()
    key = hmac.new(agreed, KEY_LABEL + said, hashlib.sha256).digest()
    return from_leader, from_player, key


# The PIN ----------------------------------------------------------------------------------

def _pin(pin):
    if type(pin) is not str or not re.fullmatch(rf'[0-9]{{{PIN_DIGITS}}}', pin, re.ASCII):
        raise ValueError(f'a PIN is {PIN_DIGITS} digits')
    return pin.encode('ascii')


def new_pin():
    """A PIN made for the owner: six digits from secrets, never one of the easy ones."""
    while True:
        pin = f'{secrets.randbelow(10 ** PIN_DIGITS):0{PIN_DIGITS}d}'
        if not easy(pin):
            return pin


def easy(pin):
    """Whether a PIN is one of the few anyone would try first: one digit six times, or
    six in a row up or down (123456, 987654, 890123)."""
    _pin(pin)
    steps = {(int(b) - int(a)) % 10 for a, b in zip(pin, pin[1:])}
    return steps in ({0}, {1}, {9})


def pin_file(folder=None):
    return Path(folder or state_dir()) / 'beat-pin'


def set_pin(pin, folder=None):
    """Keep the master's own PIN, in a file only its owner can read. Refused for an easy
    one. A new PIN takes the old one's place; slaves already paired keep their keys."""
    if easy(pin):
        raise ValueError('that PIN is one of the first anyone would try: choose another')
    path = pin_file(folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    private.write_private(path, _pin(pin) + b'\n')


def own_pin(folder=None):
    """The master's own PIN, for its owner to see again and for lead(): None when none
    is set. Wrong for a file that is not its owner's alone."""
    path = pin_file(folder)
    try:
        if not private.is_private(path):
            raise Wrong(f"others may read {path}: the PIN is its owner's alone. Set it again")
        held = path.read_bytes()
    except FileNotFoundError:
        return None
    except OSError:
        raise Wrong(f'{path} cannot be read') from None
    try:
        pin = held.decode('ascii').strip()
        _pin(pin)
    except ValueError:
        raise Wrong(f'{path} does not hold a PIN: set it again') from None
    return pin


class Lock:
    """The master's count of wrong tries, kept in a file so that it lasts. After TRIES
    wrong ones in all (they need not be in a row: only a right pairing or the owner
    clears them) the master pairs with nobody for LOCK_FIRST seconds; each time it
    happens again the wait doubles, up to LOCK_MOST. The times are the wall clock's, so
    a restart does not shorten a wait. A file that cannot be read counts as locked for
    LOCK_FIRST from now: it is never a way round the count."""

    def __init__(self, path=None, wall=time.time):
        self.path = Path(path or state_dir() / 'beat-pairing.json')
        self.wall = wall

    def _read(self):
        try:
            held = json.loads(self.path.read_text(encoding='utf-8'))
            wrong, locks, until = held['wrong'], held['locks'], held['until']
            if (type(wrong) is not int or type(locks) is not int or type(until) not in (int, float)
                    or not 0 <= wrong < TRIES or not 0 <= locks <= 10 ** 6 or not 0 <= until < 1e12):
                raise ValueError
            return wrong, locks, float(until)
        except FileNotFoundError:
            return 0, 0, 0.0
        except (OSError, ValueError, KeyError, TypeError):
            until = self.wall() + LOCK_FIRST
            self._write(0, 1, until)
            return 0, 1, until

    def _write(self, wrong, locks, until):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        new = self.path.with_name(self.path.name + '.new')
        new.write_text(json.dumps({'wrong': wrong, 'locks': locks, 'until': until}) + '\n', encoding='utf-8')
        os.replace(new, self.path)

    def left(self):
        """Seconds the master still pairs with nobody; 0 when it may."""
        return max(0.0, self._read()[2] - self.wall())

    def wrong(self):
        """A wrong try happened. Seconds it is locked for now, 0 when tries are left."""
        wrong, locks, until = self._read()
        wrong += 1
        if wrong < TRIES:
            self._write(wrong, locks, until)
            return 0.0
        wait = min(LOCK_MOST, LOCK_FIRST * 2 ** min(locks, 20))
        self._write(0, locks + 1, self.wall() + wait)
        return wait

    def right(self):
        """A pairing went right, or the owner cleared it: nothing is counted any more."""
        with contextlib.suppress(FileNotFoundError):
            self.path.unlink()

    def check(self):
        left = self.left()
        if left > 0:
            raise Locked(f'after {TRIES} wrong tries pair mode stays closed for another {_minutes(left)}. '
                         'If it was you, clear it on the master: python3 -m orchestratorgb.link.role unlock')


def _minutes(seconds):
    minutes = max(1, round(seconds / 60))
    return f'{minutes} minute{"" if minutes == 1 else "s"}' if minutes < 120 else f'{round(minutes / 60)} hours'


# The four lines of a try --------------------------------------------------------------------
# leader: "ledlab-pair-1 A <A>"      player: "ledlab-pair-1 B <salt> <B>"
# leader: "ledlab-pair-1 M <proof>"  player: "ledlab-pair-1 K <proof>"
# Numbers in small hexadecimal, each of its one length. Nothing else is ever read.

_BIG = GROUP.size * 2
_SHAPES = {
    'A': re.compile(rb'ledlab-pair-1 A ([0-9a-f]{%d})\n' % _BIG),
    'B': re.compile(rb'ledlab-pair-1 B ([0-9a-f]{%d}) ([0-9a-f]{%d})\n' % (SALT_BYTES * 2, _BIG)),
    'M': re.compile(rb'ledlab-pair-1 M ([0-9a-f]{64})\n'),
    'K': re.compile(rb'ledlab-pair-1 K ([0-9a-f]{64})\n'),
}


def _write(kind, *parts):
    return b'ledlab-pair-1 ' + kind.encode('ascii') + b''.join(b' ' + part.hex().encode('ascii') for part in parts) + b'\n'


def _read(sock, kind, deadline, stopwatch):
    """One line of the shape `kind` from the socket, by `deadline`: its parts as bytes.
    Wrong for a line of any other shape, one too long, one too slow, or a line that ends."""
    held = bytearray()
    while not held.endswith(b'\n'):
        left = deadline - stopwatch()
        if left <= 0:
            raise Wrong('the other side took too long')
        sock.settimeout(left)
        try:
            got = sock.recv(LINE_MOST + 1 - len(held))
        except TimeoutError:
            raise Wrong('the other side took too long') from None
        except OSError:
            raise Wrong('the line broke') from None
        if not got:
            raise Wrong('the other side hung up')
        held += got
        if len(held) > LINE_MOST or b'\n' in held[:-1]:
            raise Wrong('not a line of a pairing')
    found = _SHAPES[kind].fullmatch(bytes(held))
    if not found:
        raise Wrong('not a line of a pairing')
    return tuple(bytes.fromhex(part.decode('ascii')) for part in found.groups())


def _send(sock, line, deadline, stopwatch):
    left = deadline - stopwatch()
    if left <= 0:
        raise Wrong('the other side took too long')
    sock.settimeout(left)
    try:
        sock.sendall(line)
    except OSError:
        raise Wrong('the line broke') from None


def _where(address, port):
    return f'{address}:{port}'.encode('ascii')


def leader_try(sock, pin, where, group=GROUP, attempt=ATTEMPT, stopwatch=time.monotonic):
    """The leader's side of one try, on a connected socket: the key, when the other side
    proved it holds the PIN. `where`: the player's address and port as called (_where).
    WrongPin when it answered as a player and then could not prove it (a counted try);
    Wrong for everything else."""
    deadline = stopwatch() + attempt
    a = secrets.randbits(256) | 1 << 255
    A = leader_public(group, a)
    _send(sock, _write('A', group.pad(A)), deadline, stopwatch)
    salt, B = _read(sock, 'B', deadline, stopwatch)
    B = int.from_bytes(B, 'big')
    S = leader_secret(group, a, B, private_number(group, salt, IDENTITY, _pin(pin)))
    mine, theirs, key = _proofs(group, S, A, B, where)
    _send(sock, _write('M', mine), deadline, stopwatch)
    # From here the other side has had its one guess: anything but the right proof back counts.
    try:
        (shown,) = _read(sock, 'K', deadline, stopwatch)
    except Wrong:
        raise WrongPin('the other side did not prove it holds the PIN') from None
    if not hmac.compare_digest(shown, theirs):
        raise WrongPin('the other side did not prove it holds the PIN')
    return key


def player_try(sock, pin, where, group=GROUP, attempt=ATTEMPT, stopwatch=time.monotonic):
    """The player's side of one try, on an accepted socket: the key, when the caller
    proved it holds the PIN. `where`: the address and port this player listens on
    (_where). WrongPin when it showed a wrong proof (a counted try); Wrong for
    everything else."""
    deadline = stopwatch() + attempt
    (A,) = _read(sock, 'A', deadline, stopwatch)
    A = int.from_bytes(A, 'big')
    salt = secrets.token_bytes(SALT_BYTES)
    v = verifier(group, private_number(group, salt, IDENTITY, _pin(pin)))
    b = secrets.randbits(256) | 1 << 255
    B = player_public(group, v, b)
    S = player_secret(group, A, b, v)       # refuses A before anything of ours is sent
    theirs, mine, key = _proofs(group, S, A, B, where)
    _send(sock, _write('B', salt, group.pad(B)), deadline, stopwatch)
    (shown,) = _read(sock, 'M', deadline, stopwatch)
    if not hmac.compare_digest(shown, theirs):
        raise WrongPin('the caller did not prove it holds the PIN')
    _send(sock, _write('K', mine), deadline, stopwatch)
    return key


# Keeping what a pairing made ----------------------------------------------------------------

def state_dir():
    """Where this machine keeps what is its own and never in git: the app's own place on
    Linux, and on Windows the one the keeper's files use there (keeper.folder())."""
    if os.name == 'nt':
        return Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'rgb-hardware'
    return Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local' / 'state') / 'rgb'


def leader_key_file(folder=None):
    """A slave's one key file: the key it shares with its master."""
    return Path(folder or state_dir()) / 'beat.key'


def player_key_file(address, folder=None):
    """The master's key file for the slave at `address`: one for each."""
    return Path(folder or state_dir()) / 'players' / f"{beatlink._address(address, 'the player')}.key"


def peer_file(key_file):
    return Path(str(key_file) + '.peer')


def keep(key_file, key, address):
    """Write the key (a key file of its owner's alone) in place of any that was there,
    and beside it the other machine's address. Whoever got here proved the PIN."""
    key_file = Path(key_file)
    key_file.parent.mkdir(parents=True, exist_ok=True)
    for old in (key_file, peer_file(key_file)):
        with contextlib.suppress(FileNotFoundError):
            old.unlink()
    beatlink.write_key(key_file, key)
    peer_file(key_file).write_text(json.dumps({'address': address}) + '\n', encoding='utf-8')


def kept(key_file):
    """The other machine's address from a pairing kept at `key_file`, or None."""
    try:
        held = json.loads(peer_file(key_file).read_text(encoding='utf-8'))
        return beatlink._address(held['address'], 'the kept address')
    except (OSError, ValueError, KeyError, TypeError):
        return None


def players(folder=None):
    """The slaves this master is paired with: their addresses, from its key files."""
    found = []
    for path in sorted((Path(folder or state_dir()) / 'players').glob('*.key')):
        address = kept(path)
        if address is not None and path == player_key_file(address, folder):
            found.append(address)
    return found


# The player's side: listen for the leader, for a while --------------------------------------

def join(pin, key_file, bind, port=beatlink.PORT, leader=None, window=WINDOW, tries=TRIES, attempt=ATTEMPT,
         stopwatch=time.monotonic, stop=None, say=lambda words: None):
    """Wait to be found by the master and agree on a key, with the master's PIN as typed
    here. Listens on one address and port for `window` seconds at most, one caller at a
    time; stops after `tries` callers that did not hold the PIN. Gives the master's
    address when a key was made and kept (in place of an old one); Wrong when none was."""
    _pin(pin)
    bind = beatlink._address(bind, 'the address to listen on')
    leader = None if leader is None else beatlink._address(leader, "the master's address")
    stop = stop or threading.Event()
    listening = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name == 'nt':
            listening.setsockopt(socket.SOL_SOCKET, getattr(socket, 'SO_EXCLUSIVEADDRUSE'), 1)
        else:
            listening.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listening.bind((bind, beatlink._port(port, pick=True)))
        listening.listen(4)
        where = _where(bind, listening.getsockname()[1])
        say(f'waiting for the master on {bind} port {listening.getsockname()[1]}, for {_minutes(window)}')
        ends, wrong = stopwatch() + window, 0
        while not stop.is_set():
            left = ends - stopwatch()
            if left <= 0:
                raise Wrong('the master did not come in time. Open pair mode on the master, then try again')
            listening.settimeout(min(left, beatlink.POLL))
            try:
                caller, (host, _) = listening.accept()
            except TimeoutError:
                continue
            except OSError:
                stop.wait(beatlink.POLL)
                continue
            try:
                if leader is not None and host != leader:
                    continue
                key = player_try(caller, pin, where, attempt=min(attempt, max(0.1, ends - stopwatch())), stopwatch=stopwatch)
            except WrongPin:
                wrong += 1
                say(f'a caller at {host} did not hold this PIN ({wrong} of {tries}): was it typed right?')
                if wrong >= tries:
                    raise Wrong(f'{tries} callers did not hold this PIN: check it on the master and try again') from None
                continue
            except Wrong:
                continue                    # not a pairing, or it broke off: no guess was had
            finally:
                beatlink._closed(caller)
            keep(key_file, key, host)
            return host
        raise Wrong('stopped')
    finally:
        beatlink._closed(listening)


# The leader's side: look for the player and call it -----------------------------------------

_NOT_OURS = re.compile(r'lo|docker.*|br-.*|veth.*|virbr.*|tailscale.*|tun.*|tap.*|wg.*|zt.*')


def wired_networks():
    """This machine's own IPv4 networks to look through: [(its address, the network)],
    without the ones that are not a wire to other machines (containers, tunnels). Read
    from Linux's `ip`; elsewhere, the one address the machine reaches others from, taken
    as a network of 254."""
    found = []
    try:
        import subprocess
        told = subprocess.run(['ip', '-j', '-4', 'addr', 'show', 'scope', 'global'], capture_output=True, text=True, timeout=5)
        for link in json.loads(told.stdout):
            if _NOT_OURS.fullmatch(link.get('ifname', '')):
                continue
            for held in link.get('addr_info', ()):
                face = ipaddress.IPv4Interface(f"{held['local']}/{held['prefixlen']}")
                found.append((str(face.ip), face.network))
    except Exception:                       # no `ip` here, or it said something else: the plain way below
        found = []
    if not found:
        with contextlib.suppress(OSError), socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(('192.0.2.1', 9))             # sends nothing: only asks which address would be used
            mine = probe.getsockname()[0]
            found.append((mine, ipaddress.IPv4Interface(f'{mine}/24').network))
    return found


def knock(addresses, port, wait=KNOCK, most=128):
    """Which of `addresses` take a call on `port`: a connection is opened and closed, and
    nothing is sent."""
    addresses, answered, lock = list(addresses), [], threading.Lock()

    def worker():
        while True:
            with lock:
                if not addresses:
                    return
                address = addresses.pop()
            with contextlib.suppress(OSError), socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.settimeout(wait)
                if sock.connect_ex((address, port)) == 0:
                    with lock:
                        answered.append(address)

    workers = [threading.Thread(target=worker, daemon=True) for _ in range(min(most, len(addresses)))]
    for thread in workers:
        thread.start()
    for thread in workers:
        thread.join()
    return sorted(answered, key=ipaddress.IPv4Address)


def lead(pin, folder=None, port=beatlink.PORT, player=None, window=WINDOW, lock=None, attempt=ATTEMPT,
         between=ROUND, stopwatch=time.monotonic, stop=None, say=lambda words: None, networks=wired_networks):
    """Pair mode, opened by the master's owner: for `window` seconds look for a slave that
    waits to be paired, and agree on a key with the first that proves it holds the
    master's PIN; then pair mode is closed. Calls out only; listens on nothing. Gives
    the slave's address when a key was made and kept (player_key_file); Locked when too
    many tries went wrong (pair mode then closes at once); Wrong when no slave was
    paired."""
    _pin(pin)
    port = beatlink._port(port)
    player = None if player is None else beatlink._address(player, 'the slave')
    stop = stop or threading.Event()
    lock = lock or Lock()
    lock.check()
    if player is None:
        mine, hosts = set(), []
        for address, network in networks():
            mine.add(address)
            if network.num_addresses - 2 > MOST_HOSTS:
                raise Wrong(f'the network {network} is too large to look through: name the slave by its address')
            hosts.extend(str(host) for host in network.hosts())
        hosts = [host for host in dict.fromkeys(hosts) if host not in mine]
        if not hosts:
            raise Wrong('this machine has no wired network to look through: name the slave by its address')
    else:
        hosts = [player]
    say(f'pair mode is open for {_minutes(window)}: looking for a slave that waits to be paired')
    ends, not_players = stopwatch() + window, set()
    while not stop.is_set():
        if stopwatch() >= ends:
            raise Wrong('pair mode closed: no slave waited to be paired in that time')
        for host in knock([host for host in hosts if host not in not_players], port):
            if stop.is_set() or stopwatch() >= ends:
                break
            try:
                with socket.create_connection((host, port), timeout=KNOCK * 4) as sock:
                    key = leader_try(sock, pin, _where(host, port), attempt=attempt, stopwatch=stopwatch)
            except WrongPin:
                locked = lock.wrong()
                say(f'{host} answered as a slave but did not hold the PIN: was it typed right there?')
                if locked:
                    lock.check()
                continue
            except Wrong:
                not_players.add(host)       # something else has that port: it is left alone from here
                continue
            except OSError:
                continue                    # gone again between the knock and the call
            keep(player_key_file(host, folder), key, host)
            lock.right()
            return host
        stop.wait(between)
    raise Wrong('stopped')
