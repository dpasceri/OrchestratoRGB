"""This PC's own settings, standing where a master's listener stands in the keeper.

docs/MULTI_MACHINE.md, "For anyone's PC". Without it a theme reaches a mapped machine's
lights in one way only, on a master's beat (keeper.py, "Following the master"), and a PC
that is on its own would show the keeper's one still colour for ever. A PC with no other
beside it is on its own.

With this a PC that follows no master plays its own settings on the devices of its own map,
however each is plugged in: on its own hubs, and on a plug of the board's light chip
(keeper.py, "Fans on a plug of the board's light chip"). Nothing about the lights is new.
The keeper asks what it listens to for a few things only, and Own gives it the same things
from this PC itself:

    the settings    What this PC plays, asked of `playing` every EVERY seconds, as often
                    as a beat brings a slave its master's. `playing()` gives what the
                    engine says it plays (telemetry.playing: the theme, the stopwatch
                    time it was chosen at, the brightness from 0 to 1, and more that is
                    not read here), or None while nothing is played yet. It is made into
                    a beat's settings by the function a master makes them with
                    (leading.settings_of) and held to what a beat may carry
                    (beat.check). They are handed on (`hand_on`) when they are not the
                    ones that stand, as a listener hands on a beat's.
    the show time   `clock`, a beat.ShowClock: the clock a master's beat goes by. When
                    whoever starts both hands them one clock, a master's own hubs and
                    its slaves' are lit from the same moment.
    the fans        This PC's own fan number, where whoever starts this hands it what
                    says one (`fans`; asked with every look): fans()
                    says it where a master's listener says its master's dial. The keeper
                    turns the fans at it only where no hub it holds has a liquid cooler,
                    where there is no coolant to go by (keeper.Keeper.number). Where a
                    hub has one the coolant decides as ever, and the number reaches no
                    fan. Handed nothing, fans() says nothing, and the keeper does what it
                    does when run by itself. tornado() never says that Tornado Mode
                    blows: that word is for a graphics card's fans, which this keeper is
                    not handed.

So such a PC is lit through the same follow.Following, by the same looks on its own map
(rig.py), with the same plain picture where a theme has no look, the same fade between
two themes and the same ease of the brightness, on the keeper's same threads.

- No network. Nothing here listens, calls or looks up a name, and no key is read: no
  socket is opened on this path, and a PC that is on its own stays as role.py says it
  is, "nothing listens and nothing is called". leading.py is loaded for its one
  function; its callers are made by leading.run alone.
- A slave that holds a pairing follows its master and never comes here: the keeper
  looks for a pairing first (keeper.Keeper.look).
- Time Warp is off here, whatever `playing` says of it: it has no source on such a PC.
- Settings that cannot be read, or that no beat could carry (a theme's name that is not
  one, a brightness that is no number), are not played: the ones before stand, and it
  is said once (`say`).
- The settings are known as soon as they are asked for, so each time the keeper begins
  to play them it holds the hubs on the still colour for one second first, in which it
  reads the coolant and the speeds and sets the fans (keeper.Keeper.session).

keeper() is the keeper as the app starts it: handed these settings, at home in the one
folder the app was started with, and stopped by the app's own stop. run() is the app's
worker for it, on a PC with devices on its own map (parts.mapped: a part of parts.MAPPED in
its config): one more worker beside the engine, which goes on as on every PC and says what
is played (telemetry.playing). Shown is what the app's API says of those devices, for
whoever draws them (GET /v1/own and the frame stream's `own` event, docs/API.md): where this
PC's map puts each, and what their lights stand on, in the shapes a master gives of a slave.

What the engine says, and when:
- Before its first frame it says nothing (None): nothing is handed on, and the hubs
  show the keeper's still colour until it does.
- From then on it says the theme, the stopwatch time that theme was chosen at, and the
  brightness, all three anew with every frame. The time is the engine's own stopwatch
  reading in the frame that first played the theme (at the start: its first frame), and
  the show's clock counts by the same stopwatch, so the theme's show time is exact.
- A change of theme or brightness is in it one frame after it was set: at most a
  quarter of a second later on a PC with none of the engine's own lights
  (engine.IDLE_FPS), and it is looked at here every quarter second. So a change is
  heard within half a second, before the new theme begins to show (follow.ROLL).
- What it says of Time Warp is not read (see above).
"""
import logging
import re
import threading
import time

from .. import __version__
from ..link import beat, leading, map_order

LOG = logging.getLogger(__name__)
# a serial written whole in a fault's words: sixteen or more capitals and digits in a row, a digit among them
_SERIAL = re.compile(r'(?<![0-9A-Za-z])(?=[A-Z]*[0-9])[0-9A-Z]{16,}(?![0-9A-Za-z])')
EVERY = 0.25            # seconds between two looks at the settings: a beat's pace (beatlink.EVERY; a test holds them alike)


class Own:
    """This PC's own settings in a listener's place (see the top of this file).

        own = Own(lambda: telemetry.playing, show)
        own.hand_on = lights.settings
        own.start()                     # own.clock.now() is the show time

    `playing()` is asked in start() and then on a thread of this object's own: it must
    answer at once. `show`: the show's clock, when whoever starts this has one; without
    it one is made in start(), which fails (ValueError) while this machine's wall clock
    is not set. `every`: None for no thread, and whoever made it calls look(). `say`,
    when given, is told in words when the settings cannot be played. `fans`, when given,
    says this PC's own fan number, a percent from 0 to 100, and must answer at once: it
    is asked with every look, and fans() gives what it last said."""

    own = True          # for the keeper's log: what stands here is no line to a master

    def __init__(self, playing, show=None, every=EVERY, wall=time.time, stopwatch=time.monotonic,
                 version=__version__, say=None, fans=None):
        self.playing, self.clock, self.every = playing, show, every
        self.wall, self.stopwatch, self.version, self.say = wall, stopwatch, version, say
        self.fan_number, self._fan = fans, None     # what says this PC's own fan number, and what it last said
        self.hand_on = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread = None
        self._settings = None
        self._trouble = None                # why the settings could not be played, as last said
        self._numbers = {'looks': 0, 'changes': 0, 'unplayed': 0, 'hand_on_failed': 0}

    def __enter__(self):
        return self.start()

    def __exit__(self, *error):
        self.stop()

    def start(self):
        if self.clock is None:
            self.clock = beat.ShowClock(self.wall, self.stopwatch)      # the wall clock is read once, here
        self._stop.clear()
        self.look()                         # what is played now is known at once
        if self.every is not None:
            self._thread = threading.Thread(target=self._run, name='own-settings', daemon=True)
            self._thread.start()
        return self

    def stop(self):
        """Stop looking; the clock and the last settings stay."""
        self._stop.set()
        thread, self._thread = self._thread, None
        if thread is not None:
            thread.join()

    def _run(self):
        while not self._stop.wait(self.every):
            self.look()

    def _made(self, playing):
        """What `playing` says, as a listener hands a beat's settings on: beat.SETTINGS
        and `warp_picture`. Raises for what cannot be read or no beat could carry."""
        theme, since, brightness = playing[:3]
        # Time Warp: off here. A time that is no number is refused: settings_of would take none for "now"
        made = leading.settings_of((theme, float(since), brightness, None, 0), self.clock)
        line = beat.beat(0, self.clock.now(), 0.0, made['theme'], made['theme_at'], made['brightness'], made['warp'],
                         made['warp_colour'], made['warp_turn'], self.version)
        return dict(beat.settings(beat.check(line)), warp_picture=None)

    def look(self):
        """Ask once what this PC plays, and hand the settings on when they are not the
        ones that stand. True when it did. Never raises."""
        with self._lock:
            self._numbers['looks'] += 1
        self._look_at_the_fans()
        try:
            playing = self.playing()
            if playing is None:             # nothing is played yet
                return False
            settings = self._made(playing)
        except Exception as error:
            with self._lock:
                self._numbers['unplayed'] += 1
                stand = self._settings is not None
            self._say("this PC's own settings cannot be played" + (', and the ones before stand' if stand else '') + f': {error!r}')
            return False
        self._say(None)
        with self._lock:
            if settings == self._settings:
                return False
            self._settings = settings
            self._numbers['changes'] += 1
        if self.hand_on is not None:
            try:
                self.hand_on(dict(settings))
            except Exception:               # the lights' trouble, not the settings': it is counted
                with self._lock:
                    self._numbers['hand_on_failed'] += 1
        return True

    def _say(self, trouble):
        """Tell `say` of a trouble once, and again only when it is another."""
        if trouble != self._trouble:
            self._trouble = trouble
            if trouble is not None and self.say is not None:
                try:
                    self.say(trouble)
                except Exception:
                    pass

    @property
    def settings(self):
        """The settings that stand, or None before any."""
        with self._lock:
            return None if self._settings is None else dict(self._settings)

    def numbers(self):
        """What it did, at once: how often it looked, how often the settings had changed,
        how often they could not be played. The keeper's log counts by them."""
        with self._lock:
            return dict(self._numbers)

    def _look_at_the_fans(self):
        """Ask once for this PC's own fan number and keep what it says, as a whole
        percent. Nothing is kept where none is said: nothing was handed that says one,
        it cannot be asked, or what it says is no number from 0 to 100."""
        said = None
        if self.fan_number is not None:
            try:
                asked = self.fan_number()
                if type(asked) in (int, float) and 0 <= asked <= 100:
                    said = int(round(asked))
            except Exception:
                said = None
        with self._lock:
            self._fan = said

    def fans(self, within):
        """This PC's own fan number as it was last said (see the top of this file), where
        a master's listener gives its master's dial; None where none is known. The
        keeper decides where it is what the fans turn at (keeper.Keeper.number)."""
        with self._lock:
            return self._fan

    def tornado(self, within=None):
        """Whether a master's Tornado Mode blows: never."""
        return False


DEVICE = ('name', 'kind', 'lights', 'place', 'facing', 'turn', 'layer', 'air')     # a device of a map, as leading.Slaves.report names it
AHEAD_MOVED = 0.001     # seconds the show time must move against the stopwatch before a reader of the stream is told again


class Shown:
    """This PC's own mapped devices as the app's API tells of them (see the top of this
    file): what is on its hubs and on a plug of its board's light chip. The keeper is
    asked from the API's threads while its own thread works: everything here only reads
    what the keeper holds, waits for no hub and changes nothing, but for order(), which
    changes this PC's own map and nothing else. Before run() has made the keeper, and while
    it lights nothing (no hub held, and no plug, or a plug whose chip cannot be reached:
    keeper.Keeper.look_at_plug), it says so.

        shown.report()      GET /v1/own
        shown.standing()    the frame stream's `own` event, sent again whenever
                            standing_number() has changed
        shown.order(order)  POST /v1/machines/order for this PC itself: the mapper's
                            order, done on this PC's own map"""

    def __init__(self, rate=None):
        self.keeper = None                  # the app's keeper, once run() has made it
        self.rate = rate or map_order.Rate()    # how often the mapper may order (order): the slaves' own rate, when handed it
        self._lock = threading.Lock()
        self._told = None                   # what standing_number last counted: (whose settings, what is held, the show time ahead)
        self._number = 0

    def _now(self):
        """(whose settings light the devices: 'own', 'master' or None; what the keeper's
        Following holds; the show time less this machine's stopwatch). None, None, None
        while the keeper lights nothing, no settings are known, or the lights have given
        way to the still colour because a picture could not be drawn (keeper.Keeper.gave_way)."""
        made = self.keeper
        if made is None or not made.live or made.gave_way is not None:
            return None, None, None
        listener, following = made.listener, made.following
        if listener is None or following is None:
            return None, None, None
        held, clock = following.held(), getattr(listener, 'clock', None)
        ahead = None if clock is None else clock.now(0.0)
        if held is None or ahead is None:
            return None, None, None
        return ('own' if getattr(listener, 'own', False) is True else 'master'), held, ahead

    @staticmethod
    def _plain(settings):
        """Settings as a master tells of a slave's (leading.settings_of's names): without
        the version of the program that made them, which a beat carries for the line's
        own use; the ones before them the same, as deep as they go."""
        if settings is None:
            return None
        told = {name: value for name, value in settings.items() if name != 'version'}
        if 'before' in told:
            told['before'] = Shown._plain(told['before'])
        return told

    def standing(self):
        """What the lights of this PC's own mapped devices stand on, as leading.Slaves.standing gives
        a slave's: {'ahead': the show time less this machine's stopwatch (time.monotonic),
        'settings': the ones that stand (leading.settings_of's names), 'before': the ones
        they took the place of or None, 'came_from': the brightness it eases from, 'since':
        the show time they were taken at}, from the keeper's own follow.Following.
        follow.Following((settings, before, came_from, since)).frame(show time, lights,
        row_of) is then a row of lights (a hub's, the plug's), as the keeper makes it. None
        while the keeper lights nothing, or shows the still colour because no settings are
        known or a picture could not be drawn.

        Two things a row shows are not in it. For the first second after its settings are
        first known the keeper still shows the still colour, while it sets the fans
        (keeper.Keeper.session). And while a test picture for the map stands, the devices
        show that: report()'s `map` names it (`test`)."""
        _, held, ahead = self._now()
        if held is None:
            return None
        settings, before, came_from, since = held
        return {'ahead': ahead, 'settings': self._plain(settings), 'before': self._plain(before), 'came_from': came_from, 'since': since}

    def standing_number(self):
        """A number that changes whenever standing() would say something else: other
        settings, another's settings, none at all. A show clock that only creeps (a
        slave's, eased toward its master's by half a millisecond a beat) counts once it
        has moved by AHEAD_MOVED. Cheap."""
        whose, held, ahead = self._now()
        with self._lock:
            told = self._told
            if told is None or (whose, held) != told[:2] or (ahead is None) != (told[2] is None) \
                    or (ahead is not None and abs(ahead - told[2]) >= AHEAD_MOVED):
                self._told = (whose, held, ahead)
                self._number += 1
            return self._number

    def report(self):
        """This PC's own mapped devices as a master's mapper sees a slave (leading.Slaves.report):
        {'live': the keeper lights them now, 'follows': whose settings light them ('own',
        this PC's; 'master', a master's beat; None: the still colour, or nothing),
        'map': None until the keeper has looked at what is plugged in, else {'case', 'test',
        'test_device', 'age', 'devices': [{'name', 'kind', 'lights', 'place', 'facing',
        'turn', 'layer', 'air'}]} from this PC's own map file as it stands and what the
        keeper found plugged in (the last five None for a device nobody has placed; the
        age is nought: the file is read as this is asked), 'standing': standing(), 'fans':
        fans()}."""
        made = self.keeper
        mapper = None if made is None else made.mapper
        told = None
        if mapper is not None:
            said = mapper.report()
            told = {'case': said['case'], 'test': said['test'], 'test_device': said['test_device'], 'age': 0.0,
                    'devices': [dict(zip(DEVICE, beat.device(row))) for row in said['devices']]}
        return {'live': bool(made is not None and made.live), 'follows': self._now()[0], 'map': told, 'standing': self.standing(),
                'fans': self.fans()}

    def fans(self):
        """What the fans on this PC's own hubs go by while every reading comes, as the
        keeper decides it (keeper.Keeper.set_fans). None while no hub is held (a plug's
        fans are no hub's: their speed is not the keeper's), else:
        {'by': 'coolant'} where a hub has a liquid cooler: the keeper's curves by its
        coolant, and this PC's own fan number reaches no fan;
        {'by': 'dial', 'percent': n} where a hub has one and this PC follows a master
        whose fans' dial says a percent for it: that percent, and never less than a hot
        coolant asks;
        {'by': 'number', 'percent': n} where no hub has one, whoever's settings light
        the hubs (this PC's own, or a master's): every fan at this PC's own
        fan number, as the percent they are sent (never under the hub file's floor);
        {'by': 'nothing', 'percent': n} where no hub has one and no number is known, or
        a hub has something of a kind the hub file has never heard of, which may be a
        cooler: every fan held at the keeper's percent for a reading that is missing."""
        from . import keeper as keeping
        made = self.keeper
        if made is None or not made.holds:
            return None
        number = made.number()
        if number is not None:
            return {'by': 'number', 'percent': number}
        if not made.cooled:
            return {'by': 'nothing', 'percent': keeping.LOUD}
        listener = made.listener
        dial = made.dialled(listener) if keeping.whose(listener, True, False) else None
        return {'by': 'coolant'} if dial is None else {'by': 'dial', 'percent': dial}

    def order(self, order):
        """Do one checked order of the mapper's for this PC itself (map_order.check's own
        dict, its `machine` map_order.THIS_PC) on this PC's own map: 'ok', 'refused',
        'busy' (over the mapper's rate) or 'unavailable' (the keeper lights nothing now, or
        has not looked at what is plugged in yet: nothing would show what was ordered). It is done by
        the keeper's own machine.Mapper, the code a typed command (python3 -m
        orchestratorgb.map.machine) and a master's order on a slave go through, which checks it
        again as if it had been typed here. What that refuses (a place this PC's case
        has not, a word on a device that has no entry) changes nothing and is answered
        'refused': here the answer can say so, since the map is this PC's own. report()
        says the map as it then stands. Nothing of it goes near the line between PCs: no
        caller is asked, no message of the beat is made of it, and nothing is opened or
        sent."""
        made = self.keeper
        mapper = None if made is None or not made.live else made.mapper
        if mapper is None:
            return 'unavailable'
        if not self.rate.take():
            return 'busy'
        name, refused = order['order'], mapper.refused
        mapper.take(dict(zip(map_order.ORDERS[name], map_order.values(order)), name=name))
        return 'ok' if mapper.refused == refused else 'refused'


def keeper(folder, playing, stop, show=None, every=EVERY, fans=None, stage=None, **more):
    """The keeper for the app to run on a PC whose mapped devices the app lights itself: handed
    this PC's own settings (`playing`, `show`, `every` and `fans` are Own's), and at home in
    `folder`, the one folder the app was started with. Its log, the file of its still
    colour and what it found are there, and so are the role, the pairing and the map it
    reads (keeper.Keeper takes all of them from the folder it is given). What cannot be
    played is said in its log. A folder that is not given is refused: this keeper is
    never left to find one for itself.

    `stop` is the app's own stop (an event), and this keeper goes by it alone: it reads
    no stop file, and none stops it. The hubs are found and opened by the hub file as it
    stands when each is asked for (linkhub.hubs, linkhub.door), on Linux and on Windows
    alike, unless `more` says how they are found (`find`: on a PC whose config names no
    `icue-link-hub` the app hands one that finds none, and no hub is ever opened). `fans`,
    what says this PC's own fan number, is handed to the keeper too, for while its settings
    do not stand (keeper.Keeper.number). `more`: keeper.Keeper's own, `plug` among them (the
    fans on a plug of the board's light chip, where this PC has them).

    `stage`: on a PC whose twelve fans are the stage the kept themes were written for
    (the part `twelve-fans`), the one object the engine leaves its frames with
    (stage.Stage). The keeper then plays the engine's picture on that hub, and this
    PC's own settings are not put in a listener's place: the engine is what plays them
    there (keeper.py, "The engine's picture").

    The keeper run by itself, `python -m orchestratorgb.engine.keeper`, is not made here: it keeps its
    own folder (keeper.folder()) and its stop file."""
    from . import keeper as keeping
    from ..devices import linkhub
    if not folder:
        raise ValueError('the keeper the app starts is given the folder the app was started with')
    if stop is None:
        raise ValueError("the keeper the app starts is given the app's own stop")
    more.setdefault('find', lambda: linkhub.hubs())
    more.setdefault('open_door', lambda serial, write=True: linkhub.door(serial, write))
    own = None if stage is not None else lambda: Own(playing, show, every, say=made.log, fans=fans)
    made = keeping.Keeper(where=folder, stop=stop, own=own, own_fans=fans, stage=stage, **more)
    return made


def run(stop, folder, playing, show=None, shown=None, fans=None, **more):
    """The app's worker on a PC with devices on its own map (parts.mapped) or with
    `twelve-fans` (app.py starts it beside the engine; with `twelve-fans` it is handed the
    engine's stage among `more`, and the hub is lit by the engine's own frames: keeper()):
    keeper()'s keeper, kept running until `stop` is set. It takes every iCUE LINK hub
    plugged into this PC that no other program drives, where it is handed a way to find
    them, lights what is on them and on a plug of the board's light chip from what the
    app plays, sets the hubs' fans and pump by its own rule, and has handed every hub
    back when this returns. While another program holds one of the hubs, or one fails,
    the hubs are left out together (said in its log) and asked for again every few
    seconds, and the fans on the plug are lit throughout. While nothing can be kept (no
    hub that can be had, and no plug) it says why in its log, lights nothing and tries
    again every few seconds. `playing`, `show`, `fans`:
    Own's; `shown`: the API's Shown, which is handed the keeper; `more`: keeper.Keeper's
    own.

    The fans: where a hub has a liquid cooler, by the keeper's curves from its coolant.
    Where none has, at this PC's own fan number (`fans`), never under the hub file's
    floor, and never made loud for a coolant that is not there.

    The keeper tries again by itself after a fault it knows (a hub that stopped
    answering, one another program drives). A fault it does not know ends it, every hub
    handed back on its way out: a hub unplugged between being found and being opened is
    one (linkhub.pick). That is these hubs' trouble and not the keyboard's or the API's,
    so it never ends this worker, and with it the app: it is written in the keeper's log
    with where it was raised, said in the app's own log when it first comes and again
    whenever another kind does, and the keeper is started again as it starts itself
    again. No serial is written whole."""
    import traceback
    from . import keeper as keeping
    from ..devices import linkhub
    made = keeper(folder, playing, stop, show, fans=fans, **more)
    stage = more.get('stage')
    if shown is not None:
        shown.keeper = made
    said = None
    while True:
        try:
            made.run()
            return
        except Exception as error:
            words = _SERIAL.sub(lambda found: linkhub.short(found[0]), repr(error) + '\n' + traceback.format_exc().rstrip())
            made.log(f'the keeper ended on a fault and starts again in {keeping.RETRY:g} s: {words}')
            if type(error) is not said:
                said = type(error)
                LOG.warning("the keeper of this PC's own %s ended on a fault (%s) and starts again; %s has it",
                            'hubs' if stage is not None else 'mapped devices', type(error).__name__, made.where / 'keeper.log')
            if stage is not None:
                stage.lost(f"the hub's keeper ended on a fault ({type(error).__name__}) and starts again in {keeping.RETRY:g} s")
        if stop.wait(keeping.RETRY):
            return
