"""tools/walk: the made-up PC that SETUP.md is walked on (docs/WALK.md).

What can be held here, inside the test sandbox: that a walk stays off the real PC. The
made-up PC hides the real one's lighting programs (its covers) and is never made in the real
home or the checkout; its stand-ins say no or run nothing and reach no program outside it;
the hub file's Linux door, pointed at it in this very program
(tools/walk/site/walk_inside.py), opens no node but the made-up hub's; and a command of the
walk gets the PC's own home and nothing of the desktop's session.

What cannot: a command run in the PC itself. That PC is the sandbox's PC of its own with
one layer more, and one cannot be started inside another (a test already runs in one), so
that test is skipped here with the reason, as the sandbox's own are. Run by hand outside
the sandbox it runs: python3 -m unittest discover -s tests -p test_walk.py (capped, as every check is).
"""
import contextlib
import importlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
WALK = ROOT / 'tools' / 'walk'
sys.path[:0] = [str(WALK), str(WALK / 'site')]
import madeup  # noqa: E402
import pc as walk  # noqa: E402
import standins  # noqa: E402
import walk_inside  # noqa: E402

from orchestratorgb.map import kinds, machine  # noqa: E402

LINUX = sys.platform.startswith('linux')
HUB = madeup.SERIAL[:4]


def _forget(*names):
    """A file that was loaded is loaded anew at its next import, here and in its package."""
    for name in names:
        sys.modules.pop(f'orchestratorgb.{name}', None)
        package, _, last = f'orchestratorgb.{name}'.rpartition('.')
        held = sys.modules.get(package)
        if held is not None and hasattr(held, last):
            delattr(held, last)


@unittest.skipUnless(LINUX, 'a walk is of the Linux path: the door, /sys and the PC of its own are Linux')
class OnAMadeUpPC(unittest.TestCase):
    """A made-up PC in a folder, and this program pointed at it as a program of a walk is."""

    has = {}

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'pc'
        madeup.make(self.folder, **self.has)
        walk_inside.install(self.folder)
        _forget('devices.linkhub')
        self.addCleanup(self.leave)
        self.linkhub = importlib.import_module('orchestratorgb.devices.linkhub')
        self.said = []

    def leave(self):
        walk_inside.uninstall()
        _forget('devices.linkhub')

    def front(self, *words):
        """python3 -m orchestratorgb.devices.linkhub WORDS, in this program: (exit code, what it said)."""
        self.said = []
        return self.linkhub.main(list(words), say=self.said.append), '\n'.join(self.said)

    def seen(self):
        return '\n'.join(madeup.seen(self.folder, link=self.linkhub, kinds=kinds, machine=machine))

    def hub(self, **more):
        return self.linkhub.Hub(self.linkhub.door(HUB), pump=70, listen=0, sleep=lambda seconds: None, **more)


class MakeTests(OnAMadeUpPC):
    def test_a_folder_in_the_home_or_in_the_checkout_is_refused_before_anything_is_made(self):
        for folder in (Path.home() / 'walk-pc', ROOT / 'walk-pc', Path('/run/walk-pc')):
            with self.assertRaises(walk.Refused):
                walk.make(folder, start=False)
            self.assertFalse(folder.exists())

    def test_the_tools_make_writes_a_stand_in_that_says_no_for_every_program_the_sandbox_names(self):
        folder = self.folder.with_name('second')
        walk.make(folder, ['--cooler', '--rule'], start=False)
        self.assertEqual(madeup.plugged(madeup.read(folder))[madeup.COOLER_AT], madeup.TITAN)
        self.assertTrue(madeup.read(folder)['hardware_rule'])
        shims = {shim.name for shim in (folder / 'shims').iterdir()}
        self.assertIn('ptyxis', shims)
        self.assertIn('i2cset', shims)
        self.assertIn('top', shims, "a walk's /proc is the real PC's: what would list it says no")
        self.assertFalse({'openrgb', 'OpenLinkHub'} & shims, 'a lighting program is not on a made-up PC at all, not even to say no')
        self.assertFalse(shims & set(walk.STANDINS), 'the walk has stand-ins of its own for these')
        for name in ('top', 'ptyxis'):              # each says one line and runs nothing, whatever its words hold
            done = subprocess.run(['/bin/sh', str(folder / 'shims' / name), 'aux'], capture_output=True, text=True, timeout=30)
            self.assertEqual((done.returncode, done.stdout), (127, ''))
            self.assertEqual(len(done.stderr.splitlines()), 1, done.stderr)
            self.assertTrue(done.stderr.startswith(f'{name}: not on the made-up PC ('), done.stderr)
        with self.assertRaises(walk.Refused):
            walk.make(folder.with_name('third'), ['--liquid'], start=False)


class CoverTests(OnAMadeUpPC):
    """What stands, on the made-up PC, where the real one would give its lighting programs away."""

    def test_a_lighting_program_is_known_by_how_its_name_begins_and_the_hub_service_is_none_where_the_pc_has_one(self):
        for name in ('openrgb', 'OpenLinkHub', 'openlinkhub', 'OpenRGB.desktop', 'liquidctl', 'rgb-numpad'):
            self.assertTrue(madeup.lighting(name), name)
        for name in ('python3', 'systemd', 'open', 'rgb', 'owner'):
            self.assertFalse(madeup.lighting(name), name)
        self.assertFalse(madeup.lighting('OpenLinkHub', service=True))
        self.assertTrue(madeup.lighting('openrgb', service=True))

    def test_the_lists_of_users_and_of_packages_lose_the_lighting_programs_and_nothing_else(self):
        users = 'root:x:0:0:root:/root:/bin/bash\nopenlinkhub:x:997:985::/opt/OpenLinkHub:/usr/sbin/nologin\nowner:x:1000:1000::/home/owner:/bin/sh\n'
        self.assertEqual(madeup._without(users, False, lambda line: line.split(':', 1)[0]),
                         'root:x:0:0:root:/root:/bin/bash\nowner:x:1000:1000::/home/owner:/bin/sh\n')
        self.assertEqual(madeup._without(users, True, lambda line: line.split(':', 1)[0]), users)
        packages = 'Package: openrgb\nStatus: install ok installed\n\nPackage: python3-pil\nStatus: install ok installed\n\nPackage: openlinkhub\nStatus: x\n'
        self.assertEqual(madeup._without(packages, False, madeup._package), 'Package: python3-pil\nStatus: install ok installed')

    def test_every_cover_is_a_thing_of_the_made_up_pc_and_sys_and_the_processors_name_come_first(self):
        listed = madeup.covers(self.folder, madeup.read(self.folder))
        self.assertEqual(listed[:2], [('sys', '/sys'), ('cpuinfo', '/proc/cpuinfo')])
        self.assertEqual(__import__('json').loads((self.folder / 'pc' / 'covers.json').read_text()), [list(pair) for pair in listed])
        for source, target in listed:
            self.assertTrue((self.folder / 'pc' / source).exists(), source)
            self.assertTrue(target.startswith('/') and '..' not in target, target)
        targets = [target for _, target in listed]
        self.assertEqual(len(targets), len(set(targets)))
        for wanted in ('/etc/udev/rules.d', '/etc/passwd'):
            if Path(wanted).exists():
                self.assertIn(wanted, targets)

    def test_its_rules_folder_is_empty_until_the_person_has_put_a_rule_in_place(self):
        rules = self.folder / 'pc' / 'etc' / 'udev' / 'rules.d'
        self.assertEqual(list(rules.iterdir()), [])
        self.assertFalse(madeup.may_open(madeup.read(self.folder)))
        self.assertIn('the user may open the hub now', madeup.person(self.folder, 'hardware-rule-installed'))
        said = (rules / '99-rgb-app.rules').read_text()
        self.assertNotIn('openlinkhub', said)
        self.assertNotIn('@GROUP@', said)
        self.assertIn('ATTRS{idProduct}=="2b0c", ENV{ID_USB_INTERFACE_NUM}=="01"', said)
        # the app's one rule gives the hub's control interface to the user's group, as on a real PC: with it in
        # place the user may open the hub, and without it they may not
        self.assertTrue(madeup.may_open(madeup.read(self.folder)))
        self.assertEqual(madeup.node_of(self.folder).stat().st_mode & 0o777, 0o600)
        self.assertIn('may not open the hub any more', madeup.person(self.folder, 'hardware-rule-removed'))
        self.assertFalse(madeup.may_open(madeup.read(self.folder)))
        self.assertEqual(madeup.node_of(self.folder).stat().st_mode & 0o777, 0o000)
        self.assertIn('the user may open the hub now', madeup.person(self.folder, 'hardware-rule-installed'))
        madeup.person(self.folder, 'hardware-rule-removed')
        self.assertEqual(list(rules.iterdir()), [])

    def test_a_fact_that_changes_is_written_in_place_so_a_pc_that_runs_keeps_what_it_has_bound(self):
        made = self.folder / 'pc'
        before = {name: (made / name).stat().st_ino for name in ('sys', 'units', 'opt', 'passwd', 'cpuinfo', 'etc/udev/rules.d')}
        (made / 'proc' / '4242' / 'fd').mkdir(parents=True)     # a program of the walk that has the hub open
        (made / 'proc' / '4242' / 'walk').touch()
        for fact in ('hardware-rule-installed', 'hardware-rule-removed', 'hardware-rule-installed'):
            madeup.person(self.folder, fact)
        self.assertEqual({name: (made / name).stat().st_ino for name in before}, before)
        self.assertTrue((made / 'proc' / '4242' / 'walk').exists())
        self.assertEqual(sorted(path.name for path in (made / 'sys' / 'class' / 'hidraw').iterdir()), ['hidraw8', 'hidraw9'])


class ServiceCoverTests(OnAMadeUpPC):
    has = {'service': True}

    def test_a_hub_service_is_there_by_its_unit_its_folder_and_its_rule_and_gone_with_it(self):
        made = self.folder / 'pc'
        there = [made / 'units' / 'OpenLinkHub.service', made / 'units' / 'multi-user.target.wants' / 'OpenLinkHub.service',
                 made / 'opt' / 'OpenLinkHub', made / 'etc' / 'udev' / 'rules.d' / '99-openlinkhub.rules', made / 'proc' / '1963' / 'comm']
        for path in there:
            self.assertTrue(path.exists() or path.is_symlink(), path)
        madeup.person(self.folder, 'hardware-rule-installed')
        rule = (made / 'etc' / 'udev' / 'rules.d' / '99-rgb-app.rules').read_text()
        self.assertNotIn('openlinkhub', rule)       # the app's rule names no other program's user, here too
        self.assertIn('ATTRS{idProduct}=="0c3f", ENV{ID_USB_INTERFACE_NUM}=="00", GROUP="', rule)
        madeup.person(self.folder, 'service-off')
        for path in there:
            self.assertFalse(path.exists() or path.is_symlink(), path)


class DoorTests(OnAMadeUpPC):
    def test_no_path_but_the_made_up_hubs_own_node_is_ever_opened(self):
        madeup.person(self.folder, 'hardware-rule-installed')
        for path in ('/dev/hidraw0', '/dev/i2c-0', str(self.folder / 'pc' / 'dev' / 'hidraw9')):
            with self.assertRaises(FileNotFoundError):
                self.linkhub.LinuxDoor._open(path, os.O_RDWR)


class ChipTests(OnAMadeUpPC):
    """A PC made with `plug`: no hub, and the board's light chip with three fans on its second plug.
    The chip's file is pointed at the made-up chip in this very program, as a program of the walk
    is; this test hands it the made-up chip's node by name, since /sys here is not the PC's."""

    has = {'plug': True}

    def setUp(self):
        super().setUp()
        _forget('devices.it8297')
        self.addCleanup(_forget, 'devices.it8297')
        self.it8297 = importlib.import_module('orchestratorgb.devices.it8297')

    def test_it_has_the_chip_by_its_ids_and_no_hub(self):
        usb = self.folder / 'pc' / 'sys' / 'bus' / 'usb' / 'devices'
        self.assertEqual([((device / 'idVendor').read_text().strip(), (device / 'idProduct').read_text().strip()) for device in usb.iterdir()],
                         [madeup.CHIP_IDS])
        self.assertEqual((madeup.chip_node(self.folder).exists(), madeup.node_of(self.folder).exists()), (True, False))
        pc = madeup.read(self.folder)
        self.assertEqual((pc['hub'], [tuple(fan) for fan in pc['chain']]), ({}, list(madeup.CHAIN)))
        self.assertEqual(sorted(pc['truth']), ['8297-1', '8297-2', '8297-3'])
        with self.assertRaises(madeup.Wrong):
            madeup.make(self.folder.with_name('both'), plug=True, cooler=True)

    def test_the_chips_file_opens_the_made_up_chip_alone_and_what_it_is_sent_shows_on_the_plug(self):
        node = '/dev/' + madeup.chip_node(self.folder).name
        with self.assertRaises(PermissionError):                    # until the person has put the rule in place
            self.it8297.IT8297(node)
        madeup.person(self.folder, 'hardware-rule-installed')
        for other in ('/dev/hidraw0', '/dev/hidraw8', '/dev/i2c-0'):
            with self.assertRaises(FileNotFoundError):
                self.it8297.IT8297(other)
        self.assertIn("chip's own colour cycle", self.seen())
        chip = self.it8297.IT8297(node)
        self.addCleanup(chip.close)
        chip.builtin_mask(self.it8297.PLUG_MASK)
        chip.set_led_counts(d1=1, d2=1)
        rows = [(madeup.plug_name(number), lights, next(key for key, mm in kinds.PLAIN.items() if mm == size))
                for number, (lights, size) in enumerate(madeup.CHAIN, 1)]
        order = {'picture': 'split', 'device': '8297-2', 'colour': (255, 255, 255), 'until': 0.0,
                 'sits': (('8297-2', 210, machine.runs(kinds.CASES['plain']['front-2'].out, 'out')),)}
        frame = machine.picture(order, rows, [name for name, _, _ in rows])
        lights = len(frame) // 3
        for first in range(0, lights, self.it8297.PACKET_LEDS):
            chip.data_packet(self.it8297.PLUG_DATA, first, frame[3 * first:3 * min(lights, first + self.it8297.PACKET_LEDS)])
        said = self.seen()
        self.assertIn('the split picture. On 8297-2 one light is white', said)
        self.assertIn('8297-2 really sits at front-2', said)
        self.assertIn('That is how a right entry looks.', said)      # the entry the order says is the one the PC really has
        log = (self.folder / 'chip.log').read_text(encoding='utf-8')
        self.assertIn('the split picture on 8297-2', log)

    def test_what_the_plug_shows_stands_still_once_nothing_is_sent_as_a_hubs_does(self):
        """Moving colours while frames come; and once none has come for a while (the app stopped, or
        lost the chip), the chip keeps the last frame and the plug's words say so, by the clock."""
        madeup.person(self.folder, 'hardware-rule-installed')
        clock = [1000.0]
        chip = madeup.Chip(self.folder, clock=lambda: clock[0])
        chip.feature(bytes((0xCC, madeup.CHIP_MASK, self.it8297.PLUG_MASK, 0, 0)))
        lights = sum(lights for lights, _ in madeup.CHAIN)
        for n in range(40):                                         # ten frames a second for four seconds, each its own colour
            clock[0] = 1000.0 + n / 10
            frame = bytes((n * 5 % 256, 40, 200 - n)) * lights
            for first in range(0, lights, self.it8297.PACKET_LEDS):
                count = min(lights, first + self.it8297.PACKET_LEDS) - first
                rgb = frame[3 * first:3 * (first + count)]
                grb = bytes(part for at in range(count) for part in (rgb[3 * at + 1], rgb[3 * at], rgb[3 * at + 2]))
                chip.feature(bytes((0xCC, madeup.CHIP_PLUG_DATA)) + (3 * first).to_bytes(2, 'little') + bytes((3 * count,)) + grb)
        seen = lambda now: '\n'.join(madeup.seen(self.folder, now=now, link=self.linkhub, kinds=kinds, machine=machine))
        self.assertIn('moving colours (64 lights; frames in the last second: 10)', seen(1003.95))
        self.assertNotIn('Nothing has been sent', seen(1003.95))
        later = seen(1003.9 + madeup.STANDS + 10.0)
        self.assertIn('Nothing has been sent to the plug for 12 s: the chip keeps the last frame it was sent, standing still.', later)
        self.assertIn('a still picture of several colours (64 lights; frames in the last second: 0)', later)
        self.assertNotIn('moving', later)


class StandInTests(OnAMadeUpPC):
    def setUp(self):
        super().setUp()
        self.home = self.folder / 'home'
        self.enterContext(mock.patch.dict(os.environ, {'WALK_PC': str(self.folder), 'HOME': str(self.home)}))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))        # what a stand-in says to whoever typed it
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_sudo_and_udevadm_run_nothing_and_write_down_what_they_were_asked(self):
        with mock.patch.object(subprocess, 'Popen', side_effect=AssertionError('a stand-in for root started a program')):
            self.assertEqual(standins.sudo(['bash', 'deploy/install-hardware.sh', 'walker']), 1)
            self.assertEqual(standins.udevadm(['control', '--reload-rules']), 1)
            self.assertEqual(standins.systemctl(['restart', 'OpenLinkHub']), 1)     # the system's own: the person's
        asked = (self.folder / 'asked-of-root.log').read_text().splitlines()
        self.assertEqual(len(asked), 3)
        self.assertTrue(asked[0].endswith('sudo bash deploy/install-hardware.sh walker'), asked[0])
        said = []
        walk.asked(self.folder, said.append)
        self.assertIn('udevadm control --reload-rules', '\n'.join(said))

    def test_ps_and_pgrep_list_this_pcs_own_programs_and_kill_reaches_no_other(self):
        child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)  # a program of the walk'])
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)
        mine = {number: words for number, _, words in standins.programs()}
        self.assertIn(child.pid, mine)
        self.assertNotIn(os.getpid(), mine, 'the one that asks is not in its own list')
        self.assertNotIn(1, mine)
        with mock.patch('builtins.print') as printed:
            self.assertEqual(standins.pgrep(['-af', 'a program of the walk']), 0)
        self.assertTrue(printed.call_args[0][0].startswith(f'{child.pid} '), printed.call_args)
        self.assertEqual(standins.pgrep(['-f', 'no such program anywhere on this made-up PC']), 1)
        self.assertEqual(standins.ps(['aux']), 0)
        self.assertEqual(standins.ps(['-p', '1']), 1)
        with mock.patch.object(os, 'kill', side_effect=AssertionError('a program outside the PC was signalled')):
            self.assertEqual(standins.kill(['-INT', '1']), 1)
            self.assertEqual(standins.kill(['-9', str(os.getppid())]), 1)
            self.assertEqual(standins.kill([]), 2)
            self.assertEqual(standins.kill(['-NOSUCH', str(child.pid)]), 2)
        self.assertEqual(standins.kill(['-TERM', str(child.pid)]), 0)
        self.assertEqual(child.wait(timeout=30), -__import__('signal').SIGTERM)
        self.assertEqual(standins.systemctl(['--version']), 0)


class OutsideThePCTests(OnAMadeUpPC):
    def test_a_word_of_the_real_home_is_the_pcs_own_home_and_the_checkout_stays(self):
        real = str(Path.home())
        said = []
        command = ['rm', '-r', f'{real}/.local/state/rgb', f'{real}/Desktop', str(ROOT / 'deploy'), real, '--flag']
        changed = walk.own_home(self.folder, command, str(ROOT), said.append)
        mine = str(self.folder / 'home')
        self.assertEqual(changed, ['rm', '-r', f'{mine}/.local/state/rgb', f'{real}/Desktop', str(ROOT / 'deploy'), mine, '--flag'])
        self.assertEqual(len(said), 2)

    def test_a_file_of_the_real_pcs_own_setup_that_changed_is_said(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (home / '.local' / 'state' / 'rgb').mkdir(parents=True)
        (home / '.local' / 'state' / 'rgb' / 'config.json').write_text('{}')
        with mock.patch.dict(os.environ, {'HOME': str(home)}):
            (self.folder / 'real-pc.json').write_text(__import__('json').dumps(walk._real()))
            said = []
            walk.watch(self.folder, said.append)
            self.assertEqual(said, [])
            (home / '.local' / 'state' / 'rgb' / 'config.json').write_text('{"parts": ["icue-link-hub"]}')
            walk.watch(self.folder, said.append)
        self.assertEqual(len(said), 1)
        self.assertIn('~/.local/state/rgb/config.json on the REAL PC is not as it was', said[0])

    def test_a_command_gets_nothing_of_the_desktops_session_and_the_stand_ins_first(self):
        with mock.patch.dict(os.environ, {'DBUS_SESSION_BUS_ADDRESS': 'unix:path=/run/user/1/bus', 'XDG_STATE_HOME': '/elsewhere'}):
            env = walk.environment(self.folder)
        self.assertNotIn('DBUS_SESSION_BUS_ADDRESS', env)
        self.assertNotIn('XDG_STATE_HOME', env, "the PC's folders are under its home, as on a real PC")
        self.assertEqual(env['HOME'], str(self.folder / 'home'))
        self.assertEqual(env['PATH'].split(os.pathsep)[:2], [str(WALK / 'bin'), str(self.folder / 'shims')])
        self.assertEqual((env['PYTHONPATH'], env['WALK_PC']), (str(WALK / 'site'), str(self.folder)))

    @unittest.skipIf(os.environ.get('RGB_SANDBOX'), 'a PC of its own cannot be started inside the one a test already runs in '
                                                    '(by hand, outside the sandbox: python3 -m unittest discover -s tests -p test_walk.py)')
    def test_a_command_runs_in_the_pc_and_sees_its_sys_and_no_device(self):
        folder = Path(tempfile.mkdtemp(prefix='walk-test-', dir='/tmp'))
        self.addCleanup(__import__('shutil').rmtree, folder, True)
        folder.rmdir()
        walk.make(folder)
        token = madeup.read(folder)['token']
        done = subprocess.run([sys.executable, str(WALK / 'pc.py'), str(folder), '--', 'sh', '-c',
                               'cat /sys/.walk-pc; ls /dev | tr "\\n" " "; echo; ls /sys/class/hidraw; ls /etc/udev/rules.d | wc -l'],
                              capture_output=True, text=True, timeout=120, cwd=ROOT)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.split()[0], token)
        self.assertNotIn('hidraw', done.stdout.splitlines()[1], 'the PC of its own has no node of the real PC')
        self.assertNotIn('i2c', done.stdout.splitlines()[1])
        self.assertEqual(done.stdout.splitlines()[2:], ['hidraw8', 'hidraw9', '0'], "its own /sys, and no rule of the real PC's")


if __name__ == '__main__':
    unittest.main()
