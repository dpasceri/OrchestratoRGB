"""deploy/install-hardware.sh: the rule it would put in place, read without root.

`--print` prints that rule and changes nothing, so a person can read what they are asked
to install as root before they do. The rule is the same file for every PC, with the group
of the app's user written in; whether another program's user is on the PC (a hub
service's, `openlinkhub`) changes no line of it, and that user is named in none.

Only the printing is run here. Putting the rule in place needs root and udev, and no test
does that: `id` is a stand-in first on PATH that says which users this made-up PC has.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

DEPLOY = Path(__file__).resolve().parents[1] / 'deploy'
SCRIPT, RULES = DEPLOY / 'install-hardware.sh', DEPLOY / '99-rgb-app.rules'
BASH = shutil.which('bash')
GROUP = 'walkers'
ID = """#!/bin/sh
# A made-up PC's `id`: the user `walker` in the group `%s`, and the users in HAS.
if [ "$1" = -gn ]; then
  [ "$2" = walker ] && echo %s && exit 0
  echo "id: '$2': no such user" >&2; exit 1
fi
for name in $HAS; do [ "$1" = "$name" ] && echo "uid=997($name)" && exit 0; done
echo "id: '$1': no such user" >&2; exit 1
""" % (GROUP, GROUP)


@unittest.skipUnless(BASH and os.name == 'posix', 'the script is bash, for Linux')
class PrintTests(unittest.TestCase):
    def setUp(self):
        self.bin = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.bin / 'id').write_text(ID)
        (self.bin / 'id').chmod(0o755)

    def run_it(self, *args, has=''):
        env = dict(os.environ, PATH=f"{self.bin}{os.pathsep}{os.environ.get('PATH', os.defpath)}", HAS=has)
        return subprocess.run([BASH, str(SCRIPT), *args], env=env, capture_output=True, text=True, timeout=30)

    def test_it_is_the_whole_rule_file_with_the_users_group_on_any_pc(self):
        for has in ('openlinkhub', ''):
            with self.subTest(has=has):
                done = self.run_it('--print', 'walker', has=has)
                self.assertEqual((done.returncode, done.stderr), (0, ''))
                self.assertEqual(done.stdout, RULES.read_text().replace('@GROUP@', GROUP))
                self.assertNotIn('@', done.stdout)

    def test_no_line_names_another_programs_user(self):
        # a rule that gives the fans' hub to a hub service's user by name (OWNER="openlinkhub") is
        # refused by udev on a PC that has no such user
        rule = self.run_it('--print', 'walker').stdout
        self.assertNotIn('openlinkhub', rule.lower())
        self.assertEqual([line for line in rule.splitlines() if 'OWNER=' in line and 'OWNER="root"' not in line], [])

    def test_of_the_fans_hub_only_its_control_interface_is_the_groups(self):
        # the keeper opens interface 0 alone (orchestratorgb/devices/linkhub.py, INTERFACE); the hub's other interface is in no line
        rule = [line for line in self.run_it('--print', 'walker').stdout.splitlines() if not line.startswith('#')]
        self.assertEqual([line for line in rule if '0c3f' in line],
                         ['SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1b1c", ATTRS{idProduct}=="0c3f", '
                          'ENV{ID_USB_INTERFACE_NUM}=="00", GROUP="walkers", MODE="0660"'])

    def test_the_keyboards_typing_interfaces_stay_roots_on_either_pc(self):
        for has in ('openlinkhub', ''):
            rule = self.run_it('--print', 'walker', has=has).stdout
            self.assertIn('ATTRS{idProduct}=="2b0c", ENV{ID_USB_INTERFACE_NUM}=="01", GROUP="walkers", MODE="0660"', rule)
            self.assertIn('ATTRS{idProduct}=="2b0c", ENV{ID_USB_INTERFACE_NUM}!="01", OWNER="root", GROUP="root", MODE="0600"', rule)

    def test_of_the_mousepad_and_the_mouse_only_the_lighting_interface_is_opened_and_only_for_writing_and_the_rest_is_roots(self):
        # the app lights the pad and the mouse itself (orchestratorgb/devices/mm700.py, orchestratorgb/devices/nightsword.py) and reads neither:
        # each has one line for its interface 1, which lets the group write and nobody but root read, and one
        # that names every other interface of it (the mouse's movement, buttons and wheel) as root's alone
        for has in ('openlinkhub', ''):
            rule = [line for line in self.run_it('--print', 'walker', has=has).stdout.splitlines() if not line.startswith('#')]
            for product in ('1bc9', '1b5c'):
                with self.subTest(has=has, product=product):
                    self.assertEqual([line for line in rule if product in line],
                                     [f'SUBSYSTEM=="hidraw", ATTRS{{idVendor}}=="1b1c", ATTRS{{idProduct}}=="{product}", '
                                      'ENV{ID_USB_INTERFACE_NUM}=="01", GROUP="walkers", MODE="0620"',
                                      f'SUBSYSTEM=="hidraw", ATTRS{{idVendor}}=="1b1c", ATTRS{{idProduct}}=="{product}", '
                                      'ENV{ID_USB_INTERFACE_NUM}!="01", OWNER="root", GROUP="root", MODE="0600"'])

    def test_of_the_light_towers_only_the_controllers_one_interface_is_opened_and_only_for_writing(self):
        # the towers' driver (orchestratorgb/devices/lt100.py) writes them and never reads them: the
        # controller has one interface, 0, and its one line lets the group write and nobody but root read
        rule = [line for line in self.run_it('--print', 'walker').stdout.splitlines() if not line.startswith('#')]
        self.assertEqual([line for line in rule if '0c23' in line],
                         ['SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1b1c", ATTRS{idProduct}=="0c23", '
                          'ENV{ID_USB_INTERFACE_NUM}=="00", GROUP="walkers", MODE="0620"'])

    def test_printing_wants_the_users_name_and_a_user_the_pc_has(self):
        self.assertNotEqual(self.run_it('--print').returncode, 0)
        done = self.run_it('--print', 'nobody-here')
        self.assertNotEqual(done.returncode, 0)
        self.assertEqual(done.stdout, '')

    @unittest.skipIf(hasattr(os, 'geteuid') and os.geteuid() == 0, 'run as root it would install')
    def test_without_print_it_still_wants_root_and_does_nothing(self):
        done = self.run_it('walker', has='openlinkhub')
        self.assertEqual(done.returncode, 1)
        self.assertEqual(done.stdout, '')
        self.assertIn('Run this setup with sudo', done.stderr)


if __name__ == '__main__':
    unittest.main()
