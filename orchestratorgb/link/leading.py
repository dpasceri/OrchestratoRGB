"""The master's side in the app: its settings, on the beat, to every slave it is paired with.

docs/MULTI_MACHINE.md, "The beat". When this PC is set up as the master (role.py) the app
runs this beside its engine: one beatlink.Caller for each slave the master is paired with
(pair.players), each sending four beats a second with the settings as they stand. A PC
that is on its own, or a slave, runs this too and it does nothing: it starts no caller
and touches no network.

What a beat says comes from what the engine is playing at that moment
(telemetry.playing, which the engine sets once a frame): the theme, the show time it was
chosen at (the engine's own moment of the change, so a slave fades with the master), the
brightness the lights are at, and Time Warp. A beat's own fields can say only that Time
Warp holds a colour. Its other choice, "hold the theme's picture", is the settings'
`warp_picture`: the show time of the frame this PC's fans took their picture on
(fanhold.Hold.picture), which the line carries in a message of its own (beat.hold) so
that a slave holds its own fans on its own picture of that same moment. A slave whose
code does not know that message yet is left alone with it (beatlink.Caller): the beat
tells it Time Warp is off, and it goes on with the theme.

It can never stop the app: every fault in here is caught and written to the log, and the
calls go on. It looks again every few seconds, so a slave paired while the app runs is
called without a restart, and one whose key was taken away is left alone.

Nothing comes back from a slave, for security: a slave answers no message, and the line
throws away unread whatever one sends (beatlink.Caller). Whether a slave is there is
told by its line being up, and by nothing a slave says.

The map (docs/MULTI_MACHINE.md, "The map over the line"): Slaves is what the app's API
reaches the slaves through for the mapper. It holds the callers run() keeps, numbers
the slaves "1", "2", ... in the order of their addresses (an address never leaves this
file by it), and hands a checked order (map_order.py) to that slave's line.

This master's own copy of each slave's map (Copy): since a slave tells nothing, the
master keeps the map itself, beside that slave's key. It is what the 3D view draws that
PC's devices from, what a designer asks (tools/twin.py), and what the mapper's page
shows. An order from the page is done on the copy by the very code the slave runs
(machine.Mapper), at the moment it has gone out on the line, so the two say the same
without the slave saying anything. The copy stays through a restart, through that PC
being off and through a new pairing: it is the only copy this PC has. A device that PC
gains or loses is not seen from here: that reaches this PC by git, from whoever works on
that PC. Its own files stay the truth for its own lights.

What a slave makes of the beat (Slaves.standing): a slave lights itself from the beat's
settings and the show time alone (follow.py), so this master can tell what any slave
shows at any moment without asking it. Slaves keeps the same small memory a slave
keeps (a follow.Following, handed every change of the settings as it goes out) and how
far the show time is ahead of this machine's stopwatch. The viewer draws a slave's
lights from that (fan_map.py), with the very code the slave runs. No colour crosses
the line for it, in either direction.
"""
import contextlib
import ipaddress
import json
import logging
import math
import os
import threading
import time

from .. import __version__
from . import beat, beatlink, follow, map_order, pair, role
from ..map import machine
from ..engine.state import atomic_json

LOG = logging.getLogger(__name__)
LOOK = 5.0              # seconds between two looks at who this PC is and which slaves it has
SAY = 60.0              # seconds a slave's line is watched before the log says whether it still sends anything on it


def settings_of(playing, show):
    """A beat's settings (beatlink.BEAT_SETTINGS) and `warp_picture` from what the engine
    is playing: (the theme, the stopwatch time it was chosen at, the brightness 0 to 1,
    Time Warp's choice as warp_page.Warp has it, the blades' way, and the stopwatch time
    of the frame the fans took the theme's picture on while they are held on one, else
    None) and the master's ShowClock. `warp_picture` is that frame's show time, or None
    while no picture is held: a slave draws its own picture of that moment."""
    theme, since, brightness, choice, turn, *more = playing
    held = choice is not None and choice[0] == 'color'
    taken = more[0] if more and not held and choice is not None else None
    return {'theme': theme, 'theme_at': max(0.0, show.now(since)), 'brightness': min(1.0, max(0.0, float(brightness))),
            'warp': held, 'warp_colour': tuple(int(part) for part in choice[1]) if held else (0, 0, 0),
            'warp_turn': int(turn) if held or taken is not None else 0,
            'warp_picture': None if taken is None else max(0.0, show.now(taken))}


def map_file(address, folder=None):
    """Where this master keeps its copy of the map of the slave at `address`: beside its key."""
    return pair.player_key_file(address, folder).with_suffix('.map')


def copy_folder(address, folder=None):
    """Where the copy's working files are (machine.Mapper's: the entries and the test
    picture that stands). They are made anew from map_file at every start."""
    return pair.player_key_file(address, folder).with_suffix('.mapping')


def keep_map(address, told, folder=None, wall=time.time):
    """Write down a slave's map: {'case', 'devices': [(name, kind, lights, place, facing,
    turn, layer, air), ...]}, each device as one string of the map's rows (beat.device).
    A test picture is not kept. Returns what is kept, as kept_map() would read it back."""
    rows = [' '.join(str(part) for part in device if part is not None) for device in told['devices']]
    beat.told(told['case'], rows)                   # only what the map's own rules take is written
    saved = float(wall())
    atomic_json(map_file(address, folder), {'version': 1, 'saved': saved, 'case': told['case'], 'devices': rows})
    return {'case': told['case'], 'devices': list(told['devices']), 'saved': saved}


def kept_map(address, folder=None):
    """The map written down for the slave at `address`: {'case', 'devices': [(name, kind,
    lights, place, facing, turn, layer, air), ...], 'saved': the wall clock then}, or
    None when there is none or it is not one. It is read back by the map's own rules
    (beat.told), so a file cannot say more than a map can. Which pairing it was written
    under does not matter: it is this PC's only copy, and what it is for is drawing."""
    try:
        held = json.loads(map_file(address, folder).read_text(encoding='utf-8'))
        saved = held['saved']
        if held['version'] != 1 or type(saved) not in (int, float) or not math.isfinite(saved):
            return None
        return dict(beat.told(held['case'], held['devices']), saved=float(saved))
    except (OSError, ValueError, KeyError, TypeError):
        return None


class Copy:
    """This master's own copy of one slave's map (see the top of this file): the map as
    it is written down (kept_map), worked on by the code the slave itself runs
    (machine.Mapper) in a folder of its own. Safe from any thread."""

    def __init__(self, address, folder=None, wall=time.time):
        self.address, self.folder, self.wall = address, folder, wall
        self.mapper = machine.Mapper(copy_folder(address, folder), wall)
        self.saved = None                   # the wall clock when the map was last written down; None: there is none
        self.trouble = None                 # why the copy could not be written down, when it could not
        self._lock = threading.Lock()
        held = kept_map(address, folder)
        work = copy_folder(address, folder)
        for path in (machine.map_file(work), machine.order_file(work)):
            with contextlib.suppress(OSError):
                path.unlink()               # a start is a clean one: no test picture stands, no entry from another time
        if held is not None:
            case = held['case'] or None
            entries = {}
            for name, _, _, place, facing, turn, layer, air in held['devices']:
                if place is not None and case in machine.kinds.CASES and place in machine.kinds.CASES[case]:
                    try:
                        entries[name] = machine._entry(case, name, dict({'place': place, 'facing': facing, 'turn': turn, 'layer': layer},
                                                                        **({'air': air} if air else {})))
                    except machine.Wrong:           # an entry this project would not write: that device has no place here
                        pass
            machine.write({'case': case, 'devices': entries}, work)
            self.mapper.found([(name, kind, lights) for name, kind, lights, *_ in held['devices']])
            self.saved = held['saved']

    def told(self):
        """The map as the copy has it: {'case', 'test', 'test_device', 'devices': [(name,
        kind, lights, place, facing, turn, layer, air), ...], 'age': seconds since it was
        last written down}; None when this PC holds no map of that slave."""
        with self._lock:
            if self.saved is None:
                return None
            said = self.mapper.report()
            return {'case': said['case'], 'test': said['test'], 'test_device': said['test_device'],
                    'devices': [beat.device(row) for row in said['devices']], 'age': max(0.0, self.wall() - self.saved)}

    def take(self, message):
        """Do one of the mapper's orders on the copy ({'name': 'test' | 'entry' | 'forget'
        | 'air', ...}), as the slave does it, and write the map down when it changed.
        Never raises."""
        with self._lock:
            if self.saved is None:
                return
            try:
                before = self.mapper.report()
                self.mapper.take(message)
                after = self.mapper.report()
                if (before['case'], before['devices']) != (after['case'], after['devices']):
                    self.saved = keep_map(self.address, beat.told(after['case'], after['devices']), self.folder, self.wall)['saved']
                self.trouble = None
            except Exception as error:      # a full disk, a map file gone: said by run(), and the line goes on
                self.trouble = repr(error)


def _in_order(address):
    try:
        return (0, int(ipaddress.ip_address(address)))
    except ValueError:
        return (1, 0)


class Slaves:
    """This master's paired slaves, for the mapper. Safe from any thread; nothing here
    waits for a line."""

    def __init__(self, rate=None, wall=time.time):
        self.rate = rate or map_order.Rate()
        self.wall = wall
        self._lock = threading.Lock()
        self._callers = {}                  # {the slave's number: its caller}
        self._copies = {}                   # {the slave's number: this master's copy of its map (Copy)}
        self._following = follow.Following()    # what a slave makes of the beat, as a slave keeps it
        self._ahead = None                  # the show time less this machine's stopwatch
        self._number = 0                    # counts every change of what standing() says

    def update(self, callers, copies=None):
        """The callers that run now, {address: caller} (run() says so whenever they
        change), and this master's copy of each one's map, {address: Copy}."""
        numbers = dict(zip(sorted(callers, key=lambda a: (_in_order(a), a)), map_order.MACHINES))
        with self._lock:
            self._callers = {number: callers[address] for address, number in numbers.items()}
            self._copies = {numbers[address]: copy for address, copy in (copies or {}).items() if address in numbers}
            self._number += 1

    def heard(self, settings, show, at):
        """run() says what a beat carries, each time one is made: its settings
        (settings_of), the show's clock (beat.ShowClock) and the stopwatch then. A
        change of the settings is taken as a slave takes it."""
        with self._lock:
            ahead = show.began - show.started
            if self._following.settings != settings or self._ahead != ahead:
                self._following.take(settings, show.now(at))
                self._ahead = ahead
                self._number += 1

    def standing_number(self):
        """A number that changes whenever standing() would say something else. Cheap."""
        with self._lock:
            return self._number

    def standing(self):
        """What a slave makes of the beat as it stands, for whoever draws a slave's
        lights: {'ahead': the show time less this machine's stopwatch (time.monotonic),
        'settings': the beat's (beatlink.BEAT_SETTINGS) and `warp_picture`, 'before': the settings they
        took the place of or None, 'came_from': the brightness it eases from, 'since':
        the show time they went out at}. follow.Following((settings, before, came_from,
        since)).frame(show time, lights) is then a slave's row of lights. None while
        this PC calls no slave, or before its first beat."""
        with self._lock:
            held = self._following.held()
            if not self._callers or held is None:
                return None
            settings, before, came_from, since = held
            return {'ahead': self._ahead, 'settings': dict(settings), 'before': None if before is None else dict(before),
                    'came_from': came_from, 'since': since}

    def dial(self):
        """Are a slave's fans on this master's dial now: a line to it is up and it
        takes the dial's messages (beatlink.Caller.takes_fans). The deck's fan gauge
        asks, often: this waits for nothing."""
        with self._lock:
            callers = list(self._callers.values())
        return any(caller.takes_fans for caller in callers)

    def storm(self):
        """Is a slave told when this master's Tornado Mode blows (beatlink.Caller.
        takes_tornado): what Tornado Mode's screen counts that slave's graphics
        card's fans by (fan_speeds.Second.total). Waits for nothing."""
        with self._lock:
            callers = list(self._callers.values())
        return any(caller.takes_tornado for caller in callers)

    def report(self):
        """Every slave as the mapper sees it: [{'machine': its number, 'live': a line to
        it is up, 'map': None when this PC holds no map of it, else {'case', 'test',
        'test_device', 'age', 'devices': [{'name', 'kind', 'lights', 'place', 'facing',
        'turn', 'layer', 'air'}]}}]. The map is this master's own copy (Copy): nothing in
        it was said by the slave on this run, and its age is the time since the copy was
        last written down."""
        with self._lock:
            callers, copies = dict(self._callers), dict(self._copies)
        out = []
        for number, caller in callers.items():
            told = copies[number].told() if number in copies else None
            if told is not None:
                told = dict(told, age=round(told['age'], 1), devices=[
                    dict(zip(('name', 'kind', 'lights', 'place', 'facing', 'turn', 'layer', 'air'), device)) for device in told['devices']])
            out.append({'machine': number, 'live': bool(caller.numbers()['live']), 'map': told})
        return out

    def order(self, order):
        """Hand one checked order (map_order.check's own dict) to its slave's line:
        'ok', 'busy' (over the rate, or too many wait on that line) or 'unavailable'
        (no such slave, or no line to it). Once it has gone out it is done on this
        master's copy of that slave's map too, by the code the slave runs: the slave
        says nothing back, so the copy is how the page sees what it ordered."""
        with self._lock:
            caller, copy = self._callers.get(order['machine']), self._copies.get(order['machine'])
        if caller is None:
            return 'unavailable'
        if not self.rate.take():
            return 'busy'
        name, values = order['order'], map_order.values(order)
        message = dict(zip((field for field, _ in beat.FIELDS[name]), values), name=name)
        said = caller.order(name, *values, sent=None if copy is None else lambda: copy.take(message))
        return said if said in ('ok', 'busy') else 'unavailable'


def run(stop, telemetry, folder=None, port=beatlink.PORT, look=LOOK, wall=time.time, stopwatch=time.monotonic,
        version=__version__, slaves=None, show=None, say=SAY, fans=None, tornado=None, **caller):
    """Until `stop`: keep one caller going for each slave this master is paired with.
    `slaves` (a Slaves), when given, is told which callers run. `show`: the show's
    clock (beat.ShowClock) when the app already has one, so that this machine's own
    lights and its slaves go by the same one (engine.Frame.show); without it the
    clock is made here when the first slave is wanted. Returns only when stopped.
    Never raises.

    `fans`, when given, says the percent the fans' dial has for a slave's fans
    (state.State.second_percent); each caller sends it on (beatlink.Caller). `tornado`,
    when given, says whether Tornado Mode blows here (state.State.blast); each caller
    says so too, for the fans of a slave that its dial never moves.

    The log says, for each slave whose line has been up for `say` seconds, whether
    it sent anything on it: a slave should say nothing, and one that runs older code
    echoes every beat (all thrown away unread). It says so again only when that
    changes."""
    callers, said = {}, {}
    told = None
    copies = {}             # {address: this master's copy of that slave's map (Copy)}
    unsent = {}             # {address: orders that did not go out, as last said in the log}
    troubled = {}           # {address: why its copy could not be written down, as last said in the log}
    talk = {}               # {address: (bytes it had sent when last counted, the stopwatch then, what the log last said of it)}
    dialled = {}            # {address: whether its fans were on the dial, as last said in the log}

    def settings():
        made = settings_of(telemetry.playing, show)
        if slaves is not None:
            slaves.heard(made, show, stopwatch())
        return made

    try:
        while not stop.is_set():
            try:
                paired = pair.players(folder)
                wanted = paired if role.read(folder) == 'master' else []
                if wanted and show is None:
                    show = beat.ShowClock(wall, stopwatch)      # the wall clock is read once, here
                stamps = {address: os.stat(pair.player_key_file(address, folder)).st_mtime_ns for address in wanted}
                for address in [address for address in callers if stamps.get(address) != callers[address][1]]:
                    callers.pop(address)[0].stop()      # no longer paired, or paired anew with another key
                    said.pop(address, None)
                    if address not in wanted:
                        copies.pop(address, None)       # what is written down stays: it is this PC's only copy of that map
                        LOG.info('the slave at %s is no longer paired: its calls have stopped', address)
                for address in wanted:
                    if address not in callers:
                        key = beatlink.read_key(pair.player_key_file(address, folder))
                        calling = beatlink.Caller(key, address, settings, port=port, version=version, wall=wall,
                                                  stopwatch=stopwatch, show=show, fans=fans, tornado=tornado,
                                                  **caller).start()
                        callers[address] = (calling, stamps[address])
                        LOG.info('calling the slave at %s', address)
                        if address not in copies:
                            copies[address] = Copy(address, folder, wall)
                            if copies[address].saved is None:
                                LOG.warning('this PC holds no map of the slave at %s: its devices are not drawn, and the mapper has none to show', address)
                if slaves is not None and told != set(callers.items()):
                    slaves.update({address: calling for address, (calling, _) in callers.items()}, copies)
                    told = set(callers.items())
                for address, (calling, _) in callers.items():
                    numbers = calling.numbers()
                    live = numbers['live']
                    if said.get(address) != live:
                        said[address] = live
                        LOG.info('the slave at %s %s', address, 'takes the beat' if live else 'is not there')
                    counted, since, speaking = talk.get(address, (numbers['thrown'], stopwatch(), None))
                    if not live or address not in talk:
                        talk[address] = (numbers['thrown'], stopwatch(), speaking)      # the watch begins anew with a line
                    elif stopwatch() - since >= say:
                        sent = numbers['thrown'] - counted
                        if sent and speaking is not True:
                            LOG.warning('the slave at %s still sends on the line (%d bytes in the last %.0f s, all thrown away unread): '
                                        'it runs older code, from before a slave stopped sending', address, sent, say)
                        elif not sent and speaking is not False:
                            LOG.info('the slave at %s says nothing on the line%s', address, ' any more' if speaking else ', as it should')
                        talk[address] = (numbers['thrown'], stopwatch(), bool(sent))
                    # Nothing says whether a slave took an order: said here is only what never went out,
                    # and a copy that could not be written down.
                    on_dial = calling.takes_fans
                    if on_dial != dialled.get(address, False):
                        dialled[address] = on_dial
                        LOG.info("the slave at %s: its fans are %s", address, 'on this PC\'s dial' if on_dial else 'its own again')
                    if numbers['fans_refused'] != dialled.get((address, 'refused'), 0):
                        dialled[(address, 'refused')] = numbers['fans_refused']
                        LOG.warning("the slave at %s ended the line over the fans' dial: it does not know it yet (it has to fetch); "
                                    'it is tried again in %.0f minutes, or as soon as its program has been started anew',
                                    address, beatlink.FANS_BEHIND / 60)
                    if numbers['hold_refused'] != dialled.get((address, 'hold refused'), 0):
                        dialled[(address, 'hold refused')] = numbers['hold_refused']
                        LOG.warning("the slave at %s ended the line over Time Warp's hold of the theme's picture: it does not know it "
                                    'yet (it has to fetch), and goes on with the theme; it is told again in %.0f minutes, '
                                    'or as soon as its program has been started anew', address, beatlink.FANS_BEHIND / 60)
                    if numbers['tornado_refused'] != dialled.get((address, 'tornado refused'), 0):
                        dialled[(address, 'tornado refused')] = numbers['tornado_refused']
                        LOG.warning("the slave at %s ended the line over Tornado Mode: it does not know it yet (it has to fetch); "
                                    "its dial's fans still go to their most, its graphics card's stay its own; it is told again "
                                    'in %.0f minutes, or as soon as its program has been started anew', address, beatlink.FANS_BEHIND / 60)
                    missed = numbers['unsent']
                    if missed != unsent.get(address, 0):
                        unsent[address] = missed
                        LOG.warning("an order for the slave at %s did not go out before its line ended: say it again on the mapper's page", address)
                    trouble = copies[address].trouble if address in copies else None
                    if trouble != troubled.get(address):
                        troubled[address] = trouble
                        if trouble:
                            LOG.warning('the map of the slave at %s could not be written down: %s', address, trouble)
            except Exception:                   # a key file that cannot be read, a clock before 2026, a fault of ours
                LOG.exception('the beat to the slaves had a fault; it goes on')
            stop.wait(look)
    finally:
        if slaves is not None:
            slaves.update({})
        for calling, _ in callers.values():
            try:
                calling.stop()
            except Exception:
                LOG.exception('a caller did not stop cleanly')
