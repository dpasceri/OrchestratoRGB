"""The deck's dictation page (orchestratorgb/devices/deck/dictation.py) and the fences round
it: what the app says to a dictation service and what it takes from one, that one
connection is one dictation, that only the real deck's own presses start and stop one,
that no press from the case viewer can, and that nothing of it reaches the case viewer,
the journal or the API: the drawn deck is told what it would be told without the page.

No microphone and no real service: the service here is a thread on a socket in a folder
of the test's own, and Controls has no line to any service unless it is handed one.
"""
import contextlib
import functools
import io
import os
from pathlib import Path
import socket
import tempfile
import threading
import time
import unittest
import zlib
from unittest.mock import Mock, patch

from PIL import Image, ImageDraw

from orchestratorgb.devices.deck import controls as controlsmod, gauges
from orchestratorgb.devices.deck import deck_press, deck_view, dictation, key_icons, panel, theme_menu, warp_menu
from orchestratorgb.devices.deck.controls import Controls
from orchestratorgb.devices.deck.deck_icons import HZ, IconBank
from orchestratorgb.engine import engine
from orchestratorgb.engine.state import State
from orchestratorgb.engine.telemetry import Telemetry
from orchestratorgb.pc import config
from tests.sample import LAUNCHERS

LOUD = bytes([dictation.MARK, 200] + [40 + 8 * band for band in range(dictation.BANDS)])
SOFT = bytes([dictation.MARK, 90] + [200 - 8 * band for band in range(dictation.BANDS)])
ROOM = bytes([dictation.MARK, 70] + [60] * dictation.BANDS)       # nobody talks: every band at -76 dB
VOICE = (ROOM, LOUD, SOFT, LOUD, ROOM, SOFT)                        # a voice that moves, a frame a pass


def setUpModule():
    # the gauges' warm-up is not looked at here (tests/test_numpad.py says what it costs)
    patcher = patch.object(controlsmod, 'Dashboard', functools.partial(gauges.Dashboard, warm=False))
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


class Service(threading.Thread):
    """A made-up dictation service: for each connection it keeps what was said to it,
    gives the next of `replies`, and after LISTENING sends `frames` and waits for the
    other end to close (closed) or to be told to hang up itself (hang_up)."""

    def __init__(self, folder, replies=(dictation.LISTENING,), frames=(), slow=0.0, ends=False, held=False):
        super().__init__(daemon=True)
        self.path = os.path.join(folder, 'made-up.sock')
        self.replies, self.frames, self.slow = list(replies), frames, slow
        self.said, self.asked = [], 0
        self.listening, self.closed, self.hang_up = threading.Event(), threading.Event(), threading.Event()
        self.unanswered = threading.Event()         # the other end was gone before it could be answered
        self.reached, self.answer = threading.Event(), threading.Event()    # it has the word; it may answer now
        if not held:
            self.answer.set()
        if ends:                                    # the dictation ends by itself as soon as its frames are sent
            self.hang_up.set()
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(self.path)
        self.server.listen(4)
        self.start()

    def run(self):
        while True:
            try:
                conn, _ = self.server.accept()
            except OSError:
                return
            with conn:
                self.asked += 1
                said = b''
                while not said.endswith(b'\n'):
                    more = conn.recv(64)
                    if not more:
                        break
                    said += more
                self.said.append(said)
                reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
                self.reached.set()
                time.sleep(self.slow)               # a service that takes its time to begin,
                self.answer.wait(30)                # or one a test holds until it says so
                try:
                    conn.sendall(reply)
                except OSError:
                    self.unanswered.set()
                    continue
                if reply != dictation.LISTENING:
                    continue
                self.listening.set()
                try:
                    for frame in self.frames:
                        conn.sendall(frame)
                except OSError:                 # the other end has closed already
                    self.closed.set()
                    continue
                conn.settimeout(0.02)
                while not self.hang_up.is_set():
                    try:
                        more = conn.recv(64)
                    except socket.timeout:
                        continue
                    except OSError:             # closed there with numbers still unread
                        self.closed.set()
                        break
                    if not more:
                        self.closed.set()
                        break
                    self.said.append(more)

    def stop(self):
        self.hang_up.set()
        self.server.close()


class LineTests(unittest.TestCase):
    """Nothing here waits by the clock: a made-up service says when it was reached and when its
    connection closed, and a call that is over has ended its own thread, which is joined."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def service(self, *args, **kwargs):
        service = Service(self.folder.name, *args, **kwargs)
        self.addCleanup(service.stop)
        line = dictation.Line(service.path)
        self.addCleanup(line.end)
        return service, line

    def over(self, line):
        """Why the call ended, once its thread has."""
        line._call.join(10)
        self.assertFalse(line._call.is_alive())
        return line.over()

    def test_the_line_is_what_the_file_says_it_is(self):
        self.assertEqual((dictation.KEY, dictation.BACK), (1, 9))
        self.assertEqual((dictation.WORD, dictation.LISTENING, dictation.BUSY), (b'session\n', b'listening\n', b'busy\n'))
        self.assertEqual((dictation.FRAME, dictation.MARK), (2 + dictation.BANDS, ord('L')))
        self.assertEqual(len(LOUD), dictation.FRAME)

    def test_one_word_is_said_and_the_numbers_are_taken_each_the_most_it_was(self):
        service, line = self.service(frames=(LOUD, SOFT), ends=True)
        self.assertEqual((line.state, line.take()), ('off', None))
        self.assertTrue(line.begin())
        self.assertEqual(self.over(line), 'ended')                      # it listened, took both frames and saw the end
        self.assertEqual(line.state, 'over')
        self.assertEqual(line.take(), bytes(map(max, LOUD, SOFT)))      # the most each number was since the last take,
        self.assertEqual(line.take(), SOFT)                             # then the newest again, once nothing new came
        self.assertEqual(service.said, [dictation.WORD])                # and the app has said nothing else

    def test_ending_closes_the_connection_which_is_all_that_stops_the_service(self):
        service, line = self.service(frames=(LOUD,))
        line.begin()
        self.assertTrue(service.listening.wait(10))
        line.end()
        self.assertTrue(service.closed.wait(10))
        self.assertEqual(service.said, [dictation.WORD])                # no word for stop: the closing says it
        self.assertEqual((line.state, line.over(), line.take()), ('off', None, None))

    def test_a_dictation_the_service_ends_is_over(self):
        service, line = self.service(frames=(LOUD,))
        line.begin()
        self.assertTrue(service.listening.wait(10))
        self.assertIsNone(line.over())
        service.hang_up.set()
        self.assertEqual(self.over(line), 'ended')

    def test_a_busy_service_is_asked_again_and_then_listens(self):
        service, line = self.service(replies=(dictation.BUSY, dictation.BUSY, dictation.LISTENING), ends=True)
        with patch.object(dictation, 'AGAIN_S', 0.01):
            line.begin()
            self.assertEqual(self.over(line), 'ended')                  # the third ask listened, to its end
        self.assertEqual(service.asked, 3)

    def test_a_service_that_stays_busy_or_says_anything_else_starts_nothing(self):
        for reply, why in ((dictation.BUSY, 'busy'), (b'error\n', 'refused'), (b'listening \n', 'refused'), (b'L' * 10, 'refused')):
            with self.subTest(reply=reply), tempfile.TemporaryDirectory() as folder:
                service = Service(folder, replies=(reply,))
                line = dictation.Line(service.path)
                with patch.object(dictation, 'START_S', 0.2), patch.object(dictation, 'AGAIN_S', 0.02):
                    line.begin()
                    self.assertEqual(self.over(line), why)
                self.assertIsNone(line.take())
                line.end()
                service.stop()

    def test_an_ask_is_not_given_up_on_while_a_service_takes_its_time_to_begin(self):
        service, line = self.service(frames=(LOUD,), slow=0.3, ends=True)
        with patch.object(dictation, 'START_S', 0.05):                  # the time for asking again is long over
            line.begin()
            self.assertEqual(self.over(line), 'ended')                  # and the one ask made was still waited for
        self.assertEqual((service.asked, line.take()), (1, LOUD))

    def test_an_ask_that_does_run_out_closes_its_connection(self):
        service, line = self.service(held=True)                         # a service that does not answer
        with patch.object(dictation, 'ASK_S', 0.05), patch.object(dictation, 'START_S', 0.05):
            line.begin()
            self.assertEqual(self.over(line), 'gone')                   # the ask ran out, and its thread has closed it
        service.answer.set()                                            # only now does the service try to answer,
        self.assertTrue(service.unanswered.wait(10))                    # and finds nobody: how it knows to stop (HARDWARE.md)

    def test_back_while_the_ask_still_waits_closes_that_connection_at_once(self):
        service, line = self.service(held=True)
        line.begin()
        call = line._call
        self.assertTrue(service.reached.wait(10))                       # the word is said; no answer yet
        self.assertEqual(line.state, 'starting')
        line.end()
        call.join(10)                                                   # long before ASK_S has run out
        self.assertFalse(call.is_alive())
        service.answer.set()
        self.assertTrue(service.unanswered.wait(10))                    # so a service that then begins finds nobody

    def test_no_service_at_all_is_over_at_once(self):
        line = dictation.Line(os.path.join(self.folder.name, 'nobody.sock'))
        self.assertFalse(line.there(now=0.0))
        line.begin()
        self.assertEqual(self.over(line), 'gone')

    def test_what_is_not_a_frame_ends_the_line(self):
        service, line = self.service(frames=(LOUD, b'X' + LOUD[1:]))
        line.begin()
        self.assertEqual(self.over(line), 'garbled')
        self.assertTrue(service.closed.wait(10))                        # and the connection is closed: nothing listens on

    def test_a_service_that_goes_quiet_is_over(self):
        service, line = self.service(frames=(LOUD,))
        with patch.object(dictation, 'STALL_S', 0.1):
            line.begin()
            self.assertEqual(self.over(line), 'quiet')
        self.assertTrue(service.closed.wait(10))

    def test_a_line_that_is_shut_begins_nothing_more(self):
        service, line = self.service()
        line.begin()
        self.assertTrue(service.listening.wait(10))
        line.shut()
        self.assertTrue(service.closed.wait(10))
        self.assertFalse(line.begin())
        self.assertEqual((line.state, service.asked), ('off', 1))

    def test_the_door_is_a_socket_of_this_users_own(self):
        service, line = self.service()
        self.assertTrue(line.there(now=0.0))
        plain = Path(self.folder.name, 'plain')
        plain.write_text('')
        self.assertFalse(dictation.Line(str(plain)).there(now=0.0))
        with patch.object(os, 'getuid', lambda: os.stat(service.path).st_uid + 1):
            self.assertFalse(dictation.Line(service.path).there(now=0.0))   # another user's socket is no door
        self.assertEqual(service.asked, 0)                              # and looking says nothing to the service

    def test_a_config_names_a_socket_in_this_users_runtime_folder_and_none_is_no_line(self):
        none = dictation.Line.of(None)
        self.assertIsInstance(none, dictation.NoLine)
        none.shut()
        self.assertEqual((none.wired, none.there(), none.begin(), none.state, none.over(), none.take()),
                         (False, False, False, 'off', None, None))
        with patch.dict(os.environ, {'XDG_RUNTIME_DIR': '/made/up/run'}):
            line = dictation.Line.of({'socket': 'made-up.sock'})
        self.assertEqual((line.wired, line.path), (True, '/made/up/run/made-up.sock'))

    def test_every_reason_has_its_fixed_words(self):
        self.assertEqual(sorted(dictation.ENDED), ['busy', 'ended', 'garbled', 'gone', 'quiet', 'refused', 'unseen'])
        for words in dictation.ENDED.values():
            self.assertRegex(words, r'^[a-z ]+$')


class MeterTests(unittest.TestCase):
    def frame(self, bands, whole=-30.0):
        return bytes([dictation.MARK] + [max(0, min(255, round((db + 100) * 2.55))) for db in [whole] + list(bands)])

    def test_silence_and_a_steady_noise_show_nothing(self):
        meter = dictation.Meter()
        self.assertEqual(meter.step(None, 0.0), dictation.SILENT)
        for n in range(1, 200):
            levels = meter.step(self.frame([-70.0 + (n * 7 % 5)] * dictation.BANDS, -66.0), n / 30)
        self.assertEqual((max(levels.levels), levels.loud), (0.0, 0.0))

    def test_a_bar_rises_at_once_falls_at_its_own_pace_and_leaves_its_mark(self):
        meter = dictation.Meter()
        quiet, loud = [-75.0] * dictation.BANDS, [-75.0] * 5 + [-20.0] + [-75.0] * (dictation.BANDS - 6)
        meter.step(self.frame(quiet), 0.0)
        up = meter.step(self.frame(loud), 1 / 30)
        self.assertEqual(up.levels[5], 1.0)
        self.assertEqual(max(up.levels[:5] + up.levels[6:]), 0.0)
        self.assertGreater(up.loud, 0.5)
        down = meter.step(self.frame(quiet), 2 / 30)
        self.assertTrue(0.7 < down.levels[5] < 1.0, down.levels[5])     # falling, not gone
        self.assertEqual(down.peaks[5], 1.0)                            # the mark stays a moment
        later = down
        for n in range(3, 60):
            later = meter.step(self.frame(quiet), n / 30)
        self.assertEqual((later.levels[5], later.peaks[5]), (0.0, 0.0))

    def test_what_is_not_a_frame_is_silence(self):
        meter = dictation.Meter()
        self.assertEqual(meter.step(b'L123', 0.0), dictation.SILENT)


class Lined:
    """A line to a made-up service, for what the deck does with one: it notes what it is
    asked and says what a test tells it to."""
    wired = True

    def __init__(self, there=True):
        self.is_there, self.state, self.begun, self.ended, self.why, self.frame = there, 'off', 0, 0, None, None

    def there(self, now=None):
        return self.is_there

    def begin(self):
        self.begun += 1
        self.state = 'listening'
        return True

    def end(self):
        self.ended += 1
        self.state = 'off'

    def shut(self):
        self.end()

    def over(self):
        return self.why

    def take(self):
        return self.frame


class Look:
    """A look of the tests' own in dictation_art's place: what the deck does with a picture is
    judged here apart from how the page happens to look. A white bar a band, never none."""

    @staticmethod
    def panel(theme, levels, peaks, loud, state, t, age):
        img = Image.new('RGB', (panel.W, panel.H))
        draw = ImageDraw.Draw(img)
        for band, level in enumerate(levels):
            draw.rectangle((band * 30, panel.H - 1 - round(level * 1000), band * 30 + 19, panel.H - 1), fill=(255, 255, 255))
        return img

    @staticmethod
    def door(theme):
        return Image.new('RGB', (160, 160), (200, 100, 50))


def controls(state=None, line=None):
    telemetry = Mock(wraps=Telemetry())     # the real one, with what is asked of it kept
    ctl = Controls(state or State(None), telemetry, launchers=LAUNCHERS)
    ctl.shortcuts = Mock()                  # key 3, 4 or 5 would open a real app,
    ctl.monitor = Mock(on=True)             # key 6 would black out the monitor,
    ctl.screensaver = Mock(on=False)        # key 7 would start the screen saver
    if line is not None:
        ctl.line = line
    return ctl


def press(ctl, *keys, real=True):
    for key in keys:
        ctl.on_event(('key', key, True), real=real)
        ctl.on_event(('key', key, False), real=real)


class ControlsTests(unittest.TestCase):
    def setUp(self):
        self.said = io.StringIO()
        redirect = contextlib.redirect_stdout(self.said)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)

    def test_a_deck_handed_no_line_has_no_dictation_key(self):
        ctl = controls()
        self.assertIsInstance(ctl.line, dictation.NoLine)
        press(ctl, controlsmod.TALK_KEY)
        self.assertFalse(ctl.talk.page)
        self.assertEqual(self.said.getvalue(), '')

    def test_the_real_decks_key_starts_one_and_back_stops_it(self):
        line = Lined()
        ctl = controls(line=line)
        press(ctl, controlsmod.TALK_KEY)
        self.assertEqual((ctl.talk.page, line.begun, line.ended), (True, 1, 0))
        press(ctl, dictation.BACK)
        self.assertEqual((ctl.talk.page, line.begun, line.ended), (False, 1, 1))
        self.assertEqual(self.said.getvalue(), 'deck: dictation on\ndeck: dictation off\n')

    def test_a_press_that_is_not_the_real_decks_starts_nothing_and_stops_nothing(self):
        line = Lined()
        ctl = controls(line=line)
        press(ctl, controlsmod.TALK_KEY, real=False)
        self.assertEqual((ctl.talk.page, line.begun), (False, 0))
        press(ctl, controlsmod.TALK_KEY)
        press(ctl, dictation.BACK, real=False)
        self.assertEqual((ctl.talk.page, line.ended), (True, 0))

    def test_no_name_stands_for_the_key_or_for_back_and_no_remote_press_reaches_either(self):
        self.assertIsNone(controlsmod.remote_names('main')[controlsmod.TALK_KEY])
        for name, (page, key, _) in controlsmod.REMOTE_KEYS.items():
            self.assertFalse(page == 'main' and key == controlsmod.TALK_KEY, name)
            self.assertNotIn('dictation', page)
        for name in deck_press.KEYS:
            self.assertFalse('talk' in name or 'dictat' in name or 'mic' in name, name)
        line = Lined()
        ctl = controls(line=line)
        for name in controlsmod.REMOTE_KEYS:                # every press the drawn deck has, with the page closed
            ctl.remote({'key': name})
        self.assertEqual((ctl.talk.page, line.begun), (False, 0))
        ctl = controls(line=line)
        press(ctl, controlsmod.TALK_KEY)
        for name in controlsmod.REMOTE_KEYS:                # and with it open: none stops it
            ctl.remote({'key': name})
        for dial in ('left', 'right'):
            ctl.remote({'dial': dial, 'turn': 1})
            ctl.remote({'dial': dial, 'press': True})
        self.assertEqual((ctl.talk.page, line.ended), (True, 0))

    def test_a_press_from_the_drawn_deck_does_what_it_would_without_the_page(self):
        state = State(None)
        state.controls({'scene': 'beads'})
        ctl = controls(state, Lined())
        press(ctl, controlsmod.TALK_KEY)
        ctl.remote({'key': 'theme:firefly'})
        self.assertEqual(state.view()['scene'], 'firefly')
        ctl.remote({'key': 'warp:open'})
        self.assertTrue(ctl.warp.page and ctl.talk.page)    # the Time Warp page is open, under this one
        press(ctl, warp_menu.OFF, warp_menu.BACK)           # the real deck's keys are this page's, not that one's
        self.assertTrue(ctl.warp.page and ctl.talk.page)

    def test_the_door_not_there_begins_nothing(self):
        line = Lined(there=False)
        ctl = controls(line=line)
        press(ctl, controlsmod.TALK_KEY)
        self.assertEqual((ctl.talk.page, line.begun), (False, 0))

    def test_no_other_key_of_the_page_does_anything(self):
        state = State(None)
        state.controls({'scene': 'beads'})
        line = Lined()
        ctl = controls(state, line)
        ctl.typer = Mock()
        press(ctl, controlsmod.TALK_KEY)
        before = state.view()
        press(ctl, *[key for key in range(12) if key != dictation.BACK])
        self.assertEqual(state.view(), before)
        self.assertEqual((ctl.talk.page, line.ended, ctl.pad.page, ctl.warp.page), (True, 0, False, False))
        ctl.shortcuts.press.assert_not_called()
        ctl.monitor.press.assert_not_called()
        ctl.screensaver.press.assert_not_called()
        ctl.typer.tap.assert_not_called()

    def test_a_dictation_that_ends_by_itself_takes_its_page_and_says_why_in_fixed_words(self):
        line = Lined()
        ctl = controls(line=line)
        press(ctl, controlsmod.TALK_KEY)
        ctl.tick()
        self.assertTrue(ctl.talk.page)
        line.why = 'ended'
        ctl.tick()
        self.assertEqual((ctl.talk.page, line.ended), (False, 1))
        self.assertTrue(self.said.getvalue().endswith('deck: dictation off (the service ended it)\n'))

    def test_a_page_that_cannot_be_shown_stops_its_dictation(self):
        line = Lined()
        ctl = controls(line=line)
        ctl.unseen()                                        # no page: nothing to stop, and nothing said
        self.assertEqual((line.ended, self.said.getvalue()), (0, ''))
        press(ctl, controlsmod.TALK_KEY)
        ctl.unseen()
        self.assertEqual((ctl.talk.page, line.ended), (False, 1))
        self.assertTrue(self.said.getvalue().endswith('deck: dictation off (its page could not be shown)\n'))

    def test_after_back_a_second_press_there_is_no_key_of_the_time_warp_page_under_it(self):
        ctl = controls(line=Lined())
        press(ctl, controlsmod.TALK_KEY)
        ctl.remote({'key': 'warp:open'})                    # opened from the drawn deck, under the dictation page
        press(ctl, dictation.BACK, dictation.BACK, dictation.BACK)
        self.assertEqual(warp_menu.COLORS[dictation.BACK][0], 'green')      # what that key is on the page under it
        self.assertEqual((ctl.talk.page, ctl.warp.page, ctl.warp.choice), (False, True, None))
        ctl.talk_left -= 10.0                               # the deck has been quiet: the page under it has its keys
        press(ctl, dictation.BACK)
        self.assertIsNotNone(ctl.warp.choice)               # green, as that page's own key

    def test_after_back_a_second_press_there_is_not_the_key_of_the_page_under_it(self):
        ctl = controls(State(None), Lined())
        press(ctl, controlsmod.TALK_KEY)
        ctl.remote({'key': 'warp:open'})                    # the Time Warp page, opened under this one from the drawn deck
        press(ctl, dictation.BACK, dictation.BACK)
        self.assertIn(dictation.BACK, warp_menu.COLORS)     # Back is where a colour of that page is, which is why
        self.assertEqual((ctl.talk.page, ctl.warp.page, ctl.warp.choice), (False, True, None))
        self.assertIn(dictation.BACK, theme_menu.SLOTS)     # and where a theme of the theme page can be

    def test_tornado_mode_is_not_armed_from_the_page(self):
        ctl = controls(line=Lined())
        press(ctl, controlsmod.TALK_KEY)
        ctl.on_event(('enc', 0, True))
        ctl.on_event(('enc', 1, True))
        self.assertEqual(ctl.storm.stage, 'off')

    def test_the_journal_is_told_on_and_off_and_never_a_number(self):
        line = Lined()
        line.frame = LOUD
        ctl = controls(line=line)
        press(ctl, controlsmod.TALK_KEY)
        ctl.tick()
        press(ctl, dictation.BACK)
        self.assertEqual(self.said.getvalue().splitlines(), ['deck: dictation on', 'deck: dictation off'])


class FakeDeck:
    """deck.Deck as engine.Deck uses it, with the glass's writes kept too."""

    def __init__(self):
        self.colours, self.calls = {}, []

    def events(self, timeout):
        time.sleep(timeout)
        return ()

    def key_color(self, k, r, g, b, force=False):
        if not force and self.colours.get(k) == (r, g, b):
            return False
        self.colours[k] = (r, g, b)
        self.calls.append(('heal' if force else 'color', k, (r, g, b)))
        return True

    def key_jpeg(self, k, jpeg):
        self.calls.append(('picture', k, jpeg))
        self.colours.pop(k, None)

    def lcd_jpeg(self, jpeg, x=0, y=0, w=panel.W, h=384):
        self.calls.append(('glass', (x, y, x + w, y + h), jpeg))

    def lcd_image(self, img):
        self.calls.append(('screen', img.size, img))

    def clear_below_screen(self):
        self.calls.append(('cleared',))
        self.colours.clear()

    def __getattr__(self, name):                # ping, brightness, firmware, close, ...
        return Mock()


class DeckTests(unittest.TestCase):
    KEYS = [(40, 80, 120)] * 12

    def setUp(self):
        self.now = [7000.0]
        self.said, self.erred = io.StringIO(), io.StringIO()
        for redirect in (contextlib.redirect_stdout(self.said), contextlib.redirect_stderr(self.erred)):
            redirect.__enter__()
            self.addCleanup(redirect.__exit__, None, None, None)
        patcher = patch.object(time, 'monotonic', lambda: self.now[0])
        patcher.start()
        self.addCleanup(patcher.stop)
        self.state = State(None)
        self.state.controls({'scene': 'ember'})
        self.line = Lined()
        self.ctl = controls(self.state, self.line)
        bank = IconBank(start=False)
        names = key_icons.THEMES + key_icons.NAMES + key_icons.SCREENS + (key_icons.MONITOR,)
        bank.frames = {name: [zlib.compress(Image.new('RGB', (160, 160), (9, 9, 9)).tobytes())] * 40 for name in names}
        bank.ready.set()
        self.fake = FakeDeck()
        self.view = deck_view.DeckView()
        with patch.object(engine.deckmod, 'Deck', return_value=self.fake):
            self.deck = engine.Deck(self.ctl, bank, None, self.view)
        self.addCleanup(self.deck.close, restore=False)
        self.deck.talk_art.art = Look                   # the tests' own look (tests/test_dictation_art.py judges the real one)
        self.talking, self.passes = False, 0
        self.pass_()
        self.now[0] += 1.0
        self.pass_()

    def pass_(self, wait=0.0, k=1.0):
        """One pass of the keys' worker and one of the screen's, as the frame loop hands them over."""
        self.now[0] += wait
        self.fake.calls.clear()
        if self.talking:                        # the made-up line hears a voice: another frame each pass
            self.line.frame = VOICE[self.passes % len(VOICE)]
        self.passes += 1
        view = self.state.view()
        self.deck.send((self.KEYS, k, view, view['scene'], 0.5 / HZ))
        self.deck.send_lcd((0.5, engine.palette, k, view, view['scene']))
        return [call for call in self.fake.calls if call[0] != 'heal']

    def stand(self):
        """Passes until the look has stood, then the case viewer's answer."""
        for _ in range(8):
            self.pass_()
        self.now[0] += deck_view.STAND_S
        for _ in range(8):
            self.pass_()
        return self.view.answer()

    def open(self):
        press(self.ctl, controlsmod.TALK_KEY)
        self.assertTrue(self.ctl.talk.page)

    def test_the_key_is_on_the_main_page_and_the_drawn_deck_cannot_press_it(self):
        answer = self.stand()
        self.assertEqual(answer['page'], 'main')
        self.assertIsNotNone(answer['keys'][dictation.KEY])
        self.assertIsNone(answer['names'][dictation.KEY])

    def test_a_deck_with_no_line_has_a_colour_key_there(self):
        ctl = controls(self.state)
        with patch.object(engine.deckmod, 'Deck', return_value=FakeDeck()):
            deck = engine.Deck(ctl, self.deck.bank, None, deck_view.DeckView())
        self.addCleanup(deck.close, restore=False)
        self.assertIsNone(deck.owners['main'][dictation.KEY])

    def test_the_page_is_the_whole_glass_and_the_keys_are_sent_nothing(self):
        self.open()
        first = self.pass_()                                    # the keys' worker lets go; the screen's takes the glass
        self.assertEqual([call for call in first if call[0] in ('picture', 'color')], [])
        boxes = [call[1] for call in first if call[0] == 'glass']
        self.assertEqual(boxes, [(0, 0, panel.W, 384), (0, 384, panel.W, panel.H)])     # whole, the screen and under it
        self.talking = True
        parts = []
        for _ in range(6):
            later = self.pass_(1 / 30)
            self.assertEqual({call[0] for call in later} - {'glass'}, set())
            parts.append([call[1] for call in later if call[0] == 'glass'])
        self.assertGreaterEqual(sum(1 for boxes in parts if boxes), 3, parts)   # the bars move: parts of the glass go,
        for boxes in parts:                                                     # and never all of it
            self.assertLess(sum((r - l) * (b - t) for l, t, r, b in boxes), panel.W * panel.H // 2)
            for left, top, right, bottom in boxes:
                self.assertFalse(top < 384 < bottom)                            # and no part crosses the screen's edge

    def test_closing_gives_the_glass_back_black_before_a_key_is_sent(self):
        self.open()
        self.pass_()
        press(self.ctl, dictation.BACK)
        kinds = [call[0] for call in self.pass_()]
        self.assertEqual(kinds[0], 'cleared')                   # the screen's worker first: the keys' sent nothing this pass
        self.assertNotIn('picture', kinds[:kinds.index('cleared')])
        self.assertIn('screen', kinds)                          # and the screen is the gauges' again
        sent = set()
        for _ in range(12):
            sent |= {call[1] for call in self.pass_() if call[0] == 'picture'}
        self.assertIn(dictation.KEY, sent)                      # the main page rolled back in, its keys' pictures again
        self.assertTrue(self.ctl.main_shown)

    def test_the_drawn_deck_is_told_nothing_of_it(self):
        before = self.stand()
        screen = self.view.screen(now=self.now[0])
        self.open()
        self.talking = True
        during = self.stand()
        self.assertEqual(during, before)                        # the same page, pictures, names, dials: the same revision
        self.assertEqual(self.stand(), before)
        self.assertEqual(self.view.summary(), {'revision': before['revision'], 'page': 'main'})
        self.assertEqual(self.view.lcd.size, (panel.W, 384))    # its screen is the screen under the page, never the glass
        self.assertEqual(self.view.screen(now=self.now[0] + 5)['width'], screen['width'])
        self.line.is_there = False                              # nor of the service coming or going
        press(self.ctl, dictation.BACK)
        self.assertEqual(self.stand(), before)

    def test_the_drawn_decks_presses_go_on_under_the_page(self):
        self.open()
        self.pass_()
        self.ctl.remote({'key': 'theme:beads'})
        self.ctl.remote({'key': 'warp:open'})
        answer = self.stand()
        self.assertEqual(answer['page'], 'time-warp')           # as it would be told without the dictation page
        self.assertEqual([call for call in self.pass_(1 / 30) if call[0] in ('picture', 'color')], [])
        self.assertTrue(self.ctl.talk.page)

    def test_nothing_of_the_numbers_goes_anywhere_but_the_glass(self):
        def asked(passes):
            self.ctl.telemetry.reset_mock()
            for _ in range(passes):
                self.pass_(1 / 30)
            return [(call[0], call.args, call.kwargs) for call in self.ctl.telemetry.mock_calls]

        usual = asked(40)                       # what the screen's gauges read of it, with no page open
        self.open()
        self.talking = True
        said, erred = self.said.getvalue(), self.erred.getvalue()
        self.assertTrue(said.endswith('deck: dictation on\n'))
        during = asked(40)
        self.assertTrue(set(map(repr, during)) <= set(map(repr, usual)), during)    # read as ever, and told nothing new
        self.assertEqual((self.said.getvalue(), self.erred.getvalue()), (said, erred))  # and not a word more is printed

    def test_the_page_is_never_dimmer_than_its_least(self):
        self.open()
        shown = []
        with patch.object(self.deck.glass, 'send', lambda deck, img: shown.append(img)):
            self.pass_(k=1.0)
            self.pass_(1 / 30, k=1.0)
            self.pass_(1 / 30, k=0.05)
        full, dim = shown[1].convert('L').getextrema()[1], shown[2].convert('L').getextrema()[1]
        self.assertEqual(full, 255)                             # the tests' look has white in it
        self.assertEqual(dim, int(255 * dictation.LEAST))       # and at the lights' 5 % the page is at its least, not at 5 %

    def test_a_picture_that_fails_is_the_plain_one_and_the_page_goes_on(self):
        broken = Mock()
        broken.panel.side_effect = ZeroDivisionError('a broken drawing')
        self.deck.talk_art.art = broken
        self.open()
        first = self.pass_()
        self.pass_(1 / 30)
        self.assertEqual([call[1] for call in first if call[0] == 'glass'],
                         [(0, 0, panel.W, 384), (0, 384, panel.W, panel.H)])
        self.assertEqual(self.said.getvalue().count('picture failed (ZeroDivisionError'), 1)
        self.assertNotIn('a broken drawing', self.said.getvalue() + self.erred.getvalue())  # the failure's own words are not said
        self.assertEqual(broken.panel.call_count, 1)            # not asked again

    def test_each_picture_sent_says_the_page_is_seen(self):
        self.open()
        opened = self.ctl.talk_drawn
        self.pass_(0.5)
        self.assertEqual(self.ctl.talk_drawn, opened + 0.5)

    def test_the_screen_under_the_page_is_drawn_anew_each_time_the_drawn_deck_asked(self):
        self.open()
        self.pass_()
        opened = self.view.lcd                                  # one as the page opens,
        kept = [opened]
        for _ in range(5):
            self.pass_(1 / 30)
        self.assertIs(self.view.lcd, opened)                    # none while nobody reads: the page pays nothing,
        for _ in range(4):
            self.view.screen(now=self.now[0])                   # and for a reader a new one after each asking,
            self.pass_(1 / 30)
            self.assertFalse(any(self.view.lcd is old for old in kept))
            kept.append(self.view.lcd)
            self.pass_(1 / 30)
            self.assertIs(self.view.lcd, kept[-1])              # once
        self.assertTrue(all(img.size == (panel.W, 384) for img in kept))


class Device:
    """engine.Peripheral stood in for: a device that is there or not, and counts what it is handed."""
    here = ()

    def __init__(self, name, opener=None):
        self.name, self.opening, self.reason, self.client, self.connections = name, None, None, None, 0
        self.screens = 0
        Device.made[name] = self

    def poll(self, now, wanted=True):
        return self.name in Device.here

    def submit(self, payload):
        pass

    def submit_rings(self, payload):
        pass

    def submit_lcd(self, payload):
        self.screens += 1

    def healthy(self):
        return True

    def close(self, restore):
        pass


class LoopTests(unittest.TestCase):
    """engine.run itself on made-up PCs, every device stood in for. The time is the loop's own
    waits added up, so nothing here goes by the clock."""

    def run_for(self, seconds, parts=(), here=(), page=True, drawn=float('-inf')):
        clock = [3000.0]

        class Stop:
            def is_set(self):
                return clock[0] >= 3000.0 + seconds

            def wait(self, delay):
                clock[0] += max(delay, 0.001)       # the loop's own wait is the only thing that moves the time
                return self.is_set()

        line, made, real = Lined(), [], engine.controlsmod.Controls

        def mocked(state, telemetry):
            ctl = real(state, telemetry, launchers={})
            ctl.shortcuts, ctl.monitor, ctl.screensaver = Mock(), Mock(on=False), Mock(on=False)
            if page:                                        # a dictation's page is open as the loop begins
                ctl.talk, ctl.talk_drawn = dictation.Talk(True, clock[0]), drawn
            made.append(ctl)
            return ctl

        said = io.StringIO()
        Device.made, Device.here = {}, here
        with patch.object(engine.timewarp, 'Link'), patch.object(engine.monitormod, 'ScreenRest'), \
                patch.object(engine, 'Peripheral', Device), patch.object(engine.deck_icons, 'IconBank', lambda: 'bank'), \
                patch.object(engine.controlsmod, 'Controls', mocked), patch.object(time, 'monotonic', lambda: clock[0]), \
                contextlib.redirect_stdout(said):
            engine.run(State(None, list(parts)), Telemetry(list(parts)), Stop(), None, None, None, line=line)
        return made[0], line, said.getvalue()

    def test_a_dictation_whose_page_reaches_no_deck_is_stopped(self):
        ctl, line, said = self.run_for(dictation.GONE_S + 2.0)
        self.assertIs(ctl.line, line)
        self.assertFalse(ctl.talk.page)
        self.assertIn('deck: dictation off (its page could not be shown)', said)

    def test_for_less_than_that_it_goes_on_and_the_lights_stopping_ends_it(self):
        ctl, line, said = self.run_for(dictation.GONE_S - 2.0)
        self.assertTrue(ctl.talk.page)                      # the loop did not stop it:
        self.assertNotIn('dictation off', said)
        self.assertEqual(line.ended, 1)                     # the lights' own stop closed the connection

    def test_a_deck_that_is_there_and_is_sent_no_picture_is_no_better(self):
        ctl, line, said = self.run_for(dictation.GONE_S + 2.0, ['galleon-100-sd-deck'], ['deck'])
        self.assertFalse(ctl.talk.page)                     # its screen's worker never said a picture went (talk_drawn)
        self.assertIn('its page could not be shown', said)

    def test_a_page_whose_pictures_go_on_keeps_its_dictation(self):
        ctl, line, said = self.run_for(dictation.GONE_S + 2.0, ['galleon-100-sd-deck'], ['deck'], drawn=float('inf'))
        self.assertTrue(ctl.talk.page)
        self.assertNotIn('dictation off', said)

    def test_the_glass_goes_at_its_own_rate_and_the_screen_at_its_own(self):
        self.run_for(4.0, ['galleon-100-sd-deck'], ['deck'], drawn=float('inf'))
        glass = Device.made['deck'].screens
        self.run_for(4.0, ['galleon-100-sd-deck'], ['deck'], page=False)
        screen = Device.made['deck'].screens
        self.assertTrue(abs(glass - 4 * dictation.HZ) <= 2, glass)          # 30 a second while the page is open
        self.assertTrue(abs(screen - 4 * engine.LCD_HZ) <= 2, screen)       # and the screen's 18 without it


class ConfigTests(unittest.TestCase):
    def test_a_dictation_service_is_a_socket_name_and_never_a_path(self):
        said, faults = config.check({'dictation': {'socket': 'made-up.sock'}})
        self.assertEqual((said['dictation'], faults), ({'socket': 'made-up.sock'}, []))
        self.assertIsNone(config.check({})[0]['dictation'])
        for wrong in ('/run/user/1000/a.sock', '../a.sock', 'a/b', '', '.hidden', 'a b', 'a' * 65, 7, None, ['a']):
            with self.subTest(wrong=wrong):
                said, faults = config.check({'dictation': {'socket': wrong}})
                self.assertIsNone(said['dictation'])
                self.assertEqual(len(faults), 1)
                self.assertIn('the deck has no dictation key', faults[0])
        for wrong in ('made-up.sock', {'socket': 'a', 'run': ['x']}, {}, 5):
            said, faults = config.check({'dictation': wrong})
            self.assertEqual((said['dictation'], len(faults)), (None, 1))

    def test_it_is_taken_only_from_a_file_that_is_this_users_own(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, 'config.json').write_text('{"dictation": {"socket": "made-up.sock"}}')
            with patch.object(config, 'own', lambda path: False):
                said, faults = config.read(folder)
            self.assertIsNone(said['dictation'])
            self.assertTrue(any('dictation' in fault for fault in faults))
            with patch.object(config, 'own', lambda path: True):
                self.assertEqual(config.read(folder)[0]['dictation'], {'socket': 'made-up.sock'})


if __name__ == '__main__':
    unittest.main()
