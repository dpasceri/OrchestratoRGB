"""The deck's number pad page (ledlab/numpad.py), its typist
(deploy/numpad/rgb_numpad.py) and the fences round typing: what each key does
through a real Controls, that only the real deck's own presses type, that no
press from the case viewer can, that nothing about what is typed is said, kept
or shown, and that the typist can type the eleven keys and nothing else.

Nothing here types into the desktop: Controls has no typist unless it is handed
one, and these tests hand it a list. The typist itself is run against a pipe.
"""
import contextlib
import functools
import importlib.util
import inspect
import io
import os
from pathlib import Path
import socket
import struct
import tempfile
import time
import unittest
import zlib
from unittest.mock import Mock, patch

from PIL import Image

from ledlab import controls as controlsmod, gauges
from ledlab import deck_press, deck_view, engine, key_icons, numpad, pad_keys, warp_menu, warp_page
from ledlab.controls import Controls
from ledlab.deck_icons import HZ, PRESS_S, IconBank
from ledlab.state import State
from ledlab.telemetry import Telemetry
from tests.sample import LAUNCHERS

ROOT = Path(__file__).resolve().parents[1]
ROWS = ('789', '456', '123')            # a number pad's own three columns, top to bottom


def setUpModule():
    # Every Controls starts the gauges' warm-up (gauges.Dashboard: a thread that draws the
    # screen's still layers ahead of the first frame), which these tests never look at; it
    # only loaded the cores they run on (here 32 Controls drew it 32 times over at once:
    # 30 s of processor time beside the file's own 3 s).
    # The warm-up itself is tested in test_fan_dial.
    patcher = patch.object(controlsmod, 'Dashboard', functools.partial(gauges.Dashboard, warm=False))
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


def typist():
    """The typist's module, loaded from where the installer takes it."""
    spec = importlib.util.spec_from_file_location('rgb_numpad', ROOT / 'deploy/numpad/rgb_numpad.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Typed:
    """A typist that keeps what it was asked to type, for a test to read."""

    def __init__(self, ready=True):
        self.taps, self.wakes, self.is_ready = [], 0, ready

    def tap(self, char):
        self.taps.append(char)
        return True

    def wake(self):
        self.wakes += 1
        return True

    def ready(self, now=None):
        return self.is_ready


def controls(state=None, typer=None):
    ctl = Controls(state or State(None), Mock(), launchers=LAUNCHERS)
    ctl.shortcuts = Mock()                  # key 3, 4 or 5 would open a real app,
    ctl.monitor = Mock(on=True)             # key 6 would black out the monitor,
    ctl.screensaver = Mock(on=False)        # key 7 would start the screen saver
    ctl.typer = typer if typer is not None else Typed()
    return ctl


class PadTests(unittest.TestCase):
    def test_the_layout_is_a_number_pads_three_columns(self):
        self.assertEqual(numpad.KEY, 0)                                 # in the top left corner
        for row, chars in enumerate(ROWS):
            self.assertEqual([numpad.CHARS[row * 3 + col] for col in range(3)], list(chars))
        self.assertEqual((numpad.BACK, numpad.CHARS[10], numpad.CHARS[11]), (9, '0', '.'))
        self.assertEqual(sorted(numpad.CHARS) + [numpad.BACK], [0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 9])
        self.assertEqual(numpad.TYPED, set('0123456789.'))

    def test_a_key_gives_its_character_and_back_closes_and_forgets(self):
        pad = numpad.Pad().opened(100.0)
        self.assertTrue(pad.page)
        pad, char = pad.press(4, 101.0)
        self.assertEqual((char, dict(pad.pressed)), ('5', {4: 101.0}))
        pad, char = pad.press(numpad.BACK, 102.0)
        self.assertIsNone(char)
        self.assertEqual(pad, numpad.Pad())                             # closed, and no press time left

    def test_only_the_presses_still_squeezing_are_kept_never_a_history(self):
        pad = numpad.Pad().opened(100.0)
        pad, _ = pad.press(6, 101.0)
        pad, _ = pad.press(2, 101.0 + PRESS_S / 2)
        self.assertEqual(set(pad.pressed), {6, 2})                      # both squeezes still show
        self.assertIs(pad.settled(101.0 + PRESS_S * 0.9), pad)          # nothing to let go yet
        self.assertEqual(dict(pad.settled(101.0 + PRESS_S * 1.2).pressed), {2: 101.0 + PRESS_S / 2})
        self.assertEqual(pad.settled(101.0 + PRESS_S * 2), numpad.Pad().opened(100.0))   # no key, no time: no next key needed
        pad, _ = pad.press(8, 102.0)
        self.assertEqual(dict(pad.pressed), {8: 102.0})

    def test_the_page_types_nothing_right_after_it_opens(self):
        pad = numpad.Pad().opened(100.0)
        same, char = pad.press(0, 100.0 + numpad.GUARD_S - 0.01)        # the opening key pressed twice
        self.assertIsNone(char)
        self.assertIs(same, pad)
        self.assertEqual(pad.press(0, 100.0 + numpad.GUARD_S + 0.01)[1], '7')
        self.assertFalse(pad.press(numpad.BACK, 100.0)[0].page)         # Back always works


class ControlsTests(unittest.TestCase):
    def setUp(self):
        self.now = [1000.0]
        self.said = []
        for patcher in (patch.object(time, 'monotonic', lambda: self.now[0]),
                        patch('builtins.print', side_effect=lambda *a, **k: self.said.append(a[0]))):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.state = State(None)
        self.typer = Typed()
        self.ctl = controls(self.state, self.typer)

    def key(self, k, wait=1.0):
        self.now[0] += wait
        self.ctl.on_event(('key', k, True))
        self.ctl.on_event(('key', k, False))

    def open(self):
        """The page opened and drawn: engine.Deck.send says so once its twelve keys are on the deck."""
        self.key(numpad.KEY)
        self.ctl.pad_shown = self.ctl.pad.since

    def test_key_0_opens_the_page_and_wakes_the_typist(self):
        self.key(numpad.KEY)
        self.assertTrue(self.ctl.pad.page)
        self.assertEqual((self.typer.wakes, self.typer.taps), (1, []))
        self.assertEqual(self.ctl.pressed[numpad.KEY], self.now[0])     # its squeeze on the main page
        self.assertIsNone(self.ctl.pad_shown)

    def test_nothing_is_typed_until_the_deck_has_drawn_the_page(self):
        """A slow or hung deck still shows the main page under the finger."""
        self.key(numpad.KEY)
        for key in (3, 4, 5, 6):                                        # the app keys and the monitor key, as it looks
            self.key(key)
        self.assertEqual(self.typer.taps, [])
        self.assertEqual(dict(self.ctl.pad.pressed), {})
        self.ctl.pad_shown = self.ctl.pad.since                         # drawn
        self.key(4)
        self.assertEqual(self.typer.taps, ['5'])
        self.key(numpad.BACK)
        self.key(numpad.KEY)                                            # opened again: to be drawn again
        self.key(4)
        self.assertEqual(self.typer.taps, ['5'])
        self.key(numpad.BACK)                                           # Back works drawn or not
        self.assertFalse(self.ctl.pad.page)

    def test_a_second_press_of_back_does_not_press_the_key_in_its_place(self):
        self.state.controls({'scene': 'beads'})
        self.open()
        self.key(numpad.BACK)
        self.key(numpad.BACK, wait=numpad.GUARD_S / 2)                  # key 9 is ember's on the main page
        self.assertEqual(self.state.view()['scene'], 'beads')
        self.ctl.main_shown = True                                      # the deck has drawn the main page
        self.key(numpad.BACK, wait=numpad.QUIET_S + 0.01)               # the deck was quiet: the main page's again
        self.assertEqual(self.state.view()['scene'], 'ember')

    def test_after_back_the_main_pages_keys_wait_for_the_deck_to_show_the_main_page(self):
        """A slow or hung deck (it freezes for five seconds several times a day) still shows the pad's digits
        under the finger after Back: the main page's keys act only once it has drawn the main page again
        (main_shown, set by engine.Deck.send), not on time alone."""
        self.open()
        self.key(numpad.BACK)
        self.assertFalse(self.ctl.main_shown)
        self.key(4, wait=numpad.QUIET_S + 0.5)                          # quiet long enough, but the deck shows the pad
        self.assertEqual(self.ctl.shortcuts.press.call_count, 0)
        self.ctl.main_shown = True                                      # the deck has rolled the main page in
        self.key(4, wait=numpad.QUIET_S + 0.01)
        self.assertEqual(self.ctl.shortcuts.press.call_count, 1)

    def test_a_slip_onto_back_while_typing_presses_nothing_of_the_main_page(self):
        """Back stands in the left half of a real pad's wide 0. Digits typed on after a
        slip onto it start no app, sleep no monitor, start no screen saver, open no
        page and change no theme, for as long as they keep coming."""
        self.state.controls({'scene': 'beads'})
        self.open()
        for key in (6, 10, numpad.BACK) + (3, 4, 5, 6, 7, 8, 9, 10, 11, 0) * 2:     # 1 0, the slip, typing on
            self.key(key, wait=numpad.QUIET_S * 0.9)
        self.assertEqual(self.typer.taps, ['1', '0'])
        self.assertFalse(self.ctl.pad.page or self.ctl.warp.page)
        self.assertEqual((self.ctl.shortcuts.press.call_count, self.ctl.monitor.press.call_count,
                          self.ctl.screensaver.press.call_count), (0, 0, 0))
        self.assertEqual(self.state.view()['scene'], 'beads')
        self.ctl.main_shown = True                                      # the deck has drawn the main page
        self.key(4, wait=numpad.QUIET_S + 0.01)                         # once the deck was quiet: the main page's own
        self.assertEqual(self.ctl.shortcuts.press.call_count, 1)

    def test_a_key_event_that_is_not_the_decks_own_does_nothing_on_the_page(self):
        self.open()
        self.now[0] += 1.0
        self.ctl.on_event(('key', 4, True), real=False)
        self.ctl.on_event(('key', numpad.BACK, True), real=False)
        self.assertEqual(self.typer.taps, [])
        self.assertTrue(self.ctl.pad.page)

    def test_every_key_types_its_own_character_once_and_back_closes(self):
        self.open()
        for key in (0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 11):
            self.key(key)
        self.assertEqual(''.join(self.typer.taps), '7894561230.')
        self.key(numpad.BACK)
        self.assertEqual(self.ctl.pad, numpad.Pad())
        self.assertEqual(len(self.typer.taps), 11)                      # Back typed nothing
        self.ctl.main_shown = True                                      # the deck has drawn the main page (engine.Deck.send)
        self.key(3)                                                     # the main page again: Claude's key
        self.ctl.shortcuts.press.assert_called_once_with(3)
        self.assertEqual(len(self.typer.taps), 11)

    def test_a_key_let_go_types_nothing(self):
        self.open()
        self.now[0] += 1.0
        self.ctl.on_event(('key', 4, False))
        self.assertEqual(self.typer.taps, [])

    def test_a_second_press_of_the_opening_key_does_not_type_the_7_under_it(self):
        self.open()
        self.key(numpad.KEY, wait=numpad.GUARD_S / 2)
        self.assertEqual(self.typer.taps, [])
        self.key(numpad.KEY, wait=numpad.GUARD_S)                       # past the guard, counted from the opening
        self.assertEqual(self.typer.taps, ['7'])

    def test_on_the_page_no_key_does_its_own_job(self):
        scene = self.state.view()['scene']
        self.open()
        for key in range(12):
            if key != numpad.BACK:
                self.key(key)
        self.ctl.shortcuts.press.assert_not_called()
        self.ctl.monitor.press.assert_not_called()
        self.ctl.screensaver.press.assert_not_called()
        self.assertEqual(self.state.view()['scene'], scene)             # 10 and 11 are theme keys on the main page
        self.assertEqual((self.ctl.warp.page, self.ctl.warp.choice), (False, None))    # 8 opens Time Warp there
        self.assertTrue(self.ctl.pad.page)

    def test_the_dials_do_their_own_jobs_on_the_page_and_type_nothing(self):
        self.open()
        self.state.controls({'brightness_percent': 50, 'fan_percent': 50})
        self.ctl.on_event(('rotate', 0, 3))
        self.ctl.on_event(('rotate', 1, -2))
        self.ctl.on_event(('enc', 0, True))
        view = self.state.view()
        self.assertEqual((view['brightness_percent'], view['fan_percent']), (100, 46))
        self.assertEqual(self.typer.taps, [])

    def test_the_journal_says_on_and_off_and_never_what_was_typed(self):
        self.open()
        for key in (6, 2, 8, 4, 10, 11, 5):                             # 1 9 3 5 0 . 6
            self.key(key)
        self.key(numpad.BACK)
        self.assertEqual(self.said, ['deck: number pad on', 'deck: number pad off'])

    def test_nothing_is_kept_anywhere_but_in_memory(self):
        before = str(self.state.snapshot())
        self.open()
        for key in (6, 2, 8):
            self.key(key)
        self.assertEqual(self.typer.taps, ['1', '9', '3'])
        self.assertEqual(str(self.state.snapshot()), before)            # not the page, not a digit
        self.assertEqual(set(self.ctl.pad.pressed), {8})                # only when the last key went down, for its squeeze
        self.ctl.pad_settled(self.now[0] + PRESS_S / 2)
        self.assertEqual(set(self.ctl.pad.pressed), {8})                # which still shows
        self.ctl.pad_settled(self.now[0] + PRESS_S * 1.5)
        self.assertEqual(dict(self.ctl.pad.pressed), {})                # and once it is over, not even that
        self.assertTrue(self.ctl.pad.page)
        self.key(numpad.BACK)
        self.assertEqual(dict(self.ctl.pad.pressed), {})
        fresh = controls(self.state)                                    # the app restarted
        self.assertFalse(fresh.pad.page)

    def test_without_a_typist_nothing_is_typed_and_nothing_breaks(self):
        ctl = Controls(State(None), Mock())                             # as a test or a tool makes one
        self.assertIsInstance(ctl.typer, numpad.NoTyper)
        self.assertFalse(ctl.typer.ready())
        # its launchers faked as controls() fakes them: were the page to stay shut,
        # key 4 would open a real terminal on the owner's desktop
        ctl.shortcuts, ctl.monitor, ctl.screensaver = Mock(), Mock(on=True), Mock(on=False)
        ctl.on_event(('key', numpad.KEY, True))
        self.now[0] += 1.0
        ctl.on_event(('key', 4, True))
        self.assertTrue(ctl.pad.page)
        self.assertEqual(ctl.shortcuts.press.call_count, 0)


class RemoteTests(unittest.TestCase):
    """A press from the case viewer's drawn deck can never type."""

    def setUp(self):
        self.now = [1000.0]
        for patcher in (patch.object(time, 'monotonic', lambda: self.now[0]), patch('builtins.print')):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.state = State(None)
        self.typer = Typed()
        self.ctl = controls(self.state, self.typer)

    def every_press(self):
        presses = [{'key': name} for name in sorted(deck_press.KEYS)]
        for dial in deck_press.DIALS:
            presses += [{'dial': dial, 'turn': turn} for turn in (-deck_press.TURN, -1, 1, deck_press.TURN)]
            presses.append({'dial': dial, 'press': True})
        return presses

    def test_no_press_has_a_name_for_the_pad_or_any_key_on_it(self):
        self.assertFalse([name for name in deck_press.KEYS if 'pad' in name or any(c.isdigit() for c in name)])
        for name in ('pad:open', 'pad:7', 'pad:back', 'number-pad:7', 'numpad:7', 'pad:.', '7', '.', 'key:0', 'type:7'):
            with self.assertRaises(ValueError):
                deck_press.check({'key': name})
        for body in ({'key': 0}, {'key': 'theme:ember', 'type': '7'}, {'type': '7'}, {'pad': '7'}, {'char': '7'}):
            with self.assertRaises(ValueError):
                deck_press.check(body)
        self.assertFalse([name for name, (page, key, _) in controlsmod.REMOTE_KEYS.items()
                          if page == 'number-pad' or (page == 'main' and key == numpad.KEY)])
        self.assertEqual(controlsmod.remote_names('number-pad'), (None,) * 12)
        self.assertIsNone(controlsmod.remote_names('main')[numpad.KEY])

    def test_every_press_there_is_types_nothing_page_open_or_closed(self):
        for open_first in (False, True):
            if open_first:
                self.ctl.on_event(('key', numpad.KEY, True))
                self.ctl.pad_shown = self.ctl.pad.since                 # drawn: a real press would type now
                self.now[0] += 1.0
            for press in self.every_press():
                self.now[0] += 1.0
                self.ctl.remote(deck_press.check(press))
                if self.ctl.warp.page:                                  # leave Time Warp's page for the next press
                    self.ctl.remote({'key': 'warp:back'})
            self.assertEqual(self.typer.taps, [], open_first)
        self.assertTrue(self.ctl.pad.page)                              # and none of them closed the page

    def test_the_time_warp_key_is_not_on_the_deck_while_the_pad_is(self):
        self.ctl.on_event(('key', numpad.KEY, True))
        self.ctl.remote({'key': 'warp:open'})
        self.assertFalse(self.ctl.warp.page)
        self.assertTrue(self.ctl.pad.page)
        self.now[0] += 1.0
        self.ctl.on_event(('key', numpad.BACK, True))
        self.ctl.remote({'key': 'warp:open'})
        self.assertTrue(self.ctl.warp.page)

    def test_a_theme_and_a_time_warp_choice_still_work_under_the_pad(self):
        self.state.controls({'scene': 'beads'})
        self.ctl.on_event(('key', numpad.KEY, True))
        self.ctl.remote({'key': 'theme:ember'})
        self.ctl.remote({'key': 'warp:red'})
        self.assertEqual(self.state.view()['scene'], 'ember')
        self.assertEqual(self.ctl.warp.choice, ('color', (255, 0, 0)))
        self.assertTrue(self.ctl.pad.page)
        self.assertEqual(self.typer.taps, [])

    def test_only_the_real_decks_own_key_handler_reaches_the_typist(self):
        """Read in the source, as the keyboard's page tests do: one call types,
        in _pad_key, which only on_event's key branch calls; remote() mentions
        neither, and sends on_event only a dial."""
        source = inspect.getsource(controlsmod)
        self.assertEqual(source.count('.typer.tap('), 1)
        self.assertIn('.typer.tap(', inspect.getsource(Controls._pad_key))
        self.assertEqual(source.count('self._pad_key('), 1)
        self.assertIn('self._pad_key(', inspect.getsource(Controls.on_event))
        remote = inspect.getsource(Controls.remote)
        self.assertNotIn('typer', remote.split('"""')[2])
        self.assertNotIn('_pad_key', remote)
        self.assertNotIn('_open_pad', remote)
        self.assertEqual(remote.count('self.on_event('), 1)
        self.assertIn("self.on_event(('enc', enc, True) if press.get('press') else ('rotate', enc, press['turn']), real=False)",
                      remote)

    def test_only_the_real_app_makes_a_typer(self):
        made = []
        for path in sorted((ROOT / 'ledlab').rglob('*.py')) + sorted((ROOT / 'tools').rglob('*.py')):
            text = path.read_text(encoding='utf-8')
            made += [path.name] * (text.count('numpad.Typer(') + text.count(' Typer('))
        self.assertEqual(made, ['app.py'])
        self.assertIn('numpad.Typer()', (ROOT / 'ledlab/app.py').read_text(encoding='utf-8'))

    def test_run_hands_the_typer_to_the_controls(self):
        """engine.run() with every device faked, timewarp.Link too (AGENTS.md)."""
        class Device:
            def __init__(self, name, opener=None):
                self.name, self.opening, self.reason, self.client, self.connections = name, None, None, None, 0

            def poll(self, now, wanted=True):
                return False

            def healthy(self):
                return False

            def close(self, restore):
                pass

        class Stop:
            def is_set(self):
                return True

            def wait(self, delay):
                return True

        made, real = [], engine.controlsmod.Controls

        def mocked(state, telemetry):
            ctl = real(state, telemetry)
            ctl.shortcuts, ctl.monitor, ctl.screensaver = Mock(), Mock(on=False), Mock(on=False)
            made.append(ctl)
            return ctl

        def run(*typer):
            with patch.object(engine, 'Peripheral', Device), patch.object(engine, 'Hub', lambda: Device('fans')), \
                    patch.object(engine.deck_icons, 'IconBank', lambda: 'bank'), patch.object(engine.timewarp, 'Link'), \
                    patch.object(engine.controlsmod, 'Controls', mocked), contextlib.redirect_stdout(io.StringIO()):
                engine.run(State(None), Telemetry(), Stop(), None, None, *typer)
            return made[-1].typer
        typer = Typed()
        self.assertIs(run(typer), typer)
        self.assertIsInstance(run(), numpad.NoTyper)


class TyperTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, 'pad.sock')
        self.door = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.addCleanup(self.door.close)
        self.door.bind(self.path)
        self.door.settimeout(1.0)
        self.devices = os.path.join(folder.name, 'devices')
        with open(self.devices, 'wb') as listed:                        # the kernel's list, with the typist's keyboard in it
            listed.write(b'I: Bus=0003 Vendor=1b1c\nN: Name="Some keyboard"\n\nI: Bus=0006\n' + numpad.KEYBOARD)
        self.typer = numpad.Typer(self.path, self.devices)
        self.addCleanup(lambda: self.typer.sock and self.typer.sock.close())

    def test_a_tap_is_one_small_message_the_key_and_the_time(self):
        before = numpad.clock()
        self.assertTrue(self.typer.tap('7'))
        message = self.door.recv(64)
        key, sent = numpad.MESSAGE.unpack(message)
        self.assertEqual((len(message), chr(key)), (9, '7'))
        self.assertTrue(before <= sent <= numpad.clock())               # the time since boot, sleep included
        self.assertTrue(self.typer.wake())
        self.assertEqual(self.door.recv(64)[0], numpad.WAKE)

    def test_only_the_eleven_characters_can_be_asked_for(self):
        self.door.settimeout(0.05)
        for char in ('a', '\n', '\r', ' ', '-', '+', '12', '', '?', '\x00', '٧'):
            self.assertFalse(self.typer.tap(char), repr(char))
        with self.assertRaises(socket.timeout):
            self.door.recv(64)
        self.assertNotIn(chr(numpad.WAKE), numpad.TYPED)

    def test_no_door_means_false_never_an_error_or_a_wait(self):
        gone = numpad.Typer(self.path + '.gone')
        self.assertFalse(gone.tap('7'))
        self.assertFalse(gone.wake())
        self.assertFalse(gone.ready())
        handed = [self.typer.tap('1') for _ in range(5000)]            # a door nobody reads: full, then lost
        self.assertFalse(self.typer.sock.getblocking())                 # never waited for
        self.assertTrue(handed[0])
        self.assertIn(False, handed)                                    # what did not fit was lost, not kept for later

    def test_ready_needs_the_typists_keyboard_too(self):
        self.assertTrue(self.typer.ready(10.0))
        with open(self.devices, 'wb') as listed:                        # the door is there, the typist is not up
            listed.write(b'N: Name="Some keyboard"\n')
        self.assertFalse(self.typer.ready(20.0))
        self.assertFalse(numpad.Typer(self.path, self.devices + '.gone').ready(20.0))

    def test_ready_is_a_door_this_user_may_write_to_looked_at_once_a_second(self):
        self.assertTrue(self.typer.ready(10.0))
        os.unlink(self.path)
        self.assertTrue(self.typer.ready(10.0 + numpad.READY_EVERY_S / 2))      # not looked at again yet
        self.assertFalse(self.typer.ready(10.0 + numpad.READY_EVERY_S))
        with open(self.path, 'w'):
            pass
        self.assertFalse(self.typer.ready(20.0))                        # a file there is not the door


class TypistTests(unittest.TestCase):
    """deploy/numpad/rgb_numpad.py, run against a pipe instead of the kernel's door."""

    @classmethod
    def setUpClass(cls):
        cls.t = typist()

    def test_it_knows_the_eleven_keys_and_the_apps_message(self):
        t = self.t
        # linux/input-event-codes.h: KEY_1 = 2 ... KEY_9 = 10, KEY_0 = 11, KEY_DOT = 52
        self.assertEqual({chr(k): code for k, code in t.CODES.items()},
                         {'1': 2, '2': 3, '3': 4, '4': 5, '5': 6, '6': 7, '7': 8, '8': 9, '9': 10, '0': 11, '.': 52})
        self.assertEqual({chr(k) for k in t.CODES}, set(numpad.TYPED))
        self.assertEqual((t.MESSAGE.format, t.MESSAGE.size, t.WAKE), (numpad.MESSAGE.format, 9, numpad.WAKE))
        self.assertNotIn(t.WAKE, t.CODES)
        self.assertEqual(numpad.SOCKET, '/run/rgb-numpad.sock')
        self.assertEqual(numpad.KEYBOARD, b'N: Name="' + t.NAME + b'"\n')
        self.assertLess(abs(t.boottime() - numpad.clock()), 10 ** 9)   # one clock, the app's and the typist's

    def test_the_keyboard_it_makes_has_those_keys_and_no_others(self):
        t, calls = self.t, []
        with patch.object(t.fcntl, 'ioctl', lambda fd, request, arg=0: calls.append((fd, request, arg))):
            t.make(7)
        self.assertEqual(calls[0], (7, t.UI_SET_EVBIT, t.EV_KEY))
        self.assertEqual([arg for _, request, arg in calls if request == t.UI_SET_EVBIT], [t.EV_KEY])   # keys only
        self.assertEqual(sorted(arg for _, request, arg in calls if request == t.UI_SET_KEYBIT),
                         [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 52])
        self.assertEqual([request for _, request, _ in calls[-2:]], [t.UI_DEV_SETUP, t.UI_DEV_CREATE])
        self.assertEqual(len(calls), 1 + 11 + 2)
        setup = calls[-2][2]
        self.assertEqual(len(setup), 92)                                # struct uinput_setup
        self.assertEqual(setup[8:8 + len(t.NAME)], t.NAME)
        # the ioctl numbers, from linux/uinput.h: _IOW('U', 100, int), _IOW('U', 101, int),
        # _IOW('U', 3, struct uinput_setup), _IO('U', 1)
        self.assertEqual((t.UI_SET_EVBIT, t.UI_SET_KEYBIT, t.UI_DEV_SETUP, t.UI_DEV_CREATE),
                         (0x40045564, 0x40045565, 0x405C5503, 0x5501))

    def test_a_message_is_a_key_only_when_it_is_whole_fresh_and_one_of_the_eleven(self):
        t, now = self.t, 10 ** 12
        fresh = lambda key, age=0: t.MESSAGE.pack(key, now - age)
        self.assertEqual(t.key_of(fresh(ord('7')), now), 8)
        self.assertEqual(t.key_of(fresh(ord('7'), t.FRESH_NS), now), 8)
        self.assertIsNone(t.key_of(fresh(ord('7'), t.FRESH_NS + 1), now))          # stale: typed now or never
        self.assertIsNone(t.key_of(fresh(ord('7'), -1), now))                      # from the future
        self.assertIsNone(t.key_of(fresh(t.WAKE), now))
        for size in (0, 1, 8, 10, 64):
            self.assertIsNone(t.key_of((fresh(ord('7')) * 8)[:size], now), size)
        typed = [key for key in range(256) if t.key_of(fresh(key), now) is not None]
        self.assertEqual(bytes(typed).decode(), '.0123456789')                     # not Enter, not a letter, nothing else

    def events(self, raw):
        t = self.t
        return [t.EVENT.unpack(raw[i:i + t.EVENT.size])[2:] for i in range(0, len(raw), t.EVENT.size)]

    def test_it_types_each_asked_key_down_and_up_and_nothing_else(self):
        t, clock = self.t, [10 ** 12]
        read, write = os.pipe()
        self.addCleanup(os.close, read)
        self.addCleanup(os.close, write)
        fresh = lambda key: t.MESSAGE.pack(key, clock[0])
        messages = [fresh(ord('4')), b'junk', fresh(t.WAKE), fresh(ord('a')), fresh(10), fresh(ord('.')),
                    t.MESSAGE.pack(ord('9'), clock[0] - t.FRESH_NS - 1)]

        class Door:
            def recv(self, size):
                if not messages:
                    raise OSError('closed')
                return messages.pop(0)
        said = io.StringIO()
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said), self.assertRaises(OSError):
            t.serve(Door(), write, clock=lambda: clock[0], sleep=lambda s: None)
        os.set_blocking(read, False)
        down, up, sync = (t.EV_KEY, 5, 1), (t.EV_KEY, 5, 0), (t.EV_SYN, 0, 0)
        self.assertEqual(self.events(os.read(read, 4096)),
                         [down, sync, up, sync, (t.EV_KEY, 52, 1), sync, (t.EV_KEY, 52, 0), sync])
        self.assertEqual(said.getvalue(), '')                           # and says nothing of it

    def test_a_key_is_let_go_even_when_the_wait_fails(self):
        t = self.t
        read, write = os.pipe()
        self.addCleanup(os.close, read)
        self.addCleanup(os.close, write)

        def fail(seconds):
            raise RuntimeError('woken')
        with self.assertRaises(RuntimeError):
            t.tap(write, 8, sleep=fail)
        self.assertEqual(self.events(os.read(read, 4096)),
                         [(t.EV_KEY, 8, 1), (t.EV_SYN, 0, 0), (t.EV_KEY, 8, 0), (t.EV_SYN, 0, 0)])

    def test_leaving_empties_the_door_so_nothing_starts_it_again(self):
        t = self.t
        left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.addCleanup(left.close)
        self.addCleanup(right.close)
        for message in (b'x' * 9, b'', b'y' * 9):                       # an empty one in the middle too
            left.send(message)
        t.drain(right)
        with self.assertRaises(BlockingIOError):
            right.recv(64)

    def test_more_than_the_rate_is_dropped_not_typed_later(self):
        t, now = self.t, 10 ** 12
        limit = t.Limit(now)
        self.assertEqual([limit.take(now) for _ in range(t.BURST + 3)], [True] * t.BURST + [False] * 3)
        self.assertTrue(limit.take(now + int(1e9 / t.RATE) + 1))        # one more a 25th of a second later
        self.assertFalse(limit.take(now + int(1e9 / t.RATE) + 1))

    def test_it_takes_its_two_doors_from_systemd_by_name_and_opens_nothing(self):
        t = self.t
        left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.addCleanup(right.close)
        for names, fd in (('rgb-numpad.socket:uinput', 3), ('uinput:rgb-numpad.socket', 4)):
            env = {'LISTEN_PID': str(os.getpid()), 'LISTEN_FDS': '2', 'LISTEN_FDNAMES': names}
            with patch.dict(os.environ, env), patch.object(t.socket, 'socket') as made:
                _, device = t.handed()
            made.assert_called_once_with(fileno=fd)
            self.assertEqual(device, 7 - fd)
        for env in ({}, {'LISTEN_PID': '1', 'LISTEN_FDS': '2', 'LISTEN_FDNAMES': 'a:uinput'},
                    {'LISTEN_PID': str(os.getpid()), 'LISTEN_FDS': '1', 'LISTEN_FDNAMES': 'uinput'},
                    {'LISTEN_PID': str(os.getpid()), 'LISTEN_FDS': '2', 'LISTEN_FDNAMES': 'a:b'}):
            with patch.dict(os.environ, env, clear=True), self.assertRaises(SystemExit):
                t.handed()
        left.close()
        source = (ROOT / 'deploy/numpad/rgb_numpad.py').read_text(encoding='utf-8')
        self.assertNotIn('open(', source.replace('os.open(', 'open('))  # it opens no file or device itself
        self.assertNotIn('/dev/', source.split('"""')[2])
        self.assertNotIn('ledlab', source.split('"""')[2])              # and leans on nothing in the checkout

    def test_the_service_is_handed_one_device_and_nothing_else(self):
        service = (ROOT / 'deploy/numpad/rgb-numpad.service').read_text(encoding='utf-8').splitlines()
        door = (ROOT / 'deploy/numpad/rgb-numpad.socket').read_text(encoding='utf-8').splitlines()
        for line in ('OpenFile=/dev/uinput:uinput', 'DynamicUser=yes', 'NoNewPrivileges=yes', 'CapabilityBoundingSet=',
                     'DevicePolicy=closed', 'DeviceAllow=/dev/uinput rw', 'PrivateNetwork=yes', 'ProtectSystem=strict',
                     'ProtectHome=yes', 'ExecStart=/usr/bin/python3 -I /usr/local/lib/rgb-numpad/rgb_numpad.py'):
            self.assertIn(line, service)
        self.assertEqual([line for line in service if line.startswith('DeviceAllow=')], ['DeviceAllow=/dev/uinput rw'])
        self.assertFalse([line for line in service if line.startswith(('SupplementaryGroups', 'Group=', 'User='))])
        for line in ('ListenDatagram=/run/rgb-numpad.sock', 'SocketUser=@USER@', 'SocketMode=0600'):
            self.assertIn(line, door)
        installer = (ROOT / 'deploy/install-numpad.sh').read_text(encoding='utf-8')
        self.assertIn('install -o root -g root -m 0644 "$RGB_SETUP_DIR/rgb_numpad.py" "$RGB_LIB/rgb_numpad.py"', installer)
        self.assertIn('install -o root -g root -m 0644 /dev/stdin "$RGB_UNITS/rgb-numpad.socket"', installer)
        self.assertNotIn('> "$RGB_UNITS', installer)                    # never a redirect: it would write through a link


class FakePictures:
    """pad_keys stood in for: each (family, label) a key-sized picture in a
    colour of its own, so a picture can be traced back to its call."""
    STYLES, DEFAULT = pad_keys.STYLES, pad_keys.DEFAULT
    style = staticmethod(pad_keys.style)

    def __init__(self):
        self.by_call, self.by_colour = {}, {}

    def picture(self, scene, label):
        call = (pad_keys.style(scene), label)
        colour = self.by_call.get(call)
        if colour is None:
            colour = self.by_call[call] = (60 + len(self.by_call), 90, 200)
            self.by_colour[colour] = call
        return Image.new('RGB', (160, 160), colour)

    def warm(self):
        pass

    def tag(self, img):
        """What _jpeg makes of a picture here: (its call, squeezed?, asleep?)."""
        colour = img.getpixel((80, 80))
        return self.by_colour.get(colour), img.getpixel((0, 0)) == (0, 0, 0), colour not in self.by_colour


class FakeDeck:
    """deck.Deck as engine.Deck uses it (tests/test_warp_page.py has the same one)."""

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

    def __getattr__(self, name):                # ping, brightness, firmware, close, ...
        return Mock()


class DeckPadTests(unittest.TestCase):
    KEYS = [(40, 80, 120)] * 12
    SIGNS = {0: '7', 1: '8', 2: '9', 3: '4', 4: '5', 5: '6', 6: '1', 7: '2', 8: '3', 9: 'back', 10: '0', 11: '.'}

    def setUp(self):
        self.now = [5000.0]
        self.art = FakePictures()
        for patcher in (patch.object(time, 'monotonic', lambda: self.now[0]),
                        patch.object(numpad, 'pad_keys', self.art),
                        patch.object(warp_page, '_jpeg', self.art.tag),
                        patch('builtins.print')):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.state = State(None)
        self.state.controls({'scene': 'ember'})
        self.typer = Typed()
        self.ctl = controls(self.state, self.typer)
        bank = IconBank(start=False)
        names = key_icons.THEMES + key_icons.NAMES + key_icons.SCREENS + (key_icons.MONITOR,)
        bank.frames = {name: [zlib.compress(Image.new('RGB', (160, 160), (9, 9, 9)).tobytes())] * 40 for name in names}
        bank.ready.set()
        self.fake = FakeDeck()
        self.view = deck_view.DeckView()
        with patch.object(engine.deckmod, 'Deck', return_value=self.fake):
            self.deck = engine.Deck(self.ctl, bank, None, self.view)
        self.addCleanup(self.deck.close, restore=False)
        self.first = self.send()
        self.now[0] += 1.0
        self.send()

    def send(self, wait=0.0, k=1.0):
        self.now[0] += wait
        self.fake.calls.clear()
        view = self.state.view()
        self.deck.send((self.KEYS, k, view, view['scene'], 0.5 / HZ))
        return [call for call in self.fake.calls if call[0] != 'heal']

    def press(self, *keys):
        for key in keys:
            self.ctl.on_event(('key', key, True))
            self.ctl.on_event(('key', key, False))

    @staticmethod
    def pictures(calls):
        return {k: jpeg for kind, k, jpeg in calls if kind == 'picture'}

    def settle(self):
        passes = []
        for _ in range(20):
            sent = self.pictures(self.send())
            if not sent:
                return passes
            passes.append(sent)
        self.fail(f'still sending after 20 passes: {passes[-3:]}')

    def stand(self):
        """Passes until the look has stood, then the case viewer's answer."""
        for _ in range(6):
            self.send()
        self.now[0] += deck_view.STAND_S
        for _ in range(6):
            self.send()
        return self.view.answer()

    def test_a_deck_that_opens_wakes_the_typist_and_types_nothing_yet(self):
        self.assertEqual((self.typer.wakes, self.typer.taps), (1, []))
        self.assertIsNone(self.ctl.pad_shown)

    def test_the_keys_type_only_once_all_twelve_are_on_the_deck(self):
        self.press(numpad.KEY)
        self.now[0] += 1.0
        self.press(4)                                                   # not one pass yet: the main page shows
        self.send()
        self.press(4)                                                   # three keys in: still rolling
        self.assertEqual(self.typer.taps, [])
        self.settle()
        self.press(4)
        self.assertEqual(self.typer.taps, ['5'])
        self.deck.close(restore=False)                                  # the deck dropped: no page shows
        self.press(4)
        self.assertEqual(self.typer.taps, ['5'])
        self.assertIsNone(self.ctl.pad_shown)

    def test_the_main_page_shows_the_pads_key_top_left_in_the_themes_family(self):
        self.assertEqual(self.pictures(self.first)[numpad.KEY], (('ember', 'door'), False, False))
        self.state.controls({'scene': 'firefly'})
        self.assertEqual(self.pictures(self.send(wait=2.0))[numpad.KEY][0], ('firefly', 'door'))
        self.state.controls({'scene': 'lavalamp'})                      # a scene with no family of its own
        self.assertEqual(self.pictures(self.send(wait=2.0))[numpad.KEY][0], ('beads', 'door'))

    def test_opening_rolls_the_page_in_and_ends_with_a_number_pad(self):
        self.press(numpad.KEY)
        passes = self.settle()
        self.assertEqual([sorted(sent) for sent in passes], [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11]])
        shown = {k: picture for sent in passes for k, picture in sent.items()}
        self.assertEqual({k: call for k, (call, _, _) in shown.items()},
                         {k: ('ember', sign) for k, sign in self.SIGNS.items()})
        self.assertFalse(any(squeezed or asleep for _, squeezed, asleep in shown.values()))
        self.assertEqual(self.send(wait=1.0), [])                       # no fills under the page, nothing unchanged

    def test_a_press_squeezes_its_key_on_the_real_deck_and_is_typed(self):
        self.press(numpad.KEY)
        self.settle()
        self.now[0] += 1.0
        self.press(4)
        squeezed = self.pictures(self.send(wait=PRESS_S / 2))
        self.assertEqual(squeezed, {4: (('ember', '5'), True, False)})
        self.assertEqual(self.pictures(self.send(wait=PRESS_S)), {4: (('ember', '5'), False, False)})
        self.assertEqual(self.typer.taps, ['5'])

    def test_a_press_is_let_go_once_its_squeeze_is_over_not_at_the_next_key(self):
        self.press(numpad.KEY)
        self.settle()
        self.now[0] += 1.0
        self.press(4)
        self.send(wait=PRESS_S / 2)
        self.assertEqual(set(self.ctl.pad.pressed), {4})                # its squeeze shows
        self.send(wait=PRESS_S)
        self.assertEqual(dict(self.ctl.pad.pressed), {})                # over: the deck's next pass let it go
        self.assertTrue(self.ctl.pad.page)
        self.assertEqual(self.typer.taps, ['5'])

    def test_the_pages_pictures_keep_no_order_of_the_keys_pressed(self):
        self.press(numpad.KEY)
        self.settle()
        kept = self.deck.pad_keys
        before = (list(kept.drawn), list(kept.cache))
        for key in (8, 2, 6, 4, 10, 0):                                 # 3 9 1 5 0 7, each squeezed and let go
            self.now[0] += 1.0
            self.press(key)
            self.send(wait=PRESS_S / 2)
            self.send(wait=PRESS_S)
        self.assertEqual(len(self.typer.taps), 6)
        self.assertEqual((list(kept.drawn), list(kept.cache)), before)

    def test_the_main_pages_keys_wake_only_once_the_deck_has_rolled_the_main_page_in(self):
        self.press(numpad.KEY)
        self.settle()
        self.now[0] += 1.0
        self.press(numpad.BACK)
        self.assertFalse(self.ctl.main_shown)
        self.send()                                                     # three keys of the main page in
        self.assertFalse(self.ctl.main_shown)
        self.settle()
        self.assertTrue(self.ctl.main_shown)

    def test_a_deck_that_closes_lets_a_press_go_at_once(self):
        self.press(numpad.KEY)
        self.settle()
        self.now[0] += 1.0
        self.press(4)
        self.assertEqual(set(self.ctl.pad.pressed), {4})
        self.deck.close(restore=False)                                  # no pass of it will let the press go
        self.assertEqual(dict(self.ctl.pad.pressed), {})
        self.assertTrue(self.ctl.pad.page)

    def test_no_picture_of_the_page_is_dropped_and_made_again_at_the_end(self):
        """With the typist away under all three themes the page has 69 pictures, more than the 64 _Keys
        keeps: none may be dropped and made again at the end by a squeeze, which would make the order
        the keys pressed."""
        keys = numpad.PageKeys()
        tags = [('pad', family, label, awake) for family in pad_keys.STYLES for awake in (True, False)
                for label in [numpad.CHARS[k] for k in sorted(numpad.CHARS)] + ['back'] if awake or label != 'back']
        self.assertEqual(len(tags), 69)
        for tag in tags:
            keys._kept(tag)
        before = list(keys.drawn)
        for label in '57':                                              # squeezes of 5 then 7, asleep under ember
            keys._kept(('pad', 'ember', label, False))
        self.assertEqual(list(keys.drawn), before)
        self.assertEqual(len(keys.drawn), 69)

    def test_the_case_viewer_sees_the_page_and_never_a_press_on_it(self):
        self.press(numpad.KEY)
        before = self.stand()
        self.assertEqual((before['present'], before['page']), (True, 'number-pad'))
        self.assertEqual(before['names'], [None] * 12)                  # nothing there can be pressed from the page
        self.assertTrue(all(before['keys']))                            # the twelve pictures, as stills
        summary = self.view.summary()
        for key in (6, 2, 8, 4, 10, 11, 5, 5, 5):                       # typing, squeezes and all
            self.now[0] += 0.3
            self.press(key)
            for wait in (0.0, PRESS_S / 2, PRESS_S, deck_view.STAND_S):
                self.send(wait=wait)
                self.assertIs(self.view.answer(), before)               # not a new answer, not even an equal one
        self.assertEqual(self.view.summary(), summary)
        self.assertEqual(len(self.typer.taps), 9)

    def test_without_the_typist_the_typing_keys_sleep_and_back_stays_awake(self):
        self.typer.is_ready = False
        self.press(numpad.KEY)
        shown = {k: picture for sent in self.settle() for k, picture in sent.items()}
        self.assertEqual({k for k, (_, _, asleep) in shown.items() if not asleep}, {numpad.BACK})
        self.typer.is_ready = True                                      # installed: they wake, three a pass
        passes = [self.pictures(self.send(wait=1.0))] + self.settle()
        self.assertEqual([len(sent) for sent in passes], [3, 3, 3, 2])
        woken = {k: picture for sent in passes for k, picture in sent.items()}
        self.assertEqual(sorted(woken), [k for k in range(12) if k != numpad.BACK])
        self.assertFalse(any(asleep for _, _, asleep in woken.values()))

    def test_the_page_follows_the_theme_and_shows_while_the_keys_are_overridden(self):
        self.state.lighting({'deck-keys': {'mode': 'solid', 'color': [9, 9, 9], 'brightness_percent': 100}})
        self.send(wait=1.0)
        self.press(numpad.KEY)
        shown = {k: picture for sent in self.settle() for k, picture in sent.items()}
        self.assertEqual({k: call for k, (call, _, _) in shown.items()},
                         {k: ('ember', sign) for k, sign in self.SIGNS.items()})
        self.state.controls({'scene': 'beads'})
        first = self.pictures(self.send(wait=1.0))
        self.assertEqual(len(first), 3)                                 # never a whole page in one pass
        changed = {k: picture for sent in [first] + self.settle() for k, picture in sent.items()}
        self.assertEqual({k: call for k, (call, _, _) in changed.items()},
                         {k: ('beads', sign) for k, sign in self.SIGNS.items()})

    def test_back_rolls_the_main_page_in_again(self):
        self.press(numpad.KEY)
        self.settle()
        self.now[0] += 1.0
        self.press(numpad.BACK)
        first = self.send()
        self.assertEqual(sorted(k for kind, k, _ in first if kind == 'color'), [1, 2])
        passes = [self.pictures(first)] + self.settle()
        self.assertEqual([sorted(sent) for sent in passes], [[0, 3, 4], [5, 6, 7], [8, 9, 10], [11]])
        self.assertEqual(passes[0][0][0], ('ember', 'door'))
        self.assertEqual(self.stand()['page'], 'main')


class RealPicturesTests(unittest.TestCase):
    def test_every_family_draws_every_sign_key_sized(self):
        for family in pad_keys.STYLES:
            for label in pad_keys.LABELS:
                with self.subTest(family=family, label=label):
                    img = pad_keys.picture(family, label)
                    self.assertEqual((img.size, img.mode), ((160, 160), 'RGB'))
        self.assertEqual(pad_keys._failed, set())                       # none fell back to the plain stand-in

    def test_a_picture_is_the_same_each_time_and_a_copy(self):
        for family in pad_keys.STYLES:
            first, again = pad_keys.picture(family, '7'), pad_keys.picture(family, '7')
            self.assertIsNot(first, again)
            self.assertEqual(first.tobytes(), again.tobytes())
            self.assertNotEqual(first.tobytes(), pad_keys.picture(family, '8').tobytes())

    def test_a_family_that_fails_leaves_a_pad_that_can_be_read(self):
        for warming in pad_keys._warming:                               # a warm-up still drawing would draw under the patches
            warming.join()
        with patch.dict(pad_keys._kept, clear=True), patch.object(pad_keys, '_failed', set()), \
                patch('traceback.print_exc') as told, \
                patch.object(pad_keys.importlib, 'import_module', side_effect=RuntimeError('boom')):
            seven, eight = pad_keys.picture('ember', '7'), pad_keys.picture('ember', '8')
            for label in pad_keys.LABELS:
                self.assertEqual(pad_keys.picture('ember', label).size, (160, 160))
        self.assertEqual(told.call_count, 1)                            # told once, not once a key
        self.assertNotEqual(seven.tobytes(), eight.tobytes())
        self.assertGreater(max(seven.getdata(), key=sum)[0], 200)       # a bright sign on a dark key
        with self.assertRaises(KeyError):
            pad_keys.picture('ember', 'enter')

    def test_a_scene_without_a_family_gets_beads(self):
        self.assertEqual([pad_keys.style(scene) for scene in ('ember', 'beads', 'firefly', 'timewarp', None)],
                         ['ember', 'beads', 'firefly', 'beads', 'beads'])

    def test_every_family_draws_its_digits_the_same_size(self):
        """One size for the number pad's keys across all three themes: a theme flip
        keeps the 123 key and the page's digits the size they were, whatever each
        family draws them in."""
        def box(img):
            return img.point(lambda v: 255 if v > 127 else 0).getbbox()
        for family in pad_keys.STYLES:
            art = importlib.import_module(f'ledlab.pad_keys.{family}')
            with self.subTest(family=family):
                for label in '147':                                     # flat-topped, standing on the line
                    _, top, _, bottom = box(art.sign(label))
                    self.assertAlmostEqual(bottom - top, pad_keys.DIGIT_H, delta=2.5, msg=label)
                left, top, right, bottom = box(art.sign('door'))
                self.assertGreaterEqual(bottom - top, pad_keys.DOOR_H)          # the 2 and 3 stand a little over
                self.assertLessEqual(bottom - top, pad_keys.DOOR_H * 1.06)
                self.assertGreaterEqual(right - left, pad_keys.DOOR_W[0])
                self.assertLessEqual(right - left, pad_keys.DOOR_W[1])
                self.assertAlmostEqual((top + bottom) / 2, pad_keys.DOOR_Y, delta=1.5)
                self.assertAlmostEqual((left + right) / 2, pad_keys.SIZE / 2, delta=1.5)


if __name__ == '__main__':
    unittest.main()
