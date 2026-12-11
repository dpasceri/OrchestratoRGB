"""deploy/remove-hub-service.sh: what it would take off a PC, read without root.

`--print` says every step it would take on the PC it is run on and changes nothing, so a
person can read what they are asked to run as root before they do. Only that is run here.
Removing needs root, and no test does it: `id`, `getent` and `dpkg-query` are stand-ins
first on PATH that say what this made-up PC has, and its folders stand under RGB_ROOT,
which the script listens to with --print alone.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'deploy' / 'remove-hub-service.sh'
BASH = shutil.which('bash')
ID = """#!/bin/sh
# A made-up PC's `id`: the user `owner` in the group `owners`, and the users in HAS.
if [ "$1" = -gn ]; then
  [ "$2" = owner ] && echo owners && exit 0
  echo "id: '$2': no such user" >&2; exit 1
fi
for name in $HAS; do [ "$1" = "$name" ] && echo "uid=997($name)" && exit 0; done
echo "id: '$1': no such user" >&2; exit 1
"""
GETENT = """#!/bin/sh
# ... its `getent`: owner's line of the users' list, and a group for each user in HAS.
if [ "$1" = passwd ] && [ "$2" = owner ]; then echo 'owner:x:1000:1000::/home/owner:/bin/sh'; exit 0; fi
if [ "$1" = group ]; then for name in $HAS; do [ "$2" = "$name" ] && echo "$name:x:973:" && exit 0; done; fi
exit 2
"""
DPKG_QUERY = """#!/bin/sh
# ... and its list of packages: the hub service's is on it where PACKAGED is set.
[ -n "$PACKAGED" ] && printf 'install ok installed' && exit 0
echo 'dpkg-query: no packages found matching openlinkhub' >&2; exit 1
"""
UNIT = 'etc/systemd/system/OpenLinkHub.service'
EXTRA = 'etc/systemd/system/OpenLinkHub.service.d'
FOLDER = 'opt/OpenLinkHub'
RULE = 'etc/udev/rules.d/99-openlinkhub.rules'


@unittest.skipUnless(BASH and os.name == 'posix', 'the script is bash, for Linux')
class PrintTests(unittest.TestCase):
    def setUp(self):
        top = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.bin, self.root = top / 'bin', top / 'pc'
        self.bin.mkdir()
        self.root.mkdir()
        for name, text in (('id', ID), ('getent', GETENT), ('dpkg-query', DPKG_QUERY)):
            (self.bin / name).write_text(text)
            (self.bin / name).chmod(0o755)

    def with_the_hub_service(self):
        for folder in (EXTRA, FOLDER + '/database', 'etc/udev/rules.d'):
            (self.root / folder).mkdir(parents=True)
        for file in (UNIT, EXTRA + '/rgb-pacing.conf', FOLDER + '/config.json', FOLDER + '/OpenLinkHub', RULE):
            (self.root / file).write_text('made up\n')

    def everything(self):
        return sorted(str(path.relative_to(self.root)) for path in self.root.rglob('*'))

    def run_it(self, *args, has='', packaged='', root=True):
        env = dict(os.environ, PATH=f"{self.bin}{os.pathsep}{os.environ.get('PATH', os.defpath)}", HAS=has, PACKAGED=packaged)
        env.pop('RGB_ROOT', None)
        if root:
            env['RGB_ROOT'] = str(self.root)
        return subprocess.run([BASH, str(SCRIPT), *args], env=env, capture_output=True, text=True, timeout=30)

    def test_on_a_pc_with_the_hub_service_every_step_is_said_in_order_and_nothing_is_changed(self):
        self.with_the_hub_service()
        before = self.everything()
        done = self.run_it('--print', 'owner', has='openlinkhub', packaged='1')
        self.assertEqual((done.returncode, done.stderr), (0, ''))
        would = [line.strip().removeprefix('would run: ') for line in done.stdout.splitlines() if line.startswith('  would run: ')]
        self.assertEqual(would[0], 'systemctl disable --now OpenLinkHub.service')
        self.assertEqual(would[1], 'runuser -u owner -- mkdir -p /home/owner/.local/state/rgb/backups')
        self.assertRegex(would[2], r'^runuser -u owner -- tar -czf /home/owner/\.local/state/rgb/backups/openlinkhub-settings-\d{8}-\d{6}'
                                   r'\.tar\.gz -C /opt --exclude=OpenLinkHub/OpenLinkHub --exclude=OpenLinkHub/rgb-pacing '
                                   r'--exclude=OpenLinkHub/static --exclude=OpenLinkHub/web OpenLinkHub$')
        self.assertEqual(would[3:], ['dpkg --purge openlinkhub',
                                     'rm -f /etc/systemd/system/OpenLinkHub.service',
                                     'rm -rf /etc/systemd/system/OpenLinkHub.service.d',
                                     'rm -rf /opt/OpenLinkHub',
                                     'rm -f /etc/udev/rules.d/99-openlinkhub.rules',
                                     'systemctl daemon-reload',
                                     # the app's rule, which names no user but root, before that program's user goes
                                     f'bash {SCRIPT.parent}/install-hardware.sh owner',
                                     'userdel openlinkhub',
                                     'groupdel openlinkhub (where removing the user has left the group)'])
        self.assertEqual(done.stdout.splitlines()[-1], 'Nothing was changed: this was --print.')
        self.assertEqual(self.everything(), before)

    def test_the_copy_of_the_settings_comes_before_anything_is_removed(self):
        self.with_the_hub_service()
        said = self.run_it('--print', 'owner', has='openlinkhub', packaged='1').stdout
        copy = said.index('tar -czf')
        for removal in ('dpkg --purge', 'rm -f', 'rm -rf', 'userdel'):
            self.assertLess(copy, said.index(removal), removal)

    def test_on_a_pc_without_it_nothing_is_to_remove_and_only_the_apps_rule_is_named(self):
        done = self.run_it('--print', 'owner')
        self.assertEqual((done.returncode, done.stderr), (0, ''))
        would = [line.strip().removeprefix('would run: ') for line in done.stdout.splitlines() if line.startswith('  would run: ')]
        self.assertEqual(would, [f'bash {SCRIPT.parent}/install-hardware.sh owner'])
        for word in ('No service file', 'no settings to keep', 'has no openlinkhub', 'No user openlinkhub'):
            self.assertIn(word, done.stdout)

    def test_each_thing_is_named_only_where_it_is_there(self):
        # the program's folder alone, left by a package that was removed by hand: its copy and its removal, no more
        (self.root / FOLDER).mkdir(parents=True)
        (self.root / FOLDER / 'config.json').write_text('made up\n')
        said = self.run_it('--print', 'owner').stdout
        self.assertIn('rm -rf /opt/OpenLinkHub', said)
        self.assertIn('tar -czf', said)
        for absent in ('systemctl disable', 'dpkg --purge', 'OpenLinkHub.service.d', '99-openlinkhub.rules', 'userdel'):
            self.assertNotIn(absent, said)

    def test_a_link_that_would_start_it_is_removed_where_the_services_file_is_already_gone(self):
        # such a link starts nothing, and still reads as "set to start" to the app's own look (linkhub.LinuxDoor.held)
        wants = self.root / 'etc/systemd/system/multi-user.target.wants'
        wants.mkdir(parents=True)
        (wants / 'OpenLinkHub.service').symlink_to('/etc/systemd/system/OpenLinkHub.service')
        (wants / 'another.service').write_text('made up\n')
        said = self.run_it('--print', 'owner').stdout
        self.assertIn('would run: rm -f /etc/systemd/system/multi-user.target.wants/OpenLinkHub.service', said)
        self.assertIn('would run: systemctl daemon-reload', said)
        self.assertNotIn('another.service', said)
        self.assertNotIn(str(self.root), said)

    def test_printing_wants_the_users_name_and_a_user_the_pc_has(self):
        self.assertNotEqual(self.run_it('--print').returncode, 0)
        done = self.run_it('--print', 'nobody-here')
        self.assertNotEqual(done.returncode, 0)
        self.assertEqual(done.stdout, '')

    @unittest.skipIf(hasattr(os, 'geteuid') and os.geteuid() == 0, 'run as root it would remove')
    def test_without_print_it_wants_root_and_does_nothing(self):
        self.with_the_hub_service()
        before = self.everything()
        done = self.run_it('owner', has='openlinkhub', packaged='1')
        self.assertEqual(done.returncode, 1)
        self.assertEqual(done.stdout, '')
        self.assertIn('Run this with sudo', done.stderr)
        self.assertEqual(self.everything(), before)


class TheScriptItself(unittest.TestCase):
    """Read as text: what it may remove is a short list of full names, written in it."""

    def setUp(self):
        self.text = SCRIPT.read_text(encoding='utf-8')
        self.code = [line for line in self.text.splitlines() if line.strip() and not line.lstrip().startswith('#')]

    def test_rm_is_only_ever_handed_one_of_its_own_named_things(self):
        removals = [line.strip() for line in self.code if re.search(r'\brm\b', line)]
        self.assertEqual(len(removals), 5)
        for line in removals[:4]:
            self.assertRegex(line, r'^if rgb_there "\$HUB_(UNIT|EXTRA|FOLDER|RULE)"; then (RGB_FOUND=1; )?rgb_do rm -r?f "\$HUB_\1"; fi$')
        # the fifth is a link of the one pattern, with a made-up PC's folder taken off its front
        self.assertEqual(removals[4], 'if rgb_there "$RGB_LINK"; then RGB_FOUND=1; rgb_do rm -f "$RGB_LINK"; fi')
        self.assertIn('for RGB_LINK in "$RGB_ROOT"$HUB_WANTS; do\n  RGB_LINK="${RGB_LINK#"$RGB_ROOT"}"\n', self.text)
        self.assertEqual(self.text.count('RGB_LINK='), 1)
        names = dict(re.findall(r'^(HUB_[A-Z]+)=(\S+)$', self.text, re.M))
        self.assertEqual(names, {'HUB_NAME': 'openlinkhub', 'HUB_SERVICE': 'OpenLinkHub.service',
                                 'HUB_UNIT': '/etc/systemd/system/OpenLinkHub.service',
                                 'HUB_EXTRA': '/etc/systemd/system/OpenLinkHub.service.d',
                                 'HUB_FOLDER': '/opt/OpenLinkHub',
                                 'HUB_RULE': '/etc/udev/rules.d/99-openlinkhub.rules'})
        self.assertIn("""\nHUB_WANTS='/etc/systemd/system/*.wants/OpenLinkHub.service'""", self.text)

    def test_a_made_up_pcs_folders_are_listened_to_with_print_alone(self):
        # before RGB_ROOT is first read, a run without --print has emptied it
        emptied = self.text.index('''[ -n "$RGB_PRINT" ] || RGB_ROOT=''\n''')
        self.assertLess(emptied, self.text.index('RGB_ROOT="${RGB_ROOT:-}"'))
        # the two looks of rgb_there, the pattern's front and its taking off again: nothing that removes
        self.assertEqual(self.text.count('$RGB_ROOT'), 4)

    def test_it_touches_nothing_of_the_app(self):
        for word in ('rgb-app', 'rgb-viewer', 'systemctl --user', 'orchestratorgb'):
            self.assertNotIn(word, '\n'.join(self.code))


if __name__ == '__main__':
    unittest.main()
