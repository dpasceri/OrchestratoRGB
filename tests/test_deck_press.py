"""Presses on the case viewer's drawn deck (orchestratorgb/devices/deck/deck_press.py,
Controls.remote, engine.Deck, POST /v1/deck/press): the contract's body rules,
every allowed name doing what the same key does on the real deck (a real
Controls whose shortcuts, monitor and screen saver are mocks, asserted never
called, docs/DECK.md), everything else refused, the answers, the access rules, the
rate limit, and nothing about a press in anything the app shows. engine.run()
runs with timewarp.Link faked (AGENTS.md)."""
import contextlib
import http.client
import io
import json
import threading
import time
import unittest
from unittest.mock import Mock, patch

from orchestratorgb.devices.deck import deck_press, theme_menu, warp_menu
from orchestratorgb.engine import engine
from orchestratorgb.engine.api import AppAPI, Server
from orchestratorgb.devices.deck.controls import REMOTE_KEYS, Controls, remote_names
from orchestratorgb.devices.deck.deck_icons import IconBank
from orchestratorgb.engine.state import State
from orchestratorgb.engine.telemetry import Telemetry

COLOURS = {name: key for key, (name, _) in warp_menu.COLORS.items()}
ALLOWED = sorted(deck_press.KEYS)


def controls(state):
    ctl = Controls(state, Telemetry())
    ctl.shortcuts = Mock()                  # keys 3, 4 and 5 would open real apps,
    ctl.monitor = Mock(on=True)             # key 6 would black out the monitor,
    ctl.screensaver = Mock(on=False)        # key 7 would start the screen saver
    return ctl


def untouched(test, ctl):
    test.assertEqual(ctl.shortcuts.mock_calls, [])
    test.assertEqual([c for c in ctl.monitor.mock_calls if c[0] in ('press', 'sleep')], [])
    test.assertEqual([c for c in ctl.screensaver.mock_calls if c[0] == 'press'], [])


def look(ctl):
    """What a press may change: the scene, the dials' settings, the Time Warp value but its press times,
    and the theme page: whether it is open, on which sheet and since when."""
    w, s, p = ctl.warp, ctl.state.snapshot(), ctl.picker
    return (s['scene'], s['brightness_percent'], s['fan_percent'], w.page, w.choice, w.takes, w.turn, w.clicks, w.since, w.start,
            p.page, p.sheet, p.since)


class RulesTests(unittest.TestCase):
    def test_exactly_the_contracts_names_and_shapes_pass(self):
        self.assertEqual(deck_press.KEYS, {'theme:ember', 'theme:beads', 'theme:firefly', 'themes:open', 'themes:back',
                                           'themes:prev', 'themes:next', 'warp:open', 'warp:back', 'warp:off',
                                           'warp:theme', 'warp:red', 'warp:orange', 'warp:yellow', 'warp:green', 'warp:cyan',
                                           'warp:blue', 'warp:purple', 'warp:pink', 'warp:white'})
        for name in ALLOWED:
            self.assertEqual(deck_press.parse(json.dumps({'key': name}).encode()), {'key': name})
        for dial in ('left', 'right'):
            for turn in [n for n in range(-10, 11) if n]:
                self.assertEqual(deck_press.parse(json.dumps({'dial': dial, 'turn': turn}).encode()), {'dial': dial, 'turn': turn})
            self.assertEqual(deck_press.parse(json.dumps({'dial': dial, 'press': True}).encode()), {'dial': dial, 'press': True})
        self.assertEqual(deck_press.parse(b' { "press" : true , "dial" : "left" } '), {'dial': 'left', 'press': True})

    def test_everything_else_is_refused(self):
        bodies = [
            # key numbers, raw events, the app keys by any spelling, the monitor and screen saver keys
            {'key': 9}, {'key': '9'}, {'key': 'key:9'}, {'key': ['key', 9, True]}, {'key': 'claude'}, {'key': 'theme:claude'},
            {'key': 'app:claude'}, {'key': 'shortcut:terminal'}, {'key': 'warp:chatgpt'}, {'key': 'Claude'}, {'key': 'terminal'},
            {'key': 'chatgpt'}, {'key': 'monitor'}, {'key': 'monitor:sleep'}, {'key': 'wallpaper'}, {'key': 'screen'},
            {'key': 'screensaver'}, {'key': 'saver:on'},
            # scenes beyond the three, unknown names, spellings that are not the name
            {'key': 'theme:lavalamp'}, {'key': 'theme:timewarp'}, {'key': 'theme:Ember'}, {'key': 'theme:ember '},
            {'key': 'THEME:EMBER'}, {'key': 'warp:magenta'}, {'key': 'warp:'}, {'key': ''}, {'key': None},
            # no third dial, wrong shapes and types, extra fields
            {'dial': 'middle', 'turn': 1}, {'dial': 'both', 'press': True}, {'dial': 'Left', 'turn': 1}, {'dial': 'RIGHT', 'turn': 1},
            {'dial': 0, 'turn': 1}, {'dial': 1, 'press': True}, {'dial': ['left'], 'turn': 1}, {'dial': 'right', 'turn': 11},
            {'dial': 'left', 'turn': 0}, {'dial': 'left', 'turn': 11}, {'dial': 'left', 'turn': -11}, {'dial': 'left', 'turn': 2.0},
            {'dial': 'left', 'turn': 1.5}, {'dial': 'left', 'turn': True}, {'dial': 'left', 'turn': '1'}, {'dial': 'left', 'press': 1},
            {'dial': 'left', 'press': False}, {'dial': 'left', 'press': 'true'}, {'dial': 'left'}, {'dial': 'left', 'turn': 1, 'press': True},
            {'key': 'theme:ember', 'dial': 'left'}, {'key': 'theme:ember', 'extra': 1}, {'key': 'theme:ember', 'by': 'remote'},
            {}, [], ['theme:ember'], 'theme:ember', 9, None, True]
        for body in bodies:
            with self.subTest(body=body), self.assertRaises(ValueError):
                deck_press.parse(json.dumps(body).encode())
        raws = [b'{"key":"theme:ember","key":"warp:red"}', b'{"key":"theme:ember","key":"theme:ember"}',       # a name twice
                b'{"dial":"left","turn":NaN}', b'{"dial":"left","turn":Infinity}', b'{"dial":"left","turn":1e1}',
                b'\xef\xbb\xbf{"key":"theme:ember"}', b'{"key":"theme:\xc3"}', '{"key":"theme:ember"}'.encode('utf-16'),
                b'{"key":"theme:ember"', b'', b'{"key":"warp:red"}' + b' ' * 300, b'{"key":"theme:ember"}\x00']
        for raw in raws:
            with self.subTest(raw=raw[:50]), self.assertRaises(ValueError):
                deck_press.parse(raw)
        self.assertEqual(len(b'{"key":"warp:red"}' + b' ' * 238), 256)
        self.assertEqual(deck_press.parse(b'{"key":"warp:red"}' + b' ' * 238), {'key': 'warp:red'})        # 256 bytes is fine
        with self.assertRaises(ValueError):
            deck_press.parse(b'{"key":"warp:red"}' + b' ' * 239)

    def test_the_names_and_what_they_do_are_one_table(self):
        self.assertEqual(set(REMOTE_KEYS), deck_press.KEYS, 'A name added in one place is added in the other')
        self.assertEqual(deck_press.THEMES, theme_menu.NAMES)
        main, page, themes = remote_names('main'), remote_names('time-warp'), remote_names('themes')
        self.assertEqual(main, (None,) * 6 + ('themes:open', None, 'warp:open') + (None,) * 3)
        self.assertEqual(page[warp_menu.BACK], 'warp:back')
        self.assertEqual((page[warp_menu.OFF], page[warp_menu.THEME]), ('warp:off', 'warp:theme'))
        self.assertEqual({page[key] for key in warp_menu.COLORS}, {f'warp:{name}' for name in COLOURS})
        # the theme page: Back, each theme where its sheet puts it, and an arrow only where it leads somewhere
        self.assertEqual(themes[theme_menu.BACK], 'themes:back')
        self.assertEqual({themes[key] for key in theme_menu.on(0)}, {f'theme:{name}' for name in theme_menu.NAMES[:9]})
        many = theme_menu.THEMES * 7                                    # 21 on the list: three sheets
        ends = [(remote_names('themes', sheet, many)[theme_menu.PREV], remote_names('themes', sheet, many)[theme_menu.NEXT])
                for sheet in range(3)]
        self.assertEqual(ends, [(None, 'themes:next'), ('themes:prev', 'themes:next'), ('themes:prev', None)])
        self.assertEqual(set(filter(None, main + page + themes)) | {'themes:prev', 'themes:next'}, deck_press.KEYS)
        unknown = remote_names('themes', 0, (('stranger', (1, 2, 3)),))
        self.assertEqual(unknown, (None, 'themes:back') + (None,) * 10, 'A theme no press may name has no name')
        for key in (3, 4, 5, 2, 7):                                     # the app keys, the monitor, the screen saver
            self.assertIsNone(main[key])
        self.assertEqual(remote_names('settings'), (None,) * 12)


class RemoteTests(unittest.TestCase):
    """A remote press and the same press on the real deck, on twins."""

    def setUp(self):
        self.clock = [100.0]
        for patcher in (patch.object(time, 'monotonic', lambda: self.clock[0]), patch('builtins.print')):
            self.said = patcher.start()
            self.addCleanup(patcher.stop)
        self.remote, self.real = controls(State(None)), controls(State(None))
        for ctl in (self.remote, self.real):
            ctl.state.controls({'scene': 'beads', 'brightness_percent': 60})

    def tearDown(self):
        untouched(self, self.remote)

    def both(self, press, *events):
        self.remote.remote(press)
        for event in events:
            self.real.on_event(event)
        self.assertEqual(look(self.remote), look(self.real), press)

    def open_both(self):
        self.both({'key': 'warp:open'}, ('key', warp_menu.KEY, True))

    def test_the_theme_page_is_its_keys(self):
        self.both({'key': 'themes:open'}, ('key', theme_menu.KEY, True))
        self.assertTrue(self.remote.picker.page)
        self.both({'key': 'themes:open'})                               # open already: nothing more
        where = {name: key for key, (name, _) in theme_menu.on(0).items()}
        for name in ('ember', 'firefly', 'beads'):
            self.clock[0] += 1
            self.both({'key': f'theme:{name}'}, ('key', where[name], True))
            self.assertEqual(self.remote.picker.pressed, self.real.picker.pressed)   # its squeeze on the deck, as a real press
        self.assertEqual(self.remote.pressed, self.real.pressed)        # and the theme key's own, as it opened the page
        self.both({'key': 'themes:prev'}, ('key', theme_menu.PREV, True))            # one sheet: no arrow leads anywhere
        self.both({'key': 'themes:next'}, ('key', theme_menu.NEXT, True))
        self.assertEqual(self.remote.picker.sheet, 0)
        self.clock[0] += 1
        self.both({'key': 'themes:back'}, ('key', theme_menu.BACK, True))
        self.assertFalse(self.remote.picker.page)
        self.both({'key': 'themes:back'})                               # closed already: nothing
        self.both({'key': 'themes:next'})
        lines = [c.args[0] for c in self.said.call_args_list]
        self.assertIn('deck: theme -> ember (remote)', lines)
        self.assertIn('deck: theme -> ember', lines)                    # the real key's line, unmarked

    def test_the_arrows_turn_the_sheet_as_the_real_ones_do(self):
        many = tuple((f'{name}{letter}', rgb) for letter in 'abcdefg' for name, rgb in theme_menu.THEMES)
        self.remote.themes = self.real.themes = many                    # 21 made-up themes: three sheets
        self.both({'key': 'themes:open'}, ('key', theme_menu.KEY, True))
        for name, key, sheet in (('next', theme_menu.NEXT, 1), ('next', theme_menu.NEXT, 2), ('next', theme_menu.NEXT, 2),
                                 ('prev', theme_menu.PREV, 1), ('prev', theme_menu.PREV, 0), ('prev', theme_menu.PREV, 0)):
            self.both({'key': f'themes:{name}'}, ('key', key, True))
            self.assertEqual(self.remote.picker.sheet, sheet)

    def test_a_theme_works_with_the_page_closed_and_the_theme_key_opens_it_from_the_main_page_alone(self):
        self.remote.remote({'key': 'theme:ember'})
        self.assertEqual((self.remote.state.snapshot()['scene'], self.remote.picker.page), ('ember', False))
        self.real.state.controls({'scene': 'ember'})                    # on the deck that takes the page: here, set outright
        self.open_both()                                                # the Time Warp page has the keys
        self.both({'key': 'themes:open'})
        self.assertEqual((self.remote.picker.page, self.remote.warp.page), (False, True))
        self.both({'key': 'warp:back'}, ('key', warp_menu.BACK, True))
        self.both({'key': 'themes:open'}, ('key', theme_menu.KEY, True))
        self.both({'key': 'warp:open'})                                 # nor the Time Warp page from the theme page
        self.assertEqual((self.remote.picker.page, self.remote.warp.page), (True, False))

    def test_a_theme_is_the_theme_even_while_the_deck_shows_the_page(self):
        """The contract's race: the page drew the main page, the deck already flipped."""
        self.open_both()
        self.remote.remote({'key': 'theme:ember'})
        self.assertEqual(self.remote.state.snapshot()['scene'], 'ember')
        self.assertEqual((self.remote.warp.page, self.remote.warp.choice), (True, None))     # not the green swatch

    def test_the_time_warp_page_is_its_keys(self):
        self.open_both()
        self.both({'key': 'warp:open'})                                 # open already: nothing more
        for name in ('red', 'cyan', 'white'):
            self.clock[0] += 1
            self.both({'key': f'warp:{name}'}, ('key', COLOURS[name], True))
        self.clock[0] += 1
        self.both({'key': 'warp:theme'}, ('key', warp_menu.THEME, True))
        self.clock[0] += 1
        self.both({'key': 'warp:theme'}, ('key', warp_menu.THEME, True))    # again: a new picture
        self.assertEqual(self.remote.warp.choice, ('theme', 2))
        self.clock[0] += 1
        self.both({'key': 'warp:off'}, ('key', warp_menu.OFF, True))
        self.clock[0] += 1
        self.both({'key': 'warp:back'}, ('key', warp_menu.BACK, True))
        self.assertFalse(self.remote.warp.page)
        self.both({'key': 'warp:back'})                                 # closed already: nothing
        lines = [c.args[0] for c in self.said.call_args_list]
        self.assertIn('deck: time warp -> red (remote)', lines)
        self.assertIn('deck: time warp -> red', lines)                  # the real key's line, unmarked

    def test_a_time_warp_choice_works_with_the_page_closed(self):
        self.remote.remote({'key': 'warp:blue'})
        self.assertEqual((self.remote.warp.page, self.remote.warp.choice), (False, ('color', warp_menu.COLORS[COLOURS['blue']][1])))
        self.real.on_event(('key', warp_menu.KEY, True))                # on the deck: open, blue, back
        self.real.on_event(('key', COLOURS['blue'], True))
        self.real.on_event(('key', warp_menu.BACK, True))
        self.assertEqual(look(self.remote), look(self.real))

    def test_the_right_dial_is_the_fans_speed_as_the_real_knob_sets_it(self):
        for turn in (3, -10, -10, -10, 10, 10, 10, 10, 10, 10):         # 2 % a click, 10 to 100 %
            self.both({'dial': 'right', 'turn': turn}, ('rotate', 1, turn))
        self.assertEqual(self.remote.state.snapshot()['fan_percent'], 100)
        for turn in (-10,) * 6:
            self.both({'dial': 'right', 'turn': turn}, ('rotate', 1, turn))
        self.assertEqual(self.remote.state.snapshot()['fan_percent'], 10)
        self.both({'dial': 'right', 'press': True}, ('enc', 1, True))   # a press: back to 50
        self.assertEqual(self.remote.state.snapshot()['fan_percent'], 50)
        self.both({'key': 'warp:red'}, ('key', warp_menu.KEY, True), ('key', COLOURS['red'], True), ('key', warp_menu.BACK, True))
        self.both({'dial': 'right', 'turn': 4}, ('rotate', 1, 4))       # Time Warp on: still the fans
        self.assertEqual((self.remote.state.snapshot()['fan_percent'], self.remote.warp.turn), (58, 0))
        self.assertEqual(self.remote.dials._turned, self.real.dials._turned)     # its ring rides as for a real turn

    def test_the_left_dial_is_the_brightness_or_the_blades_by_the_apps_own_rule(self):
        for turn in (3, -7, 10, -1):
            self.both({'dial': 'left', 'turn': turn}, ('rotate', 0, turn))
        self.both({'dial': 'left', 'press': True}, ('enc', 0, True))
        self.assertEqual(self.remote.state.snapshot()['brightness_percent'], 100)
        self.assertEqual(self.remote.dials._turned, self.real.dials._turned)      # the ring rides as for a real turn
        self.both({'key': 'warp:red'}, ('key', warp_menu.KEY, True), ('key', COLOURS['red'], True), ('key', warp_menu.BACK, True))
        for turn in (5, 5, -2, 10):                                     # Time Warp on: the blades' way
            self.both({'dial': 'left', 'turn': turn}, ('rotate', 0, turn))
        self.assertNotEqual(self.remote.warp.turn, 0)
        self.assertEqual(self.remote.state.snapshot()['brightness_percent'], 100)  # not the brightness
        self.both({'dial': 'left', 'press': True}, ('enc', 0, True))
        self.assertEqual(self.remote.warp.turn, 0)                      # standing still again


class QueueTests(unittest.TestCase):
    def test_only_while_a_deck_takes_them_and_at_most_ten_a_second(self):
        clock = [0.0]
        presses = deck_press.Presses(clock=lambda: clock[0])
        self.assertEqual(presses.put({'key': 'warp:open'}), 'closed')
        presses.attach()
        self.assertEqual([presses.put({'dial': 'left', 'turn': 1}) for _ in range(12)], ['ok'] * 10 + ['busy'] * 2)
        self.assertEqual(len(presses.take()), 10)
        self.assertEqual(presses.take(), [])
        clock[0] += 0.25                                                # two and a half a quarter second
        self.assertEqual([presses.put({'dial': 'left', 'turn': 1}) for _ in range(3)], ['ok', 'ok', 'busy'])
        clock[0] += 60
        self.assertEqual([presses.put({'dial': 'left', 'turn': 1}) for _ in range(11)], ['ok'] * 10 + ['busy'])
        presses.detach()
        self.assertEqual(presses.take(), [], 'A deck that went drops what waited')
        self.assertEqual(presses.put({'key': 'warp:open'}), 'closed')


class FakeDeck:
    def __init__(self):
        self.calls = 0

    def events(self, timeout):
        time.sleep(min(timeout, 0.01))
        return ()

    def key_color(self, *a, **k):
        return False

    def __getattr__(self, name):
        return Mock()


class DeckThreadTests(unittest.TestCase):
    def test_the_deck_takes_them_on_its_input_thread_and_lets_go_when_it_closes(self):
        state = State(None)
        state.controls({'scene': 'beads'})
        ctl, presses = controls(state), deck_press.Presses()
        bank = IconBank(start=False)
        bank.ready.set()
        with patch.object(engine.deckmod, 'Deck', return_value=FakeDeck()), patch('builtins.print'):
            deck = engine.Deck(ctl, bank, None, None, presses)
            try:
                self.assertEqual(presses.put({'key': 'theme:ember'}), 'ok')
                done = time.monotonic() + 3
                while state.snapshot()['scene'] != 'ember' and time.monotonic() < done:
                    time.sleep(0.01)
                self.assertEqual(state.snapshot()['scene'], 'ember')
                with patch.object(ctl, 'remote', side_effect=RuntimeError('a bug')), patch('traceback.print_exc'):
                    presses.put({'key': 'warp:open'})
                    time.sleep(0.2)
                self.assertIsNone(deck.error, 'A press that fails never takes the deck down')
                self.assertTrue(deck.reader.is_alive())
            finally:
                deck.close(restore=False)
        self.assertEqual(presses.put({'key': 'warp:open'}), 'closed')
        untouched(self, ctl)

    def test_run_hands_the_presses_to_the_deck(self):
        """engine.run() with every device faked, timewarp.Link too (a real one
        posts to the live hub service's Time Warp door), Controls mocked."""
        openers = {}

        class Device:
            def __init__(self, name, opener=None):
                self.name, self.opening, self.reason, self.client, self.connections = name, None, None, None, 0
                openers[name] = opener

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

        real = engine.controlsmod.Controls

        def mocked(state, telemetry):
            ctl = real(state, telemetry)
            ctl.shortcuts, ctl.monitor, ctl.screensaver = Mock(), Mock(on=False), Mock(on=False)
            return ctl
        presses = deck_press.Presses()
        with patch.object(engine, 'Peripheral', Device), patch.object(engine, 'Hub', lambda: Device('fans')), \
                patch.object(engine.deck_icons, 'IconBank', lambda: 'bank'), patch.object(engine.timewarp, 'Link'), \
                patch.object(engine.controlsmod, 'Controls', mocked), contextlib.redirect_stdout(io.StringIO()):
            engine.run(State(None), Telemetry(), Stop(), None, presses)
            with patch.object(engine, 'Deck', lambda *args: args):
                self.assertIs(openers['deck']()[4], presses)


class HTTPTests(unittest.TestCase):
    def setUp(self):
        self.clock = [0.0]
        self.state, self.telemetry = State(None), Telemetry()
        self.presses = deck_press.Presses(clock=lambda: self.clock[0])
        self.api = AppAPI(self.state, self.telemetry, hardware=True, presses=self.presses)
        self.server = Server(('127.0.0.1', 0), self.api)
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        self.thread.start()
        self.addCleanup(self.thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def post(self, body, headers=None, path='/v1/deck/press'):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        headers = {'Content-Type': 'application/json', **(headers or {})}
        c = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        c.request('POST', path, raw, headers)
        r = c.getresponse()
        status, value = r.status, json.loads(r.read())
        c.close()
        return status, value

    def get(self, path):
        c = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        c.request('GET', path)
        r = c.getresponse()
        value = json.loads(r.read())
        c.close()
        return value

    def test_a_press_is_accepted_and_on_its_way_to_the_deck(self):
        self.assertEqual(self.post({'key': 'theme:ember'}), (503, {'ok': False, 'error': 'unavailable'}), 'No deck yet')
        self.presses.attach()
        for name in ALLOWED:
            self.clock[0] += 1
            self.assertEqual(self.post({'key': name}), (200, {'ok': True}))
            self.assertEqual(self.presses.take(), [{'key': name}])
        self.clock[0] += 1
        self.assertEqual(self.post({'dial': 'left', 'turn': -4}), (200, {'ok': True}))
        self.assertEqual(self.post({'dial': 'left', 'press': True}), (200, {'ok': True}))
        self.clock[0] += 1
        self.assertEqual(self.post({'dial': 'right', 'turn': 10}), (200, {'ok': True}))
        self.assertEqual(self.post({'dial': 'right', 'press': True}), (200, {'ok': True}))
        self.assertEqual(self.presses.take(), [
            {'dial': 'left', 'turn': -4}, {'dial': 'left', 'press': True}, {'dial': 'right', 'turn': 10}, {'dial': 'right', 'press': True}])

    def test_everything_else_is_refused_before_it_goes_anywhere(self):
        self.presses.attach()
        refused = (422, {'ok': False, 'error': 'refused'})
        for body in ({'key': 9}, {'key': 'claude'}, {'key': 'theme:claude'}, {'key': 'monitor'}, {'key': 'wallpaper'},
                     {'key': 'theme:lavalamp'}, {'dial': 'middle', 'turn': 1}, {'dial': 'left', 'turn': 2.0},
                     {'key': 'theme:ember', 'extra': True}, [], b'{"key":"theme:ember","key":"warp:red"}',
                     b'\xff\xfe', b'{"key":"warp:red"}' + b' ' * 239):
            with self.subTest(body=body):
                self.assertEqual(self.post(body), refused)
        self.assertEqual(self.presses.take(), [], 'Nothing refused reached the deck')
        # no declared length: refused unread; the content type alone is never a reason. The
        # refusal can come back, and the line close, before the body has followed the
        # headers out (a broken pipe, under load): it is read all the same.
        c = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        with contextlib.suppress(BrokenPipeError, ConnectionResetError):
            c.request('POST', '/v1/deck/press', iter([b'{"key":"warp:red"}']), {'Content-Type': 'application/json'}, encode_chunked=True)
        r = c.getresponse()
        self.assertEqual((r.status, json.loads(r.read())), refused)
        c.close()
        self.assertEqual(self.post({'key': 'warp:red'}, {'Content-Type': 'text/plain'}), (200, {'ok': True}))
        self.assertEqual(self.post(b'{"key":"warp:off"}', {'Content-Type': ''}), (200, {'ok': True}))
        self.assertEqual(self.presses.take(), [{'key': 'warp:red'}, {'key': 'warp:off'}])
        self.assertEqual(self.post({'key': 'warp:red'}, path='/v1/deck/presses')[0], 405)
        self.assertEqual(self.post({'key': 'warp:red'}, path='/v1/controls')[0], 405)

    def test_the_access_rules_of_the_other_writes(self):
        self.presses.attach()
        self.assertEqual(self.post({'key': 'warp:open'}, {'Origin': 'http://127.0.0.1:27602'})[0], 403)
        self.assertEqual(self.post({'key': 'warp:open'}, {'Host': 'evil.example'})[0], 403)
        self.server.token = 't' * 32
        self.assertEqual(self.post({'key': 'warp:open'})[0], 401)
        self.assertEqual(self.post({'key': 'warp:open'}, {'Authorization': 'Bearer ' + 't' * 32}), (200, {'ok': True}))
        self.assertEqual(self.presses.take(), [{'key': 'warp:open'}])

    def test_the_rate_limit_and_no_hardware(self):
        self.presses.attach()
        answers = [self.post({'dial': 'left', 'turn': 1}) for _ in range(12)]
        self.assertEqual(answers, [(200, {'ok': True})] * 10 + [(429, {'ok': False, 'error': 'busy'})] * 2)
        self.api.hardware = False
        self.assertEqual(self.post({'key': 'warp:open'}), (503, {'ok': False, 'error': 'unavailable'}))

    def test_nothing_about_a_press_shows_anywhere(self):
        self.presses.attach()
        before = (self.get('/v1/deck'), self.get('/v1/state')['observed']['deck'])
        for body in ({'key': 'theme:ember'}, {'dial': 'left', 'turn': 3}, {'key': 'warp:open'}):
            self.post(body)
        after = (self.get('/v1/deck'), self.get('/v1/state')['observed']['deck'])
        self.assertEqual(before, after)
        for value in after + (self.get('/v1/state'),):
            self.assertNotIn('press', json.dumps(value).lower())
            self.assertNotIn('remote', json.dumps(value).lower())


if __name__ == '__main__':
    unittest.main()
