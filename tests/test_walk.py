"""tools/walk: the made-up PC that SETUP.md is walked on (tools/walk/README.md).

What can be held here, inside the test sandbox: the PC's facts and folders (`--make`,
`--person`), the hub file's Linux door pointed at them in this very program
(tools/walk/site/walk_inside.py), the made-up hub's answers through the hub file's own
Hub, what `--seen` says of what the hub was sent, and the stand-ins.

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

from ledlab import kinds, machine  # noqa: E402

LINUX = sys.platform.startswith('linux')
HUB = madeup.SERIAL[:4]


def _forget(*names):
    """A file that was loaded is loaded anew at its next import, here and in its package."""
    import ledlab
    for name in names:
        sys.modules.pop(f'ledlab.{name}', None)
        if hasattr(ledlab, name):
            delattr(ledlab, name)


@unittest.skipUnless(LINUX, 'a walk is of the Linux path: the door, /sys and the PC of its own are Linux')
class OnAMadeUpPC(unittest.TestCase):
    """A made-up PC in a folder, and this program pointed at it as a program of a walk is."""

    has = {}

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'pc'
        madeup.make(self.folder, **self.has)
        walk_inside.install(self.folder)
        _forget('linkhub')
        self.addCleanup(self.leave)
        self.linkhub = importlib.import_module('ledlab.linkhub')
        self.said = []

    def leave(self):
        walk_inside.uninstall()
        _forget('linkhub')

    def front(self, *words):
        """python3 -m ledlab.linkhub WORDS, in this program: (exit code, what it said)."""
        self.said = []
        return self.linkhub.main(list(words), say=self.said.append), '\n'.join(self.said)

    def seen(self):
        return '\n'.join(madeup.seen(self.folder, link=self.linkhub, kinds=kinds, machine=machine))

    def hub(self, **more):
        return self.linkhub.Hub(self.linkhub.door(HUB), pump=70, listen=0, sleep=lambda seconds: None, **more)


class MakeTests(OnAMadeUpPC):
    def test_the_pc_has_a_hub_of_four_fans_no_cooler_no_hub_service_and_a_user_who_may_not_open_it(self):
        pc = madeup.read(self.folder)
        self.assertEqual(madeup.plugged(pc), {1: (1, 0), 2: (2, 0), 3: (15, 0), 4: (1, 0)})
        self.assertEqual((pc['service'], pc['rule'], pc['usb']), (False, False, []))
        self.assertEqual(list(self.linkhub.LinuxDoor.find()), [madeup.SERIAL])
        self.assertEqual(self.linkhub.LinuxDoor.find()[madeup.SERIAL], str(madeup.node_of(self.folder)))
        self.assertFalse(os.access(madeup.node_of(self.folder), os.R_OK | os.W_OK))
        self.assertEqual(sorted(pc['truth']), [f'{HUB}-{channel}' for channel in (1, 2, 3, 4)])

    def test_every_place_of_the_truth_is_one_of_its_case_and_a_qx_sits_square(self):
        pc = madeup.read(self.folder)
        for device, truth in pc['truth'].items():
            self.assertIn(truth['place'], kinds.CASES[pc['case']], device)
        for channel in (1, 4):                      # a QX's true turn is its datum or a quarter more (kinds.py)
            self.assertEqual((pc['truth'][f'{HUB}-{channel}']['turn'] - kinds.KINDS['qx'].datum) % 90, 0)

    def test_a_pc_is_made_once_in_a_folder_of_its_own(self):
        with self.assertRaises(madeup.Wrong):
            madeup.make(self.folder)

    def test_a_folder_in_the_home_or_in_the_checkout_is_refused_before_anything_is_made(self):
        for folder in (Path.home() / 'walk-pc', ROOT / 'walk-pc', Path('/run/walk-pc')):
            with self.assertRaises(walk.Refused):
                walk.make(folder, start=False)
            self.assertFalse(folder.exists())

    def test_the_tools_make_writes_a_stand_in_that_says_no_for_every_program_the_sandbox_names(self):
        folder = self.folder.with_name('second')
        walk.make(folder, ['--cooler', '--rule'], start=False)
        self.assertEqual(madeup.plugged(madeup.read(folder))[madeup.COOLER_AT], madeup.TITAN)
        self.assertTrue(madeup.read(folder)['rule'])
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
        madeup.person(self.folder, 'rule-installed')
        self.assertEqual((rules / '70-rgb-hub.rules').read_bytes(), (ROOT / 'deploy' / '70-rgb-hub.rules').read_bytes())
        madeup.person(self.folder, 'hardware-rule-installed')
        said = (rules / '99-rgb-app.rules').read_text()
        self.assertNotIn('openlinkhub', said)
        self.assertNotIn('@GROUP@', said)
        self.assertIn('ATTRS{idProduct}=="2b0c", ENV{ID_USB_INTERFACE_NUM}=="01"', said)
        madeup.person(self.folder, 'rule-removed')
        # the rule for the other devices gives the hub's control interface to the user's group, as on a real PC:
        # with it in place the user may open the hub without the hub's own rule, and without both they may not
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
        for fact in ('rule-installed', 'hardware-rule-installed', 'rule-removed'):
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


class PersonTests(OnAMadeUpPC):
    def test_the_rule_put_in_place_lets_the_user_open_the_hub_and_taken_away_no_longer(self):
        self.assertIn('the user may open the hub now', madeup.person(self.folder, 'rule-installed'))
        self.assertTrue(madeup.read(self.folder)['rule'])
        self.assertTrue(os.access(madeup.node_of(self.folder), os.R_OK | os.W_OK))
        madeup.person(self.folder, 'rule-removed')
        self.assertFalse(os.access(madeup.node_of(self.folder), os.R_OK | os.W_OK))

    def test_a_fact_nobody_knows_changes_nothing(self):
        with self.assertRaises(madeup.Wrong):
            madeup.person(self.folder, 'password-typed')
        with self.assertRaises(madeup.Wrong):
            madeup.person(self.folder, 'service-off')       # no hub service runs here

    def test_the_tool_lists_the_facts_and_what_was_asked_of_root(self):
        said = []
        self.assertEqual(walk.person(self.folder, None, said.append), 0)
        for fact in madeup.FACTS:
            self.assertIn(fact, '\n'.join(said))
        self.assertIn('may not open the hub', '\n'.join(said))
        self.assertIn('Nothing was asked of sudo', '\n'.join(said))


class DoorTests(OnAMadeUpPC):
    def test_without_the_rule_the_door_refuses_in_its_own_words_and_the_hub_hears_nothing(self):
        code, said = self.front('ask', '--listen', '0')
        self.assertEqual(code, 2)
        self.assertIn('this user may not open hub', said)
        self.assertIn('deploy/70-rgb-hub.rules', said)
        self.assertFalse((self.folder / 'hub.log').exists())

    def test_a_hub_that_drives_itself_gives_its_firmware_and_does_not_say_what_is_plugged_in(self):
        madeup.person(self.folder, 'rule-installed')
        code, said = self.front('ask', '--listen', '0')
        self.assertEqual(code, 0)
        self.assertIn('firmware 4.1.656', said)
        self.assertIn('the hub did not say what is plugged in', said)

    def test_one_colour_takes_it_and_hands_it_back_and_then_it_says_what_is_plugged_in(self):
        madeup.person(self.folder, 'rule-installed')
        code, said = self.front('colour', '--hub', HUB, '--rgb', '255,0,0', '--seconds', '0.3', '--listen', '0')
        self.assertEqual(code, 0, said)
        self.assertIn('taken: 94 lights on 4 devices', said)
        self.assertIn('handed back', said)
        log = (self.folder / 'hub.log').read_text()
        self.assertIn('every light red (255, 0, 0)', log)
        self.assertIn('handed back: the hub drives itself', log)
        self.assertIn('The hub drives itself', self.seen())
        code, said = self.front('ask', '--listen', '0')         # driven a moment ago: it answers all of it
        self.assertIn('channel  1: iCUE LINK QX RGB (kind 1, model 0), 34 lights', said)
        self.assertIn('channel  3: iCUE LINK RX RGB (kind 15, model 0), 8 lights', said)

    def test_two_doors_never_hold_the_one_hub_and_the_pc_says_who_has_it(self):
        madeup.person(self.folder, 'rule-installed')
        first = self.linkhub.LinuxDoor(HUB)
        node = str(madeup.node_of(self.folder))
        held = self.linkhub.LinuxDoor.held(node)
        self.assertEqual(len(held), 1)
        self.assertIn(f'another program has it open for writing', held[0])
        self.assertIn(f'process {os.getpid()})', held[0])
        with self.assertRaises(self.linkhub.Held):
            self.linkhub.LinuxDoor(HUB)
        first.close()
        self.assertEqual(self.linkhub.LinuxDoor.held(node), [])
        self.assertFalse((self.folder / 'pc' / 'proc' / str(os.getpid())).exists())
        self.linkhub.LinuxDoor(HUB).close()

    def test_the_lock_on_the_node_is_one_every_program_of_the_walk_shares(self):
        import fcntl
        madeup.person(self.folder, 'rule-installed')
        door = self.linkhub.LinuxDoor(HUB)
        other = os.open(madeup.node_of(self.folder), os.O_RDWR)     # as another program's door would hold the node's own file
        try:
            with self.assertRaises(BlockingIOError):
                walk_inside._flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
            door.close()
            walk_inside._flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
        finally:
            os.close(other)

    def test_no_path_but_the_made_up_hubs_own_node_is_ever_opened(self):
        madeup.person(self.folder, 'rule-installed')
        for path in ('/dev/hidraw0', '/dev/i2c-0', str(self.folder / 'pc' / 'dev' / 'hidraw9')):
            with self.assertRaises(FileNotFoundError):
                self.linkhub.LinuxDoor._open(path, os.O_RDWR)

    def test_the_file_run_as_the_program_itself_sees_the_same_pc(self):
        # `python3 -m ledlab.linkhub` runs the hub file under another name than an import gives it.
        madeup.person(self.folder, 'rule-installed')
        env = dict(os.environ, WALK_PC=str(self.folder),
                   PYTHONPATH=os.pathsep.join(filter(None, [str(WALK / 'site'), os.environ.get('PYTHONPATH')])))
        done = subprocess.run([sys.executable, '-m', 'ledlab.linkhub', 'ask', '--listen', '0'], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn(f'=== hub {HUB}...', done.stdout)
        self.assertIn('firmware 4.1.656', done.stdout)


class ServiceTests(OnAMadeUpPC):
    has = {'service': True, 'rule': True}

    def test_a_hub_service_on_the_pc_holds_the_hub_and_nothing_of_it_is_opened(self):
        code, said = self.front('ask', '--listen', '0')
        self.assertEqual(code, 2)
        self.assertIn("is another program's on this PC, and nothing of it was opened", said)
        self.assertIn('the hub service runs here (OpenLinkHub, process 1963)', said)
        self.assertIn('the hub service is set to start with this PC', said)

    def test_the_look_for_the_parts_says_who_holds_the_hub_and_asks_that_program_nothing(self):
        """python3 -m ledlab.found's own look for the hub on this made-up PC: the hub is
        plugged in, the hub service is named as its holder, and with no record of the
        app's own the twelve fans are not found. Nothing stands in for that program's
        list, and the walk watches no file of the app's that would ask for it."""
        from ledlab import found
        hubs = found.link_hubs()
        self.assertEqual(len(hubs), 1)
        self.assertIn('the hub service runs here (OpenLinkHub, process 1963)', hubs[0])
        verdict, why = found.own_hubs(lambda: hubs)
        self.assertEqual(verdict, found.NOT_FOUND)
        self.assertIn('"hubs" is not for this PC while that stands', why)
        when, entries, trouble = found.the_hub(lambda: hubs, lambda: found.hub_record(self.folder / 'home' / 'no-record.json'))
        self.assertEqual((when, entries), (None, None))
        self.assertIn('the app has not written down what is on it yet', trouble)
        self.assertEqual(walk_inside.WATCHED, {'ledlab.linkhub': '_door'})

    def test_closed_for_good_it_holds_nothing(self):
        madeup.person(self.folder, 'service-off')
        self.assertEqual(self.front('ask', '--listen', '0')[0], 0)
        from ledlab import found
        self.assertEqual(found.link_hubs(), [[]])


class SeenTests(OnAMadeUpPC):
    has = {'rule': True}

    def row(self, found):
        return [(madeup.name(device.channel), device.lights, kinds.kind_of(device.kind, device.lights)) for device in found if device.lights]

    def test_before_anything_was_sent_the_hub_drives_itself(self):
        self.assertIn('never been spoken to', self.seen())

    def test_the_fans_as_they_were_told_and_one_colour_on_every_light(self):
        with self.hub() as hub:
            hub.start()
            hub.set_speeds(dict.fromkeys((1, 2, 3, 4), 50))
            hub.paint((128, 112, 96))
            seen = self.seen()
            self.assertIn('A program drives the hub', seen)
            self.assertIn('Fans: every fan at 50 %.', seen)
            self.assertIn('Lights: every light soft white (128, 112, 96)', seen)
            self.assertEqual(hub.table(self.linkhub.SPEEDS), {**dict.fromkeys(range(26)), **dict.fromkeys((1, 2, 3, 4), 1000)})
            hub.set_speeds({2: 5})                  # under the floor: the hub file sends 20
            self.assertIn(f'{HUB}-2 at 20 %', self.seen())
        self.assertIn('The hub drives itself', self.seen())

    def test_one_device_lit_is_named_with_where_it_really_sits(self):
        with self.hub() as hub:
            row = self.row(hub.start())
            order = {'picture': 'one', 'device': f'{HUB}-3', 'colour': (255, 255, 255)}
            hub.show(machine.picture(order, row, [name for name, _, _ in row]))
            seen = self.seen()
        self.assertIn(f'{HUB}-3 alone is lit, all of it white (255, 255, 255); every other light is dark', seen)
        self.assertIn(f'{HUB}-3 really sits at top-1 (the top, 1 the one nearest the front)', seen)
        self.assertIn('it blows out of the case', seen)

    def split(self, hub, row, device, place, facing, turn):
        """The split picture as the app sends it for an entry (machine.sits gives the same from a map)."""
        way = machine.runs(kinds.CASES['plain'][place].out, facing)
        hub.show(machine.picture({'picture': 'split', 'device': device, 'sits': ((device, turn, way),)}, row, [name for name, _, _ in row]))
        return self.seen()

    def test_the_split_picture_is_right_only_for_the_entry_that_is_the_truth(self):
        with self.hub() as hub:
            row = self.row(hub.start())
            for channel, truth in sorted(madeup.TRUTH.items())[:4]:
                device = madeup.name(channel)
                right = self.split(hub, row, device, truth['place'], truth['facing'], truth['turn'])
                self.assertIn('That is how a right entry looks.', right, device)
                self.assertNotIn('Not as a right entry looks.', right, device)
                turned = self.split(hub, row, device, truth['place'], truth['facing'], (truth['turn'] + 90) % 360)
                self.assertNotIn('That is how a right entry looks.', turned, device)
                other = 'out' if truth['facing'] == 'in' else 'in'
                flipped = self.split(hub, row, device, truth['place'], other, truth['turn'])
                self.assertIn("toward nine o'clock", flipped, device)
                self.assertNotIn('That is how a right entry looks.', flipped, device)

    def test_a_fan_that_lies_flat_is_read_with_the_front_at_twelve(self):
        with self.hub() as hub:
            row = self.row(hub.start())
            seen = self.split(hub, row, f'{HUB}-3', 'top-1', 'in', 0)
        self.assertIn("with the case's front at twelve o'clock and the glass side at three", seen)

    def test_a_theme_is_moving_colours_and_the_log_has_a_line_a_second_while_frames_come(self):
        now = [1000.0]
        made = madeup.Hub(self.folder, self.linkhub, clock=lambda: now[0], wait=lambda seconds: None)
        made.send(self.linkhub.packet(self.linkhub.SOFTWARE))
        for tick in range(30):                      # three seconds, ten different pictures in each
            now[0] = 1000.0 + tick / 10
            (packet,) = self.linkhub.colour_packets(b''.join(bytes((tick, light, 255 - tick)) for light in range(94)))
            made.send(packet)
        seen = '\n'.join(madeup.seen(self.folder, now=now[0], link=self.linkhub, kinds=kinds, machine=machine))
        self.assertIn('Lights: moving colours on every device (94 lights; frames in the last second: 10)', seen)
        log = (self.folder / 'hub.log').read_text().splitlines()
        self.assertEqual(sum('moving colours' in line for line in log), 2, log)
        self.assertIn('taken', log[0])

    def test_a_hub_that_hears_nothing_for_half_a_minute_takes_itself_back(self):
        now = [5000.0]
        made = madeup.Hub(self.folder, self.linkhub, clock=lambda: now[0], wait=lambda seconds: None)
        made.send(self.linkhub.packet(self.linkhub.SOFTWARE))
        later = lambda seconds: '\n'.join(madeup.seen(self.folder, now=5000.0 + seconds, link=self.linkhub, kinds=kinds, machine=machine))
        self.assertIn('A program drives the hub', later(29))
        self.assertIn('The hub drives itself', later(31))
        now[0] = 5031.0                             # and the hub itself, at the next packet it is sent
        reply = self.linkhub.read_reply(madeup.Hub(self.folder, self.linkhub, clock=lambda: now[0]).send(
            self.linkhub.packet(self.linkhub.OPEN_COLOURS, bytes((self.linkhub.COLOURS,)))))
        self.assertFalse(reply.ok, 'colours go only to a hub that is driven')

    def test_minutes_after_a_hand_back_it_no_longer_says_what_is_plugged_in(self):
        now = [9000.0]
        made = madeup.Hub(self.folder, self.linkhub, clock=lambda: now[0])
        made.send(self.linkhub.packet(self.linkhub.SOFTWARE))
        made.send(self.linkhub.packet(self.linkhub.HANDBACK))
        opened = lambda: self.linkhub.read_reply(made.send(self.linkhub.packet(self.linkhub.OPEN, bytes((self.linkhub.LIST,))))).ok
        now[0] += madeup.LATELY - 1
        self.assertTrue(opened())
        now[0] += 2
        self.assertFalse(opened())


class CoolerAndUnknownTests(OnAMadeUpPC):
    has = {'cooler': True, 'unknown': True, 'rule': True}

    def test_the_cooler_is_a_pump_with_a_coolant_and_the_unknown_thing_is_of_no_kind_the_hub_file_has(self):
        with self.hub() as hub:
            found = {device.channel: device for device in hub.start()}
            self.assertTrue(found[madeup.COOLER_AT].pump)
            self.assertFalse(found[madeup.UNKNOWN_AT].known)
            self.assertNotIn(found[madeup.UNKNOWN_AT].kind, self.linkhub.KINDS)
            self.assertEqual(hub.table(self.linkhub.TEMPERATURES)[madeup.COOLER_AT], 31.5)
            seen = self.seen()
        self.assertIn(f'Pump: {HUB}-{madeup.COOLER_AT} at 70 %.', seen)
        self.assertIn(f'channel {madeup.UNKNOWN_AT} (kind 42), a kind no table has', seen)


class StandInTests(OnAMadeUpPC):
    def setUp(self):
        super().setUp()
        self.home = self.folder / 'home'
        self.enterContext(mock.patch.dict(os.environ, {'WALK_PC': str(self.folder), 'HOME': str(self.home)}))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))        # what a stand-in says to whoever typed it
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_sudo_and_udevadm_run_nothing_and_write_down_what_they_were_asked(self):
        with mock.patch.object(subprocess, 'Popen', side_effect=AssertionError('a stand-in for root started a program')):
            self.assertEqual(standins.sudo(['cp', 'deploy/70-rgb-hub.rules', '/etc/udev/rules.d/70-rgb-hub.rules']), 1)
            self.assertEqual(standins.udevadm(['control', '--reload-rules']), 1)
            self.assertEqual(standins.systemctl(['restart', 'OpenLinkHub']), 1)     # the system's own: the person's
        asked = (self.folder / 'asked-of-root.log').read_text().splitlines()
        self.assertEqual(len(asked), 3)
        self.assertTrue(asked[0].endswith('sudo cp deploy/70-rgb-hub.rules /etc/udev/rules.d/70-rgb-hub.rules'), asked[0])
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

    def test_outside_a_walk_a_stand_in_does_nothing(self):
        with mock.patch.dict(os.environ, {'WALK_PC': ''}):
            self.assertEqual(standins.sudo(['true']), 1)
            self.assertEqual(standins.systemctl(['--user', 'start', 'rgb-app']), 1)
        self.assertFalse((self.folder / 'asked-of-root.log').exists())

    def test_systemctl_starts_and_stops_what_a_unit_file_names_and_journalctl_reads_what_it_wrote(self):
        units = self.home / '.config' / 'systemd' / 'user'
        units.mkdir(parents=True)
        told = self.folder / 'tmp' / 'up'            # the unit's program says here that it has written its line: nothing waits by a clock
        os.mkfifo(told)
        (units / 'walk-test.service').write_text(
            f'[Service]\nWorkingDirectory=%h\nEnvironment=SAID=hello\nEnvironment=UP={told}\n'
            f"ExecStart={sys.executable} -c \"import os, time; print(os.environ['SAID'], os.getcwd(), flush=True); "
            "open(os.environ['UP'], 'w').close(); time.sleep(60)\"\n")
        self.addCleanup(standins.systemctl, ['--user', 'stop', 'walk-test'])
        self.assertEqual(standins.systemctl(['--user', 'is-active', 'walk-test']), 3)
        self.assertEqual(standins.systemctl(['--user', 'enable', '--now', 'walk-test']), 0)
        self.assertEqual(standins.systemctl(['--user', 'is-active', 'walk-test']), 0)
        self.assertEqual(standins.systemctl(['--user', 'is-enabled', 'walk-test.service']), 0)
        pid = int((self.folder / 'systemd' / 'walk-test.pid').read_text())
        with open(told) as up:                      # opens when the program has opened its end, and ends when it closed it
            up.read()
        with mock.patch('builtins.print') as printed:
            self.assertEqual(standins.journalctl(['--user', '-u', 'walk-test', '-n', '50']), 0)
        self.assertIn(f'hello {self.home}', printed.call_args[0][0])
        self.assertEqual(standins.systemctl(['--user', 'disable', '--now', 'walk-test']), 0)
        os.waitpid(pid, 0)
        self.assertEqual(standins.systemctl(['--user', 'is-active', 'walk-test']), 3)
        self.assertEqual(standins.systemctl(['--user', 'is-enabled', 'walk-test']), 1)
        self.assertEqual(standins.systemctl(['--user', 'start', 'no-such-unit']), 5)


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
            (home / '.local' / 'state' / 'rgb' / 'config.json').write_text('{"parts": ["hubs"]}')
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
