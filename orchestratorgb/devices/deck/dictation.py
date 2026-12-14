"""The deck's dictation page: the key that starts a dictation, the page that shows the
microphone is on, and the app's whole way to a dictation service.

A dictation service is a program of this PC's own, outside the app, that listens to the
microphone and types what it hears. Where a PC's config names one (config.py,
`dictation`), the key right of the number pad's (KEY) starts a dictation, and the deck's
whole glass, screen and keys, then shows how loud the voice is, band by band, for as
long as the microphone is on. One key of the page, Back (BACK), stops it. The page is
there to be seen: nobody leaves a microphone on that the whole deck is moving to.

What holds, and what every change here must keep (docs/DECK.md, "The deck's dictation page"):

- The app never opens a microphone and never has a word. The service sends loudness
  numbers and nothing else (Line, FRAME), and the app sends the service one word,
  `session`. Closing the connection is how the app says stop.
- One connection is one dictation. The service listens while the connection is open,
  so an app that stops, crashes or is restarted leaves no microphone on, and a
  dictation that ends by itself closes the connection and with it the page. A page
  of which no picture has reached a deck for GONE_S (the deck unplugged, or dropped
  and not back, or its picture not coming) shows nothing, so its dictation is
  stopped too (engine.run, Controls.unseen).
- Only a press on the real deck starts or stops one. Controls opens the page from its
  handler of the deck's own key events and from nowhere else; no name stands for the
  key or for Back in deck_press.KEYS or controls.REMOTE_KEYS, and none may be added.
- Nothing outside the deck's glass knows of it. The loudness numbers are as good as the
  voice (speech can be put together again from numbers this fine), so they are never
  printed, kept, counted, or put in the API, on the stream or in a light. The case
  viewer's drawn deck is told what it would be told if this page did not exist: the page
  under it goes on being described (engine.Deck.send), and the journal says only that a
  dictation went on or off.
- Without a service named in the config, or in a test or a tool, there is no key and
  no way to one (NoLine).

The pictures are another file's, dictation_art.py, and only pictures are in it: what
is drawn for the numbers this file hands it. A picture that fails is replaced by the
plain one here (Art), so a broken drawing never takes the page or the deck down.

Talk is the page as one value, never changed once made, like warp_page.Warp: Controls
(the deck's input thread) replaces it whole, the deck's output threads read whole ones.
It lives in memory only, so after a restart the main page shows and nothing listens.
"""
from collections import namedtuple
import os
import socket
import stat
import threading
import time
import traceback

from PIL import Image, ImageDraw

from . import panel
from .deck import KEY_PX
from .deck_icons import _asleep
from .warp_page import _Keys
from ...themes import own

KEY = 1                         # on the main page: starts a dictation and opens this page
BACK = 9                        # on the page: stops the dictation and leaves
HZ = 30                         # the page's pictures a second
LEAST = 0.4                     # the page is never dimmer than this share, however low the lights are
                                # turned: it is there to say the microphone is on
THEMES = ('ember', 'beads', 'firefly')      # the themes the page has a look for; another scene's is beads',
OWN = {theme.name: own.two(theme) for theme in own.live()}  # but a theme of this PC's own wears its two colours

# -- the line to the service (a test ties these to a made-up service) -------------
BANDS = 24                      # the bands of the voice a frame tells of, low pitch to high
MARK = ord('L')                 # a frame's first byte
FRAME = 2 + BANDS               # MARK, the whole voice, each band: a byte is 0..255 for -100..0 dB
WORD = b'session\n'             # all the app ever says: this connection is one dictation
LISTENING, BUSY = b'listening\n', b'busy\n'
START_S = 4.0                   # a busy service (it may be finishing the last dictation) is asked again for this long
ASK_S = 3.0                     # and each ask waits this long for its answer, however little of START_S is left: an
                                # ask is never given up on in the moment a service takes to begin listening
AGAIN_S = 0.15                  # while it is busy, ask again this often
STALL_S = 2.0                   # no numbers for this long while it listens: the line is over
GONE_S = 8.0                    # no picture of the page has reached a deck for this long (the deck unplugged, or
                                # dropped and not back, or the picture not coming): the dictation is stopped
                                # (engine.run). A deck that drops and is back sooner has its page again
READY_EVERY_S = 1.0             # how often the service's door is looked at, for how the key looks

# what ended a dictation the app did not end, in the journal's words: fixed words, never the service's
ENDED = {'gone': 'the service is not there', 'busy': 'the service is busy', 'refused': 'the service did not start one',
         'ended': 'the service ended it', 'quiet': 'the service went quiet', 'garbled': 'the line was garbled',
         'unseen': 'its page could not be shown'}


def runtime_dir():
    """This user's own folder for sockets: only this user can make one there."""
    return os.environ.get('XDG_RUNTIME_DIR') or f'/run/user/{os.getuid()}'


class Talk(namedtuple('Talk', 'page since', defaults=(False, 0.0))):
    """page: the page has the deck's glass. since: when it opened (monotonic)."""
    __slots__ = ()


class NoLine:
    """No dictation service: there is no key, and nothing is ever started. What Controls
    has unless it is handed a Line, so a test, a tool or a second engine can never turn a
    microphone on by pressing keys."""
    wired = False
    state = 'off'

    def there(self, now=None):
        return False

    def begin(self):
        return False

    def end(self):
        pass

    def shut(self):
        pass

    def over(self):
        return None

    def take(self):
        return None


class _Call(threading.Thread):
    """One dictation: the connection, made and read on this thread. state: 'starting'
    until the service says it listens, then 'listening', then 'over' with `why` (a key
    of ENDED) when it ended any way but end()."""

    def __init__(self, path):
        super().__init__(name='dictation-line', daemon=True)
        self.path = path
        self.state, self.why = 'starting', None
        self.ended = False              # end() was called: whatever happens now is no news
        self.sock = None
        self._lock = threading.Lock()   # the numbers: the newest frame, and the most of each byte since take()
        self._newest = self._most = None

    def _over(self, why):
        if not self.ended:
            self.state, self.why = 'over', why

    def _ask(self, deadline):
        """Connect and say the word; the connection once the service listens, else None
        (and why). A busy service is asked again until the deadline."""
        why = 'gone'
        while not self.ended and time.monotonic() < deadline:
            sock = self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
            try:
                sock.settimeout(ASK_S)
                sock.connect(self.path)
                if self.ended:              # ended while it connected: end() shut a socket not yet connected
                    raise OSError('ended')
                sock.sendall(WORD)
                reply = b''
                while len(reply) < len(LISTENING) and not reply.endswith(b'\n'):
                    more = sock.recv(len(LISTENING) - len(reply))
                    if not more:
                        break
                    reply += more
                if reply == LISTENING:
                    return sock
                why = 'busy' if reply == BUSY else 'refused'
            except OSError:
                why = 'gone'
            sock.close()
            if why != 'busy':
                break
            time.sleep(AGAIN_S)
        self._over(why)
        return None

    def run(self):
        sock = self._ask(time.monotonic() + START_S)
        if sock is None:
            return
        try:
            if self.ended:
                return
            self.state = 'listening'
            sock.settimeout(STALL_S)
            held = b''
            while not self.ended:
                more = sock.recv(4096)
                if not more:
                    return self._over('ended')
                held += more
                whole = len(held) - len(held) % FRAME
                for at in range(0, whole, FRAME):
                    frame = held[at:at + FRAME]
                    if frame[0] != MARK:
                        return self._over('garbled')
                    with self._lock:
                        self._newest = frame
                        self._most = frame if self._most is None else bytes(map(max, self._most, frame))
                held = held[whole:]
        except socket.timeout:
            self._over('quiet')
        except OSError:
            self._over('ended')
        finally:
            try:
                sock.close()            # closing is what tells the service to stop listening
            except OSError:
                pass

    def end(self):
        self.ended = True
        self.state = 'over'
        sock = self.sock                # the connection, or the one an ask is still waiting on
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)     # wakes the read; its thread then closes it
            except OSError:
                pass

    def take(self):
        with self._lock:
            most, self._most = self._most, None
            return most if most is not None else self._newest


class Line:
    """The app's whole way to a dictation service: one connection a dictation, the word
    WORD said on it, loudness numbers read from it, and closing it to stop. Never blocks
    the caller (the deck's input thread begins and ends; its screen's thread takes the
    numbers) and never raises. The socket is one of this user's own, in this user's own
    runtime folder, by the name the config gives (of())."""
    wired = True

    def __init__(self, path):
        self.path = path
        self._call = None
        self._shut = False
        self._ready = (float('-inf'), False)

    @classmethod
    def of(cls, said):
        """The Line for a config's `dictation` (config.check: {'socket': name}), or NoLine
        for none."""
        return NoLine() if said is None else cls(os.path.join(runtime_dir(), said['socket']))

    def there(self, now=None):
        """The service's door is there and is this user's own (looked at once every
        READY_EVERY_S, and nothing is said to it). Only for how the key looks and whether a
        press begins anything."""
        now = time.monotonic() if now is None else now
        at, ready = self._ready
        if now - at >= READY_EVERY_S:
            try:
                found = os.stat(self.path)
                ready = stat.S_ISSOCK(found.st_mode) and found.st_uid == os.getuid() and os.access(self.path, os.W_OK)
            except OSError:
                ready = False
            self._ready = (now, ready)
        return ready

    def begin(self):
        """Start a dictation. True: a connection is being made (state says how it goes).
        Never once shut."""
        self.end()
        if self._shut:
            return False
        try:
            call = _Call(self.path)
            call.start()
        except RuntimeError:            # no thread to be had
            return False
        self._call = call
        if self._shut:                  # shut in that moment: this one ends too
            self.end()
            return False
        return True

    def end(self):
        """Stop the dictation, if one is going: the connection is closed."""
        call, self._call = self._call, None
        if call is not None:
            call.end()

    def shut(self):
        """The lights are stopping (engine.run): the dictation ends, and none begins after."""
        self._shut = True
        self.end()

    @property
    def state(self):
        """'off', 'starting', 'listening' or 'over'."""
        call = self._call
        return 'off' if call is None else call.state

    def over(self):
        """Why the dictation ended by itself (a key of ENDED), or None while it has not."""
        call = self._call
        return call.why if call is not None and call.state == 'over' else None

    def take(self):
        """The loudness since the last take: FRAME bytes, each the most its number was (the
        newest frame again when none came since), or None before the first."""
        call = self._call
        return None if call is None else call.take()


# -- the numbers as the page draws them ---------------------------------------------
RANGE_DB = 40.0                 # the bars' whole height, in dB under the loudest the voice has lately been
TOP_LEAST_DB = -42.0            # the loudest is never taken to be quieter than this: a hush is not blown up to full bars
TOP_FALL_DB = 2.0               # dB a second the loudest is forgotten
GATE_DB = 8.0                   # a band shows only what stands this far over its own steady noise
NOISE_RISE_DB = 0.5             # dB a second a band's noise is taken to have grown while it stays loud
FALL = 4.5                      # bar heights a second a bar falls (it rises at once)
PEAK_HOLD_S = 0.35              # a band's mark stays at its highest this long,
PEAK_FALL = 0.9                 # then falls this many bar heights a second

Levels = namedtuple('Levels', 'levels peaks loud')
SILENT = Levels((0.0,) * BANDS, (0.0,) * BANDS, 0.0)


class Meter:
    """The line's bytes as what a picture is drawn from: each band 0..1 (levels), a mark
    that stays a moment at each band's highest (peaks), and the whole voice 0..1 (loud).
    A bar rises at once and falls at its own pace; the bars' range follows how loud the
    voice has lately been, and a band's steady noise (a fan, a hum) is left out. All of
    it is in memory for as long as the page is open, and nowhere else."""

    def __init__(self):
        self.top = TOP_LEAST_DB
        self.noise = [0.0] * BANDS      # each band's steady noise, in dB; found from the first frames on
        self.fresh = True
        self.levels, self.peaks, self.loud = [0.0] * BANDS, [0.0] * BANDS, 0.0
        self.peaked = [0.0] * BANDS
        self.at = None

    def step(self, frame, now):
        """Move on to `now` with the line's newest numbers (Line.take; None: silence)."""
        dt = 0.0 if self.at is None else max(0.0, min(0.25, now - self.at))
        self.at = now
        fall = FALL * dt
        if frame is None or len(frame) != FRAME:
            raw, whole = [0.0] * BANDS, 0.0
        else:
            dbs = [byte / 2.55 - 100.0 for byte in frame[2:]]
            if self.fresh:
                self.noise, self.fresh = list(dbs), False
            self.top = max(max(dbs), self.top - TOP_FALL_DB * dt, TOP_LEAST_DB)
            low = self.top - RANGE_DB
            raw = []
            for band, db in enumerate(dbs):
                noise = self.noise[band]
                noise = self.noise[band] = db if db < noise else min(db, noise + NOISE_RISE_DB * dt)
                floor = max(low, noise + GATE_DB)
                raw.append(0.0 if self.top - floor < 6.0 else max(0.0, min(1.0, (db - floor) / (self.top - floor))))
            whole = max(0.0, min(1.0, (frame[1] / 2.55 - 100.0 - low) / RANGE_DB)) if any(raw) else 0.0
        for band, level in enumerate(raw):
            level = self.levels[band] = max(level, self.levels[band] - fall)
            if level >= self.peaks[band]:
                self.peaks[band], self.peaked[band] = level, now
            elif now - self.peaked[band] > PEAK_HOLD_S:
                self.peaks[band] = max(level, self.peaks[band] - PEAK_FALL * dt)
        self.loud = max(whole, self.loud - fall)
        return Levels(tuple(self.levels), tuple(self.peaks), self.loud)


# -- the pictures: another file draws them, and this one stands behind it ---------------
def theme_of(scene):
    """The theme whose look the page wears for the lights' scene."""
    return scene if scene in THEMES or scene in OWN else 'beads'


def plain_panel(levels):
    """The page with nothing but what it must say: a white bar a band, and Back. What
    shows when dictation_art's picture fails."""
    img = Image.new('RGB', (panel.W, panel.H))
    draw = ImageDraw.Draw(img)
    slot = panel.W / BANDS
    for band, level in enumerate(levels.levels):
        draw.rectangle((round(band * slot) + 4, round(panel.H - 8 - level * (panel.H - 16)),
                        round((band + 1) * slot) - 4, panel.H - 8), fill=(235, 235, 235))
    left, top, right, bottom = panel.key_box(BACK)
    draw.rectangle((left, top, right - 1, bottom - 1), fill=(0, 0, 0), outline=(255, 255, 255), width=4)
    middle = (top + bottom) // 2
    draw.polygon(((left + 36, middle), (left + 84, middle - 40), (left + 84, middle + 40)), fill=(255, 255, 255))
    draw.rectangle((left + 84, middle - 12, right - 36, middle + 12), fill=(255, 255, 255))
    return img


def plain_door():
    """The key that starts a dictation, with nothing but a plain sign: three bars."""
    img = Image.new('RGB', (KEY_PX, KEY_PX), (10, 10, 12))
    draw = ImageDraw.Draw(img)
    for at, height in enumerate((44, 92, 60)):
        draw.rectangle((38 + at * 32, 126 - height, 58 + at * 32, 126), fill=(235, 235, 235))
    return img


class Art:
    """dictation_art's pictures, each checked, with the plain one in its place when one
    fails or is not the size asked: said once, and the page goes on. A theme of this PC's
    own (OWN) is handed to the drawing as its two colours, the bars' foot and their top."""

    def __init__(self, art=None):
        self.art, self.failed = art, set()

    def _art(self):
        if self.art is None:
            from . import dictation_art
            self.art = dictation_art
        return self.art

    def _failed(self, what, error):
        """Said once, by the kind of failure and where in the drawing it was. Never the
        failure's own words: a drawing is handed the loudness, and could put it in them."""
        if what not in self.failed:
            self.failed.add(what)
            last = traceback.extract_tb(error.__traceback__)[-1:]
            where = f' at line {last[0].lineno} of {os.path.basename(last[0].filename)}' if last else ''
            print(f"deck: the dictation page's {what} picture failed ({type(error).__name__}{where}); the plain one shows",
                  flush=True)

    def panel(self, theme, levels, state, t, age):
        """The whole glass: a panel.W x panel.H RGB picture."""
        if 'panel' not in self.failed:
            try:
                img = self._art().panel(OWN.get(theme, theme), levels.levels, levels.peaks, levels.loud, state, t, age)
                if img.size == (panel.W, panel.H) and img.mode == 'RGB':
                    return img
                raise ValueError(f'a {img.size[0]}x{img.size[1]} {img.mode} picture')
            except Exception as error:
                self._failed('panel', error)
        return plain_panel(levels)

    def door(self, theme):
        """The key on the main page: a KEY_PX square RGB picture."""
        if 'door' not in self.failed:
            try:
                img = self._art().door(OWN.get(theme, theme))
                if img.size == (KEY_PX, KEY_PX) and img.mode == 'RGB':
                    return img
                raise ValueError(f'a {img.size[0]}x{img.size[1]} {img.mode} picture')
            except Exception as error:
                self._failed('door', error)
        return plain_door()


class DoorKey(_Keys):
    """The key on the main page that starts a dictation, in the theme's look: awake while
    the service's door is there, asleep while it is not. The case viewer's drawn deck is
    told one thing of it whatever the service does (`steady` is the awake picture): the
    key is drawn there as a key, and says nothing of the service or of a dictation."""

    def __init__(self, art, key=KEY):
        super().__init__()
        self.art, self.key = art, key

    def ready_keys(self):
        return {self.key}

    def pictures(self, scene, awake, k, now, pressed):
        """{key: jpeg} when its picture changed. pressed: Controls.pressed, the main page's
        presses."""
        theme = theme_of(scene)
        self.steady[self.key] = ('talk', theme, True)
        out = {}
        self._show(out, self.key, ('talk', theme, bool(awake)), k, now - pressed.get(self.key, -10.0))
        return out

    def _call(self, tag):
        _, theme, awake = tag
        img = self.art.door(theme)
        return img if awake else _asleep(img)


__all__ = ['Art', 'BACK', 'BANDS', 'DoorKey', 'FRAME', 'HZ', 'KEY', 'LEAST', 'Levels', 'Line', 'Meter', 'NoLine',
           'SILENT', 'Talk', 'theme_of']
