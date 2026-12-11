"""orchestratorgb/pc/config.py: this PC's own settings, read from a file a person or their agent writes.

docs/MULTI_MACHINE.md, "For anyone's PC": the config is checked by the code before it is
used, a wrong part is said in words and never stops the lights, and a PC with no file runs
on the usual values.
"""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from orchestratorgb.devices import case_strip
from orchestratorgb.devices.deck import key_icons
from orchestratorgb.pc import config
from tests.sample import CONFIG_LAUNCHERS, LAUNCHERS

USUAL_NIGHT = ((22, 30), (9, 0))
EMPTY = (None, None, None)
USUAL = {'night': USUAL_NIGHT, 'launchers': EMPTY, 'ram': None, 'parts': (), 'drawn': ()}


def old_rule(hour, minute):
    """The night as case_strip.py had it written in."""
    return (hour, minute) >= (22, 30) or (hour, minute) < (9, 0)


class CheckTests(unittest.TestCase):
    def test_nothing_said_is_the_usual_values_and_nothing_wrong(self):
        self.assertEqual(config.check({}), (USUAL, []))

    def test_the_usual_night_is_the_rule_the_strip_had_minute_for_minute(self):
        for hour in range(24):
            for minute in range(60):
                self.assertEqual(config.night_at(hour, minute, night=USUAL_NIGHT), old_rule(hour, minute), (hour, minute))

    def test_a_night_is_two_times_of_day_and_may_be_past_midnight_or_not(self):
        said, faults = config.check({'night': {'from': '1:15', 'to': '06:00'}})
        self.assertEqual((said['night'], faults), (((1, 15), (6, 0)), []))
        night = said['night']
        self.assertEqual([config.night_at(*at, night=night) for at in ((1, 14), (1, 15), (5, 59), (6, 0), (23, 0))],
                         [False, True, True, False, False])

    def test_never_is_said_with_false(self):
        for never in (False, None):
            said, faults = config.check({'night': never})
            self.assertEqual((said['night'], faults), (None, []))
        self.assertFalse(any(config.night_at(hour, 0, night=None) for hour in range(24)))

    def test_a_wrong_part_is_said_in_words_and_has_its_usual_value(self):
        for wrong in ('22:30', 5, [], {}, {'from': '22:30'}, {'from': '22:30', 'to': '09:00', 'dim': 1},
                      {'from': '24:00', 'to': '09:00'}, {'from': '22:60', 'to': '09:00'}, {'from': 2230, 'to': 900},
                      {'from': '22:30', 'to': '22:30'}, {'from': 'night', 'to': 'morning'}, True):
            said, faults = config.check({'night': wrong})
            self.assertEqual(said, USUAL, wrong)
            self.assertEqual(len(faults), 1, wrong)
            self.assertTrue(faults[0].startswith('night: '), faults)

    def test_a_part_nobody_knows_and_a_file_that_is_no_object_are_said(self):
        said, faults = config.check({'nite': {'from': '22:30', 'to': '09:00'}})
        self.assertEqual(said, USUAL)
        self.assertEqual(faults, ['nite: no such part (the parts: drawn, launchers, night, parts, ram)'])
        for whole in ([], 'night', 3, None):
            said, faults = config.check(whole)
            self.assertEqual(said, USUAL)
            self.assertEqual(len(faults), 1)


class LauncherTests(unittest.TestCase):
    """The deck's three launcher keys: what a config may say of them. A program is named
    there, so nothing is taken that is not exactly a picture the project draws and a list
    of plain words."""

    def test_the_made_up_pcs_three_are_read_as_the_controls_keep_them(self):
        said, faults = config.check({'launchers': CONFIG_LAUNCHERS})
        self.assertEqual((said['launchers'], faults), (tuple(LAUNCHERS.values()), []))

    def test_none_said_is_three_empty_keys(self):
        for none in ([], [None], [None, None, None]):
            self.assertEqual(config.check({'launchers': none}), (USUAL, []))

    def test_a_key_may_be_left_empty_between_two(self):
        said, faults = config.check({'launchers': [CONFIG_LAUNCHERS[0], None, CONFIG_LAUNCHERS[1]]})
        self.assertEqual((said['launchers'], faults), ((LAUNCHERS[3], None, LAUNCHERS[4]), []))

    def test_a_wrong_key_is_left_empty_and_said_and_the_others_stand(self):
        good = CONFIG_LAUNCHERS[0]
        for wrong in ('made-up-launcher', ['made-up-launcher'], {}, {'picture': 'claude'}, {'run': ['made-up-launcher']},
                      {'picture': 'calculator', 'run': ['made-up-launcher']},        # no such picture
                      {'picture': 'claude', 'run': 'made-up-launcher --new-window'},      # a line a shell would read
                      {'picture': 'claude', 'run': []}, {'picture': 'claude', 'run': ['']},
                      {'picture': 'claude', 'run': ['made-up-launcher', 5]}, {'picture': 'claude', 'run': ['-c', 'x']},
                      {'picture': 'claude', 'run': ['a\nb']}, {'picture': 'claude', 'run': ['a\x00b']},
                      {'picture': 'claude', 'run': ['x'] * (config.WORDS + 1)},
                      {'picture': 'claude', 'run': ['x' * (config.WORD + 1)]},
                      {'picture': ['claude'], 'run': ['x']},
                      {'picture': 'claude', 'run': ['made-up-launcher'], 'shell': True}, True, 3):
            said, faults = config.check({'launchers': [good, wrong]})
            self.assertEqual(said['launchers'], (LAUNCHERS[3], None, None), wrong)
            self.assertEqual(len(faults), 1, wrong)
            self.assertTrue(faults[0].startswith('launchers: key 2 '), faults)

    def test_what_is_no_row_of_three_leaves_all_empty(self):
        for wrong in ({'3': CONFIG_LAUNCHERS[0]}, 'claude', 3, True, CONFIG_LAUNCHERS + [CONFIG_LAUNCHERS[0]]):
            said, faults = config.check({'launchers': wrong})
            self.assertEqual((said['launchers'], len(faults)), (EMPTY, 1), wrong)

    def test_every_picture_the_project_draws_for_such_a_key_may_be_named(self):
        for picture in key_icons.NAMES:
            said, faults = config.check({'launchers': [{'picture': picture, 'run': ['true']}]})
            self.assertEqual((said['launchers'][0], faults), ((picture, ('true',)), []))

    def test_windows_has_no_launchers_yet(self):
        with patch.object(config.os, 'name', 'nt'):
            said, faults = config.check({'launchers': CONFIG_LAUNCHERS})
            self.assertEqual((said['launchers'], len(faults)), (EMPTY, 1))
            self.assertEqual(config.check({'launchers': [None]}), (USUAL, []))


class FileTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(config.pair, 'state_dir', lambda: self.folder))

    def write(self, text):
        config.config_file().write_text(text, encoding='utf-8')

    def test_the_file_is_in_this_pcs_own_folder(self):
        self.assertEqual(config.config_file(), self.folder / 'config.json')

    def test_no_file_is_the_usual_values_and_nothing_wrong(self):
        self.assertEqual(config.read(), (USUAL, []))

    def test_a_file_that_cannot_be_read_as_json_is_said_and_the_usual_values_stand(self):
        for text in ('', '{"night": ', 'night: never', '[' * 100_000):       # the last: nested too deep to read
            self.write(text)
            said, faults = config.read()
            self.assertEqual(said, USUAL, text)
            self.assertEqual(len(faults), 1, text)

    def test_a_file_with_the_mark_windows_tools_put_first_is_read(self):
        self.write(chr(0xFEFF) + '{"night": false}')
        self.assertEqual(config.read(), ({**USUAL, 'night': None}, []))

    def test_launchers_are_taken_only_from_a_file_and_a_folder_nobody_else_may_write(self):
        text = json.dumps({'night': False, 'launchers': CONFIG_LAUNCHERS})
        self.write(text)
        os.chmod(config.config_file(), 0o600)
        os.chmod(self.folder, 0o700)
        self.assertEqual(config.read(), ({**USUAL, 'night': None, 'launchers': tuple(LAUNCHERS.values())}, []))
        for path, mode in ((config.config_file(), 0o606), (config.config_file(), 0o602), (self.folder, 0o707), (self.folder, 0o777)):
            before = path.stat().st_mode & 0o777
            os.chmod(path, mode)
            said, faults = config.read()
            os.chmod(path, before)
            self.assertEqual(said, {**USUAL, 'night': None}, (path, oct(mode)))        # the rest of the file stands
            self.assertEqual(len(faults), 1)
            self.assertTrue(faults[0].startswith('launchers: all are left empty'), faults)
        mine = os.getuid()
        with patch.object(config.os, 'getuid', lambda: mine + 1):                           # another user's file
            self.assertEqual(config.read()[0]['launchers'], EMPTY)
        os.chmod(config.config_file(), 0o604)                                               # others may read it: no matter
        self.assertEqual(config.read()[0]['launchers'], tuple(LAUNCHERS.values()))

    def test_a_group_that_is_this_users_alone_may_write_and_no_other_group(self):
        self.write(json.dumps({'launchers': CONFIG_LAUNCHERS}))
        os.chmod(config.config_file(), 0o660)
        os.chmod(self.folder, 0o770)
        import grp
        import pwd
        me = pwd.getpwuid(os.getuid()).pw_name
        group = grp.getgrgid(config.config_file().stat().st_gid)
        alone = grp.struct_group((group.gr_name, 'x', group.gr_gid, []))
        shared = grp.struct_group((group.gr_name, 'x', group.gr_gid, [me, 'someone-else']))
        only_me = [entry for entry in pwd.getpwall() if entry.pw_uid == os.getuid()]
        with patch.object(grp, 'getgrgid', lambda gid: alone), patch.object(pwd, 'getpwall', lambda: only_me):
            self.assertEqual(config.read(), ({**USUAL, 'launchers': tuple(LAUNCHERS.values())}, []))
        with patch.object(grp, 'getgrgid', lambda gid: shared), patch.object(pwd, 'getpwall', lambda: only_me):
            self.assertEqual(config.read()[0]['launchers'], EMPTY)
        other = pwd.struct_passwd(('someone-else', 'x', os.getuid() + 1, group.gr_gid, '', '/', '/bin/sh'))
        with patch.object(grp, 'getgrgid', lambda gid: alone), patch.object(pwd, 'getpwall', lambda: only_me + [other]):
            self.assertEqual(config.read()[0]['launchers'], EMPTY)             # another user whose own group it is

    def test_a_file_with_no_launchers_is_read_whoever_may_write_it(self):
        self.write('{"night": false}')
        os.chmod(config.config_file(), 0o666)
        self.assertEqual(config.read(), ({**USUAL, 'night': None}, []))

    def test_the_app_reads_the_folder_it_was_started_with(self):
        other = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (other / 'config.json').write_text('{"night": false}')
        self.addCleanup(config.use, None)
        config.use(other)
        self.assertEqual(config.config_file(), other / 'config.json')
        self.assertIsNone(config.get()['night'])
        config.use(None)
        self.assertEqual(config.config_file(), self.folder / 'config.json')
        self.assertEqual(config.get()['night'], USUAL_NIGHT)

    def test_a_right_file_is_read(self):
        self.write(json.dumps({'night': {'from': '23:00', 'to': '07:30'}}))
        self.assertEqual(config.read(), ({**USUAL, 'night': ((23, 0), (7, 30))}, []))

    def test_the_running_app_reads_it_once_and_again_only_when_it_changed(self):
        held, clock, reads = config._Held(), [100.0], []
        real_read = config.read

        def counted():
            reads.append(clock[0])
            return real_read()
        with patch.object(config.time, 'monotonic', lambda: clock[0]), patch.object(config, 'read', counted), \
                contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(held.get()['night'], USUAL_NIGHT)              # no file
            for _ in range(50):
                held.get()
            self.assertEqual(len(reads), 1)
            self.write('{"night": false}')
            self.assertEqual(held.get()['night'], USUAL_NIGHT)              # not looked at again within the second
            clock[0] += config.LOOK_EVERY
            self.assertIsNone(held.get()['night'])                          # the change is seen without a restart
            clock[0] += 10 * config.LOOK_EVERY
            held.get()
            self.assertEqual(len(reads), 2)                                 # an unchanged file is not read again
            self.write('{"night": "late"}')
            stamp = time.time_ns() + 5_000_000_000
            os.utime(config.config_file(), ns=(stamp, stamp))
            for _ in range(3):
                clock[0] += config.LOOK_EVERY
                self.assertEqual(held.get()['night'], USUAL_NIGHT)          # wrong: the usual value, and the lights go on
        self.assertEqual(len(reads), 3)
        self.assertEqual(said.getvalue().count('config: night:'), 1)        # said once for that state of the file

    def test_the_strips_night_is_the_configs(self):
        fresh = config._Held()
        with patch.object(config, '_HELD', fresh):
            self.write('{"night": {"from": "12:00", "to": "13:00"}}')
            for hour, night in ((11, False), (12, True), (13, False), (23, False)):
                moment = time.struct_time((2026, 12, 2, hour, 30, 0, 2, 336, 0))
                with patch.object(case_strip.time, 'localtime', lambda: moment):
                    self.assertEqual(case_strip.night_now(), night, hour)

    def test_the_command_says_what_the_file_says_and_what_is_wrong_with_it(self):
        lines = []
        self.assertEqual(config.main([], lines.append), 0)
        self.assertIn('no file', lines[0])
        self.assertEqual(lines[1], 'night: 22:30 to 09:00')
        lines.clear()
        self.assertEqual(config.main(['check'], lines.append), 0)
        self.assertIn('no file, which is fine', lines[-1])
        self.write('{"night": false, "nite": 1}')
        lines.clear()
        self.assertEqual(config.main(['check'], lines.append), 1)
        self.assertEqual(lines[0], 'nite: no such part (the parts: drawn, launchers, night, parts, ram)')
        self.assertIn('1 wrong', lines[-1])
        lines.clear()
        self.assertEqual(config.main([], lines.append), 0)
        self.assertEqual(lines[1], 'night: never')
        self.assertEqual(lines[2:5], ['launcher 1: empty', 'launcher 2: empty', 'launcher 3: empty'])
        self.write(json.dumps({'launchers': CONFIG_LAUNCHERS[1:2]}))
        os.chmod(config.config_file(), 0o600)
        os.chmod(self.folder, 0o700)
        lines.clear()
        self.assertEqual(config.main([], lines.append), 0)
        self.assertEqual(lines[2:5], ['launcher 1: terminal, runs made-up-launcher second --new-window', 'launcher 2: empty',
                                      'launcher 3: empty'])
        self.assertEqual(config.main(['bogus'], lines.append), 2)


if __name__ == '__main__':
    unittest.main()
