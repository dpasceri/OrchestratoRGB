"""The master's side in the app (orchestratorgb/link/leading.py): its settings on the beat to every
slave it is paired with, on this machine alone (127.0.0.1)."""
import json
import logging
import os
import stat
import tempfile
import threading
import time
import types
import unittest

from orchestratorgb.link import beat, beatlink, leading, pair, role
from orchestratorgb.map import machine


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.show = beat.ShowClock(lambda: beat.EPOCH + 1000.0, lambda: 50.0)   # show time 1000 at stopwatch 50

    def test_what_the_engine_plays_becomes_a_beat(self):
        for playing in (('firefly', 44.0, 0.8, None, 0), ('firefly', 44.0, 0.8, None, 0, None)):
            got = leading.settings_of(playing, self.show)
            self.assertEqual(got, {'theme': 'firefly', 'theme_at': 994.0, 'brightness': 0.8, 'warp': False,
                                   'warp_colour': (0, 0, 0), 'warp_turn': 0, 'warp_picture': None})
            self.assertEqual(tuple(got), beatlink.BEAT_SETTINGS + ('warp_picture',))
            line = self.beat_of(got)                                    # and a beat carries it, all but the picture
            self.assertEqual(beat.settings(beat.from_leader(line))['theme_at'], 994.0)

    @staticmethod
    def beat_of(got):
        return beat.beat(1, 1000.0, 0.0, *(got[field] for field in beatlink.BEAT_SETTINGS), '1.0.0')

    def test_time_warp_holding_a_colour_is_said_with_its_colour_and_the_blades_way(self):
        got = leading.settings_of(('ember', 49.0, 1.0, ('color', (0, 110, 255)), -2), self.show)
        self.assertEqual((got['warp'], got['warp_colour'], got['warp_turn']), (True, (0, 110, 255), -2))
        self.beat_of(got)
        # a picture taken before the colour was chosen is no longer held: a colour is
        got = leading.settings_of(('ember', 49.0, 1.0, ('color', (0, 110, 255)), -2, 48.0), self.show)
        self.assertEqual((got['warp'], got['warp_picture']), (True, None))

    def test_holding_the_themes_picture_is_said_as_the_show_time_it_was_taken_at(self):
        """The beat's own fields still say Time Warp is off (a slave that has not fetched goes on
        with the theme); the picture's show time goes beside them, for the hold's message."""
        got = leading.settings_of(('ember', 49.0, 1.0, ('theme', 3), 2, 49.5), self.show)     # taken half a second ago
        self.assertEqual((got['warp'], got['warp_colour'], got['warp_turn'], got['warp_picture']), (False, (0, 0, 0), 2, 999.5))
        self.assertEqual(beat.from_leader(beat.hold(True, got['warp_picture']))['at'], 999.5)
        self.assertFalse(beat.from_leader(self.beat_of(got))['warp'])
        # chosen, but the fans are not on a picture: it waits for a change of theme to be over, or was let go
        for playing in (('ember', 49.0, 1.0, ('theme', 3), 2, None), ('ember', 49.0, 1.0, ('theme', 3), 2)):
            got = leading.settings_of(playing, self.show)
            self.assertEqual((got['warp'], got['warp_turn'], got['warp_picture']), (False, 0, None))
        # nothing chosen: no picture, whatever the fans' hold last took
        self.assertIsNone(leading.settings_of(('ember', 49.0, 1.0, None, 0, 49.5), self.show)['warp_picture'])
        # a picture older than the show itself still makes a message
        self.assertEqual(leading.settings_of(('ember', 49.0, 1.0, ('theme', 1), 0, -1e9), self.show)['warp_picture'], 0.0)

    def test_a_brightness_a_hair_out_of_range_and_a_theme_older_than_the_show_still_make_a_beat(self):
        got = leading.settings_of(('ember', -1e9, 1.0000001, None, 0), self.show)
        self.assertEqual((got['brightness'], got['theme_at']), (1.0, 0.0))
        self.beat_of(got)


class RunTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.key = beatlink.new_key()
        self.telemetry = types.SimpleNamespace(playing=('ember', time.monotonic(), 0.8, None, 0))
        self.stop = threading.Event()
        self.thread = None

    def pair_with(self, key):
        pair.keep(pair.player_key_file('127.0.0.1', self.folder.name), key, '127.0.0.1')

    def run_it(self, port):
        self.thread = threading.Thread(target=leading.run, args=(self.stop, self.telemetry, self.folder.name, port),
                                       kwargs={'look': 0.05, 'every': 0.05, 'pause': 0.05})
        self.thread.start()
        self.addCleanup(self.end)

    def end(self):
        self.stop.set()
        self.thread.join(5)
        self.assertFalse(self.thread.is_alive())

    def wait(self, what, seconds=5):
        deadline = time.monotonic() + seconds
        while not what() and time.monotonic() < deadline:
            time.sleep(0.02)
        return what()

    def test_a_master_calls_its_slave_with_what_the_engine_plays_and_follows_a_change(self):
        role.write('master', self.folder.name)
        self.pair_with(self.key)
        with beatlink.Listener(self.key, '127.0.0.1', '127.0.0.1', 0) as listener:
            self.run_it(listener.port)
            self.assertTrue(self.wait(lambda: listener.settings is not None))
            self.assertEqual((listener.settings['theme'], listener.settings['brightness']), ('ember', 0.8))
            chosen = time.monotonic()
            self.telemetry.playing = ('firefly', chosen, 0.4, ('color', (255, 0, 0)), 1)
            self.assertTrue(self.wait(lambda: listener.settings['theme'] == 'firefly'))
            got = listener.settings
            self.assertEqual((got['brightness'], got['warp'], got['warp_colour'], got['warp_turn']), (0.4, True, (255, 0, 0), 1))
            self.assertLess(abs(listener.clock.now(chosen) - got['theme_at']), 0.05)    # the slave's show time of the change
            self.end()
            self.assertTrue(self.wait(lambda: not listener.numbers()['live']))

    def test_a_master_tells_its_slave_of_the_picture_time_warp_holds_and_when_it_ends(self):
        role.write('master', self.folder.name)
        self.pair_with(self.key)
        slaves = leading.Slaves()
        with beatlink.Listener(self.key, '127.0.0.1', '127.0.0.1', 0) as listener:
            self.thread = threading.Thread(target=leading.run, args=(self.stop, self.telemetry, self.folder.name, listener.port),
                                           kwargs={'look': 0.05, 'every': 0.05, 'pause': 0.05, 'slaves': slaves, 'fans_wait': 0.1})
            self.thread.start()
            self.addCleanup(self.end)
            self.assertTrue(self.wait(lambda: listener.settings is not None))
            self.assertIsNone(listener.settings['warp_picture'])
            taken = time.monotonic()
            self.telemetry.playing = ('ember', taken - 60.0, 1.0, ('theme', 1), 2, taken)
            self.assertTrue(self.wait(lambda: listener.settings['warp_picture'] is not None))
            got = listener.settings
            self.assertEqual((got['warp'], got['warp_turn']), (False, 2))
            self.assertLess(abs(listener.clock.now(taken) - got['warp_picture']), 0.05)     # the slave's show time of that frame
            self.assertEqual(slaves.standing()['settings']['warp_picture'], got['warp_picture'])    # and this PC's copy of the slave has it too
            self.telemetry.playing = ('ember', taken - 60.0, 1.0, None, 0, None)
            self.assertTrue(self.wait(lambda: listener.settings['warp_picture'] is None))
            self.assertEqual((listener.numbers()['ended'], slaves._callers['1'].numbers()['hold_refused']), ({}, 0))
            self.end()

    def test_a_slave_is_never_asked_for_its_map_and_nothing_it_holds_reaches_this_pc(self):
        # A slave is asked nothing: with no copy of its own, the master has no map of it.
        role.write('master', self.folder.name)
        self.pair_with(self.key)
        slaves = leading.Slaves()
        with beatlink.Listener(self.key, '127.0.0.1', '127.0.0.1', 0, mapper=self.a_slave_with_a_map()) as listener:
            with self.assertLogs(leading.LOG, logging.WARNING) as logged:
                self.run_with(listener.port, slaves)
                self.addCleanup(self.end)
                self.assertTrue(self.wait(lambda: listener.numbers()['beats'] >= 10))
            self.assertTrue(any('holds no map of the slave' in record.getMessage() for record in logged.records))
            self.assertEqual((listener.numbers()['maps'], listener.numbers()['ended']), (0, {}))
            (one,) = slaves.report()
            self.assertEqual((one['machine'], one['live'], one['map']), ('1', True, None))
            self.assertNotIn('behind', one)
            self.assertEqual(slaves._callers['1'].numbers()['thrown'], 0)       # and the slave said nothing
            self.assertFalse(leading.map_file('127.0.0.1', self.folder.name).exists())
        self.assertFalse(hasattr(leading, 'ASK'))

    def test_the_log_says_whether_a_slave_still_sends_on_the_line_and_when_it_stops(self):
        role.write('master', self.folder.name)
        self.pair_with(self.key)
        import socket
        server = socket.create_server(('127.0.0.1', 0))
        server.settimeout(0.1)
        self.addCleanup(server.close)
        speaking, done = threading.Event(), threading.Event()
        speaking.set()

        def before():               # a slave on older code: it answers every beat with an echo
            while not done.is_set():
                try:
                    raw, _ = server.accept()
                except OSError:
                    continue
                with raw:
                    raw.settimeout(1.0)
                    try:
                        tls = beatlink.player_context(self.key).wrap_socket(raw, server_side=True)
                        tls.settimeout(0.05)
                        while not done.is_set():
                            try:
                                if not tls.recv(4096):
                                    break
                            except TimeoutError:
                                continue
                            if speaking.is_set():
                                tls.sendall(b'{"name":"echo","number":1,"show":1000.5}\n')
                    except OSError:
                        pass
        player = threading.Thread(target=before, daemon=True)
        player.start()
        self.addCleanup(player.join, 3)
        self.addCleanup(done.set)
        with self.assertLogs(leading.LOG, logging.INFO) as logged:
            self.thread = threading.Thread(target=leading.run, args=(self.stop, self.telemetry, self.folder.name, server.getsockname()[1]),
                                           kwargs={'look': 0.05, 'every': 0.05, 'pause': 0.05, 'say': 0.4})
            self.thread.start()
            self.addCleanup(self.end)
            said = lambda words: [record.getMessage() for record in logged.records if words in record.getMessage()]
            self.assertTrue(self.wait(lambda: said('still sends on the line')))
            self.assertIn('all thrown away unread', said('still sends on the line')[0])
            time.sleep(1.0)
            self.assertEqual(len(said('still sends on the line')), 1)           # said once, not every time it is looked at
            speaking.clear()                                                    # that PC has fetched: it says nothing
            self.assertTrue(self.wait(lambda: said('says nothing on the line any more')))
        self.end()
        with beatlink.Listener(self.key, '127.0.0.1', '127.0.0.1', 0) as listener, self.assertLogs(leading.LOG, logging.INFO) as logged:
            self.stop = threading.Event()
            self.thread = threading.Thread(target=leading.run, args=(self.stop, self.telemetry, self.folder.name, listener.port),
                                           kwargs={'look': 0.05, 'every': 0.05, 'pause': 0.05, 'say': 0.3})
            self.thread.start()
            self.assertTrue(self.wait(lambda: any('says nothing on the line, as it should' in record.getMessage() for record in logged.records)))
            self.end()

    def test_the_fans_dial_reaches_the_slave_and_the_master_knows_its_fans_are_on_it(self):
        role.write('master', self.folder.name)
        self.pair_with(self.key)
        slaves, dial = leading.Slaves(), [44]
        self.assertFalse(slaves.dial())                                 # it calls nobody yet
        with beatlink.Listener(self.key, '127.0.0.1', '127.0.0.1', 0) as listener, self.assertLogs(leading.LOG, logging.INFO) as logged:
            self.thread = threading.Thread(target=leading.run, args=(self.stop, self.telemetry, self.folder.name, listener.port),
                                           kwargs={'look': 0.05, 'every': 0.05, 'pause': 0.05, 'slaves': slaves, 'fans': lambda: dial[0],
                                                   'fans_wait': 0.2, 'fans_grace': 0.3})
            self.thread.start()
            self.addCleanup(self.end)
            self.assertTrue(self.wait(lambda: listener.fans(10.0) == 44))
            self.assertTrue(self.wait(slaves.dial))
            dial[0] = 60
            self.assertTrue(self.wait(lambda: listener.fans(10.0) == 60))
            self.assertTrue(self.wait(lambda: any("its fans are on this PC's dial" in record.getMessage() for record in logged.records)))
            self.assertEqual(slaves._callers['1'].numbers()['thrown'], 0)       # and nothing came back for any of it
            self.end()
        self.assertFalse(slaves.dial())                                 # the calls have stopped

    def test_a_master_with_no_dial_handed_in_sends_no_fans_message(self):
        role.write('master', self.folder.name)
        self.pair_with(self.key)
        slaves = leading.Slaves()
        with beatlink.Listener(self.key, '127.0.0.1', '127.0.0.1', 0) as listener:
            self.run_with(listener.port, slaves)
            self.addCleanup(self.end)
            self.assertTrue(self.wait(lambda: listener.numbers()['beats'] >= 20))
            self.assertEqual((listener.numbers()['fans'], slaves.dial()), (0, False))

    def test_a_pc_on_its_own_or_a_slave_calls_nobody(self):
        self.pair_with(self.key)                    # even with a key lying there
        for kind in ('single', 'slave'):
            role.write(kind, self.folder.name)
            with beatlink.Listener(self.key, '127.0.0.1', '127.0.0.1', 0) as listener:
                stop = threading.Event()
                thread = threading.Thread(target=leading.run, args=(stop, self.telemetry, self.folder.name, listener.port),
                                          kwargs={'look': 0.05})
                thread.start()
                time.sleep(0.4)
                stop.set()
                thread.join(5)
                self.assertEqual((listener.numbers()['beats'], listener.numbers()['refused']), (0, {}), kind)

    def test_a_slave_paired_while_it_runs_is_called_and_one_paired_anew_gets_its_new_key(self):
        role.write('master', self.folder.name)
        with beatlink.Listener(self.key, '127.0.0.1', '127.0.0.1', 0) as listener:
            self.run_it(listener.port)
            time.sleep(0.2)
            self.assertEqual(listener.numbers()['beats'], 0)
            self.pair_with(self.key)                # paired now
            self.assertTrue(self.wait(lambda: listener.numbers()['beats'] > 0))
            port = listener.port
        new = beatlink.new_key()
        time.sleep(0.02)
        self.pair_with(new)                         # set up again: another key
        with beatlink.Listener(new, '127.0.0.1', '127.0.0.1', port) as listener:
            self.assertTrue(self.wait(lambda: listener.numbers()['beats'] > 0))

    def test_a_fault_is_written_down_and_the_calls_go_on(self):
        role.write('master', self.folder.name)
        self.pair_with(self.key)
        key_file = pair.player_key_file('127.0.0.1', self.folder.name)
        held = key_file.read_bytes()
        key_file.write_bytes(b'not a key\n')
        os.chmod(key_file, 0o600)
        with beatlink.Listener(self.key, '127.0.0.1', '127.0.0.1', 0) as listener:
            with self.assertLogs(leading.LOG, logging.ERROR) as logged:
                self.run_it(listener.port)
                self.assertTrue(self.wait(lambda: self.thread.is_alive() and len(logged.records) >= 2 if hasattr(logged, 'records') else False))
            for record in logged.records:
                self.assertNotIn(held.strip().decode()[:16], record.getMessage())
            self.assertTrue(self.thread.is_alive())
            key_file.write_bytes(held)              # put right: the next look calls
            os.chmod(key_file, 0o600)
            self.assertTrue(self.wait(lambda: listener.numbers()['beats'] > 0))

    def test_before_the_engines_first_frame_no_beat_is_made_up(self):
        role.write('master', self.folder.name)
        self.pair_with(self.key)
        self.telemetry.playing = None
        with beatlink.Listener(self.key, '127.0.0.1', '127.0.0.1', 0) as listener:
            self.run_it(listener.port)
            time.sleep(0.4)
            self.assertEqual(listener.numbers()['beats'], 0)
            self.telemetry.playing = ('beads', time.monotonic(), 1.0, None, 0)
            self.assertTrue(self.wait(lambda: listener.numbers()['beats'] > 0))
            self.assertEqual(listener.settings['theme'], 'beads')


    # -- what a slave makes of the beat --------------------------------------------------------

    def test_what_a_slave_makes_of_the_beat_is_kept_here_as_the_slave_keeps_it(self):
        from orchestratorgb.link import follow
        role.write('master', self.folder.name)
        self.pair_with(self.key)
        slaves = leading.Slaves()
        self.assertIsNone(slaves.standing())                            # it calls nobody yet
        heard = []
        with beatlink.Listener(self.key, '127.0.0.1', '127.0.0.1', 0) as listener:
            slave = follow.Following()
            listener.hand_on = lambda settings: (heard.append({name: settings[name] for name in beatlink.BEAT_SETTINGS + ('warp_picture',)}),
                                                 slave.take(settings, listener.clock.now()))
            self.thread = threading.Thread(target=leading.run, args=(self.stop, self.telemetry, self.folder.name, listener.port),
                                           kwargs={'look': 0.05, 'every': 0.05, 'pause': 0.05, 'slaves': slaves})
            self.thread.start()
            self.addCleanup(self.end)
            self.assertTrue(self.wait(lambda: slaves.standing() is not None and heard))
            first = slaves.standing()
            self.assertEqual((first['settings'], first['before'], first['came_from']), (heard[0], None, 0.8))
            self.assertLess(abs(first['ahead'] - (time.time() - beat.EPOCH - time.monotonic())), 1.0)   # show time less the stopwatch
            number = slaves.standing_number()
            time.sleep(0.4)                                             # beats go on with the same settings: nothing new to say
            self.assertEqual((slaves.standing_number(), slaves.standing()), (number, first))
            self.telemetry.playing = ('firefly', time.monotonic(), 0.4, None, 0)
            self.assertTrue(self.wait(lambda: slaves.standing()['settings']['theme'] == 'firefly' and slave.settings['theme'] == 'firefly'))
            now = slaves.standing()
            self.assertEqual((now['before']['theme'], now['settings'], now['came_from']), ('ember', heard[-1], 0.8))
            self.assertNotEqual(slaves.standing_number(), number)
            # The page's copy of that slave, stood up from it, shows what the slave shows: in the fade and after it.
            copy = follow.Following((now['settings'], now['before'], now['came_from'], now['since']))
            for later in (0.5, 5.0):
                show = now['since'] + later
                self.assertEqual(copy.frame(show, 40), slave.frame(show, 40))
            self.end()
        self.assertIsNone(slaves.standing())                            # the calls have stopped


    def a_slave_with_a_map(self, placed=True):
        there = tempfile.TemporaryDirectory()
        self.addCleanup(there.cleanup)
        machine.set_case('7000d', there.name)
        mapper = machine.Mapper(there.name)
        mapper.found([('AB12-3', 'lx', 18), ('AB12-1', 'qx', 34)])
        if placed:
            machine.put('AB12-3', 'front-2', 'out', 90, folder=there.name)
            machine.say_air('AB12-3', 'intake', there.name)
        return mapper

    def a_copy(self, placed=True):
        """This master's own copy of that slave's map, as it stands before a run."""
        devices = [('AB12-3', 'lx', 18, 'front-2', 'out', 90, 'outer', 'intake') if placed else ('AB12-3', 'lx', 18, None, None, None, None, None),
                   ('AB12-1', 'qx', 34, None, None, None, None, None)]
        leading.keep_map('127.0.0.1', {'case': '7000d', 'devices': devices}, self.folder.name)
        return leading.map_file('127.0.0.1', self.folder.name)

    def run_with(self, port, slaves):
        self.stop = threading.Event()
        self.thread = threading.Thread(target=leading.run, args=(self.stop, self.telemetry, self.folder.name, port),
                                       kwargs={'look': 0.05, 'every': 0.05, 'pause': 0.05, 'connect': 0.2, 'slaves': slaves})
        self.thread.start()

    def test_this_pcs_copy_of_a_slaves_map_stands_with_that_pc_off_and_after_a_restart(self):
        role.write('master', self.folder.name)
        self.pair_with(self.key)
        file = self.a_copy()
        # What is written: its owner's alone, the devices in the map's rows, and no address in it.
        self.assertEqual(stat.S_IMODE(os.stat(file).st_mode), 0o600)
        held = json.loads(file.read_text())
        self.assertEqual((held['version'], held['case'], sorted(held['devices'])),
                         (1, '7000d', ['AB12-1 qx 34', 'AB12-3 lx 18 front-2 out 90 outer intake']))
        self.assertNotIn('127.0.0.1', file.read_text())
        self.assertEqual(file.parent, pair.player_key_file('127.0.0.1', self.folder.name).parent)
        before = file.read_text()
        for start in ('the app starts', 'the app starts again'):        # and that PC is off: nothing is there
            with self.subTest(start):
                slaves = leading.Slaves()
                self.run_with(1, slaves)
                self.assertTrue(self.wait(lambda: slaves.report() and slaves.report()[0]['map'] is not None))
                got = slaves.report()[0]
                self.assertEqual((got['live'], got['map']['case'], got['map']['test'], got['map']['test_device']), (False, '7000d', '', ''))
                self.assertIn({'name': 'AB12-3', 'kind': 'lx', 'lights': 18, 'place': 'front-2', 'facing': 'out', 'turn': 90,
                               'layer': 'outer', 'air': 'intake'}, got['map']['devices'])
                self.assertGreaterEqual(got['map']['age'], 0.0)
                # With no line nothing can be ordered, and the copy is not changed by what never went out.
                self.assertEqual(slaves.order({'machine': '1', 'order': 'forget', 'device': 'AB12-3'}), 'unavailable')
                self.end()
                self.assertEqual(file.read_text(), before)

    def test_an_order_is_done_on_this_pcs_copy_as_it_goes_out_and_the_two_maps_say_the_same(self):
        """The slave says nothing back, so the page shows this PC's copy. Both do an order
        with the same code (machine.Mapper), so after any run of orders they agree."""
        role.write('master', self.folder.name)
        self.pair_with(self.key)
        file = self.a_copy(placed=False)
        mapper = self.a_slave_with_a_map(placed=False)
        slaves = leading.Slaves()
        with beatlink.Listener(self.key, '127.0.0.1', '127.0.0.1', 0, mapper=mapper) as listener:
            self.run_with(listener.port, slaves)
            self.addCleanup(self.end)
            self.assertTrue(self.wait(lambda: slaves.report() and slaves.report()[0]['live']))
            orders = [{'order': 'entry', 'device': 'AB12-3', 'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer'},
                      {'order': 'air', 'device': 'AB12-3', 'air': 'intake'},
                      {'order': 'test', 'picture': 'split', 'device': 'AB12-3', 'minutes': 5},
                      {'order': 'entry', 'device': 'AB12-1', 'place': 'top-1', 'facing': 'in', 'turn': 0, 'layer': 'inner'},
                      {'order': 'entry', 'device': 'AB12-3', 'place': 'nowhere-9', 'facing': 'out', 'turn': 0, 'layer': 'outer'},  # no such place: changes nothing, there or here
                      {'order': 'entry', 'device': 'AB12-1', 'place': 'front-2', 'facing': 'out', 'turn': 180, 'layer': 'outer'}]  # takes AB12-3's place
            for number, order in enumerate(orders, 1):
                self.assertEqual(slaves.order(dict(order, machine='1')), 'ok')
                self.assertTrue(self.wait(lambda: listener.numbers()['maps'] == number))
            theirs = mapper.report()

            def same():
                ours = slaves.report()[0]['map']
                return ([tuple(device.values()) for device in ours['devices']] == [beat.device(row) for row in theirs['devices']]
                        and (ours['case'], ours['test'], ours['test_device']) == (theirs['case'], theirs['test'], theirs['test_device']))
            self.assertTrue(self.wait(same))
            ours = slaves.report()[0]['map']
            self.assertEqual((ours['test'], ours['test_device']), ('split', 'AB12-3'))
            self.assertEqual([(device['name'], device['place']) for device in ours['devices']], [('AB12-3', None), ('AB12-1', 'front-2')])
            # It is written down as it changed, in the map's rows, and a test picture is not kept.
            self.assertEqual(json.loads(file.read_text())['devices'], ['AB12-3 lx 18', 'AB12-1 qx 34 front-2 out 180 outer'])
            self.assertNotIn('split', file.read_text())
            self.assertEqual(slaves._callers['1'].numbers()['thrown'], 0)       # the slave said nothing through all of it
            self.assertEqual(listener.numbers()['ended'], {})

    def test_the_copy_stays_through_a_new_pairing_and_when_the_pairing_goes(self):
        role.write('master', self.folder.name)
        self.pair_with(self.key)
        key_file = pair.player_key_file('127.0.0.1', self.folder.name)
        file = self.a_copy()
        slaves = leading.Slaves()
        self.run_with(1, slaves)                    # nothing is there
        self.assertTrue(self.wait(lambda: slaves.report() and slaves.report()[0]['map'] is not None))
        role.write('single', self.folder.name)      # not the master for a while: it calls nobody, the map stays written
        self.assertTrue(self.wait(lambda: slaves.report() == []))
        self.assertTrue(file.exists())
        role.write('master', self.folder.name)
        self.assertTrue(self.wait(lambda: slaves.report() and slaves.report()[0]['map'] is not None))
        time.sleep(0.02)
        self.pair_with(beatlink.new_key())          # set up again: the copy is this PC's only one, and stays
        time.sleep(0.4)
        self.assertEqual(slaves.report()[0]['map']['devices'][0]['place'], 'front-2')
        for path in (key_file, pair.peer_file(key_file)):
            path.unlink()                           # no longer paired: nothing is called, and the copy is still there
        self.assertTrue(self.wait(lambda: slaves.report() == []))
        time.sleep(0.2)
        self.assertTrue(file.exists())
        self.end()


class KeptMapTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.told = {'case': '7000d', 'test': 'split', 'test_device': 'AB12-3', 'age': 3.0,
                     'devices': [('AB12-3', 'lx', 18, 'front-2', 'out', 90, 'outer', 'intake'), ('34CD-13', 'titan', 20, 'cpu', 'out', 36, 'outer', None),
                                 ('AB12-1', 'qx', 34, None, None, None, None, None)]}

    def test_what_is_written_reads_back_and_a_test_picture_is_not_kept(self):
        kept = leading.keep_map('127.0.0.1', self.told, self.folder.name, wall=lambda: 1000.0)
        self.assertEqual(kept, {'case': '7000d', 'devices': self.told['devices'], 'saved': 1000.0})
        self.assertEqual(leading.kept_map('127.0.0.1', self.folder.name), kept)
        self.assertNotIn('split', leading.map_file('127.0.0.1', self.folder.name).read_text())
        self.assertIsNone(leading.kept_map('127.0.0.2', self.folder.name))          # another slave has none

    def test_a_file_that_is_not_a_map_is_not_believed(self):
        file = leading.map_file('127.0.0.1', self.folder.name)
        file.parent.mkdir(parents=True)
        good = {'version': 1, 'saved': 1000.0, 'case': '7000d', 'devices': ['AB12-3 lx 18 front-2 out 90 outer']}
        for fine in (good, dict(good, paired=5)):           # one written by older code also says its pairing: it is read all the same
            file.write_text(json.dumps(fine))
            self.assertIsNotNone(leading.kept_map('127.0.0.1', self.folder.name))
        for text in ('', 'not json', '[]', '{}', '7', json.dumps(dict(good, version=2)), json.dumps(dict(good, saved='then')),
                     json.dumps(dict(good, saved=1e400)).replace('Infinity', 'NaN'), json.dumps(dict(good, case='Not A Case!')),
                     json.dumps(dict(good, devices='AB12-3 lx 18')), json.dumps(dict(good, devices=[7])),
                     json.dumps(dict(good, devices=['AB12-3 lx 18 front-2 out 400 outer'])),
                     json.dumps(dict(good, devices=['AB12-3 lx 18', 'AB12-3 lx 18'])),
                     json.dumps(dict(good, devices=['AB12-3 lx 18 <script>'])),
                     json.dumps(dict(good, devices=[f'AB12-{n % 100} lx 18' for n in range(beat.DEVICES_MOST + 1)]))):
            file.write_text(text)
            self.assertIsNone(leading.kept_map('127.0.0.1', self.folder.name), text[:60])

    def test_a_map_the_rules_would_not_take_is_not_written(self):
        with self.assertRaises(ValueError):
            leading.keep_map('127.0.0.1', dict(self.told, devices=[('not a name', 'lx', 18, None, None, None, None, None)]), self.folder.name)
        self.assertFalse(leading.map_file('127.0.0.1', self.folder.name).exists())


class CopyTests(unittest.TestCase):
    """This master's own copy of one slave's map (leading.Copy), with no line at all."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.now = [1000.0]
        self.devices = [('AB12-3', 'lx', 18, 'front-2', 'out', 90, 'outer', 'intake'), ('AB12-1', 'qx', 34, None, None, None, None, None),
                        ('34CD-25', 'other', 0, None, None, None, None, None)]
        leading.keep_map('127.0.0.1', {'case': '7000d', 'devices': self.devices}, self.folder.name, wall=lambda: self.now[0])

    def copy(self):
        return leading.Copy('127.0.0.1', self.folder.name, wall=lambda: self.now[0])

    def test_it_says_the_map_that_is_written_down_and_how_old_it_is(self):
        copy = self.copy()
        self.now[0] += 30.0
        self.assertEqual(copy.told(), {'case': '7000d', 'test': '', 'test_device': '', 'devices': self.devices, 'age': 30.0})

    def test_with_nothing_written_down_there_is_no_map_and_an_order_makes_none(self):
        leading.map_file('127.0.0.1', self.folder.name).unlink()
        copy = self.copy()
        self.assertIsNone(copy.told())
        copy.take({'name': 'entry', 'device': 'AB12-1', 'place': 'top-1', 'facing': 'in', 'turn': 0, 'layer': 'outer'})
        self.assertIsNone(copy.told())
        self.assertFalse(leading.map_file('127.0.0.1', self.folder.name).exists())

    def test_an_order_is_done_as_a_slave_does_it_and_written_down_when_the_map_changed(self):
        copy, file = self.copy(), leading.map_file('127.0.0.1', self.folder.name)
        self.now[0] += 60.0
        copy.take({'name': 'test', 'picture': 'split', 'device': 'AB12-3', 'minutes': 5})
        self.assertEqual((copy.told()['test'], copy.told()['test_device'], copy.told()['age']), ('split', 'AB12-3', 60.0))  # a test picture is not a change of the map
        copy.take({'name': 'entry', 'device': 'AB12-1', 'place': 'front-2', 'facing': 'in', 'turn': 10, 'layer': 'outer'})
        told = copy.told()
        self.assertEqual(told['devices'][:2], [('AB12-3', 'lx', 18, None, None, None, None, None), ('AB12-1', 'qx', 34, 'front-2', 'in', 10, 'outer', None)])
        self.assertEqual(told['age'], 0.0)
        self.assertEqual(json.loads(file.read_text())['devices'], ['AB12-3 lx 18', 'AB12-1 qx 34 front-2 in 10 outer', '34CD-25 other 0'])
        for nothing in ({'name': 'entry', 'device': 'AB12-1', 'place': 'no-such-place', 'facing': 'in', 'turn': 0, 'layer': 'outer'},
                        {'name': 'forget', 'device': 'FFFF-9'}, {'name': 'air', 'device': 'AB12-3', 'air': 'intake'}, {'name': 'run', 'what': 'x'}):
            before = file.read_text()
            copy.take(nothing)                              # what a slave would refuse changes nothing here either
            self.assertEqual(file.read_text(), before)
        self.assertIsNone(copy.trouble)

    def test_a_start_is_a_clean_one_and_what_was_written_down_stands(self):
        copy = self.copy()
        copy.take({'name': 'test', 'picture': 'all', 'device': '', 'minutes': 60})
        copy.take({'name': 'forget', 'device': 'AB12-3'})
        again = self.copy()                                 # the app starts again
        self.assertEqual((again.told()['test'], again.told()['devices'][0]), ('', ('AB12-3', 'lx', 18, None, None, None, None, None)))

    def test_a_place_this_project_does_not_know_is_no_place(self):
        leading.map_file('127.0.0.1', self.folder.name).write_text(json.dumps(
            {'version': 1, 'saved': 1000.0, 'case': '7000d', 'devices': ['AB12-3 lx 18 attic-7 out 90 outer', 'AB12-1 qx 34 front-2 out 0 outer']}))
        told = self.copy().told()
        self.assertEqual([device[3] for device in told['devices']], [None, 'front-2'])

    def test_a_copy_that_cannot_be_written_down_says_so_and_never_raises(self):
        copy = self.copy()
        from unittest import mock
        with mock.patch.object(leading, 'keep_map', side_effect=OSError('the disk is full')):
            copy.take({'name': 'forget', 'device': 'AB12-3'})
        self.assertIn('the disk is full', copy.trouble)


if __name__ == '__main__':
    unittest.main()
