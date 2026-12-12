"""The made-up PC of a walk: what it has, the folders that say so, its hub, and what that hub was sent.

docs/WALK.md says what a walk is for: trying SETUP.md end to end on a PC that does
not exist. This file is that PC. Nothing in it is a real device, a real serial or a real
address, and nothing in it opens anything outside the folder it is given.

    make(folder, ...)       the PC, once: its facts (pc.json) and the folders made from them
    person(folder, fact)    one thing only the person does (the rule file put in place, ...)
    Hub, Node               its iCUE LINK hub, for one process at a time: what a hub answers
    Chip                    with `plug`, in place of a hub: the board's light chip, with fans chained
                            on its second plug, for whoever has its node open: what it was sent
    seen(folder)            what the hub, or the chip's plug, was last sent, in plain words, for
                            whoever plays the person

The folder:

    pc.json                 the facts: what is on the hub, which USB devices are plugged in, whether
                            a hub service runs, whether the user may open the hub, and the truth
                            (where each fan really sits, which nobody but the person can see)
    pc/sys                  what this PC says of itself, laid out as Linux lays /sys out: the hub
                            and the USB devices by their ids, the board's name, and empty folders
                            where a PC has graphics cards, monitors, sensors and a memory bus
    pc/proc, pc/units       what runs on it and what is set to start with it (the hub service, or not)
    pc/dev                  the hub's node: a plain file. Nobody may open it until the rule is in place
    pc/cpuinfo              the processor's name
    pc/etc/udev/rules.d     its udev rules: none, until the person has put one in place
    pc/opt, pc/passwd, pc/group, pc/dpkg-status, pc/empty, pc/nothing
                            what stands, on this PC, where the real one would give its own lighting
                            programs away: a hub service's folder or none, the real lists of users and
                            of packages without those programs, an empty folder, a file that is no program
    pc/covers.json          which of these stands where, for tools/walk/inside.py to put in place
    pc/hub.json             the hub as it stands: who drives it, its fans' speeds, its last picture
    hub.log                 a line whenever that changes, and one a second while frames come
    pc/chip.json, chip.log  the same of the board's light chip, on a PC made with `plug`: which of
                            its plugs' own engines are off, and what its second plug shows

The hub answers as the real ones were heard to (docs/windows/hub.md, and the hub file's own
tests, which say which replies were heard and which are built): its firmware always; what
is plugged in, its speeds and its temperatures only while a program drives it or did in the
last minutes; a colour frame in about 8 ms. Its fans turn as they were last told. It keeps
that between two programs in pc/hub.json, since each program has a hub object of its own.

Stdlib only. The hub file's own words for a packet (its commands, its places) are handed in
by whoever makes a Hub, so this file and the hub file cannot drift apart.
"""
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import threading
import time

SERIAL = 'C0DEMADEUPSERIALOFTHEWALKSHUB099'      # made up, at a real serial's length
HUB_IDS = ('1b1c', '0c3f')
FIRMWARE = (4, 1, 656)                            # as real hubs said
# kind and model, as a hub's list gives them (orchestratorgb/devices/linkhub.py, KINDS)
QX, LX, RX, TITAN, NEVER_HEARD_OF = (1, 0), (2, 0), (15, 0), (17, 2), (42, 0)
FANS = {1: QX, 2: LX, 3: RX, 4: QX}               # four fans and no liquid cooler: what most people have
COOLER_AT, UNKNOWN_AT = 13, 5
# With `plug`: no hub at all, and the board's light chip (its USB ids, as it8297.py and found.py know it) with three
# fans chained on its second plug, nearest the plug first, each (how many lights, its size): what the person writes into
# the config's chain. Nothing on the PC says it. Their names on the map are the plug's letters and their number.
CHIP_IDS = ('048d', '8297')
CHAIN = ((24, 120), (24, 120), (16, 140))
PLUG = '8297'
CHIP_PLUG_DATA, CHIP_MASK, CHIP_COUNTS = 0x59, 0x32, 0x34    # the chip's own words for the plug's pipe, its engines and its plugs' classes
PLUG_MASK = 0x02
KEYBOARD = (('1b1c', '2b0c', 'the GALLEON 100 SD keyboard'), ('1b1c', '2b18', "that keyboard's Stream Deck"))
BOARD, PROCESSOR = 'WALK B650 MADE-UP', 'Made-up Processor 8-Core'
# The hub's own description of its reports, as a real hub's control interface gives it:
# 512 bytes in, 512 out, no report number (tests/test_linkhub_linux.py, DESCRIPTION).
DESCRIPTION = bytes.fromhex('0642ff0901a10109011580257f7508960002810209011580257f75089600029102c0')
SERVICE, SERVICE_PID = 'OpenLinkHub', 1963        # the hub service, as a PC knows it

# Where each fan really sits on this PC, which only the person can see: the case is one
# nobody has drawn (so `plain`), and these are that case's places (orchestratorgb/map/kinds.py).
TRUTH = {1: {'place': 'front-1', 'facing': 'in', 'turn': 225, 'air': 'intake'},
         2: {'place': 'front-2', 'facing': 'in', 'turn': 90, 'air': 'intake'},
         3: {'place': 'top-1', 'facing': 'in', 'turn': 0, 'air': 'exhaust'},
         4: {'place': 'rear-1', 'facing': 'in', 'turn': 135, 'air': 'exhaust'},
         COOLER_AT: {'place': 'cpu', 'facing': 'out', 'turn': 0, 'air': None}}
# ... and each fan on the plug, by its number along the chain
PLUG_TRUTH = {1: {'place': 'front-1', 'facing': 'out', 'turn': 60, 'air': 'intake'},
              2: {'place': 'front-2', 'facing': 'out', 'turn': 210, 'air': 'intake'},
              3: {'place': 'rear-1', 'facing': 'in', 'turn': 90, 'air': 'exhaust'}}
CASE = 'plain'

FACTS = {'hardware-rule-installed': 'sudo bash deploy/install-hardware.sh was run',
         'hardware-rule-removed': 'that rule file was taken away again',
         'service-off': 'the hub service was closed for good: it neither runs nor starts with the PC'}

LATELY = 360.0              # seconds after a hand-back in which a hub still says what is plugged in (about six minutes)
TAKES_BACK = 30.0           # seconds of silence after which a hub that was taken drives itself again
STANDS = 2.0                # seconds after the last frame on the chip's plug from which its lights stand still: the chip keeps the last one
FRAME_TAKES = 0.008         # seconds a hub takes over one colour frame: real ones took 117 to 127 a second
REPORT = 512


class Wrong(Exception):
    """What cannot be done with this folder, in words."""


def name(channel):
    return f'{SERIAL[:4]}-{channel}'


def plug_name(number):
    """A fan on the chip's plug, by its number along the chain (plug_fans.names)."""
    return f'{PLUG}-{number}'


# The facts and the folders ---------------------------------------------------------------

def read(folder):
    try:
        return json.loads((Path(folder) / 'pc.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise Wrong(f'{folder} is no made-up PC yet: python3 tools/walk/pc.py {folder} --make') from None


def _write(folder, pc):
    path = Path(folder) / 'pc.json'
    new = path.with_name('pc.json.new')
    new.write_text(json.dumps(pc, indent=1) + '\n', encoding='utf-8')
    os.replace(new, path)


def make(folder, cooler=False, unknown=False, keyboard=False, service=False, rule=False, plug=False):
    """Make the PC in `folder`, which must be empty or not there. The facts come back. With
    `plug` it has no hub: its fans are chained on the board light chip's second plug."""
    folder = Path(folder)
    if folder.exists() and any(folder.iterdir()):
        raise Wrong(f'{folder} is not empty: a PC is made once, in a folder of its own')
    if plug and (cooler or unknown):
        raise Wrong('a cooler and a thing of a kind no table has are on a hub, and a PC made with plug has none')
    devices = {} if plug else dict(FANS)
    if cooler:
        devices[COOLER_AT] = TITAN
    if unknown:
        devices[UNKNOWN_AT] = NEVER_HEARD_OF
    truth = {name(channel): entry for channel, entry in TRUTH.items() if channel in devices and devices[channel] != NEVER_HEARD_OF}
    if plug:
        truth.update({plug_name(number): entry for number, entry in PLUG_TRUTH.items()})
    pc = {'token': secrets.token_hex(8), 'serial': SERIAL,
          'hub': {str(channel): list(kind) for channel, kind in sorted(devices.items())},
          'chain': [list(fan) for fan in CHAIN] if plug else [],
          'usb': [list(device) for device in KEYBOARD] if keyboard else [],
          'service': bool(service), 'hardware_rule': bool(rule),
          'board': BOARD, 'processor': PROCESSOR, 'case': CASE, 'truth': truth}
    for each in ('pc', 'home', 'runtime', 'tmp', 'cache', 'shims', 'systemd'):
        (folder / each).mkdir(parents=True, exist_ok=True)
    _write(folder, pc)
    lay(folder, pc)
    return pc


def _text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='ascii')


def _usb(sys, number, vendor, product, serial, said, descriptions, uevents=()):
    """One USB device as /sys lays it out: the device with its ids, an interface for each
    description, under each its HID device with the node's name, and the names by which
    the rest of /sys reaches them. Links are relative, so the folder reads the same
    wherever it is seen from. The first node's name comes back."""
    usb = sys / 'devices' / 'usb1' / f'1-{number}'
    _text(usb / 'idVendor', vendor + '\n')
    _text(usb / 'idProduct', product + '\n')
    _text(usb / 'product', said + '\n')
    if serial:
        _text(usb / 'serial', serial + '\n')
    (sys / 'bus' / 'usb' / 'devices').mkdir(parents=True, exist_ok=True)
    os.symlink(f'../../../devices/usb1/1-{number}', sys / 'bus' / 'usb' / 'devices' / f'1-{number}')
    for interface, description in enumerate(descriptions):
        node = f'hidraw{number + interface}'
        described = usb / f'1-{number}:1.{interface}' / f'0003:{vendor.upper()}:{product.upper()}.{number + interface:04X}'
        (described / 'hidraw' / node).mkdir(parents=True)
        _text(described.parent / 'bInterfaceNumber', f'{interface:02x}\n')
        (described / 'report_descriptor').write_bytes(description)
        _text(described / 'uevent', f'DRIVER=hid-generic\nHID_ID=0003:0000{vendor.upper()}:0000{product.upper()}\n'
                                    f'HID_NAME={said}\nHID_PHYS=usb-made-up-{number}/input{interface}\n')
        os.symlink('../..', described / 'hidraw' / node / 'device')
        (sys / 'class' / 'hidraw').mkdir(parents=True, exist_ok=True)
        os.symlink(f'../../devices/usb1/1-{number}/1-{number}:1.{interface}/{described.name}/hidraw/{node}', sys / 'class' / 'hidraw' / node)
    return f'hidraw{number}'


def node_of(folder):
    """The hub's node on this PC: a plain file in its own /dev."""
    return Path(folder) / 'pc' / 'dev' / 'hidraw8'


def chip_node(folder):
    """The board light chip's node on a PC made with `plug`: a plain file in its own /dev."""
    return Path(folder) / 'pc' / 'dev' / 'hidraw12'


# The names a PC's lighting and fan programs go by, in small letters, as a user, a package, a program or
# a file begins: what of the real PC a walk must not see (and of this project's own helpers, which a
# made-up PC has not).
LIGHTING = ('openlinkhub', 'openrgb', 'liquidctl', 'coolercontrol', 'ckb-next', 'icue', 'rgb-numpad', 'rgb-cardfans')
# Where a real PC keeps what would give them away, and what stands there on the made-up one: a folder of
# pc/ over each folder (`empty` holds nothing), a file of pc/ over each file. tools/walk/inside.py binds
# them, with /sys and the processor's name, for every program of the walk.
FOLDERS = {'/etc/udev/rules.d': 'etc/udev/rules.d', '/etc/systemd/system': 'units', '/opt': 'opt',
           '/usr/lib/udev/rules.d': 'empty', '/lib/udev/rules.d': 'empty', '/usr/lib/systemd/system': 'empty',
           '/lib/systemd/system': 'empty', '/usr/lib/systemd/user': 'empty', '/etc/systemd/user': 'empty',
           '/usr/share/applications': 'empty', '/usr/local/share/applications': 'empty'}
FILES = {'/etc/passwd': 'passwd', '/etc/group': 'group', '/var/lib/dpkg/status': 'dpkg-status'}
PROGRAM_FOLDERS = ('/usr/local/sbin', '/usr/local/bin', '/usr/sbin', '/usr/bin', '/sbin', '/bin')


def lighting(word, service=False):
    """Whether `word` names a lighting program of a real PC. The hub service's own name is
    none on a made-up PC that has a hub service."""
    word = word.lower()
    return any(word.startswith(each) for each in LIGHTING) and not (service and word.startswith('openlinkhub'))


def _keep(path, data):
    """`path` holds `data`, written into the file that is there: a file a running PC has bound
    somewhere stays that file."""
    data = data.encode() if isinstance(data, str) else data
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if path.read_bytes() == data:
            return
    except OSError:
        pass
    with open(path, 'wb') as file:
        file.write(data)


def _there(path, wanted, make):
    """`path` is there or is not, as `wanted` says; made by `make` when it must be."""
    if wanted and not (path.exists() or path.is_symlink()):
        path.parent.mkdir(parents=True, exist_ok=True)
        make(path)
    elif not wanted and (path.exists() or path.is_symlink()):
        shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink()


def _without(text, service, name_of):
    """The lines, or the blank-line-separated parts, of `text` that name no lighting program."""
    parts = text.split('\n\n') if name_of is _package else text.splitlines(keepends=True)
    kept = [part for part in parts if not lighting(name_of(part), service)]
    return ('\n\n' if name_of is _package else '').join(kept)


def _package(part):
    return next((line.split(':', 1)[1].strip() for line in part.splitlines() if line.startswith('Package:')), '')


def covers(folder, pc):
    """[(what of pc/, where it stands for every program of the walk)]: the made-up /sys and
    processor's name, and a made-up folder or file over each place where the real PC would
    give its own lighting programs away. Only places the real PC has are named, each once."""
    listed, seen = [('sys', '/sys'), ('cpuinfo', '/proc/cpuinfo')], set()
    for target, source in {**FOLDERS, **FILES}.items():
        real = os.path.realpath(target)
        if real not in seen and (os.path.isdir(target) if target in FOLDERS else os.path.isfile(target)):
            seen.add(real)
            listed.append((source, target))
    for place in PROGRAM_FOLDERS:
        try:
            names = sorted(os.listdir(place)) if os.path.realpath(place) not in seen else []
        except OSError:
            names = []
        seen.add(os.path.realpath(place))
        listed += [('nothing', f'{place}/{name}') for name in names if lighting(name, pc['service'])]
    return listed


def lay(folder, pc):
    """Write the folders that say what this PC is, from its facts. Everything is written in
    place and nothing is made anew that is there, so a PC that runs keeps what it has
    bound, and what a running program wrote (who has the hub open, the hub as it stands)
    is kept."""
    made = Path(folder) / 'pc'
    sys, proc, dev = made / 'sys', made / 'proc', made / 'dev'
    if not (sys / '.walk-pc').exists():             # what a PC is plugged into does not change: laid out once
        _text(sys / '.walk-pc', pc['token'] + '\n')
        for empty in ('bus/usb/devices', 'bus/pci/devices', 'bus/i2c/devices', 'class/hidraw', 'class/drm', 'class/hwmon'):
            (sys / empty).mkdir(parents=True, exist_ok=True)
        _text(sys / 'class' / 'dmi' / 'id' / 'board_name', pc['board'] + '\n')
        second = bytes.fromhex('0642ff0902a10109011580257f750895208102c0')       # a hub's other interface: 32 bytes in, none out
        if pc['hub']:
            _usb(sys, 8, *HUB_IDS, pc['serial'], 'iCUE LINK System Hub', (DESCRIPTION, second))
        if pc.get('chain'):                         # the board's light chip, whose plugs say nothing of what is on them
            _usb(sys, 12, *CHIP_IDS, None, 'ITE Device(8297)', (bytes(4),))
        for at, (vendor, product, said) in enumerate(pc['usb']):
            described = [bytes(4)] * 4
            if (vendor, product) == KEYBOARD[0][:2]:
                try:
                    from orchestratorgb.devices import galleon          # its command interface describes itself: the app refuses any other
                    described[1] = bytes(galleon.COMMAND_DOOR)
                except Exception:
                    pass
            _usb(sys, 20 + 4 * at, vendor, product, None, said, described)
    _keep(made / 'cpuinfo', f'processor\t: 0\nmodel name\t: {pc["processor"]}\n')
    (made / 'empty').mkdir(exist_ok=True)
    _keep(made / 'nothing', b'')
    (made / 'nothing').chmod(0o644)                 # over a lighting program of the real PC: a file that is no program

    # What runs here, and what starts with the PC: the hub service, or not. A program of the walk that has the
    # hub open writes its own folder beside these (tools/walk/site/walk_inside.py) and takes it away again.
    service, unit = pc['service'], f'{SERVICE}.service'
    _keep(proc / '1' / 'comm', 'systemd\n')
    _keep(proc / '1' / 'cmdline', b'/sbin/init\0')
    (proc / '1' / 'fd').mkdir(exist_ok=True)
    _keep(proc / 'net' / 'tcp', '  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n')
    _there(proc / str(SERVICE_PID), service, lambda path: (path.mkdir(), _text(path / 'comm', SERVICE + '\n'),
                                                              (path / 'cmdline').write_bytes(f'/opt/{SERVICE}/{SERVICE}\0'.encode())))
    _there(sys / 'fs' / 'cgroup' / 'system.slice' / unit, service, lambda path: _text(path / 'cgroup.procs', f'{SERVICE_PID}\n'))
    units = made / 'units'                          # the PC's /etc/systemd/system
    units.mkdir(exist_ok=True)
    _there(units / unit, service, lambda path: _text(path, f'[Unit]\nDescription=the hub service of a made-up PC\n\n[Service]\n'
                                                           f'ExecStart=/opt/{SERVICE}/{SERVICE}\nUser=openlinkhub\n\n[Install]\nWantedBy=multi-user.target\n'))
    _there(units / 'multi-user.target.wants' / unit, service, lambda path: os.symlink(f'/etc/systemd/system/{unit}', path))
    (made / 'opt').mkdir(exist_ok=True)
    _there(made / 'opt' / SERVICE, service, lambda path: (path.mkdir(), _text(path / SERVICE, '')))

    # Its udev rules: none until the person has put one in place; a hub service brings its own.
    rules, deploy = made / 'etc' / 'udev' / 'rules.d', Path(__file__).resolve().parents[2] / 'deploy'
    rules.mkdir(parents=True, exist_ok=True)
    _there(rules / '99-openlinkhub.rules', service, lambda path: _text(path, "# the hub service's own rule for its hub, on a made-up PC\n"))

    def hardware_rule(path):                        # as deploy/install-hardware.sh writes it: the user's own group, and the
        try:                                        # hub service's line only where the PC has a hub service
            import grp
            group = grp.getgrgid(os.getgid()).gr_name
        except (ImportError, KeyError):
            group = 'users'
        lines = (deploy / '99-rgb-app.rules').read_text().replace('@GROUP@', group).splitlines(keepends=True)
        path.write_text(''.join(line for line in lines if service or not ('openlinkhub' in line or line.startswith('# The hub service remains'))))
    _there(rules / '99-rgb-app.rules', pc['hardware_rule'], hardware_rule)

    # The real PC's own lists of users and of packages, without its lighting programs.
    for target, source, name_of in (('/etc/passwd', 'passwd', lambda line: line.split(':', 1)[0]),
                                    ('/etc/group', 'group', lambda line: line.split(':', 1)[0]),
                                    ('/var/lib/dpkg/status', 'dpkg-status', _package)):
        try:
            real = Path(target).read_text(encoding='utf-8', errors='surrogateescape')
        except OSError:
            continue
        _keep(made / source, _without(real, service, name_of).encode('utf-8', errors='surrogateescape'))
    _keep(made / 'covers.json', json.dumps(covers(folder, pc), indent=1) + '\n')

    dev.mkdir(exist_ok=True)
    for node, there in ((node_of(folder), bool(pc['hub'])), (chip_node(folder), bool(pc.get('chain')))):
        if there:
            node.touch()
            node.chmod(0o600 if may_open(pc) else 0o000)


def may_open(pc):
    """Whether this PC's user may open the hub, or the board's light chip: with the app's one rule in place
    (99-rgb-app.rules, which deploy/install-hardware.sh writes), which gives the hub's control interface and the
    chip to the user's group."""
    return bool(pc['hardware_rule'])


def person(folder, fact):
    """Flip one thing only the person does, and say what changed."""
    if fact not in FACTS:
        raise Wrong(f'{fact!r} is none of: ' + ', '.join(FACTS))
    pc = read(folder)
    if fact.startswith('hardware-rule-'):
        pc['hardware_rule'] = fact.endswith('installed')
        there = 'is in' if pc['hardware_rule'] else 'is gone from'
        what = 'the hub' if pc['hub'] else "the board's light chip"
        hub = f'the user may open {what} now' if may_open(pc) else f'the user may not open {what} any more'
        said = (f"99-rgb-app.rules {there} this PC's /etc/udev/rules.d, and {hub}. Nothing else changes: "
                + ('this PC has no made-up keyboard, deck, stand or light chip behind its nodes' if pc['usb']
                   else 'nothing else of what that rule is for is plugged into this PC'))
    else:
        if not pc['service']:
            raise Wrong('no hub service runs on this PC')
        pc['service'] = False
        said = 'the hub service is gone from this PC (its program, its unit, its user and its rule): nothing holds the hub now'
    _write(folder, pc)
    lay(folder, pc)
    return f'{fact}: {said}'


def plugged(pc):
    """{channel: (kind, model)} of what is on the hub."""
    return {int(channel): tuple(kind) for channel, kind in pc['hub'].items()}


# The hub ----------------------------------------------------------------------------------

def listing(devices, channels=25):
    """The data of a hub's list as the real ones gave theirs: a type's two bytes are put in
    front by whoever answers; here the count, then for each channel eight bytes
    (00 00 kind model 00 00 05 length) and an id, or eight zeros where nothing is. The
    ids are made up, at a real one's length."""
    data = bytes((channels,))
    for channel in range(1, channels + 1):
        if channel in devices:
            kind, model = devices[channel]
            ident = f'0100MADEUP{channel:02d}'.ljust(26, '0').encode()
            data += bytes((0, 0, kind, model, 0, 0, 5, len(ident))) + ident
        else:
            data += bytes(8)
    return data


class Hub:
    """The made-up hub, for the one program that has its node open. `link`: the hub file's
    own names (orchestratorgb/devices/linkhub.py's module, or its globals as an object), for the commands,
    the places and what a kind of device is. send() takes the 513 bytes a door writes and
    gives the 512 a hub answers."""

    def __init__(self, folder, link, clock=time.time, wait=time.sleep):
        self.folder, self.link, self.clock, self.wait = Path(folder), link, clock, wait
        pc = read(folder)
        self.devices = plugged(pc)
        self.found = link.devices(bytes((link.LIST_TYPE, 0)) + listing(self.devices))
        self.rows = [(name(channel), count) for channel, _, count in link.layout(self.found)]
        self.lock = threading.Lock()
        self.state = self._load()
        self.place, self.reads, self._frame, self._warp = None, 0, None, None
        self.second, self.frames, self.pictures, self.said = None, 0, set(), self.state.get('said')
        self._last, self._key = None, None          # the last frame as it came, and what kind of picture it was

    # What it keeps between two programs.

    def _load(self):
        try:
            state = json.loads((self.folder / 'pc' / 'hub.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            state = {}
        state = {'mode': 'hardware', 'at': 0.0, 'handed_back': 0.0, 'speeds': {}, 'warp': {}, 'frame': None, 'frame_at': 0.0,
                 'changing': False, 'rate': 0, **state}
        return settle(state, self.clock())

    def _save(self):
        path = self.folder / 'pc' / 'hub.json'
        new = path.with_name(f'hub.json.{os.getpid()}')
        new.write_text(json.dumps(self.state) + '\n', encoding='utf-8')
        os.replace(new, path)

    def _log(self, words):
        self.state['said'] = self.said = words
        with open(self.folder / 'hub.log', 'a', encoding='utf-8') as log:
            log.write(time.strftime('%H:%M:%S', time.localtime(self.clock())) + '  ' + words + '\n')

    def _say(self, now, why=None, always=False):
        """Write the hub as it stands, and a line in the log when what it shows or does has
        changed (or `why` says something happened, or the caller wants the line anyway)."""
        words = brief(self.state, self.rows, now)
        if why or always or words != self.said:
            self._log((why + ': ' if why else '') + words)
        self._save()

    # What it answers.

    def send(self, sent):
        sent = bytes(sent)
        if len(sent) != REPORT + 1 or sent[0] != 0 or sent[2] != 1:
            return None                             # not a packet: a hub says nothing to it
        with self.lock:
            now = self.clock()
            before = self.state['mode']
            settle(self.state, now)
            if before != self.state['mode']:
                self._say(now, 'heard nothing for half a minute and took itself back')
            self.state['at'] = now
            reply = self._answer(sent[1], sent[3:], now)
            return bytes(reply).ljust(REPORT, b'\0')

    def _table(self, kind, count, values):
        return bytes((kind, 0, count)) + b''.join(
            bytes((0,)) + int(values[channel]).to_bytes(2, 'little', signed=True) if channel in values else bytes((1, 0, 0))
            for channel in range(count))

    def _speeds(self):
        driven = self.state['mode'] == 'software'
        values = {}
        for device in self.found:
            if device.pump:
                values[device.channel] = round(33.5 * self.state['speeds'].get(str(device.channel), 70)) if driven else 2050
            elif device.speed:
                values[device.channel] = 20 * self.state['speeds'].get(str(device.channel), 55) if driven else 1500
        return self._table(self.link.SPEEDS_TYPE, 26, values)

    def _temperatures(self):
        values = {0: 250}
        for device in self.found:
            if device.pump:
                values[device.channel] = 315            # the coolant, in tenths of a degree
            elif device.kind == QX[0]:
                values[device.channel] = 240 + device.channel
        return self._table(self.link.TEMPERATURES_TYPE, 52, values)

    def _answer(self, who, body, now):
        link, state = self.link, self.state
        head = lambda status=0: bytes((who, 0, body[0], status))
        driven = state['mode'] == 'software'
        if body[:4] == link.SOFTWARE:
            state.update(mode='software', frame=None, changing=False, rate=0)
            self._say(now, 'taken')
            return head()
        if body[:4] == link.HANDBACK:
            state.update(mode='hardware', handed_back=now, speeds={}, frame=None, changing=False, rate=0)
            self._say(now, 'handed back')
            return head()
        if body[:2] == link.FIRMWARE:
            return head() + bytes(FIRMWARE[:2]) + FIRMWARE[2].to_bytes(2, 'little')
        if body[:2] == link.OPEN_COLOURS:
            return head() if driven else head(3)
        if body[:2] == link.OPEN:
            if not driven and now - state['handed_back'] > LATELY:
                return head(3)                      # a hub that drives itself gives its firmware and refuses the rest
            self.place, self.reads = body[2], 0
            return head()
        if body[:3] == link.CLOSE:
            self.place = None
            return head()
        if body[:2] == link.READ:
            if self.place != body[2]:
                return head(3)
            self.reads += 1
            if self.place == link.SPEEDS:
                return head() + self._speeds()
            if self.place == link.TEMPERATURES:
                return head() + self._temperatures()
            if self.place == link.LIST:
                data = bytes((link.LIST_TYPE, 0)) + listing(self.devices)
                return head() + data[(self.reads - 1) * 508:self.reads * 508]
            if self.place == link.WARP:             # the last write, fan for fan, and no more
                held = b''.join(bytes((int(channel), *setting)) for channel, setting in sorted(state['warp'].items(), key=lambda item: int(item[0])))
                return head() + bytes((link.WARP_TYPE, 0, len(state['warp']))) + held
            return head(3)
        if body[:2] == link.APPLY:
            written, self._warp = self._warp or {}, None
            if any(self.devices.get(channel, (0, 0))[0] not in link.WARP_KINDS for channel in written):
                return head(7)                      # one fan among them that cannot: a hub then applies none
            state['warp'] = {str(channel): list(setting) for channel, setting in written.items()}
            self._say(now, 'Time Warp changed')
            return head()
        if body[:2] == link.WRITE:
            data = body[8:8 + int.from_bytes(body[2:4], 'little') - 2]
            if not driven:
                return head(3)
            if self.place == link.WARP and body[6] == link.WARP_TYPE:
                self._warp = {data[at]: (data[at + 1], data[at + 2], data[at + 3]) for at in range(1, 1 + 4 * data[0], 4)}
                return head()
            if self.place != link.SET_SPEEDS or body[6] != link.SET_SPEEDS_TYPE:
                return head(3)
            state['speeds'].update({str(data[1 + 4 * index]): data[3 + 4 * index] for index in range(data[0])})
            self._say(now, 'speeds set')
            return head()
        if body[:2] == link.WRITE_COLOURS:
            if not driven:
                return head(3)
            self.wait(FRAME_TAKES)
            total = int.from_bytes(body[2:4], 'little') - 2
            self._frame = [total, bytes(body[8:8 + min(total, 502)])]
            self._whole(now)
            return head()
        if body[:2] == link.MORE_COLOURS:
            if not driven or self._frame is None:
                return head(3)
            total, so_far = self._frame
            self._frame[1] = so_far + bytes(body[2:2 + min(total - len(so_far), 508)])
            self._whole(now)
            return head()
        return head(1)

    def _whole(self, now):
        """A frame has come whole: it is the hub's picture now. It is said in the log when it
        is another kind of picture than the last (a test picture after a theme, one device
        after another), and once a second while frames come."""
        total, frame = self._frame
        if len(frame) < total:
            return
        state = self.state
        tick = int(now) != self.second
        if tick:                                    # a new second: what the last one held is kept
            if self.second is not None:
                state['rate'], state['changing'] = self.frames, len(self.pictures) > 1
            self.second, self.frames, self.pictures = int(now), 0, set()
        self.frames += 1
        self.pictures.add(hash(frame))
        if len(self.pictures) > 1:
            state['changing'] = True
        changed = still = False
        if frame != self._last:
            what = picture(frame, self.rows)
            still = what[0] in ('one', 'split')     # a test picture: each new one is a step of the person's, kept at once
            key = what if still else what[:1]
            changed, self._key, self._last = key != self._key, key, frame
            state['frame'] = frame.hex()
        state['frame_at'] = now
        if tick or changed:
            self._say(now, always=tick)
        elif still:
            self._save()


def settle(state, now):
    """A hub that was taken and has heard nothing for TAKES_BACK seconds drives itself again."""
    if state['mode'] == 'software' and now - state['at'] > TAKES_BACK:
        state.update(mode='hardware', handed_back=state['at'] + TAKES_BACK, speeds={}, frame=None, changing=False, rate=0)
    return state


class Node:
    """The hub's node for one program: open() gives one end of a pair of sockets that keep
    every write whole, as a node keeps a report whole, set not to wait as the door asks
    of a node. A thread behind the other end is the system and the hub together: a write
    of 513 bytes it hands to the hub and writes the 512 of its answer back. `gone` is
    called when the program has closed its end."""

    def __init__(self, hub, gone=None):
        self.hub, self.gone = hub, gone

    def open(self, listen=False):
        near, far = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        near.setblocking(False)
        fd = near.detach()
        threading.Thread(target=self._serve, args=(far, fd, listen), name='made-up-hub', daemon=True).start()
        return fd

    def _serve(self, far, fd, listen):
        try:
            while True:
                written = far.recv(4096)
                if not written:
                    break
                reply = None if listen else self.hub.send(written)
                if reply is not None:
                    far.send(reply)
        except OSError:
            pass
        finally:
            far.close()
            if self.gone is not None:
                self.gone(fd)


# The board's light chip, on a PC made with `plug` --------------------------------------------

class Chip:
    """The board's light chip, for the one program that has its node open (tools/walk/site/
    walk_inside.py hands it the feature reports that program writes). It takes them as the
    real one does, in the chip's own words (it8297.py): a packet on a plug's data pipe puts
    colours on that plug's lights from the light its offset names, in the chain's GRB wire
    order; the builtin-engine mask says which plugs' own engines are off; the plugs'
    classes say how many lights the chip clocks on each. Only the second plug has anything
    on it here: the fans of the PC's chain, and the lights past the chain are no light. What
    that plug shows (its own engine's cycle until the program turns that engine off) is kept
    in pc/chip.json, read by seen(), with a line in chip.log whenever the kind of picture
    changes and once a second while frames come. A GET of a feature report stalls, as the
    real chip's do."""

    def __init__(self, folder, clock=time.time):
        self.folder, self.clock = Path(folder), clock
        pc = read(folder)
        self.lights = sum(lights for lights, _ in pc['chain'])
        self.rows = [(plug_name(number), lights) for number, (lights, _) in enumerate(pc['chain'], 1)]
        try:
            state = json.loads((self.folder / 'pc' / 'chip.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            state = {}
        self.state = {'mask': 0, 'classes': [0, 0], 'frame': None, 'changing': False, 'rate': 0, 'said': None, **state}
        self.shown = bytearray(bytes.fromhex(self.state['frame']) if self.state['frame'] else bytes(3 * self.lights))
        self.second, self.frames, self.pictures, self._key = None, 0, set(), None

    def feature(self, report):
        report = bytes(report)
        if len(report) < 5 or report[0] != 0xCC:
            return
        kind, now = report[1], self.clock()
        if kind == CHIP_MASK:
            self.state['mask'] = report[2]
            off = [str(plug) for plug, bit in ((1, 1), (2, PLUG_MASK)) if report[2] & bit]
            self._say(now, f"the own engine of plug {' and '.join(off)} {'is' if len(off) == 1 else 'are'} off" if off
                      else "every plug's own engine is on")
        elif kind == CHIP_COUNTS:
            self.state['classes'] = [report[2] & 0x0F, report[2] >> 4]
            self._save()
        elif kind == CHIP_PLUG_DATA:
            offset, length = int.from_bytes(report[2:4], 'little'), report[4]
            first = offset // 3
            clocked = (32, 64, 256, 512, 1024)[min(self.state['classes'][1], 4)]
            for i in range(length // 3):
                at = first + i
                if at < min(self.lights, clocked):          # past the chain, or past what the chip clocks: no light
                    g, r, b = report[5 + 3 * i:8 + 3 * i]
                    self.shown[3 * at:3 * at + 3] = bytes((r, g, b))
            if first + length // 3 >= self.lights:           # the chain's last light: a whole frame has come
                self._whole(now)

    def _whole(self, now):
        frame = bytes(self.shown)
        if int(now) != self.second:
            if self.second is not None:
                self.state['rate'], self.state['changing'] = self.frames, len(self.pictures) > 1
            self.second, self.frames, self.pictures = int(now), 0, set()
        self.frames += 1
        self.pictures.add(hash(frame))
        what = picture(frame, self.rows)
        key = what if what[0] in ('one', 'split') else what[:1]
        changed, self._key = key != self._key, key
        self.state['frame'], self.state['frame_at'] = frame.hex(), now
        if changed or self.frames == 1:
            self._say(now)
        else:
            self._save()

    def _say(self, now, why=None):
        words = chip_brief(self.state, self.rows)
        if why or words != self.state['said']:
            self.state['said'] = words
            with open(self.folder / 'chip.log', 'a', encoding='utf-8') as log:
                log.write(time.strftime('%H:%M:%S', time.localtime(now)) + '  ' + (why + ': ' if why else '') + words + '\n')
        self._save()

    def _save(self):
        path = self.folder / 'pc' / 'chip.json'
        new = path.with_name(f'chip.json.{os.getpid()}')
        new.write_text(json.dumps(self.state) + '\n', encoding='utf-8')
        os.replace(new, path)


def chip_brief(state, rows):
    """The chip's second plug as it stands, in one line: for its log."""
    if not state['mask'] & PLUG_MASK:
        return "the plug shows the chip's own colour cycle"
    if state['frame'] is None:
        return "the plug's own engine is off, and no light was sent yet"
    what = picture(bytes.fromhex(state['frame']), rows)
    if what[0] == 'one colour':
        shown = f'every light {colour(what[1])}'
    elif what[0] == 'one':
        shown = f'{what[1]} {colour(what[2])}, the rest dark'
    elif what[0] == 'split':
        shown = 'the split picture on ' + ', '.join(what[1]) + ' (a white light and a green tail), the rest dark'
    else:
        shown = ('moving colours' if state['changing'] else 'a still picture') + ', mostly ' + ', '.join(colour(rgb) for rgb in what[1])
    return f"{len(state['frame']) // 6} lights on the plug: {shown}"


# In plain words -----------------------------------------------------------------------------

WHITE, TAIL, DARK, SOFT = (255, 255, 255), (0, 110, 0), (0, 0, 0), (128, 112, 96)


def colour(rgb):
    """A colour in a word or two, with its numbers."""
    r, g, b = rgb
    numbers = f'({r}, {g}, {b})'
    if rgb == DARK:
        return 'dark'
    if rgb == SOFT:
        return f'soft white {numbers}'
    top, low = max(rgb), min(rgb)
    if top - low < 24:
        return ('white ' if top > 200 else 'grey ') + numbers
    hue = (60 * ((g - b) / (top - low)) % 360 if top == r else 60 * ((b - r) / (top - low)) + 120 if top == g
           else 60 * ((r - g) / (top - low)) + 240)
    word = next(word for edge, word in ((20, 'red'), (45, 'orange'), (70, 'yellow'), (165, 'green'), (200, 'cyan'), (260, 'blue'),
                                        (300, 'purple'), (340, 'pink'), (361, 'red')) if hue < edge)
    return ('dim ' if top < 80 else '') + f'{word} {numbers}'


def _lights(frame):
    return [tuple(frame[at:at + 3]) for at in range(0, len(frame) - len(frame) % 3, 3)]


def picture(frame, rows):
    """What one frame is, for words: ('one colour', rgb), ('one', device, rgb) for one device
    lit whole and the rest dark, ('split', [devices with a white light]) for the map's
    split picture, or ('many', the three most common colours)."""
    lights = _lights(frame)
    if not lights:
        return ('nothing',)
    if len(set(lights)) == 1:
        return 'one colour', lights[0]
    by_device, at = {}, 0
    for device, count in rows:
        by_device[device] = lights[at:at + count]
        at += count
    lit = {device: own for device, own in by_device.items() if any(light != DARK for light in own)}
    if len(lit) == 1:
        (device, own), = lit.items()
        if len(set(own)) == 1:
            return 'one', device, own[0]
    if set(lights) <= {WHITE, TAIL, DARK} and WHITE in lights:
        return 'split', [device for device, own in by_device.items() if WHITE in own]
    counts = {}
    for light in lights:
        counts[light] = counts.get(light, 0) + 1
    return 'many', [light for light, _ in sorted(counts.items(), key=lambda item: -item[1])[:3]]


def fans_words(state):
    speeds = state['speeds']
    if not speeds:
        return 'no speed set yet'
    if len(set(speeds.values())) == 1:
        return f'every speed it was told is {next(iter(speeds.values()))} %'
    return 'speeds ' + ', '.join(f'channel {channel}: {percent} %' for channel, percent in sorted(speeds.items(), key=lambda item: int(item[0])))


def brief(state, rows, now):
    """The hub as it stands, in one line: for its log."""
    if state['mode'] != 'software':
        return 'the hub drives itself'
    if state['frame'] is None:
        return f'a program drives it; {fans_words(state)}; no light sent yet'
    what = picture(bytes.fromhex(state['frame']), rows)
    if what[0] == 'one colour':
        shown = f'every light {colour(what[1])}'
    elif what[0] == 'one':
        shown = f'{what[1]} {colour(what[2])}, the rest dark'
    elif what[0] == 'split':
        shown = 'the split picture on ' + ', '.join(what[1]) + ' (a white light and a green tail), the rest dark'
    else:
        shown = ('moving colours' if state['changing'] else 'a still picture') + ', mostly ' + ', '.join(colour(rgb) for rgb in what[1])
    return f"a program drives it; {fans_words(state)}; {len(state['frame']) // 6} lights: {shown}" + (f"; frames in the last second: {state['rate']}" if state['rate'] else '')


def _clock(degrees):
    """An angle, clockwise from the top, as a place on a clock's face, to the half hour."""
    halves = round(degrees / 15) % 24
    return f"{halves // 2 or 12}:30" if halves % 2 else f"{halves // 2 or 12} o'clock"


def _split_seen(pc, device, own, kind, kinds, machine):
    """Where the person sees the split picture's white light and its tail on one device, by
    where that device really sits (the truth) and the hub file's own rule for where a
    ring's lights are. Lines of words."""
    truth = pc['truth'].get(device)
    if truth is None or kind not in kinds.KINDS:
        return [f'  {device}: nobody can say where its lights are (its kind has no rings the map knows)']
    place = kinds.CASES[pc['case']][truth['place']]
    up, side = machine.frame(place.out)
    way = machine.runs(place.out, truth['facing'])
    up_word = "the case's top" if up == (0.0, 1.0, 0.0) else "the case's front"
    side_word = 'the glass side' if side == (0.0, 0.0, 1.0) else "the case's front"
    lines, at = [], 0
    rings = kinds.rings(kind, len(own))
    turns = kinds.ring_turns(kind, len(own), truth['turn'])
    lit = kinds.lit_rings(kind, len(own))
    mark, meet = kinds.mark(kind)
    for number, (ring, (first, round_), shows) in enumerate(zip(rings, turns, lit)):
        part = own[at:at + ring.count]
        at += ring.count
        if not shows or WHITE not in part:
            continue
        where = lambda index: (way * (first + round_ * 360 * index / ring.count)) % 360
        white = where(part.index(WHITE))
        tail = [where(index) for index, light in enumerate(part) if light == TAIL]
        toward_side = bool(tail) and all(0 < (white - angle) % 360 < 180 for angle in tail)
        said = f"the white light is at {_clock(white)}"
        if tail:
            said += f", its green tail on the side of it toward {'three' if toward_side else 'nine'} o'clock"
        # The map's own rule (machine.split_colour): the white light is the one at the mark, or the first from
        # there back toward three o'clock where no light is at the mark itself (a QX's lights are half a step
        # off); where the two meet at the mark (a cooler), it is the first light past it.
        step = 360 / ring.count
        right = toward_side and (mark + (step if meet else 0) - white) % 360 < step - 1e-6
        face = 'the face with the cap' if ring.face > 0 else 'the other face'
        lines.append(f'  {device}, ring {number + 1} ({face}): {said}. '
                     + ('That is how a right entry looks.' if right else 'Not as a right entry looks.'))
    lines.append(f"  (seen at the fan with {up_word} at twelve o'clock and {side_word} at three. A right entry has the white "
                 f"light at {_clock(mark)}, or where no light is just there the nearest one toward three, "
                 + ('and the tail meeting it there' if meet else 'and the tail on that same side') + '.)')
    return lines


def truth_words(pc, device, kinds):
    truth = pc['truth'].get(device)
    if truth is None:
        return f'{device}: nothing is known of where it sits'
    side = kinds.SIDES.get(kinds.side_of(truth['place']), '')
    blows = {'intake': 'it blows into the case', 'exhaust': 'it blows out of the case', None: 'it is no fan'}[truth['air']]
    return (f"{device} really sits at {truth['place']} ({side}); its face with the cap looks "
            f"{'out of' if truth['facing'] == 'out' else 'into'} the case; {blows}")


def settle_chip(state, now):
    """The chip keeps the last frame it was sent on its plug: once none has come for STANDS seconds,
    what the plug shows stands still, whatever it showed while frames came."""
    if state.get('frame_at') is not None and now - state['frame_at'] > STANDS:
        state.update(changing=False, rate=0)
    return state


def plug_seen(folder, pc, kinds, machine, now=None):
    """What the fans on the board light chip's second plug show, in plain words, a line each, as
    they stand at `now` (the clock's, when none is given)."""
    rows = [(plug_name(number), lights) for number, (lights, _) in enumerate(pc['chain'], 1)]
    kind_of = {plug_name(number): next(key for key, mm in kinds.PLAIN.items() if mm == size)
               for number, (_, size) in enumerate(pc['chain'], 1)}
    lines = ["On the board's light chip's second plug: " + ', '.join(f'{device} ({lights} lights)' for device, lights in rows)
             + ', one after another, nearest the plug first. Nothing turns them here: the plug carries their lights alone.']
    try:
        state = json.loads((Path(folder) / 'pc' / 'chip.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return lines + ["Their lights: the chip's own colour cycle; nothing has spoken to the chip on this PC."]
    if not state['mask'] & PLUG_MASK:
        return lines + ["Their lights: the chip's own colour cycle (the plug's own engine is on)."]
    if state['frame'] is None:
        return lines + ["Their lights: the plug's own engine was turned off and nothing was sent since: they show what they showed."]
    now = time.time() if now is None else now
    state = settle_chip({'changing': False, 'rate': 0, 'frame_at': None, **state}, now)
    if state['frame_at'] is not None and now - state['frame_at'] > STANDS:
        lines.append(f"Nothing has been sent to the plug for {max(0, round(now - state['frame_at']))} s: the chip keeps the last "
                     'frame it was sent, standing still.')
    frame = bytes.fromhex(state['frame'])
    what = picture(frame, rows)
    if what[0] == 'one colour':
        lines.append(f'Their lights: every light {colour(what[1])}, ' + ('one colour that is changing.' if state['changing'] else 'standing still.'))
    elif what[0] == 'one':
        lines.append(f'Their lights: a test picture. {what[1]} alone is lit, all of it {colour(what[2])}; every other light is dark.')
        lines.append('  For the person: ' + truth_words(pc, what[1], kinds) + '.')
    elif what[0] == 'split':
        lines.append('Their lights: the split picture. On ' + ' and '.join(what[1]) + ' one light is white with a short green tail '
                     'beside it; every other light is dark.')
        at = 0
        for device, count in rows:
            if device in what[1]:
                lines.append('  For the person: ' + truth_words(pc, device, kinds) + '.')
                lines += _split_seen(pc, device, _lights(frame)[at:at + count], kind_of[device], kinds, machine)
            at += count
    else:
        moving = 'moving colours' if state['changing'] else 'a still picture of several colours'
        lines.append(f"Their lights: {moving} ({len(frame) // 3} lights; frames in the last second: {state['rate']}); mostly "
                     + ', '.join(colour(rgb) for rgb in what[1]) + '.')
    return lines


def seen(folder, now=None, link=None, kinds=None, machine=None):
    """What the hub was last sent, in plain words, a line each: for whoever plays the person
    and is asked what the lights show and what the fans do. `link`, `kinds`, `machine`:
    the hub file, the kinds and the map's own rules (orchestratorgb's), handed in by the caller.
    On a PC made with `plug`, what the fans on the board's light chip show instead."""
    folder = Path(folder)
    pc = read(folder)
    now = time.time() if now is None else now
    if not pc['hub']:
        return ['This PC has no iCUE LINK hub.'] + plug_seen(folder, pc, kinds, machine, now)
    try:
        state = json.loads((folder / 'pc' / 'hub.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return ['The hub has never been spoken to on this PC. It drives itself: its own lights, its fans at their own speed.']
    state = settle({'changing': False, 'rate': 0, 'said': None, **state}, now)
    ago = f"{max(0, round(now - state['at']))} s ago"
    if state['mode'] != 'software':
        return [f'The hub drives itself (last spoken to {ago}): its own lights, nothing of ours, and its fans at their own speed.']
    found = link.devices(bytes((link.LIST_TYPE, 0)) + listing(plugged(pc)))
    rows = [(name(channel), count) for channel, _, count in link.layout(found)]
    kind_of = {name(device.channel): kinds.kind_of(device.kind, device.lights) for device in found}
    lines = [f'A program drives the hub (last packet {ago}).']
    speeds = state['speeds']
    fans = {device.channel: speeds.get(str(device.channel)) for device in found if device.speed and not device.pump}
    pumps = {device.channel: speeds.get(str(device.channel)) for device in found if device.pump}
    if all(percent is None for percent in fans.values()):
        lines.append('Fans: no speed has been set; they turn as the hub left them.')
    elif len(set(fans.values())) == 1:
        lines.append(f'Fans: every fan at {next(iter(fans.values()))} %.')
    else:
        lines.append('Fans: ' + ', '.join(f'{name(channel)} at {percent} %' if percent is not None else f'{name(channel)} never set'
                                          for channel, percent in fans.items()) + '.')
    for channel, percent in pumps.items():
        lines.append(f'Pump: {name(channel)} at {percent} %.' if percent is not None else f'Pump: {name(channel)} was given NO speed.')
    never = [f'channel {device.channel} (kind {device.kind})' for device in found if not device.known]
    if never:
        lines.append('On the hub and given no speed and no light: ' + ', '.join(never) + ', a kind no table has.')
    if state['frame'] is None:
        lines.append('Lights: nothing has been sent yet; the hub shows what it showed.')
        return lines
    frame = bytes.fromhex(state['frame'])
    what = picture(frame, rows)
    if what[0] == 'one colour':
        lines.append(f'Lights: every light {colour(what[1])}, ' + ('one colour that is changing.' if state['changing'] else 'standing still.'))
    elif what[0] == 'one':
        lines.append(f'Lights: a test picture. {what[1]} alone is lit, all of it {colour(what[2])}; every other light is dark.')
        lines.append('  For the person: ' + truth_words(pc, what[1], kinds) + '.')
    elif what[0] == 'split':
        lines.append('Lights: the split picture. On ' + ' and '.join(what[1]) + ' one light is white with a short green tail beside it '
                     '(on each face, where a fan has a ring on both); every other light is dark.')
        at = 0
        for device, count in rows:
            if device in what[1]:
                lines.append('  For the person: ' + truth_words(pc, device, kinds) + '.')
                lines += _split_seen(pc, device, _lights(frame)[at:at + count], kind_of[device], kinds, machine)
            at += count
    else:
        moving = 'moving colours on every device' if state['changing'] else 'a still picture of several colours'
        lines.append(f"Lights: {moving} ({len(frame) // 3} lights; frames in the last second: {state['rate']}); mostly "
                     + ', '.join(colour(rgb) for rgb in what[1]) + '.')
    return lines
